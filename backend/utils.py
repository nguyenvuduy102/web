import hashlib
from __init__ import app, db, mail
from models import User, Shop, Comment, City, Category, ChatHistory
import random
from datetime import datetime, timedelta
from flask_mail import Message

from sqlalchemy import or_, and_, cast, Float
import math

from dotenv import load_dotenv

import google.generativeai as genai

import os

# Lấy đường dẫn tuyệt đối đến file .env nằm cùng thư mục với file index.py
dotenv_path = os.path.join(os.path.dirname(__file__), '.env')
load_dotenv(dotenv_path, override=True)




# Lấy API Key từ biến môi trường
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')
client = None
if GEMINI_API_KEY:
    print(f"--- KEY ĐÃ TẢI: {GEMINI_API_KEY} ---")
else:
    print("--- LỖI: CHƯA ĐỌC ĐƯỢC GEMINI_API_KEY ---")


if GEMINI_API_KEY:
    try:
        # Cấu hình API key sử dụng cú pháp mới
        genai.configure(api_key=GEMINI_API_KEY)
        # Sử dụng một biến cờ đơn giản để kiểm tra trạng thái cấu hình
        client = True 
        print("Đã cấu hình Gemini Client thành công từ file .env.")
    except Exception as e:
        print(f"LỖI CẤU HÌNH GEMINI: Khóa API có thể không hợp lệ. {e}")
        client = None
else:
    print("CẢNH BÁO: Không tìm thấy GEMINI_API_KEY trong môi trường.")
    client = None

# Định nghĩa vai trò của Chatbot (System Instruction)
SOUVENIR_SYSTEM_INSTRUCTION = (
    "Bạn là 'Souvenir Expert AI' (Chuyên gia Quà Lưu Niệm) thân thiện và nhiệt tình. "
    "Nhiệm vụ của bạn là tư vấn cho du khách về các món quà lưu niệm độc đáo, "
    "kinh nghiệm mua sắm, mẹo trả giá, và các địa điểm mua sắm (chợ, cửa hàng) tại Việt Nam."
    "Phản hồi của bạn phải ngắn gọn, hữu ích, và sử dụng ngôn ngữ tiếng Việt tự nhiên."
)

def apply_smart_search(query, keyword_str):
    """
    Hàm lõi: Tách từ khóa theo dấu phẩy và áp dụng filter OR.
    Ví dụ: "bình gốm, vòng tay" -> Tìm (name LIKE %bình gốm% OR items LIKE %bình gốm%) 
                                OR (name LIKE %vòng tay% OR items LIKE %vòng tay%)
    """
    if not keyword_str:
        return query

    # 1. Tách chuỗi bằng dấu phẩy, xóa khoảng trắng thừa
    keywords = [k.strip() for k in keyword_str.split(',') if k.strip()]
    
    if not keywords:
        return query

    # 2. Tạo danh sách các điều kiện lọc
    filters = []
    for k in keywords:
        # Tìm trong Tên Shop HOẶC trong Mặt hàng (items)
        filters.append(Shop.shop_name.contains(k))
        filters.append(Shop.items.contains(k))
    
    # 3. Gộp tất cả điều kiện bằng phép OR
    # Nghĩa là chỉ cần thỏa mãn 1 trong các từ khóa là lấy
    return query.filter(or_(*filters))


# --- Hàm xử lý logic AI bằng Gemini (Sử dụng cấu trúc mới) ---
import json
import re


import unicodedata

# ==============================================================================
# --- BẮT ĐẦU KHỐI XỬ LÝ NLP (LOCAL) ---
# ==============================================================================

CATEGORY_ITEMS_MAP = {
    "convenience": ["Bánh snack", "Chai nước", "Mì ly", "Nước ngọt", "Bánh quy", "Sữa hộp", "Kẹo", "Mì gói", "Nước suối", "Nước tăng lực", "Trà đóng chai", "Cà phê lon", "Bánh mì sandwich", "Sữa chua uống", "Kẹo cao su", "Khoai tây chiên", "Thịt hộp", "Bánh bao mini", "Bàn chải đánh răng", "Kem đánh răng", "Xà phòng tắm", "Dầu gội", "Khăn giấy", "Khẩu trang y tế", "Dao cạo râu", "Lăn khử mùi", "Bật lửa", "Pin AA", "Pin sạc", "Dây sạc điện thoại", "Túi nylon", "Bao rác", "Bóng đèn LED mini", "Sổ tay nhỏ", "Bút bi", "Ô dù gấp", "Khăn ướt", "Găng tay nilon", "Cốc nhựa", "Muỗng nhựa", "Gối cổ du lịch", "túi sách"],
    "supermarket": ["Gạo", "Đường", "Muối", "Bột ngọt", "Nước mắm", "Dầu ăn", "Trứng gà", "Thịt heo", "Cá hộp", "Rau củ quả", "Nước tương", "Sốt cà chua", "Bơ thực vật", "Bột mì", "Sữa tươi", "Sữa chua", "Nước trái cây", "Snack", "Mì gói", "Ngũ cốc ăn sáng", "Trà túi lọc", "Cà phê hòa tan", "Bột giặt", "Nước xả vải", "Nước rửa chén", "Giấy vệ sinh", "Khăn giấy", "Bàn chải", "Nước lau sàn", "Túi đựng rác", "Kem dưỡng da", "Sữa tắm", "Dầu gội", "Kem cạo râu", "Son dưỡng môi", "Nước hoa mini", "Khẩu trang y tế", "Bông tẩy trang", "Chảo chống dính", "Dao bếp", "Thớt", "Muỗng nĩa", "Ly thủy tinh", "Đĩa sứ", "Khay nhựa", "Giấy bọc thực phẩm"],
    "mall": ["Áo thun", "Áo sơ mi", "Váy dạ hội", "Đầm công sở", "Quần jean", "Quần short", "Áo khoác", "Giày thể thao", "Dép sandal", "Túi xách", "Ví da", "Thắt lưng", "Đồng hồ", "Nước hoa", "Kính mát", "Khăn choàng", "Nón thời trang", "Mỹ phẩm trang điểm", "Kem nền", "Son môi", "Phấn má", "Mascara", "Dầu dưỡng tóc", "Máy sấy tóc", "Lược điện", "Đồ chơi trẻ em", "Sách", "Tai nghe Bluetooth", "Ốp điện thoại", "Đồng hồ thông minh", "Laptop mini", "Vali kéo", "Ba lô thời trang", "Áo khoác da", "Túi tote", "Găng tay", "Giày cao gót", "Bông tai", "Vòng tay"],
    "marketplace": ["Trái cây tươi", "Rau củ sạch", "Cá tươi", "Thịt heo", "Thịt bò", "Hải sản", "Gia vị", "Đặc sản địa phương", "Đồ thủ công", "Túi đan tay", "Nón lá", "Khăn dệt tay", "Áo bà ba", "Quần áo vải thô", "Gạo đặc sản", "Bánh pía", "Bánh tráng", "Mắm ruốc", "Khô cá lóc", "Khô mực", "Đồ nhựa gia dụng", "Rổ nhựa", "Chổi quét nhà", "Giỏ tre", "Hoa tươi", "Cây cảnh nhỏ", "Đồ chơi trẻ em", "Vật dụng học tập", "Bút chì", "Bút bi", "Thước kẻ", "Vở học sinh", "Đồ lưu niệm", "Móc khóa", "Thiệp thủ công", "Đèn dầu cổ", "Khăn choàng tay", "Quạt nan"],
    "department_store": ["Sữa tươi", "Sữa bột", "Sữa chua", "Bánh kẹo", "Mì gói", "Gạo", "Dầu ăn", "Nước mắm", "Đường", "Muối", "Trà", "Cà phê", "Nước suối", "Nước ngọt", "Thực phẩm đóng hộp", "Ngũ cốc", "Bột nêm", "Bột giặt", "Nước rửa chén", "Nước lau sàn", "Nước xả vải", "Dầu gội", "Sữa tắm", "Kem đánh răng", "Khăn giấy", "Giấy vệ sinh", "Tã em bé", "Khăn ướt", "Bình sữa", "Sữa bột trẻ em", "Bánh ăn dặm"],
    "gift": ["Quà lưu niệm", "Móc khóa", "Bưu thiếp", "Đồ thủ công", "Khung ảnh", "Nến thơm", "Thiệp chúc mừng", "Tượng nhỏ", "Gấu bông mini", "Bình hoa nhỏ", "Hộp quà tặng", "Đèn trang trí nhỏ", "Đồng hồ để bàn", "Tranh mini", "Ly in hình", "Sổ tay dễ thương", "Bút ký cao cấp", "Khăn lụa", "Gối in hình", "Bình giữ nhiệt", "Cốc đôi", "Móc khóa đôi", "Túi đựng quà", "Bánh handmade", "Chậu cây mini", "Khung ảnh LED"],
    "souvenir": ["Đồ gỗ mỹ nghệ", "Đồ dệt", "Tượng gốm", "Đồ sơn mài", "Móc khóa du lịch", "Tranh thêu", "Đĩa lưu niệm", "Áo du lịch", "Nón lá nhỏ", "Đồ gốm trang trí", "Tượng đồng", "Đèn lồng Hội An", "Khăn choàng lụa", "Vòng tay tre", "Hộp nhạc cổ điển", "Thẻ đánh dấu sách", "Túi thổ cẩm", "Hình chụp phong cảnh", "Chai cát nghệ thuật", "Vỏ ốc trang trí", "Bút thủ công", "Tranh dán cát", "Huy hiệu du lịch", "Gối thêu tay"],
    "craft": ["Giỏ đan", "Đồ trang trí mây tre", "Thêu tay", "Lọ mây", "Đèn lồng giấy", "Tranh treo tường thủ công", "Gối handmade", "Bình tre", "Túi đan tay", "Khung tre", "Lồng đèn mây", "Thảm cói", "Giá để chén bằng tre", "Ghế đan tay", "Khung ảnh tre", "Đĩa mây", "Rổ tre", "Bàn tre mini", "Giá sách nhỏ", "Túi tote vải bố", "Đèn treo mây", "Đồ trang trí vintage", "Bình mây tre", "Tấm lót bàn", "Hộp quà thủ công"],
    "ceramics": ["Bình gốm", "Bộ ấm trà", "Đĩa gốm", "Lọ hoa gốm", "Tượng gốm", "Ly sứ", "Bình trà", "Chén gốm", "Tô gốm", "Bình đựng nước gốm", "Gạt tàn gốm", "Đèn ngủ gốm", "Bình phong gốm", "Chậu cây gốm", "Đồ thờ gốm", "Tượng linh vật", "Gạch gốm trang trí", "Bộ ly espresso gốm", "Lọ tinh dầu", "Bình đựng tăm gốm", "Bộ chén đĩa cao cấp", "Bộ ly trà đạo", "Tượng Phật nhỏ", "Bộ bình sake", "Bình trang trí men lam"],
    "art": ["Tranh", "Tranh canvas", "Tượng điêu khắc", "Tranh sơn dầu", "Tranh acrylic", "Tượng nhỏ", "Tranh phong cảnh", "Tượng gỗ", "Tranh trừu tượng", "Tranh chân dung", "Tranh tường", "Tranh ký họa", "Tranh màu nước", "Tượng đất nung", "Tượng đá cẩm thạch", "Mô hình nghệ thuật", "Tượng kim loại", "Tranh sơn mài", "Tranh thêu tay", "Tranh nghệ thuật hiện đại", "Tượng đồng nhỏ", "Tranh nghệ thuật 3D", "Tượng nhân vật cổ điển", "Tranh thư pháp", "Tranh nghệ thuật dân gian", "Tranh đương đại", "Tranh giấy cuộn"]
}

MANUAL_COMPOUNDS = ["quan xi", "quan lot", "do lot", "do boi", "quan ao", "giay dep", "trang suc"]
STOP_WORDS = ["toi", "tao", "to", "minh", "tui", "ban", "cau", "may", "anh", "chi", "em", "bac", "chu", "co", "di", "thay", "ba", "ong", "admin", "ad", "shop", "bot", "sopp", "tim", "kiem", "muon", "mua", "ban", "can", "co", "khong", "ko", "k", "cho", "lay", "xem", "hoi", "order", "dat", "ship", "giao", "gui", "lam", "sao", "de", "cach", "nao", "nhu", "the", "huong", "dan", "o", "tai", "trong", "ngoai", "tren", "duoi", "cua", "la", "va", "voi", "nhung", "thi", "ma", "roi", "chua", "quan", "huyen", "xa", "phuong", "duong", "thanh", "pho", "tinh", "tp", "thixa", "cua", "hang", "store", "tiem", "cho", "noi", "dia", "chi", "nhe", "nha", "ak", "ah", "a", "aj", "da", "voi", "dum", "giup", "ho", "di", "oi", "hi", "hello", "chao", "xin", "cam", "on", "ok", "dep", "xin", "tot", "re", "mac", "chat", "luong", "hay", "biet", "ai", "dang", "giu", "ha"]

def remove_accents(input_str):
    if not input_str: return ""
    s1 = unicodedata.normalize('NFD', input_str)
    s2 = ''.join(c for c in s1 if unicodedata.category(c) != 'Mn')
    return s2.replace('đ', 'd').replace('Đ', 'D')

def clean_db_city_name(db_name):
    clean_name = remove_accents(db_name).lower()
    suffixes = [" province", " city", " municipality"]
    for suffix in suffixes:
        if clean_name.endswith(suffix):
            clean_name = clean_name.replace(suffix, "")
    return clean_name.strip()

def generate_compounds(category_map, manual_list):
    compounds_set = set()
    for items in category_map.values():
        for item in items:
            clean_item = remove_accents(item.lower()).strip()
            if " " in clean_item: compounds_set.add(clean_item)
    for item in manual_list:
        clean_item = remove_accents(item.lower()).strip()
        compounds_set.add(clean_item)
    return sorted(list(compounds_set), key=len, reverse=True)

PROTECTED_COMPOUNDS = generate_compounds(CATEGORY_ITEMS_MAP, MANUAL_COMPOUNDS)

def local_intent_recognition(user_message):
    raw_msg_original = user_message.lower()
    raw_msg_normalized = remove_accents(raw_msg_original)
    
    # 1. TÌM CITY
    all_cities = City.query.all()
    city_mapping = []
    for city in all_cities:
        clean_name = clean_db_city_name(city.name)
        city_mapping.append({"original_name": city.name, "match_name": clean_name, "length": len(clean_name)})
    city_mapping.sort(key=lambda x: x['length'], reverse=True)
    
    detected_city_obj = None
    for item in city_mapping:
        if item['match_name'] in raw_msg_normalized:
            detected_city_obj = item['original_name']
            raw_msg_normalized = raw_msg_normalized.replace(item['match_name'], "")
            break
            
    # 2. TÌM KEYWORD
    keyword_process = re.sub(r'[^\w\s]', '', raw_msg_normalized).strip()
    for compound in PROTECTED_COMPOUNDS:
        if compound in keyword_process:
            safe_compound = compound.replace(" ", "_")
            keyword_process = keyword_process.replace(compound, safe_compound)
            
    words = keyword_process.split()
    final_keywords = [w for w in words if w not in STOP_WORDS]
    keyword = " ".join(final_keywords).replace("_", " ")

    return {"keyword": keyword, "city": detected_city_obj, "is_searching": bool(keyword or detected_city_obj)}

# ==============================================================================
# --- KẾT THÚC KHỐI XỬ LÝ NLP ---
# ==============================================================================


def get_gemini_response_new(user_message, chat_history=[]):
    """
    Hybrid: Local NLP -> Fallback to AI Intent
    """
    global client
    if not client:
        return {"answer": "Hệ thống AI đang bảo trì, vui lòng thử lại sau.", "shop_ids": []}

    found_shops = []
    context_text = ""
    used_local_search = False

    # --- BƯỚC 1: THỬ XỬ LÝ CỤC BỘ (LOCAL RULE) ---
    try:
        local_result = local_intent_recognition(user_message)
        if local_result['is_searching']:
            kw = local_result['keyword']
            city = local_result['city']
            # Tìm trong DB với keyword đã làm sạch
            shops_db = search_shops_from_db(keywords=kw, city=city, limit=4)
            
            if shops_db:
                used_local_search = True
                context_text = "KẾT QUẢ TÌM KIẾM TỪ HỆ THỐNG (Local Rule):\n"
                for s in shops_db:
                    items_str = s.items if s.items else "Nhiều món"
                    city_name = s.city_obj.name if s.city_obj else ""
                    line = (f"- ID: {s.id} | Tên: {s.shop_name} | Đ/C: {s.address}, {city_name} "
                            f"| Món: {items_str} | Giá: {s.price}\n")
                    context_text += line
                    found_shops.append(s.id)
    except Exception as e:
        print(f"Lỗi Local NLP: {e}")

    # --- BƯỚC 2: AI FALLBACK (Nếu Local không tìm thấy gì) ---
    if not used_local_search:
        try:
            # Dùng AI đoán ý định (Logic cũ)
            intent_prompt = f"""
            Trích xuất từ khóa tìm kiếm.
            Câu: "{user_message}"
            Output JSON: {{ "keyword": "...", "city": "...", "is_searching": true/false }}
            """
            model_flash = genai.GenerativeModel('gemini-2.5-flash')
            intent_resp = model_flash.generate_content(intent_prompt)
            
            clean_intent = intent_resp.text.replace("```json", "").replace("```", "").strip()
            intent_data = json.loads(clean_intent)
            
            if intent_data.get("is_searching"):
                kw_ai = intent_data.get("keyword")
                city_ai = intent_data.get("city")
                shops_db = search_shops_from_db(keywords=kw_ai, city=city_ai, limit=4)
                
                if shops_db:
                    context_text = "KẾT QUẢ TÌM KIẾM TỪ HỆ THỐNG (AI Search):\n"
                    for s in shops_db:
                        items_str = s.items if s.items else "Nhiều món"
                        city_name = s.city_obj.name if s.city_obj else ""
                        line = (f"- ID: {s.id} | Tên: {s.shop_name} | Đ/C: {s.address}, {city_name} "
                                f"| Món: {items_str} | Giá: {s.price}\n")
                        context_text += line
                        found_shops.append(s.id)
                else:
                    context_text = "Hệ thống đã tìm nhưng không thấy quán nào phù hợp."
        except Exception as e:
            print(f"Lỗi AI Intent: {e}")

    # --- BƯỚC 3: SINH CÂU TRẢ LỜI CUỐI CÙNG ---
    try:
        model_flash = genai.GenerativeModel('gemini-2.5-flash')
        FINAL_PROMPT = f"""
        {SOUVENIR_SYSTEM_INSTRUCTION}
        
        THÔNG TIN TÌM ĐƯỢC:
        {context_text}
        
        LỊCH SỬ CHAT:
        {chat_history}
        
        KHÁCH HỎI: "{user_message}"
        
        YÊU CẦU:
        1. Dựa vào thông tin tìm được để trả lời khách.
        2. Nếu có quán, hãy giới thiệu ngắn gọn.
        3. Output JSON: {{ "answer": "...", "shop_ids": {found_shops} }}
        """
        
        final_resp = model_flash.generate_content(FINAL_PROMPT)
        final_clean = final_resp.text.replace("```json", "").replace("```", "").strip()
        return json.loads(final_clean)
        
    except Exception as e:
        print(f"Lỗi sinh câu trả lời: {e}")
        # Trả về lỗi nhưng vẫn kèm danh sách shop tìm được (nếu có)
        return {"answer": "Đại Vương đang bận chút, nhưng đây là mấy quán tìm được nè:", "shop_ids": found_shops}


def get_gemini_response(user_message, chat_history=[]):
    global client
    if not client:
        return {"answer": "Lỗi AI.", "shop_ids": []}

    try:
        # --- GIAI ĐOẠN 1: DÙNG AI ĐỂ HIỂU Ý ĐỊNH KHÁCH HÀNG ---
        # Mục tiêu: Biến "tui muốn mua bánh tráng ở sài gòn" -> {"keyword": "bánh tráng", "city": "Hồ Chí Minh"}
        
        intent_prompt = f"""
        Bạn là một bộ lọc thông minh. Nhiệm vụ của bạn là trích xuất từ khóa tìm kiếm từ câu nói của người dùng.
        
        Câu người dùng: "{user_message}"
        
        Yêu cầu Output: Trả về JSON duy nhất:
        {{
            "keyword": "tên món ăn hoặc tên quán(ví dụ: vòng tay, tranh)",
            "city": "tên thành phố nếu có (ngắn gọn, ví dụ: Hồ Chí Minh, Hà Nội...)",
            "is_searching": true/false (true nếu người dùng đang muốn tìm mua gì đó, false nếu chỉ chào hỏi xã giao)
        }}
        """
        
        model_flash = genai.GenerativeModel('gemini-2.5-flash') # Dùng bản Flash cho nhanh và rẻ
        intent_resp = model_flash.generate_content(intent_prompt)
        
        try:
            # Làm sạch chuỗi json
            clean_intent = intent_resp.text.replace("```json", "").replace("```", "").strip()
            intent_data = json.loads(clean_intent)
        except:
            # Nếu lỗi parse, mặc định là tìm theo toàn bộ tin nhắn
            intent_data = {"keyword": user_message, "city": None, "is_searching": True}

        # --- GIAI ĐOẠN 2: TRUY VẤN DATABASE (RAG) ---
        found_shops = []
        context_text = ""
        
        if intent_data.get("is_searching"):
            # Gọi hàm SQL đã viết ở bước 1
            kw = intent_data.get("keyword")
            city = intent_data.get("city")
            
            # Chỉ tìm nếu có keyword, nếu user chỉ nói "Hello" thì không cần query DB
            if kw or city:
                shops_db = search_shops_from_db(keywords=kw, city=city, limit=4) # Lấy top 8
                
                if shops_db:
                    context_text = "DƯỚI ĐÂY LÀ KẾT QUẢ TÌM KIẾM TỪ DATABASE:\n"
                    for s in shops_db:
                        # Format dữ liệu để đưa vào Prompt bước 3
                        items_str = s.items if s.items else "Nhiều món"
                        city_name = s.city_obj.name if s.city_obj else ""
                        line = (f"- ID: {s.id} | Tên: {s.shop_name} | Đ/C: {s.address}, {city_name} "
                                f"| Món: {items_str} | Giá: {s.price}\n")
                        context_text += line
                        found_shops.append(s.id) # Lưu lại ID để trả về Frontend
                else:
                    context_text = "Hệ thống đã tìm trong Database nhưng không thấy quán nào phù hợp với từ khóa trên."
        
        # --- GIAI ĐOẠN 3: AI TRẢ LỜI CUỐI CÙNG ---
        
        FINAL_PROMPT = f"""
        {SOUVENIR_SYSTEM_INSTRUCTION}
        
        THÔNG TIN TÌM ĐƯỢC TỪ HỆ THỐNG:
        {context_text}
        
        LỊCH SỬ CHAT:
        {chat_history}
        
        CÂU HỎI CỦA KHÁCH: "{user_message}"
        
        YÊU CẦU:
        1. Dựa vào thông tin tìm được ở trên để trả lời khách.
        2. Nếu có danh sách quán, hãy giới thiệu sơ qua.
        3. Nếu không tìm thấy quán (context trống hoặc báo không có), hãy xin lỗi khéo léo và gợi ý tìm từ khóa khác.
        5. Trả về định dạng JSON: {{ "answer": "...", "shop_ids": {found_shops} }}
        """
        
        # Gửi request cuối
        final_resp = model_flash.generate_content(FINAL_PROMPT)
        
        # Parse kết quả cuối cùng
        final_clean = final_resp.text.replace("```json", "").replace("```", "").strip()
        try:
            return json.loads(final_clean)
        except:
             return {"answer": final_clean, "shop_ids": found_shops}

    except Exception as e:
        print(f"LỖI RAG: {e}")
        return {"answer": "Đại Vương ơi, server đang quá tải xíu ạ.", "shop_ids": []}


def add_user(name, username, password, **kwargs):
    password = str(hashlib.md5(password.strip().encode('utf-8')).hexdigest())
    user = User(name=name.strip(), username=username.strip(),password=password,
                email=kwargs.get('email'),
                avatar=kwargs.get('avatar'))
                
    db.session.add(user)
    db.session.commit()

def check_login(username, password):
    if username and password:
        password = str(hashlib.md5(password.strip().encode('utf-8')).hexdigest())
        return User.query.filter(User.username.__eq__(username.strip()),
                                 User.password.__eq__(password)).first()
    return None


def get_user_by_id(user_id):
    return User.query.get(user_id)



def count_shops():
    return Shop.query.count()

#mail
def get_user_by_email(email):
    return User.query.filter(User.email.__eq__(email.strip())).first()


def get_user_by_email(email):
    return User.query.filter(User.email.__eq__(email.strip())).first()

# Hàm tạo mã, lưu mã và gửi email
def generate_and_send_reset_code(user_id): # <--- CHỈNH SỬA user thành user_id
    app.logger.error(f"--- BẮT ĐẦU XỬ LÝ QUÊN MẬT KHẨU CHO USER ID: {user_id} ---")
    with app.app_context():
        
        # KHẮC PHỤC LỖI DETACHED INSTANCE: Tải lại user object để liên kết với Session hiện tại
        user = get_user_by_id(user_id) 

        if not user:
            app.logger.error(f"Không tìm thấy user với ID: {user_id}")
            return False

        # 1. Tạo mã xác nhận ngẫu nhiên (6 chữ số)
        code = str(random.randint(100000, 999999))
        
        # 2. Lưu mã và thời gian hết hạn (ví dụ: 15 phút) vào database
        user.reset_code = code
        user.code_expiration = datetime.now() + timedelta(minutes=15)
        app.logger.error(f"--- RESET CODE TẠO RA: {code} ---")
        app.logger.error(f"--- CODE HẾT HẠN: {user.code_expiration} ---")
        
        
        try:
            # Ưu tiên: COMMIT TRƯỚC HẾT để đảm bảo mã code được lưu
            db.session.commit()
            app.logger.error("--- COMMIT DB (LƯU RESET CODE) THÀNH CÔNG ---")
            
            # 3. Gửi email
            msg = Message("Mã xác nhận thay đổi mật khẩu", recipients=[user.email])
            msg.body = f"""
                        Chào {user.name},

                        Bạn đã yêu cầu thay đổi mật khẩu. Mã xác nhận của bạn là:
                        {code}

                        Mã này sẽ hết hạn sau 15 phút. Vui lòng nhập mã này để tiếp tục.

                        Nếu bạn không yêu cầu thay đổi mật khẩu, vui lòng bỏ qua email này.
                        """
            mail.send(msg)
            app.logger.error("--- GỬI MAIL THÀNH CÔNG ---")
            
            return True
        except Exception as ex:
            # ROLLBACK nếu commit hoặc gửi mail thất bại
            db.session.rollback()
            app.logger.error(f"LỖI XỬ LÝ QUÊN MẬT KHẨU (Email hoặc DB Commit): {str(ex)}")
            import traceback
            app.logger.error(traceback.format_exc())
            print("LỖI GỬI EMAIL: " + str(ex))
            return False

def verify_reset_code(user_id, code):
    user = get_user_by_id(user_id)
    if user:
        if user.reset_code and user.reset_code == code.strip() and user.code_expiration > datetime.now():
            return True
    return False


def update_password(user_id, new_password):
    app.logger.error("thanh none da chay")
    user = get_user_by_id(user_id)
    if user:
        # Mã hoá mật khẩu mới
        hashed_password = str(hashlib.md5(new_password.strip().encode('utf-8')).hexdigest())
        user.password = hashed_password
        
        # Xóa mã xác nhận và thời gian hết hạn sau khi đổi thành công
        user.reset_code = None
        user.code_expiration = None
        
        db.session.commit()
        return True
    return False

# 1. Hàm tính khoảng cách (Haversine Formula)
def calculate_distance(lat1, lon1, lat2, lon2):
    # Only treat coordinates as missing when they are None (0 is a valid coordinate)
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return float('inf') # Trả về vô cực nếu thiếu tọa độ
    
    R = 6371  # Bán kính trái đất (km)
    dLat = math.radians(lat2 - lat1)
    dLon = math.radians(lon2 - lon1)
    a = math.sin(dLat/2) * math.sin(dLat/2) + \
        math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * \
        math.sin(dLon/2) * math.sin(dLon/2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

# 2. Hàm load_shops
# Đảm bảo bạn đã import Category ở đầu file
from models import Shop, City, Category  # <--- Thêm Category vào đây

def load_shops(kw=None, from_price=None, to_price=None, 
               city=None, category=None, 
               min_rating=None, 
               user_lat=None, user_lon=None, radius=None, page=1):
    
    query = Shop.query
    
    # --- 1. TÌM KIẾM THÔNG MINH (Thay thế đoạn code cũ) ---
    if kw:
        query = apply_smart_search(query, kw)
    
    # --- 2. Lọc theo Tỉnh/Thành phố ---
    if city and city != 'all':
        query = query.join(City).filter(City.name == city)

    # --- 3. Lọc theo Category ---
    if category and category != 'all':
        query = query.join(Category).filter(Category.name == category)
        
    # --- 4. Lọc theo Giá ---
    if from_price:
        query = query.filter(cast(Shop.price, Float) >= float(from_price))
    if to_price:
        query = query.filter(cast(Shop.price, Float) <= float(to_price))
        
    # --- 5. Lọc theo Rating ---
    if min_rating:
        query = query.filter(Shop.rating >= float(min_rating))

    # Lấy dữ liệu (Execute Query)
    shops = query.all()
    
    # --- 6. Lọc theo Khoảng cách (Logic Python giữ nguyên) ---
    if user_lat and user_lon and radius:
        try:
            user_lat = float(user_lat)
            user_lon = float(user_lon)
            radius = float(radius)
            
            filtered_shops = []
            for s in shops:
                # Xử lý trường hợp shop không có toạ độ
                s_lat = s.lat if s.lat is not None else 0
                s_lon = s.lon if s.lon is not None else 0
                
                dist = calculate_distance(user_lat, user_lon, s_lat, s_lon)
                s.distance = round(dist, 1) # Gán thuộc tính tạm distance để sort
                
                if dist <= radius:
                    filtered_shops.append(s)
            
            # Sort theo khoảng cách gần nhất
            shops = sorted(filtered_shops, key=lambda x: x.distance)
            
        except ValueError:
            pass 

    # --- 7. Phân trang ---
    total_count = len(shops)
    page_size = app.config['PAGE_SIZE']
    start = (page - 1) * page_size
    end = start + page_size
    
    return shops[start:end], total_count

# 3. Hàm lấy danh sách các tỉnh thành (để đổ vào dropdown list)

def get_all_cities():
    # Lấy toàn bộ danh sách từ bảng City
    cities = City.query.order_by(City.name).all()
    # Trả về danh sách tên để hiển thị trên dropdown
    return [c.name for c in cities]
# 3. Hàm lấy danh sách category
def get_all_categories():
    # Lấy danh sách tên các danh mục từ bảng Category
    cats = Category.query.order_by(Category.name).all()
    return [c.name for c in cats]


def search_shops_by_items(item_list):
    """
    Tìm các shop có chứa ít nhất 1 món trong item_list
    """
    if not item_list:
        return []
    
    query = Shop.query
    filters = []
    
    for item in item_list:
        # Tìm shop có cột items chứa tên sản phẩm (dùng like/contains)
        filters.append(Shop.items.contains(item))
    
    # Dùng OR: chỉ cần shop có bán 1 trong các món là được chọn
    return query.filter(or_(*filters)).all()


# 1. Hàm lấy thông tin chi tiết shop theo ID
def get_shop_by_id(shop_id):
    return Shop.query.get(shop_id)

# 2. Hàm lấy danh sách bình luận của shop
def get_comments(shop_id):
    return Comment.query.filter(Comment.shop_id == shop_id).order_by(Comment.created_date.desc()).all()


# Trong saleapp/utils.py
from sqlalchemy import func # Import hàm tính toán

def add_comment(content, shop_id, user_id, rating=0, images=[]):
    # 1. Thêm comment vào DB
    image_string = ";".join(images) if images else None

    c = Comment(content=content, shop_id=shop_id, user_id=user_id, rating=rating, image=image_string)
    db.session.add(c)
    db.session.commit()

    # 2.  Tính lại điểm trung bình cho Shop
    # Lấy trung bình cộng cột rating của các comment thuộc shop này
    avg_rating = db.session.query(func.avg(Comment.rating)).filter(Comment.shop_id == shop_id).scalar()
    
    # Cập nhật vào bảng Shop
    shop = Shop.query.get(shop_id)
    shop.rating = round(avg_rating, 1) # Làm tròn 1 chữ số thập phân
    db.session.commit()
    
    return c

def update_user_avatar(user_id, avatar_url):
    try:
        u = get_user_by_id(user_id)
        if u:
            u.avatar = avatar_url
            db.session.commit()
            return True
    except Exception as e:
        print(e)
        return False
    


def get_all_shops_context():
    """
    Lấy toàn bộ shop từ DB và format thành chuỗi văn bản để dạy AI.
    """
    shops = Shop.query.all()
    context_text = "DANH SÁCH CÁC CỬA HÀNG TRONG HỆ THỐNG:\n"
    
    for s in shops:
        # Format: ID: 1 | Tên: Shop A | Địa chỉ: HCM | Bán: Bánh, Kẹo | Giá: 50000
        items_str = s.items if s.items else "Không rõ mặt hàng"
        city_name = s.city_obj.name if s.city_obj else "Không rõ"
        
        line = (f"- ID: {s.id} | Tên: {s.shop_name} | Địa chỉ: {s.address}, {city_name} "
                f"| Mặt hàng: {items_str} | Giá khoảng: {s.price}\n")
        context_text += line
        
    return context_text


def search_shops_from_db(keywords=None, city=None, limit=5):
    """
    Hàm này thay thế việc load toàn bộ DB.
    Nó chỉ lấy tối đa 'limit' shop dựa trên tiêu chí tìm kiếm.
    """
    query = Shop.query
    
    # 1. Lọc theo từ khóa (Tên hoặc món ăn)
    if keywords:
        query = query.filter(or_(
            Shop.shop_name.contains(keywords),
            Shop.items.contains(keywords)
        ))
        
    # 2. Lọc theo thành phố (Nếu AI phát hiện ra tên thành phố)
    if city:
        # Tìm gần đúng tên thành phố
        query = query.join(City).filter(City.name.contains(city))
        
    # 3. Lấy giới hạn kết quả (Quan trọng để không bị quá tải)
    shops = query.limit(limit).all()
    
    return shops


# --- CÁC HÀM QUẢN LÝ CHAT HISTORY ---

def save_chat_message(user_id, role, message):
    """
    Lưu tin nhắn và đảm bảo giới hạn số lượng (Ví dụ: 50 tin gần nhất).
    """
    MAX_HISTORY = 50  # Giới hạn số tin nhắn lưu trữ cho mỗi user
    
    # 1. Lưu tin nhắn mới
    new_msg = ChatHistory(user_id=user_id, role=role, message=message)
    db.session.add(new_msg)
    
    # 2. Kiểm tra số lượng
    count = ChatHistory.query.filter_by(user_id=user_id).count()
    
    if count > MAX_HISTORY:
        # Tìm các tin nhắn cũ nhất để xóa bớt
        # Lấy danh sách ID cần xóa (số lượng vượt quá)
        limit = count - MAX_HISTORY
        old_msgs = ChatHistory.query.filter_by(user_id=user_id)\
            .order_by(ChatHistory.created_date.asc())\
            .limit(limit).all()
            
        for msg in old_msgs:
            db.session.delete(msg)
            
    db.session.commit()
    return new_msg

def get_user_chat_history(user_id):
    """Lấy toàn bộ lịch sử chat của user (để hiển thị lên giao diện)"""
    return ChatHistory.query.filter_by(user_id=user_id)\
                            .order_by(ChatHistory.created_date.asc()).all()

def delete_chat_message(msg_id, user_id):
    """Xóa 1 tin nhắn cụ thể"""
    msg = ChatHistory.query.filter_by(id=msg_id, user_id=user_id).first()
    if msg:
        db.session.delete(msg)
        db.session.commit()
        return True
    return False

def clear_all_chat_history(user_id):
    """Xóa toàn bộ lịch sử chat của user"""
    try:
        ChatHistory.query.filter_by(user_id=user_id).delete()
        db.session.commit()
        return True
    except Exception as e:
        db.session.rollback()
        print(e)
        return False