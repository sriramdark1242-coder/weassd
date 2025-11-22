from flask import Flask, render_template, request, jsonify, send_file, session
import subprocess
import threading
import os
import psutil
import time
import json
import sqlite3
from datetime import datetime
import zipfile
import shutil
from werkzeug.utils import secure_filename
import logging

app = Flask(__name__)
app.secret_key = 'your-secret-key-here'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024  # 100MB max file size

# Ensure all directories exist
def setup_directories():
    directories = ['templates', 'uploads', 'database', 'backups']
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"✅ Created directory: {directory}")

setup_directories()

class AdvancedBotManager:
    def __init__(self):
        self.process = None
        self.logs = []
        self.performance_data = []
        self.setup_database()
    
    def setup_database(self):
        conn = sqlite3.connect('database/bot_manager.db')
        cursor = conn.cursor()
        
        # Create tables
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS bot_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                level TEXT,
                message TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS file_manager (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT,
                filepath TEXT,
                size INTEGER,
                upload_date DATETIME DEFAULT CURRENT_TIMESTAMP,
                file_type TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS performance_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                cpu_percent REAL,
                memory_percent REAL,
                disk_percent REAL,
                network_sent INTEGER,
                network_recv INTEGER
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def start_bot(self):
        try:
            if self.process and self.process.poll() is None:
                return False, "Bot is already running"
            
            if not os.path.exists("app.py"):
                return False, "No app.py found! Upload your bot file first."
            
            # Install requirements
            if os.path.exists("requirements.txt"):
                self.add_log("Installing dependencies...", "info")
                result = subprocess.run(
                    ["pip", "install", "-r", "requirements.txt"], 
                    capture_output=True, 
                    text=True
                )
                if result.returncode == 0:
                    self.add_log("Dependencies installed successfully", "success")
                else:
                    self.add_log("Some dependencies failed to install", "warning")
            
            # Start bot
            self.add_log("Starting Discord bot...", "info")
            self.process = subprocess.Popen(
                ["python", "app.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            # Start monitoring threads
            threading.Thread(target=self.read_logs, daemon=True).start()
            threading.Thread(target=self.monitor_performance, daemon=True).start()
            
            return True, "Bot started successfully!"
        except Exception as e:
            self.add_log(f"Error starting bot: {str(e)}", "error")
            return False, f"Error: {str(e)}"
    
    def stop_bot(self):
        try:
            if self.process:
                self.process.terminate()
                self.process.wait(timeout=10)
                self.add_log("Bot stopped gracefully", "info")
                return True, "Bot stopped successfully"
            return False, "No bot process running"
        except Exception as e:
            return False, f"Error: {str(e)}"
    
    def kill_bot(self):
        try:
            if self.process:
                self.process.kill()
                self.add_log("Bot killed forcefully", "warning")
                return True, "Bot killed"
            return False, "No bot process running"
        except Exception as e:
            return False, f"Error: {str(e)}"
    
    def read_logs(self):
        while self.process and self.process.poll() is None:
            try:
                output = self.process.stdout.readline()
                if output:
                    self.add_log(output.strip(), "bot")
            except:
                break
    
    def monitor_performance(self):
        while self.process and self.process.poll() is None:
            try:
                cpu = psutil.cpu_percent()
                memory = psutil.virtual_memory().percent
                disk = psutil.disk_usage('/').percent
                
                # Store performance data
                self.performance_data.append({
                    'timestamp': datetime.now().isoformat(),
                    'cpu': cpu,
                    'memory': memory,
                    'disk': disk
                })
                
                # Keep only last 100 records
                if len(self.performance_data) > 100:
                    self.performance_data.pop(0)
                
                time.sleep(2)
            except:
                break
    
    def add_log(self, message, level="info"):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_entry = f"[{timestamp}] [{level.upper()}] {message}"
        self.logs.append(log_entry)
        
        # Store in database
        try:
            conn = sqlite3.connect('database/bot_manager.db')
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO bot_logs (level, message) VALUES (?, ?)",
                (level, message)
            )
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Database error: {e}")
        
        # Keep only last 200 logs in memory
        if len(self.logs) > 200:
            self.logs.pop(0)
    
    def get_file_list(self, path="."):
        files = []
        try:
            for item in os.listdir(path):
                item_path = os.path.join(path, item)
                stat = os.stat(item_path)
                files.append({
                    'name': item,
                    'path': item_path,
                    'size': stat.st_size,
                    'modified': datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    'is_dir': os.path.isdir(item_path)
                })
        except Exception as e:
            self.add_log(f"Error reading directory: {str(e)}", "error")
        return files

bot_manager = AdvancedBotManager()

def create_templates():
    """Create all HTML templates for the control panel"""
    print("🛠️ Creating templates...")
    
    # Ensure templates directory exists
    os.makedirs('templates', exist_ok=True)
    
    # Main dashboard template
    dashboard_html = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Advanced Bot Panel - Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        :root {
            --primary: #4361ee;
            --secondary: #3f37c9;
            --success: #4cc9f0;
            --danger: #f72585;
            --warning: #f8961e;
            --dark: #1a1a2e;
            --light: #f8f9fa;
        }
        
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            min-height: 100vh;
        }
        
        .sidebar {
            width: 250px;
            background: rgba(255, 255, 255, 0.1);
            backdrop-filter: blur(10px);
            height: 100vh;
            position: fixed;
            left: 0;
            top: 0;
            padding: 20px;
            border-right: 1px solid rgba(255, 255, 255, 0.2);
        }
        
        .logo {
            text-align: center;
            margin-bottom: 30px;
            font-size: 24px;
            font-weight: bold;
        }
        
        .nav-links {
            list-style: none;
        }
        
        .nav-links li {
            margin-bottom: 10px;
        }
        
        .nav-links a {
            color: white;
            text-decoration: none;
            padding: 12px 15px;
            border-radius: 8px;
            display: block;
            transition: all 0.3s ease;
        }
        
        .nav-links a:hover, .nav-links a.active {
            background: var(--primary);
            transform: translateX(5px);
        }
        
        .main-content {
            margin-left: 250px;
            padding: 20px;
        }
        
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 30px;
            background: rgba(255, 255, 255, 0.1);
            padding: 20px;
            border-radius: 15px;
            backdrop-filter: blur(10px);
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        
        .stat-card {
            background: rgba(255, 255, 255, 0.1);
            padding: 25px;
            border-radius: 15px;
            backdrop-filter: blur(10px);
            text-align: center;
            transition: transform 0.3s ease;
        }
        
        .stat-card:hover {
            transform: translateY(-5px);
        }
        
        .stat-value {
            font-size: 2em;
            font-weight: bold;
            margin: 10px 0;
        }
        
        .controls {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
            gap: 15px;
            margin: 20px 0;
        }
        
        .btn {
            padding: 15px;
            border: none;
            border-radius: 10px;
            cursor: pointer;
            font-size: 16px;
            font-weight: bold;
            transition: all 0.3s ease;
            color: white;
        }
        
        .btn-start { background: #28a745; }
        .btn-stop { background: #dc3545; }
        .btn-kill { background: #ffc107; }
        .btn-restart { background: #17a2b8; }
        .btn-upload { background: #6f42c1; }
        .btn-backup { background: #20c997; }
        
        .btn:hover {
            opacity: 0.9;
            transform: scale(1.05);
        }
        
        .log-container {
            background: #1e1e1e;
            color: #00ff00;
            padding: 20px;
            border-radius: 10px;
            font-family: 'Courier New', monospace;
            height: 400px;
            overflow-y: auto;
            margin: 20px 0;
        }
        
        .chart-container {
            background: rgba(255, 255, 255, 0.1);
            padding: 20px;
            border-radius: 15px;
            margin: 20px 0;
            backdrop-filter: blur(10px);
        }
        
        .tab-content {
            display: none;
        }
        
        .tab-content.active {
            display: block;
        }
        
        .status-running { color: #28a745; font-weight: bold; }
        .status-stopped { color: #dc3545; font-weight: bold; }
        
        .file-manager {
            background: rgba(255, 255, 255, 0.1);
            padding: 20px;
            border-radius: 15px;
            margin: 20px 0;
        }
        
        .file-item {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 10px;
            background: rgba(255, 255, 255, 0.1);
            margin: 5px 0;
            border-radius: 5px;
        }
        
        .file-actions button {
            margin-left: 5px;
            padding: 5px 10px;
            border: none;
            border-radius: 3px;
            cursor: pointer;
            background: #4361ee;
            color: white;
        }
        
        .file-actions .btn-delete {
            background: #dc3545;
        }
        
        #uploadModal {
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.5);
            z-index: 1000;
        }
        
        .modal-content {
            background: white;
            color: black;
            padding: 30px;
            border-radius: 15px;
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            width: 400px;
        }
    </style>
</head>
<body>
    <!-- Sidebar -->
    <div class="sidebar">
        <div class="logo">🎵 MUSIC007 Panel</div>
        <ul class="nav-links">
            <li><a href="#" class="nav-link active" data-tab="dashboard">📊 Dashboard</a></li>
            <li><a href="#" class="nav-link" data-tab="file-manager">📁 File Manager</a></li>
            <li><a href="#" class="nav-link" data-tab="database">🗃️ Database</a></li>
            <li><a href="#" class="nav-link" data-tab="backups">💾 Backups</a></li>
            <li><a href="#" class="nav-link" data-tab="settings">⚙️ Settings</a></li>
        </ul>
    </div>

    <!-- Main Content -->
    <div class="main-content">
        <!-- Dashboard Tab -->
        <div id="dashboard" class="tab-content active">
            <div class="header">
                <h1>🤖 Advanced Bot Control Panel</h1>
                <div class="bot-status">
                    Status: <span id="bot-status-text" class="status-stopped">OFFLINE</span>
                </div>
            </div>

            <!-- Stats Grid -->
            <div class="stats-grid">
                <div class="stat-card">
                    <h3>CPU Usage</h3>
                    <div class="stat-value" id="cpu-value">0%</div>
                </div>
                <div class="stat-card">
                    <h3>Memory Usage</h3>
                    <div class="stat-value" id="memory-value">0%</div>
                </div>
                <div class="stat-card">
                    <h3>Disk Usage</h3>
                    <div class="stat-value" id="disk-value">0%</div>
                </div>
                <div class="stat-card">
                    <h3>Network</h3>
                    <div class="stat-value" id="network-value">0 MB</div>
                    <div>Upload/Download</div>
                </div>
            </div>

            <!-- Bot Controls -->
            <div class="controls">
                <button class="btn btn-start" onclick="controlBot('start')">▶ Start Bot</button>
                <button class="btn btn-stop" onclick="controlBot('stop')">⏹ Stop Bot</button>
                <button class="btn btn-kill" onclick="controlBot('kill')">🔴 Kill Bot</button>
                <button class="btn btn-restart" onclick="controlBot('restart')">🔄 Restart Bot</button>
                <button class="btn btn-upload" onclick="showUploadModal()">📤 Upload Files</button>
                <button class="btn btn-backup" onclick="createBackup()">💾 Create Backup</button>
            </div>

            <!-- Console Logs -->
            <div class="chart-container">
                <h3>📝 Console Logs</h3>
                <div class="log-container" id="log-container">
                    <div>System initialized. Ready to receive logs...</div>
                </div>
            </div>
        </div>

        <!-- File Manager Tab -->
        <div id="file-manager" class="tab-content">
            <div class="header">
                <h1>📁 File Manager</h1>
                <button class="btn btn-upload" onclick="showUploadModal()">📤 Upload Files</button>
            </div>
            
            <div class="file-manager">
                <h3>Current Files</h3>
                <div id="file-list">
                    <div>Loading files...</div>
                </div>
            </div>
        </div>

        <!-- Database Tab -->
        <div id="database" class="tab-content">
            <div class="header">
                <h1>🗃️ Database Management</h1>
            </div>
            <div class="chart-container">
                <h3>Database Operations</h3>
                <p>Run SQL queries and manage your database</p>
                <textarea id="sql-query" style="width: 100%; height: 100px; margin: 10px 0; padding: 10px; border-radius: 5px; border: 1px solid #ccc;" placeholder="Enter SQL query here..."></textarea>
                <button class="btn" onclick="runQuery()" style="background: #4361ee;">Run Query</button>
                <div id="query-result" style="margin-top: 20px; background: #1e1e1e; padding: 15px; border-radius: 5px; color: white; font-family: monospace;"></div>
            </div>
        </div>

        <!-- Backups Tab -->
        <div id="backups" class="tab-content">
            <div class="header">
                <h1>💾 Backup Management</h1>
            </div>
            <div class="chart-container">
                <h3>System Backups</h3>
                <p>Create and manage system backups</p>
                <button class="btn btn-backup" onclick="createBackup()">Create New Backup</button>
                <div id="backup-list" style="margin-top: 20px;"></div>
            </div>
        </div>

        <!-- Settings Tab -->
        <div id="settings" class="tab-content">
            <div class="header">
                <h1>⚙️ Settings</h1>
            </div>
            <div class="chart-container">
                <h3>Panel Settings</h3>
                <p>Configure your control panel settings</p>
                <div style="background: rgba(255,255,255,0.1); padding: 15px; border-radius: 10px; margin: 10px 0;">
                    <h4>Bot Configuration</h4>
                    <p>Upload your <code>app.py</code> and <code>requirements.txt</code> files to get started.</p>
                </div>
            </div>
        </div>

        <!-- Upload Modal -->
        <div id="uploadModal">
            <div class="modal-content">
                <h3>📤 Upload Files</h3>
                <input type="file" id="fileInput" multiple style="margin: 15px 0; width: 100%; padding: 10px; border: 1px solid #ccc; border-radius: 5px;">
                <div style="display: flex; gap: 10px;">
                    <button class="btn btn-upload" onclick="uploadFiles()" style="flex: 1;">Upload</button>
                    <button class="btn btn-stop" onclick="hideUploadModal()" style="flex: 1;">Cancel</button>
                </div>
            </div>
        </div>
    </div>

    <script>
        // Tab navigation
        document.querySelectorAll('.nav-link').forEach(link => {
            link.addEventListener('click', function(e) {
                e.preventDefault();
                const tabName = this.getAttribute('data-tab');
                
                // Update active tab
                document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
                this.classList.add('active');
                
                // Show correct content
                document.querySelectorAll('.tab-content').forEach(content => {
                    content.classList.remove('active');
                });
                document.getElementById(tabName).classList.add('active');
                
                // Load tab-specific content
                if (tabName === 'file-manager') {
                    loadFileManager();
                }
            });
        });

        // Bot control functions
        async function controlBot(action) {
            const response = await fetch('/api/' + action, {method: 'POST'});
            const result = await response.json();
            alert(result.message);
            updateStatus();
        }

        async function updateStatus() {
            try {
                const response = await fetch('/api/status');
                const data = await response.json();
                
                // Update status
                const statusElement = document.getElementById('bot-status-text');
                statusElement.textContent = data.bot_status.toUpperCase();
                statusElement.className = data.bot_status === 'running' ? 'status-running' : 'status-stopped';
                
                // Update stats
                document.getElementById('cpu-value').textContent = data.cpu.toFixed(1) + '%';
                document.getElementById('memory-value').textContent = data.memory.percent.toFixed(1) + '%';
                document.getElementById('disk-value').textContent = data.disk.percent.toFixed(1) + '%';
                document.getElementById('network-value').textContent = data.network.sent + ' MB';
                
                // Update logs
                const logsResponse = await fetch('/api/logs');
                const logs = await logsResponse.json();
                document.getElementById('log-container').innerHTML = logs.logs.map(log => 
                    '<div>' + log + '</div>'
                ).join('');
                document.getElementById('log-container').scrollTop = document.getElementById('log-container').scrollHeight;
            } catch (error) {
                console.error('Error updating status:', error);
            }
        }

        // File Manager functions
        async function loadFileManager() {
            try {
                const response = await fetch('/api/file-manager');
                const files = await response.json();
                
                const fileList = document.getElementById('file-list');
                if (files.length === 0) {
                    fileList.innerHTML = '<div>No files found. Upload some files to get started.</div>';
                    return;
                }
                
                fileList.innerHTML = files.map(file => `
                    <div class="file-item">
                        <div>
                            <strong>${file.name}</strong>
                            <div style="font-size: 0.8em; color: #ccc;">
                                Size: ${(file.size / 1024).toFixed(2)} KB | 
                                Modified: ${file.modified}
                                ${file.is_dir ? ' (Directory)' : ''}
                            </div>
                        </div>
                        <div class="file-actions">
                            ${!file.is_dir ? `<button onclick="downloadFile('${file.name}')">Download</button>` : ''}
                            <button onclick="deleteFile('${file.name}')" class="btn-delete">Delete</button>
                        </div>
                    </div>
                `).join('');
            } catch (error) {
                console.error('Error loading files:', error);
                document.getElementById('file-list').innerHTML = '<div>Error loading files</div>';
            }
        }

        function showUploadModal() {
            document.getElementById('uploadModal').style.display = 'block';
        }

        function hideUploadModal() {
            document.getElementById('uploadModal').style.display = 'none';
        }

        async function uploadFiles() {
            const fileInput = document.getElementById('fileInput');
            if (fileInput.files.length === 0) {
                alert('Please select files to upload');
                return;
            }
            
            const formData = new FormData();
            for (let file of fileInput.files) {
                formData.append('files', file);
            }
            
            try {
                const response = await fetch('/api/upload', {
                    method: 'POST',
                    body: formData
                });
                
                const result = await response.json();
                alert(result.message);
                hideUploadModal();
                fileInput.value = '';
                updateStatus();
                
                // Reload file manager if active
                if (document.getElementById('file-manager').classList.contains('active')) {
                    loadFileManager();
                }
            } catch (error) {
                alert('Upload failed: ' + error.message);
            }
        }

        async function downloadFile(filename) {
            window.open('/api/file/download?filename=' + encodeURIComponent(filename), '_blank');
        }

        async function deleteFile(filename) {
            if (confirm('Are you sure you want to delete ' + filename + '?')) {
                try {
                    const response = await fetch('/api/file/delete', {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json'
                        },
                        body: JSON.stringify({ filename: filename })
                    });
                    
                    const result = await response.json();
                    alert(result.message);
                    if (document.getElementById('file-manager').classList.contains('active')) {
                        loadFileManager();
                    }
                } catch (error) {
                    alert('Delete failed: ' + error.message);
                }
            }
        }

        async function createBackup() {
            try {
                const response = await fetch('/api/backup/create', {method: 'POST'});
                const result = await response.json();
                alert(result.message);
            } catch (error) {
                alert('Backup failed: ' + error.message);
            }
        }

        async function runQuery() {
            const query = document.getElementById('sql-query').value;
            if (!query.trim()) {
                alert('Please enter a SQL query');
                return;
            }
            
            try {
                const response = await fetch('/api/database/query', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ query: query })
                });
                
                const result = await response.json();
                document.getElementById('query-result').innerHTML = 
                    '<pre>' + JSON.stringify(result, null, 2) + '</pre>';
            } catch (error) {
                alert('Query failed: ' + error.message);
            }
        }

        // Auto-update every 3 seconds
        setInterval(updateStatus, 3000);
        updateStatus();
    </script>
</body>
</html>
'''
    
    try:
        with open('templates/dashboard.html', 'w', encoding='utf-8') as f:
            f.write(dashboard_html)
        print("✅ Created dashboard.html")
    except Exception as e:
        print(f"❌ Error creating dashboard.html: {e}")
    
    # Create index.html
    index_html = '''
<!DOCTYPE html>
<html>
<head>
    <title>Advanced Bot Panel</title>
    <meta http-equiv="refresh" content="0; url=/dashboard">
</head>
<body>
    <p>Redirecting to dashboard...</p>
</body>
</html>
'''
    try:
        with open('templates/index.html', 'w', encoding='utf-8') as f:
            f.write(index_html)
        print("✅ Created index.html")
    except Exception as e:
        print(f"❌ Error creating index.html: {e}")

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/api/file-manager')
def file_manager():
    path = request.args.get('path', '.')
    files = bot_manager.get_file_list(path)
    return jsonify(files)

@app.route('/api/start', methods=['POST'])
def start_bot():
    success, message = bot_manager.start_bot()
    return jsonify({"success": success, "message": message})

@app.route('/api/stop', methods=['POST'])
def stop_bot():
    success, message = bot_manager.stop_bot()
    return jsonify({"success": success, "message": message})

@app.route('/api/kill', methods=['POST'])
def kill_bot():
    success, message = bot_manager.kill_bot()
    return jsonify({"success": success, "message": message})

@app.route('/api/restart', methods=['POST'])
def restart_bot():
    bot_manager.stop_bot()
    time.sleep(2)
    success, message = bot_manager.start_bot()
    return jsonify({"success": success, "message": message})

@app.route('/api/status')
def get_status():
    try:
        cpu = psutil.cpu_percent()
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        network = psutil.net_io_counters()
        
        bot_running = bot_manager.process and bot_manager.process.poll() is None
        
        return jsonify({
            "bot_status": "running" if bot_running else "stopped",
            "cpu": cpu,
            "memory": {
                "used": memory.used // (1024 * 1024),
                "total": memory.total // (1024 * 1024),
                "percent": memory.percent
            },
            "disk": {
                "used": disk.used // (1024 * 1024 * 1024),
                "total": disk.total // (1024 * 1024 * 1024),
                "percent": disk.percent
            },
            "network": {
                "sent": network.bytes_sent // (1024 * 1024),
                "recv": network.bytes_recv // (1024 * 1024)
            }
        })
    except Exception as e:
        return jsonify({"error": str(e)})

@app.route('/api/logs')
def get_logs():
    return jsonify({"logs": bot_manager.logs[-50:]})

@app.route('/api/upload', methods=['POST'])
def upload_files():
    try:
        uploaded_files = request.files.getlist('files')
        
        if not uploaded_files:
            return jsonify({"success": False, "message": "No files selected"})
        
        for file in uploaded_files:
            if file.filename:
                filename = secure_filename(file.filename)
                filepath = os.path.join('.', filename)
                file.save(filepath)
                bot_manager.add_log(f"Uploaded: {filename}", "info")
        
        return jsonify({"success": True, "message": "Files uploaded successfully!"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Upload failed: {str(e)}"})

@app.route('/api/file/delete', methods=['POST'])
def delete_file():
    try:
        data = request.get_json()
        filename = data.get('filename')
        
        if filename and os.path.exists(filename):
            if os.path.isdir(filename):
                shutil.rmtree(filename)
            else:
                os.remove(filename)
            
            bot_manager.add_log(f"Deleted: {filename}", "warning")
            return jsonify({"success": True, "message": "File deleted successfully"})
        else:
            return jsonify({"success": False, "message": "File not found"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Delete failed: {str(e)}"})

@app.route('/api/file/download')
def download_file():
    filename = request.args.get('filename')
    if filename and os.path.exists(filename):
        return send_file(filename, as_attachment=True)
    return jsonify({"success": False, "message": "File not found"})

@app.route('/api/backup/create', methods=['POST'])
def create_backup():
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"backup_{timestamp}.zip"
        backup_path = os.path.join('backups', backup_name)
        
        with zipfile.ZipFile(backup_path, 'w') as zipf:
            for root, dirs, files in os.walk('.'):
                for file in files:
                    if not file.startswith('.') and not file.startswith('__'):
                        file_path = os.path.join(root, file)
                        zipf.write(file_path)
        
        bot_manager.add_log(f"Backup created: {backup_name}", "success")
        return jsonify({"success": True, "message": f"Backup created: {backup_name}"})
    except Exception as e:
        return jsonify({"success": False, "message": f"Backup failed: {str(e)}"})

@app.route('/api/database/query', methods=['POST'])
def database_query():
    try:
        data = request.get_json()
        query = data.get('query', '')
        
        if not query.strip():
            return jsonify({"success": False, "message": "Empty query"})
        
        conn = sqlite3.connect('database/bot_manager.db')
        cursor = conn.cursor()
        
        if query.strip().lower().startswith('select'):
            cursor.execute(query)
            results = cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            conn.close()
            
            return jsonify({
                "success": True,
                "columns": columns,
                "data": results
            })
        else:
            cursor.execute(query)
            conn.commit()
            conn.close()
            
            return jsonify({
                "success": True,
                "message": "Query executed successfully"
            })
    except Exception as e:
        return jsonify({"success": False, "message": f"Query failed: {str(e)}"})

# Run the application
if __name__ == '__main__':
    print("🚀 Starting Advanced Pterodactyl-Style Control Panel...")
    print("📁 Setting up directories...")
    setup_directories()
    create_templates()
    print("✅ All templates created successfully!")
    print("📍 Local: http://localhost:5000")
    print("📊 Features: Dashboard, File Manager, Database, Backups, Settings")
    print("🌐 Upload your bot files and start managing!")
    
    # Get the port from environment variable (for Render.com)
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)