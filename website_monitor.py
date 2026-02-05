import requests
from bs4 import BeautifulSoup
import hashlib
import json
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import time
import os
from datetime import datetime
import schedule

class WebsiteChangeDetector:
    def __init__(self, config_file="config.json"):
        """Initialize the website change detector"""
        with open(config_file, 'r') as f:
            self.config = json.load(f)
        
        # Create data directory if it doesn't exist
        os.makedirs('data', exist_ok=True)
    
    def get_website_content(self, url):
        """Fetch content from a website"""
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            # Parse HTML and get text content (ignoring scripts/styles)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Get text content
            text = soup.get_text()
            
            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = ' '.join(chunk for chunk in chunks if chunk)
            
            return text[:5000]  # First 5000 chars for efficiency
            
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None
    
    def create_hash(self, content):
        """Create a hash of the content for comparison"""
        return hashlib.md5(content.encode()).hexdigest()
    
    def check_for_changes(self, website):
        """Check if a website has changed"""
        name = website['name']
        url = website['url']
        
        print(f"Checking {name} ({url})...")
        
        current_content = self.get_website_content(url)
        if not current_content:
            return None
        
        current_hash = self.create_hash(current_content)
        
        # File to store previous hash
        hash_file = f"data/{name.replace(' ', '_')}_hash.txt"
        
        # Check if we have a previous hash
        if os.path.exists(hash_file):
            with open(hash_file, 'r') as f:
                previous_hash = f.read().strip()
            
            if previous_hash != current_hash:
                print(f"CHANGE DETECTED on {name}!")
                
                # Save new hash
                with open(hash_file, 'w') as f:
                    f.write(current_hash)
                
                # Save snapshot
                snapshot_file = f"data/{name.replace(' ', '_')}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                with open(snapshot_file, 'w', encoding='utf-8') as f:
                    f.write(f"URL: {url}\n")
                    f.write(f"Check time: {datetime.now()}\n")
                    f.write(f"Content sample:\n{current_content[:1000]}\n")
                
                return {
                    'name': name,
                    'url': url,
                    'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                    'snapshot_file': snapshot_file
                }
            else:
                print(f"No changes detected on {name}")
        else:
            # First time checking - save initial hash
            print(f"First check for {name}. Saving baseline...")
            with open(hash_file, 'w') as f:
                f.write(current_hash)
            
            # Save initial snapshot
            snapshot_file = f"data/{name.replace(' ', '_')}_initial.txt"
            with open(snapshot_file, 'w', encoding='utf-8') as f:
                f.write(f"URL: {url}\n")
                f.write(f"Initial check: {datetime.now()}\n")
                f.write(f"Content sample:\n{current_content[:1000]}\n")
        
        return None
    
    def send_email_alert(self, change_info):
        """Send email notification about change"""
        try:
            smtp_config = self.config['smtp_settings']
            
            msg = MIMEMultipart()
            msg['From'] = smtp_config['sender_email']
            msg['To'] = change_info.get('notification_email', smtp_config['sender_email'])
            msg['Subject'] = f"🚨 Website Change Detected: {change_info['name']}"
            
            body = f"""
            ⚠️ CHANGE DETECTED!
            
            Website: {change_info['name']}
            URL: {change_info['url']}
            Time: {change_info['time']}
            
            The website content has changed since the last check.
            
            A snapshot has been saved to: {change_info.get('snapshot_file', 'data/')}
            
            Check the repository data folder for details.
            """
            
            msg.attach(MIMEText(body, 'plain'))
            
            with smtplib.SMTP(smtp_config['server'], smtp_config['port']) as server:
                server.starttls()
                server.login(smtp_config['sender_email'], smtp_config['sender_password'])
                server.send_message(msg)
            
            print(f"Email alert sent for {change_info['name']}")
            
        except Exception as e:
            print(f"Failed to send email: {e}")
    
    def run_check(self):
        """Run a single check of all websites"""
        print(f"\n{'='*50}")
        print(f"Running website check at {datetime.now()}")
        print(f"{'='*50}")
        
        for website in self.config['websites_to_monitor']:
            change = self.check_for_changes(website)
            if change:
                self.send_email_alert(change)
        
        print(f"\nCheck completed at {datetime.now()}")
    
    def run_scheduled(self):
        """Run checks on a schedule"""
        print("Starting scheduled website monitoring...")
        
        # Schedule checks based on intervals
        for website in self.config['websites_to_monitor']:
            interval = website.get('check_interval_hours', 6)
            schedule.every(interval).hours.do(lambda w=website: self.check_and_notify(w))
            print(f"Scheduled {website['name']} every {interval} hours")
        
        # Run immediately on start
        self.run_check()
        
        # Keep running
        while True:
            schedule.run_pending()
            time.sleep(60)  # Check every minute
    
    def check_and_notify(self, website):
        """Wrapper function for scheduled checks"""
        change = self.check_for_changes(website)
        if change:
            self.send_email_alert(change)

def main():
    """Main function"""
    print("🌐 Website Change Detector")
    print("=" * 30)
    
    detector = WebsiteChangeDetector()
    
    # Ask user what they want to do
    print("\nOptions:")
    print("1. Run a single check now")
    print("2. Run continuously on schedule")
    print("3. Test email notification")
    
    choice = input("\nEnter choice (1, 2, or 3): ").strip()
    
    if choice == "1":
        detector.run_check()
    elif choice == "2":
        detector.run_scheduled()
    elif choice == "3":
        # Test email
        test_change = {
            'name': 'Test Website',
            'url': 'https://example.com',
            'time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'notification_email': detector.config['websites_to_monitor'][0].get('notification_email')
        }
        detector.send_email_alert(test_change)
    else:
        print("Invalid choice. Running single check...")
        detector.run_check()

if __name__ == "__main__":
    main()
