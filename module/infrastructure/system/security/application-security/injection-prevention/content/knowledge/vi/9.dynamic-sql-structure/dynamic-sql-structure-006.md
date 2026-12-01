# Dynamic WHERE: xây dựng điều kiện SQL động mà không tạo SQL injection

## 1. Dynamic WHERE là gì?

**Dynamic WHERE** là kỹ thuật xây dựng phần điều kiện lọc `WHERE` của câu SQL dựa trên những tiêu chí người dùng hoặc nghiệp vụ thực sự yêu cầu. Ví dụ, một API tìm đơn hàng có thể cho phép lọc theo trạng thái, khoảng giá, ngày tạo, email khách hàng và danh sách mã đơn. Nếu người dùng không truyền một tiêu chí tùy chọn, ứng dụng có thể không thêm điều kiện tương ứng.

Một yêu cầu tìm kiếm minh họa:

~~~json
{
  "status": "paid",
  "min_total_minor": 100000,
  "created_from": "2026-11-01",
  "q": "Nguyễn"
}
~~~

Ứng dụng có thể cần một truy vấn tương đương:

~~~sql
SELECT id, status, total_minor, created_on
FROM orders
WHERE tenant_id = ?
  AND is_deleted = 0
  AND status = ?
  AND total_minor >= ?
  AND created_on >= ?
  AND (
      customer_name LIKE ? ESCAPE '\'
      OR customer_email LIKE ? ESCAPE '\'
  )
ORDER BY created_on DESC, id DESC
LIMIT ?;
~~~

Ở ví dụ này, **cấu trúc SQL do server quyết định**, còn các giá trị do người dùng gửi được truyền qua **parameter binding**. Mọi điều kiện lọc tùy chọn được chọn từ các nhánh đã lập trình, không nhận một chuỗi SQL tùy ý từ client.

Ngược lại, nếu backend cho phép client gửi `where_clause` hoặc tự ghép các field vào `WHERE` bằng f-string, giá trị không tin cậy có cơ hội biến thành cú pháp SQL. Đây là một nguồn **SQL injection** phổ biến, đặc biệt ở màn hình tìm kiếm, báo cáo tùy biến, bộ lọc bảng dữ liệu và dịch vụ xuất file.

Bài **Dynamic WHERE** thuộc chương **SQL cấu trúc động** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như lệnh/truy vấn/cú pháp; các nguyên tắc ở đây cũng liên quan đến NoSQL, OS command, LDAP/XPath, template, XSS và prompt injection, nhưng trọng tâm là **điều kiện SQL động an toàn**.

Sau bài này, bạn có thể:

1. Phân biệt **cấu trúc điều kiện động** với **giá trị tham số động**.
2. Xây bộ lọc tùy chọn có schema, allowlist và parameter binding.
3. Xử lý đúng `AND`/`OR`, `IN`, `LIKE`, `NULL`, khoảng giá/ngày và nhóm điều kiện.
4. Đảm bảo ràng buộc **tenant/authorization** không bị nới lỏng bởi bộ lọc tùy chọn.
5. Chọn query builder/ORM phù hợp và kiểm thử những bất biến bảo mật của truy vấn.

## 2. Vấn đề cốt lõi: hai loại “động” khác nhau

Trong một câu SQL động có ít nhất hai thứ có thể thay đổi:

- **Cấu trúc điều kiện:** có thêm `status = ?` hay không, chọn `>=` hay `<=`, nối bằng `AND` hay `OR`, số placeholder của `IN`, tên cột được dùng.
- **Giá trị điều kiện:** `"paid"`, `100000`, `"2026-11-01"`, email hoặc ID người dùng.

Các placeholder của driver thường dành cho **literal values**, không đại diện tùy ý cho keyword, tên cột, operator hay cả đoạn `WHERE`. Vì vậy:

> **Chỉ cho phép client chọn trong tập cấu trúc SQL đã được server định nghĩa; mọi dữ liệu dùng trong cấu trúc đó phải được bind như giá trị.**

~~~mermaid
flowchart TD
    A["HTTP / webhook / report filters"] --> B["Parse + strict schema validation"]
    B --> C["Quyết định nhánh predicate<br/>server-controlled"]
    B --> D["Giá trị đã validate<br/>bound parameters"]
    E["Phạm vi bắt buộc:<br/>tenant, ACL, deleted flag"] --> F["Query builder"]
    C --> F
    D --> F
    F --> G["SQL text có placeholder<br/>+ params theo thứ tự"]
    G --> H["Driver / database"]
    H --> I["Các record trong phạm vi cho phép"]
~~~

Ví dụ bảng so sánh:

| Thành phần | Có thể đến thẳng từ input không? | Cách xử lý an toàn |
| --- | --- | --- |
| `status` = `"paid"` | Giá trị `"paid"` có thể đến từ client | Validate enum, bind value |
| Điều kiện `status = ?` | Không để client gửi nguyên văn | Thêm literal/AST do server định nghĩa |
| Cột `created_on` | Không dùng chuỗi raw từ client | Chọn từ mapping allowlist |
| Toán tử `>=`, `<=` | Không để client gửi tùy ý | Chọn một trong các nhánh được hỗ trợ |
| Giá trị ngày hoặc số tiền | Có thể đến từ client | Validate kiểu, miền và bind |
| `tenant_id` của phiên đã xác thực | Không lấy quyền từ giá trị client tự khai | Lấy từ authenticated server context |
| `AND`/`OR` và dấu ngoặc | Không nối tự do từ query parameter | Ghép AST/predicate cố định, bao nhóm |
| `ORDER BY` và `LIMIT` | Cấu trúc do server quản lý | Cột/hướng allowlist, limit hợp lệ và bind nếu driver hỗ trợ |

Một bộ lọc SQL an toàn không phụ thuộc vào việc người dùng **không biết** cú pháp SQL. Nó hoạt động ngay cả khi người dùng nhập ký tự trông như SQL, vì giá trị đó không thể chi phối cấu trúc truy vấn.

## 3. Anti-pattern: ghép thẳng điều kiện từ request

### 3.1. Nối chuỗi SQL bằng f-string

~~~python
# Không an toàn: ví dụ chỉ để nhận diện lỗi.
def search_orders_bad(conn, raw_filters):
    sql = "SELECT id FROM orders WHERE 1 = 1"
    if "status" in raw_filters:
        sql += f" AND status = '{raw_filters['status']}'"
    if "min_total" in raw_filters:
        sql += f" AND total_minor >= {raw_filters['min_total']}"
    return conn.execute(sql).fetchall()
~~~

`raw_filters` đến từ JSON request. Nối chuỗi biến nội dung gửi đến thành một phần câu SQL; nó có thể gây lỗi cú pháp hoặc làm thay đổi điều kiện. Việc `status` là một chuỗi trông hợp lệ không thay đổi nguyên nhân gốc. `WHERE 1 = 1` cũng **không phải biện pháp phòng vệ**; đây chỉ là một mẹo lắp điều kiện cho tiện.

Thêm denylist như chặn `'`, `--` hay `OR` không giải quyết vấn đề. Nó có thể chặn dữ liệu hợp lệ trong khi vẫn không bảo đảm ranh giới dữ liệu/cú pháp ở mọi SQL dialect.

### 3.2. Nhận nguyên `WHERE` từ client

~~~json
{
  "where": "status = 'paid' AND total_minor >= 100000"
}
~~~

Nếu backend thực hiện:

~~~python
# Không an toàn: người gửi quyết định expression SQL.
query = "SELECT * FROM orders WHERE " + request_data["where"]
~~~

thì ứng dụng đã trao cho client quyền soạn một phần SQL. Parameter binding ở nơi khác không giúp nếu nguyên expression này vẫn được ghép thẳng vào câu lệnh. Một DSL truy vấn do sản phẩm thiết kế có thể an toàn **nếu được parse thành cấu trúc hạn chế và compile có kiểm soát**, nhưng không được đối xử nó như SQL raw.

### 3.3. Trộn điều kiện bắt buộc với điều kiện tự chọn

Một lỗi khác không cần cú pháp injection vẫn làm lộ dữ liệu:

~~~sql
-- Sai ngữ nghĩa phạm vi khi OR không được nhóm đúng.
SELECT id FROM orders
WHERE tenant_id = ? AND status = ?
   OR customer_email = ?;
~~~

Trong SQL, `AND` thường có độ ưu tiên cao hơn `OR`. Câu trên tương đương:

~~~sql
WHERE (tenant_id = ? AND status = ?)
   OR customer_email = ?;
~~~

Nhánh `customer_email = ?` không chịu điều kiện `tenant_id`. Nếu truy vấn trả về bản ghi của tenant khác, đó là lỗi **điều kiện logic/authorization**, ngay cả khi mọi value đã parameterize.

Cách nhóm đúng khi nghiệp vụ yêu cầu lọc trong cùng tenant:

~~~sql
WHERE tenant_id = ?
  AND (status = ? OR customer_email = ?);
~~~

Đây là lý do query builder cần quản lý **cây biểu thức (AST)** hoặc dấu ngoặc rõ ràng, không chỉ nối một danh sách chuỗi bất kỳ.

## 4. Quy trình xây Dynamic WHERE an toàn

Một thiết kế có thể chia thành sáu bước:

1. **Chốt API filter contract.** Liệt kê trường được phép: `status`, `min_total_minor`, `created_from`, `q`, `ids`... Quy định kiểu, miền, số lượng và hành vi khi trường thiếu/null/rỗng.
2. **Parse và validate nghiêm ngặt.** Trường bất ngờ bị từ chối hoặc được bỏ qua có chủ đích. Không dùng object raw làm SQL fragment; không tự động ép object thành chuỗi.
3. **Đưa các predicate bảo vệ vào nền tảng.** Điều kiện tenant, visibility, soft-delete và các quy tắc quyền phải được cưỡng chế độc lập với filter tùy chọn.
4. **Thêm predicate từ các nhánh cố định.** Chọn literal SQL hoặc AST do code server định nghĩa; không nhận operator, identifier hoặc expression SQL raw.
5. **Bind mọi literal value.** Mỗi placeholder có đúng một tham số và kiểu thích hợp; hạn chế `IN` dài, ký tự wildcard của `LIKE`, khoảng giá/ngày và cardinality.
6. **Kiểm thử và giám sát.** Quan sát query shape, số lượng params, phạm vi tenant, kết quả DB và độ tốn tài nguyên, không chỉ HTTP status.

Có thể minh họa sự phân tách:

~~~text
Request: {"status":"paid", "min_total_minor":100000}

Server chọn các predicate:
    tenant_id = ?
    is_deleted = 0
    status = ?
    total_minor >= ?

Server tạo params:
    [trusted_tenant_id, "paid", 100000]

Driver nhận SQL và params riêng biệt.
~~~

Điều kiện `is_deleted = 0` là literal server quyết định; không buộc mọi hằng số phải bind nếu nó hoàn toàn do server kiểm soát. Với giá trị đến từ input, dùng tham số là cơ chế mặc định nên chọn.

## 5. Ví dụ Python/sqlite3: bộ lọc tùy chọn có kiểm soát

Giả định bảng `orders` trong ứng dụng có các cột:

| Cột | Vai trò |
| --- | --- |
| `id` | Khóa nguyên nội bộ |
| `tenant_id` | Phạm vi tổ chức sở hữu đơn |
| `is_deleted` | Cờ soft-delete (0/1) |
| `status` | Enum `pending` / `paid` / `cancelled` |
| `total_minor` | Giá trị tiền ở đơn vị nhỏ nhất |
| `created_on` | Chuỗi ngày chuẩn `YYYY-MM-DD` trong ví dụ |
| `customer_name`, `customer_email` | Text tìm kiếm |

Yêu cầu nghiệp vụ là cho phép lọc tùy chọn trên các trường kể trên, nhưng **không cho phép client tắt điều kiện tenant/soft-delete**. Đoạn mã này chỉ minh họa SQL theo SQLite và schema có `created_on` đã chuẩn hóa dạng ngày ISO; ở production lưu timestamp/timezone, cần định nghĩa UTC boundary rõ ràng.

### 5.1. Định nghĩa validator nhỏ và escape wildcard

~~~python
from datetime import date

ALLOWED_STATUSES = {"pending", "paid", "cancelled"}
ALLOWED_FILTER_FIELDS = {
    "status",
    "min_total_minor",
    "max_total_minor",
    "created_from",
    "created_before",
    "q",
    "ids",
    "limit",
}

def require_date(value, field):
    if type(value) is not str or len(value) != 10:
        raise ValueError(f"Invalid {field}")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Invalid {field}") from exc
    if parsed.isoformat() != value:
        raise ValueError(f"Expected YYYY-MM-DD in {field}")
    return value

def require_minor_amount(value, field):
    if type(value) is not int or not 0 <= value <= 1_000_000_000_000:
        raise ValueError(f"Invalid {field}")
    return value

def escape_sqlite_like_literal(value: str) -> str:
    # Escaping dành cho LIKE pattern, KHÔNG thay SQL parameterization.
    return (
        value.replace("\\", "\\\\")
             .replace("%", "\\%")
             .replace("_", "\\_")
    )
~~~

Điểm cần phân biệt: hàm `escape_sqlite_like_literal` chỉ phục vụ ngữ nghĩa tìm **chuỗi literal** trong `LIKE`, không phải “hàm escape chống SQL injection” chung. Nếu muốn tìm kiếm wildcard do người dùng cung cấp, cần hợp đồng khác và giới hạn tài nguyên phù hợp.

### 5.2. Xây SQL structure và params riêng

~~~python
def build_orders_query(filters, trusted_tenant_id):
    if type(filters) is not dict:
        raise ValueError("Expected filter object")
    if set(filters) - ALLOWED_FILTER_FIELDS:
        raise ValueError("Unsupported filter field")
    if type(trusted_tenant_id) is not int or trusted_tenant_id <= 0:
        raise ValueError("Invalid tenant context")

    clauses = [
        "tenant_id = ?",  # Bắt buộc; không nằm trong filters.
        "is_deleted = 0",
    ]
    params = [trusted_tenant_id]

    if "status" in filters:
        status = filters["status"]
        if type(status) is not str or status not in ALLOWED_STATUSES:
            raise ValueError("Invalid status")
        clauses.append("status = ?")
        params.append(status)

    minimum = None
    maximum = None

    if "min_total_minor" in filters:
        minimum = require_minor_amount(
            filters["min_total_minor"], "min_total_minor"
        )
        clauses.append("total_minor >= ?")
        params.append(minimum)

    if "max_total_minor" in filters:
        maximum = require_minor_amount(
            filters["max_total_minor"], "max_total_minor"
        )
        clauses.append("total_minor <= ?")
        params.append(maximum)

    if minimum is not None and maximum is not None and minimum > maximum:
        raise ValueError("Invalid total range")

    start = None
    end = None

    if "created_from" in filters:
        start = require_date(filters["created_from"], "created_from")
        clauses.append("created_on >= ?")
        params.append(start)

    if "created_before" in filters:
        end = require_date(filters["created_before"], "created_before")
        clauses.append("created_on < ?")  # Cận trên độc quyền.
        params.append(end)

    if start is not None and end is not None and start >= end:
        raise ValueError("Invalid date range")

    if "q" in filters:
        query_text = filters["q"]
        if type(query_text) is not str or not 1 <= len(query_text) <= 100:
            raise ValueError("Invalid search text")
        pattern = "%" + escape_sqlite_like_literal(query_text) + "%"

        # Cặp OR được nhóm, không thể nới lỏng phạm vi tenant.
        clauses.append(
            r"(customer_name LIKE ? ESCAPE '\' "
            r"OR customer_email LIKE ? ESCAPE '\')"
        )
        params.extend((pattern, pattern))

    if "ids" in filters:
        ids = filters["ids"]
        if type(ids) is not list or len(ids) > 100:
            raise ValueError("Invalid ID list")
        if any(type(i) is not int or i <= 0 for i in ids):
            raise ValueError("Invalid ID")
        if not ids:
            clauses.append("1 = 0")  # [] phải trả rỗng, không bỏ lọc.
        else:
            marks = ", ".join("?" for _ in ids)
            clauses.append(f"id IN ({marks})")
            params.extend(ids)

    limit = filters.get("limit", 50)
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid limit")

    sql = (
        "SELECT id, status, total_minor, created_on "
        "FROM orders WHERE "
        + " AND ".join(clauses)
        + " ORDER BY created_on DESC, id DESC LIMIT ?"
    )
    params.append(limit)
    return sql, tuple(params)
~~~

### 5.3. Gọi database theo giao diện parameter binding

~~~python
def search_orders(connection, user_filters, authenticated_tenant_id):
    sql, params = build_orders_query(
        user_filters, authenticated_tenant_id
    )
    return connection.execute(sql, params).fetchall()

results = search_orders(
    connection,
    {
        "status": "paid",
        "min_total_minor": 100000,
        "q": "Nguyễn",
        "ids": [12, 23, 34],
        "limit": 20,
    },
    authenticated_tenant_id,
)
~~~

**Vì sao cách này an toàn hơn?**

- Danh sách field được phép rõ ràng; client không thể tự gửi `where` hay `tenant_id` để thay điều kiện bảo vệ.
- `clauses` chỉ chứa các đoạn cú pháp cố định do server định nghĩa, ngoại trừ **số lượng placeholder** tạo từ độ dài danh sách đã giới hạn; bản thân ID vẫn được bind.
- Mỗi lần thêm `?` phải thêm một giá trị vào `params` đúng thứ tự.
- `q` được bind; hai nhánh `OR` bao trong dấu ngoặc để không vô tình vượt `tenant_id = ?`.
- Phân biệt trường không xuất hiện và trường có giá trị sai: `status: null` bị từ chối chứ không âm thầm bỏ điều kiện.
- Danh sách `ids: []` có ngữ nghĩa “không khớp ID nào”, không vô tình biến thành “không lọc theo ID”.
- Số tiền, ngày và limit có loại/miền giá trị giới hạn; không để một query hợp lệ cú pháp thành truy vấn không giới hạn.

**Giới hạn của ví dụ:** không triển khai authentication, schema database, index, transaction hay cơ chế kiểm soát quyền phức tạp. Chỉ dùng `tenant_id` từ một ngữ cảnh đã được xác minh; nơi nhiều user có quyền khác nhau trong cùng tenant, còn phải thêm điều kiện ACL thích hợp. Với timestamp thay vì `created_on`, phải chuyển date filter thành các biên thời gian UTC đã chuẩn hóa và bind theo kiểu driver, không áp đặt so sánh text `YYYY-MM-DD` lên timestamp tùy ý. Độ dài `q` ở đây là số code point Python, không phải byte; nếu cần bảo vệ tài nguyên, hãy giới hạn bytes/tài nguyên ở ingress nữa.

## 6. Quy tắc “phạm vi bắt buộc trước, bộ lọc tùy chọn sau”

Trong hệ thống nhiều tenant hoặc nhiều mức quyền, bộ lọc do client chọn không được nới lỏng các predicate bảo mật.

Ví dụ tài nguyên có thể cần:

~~~sql
WHERE tenant_id = ?
  AND is_deleted = 0
  AND (
      owner_user_id = ?
      OR visibility = 'team'
  )
  AND status = ?;
~~~

Ở đây:

- `tenant_id` xuất phát từ authenticated context.
- `is_deleted = 0` là điều kiện hệ thống.
- Nhóm `owner_user_id = ? OR visibility = 'team'` đại diện một chính sách cho phép đã được ứng dụng xác định.
- `status = ?` là lựa chọn bổ sung của người dùng, **không thay thế** điều kiện truy cập.

Bộ lọc động phải được **giao** (*AND*) với predicate phạm vi bắt buộc, trừ khi nghiệp vụ đã định nghĩa rõ chính sách khác. Đừng để client chọn `OR` ở cấp ngoài của toàn bộ cây truy vấn.

### 6.1. Độ ưu tiên toán tử

Trong SQL thông thường:

~~~sql
A AND B OR C
~~~

được hiểu tương đương:

~~~sql
(A AND B) OR C
~~~

chứ không phải:

~~~sql
A AND (B OR C)
~~~

Vì vậy, nối chuỗi theo cách `"... WHERE tenant_id = ? AND " + user_filter` đặc biệt dễ sai khi `user_filter` có `OR`. **Tốt nhất tạo cấu trúc nhóm rõ ràng** bằng query builder/AST; nếu vẫn tạo SQL text, phải sở hữu toàn bộ dấu ngoặc và operator trong code server.

### 6.2. Chính sách row-level security

Một số database hỗ trợ **Row-Level Security (RLS)**. Khi được cấu hình đúng, RLS có thể là lớp phòng vệ bổ sung cho phạm vi tenant. Nhưng không được suy luận rằng RLS sẽ tự ngăn mọi SQL injection:

- RLS phụ thuộc role, policy và cách ứng dụng kết nối database.
- Những role đặc quyền hoặc cấu hình cụ thể có thể có hành vi khác.
- SQL injection vẫn có thể gây sửa dữ liệu được phép, lộ thông tin qua truy vấn khác hoặc làm tốn tài nguyên.

Vì thế, **parameter binding và server-controlled query structure** vẫn cần thiết dù có RLS. Kiểm thử phải dùng đúng role/connection mode mà ứng dụng chạy trong production.

## 7. `IN`, danh sách rỗng và độ dài danh sách

Bộ lọc danh sách thường có hai kiểu lỗi:

1. Ghép các ID trực tiếp thành chuỗi `IN (...)`.
2. Khi danh sách rỗng thì bỏ predicate, vô tình mở rộng phạm vi.

### 7.1. Không ghép raw values

~~~python
# Không an toàn nếu raw_ids chứa text do client kiểm soát.
sql = "SELECT * FROM orders WHERE id IN (" + ",".join(raw_ids) + ")"
~~~

Cách an toàn là tạo số placeholder có giới hạn, bind từng phần tử, hoặc dùng array parameter/TVP nếu database và driver hỗ trợ đúng kiểu. Ví dụ trong mục 5 tạo `?, ?, ...` dựa trên số ID và bind riêng từng giá trị.

### 7.2. Định nghĩa ngữ nghĩa của empty list

| Đầu vào | Một chính sách hợp lý | Lưu ý |
| --- | --- | --- |
| Không có key `ids` | Không thêm bộ lọc ID | Các predicate phạm vi vẫn áp dụng |
| `ids: []` | Trả 0 bản ghi hoặc thêm `1 = 0` | Không tự động bỏ điều kiện |
| `ids: [12, 23]` | `id IN (?, ?)` và bind hai số | Validate kiểu và giới hạn độ dài |
| `ids: null` | Từ chối nếu schema yêu cầu array | Không đoán null nghĩa là “tất cả” |
| `ids` có hàng chục nghìn phần tử | Từ chối, batch hoặc dùng API chuyên dụng | Xem giới hạn DB và chi phí query |

PostgreSQL hỗ trợ một số dạng array binding với `ANY`; SQL Server có table-valued parameters trong ngữ cảnh hỗ trợ. Các phương thức đó có ngữ nghĩa khác nhau, đặc biệt với array rỗng, `NULL`, kiểu phần tử và kế hoạch truy vấn. **Đọc tài liệu driver/dialect thực tế** trước khi chuyển sang chiến lược khác.

## 8. `LIKE`, `ILIKE` và wildcard: không nhầm với SQL injection

Một trường tìm kiếm `q` thường có nhu cầu “chứa chuỗi”:

~~~sql
WHERE customer_name LIKE ?;
~~~

Parameter binding ngăn dữ liệu làm thay đổi cấu trúc SQL; tuy nhiên `%` và `_` vẫn là **wildcard bên trong mẫu LIKE**. Nếu API cho phép tìm kiếm theo mẫu, đó là tính năng hợp lệ. Nếu API yêu cầu tìm **chuỗi literal**, wildcard do người dùng nhập phải được escape theo dialect.

Trong ví dụ SQLite:

~~~python
def escape_sqlite_like_literal(value):
    return (
        value.replace("\\", "\\\\")
             .replace("%", "\\%")
             .replace("_", "\\_")
    )

pattern = "%" + escape_sqlite_like_literal(user_text) + "%"
sql = r"SELECT id FROM orders WHERE customer_name LIKE ? ESCAPE '\'"
rows = connection.execute(sql, (pattern,)).fetchall()
~~~

**Hai vấn đề khác nhau:**

- **SQL injection:** khi input ảnh hưởng đến SQL grammar; parameter binding xử lý lớp này.
- **Pattern semantics / performance:** input thay đổi tập kết quả hoặc làm truy vấn quá rộng thông qua wildcard; escaping, validation, index và giới hạn tài nguyên xử lý lớp này.

Ở PostgreSQL, `ILIKE` cung cấp so khớp không phân biệt case theo quy tắc của hệ thống; SQLite có collation và hành vi Unicode khác. Đừng sao chép một hàm escape rồi cho rằng mọi DB dialect giống nhau. Với tìm kiếm phức tạp, xem xét full-text search hoặc một service search chuyên dụng có hợp đồng truy vấn riêng.

## 9. `NULL`, trường không có, chuỗi rỗng và giá trị mặc định

Một thiết kế Dynamic WHERE cần phân biệt rõ:

- **Trường không xuất hiện:** bỏ bộ lọc tùy chọn.
- **Trường có giá trị `null`:** ý định lọc `IS NULL` hay input sai? Phải có hợp đồng rõ.
- **Trường có chuỗi rỗng `""`:** có phải giá trị cần tìm, hay filter rỗng cần từ chối?
- **Trường có `false` hoặc `0`:** không được nhầm với “không có input” vì dùng truthiness.
- **Trường có danh sách rỗng:** không nhất thiết giống trường không có, như mục 7.

Ví dụ, nếu muốn API có lựa chọn “chưa có người phụ trách”:

~~~json
{"assignee": {"mode": "unassigned"}}
~~~

server có thể chọn câu SQL cố định:

~~~sql
WHERE tenant_id = ? AND assignee_user_id IS NULL
~~~

Nếu người dùng chọn một người cụ thể, server chọn nhánh khác:

~~~sql
WHERE tenant_id = ? AND assignee_user_id = ?
~~~

**Bind một `NULL` vào `= ?` không tự chuyển toán tử thành `IS NULL`.** Trong SQL logic ba giá trị, so sánh thông thường với `NULL` cho kết quả unknown. API nên thể hiện rõ ý định bằng enum/union schema, không nhận toàn bộ SQL operator từ client.

Ví dụ `if filters.get("is_active"):` có thể bỏ qua giá trị `false` mà client đã gửi. Hãy dùng `if "is_active" in filters` và kiểm tra đúng kiểu boolean để tránh nới lỏng bộ lọc ngoài ý muốn.

## 10. Khoảng số, ngày/giờ và điều kiện không nhất quán

Một bộ lọc có thể gồm `min_price`, `max_price`, `created_from` và `created_before`. Bảo đảm chống SQL injection không có nghĩa dữ liệu tự hợp lý:

- Cả hai số tiền phải đúng kiểu/đơn vị, có giới hạn và `min <= max`.
- Kiểu decimal/tiền phải chính xác; tránh float nhị phân nếu tiền tệ cần phép so sánh chính xác.
- Ngày cần định nghĩa cận **bao gồm/không bao gồm**. `created_before` là cận trên độc quyền trong ví dụ.
- Nếu dùng timestamp, chuyển ngày người dùng nhập thành **biên thời gian** theo timezone được quy định, rồi chuyển về representation thống nhất. Không ghép ngày thành một SQL expression raw.
- Với optional range, phải biết người dùng có cho một cận hoặc cần cả hai.
- Một truy vấn không có điều kiện lọc tùy chọn vẫn cần giới hạn số bản ghi, quyền và kiểm soát hiệu năng.

Ví dụ lắp operator an toàn:

~~~python
if "min_total_minor" in filters:
    amount = require_minor_amount(filters["min_total_minor"], "min_total_minor")
    clauses.append("total_minor >= ?")  # Operator do server chọn.
    params.append(amount)

if "max_total_minor" in filters:
    amount = require_minor_amount(filters["max_total_minor"], "max_total_minor")
    clauses.append("total_minor <= ?")
    params.append(amount)
~~~

Không nên nhận `{"operator": ">", "sql": "..." }` rồi nối trường vào query. Nếu tính năng có nhiều toán tử, định nghĩa **enum** như `gte`, `lte`, `eq` và ánh xạ từng lựa chọn sang cấu trúc SQL cố định.

## 11. Bộ lọc OR phức tạp: giới hạn biểu thức và ưu tiên AST

Một số màn hình tìm kiếm muốn cho phép:

~~~text
(status = paid OR status = pending)
AND (total_minor >= 100000)
AND tenant_id = authenticatedTenantId
~~~

Có hai cách thiết kế an toàn thường gặp.

### 11.1. API chuyên biệt, không nhận cú pháp SQL

Ví dụ client chỉ gửi:

~~~json
{
  "statuses": ["paid", "pending"],
  "min_total_minor": 100000
}
~~~

Backend kiểm tra status enum và chiều dài danh sách rồi chọn:

~~~sql
WHERE tenant_id = ?
  AND status IN (?, ?)
  AND total_minor >= ?
~~~

Điều này đơn giản hơn cho cả người dùng, backend và bộ kiểm thử so với việc cho client gửi một cây biểu thức logic tùy ý.

### 11.2. Filter DSL có AST giới hạn

Đối với sản phẩm phân tích dữ liệu có nhu cầu “advanced search”, có thể cung cấp một **DSL JSON** nhỏ như:

~~~json
{
  "all": [
    {"field": "status", "op": "eq", "value": "paid"},
    {"field": "total_minor", "op": "gte", "value": 100000}
  ]
}
~~~

Nhưng **không được** dịch `field`, `op`, `value` thành SQL bằng cách nối trực tiếp. Cần:

1. Định nghĩa **grammar** cho các node, ví dụ `all`, `any` và predicate, với độ sâu tối đa.
2. **Allowlist field** tới những column objects cụ thể mà role được truy vấn.
3. **Allowlist operator theo từng kiểu field**: amount có `eq/gte/lte`; status có `eq/in`; text có `contains`.
4. Validate kiểu và chiều dài `value` theo schema của field đã chọn.
5. **Giới hạn số node và độ sâu** để tránh cây lọc quá lớn, regex query nặng hoặc quá nhiều `OR`.
6. Compile thành **query AST/SQL fragments cố định** và values riêng qua driver parameterization.
7. Áp điều kiện tenant/authorization **ở cấp ngoài**, độc lập với DSL.
8. Không cho node DSL mang `rawSql`, identifier tùy ý, stored procedure name hay SQL function không được phép.

Nếu nhu cầu chỉ có vài bộ lọc, **không cần thiết kế DSL tổng quát**. API chuyên biệt thường nhỏ, dễ review và ít bề mặt tấn công hơn.

## 12. Query builder và ORM: dùng cấu trúc thay vì tự nối chuỗi

Công cụ query builder/ORM có thể giúp biểu diễn câu SQL như cây phép toán, tách column object khỏi bound values. Chẳng hạn SQLAlchemy Core có những API tạo predicate thay vì ghép raw text:

~~~python
from sqlalchemy import and_, or_, select

def build_orders_statement(orders, tenant_id, status=None, q=None):
    conditions = [
        orders.c.tenant_id == tenant_id,
        orders.c.is_deleted == 0,
    ]

    if status is not None:
        if status not in {"pending", "paid", "cancelled"}:
            raise ValueError("Invalid status")
        conditions.append(orders.c.status == status)

    if q is not None:
        if type(q) is not str or not 1 <= len(q) <= 100:
            raise ValueError("Invalid q")
        # Ví dụ dùng escape riêng theo dialect/driver đang chạy.
        conditions.append(
            or_(
                orders.c.customer_name.contains(q, autoescape=True),
                orders.c.customer_email.contains(q, autoescape=True),
            )
        )

    return (
        select(
            orders.c.id, orders.c.status, orders.c.total_minor
        )
        .where(and_(*conditions))
        .order_by(orders.c.id.desc())
        .limit(50)
    )
~~~

Ví dụ trên phụ thuộc **API và phiên bản SQLAlchemy cụ thể**: cần đọc docs về parameter binding, `contains(autoescape=True)` và cách tạo SQL cho dialect đang dùng. Các column objects `orders.c...` đến từ schema server, không lấy thẳng từ client. Nếu thêm sort động, mapping tên field hợp lệ sang column objects, không chuyển raw input thành `text()`.

**ORM không tự đảm bảo mọi code đều an toàn.** Nhiều ORM có API `raw`, `text`, `literal` hoặc cách ghép custom filter; khi input đi vào những lối đó, SQL injection vẫn có thể xảy ra. Cần review chính xác method, driver và SQL thực tế được sinh ra.

### 12.1. Toán tử trong query builder cũng có ngữ nghĩa

Một object chứa `or_(A, B)` có thể biểu diễn đúng nhóm khi dùng API của thư viện. Nhưng nếu developer gom điều kiện tenant bằng `or_` nhầm thay vì `and_`, query vẫn có thể lộ dữ liệu. Công cụ chỉ giúp tạo cú pháp nhất quán; nó không thể suy ra **chính sách quyền** của ứng dụng.

### 12.2. Identifier động phải là allowlist

Ví dụ cho chọn sort field:

~~~python
SORT_FIELDS = {
    "created": orders.c.created_on,
    "total": orders.c.total_minor,
    "id": orders.c.id,
}

column = SORT_FIELDS.get(request_sort)
if column is None:
    raise ValueError("Unsupported sort field")

statement = statement.order_by(column.desc())
~~~

Không dùng `text(request_sort)` hoặc nội suy tên cột từ JSON. **Một placeholder giá trị không đại diện cho tên cột**, kể cả khi trường đó nằm gần phần `WHERE` hoặc `ORDER BY`.

## 13. Pagination, limit và hiệu năng của Dynamic WHERE

Một truy vấn không SQL-injectable vẫn có thể gây **denial of service** nếu filter cho phép đọc toàn bộ bảng, nhiều `OR`, `LIKE '%...%'` hay danh sách quá dài.

Biện pháp phù hợp:

- **Giới hạn số bản ghi:** default limit hợp lý, giới hạn tối đa và sort ổn định.
- **Giới hạn độ phức tạp:** số filter, số phần tử `IN`, độ dài `q`, số nhánh `OR` và độ sâu DSL.
- **Thiết kế index:** index theo `tenant_id` kết hợp các trường lọc phổ biến khi phù hợp workload.
- **Quan sát query plan:** trong môi trường thử nghiệm, đối chiếu kế hoạch truy vấn của tổ hợp filter quan trọng.
- **Timeout và rate limit:** áp dụng ở query/worker/ingress theo nhu cầu.
- **Pagination an toàn:** `LIMIT/OFFSET` là giá trị có thể bind ở nhiều driver, nhưng OFFSET lớn có thể đắt; keyset pagination có thể phù hợp hơn.

Ví dụ predicate keyset cho thứ tự `created_on DESC, id DESC`:

~~~sql
WHERE tenant_id = ?
  AND is_deleted = 0
  AND (
      created_on < ?
      OR (created_on = ? AND id < ?)
  )
ORDER BY created_on DESC, id DESC
LIMIT ?;
~~~

Mọi cursor value vẫn được validate và bind. Dấu ngoặc trong predicate cần được nhóm **bên trong phạm vi tenant**. Nếu ứng dụng dùng cursor có nội dung client có thể sửa, cần định nghĩa các trường được phép, ràng buộc với filter/tenant và có thể ký cursor khi cần chống sửa trạng thái phân trang. Giải pháp keyset còn phải xử lý trường hợp các giá trị sort thay đổi đồng thời.

## 14. Dynamic WHERE và những hệ thống khác

Dù trọng tâm là SQL, ý tưởng **“dữ liệu không được phép trở thành cú pháp”** xuất hiện ở nhiều sink:

| Sink | Sai lầm tương tự | Biện pháp phù hợp |
| --- | --- | --- |
| **NoSQL** | Nhận object filter/operator trực tiếp từ JSON | Server xây filter, schema nghiêm ngặt, allowlist operator |
| **LDAP** | Nối username vào LDAP filter string | Escape theo LDAP filter context hoặc API hỗ trợ binding |
| **XPath** | Nối text từ XML vào XPath expression | Variable binding/AST theo engine |
| **OS command** | Nối một option/filter vào chuỗi shell | Argument array, allowlist option, không qua shell |
| **Template** | Đưa input làm template source hoặc expression | Template cố định, input là data variables, autoescaping phù hợp |
| **HTML/XSS** | Đưa dữ liệu query vào `innerHTML` | `textContent` hoặc output encoding/sanitization đúng context |
| **LLM/agent** | Cho dữ liệu RAG quyết định công cụ hoặc query raw | Tool authorization, argument schema, server-built SQL và kiểm tra quyền |

Đặc biệt với tính năng *“AI tạo SQL”*, đầu ra mô hình là **dữ liệu không tin cậy**. Không nên thực thi SQL do model phát sinh với quyền rộng. Nếu sản phẩm cần truy vấn tự nhiên, dùng một DSL/AST giới hạn trường và toán tử, validate schema, enforce tenant/ACL, bind values, giới hạn query cost, và chỉ cho phép những hành động đã được server định nghĩa. Prompt instruction không thay thế các ràng buộc kỹ thuật đó.

## 15. Kiểm thử Dynamic WHERE theo bất biến bảo mật

Kiểm thử một hàm builder cần xác nhận không chỉ SQL “chạy được” mà cả **cấu trúc và quyền** đúng khi filter thay đổi.

### 15.1. Test unit cho query builder

~~~python
def test_order_filter_shape():
    sql, params = build_orders_query(
        {"status": "paid", "ids": [7, 8], "limit": 25},
        trusted_tenant_id=3,
    )
    assert "tenant_id = ?" in sql
    assert "is_deleted = 0" in sql
    assert "status = ?" in sql
    assert "id IN (?, ?)" in sql
    assert "LIMIT ?" in sql
    assert params == (3, "paid", 7, 8, 25)

def test_empty_id_list_matches_nothing():
    sql, params = build_orders_query({"ids": []}, 3)
    assert "1 = 0" in sql
    assert params == (3, 50)

def test_unexpected_sql_fragment_field_rejected():
    try:
        build_orders_query({"where": "1 = 1"}, 3)
    except ValueError:
        pass
    else:
        raise AssertionError("Raw WHERE must be rejected")
~~~

Các test này xem **hàm builder** có giữ cấu trúc cố định và thứ tự tham số hay không. Chúng chưa chứng minh mọi truy vấn trên DB production an toàn; cần thêm test tích hợp với schema, driver và role thực tế.

### 15.2. Test các trường hợp dễ gây lỗi logic

| Trường hợp | Đầu vào | Bất biến mong đợi |
| --- | --- | --- |
| Không có filter tùy chọn | `{}` | Tenant và soft-delete luôn có mặt; giới hạn kết quả |
| Filter có giá trị false/0 | `{"min_total_minor": 0}` | Không bị bỏ qua vì truthiness |
| Filter null sai hợp đồng | `{"status": null}` | Từ chối; không âm thầm bỏ predicate |
| Empty list | `{"ids": []}` | Không trả toàn bộ đơn hàng |
| ID list | `{"ids": [7, 8]}` | Hai placeholder và hai bound values |
| Danh sách quá dài | Hơn 100 ID | Từ chối trước DB |
| Search text | Chứa dấu nháy, `%`, `_`, Unicode | Không đổi cấu trúc SQL; wildcard đúng hợp đồng |
| Range ngược | `min_total_minor > max_total_minor` | Từ chối |
| Ngày không hợp lệ | Chuỗi không phải ngày chuẩn | Từ chối |
| Predicate OR | Search trên hai field | Ngoặc OR nằm trong tenant scope |
| Tenant khác | Cùng status/order ID ở tenant khác | Không trả bản ghi ngoài quyền |
| Dynamic column | Tên cột ngoài allowlist | Không đưa raw identifier vào SQL |
| Sort/pagination | Limit quá lớn, sort không ổn định | Từ chối hoặc áp giới hạn/ordering |
| Second-order input | Text đọc từ database rồi lọc ở query khác | Vẫn bind ở sink SQL mới |
| Concurrent update | Một record đổi trạng thái khi search/update | Không vượt kiểm tra trạng thái; transaction phù hợp |

**Positive tests** cũng quan trọng: tên `O'Brien`, tiếng Việt có dấu, dấu câu và văn bản hợp lệ phải được tìm kiếm/lưu đúng, không bị denylist làm hỏng. Với `LIKE`, test cụ thể sự khác nhau giữa tìm literal `%` và tìm wildcard `%`.

### 15.3. Test tích hợp bảo vệ tenant

Dùng database kiểm thử với hai tenant có dữ liệu giống nhau. Tạo một trường hợp mà bộ lọc tùy chọn dùng `OR`; sau đó xác nhận truy vấn của tenant A **không bao giờ trả** bản ghi của tenant B. Đối chiếu thêm quyền của một user không được xem mọi đơn hàng trong tenant A nếu có rule về chủ sở hữu/visibility.

Từ HTTP response đến query builder và DB role, phải quan sát **dữ liệu thực sự được đọc/ghi**, không chỉ mã HTTP 200. Mọi truy vấn raw SQL, báo cáo xuất file và job nền sử dụng cùng bộ lọc cũng cần kiểm thử.

## 16. Những ngộ nhận phổ biến

**“Có `WHERE 1 = 1` là một cách xây filter an toàn.”** Không. Nó chỉ giúp nối `AND` dễ hơn; nếu vẫn ghép dữ liệu vào SQL string thì nguy cơ injection vẫn tồn tại.

**“Prepared statement đủ cho mọi SQL động.”** Binding bảo vệ literal values. Identifier, operator, `JOIN`, `ORDER BY`, group và expression do client điều khiển vẫn cần server-controlled structure.

**“Chỉ cần chặn `'` và `--` khi lắp WHERE.”** Denylist không bảo đảm cú pháp SQL an toàn; dùng binding và allowlist, đồng thời không làm hỏng dữ liệu hợp lệ.

**“Có tenant filter trong SQL là chắc chắn an toàn.”** Nếu nó nằm trong nhóm `AND/OR` sai, bị client ghi đè, hoặc lấy tenant ID tự khai, có thể vượt phạm vi. Kiểm tra bằng test tích hợp và auth context.

**“`IN []` có thể bỏ qua điều kiện cho tiện.”** Điều đó có thể biến yêu cầu không khớp ID nào thành yêu cầu trả mọi ID. Hợp đồng API phải phân biệt “không có filter” với “danh sách rỗng”.

**“Binding một chuỗi pattern vào `LIKE` đã ngăn mọi việc.”** Binding bảo vệ grammar SQL, nhưng wildcard làm thay đổi semantics và có thể tăng tải tìm kiếm; xử lý theo hợp đồng pattern/literal.

**“ORM/query builder tự hiểu chính sách phân quyền.”** Nó có thể giúp biểu diễn query AST, nhưng không biết actor được xem tenant/resource nào. Authorization và các predicate bắt buộc phải do ứng dụng cưỡng chế.

**“Đầu ra AI đã là JSON nên có thể compile thành SQL.”** Model-generated JSON vẫn là input không tin cậy; phải validate trường/operator và chỉ compile qua grammar hạn chế với bound values.

## 17. Checklist dùng trong code review

1. **Source:** filter đến từ HTTP, webhook, file, queue hay output AI? Có đường nào còn truyền raw SQL fragment không?
2. **Schema:** field nào được phép; type/range/cardinality/unknown keys/null/empty semantics đã quy định rõ chưa?
3. **Structure:** mọi predicate, operator, identifier, `AND/OR` và dấu ngoặc có do server/AST kiểm soát không?
4. **Binding:** mọi literal value đều dùng placeholder đúng driver và đúng thứ tự/kiểu chưa?
5. **Tenant/ACL:** các predicate bắt buộc có nằm ngoài phần filter tự chọn và dùng authenticated context không?
6. **Nhóm OR:** nhánh `OR` đã được bao đúng dấu ngoặc hoặc cấu trúc AST chưa?
7. **IN:** empty list, số phần tử tối đa, kiểu và array binding được xử lý đúng chưa?
8. **LIKE:** wildcard có phải tính năng dự kiến; nếu không, đã escape theo dialect chưa?
9. **NULL/range/time:** phân biệt omitted/null/empty, cận trên dưới, timezone và đồng nhất đơn vị chưa?
10. **Sort/limit:** identifier có mapping allowlist, limit có hard cap, pagination có ordering ổn định không?
11. **Hiệu năng:** có giới hạn số điều kiện, timeout, index, log query cost và rate limit phù hợp không?
12. **Kiểm thử:** có cả unit shape tests và integration tests với dữ liệu nhiều tenant, operator đặc biệt, concurrency và đường xử lý nền không?

## 18. Bài tập thực hành

### Bài 1 — Nhận diện injection trong bộ lọc

Đoạn code:

~~~python
sql = "SELECT id FROM orders WHERE tenant_id = ?"
params = [tenant_id]
if "status" in filters:
    sql += " AND status = '" + filters["status"] + "'"
cursor.execute(sql, params)
~~~

*Yêu cầu:* giải thích vì sao bind `tenant_id` không làm cả truy vấn an toàn. Viết lại nhánh status bằng `AND status = ?` và thêm status vào params sau validation enum.

### Bài 2 — Sửa lỗi ưu tiên `AND/OR`

~~~sql
SELECT id FROM orders
WHERE tenant_id = ? AND status = ?
   OR customer_name LIKE ?;
~~~

*Yêu cầu:* viết điều kiện đúng để tất cả kết quả đều thuộc tenant. Giải thích vì sao cần dấu ngoặc ngay cả khi giá trị đều được bind.

### Bài 3 — Phân biệt null và empty

API nhận `ids` với ba dạng: không có key, `[]` và `null`. Mô tả chính sách cho từng dạng sao cho không vô tình mở rộng tập kết quả. Viết unit test cho mỗi trường hợp.

### Bài 4 — DSL tìm kiếm nâng cao

Client được phép lọc `status` bằng `eq/in` và `total_minor` bằng `gte/lte`. Thiết kế sơ đồ JSON nhỏ có số node tối đa và cách ánh xạ field/operator vào column objects. Không cho phép truyền bất kỳ đoạn SQL hoặc identifier nào từ client.

### Bài 5 — Tìm kiếm với AI

Một AI agent đề xuất danh sách bộ lọc JSON để tìm đơn hàng. Hãy chỉ rõ phần nào **không đáng tin** (AI output), phần nào được server kiểm tra (schema/ACL/operator/limit) và phần nào phải bind khi thực thi SQL. Nêu lý do không nên cho AI tự thực thi raw SQL.

## 19. Tổng kết

**Dynamic WHERE an toàn không phải là ghép SQL một cách khéo hơn; đó là việc tách triệt để phần cấu trúc do server kiểm soát khỏi phần giá trị đến từ nguồn không tin cậy.** Ứng dụng có thể chọn thêm/bớt các predicate trong một tập cho phép, nhưng mỗi value phải được validate đúng hợp đồng và truyền qua parameter binding.

Các trường hợp `AND/OR`, `IN`, `LIKE`, `NULL`, khoảng số/ngày và sort/pagination cần ngữ nghĩa rõ ràng. Đặc biệt, **tenant, quyền truy cập và trạng thái bắt buộc không được phụ thuộc vào filter tự chọn**. Query builder hoặc ORM có thể hỗ trợ cấu trúc AST, nhưng không thay phân quyền và cũng không an toàn nếu input vẫn đi vào raw SQL fragment.

Nguyên tắc này nối tiếp mục tiêu phòng chống injection của toàn module: ở SQL dùng bound values và server-controlled query structure; ở NoSQL dùng filter AST kiểm soát; ở command dùng argv thay shell string; ở HTML dùng output encoding; ở LLM/agent dùng dữ liệu có provenance và tool authorization. Mỗi sink giữ một ranh giới dữ liệu/cú pháp riêng, cần được bảo vệ và kiểm thử tại đúng vị trí sử dụng.
