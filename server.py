"""
暖暖超市 · 价格查询同步服务器
============================
使用方法：
  1. 确保本文件和 暖暖超市价格查询.html 在同一目录
  2. 双击运行本文件，或终端执行: python server.py
  3. 终端会显示访问地址，手机和电脑在同一 WiFi 下即可同步使用

数据保存在 products_data.json 文件中。
"""

import http.server
import json
import os
import sys
import socket
import webbrowser
from urllib.parse import urlparse

PORT = 8080

# 数据文件路径（放在服务器脚本同目录）
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, 'products_data.json')
HTML_FILE = os.path.join(BASE_DIR, '暖暖超市价格查询.html')


# ===== 数据读写 =====

def load_products():
    """从 JSON 文件加载所有商品"""
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except (json.JSONDecodeError, IOError):
            pass
    return {}


def save_products(products):
    """保存所有商品到 JSON 文件"""
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(products, f, ensure_ascii=False, indent=2)


# ===== HTTP 请求处理器 =====

class ProductHandler(http.server.SimpleHTTPRequestHandler):
    """支持静态文件服务 + REST API 的请求处理器"""

    # 禁用日志缓冲
    def log_message(self, format, *args):
        sys.stderr.write(f"[暖暖超市] {args[0]} {args[1]} {args[2]}\n")

    def _send_json(self, data, status=200):
        """发送 JSON 响应"""
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS, DELETE')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def _read_body(self):
        """读取请求体并解析 JSON"""
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length > 0:
            body = self.rfile.read(content_length)
            return json.loads(body) if body else {}
        return {}

    def do_OPTIONS(self):
        """处理 CORS 预检请求"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS, DELETE')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        """处理 GET 请求"""
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/api/products':
            # 返回所有商品
            products = load_products()
            self._send_json(products)

        elif path == '/api/health':
            # 健康检查
            self._send_json({'status': 'ok', 'products': len(load_products())})

        else:
            # 静态文件服务
            super().do_GET()

    def do_POST(self):
        """处理 POST 请求"""
        parsed = urlparse(self.path)
        path = parsed.path

        try:
            data = self._read_body()
        except (json.JSONDecodeError, ValueError):
            self._send_json({'success': False, 'error': '无效的 JSON 数据'}, 400)
            return

        products = load_products()

        if path == '/api/products/add':
            name = data.get('name', '')
            item = data.get('item', {})
            if not name or not item:
                self._send_json({'success': False, 'error': '缺少商品名称或数据'}, 400)
                return
            if name in products:
                self._send_json({'success': False, 'error': f'「{name}」已存在'}, 409)
                return
            products[name] = item
            save_products(products)
            self._send_json({'success': True})

        elif path == '/api/products/modify':
            name = data.get('name', '')
            item = data.get('item', {})
            if not name or not item:
                self._send_json({'success': False, 'error': '缺少商品名称或数据'}, 400)
                return
            if name not in products:
                self._send_json({'success': False, 'error': f'「{name}」不存在'}, 404)
                return
            products[name] = item
            save_products(products)
            self._send_json({'success': True})

        elif path == '/api/products/delete':
            name = data.get('name', '')
            if not name:
                self._send_json({'success': False, 'error': '缺少商品名称'}, 400)
                return
            if name not in products:
                self._send_json({'success': False, 'error': f'「{name}」不存在'}, 404)
                return
            del products[name]
            save_products(products)
            self._send_json({'success': True})

        elif path == '/api/products/sync':
            # 全覆盖同步
            new_products = data.get('products', {})
            if not isinstance(new_products, dict):
                self._send_json({'success': False, 'error': '数据格式错误'}, 400)
                return
            save_products(new_products)
            self._send_json({'success': True, 'count': len(new_products)})

        else:
            self._send_json({'success': False, 'error': '未知接口'}, 404)


# ===== 获取本机局域网 IP =====

def get_local_ip():
    """获取本机局域网 IP 地址"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'


# ===== 启动入口 =====

def main():
    # Windows 控制台 UTF-8 支持（解决 emoji 乱码问题）
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')

    # 切换到 HTML 所在目录，确保静态文件能正确服务
    os.chdir(BASE_DIR)

    # 检查 HTML 文件是否存在
    if not os.path.exists(HTML_FILE):
        print(f"[警告] 未找到 HTML 文件: {HTML_FILE}")
        print("[提示] 请确保 server.py 和 HTML 文件在同一目录下")
        print()

    # 获取本机 IP
    local_ip = get_local_ip()

    # 创建服务器
    server = http.server.HTTPServer(('0.0.0.0', PORT), ProductHandler)

    print('=' * 56)
    print('  🏪 暖暖超市 · 价格查询同步服务器')
    print('=' * 56)
    print()
    print(f'  📍 本机访问:  http://localhost:{PORT}')
    print(f'  📱 手机访问:  http://{local_ip}:{PORT}')
    print()
    print('  ✅ 请确保手机和电脑连接的是同一个 WiFi')
    print('  ✅ 在手机浏览器输入上面的"手机访问"地址')
    print('  ✅ 按 Ctrl+C 停止服务器')
    print()
    print(f'  📁 数据文件:  {DATA_FILE}')
    print('=' * 56)
    print()

    # 自动打开浏览器
    webbrowser.open(f'http://localhost:{PORT}')

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n[暖暖超市] 服务器已停止')
        server.server_close()


if __name__ == '__main__':
    main()
