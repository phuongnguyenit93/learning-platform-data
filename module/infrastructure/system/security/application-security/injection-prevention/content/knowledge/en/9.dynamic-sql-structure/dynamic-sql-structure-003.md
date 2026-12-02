# Sort direction allowlist: Giới hạn chiều sắp xếp trong SQL động

## 1. Vì sao cần allowlist cho `ASC` và `DESC`?

Một tính năng tìm kiếm hoặc danh sách thường cho người dùng chọn cách sắp xếp: **tăng dần** hoặc **giảm dần**. Trong SQL, những lựa chọn này thường được biểu diễn bằng hai từ khóa `ASC` và `DESC` bên trong mệnh đề `ORDER BY`:

```sql
SELECT id, title, created_at
FROM tickets
ORDER BY created_at DESC;
```

Giá trị ngày tạo `created_at` là dữ liệu của từng dòng. Nhưng `DESC` là **từ khóa thay đổi cách SQL engine thực thi việc sắp xếp**; tương tự, `ASC` là một phần của ngữ pháp câu truy vấn. Nếu ứng dụng lấy thẳng chuỗi `direction` từ query parameter rồi nối vào câu SQL, dữ liệu do client kiểm soát đã được đặt vào vị trí **cú pháp thực thi**.

**Sort direction allowlist** là cách cho client chọn một **khóa nghiệp vụ hữu hạn** như `asc` hoặc `desc`, sau đó server ánh xạ khóa đã xác minh sang **đúng từ khóa SQL cố định**. Client không được gửi tùy ý một đoạn SQL sau `ORDER BY`.

Bài thuộc chương **SQL cấu trúc động** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu các lỗ hổng injection khi dữ liệu không đáng tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; kết hợp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Ở đây ta đi sâu vào **một vị trí SQL không thể xử lý như tham số giá trị thông thường**: từ khóa xác định chiều sắp xếp.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Giải thích tại sao `ASC`/`DESC` là **cú pháp SQL**, không phải dữ liệu có thể binding như email hay ID.
2. Phát hiện lỗi nối chuỗi `ORDER BY ... + direction` từ input.
3. Triển khai allowlist chiều sắp xếp và cột sắp xếp riêng biệt, với đầu ra là các hằng số do server kiểm soát.
4. Xử lý đúng case, tham số trùng tên, kiểu dữ liệu, giá trị không hỗ trợ, phân trang và thứ tự ổn định.
5. Kiểm thử khả năng chống injection, quyền truy cập dữ liệu và chi phí của truy vấn, cả khi đã sử dụng allowlist.

## 2. Phân biệt giá trị SQL với cấu trúc SQL

Trong truy vấn:

```sql
SELECT id, title, created_at
FROM tickets
WHERE tenant_id = ?
ORDER BY created_at DESC
LIMIT ?;
```

- `tenant_id` và số dòng giới hạn là **giá trị**; driver có thể truyền chúng bằng bind parameter.
- `created_at` trong `ORDER BY` là **tên cột/identifier**.
- `DESC` là **từ khóa chỉ chiều sắp xếp**.

Prepared statement giúp giữ **giá trị** không biến thành cú pháp. Nhưng placeholder trong SQL thông thường **không thể thay thế tùy ý một keyword hoặc identifier**. Hai biến thể sau dễ gây nhầm:

```sql
-- Không phải cú pháp chuẩn để binding chiều ORDER BY:
ORDER BY created_at ?

-- Chỗ giữ giá trị là một biểu thức hằng; không chọn tên cột:
ORDER BY ?
```

Trong nhiều SQL engine, ví dụ đầu là lỗi cú pháp. Ví dụ thứ hai có thể được hiểu là sắp xếp theo một **giá trị hằng giống nhau ở mọi dòng**, do đó không tạo thứ tự theo cột mà client mong đợi; hành vi còn phụ thuộc driver/dialect. **Đừng tự thay thế chuỗi `?` bằng `ASC` hay `DESC` trước khi gọi driver**; đó vẫn là xây SQL động bằng dữ liệu chưa được kiểm soát.

Đường đi đúng:

```mermaid
flowchart TD
    A["Query parameter: direction=desc"] --> B["Parse và kiểm tra kiểu"]
    B --> C{"direction có thuộc allowlist?"}
    C -->|"Không"| D["Từ chối giá trị không được hỗ trợ"]
    C -->|"Có"| E["Ánh xạ desc thành hằng số SQL DESC"]
    E --> F["Tạo ORDER BY bằng cột và direction cố định"]
    F --> G["Bind riêng tenant_id, LIMIT, bộ lọc"]
    G --> H["Thực thi truy vấn theo quyền của người gọi"]
```

Khi làm đúng, **client chỉ chọn một nhánh xử lý đã được định nghĩa**, còn server sở hữu toàn bộ từ khóa SQL được đưa vào câu truy vấn.

## 3. Lỗ hổng thường gặp: nối trực tiếp direction từ request

Một endpoint liệt kê ticket có thể được viết như sau:

```python
# KHÔNG AN TOÀN: direction do client kiểm soát.
def list_tickets_unsafe(conn, tenant_id, direction):
    sql = (
        "SELECT id, title, created_at FROM tickets "
        "WHERE tenant_id = ? "
        "ORDER BY created_at " + direction
    )
    return conn.execute(sql, (tenant_id,)).fetchall()
```

Khi `direction="ASC"` hoặc `direction="DESC"`, mã trông như hoạt động đúng. Nhưng **không có ràng buộc nào** bảo đảm client chỉ gửi hai từ khóa này. Input có thể thêm biểu thức sắp xếp hoặc những token khác của SQL dialect; khi đó cấu trúc truy vấn được parser tiếp nhận đã khác mong muốn. Nguy cơ có thể gồm **truy vấn sai logic, rò rỉ thông tin qua cách sắp xếp, tính toán tốn tài nguyên hoặc các hành vi khác**, tùy database và API.

Ví dụ minh họa thay đổi cấu trúc mà không cần truy vấn phá hoại:

```text
direction hợp lệ:  DESC
direction ngoài dự kiến: DESC, title ASC
```

Với cách nối chuỗi, chuỗi thứ hai có thể thêm một tiêu chí sắp xếp mới dù giao diện chỉ cho chọn một chiều. Cách này chứng minh **dữ liệu đang điều khiển SQL syntax**. Việc một driver cấm nhiều statement hoặc một số token cụ thể **không làm thiết kế nối chuỗi trở nên an toàn**.

### Vì sao `strip()`, `upper()` hoặc escape không đủ?

```python
direction = raw_direction.strip().upper()
sql = "SELECT id FROM tickets ORDER BY created_at " + direction
```

Đổi chữ thường thành chữ hoa và xóa khoảng trắng **không giới hạn input vào `ASC` hoặc `DESC`**. Kết quả vẫn có thể chứa dấu câu, toán tử và biểu thức SQL ngoài ý định. Phải kiểm tra **membership trong một tập giá trị cố định** rồi ánh xạ sang hằng số. Input normalization chỉ có vai trò hỗ trợ hợp đồng API, không phải biện pháp ngăn injection chính.

## 4. Triển khai allowlist chiều sắp xếp

### 4.1. Bản tối thiểu: từ khóa SQL chỉ đến từ server

```python
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}


def resolve_sort_direction(raw_direction: str) -> str:
    if not isinstance(raw_direction, str):
        raise ValueError("direction must be a string")
    if raw_direction not in SORT_DIRECTIONS:
        raise ValueError("Unsupported sort direction")
    return SORT_DIRECTIONS[raw_direction]


def list_tickets(conn, tenant_id: int, raw_direction: str):
    sql_direction = resolve_sort_direction(raw_direction)
    sql = (
        "SELECT id, title, created_at FROM tickets "
        f"WHERE tenant_id = ? ORDER BY created_at {sql_direction}"
    )
    return conn.execute(sql, (tenant_id,)).fetchall()
```

Ở đây, `f-string` **không nội suy chuỗi tùy ý từ request**. Giá trị `sql_direction` chỉ có thể là `"ASC"` hoặc `"DESC"` do ứng dụng định nghĩa; danh sách cho phép là ranh giới quyết định. `tenant_id` được truyền qua API binding của `sqlite3`.

Một lựa chọn khác là **không tạo SQL động** nếu chỉ có hai trường hợp:

```python
def list_tickets_fixed(conn, tenant_id: int, direction: str):
    if direction == "asc":
        sql = (
            "SELECT id, title, created_at FROM tickets "
            "WHERE tenant_id = ? ORDER BY created_at ASC"
        )
    elif direction == "desc":
        sql = (
            "SELECT id, title, created_at FROM tickets "
            "WHERE tenant_id = ? ORDER BY created_at DESC"
        )
    else:
        raise ValueError("Unsupported sort direction")
    return conn.execute(sql, (tenant_id,)).fetchall()
```

Hai cách đều có thể an toàn khi **mọi nhánh đều được kiểm tra**, nhưng cách thứ hai thuận tiện khi số biến thể ít và muốn dễ nhìn thấy từng câu truy vấn trong code review.

### 4.2. Chấp nhận chữ hoa/chữ thường theo chính sách rõ ràng

API có thể chọn một trong hai hợp đồng:

- **Exact match:** chỉ `asc` và `desc` được chấp nhận; `ASC`, `Desc` trả lỗi.
- **ASCII case-insensitive:** `ASC`, `Asc`, `asc` đều được chuyển thành khóa `asc`.

Nếu muốn hợp đồng thứ hai:

```python
import re

SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}


def resolve_sort_direction(raw_direction: str) -> str:
    if not isinstance(raw_direction, str):
        raise ValueError("direction must be text")

    # Tập đầu vào có chủ đích chỉ gồm chữ cái ASCII.
    if re.fullmatch(r"[A-Za-z]{3,4}", raw_direction) is None:
        raise ValueError("Invalid direction syntax")

    key = raw_direction.lower()
    if key not in SORT_DIRECTIONS:
        raise ValueError("Unsupported sort direction")
    return SORT_DIRECTIONS[key]
```

**Quan trọng:** chỉ dùng **giá trị đã ánh xạ từ allowlist** ở bước tạo SQL. Không kiểm tra `key` rồi quay lại nối `raw_direction`. Các giá trị như khoảng trắng dư, xuống dòng, ký tự Unicode gần giống hoặc chuỗi có hai từ khóa sẽ bị từ chối theo hợp đồng minh họa; đó là quyết định về **miền giá trị được phép**, không có nghĩa bản thân các ký tự này luôn nguy hiểm.

### 4.3. Nếu đầu vào là boolean hoặc enum nội bộ

Một thiết kế API có thể sử dụng `descending=true/false` thay vì chuỗi `ASC`/`DESC`. Khi đó server map boolean sang cú pháp:

```python
def sql_direction_from_descending(descending: bool) -> str:
    if type(descending) is not bool:
        raise ValueError("descending must be boolean")
    return "DESC" if descending else "ASC"
```

Ở API JSON, cần kiểm tra **đúng kiểu boolean**. Chuỗi `"false"` là một string truthy trong Python nếu dùng `bool("false")`, nên ép kiểu lỏng có thể đảo chiều sắp xếp trái ý định. Kiểu `bool` trong Python cũng là lớp con của `int`; kiểm tra `type(value) is bool` giúp thể hiện hợp đồng rõ ràng.

## 5. Chiều sắp xếp và cột sắp xếp là hai tham số độc lập

Client thường được chọn cả **sắp xếp theo trường nào** và **theo chiều nào**:

```text
GET /api/tickets?sort=created&direction=desc
```

**Tên cột cũng là cấu trúc SQL.** Nếu chỉ giới hạn `direction` nhưng vẫn nối trực tiếp `sort` vào `ORDER BY` thì vẫn còn SQL injection. Hai lựa chọn nên có hai allowlist:

```python
SORT_COLUMNS = {
    "created": "created_at",
    "title": "title",
    "priority": "priority",
}

SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}


def build_order_by(sort_key: str, direction_key: str) -> str:
    if sort_key not in SORT_COLUMNS:
        raise ValueError("Unsupported sort field")
    if direction_key not in SORT_DIRECTIONS:
        raise ValueError("Unsupported sort direction")

    column_sql = SORT_COLUMNS[sort_key]
    direction_sql = SORT_DIRECTIONS[direction_key]
    # id làm tiêu chí phụ để ổn định thứ tự khi giá trị cột trùng nhau.
    return f"{column_sql} {direction_sql}, id {direction_sql}"
```

Đoạn này chỉ hợp lệ khi `sort_key` và `direction_key` là string đơn đã được parse đúng hợp đồng; ứng dụng cần kiểm tra **kiểu và số lượng** ở biên API. Không cho client gửi tên cột SQL tùy ý, ví dụ `created_at`, rồi coi nó tương đương khóa nghiệp vụ `created`.

| Tham số | Client có thể gửi | Server thực sự đưa vào SQL |
| --- | --- | --- |
| `sort` | `created` | `created_at` |
| `sort` | `title` | `title` |
| `sort` | `priority` | `priority` |
| `direction` | `asc` | `ASC` |
| `direction` | `desc` | `DESC` |
| `sort` hoặc `direction` ngoài danh sách | Giá trị tùy ý | **Từ chối**, không tạo cú pháp từ input |

**Allowlist nên mô tả lựa chọn nghiệp vụ, không phơi bày SQL dialect**: client biết “ngày tạo” hoặc “mức ưu tiên” chứ không cần biết tên bảng, dấu quote identifier hay biểu thức truy vấn bên trong.

## 6. Ví dụ endpoint hoàn chỉnh: kiểm soát input, quyền và SQL

Giả sử ứng dụng có bảng:

```sql
CREATE TABLE tickets (
    id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    priority INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
```

`created_at` được lưu ở dạng timestamp ISO nhất quán trong ví dụ. Hệ thống thực tế phải định nghĩa rõ timezone, kiểu cột, collation và chính sách so sánh.

API `GET /api/tickets` nhận `sort`, `direction` và `page`. Hàm lõi sau dùng Python/SQLite và làm rõ các bước; `query_params` là ánh xạ tên tham số thành **danh sách giá trị** đã được web framework parse.

```python
import re
import sqlite3
from typing import Mapping, Sequence

SORT_COLUMNS = {
    "created": "created_at",
    "title": "title",
    "priority": "priority",
}
SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}
ALLOWED_PARAMS = frozenset({"sort", "direction", "page"})
PAGE_SIZE = 20
MAX_PAGE = 100


def get_one(
    query_params: Mapping[str, Sequence[str]],
    name: str,
    default: str,
) -> str:
    values = query_params.get(name, ())
    if len(values) > 1:
        raise ValueError(f"Duplicate query parameter: {name}")
    if len(values) == 0:
        return default
    value = values[0]
    if not isinstance(value, str):
        raise ValueError(f"Invalid type for {name}")
    return value


def parse_page(raw: str) -> int:
    if re.fullmatch(r"[0-9]{1,3}", raw) is None:
        raise ValueError("Invalid page format")
    page = int(raw)
    if not (1 <= page <= MAX_PAGE):
        raise ValueError("Page out of range")
    return page


def list_tickets(
    conn: sqlite3.Connection,
    current_tenant_id: int,
    query_params: Mapping[str, Sequence[str]],
):
    if set(query_params) - ALLOWED_PARAMS:
        raise ValueError("Unknown query parameter")

    sort_key = get_one(query_params, "sort", "created")
    direction_key = get_one(query_params, "direction", "desc")
    page = parse_page(get_one(query_params, "page", "1"))

    if sort_key not in SORT_COLUMNS:
        raise ValueError("Unsupported sort field")
    if direction_key not in SORT_DIRECTIONS:
        raise ValueError("Unsupported sort direction")

    column_sql = SORT_COLUMNS[sort_key]
    direction_sql = SORT_DIRECTIONS[direction_key]
    offset = (page - 1) * PAGE_SIZE

    sql = (
        "SELECT id, title, priority, created_at "
        "FROM tickets WHERE tenant_id = ? "
        f"ORDER BY {column_sql} {direction_sql}, id {direction_sql} "
        "LIMIT ? OFFSET ?"
    )
    return conn.execute(
        sql,
        (current_tenant_id, PAGE_SIZE, offset),
    ).fetchall()
```

**Những điểm bảo vệ chính:**

1. `sort` và `direction` chỉ được dùng làm **khóa tra cứu** trong hai mapping chứa hằng số SQL.
2. `page` là số nguyên giới hạn; `LIMIT` và `OFFSET` được truyền qua binding như **giá trị**.
3. Input sai kiểu, không có trong allowlist hoặc trùng tham số được **từ chối trước khi tạo SQL**.
4. `current_tenant_id` phải do server lấy từ **ngữ cảnh đã xác thực và được kiểm tra quyền**, không đọc từ `?tenant_id=...` của client.
5. `id` là tiêu chí phụ duy nhất, tạo thứ tự ổn định khi nhiều ticket có cùng `created_at`, `title` hoặc `priority`.

Đây là **hàm lõi**, chưa gồm route, connection lifecycle, lỗi HTTP và serialization theo một framework cụ thể. Việc chỉ lọc `tenant_id` chưa tự chứng minh người dùng được xem **mọi ticket trong tenant**; nếu sản phẩm có ACL theo ticket, phải thêm kiểm tra owner/role/ACL tại server.

### 6.1. Parse đúng tham số trùng tên

Một URL như:

```text
/api/tickets?direction=desc&direction=asc
```

có thể được các framework hoặc middleware xử lý khác nhau: lấy giá trị đầu, cuối hoặc danh sách. Nếu validator kiểm tra một giá trị nhưng handler dùng giá trị khác, kiểm tra an toàn có thể bị vô hiệu. Hàm `get_one` ở trên **từ chối tham số lặp**, bảo đảm một nghĩa duy nhất.

Với Flask, `request.args.getlist("direction")` giúp lấy tất cả giá trị; với Web API JavaScript, `URLSearchParams.getAll("direction")` có mục đích tương tự. Cần thống nhất parser và quy tắc percent-decoding, tránh tự giải mã nhiều lần ở các tầng.

### 6.2. Chính sách khi không có tham số hoặc sai tham số

```text
Không có direction -> mặc định "desc" (theo hợp đồng API)
direction=asc      -> chấp nhận
direction=desc     -> chấp nhận
direction=         -> trả lỗi, không coi là mặc định
direction=sideways -> trả lỗi
direction=DESC     -> trả lỗi theo chính sách exact lower-case
```

Có thể lựa chọn chính sách hỗ trợ case-insensitive như mục 4.2, nhưng **không nên âm thầm coi mọi giá trị lạ là mặc định** nếu điều đó che giấu lỗi tích hợp hoặc khiến client hiểu sai kết quả. Đặc biệt, với dữ liệu nhạy cảm, thay đổi sort hoặc filter ngoài ý định có thể dẫn tới hành vi không phù hợp với yêu cầu nghiệp vụ.

## 7. ORM và query builder: tạo cấu trúc bằng đối tượng thay vì chuỗi

Các ORM thường cung cấp phương thức chọn chiều sắp xếp mà không cần ghép văn bản SQL thủ công. Ví dụ với SQLAlchemy:

```python
from sqlalchemy import asc, desc, select

# Ticket là ORM model đã được định nghĩa.
SORT_FIELDS = {
    "created": Ticket.created_at,
    "title": Ticket.title,
}
SORT_DIRECTION_FUNCTIONS = {
    "asc": asc,
    "desc": desc,
}


def query_tickets(session, current_tenant_id, sort_key, direction_key):
    if sort_key not in SORT_FIELDS:
        raise ValueError("Unsupported sort field")
    if direction_key not in SORT_DIRECTION_FUNCTIONS:
        raise ValueError("Unsupported direction")

    field = SORT_FIELDS[sort_key]
    order_fn = SORT_DIRECTION_FUNCTIONS[direction_key]

    stmt = (
        select(Ticket)
        .where(Ticket.tenant_id == current_tenant_id)
        .order_by(order_fn(field), order_fn(Ticket.id))
        .limit(50)
    )
    return session.scalars(stmt).all()
```

Ở đây, `Ticket.created_at` và `Ticket.title` là **đối tượng cột do code quyết định**; `asc`/`desc` cũng là các hàm cố định được chọn từ mapping. ORM tạo biểu thức SQL có cấu trúc, còn `current_tenant_id` được truyền như một giá trị.

**Đừng suy ra ORM tự động chặn mọi injection.** Nhiều ORM cho phép SQL text/raw expression hoặc truy cập cột bằng tên động. Nếu ứng dụng truyền nguyên chuỗi `sort` hoặc `direction` từ request vào các API này mà không allowlist, nguy cơ vẫn còn. Kiểm tra rõ **API nào nhận đối tượng biểu thức có cấu trúc** và **API nào nhận chuỗi SQL tự do**.

## 8. Quy tắc sort nhiều cột và thứ tự ổn định

### 8.1. Tại sao cần tie-breaker?

Giả sử nhiều ticket có cùng ngày tạo:

```text
id    created_at
41    2026-11-01T09:00:00Z
42    2026-11-01T09:00:00Z
43    2026-11-01T09:00:00Z
```

Chỉ có `ORDER BY created_at DESC` thì các dòng cùng thời gian **không có thứ tự xác định được bảo đảm**. Khi phân trang, kết quả có thể bị lặp hoặc thiếu giữa các lần truy vấn, nhất là khi dữ liệu thay đổi. Thêm `id DESC` làm tiêu chí phụ tạo **thứ tự tổng xác định** trong một trạng thái dữ liệu nhất định:

```sql
ORDER BY created_at DESC, id DESC
```

Điều này cải thiện tính nhất quán của sort nhưng **không loại bỏ mọi hiệu ứng do dữ liệu bị thêm/sửa/xóa giữa các request**. Với phân trang yêu cầu ổn định cao, cân nhắc cursor/keyset pagination và chính sách snapshot.

### 8.2. Nếu người dùng được chọn nhiều tiêu chí sort

Đừng cho client gửi `sort=priority DESC, created_at ASC` rồi nối nguyên chuỗi vào SQL. Có thể thiết kế JSON/query data theo cấu trúc:

```json
{
  "sort": [
    {"field": "priority", "direction": "desc"},
    {"field": "created", "direction": "asc"}
  ]
}
```

Server giới hạn số tiêu chí, field được phép, direction được phép và chính sách field trùng; chỉ sau đó mới sinh biểu thức:

```python
SORT_COLUMNS = {
    "priority": "priority",
    "created": "created_at",
}
SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}


def compile_sort_specs(specs):
    if not isinstance(specs, list) or not (1 <= len(specs) <= 2):
        raise ValueError("Invalid sort specification count")

    clauses = []
    used_fields = set()
    for item in specs:
        if not isinstance(item, dict) or set(item) != {"field", "direction"}:
            raise ValueError("Invalid sort specification")
        field_key = item["field"]
        direction_key = item["direction"]
        if type(field_key) is not str or type(direction_key) is not str:
            raise ValueError("Sort field and direction must be text")
        if field_key not in SORT_COLUMNS or direction_key not in SORT_DIRECTIONS:
            raise ValueError("Unsupported sort option")
        if field_key in used_fields:
            raise ValueError("Duplicate sort field")

        used_fields.add(field_key)
        clauses.append(
            f"{SORT_COLUMNS[field_key]} {SORT_DIRECTIONS[direction_key]}"
        )

    # Cột id duy nhất được server thêm để ổn định thứ tự.
    clauses.append("id ASC")
    return ", ".join(clauses)
```

Các chuỗi trong kết quả đều đến từ **mapping và hằng số phía server**. Nếu phần cho phép nhiều cột có yêu cầu riêng như `NULLS FIRST/LAST`, collation, biểu thức tính điểm, hãy định nghĩa **những lựa chọn bổ sung có kiểm soát**, không nhận một “SQL fragment” tự do.

## 9. `NULLS FIRST`/`NULLS LAST` và collation không thuộc direction

Giá trị `NULL` có thể được sắp xếp trước hoặc sau các giá trị khác tùy database, chiều sort và cú pháp được hỗ trợ. Một số SQL dialect hỗ trợ:

```sql
ORDER BY priority DESC NULLS LAST
```

Nhưng **`NULLS LAST` không phải tên khác của `DESC`**, và hỗ trợ/sắp xếp mặc định có thể khác giữa hệ quản trị. Không nên mở rộng allowlist direction thành “bất cứ chuỗi nào bắt đầu bằng `ASC` hoặc `DESC`”. Nếu sản phẩm cần tùy chọn vị trí null:

1. Định nghĩa `nullPosition` là lựa chọn riêng trong hợp đồng API.
2. Kiểm tra thuộc tập `first`/`last`, hoặc cố định chính sách phía server.
3. Ánh xạ thành cú pháp do server sở hữu **chỉ khi SQL dialect hỗ trợ**; nếu không, dùng cấu trúc tương đương đã được kiểm thử.
4. Kiểm tra kế hoạch truy vấn vì biểu thức xử lý null có thể ảnh hưởng hiệu năng/index.

Tương tự, collation như phân biệt hoa/thường, dấu tiếng Việt hay quy tắc ngôn ngữ không nên đến từ chuỗi SQL do client gửi. Nếu thực sự hỗ trợ, hãy định nghĩa một enum `locale` hoặc `collationMode` và ánh xạ sang **những cấu hình/biểu thức đã được ứng dụng chấp thuận**.

## 10. Sort direction không tự giải quyết phân quyền và hiệu năng

### 10.1. Authorization phải ràng buộc dữ liệu được sắp xếp

Một câu SQL có `ORDER BY ... ASC` hoàn toàn hợp lệ vẫn có thể trả dữ liệu sai quyền nếu `WHERE` không giới hạn tài nguyên của người gọi:

```python
# Chống SQL injection ở direction nhưng có thể sai quyền nếu thiếu scope:
sql = f"SELECT id, title FROM tickets ORDER BY id {safe_direction}"
```

**Allowlist không phải authorization.** Phải lấy danh tính, tenant, vai trò và ACL từ context đã xác thực, rồi giới hạn tập dòng và trường được trả về theo quyền **trước khi tạo kết quả**. Ẩn ticket trên giao diện hoặc chỉ hiển thị nút sort được phép không thể thay thế kiểm tra quyền ở server.

### 10.2. Khả năng dùng index và thứ tự thực thi

Chuyển giữa `ASC` và `DESC` có thể thay đổi khả năng tận dụng index hoặc yêu cầu sắp xếp thêm tùy bộ lọc, collation, index và SQL engine. Với index phù hợp, một số hệ quản trị có thể quét ngược index để hỗ trợ chiều đảo mà không cần index mới. Tuy nhiên, **không nên suy ra mọi tổ hợp cột/chiều đều rẻ như nhau**.

Các tình huống cần đo:

- Bảng có nhiều dòng, nhiều tenant và độ chọn lọc khác nhau.
- Sắp xếp theo cột không có index phù hợp.
- Nhiều cột sort với chiều hỗn hợp như `priority DESC, created_at ASC`.
- Dữ liệu nhiều `NULL` hoặc dùng collation đặc biệt.
- `LIMIT` nhỏ nhưng engine vẫn phải lọc/sắp xếp một tập lớn trước khi lấy kết quả.
- `OFFSET` quá cao khi trang sâu làm engine phải bỏ qua nhiều dòng.

Kết hợp allowlist với giới hạn `pageSize`, trần độ sâu trang, index phù hợp và quan sát slow query/latency. **Một request có SQL hợp lệ vẫn có thể tốn tài nguyên** nếu nghiệp vụ cho chọn tổ hợp sort quá đắt.

### 10.3. Cursor/keyset pagination cũng phải theo chiều sort

Khi sử dụng keyset pagination trên thứ tự giảm dần:

```sql
SELECT id, title, created_at
FROM tickets
WHERE tenant_id = ?
  AND (
      created_at < ?
      OR (created_at = ? AND id < ?)
  )
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

Các giá trị cursor và `tenant_id` được **bind**, còn operator `<` và `DESC` được **chọn bởi ứng dụng**. Với chiều tăng dần, điều kiện cursor tương ứng thường dùng `>` và `ASC` trong trường hợp giá trị không `NULL`, thứ tự tổng đã định nghĩa và kiểu dữ liệu nhất quán.

Không chỉ thay `DESC` thành `ASC` mà quên sửa điều kiện cursor, nếu không có thể bỏ sót hoặc trả lặp bản ghi. Cursor cần gắn với **sort field, direction và filter hiện hành**; định dạng và tính toàn vẹn của cursor phải được thiết kế để người dùng không tự thay đổi phạm vi dữ liệu hay tạo truy vấn quá đắt. Nếu sort field nullable hoặc collation phức tạp, cần thiết kế so sánh cursor phù hợp với quy tắc sắp xếp đó.

## 11. Những nhầm lẫn cần tránh

**“Có prepared statement nên có thể bind `ASC` hoặc `DESC` vào `ORDER BY`.”** Prepared statement xử lý **giá trị**, không thay thế keyword hoặc identifier. Dùng mapping/ORM API để tạo cấu trúc đã được kiểm soát.

**“Input đã được `upper()` nên không còn SQL injection.”** Chuyển hoa/thường không loại bỏ dấu phân cách hoặc biểu thức SQL. Chỉ **allowlist đúng hai lựa chọn**, rồi dùng từ khóa cố định.

**“Chỉ cần kiểm tra chuỗi bắt đầu bằng `ASC` hoặc `DESC`.”** Kiểm tra prefix vẫn cho phép phần còn lại của chuỗi trở thành cú pháp. Kiểm tra **toàn bộ giá trị**, đúng kiểu và đúng hợp đồng.

**“Sort field đã được allowlist nên direction có thể nối tự do.”** Field và direction là hai phần cú pháp khác nhau; cả hai phải được kiểm soát.

**“Cấm dấu nháy đơn là đủ để chống injection trong `ORDER BY`.”** Các vị trí cú pháp không phải literal chuỗi không nhất thiết cần dấu nháy để bị thay đổi ngữ nghĩa. Blacklist ký tự không thay thế allowlist.

**“Có ORM là không bao giờ xảy ra SQL injection.”** ORM thường cung cấp API biểu thức an toàn, nhưng vẫn có API SQL raw hoặc nội suy chuỗi. Phải kiểm tra chính xác cách sử dụng.

**“Sort an toàn nghĩa là người dùng được đọc mọi bản ghi.”** Ngăn SQL injection không chứng minh quyền. Phân quyền theo tenant, owner, ACL và field vẫn cần thực thi.

**“`LIMIT 20` nghĩa là truy vấn luôn nhanh.”** Engine vẫn có thể phải xét rất nhiều dòng trước khi chọn 20 kết quả; cần index, giới hạn và theo dõi hiệu năng.

## 12. Kiểm thử allowlist và các ranh giới liên quan

### 12.1. Ma trận kiểm thử

| Input | Thuộc tính cần kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| `direction=asc` | Đường đi hợp lệ | `ORDER BY ... ASC` |
| `direction=desc` | Đường đi hợp lệ | `ORDER BY ... DESC` |
| Không có `direction` | Hợp đồng default | Chọn `desc` nếu API công bố default như vậy |
| `direction=DESC` | Chính sách exact lowercase | Từ chối, trừ khi chủ động hỗ trợ ASCII case-insensitive |
| `direction=` | Chuỗi rỗng | Từ chối thay vì bỏ qua lặng lẽ |
| `direction=desc%20` | Khoảng trắng sau decoding | Từ chối theo exact policy |
| `direction=desc&direction=asc` | Tham số lặp | Từ chối nếu chỉ hỗ trợ một giá trị |
| `direction[]=asc` | Parser có thể tạo array/object | Từ chối kiểu/khóa không đúng hợp đồng |
| `direction=desc,created_at` | Phần SQL ngoài allowlist | Từ chối trước khi tạo SQL |
| `direction=desc;other` | Chuỗi có token phân tách | Từ chối nguyên giá trị |
| `sort=unknown` | Allowlist cột | Từ chối dù direction hợp lệ |
| `sort=created&direction=desc` | Cặp lựa chọn hợp lệ | Cột và keyword đều từ mapping server |
| `page=-1`, `page=999999` | Giới hạn phân trang | Từ chối theo hợp đồng |
| Dòng có giá trị sort trùng nhau | Thứ tự ổn định | Có tiêu chí thứ cấp như `id` |
| Người dùng yêu cầu ticket ngoài quyền | Authorization | Không trả bản ghi trái phép |
| Tổ hợp sort trên dữ liệu lớn | Availability | Query bị giới hạn theo chính sách và đạt ngân sách tài nguyên |

Đối với `direction`, test quan trọng nhất là **hàm tạo SQL chỉ trả về hai từ khóa do ứng dụng định nghĩa**. Không chỉ kiểm tra endpoint phản hồi `200` với input hợp lệ; cần xác nhận input khác bị từ chối và không tới bước thực thi truy vấn tùy ý.

### 12.2. Unit test cho mapping

Giả sử hàm `resolve_sort_direction` ở mục 4.1 dùng chính sách exact lowercase:

```python
import pytest


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("asc", "ASC"),
        ("desc", "DESC"),
    ],
)
def test_direction_allowlist_accepts_expected_values(raw, expected):
    assert resolve_sort_direction(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["ASC", "Desc", "", "desc ", "desc,title", "desc;other", None, 1],
)
def test_direction_allowlist_rejects_unexpected_values(raw):
    with pytest.raises(ValueError):
        resolve_sort_direction(raw)
```

Nếu dự án chọn chính sách case-insensitive, điều chỉnh expected results nhất quán và kiểm tra parser ASCII như mục 4.2. Không dùng một bài test có chính sách khác với code triển khai.

### 12.3. Tích hợp với database và kiểm thử quyền

Với bộ dữ liệu nhỏ có timestamp/priority/title trùng nhau, hãy xác nhận:

1. `asc` cho thứ tự tăng theo field đã chọn; `desc` cho thứ tự đảo tương ứng.
2. Các dòng trùng giá trị field được sắp xếp ổn định theo `id`.
3. Input không hợp lệ không gọi driver thực thi SQL.
4. `tenant_id` được truyền qua binding và do context xác thực cung cấp.
5. Người dùng khác tenant hoặc không có quyền với ticket không thấy dòng trái phép, dù họ gửi direction hợp lệ.
6. `LIMIT`/`OFFSET` thực sự là giá trị đã được bind; giá trị trang bị chặn trong miền cho phép.
7. Không xuất SQL raw, stack trace hoặc dữ liệu nhạy cảm trong lỗi trả client.
8. Với tập dữ liệu lớn, dùng `EXPLAIN`/query plan và đo latency tại môi trường kiểm thử phù hợp để bảo đảm lựa chọn sort đạt ngưỡng vận hành.

Trong test cho API thực tế, có thể dùng spy/mock ở ranh giới database để xác nhận **query text chỉ chứa từ khóa/cột đã được allowlist** và **tham số được truyền riêng**, sau đó kiểm thử tích hợp với database thật để kiểm tra cú pháp và kế hoạch thực thi. Không tạo các request stress vượt tài nguyên cho phép khi chỉ cần xác minh logic direction.

## 13. Liên hệ với các bộ diễn giải khác

Nguyên tắc **“giá trị người dùng chỉ được chọn từ những cấu trúc đã khai báo”** áp dụng rộng hơn SQL, nhưng mỗi hệ thống có API và ngữ pháp riêng:

| Công nghệ | Lựa chọn cấu trúc do client yêu cầu | Cách kiểm soát |
| --- | --- | --- |
| **NoSQL** | Chiều sort `1`/-`1`, field tìm kiếm | Map enum sang field và số chiều do server khai báo; schema/type validation |
| **OS command** | Chế độ chạy, option hoặc thứ tự hiển thị | Map enum sang option cố định; gọi executable bằng argument array |
| **LDAP/XPath** | Thuộc tính/nút hoặc kiểu lọc | Allowlist tên thuộc tính, biểu thức cố định; escape/bind giá trị |
| **Template** | Mẫu giao diện hoặc kiểu thứ tự | Map enum sang tên template đã đăng ký; truyền dữ liệu qua biến |
| **HTML/XSS** | Hiển thị tiêu đề, hướng sort hoặc liên kết | DOM `textContent`/output encoding; không để dữ liệu quyết định HTML/JS tùy ý |
| **LLM/agent** | Chọn thao tác sắp xếp hoặc workflow | Task enum, quyền công cụ và schema cưỡng chế bằng code; không làm theo chỉ thị từ nội dung kém tin cậy |

Lưu ý: `ASC` và `DESC` là từ khóa SQL, **không được sao chép nguyên xi** sang NoSQL hoặc command. Chẳng hạn MongoDB có cú pháp sort với hướng dạng `1` và `-1`, còn một tiện ích dòng lệnh có thể dùng flag riêng. Biện pháp chung là chọn từ **bộ giá trị nội bộ an toàn cho đúng engine**.

Việc sắp xếp kết quả đã truy vấn cũng không bỏ qua **output encoding** khi hiển thị tiêu đề trên HTML và không bỏ qua **authorization** trước khi đưa dữ liệu ra client. Một biện pháp tại `ORDER BY` không thay thế các lớp phòng thủ cho những ngữ cảnh thực thi khác.

## 14. Bài tập vận dụng: danh sách giao dịch nhiều tenant

Một ứng dụng cung cấp API:

```text
GET /transactions?sort=amount&direction=DESC&page=3
```

Yêu cầu nghiệp vụ:

- Có thể sort theo `date`, `amount` hoặc `status`.
- Có thể chọn tăng/giảm, không chấp nhận biểu thức SQL tự do.
- Chỉ trả giao dịch thuộc phạm vi quyền của chủ thể đã xác thực.
- Trang tối đa 50 dòng; sắp xếp phải ổn định.
- Client đang gửi `DESC` viết hoa.

**Câu hỏi thiết kế:**

1. API sẽ yêu cầu `asc`/`desc` viết thường chính xác hay chấp nhận biến thể ASCII? Nếu chấp nhận `DESC`, chuẩn hóa và allowlist theo trình tự nào?
2. `amount`, `date` và `status` ánh xạ sang identifier hoặc biểu thức SQL nào **do server định nghĩa**?
3. Khi nhiều giao dịch có cùng `amount`, cần tiêu chí phụ nào để thứ tự ổn định?
4. Tenant/ACL được lấy từ nguồn nào và kiểm tra ở đâu? Có cho client tự gửi `tenant_id` để quyết định phạm vi không?
5. Nếu trường `status` có collation hoặc giá trị `NULL`, điều đó ảnh hưởng đến trật tự và index thế nào?
6. Test nào chứng minh chuỗi `direction` ngoài allowlist bị từ chối **trước khi** gửi câu SQL tới database?

**Một thiết kế tham khảo:** nhận `sort`/`direction` như enum; quy định chính sách case cho direction; ánh xạ sang hằng số/đối tượng cột của server; tạo `ORDER BY <field> <direction>, id <direction>`; bind bộ lọc, `LIMIT`/`OFFSET`; thêm tenant/ACL theo context đã xác thực; đo hiệu năng của các tổ hợp sort được hỗ trợ. Nếu dùng keyset pagination, cần xây lại điều kiện cursor tương ứng với chiều và tiêu chí sort đã chọn.

## 15. Ghi nhớ

**`ASC` và `DESC` là cấu trúc SQL.** Prepared statement thông thường không cho phép dùng một bind parameter để thay keyword của `ORDER BY`. Muốn client chọn chiều sắp xếp, hãy **kiểm tra toàn bộ giá trị trong allowlist** rồi ánh xạ sang đúng `ASC` hoặc `DESC` do ứng dụng kiểm soát.

Khi truy vấn có cả `sort field` và `sort direction`, phải kiểm soát **cả tên cột lẫn chiều**, sử dụng binding cho mọi **giá trị** SQL khác, thêm tie-breaker để có thứ tự ổn định, và giới hạn quyền truy cập/tài nguyên ở các lớp tương ứng. Normalization, ORM hoặc `LIMIT` đơn lẻ đều không thay thế cho allowlist khi input quyết định cú pháp.

Khi review code, hãy hỏi: **“Phần `ORDER BY` đang được tạo từ những hằng số/biểu thức do server sở hữu, hay có một chuỗi nguyên gốc từ request đang quyết định SQL syntax?”**
