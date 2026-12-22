#!/usr/bin/env python3
"""Generuje index.html z wpisami pobranymi z feedu Blogspota (Atom)."""
import html
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

FEED = "https://adamtrojnar.blogspot.com/feeds/posts/default?alt=atom&max-results=50"
NS = {"a": "http://www.w3.org/2005/Atom"}
MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca",
          "lipca", "sierpnia", "września", "października", "listopada", "grudnia"]

CSS = """
body{margin:0;font:15px/1.5 Arial,Helvetica,sans-serif;color:#222;background-color:#143d17;background-image:repeating-conic-gradient(#1a4d1e 0 25%,#123d16 0 50%),repeating-conic-gradient(rgba(70,150,70,.18) 0 25%,transparent 0 50%);background-size:72px 72px,36px 36px;background-position:0 0,18px 18px}
.wrap{max-width:960px;margin:0 auto;padding:0 20px}
header{padding:54px 0 42px}
h1{margin:0;font:400 56px/1.1 'Arial Narrow',Arial,Helvetica,sans-serif;letter-spacing:.5px;color:#fff}
header p{margin:8px 0 16px;font-size:18px;color:#fff}
header a{color:#fff;font-weight:bold;text-decoration:none}
main{max-width:700px}
.card{background:#fff;padding:24px 30px 30px;margin-bottom:30px;overflow-wrap:break-word}
.meta{margin:0 0 6px;font-size:13px;color:#777}
.card h2{margin:0 0 14px;font-size:22px;line-height:1.3;color:#111}
.card h2 a{color:#111;text-decoration:none}
.card img{max-width:100%;height:auto}
.card pre{overflow-x:auto;background:#f4f4f4;padding:12px}
a{color:#177245}
.more{margin-top:16px;font-weight:bold}
footer{padding:6px 0 42px;color:#fff;font-size:14px}
@media(max-width:600px){h1{font-size:42px}.card{padding:20px}}
"""


def polish_date(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value[:10]
    return f"{dt.day} {MONTHS[dt.month - 1]} {dt.year}"


def clean(content):
    content = re.sub(r"<script.*?</script>", "", content, flags=re.I | re.S)
    content = re.sub(r"<iframe.*?</iframe>", "", content, flags=re.I | re.S)
    content = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", content, flags=re.I)
    return content


def main():
    req = urllib.request.Request(FEED, headers={"User-Agent": "sync-blogspot/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
    except Exception as exc:
        print(f"Błąd pobierania feedu: {exc}", file=sys.stderr)
        return 1
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        print(f"Błąd parsowania feedu: {exc}", file=sys.stderr)
        return 1
    posts = []
    for entry in root.findall("a:entry", NS):
        title = (entry.findtext("a:title", default="", namespaces=NS) or "").strip()
        published = (entry.findtext("a:published", default="", namespaces=NS) or "").strip()
        link = ""
        for el in entry.findall("a:link", NS):
            if el.get("rel") == "alternate":
                link = el.get("href", "")
                break
        content = entry.findtext("a:content", default="", namespaces=NS) or ""
        if title and link:
            posts.append((published, title, link, clean(content)))
    if not posts:
        print("Feed jest pusty — nie nadpisuję index.html.", file=sys.stderr)
        return 1
    posts.sort(key=lambda p: p[0], reverse=True)
    cards = []
    for published, title, link, content in posts:
        cards.append(
            '<section class="card">'
            f'<p class="meta">{html.escape(polish_date(published))}</p>'
            f'<h2><a href="{html.escape(link, quote=True)}">{html.escape(title)}</a></h2>'
            f"<div>{content}</div>"
            f'<p class="more"><a href="{html.escape(link, quote=True)}">Czytaj na Blogspocie</a></p>'
            "</section>"
        )
    page = (
        '<!DOCTYPE html>\n<html lang="pl">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        f"<title>Mój blog</title>\n<style>{CSS}</style>\n</head>\n<body>\n"
        '<div class="wrap">\n'
        '<header><h1>Mój blog</h1><p>Wpisy z bloga.</p><a href="#wpisy">Wpisy</a></header>\n'
        '<main id="wpisy">\n' + "\n".join(cards) + "\n</main>\n"
        "<footer>© 2026</footer>\n</div>\n</body>\n</html>\n"
    )
    Path("index.html").write_text(page, encoding="utf-8")
    print(f"Wygenerowano index.html z {len(posts)} wpisami.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
