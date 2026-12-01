# SQL syntax tách khỏi data: giữ câu lệnh và giá trị ở hai vai trò khác nhau

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Phân biệt **cú pháp SQL** (SQL syntax) với **giá trị dữ liệu** (data) và giải thích vì sao ranh giới này quyết định việc có xảy ra SQL injection hay không.
2. Mô tả cách input không tin cậy thay đổi cấu trúc truy vấn khi bị ghép vào SQL text, kể cả input từ API, HTTP header, file và dữ liệu đã lưu.
3. Dùng API **parameterized query** để truyền dữ liệu mà không để dữ liệu trở thành toán tử, điều kiện, từ khóa hoặc câu lệnh SQL.
4. Xử lý những phần bắt buộc là cú pháp động như tên bảng, tên cột, hướng sắp xếp và toán tử bằng lựa chọn có giới hạn do server kiểm soát.
5. Phân biệt SQL injection với những vấn đề khác như kiểm tra định dạng, wildcard trong `LIKE`, phân quyền đối tượng, rò rỉ lỗi và XSS từ dữ liệu truy vấn trả về.
6. Thiết kế kiểm thử cho cả trường hợp injection trực tiếp và *second-order injection*, bao gồm những khác biệt giữa truy vấn kiểm tra và truy vấn thực thi.

## 1. Cốt lõi của SQL injection: nhầm dữ liệu với ngôn ngữ điều khiển

SQL là một **ngôn ngữ lập trình khai báo** mà hệ quản trị cơ sở dữ liệu phân tích để xác định bảng, cột, toán tử, điều kiện và thao tác được thực hiện. Khi ứng dụng nhận `email`, `orderId` hay `searchTerm` từ người dùng, những giá trị đó là **dữ liệu**, ngay cả khi nội dung của chúng trông giống SQL.

Ví dụ, đoạn SQL sau có cấu trúc cố định:

```sql
SELECT id, email
FROM users
WHERE email = ?
```

Trong truy vấn này, `SELECT`, `FROM`, `WHERE` và `=` là **cú pháp**; `?` đánh dấu một vị trí dành cho **giá trị**. Nếu driver hỗ trợ parameter binding đúng cách, chuỗi được bind ở `?` không thể tự đóng dấu nháy, thêm toán tử `OR` hay nối thêm một truy vấn mới.

Ngược lại, khi ứng dụng tự tạo một SQL text hoàn chỉnh bằng nối chuỗi, nó có thể trộn lẫn hai vai trò:

```python
# KHÔNG AN TOÀN: input do client kiểm soát bị ghép vào SQL text.
email = request_data["email"]
query = "SELECT id, email FROM users WHERE email = '" + email + "'"
cursor.execute(query)
```

Ví dụ input kiểm thử:

```text
' OR '1'='1
```

Khi nối chuỗi, SQL nhận được có thể là:

```sql
SELECT id, email FROM users WHERE email = '' OR '1'='1'
```

Kết quả điều kiện truy vấn khác với ý định ban đầu: `OR '1'='1'` là một điều kiện luôn đúng. Đây là **SQL injection**, vì dữ liệu đã trở thành một phần của **cây cú pháp SQL**. Những ví dụ trong bài chỉ nên dùng trong môi trường kiểm thử được phép và dữ liệu giả lập.

Điều quan trọng nhất không phải input có chứa dấu nháy hay từ khóa SQL hay không, mà là **nó có thể làm thay đổi cấu trúc lệnh SQL mà chương trình dự định thực thi hay không**.

## 2. Hai luồng xử lý: nội suy chuỗi và tham số hóa

```mermaid
flowchart TB
    U["Input không tin cậy: email"]
    U --> A["Ghép vào SQL text"]
    A --> B["SQL parser diễn giải toàn bộ chuỗi"]
    B --> C["Rủi ro: input thành operator / predicate"]
    U --> D["Gọi API bind value"]
    S["SQL template cố định có placeholder"] --> E["Driver / database"]
    D --> E
    E --> F["Giá trị được xử lý ở vị trí parameter"]
    F --> G["Cấu trúc SQL giữ nguyên"]
```

Trong đường không an toàn, ứng dụng tạo một chuỗi SQL đã có input bên trong trước khi database phân tích. Trong đường an toàn, **cấu trúc truy vấn** được chỉ định bởi mã ứng dụng, còn **giá trị tham số** đi qua API riêng.

Tùy hệ quản trị và driver, cơ chế chuẩn bị truy vấn có thể xảy ra phía server hoặc được triển khai qua cơ chế của client. Không phải mọi driver đều biên dịch trước hoặc cache execution plan theo cùng một cách. Vì vậy, cần dựa vào **hợp đồng parameter binding của thư viện và cấu hình thực tế**, thay vì khẳng định rằng cứ có tên `prepare` thì chắc chắn an toàn.

Trong cả hai trường hợp, các bước xử lý dữ liệu đầu vào như URL decoding, JSON parsing hay Unicode normalization **không tự giải quyết injection**. Chúng giúp ứng dụng hiểu dữ liệu theo hợp đồng; SQL parameterization mới giữ cho dữ liệu không biến thành cú pháp SQL.

## 3. Dùng parameterized query đúng cách

Ví dụ với Python và Psycopg 3 khi truy cập PostgreSQL:

```python
def find_user_by_email(conn, email: str):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, email FROM users WHERE email = %s",
            (email,),
        )
        return cur.fetchone()
```

Ở Psycopg, `%s` là **placeholder cho giá trị** do driver quản lý. Chuỗi `email` được đưa vào tuple tham số; nó không bị ghép vào SQL text. Việc đặt `(email,)` là quan trọng vì trong Python dấu phẩy tạo tuple có một phần tử.

Không bọc placeholder trong dấu nháy:

```python
# SAI: '%s' ở đây được viết như nội dung của một SQL string literal.
cur.execute("SELECT id FROM users WHERE email = '%s'", (email,))

# ĐÚNG: giá trị được bind vào vị trí placeholder độc lập.
cur.execute("SELECT id FROM users WHERE email = %s", (email,))
```

Không tự biến dữ liệu thành chuỗi SQL trước rồi truyền cho `execute`:

```python
# SAI: nội suy giá trị vào SQL trước khi gọi driver.
cur.execute(f"SELECT id FROM users WHERE email = '{email}'")

# ĐÚNG: một SQL template và một bộ giá trị tách biệt.
cur.execute("SELECT id FROM users WHERE email = %s", (email,))
```

Các hệ sinh thái dùng marker khác nhau: JDBC thường dùng `?`, PostgreSQL qua node-postgres dùng `$1`, một số thư viện dùng `:name`. Phải sử dụng cú pháp của **driver cụ thể**, không sao chép marker của thư viện khác rồi tự thay thế bằng chuỗi.

### Tham số có kiểu giúp gì?

API bind value có thể truyền `string`, số nguyên, boolean, decimal, timestamp, binary hoặc `NULL` theo hợp đồng với database. Kiểu dữ liệu vẫn phải được xác minh ở ranh giới HTTP/API:

- `quantity` phải là số nguyên trong phạm vi cho phép, thay vì chuỗi `"20"` được ép kiểu tùy tiện.
- `orderId` phải có đúng định dạng và kích thước; không được tin rằng định danh do mobile gửi tương ứng với dữ liệu người gọi sở hữu.
- `amount` phải dùng số tiền có độ chính xác phù hợp (chẳng hạn minor units hoặc kiểu decimal), không phụ thuộc phép làm tròn mơ hồ.
- Giá trị `null` phải được phân biệt với trường vắng mặt và với chuỗi `"null"`.

**Type validation** giới hạn dữ liệu được chấp nhận; **parameterization** xác định dữ liệu sẽ được sử dụng như **giá trị SQL**. Hai cơ chế giải quyết hai vấn đề độc lập.

## 4. Nhìn từ cây cú pháp SQL (AST)

Hãy coi một truy vấn như một cấu trúc biểu thức:

```text
SELECT
  columns: [id, email]
  FROM: users
  WHERE:
    equals(
      column(email),
      parameter(1)
    )
```

Trong truy vấn có placeholder, thứ duy nhất thay đổi theo từng request là **giá trị của `parameter(1)`**. Nhánh `equals(...)` và tên cột `email` không thay đổi chỉ vì input có ký tự đặc biệt.

Nếu ứng dụng nối chuỗi, người dùng có thể ảnh hưởng cả biểu thức:

```text
WHERE:
  or(
    equals(column(email), literal("")),
    equals(literal("1"), literal("1"))
  )
```

Đây là một mô hình **minh họa**, không phải cú pháp AST chính thức của PostgreSQL. Nó giúp nhận diện điểm sai: câu truy vấn từ một phép so sánh đơn lẻ biến thành phép `OR` có thêm nhánh.

Đối với code review, câu hỏi có giá trị là: **client có thể làm thay đổi số nhánh điều kiện, tên cột, toán tử hoặc loại thao tác hay chỉ được cung cấp một giá trị?** Một giá trị hợp lệ có thể chứa từ `SELECT` hoặc `DROP`; nếu nó luôn được bind như dữ liệu, những từ đó không tự trở thành lệnh.

## 5. Ranh giới SQL syntax và data ở những phần khác nhau

| Thành phần SQL | Vai trò | Có thể dùng placeholder cho phần đó không? | Cách xử lý |
| --- | --- | --- | --- |
| Giá trị trong `WHERE email = ...` | Dữ liệu | Có | Bind value |
| Giá trị trong `INSERT ... VALUES (...)` | Dữ liệu | Có | Bind từng giá trị |
| Giá trị trong `UPDATE ... SET x = ...` | Dữ liệu | Có | Bind từng giá trị |
| Giá trị ngưỡng ở `LIMIT`/`OFFSET` | Dữ liệu số ở nhiều dialect | Thường có, tùy DB/driver | Bind, kiểm tra giới hạn; xác minh dialect |
| Tên cột, bảng, schema | Identifier/cú pháp | Không như một value thông thường | Chọn từ allowlist, dùng API identifier |
| `ASC`/`DESC` và biểu thức `ORDER BY` | Cú pháp | Không | Chọn biểu thức cố định |
| `=`, `<`, `>=`, `AND`, `OR` | Toán tử/cấu trúc | Không | Code server chọn nhánh truy vấn |
| Số lượng phần tử trong `IN (...)` | Cấu trúc danh sách | Một marker thường chỉ là một value | Dựng số placeholder có kiểm soát, bind từng phần tử |
| Tên hàm hay stored procedure | Cú pháp/đối tượng thực thi | Không như value | Chọn từ các hàm được server phê duyệt |
| SQL text hoàn chỉnh | Cấu trúc thực thi | Không | Không nhận trực tiếp từ client |

Chỗ dễ nhầm là thấy một biến đã kiểm tra là `string` rồi kết luận nó có thể chèn vào mọi nơi. `"name"` là chuỗi dữ liệu hợp lệ, nhưng khi được ghép vào vị trí tên cột, nó trở thành **identifier**. Đúng kiểu dữ liệu của ngôn ngữ lập trình **không xác định được vai trò trong ngữ pháp SQL**.

## 6. SQL động có kiểm soát: ORDER BY và identifier

Một trang danh sách có thể cho người dùng chọn cách sắp xếp. Thiết kế sai:

```python
# KHÔNG AN TOÀN: sort đến trực tiếp từ query string.
query = "SELECT id FROM orders ORDER BY " + request_args["sort"]
cur.execute(query)
```

Thiết kế an toàn hơn: client chỉ chọn **khóa nghiệp vụ**, code server chọn biểu thức đã biết.

```python
from psycopg import sql

SORT_EXPRESSIONS = {
    "newest": sql.SQL("created_at DESC"),
    "oldest": sql.SQL("created_at ASC"),
    "highest_total": sql.SQL("total_cents DESC"),
}

def list_my_orders(conn, authenticated_user_id: int, sort_key: str):
    if sort_key not in SORT_EXPRESSIONS:
        raise ValueError("sort không hợp lệ")

    statement = sql.SQL(
        "SELECT id, total_cents FROM orders "
        "WHERE owner_id = %s ORDER BY {} LIMIT %s"
    ).format(SORT_EXPRESSIONS[sort_key])

    with conn.cursor() as cur:
        cur.execute(statement, (authenticated_user_id, 50))
        return cur.fetchall()
```

`sql.SQL(...).format(...)` ở đây chỉ nhận **mảnh SQL hằng do code lựa chọn**. Chuỗi `sort_key` của người dùng không được đưa trực tiếp vào mảnh SQL. Các giá trị `owner_id` và `LIMIT` vẫn đi qua parameter binding.

Nếu cần tên cột/bảng động, một số thư viện hỗ trợ API quote identifier. Với Psycopg, có thể dùng `sql.Identifier`:

```python
from psycopg import sql

ALLOWED_REPORT_TABLES = {
    "sales": "sales_report",
    "inventory": "inventory_report",
}

def count_report_rows(conn, report_key: str, authorized_tenant_id: int):
    table = ALLOWED_REPORT_TABLES.get(report_key)
    if table is None:
        raise ValueError("Loại báo cáo không được hỗ trợ")

    statement = sql.SQL(
        "SELECT COUNT(*) FROM {} WHERE tenant_id = %s"
    ).format(sql.Identifier(table))

    with conn.cursor() as cur:
        cur.execute(statement, (authorized_tenant_id,))
        return cur.fetchone()[0]
```

`Identifier` bảo đảm tên được quote theo cú pháp identifier của PostgreSQL; **nó không tự quyết định một bảng có được phép truy cập hay không**. Allowlist và phân quyền nghiệp vụ vẫn bắt buộc. Không biến một identifier của người dùng thành “an toàn” rồi cho họ đọc mọi bảng.

Nếu việc thay đổi schema/truy vấn quá phức tạp, nên tách thành những truy vấn được định nghĩa trước theo từng chức năng thay vì tạo một ngôn ngữ SQL tự do cho client.

## 7. IN, LIKE, NULL và các trường hợp dễ xử lý sai

### 7.1. Danh sách IN

Giả sử cần lấy đơn hàng theo một danh sách ID do client chọn. Một marker thông thường không có nghĩa chuỗi `"1,2,3"` sẽ được hiểu như ba phần tử của `IN`. Cần dựa vào khả năng cụ thể của database/driver.

Với PostgreSQL và Psycopg, có thể bind một **array** và dùng `= ANY(...)`, sau khi đã kiểm tra kiểu và số lượng ID:

```python
def find_owned_orders(conn, owner_id: int, order_ids: list[int]):
    if len(order_ids) > 100:
        raise ValueError("Quá nhiều ID")
    if any(type(order_id) is not int or order_id <= 0 for order_id in order_ids):
        raise ValueError("ID không hợp lệ")

    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, total_cents FROM orders "
            "WHERE owner_id = %s AND id = ANY(%s)",
            (owner_id, order_ids),
        )
        return cur.fetchall()
```

Ví dụ giả định `id` là kiểu số nguyên tương thích với array được driver suy ra. Nếu cần kiểu array cụ thể, có thể phải chỉ định cast theo schema. Danh sách rỗng có ngữ nghĩa cần được kiểm thử; với `= ANY('{}')` trong PostgreSQL, không bản ghi nào khớp. Trong các DB khác, cần tạo số placeholder phù hợp hoặc dùng table-valued parameter theo tài liệu của driver. Giới hạn số ID để tránh truy vấn quá nặng.

### 7.2. LIKE và ký tự wildcard

```python
term = validated_search_term
cur.execute(
    "SELECT id FROM products WHERE name ILIKE %s",
    ("%" + term + "%",),
)
```

Truy vấn này **tách cú pháp SQL khỏi data**. Tuy nhiên, `%` và `_` bên trong giá trị `term` vẫn mang ý nghĩa wildcard **của phép so khớp LIKE**, chứ không phải SQL injection. Nếu muốn tìm đúng các ký tự `%` và `_` do người dùng nhập, cần escape wildcard và khai báo `ESCAPE` theo dialect của database.

Ví dụ với PostgreSQL và ký tự escape `!`:

```python
def escape_like_literal(value: str) -> str:
    return value.replace("!", "!!").replace("%", "!%").replace("_", "!_")

cur.execute(
    "SELECT id FROM products WHERE name ILIKE %s ESCAPE '!'",
    ("%" + escape_like_literal(term) + "%",),
)
```

`escape_like_literal` xử lý **ngữ nghĩa wildcard**. Nó không phải biện pháp bảo vệ cú pháp SQL thay cho bind parameter. Với hệ quản trị khác, phải kiểm tra hỗ trợ `ESCAPE` và quy tắc encoding tương ứng.

### 7.3. NULL và toán tử so sánh

Một giá trị `None` có thể được driver bind thành SQL `NULL`, nhưng trong SQL, biểu thức `column = NULL` cho kết quả logic không giống `column IS NULL`. Vì vậy, nếu người dùng muốn tìm giá trị thiếu, server phải chọn **cấu trúc câu SQL thích hợp**, ví dụ:

```python
if find_missing_middle_name:
    statement = "SELECT id FROM customers WHERE middle_name IS NULL"
    cur.execute(statement)
else:
    statement = "SELECT id FROM customers WHERE middle_name = %s"
    cur.execute(statement, (validated_middle_name,))
```

Ở đây `find_missing_middle_name` là boolean đã kiểm tra, chỉ chọn giữa hai **SQL template cố định**. Không cho client tự viết đoạn `IS NULL`, `=` hoặc `OR`.

## 8. Những ranh giới khác cần kết hợp: quyền và nghiệp vụ

Parameterized query không tự biết người dùng có quyền với hàng dữ liệu nào. Một API dùng:

```python
cur.execute("SELECT * FROM invoices WHERE id = %s", (invoice_id,))
```

có thể chống SQL injection nhưng vẫn có nguy cơ **IDOR/BOLA** nếu người dùng đoán `invoice_id` thuộc tài khoản khác.

Một truy vấn có gắn điều kiện chủ sở hữu:

```python
cur.execute(
    "SELECT id, total_cents FROM invoices "
    "WHERE id = %s AND owner_id = %s",
    (validated_invoice_id, authenticated_user_id),
)
```

Ở đây, `authenticated_user_id` phải được lấy từ session/token đã **xác minh phía server**. Nếu một người có thể xem dữ liệu của nhiều tổ chức, dịch vụ phải kiểm tra quyền thành viên và role tương ứng với `tenant_id` được chọn. Việc nhận `X-Tenant-Id` hay `ownerId` từ client không tự chứng minh quyền.

Ngoài quyền, cần xem xét:

- **Mass assignment:** một JSON object có `isAdmin`, `price` hay `status` đúng kiểu vẫn có thể chứa trường người dùng không được phép sửa.
- **Business constraints:** số lượng âm, giá do client tự tính, mã giảm giá hết hạn hoặc trạng thái đơn hàng không thể chuyển tiếp.
- **Resource control:** danh sách lọc lớn, `LIMIT` quá cao, điều kiện `LIKE` không giới hạn hoặc truy vấn quá tốn tài nguyên.
- **Least privilege:** tài khoản database của service chỉ nên có những quyền cần cho chức năng; không dùng user quản trị cho request thông thường.
- **Error handling:** không đưa SQL text, stack trace hay giá trị token/secret vào phản hồi lỗi hoặc log không kiểm soát.

Việc tách syntax/data bảo vệ một ranh giới cực kỳ quan trọng, nhưng không thay thế những lớp kiểm soát này.

## 9. Trường hợp dễ bỏ sót: dữ liệu đã lưu, ORM và stored procedure

### 9.1. Second-order SQL injection

Đôi khi input được lưu an toàn bằng parameterized query, sau đó một job khác đọc lại và ghép nó vào SQL text:

```python
# Bước 1: lưu tên báo cáo như dữ liệu (an toàn tại bước này).
cur.execute(
    "INSERT INTO saved_reports(name) VALUES (%s)",
    (untrusted_report_name,),
)

# Bước 2 ở một luồng khác: KHÔNG AN TOÀN nếu tên được nối vào truy vấn.
query = "SELECT * FROM reports WHERE name = '" + saved_report_name + "'"
cur.execute(query)
```

Nguồn database không biến một chuỗi thành đáng tin cậy. Bất kỳ lần nào dữ liệu được đưa **từ dạng giá trị sang dạng cú pháp SQL**, nguy cơ injection xuất hiện trở lại. Job nền, báo cáo định kỳ, hệ thống import/export và công cụ vận hành cũng phải dùng parameter binding.

### 9.2. ORM/query builder và đường raw

Các thư viện ORM thường cung cấp API tham số hóa:

```python
# Pseudocode minh họa query builder có cấu trúc.
query = db.select("orders").where("owner_id", "=", authenticated_user_id)
```

Nhưng nhiều thư viện cũng cho phép chạy `raw SQL`, `literal`, `text` hoặc SQL fragments. Nếu một phần truy vấn được nội suy từ request trước khi gọi API raw, ranh giới syntax/data có thể bị phá vỡ. Cần xem **API cụ thể bind giá trị ở đâu** và audit những điểm developer được phép chèn SQL text.

Tương tự, tránh tự xây query builder bằng thao tác `replace`, nối quote hoặc regex escape SQL. Cách này dễ sai khi gặp nhiều loại literal, encoding, escape sequence và dialect SQL khác nhau.

### 9.3. Stored procedure

Gọi stored procedure bằng tham số được bind không tự bảo đảm rằng **bên trong procedure** an toàn. Nếu procedure tạo một đoạn dynamic SQL bằng cách ghép dữ liệu vào chuỗi, injection vẫn có thể xuất hiện trong database. Khi thực sự cần SQL động bên trong stored procedure, hãy dùng cơ chế parameterized dynamic execution của hệ quản trị, còn identifier phải được lựa chọn từ tập tin cậy.

### 9.4. Query template, view và báo cáo

Một hệ thống có thể cho người dùng chọn **mẫu báo cáo**. Tốt hơn là cho chọn một ID mẫu đã được phê duyệt, để server tra template và bind các giá trị như khoảng ngày, trạng thái hay owner. Tránh cho client lưu một chuỗi SQL đầy đủ rồi thực thi nó dưới tài khoản database có quyền cao. Nếu sản phẩm thực sự hỗ trợ một ngôn ngữ truy vấn tùy biến, đó là một bài toán sandbox/phân quyền riêng chứ không thể giải quyết chỉ bằng regex lọc từ khóa.

## 10. Canonicalization và input validation liên quan thế nào?

Giá trị `%27` trong URL có thể được query parser giải mã thành dấu nháy `'`. Chuỗi `\u0027` trong JSON được parser JSON chuyển thành dấu nháy tương tự. Nếu API dùng tham số đúng cách, dấu nháy sau giải mã vẫn là **dữ liệu**.

Một số anti-pattern thường xuất hiện:

1. Kiểm tra raw URL, nhưng service lại giải mã thêm một lần trước khi ghép SQL.
2. Xóa hoặc escape những ký tự bị coi là “SQL nguy hiểm”, rồi nối chuỗi vào SQL với giả định input đã sạch.
3. Chuyển một object JSON vào API NoSQL hoặc SQL fragment động mà không kiểm tra schema và giới hạn quyền.
4. Tin rằng trường đã có kiểu `string` trong TypeScript/Python nên không thể chứa cú pháp SQL.

Với SQL, giải pháp chính là **không đặt input vào vị trí cú pháp ngay từ đầu**. Validation vẫn cần để kiểm soát kiểu, độ dài, miền giá trị và lỗi nghiệp vụ; canonicalization cần nhất quán giữa các tầng, nhưng không được dùng làm lý do bỏ parameterization.

Một lưu ý khác: khi một trường tìm kiếm hợp lệ cho phép dấu nháy trong họ tên như `O'Brien`, việc cấm toàn bộ ký tự `'` làm hỏng dữ liệu hợp lệ. Parameterized query cho phép giữ nguyên giá trị người dùng và bảo vệ cấu trúc SQL.

## 11. Thiết kế một API mẫu an toàn từ request đến database

Giả sử `GET /api/orders?status=paid&sort=newest` yêu cầu lấy đơn hàng của người dùng hiện tại. Một thiết kế đầy đủ gồm parsing, enum validation, identity server-side, SQL template có tham số và lựa chọn sắp xếp cố định.

```python
from psycopg import sql

ALLOWED_STATUSES = {"new", "paid", "cancelled"}
SORT_CLAUSES = {
    "newest": sql.SQL("created_at DESC"),
    "oldest": sql.SQL("created_at ASC"),
}

def get_my_orders(conn, *, principal_id: int, status: str, sort_key: str):
    # principal_id được cung cấp bởi lớp xác thực đã kiểm tra session.
    if not isinstance(principal_id, int) or isinstance(principal_id, bool):
        raise ValueError("principal không hợp lệ")
    if status not in ALLOWED_STATUSES:
        raise ValueError("status không hợp lệ")
    if sort_key not in SORT_CLAUSES:
        raise ValueError("sort không hợp lệ")

    statement = sql.SQL(
        "SELECT id, total_cents, created_at FROM orders "
        "WHERE owner_id = %s AND status = %s "
        "ORDER BY {} LIMIT %s"
    ).format(SORT_CLAUSES[sort_key])

    with conn.cursor() as cur:
        cur.execute(statement, (principal_id, status, 50))
        return cur.fetchall()
```

Ví dụ này đặt **nguyên nhân của quyền** bên ngoài truy vấn: lớp xác thực phải thực sự chứng minh `principal_id` thuộc phiên hiện tại. Hàm repository không tự xác minh token; nó nhận một ID đáng tin từ service được bảo vệ. Trong sản phẩm thật, lớp HTTP cần xử lý input thiếu/trùng, lỗi parser, pagination, timeout và mã lỗi nhất quán.

Các trách nhiệm được tách rõ:

| Lớp | Trách nhiệm | Dấu hiệu code đúng |
| --- | --- | --- |
| HTTP parser | Đọc query/path/body theo quy tắc định dạng | Không decode lặp, giới hạn kích thước |
| Validation | Kiểm tra kiểu, enum, độ dài và phạm vi | `status`/`sort` chỉ nhận giá trị cho phép |
| Authentication | Xác minh session/token | Tạo `principal_id` từ nguồn đáng tin |
| Authorization | Giới hạn tài nguyên theo quyền | Điều kiện `owner_id` hoặc policy tương đương |
| SQL construction | Chọn cú pháp do code sở hữu | Sort chỉ là mảnh SQL hằng của server |
| Driver binding | Truyền value riêng | `cur.execute(statement, tuple_values)` |
| Response | Chỉ trả trường được phép; encode khi hiển thị | Không phản chiếu lỗi SQL/HTML nguy hiểm |

Sơ đồ này cũng giúp đánh giá tại sao chỉ thêm một thư viện sanitizer vào đầu request chưa thể giải quyết vấn đề: lỗi xuất hiện khi lớp SQL construction cho phép dữ liệu thay đổi cú pháp.

## 12. Kiểm thử chứng minh syntax không bị input thay đổi

Nên kiểm thử cả ở cấp repository và qua API trong môi trường được phép. Một test tốt cần xác nhận **cấu trúc SQL không đổi, giá trị được bind, tập kết quả không vượt quyền và trạng thái dữ liệu không bị thay đổi ngoài dự kiến**.

| Ca kiểm thử | Dữ liệu gửi | Kỳ vọng |
| --- | --- | --- |
| Chuỗi bình thường | `email=person@example.test` | Truy vấn đúng bản ghi |
| Dấu nháy hợp lệ | `O'Brien@example.test` | Không lỗi cú pháp SQL, không cần xóa dấu nháy |
| Điều kiện OR giả | `' OR '1'='1` | Không mở rộng điều kiện WHERE |
| Dấu comment SQL | Chuỗi chứa `--` | Không làm mất phần WHERE do code viết |
| Separator SQL | Chuỗi chứa `;` | Không biến thành câu lệnh tiếp theo |
| Input đã percent-encode | `%27` trong query | Sau parse vẫn được bind như một value |
| Dữ liệu kiểu sai | `status` là list/object hoặc không thuộc enum | Validation từ chối |
| Sort động | `sort=created_at DESC` hoặc chuỗi chứa cú pháp | Từ chối vì không thuộc allowlist |
| LIKE wildcard | `search=%` hoặc `search=_` | Kết quả theo hợp đồng literal/wildcard; không SQL injection |
| Danh sách ID | Nhiều ID, ID sai kiểu, list rỗng | Giới hạn kích thước, bind từng value/array |
| ID đúng kiểu nhưng sai quyền | ID đơn hàng của người dùng khác | Không trả dữ liệu ngoài quyền |
| Dữ liệu lưu từ trước | Tên báo cáo chứa ký tự SQL, dùng lại trong job | Truy vấn thứ hai vẫn parameterized |
| SQL raw trong ORM | Endpoint dùng query builder rồi gọi raw | Không nội suy input thành SQL fragment |
| Query lỗi/DB lỗi | Input gây sai ràng buộc hoặc timeout | Lỗi được xử lý, không lộ SQL text/secret |

### Kiểm tra đường dữ liệu tới driver

Trong kiểm thử tích hợp, có thể dùng mock/spy thích hợp của driver hoặc log kiểm thử để xác minh:

```text
SQL template:
  SELECT id FROM users WHERE email = %s

Parameters:
  ["' OR '1'='1"]
```

Mục đích là xác nhận cú pháp và giá trị đi theo **hai kênh logic khác nhau**. Tránh log các giá trị thật chứa password, token, PII hoặc dữ liệu nhạy cảm; ví dụ trên chỉ dùng dữ liệu giả lập.

Ngoài việc nhìn SQL template, nên chạy test với dữ liệu mẫu để phát hiện lỗi phân quyền: một query an toàn về cú pháp vẫn có thể trả sai hàng khi quên `owner_id` hoặc dùng tenant tự khai từ client.

### Kiểm thử tính nhất quán với nhiều tầng

Nếu request đi qua CDN, reverse proxy, HTTP framework và service, hãy kiểm tra dữ liệu trước/sau URL decoding và chuẩn hóa. Những dạng biểu diễn khác nhau của cùng chuỗi không được làm thay đổi kết quả authorization hoặc khiến một tầng xác nhận giá trị khác với tầng sử dụng. Tuy nhiên, cách sửa lâu dài vẫn là bảo đảm lớp truy vấn không ghép giá trị thành cú pháp.

## 13. Bài tập tình huống: màn hình tìm hóa đơn

API `GET /invoices` nhận `customerId`, `q`, `sortBy` và `limit`. Backend có logic:

```python
# KHÔNG AN TOÀN — minh họa cách làm cần sửa.
query = (
    "SELECT id, note, total_cents FROM invoices "
    "WHERE customer_id = " + request_args["customerId"] +
    " AND note ILIKE '%" + request_args["q"] + "%'" +
    " ORDER BY " + request_args["sortBy"] +
    " LIMIT " + request_args["limit"]
)
cur.execute(query)
```

**Câu hỏi:** Xác định nơi dữ liệu đã trở thành cú pháp SQL, đề xuất cấu trúc API và mô tả ít nhất ba ca kiểm thử cần có.

**Gợi ý đáp án:**

1. **`customerId`** đang nằm trực tiếp trong điều kiện SQL. ID phải được chuyển kiểu/kiểm tra, sau đó bind; quan trọng hơn, không được lấy nó làm bằng chứng quyền. Nếu người dùng chỉ được xem hóa đơn của họ, phải lấy customer có quyền từ session. Nếu người dùng chọn khách hàng, cần xác minh quyền truy cập khách hàng đó.
2. **`q`** đang bị chèn giữa dấu nháy SQL, cho phép làm thay đổi điều kiện. Dùng `note ILIKE %s` và bind `"%" + q + "%"`; kiểm tra độ dài, điều chỉnh wildcard nếu hợp đồng yêu cầu tìm literal.
3. **`sortBy`** là cú pháp `ORDER BY`, không bind như value. Chỉ cho `newest`, `oldest`, `amount`, rồi ánh xạ sang biểu thức cố định do server quản lý.
4. **`limit`** phải parse thành số nguyên trong khoảng được phép, sau đó bind bằng marker của driver hỗ trợ, thay vì ghép một chuỗi số không tin cậy.
5. Kiểm thử `q` có dấu nháy/toán tử, `sortBy` chứa cú pháp SQL, `limit` vượt giới hạn, và một `customerId` của người khác. Kiểm tra tập bản ghi trả về, không chỉ HTTP status.

Một ví dụ phần SQL sau khi sửa:

```python
from psycopg import sql

sort_map = {
    "newest": sql.SQL("created_at DESC"),
    "oldest": sql.SQL("created_at ASC"),
    "amount": sql.SQL("total_cents DESC"),
}

if selected_sort not in sort_map:
    raise ValueError("sortBy không hợp lệ")
if not isinstance(limit, int) or isinstance(limit, bool) or not (1 <= limit <= 100):
    raise ValueError("limit không hợp lệ")
if not isinstance(q, str) or len(q) > 100:
    raise ValueError("q không hợp lệ")

statement = sql.SQL(
    "SELECT id, note, total_cents FROM invoices "
    "WHERE customer_id = %s AND note ILIKE %s "
    "ORDER BY {} LIMIT %s"
).format(sort_map[selected_sort])

with conn.cursor() as cur:
    cur.execute(
        statement,
        (authorized_customer_id, "%" + q + "%", limit),
    )
    invoices = cur.fetchall()
```

Ví dụ giả định `authorized_customer_id` do lớp kiểm tra quyền cung cấp và giá trị `limit`, `q` đã được parse đúng kiểu từ API. Cần điều chỉnh kiểm tra độ dài, Unicode, escape wildcard và phân trang theo yêu cầu sản phẩm.

## Ghi nhớ

**Ranh giới quan trọng nhất trong SQL injection là ranh giới giữa SQL syntax và data.** Cấu trúc truy vấn, identifier, toán tử và biểu thức điều khiển do mã ứng dụng quyết định; dữ liệu từ request, database, file hay công cụ ngoài được truyền dưới dạng giá trị qua parameter binding. Khi cần cú pháp động, dùng allowlist và SQL builder phù hợp, không nối raw input. Tham số hóa bảo vệ ngữ pháp SQL; validation, canonicalization nhất quán, phân quyền, giới hạn tài nguyên, quyền DB tối thiểu và output encoding bảo vệ những ranh giới khác của hệ thống.
