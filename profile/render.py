#!/usr/bin/env python3
"""
Vishnu Raj — Animated GitHub Profile Cards Renderer.

Generates standalone animated SVG cards (CSS keyframes + SMIL, embedded
data-URI avatar) compatible with GitHub's <img> SVG sandbox using only
the Python standard library.

Usage:
  python profile/render.py
  python profile/render.py --stats-file path/to/gh_stats.json
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import math
import os
import re
import urllib.request
from pathlib import Path

USER = "vishnuraj2506-bit"
NAME = "Vishnu Raj"

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "cards"
OUT.mkdir(parents=True, exist_ok=True)

# Dark theme palette with blue, purple, and cyan accents
BG = "#0B0F19"
BG2 = "#111827"
BG3 = "#172033"
LINE = "#23304A"
TEXT = "#F8FAFC"
MUTE = "#94A3B8"
DIM = "#64748B"
INK = "#070B14"

BLUE = "#3B82F6"
BLUE_LT = "#60A5FA"
CYAN = "#22D3EE"
CYAN_DK = "#0891B2"
PURPLE = "#A855F7"
PURPLE_LT = "#C084FC"
INDIGO = "#6366F1"
GREEN = "#34D399"

HEAT = ["#151D2E", "#164E63", "#0284C7", "#3B82F6", "#8B5CF6", "#C084FC"]

SANS = "'Segoe UI',system-ui,-apple-system,BlinkMacSystemFont,sans-serif"
MONO = "'JetBrains Mono','Fira Code',Consolas,ui-monospace,monospace"

BASE_CSS = f"""
.b{{font-family:{SANS}}}
.m{{font-family:{MONO}}}
.rise{{animation:rise .85s cubic-bezier(.16,1,.3,1) both}}
@keyframes rise{{from{{opacity:0;transform:translateY(14px)}}}}
.fade{{animation:fade .9s ease both}}
@keyframes fade{{from{{opacity:0}}}}
.pop{{transform-box:fill-box;transform-origin:center;animation:pop .65s cubic-bezier(.34,1.56,.64,1) both}}
@keyframes pop{{from{{opacity:0;transform:scale(.35)}}}}
.blink{{animation:blink 1.1s steps(1) infinite}}
@keyframes blink{{50%{{opacity:0}}}}
.breathe{{animation:breathe 2.6s ease-in-out infinite}}
@keyframes breathe{{50%{{opacity:.38}}}}
.shine{{animation:shine 6s ease-in-out infinite}}
@keyframes shine{{0%,55%{{transform:translateX(-140%)}}85%,100%{{transform:translateX(240%)}}}}
"""
REDUCED = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"


def esc(s: object) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def est_w(text: str, size: float, bold: bool = False, mono: bool = False) -> float:
    if mono:
        return len(text) * size * 0.61
    wide = set("MWQGCDNOH")
    narrow = set("iljtfrI1.,:;!|()[]' ")
    total = 0.0
    for ch in text:
        if ch in wide or (ch.isupper() and ch not in narrow):
            total += 0.72
        elif ch in narrow:
            total += 0.34
        else:
            total += 0.56
    if bold:
        total *= 1.05
    return total * size


def wrap_text(text: str, size: float, max_w: float, bold: bool = False) -> list[str]:
    lines: list[str] = []
    cur = ""
    for word in text.split():
        cand = f"{cur} {word}".strip()
        if cur and est_w(cand, size, bold=bold) > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def shade(hx: str, factor: float) -> str:
    hx = hx.lstrip("#")
    rgb = [int(hx[i : i + 2], 16) for i in (0, 2, 4)]
    if factor <= 1:
        out = [max(0, min(255, int(v * factor))) for v in rgb]
    else:
        out = [max(0, min(255, int(v + (255 - v) * (factor - 1)))) for v in rgb]
    return "#" + "".join(f"{v:02X}" for v in out)


def poly(pts: list[tuple[float, float]]) -> str:
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + "Z"


def doc(name: str, w: int, h: int, body: str, css: str = "") -> None:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none">'
        f"<style>{BASE_CSS}{css}{REDUCED}</style>{body}</svg>"
    )
    (OUT / name).write_text(svg, encoding="utf-8")
    print(f"  {name:<24} {len(svg) / 1024:6.1f} KB")


def card(
    w: int,
    h: int,
    title: str | None = None,
    sub: str | None = None,
    rx: int = 18,
    accent: str = BLUE,
) -> str:
    s = (
        f"<defs>"
        f'<linearGradient id="topglow" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{CYAN}" stop-opacity=".09"/>'
        f'<stop offset=".5" stop-color="{BLUE}" stop-opacity=".05"/>'
        f'<stop offset="1" stop-color="{PURPLE}" stop-opacity="0"/>'
        f"</linearGradient>"
        f'<linearGradient id="bordergrad" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{CYAN}" stop-opacity=".35"/>'
        f'<stop offset=".5" stop-color="{LINE}" stop-opacity="1"/>'
        f'<stop offset="1" stop-color="{PURPLE}" stop-opacity=".35"/>'
        f"</linearGradient>"
        f"</defs>"
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="{rx}" fill="{BG}" stroke="url(#bordergrad)"/>'
        f'<rect x="1" y="1" width="{w - 2}" height="120" rx="{rx}" fill="url(#topglow)"/>'
        f'<rect x="32" y="1" width="96" height="2" rx="1" fill="{accent}" opacity=".85"/>'
    )
    if title:
        s += (
            f'<text x="32" y="48" class="b fade" font-weight="700" font-size="21" '
            f'fill="{TEXT}">{esc(title)}</text>'
        )
    if sub:
        s += (
            f'<text x="{w - 32}" y="47" text-anchor="end" class="m fade" '
            f'font-size="11.5" letter-spacing="1" fill="{DIM}">{esc(sub)}</text>'
        )
    return s


def load_stats(stats_file: str | None = None) -> dict:
    raw = None
    if stats_file and Path(stats_file).exists():
        raw = json.loads(Path(stats_file).read_text(encoding="utf-8-sig"))
    else:
        tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        if tok:
            q = """query($u:String!){user(login:$u){createdAt followers{totalCount}
              pullRequests{totalCount} issues{totalCount}
              repositories(ownerAffiliations:OWNER,first:100,isFork:false,privacy:PUBLIC,orderBy:{field:PUSHED_AT,direction:DESC}){totalCount
                nodes{name stargazerCount languages(first:8,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
              contributionsCollection{totalCommitContributions restrictedContributionsCount
                contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
            req = urllib.request.Request(
                "https://api.github.com/graphql",
                data=json.dumps({"query": q, "variables": {"u": USER}}).encode(),
                headers={
                    "Authorization": f"bearer {tok}",
                    "Content-Type": "application/json",
                    "User-Agent": "vishnuraj-profile-render",
                },
            )
            raw = json.load(urllib.request.urlopen(req, timeout=30))

    if raw and "data" in raw and raw["data"].get("user"):
        u = raw["data"]["user"]
        cc = u["contributionsCollection"]
        days = [
            (d["date"], d["contributionCount"])
            for w in cc["contributionCalendar"]["weeks"]
            for d in w["contributionDays"]
        ]
        langs: dict[str, list] = {}
        for node in u["repositories"]["nodes"]:
            for edge in node["languages"]["edges"]:
                k = edge["node"]["name"]
                col = edge["node"]["color"] or BLUE_LT
                if k not in langs:
                    langs[k] = [0, col]
                langs[k][0] += edge["size"]
        return dict(
            days=days,
            total=cc["contributionCalendar"]["totalContributions"],
            commits=cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
            prs=u["pullRequests"]["totalCount"],
            issues=u["issues"]["totalCount"],
            repos=u["repositories"]["totalCount"],
            stars=sum(n["stargazerCount"] for n in u["repositories"]["nodes"]),
            followers=u["followers"]["totalCount"],
            langs=sorted(
                ((k, v[0], v[1]) for k, v in langs.items()), key=lambda x: -x[1]
            ),
            live=True,
        )

    today = dt.date.today()
    days = [((today - dt.timedelta(days=k)).isoformat(), 0) for k in range(364, -1, -1)]
    return dict(
        days=days,
        total=0,
        commits=0,
        prs=0,
        issues=0,
        repos=0,
        stars=0,
        followers=0,
        langs=[],
        live=False,
    )


def load_avatar() -> str:
    fb = ROOT / "avatar_fallback.jpg"
    try:
        req = urllib.request.Request(
            f"https://avatars.githubusercontent.com/{USER}?size=440",
            headers={"User-Agent": "vishnuraj-profile-render"},
        )
        data = urllib.request.urlopen(req, timeout=12).read()
        if data:
            fb.write_bytes(data)
            return "data:image/jpeg;base64," + base64.b64encode(data).decode()
    except Exception:
        pass
    if fb.exists():
        return "data:image/jpeg;base64," + base64.b64encode(fb.read_bytes()).decode()
    return ""


def streaks(days: list[tuple[str, int]]):
    longest = run = 0
    ls = le = start = None
    for d, c in days:
        if c:
            run += 1
            start = start or d
            if run > longest:
                longest, ls, le = run, start, d
        else:
            run, start = 0, None
    cur, cs, ce = 0, None, None
    for i, (d, c) in enumerate(reversed(days)):
        if c == 0 and i == 0:
            continue
        if c == 0:
            break
        cur += 1
        cs = d
        ce = ce or d
    return cur, cs, ce, longest, ls, le


def fmt_date(d: str | None) -> str:
    return dt.date.fromisoformat(d).strftime("%b %d") if d else "—"


# ─────────── 01 · HERO HEADER ───────────
def render_header(st: dict, avatar_src: str) -> None:
    W, H = 1280, 500
    cx, cy, R = 250, 250, 128

    # Weekly radial contribution halo
    days = st["days"][-364:]
    weeks = [sum(c for _, c in days[k * 7 : (k + 1) * 7]) for k in range(52)]
    mx = max(weeks) or 1
    halo = ""
    for k, v in enumerate(weeks):
        ang = -90 + k * 360 / 52
        lvl = 0 if v == 0 else min(5, 1 + int(v / mx * 4.999))
        bar_len = 7 + 26 * v / mx
        col = HEAT[lvl] if lvl else "#1E293B"
        halo += (
            f'<g transform="rotate({ang:.2f} {cx} {cy})">'
            f'<rect class="bar" x="{cx + R + 16}" y="{cy - 3.5}" width="{bar_len:.1f}" '
            f'height="7" rx="3.5" fill="{col}" style="animation-delay:{.4 + k * .018:.2f}s"/>'
            f"</g>"
        )

    # Orbiting tech pills around avatar
    orbit_tags = [
        ("Py", CYAN),
        ("SQL", BLUE_LT),
        ("BI", "#FACC15"),
        ("React", CYAN),
        ("Java", PURPLE_LT),
        ("PG", BLUE),
    ]
    RO = R + 68
    orbs = ""
    for k, (tag, col) in enumerate(orbit_tags):
        a = math.radians(-90 + k * 360 / len(orbit_tags) + 18)
        ox, oy = cx + RO * math.cos(a), cy + RO * math.sin(a)
        orbs += (
            f'<g transform="translate({ox:.1f} {oy:.1f})">'
            f"<g>"
            f'<animateTransform attributeName="transform" type="rotate" from="0" to="-360" dur="50s" repeatCount="indefinite"/>'
            f'<circle r="20" fill="{BG2}" stroke="{col}" stroke-opacity=".55" stroke-width="1.4"/>'
            f'<text x="0" y="4.5" text-anchor="middle" class="m" font-weight="700" font-size="11" fill="{col}">{tag}</text>'
            f"</g></g>"
        )

    av_tag = (
        f'<image href="{avatar_src}" xlink:href="{avatar_src}" '
        f'x="{cx - R}" y="{cy - R}" width="{2 * R}" height="{2 * R}" clip-path="url(#avclip)"/>'
        if avatar_src
        else f'<circle cx="{cx}" cy="{cy}" r="{R}" fill="{BG3}"/>'
        f'<text x="{cx}" y="{cy + 22}" text-anchor="middle" class="b" font-weight="800" font-size="64" fill="{CYAN}">VR</text>'
    )

    portrait = (
        f"<defs>"
        f'<radialGradient id="aur" cx=".5" cy=".5" r=".5">'
        f'<stop offset="0" stop-color="{BLUE}" stop-opacity=".28"/>'
        f'<stop offset=".55" stop-color="{PURPLE}" stop-opacity=".14"/>'
        f'<stop offset="1" stop-color="{BG}" stop-opacity="0"/>'
        f"</radialGradient>"
        f'<linearGradient id="ringg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{CYAN}"/>'
        f'<stop offset=".5" stop-color="{BLUE}"/>'
        f'<stop offset="1" stop-color="{PURPLE}"/>'
        f"</linearGradient>"
        f'<clipPath id="avclip"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath>'
        f"</defs>"
        f'<circle cx="{cx}" cy="{cy}" r="225" fill="url(#aur)"/>'
        f'<g class="ringspin"><circle cx="{cx}" cy="{cy}" r="{R + 8}" stroke="url(#ringg)" stroke-width="2.5" stroke-dasharray="14 8" opacity=".8"/></g>'
        f'<circle cx="{cx}" cy="{cy}" r="{RO}" stroke="{LINE}" stroke-dasharray="4 7"/>'
        f"{halo}"
        f'<g><animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" to="360 {cx} {cy}" dur="50s" repeatCount="indefinite"/>{orbs}</g>'
        f"{av_tag}"
        f'<circle cx="{cx}" cy="{cy}" r="{R}" stroke="url(#ringg)" stroke-width="3"/>'
        f'<circle cx="{cx + R * .71:.1f}" cy="{cy + R * .71:.1f}" r="11" fill="{GREEN}" stroke="{BG}" stroke-width="4"/>'
    )

    # Right column: identity + CSS typing animation + info chips + metrics
    x0 = 490
    roles = [
        "Data Analyst & BI Developer",
        "Software Engineer",
        "Full Stack Developer",
        "AI & Data Science Student",
    ]
    TD = 14
    per = 100 / len(roles)
    typing = ""
    css_type = ""
    for k, r in enumerate(roles):
        wpx = est_w(r, 22, mono=True) + 8
        a0, a1 = k * per, (k + 1) * per
        t_in, t_out = a0 + per * 0.40, a0 + per * 0.96
        typing += (
            f'<g class="ty{k}">'
            f'<clipPath id="tc{k}"><rect class="tw{k}" x="{x0}" y="206" width="{wpx:.0f}" height="34"/></clipPath>'
            f'<text x="{x0}" y="232" class="m" font-size="21" fill="{CYAN}" clip-path="url(#tc{k})">{esc(r)}</text>'
            f'<rect class="cu{k}" x="{x0}" y="211" width="10" height="25" rx="2" fill="{PURPLE_LT}"/>'
            f"</g>"
        )
        steps_w = "".join(
            f"{a0 + (t_in - a0) * j / len(r):.2f}%{{width:{est_w(r[:j], 22, mono=True):.0f}px}}"
            for j in range(len(r) + 1)
        )
        steps_x = "".join(
            f"{a0 + (t_in - a0) * j / len(r):.2f}%{{transform:translateX({est_w(r[:j], 22, mono=True) + 2:.0f}px)}}"
            for j in range(len(r) + 1)
        )
        css_type += (
            f".ty{k}{{opacity:0;animation:ty{k} {TD}s linear infinite}}"
            f"@keyframes ty{k}{{0%{{opacity:0}}{max(0, a0 - 0.01):.2f}%{{opacity:0}}"
            f"{a0:.2f}%,{a1 - 0.01:.2f}%{{opacity:1}}{a1:.2f}%,100%{{opacity:0}}}}"
            f".tw{k}{{animation:tw{k} {TD}s steps(1) infinite}}"
            f"@keyframes tw{k}{{0%{{width:0}}{steps_w}{t_out:.2f}%{{width:0}}}}"
            f".cu{k}{{animation:cu{k} {TD}s steps(1) infinite}}"
            f"@keyframes cu{k}{{0%{{transform:translateX(0)}}{steps_x}{t_out:.2f}%{{transform:translateX(0)}}}}"
        )

    chips = [
        ("cap", CYAN, "B.Tech – Artificial Intelligence and Data Science, Anna University"),
        ("bolt", BLUE_LT, "Interests: Data Analytics · Software Engineering · Full Stack Development"),
        ("code", PURPLE_LT, "Core: Python · SQL / PL/SQL · Power BI · React · Java · Spring Boot"),
    ]
    chip_svg = ""
    cy_chip = 290
    for k, (ic, col, txt) in enumerate(chips):
        if ic == "cap":
            g = (
                f'<path d="M{x0} {cy_chip - 8}l9 -5l9 5l-9 5z" stroke="{col}" stroke-width="1.8" stroke-linejoin="round"/>'
                f'<path d="M{x0 + 4} {cy_chip - 5}v5c3 2 7 2 10 0v-5" stroke="{col}" stroke-width="1.8"/>'
            )
        elif ic == "bolt":
            g = f'<path d="M{x0 + 11} {cy_chip - 15}l-7 9h5l-2 8l7 -10h-5z" fill="{col}"/>'
        else:
            g = f'<path d="M{x0 + 6} {cy_chip - 12}l-5 5l5 5M{x0 + 12} {cy_chip - 12}l5 5l-5 5" stroke="{col}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
        chip_svg += (
            f'<g class="rise" style="animation-delay:{0.35 + k * 0.08:.2f}s">'
            f"{g}"
            f'<text x="{x0 + 28}" y="{cy_chip}" class="b" font-weight="500" font-size="16" fill="{MUTE}">{esc(txt)}</text>'
            f"</g>"
        )
        cy_chip += 32

    # Real metrics row from GitHub GraphQL
    metrics = [
        (st["repos"], "public repos", CYAN),
        (st["commits"], "commits / yr", BLUE_LT),
        (st["prs"], "pull requests", PURPLE_LT),
        (st["total"], "contributions / yr", GREEN),
    ]
    mx_x = x0
    metrics_svg = f'<rect x="{x0}" y="388" width="{W - 44 - x0}" height="1" fill="{LINE}"/>'
    for k, (val, lab, col) in enumerate(metrics):
        metrics_svg += (
            f'<g class="rise" style="animation-delay:{0.65 + k * 0.08:.2f}s">'
            f'<text x="{mx_x}" y="436" class="b" font-weight="800" font-size="32" letter-spacing="-1" fill="{TEXT}">{val:,}</text>'
            f'<text x="{mx_x}" y="458" class="m" font-size="11.5" fill="{col}">{lab}</text>'
            f"</g>"
        )
        mx_x += max(est_w(f"{val:,}", 32, bold=True), est_w(lab, 11.5, mono=True)) + 52

    right = (
        f'<text x="{x0}" y="114" class="m rise" font-size="14" fill="{MUTE}">'
        f'~/vishnuraj2506-bit <tspan fill="{CYAN}">$</tspan> whoami</text>'
        f'<text x="{x0 - 2}" y="186" class="b rise" font-weight="800" font-size="64" letter-spacing="-2" fill="{TEXT}" style="animation-delay:.12s">{esc(NAME)}</text>'
        f"{typing}{chip_svg}{metrics_svg}"
    )

    css = (
        css_type
        + ".bar{transform-box:fill-box;transform-origin:left center;animation:bar 1s cubic-bezier(.34,1.56,.64,1) both}"
        + "@keyframes bar{from{transform:scaleX(0)}}"
        + f".ringspin{{transform-box:view-box;transform-origin:{cx}px {cy}px;animation:rs 14s linear infinite}}"
        + "@keyframes rs{to{transform:rotate(360deg)}}"
    )
    body = card(W, H, accent=CYAN) + portrait + right
    doc("01-header.svg", W, H, body, css)


# ─────────── 02 · ABOUT ME (animated chat card) ───────────
def render_about(avatar_src: str) -> None:
    W, H = 1280, 560
    msgs = [
        ("in", "Hey Vishnu! Quick intro?"),
        ("out", "Hi, I'm Vishnu Raj — pursuing B.Tech in AI & Data Science at Anna University."),
        ("in", "What areas are you focused on?"),
        ("out", "Data Analytics, Software Engineering, and Full Stack Development."),
        ("in", "What technologies do you work with?"),
        ("out", "Python, SQL / PL/SQL, SQL*Plus, SQL*Loader, MongoDB, Power BI, Jira, React, Redux Toolkit, Java, Spring Boot & PostgreSQL."),
        ("in", "What do you enjoy building?"),
        ("out", "Data analytics pipelines & Power BI dashboards alongside clean full-stack web apps."),
    ]
    D = 20
    body = card(W, H, accent=BLUE)
    av_el = (
        f'<image href="{avatar_src}" xlink:href="{avatar_src}" x="36" y="17" width="44" height="44" clip-path="url(#avchat)"/>'
        if avatar_src
        else f'<circle cx="58" cy="39" r="22" fill="{BG3}"/>'
    )
    body += (
        f'<path d="M1 77V19A18 18 0 0 1 19 1H{W - 19}A18 18 0 0 1 {W - 1} 19V77Z" fill="{BG2}"/>'
        f'<rect x="0" y="77" width="{W}" height="1" fill="{LINE}"/>'
        f'<clipPath id="avchat"><circle cx="58" cy="39" r="22"/></clipPath>{av_el}'
        f'<circle cx="76" cy="56" r="6" fill="{GREEN}" stroke="{BG2}" stroke-width="3"/>'
        f'<text x="96" y="36" class="b" font-weight="700" font-size="18" fill="{TEXT}">{esc(NAME)}</text>'
        f'<text x="96" y="56" class="m" font-size="12" fill="{CYAN}">online · B.Tech AI &amp; Data Science · Anna University</text>'
        f'<text x="{W - 32}" y="45" text-anchor="end" class="m" font-size="12" letter-spacing="1" fill="{DIM}">ABOUT ME</text>'
    )

    css = ".dj{animation:dj .9s ease-in-out infinite}@keyframes dj{50%{transform:translateY(-4px);opacity:.4}}"
    y = 100
    t = 0.6
    for k, (side, txt) in enumerate(msgs):
        lines = wrap_text(txt, 15.5, 680)
        bw = max(est_w(ln, 15.5) for ln in lines) + 38
        bh = 21 * len(lines) + 20
        out = side == "out"
        bx = W - 40 - bw if out else 40
        fill = BLUE if out else BG2
        stroke = "none" if out else LINE
        col = TEXT
        txts = "".join(
            f'<text x="{bx + 19:.0f}" y="{y + 25 + i * 21}" class="b" font-weight="500" font-size="15.5" fill="{col}">{esc(ln)}</text>'
            for i, ln in enumerate(lines)
        )
        p_dots, p_show = max(0.5, (t - 0.7) / D * 100), min(75.0, t / D * 100)
        dots = "".join(
            f'<circle cx="{(W - 96 if out else 72) + i * 14}" cy="{y + 19}" r="4" fill="{TEXT if out else MUTE}" class="dj" style="animation-delay:{i * 0.15:.2f}s"/>'
            for i in range(3)
        )
        body += (
            f'<g class="d{k}"><rect x="{(W - 120) if out else 48}" y="{y}" width="72" height="38" rx="19" fill="{fill}"/>{dots}</g>'
            f'<g class="m{k}"><rect x="{bx:.0f}" y="{y}" width="{bw:.0f}" height="{bh}" rx="18" fill="{fill}" stroke="{stroke}"/>{txts}</g>'
        )
        css += (
            f".d{k}{{opacity:0;animation:d{k} {D}s infinite}}"
            f"@keyframes d{k}{{0%,{p_dots:.2f}%{{opacity:0}}{p_dots + 0.5:.2f}%,{p_show - 0.3:.2f}%{{opacity:1}}{p_show:.2f}%,100%{{opacity:0}}}}"
            f".m{k}{{opacity:0;transform-box:fill-box;transform-origin:{'right' if out else 'left'} bottom;animation:m{k} {D}s cubic-bezier(.34,1.56,.64,1) infinite}}"
            f"@keyframes m{k}{{0%,{p_show:.2f}%{{opacity:0;transform:scale(.75) translateY(8px)}}{p_show + 2.5:.2f}%,94%{{opacity:1;transform:none}}98%,100%{{opacity:0;transform:none}}}}"
        )
        y += bh + 12
        t += 0.9 + len(txt) * 0.015

    doc("02-about.svg", W, H, body, css)


# ─────────── 03 · TECH STACK CARD ───────────
def render_stack() -> None:
    W, H = 1280, 456
    groups = [
        (
            "DATA ANALYTICS & BI",
            CYAN,
            [
                ("Python", "#3776AB"),
                ("SQL", "#3B82F6"),
                ("PL/SQL", "#F87171"),
                ("SQL*Plus", "#38BDF8"),
                ("SQL*Loader", "#22D3EE"),
                ("MongoDB", "#47A248"),
                ("Power BI", "#FACC15"),
                ("Jira", "#2684FF"),
            ],
        ),
        (
            "FULL STACK DEVELOPMENT",
            PURPLE_LT,
            [
                ("HTML5", "#E34F26"),
                ("CSS3", "#1572B6"),
                ("JavaScript", "#F7DF1E"),
                ("React", "#61DAFB"),
                ("Redux Toolkit", "#A855F7"),
                ("Java", "#F89820"),
                ("Spring Boot", "#6DB33F"),
                ("Python", "#3776AB"),
                ("PostgreSQL", "#336791"),
            ],
        ),
    ]

    body = card(W, H, "Technical Skills", "DATA ANALYTICS · FULL STACK DEVELOPMENT", accent=PURPLE)
    y = 94
    delay = 0.1
    for label, gcol, items in groups:
        body += (
            f'<rect x="32" y="{y}" width="{W - 64}" height="154" rx="14" fill="{BG2}" stroke="{LINE}"/>'
            f'<circle cx="52" cy="{y + 26}" r="5" fill="{gcol}" class="breathe"/>'
            f'<text x="66" y="{y + 31}" class="m" font-weight="700" font-size="13" letter-spacing="1.4" fill="{gcol}">{esc(label)}</text>'
        )
        px = 50.0
        py = y + 52
        for name, dot_col in items:
            pw = max(104.0, est_w(name, 14, bold=True) + 44)
            if px + pw > W - 50:
                px = 50.0
                py += 46
            body += (
                f'<g class="pop" style="animation-delay:{delay:.2f}s">'
                f'<rect x="{px:.0f}" y="{py}" width="{pw:.0f}" height="34" rx="10" fill="{BG3}" stroke="{dot_col}" stroke-opacity=".45"/>'
                f'<circle cx="{px + 16:.0f}" cy="{py + 17}" r="4.5" fill="{dot_col}"/>'
                f'<text x="{px + 28:.0f}" y="{py + 22}" class="b" font-weight="600" font-size="13.5" fill="{TEXT}">{esc(name)}</text>'
                f"</g>"
            )
            px += pw + 12
            delay += 0.05
        y += 174

    doc("03-stack.svg", W, H, body)


# ─────────── 04 · GITHUB STATS & LANGUAGES (side-by-side) ───────────
def iso_bar(x: float, y: float, w: float, d: float, h: float, col: str) -> str:
    a = [(x, y), (x + w, y + w * 0.5), (x + w, y + w * 0.5 - h), (x, y - h)]
    b = [
        (x + w, y + w * 0.5),
        (x + w + d, y + w * 0.5 - d * 0.5),
        (x + w + d, y + w * 0.5 - d * 0.5 - h),
        (x + w, y + w * 0.5 - h),
    ]
    t = [
        (x, y - h),
        (x + w, y + w * 0.5 - h),
        (x + w + d, y + w * 0.5 - d * 0.5 - h),
        (x + d, y - d * 0.5 - h),
    ]
    return (
        f'<path d="{poly(a)}" fill="{shade(col, 0.72)}"/>'
        f'<path d="{poly(b)}" fill="{shade(col, 0.50)}"/>'
        f'<path d="{poly(t)}" fill="{shade(col, 1.15)}"/>'
    )


def render_stats(st: dict) -> None:
    W, H = 630, 380
    rows = [
        ("Repos", st["repos"], CYAN),
        ("Commits", st["commits"], BLUE),
        ("PRs", st["prs"], PURPLE),
        ("Stars", st["stars"], BLUE_LT),
        ("Contribs", st["total"], GREEN),
    ]
    body = card(W, H, "Vishnu's GitHub Stats", "LIVE METRICS", accent=BLUE)
    mxl = max(math.log10(v + 1) for _, v, _ in rows) or 1
    base = 314
    floor = poly([(36, base + 4), (366, base + 4), (406, base - 16), (76, base - 16)])
    body += f'<path d="{floor}" fill="{BG2}"/>'
    for k, (lab, v, col) in enumerate(rows):
        x = 48 + k * 66
        h = 24 + 148 * math.log10(v + 1) / mxl
        body += (
            f'<g class="bar3" style="animation-delay:{0.2 + k * 0.09:.2f}s">{iso_bar(x, base, 28, 20, h, col)}</g>'
            f'<text x="{x + 24}" y="{base - h - 18:.0f}" text-anchor="middle" class="b pop" font-weight="800" font-size="16" fill="{TEXT}" style="animation-delay:{0.75 + k * 0.08:.2f}s">{v:,}</text>'
            f'<text x="{x + 24}" y="{base + 36}" text-anchor="middle" class="m" font-size="11" fill="{MUTE}">{lab}</text>'
        )

    gx, gy, r = 505, 198, 64
    body += (
        f"<defs>"
        f'<linearGradient id="coinGrad" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{CYAN}"/>'
        f'<stop offset=".5" stop-color="{BLUE}"/>'
        f'<stop offset="1" stop-color="{PURPLE}"/>'
        f"</linearGradient>"
        f"</defs>"
        f'<ellipse cx="{gx}" cy="{gy + 88}" rx="54" ry="9" fill="#000" opacity=".45" class="shadow"/>'
        f'<g class="coin">'
        f'<circle cx="{gx}" cy="{gy}" r="{r}" fill="url(#coinGrad)"/>'
        f'<circle cx="{gx}" cy="{gy}" r="{r - 8}" fill="{BG}" stroke="{CYAN}" stroke-opacity=".55" stroke-width="2"/>'
        f'<text x="{gx}" y="{gy + 6}" text-anchor="middle" class="b" font-weight="800" font-size="28" fill="{TEXT}">{st["total"]}</text>'
        f'<text x="{gx}" y="{gy + 26}" text-anchor="middle" class="m" font-size="10" fill="{CYAN}">1Y TOTAL</text>'
        f"</g>"
        f'<text x="{gx}" y="{gy + 118}" text-anchor="middle" class="m" font-size="11" letter-spacing="1.4" fill="{DIM}">CONTRIBUTIONS</text>'
    )
    css = (
        ".bar3{transform-box:fill-box;transform-origin:bottom;animation:b3 1.1s cubic-bezier(.34,1.4,.64,1) both}"
        "@keyframes b3{from{transform:scaleY(0)}}"
        f".coin{{transform-box:view-box;transform-origin:{gx}px {gy}px;animation:coinin .9s .25s cubic-bezier(.34,1.56,.64,1) both,flip 6s 1.5s ease-in-out infinite}}"
        "@keyframes coinin{from{transform:scale(0)}}@keyframes flip{0%,70%,100%{transform:scaleX(1)}80%{transform:scaleX(.1)}90%{transform:scaleX(1)}}"
        ".shadow{transform-box:fill-box;transform-origin:center;animation:sh 6s 1.5s ease-in-out infinite}@keyframes sh{0%,70%,100%{transform:scaleX(1)}80%{transform:scaleX(.3)}90%{transform:scaleX(1)}}"
    )
    doc("04-stats.svg", W, H, body, css)


def render_languages(st: dict) -> None:
    W, H = 630, 380
    langs = st["langs"][:6]
    tot = sum(l[1] for l in langs) or 1
    body = card(W, H, "Most Used Languages", "NON-FORK REPOS", accent=PURPLE)
    cx, cy, rx, ry, th = 178, 214, 134, 68, 24
    k_in = 0.52

    segs_side, segs_top = "", ""
    a = -math.pi / 2
    for k, (n, v, col) in enumerate(langs):
        a1 = a + 2 * math.pi * v / tot
        steps = max(3, int((a1 - a) / 0.08))
        outer = [
            (cx + rx * math.cos(a + (a1 - a) * i / steps), cy + ry * math.sin(a + (a1 - a) * i / steps))
            for i in range(steps + 1)
        ]
        inner = [
            (
                cx + rx * k_in * math.cos(a + (a1 - a) * i / steps),
                cy + ry * k_in * math.sin(a + (a1 - a) * i / steps),
            )
            for i in range(steps + 1)
        ]
        top = poly(outer + inner[::-1])
        wall = ""
        for l0, l1 in [(max(a, 0), min(a1, math.pi)), (max(a, 2 * math.pi), min(a1, 3 * math.pi))]:
            if l1 > l0:
                s2 = max(2, int((l1 - l0) / 0.08))
                edge = [
                    (
                        cx + rx * math.cos(l0 + (l1 - l0) * i / s2),
                        cy + ry * math.sin(l0 + (l1 - l0) * i / s2),
                    )
                    for i in range(s2 + 1)
                ]
                wall += f'<path d="{poly(edge + [(x, y + th) for x, y in edge[::-1]])}" fill="{shade(col, 0.6)}"/>'
        lift = " lift" if k == 0 else ""
        segs_side += f'<g class="seg{lift}" style="animation-delay:{0.2 + k * 0.1:.2f}s">{wall}</g>'
        segs_top += f'<g class="seg{lift}" style="animation-delay:{0.2 + k * 0.1:.2f}s"><path d="{top}" fill="{col}" stroke="{BG}" stroke-width="1.5"/></g>'
        a = a1

    body += (
        f'<ellipse cx="{cx}" cy="{cy + th + 16}" rx="{rx + 6}" ry="{ry * 0.5}" fill="#000" opacity=".4"/>'
        f"<g>{segs_side}{segs_top}</g>"
        f'<ellipse cx="{cx}" cy="{cy}" rx="{rx * k_in - 1:.0f}" ry="{ry * k_in - 1:.0f}" fill="{BG}"/>'
        f'<text x="{cx}" y="{cy + 7}" text-anchor="middle" class="b pop" font-weight="800" font-size="18" fill="{TEXT}" style="animation-delay:.9s">{len(langs)} langs</text>'
    )
    for k, (n, v, col) in enumerate(langs):
        ly = 114 + k * 38
        body += (
            f'<g class="rise" style="animation-delay:{0.45 + k * 0.07:.2f}s">'
            f'<rect x="364" y="{ly - 12}" width="14" height="14" rx="4" fill="{col}"/>'
            f'<text x="388" y="{ly}" class="b" font-weight="600" font-size="15.5" fill="{TEXT}">{esc(n)}</text>'
            f'<text x="{W - 32}" y="{ly}" text-anchor="end" class="m" font-size="13" fill="{MUTE}">{100 * v / tot:.1f}%</text>'
            f"</g>"
        )

    css = (
        ".seg{animation:seg 1s cubic-bezier(.34,1.56,.64,1) both}@keyframes seg{from{opacity:0;transform:translateY(-36px)}}"
        ".lift{animation:seg 1s .2s cubic-bezier(.34,1.56,.64,1) both,lift 4s 1.4s ease-in-out infinite}"
        "@keyframes lift{0%,100%{transform:none}50%{transform:translateY(-10px)}}"
    )
    doc("04-languages.svg", W, H, body, css)


# ─────────── 05 · STREAK ───────────
def render_streak(st: dict) -> None:
    W, H = 1280, 240
    days = st["days"][-365:]
    cur, cs, ce, longest, ls, le = streaks(days)
    body = card(W, H, accent=CYAN)
    cols = [
        (f"{st['total']:,}", "Total Contributions", f"{fmt_date(days[0][0])} – Present", BLUE_LT),
        (f"{cur}", "Current Streak", f"{fmt_date(cs)} – {fmt_date(ce)}" if cur else "start one today", CYAN),
        (f"{longest}", "Longest Streak", f"{fmt_date(ls)} – {fmt_date(le)}" if longest else "—", PURPLE_LT),
    ]
    for k, (v, lab, sub, col) in enumerate(cols):
        cx = 213 + k * 427
        if k == 1:
            C = 2 * math.pi * 58
            dash = C * max(0.06, min(1.0, cur / max(longest, 1)))
            body += (
                f'<circle cx="{cx}" cy="108" r="58" stroke="{BG2}" stroke-width="7"/>'
                f'<circle cx="{cx}" cy="108" r="58" stroke="{col}" stroke-width="7" stroke-linecap="round" '
                f'stroke-dasharray="{dash:.1f} {C:.1f}" transform="rotate(-90 {cx} 108)" class="arc" style="--c:{C:.1f}px"/>'
                f'<g class="flame"><path d="M{cx} 28c9 11 16 18 16 29a16 16 0 0 1 -32 0c0 -7 4 -11 7 -16c2 5 4 7 7 7c0 -7 0 -12 2 -20z" fill="{PURPLE}" stroke="{BG}" stroke-width="4"/>'
                f'<path d="M{cx} 45c4 5 7 8 7 12a7 7 0 0 1 -14 0c0 -4 3 -7 7 -12z" fill="{CYAN}"/></g>'
                f'<text x="{cx}" y="124" text-anchor="middle" class="b pop" font-weight="800" font-size="44" fill="{TEXT}" style="animation-delay:.7s">{v}</text>'
                f'<text x="{cx}" y="198" text-anchor="middle" class="b" font-weight="700" font-size="17" fill="{col}">{lab}</text>'
                f'<text x="{cx}" y="220" text-anchor="middle" class="m" font-size="12" fill="{DIM}">{esc(sub)}</text>'
            )
        else:
            body += (
                f'<g class="rise" style="animation-delay:{0.2 + k * 0.1:.2f}s">'
                f'<text x="{cx}" y="112" text-anchor="middle" class="b" font-weight="800" font-size="48" letter-spacing="-1.5" fill="{TEXT}">{v}</text>'
                f'<text x="{cx}" y="150" text-anchor="middle" class="b" font-weight="700" font-size="17" fill="{col}">{lab}</text>'
                f'<text x="{cx}" y="174" text-anchor="middle" class="m" font-size="12" fill="{DIM}">{esc(sub)}</text>'
                f"</g>"
            )
        if k < 2:
            body += f'<rect x="{cx + 213}" y="44" width="1" height="150" fill="{LINE}"/>'
    css = (
        ".arc{animation:arc 1.5s .25s cubic-bezier(.16,1,.3,1) both}@keyframes arc{from{stroke-dashoffset:var(--c)}}"
        ".flame{transform-box:fill-box;transform-origin:bottom;animation:flame 1.3s ease-in-out infinite}@keyframes flame{50%{transform:scale(1.08,.93)}}"
    )
    doc("05-streak.svg", W, H, body, css)


# ─────────── 06 · CONTRIBUTION GRAPH ───────────
def render_contributions(st: dict) -> None:
    W, H = 1280, 340
    days = st["days"][-371:]
    first = dt.date.fromisoformat(days[0][0])
    pad = (first.weekday() + 1) % 7
    nz = sorted(c for _, c in days if c)
    q = [nz[min(len(nz) - 1, int(len(nz) * p))] for p in (0.25, 0.5, 0.75, 0.93)] if nz else [1, 2, 3, 4]
    lvl = lambda c: 0 if c == 0 else 1 + sum(c > t for t in q)

    cs, gap = 17, 4
    ncols = (pad + len(days) + 6) // 7
    gx = round((W - ncols * (cs + gap) + gap) / 2)
    gy = 104
    MN = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    cells, mask, labels, last_m = "", "", "", None
    busiest = max(range(len(days)), key=lambda i: days[i][1])
    bxy = None

    for i, (ds, c) in enumerate(days):
        idx = i + pad
        col, row = idx // 7, idx % 7
        x, y = gx + col * (cs + gap), gy + row * (cs + gap)
        d = dt.date.fromisoformat(ds)
        if d.day <= 7 and d.month != last_m:
            labels += f'<text x="{x}" y="{gy - 12}" class="m" font-size="11.5" fill="{MUTE}">{MN[d.month - 1]}</text>'
            last_m = d.month
        cells += (
            f'<rect class="cell" x="{x}" y="{y}" width="{cs}" height="{cs}" rx="4" '
            f'fill="{HEAT[lvl(c)]}" style="animation-delay:{col * 0.02 + row * 0.03:.2f}s"/>'
        )
        mask += f'<rect x="{x}" y="{y}" width="{cs}" height="{cs}" rx="4"/>'
        if i == busiest:
            bxy = (x + cs / 2, y + cs)
        if i == len(days) - 1:
            cells += f'<rect x="{x - 2}" y="{y - 2}" width="{cs + 4}" height="{cs + 4}" rx="5" stroke="{CYAN}" stroke-width="1.5" class="breathe"/>'

    for r_i, lab in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        labels += f'<text x="{gx - 12}" y="{gy + r_i * (cs + gap) + 13}" text-anchor="end" class="m" font-size="11" fill="{DIM}">{lab}</text>'

    gh, gw = 7 * (cs + gap), ncols * (cs + gap)
    sweep = (
        f'<defs><mask id="cm"><g fill="#fff">{mask}</g></mask>'
        f'<linearGradient id="sw" x1="0" x2="1"><stop offset="0" stop-color="{CYAN}" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="{CYAN}" stop-opacity=".55"/><stop offset="1" stop-color="{CYAN}" stop-opacity="0"/></linearGradient></defs>'
        f'<g mask="url(#cm)"><rect class="sweep" x="{gx - 160}" y="{gy}" width="160" height="{gh}" fill="url(#sw)"/></g>'
    )
    call = ""
    if bxy and days[busiest][1]:
        bx, by = bxy
        lab = f"{days[busiest][1]} contributions on {fmt_date(days[busiest][0])}"
        lw = est_w(lab, 12, mono=True) + 24
        lx = min(max(bx - lw / 2, 32), W - 32 - lw)
        ty = gy + gh + 10
        call = (
            f'<g class="rise" style="animation-delay:1.1s">'
            f'<path d="M{bx:.0f} {by + 2:.0f}V{ty}" stroke="{CYAN}" stroke-width="1.2" stroke-dasharray="2 3"/>'
            f'<rect x="{lx:.0f}" y="{ty}" width="{lw:.0f}" height="26" rx="8" fill="{BG3}" stroke="{CYAN}" stroke-opacity=".6"/>'
            f'<text x="{lx + 12:.0f}" y="{ty + 17}" class="m" font-size="11.5" fill="{TEXT}">{esc(lab)}</text></g>'
        )

    body = card(W, H, f"{st['total']:,} contributions in the last year", "CONTRIBUTION GRAPH", accent=CYAN)
    body += labels + cells + sweep + call
    lx = W - 32 - 6 * 21 - 82
    body += f'<text x="{lx}" y="{H - 22}" class="m" font-size="11.5" fill="{DIM}">Less</text>'
    for k in range(6):
        body += f'<rect x="{lx + 38 + k * 21}" y="{H - 34}" width="15" height="15" rx="4" fill="{HEAT[k]}"/>'
    body += f'<text x="{lx + 44 + 6 * 21}" y="{H - 22}" class="m" font-size="11.5" fill="{DIM}">More</text>'

    css = (
        ".cell{transform-box:fill-box;transform-origin:center;animation:cpop .6s cubic-bezier(.34,1.56,.64,1) both}"
        "@keyframes cpop{from{opacity:0;transform:scale(.2)}}"
        f".sweep{{animation:sweep 6s 2s linear infinite}}@keyframes sweep{{from{{transform:translateX(0)}}to{{transform:translateX({gw + 320}px)}}}}"
    )
    doc("06-contributions.svg", W, H, body, css)


# ─────────── 07 · CONTRIBUTION ACTIVITY (LAST 60 DAYS 3D RIBBON) ───────────
def render_activity(st: dict) -> None:
    W, H = 1280, 360
    days = st["days"][-60:]
    vals = [c for _, c in days]
    mx = max(vals) or 1
    x0, x1, y1, ht = 84, W - 104, H - 58, 185
    dx, dy = 38, -26
    pts = [(x0 + (x1 - x0) * i / max(1, len(vals) - 1), y1 - ht * v / mx) for i, v in enumerate(vals)]

    body = card(W, H, "Contribution Activity", "LAST 60 DAYS · 3D", accent=PURPLE)
    for k in range(0, 61, 5):
        x = x0 + (x1 - x0) * k / 60
        body += f'<path d="M{x:.0f} {y1}l{dx} {dy}" stroke="{LINE}"/>'
    for k in range(4):
        body += f'<path d="M{x0 + dx * k / 3:.0f} {y1 + dy * k / 3:.0f}H{x1 + dx * k / 3:.0f}" stroke="{LINE}"/>'
    for k in range(1, 5):
        y = y1 - ht * k / 4
        body += (
            f'<path d="M{x0 + dx} {y + dy:.0f}H{x1 + dx}" stroke="{LINE}" stroke-dasharray="3 6"/>'
            f'<text x="{x1 + dx + 10}" y="{y + dy + 4:.0f}" class="m" font-size="11" fill="{DIM}">{round(mx * k / 4)}</text>'
        )

    roofs = ""
    for i in range(len(pts) - 1):
        (xa, ya), (xb, yb) = pts[i], pts[i + 1]
        hgt = (vals[i] + vals[i + 1]) / 2 / mx
        col = (shade(CYAN, 0.45 + 0.55 * hgt) if hgt < 0.5 else shade(PURPLE_LT, 0.65 + 0.35 * hgt)) if hgt > 0 else "#182235"
        roofs += f'<path d="{poly([(xa, ya), (xb, yb), (xb + dx, yb + dy), (xa + dx, ya + dy)])}" fill="{col}" stroke="{BG}" stroke-width=".6"/>'

    front = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + f"L{x1} {y1}L{x0} {y1}Z"
    side = poly([pts[-1], (pts[-1][0] + dx, pts[-1][1] + dy), (x1 + dx, y1 + dy), (x1, y1)])
    ridge = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)

    body += (
        f'<defs><linearGradient id="actFront" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{BLUE}" stop-opacity=".55"/>'
        f'<stop offset="1" stop-color="{PURPLE}" stop-opacity=".06"/></linearGradient></defs>'
        f'<g class="up3">{roofs}<path d="{side}" fill="{shade(PURPLE, 0.42)}"/><path d="{front}" fill="url(#actFront)"/>'
        f'<path d="{ridge}" stroke="{CYAN}" stroke-width="2.2" stroke-linejoin="round"/></g>'
        f'<circle r="6.5" fill="{TEXT}" stroke="{CYAN}" stroke-width="3">'
        f'<animateMotion path="{ridge}" dur="8s" begin="1.2s" repeatCount="indefinite"/></circle>'
    )
    for i in range(0, len(days), 7):
        body += f'<text x="{pts[i][0]:.0f}" y="{y1 + 24}" text-anchor="middle" class="m" font-size="11" fill="{DIM}">{dt.date.fromisoformat(days[i][0]):%d %b}</text>'

    pk = max(range(len(vals)), key=lambda i: vals[i])
    px_, py_ = pts[pk]
    if vals[pk] > 0:
        body += (
            f'<g class="pop" style="animation-delay:1.2s">'
            f'<path d="M{px_:.0f} {py_ - 8:.0f}V{py_ - 30:.0f}" stroke="{CYAN}" stroke-width="1.2"/>'
            f'<rect x="{px_ - 46:.0f}" y="{py_ - 56:.0f}" width="92" height="26" rx="8" fill="{BG3}" stroke="{CYAN}"/>'
            f'<text x="{px_:.0f}" y="{py_ - 39:.0f}" text-anchor="middle" class="m" font-size="11.5" fill="{TEXT}">peak · {vals[pk]}</text></g>'
        )

    css = ".up3{transform-box:fill-box;transform-origin:bottom;animation:up3 1.4s .2s cubic-bezier(.34,1.3,.64,1) both}@keyframes up3{from{transform:scaleY(0)}}"
    doc("07-activity.svg", W, H, body, css)


# ─────────── 08 · FEATURED REPO CARDS (genuine repos only) ───────────
REPOS = [
    (
        "fraud-detection-analytics",
        "Credit Card Fraud Detection Analytics using Python, PostgreSQL, SQL and Power BI.",
        "Python",
        "#3572A5",
        ["Python", "PostgreSQL", "SQL", "Power BI"],
        BLUE,
        CYAN_DK,
    ),
    (
        "LibraryManagement",
        "Console-based Java library management system with book CRUD, search, issue & return flows.",
        "Java",
        "#b07219",
        ["Java", "OOP"],
        PURPLE,
        INDIGO,
    ),
    (
        "tiller-hub",
        "Responsive agricultural machinery showcase website for Tiller Hub built with HTML, CSS & JS.",
        "HTML",
        "#e34c26",
        ["HTML5", "CSS3", "JavaScript"],
        CYAN_DK,
        BLUE,
    ),
    (
        "face_book",
        "Responsive login page interface built using HTML5, CSS Grid, and Flexbox layout.",
        "HTML",
        "#e34c26",
        ["HTML5", "CSS3"],
        INDIGO,
        PURPLE,
    ),
]


def render_repos() -> None:
    W, H = 630, 230
    for i, (name, desc, lang, lc, tags, c1, c2) in enumerate(REPOS):
        lines = wrap_text(desc, 15.5, W - 76)
        body = (
            f"<defs>"
            f'<linearGradient id="rg{i}" x1="0" y1="0" x2="1" y2="1">'
            f'<stop offset="0" stop-color="{BG2}"/><stop offset="1" stop-color="{BG}"/></linearGradient>'
            f'<linearGradient id="bar{i}" x1="0" y1="0" x2="1" y2="0">'
            f'<stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient>'
            f'<clipPath id="rc{i}"><rect width="{W}" height="{H}" rx="18"/></clipPath>'
            f'<linearGradient id="sh{i}" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
            f'<stop offset=".5" stop-color="#fff" stop-opacity=".12"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
            f"</defs>"
            f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="18" fill="url(#rg{i})" stroke="{c1}" stroke-opacity=".45"/>'
            f'<g clip-path="url(#rc{i})">'
            f'<rect x="0" y="0" width="{W}" height="4" fill="url(#bar{i})"/>'
            f'<circle cx="{W - 35}" cy="-10" r="110" fill="{c1}" opacity=".10"/>'
            f'<rect width="{W * 0.4:.0f}" height="{H}" fill="url(#sh{i})" class="shine" style="animation-delay:{i * 0.9:.1f}s"/>'
            f"</g>"
            f'<path d="M34 34h14a3 3 0 0 1 3 3v19h-15a2 2 0 0 0 0 4h15M36 34v22" stroke="{c1}" stroke-width="2"/>'
            f'<text x="64" y="53" class="b" font-weight="800" font-size="21" fill="{TEXT}">{esc(name)}</text>'
            f'<circle cx="{W - 44}" cy="46" r="17" fill="{BG3}" stroke="{c1}" stroke-opacity=".5"/>'
            f'<path d="M{W - 50} 52l12 -12M{W - 47} 40h9v9" stroke="{CYAN}" stroke-width="2" class="nudge"/>'
        )
        for k, ln in enumerate(lines[:2]):
            body += f'<text x="34" y="{98 + k * 24}" class="b" font-weight="400" font-size="15.5" fill="{MUTE}">{esc(ln)}</text>'

        lw = est_w(lang, 12.5, mono=True) + 40
        body += (
            f'<rect x="32" y="{H - 56}" width="{lw:.0f}" height="28" rx="14" fill="{BG3}" stroke="{LINE}"/>'
            f'<circle cx="48" cy="{H - 42}" r="5.5" fill="{lc}"/>'
            f'<text x="60" y="{H - 38}" class="m" font-size="12.5" fill="{TEXT}">{esc(lang)}</text>'
        )

        tx = W - 32.0
        for tag in reversed(tags):
            tw = est_w(tag, 11.5, mono=True) + 22
            tx -= tw
            body += (
                f'<rect x="{tx:.0f}" y="{H - 55}" width="{tw:.0f}" height="26" rx="8" fill="{BG3}" stroke="{c1}" stroke-opacity=".35"/>'
                f'<text x="{tx + tw / 2:.0f}" y="{H - 38}" text-anchor="middle" class="m" font-size="11.5" fill="{CYAN}">{esc(tag)}</text>'
            )
            tx -= 8

        css = ".nudge{animation:ng 2.4s ease-in-out infinite}@keyframes ng{0%,60%,100%{transform:none}30%{transform:translate(3px,-3px)}}"
        doc(f"08-repo-{i + 1}.svg", W, H, body, css)


# ─────────── 09 · CONNECT BUTTONS & FOOTER ───────────
def render_connect() -> None:
    links = [
        ("Email", "vishnuraj2506@gmail.com", CYAN),
        ("LinkedIn", "linkedin.com/in/vishnurajv-ai", BLUE_LT),
        ("GitHub", "@vishnuraj2506-bit", PURPLE_LT),
    ]
    for i, (lab, sub, col) in enumerate(links):
        w, h = 340, 68
        body = (
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="14" fill="{BG2}" stroke="{LINE}"/>'
            f'<circle cx="30" cy="34" r="14" fill="{BG3}" stroke="{col}" stroke-opacity=".5"/>'
            f'<text x="30" y="38.5" text-anchor="middle" class="m" font-weight="700" font-size="12" fill="{col}">{lab[0]}</text>'
            f'<text x="56" y="30" class="b" font-weight="700" font-size="15.5" fill="{TEXT}">{esc(lab)}</text>'
            f'<text x="56" y="48" class="m" font-size="11.5" fill="{MUTE}">{esc(sub)}</text>'
            f'<rect x="18" y="{h - 4}" width="{w - 36}" height="2.5" rx="1.2" fill="{col}" class="glow" style="animation-delay:{i * 0.35:.1f}s"/>'
        )
        css = ".glow{animation:glow 2.2s ease-in-out infinite}@keyframes glow{0%,100%{opacity:.25}50%{opacity:1}}"
        doc(f"09-link-{i + 1}-{lab.lower()}.svg", w, h, body, css)

    W, H = 1280, 96
    msg = "Thanks for visiting — let's build data-driven & full-stack solutions."
    wpx = est_w(msg, 17, mono=True) + 12
    x = (W - wpx) / 2
    body = (
        f'<rect x="0" y="12" width="{W}" height="1" fill="{LINE}"/>'
        f'<clipPath id="ft"><rect x="{x - 2:.0f}" y="30" width="{wpx + 4:.0f}" height="40" class="type"/></clipPath>'
        f'<text x="{x:.0f}" y="58" class="m" font-size="17" fill="{CYAN}" clip-path="url(#ft)">{esc(msg)}</text>'
    )
    css = (
        f".type{{transform-box:fill-box;transform-origin:left;animation:type 4.5s steps({len(msg)}) infinite alternate}}"
        "@keyframes type{from{transform:scaleX(0)}60%,to{transform:scaleX(1)}}"
    )
    doc("09-footer.svg", W, H, body, css)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stats-file", default=None)
    args = parser.parse_args()

    print("Rendering animated SVG cards ->", OUT)
    st = load_stats(args.stats_file)
    av = load_avatar()
    render_header(st, av)
    render_about(av)
    render_stack()
    render_stats(st)
    render_languages(st)
    render_streak(st)
    render_contributions(st)
    render_activity(st)
    render_repos()
    render_connect()


if __name__ == "__main__":
    main()
