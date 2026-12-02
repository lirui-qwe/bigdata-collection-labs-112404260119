# -*- coding: utf-8 -*-
"""
实验三 QQ 邮箱采集 —— 完整可运行代码
流程：打开浏览器 -> 手动扫码登录 -> 自动爬邮件列表 -> 自动爬一封邮件正文
每步截图保存到 images/。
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
PUBLIC = Path.cwd() / "data"
IMAGES = Path.cwd() / "images"
for d in (PRIVATE, PUBLIC, IMAGES):
    d.mkdir(exist_ok=True)

PROFILE = PRIVATE / "browser_profile"

ROW_CSS = "[data-mailid]"
SENDER_CSS = ".cmp-account-nick"
AD_CSS = ".gg-unread-count"
SUBJECT_CSS = ".mail-subject"
TIME_CSS = ".mail-time"
HOVER_CSS = ".cmp-account-inner"
EMAIL_CSS = ".xmail-cmp-account-card"
BODY_CSS = ".mail-list-page-reader-body"
SCROLL_CSS = ".mail-list-page-items .ui-float-scroll-body"


def get_row(mail_id):
    return page.locator(f'{ROW_CSS}[data-mailid="{mail_id}"]')


async def get_ids():
    await page.locator(ROW_CSS).first.wait_for()
    return await page.locator(ROW_CSS).evaluate_all(
        "rows => rows.map(row => row.getAttribute('data-mailid'))"
    )


async def read_list_mail(mail_id):
    row = get_row(mail_id)
    if await row.locator(AD_CSS).count():
        return None
    try:
        sender = (await row.locator(SENDER_CSS).inner_text()).strip()
        subject = (await row.locator(SUBJECT_CSS).inner_text()).strip()
        time_text = (await row.locator(TIME_CSS).inner_text()).strip()
    except Exception:
        return None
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
    if not email:
        return None
    return {"邮件ID": mail_id, "发件人": sender, "邮箱": email,
            "主题": subject, "时间": time_text}


async def main():
    global page
    course_visual.prepare()
    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            str(PROFILE), headless=False,
            viewport={"width": 1000, "height": 620},
            args=["--disable-dev-shm-usage"], accept_downloads=True,
        )
        page = context.pages[0] if context.pages else await context.new_page()
        page.set_default_timeout(20000)

        # ===== 1. 打开浏览器，手动扫码登录 =====
        await page.goto("https://mail.qq.com/", wait_until="domcontentloaded")
        print("[1] 请在可视化画面中扫码登录", flush=True)
        await page.screenshot(path=str(IMAGES / "01_login_page.png"))
        # 判定登录成功：出现邮件列表 [data-mailid] 即为已登录并进入收件箱
        await page.locator(ROW_CSS).first.wait_for(timeout=600000)
        print("[1] 登录成功（邮件列表已出现）", flush=True)
        await asyncio.sleep(3)
        await page.screenshot(path=str(IMAGES / "02_login_success.png"))

        # ===== 2. 自动爬取邮件列表 =====
        records = []
        for mail_id in await get_ids():
            rec = await read_list_mail(mail_id)
            if rec is not None:
                records.append(rec)
            if len(records) == 10:
                break
        print(f"[2] 列表采集 {len(records)} 封")
        await page.screenshot(path=str(IMAGES / "03_mail_list.png"))
        PAGE_COLUMNS = ["邮件ID", "发件人", "邮箱", "主题", "时间"]
        pd.DataFrame(records, columns=PAGE_COLUMNS).to_csv(
            PRIVATE / "mail_pages.csv", index=False, encoding="utf-8-sig")

        # ===== 3. 自动爬取一封邮件正文 =====
        first_id = records[0]["邮件ID"]
        row = get_row(first_id)
        await row.locator(SUBJECT_CSS).first.click()
        await asyncio.sleep(4)
        await page.screenshot(path=str(IMAGES / "04_mail_detail.png"))
        body = ""
        try:
            b = page.locator(BODY_CSS).first
            await b.wait_for(state="visible", timeout=5000)
            body = (await b.inner_text()).strip()
        except Exception:
            body = ""
        print(f"[3] 第一封邮件正文长度: {len(body)} 字")
        Path(PRIVATE / "first_mail_body.txt").write_text(body, encoding="utf-8")

        # 返回列表
        try:
            back = page.get_by_text("Back", exact=True).first
            if await back.count():
                await back.click()
        except Exception:
            pass
        await asyncio.sleep(2)

        print("完成。截图已保存到 images/", flush=True)
        await context.close()
        await p.stop()


asyncio.run(main())