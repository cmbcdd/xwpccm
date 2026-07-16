#!/usr/bin/env python3
"""
==========================================================================
    飞书文档格式邮件发送入口
    采集新闻联播 + AI 模型发布 → 构建飞书文档 blocks → 渲染为 HTML → 邮件发送。
==========================================================================

用法：
    # 正常执行：采集并发送邮件
    python run_feishu_email.py

    # 调试模式：只采集、渲染 HTML，不发送邮件
    python run_feishu_email.py --dry-run

    # 仅发送新闻联播
    python run_feishu_email.py --only-news

    # 仅发送 AI 模型发布
    python run_feishu_email.py --only-ai
"""

import argparse
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from dotenv import load_dotenv

# 加载 .env
env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
if os.path.exists(env_path):
    load_dotenv(env_path)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import LOG_CONFIG, TODAY, SMTP_CONFIG
from src.collector.cctv_subtitle_collector import CCTVSubtitleCollector
from src.collector.ai_release_collector import AIReleaseCollectorFactory
from src.reporter.feishu_report_generator import FeishuReportGenerator
from src.reporter.feishu_block_renderer import FeishuBlockRenderer
from src.notifier.email_sender import EmailSender


def setup_logging():
    """配置日志。"""
    log_dir = LOG_CONFIG["dir"]
    os.makedirs(log_dir, exist_ok=True)
    log_level = getattr(logging, LOG_CONFIG["level"].upper(), logging.INFO)

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler(sys.stdout)
    console.setLevel(log_level)
    console.setFormatter(formatter)
    root_logger.addHandler(console)

    file_handler = RotatingFileHandler(
        os.path.join(log_dir, "feishu_email.log"),
        maxBytes=LOG_CONFIG["max_bytes"],
        backupCount=LOG_CONFIG["backup_count"],
        encoding="utf-8",
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)


def parse_args():
    parser = argparse.ArgumentParser(description="飞书文档格式邮件发送")
    parser.add_argument("--dry-run", action="store_true", help="调试模式：不发送邮件，只生成 HTML")
    parser.add_argument("--only-news", action="store_true", help="仅发送新闻联播")
    parser.add_argument("--only-ai", action="store_true", help="仅发送 AI 模型发布")
    return parser.parse_args()


def main():
    args = parse_args()
    setup_logging()
    logger = logging.getLogger("main.feishu_email")

    logger.info("─" * 50)
    logger.info("  飞书文档格式邮件发送任务")
    logger.info("  日期: %s", TODAY)
    logger.info("  模式: %s", "调试模式" if args.dry_run else "正常执行")
    logger.info("─" * 50)

    generator = FeishuReportGenerator()
    renderer = FeishuBlockRenderer()

    news_blocks = []
    ai_blocks = []
    news_meta = {}
    ai_meta = {}

    # ── 阶段 1：采集新闻联播 ──────────
    if not args.only_ai:
        logger.info("[阶段 1/2] 采集新闻联播文字版...")
        try:
            broadcast = CCTVSubtitleCollector().collect()
            if broadcast and broadcast.get("content"):
                logger.info("→ 新闻联播采集成功: %s, 正文 %d 字",
                            broadcast.get("date"), len(broadcast["content"]))
                news_blocks = generator._build_news_blocks(broadcast)
                news_meta = {
                    "date": broadcast.get("date"),
                    "title": broadcast.get("title"),
                    "items_count": len(broadcast.get("items", [])),
                }
                logger.info("→ 已构建 %d 个 blocks", len(news_blocks))
            else:
                logger.warning("新闻联播内容为空")
        except Exception as e:
            logger.exception("新闻联播处理异常: %s", str(e))

    # ── 阶段 2：采集 AI 模型发布 ──────────
    if not args.only_news:
        logger.info("[阶段 2/2] 采集 AI 模型发布动态...")
        try:
            raw_results = AIReleaseCollectorFactory.collect_all()
            articles = []
            for source_articles in raw_results.values():
                articles.extend(source_articles)
            articles.sort(key=lambda x: x.get("date", ""), reverse=True)

            logger.info("→ AI 模型发布动态共 %d 条", len(articles))
            if articles:
                ai_blocks = generator._build_ai_release_blocks(articles)
                ai_meta = {
                    "articles_count": len(articles),
                    "sources": {k: len(v) for k, v in raw_results.items()},
                }
                logger.info("→ 已构建 %d 个 blocks", len(ai_blocks))
        except Exception as e:
            logger.exception("AI 模型发布处理异常: %s", str(e))

    if not news_blocks and not ai_blocks:
        logger.error("无内容可发送")
        sys.exit(1)

    # ── 阶段 3：渲染 HTML ──────────
    logger.info("渲染飞书文档格式 HTML...")
    html_body = renderer.render(news_blocks, ai_blocks, news_meta, ai_meta)
    logger.info("HTML 渲染完成，长度 %d 字符", len(html_body))

    # 保存 HTML 副本
    data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(data_dir, exist_ok=True)
    html_path = os.path.join(data_dir, f"feishu_style_{TODAY}.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_body)
    logger.info("HTML 副本已保存至: %s", html_path)

    if args.dry_run:
        logger.info("调试模式：跳过邮件发送")
        print(f"\nHTML 已保存至: {html_path}")
        sys.exit(0)

    # ── 阶段 4：发送邮件 ──────────
    logger.info("发送邮件...")
    sender = EmailSender()
    subject = f"【飞书文档格式】今日快讯 · {TODAY}"

    success = sender.send(
        html_body=html_body,
        subject=subject,
    )

    if success:
        logger.info("邮件发送成功！")
        print(f"\n✅ 邮件发送成功！主题: {subject}")
        print(f"   收件人: {', '.join(SMTP_CONFIG.get('receivers') or [])}")
        print(f"   HTML 副本: {html_path}")
        sys.exit(0)
    else:
        logger.error("邮件发送失败")
        print(f"\n❌ 邮件发送失败，请查看日志")
        print(f"   HTML 副本: {html_path}")
        sys.exit(1)


if __name__ == "__main__":
    main()
