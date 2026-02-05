#!/usr/bin/env python3
"""
Simple script to run daily checks - use with cron or GitHub Actions
"""
from website_monitor import WebsiteChangeDetector

if __name__ == "__main__":
    print("Running daily website check...")
    detector = WebsiteChangeDetector()
    detector.run_check()
