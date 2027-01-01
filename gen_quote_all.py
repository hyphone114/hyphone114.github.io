# -*- coding: utf-8 -*-
"""抓取 njhjttx.com 多品类报价，更新本地缓存（供网页生成脚本使用）。"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "http://www.njhjttx.com/"
ROOT = os.path.dirname(os.path.abspath(__file__))
COOKIE_FILE = os.path.join(ROOT, "session_cookie.txt")
COOKIE = os.environ.get("NJJ_COOKIE", "").strip()
if not COOKIE and os.path.exists(COOKIE_FILE):
    COOKIE = open(COOKIE_FILE, encoding="utf-8").read().strip()
if not COOKIE:
    raise SystemExit("缺少登录会话：请先运行 login_njhjttx.py 登录，或设置 NJJ_COOKIE")
HEADERS = {
    "Cookie": COOKIE,
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"),
}
REFRESH = "--refresh" in sys.argv  # 忽略已有缓存，重新抓取
PAGE_SIZE = 60  # 站点每页上限，达到这个数就认为可能被截断

# 分类路径 -> (导航名称, [km 路径列表])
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


def http_get(path, retries=3):
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(BASE + path, headers=HEADERS)
            html = urllib.request.urlopen(req, timeout=60).read().decode("utf-8", errors="replace")
            if 'id="dataTable"' in html:
                return html
            last = "页面没有报价表格"
        except Exception as ex:
            last = ex
        time.sleep(2 * (i + 1))
    raise SystemExit("请求失败（已重试 %d 次）：%s" % (retries, last))


TD_RE = re.compile(r"<td[^>]*>([\s\S]*?)</td>")


def parse_items(html):
    items = []
    for row in html.split("<tr")[1:]:
        if "<th" in row:
            continue
        cells = TD_RE.findall(row)
        for i in range(0, len(cells) - 1, 5):
            name_html = cells[i]
            price_html = cells[i + 1]
            remark_html = cells[i + 2] if i + 2 < len(cells) else ""
            sid = re.search(r"sptid=(\d+)", name_html)
            name = re.sub(r"<[^>]+>", "", name_html)
            name = re.sub(r"\s+", " ", name).replace("(图)", "").strip()
            if not name:
                continue
            pm = re.search(r"￥\s*([\d,]+(?:\.\d+)?)", price_html)
            price = float(pm.group(1).replace(",", "")) if pm else None
            remark = re.sub(r"<[^>]+>", " ", remark_html)
            remark = re.sub(r"\s+", " ", remark).strip()
            items.append({"id": sid.group(1) if sid else name,
                          "name": name, "price": price, "remark": remark})
    return items


def fetch_km(km):
    """递归按价格区间拆分，直到每个区间 < 60 条，返回去重后的商品。"""
    seen = {}
    truncated = False
    INF = 10 ** 9
    stack = [(0, 0, 0)]  # (低价, 高价, 深度)，0 表示不限
    while stack:
        lo, hi, depth = stack.pop()
        q = urllib.parse.urlencode({"km": km, "s_jg": int(lo), "e_jg": int(hi)})
        items = parse_items(http_get("quoteList.action?" + q))
        time.sleep(0.2)
        if len(items) < PAGE_SIZE:
            for it in items:
                seen.setdefault(it["id"], it)
            continue
        prices = [int(it["price"]) for it in items if it["price"]]
        hi_n = hi if hi > 0 else INF
        if not prices or min(prices) == max(prices) or depth > 25 or hi_n - lo <= 1:
            for it in items:
                seen.setdefault(it["id"], it)
            truncated = True
            continue
        mid = (min(prices) + max(prices)) // 2
        mid = max(lo + 1, min(mid, hi_n - 1))
        stack.append((mid, hi, depth + 1))
        stack.append((lo, mid, depth + 1))
    return list(seen.values()), truncated


def natural_key(s):
    return [(0, int(t)) if t.isdigit() else (1, t.lower())
            for t in re.split(r"(\d+)", s) if t]


# ---------- 1. 抓取 ----------
CACHE_FILE = os.path.join(ROOT, "quote_cache.json")
disk = {}
if os.path.exists(CACHE_FILE):
    with open(CACHE_FILE, "r", encoding="utf-8") as f:
        disk = json.load(f)
cache = {} if REFRESH else disk  # REFRESH 时全部重抓，但写盘时保留旧数据兜底

sections = []
grand_total = 0
for label, kms in SECTIONS:
    merged = {}
    truncated = False
    for km in kms:
        if km in cache:
            items, tr = cache[km]["items"], cache[km]["truncated"]
            print("cached: %s -> %d items" % (km, len(items)))
        else:
            items, tr = fetch_km(km)
            disk[km] = {"items": items, "truncated": tr}
            cache[km] = disk[km]
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(disk, f, ensure_ascii=False)
            print("fetched: %s -> %d items" % (km, len(items)))
        truncated = truncated or tr
        for it in items:
            merged.setdefault(it["id"], it)
    items = sorted(merged.values(), key=lambda it: natural_key(it["name"]))
    sections.append({"label": label, "items": items, "truncated": truncated})
    grand_total += len(items)
    print("section: %s -> %d items%s" % (label, len(items), " (可能不完整)" if truncated else ""))

print("cache updated:", CACHE_FILE)
