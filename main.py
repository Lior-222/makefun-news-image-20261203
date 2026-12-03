#!/usr/bin/env python3
"""make.fun bounty news-image-20261203: sum up 3 December 2026 world news.

Pure Python 3.13 standard library, no network, deterministic.
Writes a 1024x1024 PNG to $MAKEFUN_OUTPUT_DIR/entry.png (default /output).

Layout: header with date, a 3-item lead strip, then 10 region blocks
(2 columns x 5 rows) holding 50 dated news items, each with a source line,
plus one small pictogram per region. Text is rendered with an embedded
5x7 bitmap font (uppercase ASCII only) so no font files are needed.
"""

import binascii
import hashlib
import os
import struct
import sys
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- 5x7 font
# Each glyph: 7 rows of 5 bits, '1' = ink. Uppercase ASCII + digits + punctuation.
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    "?": ("01110", "10001", "00001", "00110", "00100", "00000", "00100"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    '"': ("01010", "01010", "00000", "00000", "00000", "00000", "00000"),
    "#": ("01010", "01010", "11111", "01010", "11111", "01010", "01010"),
    "$": ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    "*": ("00000", "10101", "01110", "11111", "01110", "10101", "00000"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    "[": ("01110", "01000", "01000", "01000", "01000", "01000", "01110"),
    "]": ("01110", "00010", "00010", "00010", "00010", "00010", "01110"),
    ">": ("10000", "01000", "00100", "00010", "00100", "01000", "10000"),
    "<": ("00001", "00010", "00100", "01000", "00100", "00010", "00001"),
    "@": ("01110", "10001", "10111", "10101", "10110", "10000", "01110"),
}


def text_width(text, scale):
    return len(text) * 6 * scale - scale


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = color

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            self.px[base:(yy * self.w + x1) * 3] = color * (x1 - x0)

    def hline(self, x, y, w, color):
        self.fill_rect(x, y, w, 1, color)

    def vline(self, x, y, h, color):
        self.fill_rect(x, y, 1, h, color)

    def line(self, x0, y0, x1, y1, color):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.set(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def circle(self, cx, cy, r, color):
        x, y, d = 0, r, 3 - 2 * r
        while y >= x:
            for px, py in ((cx + x, cy + y), (cx - x, cy + y), (cx + x, cy - y),
                           (cx - x, cy - y), (cx + y, cy + x), (cx - y, cy + x),
                           (cx + y, cy - x), (cx - y, cy - x)):
                self.set(px, py, color)
            x += 1
            if d > 0:
                y -= 1
                d += 4 * (x - y) + 10
            else:
                d += 4 * x + 6

    def disc(self, cx, cy, r, color):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                    self.set(xx, yy, color)

    def char(self, x, y, ch, scale, color):
        glyph = FONT.get(ch)
        if glyph is None:
            glyph = FONT["?"]
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "1":
                    self.fill_rect(x + c * scale, y + r * scale, scale, scale, color)

    def text(self, x, y, s, scale, color):
        s = s.upper()
        for i, ch in enumerate(s):
            self.char(x + i * 6 * scale, y, ch, scale, color)
        return x + text_width(s, scale)

    def wrap(self, s, scale, max_w):
        """Greedy word wrap; returns list of lines (upper-cased)."""
        s = s.upper()
        words = s.split(" ")
        lines, cur = [], ""
        for wd in words:
            trial = wd if not cur else cur + " " + wd
            if text_width(trial, scale) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        return lines


# ---------------------------------------------------------------- PNG writer
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF)
    return out


def write_png(path, canvas):
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)  # filter: none
        raw += canvas.px[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n"
           + _chunk(b"IHDR", ihdr)
           + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + _chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)
    return len(png)

# ---------------------------------------------------------------- news data
# 50 items, 10 regions. Every headline is a real event reported on
# 3 December 2026 (a few occurred 1-2 Dec and were still leading the
# 3 Dec news cycle; the detail line says so). Sources are listed in
# NOTES.md. All strings are plain ASCII, upper-cased at draw time.
# (headline, detail line)

LEAD = [
    ("TOP STORY", "RUSSIAN STRIKES KILL 24 IN UKRAINE; GERMAN EMBASSY HIT"),
    ("TOP STORY", "WARREN BUFFETT, 96, DIES; BERKSHIRE MOURNS ITS ORACLE"),
    ("TOP STORY", "KIM MEETS XI IN BEIJING ON FIRST STATE VISIT"),
]

SECTIONS = [
    ("UKRAINE & EASTERN EUROPE", (163, 51, 39), "burst", [
        ("RUSSIAN STRIKES KILL AT LEAST 24 ACROSS UKRAINE", "KYIV AND KHARKIV - AFP, DEC 3"),
        ("GERMAN EMBASSY IN KYIV DAMAGED IN THE ATTACKS", "KYIV - OFFICIALS, DEC 3"),
        ("NATO ALLIES SPLIT OVER SHOOTING DOWN RUSSIAN MISSILES", "BRUSSELS - NATO MEETING, DEC 3"),
        ("RUBIO WARNS UKRAINE WAR COULD SPILL OVER BORDERS", "WASHINGTON - SECRETARY OF STATE, DEC 3"),
        ("RUSSIA'S PETROL OUTPUT FALLS 24% IN NOVEMBER", "MOSCOW - REUTERS, DEC 3"),
    ]),
    ("WESTERN EUROPE", (47, 93, 138), "columns", [
        ("GERMANY PLANS 6.7BN EURO SPACE DEFENCE PACKAGE", "BERLIN - MEDIA REPORTS, DEC 3"),
        ("EU MINISTERS MEET ON TIGHTER VISAS FOR RUSSIANS", "BRUSSELS - EU INTERIOR MINISTERS, DEC 3"),
        ("UK TO BAN RANSOM PAYMENTS BY HOSPITALS AND SCHOOLS", "LONDON - BBC, DEC 3"),
        ("UK NET MIGRATION FALLS TO 77,000", "LONDON - OFFICIAL FIGURES, DEC 3"),
        ("OXFORD NAMES 'SLOPAGANDA' ITS WORD OF THE YEAR", "OXFORD - OUP, DEC 3"),
    ]),
    ("MIDDLE EAST", (138, 109, 27), "dome", [
        ("LNG TANKER GLASGOW HIT BY PROJECTILE IN HORMUZ", "STRAIT OF HORMUZ - UKMTO, DEC 2"),
        ("TRUMP SAYS US NO LONGER SEEKS AN IRAN DEAL", "WASHINGTON - DEC 3"),
        ("SAUDI ARABIA AND QATAR SEAL A DEFENCE PACT", "RIYADH - DEC 3"),
        ("ISRAEL DEMOLISHES SIX WEST BANK SETTLER OUTPOSTS", "WEST BANK - ISRAELI MILITARY, DEC 3"),
        ("EISENKOT SEALS COALITION DEALS IN ISRAEL", "JERUSALEM - DEC 3"),
        ("HOUTHI MISSILE DEBRIS HITS RIYADH TOWER, 4 HURT", "RIYADH - AL JAZEERA, DEC 3"),
        ("IRAQ AND KURDISH REGION SETTLE 3 OF 4 DISPUTES", "BAGHDAD - TALKS, DEC 3"),
    ]),
    ("AFRICA", (39, 103, 79), "boat", [
        ("100+ FEARED DEAD AS MIGRANT BOAT CAPSIZES OFF MAURITANIA", "ATLANTIC ROUTE - IOM, DEC 2"),
        ("SENEGAL ASKS TIKTOK TO REMOVE MIGRANT BOAT VIDEOS", "DAKAR - REUTERS, DEC 3"),
        ("UAE PULLS OUT OF SUDAN PEACE GROUP", "ABU DHABI - REUTERS, DEC 3"),
        ("8,200 MIGRANTS REACHED CANARY ISLANDS IN EARLY NOVEMBER", "UN REFUGEE AGENCY - NOV FIGURES"),
    ]),
    ("EAST ASIA", (123, 45, 139), "torii", [
        ("KIM JONG UN MEETS XI JINPING IN BEIJING", "BEIJING - REUTERS, DEC 3"),
        ("KIM AND XI PLEDGE CLOSER TIES ON FIRST STATE VISIT", "BEIJING - DEC 3"),
        ("JAPAN TO LURE AI DATA CENTRES WITH CHEAP POWER", "TOKYO - DEC 3"),
        ("PENTAGON: CHINA TESTED AN ORBITING WEAPON IN OCTOBER", "WASHINGTON - DEC 3"),
    ]),
    ("SOUTH & SOUTHEAST ASIA", (180, 85, 45), "temple", [
        ("INDIA PASSES WOMEN'S RESERVATION AND DELIMITATION BILLS", "NEW DELHI - LOK SABHA, DEC 3"),
        ("INDIAN SCIENTIST FIRST TO LEAD UK ROYAL SOCIETY", "LONDON - DEC 3"),
        ("INDIA'S 700 MW NUCLEAR REACTOR GOES CRITICAL", "RAWATBHATA - DEC 3"),
        ("BANGLADESH PM WARNS AGAINST BANNED AWAMI LEAGUE", "DHAKA - DEC 3"),
        ("17 KILLED IN VIOLENCE IN INDONESIA'S PAPUA", "PAPUA - POLICE, DEC 3"),
    ]),
    ("THE AMERICAS", (31, 111, 107), "skyline", [
        ("WARREN BUFFETT DIES AT 96 (DEC 1)", "OMAHA - BERKSHIRE HATHAWAY, DEC 1"),
        ("US JUDGE APPROVES $35M EPSTEIN ESTATE SETTLEMENT", "NEW YORK - DEC 3"),
        ("MLB LOCKS OUT PLAYERS IN SALARY CAP FIGHT", "NEW YORK - DEC 3"),
        ("JUDGE TOSSES TRUMP TITLE IX SUIT AGAINST MAINE", "MAINE - DEC 3"),
        ("US ENVOY: CANADIAN FIRMS SHIFT SOUTH OVER TARIFFS", "WASHINGTON - DEC 3"),
        ("MIAMI RANKS LAST FOR AFFORDABILITY OF 182 US CITIES", "MIAMI - DEC 3"),
    ]),
    ("OCEANIA", (74, 111, 165), "sunwaves", [
        ("AUSTRALIA GIVES $100M BOOST TO INDIGENOUS HOME OWNERSHIP", "CANBERRA - DEC 3"),
        ("MAGNITUDE 5.3 QUAKE STRIKES OFF MACKAY", "QUEENSLAND - DEC 3"),
        ("MONASH IVF IN TRADING HALT AFTER DATA BREACH", "MELBOURNE - DEC 3"),
        ("HEDGEHOG WALKS 4.07 KM IN A NIGHT, A NZ RECORD", "NEW ZEALAND - DEC 3"),
    ]),
    ("TECH & BUSINESS", (51, 51, 51), "chip", [
        ("NVIDIA LAWYER'S TESTIMONY CONTRADICTS HUANG, SAY LAWMAKERS", "CAPITOL HILL - DEC 3"),
        ("OPENAI REVERSES CURSOR CUTOFF AFTER SPACEX DEAL", "SAN FRANCISCO - DEC 3"),
        ("ARM CEO LANDS PAY DEAL WORTH HUNDREDS OF MILLIONS", "LONDON - FT, DEC 3"),
        ("US TARGETS SE ASIA SCAM RINGS BEHIND $18BN LOSSES", "WASHINGTON - STATE DEPT, DEC 3"),
        ("COMMONWEALTH BANK WINS HIGH COURT CLASS ACTION", "SYDNEY - DEC 3"),
    ]),
    ("CULTURE, SCIENCE & SPORT", (107, 79, 161), "ball", [
        ("DUNE: PART THREE OPENS IN CINEMAS ON 18 DECEMBER", "HOLLYWOOD - DEC 3"),
        ("BASQUIAT SELLS FOR OVER $20M AT ART BASEL MIAMI", "MIAMI - DEC 3"),
        ("PLAYWRIGHT ADRIENNE KENNEDY DIES AT 95", "NEW YORK - DEC 3"),
        ("HAALAND SCORES 100TH HOME GOAL FOR MAN CITY", "MANCHESTER - DEC 3"),
        ("ARCHAEOLOGISTS FIND 'WORLD'S FIRST PUB', 4,000 YEARS OLD", "DIG SITE - DEC 3"),
    ]),
]

# ---------------------------------------------------------------- palette
PAPER = (247, 242, 231)
INK = (27, 42, 58)
MUTED = (90, 107, 124)
NAVY = (18, 38, 63)
GOLD = (201, 162, 39)
RED = (180, 35, 24)
WHITE = (255, 255, 255)
CARD = (255, 255, 255)
RULE = (203, 196, 182)


# ---------------------------------------------------------------- pictograms
def icon_burst(c, x, y, col):
    cx, cy = x + 10, y + 8
    for dx, dy in ((0, -7), (6, -4), (7, 2), (3, 7), (-3, 7), (-7, 2), (-6, -4), (0, 7)):
        c.line(cx, cy, cx + dx, cy + dy, col)
    c.disc(cx, cy, 2, col)


def icon_columns(c, x, y, col):
    c.line(x + 1, y + 4, x + 10, y + 4, col)
    c.line(x + 10, y + 4, x + 19, y + 4, col)
    c.line(x + 1, y + 4, x + 10, y + 1, col)
    c.line(x + 19, y + 4, x + 10, y + 1, col)
    for bx in (2, 9, 16):
        c.vline(x + bx, y + 5, 8, col)
    c.hline(x + 1, y + 14, 18, col)


def icon_dome(c, x, y, col):
    c.circle(x + 8, y + 9, 6, col)
    c.fill_rect(x + 2, y + 9, 13, 6, col)
    c.vline(x + 17, y + 2, 13, col)
    c.disc(x + 17, y + 2, 1, col)


def icon_boat(c, x, y, col):
    c.line(x + 3, y + 11, x + 17, y + 11, col)
    c.line(x + 3, y + 11, x + 6, y + 14, col)
    c.line(x + 17, y + 11, x + 14, y + 14, col)
    c.line(x + 6, y + 14, x + 14, y + 14, col)
    c.vline(x + 10, y + 2, 9, col)
    c.line(x + 10, y + 3, x + 16, y + 9, col)
    c.line(x + 10, y + 9, x + 16, y + 9, col)
    c.line(x + 2, y + 16, x + 6, y + 16, col)
    c.line(x + 12, y + 16, x + 18, y + 16, col)


def icon_torii(c, x, y, col):
    c.hline(x + 1, y + 2, 18, col)
    c.hline(x + 3, y + 5, 14, col)
    c.vline(x + 4, y + 2, 13, col)
    c.vline(x + 15, y + 2, 13, col)


def icon_temple(c, x, y, col):
    c.line(x + 1, y + 6, x + 10, y + 1, col)
    c.line(x + 19, y + 6, x + 10, y + 1, col)
    for bx in (3, 9, 15):
        c.vline(x + bx, y + 7, 6, col)
    c.hline(x + 1, y + 14, 18, col)


def icon_skyline(c, x, y, col):
    c.fill_rect(x + 1, y + 8, 5, 7, col)
    c.fill_rect(x + 8, y + 4, 5, 11, col)
    c.fill_rect(x + 15, y + 9, 4, 6, col)
    c.disc(x + 17, y + 3, 2, col)


def icon_sunwaves(c, x, y, col):
    c.disc(x + 10, y + 6, 4, col)
    for dy in (12, 15):
        yy = y + dy
        c.line(x + 2, yy, x + 6, yy, col)
        c.line(x + 9, yy, x + 13, yy, col)
        c.line(x + 15, yy, x + 18, yy, col)


def icon_chip(c, x, y, col):
    c.fill_rect(x + 6, y + 5, 8, 7, col)
    for px in (7, 10, 13):
        c.vline(x + px, y + 2, 3, col)
        c.vline(x + px, y + 12, 3, col)
        c.hline(x + 3, y + px - 2, 3, col)
        c.hline(x + 14, y + px - 2, 3, col)


def icon_ball(c, x, y, col):
    c.circle(x + 10, y + 8, 7, col)
    c.disc(x + 10, y + 8, 1, col)
    c.disc(x + 5, y + 5, 1, col)
    c.disc(x + 15, y + 5, 1, col)
    c.disc(x + 10, y + 13, 1, col)


ICONS = {"burst": icon_burst, "columns": icon_columns, "dome": icon_dome,
         "boat": icon_boat, "torii": icon_torii, "temple": icon_temple,
         "skyline": icon_skyline, "sunwaves": icon_sunwaves,
         "chip": icon_chip, "ball": icon_ball}

# ---------------------------------------------------------------- layout
MARGIN = 14
COL_W = 493
GUT = 10
ITEM_H = 21
BAR_H = 24


def draw_header(c):
    c.fill_rect(0, 0, W, 80, NAVY)
    c.text(18, 14, "THE WORLD IN ONE PICTURE", 3, WHITE)
    c.text(18, 50, "THURSDAY 3 DECEMBER 2026  -  50 STORIES  -  10 REGIONS",
           1, GOLD)
    cx, cy, r = 962, 40, 26
    c.circle(cx, cy, r, WHITE)
    c.circle(cx, cy, r - 8, WHITE)
    c.hline(cx - r, cy, 2 * r, WHITE)
    c.vline(cx, cy - r, 2 * r, WHITE)


def draw_lead(c, y):
    box_w = (W - 2 * MARGIN - 2 * GUT) // 3  # 325
    for i, (kicker, head) in enumerate(LEAD):
        x = MARGIN + i * (box_w + GUT)
        c.fill_rect(x, y, box_w, 78, CARD)
        c.fill_rect(x, y, 4, 78, RED)
        c.text(x + 12, y + 8, kicker, 1, RED)
        lines = c.wrap(head, 2, box_w - 24)
        ly = y + 24
        for ln in lines[:3]:
            c.text(x + 12, ly, ln, 2, INK)
            ly += 16


def block_height(n_items):
    return BAR_H + 6 + n_items * ITEM_H + 6


def draw_block(c, x, y, title, color, icon_name, items):
    h = block_height(len(items))
    c.fill_rect(x, y, COL_W, h, CARD)
    c.fill_rect(x, y, COL_W, BAR_H, color)
    c.text(x + 10, y + 5, title, 2, WHITE)
    ICONS[icon_name](c, x + COL_W - 32, y + 4, WHITE)
    iy = y + BAR_H + 6
    for head, detail in items:
        c.fill_rect(x + 10, iy + 2, 4, 4, color)
        c.text(x + 20, iy, head, 1, INK)
        c.text(x + 20, iy + 10, detail, 1, MUTED)
        iy += ITEM_H
    c.hline(x, y + h - 1, COL_W, RULE)
    return h


def draw(c):
    draw_header(c)
    lead_y = 86
    draw_lead(c, lead_y)
    y = lead_y + 78 + 8
    for r in range(5):
        left = SECTIONS[2 * r]
        right = SECTIONS[2 * r + 1]
        hl = block_height(len(left[3]))
        hr = block_height(len(right[3]))
        row_h = max(hl, hr)
        draw_block(c, MARGIN, y, left[0], left[1], left[2], left[3])
        draw_block(c, MARGIN + COL_W + GUT, y, right[0], right[1], right[2],
                   right[3])
        y += row_h + 6
    foot = "SOURCES: REUTERS, BBC, AFP, AL JAZEERA, AP, IOM, UN NEWS, " \
           "BERKSHIRE HATHAWAY - ALL EVENTS REPORTED ON 3 DECEMBER 2026"
    c.text((W - text_width(foot, 1)) // 2, y + 2, foot, 1, MUTED)
    return y + 14


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    c = Canvas(W, H, PAPER)
    used_h = draw(c)
    if used_h > H:
        print("layout overflow: used %d of %d" % (used_h, H), file=sys.stderr)
        return 1
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, c)
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    print("wrote %s" % path)
    print("size: %d bytes (limit 1048576)" % size)
    print("dimensions: %dx%d (limit 1024x1024)" % (W, H))
    print("sha256: %s" % digest)
    print("layout height used: %d of %d" % (used_h, H))
    print("items: %d across %d regions" % (
        sum(len(s[3]) for s in SECTIONS), len(SECTIONS)))
    if size > 1024 * 1024:
        print("OVER SIZE LIMIT", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
