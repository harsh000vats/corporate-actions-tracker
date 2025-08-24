
import requests
from bs4 import BeautifulSoup
import pandas as pd
from flask import Flask, render_template, jsonify
from flask_socketio import SocketIO, emit
import threading
import time
from datetime import datetime
import json
import re
import logging
import os

# Initialize Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'fallback-secret-key')
socketio = SocketIO(app, cors_allowed_origins="*")

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CorporateActionsScraper:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        # Sample data for demo - replace with real scraping in production
        self.sample_data = [
            {
                "company_name": "HDFC Bank Ltd",
                "stock_price": "1,642.30",
                "action_type": "Bonus",
                "bonus_ratio": "1:1",
                "ex_date": "26/08/2025",
                "announcement_date": "19/07/2025",
                "scraped_at": datetime.now().isoformat()
            },
            {
                "company_name": "Infosys Ltd",
                "stock_price": "1,466.30",
                "action_type": "Dividend",
                "dividend_amount": "18.00",
                "ex_date": "26/08/2025",
                "announcement_date": "04/08/2025",
                "scraped_at": datetime.now().isoformat()
            },
            {
                "company_name": "Tata Consultancy Services",
                "stock_price": "3,832.40",
                "action_type": "Dividend",
                "dividend_amount": "25.00",
                "ex_date": "25/08/2025",
                "announcement_date": "26/05/2025",
                "scraped_at": datetime.now().isoformat()
            },
            {
                "company_name": "Reliance Industries",
                "stock_price": "2,937.00",
                "action_type": "Dividend",
                "dividend_amount": "18.25",
                "ex_date": "25/08/2025",
                "announcement_date": "12/08/2025",
                "scraped_at": datetime.now().isoformat()
            },
            {
                "company_name": "Asian Paints Ltd",
                "stock_price": "2,813.80",
                "action_type": "Dividend",
                "dividend_amount": "22.50",
                "ex_date": "26/08/2025",
                "announcement_date": "15/07/2025",
                "scraped_at": datetime.now().isoformat()
            },
            {
                "company_name": "Wipro Ltd",
                "stock_price": "444.25",
                "action_type": "Dividend",
                "dividend_amount": "16.00",
                "ex_date": "26/08/2025",
                "announcement_date": "18/08/2025",
                "scraped_at": datetime.now().isoformat()
            },
            {
                "company_name": "Bajaj Finance Ltd",
                "stock_price": "7,257.50",
                "action_type": "Split",
                "split_ratio": "1:5",
                "ex_date": "30/08/2025",
                "announcement_date": "20/07/2025",
                "scraped_at": datetime.now().isoformat()
            }
        ]

    def scrape_moneycontrol(self):
        """Scrape real data from Moneycontrol - with fallback to sample data"""
        try:
            url = "https://www.moneycontrol.com/markets/corporate-action/"
            response = requests.get(url, headers=self.headers, timeout=15)
            soup = BeautifulSoup(response.content, 'html.parser')

            actions = []
            # Simple parsing - look for corporate action entries
            entries = soup.find_all(['div', 'tr'], string=re.compile(r'(dividend|bonus|split)', re.I))

            for entry in entries[:5]:  # Limit to avoid timeout
                try:
                    text = entry.get_text(' ', strip=True)
                    if len(text) > 20:
                        # Extract company name
                        company_match = re.search(r'([A-Za-z\s&]+(?:Ltd|Limited|Bank|Finance|Industries))', text)
                        company = company_match.group(1) if company_match else "Unknown Company"

                        # Determine action type
                        action_type = "Dividend"
                        if "bonus" in text.lower():
                            action_type = "Bonus"
                        elif "split" in text.lower():
                            action_type = "Split"

                        actions.append({
                            'company_name': company.strip(),
                            'stock_price': "N/A",
                            'action_type': action_type,
                            'ex_date': "TBA",
                            'announcement_date': "TBA",
                            'scraped_at': datetime.now().isoformat()
                        })
                except:
                    continue

            if actions:
                logger.info(f"Scraped {len(actions)} real actions from Moneycontrol")
                return actions
            else:
                raise Exception("No real data found")

        except Exception as e:
            logger.warning(f"Scraping failed: {e}, using sample data")
            return self.sample_data

    def get_all_corporate_actions(self):
        """Get all corporate actions - try real scraping first, fallback to sample"""
        return self.scrape_moneycontrol()

# Global variables
scraper = CorporateActionsScraper()
corporate_actions_data = []
connected_clients = 0

def update_data_periodically():
    """Background task to update data every 10 minutes"""
    global corporate_actions_data
    while True:
        try:
            logger.info("Updating corporate actions data...")
            new_data = scraper.get_all_corporate_actions()
            if new_data:
                corporate_actions_data = new_data
                # Emit to all connected clients
                socketio.emit('data_update', {
                    'data': corporate_actions_data,
                    'timestamp': datetime.now().isoformat(),
                    'total_records': len(corporate_actions_data)
                })
                logger.info(f"Updated {len(corporate_actions_data)} corporate actions")
            time.sleep(600)  # 10 minutes
        except Exception as e:
            logger.error(f"Error in periodic update: {e}")
            time.sleep(60)

@app.route('/')
def index():
    """Main page route"""
    return render_template('index.html')

@app.route('/api/corporate-actions')
def api_corporate_actions():
    """API endpoint to get corporate actions data"""
    return jsonify({
        'data': corporate_actions_data,
        'timestamp': datetime.now().isoformat(),
        'total_records': len(corporate_actions_data)
    })

@app.route('/health')
def health_check():
    """Health check endpoint for cloud platforms"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'data_count': len(corporate_actions_data),
        'connected_clients': connected_clients
    })

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    global connected_clients
    connected_clients += 1
    logger.info(f'Client connected. Total clients: {connected_clients}')

    # Send current data to newly connected client
    emit('data_update', {
        'data': corporate_actions_data,
        'timestamp': datetime.now().isoformat(),
        'total_records': len(corporate_actions_data)
    })

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection"""
    global connected_clients
    connected_clients = max(0, connected_clients - 1)
    logger.info(f'Client disconnected. Total clients: {connected_clients}')

@socketio.on('request_update')
def handle_request_update():
    """Handle manual update request"""
    try:
        logger.info("Manual update requested")
        new_data = scraper.get_all_corporate_actions()
        if new_data:
            global corporate_actions_data
            corporate_actions_data = new_data

        emit('data_update', {
            'data': corporate_actions_data,
            'timestamp': datetime.now().isoformat(),
            'total_records': len(corporate_actions_data)
        })
    except Exception as e:
        emit('error', {'message': f'Error updating data: {str(e)}'})

if __name__ == '__main__':
    # Initialize data
    corporate_actions_data = scraper.get_all_corporate_actions()
    logger.info(f"Started with {len(corporate_actions_data)} corporate actions")

    # Start background update thread
    update_thread = threading.Thread(target=update_data_periodically, daemon=True)
    update_thread.start()

    # Get port from environment (required for cloud deployment)
    port = int(os.environ.get('PORT', 5000))

    # Run the app
    socketio.run(app, host='0.0.0.0', port=port, debug=False)
