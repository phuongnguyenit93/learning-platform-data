# Parameter binding: tách giá trị khỏi cú pháp SQL

## 1. Parameter binding là gì?

**Parameter binding** (gắn tham số truy vấn) là kỹ thuật truyền **giá trị dữ liệu** cho câu SQL thông qua cơ chế tham số của database driver/API, thay vì nối chuỗi dữ liệu đầu vào vào văn bản truy vấn. Kỹ thuật này là một trong những biện pháp quan trọng nhất để ngăn **SQL injection**.

SQL injection xảy ra khi dữ liệu không tin cậy — ví dụ email từ biểu mẫu, mã đơn hàng trong webhook, tên khách hàng từ CSV hoặc chuỗi đã lưu trong database — bị ứng dụng đưa vào một vị trí mà hệ quản trị cơ sở dữ liệu có thể diễn giải thành **cú pháp SQL**. Khi đó, một giá trị vốn chỉ nên dùng để tìm kiếm có thể làm thay đổi điều kiện, cấu trúc hoặc ý nghĩa câu lệnh.

Trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, nội dung phòng chống injection bao quát SQL/NoSQL, lệnh hệ điều hành, LDAP, XPath, template, XSS và prompt injection. Riêng bài **SQL injection — Parameter binding** làm rõ cách giữ ranh giới giữa *SQL code* và *SQL data*, cách sử dụng API tham số của một số driver thông dụng, các trường hợp không thể bind tùy ý và cách kiểm chứng việc phòng vệ trong ứng dụng thực tế.

Ví dụ truy vấn tìm một khách hàng theo email:

~~~python
# Nguy hiểm: user_email ảnh hưởng trực tiếp đến văn bản SQL.
sql = "SELECT id FROM customers WHERE email = '" + user_email + "'"
cursor.execute(sql)
~~~

Thay vì vậy:

~~~python
# Ví dụ Python sqlite3: ký hiệu ? là vị trí gắn một giá trị.
sql = "SELECT id FROM customers WHERE email = ?"
cursor.execute(sql, (user_email,))
~~~

Ở phiên bản an toàn, SQL statement xác định trước biểu thức so sánh; `user_email` được truyền riêng qua giao diện của driver. Dù dữ liệu chứa dấu nháy, khoảng trắng hay từ có ý nghĩa trong SQL, nó vẫn được xử lý như **một giá trị email**, không tự trở thành điều kiện mới.

**Mục tiêu học tập:** phân biệt nối chuỗi SQL và parameter binding; chọn placeholder đúng driver; biết giới hạn của binding; giải quyết danh sách `IN`, `LIKE`, giá trị `NULL`, identifier động và các truy vấn qua ORM/stored procedure; thiết kế test chứng minh input không thể thay đổi cú pháp truy vấn.

## 2. Vì sao tham số hóa giải quyết nguyên nhân gốc?

Một câu SQL có hai loại thành phần cần phân biệt:

- **Cấu trúc/cú pháp:** `SELECT`, `FROM`, `WHERE`, toán tử, tên bảng, tên cột, phép nối bảng, thứ tự và biểu thức được lập trình viên xác định.
- **Giá trị:** email, mã khách hàng, số tiền, chuỗi tìm kiếm, thời điểm và các giá trị cần so sánh/cập nhật.

Trong ứng dụng an toàn, dữ liệu ngoài chỉ được đặt vào **vị trí giá trị** đã được câu SQL dự kiến. Database driver và hệ quản trị cơ sở dữ liệu phối hợp thực hiện binding theo giao thức/API tương ứng.

~~~mermaid
flowchart TD
    A["Input không tin cậy<br/>form / file / webhook"] --> B["Validate type và business rules"]
    B --> C["Bind values qua driver"]
    D["Câu SQL có placeholder<br/>do server kiểm soát"] --> E["Driver / DB engine"]
    C --> E
    E --> F["Thực thi với cấu trúc SQL cố định"]
    F --> G["Đọc/ghi đúng tài nguyên sau authorization"]
~~~

**Quan trọng:** nhiều database API chuẩn bị hoặc phân tích cấu trúc câu SQL và truyền giá trị theo các bước/protocol riêng. Một số driver sử dụng prepared statement phía server, số khác xử lý việc bind theo cơ chế client-side được driver hỗ trợ. Không cần khẳng định mọi driver luôn “compile SQL trước rồi mới gửi value” theo cùng một cách. Bảo đảm cần quan tâm là **cơ chế tham số thực sự giữ dữ liệu ở vai trò literal value**, theo hợp đồng và phiên bản driver đang dùng.

### 2.1. So sánh ba cách truyền giá trị

| Cách viết | Mẫu | Nhận xét |
| --- | --- | --- |
| Nối chuỗi | `"... WHERE email = '" + email + "'"` | Không an toàn với dữ liệu không tin cậy |
| Python f-string / interpolation | `f"... WHERE email = '{email}'"` | Vẫn là ghép cú pháp SQL, không phải binding |
| Driver parameter | `execute("... WHERE email = ?", (email,))` | Giữ input là giá trị nếu dùng đúng hợp đồng driver |

Chỉ vì một giá trị đã được **validate**, **trim** hoặc **escape HTML** không có nghĩa nó an toàn để nối thẳng vào SQL. Ngược lại, parameter binding cho phép các chuỗi hợp lệ có dấu câu được lưu nguyên vẹn, không cần “lọc hết ký tự đặc biệt”.

### 2.2. Một ví dụ dễ thấy

Tên khách hàng `O'Brien` là dữ liệu hợp lệ. Với truy vấn ghép chuỗi, dấu nháy trong tên có thể làm chuỗi SQL bị kết thúc sai hoặc gây lỗi; với binding, driver xử lý toàn bộ tên như một giá trị văn bản.

~~~python
# Minh họa với sqlite3.
name = "O'Brien"

# Sai: ghép thành SQL string.
unsafe_sql = "SELECT id FROM customers WHERE name = '" + name + "'"

# Đúng: dùng tham số; không cần xóa dấu nháy trong tên.
rows = connection.execute(
    "SELECT id FROM customers WHERE name = ?",
    (name,),
).fetchall()
~~~

Hàm `execute` ở ví dụ đầu không tự sửa câu SQL nguy hiểm vì **văn bản truy vấn đã bị ghép xong trước khi gọi hàm**. Ở ví dụ thứ hai, `?` là placeholder dành cho driver, còn tuple `(name,)` mang giá trị tương ứng.

## 3. Placeholder phụ thuộc driver và API cụ thể

**Không có một ký hiệu placeholder chung cho mọi ngôn ngữ/driver.** Cần đọc tài liệu của API thực sự đang dùng; không copy cú pháp từ driver khác.

| Môi trường/API | Ví dụ placeholder giá trị | Cách truyền dữ liệu |
| --- | --- | --- |
| Python `sqlite3` | `?` hoặc named parameters như `:email` | `cursor.execute(sql, params)` |
| Python Psycopg cho PostgreSQL | `%s` hoặc `%(email)s` | `cursor.execute(sql, params)` |
| Node.js `pg` cho PostgreSQL | `$1`, `$2` | `client.query(sql, [v1, v2])` |
| Java JDBC `PreparedStatement` | `?` | `setString`, `setLong`, … theo vị trí |
| SQLAlchemy `text()` | `:email` | `connection.execute(stmt, {"email": value})` |
| ORM query builder | API theo field/đối tượng | Xác nhận phần nào được parameterize, phần nào là raw SQL |

Đây là các ví dụ đại diện, không thay thế tài liệu từng phiên bản. Một số API dùng cơ chế format nội bộ cho placeholder; có thể hạn chế kiểu bind hoặc vị trí dùng placeholder.

### 3.1. Python sqlite3

~~~python
import sqlite3

with sqlite3.connect(":memory:") as conn:
    conn.execute("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER NOT NULL,
            email TEXT NOT NULL
        )
    """)

    conn.execute(
        "INSERT INTO customers (tenant_id, email) VALUES (?, ?)",
        (7, "O'Brien@example.com"),
    )

    rows = conn.execute(
        "SELECT id FROM customers WHERE tenant_id = ? AND email = ?",
        (7, "O'Brien@example.com"),
    ).fetchall()
    assert len(rows) == 1
~~~

Ở đây, cả `tenant_id` và `email` là giá trị của SQL. Trong ứng dụng thật, `tenant_id` phải được xác định từ ngữ cảnh người dùng/tenant đã xác thực và được kiểm tra quyền; **binding không thay thế authorization**.

### 3.2. Python Psycopg/PostgreSQL

~~~python
# Ví dụ minh họa với Psycopg.
cursor.execute(
    "SELECT id FROM customers WHERE tenant_id = %s AND email = %s",
    (trusted_tenant_id, user_email),
)
~~~

Trong Psycopg, ký hiệu `%s` ở vị trí này **không phải** chỉ thị dùng Python string interpolation. Cần truyền values như đối số riêng; đừng dùng toán tử `%` hay f-string để tự thay thế chúng trước khi gửi câu SQL.

### 3.3. Node.js pg/PostgreSQL

~~~javascript
const result = await client.query(
  "SELECT id FROM customers WHERE tenant_id = $1 AND email = $2",
  [trustedTenantId, userEmail]
);
~~~

Câu truy vấn có hai vị trí giá trị theo thứ tự. `trustedTenantId` là giá trị đã được server xác định theo phiên/tenant; nếu client tự khai tenant ID, việc bind chỉ ngăn SQL injection chứ **không ngăn đọc dữ liệu ngoài quyền**.

### 3.4. Java JDBC

~~~java
String sql = """
    SELECT id FROM customers
    WHERE tenant_id = ? AND email = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, trustedTenantId);
    statement.setString(2, userEmail);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            // Xử lý ID đã trả về theo logic nghiệp vụ.
        }
    }
}
~~~

`PreparedStatement` phân tách câu SQL khỏi các giá trị được gắn bằng setter. Cần kiểm tra kiểu tham số và quyền DB, không dựa vào việc một API có chữ “prepared” để suy luận mọi truy vấn được tạo bởi ứng dụng đều an toàn.

## 4. Binding là cho giá trị, không phải mọi phần SQL

Đây là giới hạn rất quan trọng: **placeholder không phải công cụ thay thế mọi mảnh cú pháp SQL**.

Các driver phổ biến hỗ trợ bind literal values vào biểu thức (trong `WHERE`, `INSERT VALUES`, `UPDATE SET`...), nhưng không coi placeholder như tên bảng, tên cột, từ khóa SQL hay một câu lệnh con.

Ví dụ sau thường **không chọn được cột** theo ý muốn:

~~~sql
-- Không nên hiểu ? như một tên cột sẽ được thay thế.
SELECT id, email FROM customers ORDER BY ?;
~~~

Nếu driver chấp nhận câu trên, `?` thường biểu diễn một **giá trị**, không phải identifier do database parser coi là cột. Kết quả có thể là sắp xếp theo biểu thức hằng hoặc không mang ý nghĩa mong muốn.

### 4.1. Chọn cột `ORDER BY` bằng allowlist

Giả sử client chỉ được chọn sắp xếp theo tên, email hoặc ngày tạo. Server định nghĩa mapping **không chứa input tự do**:

~~~python
SORT_COLUMNS = {
    "name": "name",
    "email": "email",
    "created": "created_at",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

sort_col = SORT_COLUMNS.get(requested_sort)
sort_dir = SORT_DIRECTIONS.get(requested_direction)

if sort_col is None or sort_dir is None:
    raise ValueError("Unsupported sort options")

# Chỉ nội suy literal đến từ mapping code server.
sql = f"""
    SELECT id, email
    FROM customers
    WHERE tenant_id = ?
    ORDER BY {sort_col} {sort_dir}, id ASC
"""
rows = connection.execute(sql, (trusted_tenant_id,)).fetchall()
~~~

Dòng nội suy `sort_col`, `sort_dir` ở đây chỉ sử dụng giá trị cố định từ bảng mapping phía server, **không** đưa chuỗi client tự chọn thẳng vào cú pháp. Trường `tenant_id` vẫn sử dụng placeholder.

### 4.2. Những vị trí khác cần quyết định cú pháp ở server

| Thành phần động | Có nên bind như literal value? | Hướng thiết kế |
| --- | --- | --- |
| Tên bảng hoặc schema | Không coi placeholder value là identifier | Mapping allowlist; API identifier quoting/composition đúng driver |
| Tên cột `SELECT`, `ORDER BY` | Không | Mapping server quyết định |
| Hướng `ASC`/`DESC` | Không | Enum allowlist |
| Toán tử `=`, `<`, `LIKE` | Không dùng input tùy ý làm operator | Chọn nhánh từ tập toán tử cố định |
| Biểu thức `JOIN` hoặc `WHERE` | Không | Dựng từ query fragments tin cậy hoặc query builder có contract rõ |
| Một giá trị `email`, `price`, `created_at` | Có | Driver parameter binding |
| Danh sách các giá trị | Có, nhưng cấu trúc placeholder tùy API | Xây số placeholder đúng theo size hoặc dùng array parameter nếu hỗ trợ |

Một số driver cung cấp API quote/composition identifier chuyên dụng. Ví dụ Psycopg có thành phần `sql.Identifier` để xây tên bảng/cột an toàn về cú pháp; vẫn cần **allowlist và authorization** để quyết định người dùng có được chọn identifier đó không.

## 5. Binding không đồng nghĩa validation và phân quyền

Giả sử API nhận:

~~~json
{
  "tenant_id": 999,
  "order_id": "ord_123",
  "status": "paid"
}
~~~

Ngay cả khi lập trình viên bind mọi trường này vào SQL, request vẫn có thể sai về **quyền và nghiệp vụ**. Người gửi không được tự quyết định `tenant_id` nếu đang thay đổi dữ liệu theo phiên đăng nhập.

Một luồng an toàn cần:

1. **Parse input** để có kiểu dữ liệu cụ thể.
2. **Validate schema và ngữ nghĩa**: `order_id` là định danh hợp lệ; `status` thuộc enum cho phép; số tiền hoặc thời gian trong giới hạn.
3. **Xác thực actor/integration** và xác định tenant từ dữ liệu server đáng tin cậy.
4. **Kiểm tra trạng thái và quyền trên resource**: đơn hàng thuộc tenant, chuyển trạng thái được phép.
5. **Bind giá trị** khi thực thi truy vấn.
6. **Thực thi trong transaction/điều kiện nguyên tử** nếu nhiều kiểm tra cần nhất quán, tránh kiểm tra rồi sử dụng trên trạng thái đã đổi.

Ví dụ cập nhật có ràng buộc tenant và trạng thái:

~~~python
def mark_paid(connection, trusted_tenant_id: int, order_id: str):
    with connection:
        cursor = connection.execute(
            """
            UPDATE orders
            SET status = ?
            WHERE tenant_id = ?
              AND external_order_id = ?
              AND status = ?
            """,
            ("paid", trusted_tenant_id, order_id, "pending"),
        )
        return cursor.rowcount == 1
~~~

Các giá trị đều được bind. Điều kiện `tenant_id` và `status = 'pending'` được kiểm tra **trong chính thao tác cập nhật**, tránh tình huống đọc trạng thái rồi cập nhật không có điều kiện. Trong nghiệp vụ thanh toán thực tế, cần thêm đối chiếu số tiền, nguồn sự kiện, idempotency và các bất biến khác.

**Binding ngăn input làm thay đổi cú pháp SQL. Authorization xác định input được phép tác động tài nguyên nào.** Một hệ thống cần cả hai.

## 6. Binding với kiểu dữ liệu và giá trị NULL

Cách bind không chỉ liên quan đến chuỗi. Driver có bộ chuyển đổi giữa kiểu dữ liệu của ngôn ngữ lập trình và kiểu của database. Cần đọc tài liệu về **type adaptation** cho integer, decimal, boolean, date/time, binary và JSON.

### 6.1. Tránh ép kiểu tùy tiện

Ví dụ một field `quantity` yêu cầu số nguyên dương:

~~~python
def require_quantity(value):
    # Ở Python, bool là subclass của int; kiểm tra đúng type nếu cần strict.
    if type(value) is not int or not (1 <= value <= 100):
        raise ValueError("Invalid quantity")
    return value

quantity = require_quantity(parsed_json["quantity"])
cursor.execute(
    "UPDATE order_items SET quantity = ? WHERE id = ?",
    (quantity, item_id),
)
~~~

Nếu truyền chuỗi `"999999999999"` rồi kỳ vọng DB tự chuyển kiểu, có thể gây lỗi, làm tròn hoặc vượt giới hạn nghiệp vụ. **Validate kiểu trước binding**, dù binding vẫn bảo vệ cú pháp truy vấn.

### 6.2. Giá trị `NULL` có ngữ nghĩa SQL riêng

SQL dùng logic ba giá trị cho `NULL`. Trong SQL thông thường, `column = NULL` không có nghĩa “column là NULL”; cần biểu thức `IS NULL`. Vì thế, bind `None` vào `column = ?` sẽ không tự biến dấu `=` thành `IS NULL`.

~~~python
if requested_status is None:
    sql = """
        SELECT id FROM orders
        WHERE tenant_id = ? AND status IS NULL
    """
    params = (trusted_tenant_id,)
else:
    sql = """
        SELECT id FROM orders
        WHERE tenant_id = ? AND status = ?
    """
    params = (trusted_tenant_id, requested_status)

rows = connection.execute(sql, params).fetchall()
~~~

Cả hai nhánh là câu SQL cố định do code server chọn; không có cú pháp được dựng từ raw input. Một số database có toán tử so sánh null-safe, nhưng phải đọc docs trước khi sử dụng để bảo đảm tính di động và semantics.

### 6.3. Số tiền, thời gian, binary và JSON

- **Số tiền:** ưu tiên integer theo đơn vị nhỏ nhất hoặc decimal với quy tắc làm tròn cụ thể; tránh float nhị phân không phù hợp với tính chính xác tiền tệ.
- **Thời gian:** kiểm tra timezone, format và khoảng hợp lệ; dùng kiểu ngày/giờ theo driver, không ghép chuỗi thời gian vào SQL.
- **Binary/blob:** truyền bytes qua API tham số/binary của driver.
- **JSON:** có thể bind JSON value theo kiểu/adapter của database; nhưng **không** lấy object JSON từ client làm SQL fragment, JSON path tùy ý hoặc tên cột động.
- **Kiểu dữ liệu có extension:** như array/range/UUID cần kiểm tra adapter của driver và schema tương ứng.

Mặc dù binding xử lý giá trị, vẫn cần ràng buộc **size/range/cardinality** để tránh quá tải query, lưu trữ quá mức hoặc dữ liệu nghiệp vụ sai.

## 7. Danh sách IN: không ghép danh sách thành SQL

Một nhu cầu phổ biến là lấy nhiều bản ghi có ID do người dùng chọn. Anti-pattern:

~~~python
# Không an toàn nếu IDs đến từ bên ngoài.
sql = "SELECT id FROM orders WHERE id IN (" + ",".join(raw_ids) + ")"
cursor.execute(sql)
~~~

Việc tự ghép `raw_ids` trở thành SQL không phải binding. Cách xử lý đúng tùy driver.

### 7.1. Tạo placeholder theo số lượng phần tử

Với Python `sqlite3`:

~~~python
def load_orders_by_ids(connection, trusted_tenant_id: int, raw_ids):
    if type(raw_ids) is not list or len(raw_ids) > 100:
        raise ValueError("Invalid ID list")
    if any(type(value) is not int or value <= 0 for value in raw_ids):
        raise ValueError("Invalid ID")

    if not raw_ids:
        return []  # Không tạo SQL IN () không có phần tử.

    placeholders = ", ".join("?" for _ in raw_ids)
    sql = f"""
        SELECT id, status
        FROM orders
        WHERE tenant_id = ?
          AND id IN ({placeholders})
    """
    params = (trusted_tenant_id, *raw_ids)
    return connection.execute(sql, params).fetchall()
~~~

Ở đây, `placeholders` chỉ tạo ra các ký tự `?` do server kiểm soát, còn **từng ID được bind riêng**. Giới hạn số phần tử giúp tránh truy vấn quá nặng và có thể tránh chạm giới hạn số tham số của driver/database.

### 7.2. Array parameter nếu driver và database hỗ trợ

PostgreSQL hỗ trợ kiểu array và toán tử phù hợp với truy vấn trên mảng, ví dụ `= ANY($n)` trong một số ngữ cảnh. Khi driver hỗ trợ binding array đúng kiểu, có thể dùng một tham số mang mảng thay vì tạo danh sách placeholder dài. Cần kiểm tra **kiểu SQL của array, cách adapter serialize, empty array và NULL behavior** theo docs. Không đưa một chuỗi `"1,2,3"` vào một placeholder rồi kỳ vọng DB tự xem nó là ba giá trị.

**Quy tắc:** không bao giờ lấy một chuỗi CSV chứa dấu phẩy của người dùng và nội suy nó nguyên văn vào `IN (...)`.

## 8. LIKE: bind an toàn cú pháp nhưng vẫn cần kiểm soát wildcard

Với SQL `LIKE`, hai ký tự `%` và `_` là **wildcard trong mẫu tìm kiếm**, không phải SQL injection. Khi bind một chuỗi vào `LIKE ?`, người dùng vẫn có thể điều khiển ý nghĩa của **pattern** được phép, chẳng hạn làm tìm kiếm quá rộng hoặc tốn tài nguyên.

Nếu sản phẩm cho phép tìm kiếm theo mẫu, điều này có thể là tính năng. Nhưng nếu yêu cầu là “tìm chuỗi con đúng theo chữ nhập”, phải escape các wildcard của `LIKE` theo **SQL dialect**.

Ví dụ SQLite với ký tự escape là dấu gạch chéo ngược:

~~~python
def escape_like_literal(value: str) -> str:
    if type(value) is not str or len(value) > 100:
        raise ValueError("Invalid search term")
    return (
        value.replace("\\", "\\\\")
             .replace("%", "\\%")
             .replace("_", "\\_")
    )

term = escape_like_literal(search_text)
pattern = "%" + term + "%"

# Raw Python string giữ nguyên dấu \\ trong phần cú pháp SQL ESCAPE.
sql = r"""
    SELECT id, name FROM customers
    WHERE tenant_id = ?
      AND name LIKE ? ESCAPE '\'
"""
rows = connection.execute(sql, (trusted_tenant_id, pattern)).fetchall()
~~~

**Hai lớp khác nhau:**

1. **Parameter binding:** ngăn `search_text` thay đổi cấu trúc SQL.
2. **LIKE wildcard escaping:** làm `%` và `_` trong phần do người dùng nhập mang nghĩa ký tự thường nếu ứng dụng muốn tìm literal substring.

Cần kiểm thử với database đang dùng vì quy tắc escape và so sánh `LIKE` khác nhau giữa các dialect/collation; đừng sao chép hàm escaping này cho mọi hệ thống. Đối với query lớn hoặc tìm kiếm gần đúng, cân nhắc full-text search hoặc chỉ mục chuyên dụng cùng giới hạn tài nguyên.

## 9. INSERT, UPDATE, DELETE và batch operations

Parameter binding không chỉ dành cho `SELECT`. Mọi lệnh nhận giá trị từ nguồn ngoài cần sử dụng cơ chế parameterization tương ứng.

### 9.1. INSERT an toàn

~~~python
cursor.execute(
    """
    INSERT INTO tickets (tenant_id, title, description)
    VALUES (?, ?, ?)
    """,
    (trusted_tenant_id, validated_title, validated_description),
)
~~~

### 9.2. UPDATE có điều kiện quyền

~~~python
cursor.execute(
    """
    UPDATE tickets
    SET title = ?
    WHERE tenant_id = ? AND id = ?
    """,
    (validated_title, trusted_tenant_id, ticket_id),
)
~~~

Ở đây, `tenant_id` đến từ phiên đã xác thực, `ticket_id` được validate và xác minh thuộc phạm vi cho phép. Kiểm tra số hàng thay đổi theo yêu cầu nghiệp vụ.

### 9.3. DELETE theo khóa đã xác minh

~~~python
cursor.execute(
    "DELETE FROM tickets WHERE tenant_id = ? AND id = ?",
    (trusted_tenant_id, ticket_id),
)
~~~

Không nên coi việc ghép `ticket_id` đã validate vào câu SQL là an toàn hơn binding. Ngay cả khi trường chỉ chứa số, parameterized query giúp giữ nguyên kiến trúc rõ ràng khi schema hoặc cách parse thay đổi.

### 9.4. Batch insert

~~~python
rows = [
    (trusted_tenant_id, validate_title(item["title"]))
    for item in imported_items
]

if len(rows) > 500:
    raise ValueError("Batch too large")

cursor.executemany(
    "INSERT INTO tickets (tenant_id, title) VALUES (?, ?)",
    rows,
)
~~~

`executemany` (hoặc API bulk binding của driver) hỗ trợ truyền nhiều bộ tham số cho một statement theo contract của driver. Cần giới hạn batch size, xử lý transaction và kiểm tra quyền từng record khi cần. Các API bulk load chuyên dụng hoặc `COPY` có cơ chế riêng, **không thể suy luận chúng tham số hóa tương tự `execute`**.

## 10. ORM, query builder và raw SQL

ORM thường giảm nhu cầu viết SQL bằng cách cung cấp API biểu diễn truy vấn ở dạng đối tượng. Nhưng “có ORM” không đồng nghĩa mọi đường gọi đều chống SQL injection.

### 10.1. Query builder có cấu trúc

Một lối dùng an toàn là biểu diễn field và value bằng API mà ORM hiểu như các thành phần khác nhau:

~~~python
# Pseudocode ORM: tên hàm phụ thuộc thư viện.
query = (
    query_builder.table("tickets")
    .where("tenant_id", "=", trusted_tenant_id)
    .where("title", "=", search_title)
)
~~~

Không được kết luận pseudocode trên an toàn cho mọi ORM. Cần xem docs của hàm `where`: đối số nào là identifier do code quyết định, đối số nào được bind làm value, có shortcut nào nhận raw SQL fragment hay không.

### 10.2. Raw SQL trong ORM

Nhiều ORM có API `raw`, `text`, `literal` hoặc `unsafe`. Khi dùng chúng, trách nhiệm giữ dữ liệu tách khỏi cú pháp quay lại người viết query.

Ví dụ SQLAlchemy với bind parameter dạng tên:

~~~python
from sqlalchemy import text

stmt = text("""
    SELECT id FROM customers
    WHERE tenant_id = :tenant_id AND email = :email
""")

result = connection.execute(
    stmt,
    {"tenant_id": trusted_tenant_id, "email": user_email},
)
~~~

Không tạo chuỗi `text(f"... {user_email} ...")`; khi đó SQL đã bị nội suy trước khi ORM nhận. Khi tên bảng/cột phải động, dùng các cấu trúc SQL expression/identifier được thư viện hỗ trợ hoặc mapping allowlist.

### 10.3. Stored procedure không tự chống injection

Một stored procedure nhận tham số đầu vào không bảo đảm mã bên trong an toàn nếu procedure lại ghép chuỗi thành **dynamic SQL**. Ví dụ logic không an toàn:

~~~sql
-- Pseudocode minh họa anti-pattern trong stored procedure:
dynamic_sql := 'SELECT id FROM users WHERE email = ''' || input_email || '''';
EXECUTE dynamic_sql;
~~~

Ngược lại, stored procedure sử dụng truy vấn tĩnh hoặc cơ chế tham số cho dynamic SQL theo DB dialect có thể bảo vệ đúng ranh giới. **Phải kiểm tra code bên trong procedure và tài liệu của hàm dynamic execution**, không chỉ nhìn tên `CALL`/`EXEC`.

## 11. Second-order SQL injection: dữ liệu lưu rồi vẫn phải bind

Không phải mọi đầu vào nguy hiểm đều đến trực tiếp từ request. Một giá trị có thể được lưu hợp lệ trong database, sau đó bị một tác vụ khác lấy ra và ghép vào câu SQL.

Ví dụ:

1. Một webhook gửi ghi chú tên khách hàng; dịch vụ A lưu ghi chú bằng parameterization.
2. Tác vụ báo cáo đọc lại ghi chú đó từ database.
3. Dịch vụ B ghép ghi chú vào câu SQL để tìm khách hàng tương ứng.

Tại bước 3, dữ liệu vốn đến từ nguồn ngoài được tái sử dụng như cú pháp SQL. Đây là một dạng **second-order SQL injection**: payload ban đầu không cần phát huy tác dụng ở thời điểm lưu.

~~~python
# Sai: stored_email từng được lưu trong DB, nhưng vẫn là dữ liệu.
sql = "SELECT id FROM customers WHERE email = '" + stored_email + "'"

# Đúng: bảo vệ ở mọi sink SQL mới.
rows = cursor.execute(
    "SELECT id FROM customers WHERE email = ?",
    (stored_email,),
).fetchall()
~~~

**Đã nằm trong database không có nghĩa dữ liệu đáng tin để tạo SQL.** Điều tương tự xảy ra với giá trị từ CSV import, log, JSON payload, hệ thống ETL, message queue hoặc text trích từ tài liệu. Parameter binding cần được dùng ở **nơi dữ liệu đi vào SQL**, không chỉ ở HTTP ingress.

## 12. Parameter binding và các biện pháp phòng thủ bổ trợ

Parameter binding là ranh giới kỹ thuật quan trọng, nhưng ứng dụng vẫn cần nhiều lớp phòng vệ.

| Biện pháp | Mục đích | Quan hệ với parameter binding |
| --- | --- | --- |
| **Schema validation** | Kiểu, độ dài, enum, giới hạn và quan hệ field | Ngăn dữ liệu sai nghiệp vụ hoặc gây tốn tài nguyên |
| **Authorization** | Tài khoản/tenant được phép đọc hay ghi resource nào | Không được thay bằng binding |
| **Least privilege DB role** | Hạn chế bảng, thao tác và quyền nguy hiểm | Giảm thiệt hại nếu lỗ hổng khác còn tồn tại |
| **Transaction/constraint** | Bảo đảm bất biến và tính nhất quán khi đồng thời | Ngăn race/ghi dữ liệu sai |
| **Statement timeout/limit** | Giới hạn truy vấn tốn tài nguyên | Ngăn lạm dụng hiệu năng dù cú pháp an toàn |
| **Output encoding** | Hiển thị dữ liệu an toàn trong HTML/JS context | Không được thay bằng SQL parameterization |
| **Audit/logging** | Điều tra thao tác và rủi ro | Tránh log secret/PII hoặc dựng SQL từ log |
| **WAF/detection** | Nhận diện mẫu tấn công và hỗ trợ giảm tải | Không thay thế cơ chế an toàn tại sink |

Một DB user có quyền rất rộng sẽ làm tăng hậu quả nếu query logic hoặc authorization bị lỗi, dù binding ngăn được cú pháp SQL injection. Đặc biệt trong môi trường nhiều tenant, mọi truy vấn cần thể hiện rõ **phạm vi tài nguyên**.

## 13. Những hiểu nhầm phổ biến về binding

**“Đã escape dấu nháy đơn nên không cần tham số.”** Escape thủ công dễ phụ thuộc encoding, SQL dialect và cách dùng chuỗi. Dùng API parameterized của driver; không phát triển hàm tự thay ký tự để bảo vệ SQL.

**“Validation chỉ cho chữ và số đã đủ.”** Với một ID format hẹp, allowlist giúp kiểm soát dữ liệu, nhưng không thay parameter binding; nhiều trường hợp hợp lệ cần dấu câu hoặc Unicode. Khi schema đổi, truy vấn nối chuỗi vẫn là anti-pattern.

**“Tên cột có thể truyền qua `?`.”** Placeholder value không phải identifier. Chọn tên cột/bảng từ mapping hoặc API identifier composition của driver.

**“Đưa `1,2,3` vào một tham số thì thay được cả `IN (...)`.”** Một placeholder thường là một giá trị; số lượng placeholder hoặc array binding phải theo API cụ thể.

**“Bind `%abc%` sẽ tự vô hiệu wildcard `LIKE`.”** Binding giữ cú pháp SQL an toàn, nhưng `%` và `_` vẫn có ý nghĩa wildcard bên trong giá trị pattern. Nếu cần tìm literal, escape theo quy tắc `LIKE`.

**“SQL nhận `NULL` qua tham số thì `= NULL` tự chạy đúng.”** `NULL` có ngữ nghĩa riêng; dùng `IS NULL` hoặc toán tử null-safe phù hợp dialect.

**“ORM hay stored procedure tự bảo vệ hết.”** Những đường raw SQL, dynamic SQL hoặc query fragments vẫn cần được kiểm tra và parameterize.

**“Binding giải quyết luôn kiểm soát quyền.”** Một query được tham số hóa vẫn có thể đọc dữ liệu tenant khác nếu điều kiện tenant thiếu hoặc lấy từ request tự khai.

**“Nếu log hiển thị câu SQL đã có giá trị thì binding không hoạt động.”** Một số driver/logging layer biểu diễn lại SQL cùng giá trị để debug. Không suy diễn cơ chế truyền tham số chỉ từ chuỗi debug; đối chiếu API thực tế, docs và kiểm thử hành vi.

## 14. Kiểm thử parameter binding

Kiểm thử tốt cần chứng minh rằng **giá trị đặc biệt không thay đổi điều kiện hoặc cấu trúc truy vấn**, đồng thời dữ liệu hợp lệ vẫn được lưu/tra cứu nguyên vẹn.

### 14.1. Test tích hợp nhỏ với SQLite

~~~python
import sqlite3

def find_customer(conn, tenant_id: int, email: str):
    return conn.execute(
        "SELECT id FROM customers WHERE tenant_id = ? AND email = ?",
        (tenant_id, email),
    ).fetchall()

with sqlite3.connect(":memory:") as conn:
    conn.execute("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER NOT NULL,
            email TEXT NOT NULL
        )
    """)
    conn.executemany(
        "INSERT INTO customers (tenant_id, email) VALUES (?, ?)",
        [
            (1, "O'Brien@example.com"),
            (2, "other@example.com"),
        ],
    )

    # Tên có dấu nháy vẫn được lưu và truy xuất đúng.
    assert len(find_customer(conn, 1, "O'Brien@example.com")) == 1

    # Chuỗi trông giống cú pháp SQL chỉ là literal search value.
    unusual_email = "' OR '1'='1"
    assert find_customer(conn, 1, unusual_email) == []

    # Cùng giá trị nhưng truy vấn tenant khác không lộ dữ liệu.
    assert find_customer(conn, 2, "O'Brien@example.com") == []
~~~

Ví dụ này chứng minh một vài bất biến với **SQLite và đường gọi đang kiểm thử**. Nó không chứng minh mọi câu SQL trong dự án đều an toàn, cũng chưa kiểm tra cách backend lấy tenant ID hay quyền của actor. Nếu ứng dụng dùng PostgreSQL, MySQL hoặc ORM khác, nên thêm test tích hợp với **driver/dialect thật**.

### 14.2. Ma trận kiểm thử

| Tình huống | Input hoặc điều kiện | Kỳ vọng |
| --- | --- | --- |
| Dấu nháy | `O'Brien` | Lưu/tra cứu nguyên văn, không sửa SQL |
| Chuỗi giống điều kiện | `' OR '1'='1` | Được xem là một giá trị, không mở rộng tập kết quả |
| Unicode | Tên có dấu tiếng Việt hoặc ký tự quốc tế | Driver/DB mã hóa và so sánh theo contract |
| Sai kiểu | Object/array thay email string | Schema từ chối trước SQL |
| Số ngoài miền | `quantity` âm hoặc quá lớn | Validation từ chối hoặc nghiệp vụ kiểm tra |
| `NULL` | Optional filter vắng mặt | Chọn `IS NULL`/logic tương ứng, không nhầm semantics |
| `IN` danh sách rỗng | Không có ID | Không dựng SQL sai hoặc truy vấn ngoài ý muốn |
| `IN` quá dài | Hàng nghìn ID | Chặn/batch theo limit và quy tắc sản phẩm |
| `LIKE` literal | Ký tự `%` và `_` trong từ tìm kiếm | Không thành wildcard nếu contract yêu cầu literal |
| `ORDER BY` động | Cột/hướng không nằm trong enum | Từ chối, không chèn fragment |
| ORM/raw SQL | Cùng nguồn đi qua nhiều method | Mọi đường raw đều parameterize |
| Stored procedure | Dynamic SQL bên trong procedure | Không nối input thành cú pháp |
| Second-order | Chuỗi đã lưu rồi được dùng ở query mới | Vẫn bind ở sink mới |
| Multi-tenant | ID hợp lệ nhưng thuộc tenant khác | Không đọc/ghi dữ liệu ngoài quyền |
| Race/concurrency | Nhiều thao tác cập nhật cùng record | Transaction/điều kiện atomic giữ bất biến |

### 14.3. Quan sát cái gì trong test?

- **Bản ghi được trả về và thay đổi trong database**, không chỉ HTTP status.
- **Điều kiện truy vấn cuối** có giữ nguyên khi input chứa dấu câu hay không.
- **Số dòng cập nhật/xóa**, cùng kiểm tra tenant/resource.
- **Truy vấn được tạo động** từ sort, filter hoặc danh sách: chỉ placeholders/fragment server-controlled mới thay đổi.
- **Giao thức/API driver** thực sự được gọi; tránh tự format query cho test và nhầm với SQL đã prepare.
- **Đường xử lý bất đồng bộ**: queue, báo cáo, import, export và stored procedure có reuse dữ liệu hay không.
- **Giới hạn thời gian, batch và dữ liệu lớn** nếu nguy cơ là resource exhaustion thay vì injection cú pháp.

Dùng môi trường thử nghiệm cô lập, dữ liệu giả và tài khoản DB ít quyền. Không cần tác động phá hoại để kiểm tra ranh giới parameter binding; nhiều tình huống có thể chứng minh bằng cách xác nhận **không xuất hiện bản ghi ngoài điều kiện**.

## 15. Code review checklist

Khi kiểm tra một thay đổi có sử dụng SQL, hãy trả lời:

1. **Nguồn dữ liệu nào không tin cậy?** Form, webhook, file, cache, DB đã lưu, kết quả AI hay message queue?
2. **Mọi giá trị có được bind?** Tìm phép nối chuỗi, f-string, `format`, interpolation và raw SQL fragment.
3. **Placeholder đúng driver không?** Ký hiệu, thứ tự/kiểu params và phương thức execute theo docs?
4. **Có identifier/keyword động?** Tên bảng/cột, sort direction, toán tử, JSON path, phần `WHERE` có do client quyết định không?
5. **Có `IN` danh sách?** Empty case, limit, binding từng phần tử hoặc array parameter đúng kiểu?
6. **Có `LIKE`?** Wildcard có phải chức năng chủ đích; nếu không, đã escape literal pattern theo dialect?
7. **Có `NULL`/type conversion?** Kiểu, giá trị null, decimal, date, JSON và Unicode được xử lý đúng?
8. **Có ORM/raw SQL/stored procedure?** Có đường nào chuyển raw input thành fragment hay dynamic SQL không?
9. **Có authorization và tenant filter?** ID tài nguyên và tenant được lấy từ nguồn đáng tin và xác minh quyền chưa?
10. **Đã kiểm thử kết quả cuối?** Dấu nháy hợp lệ, Unicode, dữ liệu giống cú pháp, lỗi kiểu, second-order và concurrency?
11. **Quyền DB và timeout thế nào?** Không dùng tài khoản có quyền rộng hơn nhu cầu?
12. **Dữ liệu sau SQL đi đâu?** Nếu ra HTML, shell, template hoặc AI tool, có bảo vệ theo ngữ cảnh mới không?

## 16. Bài tập vận dụng

**Bài 1 — Xác định lỗi.**

~~~python
email = request_data["email"]
stmt = f"SELECT id FROM users WHERE email = '{email}'"
cursor.execute(stmt)
~~~

*Yêu cầu:* giải thích vì sao việc email đã qua regex vẫn không khiến đoạn mã trở thành parameter binding. Viết lại bằng placeholder của driver đang dùng.

**Bài 2 — Sắp xếp động.** Client chọn `sort=created` hoặc `sort=name` và `direction=asc/desc`. Bạn có thể bind cả tên cột và keyword bằng hai dấu `?` không?

*Gợi ý:* phân biệt **SQL syntax** và **literal value**. Dùng allowlist mapping và bind các giá trị lọc thông thường.

**Bài 3 — Tìm ký tự phần trăm.** Một công cụ quản trị cần tìm tên sản phẩm chứa ký tự `%` theo nghĩa literal. Bind vào `LIKE ?` đã đáp ứng toàn bộ yêu cầu chưa?

*Gợi ý:* binding ngăn SQL injection; wildcard `LIKE` vẫn cần escape theo dialect nếu sản phẩm muốn tìm ký tự thực.

**Bài 4 — Webhook đa tenant.** Nhà cung cấp gửi event có `order_id` và `tenant_id`; backend bind chúng rồi cập nhật trạng thái đơn hàng. Có cần thêm kiểm tra?

*Gợi ý:* chữ ký nguồn, integration→tenant mapping, quyền đối tượng, trạng thái, số tiền, idempotency và transaction độc lập với injection.

**Bài 5 — Dữ liệu từ DB.** Tên khách hàng đã lưu bằng prepared statement được lấy ra để tạo báo cáo. Có thể dùng tên đó để nối trực tiếp một SQL truy vấn mới vì nó “đã ở DB” không?

*Gợi ý:* đây có thể là nguồn second-order SQL injection. Dùng binding ở **mọi sink SQL**.

## 17. Tổng kết

**Parameter binding phòng chống SQL injection bằng cách giữ giá trị không tin cậy tách khỏi cú pháp truy vấn SQL**. Tên khách hàng, email, mã đơn hàng hay dữ liệu đã lưu có thể chứa ký tự đặc biệt mà không làm thay đổi câu lệnh, miễn là ứng dụng sử dụng API tham số của database driver đúng cách.

Tuy nhiên, binding không tự chọn tên bảng/cột, toán tử, thứ tự sắp xếp hoặc các fragment SQL do bên ngoài cung cấp. Những phần cú pháp động phải đến từ **mapping allowlist, query builder/identifier API phù hợp và code server kiểm soát**. Các trường hợp `IN`, `LIKE`, `NULL` và chuyển đổi kiểu cần xử lý theo ngữ nghĩa database cụ thể. ORM, stored procedure và dữ liệu đọc lại từ DB vẫn có thể tạo lỗ hổng nếu xuất hiện đường ghép SQL.

Thiết kế chắc chắn kết hợp **parameterized query**, validation đúng hợp đồng, authorization theo tenant/resource, least-privilege DB role, transaction/bất biến nghiệp vụ và kiểm thử thực tế. Khi dữ liệu đi tiếp sang NoSQL, shell, HTML, template hoặc LLM/agent, nó lại cần cơ chế an toàn theo **ngữ cảnh của sink mới**; SQL parameterization không thay thế các lớp bảo vệ đó.
