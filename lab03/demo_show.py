# -*- coding: utf-8 -*-
"""
实验三 演示脚本 —— 一步一步给老师看
每一步之间按回车继续（input），每步都有清晰的中文提示。
"""
import asyncio
import re
import sys
from pathlib import Path
import pandas as pd
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path.cwd().parent / "L07_L08_visual"))
import course_visual

PRIVATE = Path.cwd() / "private_data"
IMAGES = Path.cwd() / "images"
for d in (PRIVATE, IMAGES):
    d.mkdir(exist_ok=True)
PROFILE = PRIVATE / "browser_profile"

ROW_CSS = "[data-mailid]"
SENDER_CSS = ".cmp-account-nick"
SUBJECT_CSS = ".mail-subject"
TIME_CSS = ".mail-time"
HOVER_CSS = ".cmp-account-inner"
EMAIL_CSS = ".xmail-cmp-account-card"
BODY_CSS = ".mail-list-page-reader-body"


def step(msg):
    print("\n" + "=" * 50)
    print(msg)
    print("=" * 50, flush=True)


def get_row(mail_id):
    return page.locator(f'{ROW_CSS}[data-mailid="{mail_id}"]')


async def do_demo():
    global page, context
    course_visual.prepare()

    # ====== 第1步：启动浏览器 ======
    step("第1步：启动浏览器（看一下可视化画面，出现一个浏览器窗口）")
    context = await p_.chromium.launch_persistent_context(
        str(PROFILE), headless=False,
        viewport={"width": 1000, "height": 620},
        args=["--disable-dev-shm-usage"], accept_downloads=True,
    )
    page = context.pages[0] if context.pages else await context.new_page()
    page.set_default_timeout(20000)
    print("浏览器已启动 ✔", flush=True)

    # ====== 第2步：打开 QQ 邮箱，扫码登录 ======
    step("第2步：打开 QQ 邮箱，请扫码登录")
    await page.goto("https://mail.qq.com/", wait_until="domcontentloaded")
    print("→ 看可视化画面，出现二维码后，用手机 QQ 扫码", flush=True)
    await page.screenshot(path=str(IMAGES / "01_login_page.png"))
    # 等邮件列表出现 = 登录成功
    await page.locator(ROW_CSS).first.wait_for(timeout=600000)
    print("✔ 登录成功，已进入收件箱", flush=True)
    await asyncio.sleep(2)
    await page.screenshot(path=str(IMAGES / "02_login_success.png"))

    # ====== 第3步：自动爬取邮件列表 ======
    step("第3步：自动爬取邮件列表（程序自己读每一行的发件人/邮箱/主题/时间）")
    ids = await page.locator(ROW_CSS).evaluate_all(
        "rows => rows.map(row => row.getAttribute('data-mailid'))"
    )
    print(f"当前列表共有 {len(ids)} 封邮件，开始逐行读取…", flush=True)
    records = []
    for mid in ids[:10]:  # 演示只取前10封
        row = get_row(mid)
        try:
            sender = (await row.locator(SENDER_CSS).inner_text()).strip()
            subject = (await row.locator(SUBJECT_CSS).inner_text()).strip()
            time_text = (await row.locator(TIME_CSS).inner_text()).strip()
        except Exception:
            continue
        email = ""
        try:
            await row.locator(HOVER_CSS).first.scroll_into_view_if_needed()
            await row.locator(HOVER_CSS).first.hover()
            await page.locator(EMAIL_CSS).first.wait_for(state="visible", timeout=3000)
            card = await page.locator(EMAIL_CSS).first.inner_text()
            m = re.search(r'[\w.+~-]+@[\w.-]+\.\w+', card)
            email = m.group(0) if m else ""
            await page.mouse.move(1, 1)
        except Exception:
            await page.mouse.move(1, 1)
        if email:
            records.append({"邮件ID": mid, "发件人": sender, "邮箱": email,
                            "主题": subject, "时间": time_text})
            print(f"  [{len(records)}] {sender} <{email}> | {subject} | {time_text}", flush=True)
        await asyncio.sleep(1)
    print(f"✔ 采集完成，共 {len(records)} 封", flush=True)
    await page.screenshot(path=str(IMAGES / "03_mail_list.png"))
    if not records:
        print("（没有采集到，请检查是否登录成功）", flush=True)
        return

    # ====== 第4步：自动爬取一封邮件正文 ======
    step("第4步：自动点开第一封邮件，爬取正文内容")
    first = records[0]
    print(f"→ 打开邮件：{first['主题']}", flush=True)
    row = get_row(first["邮件ID"])
    await row.locator(SUBJECT_CSS).first.click()
    await asyncio.sleep(4)
    await page.screenshot(path=str(IMAGES / "04_mail_detail.png"))
    print("→ 看可视化画面：浏览器已经点进了这封邮件", flush=True)
    body = ""
    try:
        b = page.locator(BODY_CSS).first
        await b.wait_for(state="visible", timeout=5000)
        body = (await b.inner_text()).strip()
    except Exception:
        body = ""
    print(f"✔ 正文已读取，共 {len(body)} 字", flush=True)
    print("-" * 40)
    print(body[:300])  # 打印前300字给老师看
    print("-" * 40, flush=True)
    (PRIVATE / "first_mail_body.txt").write_text(body, encoding="utf-8")

    # ====== 收尾 ======
    step("演示完成 ✔ 共演示了：启动浏览器 → 扫码登录 → 爬列表 → 爬正文")


async def main():
    global p_
    async with async_playwright() as p_:
        await do_demo()
        # 老师看完后手动关闭
        print("\n按 Ctrl+C 或关闭可视化画面结束")
        await asyncio.Event().wait()


asyncio.run(main())