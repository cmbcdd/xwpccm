
import os
import sys

# 【关键修复】强制把当前脚本所在的目录加入系统路径
# 这样 Python 就能立刻找到同级的 'src' 文件夹了
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# 现在可以正常导入了
from src.config import LOG_CONFIG, TODAY, SMTP_CONFIG
from src.collector.cctv_news_collector import CCTVNewsCollector
from src.collector.ai_release_collector import AIReleaseCollector
from src.reporter.feishu_page_generator import FeishuPageGenerator
from src.reporter.feishu_block_renderer import FeishuBlockRenderer
from src.notifier.email_sender import EmailSender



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

# --- 路径修复核心代码开始 ---
# 这行代码的作用是：强制将当前脚本所在的目录添加到 Python 的模块搜索路径的最前面。
# 这是解决 GitHub Actions 找不到 'src' 模块的关键。
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# --- 路径修复核心代码结束 ---

# 现在可以安全地导入你自己的模块了
from src.config import LOG_CONFIG, TODAY, SMTP_CONFIG
from src.collector.cctv_subtitle_collector import CCTVSubtitleCollector
from src.collector.ai_release_collector import AIReleaseCollectorFactory
from src.reporter.feishu_report_generator import FeishuReportGenerator
from src.reporter.feishu_block_renderer import FeishuBlockRenderer
from src.notifier.email_sender import EmailSender
