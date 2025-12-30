import re
import unicodedata
from __init__ import app  # Import app context
from models import City   # Import model City

# ==============================================================================
# 1. CẤU HÌNH DỮ LIỆU (DATA CONFIGURATION)
# ==============================================================================

# Dùng map này để hệ thống "học" các từ ghép (VD: "bánh snack", "kem đánh răng")s
# Giúp AI biết đâu là 1 cụm từ có nghĩa để không xóa nhầm.
CATEGORY_ITEMS_MAP = {
    "convenience": [
        "Bánh snack", "Chai nước", "Mì ly", "Nước ngọt", "Bánh quy", "Sữa hộp", "Kẹo", "Mì gói", "Nước suối", "Nước tăng lực",
        "Trà đóng chai", "Cà phê lon", "Bánh mì sandwich", "Sữa chua uống", "Kẹo cao su", "Khoai tây chiên", "Thịt hộp", "Bánh bao mini",
        "Bàn chải đánh răng", "Kem đánh răng", "Xà phòng tắm", "Dầu gội", "Khăn giấy", "Khẩu trang y tế", "Dao cạo râu", "Lăn khử mùi",
        "Bật lửa", "Pin AA", "Pin sạc", "Dây sạc điện thoại", "Túi nylon", "Bao rác", "Bóng đèn LED mini",
        "Sổ tay nhỏ", "Bút bi", "Ô dù gấp", "Khăn ướt", "Găng tay nilon", "Cốc nhựa", "Muỗng nhựa", "Gối cổ du lịch", "túi sách"
    ],
    "supermarket": [
        "Gạo", "Đường", "Muối", "Bột ngọt", "Nước mắm", "Dầu ăn", "Trứng gà", "Thịt heo", "Cá hộp", "Rau củ quả", 
        "Nước tương", "Sốt cà chua", "Bơ thực vật", "Bột mì", "Sữa tươi", "Sữa chua", "Nước trái cây", "Snack", 
        "Mì gói", "Ngũ cốc ăn sáng", "Trà túi lọc", "Cà phê hòa tan",
        "Bột giặt", "Nước xả vải", "Nước rửa chén", "Giấy vệ sinh", "Khăn giấy", "Bàn chải", "Nước lau sàn", "Túi đựng rác",
        "Kem dưỡng da", "Sữa tắm", "Dầu gội", "Kem cạo râu", "Son dưỡng môi", "Nước hoa mini", "Khẩu trang y tế", "Bông tẩy trang",
        "Chảo chống dính", "Dao bếp", "Thớt", "Muỗng nĩa", "Ly thủy tinh", "Đĩa sứ", "Khay nhựa", "Giấy bọc thực phẩm"
    ],
    "mall": [
        "Áo thun", "Áo sơ mi", "Váy dạ hội", "Đầm công sở", "Quần jean", "Quần short", "Áo khoác", "Giày thể thao", "Dép sandal",
        "Túi xách", "Ví da", "Thắt lưng", "Đồng hồ", "Nước hoa", "Kính mát", "Khăn choàng", "Nón thời trang",
        "Mỹ phẩm trang điểm", "Kem nền", "Son môi", "Phấn má", "Mascara", "Dầu dưỡng tóc", "Máy sấy tóc", "Lược điện",
        "Đồ chơi trẻ em", "Sách", "Tai nghe Bluetooth", "Ốp điện thoại", "Đồng hồ thông minh", "Laptop mini", 
        "Vali kéo", "Ba lô thời trang", "Áo khoác da", "Túi tote", "Găng tay", "Giày cao gót", "Bông tai", "Vòng tay"
    ],
    "marketplace": [
        "Trái cây tươi", "Rau củ sạch", "Cá tươi", "Thịt heo", "Thịt bò", "Hải sản", "Gia vị", "Đặc sản địa phương", 
        "Đồ thủ công", "Túi đan tay", "Nón lá", "Khăn dệt tay", "Áo bà ba", "Quần áo vải thô", "Gạo đặc sản", "Bánh pía",
        "Bánh tráng", "Mắm ruốc", "Khô cá lóc", "Khô mực", "Đồ nhựa gia dụng", "Rổ nhựa", "Chổi quét nhà", "Giỏ tre",
        "Hoa tươi", "Cây cảnh nhỏ", "Đồ chơi trẻ em", "Vật dụng học tập", "Bút chì", "Bút bi", "Thước kẻ", "Vở học sinh",
        "Đồ lưu niệm", "Móc khóa", "Thiệp thủ công", "Đèn dầu cổ", "Khăn choàng tay", "Quạt nan"
    ],
    "department_store": [
        "Sữa tươi", "Sữa bột", "Sữa chua", "Bánh kẹo", "Mì gói", "Gạo", 
        "Dầu ăn", "Nước mắm", "Đường", "Muối", "Trà", "Cà phê", 
        "Nước suối", "Nước ngọt", "Thực phẩm đóng hộp", "Ngũ cốc", "Bột nêm",
        "Bột giặt", "Nước rửa chén", "Nước lau sàn", "Nước xả vải", 
        "Dầu gội", "Sữa tắm", "Kem đánh răng", "Khăn giấy", "Giấy vệ sinh",
        "Tã em bé", "Khăn ướt", "Bình sữa", "Sữa bột trẻ em", "Bánh ăn dặm"
    ],
    "gift": [
        "Quà lưu niệm", "Móc khóa", "Bưu thiếp", "Đồ thủ công", "Khung ảnh", "Nến thơm", "Thiệp chúc mừng", "Tượng nhỏ", "Gấu bông mini", "Bình hoa nhỏ",
        "Hộp quà tặng", "Đèn trang trí nhỏ", "Đồng hồ để bàn", "Tranh mini", "Ly in hình", "Sổ tay dễ thương", "Bút ký cao cấp", 
        "Khăn lụa", "Gối in hình", "Bình giữ nhiệt", "Cốc đôi", "Móc khóa đôi", "Túi đựng quà", "Bánh handmade", "Chậu cây mini", "Khung ảnh LED"
    ],
    "souvenir": [
        "Đồ gỗ mỹ nghệ", "Đồ dệt", "Tượng gốm", "Đồ sơn mài", "Móc khóa du lịch", "Tranh thêu", "Đĩa lưu niệm", "Áo du lịch", "Nón lá nhỏ", "Đồ gốm trang trí",
        "Tượng đồng", "Đèn lồng Hội An", "Khăn choàng lụa", "Vòng tay tre", "Hộp nhạc cổ điển", "Thẻ đánh dấu sách", "Túi thổ cẩm", 
        "Hình chụp phong cảnh", "Chai cát nghệ thuật", "Vỏ ốc trang trí", "Bút thủ công", "Tranh dán cát", "Huy hiệu du lịch", "Gối thêu tay"
    ],
    "craft": [
        "Giỏ đan", "Đồ trang trí mây tre", "Thêu tay", "Lọ mây", "Đèn lồng giấy", "Tranh treo tường thủ công", "Gối handmade", "Bình tre", "Túi đan tay", "Khung tre",
        "Lồng đèn mây", "Thảm cói", "Giá để chén bằng tre", "Ghế đan tay", "Khung ảnh tre", "Đĩa mây", "Rổ tre", "Bàn tre mini", 
        "Giá sách nhỏ", "Túi tote vải bố", "Đèn treo mây", "Đồ trang trí vintage", "Bình mây tre", "Tấm lót bàn", "Hộp quà thủ công"
    ],
    "ceramics": [
        "Bình gốm", "Bộ ấm trà", "Đĩa gốm", "Lọ hoa gốm", "Tượng gốm", "Ly sứ", "Bình trà", "Chén gốm", "Tô gốm", "Bình đựng nước gốm",
        "Gạt tàn gốm", "Đèn ngủ gốm", "Bình phong gốm", "Chậu cây gốm", "Đồ thờ gốm", "Tượng linh vật", "Gạch gốm trang trí", 
        "Bộ ly espresso gốm", "Lọ tinh dầu", "Bình đựng tăm gốm", "Bộ chén đĩa cao cấp", "Bộ ly trà đạo", "Tượng Phật nhỏ", "Bộ bình sake", "Bình trang trí men lam"
    ],
    "art": [
        "Tranh", "Tranh canvas", "Tượng điêu khắc", "Tranh sơn dầu", "Tranh acrylic", "Tượng nhỏ", "Tranh phong cảnh", "Tượng gỗ", 
        "Tranh trừu tượng", "Tranh chân dung", "Tranh tường", "Tranh ký họa", "Tranh màu nước", "Tượng đất nung", "Tượng đá cẩm thạch",
        "Mô hình nghệ thuật", "Tượng kim loại", "Tranh sơn mài", "Tranh thêu tay", "Tranh nghệ thuật hiện đại", "Tượng đồng nhỏ", 
        "Tranh nghệ thuật 3D", "Tượng nhân vật cổ điển", "Tranh thư pháp", "Tranh nghệ thuật dân gian", "Tranh đương đại", "Tranh giấy cuộn"
    ]
}

# Các từ khóa bổ sung (những từ lóng hoặc từ không có trong danh mục trên)
MANUAL_COMPOUNDS = [
    "quan xi", "quan lot", "do lot", "do boi", "quan ao", "giay dep", "trang suc"
]

# Danh sách TỪ DỪNG (Stop Words)
STOP_WORDS = [
    "toi", "tao", "to", "minh", "tui", "ban", "cau", "may", "anh", "chi", "em", 
    "bac", "chu", "co", "di", "thay", "ba", "ong", "admin", "ad", "shop", "bot", "sopp",
    "tim", "kiem", "muon", "mua", "ban", "can", "co", "khong", "ko", "k", 
    "cho", "lay", "xem", "hoi", "order", "dat", "ship", "giao", "gui", 
    "lam", "sao", "de", "cach", "nao", "nhu", "the", "huong", "dan",
    "o", "tai", "trong", "ngoai", "tren", "duoi", "cua", "la", "va", "voi", 
    "nhung", "thi", "ma", "roi", "chua",
    "quan", "huyen", "xa", "phuong", "duong", "thanh", "pho", "tinh", "tp", "thixa",
    "cua", "hang", "store", "tiem", "cho", "noi", "dia", "chi",
    "nhe", "nha", "ak", "ah", "a", "aj", "da", "voi", "dum", "giup", "ho", "di",
    "oi", "hi", "hello", "chao", "xin", "cam", "on", "ok",
    "dep", "xin", "tot", "re", "mac", "chat", "luong", "hay", "biet", "ai", "dang", "giu", "ha"
]

# ==============================================================================
# 2. HÀM XỬ LÝ & CHUẨN BỊ DATA
# ==============================================================================

def remove_accents(input_str):
    """Chuyển tiếng Việt có dấu thành không dấu."""
    if not input_str: return ""
    s1 = unicodedata.normalize('NFD', input_str)
    s2 = ''.join(c for c in s1 if unicodedata.category(c) != 'Mn')
    return s2.replace('đ', 'd').replace('Đ', 'D')

def generate_compounds(category_map, manual_list):
    """
    Tự động tạo danh sách từ ghép từ Map dữ liệu + List thủ công.
    Kết quả trả về là list các từ khóa đã được chuẩn hóa (không dấu, thường).
    """
    compounds_set = set() # Dùng set để tránh trùng lặp
    
    # 1. Xử lý từ điển danh mục
    for items in category_map.values():
        for item in items:
            clean_item = remove_accents(item.lower()).strip()
            # Chỉ thêm vào nếu nó là từ ghép (có dấu cách) để bảo vệ
            if " " in clean_item:
                compounds_set.add(clean_item)
                
    # 2. Xử lý list thủ công
    for item in manual_list:
        clean_item = remove_accents(item.lower()).strip()
        compounds_set.add(clean_item)
        
    # Chuyển về list và sắp xếp theo độ dài giảm dần (để ưu tiên từ dài khi replace)
    return sorted(list(compounds_set), key=len, reverse=True)

# KHỞI TẠO DANH SÁCH TỪ KHÓA BẢO VỆ NGAY KHI CHẠY CHƯƠNG TRÌNH
PROTECTED_COMPOUNDS = generate_compounds(CATEGORY_ITEMS_MAP, MANUAL_COMPOUNDS)

def clean_db_city_name(db_name):
    """Làm sạch tên thành phố từ DB."""
    clean_name = remove_accents(db_name).lower()
    suffixes = [" province", " city", " municipality"]
    for suffix in suffixes:
        if clean_name.endswith(suffix):
            clean_name = clean_name.replace(suffix, "")
    return clean_name.strip()

# ==============================================================================
# 3. HÀM LOGIC CHÍNH (CORE)
# ==============================================================================

def local_intent_recognition(user_message):
    raw_msg_original = user_message.lower()
    raw_msg_normalized = remove_accents(raw_msg_original)
    
    # --- PHẦN 1: TÌM THÀNH PHỐ (CITY) ---
    all_cities = City.query.all()
    city_mapping = []
    for city in all_cities:
        clean_name = clean_db_city_name(city.name)
        city_mapping.append({
            "original_name": city.name,
            "match_name": clean_name,
            "length": len(clean_name)
        })
    city_mapping.sort(key=lambda x: x['length'], reverse=True)
    
    detected_city_obj = None
    for item in city_mapping:
        if item['match_name'] in raw_msg_normalized:
            detected_city_obj = item['original_name']
            raw_msg_normalized = raw_msg_normalized.replace(item['match_name'], "")
            break
            
    # --- PHẦN 2: TÌM KEYWORD SẢN PHẨM (THÔNG MINH) ---
    keyword_process = re.sub(r'[^\w\s]', '', raw_msg_normalized).strip()
    
    # 2.1: BẢO VỆ TỪ GHÉP (Dùng danh sách tự động từ CATEGORY_ITEMS_MAP)
    # Thay thế các từ trong PROTECTED_COMPOUNDS thành dạng "tu_ghep"
    for compound in PROTECTED_COMPOUNDS:
        if compound in keyword_process:
            safe_compound = compound.replace(" ", "_")
            keyword_process = keyword_process.replace(compound, safe_compound)
            
    # 2.2: Lọc từ rác
    words = keyword_process.split()
    final_keywords = []
    
    for w in words:
        if w not in STOP_WORDS:
            final_keywords.append(w)
            
    # 2.3: Hoàn thiện Keyword
    keyword = " ".join(final_keywords).replace("_", " ")

    # Kết luận
    is_searching = bool(keyword or detected_city_obj)
    
    return {
        "keyword": keyword,            
        "city": detected_city_obj,  
        "is_searching": is_searching
    }

# ==============================================================================
# 4. CHƯƠNG TRÌNH CHẠY THỬ (MAIN)
# ==============================================================================

if __name__ == "__main__":
    with app.app_context():
        print("\n" + "="*60)
        print("HỆ THỐNG TEST NLP VỚI DATA SIÊU LỚN")
        print("="*60)
        
        # In ra số lượng từ khóa đã học được
        print(f"-> Đã học {len(PROTECTED_COMPOUNDS)} từ khóa ghép từ dữ liệu.")
        print(f"-> Ví dụ: {PROTECTED_COMPOUNDS[:3]}...")
        
        try:
            count = City.query.count()
            print(f"-> [OK] DB Connected. {count} Cities.")
        except:
            print("-> [Lỗi kết nối DB]")
            exit()

        print("-" * 60)
        while True:
            try:
                user_input = input("\nUser: ")
                if user_input.lower() in ['exit', 'quit']: break
                if not user_input.strip(): continue

                result = local_intent_recognition(user_input)

                print(f"Bot phân tích:")
                print(f"   ► Keyword:  '{result['keyword']}'")
                print(f"   ► City:     '{result['city']}'")
                
            except KeyboardInterrupt: break
            except Exception as ex: print(f"Lỗi: {ex}")