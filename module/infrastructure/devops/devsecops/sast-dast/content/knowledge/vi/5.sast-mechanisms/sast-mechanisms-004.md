# Phân tích luồng dữ liệu và lan truyền dữ liệu không tin cậy

## 1. Vấn đề SAST cần giải quyết: dữ liệu đi đến đâu?

Hãy xét một endpoint tìm kiếm người dùng nhận tham số `email` từ HTTP request. Một hàm đọc tham số, hàm tiếp theo chuẩn hóa khoảng trắng, hàm khác tạo câu truy vấn và cuối cùng gửi truy vấn tới cơ sở dữ liệu. Mỗi hàm nhìn riêng lẻ có thể trông đơn giản. Rủi ro chỉ lộ rõ khi ghép các bước thành một **đường đi dữ liệu**.

Trong phân tích bảo mật tĩnh **SAST (Static Application Security Testing)**, nhóm kỹ thuật **data-flow analysis** theo dõi cách một giá trị được tạo ra, gán, truyền qua biểu thức và lời gọi hàm, rồi được sử dụng. **Taint analysis** là một cách phân tích luồng dữ liệu có định hướng bảo mật: gắn nhãn dữ liệu từ nguồn chưa được tin cậy (*untrusted source*) và xác định liệu dữ liệu đó có đi vào một vị trí nhạy cảm (*sink*) mà không qua phép bảo vệ phù hợp hay không.

Đây là kiến thức trọng tâm của chương **Cơ chế SAST** trong module **DEVSECOPS_SAST_DAST**. Module giúp phân biệt SAST với **DAST (Dynamic Application Security Testing)**, lựa chọn phương pháp tìm lỗ hổng trong mã nguồn và ứng dụng đang chạy, đọc kết quả, xác minh cảnh báo sai và tích hợp công cụ **Semgrep, CodeQL, ZAP** vào CI/CD. Bài này đi sâu vào cơ chế bên trong SAST để người học hiểu *vì sao một rule tạo cảnh báo* và *vì sao một số đường đi không được công cụ tìm thấy*.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích các khái niệm **source**, **sink**, **propagator**, **sanitizer**, **validator** và **taint path**.
2. Theo dõi dữ liệu không tin cậy qua biến, chuỗi, nhánh điều kiện và nhiều hàm.
3. Phân biệt phân tích theo mẫu cú pháp với phân tích luồng dữ liệu và hiểu vai trò của AST, CFG, lời gọi hàm.
4. Xác định khi nào một dữ liệu đã được xử lý an toàn **đối với một ngữ cảnh cụ thể**, thay vì coi mọi hàm “sanitize” là đủ.
5. Đọc finding có đường đi `source → sink`, xác minh kết quả và phân loại false positive/false negative có căn cứ.
6. Phác thảo rule taint đơn giản bằng Semgrep và cách sử dụng CodeQL để phân tích sâu hơn.

## 2. Hai ví dụ nhìn giống nhau nhưng có rủi ro khác nhau

Giả sử ứng dụng Python sử dụng API của driver SQLite. Đoạn code đầu tiên là ví dụ **không an toàn**, đã lược bỏ phần tạo kết nối, xử lý lỗi và xác thực:

```python
from flask import request

def find_user_unsafe(db):
    email = request.args.get("email", "")
    normalized = email.strip()
    sql = f"SELECT id FROM users WHERE email = '{normalized}'"
    return db.execute(sql).fetchall()
```

Biến `email` đến từ client; `strip()` loại khoảng trắng ở đầu/cuối nhưng không biến giá trị thành thành phần SQL an toàn; phép nội suy `f"...{normalized}..."` đưa dữ liệu vào **cấu trúc lệnh SQL**. Đây là một đường đi có nguy cơ **SQL injection**.

Đoạn thứ hai giữ đầu vào dưới dạng dữ liệu, tách khỏi cú pháp câu lệnh:

```python
def find_user_safe(db):
    email = request.args.get("email", "").strip()
    return db.execute(
        "SELECT id FROM users WHERE email = ?",
        (email,),
    ).fetchall()
```

Với SQLite, `?` là placeholder và đối số thứ hai chứa giá trị được bind. Driver khác có thể dùng placeholder khác. Lưu ý **tham số hóa các giá trị** không tự động xử lý tên bảng/cột động; phần định danh SQL nếu phải chọn động cần dùng allowlist và API phù hợp.

Hai ví dụ có cùng **source** là `request.args.get("email")`, cùng hành vi tìm kiếm dự kiến, nhưng khác nhau ở cách dữ liệu đi vào **sink** `db.execute(...)`. Công cụ có khả năng taint analysis cố gắng phân biệt **giá trị không tin cậy được lắp vào câu lệnh** với **giá trị được truyền như tham số**.

## 3. Các thành phần của một mô hình taint

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
**Source** | Điểm phát sinh dữ liệu mà mô hình bảo mật coi là chưa tin cậy. | Tham số HTTP, body JSON, cookie, header, message từ queue, file tải lên. |
**Taint label** | Nhãn cho biết dữ liệu có nguồn gốc hoặc đặc tính cần kiểm soát. | `USER_INPUT`, `SECRET`, `UNTRUSTED_URL` trong mô hình của rule. |
**Propagator** | Phép toán/lời gọi chuyển nhãn taint từ giá trị đầu vào sang đầu ra. | Gán biến, nối chuỗi, format, trả về từ hàm `normalize()`. |
**Sink** | Vị trí sử dụng mà dữ liệu không tin cậy có thể gây vấn đề nếu xử lý sai. | Truy vấn SQL động, thực thi shell, xây URL gọi nội bộ, render HTML. |
**Sanitizer / barrier** | Cơ chế mà mô hình coi là đã xử lý hoặc ngăn dòng dữ liệu nguy hiểm cho **một sink/ngữ cảnh xác định**. | Parameterized SQL, encoding đúng ngữ cảnh xuất HTML, allowlist chặt. |
**Validator** | Kiểm tra dữ liệu có đáp ứng điều kiện mong đợi hay không. | Chỉ chấp nhận giá trị `asc`/`desc` trong một lựa chọn sắp xếp. |
**Taint path / trace** | Chuỗi bước giải thích cách dữ liệu di chuyển từ source đến sink. | `request → variable → helper() → SQL string → execute()`. |

Từ **“không tin cậy”** không đồng nghĩa đầu vào chắc chắn chứa mã độc; nó là nhãn biểu thị **chưa thể dựa vào nguồn này để giả định an toàn**. Một email hợp lệ vẫn là dữ liệu chưa tin cậy khi nó đến từ client.

Tương tự, **“sink”** không mặc định là API xấu. `db.execute()`, `subprocess.run()` hoặc hàm render template đều là công cụ bình thường. Rủi ro phụ thuộc **dữ liệu truyền vào, cách gọi API và ngữ cảnh**.

### 3.1. Dạng biểu diễn cơ bản

```mermaid
flowchart LR
    S["Source: HTTP email"] --> A["Biến email"]
    A --> B["strip() / chuẩn hóa"]
    B --> C["Nối vào chuỗi SQL"]
    C --> K["Sink: db.execute(sql)"]
    K --> R["Finding: có đường taint đáng ngờ"]
```

Một bộ phân tích tĩnh thường bắt đầu bằng tập **source**, lan truyền nhãn qua những thao tác đã biết và tạo finding khi nhãn tới **sink** tương ứng mà không qua cơ chế an toàn được mô hình hóa.

## 4. Phân tích theo cú pháp khác gì phân tích luồng dữ liệu?

### 4.1. Chỉ so khớp mẫu

Một rule đơn giản có thể tìm lời gọi `eval(...)` hoặc chuỗi `subprocess.run(..., shell=True)`. Loại kiểm tra này hữu ích vì nhanh và có thể chỉ ra ngay vị trí mã nguy hiểm.

Nhưng giả sử input được đọc tại hàm A, truyền qua B rồi mới dùng tại C. Một rule chỉ tìm `request.args` gần `db.execute` có thể bỏ sót đường đi xa; ngược lại, nó có thể cảnh báo sai nếu dòng được dùng tại sink đã được tham số hóa.

### 4.2. AST: hiểu cấu trúc mã

**Abstract Syntax Tree (AST)** mô tả cấu trúc cú pháp thay cho việc chỉ tìm chữ. Ví dụ:

```python
sql = "SELECT id FROM users WHERE email = '" + email + "'"
```

AST thể hiện thao tác gán, phép cộng chuỗi, biến `email` và các hằng. Trình phân tích có thể nhận diện phép nối ngay cả khi developer thay đổi khoảng trắng hoặc xuống dòng.

AST là nền tảng quan trọng nhưng **chưa tự nó giải quyết** đường đi dữ liệu giữa nhiều nhánh và hàm.

### 4.3. CFG: các đường thực thi khả dĩ

**Control Flow Graph (CFG)** biểu diễn thứ tự thực thi có thể xảy ra: nhánh `if/else`, vòng lặp, `return`, `throw`, xử lý ngoại lệ. CFG cho biết phép gán nào có thể xảy ra trước một lần sử dụng.

```python
def search(db, raw, use_unsafe_path):
    if use_unsafe_path:
        query = "SELECT id FROM users WHERE email = '" + raw + "'"
    else:
        query = "SELECT id FROM users WHERE active = 1"
    return db.execute(query).fetchall()
```

Một nhánh tạo câu SQL từ dữ liệu không tin cậy, nhánh còn lại tạo SQL cố định. Nếu công cụ không chứng minh được nhánh nguy hiểm không thể chạy, nó có thể xem giá trị `query` tại điểm hội tụ là **có khả năng bị taint**.

### 4.4. Data flow: giá trị đến từ đâu

Phân tích luồng dữ liệu diễn giải cách giá trị của biến ở mỗi vị trí đến từ các phép gán và biểu thức. Khi hai nhánh hợp lại, mô hình cần kết hợp thông tin từ nhiều đường (còn gọi là **join/merge**).

Mô tả tối giản:

```text
IN[n]  = thông tin taint có thể đến nút n
OUT[n] = transfer(n, IN[n])

IN[n]  = hợp nhất OUT[p] của các nút tiền nhiệm p
         (theo quy tắc join của mô hình)
```

Đây là cách nhìn khái niệm, **không phải thuật toán đầy đủ của Semgrep hay CodeQL**. Thực tế còn có aliasing, đối tượng, exception, side effect, context sensitivity và các giới hạn của công cụ.

### 4.5. Call graph và phân tích nhiều hàm

**Call graph** thể hiện quan hệ gọi hàm để công cụ kết nối dữ liệu đi vào tham số, giá trị trả về, field đối tượng hoặc lời gọi tiếp theo. Một phân tích **interprocedural** có thể lần từ source ở hàm controller qua các helper rồi đến sink ở data-access layer.

Không phải mọi công cụ, mọi rule hoặc mọi phiên bản đều hỗ trợ cùng mức phân tích **giữa hàm, giữa file, hoặc giữa service**. Một đường truyền qua HTTP/message broker đến chương trình khác đặc biệt khó khôi phục đầy đủ chỉ bằng cách quét một repository.

## 5. Lan truyền dữ liệu không tin cậy qua nhiều hàm

Ví dụ sau cố ý đặt source và sink cách nhau:

```python
from flask import request

def read_email():
    return request.args.get("email", "")

def normalize_email(email):
    return email.strip().lower()

def make_sql(email):
    return f"SELECT id FROM users WHERE email = '{email}'"

def find_users(db):
    raw = read_email()
    cleaned = normalize_email(raw)
    statement = make_sql(cleaned)
    return db.execute(statement).fetchall()
```

Mặc dù biến đã đi qua hàm `normalize_email()`, nhãn chưa tin cậy **vẫn phải được giữ** nếu hàm chỉ `strip()` và `lower()`. Sơ đồ trace:

```mermaid
flowchart TD
    A["read_email(): request.args.get"] --> B["raw"]
    B --> C["normalize_email(raw)"]
    C --> D["cleaned: vẫn chưa tin cậy"]
    D --> E["make_sql(cleaned)"]
    E --> F["statement: SQL chứa input"]
    F --> G["db.execute(statement)"]
```

Một finding hợp lý sẽ giúp developer lần được **tại sao `statement` phụ thuộc vào request**, không chỉ chỉ ra dòng `execute()`. Một số công cụ báo đường đi chi tiết; công cụ khác chỉ đưa ra vị trí source, sink hoặc các bước gần đúng.

### 5.1. Luồng truyền trực tiếp và gián tiếp

| Kiểu truyền | Ví dụ | Ghi chú |
|---|---|---|
Gán biến | `b = a` | `b` thường giữ taint của `a`. |
Nối chuỗi | `s = "prefix:" + a` | Chuỗi kết quả thường có taint. |
Format | `s = f"hello {a}"` | Giá trị `a` ảnh hưởng nội dung `s`. |
Hàm trả về | `b = normalize(a)` | Cần mô hình hoặc nội dung hàm để biết có lan truyền không. |
Container | `items.append(a)`; `b = items[0]` | Tùy khả năng theo dõi phần tử/alias và thao tác trên collection. |
Thuộc tính đối tượng | `obj.email = a`; đọc `obj.email` | Phụ thuộc phân tích field và alias. |
Callback/lambda | Truyền input vào callback xử lý ở nơi khác | Thường khó hơn nếu lời gọi động hoặc framework tự kích hoạt callback. |
Lưu rồi đọc lại | Request → database → worker → sink | Đây là **stored flow**; thường cần nhiều mô hình hoặc nhiều thành phần. |

Khi một phép biến đổi **không loại bỏ khả năng gây nguy hiểm tại sink**, dữ liệu không nên được coi là an toàn chỉ vì đã được “xử lý”.

### 5.2. Data flow và control flow không hoàn toàn giống nhau

Xét:

```python
if user_input == "admin":
    role = "admin"
else:
    role = "viewer"
```

Biến `role` không được gán trực tiếp bằng chuỗi `user_input`, nhưng lựa chọn nhánh phụ thuộc input. Đây là **luồng thông tin gián tiếp qua điều khiển (implicit/control-flow dependency)**. Nhiều bộ taint analysis thông thường tập trung theo dõi luồng dữ liệu rõ ràng (*explicit data flow*) và có thể không xem `role` là bị taint theo cùng cách.

Đối với logic phân quyền, cần kiểm tra **quy tắc ra quyết định và dữ liệu định danh đáng tin cậy**, không suy luận rằng một phép quét taint không có finding nghĩa là phân quyền đã đúng.

## 6. Source: xác định chính xác ranh giới tin cậy

Một source không nhất thiết là form HTML. Dữ liệu không tin cậy có thể đi vào ứng dụng từ nhiều ranh giới:

| Nhóm source | Ví dụ | Câu hỏi cần đặt |
|---|---|---|
HTTP | Query parameter, path variable, JSON body, header, cookie | Client có khả năng thay đổi giá trị này không? |
Upload/file | Tên file, metadata, nội dung JSON/CSV/XML | Có giới hạn định dạng, quyền và kích thước không? |
Queue/event | Sự kiện từ hệ thống bên ngoài hoặc service khác | Ai gửi? Có xác thực/chữ ký và schema không? |
Database/cache | Nội dung từng được người dùng hoặc đối tác ghi vào | Dữ liệu “đã lưu” có thật sự đáng tin cho sink mới không? |
Environment/config | Biến môi trường, file cấu hình, secret store | Nguồn và quyền sửa là gì? Nhãn có thể là secret thay vì input độc hại. |
API bên thứ ba | URL, webhook, dữ liệu phản hồi từ đối tác | Hợp đồng và mức tin cậy đối với các trường dữ liệu thế nào? |

Taint là **một chính sách phân tích**. Quy tắc tìm SQL injection có thể coi `request.args.get(...)` là source và `cursor.execute(query)` là sink. Quy tắc phát hiện **lộ bí mật** lại dùng secret/config làm source và log/HTTP response làm sink. Không có một danh sách source–sink áp dụng y hệt mọi bài toán.

Nếu developer định nghĩa hàm wrapper:

```python
def user_parameter(name):
    return request.args.get(name, "")
```

rule chỉ nhận `request.args.get(...)` có thể cần khả năng phân tích qua hàm `user_parameter` hoặc mô hình source cho wrapper. Đây là một nguyên nhân thường gặp của **false negative** nếu phạm vi phân tích bị giới hạn.

## 7. Sink: mức nguy hiểm phụ thuộc ngữ cảnh

Ví dụ về các nhóm sink:

| Sink | Dữ liệu không tin cậy có thể gây ra | Biện pháp bảo vệ thường phù hợp |
|---|---|---|
SQL động: `execute(sql)` | SQL injection khi input tạo nên cấu trúc câu lệnh. | Parameterized query cho giá trị; allowlist cho identifier động. |
Lệnh hệ điều hành | Command injection khi input trở thành một phần cú pháp shell. | Tránh shell khi không cần; truyền mảng đối số và kiểm soát executable/argument theo ngữ cảnh. |
HTML/DOM | XSS khi output được diễn giải là HTML/JS ngoài ý muốn. | Output encoding đúng **ngữ cảnh** và API render an toàn. |
URL HTTP phía server | SSRF khi client chi phối host/đích gọi mạng. | Allowlist điểm đến, kiểm soát DNS/redirect, network egress policy. |
Đường dẫn file | Path traversal hoặc truy cập tài nguyên sai phạm vi. | Canonicalize, giới hạn trong root, kiểm tra symlink và quyền file. |
Log có dữ liệu từ client | Log injection hoặc lộ thông tin. | Ghi log có cấu trúc, bảo vệ dữ liệu nhạy cảm, giới hạn độ dài và định dạng. |
Response/log cho bí mật | Tiết lộ secret/API key hoặc dữ liệu nhạy cảm. | Data classification và tránh xuất dữ liệu ngoài vùng được phép. |

**Không đánh giá sink chỉ theo tên API.** Ví dụ `cursor.execute("SELECT ... WHERE id = ?", (user_id,))` là đường dùng tham số; `cursor.execute(f"... {user_id} ...")` lại có rủi ro khác. Một rule đánh dấu toàn bộ `execute()` là nguy hiểm sẽ tạo nhiều nhiễu.

## 8. Sanitizer, validator và ranh giới “an toàn”

### 8.1. Sanitizer là thứ xử lý đúng ngữ cảnh

Một sanitizer/barrier trong mô hình có thể làm đầu vào không còn nguy hiểm **cho sink được xét**. Ví dụ bind parameter là cách bảo vệ khi đưa **giá trị** vào truy vấn SQL; HTML escaping có thể phù hợp khi đưa văn bản vào **nội dung HTML**; allowlist enum có thể phù hợp cho phần `ORDER BY` được lựa chọn.

Ngược lại, các thao tác này **không tự đủ** để giải quyết SQL injection:

```python
email = request.args.get("email", "")
email = email.strip().lower()        # Chỉ chuẩn hóa
email = email.replace("'", "")      # Lọc ký tự thủ công, không bảo đảm an toàn SQL
sql = f"SELECT id FROM users WHERE email = '{email}'"
```

Lọc một số ký tự nguy hiểm thường bỏ sót biến thể, encoding hoặc cách diễn giải theo ngữ cảnh. Khi lựa chọn được, hãy sử dụng API **tách cấu trúc lệnh khỏi dữ liệu**.

### 8.2. Validator không nhất thiết loại bỏ taint

Validation có thể rất hữu ích: giới hạn độ dài, kiểu dữ liệu, miền giá trị hoặc allowlist. Tuy nhiên, công cụ phân tích chỉ có thể coi một validator là barrier nếu **quy tắc và điều kiện kiểm tra đủ chặt** cho sink.

Ví dụ phần sắp xếp động có thể sử dụng allowlist:

```python
allowed_sort_columns = {
    "created": "created_at",
    "name": "display_name",
}
requested_sort = request.args.get("sort", "created")
sort_column = allowed_sort_columns.get(requested_sort, "created_at")
sql = f"SELECT id, display_name FROM users ORDER BY {sort_column}"
```

`sort_column` chỉ nhận một trong các **hằng số định danh SQL do server sở hữu**, nên mẫu này khác với nội suy trực tiếp `requested_sort`. Phần dữ liệu lọc khác của câu SQL vẫn phải được bind parameter khi cần. Validator phức tạp hoặc helper custom có thể không được bộ phân tích nhận diện, dẫn đến cảnh báo sai cần xem xét.

### 8.3. Bảo vệ ở một sink không bảo vệ mọi sink

Giả sử `html.escape(text, quote=True)` được sử dụng đúng để đưa chuỗi vào phần nội dung HTML. Kết quả đó **không tự động bảo đảm an toàn** khi ghép trực tiếp vào đoạn JavaScript, CSS, URL hoặc các ngữ cảnh khác. Cũng không thể dùng `html.escape()` để thay cho parameterized SQL.

Tương tự, chỉ kiểm tra input là URL HTTPS không đủ ngăn SSRF nếu server có thể gọi endpoint nội bộ, redirect đến đích cấm hoặc đi tới địa chỉ khác sau DNS resolution.

Một mô hình taint tốt cần phân biệt loại source/taint, loại sink và **khả năng bảo vệ tương ứng**, thay vì có duy nhất một nhãn “sanitized” cho mọi ngữ cảnh.

## 9. Theo dõi taint qua các nhánh và dữ liệu đã lưu

### 9.1. Nhánh an toàn và nhánh không an toàn

```python
def query_user(db, email, use_safe_query):
    if use_safe_query:
        return db.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,),
        ).fetchall()

    sql = f"SELECT id FROM users WHERE email = '{email}'"
    return db.execute(sql).fetchall()
```

Nếu một nhánh dùng parameterized query nhưng nhánh kia tạo SQL động, **toàn bộ hàm chưa chắc an toàn**. Scanner cần xem có khả năng đi đến nhánh thứ hai trong điều kiện triển khai hay không. Nếu cờ `use_safe_query` luôn là `True` trong một cấu hình cụ thể, code nguy hiểm có thể chưa thể truy cập tại runtime, nhưng vẫn tồn tại trong codebase và cần đánh giá.

### 9.2. Dữ liệu đã lưu vẫn có thể không tin cậy

Ví dụ người dùng đăng một đoạn mô tả, ứng dụng lưu vào database, sau đó admin dashboard đọc mô tả và đưa thẳng vào `innerHTML` mà không escaping/sanitization đúng ngữ cảnh. Lỗ hổng có thể là **stored XSS**.

```text
HTTP input -> database (lưu text) -> truy vấn ở màn hình khác
   -> render HTML/DOM thiếu bảo vệ -> sink
```

Trong codebase lớn, phân tích tĩnh có thể phải kết nối nhiều file, ngôn ngữ, service và xử lý dữ liệu lưu trữ. Một số scanner không mô hình hóa toàn bộ đường đi này; không có finding không chứng minh nó an toàn.

### 9.3. Alias và biến đổi phức tạp

```python
payload = {"email": request.args.get("email", "")}
same_reference = payload
value = same_reference["email"]
```

Ở đây `payload` và `same_reference` tham chiếu tới cùng dictionary. Công cụ cần hiểu alias và truy cập phần tử để theo dõi nguồn `request.args` tới `value`.

Khả năng theo dõi alias, container, thuộc tính đối tượng, phép biến đổi mã hóa/giải mã, callback hoặc reflection phụ thuộc engine và rule. Có công cụ ưu tiên tính bao phủ (chấp nhận nhiều false positive), có công cụ ưu tiên độ chính xác hoặc hiệu năng (chấp nhận bỏ sót đường khó).

## 10. Một finding taint được tạo như thế nào?

Chuỗi xử lý có thể hình dung:

```mermaid
flowchart TD
    A["Đọc source code / tạo biểu diễn chương trình"] --> B["Xác định source theo rule/query"]
    B --> C["Lan truyền nhãn qua biểu thức và hàm"]
    C --> D{"Đến sink được mô hình hóa?"}
    D -- "Không" --> N["Không có finding theo đường này"]
    D -- "Có" --> E{"Có barrier hợp lệ theo model?"}
    E -- "Có" --> S["Đường này được xem là an toàn theo model"]
    E -- "Không hoặc chưa nhận diện" --> F["Tạo finding + path/bằng chứng"]
    F --> G["Reviewer xác minh ngữ cảnh thực"]
```

Các điểm quan trọng:

- Rule **định nghĩa phạm vi**: loại source, loại sink, phép lan truyền/barrier, ngôn ngữ và framework.
- Công cụ dùng biểu diễn tĩnh để ước lượng đường đi; một đường taint có thể là **khả dĩ trong mô hình** nhưng không xảy ra ở deployment cụ thể.
- Nếu source/sink hoặc wrapper chưa được mô hình hóa, công cụ có thể **không tạo finding** dù lỗi thật tồn tại.
- Nếu sanitizer được viết đúng nhưng rule không hiểu, công cụ có thể cảnh báo **false positive**.
- Mức độ `High` hoặc `Warning` do rule gán không tự chứng minh khả năng khai thác thực tế.

### 10.1. Đọc trace theo từng bước

Khi một báo cáo hiển thị đường đi, người review nên tìm:

1. **Source thực sự là gì?** Đầu vào có do client/đối tác tác động không? Có quyền kiểm soát nào trước đó?
2. **Giá trị nào đang lan truyền?** Chuỗi nguyên bản, đường dẫn đã chuẩn hóa, URL, hay một hằng từ allowlist?
3. **Từng bước truyền có hợp lý?** Có bước nào đã đổi giá trị thành hằng an toàn, bind parameter hay nhánh bất khả thi?
4. **Sink đang xử lý như thế nào?** Đối số thứ nhất của `execute()` là câu SQL động hay câu SQL cố định? Có phần khác chịu taint không?
5. **Đường đi có tới được ở runtime?** Endpoint có triển khai, được router gọi, có cần quyền hoặc flag nào?
6. **Có bằng chứng đủ để sửa?** Có thể đưa ra cách sửa tại nguồn và test hồi quy phù hợp không?

## 11. Thực hành Semgrep: mô hình source, sink và lan truyền

**Semgrep** là một lựa chọn SAST để chạy rule trên mã nguồn. Với `mode: taint`, một rule có thể mô tả source và sink; engine theo dõi các phép lan truyền mà nó hỗ trợ. Hãy xem rule sau như **ví dụ học tập tối giản** cho Python/Flask, không phải bộ rule production hoàn chỉnh:

```yaml
rules:
  - id: demo.flask-query-to-sql
    languages: [python]
    severity: WARNING
    mode: taint
    message: "Dữ liệu từ HTTP request có thể đi vào chuỗi truy vấn SQL."
    pattern-sources:
      - pattern: request.args.get(...)
      - pattern: request.args[...]
    pattern-sinks:
      - patterns:
          - pattern: $CURSOR.execute($QUERY, ...)
          - focus-metavariable: $QUERY
```

**Cách đọc rule:**

- Hai `pattern-sources` mô tả những cách lấy query parameter.
- `$CURSOR.execute($QUERY, ...)` tìm lời gọi `execute` có câu lệnh trong đối số đầu.
- `focus-metavariable: $QUERY` khiến kiểm tra taint tập trung vào biểu thức truy vấn, **không đánh đồng giá trị bind parameter ở đối số khác với SQL động**.
- `severity: WARNING` là mức gán cho quy tắc này, không phải mức tác động đã xác minh.

Lưu ý: ví dụ chỉ nhận tên API theo mẫu. Nó có thể bỏ sót `request.form`, `request.json`, wrapper tự viết, ORM API khác hoặc driver có signature khác. Nó cũng chưa mô hình hóa các barrier và phép biến đổi đặc thù. Tính chính xác/độ bao phủ thực tế phụ thuộc phiên bản Semgrep và cấu trúc ứng dụng; cần thử bằng các ca dương tính/âm tính phù hợp trước khi áp dụng gate CI.

Nếu lưu ví dụ rule trên thành `rules/sql-taint.yml` trong một dự án thử nghiệm **do nhóm quản lý**, có thể chạy:

```bash
# Lệnh minh họa; cần cài Semgrep CLI và lưu rule YAML phù hợp.
semgrep scan --config rules/sql-taint.yml .

# Ghi kết quả máy có thể đọc được để review và lưu artifact.
semgrep scan --config rules/sql-taint.yml \
  --json --output semgrep-results.json .
```

Tên đường dẫn `rules/sql-taint.yml` là **giả định cho môi trường thực hành**. Bài học này không tạo tệp đó trong repository. Nên pin phiên bản công cụ, xác nhận rule hoạt động với framework đang dùng và lưu kết quả cùng commit SHA.

### 11.1. Test rule bằng ca dương tính và âm tính

Một bộ test nhỏ cho rule nên có ít nhất:

| Trường hợp | Cấu trúc mẫu | Kỳ vọng |
|---|---|---|
Dương tính trực tiếp | `db.execute(f"...{request.args.get('x')}...")` | Cảnh báo nếu mẫu được parser/engine nhận diện. |
Dương tính qua helper | Request → `strip()` → `make_sql()` → `execute()` | Cảnh báo nếu phân tích hỗ trợ đường đi này. |
Âm tính SQL tham số | `db.execute("... WHERE x = ?", (user_input,))` | Không cảnh báo tại phần SQL cố định; cần quan sát rule thực tế. |
Âm tính allowlist | `ORDER BY` từ một tập hằng số được kiểm soát | Không cảnh báo nếu model nhận diện được tính an toàn. |
Âm tính không có nguồn HTTP | `db.execute("SELECT 1")` | Không cảnh báo theo rule này. |

Nếu âm tính an toàn bị báo, hãy xem **đường trace và cách định nghĩa sink** trước khi thêm sanitizer. Nếu dương tính không được báo, hãy xem source/sink có khớp không, phạm vi phân tích liên hàm và loại API thực tế.

### 11.2. Tránh suppress cảnh báo một cách rộng

Ví dụ dùng query được parameterize nhưng tool vẫn báo vì rule đặt sink là `execute(...)` không phân biệt đối số. Cách cải thiện đầu tiên là **sửa rule/model** để chọn đúng đối số truy vấn, hoặc thêm mô hình đã được kiểm chứng.

Chỉ suppress từng trường hợp khi có căn cứ về ngữ cảnh, lưu owner, lý do và thời hạn xem lại. Tắt toàn bộ quy tắc vì một false positive sẽ khiến các đường đi nguy hiểm khác bị bỏ sót.

## 12. CodeQL: phân tích đường đi và query có ngữ nghĩa

**CodeQL** biểu diễn code thành một database có thể truy vấn. Các query bảo mật sử dụng thông tin về cấu trúc chương trình, lời gọi hàm và mô hình luồng dữ liệu để xác định những đường đi đáng nghi. Với những truy vấn hỗ trợ đường đi, kết quả có thể được biểu diễn như **path-problem** trong báo cáo SARIF để người review theo dõi các bước giữa source và sink.

Các khái niệm cần nắm khi dùng CodeQL:

- **Local data flow:** luồng dữ liệu trong phạm vi cục bộ, thường đơn giản hơn và có thể phân tích nhanh hơn.
- **Global data flow:** theo dõi xa hơn qua lời gọi hàm hoặc cấu trúc chương trình tùy ngôn ngữ/model.
- **Taint tracking:** xét các phép biến đổi mà kết quả có thể tiếp tục mang nguồn gốc không tin cậy, kể cả khi hai giá trị không còn “bằng nhau” về nội dung.
- **Additional flow steps / barriers:** các mô hình bổ sung cho framework, thư viện, helper nội bộ và các điểm cắt đường taint.

Quy trình CLI khái quát cho một dự án Python:

```bash
# Tạo database phân tích từ source Python trong thư mục hiện tại.
codeql database create codeql-db \
  --language=python --source-root=.

# Chạy bộ query có sẵn và xuất kết quả SARIF.
codeql database analyze codeql-db codeql/python-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

Các tên query pack/suite, mô hình dữ liệu và cú pháp mở rộng có thể khác theo phiên bản CodeQL và cách cài đặt; dùng pack phù hợp với ngôn ngữ, dependency và quy trình build hiện có. Với ngôn ngữ cần biên dịch, việc tạo database thường phải thu thập thông tin build đúng cách.

**Điều cần kiểm tra trong báo cáo:** query ID, loại vấn đề, vị trí source/sink, các bước của đường đi (nếu query cung cấp), trạng thái sanitizer và đoạn code quanh sink. Một finding SARIF chỉ có điểm lỗi mà không có path không nên bị diễn giải là công cụ đã chứng minh đầy đủ mọi bước lan truyền.

### 12.1. Khi nào cần thêm mô hình cho framework nội bộ?

Giả sử dự án có:

```python
def get_untrusted_query(name):
    return custom_request_context.query(name)
```

Nếu thư viện/framework nội bộ chưa được model nhận biết, công cụ có thể không coi kết quả này là source. Người phụ trách có thể viết model/extension theo khả năng CodeQL hoặc Semgrep ở phiên bản đang dùng, bổ sung rule/query cho wrapper này và kiểm tra bằng tập ví dụ.

Việc model hóa cần **được kiểm thử**, vì mở rộng quá mức một source hoặc sink có thể khiến số lượng cảnh báo sai tăng mạnh, còn mô hình hẹp quá có thể che các đường đi thật.

## 13. Phân biệt false positive, false negative và phát hiện chưa đủ dữ liệu

| Tình huống | Phân loại có thể phù hợp | Điều cần xác minh |
|---|---|---|
Rule báo taint đi vào SQL nhưng thực tế giá trị dùng làm bind parameter | **False positive** nếu nguồn lỗi đã được bảo vệ đúng tại sink | Signature thực tế, vị trí đối số, driver và code đã chạy. |
Rule báo SQL động từ HTTP, endpoint thực sự gọi đường này | **Finding hợp lệ cần xử lý** | Có parameterization, allowlist hoặc cơ chế khác đủ an toàn không? |
Không thấy finding dù input đi qua helper tới `execute(f"...")` | Có thể là **false negative** | Wrapper source, phân tích liên hàm, sink/mô hình có khớp hay không. |
Code ở nhánh có feature flag tắt trên staging | **Cần đánh giá khả năng tiếp cận**, không kết luận ngay | Flag có thể bật ở môi trường khác hoặc tương lai? |
Scanner không phân tích được một thư viện/nguồn | **Chưa được bao phủ** | Công cụ có báo lỗi extractor, parse error, unsupported language? |
Input được kiểm tra `isalpha()` trước khi đưa vào một sink | **Cần đánh giá theo ngữ cảnh** | Điều kiện này thực sự chặn loại dữ liệu nguy hiểm nào? |

Khi triage, tránh hai lối tắt:

1. **“Đã có hàm validate nên an toàn.”** Phải xem hàm kiểm tra điều gì và sink cần điều kiện gì.
2. **“Không tái hiện bằng ZAP nên SAST báo sai.”** DAST có thể chưa tới endpoint, bị WAF chặn, thiếu phiên đăng nhập hoặc không tạo đúng input; cần đối chiếu đúng phạm vi.

### 13.1. Hồ sơ triage mẫu

Một báo cáo dễ kiểm chứng nên ghi:

```text
Finding ID: demo.flask-query-to-sql
Commit/build: <commit-hash>
Source: request.args.get("email") tại handler
Path: handler -> normalize_email -> make_sql -> db.execute
Sink: đối số SQL query tại db.execute
Guardrail đã biết: chỉ strip/lower, không tham số hóa
Khả năng tới runtime: endpoint thuộc route có thể truy cập trong staging
Phạm vi còn thiếu: quyền truy cập và tác động dữ liệu cần xác minh
Hướng sửa: dùng parameterized query, thêm regression test
Kết quả sau sửa: chạy lại SAST và ca API được cấp phép
```

Một review có bằng chứng như vậy giúp tránh việc chỉ copy mức độ cảnh báo do scanner tạo ra mà chưa hiểu nguyên nhân.

## 14. Kết hợp SAST data flow với DAST và CI/CD

Data-flow analysis có giá trị lớn trong giai đoạn **lập trình và review pull request**: trước khi ứng dụng chạy, công cụ đã có thể phát hiện mẫu code nguy hiểm. DAST kiểm tra ứng dụng đã triển khai: endpoint có thật sự nhận input, phản hồi và các lớp proxy/WAF/gateway biểu hiện như thế nào.

```mermaid
flowchart LR
    A["Developer / PR"] --> B["Semgrep / CodeQL"]
    B --> C["Review source–sink trace"]
    C --> D["Build và deploy staging"]
    D --> E["ZAP + API security tests"]
    E --> F["Xác minh và sửa code"]
    F --> G["Thêm regression + cập nhật model"]
    G -. "PR tiếp theo" .-> A
```

Ví dụ:

- Semgrep hoặc CodeQL phát hiện tham số `email` chảy tới câu SQL ghép chuỗi trong service.
- Trên staging, ZAP kiểm tra endpoint nhưng request nghi vấn nhận `403` do WAF. Điều này chỉ xác nhận lớp WAF đã chặn **request đó**; không chứng minh backend đã tham số hóa SQL.
- Developer sửa bằng bind parameter và thêm test theo hành vi nghiệp vụ. SAST chạy lại để xem trace nguy hiểm đã biến mất theo rule; DAST xác minh endpoint vẫn hoạt động đúng với đầu vào hợp lệ và kiểm thử trong phạm vi được cho phép.

### 14.1. Gợi ý chính sách pipeline

| Giai đoạn | Nên làm | Điều cần tránh |
|---|---|---|
IDE/commit | Chạy rule SAST có tỷ lệ nhiễu thấp để phản hồi sớm. | Xem finding chưa triage là bằng chứng khai thác chắc chắn. |
Pull request | Chạy Semgrep/CodeQL, lưu SARIF/JSON, so sánh finding mới, review trace. | Chặn toàn bộ PR theo một rule thô chưa được thử với codebase. |
Build | Xác nhận database/query pack chạy đúng, không có parse/extractor error đáng kể. | Coi scanner lỗi hoặc thiếu coverage là “0 issue”. |
Staging | Triển khai app, có dữ liệu test và phạm vi DAST được cấp phép. | Bỏ qua WAF/auth/routing khi diễn giải phản hồi. |
Sau deploy | DAST có kiểm soát và security API tests ở sink quan trọng. | Dùng một đợt quét DAST thay cho phân tích luồng dữ liệu trong source. |
Triage/release | Ưu tiên lỗi đã xác minh, sửa tận nguồn và có test hồi quy. | Suppress hàng loạt vì một cảnh báo sai. |

Lưu cùng finding các thông tin **commit SHA, scanner version, rule/query version, trạng thái bao phủ, quyết định triage**. Với đường đi bảo mật quan trọng, cập nhật rule/model khi team thêm wrapper hoặc framework mới.

## 15. Bài thực hành và câu hỏi tự đánh giá

### 15.1. Bài thực hành: xác định source, propagation và sink

Đọc đoạn code (chỉ minh họa):

```python
from flask import request

def get_name():
    return request.args.get("name", "")

def build_query(name):
    return "SELECT id FROM users WHERE display_name = '" + name + "'"

def lookup(db):
    value = get_name()
    normalized = value.strip()
    query = build_query(normalized)
    return db.execute(query).fetchall()
```

**Yêu cầu:**

1. Đánh dấu source, các bước lan truyền và sink.
2. Giải thích vì sao `strip()` không phải sanitizer cho SQL injection.
3. Viết cách sửa bằng `db.execute("SELECT id ... WHERE display_name = ?", (normalized,))` theo API SQLite.
4. Dự đoán điều gì xảy ra nếu rule chỉ định nghĩa `request.args.get` nhưng không theo được giá trị trả về từ `get_name()`.
5. Cho biết DAST có thể xác minh thêm điều gì khi endpoint đã chạy, và vì sao không thể dùng một lần quét không có alert để khẳng định mã nguồn an toàn.

**Gợi ý đối chiếu:** source là `request.args.get("name")`; `get_name()`, `value`, `strip()`, `normalized`, `build_query()` và `query` tạo đường lan truyền; sink nhạy cảm là **đối số truy vấn động** của `db.execute(query)`. Cách sửa cần tách giá trị `normalized` khỏi cấu trúc câu lệnh.

### 15.2. Một số câu hỏi cần trả lời được

1. Khác nhau thế nào giữa `data flow` và `taint analysis`?
2. Vì sao một source có thể không phải dữ liệu HTTP?
3. Một giá trị đã đi qua `lower()`, `trim()` hoặc `hash()` có đương nhiên an toàn với mọi sink không?
4. Vì sao rule đặt sink là toàn bộ `execute(...)` có thể báo nhầm parameterized query?
5. `AST`, `CFG`, `call graph` hỗ trợ các phần nào của bài toán lan truyền?
6. Khi không tìm thấy finding trong code dùng wrapper tùy biến, nên kiểm tra những giới hạn nào?
7. Tại sao WAF trả `403` không phải bằng chứng để bỏ qua một finding SAST về SQL injection?

## 16. Tổng kết

**Phân tích luồng dữ liệu** giúp trả lời một giá trị đến từ đâu và đi qua những phép biến đổi nào. **Taint analysis** bổ sung chính sách bảo mật: xác định **source không tin cậy**, theo dõi **propagation**, nhận biết **sink nhạy cảm** và đánh giá các **barrier/sanitizer** theo đúng ngữ cảnh. Một finding có đường `source → sink` là giả thuyết kỹ thuật có bằng chứng tĩnh cần được developer xác minh; không phải kết luận tự động về khả năng khai thác.

Hiểu mô hình này giúp đọc kết quả Semgrep, CodeQL chính xác hơn, bổ sung rule khi có wrapper/framework mới, xử lý false positive đúng điểm và giảm false negative do thiếu mô hình. Khi kết hợp với DAST bằng ZAP trên môi trường được phép, nhóm DevSecOps có thêm bằng chứng về hành vi runtime, từ đó sửa lỗi tại nguồn và đưa kiểm thử hồi quy phù hợp vào CI/CD.
