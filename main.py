#!/usr/bin/env python3
"""World's Worst Guard Dog: The Snack Heist.

A wordless comedy picture drawn entirely by a small pure-Python rasterizer
(standard library only: zlib/struct for the PNG, math/random for the scene).
The scene is rendered at 2x and box-downsampled to 1024x1024 for clean
anti-aliased edges, then written to $MAKEFUN_OUTPUT_DIR/entry.png
(default /output/entry.png).

Story, with zero lettering anywhere: a dopey, proud guard dog in a navy cap
holds the ladder steady and gives a big thumbs-up while a smug raccoon on
the kitchen counter drags away a sack overflowing with snacks. A tipped
cookie jar, a crumb-and-paw-print trail, spilled milk and a banana peel
complete the evidence.
"""

import math
import os
import random
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor
W = H = SIZE * SS
MAX_BYTES = 1_048_576       # 1 MiB gate

INK = (43, 30, 24)          # warm near-black outline


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """RGB bytearray canvas with fast scanline-span shape fills."""

    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + 3 * n] = bytes(color) * n

    def rect(self, x, y, w, h, color):
        x0, x1 = round(x * SS), round((x + w) * SS) - 1
        for yy in range(round(y * SS), round((y + h) * SS)):
            self.span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color, outline=0):
        if outline:
            self.ellipse(cx, cy, rx + outline, ry + outline, INK)
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, round(cx - dx), round(cx + dx), color)

    def poly(self, pts, color, outline=0):
        if outline:
            gx = sum(p[0] for p in pts) / len(pts)
            gy = sum(p[1] for p in pts) / len(pts)
            big = []
            for x, y in pts:
                d = math.hypot(x - gx, y - gy) or 1.0
                big.append((x + (x - gx) / d * outline,
                            y + (y - gy) / d * outline))
            self.poly(big, INK)
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(p)):
                x0, y0 = p[i]
                x1, y1 = p[(i + 1) % len(p)]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    xs.append(x0 + (yy - y0) / (y1 - y0) * (x1 - x0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, round(xs[i]), round(xs[i + 1]), color)

    def poly_alpha(self, pts, color, alpha):
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        keep = 255 - alpha
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            if yy < 0 or yy >= H:
                continue
            xs = []
            for i in range(len(p)):
                x0, y0 = p[i]
                x1, y1 = p[(i + 1) % len(p)]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    xs.append(x0 + (yy - y0) / (y1 - y0) * (x1 - x0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                x0 = max(0, round(xs[i])); x1 = min(W - 1, round(xs[i + 1]))
                base = yy * W * 3
                for xx in range(x0, x1 + 1):
                    j = base + 3 * xx
                    self.buf[j] = (self.buf[j] * keep + color[0] * alpha) // 255
                    self.buf[j+1] = (self.buf[j+1] * keep + color[1] * alpha) // 255
                    self.buf[j+2] = (self.buf[j+2] * keep + color[2] * alpha) // 255

    def rrect(self, x, y, w, h, r, color, outline=0):
        if outline:
            self.rrect(x - outline, y - outline, w + 2 * outline,
                       h + 2 * outline, r + outline, INK)
        self.rect(x + r, y, w - 2 * r, h, color)
        self.rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.ellipse(cx, cy, r, r, color)

    def line(self, x0, y0, x1, y1, width, color, outline=0):
        """Thick capsule segment: circles stamped along the path."""
        if outline:
            self.line(x0, y0, x1, y1, width + 2 * outline, INK)
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(2.0, width / 3)))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                          width / 2, width / 2, color)

    def arc(self, cx, cy, r, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * r / 4))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.ellipse(cx + r * math.cos(a), cy + r * math.sin(a),
                          width / 2, width / 2, color)

    def star(self, cx, cy, r, color, outline=0):
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rad = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.poly(pts, color, outline)

    def heart(self, cx, cy, s, color):
        self.ellipse(cx - s * 0.42, cy - s * 0.25, s * 0.48, s * 0.48, color)
        self.ellipse(cx + s * 0.42, cy - s * 0.25, s * 0.48, s * 0.48, color)
        self.poly([(cx - s * 0.86, cy), (cx + s * 0.86, cy),
                   (cx, cy + s * 1.05)], color)

    def sparkle(self, cx, cy, r, color):
        self.poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
                   (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
                   (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
                   (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], color)


# ---------------------------------------------------------------- snacks
def cookie(c, cx, cy, r):
    c.ellipse(cx, cy, r, r * 0.92, (196, 128, 62), outline=3)
    c.ellipse(cx - r * 0.25, cy - r * 0.3, r * 0.72, r * 0.6, (222, 158, 86))
    for dx, dy in ((-0.4, -0.2), (0.25, -0.45), (0.45, 0.25),
                   (-0.15, 0.4), (0.05, 0.0)):
        c.ellipse(cx + dx * r, cy + dy * r, r * 0.14, r * 0.14, (84, 46, 26))


def donut(c, cx, cy, r, frosting):
    c.ellipse(cx, cy, r, r * 0.9, (222, 164, 92), outline=3)
    c.ellipse(cx, cy - r * 0.08, r * 0.82, r * 0.72, frosting)
    rng = random.Random(int(cx * 7 + cy))
    cols = [(255, 255, 255), (255, 214, 64), (84, 200, 255), (120, 230, 140)]
    for _ in range(14):
        a, d = rng.uniform(0, 6.28), rng.uniform(0.35, 0.75) * r
        x, y = cx + d * math.cos(a), cy - r * 0.08 + d * 0.85 * math.sin(a)
        c.line(x - 3, y, x + 3, y + 2, 3.5, rng.choice(cols))
    c.ellipse(cx, cy, r * 0.3, r * 0.27, (222, 164, 92), outline=2)


def cheese(c, cx, cy, s):
    c.poly([(cx - s, cy + s * 0.55), (cx + s, cy + s * 0.55),
            (cx + s * 0.25, cy - s * 0.75)], (255, 196, 52), outline=3)
    for dx, dy, r in ((-0.35, 0.25, 0.16), (0.35, 0.3, 0.2), (0.1, -0.15, 0.13)):
        c.ellipse(cx + dx * s, cy + dy * s, r * s, r * s, (232, 158, 30))


def cupcake(c, cx, cy, s):
    c.poly([(cx - s * 0.7, cy), (cx + s * 0.7, cy),
            (cx + s * 0.5, cy + s), (cx - s * 0.5, cy + s)],
           (90, 170, 220), outline=3)
    for dx in (-0.35, 0.0, 0.35):
        c.line(cx + dx * s, cy + s * 0.12, cx + dx * s * 0.8, cy + s * 0.9,
               4, (60, 130, 180))
    c.ellipse(cx, cy - s * 0.18, s * 0.78, s * 0.5, (255, 150, 190), outline=3)
    c.ellipse(cx, cy - s * 0.55, s * 0.5, s * 0.38, (255, 175, 208))
    c.ellipse(cx, cy - s * 0.95, s * 0.22, s * 0.22, (220, 40, 60), outline=2)
    c.ellipse(cx - s * 0.07, cy - s * 1.02, s * 0.07, s * 0.07, (255, 255, 255))


def chips_bag(c, cx, cy, s, color):
    c.poly([(cx - s * 0.62, cy - s), (cx + s * 0.62, cy - s),
            (cx + s * 0.78, cy + s), (cx - s * 0.78, cy + s)], color, outline=3)
    c.rect(cx - s * 0.62, cy - s, s * 1.24, s * 0.22, mix(color, (0, 0, 0), 0.25))
    c.rect(cx - s * 0.7, cy + s * 0.78, s * 1.4, s * 0.22,
           mix(color, (0, 0, 0), 0.25))
    c.ellipse(cx, cy + s * 0.05, s * 0.42, s * 0.42, (255, 240, 200))
    c.ellipse(cx, cy + s * 0.05, s * 0.3, s * 0.3, (255, 196, 52))
    c.star(cx, cy + s * 0.05, s * 0.2, (235, 90, 40))


def sausage_chain(c, x, y, n, drop):
    for i in range(n):
        cx = x + (14 if i % 2 else -14)
        cy = y + i * drop
        c.ellipse(cx, cy, 17, drop * 0.62, (178, 74, 54), outline=3)
        c.ellipse(cx - 6, cy - drop * 0.25, 6, drop * 0.3, (214, 120, 92))


def paw_print(c, cx, cy, s, color, flip=1):
    c.ellipse(cx, cy, s * 0.55, s * 0.45, color)
    for dx, dy in ((-0.62, -0.55), (-0.22, -0.78), (0.22, -0.78), (0.62, -0.55)):
        c.ellipse(cx + dx * s * flip, cy + dy * s, s * 0.2, s * 0.27, color)


# ---------------------------------------------------------------- scene
def draw():
    c = Canvas()
    rng = random.Random(20261220)

    # --- night kitchen wall, vertical gradient
    top, bot = (24, 52, 74), (46, 96, 104)
    for y in range(0, 470):
        c.rect(0, y, SIZE, 1, mix(top, bot, y / 470))
    # wallpaper dots
    for _ in range(260):
        x, y = rng.uniform(0, SIZE), rng.uniform(0, 330)
        c.ellipse(x, y, 3, 3, (255, 255, 255) if rng.random() < 0.3
                  else (38, 78, 92))

    # --- window with moon (top right), curtains
    c.rrect(688, 36, 292, 268, 18, (16, 34, 66), outline=5)
    for _ in range(46):
        x, y = rng.uniform(700, 968), rng.uniform(48, 292)
        c.sparkle(x, y, rng.uniform(3, 7), (255, 246, 200))
    c.ellipse(905, 105, 42, 42, (255, 240, 180), outline=3)
    c.ellipse(890, 92, 9, 9, (238, 218, 150))
    c.ellipse(918, 122, 7, 7, (238, 218, 150))
    c.rect(828, 36, 10, 268, (96, 64, 40))
    c.rect(688, 164, 292, 10, (96, 64, 40))
    for x0 in (688, 930):
        c.poly([(x0, 36), (x0 + 50, 36), (x0 + 34, 304), (x0, 304)],
               (196, 70, 84), outline=3)
        for i in range(3):
            c.line(x0 + 12 + i * 13, 44, x0 + 8 + i * 10, 296, 5,
                   (164, 48, 64))

    # --- upper cabinets (top left) + shelf jars
    c.rrect(28, 34, 400, 196, 14, (122, 82, 50), outline=5)
    for i, x in enumerate((44, 178, 312)):
        c.rrect(x, 50, 118, 164, 10, (146, 102, 64), outline=3)
        c.rrect(x + 14, 64, 90, 136, 8, (132, 90, 56))
        c.ellipse(x + (102 if i < 2 else 16), 132, 8, 8, (255, 205, 84),
                  outline=2)
    c.rect(448, 150, 210, 14, (122, 82, 50))
    for i, (jx, col) in enumerate(((470, (235, 120, 90)), (528, (120, 200, 150)),
                                   (586, (250, 200, 90)))):
        c.rrect(jx, 92, 44, 58, 8, (210, 232, 238), outline=3)
        c.rect(jx + 4, 112, 36, 34, col)
        c.rect(jx - 2, 84, 48, 12, (90, 60, 38))
    # hanging pans
    for px, pr in ((486, 30), (560, 24), (626, 28)):
        c.line(px, 236, px, 262, 7, INK)
        c.ellipse(px, 262 + pr, pr, pr, (70, 78, 90), outline=3)
        c.ellipse(px, 262 + pr, pr * 0.68, pr * 0.68, (104, 114, 130))
        c.ellipse(px - pr * 0.3, 262 + pr * 0.7, pr * 0.2, pr * 0.14,
                  (170, 182, 198))

    c.ellipse(648, 78, 38, 38, (240, 244, 248), outline=5)
    c.ellipse(648, 78, 31, 31, (255, 252, 240))
    for i in range(12):
        a = i * math.pi / 6
        c.ellipse(648 + 25 * math.cos(a), 78 + 25 * math.sin(a), 2.6, 2.6,
                  (90, 100, 114))
    c.line(648, 78, 648, 56, 6, INK)
    c.line(648, 78, 666, 88, 6, INK)
    c.ellipse(648, 78, 6, 6, (206, 52, 60), outline=2)

    # --- tiled backsplash
    c.rect(0, 330, SIZE, 126, (94, 158, 152))
    for tx in range(0, SIZE, 64):
        for ty in range(330, 456, 42):
            shade = (104, 170, 162) if (tx // 64 + ty // 42) % 2 else (86, 146, 140)
            c.rect(tx + 2, ty + 2, 60, 38, shade)
            c.rect(tx + 2, ty + 2, 60, 7, mix(shade, (255, 255, 255), 0.18))

    # --- counter slab + lower cabinets
    c.rect(0, 452, SIZE, 38, (196, 144, 92))
    c.rect(0, 452, SIZE, 10, (226, 178, 122))
    c.rect(0, 482, SIZE, 8, (150, 104, 62))
    for gx in range(0, SIZE, 46):                       # wood grain
        c.line(gx, 466 + (gx % 3) * 4, gx + 30, 466 + (gx % 3) * 4, 3,
               (172, 122, 74))
    c.rect(0, 490, SIZE, 318, (36, 96, 102))
    for i, x in enumerate((24, 268, 512, 756)):
        c.rrect(x, 512, 220, 272, 12, (44, 112, 118), outline=4)
        c.rrect(x + 18, 530, 184, 236, 10, (38, 100, 108))
        c.rrect(x + 78, 522, 64, 12, 6, (255, 205, 84), outline=2)
    # oven window + knobs on the right cabinet
    c.rrect(786, 566, 160, 150, 12, (30, 34, 44), outline=4)
    c.poly([(800, 700), (880, 580), (920, 580), (840, 700)], (66, 84, 104))
    for kx in (800, 848, 896):
        c.ellipse(kx, 548, 13, 13, (52, 58, 68), outline=2)
        c.line(kx, 548, kx + 8, 540, 4, (255, 205, 84))

    # --- floor planks + rug
    for y in range(808, SIZE):
        c.rect(0, y, SIZE, 1, mix((128, 88, 56), (94, 62, 40),
                                  (y - 808) / 216))
    for fy in range(808, SIZE, 44):
        c.rect(0, fy, SIZE, 4, (78, 50, 32))
    for fx in range(0, SIZE, 170):
        c.rect(fx + (fy % 90), 808, 4, 216, (86, 56, 36))
    c.ellipse(430, 946, 330, 62, (168, 62, 74), outline=4)
    c.ellipse(430, 946, 288, 48, (196, 84, 94))
    c.ellipse(430, 946, 238, 36, (168, 62, 74))
    for i in range(16):
        a = i * math.pi / 8
        c.ellipse(430 + 262 * math.cos(a), 946 + 42 * math.sin(a), 9, 6,
                  (255, 214, 140))

    # flashlight beam cone washing over the cabinets toward the thief
    c.poly_alpha([(196, 884), (596, 318), (884, 286), (214, 842)],
                 (255, 238, 170), 62)
    c.poly_alpha([(204, 874), (648, 344), (836, 322), (218, 850)],
                 (255, 246, 196), 55)

    # --- sink + faucet on counter (left of raccoon)
    c.rrect(452, 438, 150, 22, 9, (150, 162, 174), outline=3)
    c.rrect(466, 442, 122, 13, 6, (104, 118, 132))
    c.line(492, 438, 492, 384, 13, (170, 182, 196), outline=3)
    c.arc(524, 384, 32, math.pi, 2 * math.pi, 13, (170, 182, 196))
    c.line(556, 384, 556, 404, 13, (170, 182, 196), outline=3)
    c.ellipse(556, 418, 5, 9, (140, 210, 250))
    c.ellipse(556, 438, 4, 7, (140, 210, 250))

    # --- snacks waiting on the counter (left side)
    # cake stand with a slice missing
    c.line(96, 452, 96, 420, 10, (170, 182, 196), outline=2)
    c.ellipse(96, 452, 42, 9, (170, 182, 196), outline=2)
    c.ellipse(96, 416, 74, 16, (220, 230, 238), outline=3)
    c.rrect(40, 356, 112, 56, 10, (255, 150, 190), outline=3)
    c.rect(40, 382, 112, 12, (255, 240, 220))
    for bx in range(52, 146, 18):
        c.ellipse(bx, 360, 9, 9, (220, 40, 60), outline=2)
    # popcorn bowl
    c.poly([(196, 404), (292, 404), (272, 452), (216, 452)],
           (235, 90, 60), outline=3)
    for px, py, pr in ((214, 398, 20), (244, 386, 24), (274, 398, 20),
                       (230, 404, 18), (260, 404, 18)):
        c.ellipse(px, py, pr, pr * 0.85, (255, 244, 205), outline=2)
        c.ellipse(px, py, pr * 0.4, pr * 0.34, (246, 214, 130))
    chips_bag(c, 352, 398, 52, (60, 140, 220))
    cupcake(c, 424, 404, 34)
    donut(c, 492, 430, 30, (248, 110, 170))
    donut(c, 492, 402, 28, (120, 200, 240))
    cheese(c, 548, 424, 30)

    # --- tipped cookie jar, cookies spilling toward the raccoon
    c.poly([(560, 392), (632, 366), (656, 438), (582, 452)],
           (196, 226, 232), outline=4)
    c.ellipse(646, 402, 20, 38, (170, 210, 220), outline=3)
    c.ellipse(646, 402, 12, 28, (120, 80, 50))
    cookie(c, 584, 410, 24)
    cookie(c, 612, 426, 20)
    c.ellipse(540, 350, 26, 12, (196, 70, 84), outline=3)   # jar lid, popped off
    c.ellipse(540, 342, 10, 8, (255, 205, 84), outline=2)
    cookie(c, 742, 442, 19)
    cookie(c, 776, 448, 16)

    # --- ladder the dog is proudly holding steady
    rail = (150, 104, 62)
    c.line(512, 902, 612, 458, 20, rail, outline=4)
    c.line(596, 902, 696, 458, 20, rail, outline=4)
    for i in range(6):
        t = 0.1 + i * 0.16
        x0, y0 = 512 + 100 * t, 902 - 444 * t
        c.line(x0, y0, x0 + 84, y0, 15, (196, 144, 92), outline=3)
    cookie(c, 618, 640, 17)          # snack dropped on a rung
    donut(c, 588, 764, 20, (120, 200, 240))

    # =====================================================================
    # THE DOG — big, golden, dopey-proud, standing on hind legs
    # =====================================================================
    fur, fur_d, cream = (232, 168, 84), (196, 128, 56), (255, 240, 214)
    # wagging tail (behind body) + motion arcs
    c.line(428, 800, 520, 716, 44, fur, outline=5)
    c.ellipse(528, 708, 30, 30, cream, outline=4)
    for r in (58, 86):
        c.arc(500, 726, r, -1.15, -0.25, 8, (255, 240, 200))
        c.arc(500, 726, r, 0.35, 1.15, 8, (255, 240, 200))
    # legs + feet
    c.line(238, 842, 222, 934, 74, fur, outline=5)
    c.line(378, 842, 396, 934, 74, fur, outline=5)
    c.ellipse(214, 950, 58, 26, fur, outline=5)
    c.ellipse(406, 950, 58, 26, fur, outline=5)
    for fx in (214, 406):
        for dx in (-30, 0, 30):
            c.line(fx + dx, 936, fx + dx, 954, 5, fur_d)
    # body + belly
    c.ellipse(308, 706, 158, 202, fur, outline=6)
    c.ellipse(308, 740, 104, 150, cream)
    for _ in range(70):                       # fur speckles
        a, d = rng.uniform(0, 6.28), rng.uniform(0.55, 0.95)
        x, y = 308 + 150 * d * math.cos(a), 706 + 194 * d * math.sin(a)
        c.line(x, y, x + 5, y + 7, 3.5, mix(fur, fur_d, 0.55))
    # right arm (viewer right) reaching out to grip the ladder rail
    c.line(428, 640, 548, 688, 58, fur, outline=5)
    c.ellipse(566, 692, 37, 35, fur, outline=5)
    for dx in (-20, 0, 20):                   # toes wrapping the rail
        c.ellipse(566 + dx, 664, 13, 17, fur, outline=3)
    # left arm (viewer left) raised in an open cheering wave
    c.line(176, 646, 110, 560, 58, fur, outline=5)
    for r in (66, 94):
        c.arc(102, 522, r, -2.5, -1.5, 8, (255, 240, 200))
    c.ellipse(102, 522, 42, 46, fur, outline=5)
    for dx, dy in ((-30, -34), (0, -44), (30, -34)):
        c.ellipse(102 + dx, 522 + dy, 15, 20, fur, outline=4)
    c.ellipse(102, 532, 21, 17, (248, 150, 140))       # main pad
    for dx, dy in ((-27, -16), (0, -24), (27, -16)):
        c.ellipse(102 + dx, 522 + dy, 9, 11, (248, 150, 140))
    # ears (floppy, behind head)
    c.ellipse(168, 356, 52, 118, fur_d, outline=6)
    c.ellipse(452, 356, 52, 118, fur_d, outline=6)
    c.ellipse(176, 372, 28, 84, (172, 106, 44))
    c.ellipse(444, 372, 28, 84, (172, 106, 44))
    # head
    c.ellipse(310, 338, 168, 152, fur, outline=6)
    c.ellipse(310, 300, 150, 118, (240, 182, 102))
    # muzzle + nose
    c.ellipse(330, 414, 104, 74, cream, outline=4)
    c.ellipse(338, 378, 40, 28, (52, 38, 36), outline=3)
    c.ellipse(324, 368, 13, 8, (255, 255, 255))
    c.line(338, 404, 338, 424, 6, INK)
    # enormous open grin: dark mouth, teeth, lolling tongue
    c.poly([(240, 424), (420, 424), (398, 484), (330, 506), (262, 484)],
           (122, 36, 44), outline=4)
    c.rrect(300, 426, 26, 34, 7, (255, 255, 255), outline=3)
    c.rrect(330, 426, 26, 34, 7, (255, 255, 255), outline=3)
    c.ellipse(330, 500, 32, 44, (248, 128, 152), outline=4)
    c.line(330, 472, 330, 528, 5, (222, 96, 124))
    c.arc(252, 420, 30, 0.2, 1.9, 8, INK)
    c.arc(408, 420, 30, 1.2, 2.9, 8, INK)
    # eyes gazing up at the raccoon, delighted
    for ex in (248, 372):
        c.ellipse(ex, 316, 37, 44, (255, 255, 255), outline=4)
        c.ellipse(ex + 13, 300, 19, 23, (52, 38, 36))
        c.ellipse(ex + 19, 290, 6, 7, (255, 255, 255))
        c.ellipse(ex + 6, 308, 3.5, 4, (255, 255, 255))
    c.arc(248, 258, 34, math.pi * 1.18, math.pi * 1.82, 9, fur_d)  # brows up
    c.arc(372, 258, 34, math.pi * 1.18, math.pi * 1.82, 9, fur_d)
    # blush cheeks + freckles
    c.ellipse(196, 404, 30, 18, (248, 150, 130))
    c.ellipse(430, 404, 30, 18, (248, 150, 130))
    for dx, dy in ((-52, 6), (-38, 16), (58, 4), (72, 14)):
        c.ellipse(330 + dx, 404 + dy, 4, 4, fur_d)
    # navy guard cap, tilted, gold star badge (no lettering)
    c.poly([(196, 252), (240, 158), (392, 140), (438, 238), (380, 268),
            (248, 276)], (38, 58, 110), outline=5)
    c.ellipse(322, 262, 138, 30, (28, 44, 88), outline=4)   # brim
    c.rect(232, 232, 196, 20, (255, 205, 84))
    c.star(322, 196, 34, (255, 205, 84), outline=3)
    c.ellipse(322, 196, 10, 10, (235, 160, 40))
    # red collar + gold tag
    c.arc(310, 500, 104, 0.35, math.pi - 0.35, 24, (206, 52, 60))
    c.star(310, 604, 24, (255, 205, 84), outline=3)
    # hearts of pure admiration floating up
    c.heart(128, 372, 26, (248, 110, 150))
    c.heart(500, 330, 20, (248, 140, 170))
    c.heart(462, 262, 15, (248, 110, 150))

    # =====================================================================
    # THE RACCOON — tiny, smug, mid-heist on the counter
    # =====================================================================
    grey, grey_d, mask = (138, 146, 158), (92, 100, 114), (44, 48, 60)
    # big striped tail curling out to the left
    tail_pts = [(806, 424), (918, 462), (994, 410), (1002, 318), (968, 252)]
    for i in range(len(tail_pts) - 1):
        col = grey if i % 2 == 0 else mask
        c.line(*tail_pts[i], *tail_pts[i + 1], 50 - i * 5, col, outline=4)
    c.ellipse(964, 246, 23, 23, grey, outline=4)
    # sack of loot first (raccoon drags it), overflowing
    c.ellipse(918, 368, 102, 92, (176, 140, 96), outline=6)
    c.ellipse(918, 392, 84, 66, (192, 156, 110))
    c.poly([(862, 300), (974, 300), (950, 340), (886, 340)],
           (150, 116, 76), outline=4)
    for dx in (-52, -18, 18, 52):             # sack stitching
        c.line(918 + dx, 330, 918 + dx, 436, 4, (150, 116, 76))
    donut(c, 872, 292, 34, (248, 110, 170))
    cookie(c, 934, 282, 32)
    cheese(c, 972, 318, 34)
    chips_bag(c, 918, 238, 40, (235, 90, 60))
    sausage_chain(c, 848, 352, 3, 32)
    cupcake(c, 838, 330, 28)
    # body + belly + feet
    c.ellipse(736, 372, 96, 84, grey, outline=6)
    c.ellipse(730, 392, 58, 56, (226, 230, 236))
    c.ellipse(682, 450, 34, 15, grey_d, outline=4)
    c.ellipse(786, 450, 34, 15, grey_d, outline=4)
    for fx in (682, 786):
        for dx in (-16, 0, 16):
            c.line(fx + dx, 442, fx + dx, 456, 4, mask)
    # arm dragging the sack
    c.line(812, 356, 872, 330, 40, grey, outline=5)
    c.ellipse(876, 328, 24, 22, grey_d, outline=4)
    # other arm hoisting a cookie in triumph
    c.line(668, 340, 606, 276, 40, grey, outline=5)
    c.ellipse(602, 270, 23, 21, grey_d, outline=4)
    cookie(c, 588, 228, 38)
    # ears
    for ex, flip in ((656, -1), (796, 1)):
        c.ellipse(ex + flip * 22, 186, 27, 32, grey, outline=5)
        c.ellipse(ex + flip * 22, 192, 13, 18, (226, 150, 160))
    # head
    c.ellipse(728, 262, 98, 84, grey, outline=6)
    c.poly([(668, 300), (728, 352), (788, 300), (788, 262), (668, 262)],
           (226, 230, 236))                                # pale muzzle wedge
    # bandit mask across the eyes
    c.poly([(634, 238), (822, 238), (806, 292), (728, 306), (650, 292)],
           mask, outline=4)
    # smug half-lidded eyes looking straight at the viewer
    for ex in (688, 768):
        c.ellipse(ex, 266, 21, 17, (255, 255, 255), outline=3)
        c.ellipse(ex, 270, 9, 10, (30, 30, 38))
        c.ellipse(ex + 3, 265, 3, 3.5, (255, 255, 255))
        c.rect(ex - 23, 246, 46, 13, mask)                 # heavy lids
        c.line(ex - 22, 260, ex + 22, 260, 5, INK)
    c.arc(688, 240, 26, math.pi * 1.15, math.pi * 1.8, 7, grey_d)
    c.arc(768, 240, 26, math.pi * 1.2, math.pi * 1.85, 7, grey_d)
    # nose + self-satisfied grin with one tooth
    c.ellipse(728, 316, 17, 12, (40, 36, 42), outline=3)
    c.ellipse(722, 311, 5, 3.5, (255, 255, 255))
    c.arc(728, 322, 40, 0.25, math.pi - 0.55, 7, INK)
    c.poly([(748, 344), (766, 340), (760, 362)], (255, 255, 255), outline=2)
    c.ellipse(662, 318, 17, 11, (248, 150, 140))           # pleased blush
    c.ellipse(794, 318, 17, 11, (248, 150, 140))
    for sgn in (-1, 1):                                    # whiskers
        for dy in (-6, 4, 14):
            c.line(728 + sgn * 34, 320 + dy, 728 + sgn * 92, 312 + dy * 2,
                   3.5, (240, 244, 248))

    # --- sparkles around the haul
    for sx, sy, sr in ((826, 196, 20), (982, 210, 16), (556, 180, 15),
                       (636, 118, 12), (1010, 420, 14), (516, 520, 13)):
        c.sparkle(sx, sy, sr, (255, 226, 120))

    # --- evidence trail on the floor
    c.ellipse(700, 892, 120, 26, (196, 226, 240), outline=3)   # spilled milk
    c.ellipse(700, 888, 88, 17, (224, 242, 250))
    for dx, dy, r in ((-118, -6, 9), (112, -2, 8), (-70, 16, 7), (76, 18, 7)):
        c.ellipse(700 + dx, 892 + dy, r, r * 0.6, (224, 242, 250))
    c.rrect(652, 832, 46, 62, 5, (240, 244, 248), outline=3)    # milk carton
    c.poly([(652, 834), (675, 812), (698, 834)], (220, 232, 240), outline=3)
    c.rect(652, 856, 46, 20, (90, 170, 220))
    c.ellipse(675, 866, 9, 7, (255, 255, 255))
    # banana peel
    for dx, dy in ((-84, 40), (-34, 58), (34, 58), (86, 38)):
        c.poly([(872, 900), (872 + dx, 900 + dy),
                (872 + dx * 0.55, 900 + dy * 0.55)], (255, 214, 64), outline=3)
    c.ellipse(872, 896, 20, 16, (255, 226, 110), outline=3)
    donut(c, 792, 946, 30, (140, 100, 220))                     # escaped donut
    cookie(c, 660, 962, 24)
    cheese(c, 940, 858, 30)
    paw_print(c, 560, 936, 30, (70, 44, 28))
    paw_print(c, 636, 972, 26, (70, 44, 28), flip=-1)
    paw_print(c, 730, 936, 24, (120, 84, 50))
    paw_print(c, 820, 976, 22, (120, 84, 50), flip=-1)
    for _ in range(90):                                         # crumbs
        x, y = rng.uniform(470, 1000), rng.uniform(846, 1006)
        c.ellipse(x, y, rng.uniform(2.5, 6), rng.uniform(2.5, 5),
                  rng.choice([(196, 128, 62), (222, 164, 92), (150, 96, 48)]))
    # flashlight on the floor, still heroically illuminating the thief
    c.poly([(118, 858), (196, 884), (182, 922), (104, 896)],
           (206, 52, 60), outline=4)
    c.poly([(182, 884), (216, 894), (206, 926), (172, 916)],
           (255, 205, 84), outline=4)
    c.ellipse(202, 910, 12, 17, (255, 248, 210), outline=3)
    # soft vignette corners
    for i in range(26):
        t = i / 26
        col = mix((16, 30, 42), (46, 96, 104), t)
        c.rect(0, i, 60 - i * 2, 1, col)
        c.rect(SIZE - 60 + i * 2, i, 60 - i * 2, 1, col)
    return c


def downsample(c):
    """Box-downsample the 2x buffer to 1024x1024 RGB rows."""
    src, rows = c.buf, []
    stride = W * 3
    for y in range(SIZE):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            i = r0 + 6 * x
            j = r1 + 6 * x
            o = 3 * x
            n = (x * 374761393) ^ (y * 668265263)
            n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
            g = ((n >> 16) % 5) - 2
            row[o] = min(255, max(0, ((src[i] + src[i + 3] + src[j] + src[j + 3] + 2) >> 2) + g))
            row[o + 1] = min(255, max(0, ((src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4] + 2) >> 2) + g))
            row[o + 2] = min(255, max(0, ((src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5] + 2) >> 2) + g))
        rows.append(bytes(row))
    return rows


def write_png(rows, path):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    path = os.path.join(out_dir, "entry.png")
    size = write_png(downsample(draw()), path)
    # read-back verification against the gate
    with open(path, "rb") as fh:
        head = fh.read(33)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    w, h = struct.unpack(">II", head[16:24])
    assert (w, h) == (SIZE, SIZE), f"dimensions {w}x{h}"
    assert size <= MAX_BYTES, f"{size} bytes exceeds 1 MiB"
    print(f"entry.png: {w}x{h}, {size} bytes -> {path}")


if __name__ == "__main__":
    main()
