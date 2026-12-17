# Xử lý chuỗi, khoảng trắng, mã hóa và giá trị danh mục không nhất quán

## Mục tiêu học tập

Trong chương **Làm sạch và biến đổi** của module **DATA_ANALYTICS**, dữ liệu đến từ CSV, Excel, cơ sở dữ liệu hoặc nhiều hệ thống thường không đồng nhất về cách ghi chuỗi. Cùng một kênh bán hàng có thể xuất hiện dưới các dạng **"Web"**, **" WEB "** và **"website"**; cùng một từ tiếng Việt có thể được mã hóa bằng những dãy ký tự Unicode khác nhau. Nếu không chuẩn hóa có kiểm soát, báo cáo sẽ chia sai nhóm, nối bảng thiếu và tính KPI sai.

Sau bài học, bạn có thể:

1. Phân biệt lỗi **giải mã tệp** với khác biệt **chuẩn biểu diễn Unicode**, khoảng trắng và cách đặt tên danh mục.
2. Làm sạch chuỗi có chủ đích: khoảng trắng đầu/cuối, khoảng trắng liên tiếp, chữ hoa/thường và chuẩn Unicode **NFC**.
3. Phát hiện ký tự khó nhìn như **non-breaking space (U+00A0)** và **zero-width space (U+200B)** mà không tự ý xóa dữ liệu có ý nghĩa.
4. Chuẩn hóa danh mục bằng bảng ánh xạ **giá trị nguồn → nhãn chuẩn**, giữ lại giá trị gốc và phát hiện giá trị chưa ánh xạ.
5. Áp dụng quy trình bằng **Python/pandas** hoặc **R**, đối soát số dòng, tổng tiền, số lượng nhóm và các giá trị không hợp lệ.
6. Tổ chức quy tắc làm sạch có thể lặp lại, phục vụ phân khúc, kiểm định giả thuyết và dự báo mà không vô tình thay đổi định danh khách hàng.

> **Nguyên tắc:** Làm sạch không có nghĩa là sửa mọi giá trị cho “trông giống nhau”. Chỉ chuẩn hóa khi có quy tắc nghiệp vụ; luôn có cách truy ngược về giá trị ban đầu và báo cáo số bản ghi bị thay đổi.

## 1. Một lỗi chuỗi nhỏ có thể làm thay đổi câu trả lời kinh doanh

Một nền tảng cho thuê muốn biết: “Trong những booking đã hoàn tất, kênh nào tạo ra giá trị booking lớn nhất?”

Dữ liệu từ nhiều hệ thống có thể ghi cùng kênh theo nhiều cách:

| Giá trị nhận từ nguồn | Vấn đề | Danh mục chuẩn dự kiến |
| --- | --- | --- |
| " Web " | Khoảng trắng ở hai đầu | Web |
| "WEB" | Chữ hoa/thường không thống nhất | Web |
| "website" | Tên đồng nghĩa được chấp thuận | Web |
| "App" | Đã đúng chuẩn | App |
| " app " | Có khoảng trắng không ngắt dòng ở cuối | App |
| "mobile-app" | Bí danh kênh được chấp thuận | App |
| "Đối tác" | Tên kênh bằng tiếng Việt | Partner |
| "Đối tác" | Một số dấu tiếng Việt lưu bằng ký tự kết hợp | Partner |
| " partner " | Khoảng trắng và tên tiếng Anh | Partner |
| " " | Chỉ có khoảng trắng | Thiếu danh mục |
| "đối tác​" | Có ký tự không rộng U+200B ở cuối | Cần kiểm tra |
| "gian hàng" | Chưa có trong từ điển ánh xạ | Cần kiểm tra |

Một số ký tự trong bảng **không phân biệt được bằng mắt**. Mục 3 sẽ cung cấp các chuỗi tạo bằng mã Unicode cụ thể để bạn kiểm tra bằng máy.

Nếu GROUP BY trực tiếp trên cột nguồn, Web và WEB có thể trở thành **hai nhóm khác nhau**. Ngược lại, nếu dùng phép làm sạch quá mạnh như **xóa mọi dấu tiếng Việt, mọi dấu gạch và mọi ký tự không phải chữ cái**, các giá trị vốn khác nhau có thể bị gộp nhầm.

Cần tách bốn lớp xử lý:

1. **Đọc đúng bytes:** biết tệp dùng mã hóa ký tự nào.
2. **Chuẩn biểu diễn chuỗi:** Unicode, khoảng trắng và chữ hoa/thường.
3. **Chuẩn hóa danh mục theo nghĩa kinh doanh:** ánh xạ các bí danh hợp lệ.
4. **Kiểm định chất lượng:** những giá trị không có ánh xạ vẫn phải được ghi nhận và xử lý riêng.

## 2. Mã hóa tệp khác với chuẩn Unicode và ánh xạ danh mục

### 2.1. Encoding: biến bytes thành ký tự

Tệp CSV là tập hợp bytes. Khi đọc tệp, chương trình cần biết cách **giải mã** (decode) thành chuỗi Unicode.

Những trường hợp thường gặp:

- **UTF-8:** lựa chọn phổ biến để trao đổi CSV có tiếng Việt.
- **UTF-8 có BOM:** có thêm dấu đánh dấu ở đầu tệp; trong pandas có thể dùng encoding **utf-8-sig** để xử lý.
- **Tệp theo bảng mã cũ:** cần biết chính xác mã hóa của nguồn; không nên đoán bừa rồi ghi đè tệp.

Nếu bytes UTF-8 bị đọc bằng bảng mã không tương thích, chữ tiếng Việt có thể biến thành các ký tự méo mó (thường gọi là **mojibake**) hoặc quá trình đọc báo lỗi **UnicodeDecodeError**.

**Cách xử lý đúng:** kiểm tra tài liệu nguồn, thông tin export và mẫu bytes gốc; đọc lại bằng encoding được xác nhận. Đừng dùng phép loại dấu hay thay tất cả ký tự lạ bằng chuỗi rỗng để “chữa” dữ liệu đã giải mã sai.

Nếu tệp đã bị giải mã sai **và ghi đè mất bytes gốc**, không phải lúc nào cũng có thể khôi phục chính xác. Cần yêu cầu xuất lại từ hệ thống có thẩm quyền.

### 2.2. Unicode normalization: cùng ký tự hiển thị, nhiều biểu diễn

Unicode có thể biểu diễn một chữ có dấu theo hai cách:

- **Precomposed:** một mã ký tự hoàn chỉnh, ví dụ **á**.
- **Decomposed:** chữ **a** cộng dấu sắc kết hợp **U+0301**, nhìn trên màn hình có thể vẫn là **á**.

Hai chuỗi có thể **trông giống nhau** nhưng phép so sánh chuỗi theo từng ký tự trả về khác nhau.

Trong Python:

~~~python
import unicodedata

composed = "\u00E1"       # 'á': U+00E1
decomposed = "a\u0301"    # 'a' + dấu sắc U+0301

print(composed == decomposed)  # False
print(len(composed))           # 1
print(len(decomposed))         # 2

print(
    unicodedata.normalize("NFC", composed)
    == unicodedata.normalize("NFC", decomposed)
)
# True
~~~

**NFC** là lựa chọn mặc định hợp lý để đưa nhiều biểu diễn tương đương chuẩn về một dạng nhất quán mà vẫn bảo toàn dấu tiếng Việt. **NFD** chuyển về dạng phân tách, cũng hữu ích trong một số bài toán, nhưng phải chọn một chuẩn và sử dụng nhất quán.

**NFKC/NFKD** là các phép chuẩn hóa tương thích mạnh hơn; chúng có thể thay đổi những ký tự mang ý nghĩa riêng trong mã, tên nhãn hoặc định danh. Không tự áp dụng NFKC cho **mã sản phẩm, mã khách hàng hoặc khóa hệ thống** nếu chưa xác nhận quy tắc định danh.

### 2.3. Chuẩn hóa danh mục là một quyết định nghiệp vụ

NFC không biến **"website"** thành **"Web"**. Đó là quan hệ **bí danh → nhãn chuẩn** do chủ sở hữu dữ liệu xác nhận.

Tương tự, chuyển về chữ thường có thể giúp so sánh **"WEB"** với **"Web"**, nhưng không thể xác định chắc chắn liệu **"gian hàng"** thuộc Web, Partner hay một kênh độc lập.

Đừng nhầm:

- **Chuẩn hóa cú pháp:** bỏ khoảng trắng thừa, chuẩn NFC, thống nhất chữ hoa/thường của **nhãn phân loại**.
- **Ánh xạ ngữ nghĩa:** quyết định những giá trị nguồn nào biểu thị cùng một danh mục.
- **Gán giá trị thiếu:** quyết định dữ liệu không quan sát được có thể thay thế bằng gì. Đây là vấn đề riêng, không nên ngầm giải quyết bằng ánh xạ danh mục.

## 3. Khoảng trắng và ký tự khó nhìn

### 3.1. Khoảng trắng đầu/cuối và khoảng trắng liên tiếp

Các trường hợp phổ biến:

- **" Web "** có dấu cách ở đầu/cuối.
- **"Đối   tác"** có ba khoảng trắng giữa hai từ.
- **"App\t"** có ký tự tab cuối chuỗi.
- **" app\u00A0"** có **U+00A0** (*non-breaking space*) cuối chuỗi, thường gặp khi dán từ trang web hoặc bảng tính.

Thao tác thường dùng cho **nhãn danh mục** là:

1. Chuyển về chuẩn Unicode NFC.
2. Gộp các dãy ký tự thuộc nhóm **Unicode whitespace** về một dấu cách thông thường.
3. Bỏ khoảng trắng ở hai đầu.
4. Thống nhất chữ hoa/thường để tra từ điển.
5. Ánh xạ sang nhãn chuẩn có chữ hoa/thường phù hợp cho hiển thị.

Không mặc nhiên gộp khoảng trắng **trong mọi trường**. Đối với địa chỉ, tên pháp lý, chuỗi tự do, mã truy cập hay định danh máy, chính sách làm sạch có thể khác.

### 3.2. Zero-width space không phải khoảng trắng thông thường

**U+200B (zero-width space)** có thể tồn tại giữa hoặc cuối một chuỗi mà gần như không nhìn thấy. Các thao tác **strip()** hoặc biểu thức chính quy **\s** thông thường trong Python **không tự loại U+200B**.

Ví dụ:

~~~python
text = "đối tác\u200B"

print(text == "đối tác")   # False
print(text.strip() == "đối tác")  # False

print([f"U+{ord(ch):04X}" for ch in text[-2:]])
# ['U+0063', 'U+200B']
~~~

Nếu giá trị xuất hiện thường xuyên, có thể đưa U+200B vào **quy tắc làm sạch đã được phê duyệt** sau khi đối chiếu nguồn. Trong bài này, cố tình **không tự xóa** U+200B để minh họa việc gắn cờ **unmapped** thay vì âm thầm sửa.

Một chuỗi chứa ký tự lạ còn có thể có dấu điều khiển hoặc các dạng ký tự định dạng khác. Trước khi áp dụng một phép xóa tổng quát, hãy đánh giá nguy cơ làm hai mã khác nhau trở thành một.

### 3.3. Chữ hoa/thường: lower và casefold

Với các nhãn danh mục đơn giản, chuyển về chữ thường giúp tạo khóa tra cứu. Trong Python:

~~~python
print("WEB".lower())      # 'web'
print("WEB".casefold())   # 'web'

print("ĐỐI TÁC".casefold())  # 'đối tác'
~~~

**casefold()** là phép chuyển chữ không phân biệt hoa/thường mạnh hơn **lower()** ở một số ngôn ngữ. Trong phân loại nhãn tiếng Việt, nó thường phù hợp cho **khóa đối chiếu**, nhưng bản thân nó không xác định bí danh nghiệp vụ và có thể làm mất phân biệt cần thiết đối với các loại mã.

**Không áp dụng casefold cho customer_id nếu chữ hoa/thường là một phần định danh**, hoặc khi hệ thống nguồn yêu cầu so sánh phân biệt hoa/thường.

## 4. Bộ dữ liệu giả lập để tự kiểm tra kết quả

Để học cách xử lý chuỗi một cách có kiểm chứng, giả sử có **12 booking hoàn tất** trong cùng kỳ báo cáo, mỗi booking có **booking_id duy nhất**, **channel_raw** và **amount_vnd**.

Đây là dữ liệu bài tập, không phải số liệu doanh nghiệp. **amount_vnd** là giá trị booking giả lập; không được tự gọi là doanh thu thuần hoặc doanh thu ghi nhận kế toán nếu chưa có định nghĩa nguồn.

| booking_id | Giá trị kênh từ nguồn (mô tả) | amount_vnd |
| --- | --- | ---: |
| 000101 | " Web " | 100.000 |
| 000102 | "WEB" | 150.000 |
| 000103 | "website" | 70.000 |
| 000104 | "App" | 200.000 |
| 000105 | " app" + U+00A0 | 100.000 |
| 000106 | "mobile-app" | 50.000 |
| 000107 | "Đối tác" (NFC) | 80.000 |
| 000108 | "Đối tác" (một số dấu ở dạng tách) | 120.000 |
| 000109 | " partner " | 40.000 |
| 000110 | " " (chỉ khoảng trắng) | 90.000 |
| 000111 | "đối tác" + U+200B | 30.000 |
| 000112 | "gian hàng" | 60.000 |

Giả định từ điển ánh xạ do nghiệp vụ xác nhận:

| Khóa chuẩn hóa để so khớp | Nhãn chuẩn |
| --- | --- |
| web, website | **Web** |
| app, mobile-app | **App** |
| đối tác, partner | **Partner** |

Không có quy tắc cho **gian hàng** và chưa phê duyệt việc tự xóa U+200B. Chỉ khoảng trắng sẽ thành giá trị **missing**, không phải một kênh tên rỗng.

### 4.1. Kết quả đúng theo quy tắc đã nêu

| Nhãn chuẩn | Các booking được gán | Số booking | Tổng amount_vnd |
| --- | --- | ---: | ---: |
| **Web** | 000101–000103 | 3 | **320.000 VND** |
| **App** | 000104–000106 | 3 | **350.000 VND** |
| **Partner** | 000107–000109 | 3 | **240.000 VND** |
| **Missing** | 000110 | 1 | **90.000 VND** |
| **Unmapped** | 000111, 000112 | 2 | **90.000 VND** |
| **Tổng** | 12 booking | **12** | **1.090.000 VND** |

Trong **9 booking đã gán kênh chuẩn**, tổng tiền là **910.000 VND**. Còn **3 booking chưa có kênh hợp lệ**, trị giá **180.000 VND**.

Như vậy, tỷ lệ giá trị booking có kênh được chuẩn hóa là:

\[
\frac{910.000}{1.090.000}\times100 \approx 83{,}49\%.
\]

Đây là **chỉ số chất lượng phân loại theo giá trị**, không phải tỷ lệ chuyển đổi khách hàng.

**Quan trọng:** báo cáo tỷ trọng kênh trên **910.000 VND** chỉ mô tả **phần dữ liệu đã gán kênh**. Nếu không giải thích có 180.000 VND chưa gán, người xem dễ hiểu sai đây là cơ cấu của **toàn bộ** 1.090.000 VND.

## 5. Đọc CSV mà không làm hỏng mã hoặc tiếng Việt

### 5.1. Đặt encoding và kiểu cột từ đầu

Nếu các booking đang được lưu trong CSV đã xác nhận **UTF-8**, một bước nhập bằng pandas là:

~~~python
import pandas as pd

bookings = pd.read_csv(
    "bookings.csv",
    encoding="utf-8-sig",
    dtype={
        "booking_id": "string",
        "channel_raw": "string",
    },
    keep_default_na=False,
)
~~~

- **encoding="utf-8-sig"** đọc được UTF-8 thông thường và UTF-8 có BOM.
- **dtype={"booking_id": "string"}** giúp giữ nguyên mã như **"000101"**, không biến thành số 101.
- **channel_raw** được giữ dạng chuỗi nguồn để đối soát.
- **keep_default_na=False** không tự chuyển chuỗi như **"NA"** hoặc ô rỗng thành giá trị thiếu theo danh sách mặc định. Đổi lại, cần quy định và kiểm tra dữ liệu thiếu ở bước riêng.

Nếu CSV thực tế không phải UTF-8, cần dùng encoding **đã được xác nhận từ nguồn**, không mở rồi thử ngẫu nhiên nhiều encoding và chọn kết quả “ít lỗi nhất”.

Sau khi nhập, kiểm tra tên cột, kiểu, số dòng và một số chuỗi tiếng Việt. Nếu **Đối tác** hiển thị sai ngay sau khi đọc, hãy xử lý **mã hóa nguồn** trước khi thực hiện bước làm sạch danh mục.

### 5.2. Không sửa mã khách hàng và định danh theo cách sửa kênh

Một tên kênh là **danh mục**, thường cho phép thống nhất chữ hoa/thường. Nhưng booking_id/customer_id có thể là **khóa phân biệt từng ký tự**:

- **"000101"** không được tự biến thành số **101**.
- **"AB12"** và **"ab12"** có thể là hai mã khác nhau nếu hệ thống phân biệt hoa/thường.
- Không tự xóa dấu gạch, khoảng trắng hoặc số 0 ở đầu mã chỉ vì thao tác ấy phù hợp với tên kênh.

**Tách quy tắc cho từng cột** thay vì gọi một hàm “clean_all_strings” trên tất cả cột.

## 6. Quy trình Python/pandas hoàn chỉnh với dữ liệu tự tạo

Để người học chạy được mà không cần tải tệp bên ngoài, đoạn code dưới đây tự tạo 12 booking. Các chuỗi Unicode khó nhìn được viết bằng **escape sequence** để có kết quả lặp lại.

### 6.1. Tạo dữ liệu và khai báo quy tắc

~~~python
import re
import unicodedata

import pandas as pd

raw_channels = [
    " Web ",
    "WEB",
    "website",
    "App",
    " app\u00A0",            # NBSP
    "mobile-app",
    "Đối tác",
    "Đo\u0302\u0301i ta\u0301c",  # NFD ở một số dấu
    " partner ",
    " ",
    "đối tác\u200B",         # zero-width space
    "gian hàng",
]

amounts = [
    100_000, 150_000, 70_000,
    200_000, 100_000, 50_000,
    80_000, 120_000, 40_000,
    90_000, 30_000, 60_000,
]

df = pd.DataFrame({
    "booking_id": [f"{n:06d}" for n in range(101, 113)],
    "channel_raw": raw_channels,
    "amount_vnd": amounts,
})

aliases = {
    "web": "Web",
    "website": "Web",
    "app": "App",
    "mobile-app": "App",
    "đối tác": "Partner",
    "partner": "Partner",
}

assert len(df) == 12
assert df["booking_id"].is_unique
assert df["booking_id"].str.fullmatch(r"[0-9]{6}").all()
assert df["amount_vnd"].sum() == 1_090_000
~~~

**Từ điển aliases là quy tắc nghiệp vụ minh họa**, không phải một bộ từ điển chung cho mọi công ty. Trên hệ thống thật, nên lưu phiên bản từ điển, người phê duyệt và ngày hiệu lực; không tự thêm bí danh chưa được xác nhận.

### 6.2. Viết hàm tạo khóa danh mục để so khớp

~~~python
def normalize_category_key(value):
    """Tạo khóa tra cứu cho tên danh mục, không dùng cho mã định danh."""
    if pd.isna(value):
        return pd.NA

    text = unicodedata.normalize("NFC", str(value))

    # Gộp các khoảng trắng Unicode thông dụng thành một dấu cách.
    text = re.sub(r"\s+", " ", text).strip()

    if not text:
        return pd.NA

    return text.casefold()
~~~

Thứ tự xử lý giúp:

1. Hai biểu diễn Unicode tương đương trở thành cùng dạng NFC.
2. Các khoảng trắng dạng thông dụng, kể cả NBSP, được thống nhất.
3. Các chuỗi chỉ gồm khoảng trắng thành **pd.NA**.
4. Chữ hoa/thường được quy về một khóa so khớp.

Hàm **không tự xóa U+200B**. Điều này là chủ đích, để trường hợp chưa được phê duyệt vẫn hiện lên trong báo cáo kiểm tra.

### 6.3. Giữ giá trị gốc, gán nhãn và trạng thái chất lượng

~~~python
df["channel_key"] = df["channel_raw"].map(normalize_category_key)
df["channel_standard"] = df["channel_key"].map(aliases)

df["quality_status"] = "unmapped"
df.loc[df["channel_key"].isna(), "quality_status"] = "missing"
df.loc[df["channel_standard"].notna(), "quality_status"] = "mapped"

print(df[[
    "booking_id", "channel_raw",
    "channel_key", "channel_standard", "quality_status"
]])

print(df["quality_status"].value_counts())
# mapped      9
# unmapped    2
# missing     1
~~~

Phân biệt ba trạng thái:

- **mapped:** có khóa hợp lệ và từ điển ánh xạ được sang nhãn chuẩn.
- **missing:** chuỗi rỗng, toàn khoảng trắng hoặc đã được xác nhận là không có giá trị.
- **unmapped:** vẫn có chuỗi nhưng không tìm được ánh xạ được phê duyệt.

**Không tự đặt nhãn chuẩn thành "Unknown" ngay trong channel_standard** nếu mục tiêu là phát hiện chất lượng nguồn. Có thể hiển thị nhóm Unknown trên dashboard, nhưng phải giữ **raw**, **key** và **quality_status** để không che mất vấn đề chưa ánh xạ.

### 6.4. Kiểm tra các trường hợp đặc biệt bằng mã

~~~python
assert df.loc[0, "channel_standard"] == "Web"
assert df.loc[1, "channel_standard"] == "Web"
assert df.loc[4, "channel_standard"] == "App"

# Hai biểu diễn chữ "Đối tác" hợp nhất sau NFC.
assert df.loc[6, "channel_standard"] == "Partner"
assert df.loc[7, "channel_standard"] == "Partner"

# Không tự xóa ký tự định dạng U+200B.
assert df.loc[10, "quality_status"] == "unmapped"
assert "\u200B" in df.loc[10, "channel_raw"]

# "gian hàng" là giá trị mới: cần xác nhận nghĩa nghiệp vụ.
assert df.loc[11, "quality_status"] == "unmapped"

# Chuỗi chỉ chứa khoảng trắng không phải danh mục.
assert df.loc[9, "quality_status"] == "missing"
~~~

Nếu muốn kiểm tra sự hiện diện của ký tự không nhìn thấy trong dữ liệu thực:

~~~python
def codepoints(text):
    return [f"U+{ord(ch):04X}" for ch in str(text)]

print(codepoints(df.loc[10, "channel_raw"][-2:]))
# ['U+0063', 'U+200B']

print(repr(df.loc[4, "channel_raw"]))
# ' app\xa0' (biểu diễn U+00A0 của Python)
~~~

**repr** và danh sách code point thường hữu ích khi có hai nhãn nhìn giống nhau nhưng không thể JOIN hoặc GROUP BY đúng. Không cần xuất toàn bộ chuỗi nhạy cảm ra log; có thể kiểm tra đặc điểm ký tự trên mẫu dữ liệu được cho phép.

## 7. Đối soát số liệu trước và sau chuẩn hóa

Một quy trình làm sạch chỉ thành công khi có bằng chứng rằng **số dòng và số tiền không bị thất thoát hoặc nhân bản**.

### 7.1. Tổng theo nhóm đã ánh xạ

~~~python
mapped = df.loc[df["quality_status"] == "mapped"]

by_channel = (
    mapped
    .groupby("channel_standard", as_index=False)
    .agg(
        booking_count=("booking_id", "size"),
        amount_vnd=("amount_vnd", "sum"),
    )
    .sort_values("channel_standard")
)

print(by_channel)
~~~

Kết quả mong muốn:

| channel_standard | booking_count | amount_vnd |
| --- | ---: | ---: |
| App | 3 | 350.000 |
| Partner | 3 | 240.000 |
| Web | 3 | 320.000 |

### 7.2. Tổng hợp chất lượng và các giá trị chưa được xử lý

~~~python
status_summary = (
    df.groupby("quality_status", as_index=False)
      .agg(
          booking_count=("booking_id", "size"),
          amount_vnd=("amount_vnd", "sum"),
      )
)

unresolved = df.loc[
    df["quality_status"] != "mapped",
    [
        "booking_id", "channel_raw", "channel_key",
        "quality_status", "amount_vnd"
    ],
]

print(status_summary)
print(unresolved)

assert df["quality_status"].value_counts().to_dict() == {
    "mapped": 9,
    "unmapped": 2,
    "missing": 1,
}
assert mapped["amount_vnd"].sum() == 910_000
assert unresolved["amount_vnd"].sum() == 180_000
assert mapped["amount_vnd"].sum() + unresolved["amount_vnd"].sum() == 1_090_000
assert by_channel["booking_count"].sum() == 9
assert by_channel["amount_vnd"].sum() == 910_000
~~~

**Kiểm tra quan trọng:**

- **12 dòng trước và sau chuẩn hóa**; làm sạch danh mục bằng phép biến đổi cột **không tự xóa dòng**.
- **9 dòng mapped + 2 unmapped + 1 missing = 12**.
- **910.000 VND mapped + 180.000 VND unresolved = 1.090.000 VND**.
- **booking_id vẫn duy nhất**, và mỗi dòng chỉ có một nhãn kênh chuẩn nếu mapped.

Nếu pipeline đã mất bớt dòng nhưng tổng KPI trông hợp lý, cần dừng để kiểm tra. Tổng tiền có thể đúng tình cờ nếu một dòng bị mất và một dòng khác bị nhân đôi với giá trị tương ứng.

### 7.3. Tỷ trọng theo kênh: diễn giải đúng mẫu số

Nếu chỉ xét **những booking đã gán kênh thành công**, tỷ trọng giá trị theo kênh sẽ là:

\[
\mathrm{Share}_{c\mid mapped}
=
\frac{\mathrm{amount}_{c}}{910.000}\times100\%.
\]

Kết quả:

- **Web:** 320.000 / 910.000 ≈ **35,16%**.
- **App:** 350.000 / 910.000 ≈ **38,46%**.
- **Partner:** 240.000 / 910.000 ≈ **26,37%**.

Ba tỷ trọng cộng khoảng **99,99%** do làm tròn hai chữ số.

**Không gọi đây là cơ cấu của mọi booking** khi còn 180.000 VND chưa gán kênh. Phải nêu **tỷ lệ giá trị chưa chuẩn hóa 16,51%** và đánh giá liệu dữ liệu thiếu có tập trung ở nhóm hoặc nguồn nhất định hay không.

### 7.4. Khi nào có thể sửa giá trị không ánh xạ?

Có thể cân nhắc lập quy tắc mới, ví dụ:

- **"gian hàng" → Partner** nếu chủ sở hữu dữ liệu xác nhận đây là bí danh của kênh Partner.
- **Xóa U+200B khỏi tên kênh** nếu kiểm tra nguồn xác nhận đây là ký tự rác phát sinh do sao chép và việc xóa không gộp các danh mục có nghĩa khác nhau.

Nhưng trước khi phê duyệt, **hai dòng vẫn là unmapped**, không được tự viết lại kết quả mẫu của bài thành Partner. Mỗi lần đổi từ điển, cần ghi nhận thay đổi phiên bản và **tính lại KPI cho kỳ liên quan** nếu chính sách yêu cầu.

## 8. Quy trình tương đương bằng R

Trong R, vector **character** giữ được chữ tiếng Việt và số 0 đầu mã; **factor** có thể được tạo **sau khi danh mục đã được chuẩn hóa** để tránh biến nhãn chưa biết thành NA một cách khó phát hiện.

Ví dụ dưới đây dùng gói **stringi** để xử lý Unicode. Gói này cần có sẵn trong môi trường R; code không tự cài đặt phần mềm.

### 8.1. Tạo dữ liệu và chuẩn hóa khóa

~~~r
raw_channels <- c(
  " Web ",
  "WEB",
  "website",
  "App",
  " app\u00A0",
  "mobile-app",
  "Đối tác",
  "Đo\u0302\u0301i ta\u0301c",
  " partner ",
  " ",
  "đối tác\u200B",
  "gian hàng"
)

amount_vnd <- c(
  100000, 150000, 70000,
  200000, 100000, 50000,
  80000, 120000, 40000,
  90000, 30000, 60000
)

booking_id <- sprintf("%06d", 101:112)

# Cần có gói stringi; dùng namespace tường minh.
key <- stringi::stri_trans_nfc(raw_channels)
key <- stringi::stri_replace_all_regex(key, "\\s+", " ")
key <- stringi::stri_trim_both(key)
key <- stringi::stri_trans_tolower(key)
key[key == ""] <- NA_character_

aliases <- c(
  "web" = "Web",
  "website" = "Web",
  "app" = "App",
  "mobile-app" = "App",
  "đối tác" = "Partner",
  "partner" = "Partner"
)

channel_standard <- unname(aliases[key])

quality_status <- ifelse(
  is.na(key),
  "missing",
  ifelse(is.na(channel_standard), "unmapped", "mapped")
)

cleaned <- data.frame(
  booking_id = booking_id,
  channel_raw = raw_channels,
  channel_key = key,
  channel_standard = channel_standard,
  quality_status = quality_status,
  amount_vnd = amount_vnd,
  stringsAsFactors = FALSE
)
~~~

**Lưu ý:** stri_trans_tolower dùng quy tắc Unicode/locale của môi trường stringi. Nếu dự án có yêu cầu đặc biệt về ngôn ngữ hoặc so sánh không phân biệt chữ hoa/thường, phải cấu hình và kiểm tra lại trên tập mẫu có thẩm quyền. Đừng mặc định mọi cách casefold của Python và chuyển chữ thường của R giống nhau ở mọi ngôn ngữ.

### 8.2. Đối soát trong R

~~~r
stopifnot(
  nrow(cleaned) == 12L,
  anyDuplicated(cleaned$booking_id) == 0L,
  all(nchar(cleaned$booking_id) == 6L),
  sum(cleaned$amount_vnd) == 1090000,
  sum(cleaned$quality_status == "mapped") == 9L,
  sum(cleaned$quality_status == "unmapped") == 2L,
  sum(cleaned$quality_status == "missing") == 1L
)

mapped <- cleaned[
  cleaned$quality_status == "mapped",
  ,
  drop = FALSE
]

by_channel <- aggregate(
  amount_vnd ~ channel_standard,
  data = mapped,
  FUN = sum
)

print(by_channel)
# App       350000
# Partner   240000
# Web       320000

stopifnot(sum(mapped$amount_vnd) == 910000)

unresolved <- cleaned[
  cleaned$quality_status != "mapped",
  ,
  drop = FALSE
]

stopifnot(sum(unresolved$amount_vnd) == 180000)
~~~

R có thể dùng **dplyr** để group_by/summarise, nhưng điều cốt lõi vẫn là **đúng hợp đồng ánh xạ và đối soát tập dữ liệu**. Chuyển sang factor nên thực hiện sau khi xử lý danh mục và xác định cách biểu diễn **missing/unmapped**.

Ví dụ khi muốn hiển thị nhóm theo thứ tự Web, App, Partner:

~~~r
mapped$channel_factor <- factor(
  mapped$channel_standard,
  levels = c("Web", "App", "Partner")
)

stopifnot(!any(is.na(mapped$channel_factor)))
print(table(mapped$channel_factor))
# Web  App  Partner
#   3    3        3
~~~

Nếu tạo factor quá sớm với levels chỉ gồm Web/App/Partner trên **giá trị raw**, các dạng " WEB " hoặc "website" có thể biến thành **NA**, khiến người phân tích nhầm là nguồn thiếu kênh thay vì nhãn chưa chuẩn hóa.

## 9. Dùng SQL để phát hiện vấn đề ngay ở tầng dữ liệu

Nếu dữ liệu được quản lý trong kho SQL, thao tác đầu tiên thường không phải cập nhật hàng loạt mà là **thống kê các giá trị raw** để xem những cách viết khác nhau:

~~~sql
-- Ví dụ minh họa với bảng staging đã được xác định
-- gồm một dòng/booking và cột amount_vnd.
SELECT
    channel_raw,
    COUNT(*) AS booking_count,
    SUM(amount_vnd) AS amount_vnd
FROM booking_staging
GROUP BY channel_raw
ORDER BY booking_count DESC, channel_raw;
~~~

Câu SQL này để **kiểm tra phân phối giá trị nguồn**, không thực hiện chuẩn hóa Unicode đầy đủ. Tên bảng và schema là ví dụ, không phải một bảng có sẵn trong repository.

Một số hệ quản trị hỗ trợ TRIM, LOWER, REPLACE, hàm Unicode hoặc COLLATION, nhưng **hành vi với dấu tiếng Việt, whitespace, ký tự vô hình và độ nhạy hoa/thường khác nhau**. Không giả định phép **LOWER(TRIM(channel_raw))** sẽ giải quyết được mọi khác biệt.

Trong pipeline sản xuất, có thể duy trì một **bảng mapping được kiểm soát** gồm:

| Trường | Mục đích |
| --- | --- |
| source_system | Hệ thống phát sinh giá trị raw |
| raw_value | Giá trị nguồn cần đối chiếu |
| normalized_key | Khóa tra cứu sau quy tắc chuỗi đã phê duyệt |
| canonical_channel_id | Định danh danh mục chuẩn, ổn định qua các lần đổi tên hiển thị |
| canonical_label | Tên hiển thị của kênh |
| valid_from / valid_to | Khoảng thời gian ánh xạ có hiệu lực, nếu cần |
| mapping_version | Phiên bản quy tắc phục vụ tái lập |
| approval_status | Đã được chủ sở hữu dữ liệu xác nhận hay chưa |

Cần bảo đảm ánh xạ là **duy nhất theo khóa và thời gian hiệu lực**. Nếu một khóa có hai dòng ánh xạ cùng hiệu lực, phép **JOIN** sẽ làm nhân bản booking và doanh thu. Kiểm tra số dòng, số khóa và tổng tiền **trước/sau JOIN**.

**Không UPDATE trực tiếp cột raw trong bảng sự kiện** chỉ để báo cáo đẹp hơn. Giữ cột raw và tạo cột chuẩn hóa riêng hoặc một lớp dữ liệu đã xử lý giúp kiểm toán tốt hơn.

## 10. Không được làm sạch theo cùng một công thức cho mọi loại trường

| Loại trường | Thao tác có thể phù hợp | Rủi ro cần tránh |
| --- | --- | --- |
| **Tên kênh / danh mục** | NFC, gộp whitespace, casefold và từ điển bí danh được duyệt | Gộp nhầm hai danh mục thật |
| **Mã khách hàng / mã booking** | Giữ dạng chuỗi, kiểm tra mẫu ký tự/độ dài theo hợp đồng | Mất số 0 đầu, sửa chữ hoa/thường hoặc dấu phân cách làm đổi khóa |
| **Tên người / tổ chức** | Kiểm tra khoảng trắng và biểu diễn Unicode khi được phép | Tự xóa dấu hoặc gộp hai người/tổ chức khác nhau |
| **Địa chỉ** | Chuẩn hóa từng thành phần theo quy tắc địa lý và nguồn dữ liệu | Xóa dấu hoặc viết tắt làm mất thông tin |
| **Văn bản phản hồi tự do** | Giữ bản gốc, tạo bản xử lý phục vụ tìm kiếm hoặc NLP | Xóa dấu, emoji hay ngữ cảnh có ý nghĩa |
| **Số tiền dạng chuỗi** | Parse theo locale, đơn vị tiền và quy tắc số | Đọc sai dấu thập phân/nghìn |
| **Ngày/giờ dạng chuỗi** | Parse theo định dạng và múi giờ đã xác nhận | Đảo ngày-tháng, sai ranh giới kỳ |

Cần lưu bản gốc và **mã version pipeline**, đặc biệt nếu dữ liệu sẽ được dùng để đánh giá tác động chiến dịch, phân khúc khách hàng, ước lượng hiệu quả hoặc huấn luyện mô hình dự báo.

### 10.1. Vì sao không nên xóa hết dấu tiếng Việt?

Hai chuỗi khác nhau có thể trở nên giống nhau sau khi bỏ dấu, làm tăng nguy cơ gộp nhầm. Ngay cả khi cùng một từ tiếng Việt, việc biến **"Đối tác"** thành **"doi tac"** cũng không thay thế được việc ánh xạ chuẩn có thẩm quyền.

Nếu mục tiêu là **tìm kiếm gần đúng**, có thể xây một cột tra cứu bỏ dấu **riêng** sau khi chốt quy tắc và kiểm thử va chạm. Đừng ghi đè giá trị raw hoặc khóa chính.

### 10.2. Vì sao không nên gọi mọi giá trị lạ là "Other"?

Nhóm **Other** có thể hữu ích nếu nghiệp vụ chủ động thiết kế một danh mục khác. Nhưng **unknown** vì **chưa có ánh xạ** không đồng nghĩa với **Other** đã được phê duyệt.

Hãy phân biệt:

- **Other hợp lệ:** người dùng hoặc hệ thống đã chọn một danh mục khác có định nghĩa rõ.
- **Missing:** không có giá trị kênh.
- **Unmapped:** có giá trị kênh nhưng từ điển chưa nhận diện.
- **Invalid:** giá trị vi phạm hợp đồng định dạng hoặc không được chấp nhận.

Việc tách trạng thái giúp biết KPI sai lệch do **thiếu dữ liệu**, **danh mục mới** hay **lỗi nhập liệu**, thay vì che tất cả dưới một nhãn.

## 11. Đo chất lượng danh mục và bảo vệ KPI

Các chỉ số chất lượng nên theo dõi qua thời gian:

| Chỉ số | Định nghĩa | Ý nghĩa |
| --- | --- | --- |
| **Mapping coverage theo dòng** | Số dòng mapped / tổng số dòng trong phạm vi | Bao nhiêu booking đã gán được nhãn |
| **Mapping coverage theo giá trị** | Tổng amount_vnd mapped / tổng amount_vnd tất cả dòng | Mức độ bao phủ của KPI theo giá trị |
| **Missing rate** | Số dòng missing / tổng số dòng | Tình trạng không có dữ liệu kênh |
| **Unmapped rate** | Số dòng unmapped / tổng số dòng | Khối lượng danh mục chưa có ánh xạ |
| **Số khóa raw mới** | Số giá trị normalized_key mới trong kỳ | Dấu hiệu drift nguồn hoặc thay đổi sản phẩm |
| **Tỷ lệ thay đổi sau làm sạch** | Số dòng có khóa đã biến đổi / tổng số dòng | Mức độ không nhất quán của cách ghi |
| **Số dòng tăng sau mapping JOIN** | Số dòng sau / trước JOIN | Cảnh báo bảng mapping trùng hoặc quan hệ nối sai |

Với 12 dòng dữ liệu ví dụ:

- Mapping coverage theo dòng = **9/12 = 75%**.
- Missing rate = **1/12 ≈ 8,33%**.
- Unmapped rate = **2/12 ≈ 16,67%**.
- Coverage theo giá trị = **910.000/1.090.000 ≈ 83,49%**.

Nếu kênh chưa xác định chiếm **16,51% giá trị**, khuyến nghị “chuyển ngân sách sang App vì App đứng đầu” có thể chưa vững. Phần chưa gán kênh có thể phân bố không ngẫu nhiên và làm thay đổi thứ hạng.

**Kết nối với phân tích sâu:**

- **EDA và phân khúc:** thống kê nhóm raw và canonical, xem tỷ lệ missing/unmapped theo nguồn, thời gian, khu vực.
- **Kiểm định giả thuyết:** đảm bảo cùng quy tắc phân nhóm ở các nhánh thử nghiệm; nếu một nhánh có tỷ lệ unmapped cao hơn, kết quả có thể sai lệch chọn mẫu.
- **Dự báo:** dùng danh mục ổn định và ghi thời điểm thay đổi mapping; việc thay nhãn giữa các tháng có thể tạo đứt gãy giả trong chuỗi thời gian.
- **Khuyến nghị:** nêu rõ phần dữ liệu chưa dùng, giới hạn kết luận và những quyết định ánh xạ cần nghiệp vụ xác nhận.

### Bảng kiểm trước khi bàn giao dữ liệu đã làm sạch

1. Đã xác nhận **encoding** nguồn và đọc tiếng Việt không bị lỗi?
2. Đã giữ **bản raw** và không tự chuyển mã khách hàng thành số?
3. Đã thống nhất chuẩn Unicode và cách xử lý **whitespace** cho đúng loại cột?
4. Đã phân biệt **missing**, **unmapped**, **invalid** và nhóm Other hợp lệ?
5. Từ điển bí danh đã có **nguồn phê duyệt**, phiên bản và phạm vi hiệu lực?
6. Bảng ánh xạ có khóa **duy nhất** theo ngữ cảnh cần thiết, JOIN không nhân bản dòng?
7. Số booking, tổng tiền và khóa định danh **trước/sau** được đối soát?
8. Đã thống kê **tỷ lệ gán nhãn theo dòng và theo giá trị**?
9. Khi thay đổi quy tắc, có thể **tái lập** kết quả kỳ cũ theo mapping version?
10. Có danh sách **giá trị chưa xử lý** để chủ sở hữu dữ liệu xác nhận, không âm thầm gán nhãn?

## 12. Bài tập thực hành

Các bài tập chỉ sử dụng **dữ liệu 12 booking của mục 4** hoặc dữ kiện riêng ghi trong câu hỏi; không cộng dồn với ví dụ ở bài khác.

### Bài 1 — Nhận diện ba loại vấn đề

Giải thích sự khác nhau giữa:

1. Tệp UTF-8 bị đọc bằng bảng mã sai, tiếng Việt trở nên méo mó.
2. Hai chuỗi nhìn giống **"Đối tác"** nhưng một chuỗi dùng dấu kết hợp Unicode.
3. Hai chuỗi **"website"** và **"Web"** cùng chỉ một kênh nghiệp vụ.

Mỗi trường hợp nên xử lý ở lớp nào trong pipeline?

### Bài 2 — Khoảng trắng và ký tự không nhìn thấy

Với các giá trị **" Web "**, **" app\u00A0"**, **"đối tác\u200B"** và **" "**, cho biết khóa và trạng thái chất lượng theo hàm normalize_category_key cùng bảng aliases của mục 6.

Vì sao không được tự coi U+200B giống dấu cách thông thường trong mọi trường hợp?

### Bài 3 — Đối soát doanh thu theo kênh

Theo quy tắc đã xác nhận, hãy tính số booking và tổng amount_vnd cho Web, App, Partner. Có bao nhiêu booking và bao nhiêu VND chưa có kênh chuẩn? Tính mapping coverage theo dòng và giá trị.

### Bài 4 — Giữ định danh và tránh lỗi phân nhóm

Một người xử lý cùng lúc mọi cột chuỗi bằng công thức **strip → lower → xóa ký tự không phải chữ số/chữ cái → ép numeric khi được**. Nêu ít nhất ba trường hợp có thể làm sai customer_id, booking_id, tên người hoặc tên danh mục.

### Bài 5 — Thay đổi quy tắc bí danh

Giả sử **sau khi được phê duyệt**, "gian hàng" được thêm vào danh mục **Partner**, nhưng dòng "đối tác" + U+200B vẫn phải kiểm tra. Tính lại số booking mapped, số tiền mapped và số tiền unresolved. Những thông tin nào phải ghi trong nhật ký thay đổi mapping?

### Bài 6 — Ứng dụng trong một báo cáo A/B

Một nhánh thử nghiệm được hệ thống cũ ghi **"WEB"**, nhánh còn lại được hệ thống mới ghi **"website"**. Nếu pipeline không ánh xạ hai tên này cùng về Web, việc phân khúc kết quả theo kênh sẽ chịu rủi ro nào? Cần kiểm tra gì trước khi kiểm định hiệu quả giữa hai nhánh?

### Gợi ý tự đối chiếu

1. **Bài 1:** (1) Lỗi **decode/encoding**: đọc lại đúng bảng mã từ bytes gốc; (2) lỗi **biểu diễn Unicode**: chuẩn NFC nhất quán; (3) khác biệt **bí danh kinh doanh**: ánh xạ bằng từ điển đã phê duyệt.
2. **Bài 2:** " Web " → **web**, mapped Web; " app\u00A0" → **app**, mapped App; "đối tác\u200B" giữ U+200B ở khóa nên **unmapped**; " " → **pd.NA**, missing. Không xóa U+200B khi chưa xác định nó là ký tự rác thay vì phần của một chuỗi có nghĩa.
3. **Bài 3:** Web **3 booking, 320.000 VND**; App **3, 350.000 VND**; Partner **3, 240.000 VND**. Chưa có kênh chuẩn **3 booking, 180.000 VND**. Coverage theo dòng **9/12 = 75%**, theo giá trị **910.000/1.090.000 ≈ 83,49%**.
4. **Bài 4:** Mã **"000101"** có thể thành **101**, hai mã khác nhau có thể bị gộp sau xóa dấu/phân cách, tên người có dấu bị thay đổi, còn nhãn mới bị ép vào một nhóm sai nghĩa. Phải dùng quy tắc theo **loại trường**, không theo một công thức chung.
5. **Bài 5:** "gian hàng" thêm **1 booking, 60.000 VND** vào Partner. Mapped thành **10 booking, 970.000 VND**; unresolved còn **2 booking, 120.000 VND** (90.000 missing + 30.000 unmapped). Ghi người phê duyệt, lý do, mapping version, ngày hiệu lực, tác động KPI và khả năng tái lập báo cáo kỳ trước.
6. **Bài 6:** Cùng kênh bị tách thành hai phân khúc và có thể gắn sai khác biệt cho tác động thử nghiệm; cần đồng nhất danh mục theo từ điển trước khi so sánh, thống kê missing/unmapped theo nhánh, bảo đảm cùng cửa sổ thời gian và đơn vị phân nhóm, sau đó mới kiểm định.

## Kết luận

Xử lý chuỗi đúng trong DATA_ANALYTICS đòi hỏi phân biệt **mã hóa tệp**, **chuẩn Unicode**, **khoảng trắng** và **quy tắc danh mục**. Hãy đọc dữ liệu bằng encoding phù hợp, giữ nguyên giá trị gốc, tạo khóa chuẩn hóa Unicode/whitespace cho **đúng loại trường**, ánh xạ các bí danh đã được phê duyệt và gắn cờ rõ ràng cho các giá trị còn thiếu hoặc chưa biết. Đối soát **số dòng, tổng tiền, định danh và mức độ bao phủ ánh xạ** là điều kiện để các KPI, phân khúc, kiểm định và dự báo tiếp theo có căn cứ.
