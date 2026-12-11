#!/usr/bin/env python3
"""Fridge at 3 A.M.: 5 mourners, 1 expired yogurt, 214 days past date,
1 birthday candle -- a tiny funeral under the fridge light.

Pure Python stdlib only: own PNG encoder (zlib+struct), own drawing
primitives, 2x supersampling then box downsample to 1024x1024.
Writes /output/entry.png (falls back to ./entry.png if /output is
not writable).
"""
import math
import os
import struct
import zlib

S = 2                 # supersample factor
W = H = 1024 * S      # internal canvas

# ---- palette -------------------------------------------------------------
INK      = (24, 22, 38)
NIGHT    = (7, 12, 28)
FRIDGE   = (26, 44, 72)
FRIDGE_D = (16, 30, 54)
SHELF    = (92, 130, 168)
SHELF_D  = (52, 82, 116)
GLOW     = (255, 214, 130)
CREAM    = (255, 243, 214)
WHITE    = (250, 250, 246)
MILK_B   = (74, 144, 217)
CHEESE   = (255, 196, 64)
CHEESE_D = (232, 158, 32)
TOMATO   = (232, 62, 52)
TOMATO_D = (190, 38, 36)
LEAF     = (64, 176, 92)
LEAF_D   = (38, 130, 66)
PICKLE   = (92, 184, 92)
PICKLE_D = (54, 140, 66)
CARROT   = (247, 133, 51)
CARROT_D = (214, 102, 30)
COFFIN   = (122, 76, 44)
COFFIN_D = (92, 54, 30)
COFFIN_L = (160, 106, 62)
YOGURT   = (255, 226, 232)
YOGURT_D = (244, 170, 196)
MOLD     = (110, 190, 110)
TEAR     = (150, 214, 255)
GOLD     = (255, 205, 70)
BLACK    = (30, 30, 42)
MUTED    = (58, 82, 116)
MUTED2   = (76, 104, 142)
PINK     = (255, 150, 170)


class Canvas:
    def __init__(self):
        self.pix = bytearray(W * H * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0); x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        n = x1 - x0 + 1
        self.pix[i:i + n * 3] = bytes(color) * n

    def _span_alpha(self, y, x0, x1, color, a):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0); x1 = min(W - 1, x1)
        if x1 < x0:
            return
        ia = 255 - a
        r, g, b = color
        pix = self.pix
        i = (y * W + x0) * 3
        for _ in range(x0, x1 + 1):
            pix[i] = (r * a + pix[i] * ia) // 255
            pix[i + 1] = (g * a + pix[i + 1] * ia) // 255
            pix[i + 2] = (b * a + pix[i + 2] * ia) // 255
            i += 3

    def rect(self, x, y, w, h, color, alpha=255):
        x0, y0 = int(x * S), int(y * S)
        x1, y1 = int((x + w) * S) - 1, int((y + h) * S) - 1
        for yy in range(y0, y1 + 1):
            if alpha == 255:
                self._span(yy, x0, x1, color)
            else:
                self._span_alpha(yy, x0, x1, color, alpha)

    def rrect(self, x, y, w, h, r, color, alpha=255):
        for ly in range(int(y), int(y + h)):
            dy = 0
            if ly < y + r:
                dy = (y + r) - ly
            elif ly > y + h - r:
                dy = ly - (y + h - r)
            inset = 0
            if dy:
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            self.rect(x + inset, ly, w - 2 * inset, 1.02, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        y0, y1 = int((cy - ry) * S), int((cy + ry) * S)
        for yy in range(y0, y1 + 1):
            t = ((yy / S) - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            if alpha == 255:
                self._span(yy, int((cx - dx) * S), int((cx + dx) * S), color)
            else:
                self._span_alpha(yy, int((cx - dx) * S), int((cx + dx) * S),
                                 color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def poly(self, pts, color, alpha=255):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * S), int(max(ys) * S)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            ly = yy / S
            xs = []
            for i in range(n):
                x_a, y_a = pts[i]
                x_b, y_b = pts[(i + 1) % n]
                if (y_a <= ly < y_b) or (y_b <= ly < y_a):
                    xs.append(x_a + (ly - y_a) * (x_b - x_a) / (y_b - y_a))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if alpha == 255:
                    self._span(yy, int(xs[i] * S), int(xs[i + 1] * S), color)
                else:
                    self._span_alpha(yy, int(xs[i] * S), int(xs[i + 1] * S),
                                     color, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=255):
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * width / 2, dx / ln * width / 2
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color, alpha)
        self.circle(x0, y0, width / 2, color, alpha)
        self.circle(x1, y1, width / 2, color, alpha)

    def polyline(self, pts, width, color, alpha=255):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      width, color, alpha)

    def outline_poly(self, pts, width, color):
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            self.line(a[0], a[1], b[0], b[1], width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * 24))
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color)

    def teardrop(self, cx, cy, r, color=TEAR):
        pts = []
        for i in range(25):
            t = i / 24 * 2 * math.pi
            # pointed top, round bottom
            x = cx + r * math.sin(t) * (0.55 + 0.45 * math.sin(t / 2) ** 2)
            y = cy - r * 1.5 * math.cos(t) * (0.6 + 0.4 * math.cos(t))
            pts.append((x, y))
        self.poly(pts, color)
        self.circle(cx - r * 0.3, cy + r * 0.35, r * 0.22, WHITE)


# 5x7 bitmap font, only glyphs we need
FONT = {
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'I': ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'X': ["10001", "01010", "00100", "00100", "00100", "01010", "10001"],
    'D': ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'Y': ["10001", "01010", "00100", "00100", "00100", "00100", "00100"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    '2': ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    '1': ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    '4': ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    '3': ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    '.': ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ' ': ["00000"] * 7,
}


def draw_text(c, text, cx, cy, scale, color):
    w = len(text) * 6 * scale - scale
    x = cx - w / 2
    y = cy - 3.5 * scale
    for ch in text:
        glyph = FONT.get(ch, FONT[' '])
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == '1':
                    c.rect(x + col * scale, y + row * scale,
                           scale * 1.02, scale * 1.02, color)
        x += 6 * scale


def sad_face(c, cx, cy, scale=1.0, look=0):
    """Closed grieving eyes, slanted brows, small wavy mouth, tears."""
    ex = 26 * scale
    for sgn in (-1, 1):
        # sad brow: inner end raised, outer end drooping
        c.line(cx + sgn * (ex + 16 * scale), cy - 22 * scale,
               cx + sgn * (ex - 14 * scale), cy - 36 * scale,
               7 * scale, INK)
        # closed eye: downward arc
        c.arc(cx + sgn * ex, cy - 8 * scale, 15 * scale, 11 * scale,
              math.pi * 0.08, math.pi * 0.92, 6 * scale, INK)
        # tear streak
        c.teardrop(cx + sgn * (ex + 6 * scale), cy + 28 * scale, 11 * scale)
    # wavy mouth
    pts = []
    for i in range(13):
        t = i / 12
        pts.append((cx - 18 * scale + 36 * scale * t,
                    cy + 34 * scale + 5 * scale * math.sin(t * math.pi * 2)))
    c.polyline(pts, 6 * scale, INK)
    # blush of grief
    c.ellipse(cx - 44 * scale, cy + 18 * scale, 13 * scale, 8 * scale,
              PINK, alpha=110)
    c.ellipse(cx + 44 * scale, cy + 18 * scale, 13 * scale, 8 * scale,
              PINK, alpha=110)


def shadow(c, cx, cy, rx):
    c.ellipse(cx, cy, rx, rx * 0.16, (8, 14, 30), alpha=150)


def candle(c, cx, base_y, h=86):
    shadow(c, cx, base_y + 4, 30)
    c.rrect(cx - 13, base_y - h, 26, h, 6, CREAM)
    c.rrect(cx - 13, base_y - h, 9, h, 5, (240, 220, 180))
    # wax drips
    c.ellipse(cx - 8, base_y - h + 12, 6, 14, CREAM)
    c.ellipse(cx + 9, base_y - h + 8, 5, 10, CREAM)
    # holder
    c.ellipse(cx, base_y + 2, 30, 9, GOLD)
    c.ellipse(cx, base_y, 30, 9, (214, 164, 44))
    # flame + halo
    c.circle(cx, base_y - h - 24, 44, GLOW, alpha=70)
    c.circle(cx, base_y - h - 24, 26, GLOW, alpha=90)
    pts = []
    for i in range(25):
        t = i / 24 * 2 * math.pi
        pts.append((cx + 13 * math.sin(t) * (0.5 + 0.5 * math.sin(t / 2) ** 2),
                    base_y - h - 24 - 26 * math.cos(t) * (0.65 + 0.35 * math.cos(t))))
    c.poly(pts, (255, 160, 40))
    c.ellipse(cx, base_y - h - 14, 6, 11, (255, 230, 150))


def broccoli_bouquet(c, cx, cy, scale=1.0):
    # long stems converging to the ribbon, visible below the florets
    for dx in (-34, 0, 34):
        c.line(cx, cy + 66 * scale, cx + dx * scale, cy - 8 * scale,
               9 * scale, LEAF_D)
    # ribbon bow where the stems meet
    c.poly([(cx, cy + 52 * scale), (cx - 30 * scale, cy + 38 * scale),
            (cx - 30 * scale, cy + 68 * scale)], BLACK)
    c.poly([(cx, cy + 52 * scale), (cx + 30 * scale, cy + 38 * scale),
            (cx + 30 * scale, cy + 68 * scale)], BLACK)
    c.circle(cx, cy + 52 * scale, 9 * scale, BLACK)
    # florets
    for dx, dy, r in [(-38, -6, 30), (0, -26, 36), (38, -6, 30),
                      (-18, 14, 26), (20, 14, 26)]:
        c.circle(cx + dx * scale, cy + dy * scale, r * scale, LEAF)
        c.circle(cx + dx * scale - r * 0.3 * scale, cy + dy * scale - r * 0.3 * scale,
                 r * 0.45 * scale, (110, 210, 130))
        for a in range(6):
            ang = a * 1.05 + dx
            c.circle(cx + dx * scale + r * 0.62 * scale * math.cos(ang),
                     cy + dy * scale + r * 0.62 * scale * math.sin(ang),
                     r * 0.2 * scale, LEAF_D)


def milk_carton(c, cx, base_y):
    shadow(c, cx, base_y + 6, 78)
    # body
    c.rrect(cx - 72, base_y - 300, 144, 300, 10, WHITE)
    c.rrect(cx - 72, base_y - 300, 44, 300, 10, (226, 236, 248))
    # gable top
    c.poly([(cx - 72, base_y - 300), (cx, base_y - 372), (cx + 72, base_y - 300)],
           MILK_B)
    c.poly([(cx - 72, base_y - 300), (cx, base_y - 372), (cx, base_y - 300)],
           (52, 112, 184))
    c.line(cx, base_y - 372, cx, base_y - 300, 6, INK)
    c.outline_poly([(cx - 72, base_y - 300), (cx, base_y - 372),
                    (cx + 72, base_y - 300)], 7, INK)
    # label band
    c.rect(cx - 72, base_y - 118, 144, 52, MILK_B)
    c.circle(cx, base_y - 92, 17, WHITE)
    c.circle(cx, base_y - 92, 10, MILK_B)
    # outline body
    c.line(cx - 72, base_y - 300, cx - 72, base_y, 7, INK)
    c.line(cx + 72, base_y - 300, cx + 72, base_y, 7, INK)
    c.line(cx - 72, base_y, cx + 72, base_y, 7, INK)
    sad_face(c, cx, base_y - 232, 1.05)
    # black tie below the chin
    c.poly([(cx - 12, base_y - 176), (cx + 12, base_y - 176),
            (cx + 7, base_y - 128), (cx, base_y - 116), (cx - 7, base_y - 128)],
           BLACK)
    # arm raised, dabbing a tissue at the cheek
    c.line(cx + 66, base_y - 150, cx + 92, base_y - 214, 17, INK)
    c.line(cx + 66, base_y - 150, cx + 92, base_y - 214, 10, WHITE)
    tissue = [(cx + 74, base_y - 248), (cx + 108, base_y - 236),
              (cx + 100, base_y - 204), (cx + 70, base_y - 216)]
    c.poly(tissue, WHITE)
    c.outline_poly(tissue, 4, INK)
    # other arm hanging
    c.line(cx - 66, base_y - 160, cx - 96, base_y - 86, 17, INK)
    c.line(cx - 66, base_y - 160, cx - 96, base_y - 86, 10, WHITE)
    c.circle(cx - 97, base_y - 82, 11, WHITE)


def cheese_wedge(c, cx, base_y):
    shadow(c, cx, base_y + 6, 92)
    pts = [(cx - 104, base_y), (cx + 104, base_y), (cx + 104, base_y - 196),
           (cx - 40, base_y - 250)]
    c.poly(pts, CHEESE)
    # rind
    c.poly([(cx + 76, base_y), (cx + 104, base_y), (cx + 104, base_y - 196),
            (cx + 76, base_y - 214)], CHEESE_D)
    c.outline_poly(pts, 7, INK)
    # holes
    for dx, dy, r in [(-58, -52, 19), (28, -128, 15), (-6, -34, 12),
                      (48, -62, 11), (-70, -128, 11)]:
        c.circle(cx + dx, base_y + dy, r, CHEESE_D)
        c.arc(cx + dx, base_y + dy, r, r, math.pi * 0.9, math.pi * 1.7, 4,
              (255, 224, 140))
    sad_face(c, cx - 8, base_y - 158, 0.95)
    # black bow at tip
    bx, by = cx - 18, base_y - 238
    c.poly([(bx, by), (bx - 34, by - 18), (bx - 34, by + 18)], BLACK)
    c.poly([(bx, by), (bx + 34, by - 18), (bx + 34, by + 18)], BLACK)
    c.circle(bx, by, 10, BLACK)
    # arm wiping tear
    c.line(cx - 92, base_y - 90, cx - 122, base_y - 150, 16, INK)
    c.line(cx - 92, base_y - 90, cx - 122, base_y - 150, 9, CHEESE)
    c.circle(cx - 123, base_y - 154, 10, CHEESE)


def tomato(c, cx, base_y):
    shadow(c, cx, base_y + 5, 64)
    c.circle(cx, base_y - 62, 64, TOMATO)
    c.ellipse(cx - 24, base_y - 96, 22, 14, (255, 140, 120), alpha=160)
    c.arc(cx, base_y - 62, 64, 64, math.pi * 0.05, math.pi * 0.95, 7, INK)
    c.line(cx - 64, base_y - 62, cx - 64, base_y - 20, 0.1, INK)
    # leafy top
    for a in (-0.9, -0.45, 0, 0.45, 0.9):
        tip_x = cx + 58 * math.sin(a)
        tip_y = base_y - 122 - 22 * math.cos(a)
        c.poly([(cx, base_y - 112), (tip_x, tip_y),
                (cx + 26 * math.sin(a + 0.4), base_y - 106)], LEAF)
    c.line(cx, base_y - 116, cx + 6, base_y - 146, 8, LEAF_D)
    sad_face(c, cx, base_y - 66, 0.9)
    # tiny black armband arms
    c.line(cx - 58, base_y - 56, cx - 86, base_y - 18, 15, INK)
    c.line(cx - 58, base_y - 56, cx - 86, base_y - 18, 8, TOMATO_D)
    c.line(cx + 58, base_y - 56, cx + 86, base_y - 18, 15, INK)
    c.line(cx + 58, base_y - 56, cx + 86, base_y - 18, 8, TOMATO_D)


def pickle(c, cx, base_y):
    shadow(c, cx, base_y + 5, 52)
    # capsule body, slightly bowed (tilted ellipse via stacked circles)
    for i in range(9):
        t = i / 8
        c.circle(cx - 14 * t, base_y - 34 - 150 * t, 46 - 6 * t, PICKLE)
    c.ellipse(cx - 34, base_y - 120, 13, 62, (150, 224, 150), alpha=150)
    # bumps
    for dx, dy in [(-30, -70), (24, -96), (-18, -150), (18, -176), (30, -44)]:
        c.circle(cx + dx, base_y + dy, 7, PICKLE_D)
    # outline: two side strokes following the bowed capsule
    c.polyline([(cx - 52, base_y - 60), (cx - 58, base_y - 130),
                (cx - 52, base_y - 196)], 7, INK)
    c.polyline([(cx + 40, base_y - 60), (cx + 34, base_y - 130),
                (cx + 26, base_y - 196)], 7, INK)
    c.arc(cx - 13, base_y - 196, 40, 34, math.pi, math.pi * 2, 7, INK)
    sad_face(c, cx - 12, base_y - 150, 0.82)
    # black ribbon
    c.rect(cx - 52, base_y - 66, 92, 20, BLACK)
    # arms clasped
    c.line(cx - 44, base_y - 96, cx - 66, base_y - 52, 14, INK)
    c.line(cx - 44, base_y - 96, cx - 66, base_y - 52, 8, PICKLE_D)
    c.line(cx + 36, base_y - 96, cx + 58, base_y - 52, 14, INK)
    c.line(cx + 36, base_y - 96, cx + 58, base_y - 52, 8, PICKLE_D)


def carrot(c, cx, base_y):
    shadow(c, cx, base_y + 5, 44)
    pts = [(cx - 40, base_y - 238), (cx + 40, base_y - 238), (cx + 4, base_y)]
    c.poly(pts, CARROT)
    c.outline_poly(pts, 7, INK)
    for dy, w in [(-190, 30), (-140, 24), (-92, 17)]:
        c.line(cx - w, base_y + dy, cx + w * 0.5, base_y + dy + 8, 6, CARROT_D)
    # drooping greens
    for a, ln in [(-0.8, 74), (-0.3, 92), (0.25, 88), (0.75, 66)]:
        tip_x = cx + ln * math.sin(a) * 1.3
        tip_y = base_y - 238 - ln * math.cos(a) + 34 * abs(a)
        mid_x = cx + ln * 0.5 * math.sin(a)
        mid_y = base_y - 238 - ln * 0.72
        c.polyline([(cx, base_y - 236), (mid_x, mid_y), (tip_x, tip_y)],
                   11, LEAF)
        c.circle(tip_x, tip_y, 9, LEAF)
    sad_face(c, cx, base_y - 196, 0.8)


def coffin_and_yogurt(c):
    cx = 512
    # open lid propped behind, leaning
    lid = [(cx - 168, 636), (cx - 128, 392), (cx + 128, 392), (cx + 168, 636)]
    c.poly(lid, COFFIN_D)
    inner = [(cx - 140, 620), (cx - 106, 420), (cx + 106, 420), (cx + 140, 620)]
    c.poly(inner, (150, 96, 58))
    c.outline_poly(lid, 8, INK)
    draw_text(c, "RIP", cx, 426, 5.6, CREAM)
    # pillow
    c.rrect(cx - 104, 556, 208, 74, 30, CREAM)
    c.rrect(cx - 104, 556, 208, 26, 13, WHITE)
    # yogurt cup deceased, lying head-up on pillow
    cup = [(cx - 78, 486), (cx + 78, 486), (cx + 58, 648), (cx - 58, 648)]
    c.poly(cup, YOGURT)
    c.poly([(cx - 78, 486), (cx - 30, 486), (cx - 38, 648), (cx - 58, 648)],
           WHITE)
    c.outline_poly(cup, 7, INK)
    # peeled foil lid, crumpled and hanging off the cup's top-right rim
    foil = [(cx + 40, 486), (cx + 78, 470), (cx + 104, 482),
            (cx + 96, 506), (cx + 70, 500), (cx + 82, 524), (cx + 56, 512)]
    c.poly(foil, (206, 216, 230))
    c.outline_poly(foil, 4, INK)
    c.line(cx + 58, 492, cx + 92, 488, 3, (160, 174, 196))
    c.line(cx + 64, 504, cx + 88, 512, 3, (160, 174, 196))
    # mold spots
    for dx, dy, r in [(-52, 512, 15), (44, 528, 12), (-30, 616, 11),
                      (52, 600, 9), (8, 500, 8)]:
        c.circle(cx + dx, dy, r, MOLD)
        c.circle(cx + dx + r * 0.7, dy + r * 0.5, r * 0.55, LEAF_D)
    # peaceful closed eyes + tiny mouth
    for sgn in (-1, 1):
        c.arc(cx + sgn * 30, 548, 16, 12, math.pi * 0.08, math.pi * 0.92,
              6, INK)
    c.arc(cx, 576, 12, 9, math.pi * 1.15, math.pi * 1.85, 5, INK)
    c.ellipse(cx - 52, 572, 13, 8, PINK, alpha=130)
    c.ellipse(cx + 52, 572, 13, 8, PINK, alpha=130)
    # crossed arms
    c.line(cx - 52, 606, cx + 34, 634, 13, INK)
    c.line(cx - 52, 606, cx + 34, 634, 7, YOGURT_D)
    c.line(cx + 52, 606, cx - 34, 634, 13, INK)
    c.line(cx + 52, 606, cx - 34, 634, 7, YOGURT_D)
    # halo, floating just above the cup
    c.ellipse(cx - 18, 466, 54, 15, GOLD, alpha=80)
    c.arc(cx - 18, 466, 50, 13, 0, math.pi * 2, 9, GOLD)
    # coffin body (front, hexagonal)
    shadow(c, cx, 806, 252)
    body = [(cx - 238, 668), (cx - 178, 622), (cx + 178, 622),
            (cx + 238, 668), (cx + 196, 800), (cx - 196, 800)]
    c.poly(body, COFFIN)
    # front panel shading + trim
    c.poly([(cx - 238, 668), (cx + 238, 668), (cx + 224, 716),
            (cx - 224, 716)], COFFIN_L)
    c.line(cx - 224, 716, cx + 224, 716, 6, COFFIN_D)
    c.outline_poly(body, 8, INK)
    # side handles, low and clear of the candles
    for sgn in (-1, 1):
        c.arc(cx + sgn * 204, 762, 20, 15, math.pi * 0.1, math.pi * 0.9,
              7, GOLD)
    # wood grain
    for dy in (748, 774):
        c.line(cx - 150, dy, cx + 150, dy, 4, COFFIN_D)
    # expiry nameplate screwed to the coffin front
    c.rrect(cx - 118, 726, 236, 54, 8, CREAM)
    for dx in (-102, 102):
        c.circle(cx + dx, 753, 5, COFFIN_D)
    draw_text(c, "EXP 214D", cx, 753, 4.2, (198, 40, 40))


def scene(c):
    # night outside, fridge box
    c.rect(0, 0, 1024, 1024, NIGHT)
    c.rrect(46, 30, 932, 964, 42, (196, 212, 230))
    c.rrect(62, 46, 900, 932, 34, FRIDGE_D)
    c.rrect(78, 62, 868, 900, 28, FRIDGE)
    # door seal inner line
    c.rrect(78, 62, 868, 900, 28, FRIDGE)
    # back wall panel lines
    for x in (300, 512, 724):
        c.line(x, 70, x, 950, 3, FRIDGE_D)
    # top shelf with muted silhouettes (the ones who stayed home)
    c.rect(96, 292, 832, 14, SHELF_D)
    c.rect(96, 292, 832, 5, SHELF)
    # jars / bottles silhouettes
    for x, w, h, col in [(130, 64, 118, MUTED), (214, 52, 92, MUTED2),
                         (742, 58, 108, MUTED2), (822, 70, 132, MUTED)]:
        c.rrect(x, 292 - h, w, h, 12, col)
        c.rrect(x + 8, 292 - h - 16, w - 16, 18, 6, FRIDGE_D)
        c.ellipse(x + w / 2, 292 - h / 2, w * 0.28, h * 0.3,
                  (120, 150, 190), alpha=90)
    # egg carton silhouette left-mid, jam right
    c.rrect(292, 238, 118, 54, 10, MUTED)
    for i in range(4):
        c.circle(316 + i * 28, 240, 15, MUTED2)
    c.rrect(622, 216, 66, 76, 12, (120, 60, 84))
    c.rrect(630, 200, 50, 18, 6, FRIDGE_D)
    # condensation dots
    for x, y, r in [(120, 380, 5), (168, 470, 4), (884, 420, 5), (852, 540, 4),
                    (128, 600, 4), (896, 640, 5), (210, 350, 4), (800, 350, 4)]:
        c.circle(x, y, r, (170, 205, 240), alpha=120)
    # fridge bulb + light cone
    c.poly([(512, 128), (196, 812), (828, 812)], GLOW, alpha=42)
    c.poly([(512, 128), (330, 812), (694, 812)], GLOW, alpha=36)
    c.rrect(486, 66, 52, 34, 8, (140, 156, 180))
    c.circle(512, 132, 62, GLOW, alpha=80)
    c.circle(512, 132, 40, GLOW, alpha=110)
    c.circle(512, 132, 27, (255, 240, 190))
    c.arc(512, 132, 27, 27, 0, math.pi * 2, 5, (214, 178, 96))
    # main shelf surface
    c.rect(96, 806, 832, 16, SHELF)
    c.rect(96, 806, 832, 5, (170, 205, 240))
    c.rect(96, 822, 832, 8, SHELF_D)
    # crisper drawer below
    c.rrect(150, 848, 724, 112, 18, (34, 58, 92))
    c.rrect(150, 848, 724, 112, 18, (34, 58, 92))
    c.rrect(432, 866, 160, 16, 8, SHELF_D)
    for x, col in [(240, (52, 110, 70)), (340, (140, 70, 40)),
                   (650, (52, 110, 70)), (750, (150, 90, 50))]:
        c.ellipse(x, 934, 42, 24, col, alpha=120)
    c.rrect(150, 848, 724, 30, 14, (48, 78, 118), alpha=170)
    # small wall clock on the back panel: hands at 3:00
    c.circle(148, 138, 40, CREAM)
    c.arc(148, 138, 40, 40, 0, math.pi * 2, 7, INK)
    for a in range(12):
        ang = a * math.pi / 6
        c.circle(148 + 31 * math.sin(ang), 138 - 31 * math.cos(ang), 3, INK)
    c.line(148, 138, 148, 112, 7, INK)          # minute hand up
    c.line(148, 138, 172, 138, 7, (198, 40, 40))  # hour hand at 3
    c.circle(148, 138, 6, INK)
    # mourners behind coffin first
    milk_carton(c, 162, 806)
    carrot(c, 282, 806)
    cheese_wedge(c, 856, 806)
    # the deceased
    coffin_and_yogurt(c)
    # candles in the front row, flames clear of the coffin
    candle(c, 356, 896, 118)
    candle(c, 668, 896, 118)
    # front mourners
    tomato(c, 196, 884)
    pickle(c, 828, 884)
    # broccoli bouquet laid at coffin foot
    broccoli_bouquet(c, 512, 838, 1.0)
    # fallen tears on shelf
    for x, y in [(150, 820), (880, 822), (330, 826), (700, 824)]:
        c.ellipse(x, y, 16, 5, TEAR, alpha=150)
    # vignette corners
    for cx, cy in [(60, 60), (964, 60), (60, 964), (964, 964)]:
        c.circle(cx, cy, 150, NIGHT, alpha=70)


def downsample(pix):
    out = bytearray(1024 * 1024 * 3)
    stride = W * 3
    for y in range(1024):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (pix[i0] + pix[i0 + 3] + pix[i1] + pix[i1 + 3]) >> 2
            out[o + 1] = (pix[i0 + 1] + pix[i0 + 4] + pix[i1 + 1] + pix[i1 + 4]) >> 2
            out[o + 2] = (pix[i0 + 2] + pix[i0 + 5] + pix[i1 + 2] + pix[i1 + 5]) >> 2
            o += 3
    return out


def write_png(path, rgb):
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    c = Canvas()
    scene(c)
    rgb = downsample(c.pix)
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        size = write_png(path, rgb)
    except OSError:
        path = os.path.join(os.getcwd(), "entry.png")
        size = write_png(path, rgb)
    print(f"wrote {path} 1024x1024 {size} bytes")


if __name__ == "__main__":
    main()
