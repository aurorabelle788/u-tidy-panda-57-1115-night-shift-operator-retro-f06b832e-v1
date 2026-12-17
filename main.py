#!/usr/bin/env python3
"""Night Shift Operator - retro-futuristic mission patch.
Stdlib only. Renders 1024x1024 PNG to /output/entry.png (fallback ./output/).
Supersampled 2x for clean edges.
"""
import math, os, struct, zlib

S = 2
W = H = 1024
CW = W * S
buf = bytearray(CW * CW * 3)

# palette
NAVY   = (10, 16, 38)
NAVY2  = (16, 27, 60)
INK    = (7, 10, 24)
CREAM  = (246, 231, 199)
PAPER  = (255, 244, 214)
ORANGE = (238, 108, 42)
AMBER  = (247, 178, 49)
YELLOW = (252, 211, 106)
TEAL   = (32, 178, 170)
TEAL_D = (18, 110, 116)
RED    = (201, 48, 49)
SKY    = (110, 200, 235)

def px(x, y, c):
    if 0 <= x < CW and 0 <= y < CW:
        i = (y * CW + x) * 3
        buf[i], buf[i+1], buf[i+2] = c

def fill_all(c):
    row = bytes(c) * CW
    for y in range(CW):
        buf[y*CW*3:(y+1)*CW*3] = row

def _span(y, x0, x1, c):
    if y < 0 or y >= CW:
        return
    x0 = max(0, x0); x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)

def circle(cx, cy, r, c, clip=None):
    cx, cy, r = cx*S, cy*S, r*S
    for y in range(int(cy-r), int(cy+r)+1):
        dy = y - cy
        dx = math.sqrt(max(0, r*r - dy*dy))
        x0, x1 = int(cx-dx), int(cx+dx)
        if clip:
            ccx, ccy, cr = clip[0]*S, clip[1]*S, clip[2]*S
            ddy = y - ccy
            if abs(ddy) > cr:
                continue
            ddx = math.sqrt(cr*cr - ddy*ddy)
            x0 = max(x0, int(ccx-ddx)); x1 = min(x1, int(ccx+ddx))
        _span(y, x0, x1, c)

def ring(cx, cy, r, w, c, clip=None):
    circle(cx, cy, r, c, clip)
    # punch inner with whatever is beneath is not known; caller draws inner after
    # so this helper is only used where inner redrawn. Kept simple.

def annulus(cx, cy, r_out, r_in, c):
    cxS, cyS = cx*S, cy*S
    ro, ri = r_out*S, r_in*S
    for y in range(int(cyS-ro), int(cyS+ro)+1):
        dy = y - cyS
        if abs(dy) > ro:
            continue
        dxo = math.sqrt(ro*ro - dy*dy)
        if abs(dy) < ri:
            dxi = math.sqrt(ri*ri - dy*dy)
            _span(y, int(cxS-dxo), int(cxS-dxi), c)
            _span(y, int(cxS+dxi), int(cxS+dxo), c)
        else:
            _span(y, int(cxS-dxo), int(cxS+dxo), c)


def annulus_sector(cx, cy, r_out, r_in, a0, a1, c):
    cxS, cyS = cx*S, cy*S
    ro, ri = r_out*S, r_in*S
    for y in range(int(cyS-ro), int(cyS+ro)+1):
        dy = y - cyS
        if abs(dy) > ro:
            continue
        dxo = math.sqrt(ro*ro - dy*dy)
        spans = []
        if abs(dy) < ri:
            dxi = math.sqrt(ri*ri - dy*dy)
            spans = [(cxS-dxo, cxS-dxi), (cxS+dxi, cxS+dxo)]
        else:
            spans = [(cxS-dxo, cxS+dxo)]
        for (xa, xb) in spans:
            # walk in chunks, keep those whose angle in [a0,a1] (angles in radians, -pi..pi range given)
            x = int(xa)
            while x <= int(xb):
                ang = math.atan2(y-cyS, x-cxS)
                # normalise comparison: a0<a1 both within -pi..pi for our uses
                if a0 <= ang <= a1:
                    x2 = x
                    while x2+8 <= int(xb) and a0 <= math.atan2(y-cyS, x2+8-cxS) <= a1:
                        x2 += 8
                    _span(y, x, min(x2+7, int(xb)), c)
                    x = x2+8
                else:
                    x += 8

def ellipse(cx, cy, rx, ry, c, clip=None):
    cxS, cyS, rxS, ryS = cx*S, cy*S, rx*S, ry*S
    for y in range(int(cyS-ryS), int(cyS+ryS)+1):
        t = (y-cyS)/ryS
        if abs(t) > 1:
            continue
        dx = rxS * math.sqrt(1-t*t)
        x0, x1 = int(cxS-dx), int(cxS+dx)
        if clip:
            ccx, ccy, cr = clip[0]*S, clip[1]*S, clip[2]*S
            ddy = y - ccy
            if abs(ddy) > cr:
                continue
            ddx = math.sqrt(cr*cr - ddy*ddy)
            x0 = max(x0, int(ccx-ddx)); x1 = min(x1, int(ccx+ddx))
        _span(y, x0, x1, c)

def rect(x0, y0, x1, y1, c, clip=None):
    for y in range(int(y0*S), int(y1*S)+1):
        a, b = int(x0*S), int(x1*S)
        if clip:
            ccx, ccy, cr = clip[0]*S, clip[1]*S, clip[2]*S
            ddy = y - ccy
            if abs(ddy) > cr:
                continue
            ddx = math.sqrt(cr*cr - ddy*ddy)
            a = max(a, int(ccx-ddx)); b = min(b, int(ccx+ddx))
        _span(y, a, b, c)

def rrect(x0, y0, x1, y1, r, c, clip=None):
    rect(x0+r, y0, x1-r, y1, c, clip)
    rect(x0, y0+r, x1, y1-r, c, clip)
    for cx, cy in [(x0+r, y0+r), (x1-r, y0+r), (x0+r, y1-r), (x1-r, y1-r)]:
        circle(cx, cy, r, c, clip)

def poly(pts, c, clip=None):
    ptsS = [(x*S, y*S) for x, y in pts]
    ys = [p[1] for p in ptsS]
    for y in range(int(min(ys)), int(max(ys))+1):
        xs = []
        n = len(ptsS)
        for i in range(n):
            x1, y1 = ptsS[i]; x2, y2 = ptsS[(i+1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y-y1)*(x2-x1)/(y2-y1))
        xs.sort()
        for i in range(0, len(xs)-1, 2):
            a, b = int(xs[i]), int(xs[i+1])
            if clip:
                ccx, ccy, cr = clip[0]*S, clip[1]*S, clip[2]*S
                ddy = y - ccy
                if abs(ddy) > cr:
                    continue
                ddx = math.sqrt(cr*cr - ddy*ddy)
                a = max(a, int(ccx-ddx)); b = min(b, int(ccx+ddx))
            _span(y, a, b, c)

def line(x1, y1, x2, y2, w, c, clip=None):
    dist = math.hypot(x2-x1, y2-y1)
    steps = max(2, int(dist * S))
    for i in range(steps+1):
        t = i/steps
        circle(x1+(x2-x1)*t, y1+(y2-y1)*t, w/2, c, clip)

def arc(cx, cy, r, a0, a1, w, c, clip=None):
    steps = max(8, int(abs(a1-a0) * r * S))
    for i in range(steps+1):
        a = a0 + (a1-a0)*i/steps
        circle(cx + r*math.cos(a), cy + r*math.sin(a), w/2, c, clip)

def star4(cx, cy, r, c, clip=None):
    poly([(cx, cy-r), (cx+r*0.22, cy-r*0.22), (cx+r, cy), (cx+r*0.22, cy+r*0.22),
          (cx, cy+r), (cx-r*0.22, cy+r*0.22), (cx-r, cy), (cx-r*0.22, cy-r*0.22)], c, clip)

def star5(cx, cy, r, c, rot=-math.pi/2):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r*0.45
        a = rot + i*math.pi/5
        pts.append((cx+rr*math.cos(a), cy+rr*math.sin(a)))
    poly(pts, c)

# ---- stroke font (unit box 0..1 x, 0..1 y top-down) ----
FONT = {
 'A': [[(0,1),(.5,0),(1,1)], [(.22,.62),(.78,.62)]],
 'B': [[(0,0),(0,1)], [(0,0),(.62,0),(.85,.18),(.85,.36),(.62,.5),(0,.5)], [(0,.5),(.68,.5),(.9,.66),(.9,.84),(.68,1),(0,1)]],
 'C': [[(.92,.18),(.6,0),(.25,.08),(0,.35),(0,.65),(.25,.92),(.6,1),(.92,.82)]],
 'D': [[(0,0),(0,1)], [(0,0),(.55,0),(.92,.25),(.92,.75),(.55,1),(0,1)]],
 'E': [[(.9,0),(0,0),(0,1),(.9,1)], [(0,.5),(.7,.5)]],
 'F': [[(.9,0),(0,0),(0,1)], [(0,.48),(.68,.48)]],
 'G': [[(.92,.2),(.6,0),(.25,.08),(0,.35),(0,.65),(.25,.92),(.62,1),(.95,.85),(.95,.55),(.55,.55)]],
 'H': [[(0,0),(0,1)], [(1,0),(1,1)], [(0,.5),(1,.5)]],
 'I': [[(.5,0),(.5,1)], [(.15,0),(.85,0)], [(.15,1),(.85,1)]],
 'J': [[(.85,0),(.85,.78),(.6,1),(.2,.95),(0,.75)]],
 'K': [[(0,0),(0,1)], [(.92,0),(0,.55)], [(.25,.42),(.95,1)]],
 'L': [[(0,0),(0,1),(.9,1)]],
 'M': [[(0,1),(0,0),(.5,.55),(1,0),(1,1)]],
 'N': [[(0,1),(0,0),(1,1),(1,0)]],
 'O': [[(.5,0),(.88,.12),(1,.5),(.88,.88),(.5,1),(.12,.88),(0,.5),(.12,.12),(.5,0)]],
 'P': [[(0,1),(0,0),(.65,0),(.92,.2),(.92,.42),(.65,.58),(0,.58)]],
 'Q': [[(.5,0),(.88,.12),(1,.5),(.88,.88),(.5,1),(.12,.88),(0,.5),(.12,.12),(.5,0)], [(.62,.72),(1,1.05)]],
 'R': [[(0,1),(0,0),(.65,0),(.92,.2),(.92,.42),(.65,.58),(0,.58)], [(.45,.58),(.95,1)]],
 'S': [[(.9,.15),(.55,0),(.18,.12),(0,.32),(.2,.5),(.8,.6),(1,.78),(.82,.95),(.4,1),(.08,.85)]],
 'T': [[(0,0),(1,0)], [(.5,0),(.5,1)]],
 'U': [[(0,0),(0,.68),(.25,.95),(.75,.95),(1,.68),(1,0)]],
 'V': [[(0,0),(.5,1),(1,0)]],
 'W': [[(0,0),(.25,1),(.5,.35),(.75,1),(1,0)]],
 'X': [[(0,0),(1,1)], [(1,0),(0,1)]],
 'Y': [[(0,0),(.5,.45),(1,0)], [(.5,.45),(.5,1)]],
 'Z': [[(0,0),(1,0),(0,1),(1,1)]],
 '0': [[(.5,0),(.85,.12),(.92,.5),(.85,.88),(.5,1),(.15,.88),(.08,.5),(.15,.12),(.5,0)]],
 '1': [[(.25,.18),(.55,0),(.55,1)], [(.2,1),(.85,1)]],
 '2': [[(.12,.2),(.4,0),(.78,.08),(.9,.3),(.75,.55),(0,1),(.95,1)]],
 '3': [[(.1,.12),(.5,0),(.85,.15),(.8,.42),(.45,.5)], [(.45,.5),(.85,.58),(.88,.85),(.5,1),(.1,.88)]],
 '4': [[(.68,1),(.68,0),(0,.68),(1,.68)]],
 '5': [[(.9,0),(.12,0),(.1,.45),(.55,.4),(.9,.58),(.88,.85),(.5,1),(.1,.9)]],
 '6': [[(.85,.15),(.45,.05),(.12,.35),(.08,.7),(.3,.95),(.65,1),(.92,.82),(.9,.58),(.6,.45),(.15,.55)]],
 '7': [[(0,0),(1,0),(.45,1)]],
 '8': [[(.5,.5),(.15,.35),(.2,.1),(.5,0),(.8,.1),(.85,.35),(.5,.5),(.12,.68),(.18,.92),(.5,1),(.82,.92),(.88,.68),(.5,.5)]],
 '9': [[(.15,.85),(.55,.95),(.88,.65),(.92,.3),(.7,.05),(.35,0),(.08,.18),(.1,.42),(.4,.55),(.85,.45)]],
 ' ': [],
 '.': [[(.5,.95),(.5,1)]],
 '-': [[(.1,.5),(.9,.5)]],
 '*': [[(.5,0),(.5,1)], [(0,.25),(1,.75)], [(1,.25),(0,.75)]],
}

def draw_text(text, cx, cy, size, w, c, tracking=0.72):
    adv = size * tracking
    total = adv * len(text) - size*0.18
    x = cx - total/2
    for ch in text:
        for stroke in FONT.get(ch, []):
            for i in range(len(stroke)-1):
                (ax, ay), (bx, by) = stroke[i], stroke[i+1]
                line(x+ax*size*0.62, cy-size/2+ay*size, x+bx*size*0.62, cy-size/2+by*size, w, c)
        x += adv

def arc_text(text, cx, cy, r, size, w, c, center_angle, flip=False, spread=None):
    # letters along arc; top text reads left->right, bottom flipped
    n = len(text)
    if spread is None:
        spread = n * (size*0.78) / r
    for i, ch in enumerate(text):
        t = 0 if n == 1 else i/(n-1) - 0.5
        if flip:
            a = center_angle - t*spread
        else:
            a = center_angle + t*spread
        lx, ly = cx + r*math.cos(a), cy + r*math.sin(a)
        # local axes: right = tangent, down = radial outward (top) / inward handled by flip
        if flip:
            # bottom: letter top points toward centre
            down = (-math.cos(a), -math.sin(a))
            right = (math.sin(a), -math.cos(a))  # reading direction
            # check: at bottom a=pi/2, right=(1,0) good, down=(0,-1)?? letter y down should be toward centre = up
            # font y grows downward in letter space; map font-down to -down? we define below
        else:
            down = (math.cos(a), math.sin(a))
            right = (-math.sin(a), math.cos(a))
            # at top a=-pi/2: right=(1,0), down=(0,-1) -> font down = outward = up. Hmm
            down = (-math.cos(a), -math.sin(a)) if False else down
        # Simpler unified: font x -> tangent in reading dir, font y -> toward centre for top? 
        # Top letter: top of glyph outward, bottom toward centre => font-down = inward = -radial
        # Bottom letter: top toward centre, bottom outward => font-down = outward = +radial
        radial = (math.cos(a), math.sin(a))
        if flip:
            fdown = radial
            fright = (-math.sin(a), math.cos(a))
            # at bottom a=pi/2 fright=(-1,0) wrong; flip sign
            fright = (math.sin(a), -math.cos(a))
        else:
            fdown = (-radial[0], -radial[1])
            fright = (-math.sin(a), math.cos(a))
        gw, gh = size*0.62, size
        for stroke in FONT.get(ch, []):
            for j in range(len(stroke)-1):
                pts = []
                for (fx, fy) in (stroke[j], stroke[j+1]):
                    ox, oy = (fx-0.5)*gw, (fy-0.5)*gh
                    pts.append((lx + fright[0]*ox + fdown[0]*oy,
                                ly + fright[1]*ox + fdown[1]*oy))
                line(pts[0][0], pts[0][1], pts[1][0], pts[1][1], w, c)

def build():
    fill_all(NAVY)
    # background stars / dots
    import random
    rng = random.Random(57)
    for _ in range(260):
        x, y = rng.uniform(0, 1024), rng.uniform(0, 1024)
        if math.hypot(x-512, y-512) < 478:
            continue
        r = rng.choice([1.6, 2.2, 3.0])
        circle(x, y, r, (70, 90, 140))
    for (x, y, r) in [(70,120,13),(955,150,11),(90,900,12),(940,885,14),(512,42,9)]:
        star4(x, y, r, AMBER)

    CX, CY = 512, 512
    # patch outer
    circle(CX, CY, 472, INK)
    circle(CX, CY, 462, CREAM)
    circle(CX, CY, 448, ORANGE)
    circle(CX, CY, 434, NAVY2)
    # stitched dashed ring on cream/orange boundary
    for i in range(72):
        a = i/72*2*math.pi
        if i % 2 == 0:
            arc(CX, CY, 455, a, a+0.045, 5, NAVY)
    # inner field gradient-ish bands (retro sky)
    inner = (CX, CY, 434)
    field = (CX, CY, 348)
    # horizon stripes clipped
    stripes = [(600, 640, TEAL_D), (640, 676, TEAL), (676, 708, AMBER), (708, 738, ORANGE), (738, 946, RED)]
    # only lower band behind shoulders, drawn before emblem; upper stays navy
    for y0, y1, c in stripes:
        rect(78, y0, 946, y1, c, clip=field)
    # re-darken lower corners? keep stripes as sunset ground
    # big retro sun/moon disc behind head
    circle(CX, 470, 252, AMBER, clip=field)
    # sun stripe cuts (navy lines across lower sun)
    for i, yy in enumerate([560, 592, 628, 668]):
        rect(260, yy, 764, yy+10+i*3, NAVY2, clip=(CX, 470, 252))
    # crescent moon top-right inside
    star4(768, 300, 17, YELLOW, clip=field)
    star4(716, 238, 11, PAPER, clip=field)
    # shooting star, top-left of field
    line(238, 238, 312, 196, 7, SKY, clip=field)
    line(252, 262, 312, 228, 5, TEAL, clip=field)
    star4(322, 192, 13, PAPER, clip=field)
    annulus(CX, 470, 254, 246, ORANGE)
    # stars inside
    for (x, y, r, c) in [(250,300,15,PAPER),(318,225,10,AMBER),(700,205,11,PAPER),
                         (215,430,10,TEAL),(810,430,12,PAPER),(655,255,8,TEAL),(360,180,8,PAPER)]:
        star4(x, y, r, c, clip=field)
    for _ in range(90):
        x, y = rng.uniform(110, 914), rng.uniform(110, 620)
        if math.hypot(x-CX, y-CY) < 420 and math.hypot(x-CX, y-470) > 262:
            circle(x, y, rng.choice([1.8,2.6]), (150,170,215), clip=field)

    # orbit ring behind head (ellipse stroke via arcs of circles)
    for i in range(361):
        a = math.radians(i)
        # tilted ellipse
        ex, ey = 330*math.cos(a), 108*math.sin(a)
        ca, sa = math.cos(-0.32), math.sin(-0.32)
        x = CX + ex*ca - ey*sa
        y = 478 + ex*sa + ey*ca
        if math.sin(a) < 0.15:  # back half mostly
            circle(x, y, 7, TEAL, clip=field)

    # ---- robot operator bust ----
    # shoulders / suit
    poly([(512,640),(700,700),(790,946),(234,946),(324,700)], TEAL_D, clip=field)
    poly([(512,640),(700,700),(790,946),(234,946),(324,700)], TEAL_D, clip=field)
    # suit shading side panels
    poly([(324,700),(420,672),(400,946),(234,946)], (14,84,92), clip=field)
    poly([(700,700),(604,672),(624,946),(790,946)], (14,84,92), clip=field)
    # chest plate cream
    poly([(512,668),(622,706),(648,946),(376,946),(402,706)], CREAM, clip=field)
    # collar V orange
    poly([(430,660),(512,748),(594,660),(636,688),(512,800),(388,688)], ORANGE, clip=field)
    # chest gauge
    circle(512, 818, 44, NAVY, clip=field)
    annulus(512, 818, 44, 35, AMBER)
    arc(512, 818, 24, math.radians(140), math.radians(400), 6, TEAL)
    line(512, 818, 532, 798, 7, ORANGE)
    circle(512, 818, 8, CREAM)
    # chest lights
    circle(445, 775, 12, RED, clip=field)
    circle(579, 775, 12, TEAL, clip=field)
    # shoulder patches
    star5(330, 790, 34, AMBER)
    star5(694, 790, 34, AMBER)

    # neck
    rect(468, 600, 556, 680, NAVY, clip=field)
    for yy in (618, 640, 662):
        rect(468, yy, 556, yy+7, TEAL, clip=field)

    # head / helmet dome
    circle(CX, 452, 178, INK, clip=field)
    circle(CX, 452, 166, CREAM, clip=field)
    # helmet top stripe
    arc(CX, 452, 150, math.radians(200), math.radians(340), 26, ORANGE, clip=field)
    arc(CX, 452, 150, math.radians(200), math.radians(340), 26, ORANGE, clip=field)
    # side ear caps / headset
    circle(348, 478, 52, INK, clip=field); circle(348, 478, 42, ORANGE, clip=field); circle(348, 478, 20, NAVY, clip=field)
    circle(676, 478, 52, INK, clip=field); circle(676, 478, 42, ORANGE, clip=field); circle(676, 478, 20, NAVY, clip=field)
    # visor face
    ellipse(CX, 470, 128, 112, INK, clip=field)
    ellipse(CX, 470, 118, 102, NAVY, clip=field)
    # visor glass highlight
    arc(CX, 470, 96, math.radians(195), math.radians(255), 12, SKY, clip=field)
    # eyes: glowing crescents / happy arcs + dots
    circle(462, 452, 17, YELLOW); circle(562, 452, 17, YELLOW)
    circle(462, 452, 8, PAPER); circle(562, 452, 8, PAPER)
    # brows / eyelids retro
    arc(462, 438, 26, math.radians(200), math.radians(340), 8, TEAL)
    arc(562, 438, 26, math.radians(200), math.radians(340), 8, TEAL)
    # mouth: waveform (operator audio) - memorable
    pts = [(452,528),(478,528),(492,506),(508,548),(524,514),(536,528),(572,528)]
    for i in range(len(pts)-1):
        line(pts[i][0], pts[i][1], pts[i+1][0], pts[i+1][1], 11, TEAL)
    # cheeks
    circle(428, 510, 14, ORANGE); circle(596, 510, 14, ORANGE)
    # forehead badge: crescent + star
    circle(512, 348, 30, NAVY, clip=field)
    circle(512, 348, 24, AMBER, clip=field)
    circle(522, 340, 20, NAVY, clip=field)
    star4(500, 356, 9, PAPER)
    # antenna with moon ball
    line(512, 288, 512, 218, 12, INK, clip=field)
    line(512, 288, 512, 218, 7, CREAM, clip=field)
    circle(512, 202, 26, INK, clip=field)
    circle(512, 202, 20, AMBER, clip=field)
    circle(520, 194, 16, NAVY2, clip=field)
    star4(512, 202, 10, PAPER)
    # headset mic boom
    arc(CX, 478, 168, math.radians(18), math.radians(72), 13, INK, clip=field)
    circle(600, 592, 20, INK, clip=field); circle(600, 592, 13, RED, clip=field)

    # orbit ring front half over shoulders
    for i in range(361):
        a = math.radians(i)
        ex, ey = 330*math.cos(a), 108*math.sin(a)
        ca, sa = math.cos(-0.32), math.sin(-0.32)
        x = CX + ex*ca - ey*sa
        y = 478 + ex*sa + ey*ca
        if math.sin(a) >= 0.15:
            circle(x, y, 7, TEAL, clip=field)
    # satellite on orbit (left)
    sx, sy = 268, 542
    rrect(sx-26, sy-18, sx+26, sy+18, 8, CREAM, clip=field)
    rect(sx-64, sy-11, sx-30, sy+11, SKY, clip=field)
    rect(sx+30, sy-11, sx+64, sy+11, SKY, clip=field)
    circle(sx, sy, 9, ORANGE, clip=field)

    # ---- lettering ----
    # top arc on navy band: need dark band behind text - draw annulus sector via arcs thick
    annulus_sector(CX, CY, 434, 350, math.radians(-168), math.radians(-12), NAVY2)
    arc_text("NIGHT SHIFT", CX, CY, 392, 62, 13, PAPER, -math.pi/2)
    # bottom arc
    annulus_sector(CX, CY, 434, 350, math.radians(12), math.radians(168), NAVY)
    arc_text("OPERATOR", CX, CY, 392, 62, 13, AMBER, math.pi/2, flip=True)
    # side stars separating arcs
    star5(128, 512, 26, AMBER)
    star5(896, 512, 26, AMBER)
    # small straight label under chin? on chest already busy; put EST 57 on bottom band sides
    # inner thin ring
    annulus(CX, CY, 434, 428, CREAM)
    annulus(CX, CY, 352, 348, (255,244,214))

def downsample():
    out = bytearray(W*H*3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((y*S+dy)*CW + x*S)*3
                for dx in range(S):
                    i = base + dx*3
                    r += buf[i]; g += buf[i+1]; b += buf[i+2]
            o = (y*W+x)*3
            n = S*S
            out[o], out[o+1], out[o+2] = r//n, g//n, b//n
    return bytes(out)

def write_png(path, raw):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag+data) & 0xffffffff)
    scan = b"".join(b"\x00" + raw[y*W*3:(y+1)*W*3] for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(scan, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)

if __name__ == "__main__":
    build()
    raw = downsample()
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        write_png(path, raw)
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = "output/entry.png"
        write_png(path, raw)
    print(path)
