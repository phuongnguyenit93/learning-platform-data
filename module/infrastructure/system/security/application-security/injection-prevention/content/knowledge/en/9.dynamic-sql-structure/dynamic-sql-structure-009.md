# Map input sang constant — kiểm soát cấu trúc SQL động bằng hằng số

> **Chương:** SQL cấu trúc động  
> **Bài học:** Map input sang constant  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao một số thành phần của SQL (**tên cột, bảng, hướng sắp xếp, toán tử, biểu thức**) không thể thay bằng placeholder giá trị theo cách thông thường.
2. Áp dụng mẫu **map input sang constant**: client chỉ gửi **khóa lựa chọn**, server ánh xạ sang các đoạn SQL **cố định, đã được phê duyệt**.
3. Kết hợp **allowlist cấu trúc** với **parameterized query** cho dữ liệu, và kiểm soát truy cập ở tầng nghiệp vụ.
4. Thiết kế an toàn cho `ORDER BY`, `ASC/DESC`, bộ lọc động, tập cột trả về, nguồn bảng/view, phân trang và tổng hợp.
5. Nhận diện các anti-pattern: nối trực tiếp input, blacklist từ khóa, tự escape tên cột, dùng `?` ở vị trí định danh, hoặc nhận cả biểu thức SQL do client cung cấp.
6. Xây dựng kiểm thử chứng minh input ngoài allowlist không thể thay đổi cấu trúc truy vấn hoặc phạm vi dữ liệu.

## 1. Tại sao cấu trúc SQL động là một ranh giới đặc biệt?

SQL có hai loại thành phần cần phân biệt:

- **Giá trị dữ liệu:** email, mã khách hàng, số lượng, ngày bắt đầu, tên tìm kiếm. Những giá trị này thường được truyền qua **prepared statement / parameter binding**.
- **Cú pháp và cấu trúc truy vấn:** tên bảng, tên cột, hướng `ASC`/`DESC`, toán tử so sánh, phần `JOIN`, `GROUP BY`, hàm tổng hợp, biểu thức `ORDER BY`. Đây là những phần do parser SQL hiểu như **chỉ thị thực thi truy vấn**.

Giả sử trang danh sách cho phép sắp xếp theo một trong ba cột. Nếu backend chèn nguyên tham số `sort` của người dùng vào `ORDER BY`, đầu vào sẽ được diễn giải thành **cấu trúc SQL**, không còn là dữ liệu.

```python
# Không an toàn: tham số bên ngoài quyết định biểu thức ORDER BY.
sort = request.args.get("sort", "created_at")
sql = "SELECT id, display_name FROM customers ORDER BY " + sort
rows = connection.execute(sql).fetchall()
```

Đây là điểm cần kiểm soát, kể cả khi chương trình không nối dấu nháy hoặc không thấy cú pháp tấn công quen thuộc. Một biểu thức SQL hợp lệ nhưng ngoài phạm vi được phép cũng có thể khiến truy vấn tốn tài nguyên, lộ hành vi hoặc thay đổi ngữ nghĩa kết quả.

**Mẫu bảo vệ:** thay vì nhận *biểu thức SQL*, hãy chỉ nhận *một lựa chọn nghiệp vụ* như `created`, `name` hoặc `status`. Server tự quyết định biểu thức SQL tương ứng.

```mermaid
flowchart LR
    A[Client: sort=name] --> B[Validation: khóa thuộc allowlist?]
    B -->|Có| C[Map: name → hằng số display_name]
    B -->|Không| D[Từ chối 400]
    C --> E[SQL structure do server tạo]
    F[Giá trị lọc từ client] --> G[Parameter binding]
    E --> H[Truy vấn an toàn về cú pháp]
    G --> H
    H --> I[Phân quyền / tenant scope / giới hạn dữ liệu]
```

## 2. Định nghĩa mẫu "map input sang constant"

**Map input sang constant** là kỹ thuật ánh xạ một giá trị lựa chọn từ nguồn không tin cậy sang **hằng số đã định nghĩa trong code hoặc cấu hình đáng tin cậy**. Chỉ giá trị ở phía server mới được phép đi vào vị trí cú pháp SQL.

```python
SORT_COLUMNS = {
    "created": "created_at",
    "name": "display_name",
    "status": "status",
}

sort_key = request.args.get("sort", "created")
sort_column = SORT_COLUMNS.get(sort_key)

if sort_column is None:
    raise ValueError("sort không nằm trong danh sách được phép")

query = f"SELECT id, display_name, status FROM customers ORDER BY {sort_column}"
```

Ở ví dụ này:

1. `sort_key` **là dữ liệu không tin cậy**, chỉ dùng để tra cứu bảng.
2. `SORT_COLUMNS` **do ứng dụng sở hữu**, các giá trị được review và viết sẵn.
3. `sort_column` chỉ có thể là một trong ba hằng số đã khai báo.
4. Không có con đường để client đưa nguyên chuỗi SQL tùy ý vào `ORDER BY`.

Về mặt kỹ thuật, query vẫn có một phần **được lắp ghép động**. Nhưng phần động đó **được chọn từ tập đóng** do server kiểm soát, khác với việc để người dùng viết ra cú pháp.

### Khác gì với blacklist và escaping?

| Cách xử lý | Ví dụ | Nhận xét |
| --- | --- | --- |
| Ghép nguyên input | `ORDER BY {user_sort}` | Không bảo vệ cấu trúc |
| Blacklist từ khóa | Chặn `DROP`, `UNION` hoặc dấu `;` | Không kiểm soát hết biểu thức SQL hợp lệ nhưng ngoài quyền |
| Tự escape chuỗi | Thay dấu nháy trong tên cột | Sai lớp bảo vệ: định danh không phải literal string |
| Bind parameter vào chỗ tên cột | `ORDER BY ?` với `"name"` | Thường sắp theo một **giá trị hằng**, không chọn cột `name` |
| **Map input sang constant** | `"name" → "display_name"` | Giới hạn cú pháp vào tập đã phê duyệt |
| API identifier của driver | Định danh được quote đúng ngữ pháp | Hữu ích khi tên định danh phải động, **không thay authorization/allowlist** |

## 3. Parameter binding không thay thế map cấu trúc

### 3.1. Parameter dùng cho giá trị

Ví dụ theo cú pháp placeholder của SQLite:

```python
email = request.args.get("email", "")

rows = connection.execute(
    "SELECT id, email FROM users WHERE email = ?",
    (email,),
).fetchall()
```

Driver tách giá trị `email` khỏi cú pháp. Chuỗi chứa dấu nháy hay từ khóa SQL vẫn được so sánh như một giá trị.

### 3.2. Vì sao không thể bind tên cột bằng cùng cách?

```python
# Truy vấn này KHÔNG lựa chọn cột sắp xếp như lập trình viên mong muốn.
rows = connection.execute(
    "SELECT id, display_name FROM users ORDER BY ?",
    ("display_name",),
).fetchall()
```

Trong SQLite, placeholder ở đây được diễn giải như **biểu thức giá trị**: các hàng được sắp theo cùng một chuỗi hằng `"display_name"`, không phải theo giá trị của cột. Ở các hệ quản trị khác, cú pháp hoặc kết quả cũng không được xem là cách truyền tên định danh SQL.

### 3.3. Công thức kết hợp đúng

```text
Phần cú pháp do người dùng lựa chọn:
    client key → allowlist map → hằng số SQL

Phần giá trị:
    user input → schema validation → parameter binding

Phạm vi dữ liệu:
    principal đã xác thực → authorization → điều kiện tenant/owner
```

Hãy xem đây là **ba lớp độc lập**. Một truy vấn không có SQL injection vẫn có thể lộ dữ liệu nếu ứng dụng cho client tự chọn `tenant_id` hoặc truy xuất cột bí mật không thuộc quyền.

## 4. Map cột ORDER BY và hướng sắp xếp

Đây là trường hợp áp dụng phổ biến nhất.

### Cách dễ có SQL injection

```python
sort = request.args.get("sort", "created_at")
direction = request.args.get("direction", "DESC")

sql = (
    "SELECT id, display_name, created_at "
    "FROM customers ORDER BY "
    + sort + " " + direction
)
```

Vì cả `sort` lẫn `direction` là chuỗi tự do, client có thể điều khiển biểu thức `ORDER BY`.

### Cách an toàn theo allowlist

```python
SORT_COLUMNS = {
    "name": "display_name",
    "created": "created_at",
    "id": "id",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

sort_key = request.args.get("sort", "created")
direction_key = request.args.get("direction", "desc")

sort_column = SORT_COLUMNS.get(sort_key)
direction = SORT_DIRECTIONS.get(direction_key)

if sort_column is None or direction is None:
    raise ValueError("Tùy chọn sắp xếp không hợp lệ")

query = f"""
    SELECT id, display_name, created_at
    FROM customers
    ORDER BY {sort_column} {direction}, id ASC
"""
```

Dòng `, id ASC` tạo thứ tự phụ ổn định khi các hàng có cùng giá trị ở cột chính, hữu ích cho phân trang có tính xác định. Nếu muốn chỉ chọn một hướng, có thể bỏ tham số `direction` và giữ hằng `DESC` trong code.

**Không cần để client biết tên cột SQL thật.** API có thể dùng khóa ổn định `created`, dù bên dưới database đổi tên cột thành `created_timestamp`. Điều này giúp tách hợp đồng API khỏi cấu trúc nội bộ.

### Tên trường hiển thị không nhất thiết là tên cột

```python
SORT_EXPRESSIONS = {
    "name": "LOWER(display_name)",
    "created": "created_at",
    "priority": "CASE WHEN priority = 'high' THEN 0 ELSE 1 END",
}
```

Ví dụ cho thấy map có thể chứa **biểu thức SQL cố định**, không bắt buộc chỉ là tên cột. Nhưng những biểu thức này phải được **review như mã SQL do ứng dụng kiểm soát**, có kiểm thử đúng database, đánh giá hiệu năng, quyền đọc và khả năng rò thông tin qua kết quả. Không cho client gửi biểu thức mới qua API để "mở rộng linh hoạt".

## 5. Ví dụ hoàn chỉnh: bộ lọc và sắp xếp danh sách khách hàng

Giả sử một API trả danh sách khách hàng trong tenant hiện tại, hỗ trợ lọc theo email hoặc trạng thái và sắp xếp theo ngày tạo hoặc tên.

### 5.1. Hợp đồng request

```text
GET /customers?sort=name&direction=asc&status=active&limit=25
```

Server chỉ chấp nhận:

- `sort`: `name` hoặc `created`.
- `direction`: `asc` hoặc `desc`.
- `status`: `active`, `inactive`, hoặc không truyền.
- `limit`: số nguyên từ 1 đến 100.
- `tenant_id`: **không lấy từ request**; lấy từ principal đã xác thực.

### 5.2. Mã Python dùng SQLite

```python
SORT_COLUMNS = {
    "name": "display_name",
    "created": "created_at",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}
STATUS_VALUES = {"active", "inactive"}

def build_customer_query(params: dict, tenant_id: int):
    if type(tenant_id) is not int or tenant_id <= 0:
        raise ValueError("Ngữ cảnh tenant không hợp lệ")

    sort_key = params.get("sort", "created")
    direction_key = params.get("direction", "desc")
    status = params.get("status")
    raw_limit = params.get("limit", "25")

    # Chỉ cho giá trị trong danh sách và đúng kiểu.
    if not isinstance(sort_key, str) or sort_key not in SORT_COLUMNS:
        raise ValueError("sort không hợp lệ")
    if not isinstance(direction_key, str) or direction_key not in SORT_DIRECTIONS:
        raise ValueError("direction không hợp lệ")
    if status is not None and (not isinstance(status, str) or status not in STATUS_VALUES):
        raise ValueError("status không hợp lệ")
    if not isinstance(raw_limit, str) or not raw_limit.isdecimal():
        raise ValueError("limit phải là số nguyên dương")

    limit = int(raw_limit)
    if not 1 <= limit <= 100:
        raise ValueError("limit nằm ngoài phạm vi")

    column = SORT_COLUMNS[sort_key]
    direction = SORT_DIRECTIONS[direction_key]

    where_clauses = ["tenant_id = ?"]
    values = [tenant_id]

    if status is not None:
        where_clauses.append("status = ?")  # Hằng số của server.
        values.append(status)              # Giá trị bind.

    sql = f"""
        SELECT id, display_name, status, created_at
        FROM customers
        WHERE {" AND ".join(where_clauses)}
        ORDER BY {column} {direction}, id ASC
        LIMIT ?
    """
    values.append(limit)
    return sql, tuple(values)

# Trong route thực: tenant_id lấy từ principal đã xác thực.
sql, values = build_customer_query(
    {"sort": "name", "direction": "asc", "status": "active", "limit": "25"},
    tenant_id=42,
)
rows = connection.execute(sql, values).fetchall()
```

Đây là ví dụ hàm xây query, không đại diện cho toàn bộ hệ thống xác thực, phân trang, connection management hoặc phân quyền theo bản ghi.

**Điểm kiểm soát cấu trúc:**

- `ORDER BY` nhận tên cột và hướng **chỉ từ dictionary hằng số**.
- `WHERE` tùy chọn chỉ thêm một đoạn cố định `status = ?`.
- `tenant_id` và `status` được bind thành giá trị.
- `LIMIT ?` nhận số nguyên trong giới hạn đã kiểm tra.
- Không có đoạn SQL nào được lấy nguyên từ `params`.

**Điểm còn phải xem xét:** ngoài tenant scope, một hệ thống có quy tắc quyền theo nhóm/cá nhân cần thêm kiểm tra tương ứng. Hạn mức 100 là ví dụ; truy vấn nhiều request đồng thời vẫn cần quota, tối ưu chỉ mục và giới hạn tài nguyên.

## 6. Map trường lọc thay vì nhận tên cột trực tiếp

Một API tìm kiếm linh hoạt thường có tham số:

```json
{
  "field": "email",
  "operator": "eq",
  "value": "alice@example.test"
}
```

Không nên cho phép `field` hoặc `operator` được nối nguyên vào SQL:

```python
# Không an toàn: field và operator có thể là SQL ngoài dự kiến.
sql = f"SELECT id FROM customers WHERE {payload['field']} {payload['operator']} ?"
```

### Mẫu cho một bộ lọc đơn giản

```python
FILTER_COLUMNS = {
    "email": "email",
    "status": "status",
}
OPERATORS = {
    "eq": "=",
    "ne": "<>",
}

def build_filter(payload: dict):
    if not isinstance(payload, dict):
        raise ValueError("Filter phải là object")

    field_key = payload.get("field")
    operator_key = payload.get("operator")
    value = payload.get("value")

    column = FILTER_COLUMNS.get(field_key) if isinstance(field_key, str) else None
    operator = OPERATORS.get(operator_key) if isinstance(operator_key, str) else None

    if column is None or operator is None:
        raise ValueError("Trường hoặc phép so sánh không được hỗ trợ")
    if not isinstance(value, str) or len(value) > 254:
        raise ValueError("Giá trị tìm kiếm không hợp lệ")

    fragment = f"{column} {operator} ?"
    return fragment, value
```

Kết quả từ hàm là một **fragment do ứng dụng sở hữu** và một **giá trị cần bind**. Tầng gọi phải gắn fragment vào truy vấn có **điều kiện quyền/tenant cố định** và sử dụng parameter binding.

### Kiểm tra kết hợp giữa field và operator

Để tránh các hành vi khó hiểu, không nhất thiết cho phép mọi phép so sánh trên mọi trường. Ví dụ: `status` chỉ nên có `eq`, trong khi `created_at` có thể cho `from` hoặc `to`. Map có thể mô tả các kết hợp được phép:

```python
FILTER_RULES = {
    ("status", "eq"): "status = ?",
    ("email", "eq"): "email = ?",
    ("created", "from"): "created_at >= ?",
    ("created", "to"): "created_at <= ?",
}

rule = FILTER_RULES.get((field_key, operator_key))
if rule is None:
    raise ValueError("Bộ lọc không được hỗ trợ")
```

Điều này giúp **giới hạn ý nghĩa nghiệp vụ**, không chỉ kiểm tra xem từ khóa SQL có hợp lệ hay không. Giá trị phải được validate theo kiểu dữ liệu thực tế của từng rule (ví dụ ngày giờ, ID, enum), thay vì luôn coi là chuỗi.

## 7. Map tên bảng, view và nguồn dữ liệu

Trong ứng dụng báo cáo, có thể cần chọn một trong vài nguồn dữ liệu:

```text
report=sales     → sales_report_view
report=inventory → inventory_report_view
```

Không dùng:

```python
# Sai: nguồn bảng/view do request quyết định trực tiếp.
table = request.args.get("table", "")
query = "SELECT * FROM " + table
```

Dùng ánh xạ:

```python
REPORT_SOURCES = {
    "sales": "sales_report_view",
    "inventory": "inventory_report_view",
}

report_key = request.args.get("report", "")
view = REPORT_SOURCES.get(report_key)

if view is None:
    raise ValueError("Loại báo cáo không hợp lệ")

# Chỉ cấu trúc do server định nghĩa được chèn vào câu SQL.
query = f"SELECT report_id, summary FROM {view} WHERE tenant_id = ?"
rows = connection.execute(query, (principal.tenant_id,)).fetchall()
```

**Chú ý quan trọng:** allowlist nguồn bảng không đồng nghĩa mọi người dùng được phép truy cập mọi bảng trong map. Nếu `sales` dành cho nhân viên kinh doanh và `inventory` dành cho quản lý kho, phải kiểm tra **quyền trên từng loại báo cáo** trước khi chạy truy vấn.

Lựa chọn tập bảng/view cũng có thể khác nhau theo **vai trò, tenant, môi trường hoặc tính năng được bật**. Chính sách quyền nên được kiểm soát tại service/repository, không dựa vào việc giấu khóa lựa chọn khỏi giao diện.

### Khi tên định danh thật sự phải động

Một số hệ thống có định danh động từ metadata đã được phê duyệt. Khi đó, dùng API dựng định danh của driver (ví dụ đối tượng `Identifier` của `psycopg.sql` đối với PostgreSQL) để quote đúng ngữ pháp, **kết hợp allowlist và authorization**.

Không tự bọc tên bảng trong dấu nháy hoặc tự thay dấu nháy thủ công rồi cho rằng mọi database đều an toàn. Identifier quoting xử lý **cú pháp định danh**, không quyết định **định danh đó có được phép sử dụng hay không**.

## 8. Map tập cột SELECT và giới hạn dữ liệu trả về

Client đôi khi cần chọn "kiểu xem" gồm các cột khác nhau:

```text
view=compact → id, display_name
view=full    → id, display_name, status, created_at
```

Cách triển khai nên là:

```python
COLUMN_SETS = {
    "compact": "id, display_name",
    "full": "id, display_name, status, created_at",
}

view_key = request.args.get("view", "compact")
columns = COLUMN_SETS.get(view_key)
if columns is None:
    raise ValueError("view không hợp lệ")

query = f"SELECT {columns} FROM customers WHERE tenant_id = ?"
```

Tập cột được tạo từ các chuỗi hằng số đã được review. Nếu một cột chứa bí mật, không đưa nó vào lựa chọn công khai chỉ vì có thể truy vấn được; phải có **phân quyền cấp trường** và hạn chế payload trả về.

Tránh `SELECT *` theo mặc định khi API có hợp đồng response xác định, vì schema có thể bổ sung cột nhạy cảm sau này và vô tình làm lộ dữ liệu.

## 9. Map phép tổng hợp và nhóm dữ liệu

Một dashboard có thể cần đếm, tính tổng hoặc tính trung bình:

```text
metric=count   → COUNT(*)
metric=revenue → SUM(total_amount)
metric=avg     → AVG(total_amount)
```

Chỉ chọn biểu thức cố định:

```python
METRICS = {
    "count": "COUNT(*)",
    "revenue": "SUM(total_amount)",
    "avg": "AVG(total_amount)",
}

metric_key = request.args.get("metric", "count")
expression = METRICS.get(metric_key)
if expression is None:
    raise ValueError("metric không hợp lệ")

query = f"""
    SELECT {expression} AS metric_value
    FROM orders
    WHERE tenant_id = ? AND created_at >= ?
"""
values = (principal.tenant_id, start_date)
```

Các giá trị lọc như `start_date` phải được kiểm tra định dạng/kiểu và **parameterize**. Tên cột, hàm và biểu thức tổng hợp được chọn từ map.

**Phân quyền trên phép tổng hợp** vẫn quan trọng: thống kê theo nhóm nhỏ có thể giúp suy luận dữ liệu cá nhân. Kết quả aggregate không tự động trở thành dữ liệu công khai; nên xét ngưỡng nhóm, quyền, tần suất truy vấn và độ nhạy thông tin.

## 10. Hỗ trợ nhiều tiêu chí sort: giới hạn cấu trúc tổng

Nếu API cho phép sắp xếp theo nhiều trường, không nhận một chuỗi raw như:

```text
sort=name ASC, created_at DESC
```

Có thể dùng JSON có cấu trúc:

```json
{
  "sort": [
    {"field": "name", "direction": "asc"},
    {"field": "created", "direction": "desc"}
  ]
}
```

Ví dụ builder:

```python
SORT_COLUMNS = {
    "name": "display_name",
    "created": "created_at",
}
DIRECTIONS = {"asc": "ASC", "desc": "DESC"}

def build_order_by(raw: object) -> str:
    if not isinstance(raw, list) or not (1 <= len(raw) <= 2):
        raise ValueError("sort phải có từ 1 đến 2 tiêu chí")

    items = []
    seen_fields = set()

    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError("Mỗi tiêu chí phải là object")
        if set(entry) != {"field", "direction"}:
            raise ValueError("Tiêu chí có sai hoặc thiếu trường")

        field = entry["field"]
        direction = entry["direction"]

        if not isinstance(field, str) or field not in SORT_COLUMNS:
            raise ValueError("field không được phép")
        if not isinstance(direction, str) or direction not in DIRECTIONS:
            raise ValueError("direction không được phép")
        if field in seen_fields:
            raise ValueError("Không cho tiêu chí sắp xếp trùng lặp")

        seen_fields.add(field)
        items.append(f"{SORT_COLUMNS[field]} {DIRECTIONS[direction]}")

    items.append("id ASC")
    return "ORDER BY " + ", ".join(items)
```

Điểm quan trọng là **kiểm tra số phần tử, shape, enum và trùng lặp trước khi tạo SQL**. Tập biểu thức đầu ra vẫn chỉ hình thành từ các hằng số đã duyệt; người dùng không có chỗ để chèn SQL raw.

Cần xét thêm tính ổn định của phân trang khi dữ liệu thay đổi giữa các trang. Thêm khóa thứ tự phụ chỉ giúp xác định thứ tự khi dữ liệu ổn định; với cursor pagination có thể cần thiết kế keyset riêng.

## 11. Dynamic LIMIT/OFFSET: giá trị số không phải tên cột

`LIMIT` và `OFFSET` ở nhiều driver có thể dùng parameter binding, nhưng cần kiểm tra cú pháp và giới hạn theo hệ database thực tế.

```python
def parse_page_size(raw: str) -> int:
    if not isinstance(raw, str) or not raw.isdecimal():
        raise ValueError("pageSize phải là số nguyên")

    size = int(raw)
    if not (1 <= size <= 100):
        raise ValueError("pageSize nằm ngoài phạm vi")
    return size

page_size = parse_page_size(request.args.get("pageSize", "25"))

rows = connection.execute(
    "SELECT id FROM customers WHERE tenant_id = ? ORDER BY id LIMIT ?",
    (principal.tenant_id, page_size),
).fetchall()
```

**Đừng nối `LIMIT` từ request dưới dạng chuỗi tự do** dù nó "chỉ là số". Ngoài injection, giá trị rất lớn hoặc âm có thể gây tải cao hoặc hành vi bất ngờ. Hãy parse thành số nguyên, kiểm tra biên và bind khi driver hỗ trợ.

`OFFSET` quá lớn cũng có thể làm truy vấn tốn thời gian; ở quy mô lớn, cân nhắc keyset/cursor pagination với điều kiện lọc tham số hóa. Không dùng map hằng số cho mọi giá trị số nếu parameter binding đáp ứng đúng mục đích.

## 12. Chọn phép toán động: ưu tiên enum và parser có giới hạn

Một số API cho phép người dùng chọn toán tử:

```json
{"field": "amount", "operation": "gte", "value": 100}
```

Cách an toàn là **xác định tổ hợp hợp lệ từ trước**:

```python
AMOUNT_FILTERS = {
    "eq": "amount = ?",
    "gte": "amount >= ?",
    "lte": "amount <= ?",
}

operation = payload.get("operation")
fragment = AMOUNT_FILTERS.get(operation)

if fragment is None:
    raise ValueError("operation không hỗ trợ")
```

Sau đó kiểm tra `value` là một số đúng kiểu, trong giới hạn nghiệp vụ, rồi truyền làm tham số. Không nhận string SQL tự do như `">= 0 OR 1=1"`.

Nếu nhu cầu tìm kiếm quá phức tạp để liệt kê tất cả tổ hợp, có thể dùng **DSL hạn chế** có parser, AST và tập node/operator được hỗ trợ. Nhưng phải giới hạn **độ sâu, số điều kiện, số phép JOIN, độ dài chuỗi và chi phí truy vấn**; AST vẫn phải được biên dịch qua builder an toàn và policy authorization.

**Một DSL "chỉ nhận JSON" không tự động an toàn.** Nếu nó cho phép field bất kỳ, toán tử bất kỳ hoặc raw fragments, SQL injection và lạm dụng truy vấn vẫn có thể xuất hiện.

## 13. Xử lý dữ liệu không tin cậy trước khi tra map

### 13.1. Từ chối giá trị ngoài tập cho phép

```python
SORT_COLUMNS = {"name": "display_name", "created": "created_at"}

raw = request.args.get("sort", "created")
if raw not in SORT_COLUMNS:
    raise ValueError("sort không hợp lệ")
```

Không nên cố biến mọi chuỗi thành lựa chọn hợp lệ bằng các phép **strip nhiều tầng, xóa ký tự, regex nới lỏng hoặc cắt chuỗi** mà không có hợp đồng. Thói quen "làm sạch rồi cho qua" có thể khiến API hiểu khác với lựa chọn ban đầu của người dùng.

### 13.2. Kiểm tra kiểu trước khi tra cứu map

Với JSON, client có thể gửi object/list thay vì string. Kiểm tra kiểu tránh lỗi runtime và các phép so sánh mơ hồ:

```python
raw_sort = payload.get("sort", "created")
if not isinstance(raw_sort, str) or raw_sort not in SORT_COLUMNS:
    raise ValueError("sort phải là khóa lựa chọn được hỗ trợ")
```

### 13.3. Quy tắc chữ hoa/thường và Unicode

Nếu API xác định khóa chỉ dùng ASCII chữ thường, hãy công bố và áp dụng đúng quy tắc đó. Nếu cho phép so khớp không phân biệt chữ hoa/thường, chuẩn hóa **một lần theo chính sách rõ ràng** trước khi tra map, không dùng quá nhiều cách normalization ở các tầng khác nhau.

```python
# Chỉ minh họa cho API có quy tắc ASCII key.
raw = request.args.get("sort", "created")
if not isinstance(raw, str) or not raw.isascii() or not raw.islower():
    raise ValueError("sort không hợp lệ")

column = SORT_COLUMNS.get(raw)
if column is None:
    raise ValueError("sort không hỗ trợ")
```

Bản thân map thường đã đủ từ chối giá trị không khớp. Bổ sung quy tắc normalization chỉ khi có yêu cầu cụ thể, nhất là với Unicode dễ trông giống nhau nhưng không phải cùng ký tự.

### 13.4. Tránh ambiguous input: nhiều tham số trùng tên

Một số framework trả giá trị đầu tiên của query parameter, số khác có thể trả cuối cùng hoặc mảng khi request chứa `?sort=name&sort=created`. Nếu các thành phần hệ thống parse khác nhau, kẻ tấn công có thể lợi dụng sự bất nhất.

Đặt hợp đồng cho duplicate parameters: **từ chối** hoặc xử lý nhất quán. Đối với Flask:

```python
values = request.args.getlist("sort")
if len(values) > 1:
    raise ValueError("Không cho truyền nhiều giá trị sort")
```

Trong API JSON, cũng nên cân nhắc duplicate object keys và hành vi parser. Đừng xây chính sách bảo mật dựa trên giả định các tầng đều nhìn một giá trị giống nhau nếu chưa kiểm chứng.

## 14. Tránh mở rộng map bằng dữ liệu cấu hình không đáng tin

Một lỗi thiết kế là tự tải map từ request, bảng dữ liệu chỉnh sửa bởi người dùng hoặc environment ít tin cậy:

```python
# Không an toàn nếu client có thể cung cấp các giá trị SQL trong map.
sort_columns = request.get_json()["sortMap"]
query = f"SELECT id FROM customers ORDER BY {sort_columns[sort_key]}"
```

Vấn đề ở đây là map chỉ *trông giống* allowlist: nếu người gọi được phép ghi các **giá trị SQL**, ranh giới tin cậy không thay đổi. Để map có ý nghĩa bảo mật, các giá trị của nó phải được quản lý như mã nguồn/cấu hình **có kiểm soát quyền, review và triển khai**.

Nếu danh sách cột thay đổi theo từng tenant, có thể lưu metadata dưới dạng **khóa chọn đã chuẩn hóa** rồi map sang **định danh được phê duyệt** ở server. Đừng lấy chuỗi metadata do tenant tùy ý cung cấp và cho nó thành SQL fragment.

### Ai được thêm hằng số mới?

Thêm một mục trong map tương đương mở rộng chức năng API. Vì vậy cần review:

- Biểu thức mới có truy cập trường nhạy cảm hoặc bảng khác không?
- Có làm tăng tải truy vấn, dùng hàm không được phép hay phá vỡ index không?
- Có cần quyền mới hoặc tách chính sách theo vai trò không?
- Có thể tạo side channel qua sắp xếp/lọc theo dữ liệu không nên lộ không?
- Có test cho lựa chọn mới và toàn bộ kết hợp hiện hữu không?

## 15. Nguy cơ không được giải quyết chỉ bằng map constant

**Map constant bảo vệ cấu trúc SQL**, nhưng không phải mọi vấn đề liên quan truy vấn:

| Nguy cơ còn lại | Vì sao vẫn tồn tại | Phòng vệ bổ sung |
| --- | --- | --- |
| Đọc chéo tenant | Query có cú pháp hợp lệ nhưng thiếu điều kiện phân quyền | Authorization ở server, tenant scope, RLS khi phù hợp |
| Trả cột nhạy cảm | Map chứa SELECT columns ngoài quyền | Kiểm soát quyền cấp trường, thiết kế response |
| SQL `LIKE` wildcard | Giá trị `%`/`_` là pattern hợp lệ khi bind | Xác định hợp đồng tìm kiếm, escape wildcard đúng DBMS nếu cần tìm literal |
| Tải truy vấn lớn | Một biểu thức có sẵn có thể rất tốn tài nguyên | Giới hạn phạm vi, index, timeout, rate limit |
| Leak qua error | Database vẫn có thể lỗi và in tên bảng/SQL | Safe error boundary, tắt debug công khai |
| NoSQL/LDAP/XPath injection | Những sink này có ngữ pháp khác SQL | API binding/escaping đúng ngữ cảnh |
| OS command injection | Đường xử lý khác có thể dùng shell | Thư viện chuyên dụng, argv/shell=False, option policy |
| Template/XSS | Dữ liệu từ database có thể được render không an toàn | Template cố định, output encoding đúng context |
| Prompt injection | Văn bản lưu trong DB có thể giả làm chỉ thị AI | Phân tầng tin cậy, least-privilege tool, authorization |
| Quản trị map sai | Hằng số được sửa bởi nguồn ít tin cậy | Review, quyền cấu hình, kiểm soát triển khai |

Ví dụ, `ORDER BY created_at` có thể an toàn về cú pháp nhưng vẫn cho phép **sắp xếp dữ liệu ngoài quyền** nếu truy vấn lấy nhiều tenant. Vì vậy, kiểm tra SQL injection và kiểm tra quyền truy cập phải được tách thành những ca thử độc lập.

## 16. Kiểm thử map input sang constant

Kiểm thử nên tập trung vào **hành vi ở sink** và **tập SQL được phép tạo ra**, không chỉ kiểm tra một hàm có tên `sanitize_sort` đã được gọi hay chưa.

### 16.1. Ma trận kiểm thử

| Đầu vào | Kết quả mong đợi |
| --- | --- |
| `sort=name` | Sinh `ORDER BY display_name` (hằng số) |
| `sort=created` | Sinh `ORDER BY created_at` (hằng số) |
| `direction=asc` | Sinh `ASC` từ map |
| `direction=desc` | Sinh `DESC` từ map |
| `sort=unknown` | Từ chối bằng lỗi validation |
| `sort=id DESC, secret_column` | Từ chối; không đưa chuỗi vào SQL |
| `sort=created_at; ...` | Từ chối; không sinh nhiều statement |
| `sort=name%20DESC` | Từ chối nếu không phải khóa đúng hợp đồng |
| `sort` là array/object | Từ chối sai kiểu |
| Hai tham số `sort` | Từ chối hoặc xử lý nhất quán theo hợp đồng |
| `status=active` | `status = ?` với giá trị bind |
| `status` chứa cú pháp SQL | Từ chối nếu ngoài enum, không thay đổi query |
| `limit=0` hoặc `limit=1000000` | Từ chối ngoài phạm vi |
| Chọn report không có quyền | Từ chối dù report nằm trong map |
| Truy vấn tenant A với ID của B | Không trả dữ liệu tenant B |
| Map chứa biểu thức mới | Chỉ được thêm qua review và có test hiệu năng/quyền |

### 16.2. Kiểm thử Python đơn giản

```python
import pytest

SORT_COLUMNS = {"name": "display_name", "created": "created_at"}
DIRECTIONS = {"asc": "ASC", "desc": "DESC"}

def order_by(sort_key: str, direction_key: str) -> str:
    if sort_key not in SORT_COLUMNS or direction_key not in DIRECTIONS:
        raise ValueError("Tùy chọn sắp xếp không hợp lệ")
    return f"ORDER BY {SORT_COLUMNS[sort_key]} {DIRECTIONS[direction_key]}"

def test_allowed_selection_maps_to_constants():
    assert order_by("name", "asc") == "ORDER BY display_name ASC"
    assert order_by("created", "desc") == "ORDER BY created_at DESC"

@pytest.mark.parametrize("invalid", [
    "name DESC", "created_at", "unknown", "id; SELECT 1", "",
])
def test_unapproved_sort_is_rejected(invalid):
    with pytest.raises(ValueError):
        order_by(invalid, "asc")

def test_unapproved_direction_is_rejected():
    with pytest.raises(ValueError):
        order_by("name", "ASC; SELECT 1")
```

Các test này kiểm tra **mapping và contract**, không phải toàn bộ chương trình. Cần thêm test tích hợp với database để xác nhận:

1. Query cuối vẫn có **tenant scope** và không trả kết quả ngoài quyền.
2. Các giá trị từ input được bind, không làm thay đổi cấu trúc SQL.
3. Các lựa chọn hợp lệ có thứ tự sắp xếp và dữ liệu đúng kỳ vọng.
4. Lỗi validation được trả bằng thông báo chung, không rò SQL text/schema.
5. Tải truy vấn trong ngân sách thực tế với số lượng bản ghi và index phù hợp.

### 16.3. Property-based testing

Khi map có nhiều lựa chọn, có thể sinh ngẫu nhiên chuỗi ngoài allowlist và khẳng định hàm luôn **từ chối**. Với chuỗi đầu vào bất kỳ đã được chấp nhận, SQL fragment phải thuộc **tập đóng các hằng số** của map. Tuy nhiên, kiểm thử dựa trên thuộc tính không thay thế review hằng số và quyền truy cập.

## 17. Các ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "Đã dùng prepared statement thì `ORDER BY ?` sẽ chọn cột." | Placeholder biểu diễn giá trị, không phải định danh SQL; cần map tên cột. |
| "Tên cột chỉ chứa chữ và dấu gạch dưới nên an toàn." | Định dạng hợp lệ không chứng minh cột được phép đọc hoặc được dùng trong query. |
| "Blacklist `DROP`, dấu `;` là đủ." | Có thể thay đổi logic bằng nhiều biểu thức SQL hợp lệ khác; dùng allowlist đóng. |
| "`sort` của client là tên cột SQL." | Nên là khóa nghiệp vụ; server quyết định tên cột/biểu thức thật. |
| "Map có thể lấy nguyên từ request rồi dùng." | Nếu client quyết định giá trị SQL của map, đó không phải trust boundary. |
| "Map hằng số đồng nghĩa mọi người dùng được xem mọi view." | Cần authorization độc lập trên report, tenant và các trường dữ liệu. |
| "LIMIT phải map từng số sang constant." | Giá trị số thường có thể parse, giới hạn và bind, không cần map mọi con số. |
| "Escape SQL literal là đủ cho tên bảng." | Literal string khác identifier; ưu tiên map và dùng API identifier khi cần. |
| "Một query không có SQLi sẽ không lộ dữ liệu." | Lỗi phân quyền, business logic và dữ liệu response vẫn có thể gây rò rỉ. |
| "Map hai cột là đủ bảo đảm hiệu năng." | Biểu thức, tập dữ liệu, index và tần suất truy vấn vẫn quyết định tải. |

## 18. Tình huống tổng hợp: báo cáo đa tenant

Một dịch vụ báo cáo cho phép người dùng chọn loại báo cáo, sắp xếp và lọc theo thời gian:

1. **Nguồn dữ liệu:** query string/JSON chỉ chứa khóa `report`, `sort`, `direction`, `metric` và các giá trị lọc như `fromDate`, `toDate`.
2. **Kiểm tra schema:** từ chối trường không hỗ trợ, kiểu sai, tham số lặp không hợp đồng, giá trị ngày không hợp lệ, số phần tử quá lớn.
3. **Map cấu trúc:** `report` sang view đã duyệt, `sort` sang biểu thức sắp xếp cố định, `metric` sang hàm tổng hợp cố định, `direction` sang `ASC`/`DESC`.
4. **Bind dữ liệu:** mã tenant, ngày, trạng thái và pagination truyền qua parameter binding; tên cột và biểu thức không nhận trực tiếp từ client.
5. **Authorization:** kiểm tra quyền xem báo cáo, trường và phạm vi tenant; chỉ định view được phép đối với vai trò tương ứng.
6. **Giới hạn tài nguyên:** page size, time range, số phép lọc và thời gian thực thi được khống chế; giám sát query tốn chi phí.
7. **Xử lý lỗi:** response không xuất raw SQL, tên schema hoặc bind values; log có mã sự kiện và request ID theo chính sách.
8. **Đầu ra:** HTML hiển thị theo output encoding đúng ngữ cảnh; nếu AI tóm tắt báo cáo, nội dung báo cáo vẫn là dữ liệu tin cậy thấp đối với công cụ điều hành.

Một API có vẻ "linh hoạt" vẫn có thể an toàn về cấu trúc nếu **tính linh hoạt chỉ là lựa chọn giữa các hành vi do ứng dụng định nghĩa trước**, không phải quyền tự viết biểu thức SQL.

## 19. Ghi nhớ

**Map input sang constant** là kỹ thuật then chốt khi ứng dụng cần SQL có cấu trúc động: người dùng gửi **khóa lựa chọn**, backend ánh xạ khóa đó sang **cột, hướng sắp xếp, fragment hoặc biểu thức SQL cố định**, đã được phê duyệt. Không đưa nguyên chuỗi request vào tên cột, tên bảng, biểu thức `ORDER BY`, toán tử hay mệnh đề `JOIN`.

Hãy kết hợp **allowlist cấu trúc** với **parameterization cho giá trị**, **kiểm soát quyền ở server**, **kiểm tra kiểu và giới hạn**, **quản trị map đáng tin cậy** và **kiểm thử hành vi truy vấn**. Không có một hàm escaping hoặc blacklist chung nào thay thế được việc giữ quyền xây dựng cấu trúc SQL ở phía ứng dụng.
