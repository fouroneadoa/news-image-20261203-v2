#!/usr/bin/env python3
"""news-image-20261203 v2 — front page for Wednesday 3 December 2026 (UTC).

Stdlib only. Deterministic: identical bytes on every run, no network, no
clock, no randomness. Reads MAKEFUN_OUTPUT_DIR first, falls back to OUT_DIR.
Glyph outlines come from font_data.json (Liberation, extracted at build time
with fontTools); the renderer here is pure stdlib polygon fill + own PNG writer.

Frame: the mals620 news29 winning frame — navy top strip, serif masthead,
red 3-lead subhead, 6-number navy band, region chips summing to the total,
UTC timeline, 3 heroes (chart / map / scene), 10 mids with scenes, a world
map with numbered pins, ALSO ON in 3 columns, DATE CHECK, footer legend.
"""
import hashlib
import json
import math
import os
import struct
import sys
import zlib

W, H = 1024, 1024

# ---- palette ----
PAPER = (247, 243, 232)
NAVY = (13, 27, 62)
NAVY2 = (20, 38, 84)
INK = (16, 24, 48)
RED = (178, 28, 28)
RED2 = (201, 45, 45)
GRAY = (96, 96, 92)
LGRAY = (150, 148, 140)
WHITE = (255, 255, 255)
CARD = (255, 255, 255)
BORDER = (200, 196, 184)
SKY = (158, 198, 232)
SKY2 = (205, 226, 244)
SEA = (46, 110, 168)
LAND = (216, 205, 163)
GREEN = (46, 125, 62)
GOLD = (212, 164, 32)

buf = bytearray(W * H * 3)
for i in range(0, W * H * 3, 3):
    buf[i], buf[i + 1], buf[i + 2] = PAPER

BOXES = []  # text boxes (x0, y0, x1, y1) for the overlap assert
BOX_LABELS = []  # parallel: (text, font, size) for debugging overlaps
_scene_box = None
_scene_dirty = None


def _track(x0, y0, x1, y1):
    global _scene_dirty
    if _scene_dirty is not None:
        _scene_dirty[0] = min(_scene_dirty[0], x0)
        _scene_dirty[1] = min(_scene_dirty[1], y0)
        _scene_dirty[2] = max(_scene_dirty[2], x1)
        _scene_dirty[3] = max(_scene_dirty[3], y1)


def rect(x, y, w, h, color):
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(W, int(x + w)), min(H, int(y + h))
    if x1 <= x0 or y1 <= y0:
        return
    _track(x0, y0, x1 - 1, y1 - 1)
    row = bytes(color) * (x1 - x0)
    for yy in range(y0, y1):
        s = (yy * W + x0) * 3
        buf[s:s + (x1 - x0) * 3] = row


def fill_poly(pts, color):
    """Even-odd scanline fill. pts: list of (x, y) numbers."""
    pts = [(int(round(px)), int(round(py))) for px, py in pts]
    if len(pts) < 3:
        return
    _track(min(p[0] for p in pts), min(p[1] for p in pts),
           max(p[0] for p in pts), max(p[1] for p in pts))
    ymin = max(0, min(p[1] for p in pts))
    ymax = min(H, max(p[1] for p in pts))
    n = len(pts)
    r, g, b = color
    for y in range(ymin, ymax):
        xs = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if y0 == y1:
                continue
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            xa = max(0, int(math.ceil(xs[i])))
            xb = min(W, int(math.floor(xs[i + 1])))
            if xb < xa:
                continue
            s = (y * W + xa) * 3
            for _ in range(xa, xb + 1):
                buf[s] = r
                buf[s + 1] = g
                buf[s + 2] = b
                s += 3


def circle(cx, cy, r, color, n=28):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    fill_poly(pts, color)


def ring(cx, cy, r0, r1, color, n=28):
    for i in range(n):
        a0 = 2 * math.pi * i / n
        a1 = 2 * math.pi * (i + 1) / n
        fill_poly([(cx + r0 * math.cos(a0), cy + r0 * math.sin(a0)),
                   (cx + r1 * math.cos(a0), cy + r1 * math.sin(a0)),
                   (cx + r1 * math.cos(a1), cy + r1 * math.sin(a1)),
                   (cx + r0 * math.cos(a1), cy + r0 * math.sin(a1))], color)


def line(x0, y0, x1, y1, thick, color):
    dx, dy = x1 - x0, y1 - y0
    L = math.hypot(dx, dy)
    if L == 0:
        return
    nx, ny = -dy / L * thick / 2.0, dx / L * thick / 2.0
    fill_poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
               (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)


def vgrad(x, y, w, h, c1, c2, steps=10):
    for i in range(steps):
        t = i / (steps - 1)
        c = tuple(int(c1[k] + (c2[k] - c1[k]) * t) for k in range(3))
        rect(x, y + h * i / steps, w, h / steps + 1, c)


def scene_begin(box):
    global _scene_box, _scene_dirty
    _scene_box = box
    _scene_dirty = [10 ** 9, 10 ** 9, -1, -1]


def scene_end(name):
    global _scene_box, _scene_dirty
    box = _scene_box
    x0, y0, x1, y1 = box
    d = _scene_dirty
    _scene_box = None
    _scene_dirty = None
    if d[2] < 0:
        return
    assert d[0] >= x0 - 1 and d[1] >= y0 - 1 and d[2] <= x1 + 1 and d[3] <= y1 + 1, \
        "scene %s spills outside its box: dirty %s vs box %s" % (name, d, box)


# ---- fonts ----
_HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(_HERE, "font_data.json")) as f:
    _FD = json.load(f)
UPEM = _FD["upem"]
FONTS = _FD["fonts"]


def text_w(s, font, size, spacing=0.0):
    scale = size / UPEM
    w = 0.0
    for ch in s:
        g = FONTS[font].get(ch)
        if g is None:
            w += FONTS[font][" "]["w"] * scale
        else:
            w += g["w"] * scale
        w += spacing
    return w - (spacing if s else 0.0)


def draw_text(x, y, s, font="serif", size=12, color=INK, align="l", spacing=0.0):
    """Draw text with baseline at y. Returns width drawn."""
    scale = size / UPEM
    w = text_w(s, font, size, spacing)
    if align == "c":
        x -= w / 2.0
    elif align == "r":
        x -= w
    x0 = x
    for ch in s:
        g = FONTS[font].get(ch)
        if g is None:
            g = FONTS[font][" "]
        for contour in g["p"]:
            pts = [(x + px * scale, y - py * scale) for px, py in contour]
            fill_poly(pts, color)
        x += g["w"] * scale + spacing
    BOXES.append((x0, y - size * 0.78, x0 + w, y + size * 0.30))
    BOX_LABELS.append((s, font, size))
    return w


def wrap(s, font, size, maxw, spacing=0.0):
    lines, cur = [], ""
    for wd in s.split(" "):
        t = (cur + " " + wd).strip()
        if text_w(t, font, size, spacing) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def check_overlaps():
    bad = []
    for i in range(len(BOXES)):
        a = BOXES[i]
        for j in range(i + 1, len(BOXES)):
            b = BOXES[j]
            ox = min(a[2], b[2]) - max(a[0], b[0])
            oy = min(a[3], b[3]) - max(a[1], b[1])
            if ox > 0.5 and oy > 0.5:
                bad.append((i, j, round(ox, 1), round(oy, 1),
                            BOX_LABELS[i], BOX_LABELS[j]))
    assert not bad, "text overlaps: %s" % (bad[:10],)
    return len(BOXES)


def apply_grain():
    """Deterministic adaptive grain, delta in [-4, 4] from a hash of (x, y).
    Invisible at 2x zoom (L-NF44) but breaks up flat areas so the page does
    not read as a flat digital print. Same bytes on every run."""
    tile = 256
    deltas = []
    for ty in range(tile):
        row = []
        for tx in range(tile):
            hsh = (tx * 374761393 + ty * 668265263) & 0xFFFFFFFF
            hsh ^= hsh >> 13
            row.append((hsh % 9) - 4)
        deltas.append(row)
    b = buf
    for y in range(H):
        drow = deltas[y % tile]
        base = y * W * 3
        di = 0
        for x in range(W):
            d = drow[di]
            di += 1
            if di == tile:
                di = 0
            if d:
                i = base + x * 3
                v = b[i] + d
                b[i] = 0 if v < 0 else (255 if v > 255 else v)
                v = b[i + 1] + d
                b[i + 1] = 0 if v < 0 else (255 if v > 255 else v)
                v = b[i + 2] + d
                b[i + 2] = 0 if v < 0 else (255 if v > 255 else v)


# ---- PNG writer (stdlib only) ----
def _chunk(tag, data):
    c = struct.pack(">I", len(data)) + tag + data
    return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---- scene helpers ----
def _nx(x, w, f):
    return x + w * f


def _ny(y, h, f):
    return y + h * f


def sky(x, y, w, h):
    vgrad(x, y, w, h, (168, 205, 235), (222, 236, 246), 8)


def sun(x, y, r):
    circle(x, y, r, (240, 196, 66))
    circle(x, y, r * 0.7, (244, 214, 110))


def cloud(x, y, s, color=(255, 255, 255)):
    circle(x, y, s * 0.55, color)
    circle(x + s * 0.5, y + s * 0.08, s * 0.45, color)
    circle(x - s * 0.5, y + s * 0.1, s * 0.4, color)
    rect(x - s * 0.9, y, s * 1.8, s * 0.45, color)


def smoke(x, y, s):
    for dx, dy, r, c in [(0, 0, 0.5, (120, 120, 118)),
                         (0.5, -0.6, 0.42, (140, 140, 138)),
                         (-0.5, -0.5, 0.38, (105, 105, 103)),
                         (0.9, -1.2, 0.34, (160, 160, 158)),
                         (-0.9, -1.0, 0.3, (150, 150, 148))]:
        circle(x + dx * s, y + dy * s, r * s, c)


def mountain(x, y, w, h, color, snow=True):
    fill_poly([(x, y + h), (x + w / 2, y), (x + w, y + h)], color)
    if snow:
        fill_poly([(x + w / 2 - w * 0.16, y + h * 0.34),
                   (x + w / 2, y), (x + w / 2 + w * 0.16, y + h * 0.34),
                   (x + w / 2 + w * 0.07, y + h * 0.42),
                   (x + w / 2, y + h * 0.32),
                   (x + w / 2 - w * 0.07, y + h * 0.42)], WHITE)


def tent(x, y, w, h, color):
    fill_poly([(x, y + h), (x + w / 2, y), (x + w, y + h)], color)
    fill_poly([(x + w / 2 - w * 0.1, y + h), (x + w / 2 - w * 0.1, y + h * 0.55),
               (x + w / 2 + w * 0.1, y + h * 0.55), (x + w / 2 + w * 0.1, y + h)],
              (60, 48, 40))


def cross(x, y, s, color=RED):
    rect(x - s * 0.16, y - s * 0.5, s * 0.32, s, color)
    rect(x - s * 0.5, y - s * 0.16, s, s * 0.32, color)


# ---- scenes (each draws strictly inside its box) ----
def scene_mall(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    cloud(x + w * 0.2, y + h * 0.16, h * 0.14)
    # mall facade
    bx, by, bw, bh = x + w * 0.06, y + h * 0.42, w * 0.88, h * 0.5
    rect(bx, by, bw, bh, (178, 172, 158))
    rect(bx, by, bw, h * 0.07, (120, 116, 108))
    rect(bx, by + h * 0.07, bw, 2, RED2)
    for i in range(6):
        wx = bx + bw * (0.05 + i * 0.16)
        rect(wx, by + h * 0.16, bw * 0.1, h * 0.2, (70, 90, 120))
    # broken dark section, right side
    rect(bx + bw * 0.72, by + h * 0.12, bw * 0.24, h * 0.34, (52, 48, 46))
    fill_poly([(bx + bw * 0.72, by + h * 0.12), (bx + bw * 0.84, by - h * 0.02),
               (bx + bw * 0.96, by + h * 0.12)], (52, 48, 46))
    smoke(bx + bw * 0.84, by - h * 0.02, h * 0.16)
    # ground + rubble + ambulance
    rect(x, y + h * 0.92, w, h * 0.08, (96, 92, 84))
    rect(bx + bw * 0.05, y + h * 0.86, bw * 0.2, h * 0.06, (110, 106, 98))
    rect(bx + bw * 0.3, y + h * 0.88, bw * 0.14, h * 0.04, (120, 116, 108))
    ax = x + w * 0.62
    rect(ax, y + h * 0.78, w * 0.24, h * 0.14, WHITE)
    rect(ax, y + h * 0.78, w * 0.24, h * 0.04, RED)
    rect(ax + w * 0.03, y + h * 0.84, w * 0.05, h * 0.05, (70, 90, 120))
    rect(ax + w * 0.12, y + h * 0.84, w * 0.05, h * 0.05, (70, 90, 120))
    cross(ax + w * 0.2, y + h * 0.85, h * 0.07)
    circle(ax + w * 0.05, y + h * 0.93, h * 0.035, (30, 30, 30))
    circle(ax + w * 0.2, y + h * 0.93, h * 0.035, (30, 30, 30))
    scene_end("mall")


def scene_kim_map(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    rect(x, y, w, h, (168, 200, 226))
    china = [(0.10, 0.10), (0.30, 0.03), (0.50, 0.06), (0.68, 0.02),
             (0.80, 0.10), (0.86, 0.22), (0.82, 0.35), (0.88, 0.45),
             (0.80, 0.55), (0.72, 0.62), (0.60, 0.70), (0.45, 0.78),
             (0.30, 0.72), (0.18, 0.55), (0.10, 0.35), (0.08, 0.20)]
    # darker outline: same polygon scaled 1.05 about its centroid
    cx0 = sum(p[0] for p in china) / len(china)
    cy0 = sum(p[1] for p in china) / len(china)
    big = [(cx0 + (fx - cx0) * 1.05, cy0 + (fy - cy0) * 1.05)
           for fx, fy in china]
    fill_poly([(_nx(x, w, fx), _ny(y, h, fy)) for fx, fy in big],
              (150, 132, 88))
    fill_poly([(_nx(x, w, fx), _ny(y, h, fy)) for fx, fy in china], LAND)
    korea = [(0.78, 0.30), (0.84, 0.32), (0.83, 0.45), (0.77, 0.44)]
    fill_poly([(_nx(x, w, fx), _ny(y, h, fy)) for fx, fy in korea], LAND)
    for fx, fy, fr in [(0.90, 0.20, 0.04), (0.94, 0.35, 0.05), (0.92, 0.50, 0.035)]:
        circle(_nx(x, w, fx), _ny(y, h, fy), w * fr + 1.5, (150, 132, 88))
        circle(_nx(x, w, fx), _ny(y, h, fy), w * fr, LAND)
    draw_text(_nx(x, w, 0.42), _ny(y, h, 0.48), "CHINA", "sans-bold", 11,
              (120, 100, 60), "c")
    bj = (_nx(x, w, 0.66), _ny(y, h, 0.22))
    tj = (_nx(x, w, 0.70), _ny(y, h, 0.27))
    kb = (_nx(x, w, 0.79), _ny(y, h, 0.38))
    line(bj[0], bj[1], tj[0], tj[1], 4, RED)
    line(tj[0], tj[1], kb[0], kb[1], 4, RED)
    fill_poly([(kb[0], kb[1] - 7), (kb[0] + 7, kb[1] + 5), (kb[0] - 7, kb[1] + 5)], RED)
    circle(bj[0], bj[1], 5, NAVY)
    circle(bj[0], bj[1], 2.5, WHITE)
    circle(tj[0], tj[1], 4, NAVY)
    # armoured train on the route
    tx, ty = (bj[0] + tj[0]) / 2 + 4, (bj[1] + tj[1]) / 2 + 8
    rect(tx - 14, ty - 6, 28, 11, (40, 44, 58))
    rect(tx - 14, ty - 6, 28, 3, (212, 164, 32))
    for i in range(3):
        rect(tx - 10 + i * 9, ty - 2, 5, 5, (168, 205, 235))
    circle(tx - 9, ty + 6, 2.5, (20, 20, 20))
    circle(tx + 9, ty + 6, 2.5, (20, 20, 20))
    draw_text(bj[0] - 4, bj[1] - 9, "BEIJING", "sans-bold", 9, NAVY, "r")
    draw_text(tj[0] + 8, tj[1] + 3, "TIANJIN", "sans-bold", 9, NAVY, "l")
    draw_text(x + w - 4, y + h - 6, "N. KOREA", "sans-bold", 9, NAVY, "r")
    scene_end("kim_map")


def scene_elnino(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    sun(x + w * 0.78, y + h * 0.2, h * 0.13)
    # sea: smooth sine waves, layered
    rect(x, y + h * 0.62, w, h * 0.38, SEA)
    for i, yy in enumerate([0.68, 0.77, 0.86, 0.94]):
        c = (70, 140, 190) if i % 2 == 0 else (36, 96, 150)
        yb = _ny(y, h, yy)
        pts = [(x, yb)]
        for k in range(33):
            fx = k / 32.0
            pts.append((_nx(x, w, fx),
                        yb + 4.5 * math.sin(2 * math.pi * (fx * 2.2 + i * 0.35))))
        pts.append((x + w, yb))
        pts.append((x + w, y + h))
        pts.append((x, y + h))
        fill_poly(pts, c)
    # rain
    for i in range(7):
        rx = x + w * (0.55 + i * 0.06)
        line(rx, y + h * 0.08, rx - 5, y + h * 0.24, 2, (120, 170, 210))
    # thermometer, left
    tx = x + w * 0.2
    ty0, ty1 = y + h * 0.12, y + h * 0.86
    rect(tx - 4, ty0, 8, ty1 - ty0, WHITE)
    rect(tx - 5, ty0 - 1, 10, 3, (90, 90, 90))
    circle(tx, ty1, 13, WHITE)
    circle(tx, ty1, 10, RED)
    rect(tx - 2.5, ty0 + (ty1 - ty0) * 0.30, 5, (ty1 - ty0) * 0.70, RED)
    for i in range(5):
        yy = ty0 + (ty1 - ty0) * i / 4.0
        line(tx + 4, yy, tx + 11, yy, 1.5, (90, 90, 90))
    draw_text(tx + 16, ty0 + 8, "+2.05C", "sans-bold", 13, RED, "l")
    draw_text(tx + 16, ty0 + 24, "NOV", "sans-bold", 10, NAVY, "l")
    scene_end("elnino")


def scene_hormuz(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    rect(x, y + h * 0.55, w, h * 0.45, SEA)
    fill_poly([(x, y + h * 0.55), (x + w * 0.18, y + h * 0.30),
               (x + w * 0.30, y + h * 0.55)], (150, 138, 110))
    fill_poly([(x + w, y + h * 0.55), (x + w * 0.82, y + h * 0.32),
               (x + w * 0.70, y + h * 0.55)], (150, 138, 110))
    # tanker
    hx = x + w * 0.22
    hy = y + h * 0.62
    fill_poly([(hx, hy), (hx + w * 0.55, hy), (hx + w * 0.50, hy + h * 0.2),
               (hx + w * 0.05, hy + h * 0.2)], (140, 40, 36))
    for i in range(4):
        rect(hx + w * (0.08 + i * 0.12), hy - h * 0.14, w * 0.09, h * 0.14,
             (212, 164, 32) if i % 2 == 0 else (46, 125, 62))
    rect(hx + w * 0.55, hy - h * 0.2, w * 0.05, h * 0.2, (240, 240, 240))
    smoke(hx + w * 0.57, hy - h * 0.2, h * 0.12)
    line(x + w * 0.1, y + h * 0.86, x + w * 0.9, y + h * 0.86, 2, (120, 170, 210))
    scene_end("hormuz")


def scene_nepal(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    mountain(x + w * 0.02, y + h * 0.30, w * 0.42, h * 0.62, (90, 110, 140))
    mountain(x + w * 0.34, y + h * 0.14, w * 0.46, h * 0.78, (70, 90, 120))
    mountain(x + w * 0.66, y + h * 0.38, w * 0.34, h * 0.54, (110, 128, 155))
    rect(x, y + h * 0.9, w, h * 0.1, (70, 110, 70))
    # prayer flags
    line(x + w * 0.08, y + h * 0.10, x + w * 0.92, y + h * 0.22, 1.5, (60, 60, 60))
    cols = [RED, GOLD, (46, 125, 62), (240, 240, 240), (46, 110, 168)]
    for i in range(5):
        fx = 0.12 + i * 0.18
        fy = 0.10 + (0.22 - 0.10) * (fx - 0.08) / 0.84
        fill_poly([(_nx(x, w, fx), _ny(y, h, fy)),
                   (_nx(x, w, fx + 0.09), _ny(y, h, fy + 0.014)),
                   (_nx(x, w, fx + 0.045), _ny(y, h, fy + 0.10))], cols[i])
    scene_end("nepal")


def scene_india(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    # parliament, left 55%
    bx, by = x + w * 0.04, y + h * 0.34
    bw, bh = w * 0.52, h * 0.58
    rect(bx, by + bh * 0.55, bw, bh * 0.45, (196, 182, 150))
    for i in range(4):
        rect(bx + bw * (0.07 + i * 0.24), by + bh * 0.18, bw * 0.08, bh * 0.42,
             (226, 216, 190))
    rect(bx, by + bh * 0.10, bw, bh * 0.1, (196, 182, 150))
    fill_poly([(bx + bw * 0.25, by + bh * 0.10), (bx + bw * 0.5, by - bh * 0.18),
               (bx + bw * 0.75, by + bh * 0.10)], (178, 164, 132))
    circle(bx + bw * 0.5, by - bh * 0.06, min(bw * 0.12, h * 0.16),
           (178, 164, 132))
    # mini bar chart 177 vs 65, right side (heights proportional 177:65)
    cx = x + w * 0.62
    rect(cx, y + h * 0.60, w * 0.12, h * 0.30, NAVY2)
    rect(cx + w * 0.15, y + h * 0.79, w * 0.12, h * 0.11, RED2)
    rect(cx - w * 0.02, y + h * 0.90, w * 0.34, 2, GRAY)
    draw_text(cx + w * 0.06, y + h * 0.56, "177", "sans-bold", 9, NAVY, "c")
    draw_text(cx + w * 0.21, y + h * 0.75, "65", "sans-bold", 9, NAVY, "c")
    scene_end("india")


def scene_clipper(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    rect(x, y, w, h, (8, 12, 28))
    for sx, sy, sr in [(0.12, 0.18, 1.5), (0.3, 0.1, 1.2), (0.55, 0.22, 1.5),
                       (0.78, 0.12, 1.2), (0.9, 0.3, 1.5), (0.2, 0.45, 1.0),
                       (0.68, 0.5, 1.2), (0.45, 0.08, 1.0)]:
        circle(_nx(x, w, sx), _ny(y, h, sy), sr, WHITE)
    # Jupiter, banded
    jx, jy, jr = x + w * 0.72, y + h * 0.42, h * 0.34
    circle(jx, jy, jr, (210, 170, 120))
    for dy, c in [(-0.55, (190, 140, 95)), (-0.18, (225, 195, 150)),
                  (0.2, (185, 130, 90)), (0.55, (220, 185, 140))]:
        fill_poly([(jx - jr, jy + jr * dy), (jx + jr, jy + jr * dy),
                   (jx + jr, jy + jr * dy + jr * 0.18),
                   (jx - jr, jy + jr * dy + jr * 0.18)], c)
    circle(jx + jr * 0.3, jy + jr * 0.25, jr * 0.16, (200, 90, 60))
    # spacecraft
    sx, sy = x + w * 0.30, y + h * 0.55
    rect(sx - w * 0.16, sy - 4, w * 0.12, 8, (120, 150, 190))
    rect(sx + w * 0.04, sy - 4, w * 0.12, 8, (120, 150, 190))
    fill_poly([(sx - w * 0.05, sy - 9), (sx + w * 0.05, sy - 9),
               (sx + w * 0.03, sy + 9), (sx - w * 0.03, sy + 9)], (220, 225, 230))
    circle(sx, sy - 11, 4, GOLD)
    line(sx + w * 0.05, sy, sx + w * 0.16, sy + h * 0.12, 2, (240, 200, 80))
    scene_end("clipper")


def scene_gaza(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    cloud(x + w * 0.7, y + h * 0.14, h * 0.16, (210, 210, 208))
    rect(x, y + h * 0.78, w, h * 0.22, (196, 178, 140))
    tent(x + w * 0.04, y + h * 0.42, w * 0.3, h * 0.4, (240, 238, 230))
    tent(x + w * 0.36, y + h * 0.34, w * 0.32, h * 0.48, (228, 224, 210))
    tent(x + w * 0.68, y + h * 0.46, w * 0.28, h * 0.36, (240, 238, 230))
    cross(x + w * 0.52, y + h * 0.52, h * 0.11)
    for i in range(5):
        rx = x + w * (0.1 + i * 0.2)
        line(rx, y + h * 0.05, rx - 4, y + h * 0.2, 2, (120, 170, 210))
    scene_end("gaza")


def scene_huang(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    # capitol dome
    bx = x + w * 0.5
    fill_poly([(bx - w * 0.3, y + h * 0.55), (bx + w * 0.3, y + h * 0.55),
               (bx + w * 0.3, y + h * 0.92), (bx - w * 0.3, y + h * 0.92)],
              (226, 216, 190))
    circle(bx, y + h * 0.52, min(w * 0.13, h * 0.28), (226, 216, 190))
    rect(bx - 2, y + h * 0.30, 4, h * 0.1, (120, 116, 108))
    circle(bx, y + h * 0.28, 3, GOLD)
    for i in range(4):
        rect(bx - w * 0.24 + i * w * 0.13, y + h * 0.6, w * 0.05, h * 0.3,
             (196, 182, 150))
    # hearing desk + witness
    rect(x + w * 0.08, y + h * 0.78, w * 0.84, h * 0.14, (120, 80, 50))
    circle(x + w * 0.5, y + h * 0.68, h * 0.07, (220, 190, 160))
    fill_poly([(x + w * 0.44, y + h * 0.78), (x + w * 0.56, y + h * 0.78),
               (x + w * 0.53, y + h * 0.72), (x + w * 0.47, y + h * 0.72)],
              (40, 44, 58))
    scene_end("huang")


def scene_riyadh(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    vgrad(x, y, w, h, (240, 200, 130), (245, 225, 180), 6)
    # Kingdom Centre tower with arch
    tx = x + w * 0.42
    rect(tx, y + h * 0.18, w * 0.16, h * 0.74, (120, 130, 150))
    fill_poly([(tx, y + h * 0.18), (tx + w * 0.08, y + h * 0.06),
               (tx + w * 0.16, y + h * 0.18)], (120, 130, 150))
    rect(tx + w * 0.05, y + h * 0.24, w * 0.06, h * 0.06, SKY)
    for i, (fx, fw, fh) in enumerate([(0.08, 0.14, 0.55), (0.62, 0.12, 0.68),
                                     (0.78, 0.14, 0.45)]):
        rect(x + w * fx, y + h * (0.92 - fh), w * fw, h * fh, (150, 155, 165))
        for r in range(3):
            rect(x + w * (fx + 0.02), y + h * (0.92 - fh + 0.08 + r * 0.14),
                 w * (fw - 0.04), h * 0.05, (240, 220, 140))
    smoke(tx + w * 0.08, y + h * 0.20, h * 0.08)
    rect(x, y + h * 0.92, w, h * 0.08, (96, 92, 84))
    scene_end("riyadh")


def scene_pope(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    sun(x + w * 0.82, y + h * 0.16, h * 0.1)
    # St Peter's dome + colonnade
    bx = x + w * 0.5
    rect(bx - w * 0.42, y + h * 0.62, w * 0.84, h * 0.3, (226, 216, 190))
    circle(bx, y + h * 0.60, min(w * 0.2, h * 0.32), (210, 198, 170))
    rect(bx - 2, y + h * 0.32, 4, h * 0.1, (120, 116, 108))
    for i in range(6):
        rect(bx - w * 0.38 + i * w * 0.14, y + h * 0.66, w * 0.04, h * 0.24,
             (196, 182, 150))
    # crowd dots
    for i in range(9):
        circle(x + w * (0.1 + i * 0.1), y + h * 0.95, 2.5,
               (40, 44, 58) if i % 2 else (120, 40, 36))
    scene_end("pope")


def scene_court(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    bx = x + w * 0.5
    fill_poly([(bx - w * 0.36, y + h * 0.34), (bx, y + h * 0.14),
               (bx + w * 0.36, y + h * 0.34)], (226, 216, 190))
    for i in range(4):
        rect(bx - w * 0.30 + i * w * 0.17, y + h * 0.36, w * 0.06, h * 0.4,
             (240, 234, 220))
    rect(bx - w * 0.36, y + h * 0.76, w * 0.72, h * 0.05, (196, 182, 150))
    rect(bx - w * 0.42, y + h * 0.81, w * 0.84, h * 0.05, (178, 164, 132))
    rect(bx - w * 0.46, y + h * 0.86, w * 0.92, h * 0.06, (160, 146, 116))
    # gavel, lower right
    gx, gy = x + w * 0.78, y + h * 0.56
    rect(gx - 12, gy - 3, 24, 7, (120, 80, 50))
    line(gx - 2, gy + 4, gx + 10, gy + 13, 3, (120, 80, 50))
    rect(gx - 16, gy + 11, 32, 4, (90, 60, 40))
    scene_end("court")


def scene_berlin(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    cloud(x + w * 0.2, y + h * 0.14, h * 0.12)
    # Brandenburg Gate
    gx = x + w * 0.5
    rect(gx - w * 0.40, y + h * 0.30, w * 0.80, h * 0.10, (210, 198, 170))
    for i in range(6):
        rect(gx - w * 0.36 + i * w * 0.145, y + h * 0.40, w * 0.06, h * 0.48,
             (226, 216, 190))
    rect(gx - w * 0.44, y + h * 0.88, w * 0.88, h * 0.05, (196, 182, 150))
    # quadriga hint
    circle(gx, y + h * 0.24, h * 0.05, (60, 60, 60))
    rect(gx - w * 0.06, y + h * 0.20, w * 0.12, h * 0.05, (60, 60, 60))
    # flags
    line(x + w * 0.08, y + h * 0.55, x + w * 0.08, y + h * 0.88, 2, (90, 90, 90))
    fill_poly([(x + w * 0.08, y + h * 0.55), (x + w * 0.20, y + h * 0.58),
               (x + w * 0.08, y + h * 0.62)], (30, 30, 30))
    fill_poly([(x + w * 0.08, y + h * 0.62), (x + w * 0.20, y + h * 0.65),
               (x + w * 0.08, y + h * 0.68)], RED)
    fill_poly([(x + w * 0.08, y + h * 0.68), (x + w * 0.20, y + h * 0.71),
               (x + w * 0.08, y + h * 0.74)], GOLD)
    scene_end("berlin")


# ---- world map (coarse lon/lat polygons, equirectangular) ----
CONTINENTS = [
    [(-168, 66), (-150, 70), (-135, 69), (-125, 71), (-115, 68), (-100, 68),
     (-90, 69), (-82, 66), (-78, 71), (-70, 62), (-65, 60), (-60, 55),
     (-55, 52), (-60, 47), (-65, 44), (-70, 42), (-75, 36), (-80, 32),
     (-81, 26), (-84, 30), (-89, 29), (-97, 26), (-102, 22), (-105, 20),
     (-95, 16), (-90, 14), (-83, 9), (-79, 9), (-85, 11), (-92, 15),
     (-100, 18), (-107, 24), (-114, 29), (-120, 34), (-125, 42), (-124, 48),
     (-130, 55), (-140, 60), (-152, 58), (-162, 58)],
    [(-79, 9), (-72, 12), (-62, 10), (-52, 5), (-50, 0), (-44, -3),
     (-35, -8), (-38, -15), (-40, -22), (-48, -27), (-55, -34), (-62, -40),
     (-66, -45), (-70, -50), (-74, -53), (-73, -46), (-72, -36), (-71, -28),
     (-70, -18), (-76, -13), (-80, -6), (-81, -1)],
    [(-10, 36), (-9, 43), (-2, 44), (-4, 48), (-1, 50), (2, 51), (5, 53),
     (8, 57), (10, 59), (6, 60), (10, 58), (18, 56), (21, 55), (24, 58),
     (27, 60), (23, 64), (18, 69), (25, 71), (31, 70), (38, 68), (42, 66),
     (40, 61), (35, 58), (30, 56), (28, 55), (24, 58), (21, 55), (18, 54),
     (13, 54), (8, 55), (8, 53), (4, 52), (0, 50), (-3, 48), (-5, 44),
     (-9, 38)],
    [(-6, 35), (0, 36), (10, 37), (11, 34), (15, 32), (22, 33), (30, 31),
     (34, 28), (35, 23), (37, 18), (40, 15), (43, 12), (48, 11), (51, 10),
     (46, 4), (41, 0), (40, -8), (36, -16), (33, -24), (29, -31), (25, -34),
     (19, -35), (16, -29), (13, -18), (12, -10), (9, -1), (9, 4), (4, 6),
     (-3, 5), (-8, 5), (-13, 8), (-17, 12), (-16, 18), (-14, 24), (-10, 30)],
    [(38, 68), (45, 68), (52, 69), (60, 70), (68, 72), (75, 73), (82, 73),
     (90, 75), (98, 76), (105, 77), (112, 74), (120, 73), (128, 72),
     (135, 72), (142, 71), (150, 70), (158, 68), (162, 64), (160, 60),
     (158, 55), (156, 52), (150, 59), (144, 55), (141, 50), (140, 44),
     (135, 42), (130, 38), (127, 35), (122, 32), (121, 28), (116, 23),
     (111, 20), (108, 15), (105, 10), (101, 8), (99, 10), (97, 14),
     (94, 17), (91, 22), (88, 22), (86, 20), (82, 17), (80, 14), (77, 8),
     (75, 12), (72, 20), (68, 22), (65, 25), (61, 25), (58, 26), (55, 27),
     (52, 28), (50, 30), (48, 30), (44, 29), (42, 27), (40, 30), (38, 33),
     (36, 36), (33, 36), (30, 36), (27, 37), (25, 38), (23, 39), (22, 40)],
    [(114, -22), (114, -30), (115, -34), (120, -34), (124, -33), (129, -32),
     (132, -32), (135, -35), (138, -35), (140, -38), (145, -38), (150, -37),
     (153, -32), (153, -27), (150, -23), (146, -19), (143, -15), (142, -11),
     (137, -12), (135, -15), (132, -12), (129, -14), (126, -14), (122, -17),
     (118, -20)],
]


def project(lon, lat, mx, my, mw, mh):
    return (mx + (lon + 180.0) / 360.0 * mw,
            my + (90.0 - lat) / 150.0 * mh)


def draw_world_map(mx, my, mw, mh):
    rect(mx, my, mw, mh, (205, 223, 238))
    for cont in CONTINENTS:
        fill_poly([project(lon, lat, mx, my, mw, mh) for lon, lat in cont], LAND)


def draw_pin(mx, my, mw, mh, num, lon, lat, dx=0, dy=0):
    px, py = project(lon, lat, mx, my, mw, mh)
    px += dx
    py += dy
    circle(px, py, 8, RED)
    circle(px, py, 8, RED)
    draw_text(px, py + 3.5, str(num), "sans-bold", 10, WHITE, "c")


# ---- story data (all facts verified; see progress file) ----
HEROES = [
    dict(num=1, region="EUROPE", kicker="KYIV | WAR IN UKRAINE", tag="CONFIRMED",
         head="Kyiv counts its dead, then is hit again",
         body="A day after 24 died across Ukraine, a strike on the Oasis mall "
              "killed 4 and wounded 36.",
         src="Klitschko - AP - Reuters", lon=30.5, lat=50.4, dx=-7, dy=-5,
         scene="mall_chart"),
    dict(num=2, region="EAST ASIA", kicker="BEIJING | KIM'S RETURN", tag="CONFIRMED",
         head="Kim heads home as Seoul keeps wife's term",
         body="Kim ended his Beijing visit by armoured train, hours after "
              "Seoul upheld his wife's term.",
         src="KCNA - Yonhap - AP", lon=116.4, lat=39.9, dx=0, dy=0,
         scene="kim_map"),
    dict(num=3, region="GLOBAL", kicker="WMO | CLIMATE", tag="OFFICIAL",
         head="Strongest El Nino on record",
         body="Strongest El Nino ever measured, the WMO says. November ran "
              "2.05C above pre-industrial, a first.",
         src="WMO - Reuters - BBC", lon=180, lat=-5, dx=-12, dy=0,
         scene="elnino"),
]

MIDS = [
    dict(num=4, region="MIDDLE EAST", kicker="HORMUZ | SHIPPING", tag="CLAIM",
         head="Iran claims mine hit a tanker",
         body="Iran claims a mine hit a tanker.",
         src="Rudaw - CNBC", lon=56.5, lat=26.5, dx=6, dy=0, scene="hormuz",
         extra="CLAIMED vs REAL"),
    dict(num=5, region="SOUTH ASIA", kicker="NEPAL | DISASTER", tag="OFFICIAL",
         head="Nepal declares 3,915 dead",
         body="August's flood missing declared dead; families can claim "
              "certificates.",
         src="AP - Nepal Disaster Authority", lon=84, lat=28, dx=7, dy=-5,
         scene="nepal"),
    dict(num=6, region="SOUTH ASIA", kicker="INDIA | PARLIAMENT", tag="CONFIRMED",
         head="India backs raising cap to 850",
         body="Rajya Sabha backed 177-65 raising the Lok Sabha cap from "
              "550 to 850.",
         src="Rajya Sabha - AP", lon=77, lat=28.6, dx=-7, dy=4, scene="india"),
    dict(num=7, region="GLOBAL", kicker="JUPITER | SPACE", tag="OFFICIAL",
         head="Clipper flies by at 20:14 UTC",
         body="Flyby at 20:14 UTC, 3,200 km up, west of Africa, bound for "
              "Jupiter.",
         src="NASA/JPL - AP", lon=-20, lat=0, dx=0, dy=0, scene="clipper"),
    dict(num=8, region="MIDDLE EAST", kicker="GAZA | STORM", tag="REPORTED",
         head="Storm floods 20,000+ Gaza tents",
         body="Rain floods thousands of shelters; families wade through "
              "water.",
         src="Reuters - Gaza media office", lon=34.5, lat=31.5, dx=-15, dy=7,
         scene="gaza"),
    dict(num=9, region="NORTH AMERICA", kicker="WASHINGTON | CHIPS", tag="CONFIRMED",
         head="Huang grilled for four hours",
         body="Huang says chips are smuggled to China; Lutnick faces a "
              "subpoena.",
         src="AP - CBS - Senate Banking C'tee", lon=-77, lat=38.9, dx=0, dy=0,
         scene="huang"),
    dict(num=10, region="MIDDLE EAST", kicker="RIYADH | STRIKE", tag="CONFIRMED",
         head="Missile debris hits Riyadh",
         body="Debris from an intercepted missile hits a tower; four are "
              "injured.",
         src="Al Jazeera - SPA", lon=46.7, lat=24.6, dx=0, dy=0, scene="riyadh"),
    dict(num=11, region="MIDDLE EAST", kicker="WEST BANK | CHURCHES", tag="CONFIRMED",
         head="Pope condemns church attacks",
         body="Leo XIV denounces attacks on West Bank churches, calls "
              "arson hatred.",
         src="AP - Vatican", lon=35.3, lat=31.95, dx=8, dy=-12, scene="pope"),
    dict(num=12, region="EAST ASIA", kicker="SEOUL | COURT", tag="OFFICIAL",
         head="Ex-first lady's term upheld",
         body="Court finalises Kim Keon Hee's five-year term; her total is "
              "nine years.",
         src="Reuters - Korea JoongAng Daily", lon=127, lat=37.5, dx=0, dy=0,
         scene="court"),
    dict(num=13, region="EUROPE", kicker="BERLIN | GERMANY", tag="CONFIRMED",
         head="Berlin summons Russia's envoy",
         body="Berlin protests after its Kyiv embassy is damaged in "
              "Wednesday's raid.",
         src="Reuters", lon=13.4, lat=52.5, dx=-9, dy=-6, scene="berlin"),
]

# ALSO ON 14-49: (num, region, headline, source)
BRIEFS = [
    (14, "MIDDLE EAST", "Eisenkot bid back on track", "Reuters"),
    (15, "EUROPE", "Rubio warns of wider war", "AP"),
    (16, "EUROPE", "Denmark-France nuclear pact", "Reuters"),
    (17, "MIDDLE EAST", "Israel approves Gaza force plan", "Reuters"),
    (18, "GLOBAL", "Bitcoin falls 14% to $52,000", "CoinDesk"),
    (19, "NORTH AMERICA", "Senate votes to release Epstein files", "AP"),
    (20, "EUROPE", "EU weather losses pass $120B", "Dow Jones"),
    (21, "NORTH AMERICA", "Google launches Gemini 4 Live", "Google"),
    (22, "NORTH AMERICA", "Bad Bunny tops Spotify Wrapped", "Spotify"),
    (23, "NORTH AMERICA", "Trump calls to congratulate Schumer", "AP"),
    (24, "NORTH AMERICA", "Canada drops export permits", "Reuters"),
    (25, "EUROPE", "UK probes AI pension attack", "Reuters"),
    (26, "NORTH AMERICA", "Perplexity catches AI hacker", "Perplexity"),
    (27, "NORTH AMERICA", "RCMP raids N. Korea laptop farm", "RCMP"),
    (28, "EAST ASIA", "China tests space weapon", "Reuters"),
    (29, "NORTH AMERICA", "Ford recalls 704,000 vehicles", "Ford"),
    (30, "NORTH AMERICA", "John Wayne Airport loses its name", "AP"),
    (31, "EUROPE", "Ukraine hits Taneco refinery", "Ukraine GS"),
    (32, "MIDDLE EAST", "LNG carrier hit by gunfire", "Reuters"),
    (33, "NORTH AMERICA", "US oil reserve at 270.5M bbl", "Al Jazeera"),
    (34, "GLOBAL", "Trump: no more Iran deal sought", "IBC"),
    (35, "MIDDLE EAST", "4 Syrian officers killed in Saudi", "AP"),
    (36, "NORTH AMERICA", "Jobless claims hit 181,000", "Labor Dept"),
    (37, "EUROPE", "EU tightens visas for Russians", "Reuters"),
    (38, "EAST ASIA", "China unveils stealth fighter", "SCMP"),
    (39, "EAST ASIA", "DeepSeek limits open models", "Reuters"),
    (40, "LATIN AMERICA", "Gonzalez returns from exile", "LA Post"),
    (41, "CARIBBEAN", "Salvadoran troops secure Haiti", "LA Post"),
    (42, "EAST ASIA", "Japan rejects China sea claims", "SCMP"),
    (43, "NORTH AMERICA", "Wall Street ends mixed", "LA Post"),
    (44, "NORTH AMERICA", "California storm: 10.3 in of rain", "AP"),
    (45, "OCEANIA", "Mackay quakes, M5.3", "ABC Australia"),
    (46, "AFRICA", "Congo rebels near Kisangani", "Reuters"),
    (47, "SE ASIA", "Cambodia seizes 3 ships", "US DOC"),
    (48, "EUROPE", "Chess: Sindarov leads Gukesh 5-3", "FIDE"),
    (49, "NORTH AMERICA", "Salesforce slides 9%", "Reuters"),
]

NUMBERS = [
    ("24", "DEAD ACROSS UKRAINE, WED"),
    ("+2.05C", "NOVEMBER PAST 2C - A FIRST"),
    ("550 TO 850", "INDIA SEAT CAP BACKED"),
    ("181,000", "JOBLESS CLAIMS, LOWEST SINCE 1969"),
    ("3,915", "MISSING IN NEPAL, DECLARED DEAD"),
    ("-14%", "BITCOIN IN 24 HOURS"),
]

TIMELINE = [
    "WED IN UTC   02:21 MACKAY M5.3  |  03:15 SEOUL: KIM KEON HEE TERM UPHELD  |  06:50 KYIV: OASIS MALL HIT",
    "07:01 WMO: STRONGEST EL NINO  |  15:00 HUANG FACES SENATE  |  20:14 CLIPPER FLYBY",
]

DATE_CHECK = ("DATE CHECK: Every story here happened, or was first reported, on "
              "Wednesday 3 Dec 2026. Left out: 2 Dec - Kyiv embassy blast, "
              "Mauritania 224, UAE quits Sudan Quad, Kim-Xi summit, UN Lebanon, "
              "MLB lockout; 1 Dec - Buffett dies 96, India vote; 30 Nov - "
              "Mexico M6.8, Aleutian M7.5. Still to come: Kyiv mourns Friday, "
              "Kim home Friday.")

REGION_ORDER = ["EUROPE", "EAST ASIA", "MIDDLE EAST", "SOUTH ASIA",
                "NORTH AMERICA", "OCEANIA", "AFRICA", "LATIN AMERICA",
                "CARIBBEAN", "SE ASIA", "GLOBAL"]

TAG_COLOR = {"CONFIRMED": (30, 110, 50), "OFFICIAL": NAVY2,
             "CLAIM": RED, "REPORTED": (176, 110, 10)}


def region_counts():
    counts = {r: 0 for r in REGION_ORDER}
    for s in HEROES + MIDS:
        counts[s["region"]] += 1
    for _, r, _, _ in BRIEFS:
        counts[r] += 1
    return counts


SCENES = {"mall": scene_mall, "kim_map": scene_kim_map, "elnino": scene_elnino,
          "hormuz": scene_hormuz, "nepal": scene_nepal, "india": scene_india,
          "clipper": scene_clipper, "gaza": scene_gaza, "huang": scene_huang,
          "riyadh": scene_riyadh, "pope": scene_pope, "court": scene_court,
          "berlin": scene_berlin}


def draw_kyiv_chart(x, y, w, h):
    draw_text(x + w / 2, y + 9, "DEAD AND WOUNDED IN KYIV", "sans-bold", 9,
              NAVY, "c")
    bars = [("24", "WED KILLED", 24, NAVY2), ("5", "THU KILLED", 5, RED2),
            ("36", "THU WOUNDED", 36, (206, 130, 30))]
    bw = w / 3.0
    base = y + h - 16
    maxh = h - 52
    for i, (val, lab, v, col) in enumerate(bars):
        bx = x + bw * i + bw * 0.22
        bh = maxh * v / 36.0
        rect(bx, base - bh, bw * 0.56, bh, col)
        draw_text(bx + bw * 0.28, base - bh - 4, val, "sans-bold", 13, INK, "c")
        draw_text(bx + bw * 0.28, base + 11, lab, "sans-bold", 7.5, GRAY, "c")


def draw_hero_card(s, x, y, w, h):
    rect(x, y, w, h, CARD)
    # thin border
    rect(x, y, w, 1, BORDER)
    rect(x, y + h - 1, w, 1, BORDER)
    rect(x, y, 1, h, BORDER)
    rect(x + w - 1, y, 1, h, BORDER)
    cx = x + 12
    cy = y + 12
    circle(cx + 9, cy + 9, 10, RED)
    draw_text(cx + 9, cy + 13.5, str(s["num"]), "sans-bold", 12, WHITE, "c")
    draw_text(x + w - 12, cy + 13, s["tag"], "sans-bold", 10,
              TAG_COLOR[s["tag"]], "r")
    yy = y + 40
    draw_text(cx, yy, s["kicker"], "sans-bold", 10.5, NAVY, "l")
    yy += 6
    lines = wrap(s["head"], "serif-bold", 22, w - 24)
    for ln in lines[:2]:
        yy += 24
        draw_text(cx, yy, ln, "serif-bold", 22, INK, "l")
    yy += 6
    sh = 96
    if s["scene"] == "mall_chart":
        cw = int(w * 0.50)
        draw_kyiv_chart(cx, yy, cw, sh)
        scene_mall(cx + cw + 6, yy, w - 24 - cw - 6, sh)
    else:
        SCENES[s["scene"]](cx, yy, w - 24, sh)
    yy += sh + 6
    for ln in wrap(s["body"], "sans", 12, w - 24)[:2]:
        yy += 14
        draw_text(cx, yy, ln, "sans", 12, (48, 48, 48), "l")
    yy += 4
    draw_text(cx, yy + 9, s["src"], "sans", 9.5, GRAY, "l")
    assert yy + 12 <= y + h, "hero %d overflows: %d > %d" % (s["num"], yy + 12, y + h)


def draw_mid_card(s, x, y, w, h):
    rect(x, y, w, h, CARD)
    rect(x, y, w, 1, BORDER)
    rect(x, y + h - 1, w, 1, BORDER)
    rect(x, y, 1, h, BORDER)
    rect(x + w - 1, y, 1, h, BORDER)
    cx = x + 8
    cy = y + 8
    circle(cx + 7, cy + 7, 7, RED)
    draw_text(cx + 7, cy + 9, str(s["num"]), "sans-bold", 9, WHITE, "c")
    draw_text(x + w - 8, cy + 9, s["tag"], "sans-bold", 8.5,
              TAG_COLOR[s["tag"]], "r")
    yy = y + 28
    draw_text(cx, yy, s["kicker"], "sans-bold", 9, NAVY, "l")
    yy += 5
    lines = wrap(s["head"], "serif-bold", 14, w - 16)
    for ln in lines[:2]:
        yy += 16
        draw_text(cx, yy, ln, "serif-bold", 14, INK, "l")
    yy += 4
    sh = 32 if s.get("extra") else 40
    SCENES[s["scene"]](cx, yy, w - 16, sh)
    yy += sh + 4
    nbody = 1 if s.get("extra") else 2
    for ln in wrap(s["body"], "sans", 10, w - 16)[:nbody]:
        yy += 12.5
        draw_text(cx, yy, ln, "sans", 10, (48, 48, 48), "l")
    if s.get("extra"):
        yy += 4
        rect(cx, yy + 1, w - 16, 13, (240, 238, 228))
        draw_text(cx + 4, yy + 11, "CLAIMED vs REAL: no ship named",
                  "sans-bold", 8.5, RED, "l")
        yy += 13
    yy += 3
    draw_text(cx, yy + 8, s["src"], "sans", 8.5, GRAY, "l")
    assert yy + 10 <= y + h, "mid %d overflows: %d > %d" % (s["num"], yy + 10, y + h)


# ---- page assembly ----
def build_page():
    # top strip
    rect(0, 0, W, 26, NAVY)
    draw_text(14, 18, "THE WORLD IN ONE DAY", "sans-bold", 13, WHITE, "l")
    draw_text(W - 14, 18,
              "49 STORIES | 11 REGIONS | 36 FIELDS | ALL FROM WEDNESDAY 3 DECEMBER 2026",
              "sans", 12, WHITE, "r")
    # masthead + subhead
    draw_text(14, 62, "Wednesday 3 December 2026", "serif-bold", 42, NAVY, "l")
    draw_text(14, 88,
              "Kyiv mall strike kills 4 | Kim ends Beijing visit | "
              "November passes 2C for the first time",
              "serif", 15, RED, "l")
    rect(14, 96, W - 28, 2, RED)
    # numbers band
    rect(10, 100, W - 20, 46, NAVY)
    colw = (W - 20) / 6.0
    for i, (num, lab) in enumerate(NUMBERS):
        cx = 10 + colw * i + colw / 2
        draw_text(cx, 127, num, "serif-bold", 28, WHITE, "c")
        draw_text(cx, 143, lab, "sans", 8.5, (200, 205, 220), "c")
    # region chips (computed from story data; must sum to 49)
    counts = region_counts()
    assert sum(counts.values()) == 49, counts
    chips = "  |  ".join("%s %d" % (r, counts[r]) for r in REGION_ORDER)
    chips += "  =  49"
    draw_text(W / 2, 162, chips, "sans-bold", 11, NAVY, "c")
    # timeline
    for i, ln in enumerate(TIMELINE):
        draw_text(14, 178 + i * 14, ln, "sans", 11, INK, "l")
    # heroes
    hx = [10, 348, 686]
    for s, x in zip(HEROES, hx):
        draw_hero_card(s, x, 200, 330, 246)
    # mids, two rows of five
    mx = [10, 214, 418, 622, 826]
    for s, x in zip(MIDS[:5], mx):
        draw_mid_card(s, x, 454, 196, 152)
    for s, x in zip(MIDS[5:], mx):
        draw_mid_card(s, x, 614, 196, 152)
    # ---- bottom: map + ALSO ON ----
    # map panel
    draw_text(14, 790, "WHERE IT HAPPENED", "sans-bold", 12, NAVY, "l")
    draw_text(336, 790, "PINS 1-13", "sans-bold", 10, GRAY, "r")
    draw_world_map(10, 796, 326, 112)
    for s in HEROES + MIDS:
        draw_pin(10, 796, 326, 112, s["num"], s["lon"], s["lat"], s["dx"], s["dy"])
    pin_names = [(1, "Kyiv"), (2, "Beijing"), (3, "Pacific"), (4, "Hormuz"),
                 (5, "Kathmandu"), (6, "New Delhi"), (7, "Atlantic"),
                 (8, "Gaza"), (9, "Washington"), (10, "Riyadh"),
                 (11, "West Bank"), (12, "Seoul"), (13, "Berlin")]
    for i, (n, name) in enumerate(pin_names):
        col = 14 if i < 7 else 180
        row = i if i < 7 else i - 7
        draw_text(col, 918 + row * 10.5, "%d %s" % (n, name), "sans", 9.5, INK, "l")
    # ALSO ON, 3 columns x 12 rows
    draw_text(344, 790, "ALSO ON - 36 MORE, EACH WITH ITS SOURCE",
              "sans-bold", 12, NAVY, "l")
    colx = [344, 562, 780]
    for k, (num, region, head, src) in enumerate(BRIEFS):
        col = k // 12
        row = k % 12
        x = colx[col]
        base = 804 + row * 13.5
        wnum = draw_text(x, base, str(num), "sans-bold", 10, RED, "l")
        whead = draw_text(x + 16, base, head, "sans", 10, INK, "l")
        draw_text(x + 16 + whead + 4, base, src, "sans", 9, GRAY, "l")
        assert 16 + whead + 4 + text_w(src, "sans", 9) <= 218, \
            "brief %d too wide" % num
    # DATE CHECK
    dc_lines = wrap(DATE_CHECK, "sans", 10.5, W - 28)
    assert len(dc_lines) <= 2, "DATE CHECK wraps to %d lines" % len(dc_lines)
    for i, ln in enumerate(dc_lines):
        draw_text(14, 994 + i * 13, ln, "sans", 10.5, INK, "l")
    # footer
    draw_text(14, 1020,
              "OFFICIAL: authority's own word  |  CONFIRMED: 2+ sources  |  "
              "REPORTED: one source  |  CLAIM: one side, unverified",
              "sans", 9.5, GRAY, "l")
    draw_text(W - 14, 1020, "Scenes are drawings, not photos - times UTC",
              "sans", 9.5, GRAY, "r")


def main():
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or os.environ.get("OUT_DIR") or "out"
    os.makedirs(outdir, exist_ok=True)
    build_page()
    nboxes = check_overlaps()
    apply_grain()
    path = os.path.join(outdir, "entry.png")
    size = write_png(path)
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    counts = region_counts()
    print("stories: %d" % (len(HEROES) + len(MIDS) + len(BRIEFS)))
    print("regions: %d %s" % (len([c for c in counts.values() if c]), counts))
    print("scenes: %d" % (len(HEROES) + len(MIDS)))
    print("text boxes: %d overlaps: 0" % nboxes)
    print("entry.png: %d bytes sha256 %s" % (size, digest))


if __name__ == "__main__":
    main()
