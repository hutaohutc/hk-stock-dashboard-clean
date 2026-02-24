#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
港股通专业监控 Dashboard - 增强版本 (异步启动)
- 支持港股通和非港股通股票对比
- 提供两个柱状图数据：港股通前10 vs 非港股通前10
- 完整的错误处理和缓存机制
- 异步数据更新，确保服务器快速启动
"""

import os
import time
import logging
import json
import threading
from datetime import datetime, timedelta
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
import akshare as ak

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 初始化 Flask 应用
app = Flask(__name__)
CORS(app)

# 获取当前文件目录
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(CURRENT_DIR, '..', 'frontend')
CACHE_FILE = os.path.join(CURRENT_DIR, 'enhanced_data_cache.json')

# 全局缓存
GLOBAL_CACHE = {
    'stocks': {},
    'stats': {},
    'top_stocks': {},  # 新增：前10股票数据
    'last_update': None
}

# 数据更新锁
data_update_lock = threading.Lock()

def load_cache():
    """加载缓存数据"""
    global GLOBAL_CACHE
    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)
                GLOBAL_CACHE.update(cache_data)
                logger.info("成功加载缓存数据")
    except Exception as e:
        logger.warning(f"加载缓存失败: {e}")

def save_cache():
    """保存缓存数据"""
    try:
        with open(CACHE_FILE, 'w', encoding='utf-8') as f:
            json.dump(GLOBAL_CACHE, f, ensure_ascii=False, indent=2)
        logger.info("成功保存缓存数据")
    except Exception as e:
        logger.error(f"保存缓存失败: {e}")

def format_number(value, decimals=2):
    """格式化数字，保留指定小数位"""
    try:
        return f"{float(value):.{decimals}f}"
    except (ValueError, TypeError):
        return "0.00"

def format_turnover_for_display(turnover_str):
    """将成交额字符串转换为'1,729.6亿'格式"""
    try:
        if turnover_str.endswith('B'):
            # 移除'B'并转换为亿
            value = float(turnover_str[:-1]) * 10  # 1B = 10亿
            return f"{value:,.1f}亿"
        elif turnover_str.endswith('M'):
            # 移除'M'并转换为亿
            value = float(turnover_str[:-1]) / 100  # 100M = 1亿
            return f"{value:,.1f}亿"
        else:
            # 直接处理数字
            value = float(turnover_str) / 100000000  # 转换为亿
            return f"{value:,.1f}亿"
    except (ValueError, TypeError):
        return "0.0亿"

def get_hk_index_data_with_fallback():
    """获取港股指数数据，带后备方案"""
    try:
        logger.info("开始获取港股指数数据...")
        index_df = ak.stock_hk_index_spot_em()
        
        hsi_data = None
        hstech_data = None
        
        for _, row in index_df.iterrows():
            if row['代码'] == 'HSI':
                hsi_data = {
                    'symbol': 'HSI',
                    'name': '恒生指数',
                    'current': format_number(row['最新价'], 2),
                    'change': format_number(row['涨跌额'], 2),
                    'changePercent': format_number(row['涨跌幅'], 1),
                    'open': format_number(row['今开'], 2),
                    'high': format_number(row['最高'], 2),
                    'low': format_number(row['最低'], 2),
                    'prevClose': format_number(row['昨收'], 2),
                    'volume': f"{row['成交量'] / 1000000:.0f}M",
                    'turnover': f"{row['成交额'] / 1000000000:.2f}B",
                    'turnover_display': format_turnover_for_display(f"{row['成交额'] / 1000000000:.2f}B"),
                    'timestamp': datetime.now().isoformat()
                }
                logger.info(f"恒生指数: {hsi_data['current']}, 涨跌幅: {hsi_data['changePercent']}%")
                
            elif row['代码'] == 'HSTECH':
                hstech_data = {
                    'symbol': 'HSTECH',
                    'name': '恒生科技指数',
                    'current': format_number(row['最新价'], 2),
                    'change': format_number(row['涨跌额'], 2),
                    'changePercent': format_number(row['涨跌幅'], 1),
                    'open': format_number(row['今开'], 2),
                    'high': format_number(row['最高'], 2),
                    'low': format_number(row['最低'], 2),
                    'prevClose': format_number(row['昨收'], 2),
                    'volume': f"{row['成交量'] / 1000000:.0f}M",
                    'turnover': f"{row['成交额'] / 1000000000:.2f}B",
                    'turnover_display': format_turnover_for_display(f"{row['成交额'] / 1000000000:.2f}B"),
                    'timestamp': datetime.now().isoformat()
                }
                logger.info(f"恒生科技: {hstech_data['current']}, 涨跌幅: {hstech_data['changePercent']}%")
        
        return hsi_data, hstech_data
        
    except Exception as e:
        logger.error(f"获取港股指数数据失败: {e}")
        # 使用缓存数据或默认数据
        if 'HSI' in GLOBAL_CACHE['stocks']:
            hsi_data = GLOBAL_CACHE['stocks']['HSI']
            hstech_data = GLOBAL_CACHE['stocks']['HSTECH']
            logger.info("使用缓存的指数数据")
        else:
            hsi_data = {
                'symbol': 'HSI',
                'name': '恒生指数', 
                'current': '27081.91',
                'change': '668.56',
                'changePercent': '2.5',
                'open': '26798.97',
                'high': '27156.28',
                'low': '26798.97',
                'prevClose': '26413.35',
                'volume': '9057M',
                'turnover': '172.96B',
                'turnover_display': '1,729.6亿',
                'timestamp': datetime.now().isoformat()
            }
            hstech_data = {
                'symbol': 'HSTECH',
                'name': '恒生科技指数',
                'current': '5385.35',
                'change': '173.85',
                'changePercent': '3.3',
                'open': '5303.50',
                'high': '5420.96',
                'low': '5303.50',
                'prevClose': '5211.50',
                'volume': '1046M',
                'turnover': '46.83B',
                'turnover_display': '468.3亿',
                'timestamp': datetime.now().isoformat()
            }
            logger.info("使用默认指数数据")
        
        return hsi_data, hstech_data

def get_all_hk_stocks():
    """获取所有港股实时数据"""
    try:
        logger.info("开始获取完整港股实时数据...")
        all_hk_stocks = ak.stock_hk_spot_em()
        stock_data = {}
        
        if not all_hk_stocks.empty:
            for _, row in all_hk_stocks.iterrows():
                code = str(row['代码']).zfill(5)
                name = str(row['名称'])
                
                current_price = format_number(row['最新价'], 2)
                prev_close = format_number(row['昨收'], 2)
                change = format_number(row['涨跌额'], 2)
                change_percent = format_number(row['涨跌幅'], 1)
                
                # 计算成交额（假设成交量*均价）
                try:
                    volume = float(row['成交量'])
                    avg_price = (float(row['最高']) + float(row['最低'])) / 2
                    turnover_value = volume * avg_price
                    turnover_billion = turnover_value / 1000000000  # 转换为十亿
                    turnover_str = f"{turnover_billion:.2f}B"
                except:
                    turnover_str = "0.00B"
                
                stock_data[code] = {
                    'symbol': code,
                    'name': name,
                    'current': current_price,
                    'change': change,
                    'changePercent': change_percent,
                    'open': format_number(row['今开'], 2),
                    'high': format_number(row['最高'], 2),
                    'low': format_number(row['最低'], 2),
                    'prevClose': prev_close,
                    'volume': f"{row['成交量'] / 1000000:.0f}M",
                    'turnover': turnover_str,
                    'turnover_display': format_turnover_for_display(turnover_str),
                    'timestamp': datetime.now().isoformat(),
                    'is_hk_connect': False  # 默认是非港股通
                }
        
        logger.info(f"成功获取 {len(stock_data)} 只完整港股数据")
        return stock_data
        
    except Exception as e:
        logger.error(f"获取完整港股数据失败: {e}")
        return {}

def get_hk_connect_stocks():
    """获取港股通成分股"""
    try:
        logger.info("开始获取港股通成分股数据...")
        hkt_stocks = ak.stock_hk_ggt_components_em()
        hk_connect_codes = set()
        stock_data = {}
        
        if not hkt_stocks.empty:
            for _, row in hkt_stocks.iterrows():
                code = str(row['代码']).zfill(5)
                name = str(row['名称'])
                hk_connect_codes.add(code)
                
                current_price = format_number(row['最新价'], 2)
                prev_close = format_number(row['昨收'], 2)
                change = format_number(row['涨跌额'], 2)
                change_percent = format_number(row['涨跌幅'], 1)
                
                stock_data[code] = {
                    'symbol': code,
                    'name': name,
                    'current': current_price,
                    'change': change,
                    'changePercent': change_percent,
                    'open': format_number(row['今开'], 2),
                    'high': format_number(row['最高'], 2),
                    'low': format_number(row['最低'], 2),
                    'prevClose': prev_close,
                    'volume': f"{row['成交量'] / 1000000:.0f}M",
                    'turnover': f"{row['成交额'] / 1000000000:.2f}B",
                    'turnover_display': format_turnover_for_display(f"{row['成交额'] / 1000000000:.2f}B"),
                    'timestamp': datetime.now().isoformat(),
                    'is_hk_connect': True
                }
        
        logger.info(f"成功获取 {len(stock_data)} 只港股通股票")
        return stock_data, hk_connect_codes
        
    except Exception as e:
        logger.error(f"获取港股通数据失败: {e}")
        return {}, set()

def get_top_10_stocks(all_stocks, hk_connect_codes):
    """获取港股通和非港股通前10股票"""
    try:
        # 分离港股通和非港股通股票
        hk_connect_stocks = {}
        non_hk_connect_stocks = {}
        
        for code, stock in all_stocks.items():
            if code in hk_connect_codes:
                hk_connect_stocks[code] = stock
            else:
                non_hk_connect_stocks[code] = stock
        
        # 解析成交额数值用于排序
        def parse_turnover(turnover_str):
            try:
                if turnover_str.endswith('B'):
                    return float(turnover_str[:-1])
                elif turnover_str.endswith('M'):
                    return float(turnover_str[:-1]) / 1000
                else:
                    return 0.0
            except:
                return 0.0
        
        # 按成交额排序，取前10
        hk_connect_list = sorted(hk_connect_stocks.values(), 
                               key=lambda x: parse_turnover(x['turnover']), 
                               reverse=True)[:10]
        
        non_hk_connect_list = sorted(non_hk_connect_stocks.values(), 
                                   key=lambda x: parse_turnover(x['turnover']), 
                                   reverse=True)[:10]
        
        # 转换为图表需要的格式
        hk_connect_chart_data = {
            'names': [stock['name'] for stock in hk_connect_list],
            'values': [parse_turnover(stock['turnover']) for stock in hk_connect_list]
        }
        
        non_hk_connect_chart_data = {
            'names': [stock['name'] for stock in non_hk_connect_list],
            'values': [parse_turnover(stock['turnover']) for stock in non_hk_connect_list]
        }
        
        logger.info(f"港股通前10: {len(hk_connect_list)} 只")
        logger.info(f"非港股通前10: {len(non_hk_connect_list)} 只")
        
        return hk_connect_chart_data, non_hk_connect_chart_data
        
    except Exception as e:
        logger.error(f"获取前10股票失败: {e}")
        return {'names': [], 'values': []}, {'names': [], 'values': []}

def update_data_background():
    """后台更新数据的函数"""
    with data_update_lock:
        try:
            logger.info("开始后台数据更新...")
            # 获取指数数据
            hsi_data, hstech_data = get_hk_index_data_with_fallback()
            
            # 获取完整港股数据
            all_stocks = get_all_hk_stocks()
            
            # 获取港股通数据
            hk_connect_stocks, hk_connect_codes = get_hk_connect_stocks()
            
            # 更新完整股票数据中的港股通标记
            for code in hk_connect_codes:
                if code in all_stocks:
                    all_stocks[code]['is_hk_connect'] = True
            
            # 合并指数和股票数据
            all_data = {
                'HSI': hsi_data,
                'HSTECH': hstech_data,
                **all_stocks
            }
            
            # 计算统计数据
            rising_count = 0
            falling_count = 0
            total_count = len([s for s in all_stocks.values() if s.get('is_hk_connect', False)])
            
            for stock in all_stocks.values():
                if stock.get('is_hk_connect', False):
                    try:
                        change_percent = float(stock['changePercent'])
                        if change_percent > 0:
                            rising_count += 1
                        elif change_percent < 0:
                            falling_count += 1
                    except (ValueError, TypeError):
                        pass
            
            stats_data = {
                'risingCount': rising_count,
                'fallingCount': falling_count,
                'totalCount': total_count
            }
            
            # 获取前10股票数据
            hk_connect_top10, non_hk_connect_top10 = get_top_10_stocks(all_stocks, hk_connect_codes)
            
            top_stocks_data = {
                'hk_connect': hk_connect_top10,
                'non_hk_connect': non_hk_connect_top10
            }
            
            # 更新全局缓存
            GLOBAL_CACHE['stocks'] = all_data
            GLOBAL_CACHE['stats'] = stats_data
            GLOBAL_CACHE['top_stocks'] = top_stocks_data
            GLOBAL_CACHE['last_update'] = datetime.now().isoformat()
            
            # 保存到文件
            save_cache()
            
            logger.info(f"后台数据更新完成: {total_count} 只港股通股票")
            
        except Exception as e:
            logger.error(f"后台数据更新失败: {e}")

@app.route('/api/stocks', methods=['GET'])
def get_all_stocks():
    """获取所有股票和指数数据"""
    try:
        # 如果缓存为空或超过5分钟，尝试更新数据
        if not GLOBAL_CACHE['stocks'] or \
           (datetime.fromisoformat(GLOBAL_CACHE['last_update']) < datetime.now() - timedelta(minutes=5)):
            # 在后台线程中更新数据
            update_thread = threading.Thread(target=update_data_background)
            update_thread.daemon = True
            update_thread.start()
        
        return jsonify({
            'success': True,
            'data': GLOBAL_CACHE['stocks'],
            'timestamp': GLOBAL_CACHE['last_update']
        })
    except Exception as e:
        logger.error(f"获取股票数据失败: {e}")
        # 返回缓存数据
        return jsonify({
            'success': True,
            'data': GLOBAL_CACHE['stocks'],
            'timestamp': GLOBAL_CACHE['last_update']
        })

@app.route('/api/hkconnect/stats', methods=['GET'])
def get_hkconnect_stats():
    """获取港股通统计"""
    try:
        # 如果缓存为空或超过5分钟，尝试更新数据
        if not GLOBAL_CACHE['stocks'] or \
           (datetime.fromisoformat(GLOBAL_CACHE['last_update']) < datetime.now() - timedelta(minutes=5)):
            # 在后台线程中更新数据
            update_thread = threading.Thread(target=update_data_background)
            update_thread.daemon = True
            update_thread.start()
        
        return jsonify({
            'success': True,
            'risingCount': GLOBAL_CACHE['stats']['risingCount'],
            'fallingCount': GLOBAL_CACHE['stats']['fallingCount'],
            'totalCount': GLOBAL_CACHE['stats']['totalCount'],
            'timestamp': GLOBAL_CACHE['last_update']
        })
    except Exception as e:
        logger.error(f"获取统计失败: {e}")
        # 返回缓存数据
        return jsonify({
            'success': True,
            'risingCount': GLOBAL_CACHE['stats']['risingCount'],
            'fallingCount': GLOBAL_CACHE['stats']['fallingCount'],
            'totalCount': GLOBAL_CACHE['stats']['totalCount'],
            'timestamp': GLOBAL_CACHE['last_update']
        })

@app.route('/api/top-stocks', methods=['GET'])
def get_top_stocks():
    """获取前10股票数据"""
    try:
        # 如果缓存为空或超过5分钟，尝试更新数据
        if not GLOBAL_CACHE['top_stocks'] or \
           (datetime.fromisoformat(GLOBAL_CACHE['last_update']) < datetime.now() - timedelta(minutes=5)):
            # 在后台线程中更新数据
            update_thread = threading.Thread(target=update_data_background)
            update_thread.daemon = True
            update_thread.start()
        
        return jsonify({
            'success': True,
            'data': GLOBAL_CACHE['top_stocks'],
            'timestamp': GLOBAL_CACHE['last_update']
        })
    except Exception as e:
        logger.error(f"获取前10股票失败: {e}")
        # 返回缓存数据
        return jsonify({
            'success': True,
            'data': GLOBAL_CACHE['top_stocks'],
            'timestamp': GLOBAL_CACHE['last_update']
        })

@app.route('/', methods=['GET'])
@app.route('/<path:filename>', methods=['GET'])
def serve_frontend(filename='index.html'):
    """提供前端页面"""
    try:
        if filename == 'index.html':
            filename = 'final-nan-fix.html'
        return send_from_directory(FRONTEND_DIR, filename)
    except Exception as e:
        logger.error(f"前端文件读取失败: {e}")
        return "前端页面加载失败", 500

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 3000))
    logger.info(f"🚀 港股监控服务已启动 - 增强版本 (异步)")
    logger.info(f"📊 访问地址：http://localhost:{port}")
    
    # 加载缓存（如果有）
    load_cache()
    
    # 启动Flask服务器（立即启动，不等待数据获取）
    app.run(host='0.0.0.0', port=port, debug=False)