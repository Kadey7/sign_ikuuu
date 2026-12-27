# -*- coding: utf-8 -*-
"""
检查 IKUUU_COOKIE 中 expire_in 的剩余有效期，用于「提前宽松续期」。

设计意图：
- 不等 Cookie 失效才登录续期（失效当天必须一次过，验证有概率 + 风控，风险集中）
- 而是在 Cookie 还剩一定缓冲时（默认 20 小时）就提前、低频、单次地过验证登录续期
- 续期失败零代价：旧 Cookie 仍能正常签到，留到次日再试，不会密集冲验证码

输出（同时写入 GITHUB_OUTPUT）：
  need_renew=true|false   # 剩余有效期 < 阈值（或无法解析 expire_in）时为 true
  remaining_hours=float   # 剩余小时数，已失效为负数
  cookie_valid=true|false # Cookie 是否未过期且含 expire_in

附加模式：
  python cookie_ttl_check.py --notify
  根据环境变量 ALERT_TYPE (expired | near_expiry) 与 REMAINING_HOURS，
  通过已配置的 Server酱 / 企业微信推送到期或续期失败提醒，始终以 0 退出。
"""
import os
import re
import sys
import time


def check_ttl():
    threshold_h = float(os.environ.get('RENEW_THRESHOLD_HOURS', '20'))
    ck = os.environ.get('IKUUU_COOKIE', '')

    m = re.search(r'expire_in=(\d+)', ck)
    if not m:
        remaining = -1.0
        cookie_valid = False
        print('COOKIE_VALID=false (未找到 expire_in)')
    else:
        exp = int(m.group(1))
        remaining = (exp - time.time()) / 3600.0
        cookie_valid = remaining > 0
        print(f'COOKIE_VALID={str(cookie_valid).lower()}')

    need = remaining < threshold_h
    print(f'REMAINING_HOURS={remaining:.2f}')
    print(f'THRESHOLD_HOURS={threshold_h:.2f}')
    print(f'NEED_RENEW={str(need).lower()}')

    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a', encoding='utf-8') as f:
            f.write(f'need_renew={str(need).lower()}\n')
            f.write(f'remaining_hours={remaining:.2f}\n')
            f.write(f'cookie_valid={str(cookie_valid).lower()}\n')


def notify_alert():
    from sign_ikuuu import send_sc, send_wx

    alert_type = os.environ.get('ALERT_TYPE', 'near_expiry').strip() or 'near_expiry'
    raw_hours = os.environ.get('REMAINING_HOURS', '').strip()
    repo = os.environ.get('GITHUB_REPOSITORY', '').strip() or 'Kady4real/sign_ikuuu'
    secrets_url = f'https://github.com/{repo}/settings/secrets/actions'

    try:
        hours = float(raw_hours)
        if hours >= 0:
            ttl_desc = f'仅剩约 {hours:.1f} 小时'
        else:
            ttl_desc = f'已过期约 {abs(hours):.1f} 小时（或 Cookie 缺少 expire_in）'
    except ValueError:
        ttl_desc = '未知'

    if alert_type == 'expired':
        title = '❌ [ikuuu] Cookie 已失效且自动续期失败'
        body = (
            f'当前 `IKUUU_COOKIE` {ttl_desc}，Cookie 直连签到与自动兜底登录均已失败，今日签到未完成。\n\n'
            f'请尽快手动处理：\n'
            f'1. 在浏览器打开 https://ikuuu.top 登录（建议勾选记住我以获得更长有效期）\n'
            f'2. 复制请求头中的完整 Cookie\n'
            f'3. 前往 {secrets_url} 更新 Secret `IKUUU_COOKIE`'
        )
    else:
        title = '⚠️ [ikuuu] Cookie 临近过期，自动续期失败'
        body = (
            f'今日签到已成功，但当前 `IKUUU_COOKIE` {ttl_desc}，且自动续期未通过。\n\n'
            f'为避免后续漏签，请尽快手动更新：\n'
            f'1. 在浏览器打开 https://ikuuu.top 登录（建议勾选记住我以获得更长有效期）\n'
            f'2. 复制请求头中的完整 Cookie\n'
            f'3. 前往 {secrets_url} 更新 Secret `IKUUU_COOKIE`'
        )

    print(title)
    print(body)

    send_wx(f'{title}\n\n{body}')
    send_sc(title, body)
    sys.exit(0)


if __name__ == '__main__':
    if '--notify' in sys.argv[1:]:
        notify_alert()
    else:
        check_ttl()
