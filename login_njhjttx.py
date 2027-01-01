# -*- coding: utf-8 -*-
"""njhjttx.com 登录助手。

用法：
  python login_njhjttx.py fetch           # 拉取验证码 → captcha.jpg
  python login_njhjttx.py submit 1234     # 用验证码登录，成功后写 session_cookie.txt
  python login_njhjttx.py auto            # 自动识别验证码并登录（需要 ddddocr）

凭据优先从环境变量 NJH_PHONE / NJH_PASSWORD 读取；
本地也可放在同目录的 .njh_credentials.json（不要提交到仓库）。
"""
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

BASE = "http://www.njhjttx.com/"
ROOT = os.path.dirname(os.path.abspath(__file__))
JAR_FILE = os.path.join(ROOT, "login_cookies.txt")
CAPTCHA_FILE = os.path.join(ROOT, "captcha.jpg")
SESSION_FILE = os.path.join(ROOT, "session_cookie.txt")
CRED_FILE = os.path.join(ROOT, ".njh_credentials.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

jar = http.cookiejar.LWPCookieJar(JAR_FILE)
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def get(url, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    return opener.open(req, timeout=60)


def credentials():
    phone = os.environ.get("NJH_PHONE", "").strip()
    password = os.environ.get("NJH_PASSWORD", "").strip()
    if (not phone or not password) and os.path.exists(CRED_FILE):
        try:
            with open(CRED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            phone = phone or str(data.get("phone", "")).strip()
            password = password or str(data.get("password", "")).strip()
        except Exception:
            pass
    if not phone or not password:
        raise SystemExit("缺少登录凭据：请设置 NJH_PHONE / NJH_PASSWORD，或创建 .njh_credentials.json")
    return phone, password


def fetch_captcha():
    jar.clear()
    get(BASE).read()
    img = get(BASE + "image.jsp").read()
    with open(CAPTCHA_FILE, "wb") as f:
        f.write(img)
    jar.save(ignore_discard=True)
    return img


def submit(sign):
    phone, password = credentials()
    try:
        jar.load(ignore_discard=True)
    except Exception:
        pass
    body = urllib.parse.urlencode({
        "dhhm": phone,
        "pwd": password,
        "sign": sign,
        "jiqima": "",
        "rememberPhone": "1",
        "autoLoginCheck": "0",
    }).encode()
    resp = get(BASE + "dologin.action", data=body)
    html = resp.read().decode("utf-8", errors="replace")
    jar.save(ignore_discard=True)
    q = get(BASE + "quoteList.action").read().decode("utf-8", errors="replace")
    if 'id="dataTable"' in q:
        sid = next((c.value for c in jar if c.name == "JSESSIONID"), "")
        with open(SESSION_FILE, "w", encoding="utf-8") as f:
            f.write("JSESSIONID=" + sid)
        return True
    print("登录失败（验证码可能错了）:", html[:200].replace("\n", " "))
    return False


def auto_login():
    try:
        import ddddocr
    except ImportError:
        raise SystemExit("缺少 ddddocr：请先执行 pip install -r requirements.txt")
    ocr = ddddocr.DdddOcr(show_ad=False)
    last_err = ""
    for attempt in range(1, 7):
        try:
            img = fetch_captcha()
            code = re.sub(r"\D", "", ocr.classification(img))
            print("第 %d 次验证码识别：%s" % (attempt, code))
            if len(code) != 4:
                last_err = "识别结果不是 4 位"
                continue
            if submit(code):
                print("登录成功，会话已保存:", SESSION_FILE)
                return
            last_err = "登录未通过"
        except Exception as ex:
            last_err = str(ex)
            print("第 %d 次登录异常：%s" % (attempt, ex))
        time.sleep(2)
    raise SystemExit("自动登录失败（已重试 6 次）：%s" % last_err)


cmd = sys.argv[1] if len(sys.argv) > 1 else ""

if cmd == "fetch":
    img = fetch_captcha()
    print("验证码已保存:", CAPTCHA_FILE, "(%d bytes)" % len(img))

elif cmd == "submit":
    sign = sys.argv[2] if len(sys.argv) > 2 else ""
    if not submit(sign):
        sys.exit(1)
    print("登录成功，会话已保存:", SESSION_FILE)

elif cmd == "auto":
    auto_login()

else:
    print(__doc__)
