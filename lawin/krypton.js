// Krypton: the friends you added in the Krypton Launcher show up in Fortnite's friend list, with their status.
// "Join" on a friend (also "Invite" and "Request to join") joins his game directly - no IP to type.
//
// The launcher writes %LOCALAPPDATA%\TomsCustomLauncher\krypton-friends.json ([{name, online, ip, state, version}]).
// A join is handed to KryptonClient through %LOCALAPPDATA%\TomsCustomLauncher\join-request.txt.
const Express = require("express");
const express = Express.Router();
const fs = require("fs");
const path = require("path");
const XMLBuilder = require("xmlbuilder");

const DIR = path.join(process.env.LOCALAPPDATA || __dirname, "TomsCustomLauncher");
const FRIENDS_FILE = path.join(DIR, "krypton-friends.json");
const JOIN_FILE = path.join(DIR, "join-request.txt");
const PARTY_TYPE = 286331153;
const CREATED = "2024-01-01T00:00:00.000Z";

function readFriends() {
    try {
        const list = JSON.parse(fs.readFileSync(FRIENDS_FILE, "utf8"));
        return Array.isArray(list) ? list.filter(f => f && f.name) : [];
    } catch (err) {
        return [];
    }
}

function friendsFor(me) {
    return readFriends().filter(f => f.name.toLowerCase() != String(me || "").toLowerCase());
}

// party ids we hand out for friends: "4b52" ("KR") + the name in hex
function partyIdFor(name) {
    return "4b52" + Buffer.from(name, "utf8").toString("hex");
}
function nameFromPartyId(id) {
    if (!id || !id.startsWith("4b52")) return "";
    try {
        return Buffer.from(id.substring(4), "hex").toString("utf8");
    } catch (err) {
        return "";
    }
}

let lastJoin = { name: "", at: 0 };
function requestJoin(name, why) {
    if (!name) return;
    const known = readFriends().find(f => f.name.toLowerCase() == name.toLowerCase());
    if (!known) return;
    const now = Date.now();
    if (lastJoin.name == known.name && now - lastJoin.at < 4000) return;   // the game asks several times
    lastJoin = { name: known.name, at: now };
    try {
        fs.mkdirSync(DIR, { recursive: true });
        fs.writeFileSync(JOIN_FILE, known.name + "\t" + (known.ip || "") + "\t" + now + "\n");
        console.log(`Krypton: join ${known.name} (${why})`);
    } catch (err) {}
}

// ---- friend list
express.get("/friends/api/public/friends/:accountId", (req, res) => {
    res.json(friendsFor(req.params.accountId).map(f => ({
        "accountId": f.name,
        "status": "ACCEPTED",
        "direction": "OUTBOUND",
        "created": CREATED,
        "favorite": false
    })));
});

express.get("/friends/api/v1/:accountId/summary", (req, res) => {
    res.json({
        "friends": friendsFor(req.params.accountId).map(f => ({
            "accountId": f.name,
            "groups": [],
            "mutual": 0,
            "alias": "",
            "note": "",
            "favorite": false,
            "created": CREATED
        })),
        "incoming": [],
        "outgoing": [],
        "suggested": [],
        "blocklist": [],
        "settings": { "acceptInvites": "public" }
    });
});

express.get("/friends/api/v1/:accountId/friends", (req, res) => {
    res.json(friendsFor(req.params.accountId).map(f => ({
        "accountId": f.name,
        "groups": [],
        "mutual": 0,
        "alias": "",
        "note": "",
        "favorite": false,
        "created": CREATED
    })));
});

// adding / removing friends happens in the launcher
express.all("/friends/api/v1/:accountId/friends/:friendId", (req, res) => { res.status(204); res.end(); });
express.all("/friends/api/public/friends/:accountId/:friendId", (req, res) => { res.status(204); res.end(); });

// ---- "Join" / "Invite" / "Request to join" -> join the friend's game
express.all("/party/api/v1/Fortnite/parties/:partyId/invites/:friendId", (req, res) => {
    requestJoin(req.params.friendId, "invite");
    res.status(204);
    res.end();
});
express.all("/party/api/v1/Fortnite/user/:friendId/pings/*", (req, res) => {
    requestJoin(req.params.friendId, "request to join");
    res.status(204);
    res.end();
});
function friendParty(req, res, next) {
    const name = nameFromPartyId(req.params.partyId);
    if (!name) return next();
    requestJoin(name, "join");
    // the party itself doesn't exist - KryptonClient takes you to his game instead
    res.status(404);
    res.json({
        "errorCode": "errors.com.epicgames.social.party.party_not_found",
        "errorMessage": "Krypton joins the game directly",
        "numericErrorCode": 51002,
        "originatingService": "party",
        "intent": "prod"
    });
}
express.all("/party/api/v1/Fortnite/parties/:partyId", friendParty);
express.all("/party/api/v1/Fortnite/parties/:partyId/*", friendParty);

// ---- online status of the friends (sent to Fortnite as if they were on this backend)
function buildIdOf(client) {
    try {
        const st = JSON.parse(client.lastPresenceUpdate.status || "{}");
        const props = st.Properties || {};
        for (const k of Object.keys(props))
            if (k.startsWith("party.joininfodata") && props[k] && props[k].buildId) return props[k].buildId;
    } catch (err) {}
    return "";
}

function statusText(f) {
    switch (f.state) {
        case "match": return "Krypton - in a match";
        case "creative": return "Krypton - creative";
        case "lobby": return "Krypton - lobby";
        case "starting": return "Krypton - starting";
        default: return "Krypton";
    }
}

function presenceFor(f, client) {
    const joinable = !!f.ip && (f.state == "match" || f.state == "creative");
    const props = {
        "FortBasicInfo_j": { "homeBaseRating": 0 },
        "FortLFG_I": "0",
        "FortPartySize_i": 1,
        "FortSubGame_i": 1,
        "InUnjoinableMatch_b": false,
        "FortGameplayStats_j": { "state": "", "playlist": "None", "numKills": 0, "bFellToDeath": false }
    };
    if (joinable) {
        props["party.joininfodata." + PARTY_TYPE + "_j"] = {
            "sourceId": f.name,
            "sourceDisplayName": f.name,
            "sourcePlatform": "WIN",
            "partyId": partyIdFor(f.name),
            "partyTypeId": PARTY_TYPE,
            "key": "k",
            "appId": "Fortnite",
            "buildId": buildIdOf(client) || "1:3:",
            "partyFlags": -2024557306,
            "notAcceptingReason": 0,
            "pc": 1
        };
    }
    return JSON.stringify({
        "Status": statusText(f) + (f.version ? " (" + f.version + ")" : ""),
        "bIsPlaying": f.state == "match" || f.state == "creative",
        "bIsJoinable": joinable,
        "bHasVoiceSupport": false,
        "SessionId": "",
        "ProductName": "Fortnite",
        "Properties": props
    });
}

const sent = new Map();   // client jid -> { friend name: last status we sent }
function pushPresence() {
    if (!global.Clients) return;
    const friends = readFriends();
    for (const client of global.Clients) {
        let mine = sent.get(client.jid);
        if (!mine) sent.set(client.jid, mine = {});
        for (const f of friends) {
            if (f.name.toLowerCase() == String(client.accountId).toLowerCase()) continue;
            const from = `${f.name}@prod.ol.epicgames.com/V2:Fortnite:WIN::Krypton`;
            const status = f.online ? presenceFor(f, client) : "";
            if (mine[f.name] === status) continue;
            mine[f.name] = status;
            let xml = XMLBuilder.create("presence")
                .attribute("to", client.jid)
                .attribute("xmlns", "jabber:client")
                .attribute("from", from);
            if (f.online) xml = xml.attribute("type", "available").element("status", status).up();
            else xml = xml.attribute("type", "unavailable").element("status", "{}").up();
            try { client.client.send(xml.toString()); } catch (err) {}
        }
    }
    // clients that left
    for (const jid of [...sent.keys()])
        if (!global.Clients.find(c => c.jid == jid)) sent.delete(jid);
}
setInterval(pushPresence, 3000);

module.exports = express;
