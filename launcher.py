# Krypton Launcher - window (PySide6 / Qt)
# Calm desktop-app look: slate surfaces, one blue accent, clear hierarchy.
# Motion only where it explains something: page fade, sliding nav marker, progress while starting.
import json
import math
import os
import sys
import threading
import time

from PySide6.QtCore import (QUrl, QEasingCurve, QObject, QPoint, QPointF, QPropertyAnimation, QRect, QRectF, Qt, QTimer,
                            Signal)
from PySide6.QtGui import (QDesktopServices, QIntValidator, QColor, QFont, QFontMetrics, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog, QFrame, QGraphicsOpacityEffect, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
                               QScrollArea, QSlider, QStackedWidget, QVBoxLayout, QWidget, QCheckBox, QGraphicsDropShadowEffect,
                               QDialog, QColorDialog)

import core
import i18n
from i18n import tr

# ---------------- palette ----------------
BG = "#16181d"
CHROME = "#111317"
SURF = "#1d2027"
SURF2 = "#252932"
BORDER = "#2c313b"
TEXT = "#e6e8eb"
MUTED = "#8e95a1"
FAINT = "#5f6672"
DEFAULT_ACC = "#9b6bff"
ACC = DEFAULT_ACC
ACC_H = "#b48cff"
GOOD = "#3fb950"
WARN = "#d29922"
BAD = "#f85149"

def _mix(hex_a, hex_b, t):
    a, b = QColor(hex_a), QColor(hex_b)
    return QColor(int(a.red() + (b.red() - a.red()) * t), int(a.green() + (b.green() - a.green()) * t),
                  int(a.blue() + (b.blue() - a.blue()) * t)).name()


def set_accent(color):
    """Launcher accent color (settings > accent color). Everything that draws ACC/ACC_H picks it up."""
    global ACC, ACC_H
    c = QColor(color or DEFAULT_ACC)
    if not c.isValid():
        c = QColor(DEFAULT_ACC)
    ACC = c.name()
    ACC_H = _mix(ACC, "#ffffff", 0.25)


def make_qss():
    top, bottom, border = _mix(ACC, "#ffffff", 0.18), _mix(ACC, "#000000", 0.18), _mix(ACC, "#ffffff", 0.1)
    htop, hbottom = _mix(ACC, "#ffffff", 0.32), _mix(ACC, "#ffffff", 0.05)
    pressed, disabled = _mix(ACC, "#000000", 0.3), _mix(ACC, "#16181d", 0.75)
    return f"""
* {{ font-family: 'Segoe UI Variable Text', 'Segoe UI', sans-serif; font-size: 13px; color: {TEXT}; }}
QWidget#content {{ background: transparent; }}
QLabel#h1 {{ font-size: 22px; font-weight: 600; }}
QLabel#sub {{ color: {MUTED}; }}
QLabel#cap {{ color: {MUTED}; font-size: 11px; font-weight: 600; letter-spacing: 0.6px; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#faint {{ color: {FAINT}; font-size: 12px; }}
QLabel#cardTitle {{ font-size: 14px; font-weight: 600; }}
QLabel#version {{ font-size: 34px; font-weight: 600; }}
QFrame#card {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 rgba(44,50,64,0.62), stop:1 rgba(28,32,42,0.55));
               border: 1px solid rgba(255,255,255,0.07); border-top-color: rgba(255,255,255,0.15); border-radius: 12px; }}
QFrame#sep {{ background: {BORDER}; max-height: 1px; min-height: 1px; border: none; }}
QPushButton {{ background: {SURF2}; border: 1px solid {BORDER}; border-radius: 6px; padding: 7px 14px; font-weight: 600; }}
QPushButton:hover {{ background: #2d323c; border-color: #3a404c; }}
QPushButton:pressed {{ background: #22262e; }}
QPushButton:disabled {{ color: {FAINT}; background: {SURF}; border-color: {BORDER}; }}
QPushButton#primary {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {top}, stop:1 {bottom}); border: 1px solid {border}; color: #ffffff; }}
QPushButton#primary:hover {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {htop}, stop:1 {hbottom}); border-color: {htop}; }}
QPushButton#primary:pressed {{ background: {pressed}; }}
QPushButton#primary:disabled {{ background: {disabled}; border-color: {disabled}; color: #7f8aa3; }}
QPushButton#danger {{ background: transparent; border: 1px solid {BAD}; color: {BAD}; }}
QPushButton#danger:hover {{ background: rgba(248,81,73,0.12); }}
QPushButton#link {{ background: transparent; border: none; color: {MUTED}; padding: 4px 6px; font-weight: 500; }}
QPushButton#link:hover {{ color: {TEXT}; }}
QPushButton#linkDanger {{ background: transparent; border: none; color: {MUTED}; padding: 4px 6px; font-weight: 500; }}
QPushButton#linkDanger:hover {{ color: {BAD}; }}
QLineEdit, QComboBox {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 6px; padding: 7px 10px; selection-background-color: {ACC}; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {ACC}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{ background: {SURF2}; border: 1px solid {BORDER}; selection-background-color: {ACC}; outline: none; }}
QCheckBox {{ color: {MUTED}; spacing: 8px; }}
QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACC}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: #ffffff; border: 3px solid {ACC}; width: 10px; height: 10px; margin: -6px 0; border-radius: 8px; }}
QSlider::sub-page:horizontal:disabled {{ background: {FAINT}; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid {BORDER}; border-radius: 4px; background: {BG}; }}
QCheckBox::indicator:hover {{ border-color: #4a5160; }}
QCheckBox::indicator:checked {{ background: {ACC}; border-color: {ACC_H}; }}
QCheckBox:hover {{ color: {TEXT}; }}
QListWidget {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 6px; padding: 6px;
              font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 12px; color: {MUTED}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #343a45; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #424a57; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QToolTip {{ background: {SURF2}; color: {TEXT}; border: 1px solid {BORDER}; padding: 5px 7px; }}
QMessageBox {{ background: {SURF}; }}
"""

SUPPORT_COLORS = {"full": GOOD, "partial": WARN, "none": BAD}


def sup_text(level):
    return tr("sup_" + level)


def sup_note(level):
    return tr("sup_" + level + "_note")


def season_name(version):
    """'Chapter 5 Season 1' for 28.01 ('' if unknown)."""
    n = core.version_number(version)
    for name, lo, hi in SEASONS:
        a = core.version_number(lo)
        if a <= n <= core.version_number(hi) + 0.009:
            return name.replace(" · ", " ")
    return ""


def version_html(version, big=15):
    """version with its season small and grey in brackets"""
    sn = season_name(version)
    small = max(10, big // 2 + 4)
    return version + (f' <span style="font-size:{small}px; color:{MUTED}; font-weight:400;">({sn})</span>' if sn else "")


def build_features(version):
    """the things that differ from version to version (shown in the build's info box)"""
    n = core.version_number(version)
    f = []
    if core.creative_supported(version):
        f.append(tr("feat_creative"))
    f.append(tr("feat_eor_game") if n >= 10.3 else tr("feat_eor_krypton"))
    f.append(tr("feat_ror_game") if n >= 24.3 else tr("feat_ror_krypton"))
    if core.build_style_supported(version):
        # Epic took the bubble look out in 16.10 - from then on only mobile builds work
        f.append(tr("feat_style") if n < 16.1 else tr("feat_mobile"))
    return f


class CleanDialog(QDialog):
    """Every popup: no title bar, no X, can't be moved, Esc does nothing, and the launcher behind it
    can't be used while it's open - it only closes through its own buttons."""

    def __init__(self, parent, width=None):
        super().__init__(parent)
        self.setWindowTitle(core.APP_NAME)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setWindowModality(Qt.ApplicationModal)
        self.setModal(True)
        if width:
            self.setFixedWidth(width)
        self.setStyleSheet(f"QDialog {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 10px; }}")

    def reject(self):
        pass   # Esc / Alt+F4 don't close it - only the buttons do

    def close_no(self):
        QDialog.reject(self)

    def showEvent(self, e):
        super().showEvent(e)
        w = self.parentWidget().window() if self.parentWidget() else None
        self.adjustSize()
        if w and w.isVisible() and w.width() > 300:
            g = w.frameGeometry()
        else:   # launcher not on screen yet: middle of the screen
            g = QApplication.primaryScreen().availableGeometry()
        self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)
        self.raise_()
        self.activateWindow()


def _clean_box(parent, text, buttons):
    """buttons: list of (label, result, primary). Returns the clicked result."""
    d = CleanDialog(parent, 420)
    v = QVBoxLayout(d)
    v.setContentsMargins(26, 22, 26, 22)
    v.setSpacing(14)
    v.addWidget(lbl(text, "muted", wrap=True))
    row = QHBoxLayout()
    row.addStretch()
    res = {"r": buttons[-1][1]}
    for label, r, primary in buttons:
        def make(r=r):
            return lambda: (res.__setitem__("r", r), QDialog.accept(d))
        row.addWidget(btn(label, "primary" if primary else None, make()))
    v.addLayout(row)
    d.exec()
    return res["r"]


def ask(parent, text):
    return _clean_box(parent, text, [(tr("no"), False, False), (tr("yes"), True, True)])


def inform(parent, text):
    _clean_box(parent, text, [(tr("ok"), True, True)])


class BuildInfoDialog(CleanDialog):
    def __init__(self, parent, version, title=None):
        super().__init__(parent)
        self.setWindowTitle(core.APP_NAME)
        self.setModal(True)
        self.setFixedWidth(400)
        v = QVBoxLayout(self)
        v.setContentsMargins(26, 22, 26, 22)
        v.setSpacing(10)
        t = lbl(title if title else version_html(version, 20), "h1")
        t.setTextFormat(Qt.RichText)
        v.addWidget(t)
        lvl = core.support_level(version)
        v.addWidget(Chip(sup_text(lvl), SUPPORT_COLORS[lvl]), 0, Qt.AlignLeft)
        v.addWidget(lbl(sup_note(lvl), "muted", wrap=True))
        v.addSpacing(4)
        v.addWidget(lbl(tr("info_features").upper(), "cap"))
        for line in build_features(version):
            v.addWidget(lbl("·  " + line, None, wrap=True))
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(btn(tr("ok"), "primary", self.accept))
        v.addSpacing(6)
        v.addLayout(row)


def info_button(parent, version, title=None):
    """small round "i" that opens the build's info box"""
    b = QPushButton("i")
    b.setCursor(Qt.PointingHandCursor)
    b.setFixedSize(22, 22)
    b.setToolTip(tr("info_tip"))
    b.setStyleSheet(f"QPushButton {{ border-radius: 11px; border: 1px solid {BORDER}; background: {SURF2}; color: {MUTED}; "
                    f"font-size: 12px; font-weight: 700; padding: 0; }} QPushButton:hover {{ color: {TEXT}; border-color: {MUTED}; }}")
    b.clicked.connect(lambda: BuildInfoDialog(parent.window(), version, title).exec())
    return b


def lbl(text, obj=None, wrap=False):
    l = QLabel(text)
    if obj:
        l.setObjectName(obj)
    l.setWordWrap(wrap)
    return l


def card():
    f = QFrame()
    f.setObjectName("card")
    return f


def sep():
    f = QFrame()
    f.setObjectName("sep")
    return f


def btn(text, obj=None, cb=None):
    b = QPushButton(text)
    if obj:
        b.setObjectName(obj)
    b.setCursor(Qt.PointingHandCursor)
    if cb:
        b.clicked.connect(cb)
    return b


class Chip(QLabel):
    """Small coloured status pill."""

    def __init__(self, text="", color=MUTED):
        super().__init__()
        self.setFixedHeight(20)
        self.setSizePolicy(self.sizePolicy().horizontalPolicy(), self.sizePolicy().verticalPolicy())
        self.setAlignment(Qt.AlignCenter)
        self.set(text, color)

    def set(self, text, color):
        self.setText(text)
        c = QColor(color)
        self.setStyleSheet(f"color:{color}; background: rgba({c.red()},{c.green()},{c.blue()},0.13); "
                           f"border-radius: 9px; padding: 2px 9px; font-size: 11px; font-weight: 600;")


class Combo(QComboBox):
    """Combo box with a drawn chevron (the style sheet removes the native arrow)."""

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(MUTED), 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        x, y = self.width() - 16, self.height() / 2
        p.drawPolyline([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)])


class Bridge(QObject):
    log = Signal(str, str)
    state = Signal(str, str)
    scanned = Signal(list)
    scan_progress = Signal(str)
    added = Signal(object, str)
    update_found = Signal(object, str)
    update_done = Signal(bool, str)
    net = Signal(str, object)          # kind, data  (claim / beat / stats / upnp)
    restored = Signal(object, object)  # restored, failed


# ---------------- icons (drawn, so they stay sharp at every scale) ----------------
def draw_icon(p, kind, r, color):
    """Line icons, drawn so they stay sharp at every scale (20x20 box)."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    col = QColor(color)
    pen = QPen(col, 1.7)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    c = QPointF(r.center())
    x, y = c.x(), c.y()
    soft = QColor(col)
    soft.setAlpha(55)
    if kind == "play":
        # rounded play triangle inside a circle
        p.drawEllipse(c, 8, 8)
        tri = QPainterPath()
        tri.moveTo(x - 2.2, y - 3.6)
        tri.lineTo(x + 3.8, y)
        tri.lineTo(x - 2.2, y + 3.6)
        tri.closeSubpath()
        p.setBrush(col)
        p.drawPath(tri)
    elif kind == "library":
        # stack of game cards
        p.setBrush(soft)
        p.drawRoundedRect(QRectF(x - 4, y - 8, 11, 13), 2.2, 2.2)
        p.setBrush(QColor(CHROME))
        p.drawRoundedRect(QRectF(x - 7.5, y - 4.5, 11, 13), 2.2, 2.2)
        p.drawLine(QPointF(x - 5, y + 4.5), QPointF(x + 1, y + 4.5))
    elif kind == "builds":
        # layered seasons
        top = QPainterPath()
        top.moveTo(x, y - 8)
        top.lineTo(x + 8, y - 4)
        top.lineTo(x, y)
        top.lineTo(x - 8, y - 4)
        top.closeSubpath()
        p.setBrush(soft)
        p.drawPath(top)
        p.setBrush(Qt.NoBrush)
        for dy in (0, 4):
            path = QPainterPath()
            path.moveTo(x - 8, y + dy)
            path.lineTo(x, y + 4 + dy)
            path.lineTo(x + 8, y + dy)
            p.drawPath(path)
    elif kind == "friends":
        # two people, the front one with an online dot
        p.drawEllipse(QPointF(x - 3, y - 3.5), 3.2, 3.2)
        body = QPainterPath()
        body.moveTo(x - 9, y + 8)
        body.cubicTo(x - 9, y + 1.5, x + 3, y + 1.5, x + 3, y + 8)
        p.drawPath(body)
        p.drawEllipse(QPointF(x + 4.5, y - 5), 2.6, 2.6)
        back = QPainterPath()
        back.moveTo(x + 4.5, y - 0.5)
        back.cubicTo(x + 7.5, y - 0.5, x + 9.5, y + 2, x + 9.5, y + 5)
        p.drawPath(back)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(GOOD))
        p.drawEllipse(QPointF(x + 7.5, y + 7), 2.3, 2.3)
    elif kind == "settings":
        # gear: 8 rounded teeth + hub
        gear = QPainterPath()
        n = 8
        for k in range(n * 2):
            a = math.pi * k / n - math.pi / 2
            rad = 8.2 if k % 2 == 0 else 6.2
            for da in (-0.17, 0.17):
                pt = QPointF(x + rad * math.cos(a + da), y + rad * math.sin(a + da))
                gear.moveTo(pt) if (k == 0 and da < 0) else gear.lineTo(pt)
        gear.closeSubpath()
        p.drawPath(gear)
        p.drawEllipse(c, 2.6, 2.6)
    elif kind == "log":
        # document with lines and folded corner
        doc = QPainterPath()
        doc.moveTo(x - 6, y - 8)
        doc.lineTo(x + 2.5, y - 8)
        doc.lineTo(x + 6.5, y - 4)
        doc.lineTo(x + 6.5, y + 8)
        doc.lineTo(x - 6, y + 8)
        doc.closeSubpath()
        p.drawPath(doc)
        p.drawLine(QPointF(x + 2.5, y - 8), QPointF(x + 2.5, y - 4))
        p.drawLine(QPointF(x + 2.5, y - 4), QPointF(x + 6.5, y - 4))
        for i, w in enumerate((8, 6, 8)):
            yy = y - 1 + i * 3.2
            p.drawLine(QPointF(x - 3.2, yy), QPointF(x - 3.2 + w, yy))
    p.restore()


# ---------------- custom title bar ----------------
class TitleBar(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.hover = -1
        self.setFixedHeight(36)
        self.setMouseTracking(True)

    def btn_rects(self):
        w, r = 46, self.width()
        return [QRect(r - 3 * w, 0, w, self.height()), QRect(r - 2 * w, 0, w, self.height()), QRect(r - w, 0, w, self.height())]

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(CHROME))
        # app mark: the Krypton icon, scaled once to the exact screen pixels (sharp on every display scale)
        size = 24
        x0, y0 = 10, (self.height() - size) // 2
        dpr = self.devicePixelRatioF()
        if getattr(self, "_logo_dpr", None) != dpr:
            self._logo_dpr = dpr
            src = QPixmap(os.path.join(core.FILES_DIR, "krypton.png"))
            px = round(size * dpr)
            self._logo = src.scaled(px, px, Qt.KeepAspectRatio, Qt.SmoothTransformation) if not src.isNull() else src
            self._logo.setDevicePixelRatio(dpr)
        if not self._logo.isNull():
            p.drawPixmap(x0, y0, self._logo)
        f = QFont(self.font())
        f.setPixelSize(12)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(TEXT))
        p.drawText(QRect(44, 0, 400, self.height()), Qt.AlignVCenter, core.APP_NAME)
        # window buttons (drawn on half pixels so the lines stay sharp)
        for i, r in enumerate(self.btn_rects()):
            if i == self.hover:
                p.fillRect(r, QColor("#c42b1c" if i == 2 else "#23262d"))
            cxf = r.x() + r.width() / 2.0
            cyf = r.y() + r.height() / 2.0
            pen = QPen(QColor("#ffffff" if i == self.hover else "#c9cdd4"), 1.1)
            pen.setCapStyle(Qt.FlatCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            s5 = 5.0
            if i == 0:
                p.drawLine(QPointF(cxf - s5, cyf + 0.5), QPointF(cxf + s5, cyf + 0.5))
            elif i == 1:
                if self.win.isMaximized():
                    p.drawRect(QRectF(cxf - 2.5, cyf - 4.5, 7, 7))
                    p.fillRect(QRectF(cxf - 4.5, cyf - 2.5, 7, 7), QColor("#23262d" if i == self.hover else CHROME))
                    p.drawRect(QRectF(cxf - 4.5, cyf - 2.5, 7, 7))
                else:
                    p.drawRect(QRectF(cxf - 4.5, cyf - 4.5, 9, 9))
            else:
                p.drawLine(QPointF(cxf - s5, cyf - s5), QPointF(cxf + s5, cyf + s5))
                p.drawLine(QPointF(cxf - s5, cyf + s5), QPointF(cxf + s5, cyf - s5))
        p.setPen(QColor(BORDER))
        p.drawLine(0, self.height() - 1, self.width(), self.height() - 1)

    def _hit(self, pos):
        for i, r in enumerate(self.btn_rects()):
            if r.contains(pos):
                return i
        return -1

    def mouseMoveEvent(self, e):
        h = self._hit(e.position().toPoint())
        if h != self.hover:
            self.hover = h
            self.update()

    def leaveEvent(self, _):
        self.hover = -1
        self.update()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        i = self._hit(e.position().toPoint())
        if i == 0:
            self.win.showMinimized()
        elif i == 1:
            self.win.showNormal() if self.win.isMaximized() else self.win.showMaximized()
        elif i == 2:
            self.win.close()
        elif self.win.windowHandle():
            self.win.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, e):
        if self._hit(e.position().toPoint()) < 0:
            self.win.showNormal() if self.win.isMaximized() else self.win.showMaximized()


# ---------------- sidebar ----------------
class GlassBackground(QWidget):
    """Window background: dark base with soft coloured glows - the translucent cards on top read as frosted glass."""

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(BG))
        for cx, cy, rad, color, alpha in ((w * 0.86, h * 0.08, max(w, h) * 0.55, ACC, 46),
                                          (w * 0.05, h * 0.95, max(w, h) * 0.50, "#c77efb", 26),
                                          (w * 0.45, h * 0.55, max(w, h) * 0.35, "#5b3cff", 16)):
            g = QRadialGradient(QPointF(cx, cy), rad)
            c = QColor(color)
            c.setAlpha(alpha)
            g.setColorAt(0, c)
            c.setAlpha(0)
            g.setColorAt(1, c)
            p.fillRect(self.rect(), g)


class Sidebar(QWidget):
    clicked = Signal(int)
    ITEMS = [("play", "nav_play"), ("library", "nav_library"), ("builds", "nav_builds"), ("friends", "nav_friends"),
             ("settings", "nav_settings"), ("log", "nav_log")]

    def __init__(self):
        super().__init__()
        self.setFixedWidth(208)
        self.active = 0
        self.hover = -1
        self.marker_y = 0.0
        self.setMouseTracking(True)
        self.timer = QTimer(self, timeout=self._step)
        self.footer = ""
        self.badge = 0          # open friend requests (shown on "Friends")

    def item_rect(self, i):
        return QRect(10, 16 + i * 40, self.width() - 20, 36)

    def set_active(self, i, animate=True):
        self.active = i
        if not animate:
            self.marker_y = self.item_rect(i).y()
            self.update()
        else:
            self.timer.start(12)

    def _step(self):
        target = self.item_rect(self.active).y()
        self.marker_y += (target - self.marker_y) * 0.28
        if abs(target - self.marker_y) < 0.5:
            self.marker_y = target
            self.timer.stop()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        bgg = QLinearGradient(QPointF(0, 0), QPointF(0, self.height()))
        bgg.setColorAt(0, QColor("#13161c"))
        bgg.setColorAt(1, QColor("#0f1115"))
        p.fillRect(self.rect(), bgg)
        glow = QRadialGradient(QPointF(0, 0), self.width() * 1.4)
        gc = QColor(ACC)
        gc.setAlpha(22)
        glow.setColorAt(0, gc)
        gc.setAlpha(0)
        glow.setColorAt(1, gc)
        p.fillRect(self.rect(), glow)
        p.setPen(QColor(255, 255, 255, 14))
        p.drawLine(self.width() - 1, 0, self.width() - 1, self.height())
        # active background + marker (slides between items)
        r0 = self.item_rect(self.active)
        ar = QRectF(r0.x(), self.marker_y, r0.width(), r0.height())
        ag = QLinearGradient(ar.topLeft(), ar.topRight())
        a1, a2 = QColor(ACC), QColor(ACC)
        a1.setAlpha(46)
        a2.setAlpha(8)
        ag.setColorAt(0, a1)
        ag.setColorAt(1, a2)
        p.setPen(QPen(QColor(255, 255, 255, 18), 1))
        p.setBrush(ag)
        p.drawRoundedRect(ar, 8, 8)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ACC))
        p.drawRoundedRect(QRectF(ar.x(), ar.y() + 9, 3, ar.height() - 18), 1.5, 1.5)
        f = QFont(self.font())
        f.setPixelSize(13)
        for i, (icon, key) in enumerate(self.ITEMS):
            r = self.item_rect(i)
            on = i == self.active
            if i == self.hover and not on:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 10))
                p.drawRoundedRect(QRectF(r), 8, 8)
            col = TEXT if on or i == self.hover else MUTED
            draw_icon(p, icon, QRect(r.x() + 12, r.y(), 20, r.height()), ACC if on else col)
            f.setWeight(QFont.DemiBold if on else QFont.Normal)
            p.setFont(f)
            p.setPen(QColor(col))
            p.drawText(QRect(r.x() + 42, r.y(), r.width() - 42, r.height()), Qt.AlignVCenter, tr(key))
            if icon == "friends" and self.badge:
                # open friend requests
                bf = QFont(f)
                bf.setPixelSize(11)
                bf.setWeight(QFont.DemiBold)
                p.setFont(bf)
                br = QRectF(r.right() - 30, r.center().y() - 9, 20, 18)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(ACC))
                p.drawRoundedRect(br, 9, 9)
                p.setPen(QColor("#ffffff"))
                p.drawText(br, Qt.AlignCenter, str(min(self.badge, 9)))
        # footer
        f.setPixelSize(11)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor(FAINT))
        p.drawText(QRect(20, self.height() - 52, self.width() - 30, 20), Qt.AlignVCenter, self.footer)
        p.drawText(QRect(20, self.height() - 32, self.width() - 30, 20), Qt.AlignVCenter, f"v{core.APP_VERSION} · {tr('singleplayer')}")

    def _hit(self, pos):
        for i in range(len(self.ITEMS)):
            if self.item_rect(i).contains(pos):
                return i
        return -1

    def mouseMoveEvent(self, e):
        h = self._hit(e.position().toPoint())
        if h != self.hover:
            self.hover = h
            self.setCursor(Qt.PointingHandCursor if h >= 0 else Qt.ArrowCursor)
            self.update()

    def leaveEvent(self, _):
        self.hover = -1
        self.update()

    def mousePressEvent(self, e):
        i = self._hit(e.position().toPoint())
        if i >= 0:
            self.clicked.emit(i)


# ---------------- thin indeterminate progress line (only while starting) ----------------
class BusyLine(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(2)
        self.t = 0.0
        self.on = False
        self.timer = QTimer(self, timeout=self._tick)

    def set_on(self, on):
        if on == self.on:
            return
        self.on = on
        self.timer.start(16) if on else self.timer.stop()
        self.update()

    def _tick(self):
        self.t = (self.t + 0.012) % 1.0
        self.update()

    def paintEvent(self, _):
        if not self.on:
            return
        p = QPainter(self)
        w = self.width()
        seg = w * 0.3
        x = -seg + (w + seg) * self.t
        p.fillRect(QRectF(x, 0, seg, 2), QColor(ACC))


# ---------------- status row with a dot (pulses only while that step is starting) ----------------
class StepRow(QWidget):
    COLORS = {"off": FAINT, "wait": WARN, "run": WARN, "ok": GOOD, "error": BAD}

    def __init__(self, title, desc=""):
        super().__init__()
        self.status = "off"
        self.t0 = time.time()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 8, 0, 8)
        h.setSpacing(12)
        self.dot = QWidget()
        self.dot.setFixedSize(12, 12)
        self.dot.paintEvent = self._paint_dot
        h.addWidget(self.dot, 0, Qt.AlignVCenter)
        txt = QVBoxLayout()
        txt.setSpacing(1)
        txt.addWidget(lbl(title))
        if desc:
            txt.addWidget(lbl(desc, "faint"))
        h.addLayout(txt, 1)
        self.chip = Chip(tr("st_off"), FAINT)
        h.addWidget(self.chip, 0, Qt.AlignVCenter)
        self.pulse = QTimer(self, timeout=self.dot.update)

    def set(self, status):
        self.status = status
        self.chip.set(tr("st_" + status) if status in ("off", "wait", "run", "ok", "error") else status, self.COLORS.get(status, FAINT))
        self.pulse.start(40) if status in ("wait", "run") else self.pulse.stop()
        self.dot.update()

    def _paint_dot(self, _):
        p = QPainter(self.dot)
        p.setRenderHint(QPainter.Antialiasing)
        c = QColor(self.COLORS.get(self.status, FAINT))
        if self.status in ("wait", "run"):
            import math
            a = 0.5 + 0.5 * math.sin((time.time() - self.t0) * 5)
            halo = QColor(c)
            halo.setAlpha(int(80 * a))
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QRectF(0, 0, 12, 12))
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QRectF(3, 3, 6, 6))


# ---------------- drop area ----------------
class DropArea(QWidget):
    def __init__(self, on_folder):
        super().__init__()
        self.on_folder = on_folder
        self.hover = False
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(74)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setBrush(QColor(155, 107, 255, 22) if self.hover else QColor(SURF))
        pen = QPen(QColor(ACC if self.hover else "#3a404c"), 1, Qt.DashLine)
        pen.setDashPattern([4, 3])
        p.setPen(pen)
        p.drawRoundedRect(r, 8, 8)
        f = QFont(self.font())
        f.setPixelSize(13)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(TEXT))
        p.drawText(self.rect().adjusted(0, -10, 0, 0), Qt.AlignCenter, tr("drop_here"))
        f.setPixelSize(12)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor(MUTED))
        p.drawText(self.rect().adjusted(0, 22, 0, 0), Qt.AlignCenter, tr("drop_sub"))

    def mousePressEvent(self, _):
        d = QFileDialog.getExistingDirectory(self, tr("pick_folder"))
        if d:
            self.on_folder(d)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self.hover = True
            self.update()

    def dragLeaveEvent(self, _):
        self.hover = False
        self.update()

    def dropEvent(self, e):
        self.hover = False
        self.update()
        for u in e.mimeData().urls():
            path = u.toLocalFile()
            if os.path.isfile(path):
                path = os.path.dirname(path)
            if path:
                self.on_folder(path)


# ---------------- pages ----------------
class HotkeyButton(QPushButton):
    """Shows a key combination; click it, then press the new combination (Esc cancels)."""
    changed = Signal(int, int)   # Windows virtual-key code, modifiers (1 Alt, 2 Ctrl, 4 Shift)

    def __init__(self, vk, mods):
        super().__init__()
        self.vk, self.mods, self.waiting = vk, mods, False
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(self._start)
        self._show()

    @staticmethod
    def combo_text(vk, mods):
        names = {0x20: "Space", 0x09: "Tab", 0x0D: "Enter", 0x2D: "Insert", 0x2E: "Delete", 0x24: "Home", 0x23: "End",
                 0x21: "Page Up", 0x22: "Page Down", 0xC0: "`", 0xBA: ";", 0xBB: "=", 0xBC: ",", 0xBD: "-", 0xBE: ".", 0xBF: "/",
                 0xDB: "[", 0xDC: "\\", 0xDD: "]", 0xDE: "'"}
        if 0x70 <= vk <= 0x87:
            key = f"F{vk - 0x6F}"
        elif 0x30 <= vk <= 0x5A:
            key = chr(vk)
        elif 0x60 <= vk <= 0x69:
            key = f"Num {vk - 0x60}"
        else:
            key = names.get(vk, f"Key {vk}")
        parts = (["Ctrl"] if mods & 2 else []) + (["Alt"] if mods & 1 else []) + (["Shift"] if mods & 4 else [])
        return "+".join(parts + [key])

    def _show(self):
        self.setText(tr("joinkey_press") if self.waiting else self.combo_text(self.vk, self.mods))

    def set_combo(self, vk, mods, emit=False):
        self.vk, self.mods, self.waiting = vk, mods, False
        self._show()
        if emit:
            self.changed.emit(vk, mods)

    def _start(self):
        self.waiting = True
        self._show()
        self.setFocus()
        self.grabKeyboard()

    def keyPressEvent(self, e):
        if not self.waiting:
            return super().keyPressEvent(e)
        if e.key() in (Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta, Qt.Key_AltGr):
            return   # wait for the real key
        self.releaseKeyboard()
        if e.key() == Qt.Key_Escape:
            self.waiting = False
            return self._show()
        vk = e.nativeVirtualKey()
        m = e.modifiers()
        mods = (1 if m & Qt.AltModifier else 0) | (2 if m & Qt.ControlModifier else 0) | (4 if m & Qt.ShiftModifier else 0)
        if not vk:
            self.waiting = False
            return self._show()
        self.set_combo(vk, mods, emit=True)

    def focusOutEvent(self, e):
        if self.waiting:
            self.releaseKeyboard()
            self.waiting = False
            self._show()
        super().focusOutEvent(e)



class Page(QWidget):
    def __init__(self, title, subtitle, scroll=True):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QWidget()
        self.v = QVBoxLayout(inner)
        self.v.setContentsMargins(32, 26, 32, 28)
        self.v.setSpacing(16)
        self.head = QHBoxLayout()
        tv = QVBoxLayout()
        tv.setSpacing(4)
        tv.addWidget(lbl(title, "h1"))
        if subtitle:
            tv.addWidget(lbl(subtitle, "sub", wrap=True))
        self.head.addLayout(tv, 1)
        self.v.addLayout(self.head)
        self.v.addSpacing(4)
        if scroll:
            sa = QScrollArea()
            sa.setWidgetResizable(True)
            sa.setWidget(inner)
            outer.addWidget(sa)
        else:
            outer.addWidget(inner)


class PlayPage(Page):
    def __init__(self, app):
        super().__init__(tr("play_title"), tr("play_sub"))
        self.app = app

        hero = card()
        hl = QVBoxLayout(hero)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        self.busy = BusyLine()
        hl.addWidget(self.busy)
        body = QHBoxLayout()
        body.setContentsMargins(24, 20, 24, 22)
        body.setSpacing(24)
        left = QVBoxLayout()
        left.setSpacing(4)
        left.addWidget(lbl(tr("selected_version"), "cap"))
        vrow = QHBoxLayout()
        vrow.setSpacing(12)
        self.version = lbl("—", "version")
        vrow.addWidget(self.version)
        self.version.setTextFormat(Qt.RichText)
        self.info_slot = QHBoxLayout()
        self.info_slot.setContentsMargins(0, 0, 0, 0)
        vrow.addLayout(self.info_slot)
        self.style_chip = Chip()
        vrow.addWidget(self.style_chip, 0, Qt.AlignVCenter)
        vrow.addStretch()
        left.addLayout(vrow)
        self.meta = lbl("", "faint", wrap=True)
        left.addWidget(self.meta)
        left.addSpacing(6)
        self.note = lbl("", "muted", wrap=True)
        left.addWidget(self.note)
        left.addSpacing(8)
        self.creative = QCheckBox(tr("creative_box"))
        self.creative.setCursor(Qt.PointingHandCursor)
        self.creative.toggled.connect(lambda on: app.set("creative", bool(on)))
        left.addWidget(self.creative)
        body.addLayout(left, 1)
        right = QVBoxLayout()
        right.setSpacing(8)
        right.addStretch()
        self.play = btn(tr("btn_play"), "primary", app.toggle_play)
        glow = QGraphicsDropShadowEffect(self.play)
        glow.setBlurRadius(28)
        glow.setOffset(0, 4)
        glow.setColor(QColor(155, 107, 255, 110))
        self.play.setGraphicsEffect(glow)
        self.play.setMinimumSize(190, 46)
        f = self.play.font()
        f.setPixelSize(15)
        self.play.setFont(f)
        right.addWidget(self.play)
        self.timer_lbl = lbl("", "faint")
        self.timer_lbl.setAlignment(Qt.AlignCenter)
        right.addWidget(self.timer_lbl)
        change = btn(tr("btn_change_version"), "link", lambda: app.select(1))
        right.addWidget(change, 0, Qt.AlignHCenter)
        right.addStretch()
        body.addLayout(right)
        hl.addLayout(body)
        self.v.addWidget(hero)

        grid = QHBoxLayout()
        grid.setSpacing(16)
        st = card()
        sl = QVBoxLayout(st)
        sl.setContentsMargins(20, 16, 20, 12)
        sl.setSpacing(2)
        sl.addWidget(lbl(tr("launch_status"), "cardTitle"))
        sl.addSpacing(4)
        self.steps = {}
        for i, (key, t) in enumerate((("backend", "step_backend"), ("server", "step_server"), ("game", "step_game"))):
            if i:
                sl.addWidget(sep())
            self.steps[key] = StepRow(tr(t))
            sl.addWidget(self.steps[key])
        grid.addWidget(st, 3)

        act = card()
        al = QVBoxLayout(act)
        al.setContentsMargins(20, 16, 20, 16)
        al.setSpacing(8)
        al.addWidget(lbl(tr("activity"), "cardTitle"))
        self.activity = QVBoxLayout()
        self.activity.setSpacing(6)
        al.addLayout(self.activity)
        al.addStretch()
        self.activity_items = []
        grid.addWidget(act, 2)
        self.v.addLayout(grid)
        self.v.addStretch()
        self._render_activity()
        self.clock = QTimer(self, timeout=self._tick)
        self.started = 0

    def add_activity(self, text, kind):
        self.activity_items.append((time.strftime("%H:%M"), text, kind))
        self.activity_items = self.activity_items[-6:]
        self._render_activity()

    def _render_activity(self):
        while self.activity.count():
            w = self.activity.takeAt(0).widget()
            if w:
                w.deleteLater()
        if not self.activity_items:
            self.activity.addWidget(lbl(tr("activity_empty"), "faint", wrap=True))
            return
        colors = {"ok": GOOD, "warn": WARN, "error": BAD}
        for t, text, kind in reversed(self.activity_items):
            row = QLabel(f"<span style='color:{FAINT}'>{t}</span>&nbsp;&nbsp;"
                         f"<span style='color:{colors.get(kind, MUTED)}'>{text}</span>")
            row.setWordWrap(True)
            self.activity.addWidget(row)

    def _tick(self):
        s = int(time.time() - self.started)
        self.timer_lbl.setText(tr("running_for", t=f"{s // 60:02d}:{s % 60:02d}"))

    def refresh(self, s, running):
        b = next((x for x in s["builds"] if x["path"] == s.get("selected")), None)
        self.play.setText(tr("btn_stop") if running else tr("btn_play"))
        self.play.setObjectName("danger" if running else "primary")
        eff = self.play.graphicsEffect()
        if eff:
            eff.setColor(QColor(248, 81, 73, 70) if running else QColor(155, 107, 255, 110))
        self.play.style().unpolish(self.play)
        self.play.style().polish(self.play)
        if running and not self.clock.isActive():
            self.started = time.time()
            self.clock.start(1000)
            self._tick()
        elif not running:
            self.clock.stop()
            self.timer_lbl.setText("")
        supported = bool(b) and core.creative_supported(b["version"])
        self.creative.blockSignals(True)
        self.creative.setChecked(bool(s.get("creative")) and supported)
        self.creative.blockSignals(False)
        self.creative.setVisible(supported and not running)
        if not b:
            self.version.setText(tr("no_version"))
            self.version.setStyleSheet("font-size: 22px;")
            self._set_info(None)
            self.style_chip.hide()
            self.meta.setText("")
            self.note.setText(tr("no_version_hint"))
            self.play.setVisible(running)
            return
        self.version.setStyleSheet("")
        lvl = core.support_level(b["version"])
        self.version.setText(version_html(b["version"], 30))
        self._set_info(b["version"] if lvl != "none" else None)
        self.meta.setText((f"CL {b['cl']}  ·  " if b.get("cl") else "") + b["path"])
        self.note.setText(sup_note(lvl) if lvl == "none" else "")
        self.note.setVisible(lvl == "none")
        self.style_chip.hide()
        self.play.setVisible(running or lvl != "none")


def _play_set_info(self, version):
    while self.info_slot.count():
        it = self.info_slot.takeAt(0)
        if it.widget():
            it.widget().deleteLater()
    if version:
        self.info_slot.addWidget(info_button(self, version), 0, Qt.AlignVCenter)


PlayPage._set_info = _play_set_info


class BuildRow(QWidget):
    def __init__(self, build, selected, on_select, on_remove):
        super().__init__()
        self.setFixedHeight(56)
        h = QHBoxLayout(self)
        h.setContentsMargins(16, 0, 12, 0)
        h.setSpacing(14)
        lvl = core.support_level(build["version"])
        v = QVBoxLayout()
        v.setSpacing(0)
        name = lbl(version_html(build["version"]))
        name.setTextFormat(Qt.RichText)
        name.setStyleSheet("font-size: 15px; font-weight: 600;")
        v.addWidget(name)
        v.addWidget(lbl(f"CL {build['cl']}" if build.get("cl") else "", "faint"))
        w = QWidget()
        w.setFixedWidth(230)
        w.setLayout(v)
        h.addWidget(w)
        infow = QWidget()
        infow.setFixedWidth(40)
        il = QHBoxLayout(infow)
        il.setContentsMargins(0, 0, 0, 0)
        if lvl != "none":
            il.addWidget(info_button(self, build["version"]), 0, Qt.AlignVCenter)
        il.addStretch()
        h.addWidget(infow)
        path = QLabel()
        path.setObjectName("faint")
        path.setToolTip(build["path"])
        self._path, self._path_lbl = build["path"], path
        h.addWidget(path, 1)
        if selected:
            h.addWidget(Chip(tr("active"), ACC), 0, Qt.AlignVCenter)
        else:
            if lvl != "none":
                h.addWidget(btn(tr("btn_select"), None, lambda: on_select(build["path"])))
        h.addWidget(btn(tr("remove"), "linkDanger", lambda: on_remove(build["path"])))

    def resizeEvent(self, e):
        fm = QFontMetrics(self._path_lbl.font())
        self._path_lbl.setText(fm.elidedText(self._path, Qt.ElideMiddle, max(60, self._path_lbl.width())))
        super().resizeEvent(e)


class LibraryPage(Page):
    def __init__(self, app):
        super().__init__(tr("lib_title"), tr("lib_sub"))
        self.app = app
        self.scan_btn = btn(tr("btn_scan"), None, app.scan)
        self.add_btn = btn(tr("btn_add_folder"), "primary", self._pick)
        self.head.addWidget(self.scan_btn, 0, Qt.AlignTop)
        self.head.addWidget(self.add_btn, 0, Qt.AlignTop)
        self.v.addWidget(DropArea(app.add_folder))
        self.status = lbl("", "faint", wrap=True)   # long states ("in a match with ...") go on two lines
        self.v.addWidget(self.status)
        self.table = card()
        self.tl = QVBoxLayout(self.table)
        self.tl.setContentsMargins(0, 6, 0, 6)
        self.tl.setSpacing(0)
        self.v.addWidget(self.table)
        self.v.addStretch()

    def _pick(self):
        d = QFileDialog.getExistingDirectory(self, tr("pick_folder"))
        if d:
            self.app.add_folder(d)

    def refresh(self, s):
        while self.tl.count():
            item = self.tl.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        head = QWidget()
        hh = QHBoxLayout(head)
        hh.setContentsMargins(16, 6, 12, 8)
        hh.setSpacing(14)
        for text, w in ((tr("col_version"), 230), ("", 40)):
            l = lbl(text.upper(), "cap")
            l.setFixedWidth(w)
            hh.addWidget(l)
        hh.addWidget(lbl(tr("col_folder").upper(), "cap"), 1)
        self.tl.addWidget(head)
        if not s["builds"]:
            self.tl.addWidget(sep())
            e = lbl(tr("lib_empty"), "muted")
            e.setContentsMargins(16, 18, 16, 18)
            self.tl.addWidget(e)
            return
        for b in s["builds"]:
            self.tl.addWidget(sep())
            self.tl.addWidget(BuildRow(b, b["path"] == s.get("selected"), self.app.choose, self.app.remove))


class Field(QWidget):
    def __init__(self, title, hint, value, on_change, pick=None, filt="DLL (*.dll)"):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        v.addWidget(lbl(title, "muted"))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.edit = QLineEdit(value)
        self.edit.setPlaceholderText(hint)
        self.edit.editingFinished.connect(lambda: on_change(self.edit.text().strip()))
        row.addWidget(self.edit, 1)
        if pick:
            def choose():
                if pick == "dir":
                    d = QFileDialog.getExistingDirectory(self, title)
                else:
                    d, _ = QFileDialog.getOpenFileName(self, title, "", filt)
                if d:
                    self.edit.setText(os.path.normpath(d))
                    on_change(self.edit.text())
            row.addWidget(btn(tr("browse"), None, choose))

            def reset():
                self.edit.setText("")
                on_change("")
            r = btn(tr("reset"), None, reset)
            r.setToolTip(tr("reset_tip"))
            row.addWidget(r)
        v.addLayout(row)


def section(title):
    c = card()
    l = QVBoxLayout(c)
    l.setContentsMargins(22, 18, 22, 20)
    l.setSpacing(14)
    l.addWidget(lbl(title, "cardTitle"))
    return c, l


class NameDialog(CleanDialog):
    """First start: pick a name. Only closes with a name the Krypton service reserved for this PC
    (or, if the service can't be reached, a valid name that gets checked later)."""
    done_sig = Signal(str, bool, str)

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.setWindowTitle(core.APP_NAME)
        self.setModal(True)
        self.setFixedWidth(440)
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 24, 28, 24)
        v.setSpacing(12)
        v.addWidget(lbl(tr("name_title"), "h1"))
        v.addWidget(lbl(tr("name_text"), "sub", wrap=True))
        self.edit = QLineEdit("" if app.s.get("username", "").startswith("Player") else app.s.get("username", ""))
        self.edit.setMaxLength(16)
        self.edit.setPlaceholderText(tr("name_ph"))
        self.edit.returnPressed.connect(self.check)
        v.addWidget(self.edit)
        self.status = lbl("", "faint", wrap=True)
        v.addWidget(self.status)
        row = QHBoxLayout()
        row.addStretch()
        self.anyway = btn(tr("name_anyway"), None, self.accept_unchecked)
        self.anyway.hide()
        row.addWidget(self.anyway)
        self.go = btn(tr("name_go"), "primary", self.check)
        row.addWidget(self.go)
        v.addLayout(row)
        self.done_sig.connect(self.on_done)

    def reject(self):
        pass   # a name is required - Esc / X don't close it

    def check(self):
        import re as _re
        name = self.edit.text().strip()
        if not _re.fullmatch(r"[A-Za-z0-9_\-]{3,16}", name):
            self._show(tr("net_bad_name"), BAD)
            return
        self.go.setVisible(False)
        self._show(tr("net_checking"), MUTED)

        def work():
            ok, err = core.claim_name(self.app.s, name)
            self.done_sig.emit(name, ok, err)
        threading.Thread(target=work, daemon=True).start()

    def on_done(self, name, ok, err):
        self.go.setVisible(True)
        if ok:
            self.app.s["claimed_name"] = name
            self.app.s["name_chosen"] = True
            self.app.set("username", name)
            self.app.net["name_state"] = "reserved"
            super().accept()
            return
        if err == "taken":
            self._show(tr("net_taken"), BAD)
        elif err == "bad_name":
            self._show(tr("net_bad_name"), BAD)
        else:
            self._show(tr("net_limit") if err == "limit" else tr("net_offline"), WARN)
            self._pending = name
            self.anyway.show()

    def accept_unchecked(self):
        name = getattr(self, "_pending", "")
        if name:
            self.app.s["name_chosen"] = True
            self.app.set("username", name)
            self.app.net["name_state"] = "offline"
            super().accept()

    def _show(self, text, color):
        self.status.setStyleSheet(f"color: {color};")
        self.status.setText(text)


class TutorialOverlay(QWidget):
    """Guided tour over the whole window. Dims everything, cuts a glowing hole around the current element,
    and shows a bubble with the explanation. Nothing else can be clicked (or closed) until it's done."""

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setMouseTracking(True)
        self.steps = [
            # (page, widgets to highlight, title key, text key)
            (0, None, "tut_1_t", "tut_1_x"),
            (1, lambda: [app.library.scan_btn, app.library.add_btn], "tut_2_t", "tut_2_x"),
            (2, lambda: [app.builds.table], "tut_3_t", "tut_3_x"),
            (0, lambda: [app.play.play], "tut_4_t", "tut_4_x"),
            (3, lambda: [app.friends.radmin_card], "tut_5_t", "tut_5_x"),
            (3, lambda: [app.friends.friends_card], "tut_6_t", "tut_6_x"),
            (3, lambda: [app.friends.join_hint], "tut_8_t", "tut_8_x"),
            (4, lambda: [app.set_general_card], "tut_9_t", "tut_9_x"),
            (4, lambda: [app.set_graphics_card], "tut_9b_t", "tut_9b_x"),
            (4, lambda: [app.set_files_card], "tut_9c_t", "tut_9c_x"),
            (0, None, "tut_av_t", "tut_av_x"),
            (5, None, "tut_10_t", "tut_10_x"),
            (0, None, "tut_11_t", "tut_11_x"),
        ]
        self.i = 0
        self.t = 0.0
        self.target = self.side = None
        self.shown_target = self.shown_side = None   # what's painted - glides towards target/side
        self.dim = 0.0                                # fades the dark layer in
        self.bubble = QFrame(self)
        self.bubble.setObjectName("tutBubble")
        self.bubble.setStyleSheet(f"QFrame#tutBubble {{ background: {SURF}; border: 1px solid {ACC}; border-radius: 12px; }}")
        bl = QVBoxLayout(self.bubble)
        bl.setContentsMargins(20, 16, 20, 16)
        bl.setSpacing(8)
        self.b_step = lbl("", "faint")
        self.b_title = lbl("", "cardTitle")
        self.b_text = lbl("", "muted", wrap=True)
        bl.addWidget(self.b_step)
        bl.addWidget(self.b_title)
        bl.addWidget(self.b_text)
        row = QHBoxLayout()
        row.addStretch()
        self.next_btn = btn(tr("tut_next"), "primary", self.next)
        row.addWidget(self.next_btn)
        bl.addLayout(row)
        self.bubble.setFixedWidth(360)
        self.fade = QGraphicsOpacityEffect(self.bubble)
        self.bubble.setGraphicsEffect(self.fade)
        self.fade_anim = QPropertyAnimation(self.fade, b"opacity", self)
        self.fade_anim.setDuration(260)
        self.move_anim = QPropertyAnimation(self.bubble, b"pos", self)
        self.move_anim.setDuration(320)
        self.move_anim.setEasingCurve(QEasingCurve.OutCubic)
        self.timer = QTimer(self, timeout=self._tick)
        self.timer.start(30)
        self.setGeometry(app.rect())
        self.show()
        self.raise_()
        self.go(0)

    def _rect(self, w):
        if w is None or not w.isVisible():
            return None
        tl = w.mapTo(self.app, QPoint(0, 0))
        return QRectF(tl.x(), tl.y(), w.width(), w.height())

    def _union(self, a, b):
        ra, rb = self._rect(a), self._rect(b)
        return ra.united(rb) if ra and rb else (ra or rb)

    def _side_rect(self, page):
        r = self.app.side.item_rect(page)
        tl = self.app.side.mapTo(self.app, r.topLeft())
        return QRectF(tl.x(), tl.y(), r.width(), r.height())

    def go(self, i):
        self.i = i
        page, getter, tk, xk = self.steps[i]
        self.app.select(page, animate=False)
        QApplication.processEvents()
        self.target = None
        if getter:
            widgets = [w for w in getter() if w is not None]
            # scroll the page so the element is on screen
            for w in widgets[:1]:
                pw = w.parentWidget()
                while pw is not None and not isinstance(pw, QScrollArea):
                    pw = pw.parentWidget()
                if pw is not None:
                    pw.ensureWidgetVisible(w, 40, 40)
            QApplication.processEvents()
            for w in widgets:
                r = self._rect(w)
                if r is not None:
                    self.target = r if self.target is None else self.target.united(r)
            if self.target is not None:   # keep the highlight inside the visible content area
                area = self._rect(self.app.content)
                if area is not None:
                    self.target = self.target.intersected(area.adjusted(10, 10, -10, -10))
        self.side = self._side_rect(page) if (getter or page != 0) else None   # general steps: no tab highlight
        self.b_step.setText(tr("tut_step", i=i + 1, n=len(self.steps)))
        self.b_title.setText(tr(tk))
        self.b_text.setText(tr(xk))
        last = i == len(self.steps) - 1
        self.next_btn.setText(tr("tut_done") if last else tr("tut_next"))
        self.bubble.adjustSize()
        self._place(animate=True)
        self.next_btn.setFocus()
        self.update()

    def _place(self, animate=False):
        W, H = self.width(), self.height()
        bw, bh = self.bubble.width(), self.bubble.sizeHint().height()
        t = self.target
        if not t:
            x, y = (W - bw) / 2, (H - bh) / 2
        else:
            x = min(max(16, t.center().x() - bw / 2), W - bw - 16)
            gap = 58   # room for the arrow between the highlight and the bubble
            if t.bottom() + gap + bh < H - 16:
                y = t.bottom() + gap
            elif t.top() - gap - bh > 16:
                y = t.top() - gap - bh
            else:                       # element fills the window: bubble in the lower right corner
                x, y = W - bw - 28, H - bh - 28
        end = QPoint(int(x), int(y))
        if animate:   # slide up a little and fade in
            self.move_anim.stop()
            self.move_anim.setStartValue(end + QPoint(0, 16))
            self.move_anim.setEndValue(end)
            self.move_anim.start()
            self.fade_anim.stop()
            self.fade_anim.setStartValue(0.0)
            self.fade_anim.setEndValue(1.0)
            self.fade_anim.start()
        else:
            self.move_anim.stop()
            self.bubble.move(end)

    def next(self):
        if self.i + 1 < len(self.steps):
            self.go(self.i + 1)
        else:
            self.app.end_tutorial()

    @staticmethod
    def _ease(cur, goal, k=0.22):
        if goal is None:
            return None
        if cur is None:   # appear: start a bit larger and shrink onto the element
            return goal.adjusted(-26, -26, 26, 26)
        return QRectF(cur.x() + (goal.x() - cur.x()) * k, cur.y() + (goal.y() - cur.y()) * k,
                      cur.width() + (goal.width() - cur.width()) * k, cur.height() + (goal.height() - cur.height()) * k)

    def _tick(self):
        self.t += 0.03
        self.dim = min(1.0, self.dim + 0.08)
        self.shown_target = self._ease(self.shown_target, self.target)
        self.shown_side = self._ease(self.shown_side, self.side)
        self.update()

    def resizeEvent(self, e):
        if getattr(self, "bubble", None):
            self._place()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRect(QRectF(self.rect()))
        holes = [r for r in (self.shown_target, self.shown_side) if r]
        for r in holes:
            path.addRoundedRect(r.adjusted(-8, -8, 8, 8), 10, 10)
        path.setFillRule(Qt.OddEvenFill)
        p.fillPath(path, QColor(0, 0, 0, int(170 * self.dim)))
        pulse = 0.5 + 0.5 * math.sin(self.t * 4)
        for r in holes:
            rr = r.adjusted(-8, -8, 8, 8)
            for k in range(3):   # soft glow
                c = QColor(ACC)
                c.setAlpha(int((60 - k * 18) * (0.6 + 0.4 * pulse)))
                p.setPen(QPen(c, 2 + k * 3))
                p.drawRoundedRect(rr.adjusted(-k * 2, -k * 2, k * 2, k * 2), 10 + k * 2, 10 + k * 2)
            p.setPen(QPen(QColor(ACC_H), 2))
            p.drawRoundedRect(rr, 10, 10)
        # arrow from the bubble straight to the highlight (vertical, gently bouncing)
        settled = self.target is not None and self.shown_target is not None and \
            abs(self.shown_target.y() - self.target.y()) < 3 and abs(self.shown_target.height() - self.target.height()) < 3
        if settled and self.move_anim.state() != QPropertyAnimation.Running:
            b = QRectF(self.bubble.geometry())
            t = self.shown_target.adjusted(-8, -8, 8, 8)
            below = b.top() >= t.bottom()          # bubble sits under the element -> arrow points up
            above = b.bottom() <= t.top()
            x = min(max(t.center().x(), b.left() + 28), b.right() - 28)
            if not (below or above):
                return                              # bubble sits on the element itself - no arrow needed
            bounce = 5 * pulse
            if below:
                tip = QPointF(x, t.bottom() + 8 + bounce)
                tail = QPointF(x, b.top() - 6)
                d = 1
            else:
                tip = QPointF(x, t.top() - 8 - bounce)
                tail = QPointF(x, b.bottom() + 6)
                d = -1
            if abs(tail.y() - tip.y()) > 18:
                head_len, head_w = 13, 9
                base = QPointF(x, tip.y() + d * head_len)
                pen = QPen(QColor(ACC_H), 3, Qt.SolidLine, Qt.RoundCap)
                p.setPen(pen)
                p.drawLine(tail, base)
                head = QPainterPath()
                head.moveTo(tip)
                head.lineTo(x - head_w, base.y())
                head.lineTo(x + head_w, base.y())
                head.closeSubpath()
                p.setPen(Qt.NoPen)
                p.fillPath(head, QColor(ACC_H))

    # swallow everything that isn't the Next button
    def mousePressEvent(self, e):
        e.accept()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.next()
        e.accept()


class AVDialog(CleanDialog):
    """Shown when the antivirus removed shipped DLLs: what happened and how to fix it."""

    def __init__(self, app, missing):
        super().__init__(app)
        self.setWindowTitle(core.APP_NAME)
        self.setModal(True)
        self.setFixedWidth(560)
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 24, 28, 24)
        v.setSpacing(12)
        t = lbl(tr("av_title"), "h1")
        t.setStyleSheet(f"color: {WARN};")
        v.addWidget(t)
        v.addWidget(lbl(tr("av_text", files=", ".join(missing)), "muted", wrap=True))
        path = QLineEdit(core.BASE_DIR)
        path.setReadOnly(True)
        v.addWidget(path)
        row = QHBoxLayout()
        row.addWidget(btn(tr("av_copy"), None, lambda: QApplication.clipboard().setText(core.BASE_DIR)))
        row.addStretch()
        row.addWidget(btn(tr("av_close"), None, self.accept))
        row.addWidget(btn(tr("av_open"), None, lambda: os.startfile("windowsdefender://threat") if core.IS_WIN else None))
        row.addWidget(btn(tr("av_restore"), "primary", lambda: (self.accept(), app.restore_files())))
        v.addLayout(row)


class TutorialAsk(CleanDialog):
    def __init__(self, app):
        super().__init__(app)
        self.setWindowTitle(core.APP_NAME)
        self.setModal(True)
        self.setFixedWidth(420)
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 24, 28, 24)
        v.setSpacing(12)
        v.addWidget(lbl(tr("tut_ask_title"), "h1"))
        v.addWidget(lbl(tr("tut_ask_text"), "sub", wrap=True))
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(btn(tr("tut_skip"), None, self.close_no))
        row.addWidget(btn(tr("tut_watch"), "primary", self.accept))
        v.addLayout(row)


class FriendRow(QWidget):
    """One friend: online dot, name, what he's doing, the Radmin IP to join him (Save) and Remove."""

    def __init__(self, page, friend):
        super().__init__()
        self.page, self.friend = page, friend
        name = friend.get("name", "")
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 4, 0, 4)
        h.setSpacing(10)
        self.dot = QLabel()
        self.dot.setFixedSize(10, 10)
        h.addWidget(self.dot, 0, Qt.AlignVCenter)
        txt = QVBoxLayout()
        txt.setSpacing(1)
        n = lbl(name)
        n.setStyleSheet(f"color: {TEXT}; font-weight: 600;")
        self.status = lbl("", "faint")
        txt.addWidget(n)
        txt.addWidget(self.status)
        h.addLayout(txt, 1)
        self.ip = QLineEdit(core.friend_ip(page.app.s, name, friend.get("radmin", "")))
        self.ip.setPlaceholderText(tr("fr_ip_ph"))
        self.ip.setFixedWidth(170)
        self.ip.returnPressed.connect(self._save)
        h.addWidget(self.ip)
        h.addWidget(btn(tr("fr_save"), None, self._save))
        h.addWidget(btn(tr("fr_remove"), None, lambda: page.remove_friend(name)))
        on = bool(friend.get("online"))
        self.dot.setStyleSheet(f"background: {GOOD if on else '#4a5160'}; border-radius: 5px;")
        self.status.setText(page.describe(friend) if on else tr("fr_offline"))
        self.status.setStyleSheet(f"color: {GOOD if on else FAINT};")

    def _save(self):
        ip = self.ip.text().strip()
        if ip and not core.valid_ip(ip):
            self.ip.setStyleSheet(f"border-color: {BAD};")
            self.page.say(tr("fr_bad_ip"), BAD)
            return
        self.ip.setStyleSheet("")
        ips = self.page.app.s.setdefault("friend_ips", {})
        name = self.friend.get("name", "")
        if ip:
            ips[name.lower()] = ip
        else:
            ips.pop(name.lower(), None)
        core.save_settings(self.page.app.s)
        core.write_friends_file(self.page.app.s)
        self.page.say(tr("fr_ip_saved", n=name), GOOD)


class FriendsPage(Page):
    def __init__(self, app):
        super().__init__(tr("friends_title"), tr("friends_sub"))
        self.app = app

        # Radmin VPN: what it is, how to set it up, your own address
        c, l = section(tr("radmin_title"))
        steps = lbl(tr("radmin_steps"), "faint", wrap=True)
        steps.setTextFormat(Qt.RichText)
        l.addWidget(steps)
        row = QHBoxLayout()
        row.setSpacing(10)
        self.radmin_state = lbl("", "muted")
        row.addWidget(self.radmin_state, 1)
        self.copy_ip = btn(tr("radmin_copy"), None, self._copy_ip)
        row.addWidget(self.copy_ip)
        row.addWidget(btn(tr("radmin_download"), "primary", lambda: QDesktopServices.openUrl(QUrl(core.RADMIN_URL))))
        l.addLayout(row)
        self.v.addWidget(c)
        self.radmin_card = c

        # add a friend by his Krypton name + friend requests
        c, l = section(tr("fr_add_title"))
        add = QHBoxLayout()
        add.setSpacing(10)
        self.new_name = QLineEdit()
        self.new_name.setPlaceholderText(tr("fr_name_ph"))
        self.new_name.returnPressed.connect(self.send_request)
        add.addWidget(self.new_name, 1)
        add.addWidget(btn(tr("fr_send"), "primary", self.send_request))
        l.addLayout(add)
        self.msg = lbl("", "faint", wrap=True)
        l.addWidget(self.msg)
        self.req_box = QVBoxLayout()
        self.req_box.setSpacing(6)
        l.addLayout(self.req_box)
        self.v.addWidget(c)
        self.add_card = c

        # your friends
        c, l = section(tr("fr_title"))
        self.list_box = QVBoxLayout()
        self.list_box.setSpacing(2)
        l.addLayout(self.list_box)
        self.v.addWidget(c)
        self.friends_card = c

        self.join_hint = lbl(tr("fr_join_hint"), "faint", wrap=True)
        self.v.addWidget(self.join_hint)
        self.v.addStretch()
        self.render()
        self.update_radmin()

    def say(self, text, color=None):
        self.msg.setStyleSheet(f"color: {color};" if color else "")
        self.msg.setText(text)

    # ---- Radmin
    def update_radmin(self):
        ip = core.radmin_ip()
        self._ip = ip
        if ip:
            self.radmin_state.setText(tr("radmin_ip", ip=ip))
            self.radmin_state.setStyleSheet(f"color: {GOOD};")
        else:
            self.radmin_state.setText(tr("radmin_not_connected") if core.radmin_installed() else tr("radmin_missing"))
            self.radmin_state.setStyleSheet(f"color: {WARN};")
        self.copy_ip.setVisible(bool(ip))

    def _copy_ip(self):
        if getattr(self, "_ip", ""):
            QApplication.clipboard().setText(self._ip)
            self.app.on_log(tr("radmin_copied", ip=self._ip), "ok")

    # ---- lists
    @staticmethod
    def _clear(box):
        while box.count():
            it = box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
            elif it.layout():
                FriendsPage._clear(it.layout())

    def render(self):
        net = self.app.friend_net
        # requests
        self._clear(self.req_box)
        for name in net.get("incoming", []):
            r = QHBoxLayout()
            r.setSpacing(10)
            t = lbl(tr("fr_req_in", n=name))
            t.setStyleSheet(f"color: {TEXT};")
            r.addWidget(t, 1)
            r.addWidget(btn(tr("fr_accept"), "primary", lambda _=False, n=name: self.app.friend_action("respond", n, True)))
            r.addWidget(btn(tr("fr_decline"), None, lambda _=False, n=name: self.app.friend_action("respond", n, False)))
            self.req_box.addLayout(r)
        for name in net.get("outgoing", []):
            r = QHBoxLayout()
            r.setSpacing(10)
            r.addWidget(lbl(tr("fr_req_out", n=name), "faint"), 1)
            r.addWidget(btn(tr("fr_cancel"), None, lambda _=False, n=name: self.app.friend_action("remove", n)))
            self.req_box.addLayout(r)
        # friends
        self._clear(self.list_box)
        friends = self.app.s.get("friends", [])
        err = net.get("error", "")
        if err:
            self.list_box.addWidget(lbl(tr("fr_err_" + err) if ("fr_err_" + err) in i18n.STR else tr("fr_err_offline"), "faint", wrap=True))
        if not friends:
            self.list_box.addWidget(lbl(tr("fr_empty"), "faint", wrap=True))
            return
        for i, fr in enumerate(friends):
            if i:
                self.list_box.addWidget(sep())
            self.list_box.addWidget(FriendRow(self, fr))

    def send_request(self):
        import re as _re
        name = self.new_name.text().strip()
        if not _re.fullmatch(r"[A-Za-z0-9_\-]{3,16}", name):
            self.say(tr("fr_bad_name"), BAD)
            return
        if name.lower() == (self.app.s.get("claimed_name") or self.app.s.get("username", "")).lower():
            self.say(tr("fr_err_self"), BAD)
            return
        self.say(tr("fr_sending", n=name))
        self.app.friend_action("request", name)

    def remove_friend(self, name):
        if ask(self, tr("fr_remove_q", n=name)):
            self.app.friend_action("remove", name)

    def describe(self, friend):
        try:
            info = json.loads(friend.get("activity") or "{}")
        except Exception:
            info = {}
        state, ver = info.get("state", "idle"), info.get("version", "")
        if state == "match" and info.get("server"):
            host = next((f["name"] for f in self.app.s.get("friends", [])
                         if core.friend_ip(self.app.s, f["name"], f.get("radmin", "")) == info["server"]), "")
            if host or info["server"] == getattr(self, "_ip", ""):
                return tr("fr_st_with", n=host or tr("fr_you"), v=ver)
        return tr("fr_st_" + state, v=ver) if state in ("idle", "starting", "lobby", "match", "creative") else tr("fr_st_idle")


# every season from Chapter 1 Season 1 to Chapter 5 Season 3 with its version range
SEASONS = [
    ("Chapter 1 · Season 1", "1.7.2", "1.10"), ("Chapter 1 · Season 2", "1.11", "2.5"), ("Chapter 1 · Season 3", "3.0", "3.6"), ("Chapter 1 · Season 4", "4.0", "4.5"),
    ("Chapter 1 · Season 5", "5.0", "5.41"), ("Chapter 1 · Season 6", "6.0", "6.31"), ("Chapter 1 · Season 7", "7.0", "7.40"),
    ("Chapter 1 · Season 8", "8.0", "8.51"), ("Chapter 1 · Season 9", "9.0", "9.41"), ("Chapter 1 · Season X", "10.0", "10.40"),
    ("Chapter 2 · Season 1", "11.0", "11.50"), ("Chapter 2 · Season 2", "12.0", "12.61"), ("Chapter 2 · Season 3", "13.0", "13.40"),
    ("Chapter 2 · Season 4", "14.0", "14.60"), ("Chapter 2 · Season 5", "15.0", "15.50"), ("Chapter 2 · Season 6", "16.0", "16.50"),
    ("Chapter 2 · Season 7", "17.0", "17.50"), ("Chapter 2 · Season 8", "18.0", "18.40"),
    ("Chapter 3 · Season 1", "19.0", "19.40"), ("Chapter 3 · Season 2", "20.0", "20.40"), ("Chapter 3 · Season 3", "21.0", "21.51"),
    ("Chapter 3 · Season 4", "22.0", "22.40"),
    ("Chapter 4 · Season 1", "23.0", "23.50"), ("Chapter 4 · Season 2", "24.0", "24.40"), ("Chapter 4 · Season 3", "25.0", "25.30"),
    ("Chapter 4 · Season 4", "26.0", "26.30"), ("Fortnite OG", "27.0", "27.11"),
    ("Chapter 5 · Season 1", "28.0", "28.30"), ("Chapter 5 · Season 2", "29.0", "29.40"), ("Chapter 5 · Season 3", "30.0", "30.40"),
]
TESTED = ["18.21", "28.01"]


def season_support(lo, hi):
    a = core.support_level(lo)
    b = core.support_level(hi)
    if a == b:
        return a, sup_text(a)
    if "none" in (a, b):
        return "partial", tr("sup_mixed")
    return ("full" if "full" in (a, b) else "partial"), tr("sup_mixed")


class BuildsPage(Page):
    def __init__(self, app):
        super().__init__(tr("builds_title"), tr("builds_sub"))
        note = card()
        nl = QVBoxLayout(note)
        nl.setContentsMargins(20, 14, 20, 14)
        nl.setSpacing(6)
        nl.addWidget(lbl(tr("builds_note"), "muted", wrap=True))
        nl.addWidget(lbl(tr("builds_get"), "muted", wrap=True))
        nl.addWidget(lbl(tr("builds_tested", v=", ".join(TESTED)), "faint"))
        self.v.addWidget(note)

        mine = [core.version_number(b.get("version", "")) for b in app.s.get("builds", [])]
        table = card()
        tl = QVBoxLayout(table)
        tl.setContentsMargins(0, 6, 0, 6)
        tl.setSpacing(0)
        head = QWidget()
        hh = QHBoxLayout(head)
        hh.setContentsMargins(16, 6, 16, 8)
        hh.setSpacing(14)
        for text, w in ((tr("col_season"), 190), (tr("col_versions"), 120), (tr("col_support"), 210)):
            l = lbl(text.upper(), "cap")
            l.setFixedWidth(w)
            hh.addWidget(l)
        hh.addStretch()
        tl.addWidget(head)
        for name, lo, hi in SEASONS:
            tl.addWidget(sep())
            row = QWidget()
            row.setFixedHeight(42)
            h = QHBoxLayout(row)
            h.setContentsMargins(16, 0, 16, 0)
            h.setSpacing(14)
            n = lbl(name)
            n.setStyleSheet("font-weight: 600;")
            n.setFixedWidth(190)
            h.addWidget(n)
            vr = lbl(f"{lo} – {hi}", "faint")
            vr.setFixedWidth(120)
            h.addWidget(vr)
            lvl, text = season_support(lo, hi)
            chipw = QWidget()
            chipw.setFixedWidth(210)
            cl = QHBoxLayout(chipw)
            cl.setContentsMargins(0, 0, 0, 0)
            chipbox = QWidget()
            chipbox.setFixedWidth(130)   # same width for every chip, so the "i" sit in one column
            cbl = QHBoxLayout(chipbox)
            cbl.setContentsMargins(0, 0, 0, 0)
            cbl.addWidget(Chip(text, SUPPORT_COLORS[lvl]), 0, Qt.AlignVCenter)
            cbl.addStretch()
            cl.addWidget(chipbox, 0, Qt.AlignVCenter)
            if lvl != "none":   # what this season can do (same box as for the selected version)
                cl.addWidget(info_button(self, hi, f"{name}<span style='font-size:13px; color:{MUTED};'>  {lo} – {hi}</span>"), 0, Qt.AlignVCenter)
            cl.addStretch()
            h.addWidget(chipw)
            h.addStretch()
            lo_n, hi_n = core.version_number(lo), core.version_number(hi)
            if any(lo_n <= m <= hi_n + 0.009 for m in mine):
                h.addWidget(Chip(tr("in_library"), ACC), 0, Qt.AlignVCenter)
            tl.addWidget(row)
        self.v.addWidget(table)
        self.table = table
        self.v.addStretch()


class SettingsPage(Page):
    def __init__(self, app):
        super().__init__(tr("set_title"), tr("set_sub"))
        s = app.s
        d = core.dll_paths({})

        c, l = section(tr("general"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        grid.addWidget(lbl(tr("player_name"), "muted"), 0, 0)
        grid.addWidget(lbl(tr("language"), "muted"), 0, 1)
        name = QLineEdit(s.get("username", "Player"))
        name.setMaxLength(16)
        name.editingFinished.connect(lambda: app.set_name(name.text().strip()))
        app.name_edit = name
        grid.addWidget(name, 1, 0)
        lang = Combo()
        for code, title in i18n.LANGUAGES.items():
            lang.addItem(title, code)
        lang.setCurrentIndex(max(0, lang.findData(s.get("language", "en"))))
        lang.currentIndexChanged.connect(lambda _: app.set_language(lang.currentData()))
        grid.addWidget(lang, 1, 1)
        app.name_status = lbl("", "faint")
        grid.addWidget(app.name_status, 2, 0)
        tour = btn(tr("tut_again"), None, lambda: setattr(app, "tutorial", TutorialOverlay(app)))
        grid.addWidget(tour, 2, 1, Qt.AlignRight)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        l.addLayout(grid)


        # PS5 controllers on old versions: DS4Windows (started with them, closed afterwards)
        l.addWidget(sep())
        if core.find_ds4windows(s):
            ds4 = QCheckBox(tr("ds4_box"))
            ds4.setChecked(bool(s.get("ds4", True)))

            def ds4_toggled(on):
                app.s["ds4"] = bool(on)
                core.save_settings(app.s)
            ds4.toggled.connect(ds4_toggled)
            l.addWidget(ds4)
            l.addWidget(lbl(tr("ds4_note"), "faint", wrap=True))
        else:
            ds4_row = QHBoxLayout()
            ds4_row.addWidget(lbl(tr("ds4_box"), "muted"))
            ds4_row.addStretch(1)
            ds4_row.addWidget(btn(tr("ds4_get"), None, lambda: QDesktopServices.openUrl(QUrl(core.DS4_DOWNLOAD))))
            l.addLayout(ds4_row)
            l.addWidget(lbl(tr("ds4_note"), "faint", wrap=True))

        # Radmin VPN: starts with the launcher (only shown when it's installed)
        if core.find_radmin():
            l.addWidget(sep())
            rad = QCheckBox(tr("radmin_at_start"))
            rad.setChecked(bool(s.get("radmin_at_start", True)))

            def rad_toggled(on):
                app.s["radmin_at_start"] = bool(on)
                core.save_settings(app.s)
            rad.toggled.connect(rad_toggled)
            l.addWidget(rad)

        # accent color of the launcher (only the color)
        l.addWidget(sep())
        l.addWidget(lbl(tr("accent_title"), "cardTitle"))
        acc_row = QHBoxLayout()
        acc_row.setSpacing(8)
        swatches = []

        def pick(color):
            set_accent(color)
            app.s["accent"] = ACC
            core.save_settings(app.s)
            app.apply_accent()
            for sw, col in swatches:
                sw.setChecked(QColor(col).name() == ACC)

        for col in ("#9b6bff", "#4f8cff", "#22c3e6", "#3fb950", "#ffb020", "#ff7a3d", "#ff4d6d", "#ff5fb7", "#e6e8eb"):
            sw = QPushButton()
            sw.setCheckable(True)
            sw.setFixedSize(28, 28)
            sw.setCursor(Qt.PointingHandCursor)
            sw.setStyleSheet(f"QPushButton {{ background: {col}; border: 2px solid rgba(255,255,255,0.10); border-radius: 14px; padding: 0; }}"
                             f"QPushButton:hover {{ border-color: rgba(255,255,255,0.55); }}"
                             f"QPushButton:checked {{ border: 2px solid #ffffff; }}")
            sw.setChecked(QColor(col).name() == ACC)
            sw.clicked.connect(lambda _=False, c=col: pick(c))
            swatches.append((sw, col))
            acc_row.addWidget(sw)

        def custom():
            dlg = QColorDialog(QColor(ACC), app)
            dlg.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
            dlg.setWindowModality(Qt.ApplicationModal)
            dlg.setStyleSheet(f"QColorDialog {{ background: {BG}; border: 1px solid {BORDER}; }}")
            if dlg.exec() == QDialog.Accepted and dlg.currentColor().isValid():
                pick(dlg.currentColor().name())
        acc_row.addSpacing(6)
        acc_row.addWidget(btn(tr("accent_custom"), None, custom))
        acc_row.addWidget(btn(tr("accent_reset"), None, lambda: pick(DEFAULT_ACC)))
        acc_row.addStretch(1)
        l.addLayout(acc_row)
        self.v.addWidget(c)
        app.set_general_card = c

        c, l = section(tr("graphics"))
        l.addWidget(lbl(tr("potato_title"), "cardTitle"))
        row = QHBoxLayout()
        potato = QSlider(Qt.Horizontal)
        potato.setRange(0, 15)
        potato.setValue(int(s.get("potato", 0)))
        potato.setMaximumWidth(360)
        pval = lbl("", "muted")
        pval.setMinimumWidth(90)
        row.addWidget(potato)
        row.addWidget(pval)
        row.addStretch(1)

        def potato_label(v):
            pval.setText(tr("potato_off") if v == 0 else tr("potato_val", v=v))

        def potato_set(v):
            potato_label(v)
            app.set("potato", v)
            core.write_client_settings(app.s)

        potato.valueChanged.connect(potato_set)
        potato_label(potato.value())
        l.addLayout(row)

        l.addWidget(sep())
        l.addWidget(lbl(tr("perf_title"), "cardTitle"))
        for key in ("grass", "fog", "shadows", "particles"):
            box = QCheckBox(tr("perf_" + key))
            box.setChecked(bool(s.get("perf_" + key, False)))

            def toggled(on, key=key):
                app.set("perf_" + key, bool(on))
                core.write_client_settings(app.s)
            box.toggled.connect(toggled)
            l.addWidget(box)

        # fake FPS counter (shown inside Fortnite by KryptonClient, Fortnite's own counter is hidden meanwhile)
        l.addWidget(sep())
        l.addWidget(lbl(tr("ffps_title"), "cardTitle"))
        ffps = QCheckBox(tr("ffps_on"))
        ffps.setChecked(bool(s.get("fake_fps", False)))
        l.addWidget(ffps)
        frow_w = QWidget()
        frow = QHBoxLayout(frow_w)
        frow.setContentsMargins(0, 0, 0, 0)
        boxes = []
        for key, default, text in (("fake_fps_min", 240, "ffps_from"), ("fake_fps_max", 360, "ffps_to")):
            col = QVBoxLayout()
            col.addWidget(lbl(tr(text), "muted"))
            ed = QLineEdit(str(int(s.get(key, default))))
            ed.setValidator(QIntValidator(1, 1000000, ed))
            ed.setMaxLength(7)
            ed.setFixedWidth(150)
            col.addWidget(ed)
            frow.addLayout(col)
            boxes.append((key, ed))
        frow.addStretch(1)
        l.addWidget(frow_w)
        frow_w.setVisible(ffps.isChecked())

        def ffps_save(*_):
            (k0, e0), (k1, e1) = boxes
            # left (lowest) can never be above right (highest): typing a bigger number on the left is capped
            try:
                lo = int(e0.text())
            except ValueError:
                lo = None
            try:
                hi = int(e1.text())
            except ValueError:
                hi = None
            if lo is not None and hi is not None and lo > hi and e0.hasFocus():
                e0.blockSignals(True)
                e0.setText(str(hi))
                e0.blockSignals(False)
                lo = hi
            frow_w.setVisible(ffps.isChecked())
            if lo is not None and hi is not None and lo <= hi:
                app.s["fake_fps_min"] = max(1, min(1000000, lo))
                app.s["fake_fps_max"] = max(1, min(1000000, hi))
            app.set("fake_fps", ffps.isChecked())
            core.write_fake_fps(app.s)

        def ffps_tidy():
            # when a box is left: empty -> back to the saved number; right below left -> right goes up to left
            lo = int(app.s.get("fake_fps_min", 240))
            hi = int(app.s.get("fake_fps_max", 360))
            try:
                if int(boxes[1][1].text()) < lo:
                    hi = lo
            except ValueError:
                pass
            hi = max(lo, hi)
            app.s["fake_fps_min"], app.s["fake_fps_max"] = lo, hi
            for (key, ed), v in zip(boxes, (lo, hi)):
                ed.blockSignals(True)
                ed.setText(str(v))
                ed.blockSignals(False)
            core.write_fake_fps(app.s)
            core.save_settings(app.s)

        ffps.toggled.connect(ffps_save)
        for _, ed in boxes:
            ed.textChanged.connect(ffps_save)
            ed.editingFinished.connect(ffps_tidy)
        # fake ping (the ping Fortnite shows; changes only every 5-10 s, like a real one)
        l.addWidget(sep())
        l.addWidget(lbl(tr("fping_title"), "cardTitle"))
        fping = QCheckBox(tr("fping_on"))
        fping.setChecked(bool(s.get("fake_ping", False)))
        l.addWidget(fping)
        prow_w = QWidget()
        prow = QHBoxLayout(prow_w)
        prow.setContentsMargins(0, 0, 0, 0)
        pboxes = []
        for key, default, text in (("fake_ping_min", 12, "fping_from"), ("fake_ping_max", 18, "fping_to")):
            col = QVBoxLayout()
            col.addWidget(lbl(tr(text), "muted"))
            ed = QLineEdit(str(int(s.get(key, default))))
            ed.setValidator(QIntValidator(-999, 999, ed))
            ed.setMaxLength(4)
            ed.setFixedWidth(150)
            col.addWidget(ed)
            prow.addLayout(col)
            pboxes.append((key, ed))
        prow.addStretch(1)
        l.addWidget(prow_w)
        prow_w.setVisible(fping.isChecked())

        def fping_save(*_):
            (k0, e0), (k1, e1) = pboxes
            # left (lowest) can never be above right (highest): typing a bigger number on the left is capped
            try:
                lo = int(e0.text())
            except ValueError:
                lo = None
            try:
                hi = int(e1.text())
            except ValueError:
                hi = None
            if lo is not None and hi is not None and lo > hi and e0.hasFocus():
                e0.blockSignals(True)
                e0.setText(str(hi))
                e0.blockSignals(False)
                lo = hi
            prow_w.setVisible(fping.isChecked())
            if lo is not None and hi is not None and lo <= hi:
                app.s["fake_ping_min"] = max(-999, min(999, lo))
                app.s["fake_ping_max"] = max(-999, min(999, hi))
            app.set("fake_ping", fping.isChecked())
            core.write_fake_ping(app.s)

        def fping_tidy():
            # when a box is left: empty -> back to the saved number; right below left -> right goes up to left
            lo = int(app.s.get("fake_ping_min", 12))
            hi = int(app.s.get("fake_ping_max", 18))
            try:
                if int(pboxes[1][1].text()) < lo:
                    hi = lo
            except ValueError:
                pass
            hi = max(lo, hi)
            app.s["fake_ping_min"], app.s["fake_ping_max"] = lo, hi
            for (key, ed), v in zip(pboxes, (lo, hi)):
                ed.blockSignals(True)
                ed.setText(str(v))
                ed.blockSignals(False)
            core.write_fake_ping(app.s)
            core.save_settings(app.s)

        fping.toggled.connect(fping_save)
        for _, ed in pboxes:
            ed.textChanged.connect(fping_save)
            ed.editingFinished.connect(fping_tidy)
        self.v.addWidget(c)
        app.set_graphics_card = c

        c, l = section(tr("files"))
        l.addWidget(Field(tr("server_dll"), d["server"] or "files\\Krypton.dll", s.get("server_dll", ""), lambda x: (app.set("server_dll", x), x or app.restore_files(quiet=True)), pick="file"))
        l.addWidget(Field(tr("client_dll"), d["client"] or "files\\KryptonClient.dll", s.get("client_dll", ""), lambda x: (app.set("client_dll", x), x or app.restore_files(quiet=True)), pick="file"))
        l.addWidget(Field(tr("auth_dll"), d["auth"] or "files\\Auth.dll", s.get("auth_dll", ""), lambda x: (app.set("auth_dll", x), x or app.restore_files(quiet=True)), pick="file"))
        l.addWidget(sep())
        l.addWidget(Field(tr("lawin_dir"), core.find_lawin(s) or "index.js", s.get("lawin_dir", ""), lambda x: app.set("lawin_dir", x), pick="dir"))
        l.addWidget(Field(tr("node_exe"), core.find_node(s) or tr("auto"), s.get("node_exe", ""), lambda x: app.set("node_exe", x), pick="file", filt="node.exe (node.exe)"))
        chk = btn(tr("check_dlls"), None, app.check_files)
        crow = QHBoxLayout()
        crow.addWidget(chk)
        crow.addStretch()
        l.addLayout(crow)
        self.v.addWidget(c)
        app.set_files_card = c

        c, l = section(tr("updates"))
        l.addWidget(Field(tr("update_url"), "https://…/manifest.json", s.get("update_url", ""), lambda x: app.set("update_url", x)))
        row = QHBoxLayout()
        row.addWidget(btn(tr("check_now"), None, lambda: app.check_update(manual=True)))
        row.addSpacing(10)
        row.addWidget(lbl(tr("installed", v=core.APP_VERSION), "faint"))
        row.addStretch()
        l.addLayout(row)
        self.v.addWidget(c)
        self.v.addStretch()


class LogPage(Page):
    COLORS = {"ok": GOOD, "warn": WARN, "error": BAD, "info": MUTED, "game": FAINT}

    def __init__(self, app):
        super().__init__(tr("log_title"), tr("log_sub"), scroll=False)
        self.app = app
        self.list = QListWidget()
        self.v.addWidget(self.list, 1)
        row = QHBoxLayout()
        row.addWidget(btn(tr("copy_all"), None, self.copy))
        row.addWidget(btn(tr("clear"), None, self.list.clear))
        row.addSpacing(10)
        self.game = QCheckBox(tr("game_output"))
        row.addWidget(self.game)
        row.addStretch()
        self.v.addLayout(row)
        for t, text, kind in app.log_lines:
            self._add(t, text, kind)

    def _add(self, t, text, kind):
        if kind == "game" and not self.game.isChecked():
            return
        it = QListWidgetItem(f"{t}  {text}")
        it.setForeground(QColor(self.COLORS.get(kind, MUTED)))
        self.list.addItem(it)
        if self.list.count() > 3000:
            self.list.takeItem(0)
        self.list.scrollToBottom()

    def copy(self):
        QApplication.clipboard().setText("\n".join(self.list.item(i).text() for i in range(self.list.count())))


# ---------------- window ----------------
EDGE = 5


class Launcher(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.s = core.load_settings()
        core.write_client_settings(self.s)   # keep KryptonClient's live settings file in sync
        i18n.LANG = self.s.get("language", "en")
        i18n.HOTKEY = HotkeyButton.combo_text(int(self.s.get("join_key", 0x4F)), int(self.s.get("join_mods", 1)))
        self.session = None
        self.log_lines = []
        self.br = Bridge()
        self.br.log.connect(self.on_log)
        self.br.state.connect(self.on_state)
        self.br.scanned.connect(self.on_scanned)
        self.br.scan_progress.connect(lambda t: self.library.status.setText(tr("scanning_in", p=t)))
        self.br.added.connect(self.on_added)
        self.br.update_found.connect(self.on_update_found)
        self.br.update_done.connect(self.on_update_done)
        self.br.net.connect(self.on_net)
        self.br.restored.connect(self.on_restored)
        self.net = {}                      # name_state
        self.friend_net = {}               # incoming / outgoing friend requests, error
        # friends come from the Krypton service now - drop entries typed in by hand in the test version
        self.s["friends"] = [f for f in self.s.get("friends", []) if "online" in f]
        self.name_edit = self.name_status = None

        self.setWindowTitle(core.APP_NAME)
        self.resize(1100, 720)
        self.setMinimumSize(920, 620)

        root = QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)
        self.bar = TitleBar(self)
        root.addWidget(self.bar)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.side = Sidebar()
        self.side.clicked.connect(self.select)
        body.addWidget(self.side)
        self.content = GlassBackground()
        self.content.setObjectName("content")
        self.content.setAttribute(Qt.WA_StyledBackground, True)
        cl = QVBoxLayout(self.content)
        cl.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        cl.addWidget(self.stack)
        body.addWidget(self.content, 1)
        root.addLayout(body, 1)

        self.build_pages()
        self.select(0, animate=False)
        if not self.s.get("first_scan_done"):
            QTimer.singleShot(400, self.scan)
        QTimer.singleShot(1500, self.check_update)
        QTimer.singleShot(1200, self.check_av)
        # Krypton service: reserves your name (every name exists only once)
        # fresh (re)install: the installer leaves first_run.ini - offer the tour again even if a name exists
        flag = os.path.join(core.BASE_DIR, "first_run.ini")
        if os.path.isfile(flag):
            try:
                os.remove(flag)
            except OSError:
                pass
            self.s["tutorial_done"] = False
        if self.s.get("name_chosen"):
            QTimer.singleShot(800, lambda: self.set_name(self.s.get("username", ""), quiet=True))
            if not self.s.get("tutorial_done"):
                QTimer.singleShot(900, self.ask_tutorial)
        else:
            QTimer.singleShot(300, self.ask_name)
        # friends: online status, what they're doing and friend requests through the Krypton service
        core.write_friends_file(self.s)
        self.presence_timer = QTimer(self, timeout=self.poll_presence)
        self.presence_timer.start(20000)
        QTimer.singleShot(2500, self.poll_presence)
        # builds deleted from the PC leave the library by themselves (a cheap folder check every few seconds)
        self.missing_timer = QTimer(self, timeout=self.check_missing_builds)
        self.missing_timer.start(4000)

    def build_pages(self):
        current = self.stack.currentIndex() if self.stack.count() else 0
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self.play = PlayPage(self)
        self.library = LibraryPage(self)
        self.builds = BuildsPage(self)
        self.friends = FriendsPage(self)
        self.settings = SettingsPage(self)
        self.logs = LogPage(self)
        for p in (self.play, self.library, self.builds, self.friends, self.settings, self.logs):
            self.stack.addWidget(p)
        for t, text, kind in self.log_lines[-6:]:
            if kind != "game":
                self.play.add_activity(text, kind)
        self.stack.setCurrentIndex(current)
        self.refresh()

    # ----- frame: outline + resize from the edges
    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(BG))
        p.setPen(QColor("#2a2f38"))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))

    def _edges(self, pos):
        r = self.rect()
        e = Qt.Edge(0)
        if self.isMaximized():
            return e
        if pos.x() <= EDGE:
            e |= Qt.LeftEdge
        if pos.x() >= r.width() - EDGE:
            e |= Qt.RightEdge
        if pos.y() <= EDGE:
            e |= Qt.TopEdge
        if pos.y() >= r.height() - EDGE:
            e |= Qt.BottomEdge
        return e

    @staticmethod
    def _cursor_for(e):
        if e in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge):
            return Qt.SizeFDiagCursor
        if e in (Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge):
            return Qt.SizeBDiagCursor
        if e & (Qt.LeftEdge | Qt.RightEdge):
            return Qt.SizeHorCursor
        if e & (Qt.TopEdge | Qt.BottomEdge):
            return Qt.SizeVerCursor
        return None

    def eventFilter(self, obj, ev):
        t = ev.type()
        tut = getattr(self, "tutorial", None)
        if tut and isinstance(obj, QWidget) and obj.window() is self and t in (
                ev.Type.MouseButtonPress, ev.Type.MouseButtonDblClick, ev.Type.KeyPress, ev.Type.Wheel):
            if not (obj is tut or tut.isAncestorOf(obj)):
                return True   # the tour is running: only its own button works
        if t in (ev.Type.MouseMove, ev.Type.MouseButtonPress) and isinstance(obj, QWidget) and obj.window() is self:
            edges = self._edges(self.mapFromGlobal(ev.globalPosition().toPoint()))
            cur = self._cursor_for(edges)
            if t == ev.Type.MouseMove and not ev.buttons():
                if cur:
                    QApplication.setOverrideCursor(cur) if QApplication.overrideCursor() is None else QApplication.changeOverrideCursor(cur)
                elif QApplication.overrideCursor() is not None:
                    QApplication.restoreOverrideCursor()
            elif t == ev.Type.MouseButtonPress and edges and ev.button() == Qt.LeftButton and self.windowHandle():
                self.windowHandle().startSystemResize(edges)
                return True
        return super().eventFilter(obj, ev)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, "tutorial", None):
            self.tutorial.setGeometry(self.rect())

    def changeEvent(self, e):
        if e.type() == e.Type.WindowStateChange:
            self.bar.update()
        if e.type() == e.Type.ActivationChange and self.isActiveWindow() and hasattr(self, "missing_timer"):
            QTimer.singleShot(0, self.check_missing_builds)   # back from Explorer: a deleted build goes away at once
        super().changeEvent(e)

    # ----- navigation with a short fade
    def select(self, i, animate=True):
        if animate and i != self.stack.currentIndex():
            page = self.stack.widget(i)
            eff = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(eff)
            anim = QPropertyAnimation(eff, b"opacity", page)
            anim.setDuration(140)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.finished.connect(lambda: page.setGraphicsEffect(None))
            self.stack.setCurrentIndex(i)
            anim.start()
        else:
            self.stack.setCurrentIndex(i)
        self.side.set_active(i, animate)

    def refresh(self):
        running = self.session is not None
        self.play.refresh(self.s, running)
        self.library.refresh(self.s)
        b = next((x for x in self.s["builds"] if x["path"] == self.s.get("selected")), None)
        self.side.footer = (f"Fortnite {b['version']}" if b else "")
        self.side.update()

    def apply_accent(self):
        """New accent color: restyle and repaint everything that is open right now."""
        QApplication.instance().setStyleSheet(make_qss())
        for w in QApplication.allWidgets():
            w.update()

    def set(self, key, value):
        self.s[key] = value
        core.save_settings(self.s)

    def refresh_play(self):
        self.play.refresh(self.s, self.session is not None)

    def set_language(self, code):
        if code == self.s.get("language"):
            return
        self.set("language", code)
        i18n.LANG = code
        self.build_pages()
        self.side.update()
        self.select(4, animate=False)

    # ----- library
    def add_folder(self, folder):
        self.library.status.setText(tr("checking"))
        threading.Thread(target=lambda: self.br.added.emit(*core.add_build(self.s, folder)), daemon=True).start()

    def on_added(self, entry, msg):
        if entry is None:
            self.library.status.setText("")
            inform(self, msg)
            return
        core.save_settings(self.s)
        self.on_log(tr("build_added_log", v=entry["version"], p=entry["path"]), "ok")
        self.refresh()
        self.library.status.setText(tr("added", v=entry["version"]))

    def scan(self):
        self.library.scan_btn.setVisible(False)
        self.library.status.setText(tr("scanning"))
        threading.Thread(target=lambda: self.br.scanned.emit(core.scan_for_builds(self.br.scan_progress.emit)), daemon=True).start()

    def on_scanned(self, found):
        before = len(self.s["builds"])
        for w in found:
            core.add_build(self.s, w)
        self.s["first_scan_done"] = True
        core.save_settings(self.s)
        new = len(self.s["builds"]) - before
        if found:
            self.on_log(tr("scan_done_log", n=len(found)), "ok")
        self.refresh()
        self.library.scan_btn.setVisible(True)
        self.library.status.setText(tr("found_n_new", n=len(found), k=new) if new else tr("found_n", n=len(found)))

    def choose(self, path):
        self.set("selected", path)
        self.refresh()

    def check_missing_builds(self):
        gone = [b["path"] for b in self.s["builds"] if b.get("path") and not os.path.isdir(b["path"])]
        for p in gone:
            self.on_log(tr("build_gone_log", p=p), "warn")
            self.remove(p)

    def remove(self, path):
        self.s["builds"] = [b for b in self.s["builds"] if b["path"] != path]
        if self.s.get("selected") == path:
            self.s["selected"] = self.s["builds"][0]["path"] if self.s["builds"] else ""
        core.save_settings(self.s)
        self.refresh()


    # ----- Krypton service
    def _bg(self, kind, fn):
        threading.Thread(target=lambda: self.br.net.emit(kind, fn()), daemon=True).start()

    def set_name(self, name, quiet=False):
        import re as _re
        if not _re.fullmatch(r"[A-Za-z0-9_\-]{3,16}", name or ""):
            self.net["name_state"] = "bad_name"
            self._name_ui()
            return
        if name == self.s.get("claimed_name") and not quiet:
            self.set("username", name)
            return
        self.net["name_state"] = "checking"
        self._name_ui()
        self._pending_name = name
        self._bg("claim", lambda: (name, core.claim_name(self.s, name)))

    def ask_name(self):
        first = not self.s.get("name_chosen")
        NameDialog(self).exec()
        if first and not self.s.get("tutorial_done"):
            QTimer.singleShot(200, self.ask_tutorial)
        if getattr(self, "settings", None) and self.name_edit:
            self.name_edit.setText(self.s.get("username", ""))
        self._name_ui()

    def check_files(self):
        missing = core.missing_shipped_dlls()
        if not missing:
            self.on_log(tr("check_ok"), "ok")
            inform(self, tr("check_ok"))
            return
        self.on_log(tr("check_missing", files=", ".join(missing)), "warn")
        self.restore_files()

    def restore_files(self, quiet=False):
        """Downloads shipped DLLs that are missing (deleted by accident or by an antivirus)."""
        if not core.missing_shipped_dlls():
            return
        self.on_log(tr("restore_busy"), "info")

        def work():
            r, f = core.restore_dlls()
            time.sleep(3)   # give an antivirus the chance to strike, so we can tell the person
            self.br.restored.emit(r, f)
        threading.Thread(target=work, daemon=True).start()

    def on_restored(self, restored, failed):
        if failed:
            self.on_log(tr("restore_fail", files=", ".join(failed)), "error")
        if restored:
            gone = [n for n in restored if n in core.missing_shipped_dlls()]
            if gone:
                self.on_log(tr("restore_gone"), "error")
                inform(self, tr("restore_gone"))
            else:
                self.on_log(tr("restore_ok", files=", ".join(restored)), "ok")
                inform(self, tr("restore_ok", files=", ".join(restored)))
        elif failed:
            inform(self, tr("restore_fail", files=", ".join(failed)))

    def check_av(self):
        missing = core.missing_shipped_dlls()
        if missing and not getattr(self, "tutorial", None):
            AVDialog(self, missing).exec()
        return bool(missing)

    def ask_tutorial(self):
        self.s["tutorial_done"] = True
        core.save_settings(self.s)
        if TutorialAsk(self).exec() == QDialog.Accepted:
            self.tutorial = TutorialOverlay(self)

    def end_tutorial(self):
        t = getattr(self, "tutorial", None)
        self.tutorial = None
        if t:
            t.timer.stop()
            t.deleteLater()
        self.select(0)

    def _name_ui(self):
        st = self.net.get("name_state", "")
        if self.name_status:
            col = {"reserved": GOOD, "taken": BAD, "bad_name": BAD, "limit": WARN, "offline": WARN}.get(st, MUTED)
            self.name_status.setStyleSheet(f"color: {col};")
            self.name_status.setText(tr("net_" + st) if st else "")

    # ----- friends: who is online and what they're doing (asked directly over Radmin)
    def my_activity(self):
        b = next((x for x in self.s.get("builds", []) if x["path"] == self.s.get("selected")), None)
        info = {"krypton": 1, "name": self.s.get("username", ""), "version": b["version"] if b else "", "state": "idle"}
        if self.session:
            info["state"] = "starting"
            cs = {}
            try:
                path = os.path.join(core.SNOW_DIR, "client-state.txt")
                if os.path.getmtime(path) >= getattr(self, "session_started", 0):
                    cs = core.read_client_state()
            except OSError:
                pass
            if cs.get("state") == "lobby":
                info["state"] = "lobby"
            elif cs.get("state") == "match":
                info["state"] = "creative" if cs.get("creative") == "1" else "match"
                if cs.get("remote") == "1" and cs.get("server", "-") != "-":
                    info["server"] = cs["server"]
        return info

    def poll_presence(self):
        """Every few seconds: tell the Krypton service you're online + what you're doing, get friends and requests."""
        act, rip = self.my_activity(), core.radmin_ip()
        self._bg("friends", lambda: core.friends_sync(self.s, act, rip))

    def friend_action(self, what, name, accept=False):
        fn = {"request": lambda: core.friend_request(self.s, name),
              "respond": lambda: core.friend_respond(self.s, name, accept),
              "remove": lambda: core.friend_remove(self.s, name)}[what]
        self._bg("friend_action", lambda: (what, name, accept, fn()))

    def on_net(self, kind, data):
        if kind == "claim":
            name, (ok, err) = data
            if ok:
                self.s["claimed_name"] = name
                self.s["name_chosen"] = True
                self.set("username", name)
                self.net["name_state"] = "reserved"
                QTimer.singleShot(500, self.poll_presence)
            elif err == "taken":
                self.net["name_state"] = "taken"
                old = self.s.get("claimed_name") or self.s.get("username", "")
                if self.name_edit and old and old != name:
                    self.name_edit.setText(old)
            elif err in ("bad_name", "limit", "offline", "no_service"):
                self.net["name_state"] = err
                if err != "bad_name":
                    self.set("username", name)   # can't check right now - play with it anyway
            self._name_ui()
        elif kind == "friends":
            j, err = data
            if not err and j and j.get("ok"):
                self.s["friends"] = j.get("friends", [])
                core.save_settings(self.s)
                core.write_friends_file(self.s)
                old_in = set(self.friend_net.get("incoming", []))
                self.friend_net = {"incoming": j.get("incoming", []), "outgoing": j.get("outgoing", []), "error": ""}
                new_in = [n for n in self.friend_net["incoming"] if n not in old_in]
                for n in new_in:
                    self.on_log(tr("fr_req_log", n=n), "info")
            else:
                self.friend_net["error"] = err or "offline"
            if getattr(self, "friends", None):
                self.friends.render()
                self.friends.update_radmin()
            self.side.badge = len(self.friend_net.get("incoming", []))
            self.side.update()
        elif kind == "friend_action":
            what, name, accept, (j, err) = data
            page = getattr(self, "friends", None)
            if page:
                if not err and j and j.get("ok"):
                    if what == "request":
                        n = j.get("name", name)
                        page.say(tr("fr_now_friends", n=n) if j.get("accepted") else tr("fr_sent", n=n), GOOD)
                        page.new_name.clear()
                    elif what == "respond":
                        page.say(tr("fr_now_friends", n=name) if accept else tr("fr_declined", n=name), GOOD if accept else None)
                    else:
                        page.say(tr("fr_removed", n=name))
                else:
                    key = "fr_err_" + (err or "offline")
                    page.say(tr(key, n=(j or {}).get("name", name)) if key in i18n.STR else tr("fr_err_offline"), BAD)
            self.poll_presence()

    # ----- play
    def toggle_play(self):
        if self.session:
            self.session.stop()
            self.session = None
            self.play.busy.set_on(False)
            self.refresh()
            return
        if self.check_av():
            self.on_log(tr("av_removed_log"), "error")
            return
        if not self.s.get("name_chosen") or not self.s.get("username"):
            self.on_log(tr("name_needed"), "warn")
            self.ask_name()
            if not self.s.get("name_chosen"):
                return
        if core.fortnite_running(self.s):
            # Fortnite from an earlier start is still open: don't open a second pair next to it
            if not ask(self, tr("already_running_q")):
                self.on_log(tr("already_running"), "warn")
                return
            core.kill_fortnite(self.s)
            time.sleep(1.5)
        for st in self.play.steps.values():
            st.set("off")
        self.session = core.Session(self.s, self.br.log.emit, self.br.state.emit)
        self.play.busy.set_on(True)
        core.write_client_settings(self.s)
        core.write_friends_file(self.s)
        self.session_started = time.time()
        self.session.start()
        self.refresh()

    def on_log(self, text, kind):
        entry = (time.strftime("%H:%M:%S"), text, kind)
        self.log_lines.append(entry)
        self.log_lines = self.log_lines[-3000:]
        self.logs._add(*entry)
        if kind != "game":
            self.play.add_activity(text, kind)

    def on_state(self, step, status):
        if step in self.play.steps:
            self.play.steps[step].set(status)
        steps = [w.status for w in self.play.steps.values()]
        self.play.busy.set_on(any(s in ("wait", "run") for s in steps))
        if self.session and status == "off" and step == "game" and self.session.stopping:
            self.session = None
            self.play.busy.set_on(False)
            self.refresh()

    # ----- update
    def check_update(self, manual=False):
        url = self.s.get("update_url", "")
        if not url:
            if manual:
                inform(self, tr("need_update_url"))
            return
        self._manual_update = manual
        threading.Thread(target=lambda: self.br.update_found.emit(*core.check_update(url)), daemon=True).start()

    def on_update_found(self, m, msg):
        manual = getattr(self, "_manual_update", False)
        if not m:
            if manual:
                inform(self, msg)
            return
        if not core.newer(str(m.get("version", "0"))):
            if manual:
                inform(self, tr("up_to_date", v=core.APP_VERSION))
            return
        if self.session:
            self.on_log(tr("update_later"), "info")
            return
        if ask(self, tr("update_available", v=m.get("version"), notes=m.get("notes", ""))):
            self.on_log(tr("downloading_update"), "info")
            threading.Thread(target=lambda: self.br.update_done.emit(*core.apply_update(m)), daemon=True).start()

    def on_update_done(self, ok, msg):
        self.on_log(msg, "ok" if ok else "error")
        if ok:
            inform(self, tr("restart_to_apply", msg=msg))
        else:
            inform(self, msg)

    def closeEvent(self, e):
        if getattr(self, "tutorial", None):
            e.ignore()          # can't close the window during the tour
            return
        if self.session:
            self.session.stop()
        try:
            core.kill_fortnite(self.s)   # also leftovers from earlier sessions
        except Exception:
            pass
        super().closeEvent(e)


if __name__ == "__main__":
    # errors and hangs end up in a file (pythonw has no console): %APPDATA%\TomsCustomLauncher\launcher-error.log
    try:
        import faulthandler, traceback
        _err = open(os.path.join(core.DATA_DIR, "launcher-error.log"), "w", encoding="utf-8", buffering=1)
        faulthandler.enable(_err)

        def _hook(t, v, tb):
            _err.write("".join(traceback.format_exception(t, v, tb)) + "\n")
        sys.excepthook = _hook
        faulthandler.dump_traceback_later(25, repeat=True, file=_err)   # stack every 25 s while the window is open (finds hangs)
    except Exception:
        pass
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    if core.IS_WIN:
        try:   # own taskbar entry + icon (instead of the Python one)
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Krypton.Launcher")
        except Exception:
            pass
    if not core.single_instance():
        sys.exit(0)   # the launcher is already open - it was brought to the front
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(os.path.join(core.FILES_DIR, "krypton.ico")))
    try:
        set_accent(core.load_settings().get("accent", DEFAULT_ACC))
    except Exception:
        set_accent(DEFAULT_ACC)
    app.setStyleSheet(make_qss())
    w = Launcher()
    app.installEventFilter(w)
    w.show()
    # settings option: DS4Windows together with the launcher (in the background, so the window opens right away)
    threading.Thread(target=lambda: core.start_ds4windows_at_launch(core.load_settings()), daemon=True).start()
    threading.Thread(target=lambda: core.start_radmin_at_launch(core.load_settings()), daemon=True).start()
    threading.Thread(target=core.lobby_loadout_watch, daemon=True).start()
    sys.exit(app.exec())
