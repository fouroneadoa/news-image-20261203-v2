#!/usr/bin/env python3
"""news-image-20261203 v4 — RESTRUCTURE of v3 on the mals620 news29 frame.

Thursday 3 December 2026. 30 stories, 6 regions, 35 fields.
v4 lever (parent, live dev board 04/12): top entries all run ~29 stories
with BIG scenes and LARGE type; v3's 49 stories made mid-card body ~40%
smaller at 300px. v4 keeps the same 13 illustrated stories/scenes and
the same 6 strip stats, but drops ALSO ON 36 -> 17 and enlarges every
scene and all type (hero scene 90->117px, mid scene 40->50px, hero head
22->25px, mid head 14->17px, strip numerals 28->31px).
Stdlib only. Deterministic: identical bytes on every run, no network, no
clock, no randomness. Reads MAKEFUN_OUTPUT_DIR first, falls back to OUT_DIR.

Typography (user order 21:46 04/12 — lettering exactly like the template):
title + headlines in bold serif (Liberation Serif Bold, Times style);
strip numbers, badges, region/timeline lines, WHY IT MATTERS, DATE CHECK in
clean sans (Liberation Sans). Glyph outlines are real TTF outlines from
font_data.json (fresh extraction from system Liberation TTFs with fontTools).

ROOT-CAUSE FIX for the old version's garbled letters: the old renderer
filled EACH glyph contour separately, so counters (holes) in O, 0, 8, 9, 6,
D, B, P, R, Q, A rendered as solid blobs ("chu k ra chu"). This renderer
fills ALL contours of a glyph in ONE even-odd pass, so holes stay holes.
Verified by test render before building the page.

Weekday: 2026-12-03 is a THURSDAY (verified with `date`). The old version
wrongly said Wednesday everywhere; this build says Thursday. ("Wed 2 Dec"
references stay Wednesday — Dec 2 IS a Wednesday.)
"""
import hashlib
import json
import math
import os
import struct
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
GOLD = (255, 211, 77)          # strip numerals: visibly gold, never white
CAPLT = (235, 232, 220)        # strip captions
CARD = (255, 255, 255)
BORDER = (200, 196, 184)
SKY = (158, 198, 232)
SEA = (46, 110, 168)
LAND = (216, 205, 163)
GREEN = (46, 125, 62)
AMBER = (212, 164, 32)

buf = bytearray(W * H * 3)
for i in range(0, W * H * 3, 3):
    buf[i], buf[i + 1], buf[i + 2] = PAPER

BOXES = []       # text boxes (x0, y0, x1, y1) for the overlap assert
BOX_LABELS = []  # parallel: (text, font, size)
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
    """Even-odd scanline fill of ONE polygon."""
    fill_contours([pts], color)


def fill_contours(contours, color):
    """Even-odd fill across ALL contours at once.

    This is the fix for the old renderer's blob glyphs: a glyph's outer
    contour and its counter (hole) contours must be filled in a single
    pass, or the holes fill solid. Even-odd across every edge does it.
    """
    polys = [[(int(round(px)), int(round(py))) for px, py in c]
             for c in contours]
    polys = [p for p in polys if len(p) >= 3]
    if not polys:
        return
    _track(min(x for p in polys for x, _ in p), min(y for p in polys for _, y in p),
           max(x for p in polys for x, _ in p), max(y for p in polys for _, y in p))
    ymin = max(0, min(y for p in polys for _, y in p))
    ymax = min(H, max(y for p in polys for _, y in p))
    r, g, b = color
    for y in range(ymin, ymax):
        xs = []
        for pts in polys:
            n = len(pts)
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


# ---- fonts (real Liberation TTF outlines, fresh extraction) ----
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
    """Draw text with baseline at y. All contours of each glyph are filled
    in ONE even-odd pass (see fill_contours) so counters stay open.
    Returns width drawn."""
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
        pts = [[(x + px * scale, y - py * scale) for px, py in cont]
               for cont in g["p"]]
        fill_contours(pts, color)
        x += g["w"] * scale + spacing
    BOXES.append((x0, y - size * 0.75, x0 + w, y + size * 0.22))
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
    Invisible at 2x zoom but breaks up flat areas. Same bytes every run."""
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
    bx, by, bw, bh = x + w * 0.06, y + h * 0.42, w * 0.88, h * 0.5
    rect(bx, by, bw, bh, (178, 172, 158))
    rect(bx, by, bw, h * 0.07, (120, 116, 108))
    rect(bx, by + h * 0.07, bw, 2, RED2)
    for i in range(6):
        wx = bx + bw * (0.05 + i * 0.16)
        rect(wx, by + h * 0.16, bw * 0.1, h * 0.2, (70, 90, 120))
    for i in range(6):
        wx = bx + bw * (0.05 + i * 0.16)
        rect(wx, by + h * 0.40, bw * 0.1, h * 0.12, (90, 110, 138))
    rect(bx + bw * 0.72, by + h * 0.12, bw * 0.24, h * 0.34, (52, 48, 46))
    fill_poly([(bx + bw * 0.72, by + h * 0.12), (bx + bw * 0.84, by - h * 0.02),
               (bx + bw * 0.96, by + h * 0.12)], (52, 48, 46))
    smoke(bx + bw * 0.84, by - h * 0.02, h * 0.16)
    # fire: orange glow + yellow core + flame tongues at the breach
    fx = bx + bw * 0.84
    fy = by + h * 0.44
    circle(fx, fy, h * 0.115, (232, 120, 30))
    circle(fx, fy, h * 0.075, (244, 190, 60))
    fill_poly([(fx - h * 0.045, fy + h * 0.06), (fx, fy - h * 0.08),
               (fx + h * 0.045, fy + h * 0.06)], (250, 220, 90))
    # red fire truck, left of the building
    tx = x + w * 0.04
    ty = y + h * 0.80
    rect(tx, ty, w * 0.13, h * 0.10, (178, 28, 28))
    rect(tx + w * 0.13, ty + h * 0.02, w * 0.05, h * 0.08, (200, 60, 60))
    rect(tx + w * 0.14, ty + h * 0.03, w * 0.03, h * 0.04, (168, 205, 235))
    circle(tx + w * 0.03, ty + h * 0.10, h * 0.025, (30, 30, 30))
    circle(tx + w * 0.15, ty + h * 0.10, h * 0.025, (30, 30, 30))
    # two people by the entrance
    for px in (0.42, 0.47):
        circle(bx + bw * px, y + h * 0.82, h * 0.025, (40, 44, 58))
        rect(bx + bw * px - 2, y + h * 0.845, 4, h * 0.06, (40, 44, 58))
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
    """China map with a real coastline (not a beige blob) + the armoured
    train riding the Tianjin->border leg, WELL CLEAR of the TIANJIN label
    (the old version parked the train on top of the word)."""
    scene_begin((x, y, x + w, y + h))
    rect(x, y, w, h, (168, 200, 226))
    # China, traced with a recognizable coastline: Manchuria head,
    # Liaodong + Shandong peninsulas, Yangtze/Fujian coast, Guangdong,
    # then the long western land border back north.
    china = [(0.66, 0.03), (0.76, 0.06), (0.83, 0.12), (0.79, 0.17),
             (0.87, 0.22), (0.81, 0.28), (0.85, 0.36), (0.80, 0.44),
             (0.75, 0.52), (0.68, 0.57), (0.58, 0.61), (0.47, 0.65),
             (0.36, 0.63), (0.25, 0.57), (0.15, 0.49), (0.11, 0.37),
             (0.13, 0.25), (0.21, 0.15), (0.33, 0.09), (0.47, 0.05),
             (0.58, 0.03)]
    cx0 = sum(p[0] for p in china) / len(china)
    cy0 = sum(p[1] for p in china) / len(china)
    big = [(cx0 + (fx - cx0) * 1.04, cy0 + (fy - cy0) * 1.04)
           for fx, fy in china]
    fill_poly([(_nx(x, w, fx), _ny(y, h, fy)) for fx, fy in big],
              (150, 132, 88))
    fill_poly([(_nx(x, w, fx), _ny(y, h, fy)) for fx, fy in china], LAND)
    # western mountains (Himalaya / Tian Shan)
    mountain(_nx(x, w, 0.16), _ny(y, h, 0.44), w * 0.14, h * 0.20,
             (120, 125, 135))
    mountain(_nx(x, w, 0.28), _ny(y, h, 0.50), w * 0.12, h * 0.15,
             (140, 144, 152))
    # Korea peninsula, east of Liaodong
    korea = [(0.845, 0.24), (0.875, 0.26), (0.865, 0.38), (0.835, 0.36)]
    fill_poly([(_nx(x, w, fx), _ny(y, h, fy)) for fx, fy in korea], LAND)
    # Japan: three small islands at the right edge
    for fx, fy, fr in [(0.93, 0.20, 0.035), (0.955, 0.33, 0.045), (0.935, 0.47, 0.03)]:
        circle(_nx(x, w, fx), _ny(y, h, fy), w * fr, LAND)
    draw_text(_nx(x, w, 0.40), _ny(y, h, 0.52), "CHINA", "sans-bold", 11,
              (120, 100, 60), "c")
    bj = (_nx(x, w, 0.64), _ny(y, h, 0.20))
    tj = (_nx(x, w, 0.685), _ny(y, h, 0.275))
    kb = (_nx(x, w, 0.80), _ny(y, h, 0.40))
    line(bj[0], bj[1], tj[0], tj[1], 4, RED)
    line(tj[0], tj[1], kb[0], kb[1], 4, RED)
    fill_poly([(kb[0], kb[1] - 7), (kb[0] + 7, kb[1] + 5), (kb[0] - 7, kb[1] + 5)], RED)
    circle(bj[0], bj[1], 5, NAVY)
    circle(bj[0], bj[1], 2.5, WHITE)
    circle(tj[0], tj[1], 4, NAVY)
    # small red flag above the Beijing dot
    line(bj[0] - 2, bj[1] - 16, bj[0] - 2, bj[1] - 4, 1.5, (60, 60, 60))
    fill_poly([(bj[0] - 2, bj[1] - 16), (bj[0] + 8, bj[1] - 13),
               (bj[0] - 2, bj[1] - 10)], RED)
    # armoured train on the Tianjin->border leg, clear of every label
    tx, ty = (tj[0] + kb[0]) / 2 + 2, (tj[1] + kb[1]) / 2 + 10
    rect(tx - 14, ty - 6, 28, 11, (40, 44, 58))
    rect(tx - 14, ty - 6, 28, 3, (212, 164, 32))
    for i in range(3):
        rect(tx - 10 + i * 9, ty - 2, 5, 5, (168, 205, 235))
    circle(tx - 9, ty + 6, 2.5, (20, 20, 20))
    circle(tx + 9, ty + 6, 2.5, (20, 20, 20))
    # labels: BEIJING above-left of its dot, TIANJIN left of its dot
    # (never under the train), N. KOREA bottom-right.
    draw_text(bj[0] - 12, bj[1] - 8, "BEIJING", "sans-bold", 9, NAVY, "r")
    draw_text(tj[0] - 14, tj[1] + 6, "TIANJIN", "sans-bold", 9, NAVY, "r")
    draw_text(x + w - 4, y + h - 6, "N. KOREA", "sans-bold", 9, NAVY, "r")
    scene_end("kim_map")


def scene_elnino(x, y, w, h):
    """v4: a full monthly bar chart (Jan..Nov, rising to the record
    +2.05C) + the thermometer, the way the top entries draw this hero.
    Bars sit on a ground line; sun + rain strokes up top."""
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    sun(x + w * 0.78, y + h * 0.14, h * 0.10)
    cloud(x + w * 0.12, y + h * 0.10, h * 0.12)
    for i in range(5):
        rx = x + w * (0.30 + i * 0.08)
        line(rx, y + h * 0.06, rx - 5, y + h * 0.20, 2, (120, 170, 210))
    # bar chart: 11 monthly bars, blue -> orange -> red, last = record
    base = y + h * 0.86
    vals = [0.42, 0.48, 0.55, 0.50, 0.58, 0.66, 0.72, 0.78, 0.84, 0.92, 1.0]
    bw = w * 0.72 / 11.0
    for i, v in enumerate(vals):
        bx = x + w * 0.04 + i * bw
        bh = h * 0.52 * v
        if v < 0.6:
            col = (70, 140, 190)
        elif v < 0.85:
            col = (220, 130, 40)
        else:
            col = (178, 28, 28)
        rect(bx + 1, base - bh, bw - 2, bh, col)
    rect(x + w * 0.02, base, w * 0.76, 2, (60, 60, 60))
    draw_text(x + w * 0.04 + 10 * bw + bw / 2, base - h * 0.52 - 6,
              "+2.05°C", "sans-bold", 13, RED, "c")
    draw_text(x + w * 0.04 + 10 * bw + bw / 2, base + 11,
              "NOV", "sans-bold", 9, NAVY, "c")
    # thermometer, right side
    tx = x + w * 0.88
    ty0, ty1 = y + h * 0.10, y + h * 0.86
    rect(tx - 4, ty0, 8, ty1 - ty0, WHITE)
    rect(tx - 5, ty0 - 1, 10, 3, (90, 90, 90))
    circle(tx, ty1, 12, WHITE)
    circle(tx, ty1, 9, RED)
    rect(tx - 2.5, ty0 + (ty1 - ty0) * 0.28, 5, (ty1 - ty0) * 0.72, RED)
    for i in range(5):
        yy = ty0 + (ty1 - ty0) * i / 4.0
        line(tx + 4, yy, tx + 10, yy, 1.5, (90, 90, 90))
    scene_end("elnino")


def scene_hormuz(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    rect(x, y + h * 0.55, w, h * 0.45, SEA)
    fill_poly([(x, y + h * 0.55), (x + w * 0.18, y + h * 0.30),
               (x + w * 0.30, y + h * 0.55)], (150, 138, 110))
    fill_poly([(x + w, y + h * 0.55), (x + w * 0.82, y + h * 0.32),
               (x + w * 0.70, y + h * 0.55)], (150, 138, 110))
    hx = x + w * 0.22
    hy = y + h * 0.62
    fill_poly([(hx, hy), (hx + w * 0.55, hy), (hx + w * 0.50, hy + h * 0.2),
               (hx + w * 0.05, hy + h * 0.2)], (140, 40, 36))
    for i in range(4):
        rect(hx + w * (0.08 + i * 0.12), hy - h * 0.14, w * 0.09, h * 0.14,
             (212, 164, 32) if i % 2 == 0 else (46, 125, 62))
    rect(hx + w * 0.55, hy - h * 0.2, w * 0.05, h * 0.2, (240, 240, 240))
    smoke(hx + w * 0.57, hy - h * 0.2, h * 0.12)
    # second, smaller tanker at anchor on the right
    sx = x + w * 0.68
    sy = y + h * 0.72
    fill_poly([(sx, sy), (sx + w * 0.24, sy), (sx + w * 0.21, sy + h * 0.12),
               (sx + w * 0.03, sy + h * 0.12)], (90, 100, 110))
    rect(sx + w * 0.04, sy - h * 0.08, w * 0.05, h * 0.08, (220, 225, 230))
    # patrol boat + buoys
    fill_poly([(x + w * 0.08, y + h * 0.78), (x + w * 0.20, y + h * 0.78),
               (x + w * 0.17, y + h * 0.86), (x + w * 0.11, y + h * 0.86)],
              (240, 240, 240))
    rect(x + w * 0.13, y + h * 0.70, w * 0.03, h * 0.08, (40, 44, 58))
    for bx in (0.42, 0.58):
        circle(_nx(x, w, bx), _ny(y, h, 0.90), h * 0.03, (232, 120, 30))
    line(x + w * 0.1, y + h * 0.86, x + w * 0.9, y + h * 0.86, 2, (120, 170, 210))
    scene_end("hormuz")


def scene_nepal(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    mountain(x + w * 0.02, y + h * 0.30, w * 0.42, h * 0.62, (90, 110, 140))
    mountain(x + w * 0.34, y + h * 0.14, w * 0.46, h * 0.78, (70, 90, 120))
    mountain(x + w * 0.66, y + h * 0.38, w * 0.34, h * 0.54, (110, 128, 155))
    rect(x, y + h * 0.9, w, h * 0.1, (70, 110, 70))
    # relief tents at the foot of the slope + three walkers on the path
    tent(x + w * 0.06, y + h * 0.72, w * 0.20, h * 0.18, (240, 238, 230))
    tent(x + w * 0.72, y + h * 0.74, w * 0.20, h * 0.16, (228, 224, 210))
    cross(x + w * 0.16, y + h * 0.80, h * 0.07)
    for px in (0.44, 0.50, 0.56):
        circle(_nx(x, w, px), _ny(y, h, 0.86), h * 0.03, (40, 44, 58))
        rect(_nx(x, w, px) - 2, _ny(y, h, 0.885), 4, h * 0.06, (40, 44, 58))
    line(x + w * 0.08, y + h * 0.10, x + w * 0.92, y + h * 0.22, 1.5, (60, 60, 60))
    cols = [RED, AMBER, (46, 125, 62), (240, 240, 240), (46, 110, 168)]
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
    # Indian tricolour on the dome + crowd at the base
    line(bx + bw * 0.5, by - bh * 0.30, bx + bw * 0.5, by - bh * 0.16, 1.5,
         (60, 60, 60))
    rect(bx + bw * 0.5, by - bh * 0.30, bw * 0.16, bh * 0.045, (255, 153, 51))
    rect(bx + bw * 0.5, by - bh * 0.255, bw * 0.16, bh * 0.045, WHITE)
    rect(bx + bw * 0.5, by - bh * 0.21, bw * 0.16, bh * 0.045, (19, 136, 8))
    for i in range(6):
        circle(x + w * (0.08 + i * 0.07), y + h * 0.94, 2.5,
               (40, 44, 58) if i % 2 else (120, 40, 36))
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
    jx, jy, jr = x + w * 0.72, y + h * 0.42, h * 0.34
    circle(jx, jy, jr, (210, 170, 120))
    for dy, c in [(-0.55, (190, 140, 95)), (-0.18, (225, 195, 150)),
                  (0.2, (185, 130, 90)), (0.55, (220, 185, 140))]:
        fill_poly([(jx - jr, jy + jr * dy), (jx + jr, jy + jr * dy),
                   (jx + jr, jy + jr * dy + jr * 0.18),
                   (jx - jr, jy + jr * dy + jr * 0.18)], c)
    circle(jx + jr * 0.3, jy + jr * 0.25, jr * 0.16, (200, 90, 60))
    sx, sy = x + w * 0.30, y + h * 0.55
    rect(sx - w * 0.16, sy - 4, w * 0.12, 8, (120, 150, 190))
    rect(sx + w * 0.04, sy - 4, w * 0.12, 8, (120, 150, 190))
    fill_poly([(sx - w * 0.05, sy - 9), (sx + w * 0.05, sy - 9),
               (sx + w * 0.03, sy + 9), (sx - w * 0.03, sy + 9)], (220, 225, 230))
    circle(sx, sy - 11, 4, AMBER)
    line(sx + w * 0.05, sy, sx + w * 0.16, sy + h * 0.12, 2, (240, 200, 80))
    # Earth, bottom-left, + dotted trajectory to Jupiter
    circle(x + w * 0.12, y + h * 0.86, h * 0.13, (46, 110, 168))
    fill_poly([(x + w * 0.08, y + h * 0.82), (x + w * 0.16, y + h * 0.80),
               (x + w * 0.15, y + h * 0.88), (x + w * 0.09, y + h * 0.90)],
              (46, 125, 62))
    for i in range(6):
        t = i / 5.0
        circle(sx + (jx - sx) * t * 0.7, sy + (jy - sy) * t * 0.7 - h * 0.05,
               1.5, (240, 200, 80))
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
    # aid truck + walkers in the foreground
    rect(x + w * 0.10, y + h * 0.82, w * 0.22, h * 0.10, WHITE)
    rect(x + w * 0.10, y + h * 0.82, w * 0.22, h * 0.03, RED)
    circle(x + w * 0.14, y + h * 0.92, h * 0.025, (30, 30, 30))
    circle(x + w * 0.28, y + h * 0.92, h * 0.025, (30, 30, 30))
    for px in (0.62, 0.68):
        circle(_nx(x, w, px), _ny(y, h, 0.86), h * 0.03, (40, 44, 58))
        rect(_nx(x, w, px) - 2, _ny(y, h, 0.885), 4, h * 0.06, (40, 44, 58))
    for i in range(5):
        rx = x + w * (0.1 + i * 0.2)
        line(rx, y + h * 0.05, rx - 4, y + h * 0.2, 2, (120, 170, 210))
    scene_end("gaza")


def scene_huang(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    bx = x + w * 0.5
    fill_poly([(bx - w * 0.3, y + h * 0.55), (bx + w * 0.3, y + h * 0.55),
               (bx + w * 0.3, y + h * 0.92), (bx - w * 0.3, y + h * 0.92)],
              (226, 216, 190))
    circle(bx, y + h * 0.52, min(w * 0.13, h * 0.28), (226, 216, 190))
    rect(bx - 2, y + h * 0.30, 4, h * 0.1, (120, 116, 108))
    circle(bx, y + h * 0.28, 3, AMBER)
    for i in range(4):
        rect(bx - w * 0.24 + i * w * 0.13, y + h * 0.6, w * 0.05, h * 0.3,
             (196, 182, 150))
    rect(x + w * 0.08, y + h * 0.78, w * 0.84, h * 0.14, (120, 80, 50))
    # second desk row behind + microphones + nameplate on the front desk
    rect(x + w * 0.14, y + h * 0.62, w * 0.72, h * 0.10, (140, 95, 60))
    for mx in (0.22, 0.42, 0.62, 0.80):
        line(_nx(x, w, mx), _ny(y, h, 0.62), _nx(x, w, mx),
             _ny(y, h, 0.56), 1.5, (60, 60, 60))
        circle(_nx(x, w, mx), _ny(y, h, 0.55), 2.5, (40, 40, 40))
    rect(x + w * 0.42, y + h * 0.80, w * 0.16, h * 0.07, WHITE)
    rect(x + w * 0.44, y + h * 0.815, w * 0.12, 2, NAVY2)
    circle(x + w * 0.5, y + h * 0.68, h * 0.07, (220, 190, 160))
    fill_poly([(x + w * 0.44, y + h * 0.78), (x + w * 0.56, y + h * 0.78),
               (x + w * 0.53, y + h * 0.72), (x + w * 0.47, y + h * 0.72)],
              (40, 44, 58))
    scene_end("huang")


def scene_riyadh(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    vgrad(x, y, w, h, (240, 200, 130), (245, 225, 180), 6)
    tx = x + w * 0.42
    rect(tx, y + h * 0.18, w * 0.16, h * 0.74, (120, 130, 150))
    fill_poly([(tx, y + h * 0.18), (tx + w * 0.08, y + h * 0.06),
               (tx + w * 0.16, y + h * 0.18)], (120, 130, 150))
    rect(tx + w * 0.05, y + h * 0.24, w * 0.06, h * 0.06, SKY)
    rect(tx + w * 0.05, y + h * 0.36, w * 0.06, h * 0.06, SKY)
    rect(tx + w * 0.05, y + h * 0.48, w * 0.06, h * 0.06, SKY)
    rect(tx + w * 0.05, y + h * 0.60, w * 0.06, h * 0.06, SKY)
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
    bx = x + w * 0.5
    rect(bx - w * 0.42, y + h * 0.62, w * 0.84, h * 0.3, (226, 216, 190))
    circle(bx, y + h * 0.60, min(w * 0.2, h * 0.32), (210, 198, 170))
    rect(bx - 2, y + h * 0.32, 4, h * 0.1, (120, 116, 108))
    for i in range(6):
        rect(bx - w * 0.38 + i * w * 0.14, y + h * 0.66, w * 0.04, h * 0.24,
             (196, 182, 150))
    for i in range(9):
        circle(x + w * (0.1 + i * 0.1), y + h * 0.95, 2.5,
               (40, 44, 58) if i % 2 else (120, 40, 36))
    # second crowd row + votive candles at the foot of the church
    for i in range(8):
        circle(x + w * (0.14 + i * 0.1), y + h * 0.88, 2.2, (70, 70, 70))
    for i in range(4):
        rect(x + w * (0.30 + i * 0.1), y + h * 0.90, 3, h * 0.06,
             (244, 200, 80))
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
    # flag on the left + two figures on the steps
    line(x + w * 0.06, y + h * 0.30, x + w * 0.06, y + h * 0.62, 1.5,
         (60, 60, 60))
    rect(x + w * 0.06, y + h * 0.30, w * 0.10, h * 0.05, (178, 28, 28))
    rect(x + w * 0.06, y + h * 0.35, w * 0.10, h * 0.05, WHITE)
    rect(x + w * 0.06, y + h * 0.40, w * 0.10, h * 0.05, (30, 80, 180))
    for px in (0.30, 0.36):
        circle(_nx(x, w, px), _ny(y, h, 0.80), h * 0.03, (40, 44, 58))
        rect(_nx(x, w, px) - 2, _ny(y, h, 0.825), 4, h * 0.06, (40, 44, 58))
    gx, gy = x + w * 0.78, y + h * 0.56
    rect(gx - 12, gy - 3, 24, 7, (120, 80, 50))
    line(gx - 2, gy + 4, gx + 10, gy + 13, 3, (120, 80, 50))
    rect(gx - 16, gy + 11, 32, 4, (90, 60, 40))
    scene_end("court")


def scene_berlin(x, y, w, h):
    scene_begin((x, y, x + w, y + h))
    sky(x, y, w, h)
    cloud(x + w * 0.2, y + h * 0.14, h * 0.12)
    gx = x + w * 0.5
    rect(gx - w * 0.40, y + h * 0.30, w * 0.80, h * 0.10, (210, 198, 170))
    for i in range(6):
        rect(gx - w * 0.36 + i * w * 0.145, y + h * 0.40, w * 0.06, h * 0.48,
             (226, 216, 190))
    rect(gx - w * 0.44, y + h * 0.88, w * 0.88, h * 0.05, (196, 182, 150))
    # trees flanking the gate + crowd at the base
    for tx in (0.04, 0.96):
        rect(_nx(x, w, tx) - 1.5, _ny(y, h, 0.72), 3, h * 0.20, (90, 60, 40))
        circle(_nx(x, w, tx), _ny(y, h, 0.66), h * 0.09, (46, 125, 62))
        circle(_nx(x, w, tx) - 4, _ny(y, h, 0.70), h * 0.06, (40, 110, 55))
        circle(_nx(x, w, tx) + 4, _ny(y, h, 0.70), h * 0.06, (40, 110, 55))
    for i in range(7):
        circle(x + w * (0.30 + i * 0.07), y + h * 0.95, 2.5,
               (40, 44, 58) if i % 2 else (120, 40, 36))
    circle(gx, y + h * 0.24, h * 0.05, (60, 60, 60))
    rect(gx - w * 0.06, y + h * 0.20, w * 0.12, h * 0.05, (60, 60, 60))
    line(x + w * 0.08, y + h * 0.55, x + w * 0.08, y + h * 0.88, 2, (90, 90, 90))
    fill_poly([(x + w * 0.08, y + h * 0.55), (x + w * 0.20, y + h * 0.58),
               (x + w * 0.08, y + h * 0.62)], (30, 30, 30))
    fill_poly([(x + w * 0.08, y + h * 0.62), (x + w * 0.20, y + h * 0.65),
               (x + w * 0.08, y + h * 0.68)], RED)
    fill_poly([(x + w * 0.08, y + h * 0.68), (x + w * 0.20, y + h * 0.71),
               (x + w * 0.08, y + h * 0.74)], AMBER)
    scene_end("berlin")


def draw_kyiv_chart(x, y, w, h):
    # Title is centred on the chart area AFTER the hero badge zone
    # (badge circle ends at x+19; a centred title would touch its "1").
    draw_text(x + w * 0.56, y + 12, "DEAD AND WOUNDED IN KYIV", "sans-bold", 10,
              NAVY, "c")
    bars = [("24", "WED KILLED", 24, NAVY2), ("5", "THU KILLED", 5, RED2),
            ("36", "THU WOUNDED", 36, (206, 130, 30))]
    bw = w / 3.0
    base = y + h - 18
    maxh = h - 56
    for i, (val, lab, v, col) in enumerate(bars):
        bx = x + bw * i + bw * 0.22
        bh = maxh * v / 36.0
        rect(bx, base - bh, bw * 0.56, bh, col)
        draw_text(bx + bw * 0.28, base - bh - 4, val, "sans-bold", 14, INK, "c")
        draw_text(bx + bw * 0.28, base + 12, lab, "sans-bold", 7.5, GRAY, "c")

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
        pts = [project(lon, lat, mx, my, mw, mh) for lon, lat in cont]
        fill_poly(pts, LAND)
        for i in range(len(pts) - 1):
            line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                 1.2, (150, 132, 88))
        dx = pts[0][0] - pts[-1][0]
        dy = pts[0][1] - pts[-1][1]
        if dx * dx + dy * dy < 144.0:
            line(pts[-1][0], pts[-1][1], pts[0][0], pts[0][1],
                 1.2, (150, 132, 88))


PIN_COLOR = {1: (200, 30, 30), 2: (30, 80, 180), 3: (0, 140, 140),
             4: (220, 110, 0), 5: (40, 140, 50), 6: (120, 60, 160),
             7: (200, 40, 120), 8: (140, 90, 40), 9: (20, 50, 120),
             10: (190, 20, 80), 11: (120, 120, 0), 12: (0, 100, 170),
             13: (70, 60, 180)}


def draw_pin(mx, my, mw, mh, num, lon, lat, dx=0, dy=0):
    ax, ay = project(lon, lat, mx, my, mw, mh)
    px, py = ax + dx, ay + dy
    col = PIN_COLOR[num]
    if dx or dy:
        line(ax, ay, px, py, 1.5, (80, 80, 80))
        circle(ax, ay, 2.5, col)
    circle(px, py, 9.5, col)
    draw_text(px, py + 4, str(num), "sans-bold", 11, WHITE, "c")


# ---- story data (all facts verified; see progress file) ----
HEROES = [
    dict(num=1, region="EUROPE", kicker="KYIV | WAR IN UKRAINE", tag="CONFIRMED",
         stat="4 KILLED AT THE MALL · 36 WOUNDED", stat_bg=RED,
         head="Kyiv counts its dead, then is hit again",
         body="A day after 24 died across Ukraine, a strike on the Oasis mall "
              "killed 4 and wounded 36.",
         why="Third daytime raid in 3 days.",
         src="Klitschko · AP · Reuters", lon=30.5, lat=50.4, dx=-7, dy=-5,
         scene="mall_chart"),
    dict(num=2, region="EAST ASIA", kicker="BEIJING | KIM'S RETURN", tag="CONFIRMED",
         stat="BEIJING → TIANJIN BY ARMOURED TRAIN", stat_bg=NAVY2,
         head="Kim heads home as Seoul keeps wife's term",
         body="Kim ended his Beijing visit by armoured train, hours after "
              "Seoul upheld his wife's term.",
         why="Seoul keeps the 5-year term.",
         src="KCNA · Yonhap · AP", lon=116.4, lat=39.9, dx=0, dy=0,
         scene="kim_map"),
    dict(num=3, region="GLOBAL", kicker="WMO | CLIMATE", tag="OFFICIAL",
         stat="NOVEMBER 2.05°C — FIRST MONTH ABOVE 2°C", stat_bg=RED,
         head="Strongest El Niño on record",
         body="The strongest ever measured, the WMO says. November ran "
              "2.05°C above pre-industrial.",
         why="Paris limits are long-term averages.",
         src="WMO · Reuters · BBC", lon=180, lat=-5, dx=-12, dy=0,
         scene="elnino"),
]

MIDS = [
    dict(num=4, region="MIDDLE EAST", kicker="HORMUZ | SHIPPING", tag="CLAIM",
         stat="NO SHIP NAMED", stat_col=RED,
         head="Iran claims mine hit a tanker",
         body="Iran claims a mine hit a tanker.",
         src="Rudaw · CNBC", lon=56.5, lat=26.5, dx=6, dy=0, scene="hormuz"),
    dict(num=5, region="SOUTH ASIA", kicker="NEPAL | DISASTER", tag="OFFICIAL",
         stat="3,915 DEAD", stat_col=INK,
         head="Nepal declares 3,915 dead",
         body="August's flood missing declared dead; families can claim "
              "certificates.",
         src="AP · Nepal Disaster Authority", lon=84, lat=28, dx=7, dy=-5,
         scene="nepal"),
    dict(num=6, region="SOUTH ASIA", kicker="INDIA | PARLIAMENT", tag="CONFIRMED",
         stat="177–65 VOTE", stat_col=INK,
         head="India backs raising cap to 850",
         body="Rajya Sabha backed 177–65 raising the Lok Sabha cap from "
              "550 to 850.",
         src="Rajya Sabha · AP", lon=77, lat=28.6, dx=-7, dy=4, scene="india"),
    dict(num=7, region="GLOBAL", kicker="JUPITER | SPACE", tag="OFFICIAL",
         stat="FLYBY 20:14 UTC", stat_col=INK,
         head="Clipper flies by at 20:14 UTC",
         body="Flyby at 20:14 UTC, 3,200 km up, west of Africa, bound for "
              "Jupiter.",
         src="NASA/JPL · AP", lon=-20, lat=0, dx=0, dy=0, scene="clipper"),
    dict(num=8, region="MIDDLE EAST", kicker="GAZA | STORM", tag="REPORTED",
         stat="20,000+ TENTS FLOODED", stat_col=INK,
         head="Storm floods 20,000+ Gaza tents",
         body="Rain floods thousands of shelters; families wade through "
              "water.",
         src="Reuters · Gaza media office", lon=34.5, lat=31.5, dx=-15, dy=7,
         scene="gaza"),
    dict(num=9, region="NORTH AMERICA", kicker="WASHINGTON | CHIPS", tag="CONFIRMED",
         stat="GRILLED 4 HOURS", stat_col=INK,
         head="Huang grilled for four hours",
         body="Huang says chips are smuggled to China; Lutnick faces a "
              "subpoena.",
         src="AP · CBS · Senate Banking C'tee", lon=-77, lat=38.9, dx=0, dy=0,
         scene="huang"),
    dict(num=10, region="MIDDLE EAST", kicker="RIYADH | STRIKE", tag="CONFIRMED",
         stat="4 HURT", stat_col=INK,
         head="Missile debris hits Riyadh",
         body="Debris from an intercepted missile hits a tower; four are "
              "injured.",
         src="Al Jazeera · SPA", lon=46.7, lat=24.6, dx=0, dy=0, scene="riyadh"),
    dict(num=11, region="MIDDLE EAST", kicker="WEST BANK | CHURCHES", tag="CONFIRMED",
         stat="CHURCHES ATTACKED", stat_col=INK,
         head="Pope condemns church attacks",
         body="Leo XIV denounces attacks on West Bank churches, calls "
              "arson hatred.",
         src="AP · Vatican", lon=35.3, lat=31.95, dx=8, dy=-12, scene="pope"),
    dict(num=12, region="EAST ASIA", kicker="SEOUL | COURT", tag="OFFICIAL",
         stat="5-YEAR TERM UPHELD", stat_col=INK,
         head="Ex-first lady's term upheld",
         body="Court upholds Kim Keon Hee's 5-year term; 9 in all.",
         src="Reuters · Korea JoongAng Daily", lon=127, lat=37.5, dx=0, dy=0,
         scene="court"),
    dict(num=13, region="EUROPE", kicker="BERLIN | GERMANY", tag="CONFIRMED",
         stat="ENVOY SUMMONED", stat_col=INK,
         head="Berlin summons Russia's envoy",
         body="Berlin protests its Kyiv embassy damaged in Wednesday's raid.",
         src="Reuters", lon=13.4, lat=52.5, dx=-9, dy=-6, scene="berlin"),
]

# ALSO ON 14-30 (v4: 17 briefs, not 36 — the restructure keeps only the
# most newsworthy, best-sourced ones; the rest simply leave the page):
# (num, region, headline, source)
BRIEFS = [
    (14, "MIDDLE EAST", "Eisenkot bid back on track", "Reuters"),
    (15, "EUROPE", "Rubio warns of wider war", "AP"),
    (16, "EUROPE", "Denmark-France nuclear pact", "Reuters"),
    (17, "MIDDLE EAST", "Israel approves Gaza force", "Reuters"),
    (18, "GLOBAL", "Bitcoin falls 14% to $52,000", "CoinDesk"),
    (19, "NORTH AMERICA", "Senate to release Epstein files", "AP"),
    (20, "EUROPE", "EU weather losses: $120B", "Dow Jones"),
    (21, "NORTH AMERICA", "Google launches Gemini 4 Live", "Google"),
    (22, "NORTH AMERICA", "Bad Bunny tops Wrapped", "Spotify"),
    (23, "NORTH AMERICA", "Trump congratulates Schumer", "AP"),
    (24, "NORTH AMERICA", "Canada drops export permits", "Reuters"),
    (25, "EUROPE", "UK probes AI pension attack", "Reuters"),
    (26, "NORTH AMERICA", "Perplexity catches AI hacker", "Perplexity"),
    (27, "NORTH AMERICA", "RCMP raids N. Korea farm", "RCMP"),
    (28, "EAST ASIA", "China tests space weapon", "Reuters"),
    (29, "NORTH AMERICA", "Ford recalls 704,000 vehicles", "Ford"),
    (30, "EUROPE", "Ukraine hits Taneco", "Ukraine GS"),
]

NUMBERS = [
    ("24", "DEAD ACROSS UKRAINE, WED"),
    ("+2.05 C", "NOVEMBER PAST 2°C — A FIRST"),
    ("550 TO 850", "INDIA SEAT CAP BACKED"),
    ("181,000", "JOBLESS CLAIMS, 57-YEAR LOW"),
    ("3,915", "NEPAL MISSING DECLARED DEAD"),
    ("-14 %", "BITCOIN IN 24 HOURS"),
]

# Timeline, template style: one line, "THU IN UTC" bold, events in mixed
# case (not all caps — all-caps at 11px reads crushed). Thursday, not
# Wednesday: 2026-12-03 is a Thursday.
TIMELINE_1 = ("THU IN UTC  02:21 Mackay M5.3  03:15 Seoul: Kim Keon Hee term "
              "upheld  06:50 Kyiv: Oasis mall hit  07:01 WMO: strongest "
              "El Niño  15:00 Huang faces Senate  20:14 Clipper flyby")
TIMELINE_2 = ["THU IN UTC  02:21 Mackay M5.3  03:15 Seoul: Kim Keon Hee term upheld  06:50 Kyiv: Oasis mall hit",
              "07:01 WMO: strongest El Niño  15:00 Huang faces Senate  20:14 Clipper flyby"]

DATE_CHECK = ("Every story here happened, or was first reported, on "
              "Thursday 3 Dec 2026. Left out: 2 Dec - Kyiv embassy blast, "
              "Mauritania 224, UAE quits Sudan Quad, Kim-Xi summit, UN Lebanon, "
              "MLB lockout; 1 Dec - Buffett dies 96, India vote; 30 Nov - "
              "Mexico M6.8, Aleutian M7.5. Still to come: Kyiv mourns Friday, "
              "Kim home Friday.")

REGION_ORDER = ["EUROPE", "EAST ASIA", "MIDDLE EAST", "SOUTH ASIA",
                "NORTH AMERICA", "OCEANIA", "AFRICA", "LATIN AMERICA",
                "CARIBBEAN", "SE ASIA", "GLOBAL"]
REGION_ABBR = {"EUROPE": "EUROPE", "EAST ASIA": "E. ASIA",
               "MIDDLE EAST": "MIDEAST", "SOUTH ASIA": "S. ASIA",
               "NORTH AMERICA": "N. AMERICA", "OCEANIA": "OCEANIA",
               "AFRICA": "AFRICA", "LATIN AMERICA": "LATIN AMER.",
               "CARIBBEAN": "CARIBBEAN", "SE ASIA": "SE ASIA",
               "GLOBAL": "GLOBAL"}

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

def draw_hero_card(s, x, y, w, h):
    """Template hero, v4 enlarged: scene on top (badge + tag chip
    overlapping it), solid stat bar, kicker, serif-bold headline, body,
    WHY IT MATTERS, source. Card 330x282; scene 117px (was 90), headline
    25px (was 22), body 14px (was 12)."""
    rect(x, y, w, h, CARD)
    rect(x, y, w, 1, BORDER)
    rect(x, y + h - 1, w, 1, BORDER)
    rect(x, y, 1, h, BORDER)
    rect(x + w - 1, y, 1, h, BORDER)
    cx = x + 12
    # scene (top), badge + tag chip overlapping it
    sh = 117
    if s["scene"] == "mall_chart":
        cw = int((w - 24) * 0.54)
        draw_kyiv_chart(cx, y + 6, cw, sh)
        scene_mall(cx + cw + 6, y + 6, w - 24 - cw - 6, sh)
    else:
        SCENES[s["scene"]](cx, y + 6, w - 24, sh)
    circle(cx + 9, y + 21, 10, RED)
    draw_text(cx + 9, y + 25.5, str(s["num"]), "sans-bold", 12, WHITE, "c")
    tw_tag = text_w(s["tag"], "sans-bold", 10)
    rect(x + w - 12 - tw_tag - 10, y + 12, tw_tag + 10, 15, TAG_COLOR[s["tag"]])
    draw_text(x + w - 12 - 5, y + 24, s["tag"], "sans-bold", 10, WHITE, "r")
    # solid stat bar
    rect(cx, y + 127, w - 24, 19, s["stat_bg"])
    draw_text(cx + (w - 24) / 2, y + 141, s["stat"], "sans-bold", 12, WHITE, "c")
    assert text_w(s["stat"], "sans-bold", 12) <= w - 24, "hero %d stat too wide" % s["num"]
    # kicker
    draw_text(cx, y + 158, s["kicker"], "sans-bold", 12, NAVY, "l")
    # headline, serif bold, max 2 lines
    yy = y + 158
    lines = wrap(s["head"], "serif-bold", 25, w - 24)
    assert len(lines) <= 2, "hero %d head wraps %d" % (s["num"], len(lines))
    for ln in lines:
        yy += 27
        draw_text(cx, yy, ln, "serif-bold", 25, INK, "l")
    # body, sans, max 2 lines
    blines = wrap(s["body"], "sans", 14, w - 24)
    assert len(blines) <= 2, "hero %d body wraps %d" % (s["num"], len(blines))
    for ln in blines:
        yy += 17
        draw_text(cx, yy, ln, "sans", 14, (48, 48, 48), "l")
    # WHY IT MATTERS (one line, asserted to fit)
    yy += 16
    w1 = draw_text(cx, yy, "WHY IT MATTERS ", "sans-bold", 12, INK, "l")
    draw_text(cx + w1, yy, s["why"], "sans", 12, (48, 48, 48), "l")
    assert w1 + text_w(s["why"], "sans", 12) <= w - 24, "hero %d WHY too wide" % s["num"]
    # source
    yy += 15
    draw_text(cx, yy, s["src"], "sans", 10, GRAY, "l")
    assert yy + 4 <= y + h, "hero %d overflows: %d > %d" % (s["num"], yy + 4, y + h)


def draw_mid_card(s, x, y, w, h):
    """Template mid, v4 enlarged: small scene on top (badge + tag chip),
    bold stat line, kicker, serif-bold headline, body, source.
    Card 196x166; scene 50px (was 40), headline 17px (was 14),
    body 11px (was 10)."""
    rect(x, y, w, h, CARD)
    rect(x, y, w, 1, BORDER)
    rect(x, y + h - 1, w, 1, BORDER)
    rect(x, y, 1, h, BORDER)
    rect(x + w - 1, y, 1, h, BORDER)
    cx = x + 8
    sh = 50
    SCENES[s["scene"]](cx, y + 6, w - 16, sh)
    circle(cx + 7, y + 15, 7, RED)
    draw_text(cx + 7, y + 18, str(s["num"]), "sans-bold", 9, WHITE, "c")
    tw_tag = text_w(s["tag"], "sans-bold", 8.5)
    rect(x + w - 8 - tw_tag - 8, y + 9, tw_tag + 8, 12, TAG_COLOR[s["tag"]])
    draw_text(x + w - 8 - 4, y + 18.5, s["tag"], "sans-bold", 8.5, WHITE, "r")
    # bold stat line under the scene
    draw_text(cx, y + 70, s["stat"], "sans-bold", 11.5, s["stat_col"], "l")
    assert text_w(s["stat"], "sans-bold", 11.5) <= w - 16, "mid %d stat too wide" % s["num"]
    # kicker
    draw_text(cx, y + 84, s["kicker"], "sans-bold", 10.5, NAVY, "l")
    # headline, serif bold, max 2 lines
    yy = y + 84
    lines = wrap(s["head"], "serif-bold", 17, w - 16)
    assert len(lines) <= 2, "mid %d head wraps %d" % (s["num"], len(lines))
    for ln in lines:
        yy += 18.5
        draw_text(cx, yy, ln, "serif-bold", 17, INK, "l")
    # body, sans, max 2 lines (v4 trims keep every body at 2 lines)
    blines = wrap(s["body"], "sans", 11, w - 16)
    assert len(blines) <= 2, "mid %d body wraps %d" % (s["num"], len(blines))
    for ln in blines:
        yy += 13
        draw_text(cx, yy, ln, "sans", 11, (48, 48, 48), "l")
    # source
    yy += 13
    draw_text(cx, yy, s["src"], "sans", 10, GRAY, "l")
    assert yy + 4 <= y + h, "mid %d overflows: %d > %d" % (s["num"], yy + 4, y + h)


# ---- page assembly (mals620 template geometry, 1024x1024) ----
def build_page():
    # top strip: navy band, 24px
    rect(0, 0, W, 24, NAVY)
    draw_text(14, 17, "THE WORLD IN ONE DAY", "sans-bold", 13, WHITE, "l")
    draw_text(W - 14, 17,
              "30 STORIES · 6 REGIONS · 35 FIELDS · ALL FROM THURSDAY 3 DECEMBER 2026",
              "sans", 12, WHITE, "r")
    # masthead: huge bold serif title, auto-fit to span the page
    title = "Thursday 3 December 2026"
    tsize = 62
    while text_w(title, "serif-bold", tsize) > 996 and tsize > 30:
        tsize -= 2
    assert tsize >= 50, "title shrank to %d" % tsize
    draw_text(14, 76, title, "serif-bold", tsize, NAVY, "l")
    # red subline, serif bold, middots between the three leads
    draw_text(14, 104,
              "Kyiv mall strike kills 4 · Kim ends Beijing visit · "
              "November passes 2°C for the first time",
              "serif-bold", 17, RED, "l")
    rect(14, 112, W - 28, 2, RED)
    # numbers band: navy, 56px. GOLD sans-bold numerals (visibly not
    # white — the old cream-on-navy was a placebo), REAL gap to captions:
    # numeral baseline 150, caption caps start ~159.5 -> ~9.5px of air.
    # v4: numerals 31px (was 28); captions stay 9px (at 9.5px the Nepal
    # caption, 157px, would break the colw-16 assert).
    rect(10, 114, W - 20, 56, NAVY)
    colw = (W - 20) / 6.0
    for i, (num, lab) in enumerate(NUMBERS):
        cx = 10 + colw * i + colw / 2
        if i:
            rect(10 + colw * i - 1, 120, 1, 42, (32, 52, 104))
        if num == "550 TO 850":
            w1 = text_w("550", "sans-bold", 31)
            w2 = text_w("TO", "sans-bold", 16, spacing=1.0)
            w3 = text_w("850", "sans-bold", 31)
            gap = 10
            x = cx - (w1 + w2 + w3 + 2 * gap) / 2
            draw_text(x, 150, "550", "sans-bold", 31, GOLD, "l")
            # "TO" at 16px: same L-FONT-02 rounding trap as at 15px —
            # keep the -0.15px x / -0.1px y nudge so the O strokes land
            # even. "550"/"850" untouched.
            draw_text(x + w1 + gap - 0.15, 150 - 0.1, "TO", "sans-bold", 16,
                      GOLD, "l", spacing=1.0)
            draw_text(x + w1 + gap + w2 + gap, 150, "850", "sans-bold",
                      31, GOLD, "l")
        else:
            draw_text(cx, 150, num, "sans-bold", 31, GOLD, "c")
        # caption must sit inside its cell with >=8px air to the dividers
        # (2026-12-04: "JOBLESS CLAIMS, LOWEST SINCE 1969" at 172px
        # overflowed its 167px cell and collided with the next caption,
        # reading "1969MISSING").
        assert text_w(lab, "sans", 9) <= colw - 16, \
            "strip caption %d too wide: %r" % (i, lab)
        draw_text(cx, 164, lab, "sans", 9, CAPLT, "c")
    # region line, abbreviated names like the template. v4 has 6 regions
    # with stories (the other 5 are 0 and are dropped from the line).
    counts = region_counts()
    assert sum(counts.values()) == 30, counts
    chips = "  |  ".join("%s %d" % (REGION_ABBR[r], counts[r])
                         for r in REGION_ORDER if counts[r])
    chips += "  =  30"
    draw_text(W / 2, 186, chips, "sans-bold", 13, NAVY, "c")
    # timeline: ONE line like the template ("THU IN UTC" bold, events
    # mixed case — all-caps at 11px reads crushed). Asserted to fit.
    # v4: 12px (was 11).
    assert text_w(TIMELINE_1, "sans", 12) <= 996, "timeline too wide"
    x = 14
    x += draw_text(x, 202, "THU IN UTC  ", "sans-bold", 12, INK, "l")
    draw_text(x, 202, TIMELINE_1[len("THU IN UTC  "):], "sans", 12, INK, "l")
    # heroes: 3 across, 330x282 (v4, was 246)
    hx = [10, 348, 686]
    for s, x in zip(HEROES, hx):
        draw_hero_card(s, x, 212, 330, 282)
    # mids: two rows of five, 196x166 (v4, was 152)
    mx = [10, 214, 418, 622, 826]
    for s, x in zip(MIDS[:5], mx):
        draw_mid_card(s, x, 502, 196, 166)
    for s, x in zip(MIDS[5:], mx):
        draw_mid_card(s, x, 676, 196, 166)
    # ---- bottom: map + ALSO ON (mals620 beauty: bigger map, coloured
    # pins + legend chips, navy ALSO ON bar, bold red numbers) ----
    # v4: ALSO ON has 17 items in 3 cols x 6 rows (was 36 in 12 rows),
    # heads 11px bold (was 10); map 360x88 (was 110); legend 5 cols x
    # 3 rows (was 3 cols x 5 rows) so the bottom fits under the taller
    # hero/mid rows.
    draw_text(14, 852, "WHERE IT HAPPENED", "sans-bold", 12, NAVY, "l")
    draw_text(370, 852, "PINS 1-13", "sans-bold", 10, RED, "r")
    draw_world_map(10, 858, 360, 88)
    # Europe/Mideast pins are fanned with leader lines so every disc is
    # individually readable (Gaza vs West Bank anchors are <1px apart;
    # Kyiv vs Berlin <20px). All pairwise pin centres >= 21px apart.
    PIN_OFFSETS = {1: (14, -20), 2: (0, -22), 3: (-16, -6), 4: (34, 10),
                   5: (-12, 24), 6: (12, -26), 7: (0, 0), 8: (-28, 12),
                   9: (-12, -14), 10: (0, 26), 11: (32, -26), 12: (26, -12),
                   13: (-20, -18)}
    for s in HEROES + MIDS:
        ox, oy = PIN_OFFSETS.get(s["num"], (s["dx"], s["dy"]))
        draw_pin(10, 858, 360, 88, s["num"], s["lon"], s["lat"], ox, oy)
    pin_names = [(1, "Kyiv"), (2, "Beijing"), (3, "Pacific"), (4, "Hormuz"),
                 (5, "Kathmandu"), (6, "New Delhi"), (7, "Atlantic"),
                 (8, "Gaza"), (9, "Washington"), (10, "Riyadh"),
                 (11, "West Bank"), (12, "Seoul"), (13, "Berlin")]
    for i, (n, name) in enumerate(pin_names):
        col = 14 + (i // 3) * 72
        row = i % 3
        y = 958 + row * 11
        rect(col, y - 7, 8, 8, PIN_COLOR[n])
        draw_text(col + 12, y, "%d" % n, "sans-bold", 9.5, INK, "l")
        draw_text(col + 12 + text_w("%d " % n, "sans-bold", 9.5), y, name,
                  "sans", 9.5, INK, "l")
    # ALSO ON: navy header bar, bold red numbers, bold heads
    rect(372, 842, 642, 17, NAVY)
    draw_text(378, 854, "ALSO ON - 17 MORE, EACH WITH ITS SOURCE",
              "sans-bold", 11, WHITE, "l")
    colx = [372, 586, 800]
    for k, (num, region, head, src) in enumerate(BRIEFS):
        col = k // 6
        row = k % 6
        x = colx[col]
        base = 872 + row * 18
        draw_text(x, base, str(num), "sans-bold", 11, RED, "l")
        whead = draw_text(x + 16, base, head, "sans-bold", 11, INK, "l")
        draw_text(x + 16 + whead + 4, base, src, "sans", 9, GRAY, "l")
        assert 16 + whead + 4 + text_w(src, "sans", 9) <= 214, \
            "brief %d too wide" % num
    # DATE CHECK in a red-bordered strip at the very bottom, like the
    # template. "DATE CHECK:" bold red, body regular. 2 lines max.
    # Light pink tint inside the border so the box pops.
    rect(10, 984, W - 20, 26, (255, 243, 243))
    rect(10, 1008, W - 20, 2, RED)
    rect(10, 984, 2, 26, RED)
    rect(W - 12, 984, 2, 26, RED)
    prefix = "DATE CHECK: "
    pw = text_w(prefix, "sans-bold", 11)
    body_lines = wrap(DATE_CHECK, "sans", 11, W - 28 - pw)
    rest = DATE_CHECK
    first = body_lines[0] if body_lines else ""
    # re-wrap the remainder for line 2 at full width
    used = len(first)
    # (wrap already split on word boundaries; take the tail verbatim)
    tail = DATE_CHECK[len(first):].strip()
    tail_lines = wrap(tail, "sans", 11, W - 28) if tail else []
    assert len(tail_lines) <= 1, "DATE CHECK wraps to %d lines" % (1 + len(tail_lines))
    draw_text(14, 994, prefix, "sans-bold", 11, RED, "l")
    draw_text(14 + pw, 994, first, "sans", 11, INK, "l")
    if tail_lines:
        draw_text(14, 1006, tail_lines[0], "sans", 11, INK, "l")
    # footer legend, with tag-colour chips (same colours as the card tags)
    fx = 14
    _foot = (("OFFICIAL", TAG_COLOR["OFFICIAL"], " authority's own word  |  "),
             ("CONFIRMED", TAG_COLOR["CONFIRMED"], " 2+ sources  |  "),
             ("REPORTED", TAG_COLOR["REPORTED"], " one source  |  "),
             ("CLAIM", TAG_COLOR["CLAIM"], " one side, unverified"))
    for tag, col, tail in _foot:
        rect(fx, 1013, 7, 7, col)
        fx += 10
        fx += draw_text(fx, 1020, tag + ":", "sans-bold", 10, GRAY, "l")
        fx += draw_text(fx, 1020, tail, "sans", 10, GRAY, "l")
    draw_text(W - 14, 1020, "Scenes are drawings, not photos · times UTC",
              "sans", 10, GRAY, "r")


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
