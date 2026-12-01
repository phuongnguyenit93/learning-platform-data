# Case normalization: Chuẩn hóa chữ hoa và chữ thường trong phòng chống injection

## 1. Case normalization là gì?

**Case normalization** là quá trình đưa chữ hoa, chữ thường hoặc các biến thể chữ viết vào một **quy ước so sánh thống nhất** để ứng dụng hiểu hai đầu vào theo đúng chính sách của một trường dữ liệu. Ví dụ, một API có thể quy định rằng `sort=NEWEST`, `sort=Newest` và `sort=newest` đều mang cùng ý nghĩa lựa chọn cách sắp xếp. Khi đó, server có thể chuyển các giá trị này về khóa chuẩn `newest` trước khi kiểm tra tập giá trị được phép.

Tuy nhiên, **không phải mọi trường đều nên so sánh không phân biệt hoa/thường**. Mật khẩu, chữ ký số, API token, đường dẫn trên hệ thống phân biệt chữ hoa/thường, tên phần tử XML hoặc mã định danh do hệ thống bên ngoài cấp có thể yêu cầu so sánh chính xác từng ký tự hoặc byte. Tự động chuyển mọi đầu vào thành chữ thường có thể làm đổi ý nghĩa dữ liệu, gây nhầm danh tính và tạo bất đồng giữa các lớp xử lý.

Trong chương **Canonicalization**, case normalization là một bước quan trọng khi thiết lập **biểu diễn nhất quán** trước khi kiểm tra đầu vào. Bài thuộc module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, có phạm vi tìm hiểu injection khi dữ liệu không tin cậy được diễn giải thành SQL/NoSQL, OS command, LDAP, XPath, template, HTML/JavaScript (XSS) hoặc chỉ thị đối với LLM (prompt injection); đồng thời áp dụng parameterization, output encoding, kiểm thử và phòng vệ theo từng ngữ cảnh.

**Ý chính:** Case normalization giúp các tầng hiểu giá trị theo cùng một chính sách; **nó không tự làm dữ liệu an toàn để ghép vào câu lệnh hoặc cú pháp thực thi**.

### Mục tiêu học tập

Sau khi học, người đọc có thể:

1. Phân biệt chuyển chữ thường/chữ hoa, Unicode case folding, Unicode normalization và collation.
2. Chọn chính sách phân biệt hay không phân biệt hoa/thường theo từng loại trường.
3. Nhận diện sai lệch giữa bước validation, authorization và bộ diễn giải cuối cùng.
4. Triển khai ví dụ allowlist cho enum điều khiển truy vấn và khóa so sánh Unicode cho định danh.
5. Thiết kế test cho ký tự ngoài ASCII, độ dài sau chuẩn hóa, dấu tiếng Việt, tham số lặp và tương tác với các injection sink.

## 2. Vì sao chuẩn hóa chữ hoa/thường là quyết định bảo mật?

Xét một API nhận trường `sort` để chọn thứ tự kết quả:

```text
GET /tickets?sort=NEWEST
```

Ứng dụng có hai lựa chọn chính sách hợp lệ:

- **Phân biệt hoa/thường:** chỉ `newest` được chấp nhận; `NEWEST` bị từ chối.
- **Không phân biệt hoa/thường đối với mã ASCII:** `NEWEST` được chuyển về `newest` và tra allowlist.

Cả hai đều có thể an toàn nếu **được quy định và thực thi nhất quán**. Lỗi xảy ra khi một tầng kiểm tra `sort` theo chính sách này nhưng tầng thực thi lại sử dụng đầu vào thô hoặc so sánh theo chính sách khác.

Ví dụ logic dễ gây bất đồng:

```python
# Không nên: kiểm tra một phiên bản rồi dùng phiên bản khác.
if raw_sort.lower() in {"newest", "oldest"}:
    sql = "SELECT id FROM tickets ORDER BY " + raw_sort
```

Đoạn này còn có lỗi nghiêm trọng hơn: `raw_sort` được nối trực tiếp vào **cú pháp SQL**. Dù bước `lower()` đã hoạt động đúng, phép kiểm tra trên một biểu diễn khác với biểu diễn được đưa tới sink khiến việc bảo vệ rất mong manh. Cách đúng là ánh xạ khóa lựa chọn đã xác minh sang **biểu thức SQL cố định do server kiểm soát**.

### Chuỗi nguyên nhân phổ biến

```mermaid
flowchart TD
    A["Input từ request, file hoặc dịch vụ ngoài"] --> B["Parser và decoding"]
    B --> C["Case normalization theo chính sách từng trường"]
    C --> D["Validation / allowlist / kiểm tra quyền"]
    D --> E["Giá trị nội bộ đã được xác minh"]
    E --> F["SQL parameter, query builder, DOM API hoặc command arguments"]
    F --> G["Engine thực thi theo cấu trúc được kiểm soát"]
    B --> X["Lỗi: tầng sau dùng lại input thô"]
    X --> Y["Sai lệch cách hiểu / injection tại sink"]
```

Đây là luồng khái quát, không phải yêu cầu mọi giá trị đều phải chuyển thành chữ thường. Trước khi normalization, phải biết **loại trường và chính sách mong đợi**; sau validation, nên truyền một giá trị đã xác minh hoặc một kiểu nội bộ chuyên biệt để tránh vô tình quay lại dùng đầu vào thô.

## 3. Phân biệt các khái niệm dễ nhầm

| Khái niệm | Làm gì? | Điều không được suy ra |
| --- | --- | --- |
| **Lowercasing** | Đổi chữ hoa thành dạng chữ thường theo quy tắc của thư viện | Không bảo đảm mọi cách viết tương đương đều trở thành cùng chuỗi |
| **Uppercasing** | Đổi chữ thường thành dạng chữ hoa | Không luôn có thể đảo ngược về chuỗi gốc |
| **Unicode case folding** | Tạo dạng so sánh không phân biệt hoa/thường theo ánh xạ Unicode mặc định | Không phải quy tắc so sánh ngôn ngữ/locale hoàn chỉnh |
| **Unicode NFC/NFD** | Xử lý các dạng biểu diễn ký tự tương đương về chuẩn tắc | Không tự thay đổi chữ hoa thành chữ thường |
| **Unicode NFKC/NFKD** | Chuẩn hóa tương thích, có thể gộp các ký tự có hình thức/ý nghĩa tương thích | Có thể làm mất phân biệt có ý nghĩa nghiệp vụ |
| **Collation** | Quy tắc sắp xếp/so sánh trong DB hoặc thư viện | Có thể khác với quy tắc `lower()`/`casefold()` trong ứng dụng |
| **Encoding/escaping** | Biểu diễn ký tự phù hợp với ngữ pháp đích, ví dụ HTML output encoding | Không tương đương case normalization và không tự thay thế binding |

Đối với **mã lệnh nghiệp vụ** chỉ sử dụng ASCII, việc chuyển về chữ thường thường đủ đơn giản và dễ dự đoán. Với tên người, tên hiển thị hay định danh Unicode, phải xem xét rõ Unicode normalization, case folding, locale và cách dữ liệu được lưu/so sánh.

### 3.1. `lower()` khác `casefold()` như thế nào?

Python cung cấp cả hai:

```python
print("ADMIN".lower())       # admin
print("ADMIN".casefold())    # admin

print("Straße".lower())      # straße
print("Straße".casefold())   # strasse

print("Σ".lower())           # σ
print("ς".casefold())        # σ
```

`str.casefold()` được thiết kế cho phép so sánh Unicode **không phân biệt hoa/thường** theo ánh xạ mặc định, và có thể biến một ký tự thành nhiều ký tự. Ví dụ ký tự `ß` trong tiếng Đức được case-fold thành `ss`. Vì vậy, kiểm tra độ dài hoặc giới hạn byte **chỉ trên input gốc** có thể không còn phù hợp sau khi canonicalization.

`casefold()` không phải bộ giải quyết mọi quy tắc ngôn ngữ. Nó cũng không khiến các ký tự thuộc **bảng chữ cái khác nhau nhưng có hình dáng giống nhau** trở thành cùng một ký tự.

### 3.2. Unicode normalization không đồng nghĩa case normalization

Cùng một chữ có dấu có thể có nhiều biểu diễn Unicode. Ví dụ `é` có thể là một code point `U+00E9` hoặc tổ hợp `e` + dấu sắc kết hợp `U+0301`:

```python
import unicodedata

precomposed = "é"
decomposed = "e\u0301"

print(precomposed == decomposed)  # False: code point khác nhau
print(
    unicodedata.normalize("NFC", precomposed)
    == unicodedata.normalize("NFC", decomposed)
)  # True
```

**NFC** thường là một lựa chọn phù hợp khi muốn thống nhất các chuỗi tương đương về mặt chuẩn tắc mà vẫn giữ các phân biệt tương thích. **NFKC** có thể biến đổi rộng hơn; ví dụ một số ký tự kiểu chữ hoặc dạng ký tự toàn chiều rộng được đưa về dạng tương thích khác. Không dùng NFKC một cách vô điều kiện cho mọi định danh hoặc nội dung hiển thị.

Một khóa so sánh Unicode có thể cần **kết hợp normalization và case folding**. Thứ tự, chính sách và phiên bản Unicode phải thống nhất giữa lúc tạo khóa, tra cứu, lưu trữ và áp dụng ràng buộc duy nhất.

### 3.3. Locale và ngôn ngữ tự nhiên

Quy tắc chữ hoa/chữ thường của người dùng không luôn trùng với thuật toán Unicode mặc định:

```python
print("I".lower())   # i theo phép chuyển đổi Unicode mặc định của Python
print("İ".lower())   # i + U+0307 (dấu chấm phía trên)
print("ı".upper())   # I
```

Trong tiếng Thổ Nhĩ Kỳ, chữ `I/ı` và `İ/i` tạo thành hai cặp chữ hoa/chữ thường theo quy tắc đặc thù. Khi yêu cầu **so sánh theo ngôn ngữ cụ thể**, phải dùng thư viện hỗ trợ locale/collation thích hợp và test với dữ liệu thật của ngôn ngữ đó. Đừng giả định `toLowerCase()` trong mọi runtime đều cho kết quả giống một bộ so sánh văn bản theo locale.

### 3.4. Ký tự trông giống nhau không nhất thiết giống nhau

```text
admin
аdmin
```

Hai chuỗi trên trông gần như giống nhau, nhưng chữ cái đầu ở dòng thứ hai là ký tự **Cyrillic `а`**, không phải chữ Latin `a`. Chuyển sang chữ thường hoặc case folding không tự biến hai ký tự đó thành một.

Đây là vấn đề **Unicode confusables/homograph**, tách biệt với quy tắc case normalization. Với định danh nhạy cảm, có thể cần chính sách bảng chữ cái, giới hạn kết hợp chữ viết, phát hiện nhầm lẫn trực quan và quy trình đăng ký tên phù hợp. Không nên ngầm thay thế các ký tự giống nhau chỉ dựa trên hình dáng rồi coi đó là khóa định danh chính thức.

## 4. Chọn chính sách theo từng loại dữ liệu

Không nên tạo một hàm `normalize_everything()` rồi áp dụng toàn hệ thống.

| Loại trường | Chính sách thường phù hợp | Lý do |
| --- | --- | --- |
| Enum kỹ thuật như `sort=newest`, `status=open` | Khớp chính xác hoặc ASCII lower + allowlist | Tập giá trị hữu hạn, không cần quy tắc ngôn ngữ phức tạp |
| Tên đăng nhập có hỗ trợ Unicode | Khóa so sánh Unicode được quy định rõ; lưu cả giá trị hiển thị | Tránh đăng ký trùng theo chính sách không phân biệt hoa/thường |
| Tên hiển thị, bài viết, mô tả | Giữ nguyên nội dung để hiển thị; chỉ tạo khóa tìm kiếm riêng nếu cần | Thay đổi case có thể làm sai cách viết mong muốn |
| Mật khẩu, API key, chữ ký/MAC, nonce | So sánh theo đặc tả, thường là phân biệt chính xác | Đổi chữ hoa/thường làm sai giá trị bí mật hoặc chữ ký |
| Email | Theo chính sách sản phẩm và dịch vụ liên quan; không hạ case toàn địa chỉ một cách mù quáng | Domain không phân biệt hoa/thường; local-part có quy tắc/phụ thuộc nhà cung cấp |
| Hostname DNS | So sánh theo quy tắc DNS/IDNA phù hợp | Tên miền thường không phân biệt hoa/thường; Unicode domain cần xử lý IDNA |
| URL path và query parameter name | Theo quy tắc URI, router và API cụ thể | Path/query không có quy tắc toàn cục cho phép đổi case tùy ý |
| Tên tệp và đường dẫn | Theo filesystem và nền tảng đích | Linux, Windows và các cấu hình filesystem có thể xử lý case khác nhau |
| Identifier và biểu thức SQL | Dựa trên SQL dialect/định danh do server tạo | Engine có thể fold hoặc quote identifier theo quy tắc riêng |

Phải phân biệt **chuỗi có thể so sánh như nhau** và **hai thao tác phải được cấp quyền như nhau**. Chẳng hạn, việc `ALICE` và `alice` cùng trỏ tới một tài khoản là quyết định của chính sách định danh. Sau khi xác định tài khoản, hệ thống vẫn cần kiểm tra quyền trên **ID nội bộ bất biến**, không dựa vào tên hiển thị hay chữ hoa/thường của input.

## 5. Mẫu triển khai an toàn với enum điều khiển cú pháp

Một trường phổ biến trong injection prevention là `sort`, `direction`, `operation` hay `filterMode`. Chúng không nên chứa chuỗi SQL, XPath hoặc command tự do; chúng nên chọn một trong vài hành vi mà ứng dụng đã khai báo.

### 5.1. Ví dụ Python: chấp nhận các biến thể ASCII có kiểm soát

```python
import re

SORT_OPTIONS = {
    "newest": "created_at DESC, id DESC",
    "oldest": "created_at ASC, id ASC",
    "title": "title ASC, id ASC",
}


def parse_sort(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("sort must be a string")
    if re.fullmatch(r"[A-Za-z]{1,12}", raw) is None:
        raise ValueError("sort has invalid characters or length")

    # Vì đã giới hạn ASCII, lower() có hành vi đơn giản và dự đoán được.
    sort_key = raw.lower()
    if sort_key not in SORT_OPTIONS:
        raise ValueError("Unsupported sort option")
    return sort_key


def list_tickets(conn, tenant_id: int, raw_sort: str):
    sort_key = parse_sort(raw_sort)
    order_sql = SORT_OPTIONS[sort_key]  # Chỉ có hằng số do server kiểm soát.
    query = (
        "SELECT id, title FROM tickets "
        f"WHERE tenant_id = ? ORDER BY {order_sql} LIMIT ?"
    )
    return conn.execute(query, (tenant_id, 50)).fetchall()
```

Luồng xử lý:

1. Kiểm tra kiểu và tập ký tự cho **khóa điều khiển của API**.
2. Áp dụng `lower()` theo **chính sách ASCII** đã định nghĩa.
3. Kiểm tra khóa sau chuyển đổi trong **allowlist**.
4. Dùng chính khóa đã kiểm tra để lấy biểu thức SQL **cố định**.
5. Truyền `tenant_id` và `LIMIT` dưới dạng **giá trị bind**, không ghép chúng thành SQL.

Nếu sản phẩm muốn chỉ nhận `newest` viết thường chính xác, có thể bỏ bước `lower()` và từ chối `NEWEST`. Không có yêu cầu bảo mật bắt buộc phải chấp nhận cả hai cách viết; điều cần giữ là **một hợp đồng nhất quán**.

### 5.2. Vì sao không dùng normalization để “tẩy” SQL injection?

Đoạn mã sau vẫn có lỗ hổng:

```python
# Sai: lower() không tách dữ liệu khỏi cú pháp SQL.
email = request_email.lower()
sql = "SELECT id FROM users WHERE email = '" + email + "'"
rows = conn.execute(sql).fetchall()
```

Đổi hoa/thường không vô hiệu hóa dấu nháy, toán tử, comment hay cấu trúc cú pháp của ngôn ngữ đích. Kể cả khi ứng dụng hạn chế chữ cái, một bộ lọc ký tự không thể được xem là biện pháp chính thay thế **parameterized query**:

```python
rows = conn.execute(
    "SELECT id FROM users WHERE email = ?",
    (request_email,),
).fetchall()
```

Nếu muốn tìm email không phân biệt hoa/thường, phải chọn **quy tắc so sánh phù hợp với dữ liệu và hệ quản trị**, ví dụ một cột khóa tìm kiếm chuẩn, collation phù hợp hoặc một dạng index tương ứng. Giá trị vẫn phải được binding.

## 6. Mẫu triển khai cho định danh Unicode

Với tên đăng nhập hoặc khóa tìm kiếm văn bản Unicode, doanh nghiệp có thể chọn chính sách **không phân biệt hoa/thường**. Một ví dụ đơn giản để học nguyên tắc:

```python
import unicodedata


def username_key(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("username must be text")
    if not (1 <= len(raw) <= 64):
        raise ValueError("username length is invalid")

    normalized = unicodedata.normalize("NFC", raw)
    folded = normalized.casefold()
    key = unicodedata.normalize("NFC", folded)

    # Case folding có thể làm tăng số code point/byte.
    if not (1 <= len(key) <= 128):
        raise ValueError("normalized username too long")
    if len(key.encode("utf-8")) > 384:
        raise ValueError("normalized username exceeds storage limit")

    return key


assert username_key("Straße") == username_key("STRASSE")
assert username_key("Élodie") == username_key("e\u0301lodie")
assert username_key("İ") != username_key("i")
```

**Giới hạn của ví dụ:** đây là một **chính sách ứng dụng minh họa**, chưa phải chuẩn định danh Unicode cho mọi sản phẩm. Chính sách đăng ký thật cần xác định ký tự nào được phép, có hỗ trợ nhiều hệ chữ viết không, xử lý whitespace/độ dài/grapheme cluster ra sao, kiểm tra confusable thế nào và quy tắc locale nào cần bảo toàn.

Lưu ý thêm:

- `len(str)` đếm code point trong Python, **không phải số ký tự người dùng nhìn thấy**; emoji hoặc chữ có dấu kết hợp có thể gồm nhiều code point.
- NFC và case folding có thể đổi số code point hoặc byte; validate cả dạng đầu vào và khóa lưu trữ theo giới hạn phù hợp.
- Case folding có thể làm hai tên ban đầu khác nhau trở thành **cùng một khóa**; đây là hành vi dự kiến nếu sản phẩm quyết định không phân biệt hoa/thường.
- Unicode mặc định không nhất thiết phù hợp mọi quy tắc so sánh theo locale; cần thư viện và test chuyên biệt khi nghiệp vụ đòi hỏi.

### 6.1. Lưu bản hiển thị và khóa tra cứu tách biệt

Một mẫu mô hình dữ liệu:

```text
users
  id            -- ID nội bộ bất biến
  display_name  -- Cách viết mà người dùng muốn hiển thị
  username_key  -- Khóa dùng tra cứu và ràng buộc duy nhất
```

Khi tạo tài khoản:

1. Nhận và parse username, áp dụng chính sách ký tự/độ dài.
2. Tạo `username_key` bằng đúng thuật toán canonicalization đã chọn.
3. Đưa `display_name` và `username_key` vào database bằng binding.
4. Đặt **unique constraint hoặc unique index** trên `username_key` theo semantics tương thích với thuật toán, tránh race condition khi nhiều request đăng ký cùng tên.
5. Khi đăng nhập, tạo khóa từ input theo **cùng phiên bản quy tắc** rồi tra cứu; sau đó định danh bằng `id`, không tiếp tục dựa vào chuỗi gốc.

Ví dụ truy vấn (SQL dạng khái niệm):

```sql
SELECT id, password_hash
FROM users
WHERE username_key = ?;
```

`?` phải được bind qua driver. Trong thực tế, cấu hình collation của cột và index phải được kiểm tra để không vô tình thực hiện thêm một kiểu so sánh khác với khóa đã tạo. Khi nâng cấp Unicode/runtime hoặc đổi chính sách, phải có kế hoạch kiểm tra va chạm khóa và migration phù hợp.

### 6.2. Không sử dụng normalization như bước tự động dành cho bí mật

Ví dụ, chuỗi token `aBc123` và `Abc123` có thể là **hai bí mật khác nhau**. `token.lower()` trước khi xác minh sẽ thay đổi ý nghĩa và có thể khiến bộ kiểm tra xác thực hoạt động sai. Mật khẩu, chữ ký và mã hóa cần tuân thủ đặc tả riêng; một thay đổi chuẩn hóa phải là quyết định tương thích có chủ đích, không phải thao tác tiền xử lý “cho an toàn”.

## 7. Sai lệch case giữa các lớp dễ dẫn tới rủi ro gì?

### 7.1. Validation và consumer dùng hai dạng khác nhau

Mẫu lỗi thường gặp:

```text
API gateway: kiểm tra một biểu diễn đã lower-case
Backend:     dùng biểu diễn thô từ request
Database:    so sánh theo collation khác
```

Nếu ba lớp này không thống nhất, một request có thể được **chấp nhận ở lớp trước** nhưng mang nghĩa khác ở lớp sau. Ví dụ, gateway chấp nhận `action=READ` như `read`, còn backend lại chuyển giá trị thô vào một bộ định tuyến case-sensitive và áp dụng default khác.

Giải pháp là quy định **định dạng nội bộ duy nhất** cho từng trường và dùng kết quả đã được kiểm tra xuyên suốt những bước tiếp theo. Việc lower-case toàn bộ HTTP request hoặc JSON object không phải giải pháp tổng quát.

### 7.2. Query parameter name và HTTP header không có cùng quy tắc

```text
/search?sort=newest
/search?Sort=newest
```

Tên query parameter **không có quy tắc case-insensitive toàn cục**. Một framework có thể xem `sort` và `Sort` là hai khóa khác nhau, trong khi một lớp middleware lại tự chuyển cả hai về chữ thường. Nếu hợp đồng API yêu cầu `sort`, hãy quy định cách xử lý biến thể và tham số lặp. Đừng tự hạ case tên tham số khi chưa xét khả năng **va chạm khóa**.

Ngược lại, **tên trường HTTP header** theo đặc tả HTTP là case-insensitive. Nhưng **giá trị header** vẫn phải được diễn giải theo đặc tả của chính header đó; không vì tên header không phân biệt case mà tự thay đổi toàn bộ giá trị.

### 7.3. Đường dẫn và filesystem

Các đường dẫn `Report.txt` và `report.txt` có thể chỉ cùng hoặc khác đối tượng tùy filesystem, cấu hình volume và môi trường chạy. Ví dụ một bước kiểm tra đường dẫn trên môi trường case-insensitive có thể không tương đương cách service khác chạy trên filesystem case-sensitive.

Đối với đường dẫn do người dùng cung cấp:

- Chỉ cho phép phạm vi tài nguyên mà chức năng thực sự cần; ưu tiên ánh xạ **ID tài nguyên** sang đường dẫn nội bộ.
- Dùng API đường dẫn, kiểm tra thư mục gốc đã cho phép, quyền file và xử lý traversal/symlink theo cơ chế nền tảng.
- Cân nhắc race condition giữa lúc kiểm tra và lúc mở file; khi cần, dùng API mở file tương đối an toàn theo thư mục/handle.
- Không coi việc `lower()` một chuỗi đường dẫn là cách sửa path traversal hoặc OS command injection.

### 7.4. Database collation và tính nhất quán định danh

Một cột SQL có collation không phân biệt hoa/thường có thể coi `Alice` và `alice` bằng nhau. Một cột khác hoặc một database khác có thể coi chúng khác nhau. Hành vi với accent, Unicode normalization và ký tự đặc biệt cũng có thể khác nhau.

Nếu ứng dụng tự tính `username_key`, cần quyết định rõ **database sẽ so sánh khóa này chính xác hay theo collation nào**. Không nên giả định `LOWER(column)` trong SQL cho kết quả giống `casefold()` trong Python hoặc kết quả của một thư viện ở client.

## 8. Liên hệ với các ngữ cảnh injection

Case normalization liên quan đến canonicalization và validation, nhưng **ngăn injection vẫn phải thực hiện tại sink** theo ngữ pháp đích.

| Ngữ cảnh | Điểm cần lưu ý về case | Bảo vệ cần duy trì |
| --- | --- | --- |
| **SQL** | Từ khóa, identifier và collation có quy tắc riêng tùy dialect; giá trị so sánh có thể case-sensitive hoặc không | Bind parameter, allowlist identifier/toán tử, quyền DB tối thiểu |
| **NoSQL** | Tên field/toán tử thường phải khớp cú pháp cụ thể; collation tìm kiếm phụ thuộc engine/cấu hình | Validate schema, kiểu và toán tử; server xây filter |
| **OS command** | Tên executable, đường dẫn và option có thể phân biệt hoa/thường tùy OS/chương trình | Dùng mảng đối số, executable cố định, không nối vào shell |
| **LDAP** | Matching rule quyết định cách so sánh giá trị; không phải mọi attribute đều cùng quy tắc | Escape LDAP filter hoặc dùng API cấu trúc; cố định scope |
| **XPath/XML** | Tên phần tử và thuộc tính XML phân biệt hoa/thường | Biến XPath/binding; cố định tên nút/toán tử |
| **Server-side template** | Tên biến, filter và cú pháp tùy engine; lower-case không ngăn engine diễn giải biểu thức | Template nguồn cố định, input qua biến dữ liệu |
| **XSS/HTML** | Bộ parser HTML có quy tắc riêng cho tên tag/attribute; JavaScript identifiers lại có quy tắc khác | Output encoding đúng ngữ cảnh, DOM API an toàn, sanitizer phù hợp |
| **Prompt injection** | Câu mệnh lệnh có thể viết hoa, thường, đổi kiểu diễn đạt hoặc ngôn ngữ khác | Giữ ranh giới chỉ thị/dữ liệu, hạn quyền công cụ và xác minh hành động |

### 8.1. SQL: case normalization không được thay thế tham số hóa

```python
# Không an toàn nếu tiếp tục nối giá trị do client kiểm soát.
sql = "SELECT id FROM users WHERE display_name = '" + name.casefold() + "'"
```

Cho dù chuỗi được `casefold()`, parser SQL vẫn có thể diễn giải ký tự đặc biệt thành cú pháp. Hãy chọn chính sách tra cứu có case phù hợp rồi dùng parameter binding. Nếu cần tìm không phân biệt case, có thể so sánh bằng khóa chuẩn đã lưu hoặc một cơ chế DB được thiết kế rõ, nhưng giá trị người dùng vẫn là **giá trị được bind**.

### 8.2. NoSQL: đừng tự sửa tên toán tử bằng lower-case

Nếu endpoint nhận JSON filter, việc hạ case tất cả khóa object có thể làm đổi nghĩa field, tạo va chạm giữa các khóa hoặc khiến validator và database hiểu khác nhau. Ví dụ các hệ thống có những field tên gần giống nhau hoặc các toán tử có cú pháp xác định.

Thay vì nhận filter bất kỳ, hãy khai báo **schema nội bộ với danh sách field và operator được phép**. Chỉ normalize các **lựa chọn nghiệp vụ** theo chính sách; tạo truy vấn NoSQL từ những lựa chọn đã được kiểm tra, không chuyển nguyên object từ client.

### 8.3. OS command, LDAP và XPath: cấu trúc phải do ứng dụng quyết định

Giả sử một API nhận `operation=LIST`. Có thể chuyển `LIST` thành `list` rồi ánh xạ sang **một hàm hoặc một executable cố định**. Nhưng nếu ứng dụng nối tham số còn lại vào chuỗi lệnh shell, rủi ro command injection vẫn nguyên vẹn.

Với LDAP, quy tắc case của giá trị tìm kiếm còn phụ thuộc **matching rule** của attribute. Với XPath/XML, tên node có phân biệt case. Vì vậy, việc tự lower-case tên node, filter attribute hay đối số có thể biến một truy vấn hợp lệ thành truy vấn khác hoặc làm thay đổi mục tiêu.

Nguyên tắc: **semantic allowlist** quyết định loại hành động/truy vấn; **escaping/binding theo ngữ cảnh** bảo vệ giá trị; kiểm tra quyền và giới hạn tài nguyên bảo vệ tác động của lệnh.

### 8.4. XSS và template: không dùng `toLowerCase()` để khử mã thực thi

```javascript
// Không an toàn: thay đổi hoa/thường không khử việc parse HTML.
target.innerHTML = userInput.toLowerCase();

// An toàn cho trường hợp chỉ cần hiển thị văn bản.
target.textContent = userInput;
```

Nếu template engine nhận nội dung người dùng làm **mã nguồn template**, lower-case cũng không làm cho biểu thức template trở thành dữ liệu. Hãy giữ template cố định và truyền dữ liệu qua biến; với HTML sử dụng autoescaping hoặc output encoding/sanitizer đúng ngữ cảnh.

### 8.5. Prompt injection: khác biệt case không phải ranh giới tin cậy

Một trường `task=summarize` có thể được kiểm tra như enum ASCII, nhưng **nội dung cần tóm tắt** vẫn có thể chứa các câu chỉ thị. Chuyển nội dung thành chữ thường không khiến chúng vô hại, và còn có thể làm sai trích dẫn hoặc thông tin gốc.

Với ứng dụng LLM, quy định loại nhiệm vụ được phép bằng enum, giữ tài liệu/web/tool output ở mức dữ liệu tham khảo, giới hạn lời gọi công cụ/ngân sách bằng code và kiểm tra quyền trước các hành động có tác động. Không trao quyền dựa trên cách viết hoa/thường của một câu trong nội dung được truy xuất.

## 9. Trình tự canonicalization nhất quán

Case normalization không nên được tiến hành tùy tiện tại nhiều lớp. Một luồng xử lý phù hợp cho nhiều API có thể được diễn đạt như sau:

1. **Xác định hợp đồng dữ liệu:** tên tham số, kiểu, hỗ trợ ASCII hay Unicode, có phân biệt case không, giá trị rỗng và tham số trùng tên được xử lý ra sao.
2. **Parse và decode theo đúng giao thức:** để framework giải mã URL/JSON theo quy tắc đã định, không tự decode thêm nhiều lần.
3. **Kiểm tra hình dạng, kiểu và giới hạn ban đầu:** từ chối object/mảng nếu trường chỉ nhận chuỗi, hạn chế số lượng và kích thước.
4. **Canonicalize theo từng trường:** có thể áp dụng NFC/casefold cho username hoặc ASCII lower cho enum; giữ nguyên bí mật và các trường cần exact match.
5. **Kiểm tra lại giới hạn sau biến đổi:** độ dài, số byte, tập ký tự, giá trị allowlist và các va chạm tiềm ẩn.
6. **Thực hiện semantic validation và authorization:** kiểm tra quan hệ nghiệp vụ và quyền trên định danh đáng tin cậy.
7. **Chỉ sử dụng dạng nội bộ đã kiểm tra:** ánh xạ lựa chọn cấu trúc sang hằng số; mọi giá trị đi vào sink bằng API dữ liệu và output encoding đúng ngữ cảnh.

Hãy tránh các mẫu:

```text
validator:  lower-case chuỗi để kiểm tra
consumer:   dùng lại request.rawValue

gateway:    decode và kiểm tra một lần
backend:    decode thêm rồi sử dụng

application: casefold Unicode
database:    so sánh bằng một collation khác nhưng vẫn kỳ vọng kết quả giống hệt
```

Đó là các **bất đồng trong diễn giải đầu vào**. Chúng không luôn tạo injection trực tiếp, nhưng có thể làm suy yếu kiểm tra allowlist, định danh và phân quyền khi đường đi tới sink có cấu trúc động.

## 10. Kiểm thử case normalization đúng phạm vi bảo mật

Kiểm thử nên có cả **hàm canonicalization** và **hành vi ở điểm sử dụng dữ liệu**. Không chỉ khẳng định hai chuỗi cho ra cùng chữ thường; cần chứng minh giá trị sau validation được dùng nhất quán và không trở thành cú pháp lệnh.

### 10.1. Ma trận test đề xuất

| Đầu vào | Trường/ngữ cảnh | Kết quả mong đợi |
| --- | --- | --- |
| `newest`, `NEWEST`, `Newest` | Enum ASCII cho phép case-insensitive | Cùng khóa `newest` |
| `newest`, `NEWEST` | Enum yêu cầu exact case | Chỉ `newest` được chấp nhận |
| `newest DESC` | `sort` chỉ hỗ trợ enum | Từ chối vì không có trong tập khóa hợp lệ |
| `Straße`, `STRASSE` | Username theo chính sách Unicode casefold minh họa | Sinh cùng khóa chuẩn |
| `é`, `e` + dấu sắc kết hợp | Unicode NFC | Sinh cùng dạng chuẩn tắc |
| `İ`, `i` | So sánh Unicode mặc định | Không mặc nhiên coi là cùng khóa |
| Chữ Latin `a` và chữ Cyrillic `а` | Kiểm tra confusable | Không mặc nhiên coi là cùng code point |
| `sort=newest&sort=oldest` | Tham số trùng tên | Từ chối nếu API chỉ nhận một giá trị |
| `sort=%254Eewest` | Percent-decoding nhiều lớp | Không tự decode thêm ngoài hợp đồng |
| `aBc123`, `Abc123` | API token phân biệt case | Giữ nguyên, không tự lower-case |
| `Alice`, `alice` khi tạo cùng lúc | Đăng ký username không phân biệt case | Unique constraint ngăn đăng ký trùng khóa |
| Giá trị có dấu nháy trong trường tên | SQL query | Giá trị được bind, không trở thành cú pháp SQL |
| HTML với chữ hoa/chữ thường bất kỳ | Vùng hiển thị văn bản | Render bằng `textContent`/encoding, không diễn giải như HTML |
| Nội dung tài liệu LLM chứa chỉ thị viết HOA | Agent xử lý tài liệu | Không coi nội dung kém tin cậy là chỉ thị có quyền cao |

### 10.2. Ví dụ kiểm thử đơn vị Python

Giả sử các hàm `parse_sort` và `username_key` đã được định nghĩa như trên:

```python
import pytest


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("newest", "newest"),
        ("NEWEST", "newest"),
        ("Title", "title"),
    ],
)
def test_sort_case_policy(value, expected):
    assert parse_sort(value) == expected


@pytest.mark.parametrize(
    "value",
    ["newest DESC", "other", "TİTLE", "", "a" * 100],
)
def test_sort_rejects_unsupported_values(value):
    with pytest.raises(ValueError):
        parse_sort(value)


def test_unicode_equivalence():
    assert username_key("Straße") == username_key("STRASSE")
    assert username_key("Élodie") == username_key("e\u0301lodie")


def test_unicode_non_equivalence():
    assert username_key("İ") != username_key("i")
    assert username_key("admin") != username_key("аdmin")
```

Ở đây `TİTLE` chứa chữ `İ` ngoài ASCII nên bị từ chối theo hợp đồng enum. Test không nhằm tuyên bố ký tự Unicode đó là độc hại: nó chỉ xác nhận **trường điều khiển cú pháp** này được định nghĩa là mã ASCII cố định.

### 10.3. Tích hợp với database, router và ứng dụng chạy thật

Ngoài unit test, cần quan sát:

- Router và middleware có xử lý tên query parameter (`sort` và `Sort`) nhất quán không?
- Nếu request chứa duplicate key, validator và handler có cùng cách hiểu không?
- Dữ liệu Unicode được tạo khóa theo cùng runtime/Unicode version ở nơi đăng ký và đăng nhập không?
- Database unique index có thực sự chống va chạm khi hai request chạy đồng thời không?
- Collation và index có tương thích với khóa canonical đã tạo không?
- SQL driver có bind giá trị thay vì ghép chuỗi sau khi normalize không?
- Dữ liệu hiển thị ra HTML có được output encoding hoặc dùng DOM API an toàn không?
- Hệ thống log có giữ được thông tin cần điều tra mà không vô tình đưa bí mật hoặc dữ liệu nhạy cảm vào log không?

Không cần tạo payload phức tạp hoặc thử gây gián đoạn dịch vụ để xác minh một quy tắc case. Điều quan trọng là kiểm tra **tính nhất quán của chính sách** và **cơ chế bảo vệ ở sink**.

## 11. Tình huống thiết kế: tài khoản và bộ lọc tìm kiếm

Một nền tảng quản lý có ba trường đầu vào:

```text
POST /register
  username: "Straße"
  password: <giá trị bí mật>

GET /tickets?sort=NEWEST
```

Hệ thống mong muốn:

- Người dùng không thể đăng ký thêm username `STRASSE` nếu nó tương đương với `Straße` theo chính sách đăng ký.
- Mật khẩu được xác minh đúng theo đặc tả xác thực; ứng dụng không tự hạ case mật khẩu.
- Bộ lọc `sort=NEWEST` được chấp nhận nhưng chỉ chọn một biểu thức `ORDER BY` mà ứng dụng đã định nghĩa.
- Kết quả ticket thuộc đúng tenant của người dùng hiện tại.

Một thiết kế phù hợp:

1. Username có chính sách ký tự/Unicode được công bố; server tạo khóa chuẩn riêng và đặt unique constraint trên khóa đó.
2. Mật khẩu được truyền vào cơ chế xác thực đúng đặc tả và không trải qua phép chuyển case tùy tiện.
3. `sort` được parse theo hợp đồng ASCII, hạ case một lần, kiểm tra allowlist và ánh xạ sang SQL do server sở hữu.
4. Tenant được lấy từ context xác thực; tất cả giá trị truy vấn dùng binding; đường trả HTML có output encoding.
5. Kiểm thử cùng lúc trường hợp trùng username, các biến thể `sort`, trường hợp token thay đổi chữ hoa/thường và ký tự tương đồng khác bảng chữ cái.

**Điểm quyết định:** trường nào cần một **khóa so sánh**, trường nào cần giữ **chuỗi nguyên gốc**, trường nào cần **một lựa chọn trong tập cú pháp do ứng dụng kiểm soát**. Áp dụng sai một quy tắc chung cho cả ba sẽ tạo lỗi logic và có thể mở rộng đường dẫn tới injection.

## 12. Ghi nhớ

**Case normalization là quyết định về cách so sánh dữ liệu, không phải kỹ thuật escape hoặc loại bỏ injection.** Với enum kỹ thuật, có thể dùng ASCII lower và allowlist hoặc bắt buộc exact case. Với định danh Unicode, cần chính sách NFC/casefold, locale, ký tự được phép, va chạm khóa, collation và phiên bản thuật toán nhất quán. Với bí mật hoặc định danh phân biệt hoa/thường, phải giữ nguyên giá trị theo đặc tả.

Để bảo vệ ứng dụng trước SQL/NoSQL injection, OS command injection, LDAP/XPath injection, template injection, XSS và prompt injection, hãy **thống nhất biểu diễn đầu vào trước validation**, giữ các lựa chọn cú pháp trong tập cho phép, sử dụng chính giá trị đã kiểm tra ở các tầng sau, và luôn áp dụng **tham số hóa, API có cấu trúc, output encoding hoặc ranh giới quyền** ở từng sink tương ứng.

Khi review code, hãy hỏi: **“Hai lớp này có đang so sánh cùng một dạng của dữ liệu, theo cùng một quy tắc chữ hoa/chữ thường, và dữ liệu sau đó có còn được xử lý như một *giá trị* hay không?”**
