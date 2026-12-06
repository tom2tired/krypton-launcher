# Krypton Launcher - core (no UI)
# Finds Fortnite builds, checks the version, starts the backend (Lawin), the Krypton game server and the game,
# and injects the DLLs - the same order the Reboot Launcher uses.
import ctypes
import json
import mmap
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import hashlib
import urllib.request
import urllib.error

from i18n import tr

APP_NAME = "Krypton Launcher"
APP_VERSION = "1.0.0"
IS_WIN = sys.platform == "win32"

BASE_DIR = os.path.dirname(os.path.abspath(sys.argv[0] if getattr(sys, "frozen", False) else __file__))
FILES_DIR = os.path.join(BASE_DIR, "files")
DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "TomsCustomLauncher")
SETTINGS_FILE = os.path.join(DATA_DIR, "settings.json")

EXE_NAME = "FortniteClient-Win64-Shipping.exe"
BACKEND_PORT = 3551

# fixed launch values (dummy login for the local backend, same as other private-server launchers use)
FLTOKEN = "3db3ba5dcbd2e16703f3978d"
CALDERA = "eyJhbGciOiJFUzI1NiIsInR5cCI6IkpXVCJ9.eyJhY2NvdW50X2lkIjoiYmU5ZGE1YzJmYmVhNDQwN2IyZjQwZWJhYWQ4NTlhZDQiLCJnZW5lcmF0ZWQiOjE2Mzg3MTcyNzgsImNhbGRlcmFHdWlkIjoiMzgxMGI4NjMtMmE2NS00NDU3LTliNTgtNGRhYjNiNDgyYTg2IiwiYWNQcm92aWRlciI6IkVhc3lBbnRpQ2hlYXQiLCJub3RlcyI6IiIsImZhbGxiYWNrIjpmYWxzZX0.VAWQB67RTxhiWOxx7DBjnzDnXyyEnX7OljJm-j2d88G_WgwQ9wrE6lwMEHZHjBd1ISJdUO1UVUqkfLdU5nofBQ"
LOGIN_DONE = "Completing Sign-in"
LOGIN_DONE_TAG = "(Completed)"   # same step in every game language, e.g. German "Abschluss der Anmeldung ... (Completed)"

DEFAULT_SETTINGS = {
    "username": "Player",
    "builds": [],               # [{"path": win64 dir, "version": "28.00", "cl": "29915848"}]
    "selected": "",
    "server_dll": "",
    "client_dll": "",
    "auth_dll": "",
    "lawin_dir": "",
    "node_exe": "",
    "update_url": "",
    "first_scan_done": False,
    "language": "en",
    "legacy_auth_dll": "",
    "legacy_client_dll": "",
    "build_style": "default",     # default / bubble / mobile (performance mode builds)
    "ini_backup": None,           # original values we changed in GameUserSettings.ini
    "service_url": "",            # Krypton service (Cloudflare Worker), e.g. https://krypton-service.<name>.workers.dev
    "net_token": "",              # secret of this PC for its reserved name
    "claimed_name": "",           # name the service reserved for this PC
}

# address of the Krypton service, built into the launcher (a "service_url" setting overrides it)
SERVICE_URL = "https://krypton-service.tomgerbig05.workers.dev"
GAME_PORT = 7777


# ---------------------------------------------------------------- settings
def load_settings():
    s = dict(DEFAULT_SETTINGS)
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
            s.update(json.load(f))
    except Exception:
        pass
    if not s.get("net_token"):
        import secrets
        s["net_token"] = secrets.token_hex(16)
        if s.get("username", "Player") == "Player":   # everyone starts as "Player" - make it unique
            s["username"] = "Player" + str(secrets.randbelow(9000) + 1000)
        save_settings(s)
    return s


def save_settings(s):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = SETTINGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(s, f, indent=2)
        os.replace(tmp, SETTINGS_FILE)
    except Exception:
        pass


SHIPPED_DLLS = ("Krypton.dll", "KryptonClient.dll", "Auth.dll", "cobalt.dll")


def missing_shipped_dlls():
    """DLLs the installer put into files/ that are gone now - almost always removed by an antivirus."""
    if not os.path.isfile(os.path.join(FILES_DIR, "krypton.png")):   # not an installed copy (dev folder) - nothing to check
        return []
    return [n for n in SHIPPED_DLLS if not os.path.isfile(os.path.join(FILES_DIR, n)) or os.path.getsize(os.path.join(FILES_DIR, n)) < 4096]


# where missing Krypton files can be downloaded again (files/ folder of the GitHub repo)
FILES_URL = "https://raw.githubusercontent.com/tom2tired/krypton-launcher/main/files/"


def restore_dlls(names=None, timeout=30):
    """Downloads missing shipped DLLs into files/. Returns (restored, failed)."""
    names = list(names) if names is not None else missing_shipped_dlls() or [n for n in SHIPPED_DLLS if not os.path.isfile(os.path.join(FILES_DIR, n))]
    restored, failed = [], []
    os.makedirs(FILES_DIR, exist_ok=True)
    for n in names:
        dst = os.path.join(FILES_DIR, n)
        tmp = dst + ".download"
        try:
            req = urllib.request.Request(FILES_URL + n, headers={"user-agent": f"KryptonLauncher/{APP_VERSION}"})
            with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            if os.path.getsize(tmp) < 4096:
                raise IOError("file too small")
            os.replace(tmp, dst)
            restored.append(n)
        except Exception:
            failed.append(n)
            try:
                os.remove(tmp)
            except OSError:
                pass
    return restored, failed


def bundled(name):
    p = os.path.join(FILES_DIR, name)
    return p if os.path.isfile(p) else ""


SNOW_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "TomsCustomLauncher")


PERF_CVARS = {   # setting -> Engine.ini cvars used when it's on (fallback for versions without KryptonClient)
    "grass": {"grass.Enable": "0", "foliage.DensityScale": "0", "grass.DensityScale": "0"},
    "fog": {"r.Fog": "0", "r.VolumetricFog": "0"},
    "shadows": {"r.ShadowQuality": "0", "r.ContactShadows": "0"},
    "particles": {"fx.Niagara.QualityLevel": "0", "r.EmitterSpawnRateScale": "0.25"},
}


def write_fake_fps(s):
    """Fake FPS counter for KryptonClient: %LOCALAPPDATA%\\TomsCustomLauncher\\krypton-fps.txt"""
    lo = max(1, min(1000000, int(s.get("fake_fps_min", 240) or 1)))
    hi = max(lo, min(1000000, int(s.get("fake_fps_max", 360) or 1)))
    try:
        os.makedirs(SNOW_DIR, exist_ok=True)
        with open(os.path.join(SNOW_DIR, "krypton-fps.txt"), "w") as f:
            f.write(f"on={1 if s.get('fake_fps') else 0} min={lo} max={hi}\n")
    except OSError:
        pass


def write_fake_ping(s):
    """Fake ping for KryptonClient: %LOCALAPPDATA%\\TomsCustomLauncher\\krypton-ping.txt (changes every 5-10 s)"""
    def num(key, default):
        try:
            return int(s.get(key, default))
        except (TypeError, ValueError):
            return default
    lo = max(-999, min(999, num("fake_ping_min", 12)))   # minus is allowed too
    hi = max(lo, min(999, num("fake_ping_max", 18)))
    try:
        os.makedirs(SNOW_DIR, exist_ok=True)
        with open(os.path.join(SNOW_DIR, "krypton-ping.txt"), "w") as f:
            f.write(f"on={1 if s.get('fake_ping') else 0} min={lo} max={hi}\n")
    except OSError:
        pass


def write_client_settings(s):
    """Graphics/performance options for KryptonClient (applied live inside Fortnite). Also mirrored into
    Engine.ini [SystemSettings] so versions without KryptonClient pick them up on the next start."""
    potato = max(0, min(15, int(s.get("potato", 0))))
    flags = {k: 1 if s.get("perf_" + k) else 0 for k in PERF_CVARS}
    write_fake_fps(s)
    write_fake_ping(s)
    try:
        os.makedirs(SNOW_DIR, exist_ok=True)
        with open(os.path.join(SNOW_DIR, "client-settings.txt"), "w") as f:
            f.write(f"potato={potato}\n" + "".join(f"{k}={v}\n" for k, v in flags.items()) +
                    f"port={GAME_PORT}\n"
                    f"joinkey={int(s.get('join_key', 0x4F))}\njoinmods={int(s.get('join_mods', 1))}\n")
    except OSError:
        pass
    path = os.path.join(os.path.dirname(game_ini_path()), "Engine.ini")
    try:
        lines = open(path, "r", encoding="utf-8-sig").read().splitlines() if os.path.isfile(path) else []
        lines = _ini_set(lines, "SystemSettings", "r.MipMapLODBias", str(potato) if potato > 0 else None)
        for k, cvars in PERF_CVARS.items():
            for cvar, val in cvars.items():
                lines = _ini_set(lines, "SystemSettings", cvar, val if flags[k] else None)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except Exception:
        pass

REBOOT_DLLS = r"C:\Program Files\Reboot Launcher\dlls"
LEGACY_BELOW = 20.0   # older versions need a different login + client DLL (tested: 18.21 closes itself with the new ones)


def reboot_dll(name):
    p = os.path.join(REBOOT_DLLS, name)
    return p if os.path.isfile(p) else ""


def dll_paths(s, version=""):
    """DLLs to use: chosen in the settings, otherwise the ones shipped in files/ (or Reboot's for older versions)."""
    if version and version_number(version) < LEGACY_BELOW:
        return {
            "server": s.get("server_dll") or bundled("Krypton.dll"),
            "client": s.get("legacy_client_dll") or s.get("client_dll") or bundled("KryptonClient.dll"),
            "auth": s.get("legacy_auth_dll") or reboot_dll("cobalt.dll") or bundled("cobalt.dll"),
        }
    return {
        "server": s.get("server_dll") or bundled("Krypton.dll"),
        "client": s.get("client_dll") or bundled("KryptonClient.dll"),
        "auth": s.get("auth_dll") or bundled("Auth.dll"),
    }


# ---------------------------------------------------------------- versions
VERSION_IN_TEXT = re.compile(r"(?<![\d.])(\d{1,2}\.\d{1,2}(?:\.\d)?)-CL-(\d{6,9})")
RELEASE_ASCII = re.compile(rb"\+\+Fortnite\+Release-(\d{1,2}\.\d{1,2}(?:\.\d)?)(?:-CL-(\d{6,9}))?")
RELEASE_UTF16 = re.compile(rb"\+\x00\+\x00F\x00o\x00r\x00t\x00n\x00i\x00t\x00e\x00\+\x00R\x00e\x00l\x00e\x00a\x00s\x00e\x00-\x00((?:\d\x00){1,2}\.\x00(?:\d\x00){1,2})")


def version_number(v):
    """'28.00' -> 28.0, '19.40' -> 19.4, '3.5.2' -> 3.52; Chapter 1 Season 1 counts in hundredths so
    1.7.2 < 1.8 < 1.10 < 1.11 stays in order: '1.7.2' -> 1.072, '1.10' -> 1.10, '1.11' -> 1.11"""
    try:
        parts = v.split(".")
        if parts[0] == "1" and len(parts) >= 2:
            return 1 + int(parts[1]) / 100 + (int(parts[2]) / 1000 if len(parts) == 3 else 0)
        if len(parts) == 3:
            return float(parts[0] + "." + parts[1] + parts[2])
        return float(v)
    except Exception:
        return 0.0


def support_level(v):
    """Krypton support: 'full' 3.4 - 19.40, 'partial' 1.7.2 - 3.3 and 20.00 - 30.40 (up to Chapter 5 Season 3), else 'none'."""
    n = version_number(v)
    if 3.4 <= n <= 19.4:
        return "full"
    if 1.072 <= n < 3.4 or 20.0 <= n <= 30.4:
        return "partial"
    return "none"


def find_win64(folder, max_depth=6):
    """Accepts the build folder, Win64 folder or anything in between and returns the Win64 folder (or '')."""
    if not folder or not os.path.isdir(folder):
        return ""
    if os.path.isfile(os.path.join(folder, EXE_NAME)):
        return folder
    direct = os.path.join(folder, "FortniteGame", "Binaries", "Win64")
    if os.path.isfile(os.path.join(direct, EXE_NAME)):
        return direct
    base_depth = folder.rstrip("\\/").count(os.sep)
    for root, dirs, files in os.walk(folder):
        if EXE_NAME in files and root.replace("/", os.sep).endswith(os.path.join("Binaries", "Win64")):
            return root
        if root.count(os.sep) - base_depth >= max_depth:
            dirs[:] = []
        dirs[:] = [d for d in dirs if d.lower() not in ("content", "paks", "engine", "plugins", "saved", "cloud")]
    return ""


def detect_version(win64):
    """Returns (version, cl) - read from the game file itself, the folder name is only a fallback."""
    exe = os.path.join(win64, EXE_NAME)
    try:
        with open(exe, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
            hit = RELEASE_ASCII.search(m)
            if hit:
                return hit.group(1).decode(), (hit.group(2) or b"").decode()
            hit = RELEASE_UTF16.search(m)
            if hit:
                return hit.group(1).replace(b"\x00", b"").decode(), ""
    except Exception:
        pass
    hit = VERSION_IN_TEXT.search(win64)
    if hit:
        return hit.group(1), hit.group(2)
    return "", ""


def add_build(settings, folder):
    """Adds a build folder. Returns (entry or None, message)."""
    win64 = find_win64(folder)
    if not win64:
        return None, tr("no_build_in_folder")
    version, cl = detect_version(win64)
    entry = {"path": win64, "version": version or "?", "cl": cl}
    builds = [b for b in settings["builds"] if os.path.normcase(b["path"]) != os.path.normcase(win64)]
    builds.append(entry)
    builds.sort(key=lambda b: version_number(b["version"]), reverse=True)
    settings["builds"] = builds
    if not settings.get("selected"):
        settings["selected"] = win64
    return entry, "ok"


def scan_for_builds(progress=None):
    """Looks for builds that are already on this PC (Reboot Launcher list, Downloads, Desktop, drive roots)."""
    found = []
    home = os.path.expanduser("~")

    def consider(path):
        w = find_win64(path, 5)
        if w and all(os.path.normcase(w) != os.path.normcase(x) for x in found):
            found.append(w)

    # 1) builds the Reboot Launcher already knows
    for cfg in (r"C:\Program Files\Reboot Launcher\settings\v3_game_storage.gs",
                os.path.join(os.environ.get("APPDATA", ""), "com.example", "reboot_launcher", "settings", "v3_game_storage.gs")):
        try:
            with open(cfg, "r", encoding="utf-8") as f:
                data = json.load(f)
            for v in json.loads(data.get("versions", "[]")):
                if os.path.isdir(v.get("location", "")):
                    consider(v["location"])
        except Exception:
            pass

    # 2) usual places: folders that look like a build (version number or "fortnite" in the name)
    places = [os.path.join(home, d) for d in ("Downloads", "Desktop", "Documents", "Games")]
    for letter in "CDEFG":
        root = f"{letter}:\\"
        if os.path.isdir(root):
            places.append(root)
    for place in places:
        if progress:
            progress(place)
        try:
            names = os.listdir(place)
        except Exception:
            continue
        for name in names:
            low = name.lower()
            if "fortnite" in low or VERSION_IN_TEXT.search(name) or re.match(r"^\d{1,2}\.\d{1,2}", name):
                p = os.path.join(place, name)
                if os.path.isdir(p):
                    consider(p)
    return found


# ---------------------------------------------------------------- build style (performance mode: bubble / mobile builds)
# Bubble wrap builds = performance mode with meshes on high, mobile builds = performance mode with meshes on low.
# The game stores this in GameUserSettings.ini; we set it right before Fortnite starts.
BUBBLE_MIN_VERSION = 15.0       # performance mode exists from Chapter 2 Season 5
MESH_HIGH, MESH_LOW = "2", "0"
INI_KEYS = (("D3DRHIPreference", "PreferredRHI"), ("D3DRHIPreference", "PreferredFeatureLevel"), ("PerformanceMode", "MeshQuality"))


def game_ini_path():
    return os.path.join(os.environ.get("LOCALAPPDATA", ""), "FortniteGame", "Saved", "Config", "WindowsClient", "GameUserSettings.ini")


def build_style_supported(version):
    return version_number(version) >= BUBBLE_MIN_VERSION


def _ini_get(lines, section, key):
    cur = None
    for l in lines:
        t = l.strip()
        if t.startswith("[") and t.endswith("]"):
            cur = t[1:-1]
        elif cur == section and t.split("=", 1)[0].strip() == key and "=" in t:
            return t.split("=", 1)[1]
    return None


def _ini_set(lines, section, key, value):
    """value None removes the key."""
    cur, sec_end, found = None, None, False
    out = []
    for l in lines:
        t = l.strip()
        if t.startswith("[") and t.endswith("]"):
            if cur == section and not found and value is not None:
                out.append(f"{key}={value}")
                found = True
            cur = t[1:-1]
        elif cur == section and "=" in t and t.split("=", 1)[0].strip() == key:
            if value is not None and not found:
                out.append(f"{key}={value}")
                found = True
            continue
        out.append(l)
    if not found and value is not None:
        if cur != section:
            if out and out[-1].strip():
                out.append("")
            out.append(f"[{section}]")
        out.append(f"{key}={value}")
    return out


def apply_build_style(settings, version):
    """Writes the chosen build style into GameUserSettings.ini. Returns a log message or ''."""
    style = settings.get("build_style", "default")
    path = game_ini_path()
    try:
        lines = open(path, "r", encoding="utf-8-sig").read().splitlines() if os.path.isfile(path) else []
    except Exception as e:
        return tr("ini_failed", e=e)
    if style != "default" and not build_style_supported(version):
        style = "default"
    backup = settings.get("ini_backup")
    if style == "default":
        if not backup:
            return ""
        for (sec, key) in INI_KEYS:
            lines = _ini_set(lines, sec, key, backup.get(f"{sec}.{key}"))
        settings["ini_backup"] = None
        msg = tr("style_restored")
    else:
        if not backup:
            settings["ini_backup"] = {f"{sec}.{key}": _ini_get(lines, sec, key) for sec, key in INI_KEYS}
        lines = _ini_set(lines, "D3DRHIPreference", "PreferredRHI", "dx11")
        lines = _ini_set(lines, "D3DRHIPreference", "PreferredFeatureLevel", "es31")
        lines = _ini_set(lines, "PerformanceMode", "MeshQuality", MESH_HIGH if style == "bubble" else MESH_LOW)
        msg = tr("style_bubble_on") if style == "bubble" else tr("style_mobile_on")
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except Exception as e:
        return tr("ini_failed", e=e)
    save_settings(settings)
    return msg


# ---------------------------------------------------------------- helpers
def port_open(port, host="127.0.0.1"):
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except Exception:
        return False


def backend_alive(timeout=2.0):
    """True when Lawin really answers HTTP (an open port alone can be a backend that is just shutting down)."""
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{BACKEND_PORT}/lightswitch/api/service/bulk/status")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status < 500
    except urllib.error.HTTPError as e:
        return e.code < 500          # any real HTTP answer means the server is up
    except Exception:
        return False


# ---------------------------------------------------------------- lobby locker (skins)
# kind (as in Erbium's krypton-cosmetics.txt) -> profile item type, old locker slot, new loadout slot, favourite stat
LOCKER_KINDS = {
    0: ("AthenaCharacter", "Character", "LoadoutSlot_Character", "favorite_character", ""),
    1: ("AthenaPickaxe", "Pickaxe", "LoadoutSlot_Pickaxe", "favorite_pickaxe", "AthenaPickaxe:DefaultPickaxe"),
    2: ("AthenaBackpack", "Backpack", "LoadoutSlot_Backpack", "favorite_backpack", ""),
    3: ("AthenaGlider", "Glider", "LoadoutSlot_Glider", "favorite_glider", "AthenaGlider:DefaultGlider"),
    4: ("AthenaItemWrap", "ItemWrap", None, "favorite_itemwraps", ""),
}


def saved_cosmetics(name):
    """what Erbium remembered for this player (skins picked in the game): {kind: item id}"""
    out = {}
    try:
        with open(os.path.join(SNOW_DIR, "krypton-cosmetics.txt"), "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                parts = line.rstrip("\r\n").split("\t")
                if len(parts) >= 3 and parts[0] == name and parts[1].isdigit():
                    out[int(parts[1])] = parts[2]
    except OSError:
        pass
    return out


def prepare_locker(s, lawin):
    """The lobby locker of the backend profile: empty on the very first start (no skin from whoever made the installer),
    then the skins you picked in the game (so the lobby and every new body already wear them)."""
    path = os.path.join(lawin, "profiles", "athena.json")
    if not os.path.isfile(path):
        return
    wanted = {}
    if not s.get("locker_reset"):
        wanted = {k: v[4] for k, v in LOCKER_KINDS.items()}
    for k, item in saved_cosmetics(s.get("username", "")).items():
        if k in LOCKER_KINDS and item:
            wanted[k] = LOCKER_KINDS[k][0] + ":" + item
    if not wanted:
        return
    with open(path, "r", encoding="utf-8") as f:
        prof = json.load(f)
    items = prof.get("items", {})
    lower = {key.lower(): key for key in items}
    changed = False
    for k, tid in wanted.items():
        typ, old_slot, new_slot, fav, default = LOCKER_KINDS[k]
        if tid:
            real = lower.get(tid.lower())
            if not real:
                continue   # not in this profile: leave the slot as it is
            tid = real
        # old locker (Chapter 1 - 3)
        for it in items.values():
            if it.get("templateId", "").startswith("CosmeticLocker:"):
                slots = it.get("attributes", {}).get("locker_slots_data", {}).get("slots", {})
                if old_slot in slots:
                    n = len(slots[old_slot].get("items", [])) if old_slot == "ItemWrap" else 1
                    slots[old_slot]["items"] = [tid] * max(n, 1)
                    if "activeVariants" in slots[old_slot]:
                        slots[old_slot]["activeVariants"] = [None] * max(n, 1)   # styles of the old item don't fit
                    changed = True
        # new loadouts (Chapter 4 on)
        for it in items.values():
            t = it.get("templateId", "")
            if t in ("CosmeticLoadout:LoadoutSchema_Character", "CosmeticLoadout:LoadoutSchema_Wraps"):
                for slot in it.get("attributes", {}).get("slots", []):
                    st = slot.get("slot_template", "")
                    if (new_slot and st.endswith(":" + new_slot)) or (k == 4 and ":LoadoutSlot_Wrap_" in st):
                        if tid:
                            slot["equipped_item"] = tid
                        else:
                            slot.pop("equipped_item", None)
                        changed = True
        stats = prof.get("stats", {}).get("attributes", {})
        if fav in stats:
            stats[fav] = [tid] * len(stats[fav]) if isinstance(stats[fav], list) else tid
            changed = True
    if changed:
        prof["rvn"] = prof.get("rvn", 0) + 1
        prof["commandRevision"] = prof.get("commandRevision", 0) + 1
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(prof, f, indent=2)
        os.replace(path + ".tmp", path)
    if not s.get("locker_reset"):
        s["locker_reset"] = True
        save_settings(s)


def lobby_loadout(lawin):
    """What the lobby locker of this PC's backend profile has on: {kind: item id} (skin, pickaxe, back bling, glider)."""
    path = os.path.join(lawin, "profiles", "athena.json")
    with open(path, "r", encoding="utf-8") as f:
        prof = json.load(f)
    items = prof.get("items", {})
    stats = prof.get("stats", {}).get("attributes", {})

    def item_id(ref):
        if not ref:
            return ""
        it = items.get(ref)
        tid = it.get("templateId", "") if isinstance(it, dict) else ref
        return tid.split(":", 1)[1] if ":" in tid else ""

    out = {}
    # old locker (Chapter 1 - 3): the active locker item
    locker = None
    loadouts = stats.get("loadouts")
    if isinstance(loadouts, list) and loadouts:
        idx = stats.get("active_loadout_index", 0) or 0
        locker = items.get(loadouts[min(max(idx, 0), len(loadouts) - 1)])
    if not isinstance(locker, dict):
        locker = next((it for it in items.values() if it.get("templateId", "").startswith("CosmeticLocker:")), None)
    if isinstance(locker, dict):
        slots = locker.get("attributes", {}).get("locker_slots_data", {}).get("slots", {})
        for k in (0, 1, 2, 3):
            got = (slots.get(LOCKER_KINDS[k][1], {}).get("items") or [""])[0]
            if item_id(got):
                out[k] = item_id(got)
    # new loadouts (Chapter 4 on)
    for it in items.values():
        if it.get("templateId", "") == "CosmeticLoadout:LoadoutSchema_Character":
            for slot in it.get("attributes", {}).get("slots", []):
                st = slot.get("slot_template", "")
                for k in (0, 1, 2, 3):
                    if LOCKER_KINDS[k][2] and st.endswith(":" + LOCKER_KINDS[k][2]) and item_id(slot.get("equipped_item")) and k not in out:
                        out[k] = item_id(slot.get("equipped_item"))
    # last resort: the favourite stats
    for k in (0, 1, 2, 3):
        fav = stats.get(LOCKER_KINDS[k][3])
        if k not in out and isinstance(fav, str) and item_id(fav):
            out[k] = item_id(fav)
    if 2 not in out:
        out[2] = "none"   # no back bling: the server takes the host's off you
    return out


def lobby_loadout_watch():
    """Keeps %LOCALAPPDATA%\\TomsCustomLauncher\\client-loadout.txt in step with your lobby locker. KryptonClient sends it to
    the server you join (it only knows its own host's locker - otherwise you'd wear the host's skin there)."""
    last = None
    while True:
        try:
            lawin = find_lawin(load_settings())
            path = os.path.join(lawin, "profiles", "athena.json") if lawin else ""
            m = os.path.getmtime(path) if path and os.path.isfile(path) else None
            if m and m != last:
                last = m
                lo = lobby_loadout(lawin)
                os.makedirs(SNOW_DIR, exist_ok=True)
                with open(os.path.join(SNOW_DIR, "client-loadout.txt"), "w", encoding="utf-8") as f:
                    for k in sorted(lo):
                        f.write(f"{k}\t{lo[k]}\n")
        except Exception:
            pass
        time.sleep(2)


# ---------- Radmin VPN (playing with friends over the internet)
def find_radmin():
    for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", "")):
        p = os.path.join(base, "Radmin VPN", "RvRvpnGui.exe") if base else ""
        if p and os.path.isfile(p):
            return p
    return ""


def start_radmin_at_launch(s):
    """Settings option: Radmin VPN starts together with the launcher (left alone if it already runs)."""
    if not s.get("radmin_at_start", True):
        return False
    exe = find_radmin()
    if not exe or any(name.lower() == "rvrvpngui.exe" for _, name, _ in _processes()):
        return False
    try:
        os.startfile(exe)   # asks for admin rights itself if it needs them
        return True
    except OSError:
        return False


def find_lawin(s):
    for p in (s.get("lawin_dir", ""), os.path.join(BASE_DIR, "backend", "LawinServer"),
              os.path.join(os.path.expanduser("~"), "Downloads", "LawinServer-main", "LawinServer-main"),
              os.path.join(os.path.expanduser("~"), "Downloads", "LawinServer-main")):
        if p and os.path.isfile(os.path.join(p, "index.js")):
            return p
    return ""


def find_node(s):
    for p in (s.get("node_exe", ""), os.path.join(BASE_DIR, "backend", "node", "node.exe")):
        if p and os.path.isfile(p):
            return p
    return shutil.which("node") or ""


# ---------------------------------------------------------------- DLL injection (Windows)
def inject(pid, dll_path):
    """Loads dll_path into the process pid (LoadLibraryW in a remote thread). Returns (ok, message)."""
    if not IS_WIN:
        return False, tr("windows_only")
    if not os.path.isfile(dll_path):
        return False, f"DLL missing: {dll_path}"
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    k32.VirtualAllocEx.restype = ctypes.c_void_p
    k32.VirtualAllocEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
    k32.WriteProcessMemory.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    k32.GetModuleHandleW.restype = ctypes.c_void_p
    k32.GetModuleHandleW.argtypes = [ctypes.c_wchar_p]
    k32.GetProcAddress.restype = ctypes.c_void_p
    k32.GetProcAddress.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    k32.CreateRemoteThread.restype = ctypes.c_void_p
    k32.CreateRemoteThread.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p]
    k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]

    PROCESS_ALL_ACCESS = 0x1F0FFF
    h = k32.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
    if not h:
        return False, f"process {pid} not reachable (error {ctypes.get_last_error()})"
    try:
        data = ctypes.create_unicode_buffer(os.path.abspath(dll_path))
        size = ctypes.sizeof(data)
        mem = k32.VirtualAllocEx(h, None, size, 0x3000, 0x04)  # MEM_COMMIT|MEM_RESERVE, PAGE_READWRITE
        if not mem:
            return False, f"no memory in process (error {ctypes.get_last_error()})"
        written = ctypes.c_size_t(0)
        if not k32.WriteProcessMemory(h, mem, data, size, ctypes.byref(written)):
            return False, f"write failed (error {ctypes.get_last_error()})"
        load_library = k32.GetProcAddress(k32.GetModuleHandleW("kernel32.dll"), b"LoadLibraryW")
        thread = k32.CreateRemoteThread(h, None, 0, load_library, mem, 0, None)
        if not thread:
            return False, f"remote thread failed (error {ctypes.get_last_error()})"
        k32.WaitForSingleObject(thread, 15000)
        k32.CloseHandle(thread)
        return True, "ok"
    finally:
        k32.CloseHandle(h)


# ---------------------------------------------------------------- Krypton service (unique player names)
def service_url(s):
    return (s.get("service_url") or SERVICE_URL).rstrip("/")


def svc(s, path, data=None, timeout=6):
    """Calls the Krypton service. Returns (json or None, error) - error: '' / 'offline' / 'limit' / 'no_service' / code."""
    base = service_url(s)
    if not base:
        return None, "no_service"
    req = urllib.request.Request(base + path, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"content-type": "application/json", "user-agent": f"KryptonLauncher/{APP_VERSION}"},
                                 method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace")), ""
    except urllib.error.HTTPError as e:
        try:
            j = json.loads(e.read().decode("utf-8", "replace"))
        except Exception:
            j = None
        if e.code in (429, 503) or (j and j.get("error") == "limit"):
            return j, "limit"
        return j, (j.get("error") if isinstance(j, dict) and j.get("error") else str(e.code))
    except Exception:
        return None, "offline"


def claim_name(s, name):
    j, err = svc(s, "/claim", {"name": name, "token": s.get("net_token", "")})
    if not err and j and j.get("ok"):
        return True, ""
    return False, err or "error"


# ---------------------------------------------------------------- friends (played over Radmin VPN)
RADMIN_URL = "https://www.radmin-vpn.com/"
STATUS_PORT = GAME_PORT + 1       # Krypton.dll answers here whether a friend can join right now


def radmin_installed():
    for base in (os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), os.environ.get("ProgramFiles", r"C:\Program Files")):
        if base and os.path.isdir(os.path.join(base, "Radmin VPN")):
            return True
    return False


def radmin_ip():
    """This PC's Radmin VPN address (Radmin uses 26.x.x.x), '' when Radmin isn't connected."""
    ips = []
    try:
        ips += socket.gethostbyname_ex(socket.gethostname())[2]
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.append(info[4][0])
    except Exception:
        pass
    return next((ip for ip in ips if ip.startswith("26.")), "")


IP_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")


def valid_ip(ip):
    m = IP_RE.match((ip or "").strip())
    return bool(m) and all(0 <= int(g) <= 255 for g in m.groups())


def friend_ip(s, name, reported=""):
    """The IP to join a friend: the one you saved, otherwise the Radmin IP his launcher reports."""
    return s.get("friend_ips", {}).get(name.lower(), "") or reported or ""


def write_friends_file(s):
    """Friends for the Alt+O window in Fortnite: %LOCALAPPDATA%\\TomsCustomLauncher\\friends.txt ("name<TAB>ip"),
    and krypton-friends.json for the backend (Fortnite's own friend list shows them, with "Join")."""
    try:
        os.makedirs(SNOW_DIR, exist_ok=True)
        with open(os.path.join(SNOW_DIR, "friends.txt"), "w", encoding="utf-8") as f:
            for fr in s.get("friends", []):
                f.write(f"{fr.get('name', '')}\t{friend_ip(s, fr.get('name', ''), fr.get('radmin', ''))}\n")
        out = []
        for fr in s.get("friends", []):
            act = fr.get("activity") or {}
            if isinstance(act, str):
                try:
                    act = json.loads(act)
                except ValueError:
                    act = {}
            name = fr.get("name", "")
            ip = friend_ip(s, name, fr.get("radmin", ""))
            if isinstance(act, dict) and act.get("server") and valid_ip(act["server"]):
                ip = act["server"]   # he plays on someone else's server: join that one
            out.append({"name": name, "online": bool(fr.get("online")), "ip": ip,
                        "state": act.get("state", "") if isinstance(act, dict) else "",
                        "version": act.get("version", "") if isinstance(act, dict) else ""})
        tmp = os.path.join(SNOW_DIR, "krypton-friends.json.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(out, f)
        os.replace(tmp, os.path.join(SNOW_DIR, "krypton-friends.json"))
    except OSError:
        pass


def read_client_state():
    """What KryptonClient says you're doing: {'state': 'lobby'|'match', 'creative': '1', 'remote': '0', 'server': ip}."""
    try:
        with open(os.path.join(SNOW_DIR, "client-state.txt"), "r", encoding="utf-8") as f:
            return dict(kv.split("=", 1) for kv in f.read().split() if "=" in kv)
    except Exception:
        return {}


def _me(s):
    return {"name": s.get("claimed_name", ""), "token": s.get("net_token", "")}


def friends_sync(s, activity, radmin):
    """Says "I'm online" (with what you're doing and your Radmin IP) and gets your friends and friend requests.
    Returns (json or None, error)."""
    if not s.get("claimed_name"):
        return None, "no_name"
    return svc(s, "/friends", dict(_me(s), activity=json.dumps(activity, separators=(",", ":")), radmin=radmin or ""))


def friend_request(s, to):
    return svc(s, "/friend/request", dict(_me(s), to=to))


def friend_respond(s, frm, accept):
    return svc(s, "/friend/respond", dict(_me(s), **{"from": frm, "accept": bool(accept)}))


def friend_remove(s, other):
    return svc(s, "/friend/remove", dict(_me(s), other=other))


# ---------------------------------------------------------------- creative mode (empty grid map)
CREATIVE_MIN, CREATIVE_MAX = 0.0, 30.40   # creative = the flat grid island (tested on 18.21)


def creative_supported(version):
    n = version_number(version)
    return CREATIVE_MIN < n <= CREATIVE_MAX and support_level(version) != "none"


# builds whose server needs a renderer (crash in Slate with -nullrhi)
SERVER_RHI_RANGES = ()   # none needed so far (28.01 crashed for another reason)


def write_server_settings(s, version):
    """Options for Krypton.dll: %LOCALAPPDATA%\\TomsCustomLauncher\\server-settings.txt """
    creative = bool(s.get("creative")) and creative_supported(version)
    try:
        os.makedirs(SNOW_DIR, exist_ok=True)
        with open(os.path.join(SNOW_DIR, "server-settings.txt"), "w") as f:
            f.write(f"creative={1 if creative else 0}\n")
    except OSError:
        pass
    return creative


# ---------------------------------------------------------------- cleanup
# every Fortnite process name the launcher starts (game, server, the paused helpers, crash reporter)
FORTNITE_EXES = {"fortniteclient-win64-shipping.exe", "fortnitelauncher.exe", "fortniteclient-win64-shipping_eac.exe",
                 "fortniteclient-win64-shipping_be.exe", "crashreportclient.exe"}


def _processes():
    """[(pid, exe name, full path)] of all running processes (Windows)."""
    out = []
    if not IS_WIN:
        return out
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32

    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                    ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", ctypes.c_wchar * 260)]
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == wintypes.HANDLE(-1).value:
        return out
    e = PE()
    e.dwSize = ctypes.sizeof(PE)
    ok = k32.Process32FirstW(snap, ctypes.byref(e))
    while ok:
        path = ""
        h = k32.OpenProcess(0x1000, False, e.th32ProcessID)   # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                path = buf.value
            k32.CloseHandle(h)
        out.append((e.th32ProcessID, e.szExeFile, path))
        ok = k32.Process32NextW(snap, ctypes.byref(e))
    k32.CloseHandle(snap)
    return out


def kill_fortnite(settings):
    """Force-closes every Fortnite process that runs from one of the launcher's builds (a normal Fortnite install is left alone)."""
    if not IS_WIN:
        return 0
    roots = [os.path.normcase(os.path.abspath(b["path"])) for b in settings.get("builds", []) if b.get("path")]
    if settings.get("selected"):
        roots.append(os.path.normcase(os.path.abspath(settings["selected"])))
    # the build folder is .../FortniteGame/Binaries/Win64 - also match the whole build (crash reporter lives higher up)
    roots += [os.path.normcase(os.path.abspath(os.path.join(r, "..", "..", ".."))) for r in list(roots)]
    killed = 0
    for pid, name, path in _processes():
        if name.lower() not in FORTNITE_EXES or not path:
            continue
        p = os.path.normcase(os.path.abspath(path))
        if not any(p.startswith(r + os.sep) for r in roots):
            continue
        h = ctypes.windll.kernel32.OpenProcess(0x0001, False, pid)   # PROCESS_TERMINATE
        if h:
            if ctypes.windll.kernel32.TerminateProcess(h, 1):
                killed += 1
            ctypes.windll.kernel32.CloseHandle(h)
    return killed


def fortnite_running(settings):
    """How many Fortnite game processes from the launcher's builds are running right now."""
    if not IS_WIN:
        return 0
    roots = [os.path.normcase(os.path.abspath(b["path"])) for b in settings.get("builds", []) if b.get("path")]
    if settings.get("selected"):
        roots.append(os.path.normcase(os.path.abspath(settings["selected"])))
    n = 0
    for pid, name, path in _processes():
        if name.lower() == EXE_NAME.lower() and path and any(os.path.normcase(os.path.abspath(path)).startswith(r + os.sep) for r in roots):
            n += 1
    return n


_instance_mutex = None


def single_instance():
    """True for the first launcher. A second start brings the open launcher to the front and returns False
    (two launchers meant two Fortnite pairs - closing one then killed the other)."""
    global _instance_mutex
    if not IS_WIN:
        return True
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    k32.CreateMutexW.restype = ctypes.c_void_p
    _instance_mutex = k32.CreateMutexW(None, False, "Local\\KryptonLauncherSingleInstance")
    if k32.GetLastError() != 183:   # ERROR_ALREADY_EXISTS
        return True
    hwnd = u32.FindWindowW(None, APP_NAME)
    if hwnd:
        u32.ShowWindow(hwnd, 9)      # SW_RESTORE
        u32.SetForegroundWindow(hwnd)
    return False


def hide_pid_windows(pid):
    """Hides the Fortnite game window of a process (the headless server must never show up as a 2nd Fortnite)."""
    if not IS_WIN:
        return 0
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    found = []
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        owner = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and u32.IsWindowVisible(hwnd):
            cls = ctypes.create_unicode_buffer(64)
            u32.GetClassNameW(hwnd, cls, 64)
            if cls.value == "UnrealWindow":   # only Fortnite's own window - the Krypton window lives in the same process
                found.append(hwnd)
        return True
    u32.EnumWindows(PROC(cb), 0)
    for h in found:
        u32.ShowWindow(h, 0)   # SW_HIDE
    return len(found)


def pid_has_window(pid):
    """True if the process has a visible top-level window."""
    if not IS_WIN:
        return True
    from ctypes import wintypes
    u32 = ctypes.windll.user32
    found = []
    PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _):
        owner = wintypes.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and u32.IsWindowVisible(hwnd):
            found.append(hwnd)
            return False
        return True
    u32.EnumWindows(PROC(cb), 0)
    return bool(found)


# ---------------------------------------------------------------- session
CREATE_SUSPENDED = 0x00000004
CREATE_NO_WINDOW = 0x08000000


# ---------- controllers on old versions: DS4Windows
# Older builds don't know PS5 controllers (DualSense / DualSense Edge). DS4Windows makes them look like an Xbox
# controller, which every version knows. It's started with old versions and closed again afterwards.
DS4_BELOW = 20.0
DS4_DOWNLOAD = "https://github.com/schmaldeo/DS4Windows/releases/latest"


def find_ds4windows(s):
    """Path of DS4Windows.exe: the one chosen before, else looked for in Downloads, Desktop, Program Files, AppData."""
    p = s.get("ds4_path", "")
    if p and os.path.isfile(p):
        return p
    home = os.path.expanduser("~")
    bases = [os.path.join(home, "Downloads"), os.path.join(home, "Desktop"), os.environ.get("ProgramFiles", ""),
             os.environ.get("LOCALAPPDATA", ""), os.environ.get("APPDATA", "")]
    for base in bases:
        if not base or not os.path.isdir(base):
            continue
        try:
            names = os.listdir(base)
        except OSError:
            continue
        for n in names:
            if "ds4windows" not in n.lower():
                continue
            d = os.path.join(base, n)
            if os.path.isfile(d) and n.lower() == "ds4windows.exe":
                return d
            if os.path.isdir(d):
                depth0 = d.rstrip(os.sep).count(os.sep)
                for root, dirs, files in os.walk(d):
                    if root.count(os.sep) - depth0 >= 3:
                        dirs[:] = []
                    for f in files:
                        if f.lower() == "ds4windows.exe":
                            return os.path.join(root, f)
    return ""


def ds4windows_running():
    return any(name.lower() == "ds4windows.exe" for _, name, _ in _processes())


DS4_PROFILE = "Krypton"   # the preset that works on old versions (files/ds4-krypton.xml): it acts as a PS4 controller


def install_ds4_profile(exe):
    """Copies the Krypton preset into DS4Windows' profile folder(s). True if it's there."""
    src = os.path.join(FILES_DIR, "ds4-krypton.xml")
    if not os.path.isfile(src):
        return False
    dirs = []
    appdata = os.path.join(os.environ.get("APPDATA", ""), "DS4Windows")
    if os.path.isdir(appdata):
        dirs.append(os.path.join(appdata, "Profiles"))
    portable = os.path.join(os.path.dirname(exe), "Profiles")
    if os.path.isdir(portable) or os.path.isfile(os.path.join(os.path.dirname(exe), "Profiles.xml")):
        dirs.append(portable)
    if not dirs:
        dirs.append(os.path.join(appdata, "Profiles"))
    ok = False
    for d in dirs:
        try:
            os.makedirs(d, exist_ok=True)
            shutil.copyfile(src, os.path.join(d, DS4_PROFILE + ".xml"))
            ok = True
        except OSError:
            pass
    return ok


def start_ds4windows_at_launch(s):
    """At every launcher start: the Krypton preset goes into DS4Windows' profiles (so it's always in its list).
    The preset is all it does now."""
    exe = find_ds4windows(s)
    if exe:
        install_ds4_profile(exe)
    return False   # DS4Windows itself is started with old versions only (the "start with the launcher" option is gone)


def ds4_use_profile(exe, delay=0.0):
    """Tells the running DS4Windows to use the Krypton preset for the first controller (for now only: your own
    profile comes back when DS4Windows restarts)."""
    def run():
        if delay:
            time.sleep(delay)
        try:
            subprocess.Popen([exe, "-command", f"LoadTempProfile.1.{DS4_PROFILE}"], cwd=os.path.dirname(exe))
        except OSError:
            pass
    threading.Thread(target=run, daemon=True).start()


class Session:
    """One play session: backend -> game server (headless) -> game. Callbacks run on worker threads."""

    def __init__(self, settings, on_log, on_state):
        self.s = settings
        self.log = on_log            # log(text, kind)  kind: info / ok / warn / error / game
        self.state = on_state        # state(step, status)  step: backend / server / game ; status: wait / run / ok / error / off
        self.procs = []              # everything we started (killed on stop)
        self.backend_proc = None
        self.stopping = False
        self.server_ready = False
        self.retries = 0             # automatic restarts after a failed sign-in
        self.restarting = False
        self.gen = 0                 # bumps on every (re)start so old reader threads go quiet

    # ---------- public
    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _start_ds4(self, version):
        """DS4Windows for old versions (if the option is on and it's there). Left alone if it already runs."""
        self.ds4_proc = None
        if not self.s.get("ds4", True) or version_number(version) >= DS4_BELOW:
            return
        exe = find_ds4windows(self.s)
        if not exe:
            return
        has_profile = install_ds4_profile(exe)
        if ds4windows_running():
            if has_profile:
                ds4_use_profile(exe)
            self.log(tr("ds4_running"), "info")
            return
        try:
            self.ds4_proc = subprocess.Popen([exe, "-m"], cwd=os.path.dirname(exe))
            if has_profile:
                ds4_use_profile(exe, delay=6.0)   # once it has found the controller
            self.log(tr("ds4_started"), "info")
        except OSError as e:
            self.ds4_proc = None
            self.log(tr("ds4_failed", e=e), "warn")

    def _stop_ds4(self):
        p = getattr(self, "ds4_proc", None)
        self.ds4_proc = None
        if p and p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass

    def stop(self):
        self.stopping = True
        self._stop_ds4()
        for p in reversed(self.procs):
            try:
                if p.poll() is None:
                    p.kill()
            except Exception:
                pass
        self.procs.clear()
        try:
            kill_fortnite(self.s)
        except Exception:
            pass
        for step in ("backend", "server", "game"):
            self.state(step, "off")
        self.log(tr("all_stopped"), "info")

    # ---------- steps
    def _run(self):
        try:
            win64 = self.s.get("selected", "")
            if not os.path.isfile(os.path.join(win64, EXE_NAME)):
                return self._fail("game", tr("no_valid_version"))
            version = next((b["version"] for b in self.s.get("builds", []) if b["path"] == win64), "") or detect_version(win64)[0]
            dlls = dll_paths(self.s, version)
            for key, label in (("server", tr("server_dll")), ("client", tr("client_dll")), ("auth", tr("auth_dll"))):
                if not dlls[key] or not os.path.isfile(dlls[key]):
                    if missing_shipped_dlls():
                        return self._fail("game", tr("av_removed_log"))
                    return self._fail("game", tr("dll_missing", what=label))
            if not self._start_backend():
                return
            if self.stopping:
                return
            if not getattr(self, "_watchdog_on", False):
                self._watchdog_on = True
                threading.Thread(target=self._backend_watchdog, daemon=True).start()
            self._win64, self._dlls = win64, dlls
            self._start_ds4(version)
            # builds whose server crashes without a renderer (28.01: Slate needs one) get a tiny real window instead
            self._server_rhi = any(lo <= version_number(version) <= hi for lo, hi in SERVER_RHI_RANGES)
            if write_server_settings(self.s, version):
                self.log(tr("creative_on"), "info")
            self._start_instance(win64, dlls, headless=True)
            if self.stopping:
                return
            self.s["build_style"] = "default"   # build styles were removed; undo any old ini change once
            msg = apply_build_style(self.s, version)
            if msg:
                self.log(msg, "info")
            self._start_instance(win64, dlls, headless=False)
        except Exception as e:
            self._fail("game", tr("unexpected", e=e))

    def _fail(self, step, msg):
        self.state(step, "error")
        self.log(msg, "error")

    def _start_backend(self):
        self.state("backend", "wait")
        if port_open(BACKEND_PORT):
            if backend_alive():
                self.state("backend", "ok")
                self.log(tr("backend_reused", p=BACKEND_PORT), "ok")
                return True
            # something holds the port but doesn't answer (old backend shutting down): wait for it to go away
            for _ in range(40):
                if self.stopping:
                    return False
                if not port_open(BACKEND_PORT):
                    break
                if backend_alive():
                    self.state("backend", "ok")
                    return True
                time.sleep(0.25)
        lawin, node = find_lawin(self.s), find_node(self.s)
        if not lawin:
            self._fail("backend", tr("lawin_missing"))
            return False
        if not node:
            self._fail("backend", tr("node_missing"))
            return False
        self.log(tr("backend_starting"), "info")
        try:
            prepare_locker(self.s, lawin)   # backend isn't running yet: the profile file can be changed safely
        except Exception as e:
            self.log(f"locker: {e}", "warn")
        p = subprocess.Popen([node, "index.js"], cwd=lawin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW if IS_WIN else 0)
        self.procs.append(p)
        self.backend_proc = p
        threading.Thread(target=self._pump, args=(p, "backend", None), daemon=True).start()
        # wait until it really answers HTTP, not just until the port opens
        for _ in range(120):
            if self.stopping:
                return False
            if port_open(BACKEND_PORT) and backend_alive(1.0):
                self.state("backend", "ok")
                self.log(tr("backend_ready"), "ok")
                return True
            if p.poll() is not None:
                break
            time.sleep(0.25)
        self._fail("backend", tr("backend_failed"))
        return False

    def _backend_watchdog(self):
        """Keeps the backend alive while the session runs (if it dies, the game hangs at 'Checking for updates')."""
        misses = 0
        while not self.stopping:
            time.sleep(2)
            if self.stopping or self.restarting:
                continue
            if port_open(BACKEND_PORT):
                misses = 0
                continue
            misses += 1
            if misses >= 2:
                misses = 0
                self.log(tr("backend_restart"), "warn")
                if self.backend_proc and self.backend_proc in self.procs:
                    self.procs.remove(self.backend_proc)
                self.backend_proc = None
                self._start_backend()

    def _auto_restart(self, why):
        """Sign-in failed (backend not reachable / stuck): restart server + game once or twice by itself."""
        if self.stopping or self.restarting:
            return
        if self.retries >= 2:
            self.log(tr("login_stuck_give_up"), "error")
            return
        self.retries += 1
        self.restarting = True
        self.gen += 1
        self.log(tr("login_retry", n=self.retries, why=why), "warn")
        for p in list(self.procs):
            if p is self.backend_proc:
                continue
            try:
                if p.poll() is None:
                    p.kill()
            except Exception:
                pass
            if p in self.procs:
                self.procs.remove(p)
        try:
            kill_fortnite(self.s)
        except Exception:
            pass
        self.server_ready = False
        time.sleep(3)
        self.restarting = False
        if not self.stopping:
            self._run()

    def _start_instance(self, win64, dlls, headless):
        step = "server" if headless else "game"
        self.state(step, "wait")
        env = dict(os.environ, OPENSSL_ia32cap="~0x20000000")
        flags = CREATE_SUSPENDED | (CREATE_NO_WINDOW if IS_WIN else 0)
        # the game checks that these are running - they are started paused and never do anything
        for helper in ("FortniteLauncher.exe", "FortniteClient-Win64-Shipping_EAC.exe"):
            path = os.path.join(win64, helper)
            if os.path.isfile(path):
                try:
                    self.procs.append(subprocess.Popen([path], cwd=win64, env=env, creationflags=flags if IS_WIN else 0,
                                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
                except Exception as e:
                    self.log(tr("helper_failed", h=helper, e=e), "warn")
        name = "Host" if headless else (self.s.get("username") or "Player")
        name = re.sub(r"[^A-Za-z0-9_\-]", "", name) or "Player"
        args = [os.path.join(win64, EXE_NAME),
                "-epicapp=Fortnite", "-epicenv=Prod", "-epiclocale=en-us", "-epicportal", "-skippatchcheck", "-nobe",
                "-fromfl=eac", f"-fltoken={FLTOKEN}", f"-caldera={CALDERA}",
                f"-AUTH_LOGIN={name}@tomslauncher.dev", "-AUTH_PASSWORD=Launcher", "-AUTH_TYPE=epic"]
        if headless:
            args += ["-nosplash", "-nosound"]
            if not getattr(self, "_server_rhi", False):
                args += ["-nullrhi"]
            else:
                args += ["-windowed", "-resx=320", "-resy=240", "-forceres", "-d3d11"]   # builds that crash without a renderer: a tiny window
        self.log(tr("server_starting") if headless else tr("game_starting"), "info")
        p = subprocess.Popen(args, cwd=win64, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                             creationflags=CREATE_NO_WINDOW if IS_WIN else 0)
        self.procs.append(p)
        ok, msg = inject(p.pid, dlls["auth"])
        self.log(tr("login_dll_ok") if ok else tr("login_dll_err", m=msg), "ok" if ok else "error")
        self.state(step, "run")
        after_login = dlls["server"] if headless else dlls["client"]
        p._krypton_gen = self.gen
        p._krypton_logged_in = False
        p._krypton_game = not headless
        threading.Thread(target=self._pump, args=(p, step, after_login), daemon=True).start()
        threading.Thread(target=self._login_timeout, args=(p, step), daemon=True).start()
        if not headless:
            threading.Thread(target=self._watch_window, args=(p,), daemon=True).start()
        else:
            threading.Thread(target=self._keep_server_hidden, args=(p,), daemon=True).start()

    def _keep_server_hidden(self, p):
        """Some PCs still open a window for the headless server - keep it hidden for the whole session."""
        t0 = time.time()
        while not self.stopping and p.poll() is None and getattr(p, "_krypton_gen", self.gen) == self.gen:
            try:
                hide_pid_windows(p.pid)
            except Exception:
                pass
            time.sleep(0.3 if time.time() - t0 < 120 else 2)

    def _login_timeout(self, p, step):
        """Restarts when the sign-in hangs (e.g. 'Checking for updates' forever)."""
        limit = 150
        t0 = time.time()
        while time.time() - t0 < limit:
            time.sleep(2)
            if self.stopping or p._krypton_gen != self.gen or p.poll() is not None or p._krypton_logged_in:
                return
        if not self.stopping and p._krypton_gen == self.gen and not p._krypton_logged_in and p.poll() is None:
            threading.Thread(target=self._auto_restart, args=(tr("why_timeout"),), daemon=True).start()

    def _watch_window(self, p):
        """When the Fortnite window is closed but the process hangs around, close everything."""
        seen = False
        gone_since = None
        while not self.stopping and p.poll() is None:
            time.sleep(2)
            if self.restarting or getattr(p, "_krypton_gen", self.gen) != self.gen:
                return
            has = pid_has_window(p.pid)
            if has:
                seen, gone_since = True, None
            elif seen:
                gone_since = gone_since or time.time()
                if time.time() - gone_since >= 4:
                    self.log(tr("game_closed"), "info")
                    self.stop()
                    return

    def _server_ended(self, p, code):
        """A Krypton server runs one match. When it ends (everyone left, or it crashed) while Fortnite is still open,
        a fresh one starts right away, so the next round (or a friend) can load in again."""
        game_open = any(q.poll() is None and getattr(q, "_krypton_game", False) for q in self.procs)
        now = time.time()
        self._server_restarts = [t for t in getattr(self, "_server_restarts", []) if now - t < 120]
        if not game_open or len(self._server_restarts) >= 4 or not getattr(self, "_win64", ""):
            self.state("server", "error")
            self.log(tr("server_ended", c=code), "error")
            return
        self._server_restarts.append(now)
        if p in self.procs:
            self.procs.remove(p)
        self.server_ready = False
        self.log(tr("server_next_round") if getattr(p, "_krypton_next_round", False) else tr("server_restart_crash"), "info")
        threading.Thread(target=self._start_instance, args=(self._win64, self._dlls, True), daemon=True).start()

    def _pump(self, p, step, after_login):
        """Reads the process output; injects after_login once the login is done; watches for the end."""
        injected = False
        try:
            for raw in iter(p.stdout.readline, b""):
                if self.stopping:
                    break
                line = raw.decode("utf-8", "replace").rstrip()
                if not line:
                    continue
                if step == "backend":
                    self.log("[Backend] " + line[:200], "game")
                    continue
                if step != "backend" and getattr(p, "_krypton_gen", self.gen) != self.gen:
                    break                       # this instance was replaced by an automatic restart
                if after_login and not injected and (LOGIN_DONE in line or (LOGIN_DONE_TAG in line and "ContinueLoggingIn" in line)):
                    injected = True
                    p._krypton_logged_in = True
                    time.sleep(0.5)
                    ok, msg = inject(p.pid, after_login)
                    if step == "server":
                        self.log(tr("server_dll_ok") if ok else tr("server_dll_err", m=msg), "ok" if ok else "error")
                        self.state("server", "ok" if ok else "error")
                    else:
                        self.log(tr("client_dll_ok") if ok else tr("client_dll_err", m=msg), "ok" if ok else "error")
                        self.state("game", "ok" if ok else "error")
                low = line.lower()
                if (after_login and not injected and f"port {BACKEND_PORT} failed" in low and not self.restarting):
                    # the game couldn't reach the backend while signing in -> it would hang; fix it right away
                    threading.Thread(target=self._auto_restart, args=(tr("why_backend"),), daemon=True).start()
                    break
                if step == "server" and not self.server_ready and "listening on port" in low:
                    self.server_ready = True
                    self.log(tr("server_waiting"), "ok")
                if step == "server" and "krypton_next_round" in low:
                    p._krypton_next_round = True
                if "fatal error" in low or "unhandled exception" in low:
                    self.log(f"[{'Server' if step == 'server' else 'Fortnite'}] {line[:220]}", "error")
        except Exception:
            pass
        if step != "backend" and (self.restarting or getattr(p, "_krypton_gen", self.gen) != self.gen):
            return
        if not self.stopping:
            code = p.poll()
            if step == "game":
                self.log(tr("game_closed"), "info")
                self.stop()
            elif step == "server":
                self._server_ended(p, code)
            elif step == "backend":
                self.state("backend", "error")
                self.log(tr("backend_ended"), "error")


# ---------------------------------------------------------------- auto update
def check_update(url, timeout=6):
    """Reads the update manifest. Returns (manifest or None, message).
    Manifest: {"version": "1.0.1", "notes": "...", "files": [{"path": "files/Krypton.dll", "url": "...", "sha256": "..."}]}"""
    if not url:
        return None, tr("no_update_url")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            m = json.loads(r.read().decode("utf-8"))
        return m, "ok"
    except Exception as e:
        return None, tr("update_check_failed", e=e)


def newer(remote, local=APP_VERSION):
    def t(v):
        return tuple(int(x) for x in re.findall(r"\d+", v)[:4])
    try:
        return t(remote) > t(local)
    except Exception:
        return False


def apply_update(manifest, progress=None):
    """Downloads every file, checks its SHA-256 and replaces it. Returns (ok, message)."""
    files = manifest.get("files", [])
    staged = []
    for i, f in enumerate(files):
        rel = f.get("path", "").replace("/", os.sep)
        if not rel or rel.startswith("..") or os.path.isabs(rel):
            return False, tr("bad_update_path", p=rel)
        target = os.path.join(BASE_DIR, rel)
        if progress:
            progress(i, len(files), rel)
        try:
            with urllib.request.urlopen(f["url"], timeout=30) as r:
                data = r.read()
        except Exception as e:
            return False, tr("download_failed", p=rel, e=e)
        if f.get("sha256") and hashlib.sha256(data).hexdigest().lower() != f["sha256"].lower():
            return False, tr("checksum_failed", p=rel)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target + ".new", "wb") as out:
            out.write(data)
        staged.append(target)
    for target in staged:
        try:
            if os.path.exists(target):
                os.replace(target, target + ".old")
            os.replace(target + ".new", target)
        except Exception as e:
            return False, tr("replace_failed", f=os.path.basename(target), e=e)
    return True, tr("updated_n", n=len(staged))
