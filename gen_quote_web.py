# -*- coding: utf-8 -*-
"""从抓取缓存生成网页版报价单（单文件 HTML，无外部依赖）。"""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from html import escape

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE_FILE = os.path.join(ROOT, "quote_cache.json")
OUT = os.path.join(ROOT, "site", "index.html")
NOW_BJ = datetime.now(timezone(timedelta(hours=8)))
QUOTE_DATE = NOW_BJ.strftime("%Y-%m-%d")
UPDATE_TIME = NOW_BJ.strftime("%Y-%m-%d %H:%M")
DEFAULT_MARKUP = 100
MARKUP_BY_SECTION = {"苹果电脑": 300, "华为/荣耀电脑": 200}

SECTIONS = [
    ("苹果手机", ["手机全系列.苹果"]),
    ("苹果手表", ["穿戴全系列.苹果手表"]),
    ("苹果电脑", ["电脑数码全品类.苹果电脑"]),
    ("苹果平板", ["平板全系列.苹果"]),
    ("华为", ["手机全系列.华为"]),
    ("华为/荣耀电脑", ["电脑数码全品类.华为", "电脑数码全品类.荣耀"]),
    ("荣耀", ["手机全系列.荣耀"]),
    ("三星", ["手机全系列.三星"]),
    ("小米", ["手机全系列.小米"]),
    ("OPPO", ["手机全系列.OPPO"]),
    ("VIVO", ["手机全系列.VIVO"]),
    ("一加", ["手机全系列.一加"]),
    ("戴森", ["欣选优品商城.生活电器.戴森"]),
]


def natural_key(s):
    return [(0, int(t)) if t.isdigit() else (1, t.lower())
            for t in re.split(r"(\d+)", s) if t]


with open(CACHE_FILE, "r", encoding="utf-8") as f:
    cache = json.load(f)

sections = []
for label, kms in SECTIONS:
    merged = {}
    for km in kms:
        for it in cache[km]["items"]:
            merged.setdefault(it["id"], it)
    for it in merged.values():
        name = it["name"].replace("不换机", "")
        it["name"] = re.sub(r"[-－\s]+$", "", name).strip()
    items = sorted(merged.values(), key=lambda it: natural_key(it["name"]))
    strip_words = {"OPPO": "不换机", "VIVO": "不换机", "苹果电脑": "只维修不换机"}.get(label)
    if strip_words:
        for it in items:
            it["remark"] = re.sub(r"\s+", " ", it["remark"].replace(strip_words, "")).strip()
    sections.append({"label": label, "items": items})

total = sum(len(s["items"]) for s in sections)

nav = "\n".join(
    '<a href="#sec%d">%s <em>%d</em></a>' % (i, escape(s["label"]), len(s["items"]))
    for i, s in enumerate(sections)
)

body = []
for i, s in enumerate(sections):
    rows = []
    markup = MARKUP_BY_SECTION.get(s["label"], DEFAULT_MARKUP)
    for it in s["items"]:
        price = it["price"] + markup if it["price"] is not None else None
        price_txt = "¥{:,.0f}".format(price) if price is not None else "-"
        rows.append(
            '<tr><td class="m">%s</td><td class="p">%s</td><td class="r">%s</td></tr>'
            % (escape(it["name"]), price_txt, escape(it["remark"]))
        )
    body.append(
        '<section id="sec%d"><h2>%s <span>%d 条</span></h2>'
        '<table><thead><tr><th>型号</th><th class="p">单价</th><th>备注</th></tr></thead>'
        "<tbody>%s</tbody></table></section>"
        % (i, escape(s["label"]), len(s["items"]), "\n".join(rows))
    )

html = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>苏州宏源百货报价单 %(date)s</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--line:#e5e7eb;--txt:#1f2937;--sub:#6b7280;--accent:#1d4ed8;--price:#c2410c}
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--txt)}
header{background:#111827;color:#fff;padding:20px 16px 14px}
header h1{margin:0 0 6px;font-size:20px}
header p{margin:0;color:#9ca3af;font-size:13px}
nav{position:sticky;top:0;z-index:9;display:flex;gap:8px;overflow-x:auto;padding:10px 16px;background:#fff;border-bottom:1px solid var(--line);white-space:nowrap}
nav a{flex:0 0 auto;padding:6px 12px;border-radius:999px;background:#eef2ff;color:var(--accent);text-decoration:none;font-size:13px}
nav a em{font-style:normal;color:var(--sub);font-size:11px}
#q{display:block;width:calc(100%% - 32px);max-width:1168px;margin:12px auto 0;padding:10px 12px;border:1px solid var(--line);border-radius:10px;font-size:14px}
section{margin:16px auto;max-width:1200px}
h2{font-size:16px;margin:0 0 8px}
h2 span{color:var(--sub);font-weight:400;font-size:12px}
table{width:100%%;table-layout:fixed;border-collapse:collapse;background:var(--card);border-radius:10px;overflow:hidden;box-shadow:0 1px 2px rgba(0,0,0,.04)}
th,td{padding:8px 10px;font-size:13px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}
th{background:#f9fafb;color:var(--sub);font-weight:600;font-size:12px}
th:nth-child(1){width:auto}
th.p{width:110px}
th:nth-child(3){width:340px}
td.p,th.p{text-align:right;white-space:nowrap;color:var(--price);font-weight:600}
td.r{color:var(--sub);font-size:12px}
td.m{overflow-wrap:anywhere}
tr:last-child td{border-bottom:none}
footer{color:var(--sub);font-size:12px;text-align:center;padding:24px 16px 40px}
@media (max-width:640px){td.r,th:nth-child(3){display:none}th.p{width:84px}td.m{word-break:break-all}}
</style>
</head>
<body>
<header>
  <h1>苏州宏源百货 报价单</h1>
  <p>报价日期 %(date)s · 最新更新时间 %(updated)s · 共 %(total)d 条 · 以当天报价为准</p>
</header>
<nav>%(nav)s</nav>
<input id="q" placeholder="搜索型号，如：苹果17 / 华为mate / 256G">
%(body)s
<footer>苏州宏源百货 · 报价单自动更新</footer>
<script>
const q=document.getElementById('q');
q.addEventListener('input',()=>{
  const v=q.value.trim().toLowerCase();
  document.querySelectorAll('section').forEach(sec=>{
    let shown=0;
    sec.querySelectorAll('tbody tr').forEach(tr=>{
      const hit=!v||tr.textContent.toLowerCase().includes(v);
      tr.style.display=hit?'':'none';
      if(hit)shown++;
    });
    sec.style.display=shown?'':'none';
  });
});
</script>
</body>
</html>
""" % {
    "date": QUOTE_DATE,
    "updated": UPDATE_TIME,
    "total": total,
    "nav": nav,
    "body": "\n".join(body),
}

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    f.write(html)
print("saved:", OUT)
print("sections:", len(sections), "| total:", total, "| size:", len(html.encode("utf-8")), "bytes")
