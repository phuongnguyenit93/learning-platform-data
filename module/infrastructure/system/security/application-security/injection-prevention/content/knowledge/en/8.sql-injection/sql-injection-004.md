# Named parameter trong SQL injection: đặt tên cho giá trị được bind an toàn

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **named parameter** là gì và phân biệt nó với **positional parameter** trong truy vấn SQL.
2. Viết truy vấn có các placeholder mang tên và truyền giá trị bằng binding API của driver, thư viện truy vấn hoặc ORM.
3. Xác định giới hạn của named parameter: tham số đại diện cho **giá trị**, không tự động thay thế tên bảng, tên cột, toán tử hoặc đoạn SQL động.
4. Xử lý trường hợp nhiều tham số, cùng tên xuất hiện nhiều lần, kiểu dữ liệu, giá trị `NULL`, `LIKE`, `IN` và điều kiện động.
5. Kiểm thử để chứng minh dữ liệu bên ngoài không làm thay đổi cấu trúc truy vấn, kể cả dữ liệu đã lưu trong database hoặc dữ liệu được giải mã từ request.

Bài thuộc chương **SQL injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection cùng các biện pháp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm ở đây là cơ chế **named parameter** trong truy vấn SQL.

## 1. Vấn đề: dữ liệu người dùng bị đưa vào cú pháp SQL

Xét ứng dụng tìm kiếm tài khoản theo tên hiển thị. Nếu ứng dụng tự nối chuỗi đầu vào vào SQL:

~~~python
# Ví dụ sai: name đến từ form, API hoặc database.
name = request_data["name"]
sql = "SELECT id, display_name FROM users WHERE display_name = '" + name + "'"
cursor.execute(sql)
~~~

Giá trị có dấu nháy đơn như `O'Neil` đã có thể làm câu SQL bị lỗi. Các chuỗi có cấu trúc giống cú pháp SQL cũng có thể tác động tới ý nghĩa của truy vấn tùy vị trí nối và cách database/driver thực thi. Nguyên nhân là ứng dụng yêu cầu SQL parser **diễn giải dữ liệu như một phần văn bản lệnh**.

Named parameter tách hai phần:

~~~sql
SELECT id, display_name
FROM users
WHERE display_name = :name
~~~

Ở đây, `:name` là **vị trí dành cho một giá trị** trong cú pháp mà thư viện cụ thể hỗ trợ. Khi thực thi, ứng dụng truyền một mapping như `{"name": "O'Neil"}` cho driver, thay vì tự thay `:name` bằng chuỗi có dấu nháy. Bộ thực thi nhìn `O'Neil` là giá trị so sánh, không coi dấu nháy trong đó là ký tự sửa đổi câu SQL.

**Điều kiện cốt lõi:** `:name` chỉ có ý nghĩa bind khi **driver hoặc thư viện nhận dạng cú pháp đó và API được gọi thực sự bind giá trị**. Bản thân việc viết ký tự `:` vào một chuỗi SQL không tạo bảo đảm chống injection.

## 2. Named parameter và positional parameter

Hai dạng parameterization đều hướng tới mục tiêu như nhau: tách **cấu trúc truy vấn** khỏi **giá trị**.

| Khía cạnh | Named parameter | Positional parameter |
|---|---|---|
| Ví dụ placeholder | `:username`, `:tenant_id` (tùy thư viện) | `?`, `$1`, `$2` (tùy driver) |
| Cách truyền giá trị điển hình | Mapping/map theo tên | Mảng/sequence theo thứ tự |
| Dễ đọc | Tên tham số nêu ý nghĩa nghiệp vụ | Gọn, phù hợp truy vấn đơn giản |
| Thay đổi thứ tự điều kiện | Thường ít nguy cơ đảo nhầm giá trị | Phải khớp lại thứ tự placeholder |
| Dùng cùng một giá trị nhiều chỗ | Có thư viện cho phép lặp cùng tên | Có thể cần lặp giá trị theo vị trí |
| Khả năng hỗ trợ | Phụ thuộc driver/ORM/query builder | Cũng phụ thuộc driver/ORM/query builder |
| Chống SQL injection | Có khi binding đúng | Có khi binding đúng |

Ví dụ về mặt ý tưởng:

~~~text
Named:
  SQL:    WHERE tenant_id = :tenant_id AND status = :status
  Bind:   { tenant_id: 42, status: "active" }

Positional:
  SQL:    WHERE tenant_id = $1 AND status = $2
  Bind:   [42, "active"]
~~~

**Không có một chuẩn placeholder mang tên duy nhất áp dụng cho tất cả hệ quản trị và driver.** Ví dụ, Python `sqlite3` hỗ trợ `:name`; SQLAlchemy hỗ trợ named bind trong biểu thức SQLAlchemy; Spring `NamedParameterJdbcTemplate` hỗ trợ `:name` và chuyển thành tham số JDBC phù hợp; thư viện `pg` cho PostgreSQL trong Node.js dùng `$1`, `$2` khi gọi API phổ biến của nó. Khi làm việc thực tế, phải kiểm tra tài liệu và API hiện hành của thư viện được dự án sử dụng.

## 3. Cơ chế hoạt động: bind thay vì thay chuỗi thủ công

~~~mermaid
sequenceDiagram
    actor Client as Người dùng
    participant App as Ứng dụng
    participant Library as Driver / Query Library
    participant DB as SQL engine
    Client->>App: Gửi name = "O'Neil"
    App->>Library: SQL có :name và mapping tham số
    Library->>DB: Cấu trúc truy vấn và giá trị bind theo giao thức
    DB-->>Library: Hàng kết quả
    Library-->>App: Dữ liệu kết quả
    App-->>Client: Phản hồi đã kiểm soát
~~~

Sơ đồ thể hiện nguyên tắc, không khẳng định mọi driver đều gửi cùng một số lượng gói tin hoặc lưu prepared statement lâu dài ở server. Thư viện có thể chuyển named placeholders thành positional placeholders, tạo statement chuẩn bị hoặc dùng cơ chế binding tương đương. Điều phải xác nhận là thư viện **không lấy giá trị người dùng để tạo lại cú pháp SQL bằng một phép nối chuỗi nguy hiểm**.

Không nên viết hàm thay `:name` bằng cách `sql.replace(":name", userValue)`. Một cách làm như vậy sẽ làm mất ranh giới giữa dữ liệu và cú pháp, đồng thời dễ sai khi placeholder xuất hiện trong literal, comment hoặc khi có tên tham số giống nhau.

## 4. Ví dụ cơ bản với Python sqlite3

Module chuẩn `sqlite3` của Python hỗ trợ cú pháp named placeholder `:name`. Ví dụ truy vấn một người dùng theo tenant và username:

~~~python
import sqlite3

conn = sqlite3.connect("example.db")

tenant_id = 42                       # Lấy từ ngữ cảnh đã xác thực.
username = "O'Neil"                  # Giá trị người dùng nhập.

rows = conn.execute(
    """
    SELECT id, username
    FROM users
    WHERE tenant_id = :tenant_id AND username = :username
    """,
    {"tenant_id": tenant_id, "username": username},
).fetchall()
~~~

`username` có thể chứa dấu nháy, khoảng trắng hoặc chuỗi trông giống câu SQL. Chúng được truyền đến SQLite như dữ liệu. Việc để giá trị trong dictionary **không đủ**, nếu một đoạn code khác vẫn nội suy dictionary vào SQL trước khi gọi `execute`.

### Mã so sánh an toàn và không an toàn

~~~python
search = "O'Neil"

# Sai: nội suy trực tiếp để tạo cú pháp SQL.
unsafe_query = f"SELECT id FROM users WHERE username = '{search}'"

# Đúng: giữ text truy vấn cố định và truyền mapping tham số.
safe_query = "SELECT id FROM users WHERE username = :username"
rows = conn.execute(safe_query, {"username": search}).fetchall()
~~~

Đừng nhầm Python f-string, `str.format`, `%` formatting hoặc nối `+` với cơ chế binding của database driver. Chúng chỉ xử lý **chuỗi trong ngôn ngữ lập trình**, không tạo ranh giới SQL.

### Một tên tham số có thể xuất hiện nhiều lần

Trong SQLite, cùng named parameter có thể được sử dụng ở nhiều vị trí giá trị của một statement:

~~~python
rows = conn.execute(
    """
    SELECT id, username
    FROM users
    WHERE tenant_id = :tenant_id
      AND (username = :term OR display_name = :term)
    """,
    {"tenant_id": tenant_id, "term": search},
).fetchall()
~~~

Điều này giúp tránh phải lặp cùng giá trị trong danh sách positional parameters. Tuy nhiên, các thư viện khác có thể có quy tắc khác về tham số trùng tên, khả năng lặp placeholder hoặc cách mở rộng collection; hãy dựa vào hợp đồng của thư viện cụ thể.

### Thiếu, thừa hoặc sai tên tham số

Trong Python `sqlite3`, nếu dùng named placeholders với dictionary thì **thiếu key cần thiết** sẽ gây lỗi binding; dictionary có key thừa có thể bị bỏ qua theo API. Việc thư viện cho phép key thừa không có nghĩa endpoint nên chấp nhận các field lạ từ client. Schema validation và danh sách tham số mà ứng dụng tự tạo vẫn nên rõ ràng.

~~~python
params = {
    "tenant_id": tenant_id,
    "username": search,
}
rows = conn.execute(
    "SELECT id FROM users WHERE tenant_id = :tenant_id AND username = :username",
    params,
).fetchall()
~~~

Tốt nhất nên tạo mapping từ **những trường đã được xác thực**, thay vì đưa nguyên `request.json` hoặc object nhận từ form vào mọi lời gọi database.

## 5. Ví dụ với SQLAlchemy: text() và named bind

Trong SQLAlchemy, hàm `text()` xây một biểu thức SQL dạng text có thể sử dụng named bind parameters. Ví dụ Python:

~~~python
from sqlalchemy import create_engine, text

engine = create_engine("sqlite+pysqlite:///example.db")

stmt = text("""
    SELECT id, username
    FROM users
    WHERE tenant_id = :tenant_id
      AND username = :username
""")

with engine.connect() as conn:
    rows = conn.execute(
        stmt,
        {
            "tenant_id": 42,
            "username": "O'Neil",
        },
    ).mappings().all()
~~~

SQLAlchemy quản lý binding theo **dialect** và driver bên dưới. Cùng một biểu thức `text()` có thể được chuyển thành cách đặt placeholder phù hợp với backend, miễn API được dùng đúng. Không tự xử lý dấu nháy và nối chuỗi vào biểu thức trước khi gửi cho SQLAlchemy.

### Named parameter không tự biến đầu vào thành SQL an toàn nếu vẫn nối chuỗi

~~~python
from sqlalchemy import text

sort_by = request_data["sortBy"]

# Sai: sort_by được nối vào vị trí định danh/cú pháp SQL.
stmt = text(
    "SELECT id, username FROM users ORDER BY " + sort_by
)

# Vẫn sai dù có named bind ở một điều kiện khác, vì ORDER BY bị nối:
stmt = text(
    "SELECT id, username FROM users "
    "WHERE tenant_id = :tenant_id ORDER BY " + sort_by
)
~~~

Để hỗ trợ sắp xếp động, chọn identifier từ một allowlist của server (mục 8). Việc một phần câu SQL có parameterized query không bảo vệ những phần còn lại được nối từ dữ liệu tùy ý.

## 6. Ví dụ với Spring NamedParameterJdbcTemplate

Trong JDBC thuần, `PreparedStatement` thường bind theo vị trí (`?`). Spring cung cấp `NamedParameterJdbcTemplate` để viết tham số theo tên và xử lý chuyển đổi sang binding tương ứng. Ví dụ:

~~~java
import java.util.List;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;

public class UserRepository {
    private final NamedParameterJdbcTemplate jdbc;

    public UserRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public List<Long> findIds(long tenantId, String username) {
        String sql = """
            SELECT id
            FROM users
            WHERE tenant_id = :tenantId
              AND username = :username
            """;

        MapSqlParameterSource params = new MapSqlParameterSource()
            .addValue("tenantId", tenantId)
            .addValue("username", username);

        return jdbc.query(
            sql,
            params,
            (rs, rowNum) -> rs.getLong("id")
        );
    }
}
~~~

Đây là ví dụ Java sử dụng text blocks (Java 15 trở lên). Tên `:tenantId`, `:username` đặt trong SQL phải trùng với tên trong `MapSqlParameterSource`. Giá trị do phương thức nhận vào được bind riêng; tên bảng, tên cột và biểu thức SQL vẫn do mã nguồn quyết định.

**Khác biệt quan trọng:** `NamedParameterJdbcTemplate` là API cụ thể của Spring. Không nên lấy SQL có named placeholder rồi mặc định đưa thẳng sang `java.sql.PreparedStatement` hoặc một driver khác với kỳ vọng mọi hệ thống đều hiểu cùng cú pháp `:name`.

### Tham số trùng tên trong Spring

~~~java
String sql = """
    SELECT id
    FROM users
    WHERE tenant_id = :tenantId
      AND (username = :term OR display_name = :term)
    """;

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", tenantId)
    .addValue("term", keyword);
~~~

Trong ví dụ này, `:term` xuất hiện hai lần nhưng chỉ có một giá trị logic được cung cấp. Thư viện sẽ xử lý các vị trí bind tương ứng.

## 7. Named parameter có phải một cơ chế của chính SQL?

Không nhất thiết. Một số môi trường SQL hỗ trợ cú pháp tham số theo tên ở lớp SQL hoặc API riêng; các driver và ORM có thể thêm một **lớp đặt tên** rồi chuyển thành dạng tham số được backend hỗ trợ.

Ví dụ trong Node.js với package `pg`:

~~~javascript
const tenantId = req.auth.tenantId;
const username = req.body.username;

// pg dùng vị trí $1, $2 trong API query phổ biến.
const result = await pool.query(
  "SELECT id, username FROM users " +
    "WHERE tenant_id = $1 AND username = $2",
  [tenantId, username]
);
~~~

Truy vấn này vẫn **được parameterize an toàn** dù không có named parameter. Không được tự viết mã chuyển `:username` thành chuỗi người dùng rồi coi đó là named binding. Nếu dự án cần named parameters, hãy chọn thư viện hỗ trợ chính thức và biết cách thư viện đó bind thực sự.

### Vì sao tên placeholder chỉ là một phần cú pháp của thư viện?

Các biến thể có thể thấy trong hệ sinh thái:

| Hệ sinh thái | Ví dụ | Ghi chú |
|---|---|---|
| Python `sqlite3` | `:name` | Truyền dictionary chứa `{"name": value}` |
| SQLAlchemy `text()` | `:name` | Chuyển qua cơ chế bind phù hợp với dialect |
| Spring `NamedParameterJdbcTemplate` | `:name` | Spring ánh xạ tên sang binding JDBC |
| Node.js `pg` | `$1`, `$2` | API phổ biến sử dụng positional binding |
| JDBC `PreparedStatement` | `?` | Bind bằng chỉ số tham số |

Không nên xem bảng này là danh sách đầy đủ cho mọi phiên bản thư viện; luôn kiểm tra API chính xác đang được triển khai.

## 8. Giới hạn chính: named parameter chỉ đại diện cho giá trị

Named parameter **không thay thế tùy ý những phần sau** của câu SQL:

- Tên bảng hoặc tên schema.
- Tên cột, danh sách cột hoặc alias.
- Toán tử so sánh, từ khóa `ASC`/`DESC`, tên hàm.
- Toàn bộ mệnh đề `WHERE`, `JOIN`, `ORDER BY` hoặc một đoạn SQL tự do.

Ví dụ ý định dưới đây không đúng:

~~~sql
-- Đây không phải cách chọn động tên cột trong đa số binding APIs:
SELECT id, username FROM users ORDER BY :sortColumn
~~~

Nếu `:sortColumn` được bind bằng chuỗi `"created_at"`, nó thường được xử lý như một **giá trị biểu thức**, không phải identifier `created_at` của truy vấn. Trong một số driver hoặc hệ quản trị, câu này có thể không tạo thứ tự như mong đợi hoặc báo lỗi. Không dựa vào việc câu lệnh chạy được để kết luận nó sắp xếp đúng.

### Cách an toàn: allowlist cú pháp do server kiểm soát

~~~python
from sqlalchemy import text

SORT_COLUMNS = {
    "newest": "created_at",
    "name": "username",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

sort_by = request_data["sortBy"]
direction = request_data["direction"]

if sort_by not in SORT_COLUMNS or direction not in SORT_DIRECTIONS:
    raise ValueError("Unsupported sort option")

# Các mảnh được nối đều là hằng số do server định nghĩa.
order_column = SORT_COLUMNS[sort_by]
order_direction = SORT_DIRECTIONS[direction]

stmt = text(
    "SELECT id, username FROM users "
    "WHERE tenant_id = :tenant_id "
    f"ORDER BY {order_column} {order_direction}"
)

with engine.connect() as conn:
    rows = conn.execute(
        stmt, {"tenant_id": authenticated_tenant_id}
    ).mappings().all()
~~~

Phép dùng f-string ở đây chỉ nội suy **hai hằng số đã chọn từ mapping tĩnh**; `sort_by` và `direction` không xuất hiện nguyên văn trong SQL. Nếu thêm tên cột mới, cập nhật allowlist và kiểm tra quy tắc phân quyền của cột đó.

Nếu buộc phải làm việc với tên bảng hoặc identifier động theo một nguồn có kiểm soát, hãy sử dụng API quote identifier hoặc query builder của hệ sinh thái phù hợp. Tuy nhiên, **quote identifier không đồng nghĩa với cho phép người dùng chọn mọi identifier**; vẫn cần allowlist và authorization.

## 9. Kiểu dữ liệu, NULL và tham số mang tên

Bind parameter không tự chứng minh giá trị có kiểu đúng nghiệp vụ. Một trường `user_id` phải là số nguyên dương hoặc UUID hợp lệ; một trường `status` phải thuộc enum do server định nghĩa. Validation theo schema nên diễn ra trước khi gọi query.

~~~python
status = request_data["status"]
if not isinstance(status, str) or status not in {"active", "disabled"}:
    raise ValueError("Invalid status")

rows = conn.execute(
    """
    SELECT id FROM users
    WHERE tenant_id = :tenant_id AND status = :status
    """,
    {"tenant_id": authenticated_tenant_id, "status": status},
).fetchall()
~~~

### NULL không giống chuỗi `"NULL"`

Khi bind giá trị null (ví dụ `None` trong Python), hãy nhớ quy tắc ba giá trị của SQL: phép `column = NULL` hoặc `column = :param` với `:param` là SQL NULL không trở thành so sánh bằng đúng như hai giá trị thường. Câu truy vấn cần dùng `IS NULL` hoặc một cú pháp so sánh null-safe được database hỗ trợ.

Ví dụ:

~~~python
if requested_category is None:
    sql = """
        SELECT id FROM products
        WHERE tenant_id = :tenant_id AND category IS NULL
    """
    params = {"tenant_id": authenticated_tenant_id}
else:
    sql = """
        SELECT id FROM products
        WHERE tenant_id = :tenant_id AND category = :category
    """
    params = {
        "tenant_id": authenticated_tenant_id,
        "category": requested_category,
    }

rows = conn.execute(sql, params).fetchall()
~~~

Cả hai nhánh chọn câu SQL **tĩnh** và truyền giá trị bằng mapping. Không cần ghép giá trị đầu vào thành toán tử SQL. Nếu thư viện hỗ trợ biểu thức null-safe hoặc query builder, có thể dùng API tương ứng với dialect.

### Định dạng ngày và số

Không biến ngày hoặc số thành một chuỗi đã định dạng có nháy rồi ghép vào SQL. Hãy parse và validate kiểu theo hợp đồng API, sau đó bind theo kiểu mà driver hỗ trợ. Với số lượng tiền, cân nhắc kiểu decimal/integer minor units thay vì số thực dấu phẩy động nếu nghiệp vụ đòi độ chính xác. Với ngày giờ, xác định múi giờ và kiểu timestamp phù hợp.

## 10. LIKE: tham số an toàn vẫn có ý nghĩa wildcard

Giả sử API tìm người dùng bằng một chuỗi con. Có thể bind mẫu tìm kiếm như sau:

~~~python
keyword = request_data["keyword"]
if not isinstance(keyword, str) or len(keyword) > 100:
    raise ValueError("Invalid keyword")

rows = conn.execute(
    """
    SELECT id, username FROM users
    WHERE tenant_id = :tenant_id
      AND username LIKE :pattern
    """,
    {
        "tenant_id": authenticated_tenant_id,
        "pattern": "%" + keyword + "%",
    },
).fetchall()
~~~

Điều này ngăn `keyword` thay đổi cấu trúc SQL. Tuy nhiên, `%` và `_` có nghĩa là wildcard trong `LIKE`. Nếu người dùng nhập ký tự `%`, pattern có thể tìm được nhiều kết quả hơn mong muốn. Đây là vấn đề **ngữ nghĩa của toán tử** chứ không phải SQL injection.

Khi sản phẩm yêu cầu tìm ký tự `%` hoặc `_` theo nghĩa literal, hãy escape chúng trong **giá trị pattern** theo quy tắc của SQL dialect, rồi vẫn bind pattern:

~~~python
def escape_like_literal(value: str) -> str:
    # Ví dụ dùng ! làm ký tự escape trong SQLite.
    return (
        value.replace("!", "!!")
             .replace("%", "!%")
             .replace("_", "!_")
    )

pattern = "%" + escape_like_literal(keyword) + "%"

rows = conn.execute(
    """
    SELECT id, username FROM users
    WHERE tenant_id = :tenant_id
      AND username LIKE :pattern ESCAPE '!'
    """,
    {"tenant_id": authenticated_tenant_id, "pattern": pattern},
).fetchall()
~~~

Cần test lại chính xác dialect, collation và yêu cầu case sensitivity của ứng dụng. Hai lớp kiểm soát song song: **bind để bảo vệ cú pháp SQL** và **escape wildcard để bảo vệ ý nghĩa tìm kiếm nguyên văn**.

## 11. Danh sách IN và named parameters

Một danh sách ID là tình huống dễ khiến developer nối trực tiếp các giá trị thành `IN ('a','b',...)`. Không nên tự quote và join chuỗi người dùng.

### SQLAlchemy: expanding bind

SQLAlchemy hỗ trợ tham số mở rộng cho biểu thức `IN`:

~~~python
from sqlalchemy import (
    MetaData, Table, Column, Integer, String, bindparam, select
)

metadata = MetaData()
products = Table(
    "products",
    metadata,
    Column("id", Integer),
    Column("tenant_id", Integer),
    Column("sku", String),
)

stmt = select(products.c.id, products.c.sku).where(
    products.c.tenant_id == bindparam("tenant_id"),
    products.c.sku.in_(bindparam("skus", expanding=True)),
)

skus = request_data["skus"]
if (
    not isinstance(skus, list)
    or not 1 <= len(skus) <= 50
    or any(not isinstance(s, str) or len(s) > 40 for s in skus)
):
    raise ValueError("Invalid skus")

with engine.connect() as conn:
    rows = conn.execute(
        stmt,
        {
            "tenant_id": authenticated_tenant_id,
            "skus": skus,
        },
    ).all()
~~~

Hệ thống sẽ tạo các placeholders phù hợp và bind từng phần tử theo cơ chế của SQLAlchemy. Ví dụ dùng SQLAlchemy Core để trình bày API đúng; cú pháp hỗ trợ có thể khác nếu dự án sử dụng một ORM hoặc query builder khác.

### Spring: truyền collection cho IN

`NamedParameterJdbcTemplate` có thể mở rộng danh sách giá trị khi dùng với `IN (:statuses)` trong truy vấn phù hợp:

~~~java
String sql = """
    SELECT id
    FROM users
    WHERE tenant_id = :tenantId
      AND status IN (:statuses)
    """;

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", tenantId)
    .addValue("statuses", List.of("active", "disabled"));

List<Long> ids = jdbc.query(
    sql, params, (rs, rowNum) -> rs.getLong("id")
);
~~~

Không nên đưa vào một chuỗi dạng `"active','disabled"` và kỳ vọng driver tự xử lý nó như danh sách. Cần validate **kiểu collection, số phần tử, từng giá trị** và kiểm tra trường hợp array rỗng. Tùy driver/database, `IN ()` không hợp lệ hoặc thư viện có quy tắc riêng; hãy quyết định rõ có trả kết quả rỗng, bỏ qua điều kiện hay từ chối.

## 12. Query động: thay đổi cấu trúc bằng nhánh do code kiểm soát

Nhiều báo cáo cho phép các bộ lọc tùy chọn. Một truy vấn an toàn vẫn có thể được xây động từ các **đoạn SQL tĩnh**, còn giá trị nằm trong mapping.

~~~python
from sqlalchemy import text

def build_user_search(tenant_id: int, filters: dict):
    where = ["tenant_id = :tenant_id"]
    params = {"tenant_id": tenant_id}

    if "status" in filters:
        status = filters["status"]
        if status not in {"active", "disabled"}:
            raise ValueError("Invalid status")
        where.append("status = :status")
        params["status"] = status

    if "name" in filters:
        name = filters["name"]
        if not isinstance(name, str) or len(name) > 100:
            raise ValueError("Invalid name")
        where.append("username = :name")
        params["name"] = name

    statement = text(
        "SELECT id, username, status FROM users WHERE " +
        " AND ".join(where)
    )
    return statement, params

stmt, bound = build_user_search(
    authenticated_tenant_id,
    {"status": "active", "name": "O'Neil"},
)
with engine.connect() as conn:
    rows = conn.execute(stmt, bound).mappings().all()
~~~

Điều kiện `WHERE` được chọn từ danh sách câu SQL do code viết sẵn; tên và trạng thái từ request không xuất hiện trực tiếp trong text SQL. Nếu schema cho phép trường lạ, cần từ chối hoặc bỏ qua theo quy tắc rõ ràng ở tầng validation trước khi gọi builder.

Đối với điều kiện phức tạp, query builder có kiểu mạnh hoặc DSL đã giới hạn sẽ dễ bảo trì hơn việc ghép chuỗi. Một API nhận cả một đoạn `whereSql` từ người dùng có mô hình quyền hạn khác và **không tự an toàn vì một số giá trị còn lại được bind**.

## 13. Named parameter trong các thao tác INSERT, UPDATE, DELETE

Parameterization phải bao phủ cả các câu lệnh ghi dữ liệu. Ví dụ với Python sqlite3:

~~~python
conn.execute(
    """
    INSERT INTO user_notes (tenant_id, author_id, body)
    VALUES (:tenant_id, :author_id, :body)
    """,
    {
        "tenant_id": authenticated_tenant_id,
        "author_id": authenticated_user_id,
        "body": form_data["body"],
    },
)
conn.commit()
~~~

Với câu lệnh UPDATE:

~~~python
conn.execute(
    """
    UPDATE user_notes
    SET body = :body
    WHERE id = :note_id
      AND tenant_id = :tenant_id
      AND author_id = :author_id
    """,
    {
        "body": validated_body,
        "note_id": validated_note_id,
        "tenant_id": authenticated_tenant_id,
        "author_id": authenticated_user_id,
    },
)
conn.commit()
~~~

Bind parameter ngăn dữ liệu thành cú pháp SQL, nhưng **không kiểm tra hộ quyền**. Điều kiện tenant và author trong ví dụ là một phần của kiểm soát phạm vi tài nguyên; trong ứng dụng thực tế còn cần kiểm tra quyền nghiệp vụ, ràng buộc database và giao dịch tùy thao tác. Một câu DELETE được parameterize vẫn có thể xóa nhiều bản ghi nếu lập trình viên quên `WHERE` hoặc dùng sai quyền.

Không lấy `author_id`, `tenant_id` hoặc trạng thái phê duyệt từ các form field ẩn rồi tin rằng vì đã bind nên chúng đáng tin cậy.

## 14. Named parameter và dữ liệu lưu trước: second-order SQL injection

Giả sử ứng dụng lưu tên nhãn bằng named parameters:

~~~python
conn.execute(
    """
    INSERT INTO labels (tenant_id, label)
    VALUES (:tenant_id, :label)
    """,
    {"tenant_id": tenant_id, "label": submitted_label},
)
conn.commit()
~~~

Bản ghi có thể lưu những chuỗi hợp lệ chứa dấu nháy hoặc dấu chấm phẩy. Vào hôm sau, một job khác đọc `label` ra và sử dụng trong truy vấn mới. Nếu job nối label vào SQL, nó mở ra nguy cơ **second-order injection**, mặc dù thao tác lưu ban đầu hoàn toàn parameterized.

~~~python
saved_label = row["label"]

# Sai: dữ liệu từ DB vẫn có thể do người dùng kiểm soát.
unsafe = (
    "SELECT id FROM products WHERE label = '" +
    saved_label + "'"
)

# Đúng: tham số hóa ở lần sử dụng mới.
rows = conn.execute(
    """
    SELECT id FROM products
    WHERE tenant_id = :tenant_id AND label = :label
    """,
    {"tenant_id": job_tenant_id, "label": saved_label},
).fetchall()
~~~

**Database không tự biến mọi giá trị thành dữ liệu đáng tin để dựng lệnh SQL.** Mỗi khi một trường được đưa vào truy vấn mới, nó phải tiếp tục được truyền như giá trị hoặc chọn cú pháp từ allowlist.

## 15. Canonicalization: không giải mã rồi tự nối vào SQL

Một chuỗi truy vấn URL như `name=O%27Neil` sau khi parser xử lý sẽ trở thành `O'Neil`. Nếu ứng dụng bind giá trị này, dấu nháy không làm đổi cú pháp SQL. Không nên kiểm tra chuỗi raw có dấu `'` hay không rồi sau đó giải mã và nối kết quả vào SQL.

Tương tự, JSON Unicode escape hoặc dữ liệu được lấy từ CSV có thể tạo ra các ký tự đặc biệt sau bước parse. Quy tắc tốt:

1. Parse/giải mã theo **đúng giao thức** và giới hạn byte, kích thước, độ sâu.
2. Validate kiểu, định dạng và phạm vi nghiệp vụ trên giá trị thực sự sẽ sử dụng.
3. Chọn câu SQL hoặc fragment tĩnh từ mã nguồn; bind dữ liệu theo API của thư viện.
4. Tránh một bước decode hoặc evaluate không được thiết kế ở phía sau validation.

Tham số hóa và canonicalization giải quyết hai lớp khác nhau: canonicalization giúp các tầng hiểu cùng một biểu diễn; binding giữ giá trị không trở thành cú pháp của SQL parser.

## 16. Named parameter không thay thế các lớp bảo mật khác

| Vấn đề | Vì sao named parameter chưa đủ | Biện pháp bổ sung |
|---|---|---|
| ID của tenant khác | ID đúng kiểu vẫn có thể chỉ tới dữ liệu không được phép | Authorization, lọc tenant ở backend |
| Tên cột hoặc bảng động | Placeholder đại diện cho giá trị, không phải identifier | Allowlist, API query builder |
| `LIKE` wildcard | Wildcard thay đổi ý nghĩa pattern | Escape `%`, `_` khi cần tìm literal |
| Kiểu dữ liệu sai | Driver có thể chuyển kiểu, nhưng không hiểu nghiệp vụ | Schema validation, type binding |
| Câu lệnh quá tốn tài nguyên | Query hợp lệ vẫn có thể chậm | Giới hạn array, kết quả, timeout, pagination |
| Dữ liệu được render HTML | SQL binding không kiểm soát HTML parser | Output encoding, `textContent`, sanitizer khi phù hợp |
| Query NoSQL | MongoDB dùng cấu trúc query khác SQL | Validate schema, chỉ tạo toán tử do server cho phép |
| Shell command | SQL binding không chi phối shell | Executable cố định và argument array, `shell: false` |
| LDAP/XPath | Mỗi ngữ pháp có cú pháp và API binding khác nhau | LDAP filter escaping/builder, XPath variable binding |
| Template injection | Giá trị bị biên dịch thành template source | Template cố định, nội dung là biến dữ liệu |
| Prompt injection | Nội dung RAG/form có thể chứa chỉ dẫn trái quyền | Tách dữ liệu khỏi chỉ dẫn, kiểm tra quyền công cụ tại backend |

Nguyên tắc chung của module là **dữ liệu không tin cậy không được thăng cấp thành cú pháp hoặc thẩm quyền**. Named parameter là cách triển khai rất hiệu quả trong SQL; các sink khác đòi hỏi cơ chế bảo vệ riêng theo ngữ cảnh.

## 17. Những sai lầm thường gặp với named parameters

### Sai lầm 1: tự nội suy placeholder bằng `replace`

~~~python
# Sai: đây không phải parameter binding của driver.
sql = "SELECT id FROM users WHERE username = :username"
sql = sql.replace(":username", request_data["username"])
cursor.execute(sql)
~~~

Ngoài nguy cơ injection, thay chuỗi đơn giản còn có thể xử lý sai các literal, comment, tên tham số có chung tiền tố hoặc ký tự escape. Hãy để driver/ORM quyết định binding.

### Sai lầm 2: cho phép request quyết định tên tham số lẫn fragment SQL

Một mapping từ request có key tùy ý không nên trở thành cấu trúc `WHERE` hoặc danh sách cột tự động. Ví dụ việc nhận `{"column": "role", "operator": "=", "value": "admin"}` không an toàn chỉ vì `value` có thể được bind. Tên cột và operator cần mapping sang tập lựa chọn được server cấp quyền.

### Sai lầm 3: nghĩ rằng có một `:name` thì cả truy vấn đã an toàn

~~~python
# Sai: chỉ :tenant_id được bind, còn order_by vẫn bị chèn.
query = (
    "SELECT id FROM users WHERE tenant_id = :tenant_id "
    "ORDER BY " + request_data["orderBy"]
)
~~~

Hãy lần theo **mọi phép nội suy và mọi điểm query được tạo**, không dừng ở sự xuất hiện của placeholder.

### Sai lầm 4: bỏ qua sự khác nhau của các thư viện

Không thể sao chép cơ học SQL có `:name` từ SQLAlchemy sang `pg` của Node.js hoặc JDBC thuần và kỳ vọng API khác tự hiểu. Kiểm tra cú pháp placeholder, loại đối tượng tham số, xử lý `NULL`, collection, conversion và tên bind theo tài liệu của thư viện thật.

### Sai lầm 5: log nguyên dữ liệu bind

Ghi SQL text và các tham số chứa email, địa chỉ, token hoặc dữ liệu cá nhân vào log có thể làm lộ thông tin. Ưu tiên structured logging, thông tin kiểu tham số, số lượng tham số và correlation ID đã kiểm soát. Nếu công cụ quan sát hiển thị câu SQL sau khi ghép giá trị để debug, không thể dùng riêng chuỗi log đó để kết luận ứng dụng đã thực hiện nối chuỗi không an toàn.

### Sai lầm 6: tái sử dụng object chưa validate

`params = request.json` không tự bảo đảm mapping chỉ chứa giá trị hợp lệ hoặc đúng quyền. Hãy validate schema, dựng mapping mới, lấy tenant/user ID từ ngữ cảnh xác thực và giới hạn field cho phép. Tránh mass assignment vào entity và truy vấn phụ thuộc vào các key lạ.

## 18. Kiểm thử named parameter đúng cách

Cần xác nhận cả **cấu trúc câu SQL**, **giá trị bind**, **kết quả truy vấn**, **phạm vi truy cập** và **hành vi khi dữ liệu đã được lưu rồi sử dụng lại**.

| Kịch bản | Giá trị hoặc cách thử | Kết quả mong đợi |
|---|---|---|
| Tên có dấu nháy đơn | `O'Neil` | Truy vấn thành công và so khớp đúng giá trị |
| Chuỗi trông giống cú pháp SQL | `x' OR '1'='1` dưới dạng giá trị tìm kiếm | Xử lý nguyên chuỗi như dữ liệu, không thay đổi điều kiện `WHERE` |
| Tên tham số khác nhau | `tenant_id`, `username` | Binding đúng key; không đảo nhầm giá trị |
| Thiếu tham số | Không truyền `username` | Driver/library báo lỗi binding, không tạo query mới với giá trị tùy ý |
| Cùng placeholder nhiều lần | `:term` trong hai điều kiện | Cả hai điều kiện nhận đúng một giá trị đã bind |
| Sort field không hợp lệ | `sortBy` ngoài allowlist | Từ chối thay vì đưa chuỗi vào `ORDER BY` |
| Wildcard `LIKE` | `%` hoặc `_` | Kết quả đúng chính sách tìm literal/pattern |
| Danh sách ID | Array rỗng, quá dài, sai kiểu | Từ chối hoặc xử lý theo hợp đồng; không tự ghép chuỗi phần tử |
| `NULL` | Giá trị `None`/null | Điều kiện SQL dùng `IS NULL` hoặc cơ chế phù hợp |
| Dữ liệu tenant khác | ID tồn tại nhưng không thuộc tenant | Không trả dữ liệu ngoài quyền |
| Second-order | Dữ liệu đã lưu chứa dấu nháy/ký tự SQL | Job sau vẫn bind khi truy vấn |
| Dữ liệu sau URL parse | `O%27Neil` | Sử dụng giá trị đã parse và bind, không decode lặp |
| ORM raw query | Truy vấn bằng API raw của ORM | Xác minh API vẫn bind giá trị và không nhận SQL fragment tùy ý |

### Ví dụ kiểm thử tích hợp an toàn bằng sqlite3

Ví dụ dưới dùng database **trong bộ nhớ** để minh họa kết quả của named binding; không kết nối tới hệ thống thật:

~~~python
import sqlite3
import unittest


class NamedParameterTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.execute(
            "CREATE TABLE users (id INTEGER, tenant_id INTEGER, username TEXT)"
        )
        self.conn.executemany(
            "INSERT INTO users (id, tenant_id, username) VALUES (?, ?, ?)",
            [
                (1, 42, "O'Neil"),
                (2, 42, "alice"),
                (3, 99, "alice"),
            ],
        )

    def tearDown(self):
        self.conn.close()

    def search(self, tenant_id, username):
        return self.conn.execute(
            """
            SELECT id FROM users
            WHERE tenant_id = :tenant_id AND username = :username
            """,
            {"tenant_id": tenant_id, "username": username},
        ).fetchall()

    def test_apostrophe_is_data(self):
        self.assertEqual(self.search(42, "O'Neil"), [(1,)])

    def test_sql_looking_input_is_data(self):
        self.assertEqual(self.search(42, "x' OR '1'='1"), [])

    def test_tenant_isolation(self):
        self.assertEqual(self.search(42, "alice"), [(2,)])
        self.assertEqual(self.search(99, "alice"), [(3,)])

    def test_missing_bind_is_error(self):
        with self.assertRaises(sqlite3.ProgrammingError):
            self.conn.execute(
                "SELECT id FROM users WHERE username = :username",
                {},
            )


if __name__ == "__main__":
    unittest.main()
~~~

Các test này cho thấy giá trị được xử lý như dữ liệu và điều kiện tenant được giữ trong truy vấn. Chúng **không tự chứng minh toàn bộ ứng dụng có authorization đúng**: trong API thật, `tenant_id` phải được lấy từ phiên đã xác thực; input từ client không được tự quyết định tenant. Cần chạy thêm kiểm thử tích hợp theo đường request, ORM/driver, quyền truy cập và luồng job.

### Kiểm thử có ý nghĩa với query động

Với danh sách nhiều filter, hãy so sánh text SQL sau khi builder tạo ra với mẫu mong đợi và kiểm tra mapping bind. Khi thêm hoặc bỏ filter, câu SQL chỉ thay đổi ở những nhánh được định nghĩa, còn giá trị `O'Neil` hoặc chuỗi bất thường phải xuất hiện **trong mapping**, không xuất hiện do nội suy trực tiếp trong SQL text.

## 19. Checklist khi review code

1. Mọi giá trị có nguồn gốc từ form/API, file, database, queue hoặc dịch vụ đối tác có được truyền qua binding API của driver không?
2. Cú pháp named parameter đang dùng có đúng với **thư viện và phiên bản** của dự án không?
3. Có hàm tự viết để `replace`, `format` hoặc nội suy tham số vào SQL text không?
4. Có tên cột, tên bảng, toán tử, `ORDER BY`, `JOIN` hoặc SQL fragment nào được nhận trực tiếp từ client không?
5. Tất cả dynamic identifiers có đi qua allowlist và kiểm tra quyền không?
6. Mapping tham số có được dựng từ dữ liệu đã validate và ngữ cảnh xác thực không?
7. Trường bị lặp tên, tham số thiếu, `NULL`, danh sách `IN` và wildcard `LIKE` có cách xử lý được xác định không?
8. Những đường raw query trong ORM có dùng API hỗ trợ bind đúng cách không?
9. Các câu `INSERT`, `UPDATE`, `DELETE` và background jobs có dùng parameterization như các câu `SELECT` không?
10. Có giới hạn phạm vi tenant, quyền thao tác, kích thước input, timeout và số lượng kết quả không?
11. Log và lỗi có tránh làm lộ bí mật, raw SQL và toàn bộ giá trị bind không?
12. Có test dùng dữ liệu chứa dấu nháy, mã hóa khác nhau và dữ liệu được lưu trước rồi dùng lại không?

## 20. Bài tập tình huống

Một hệ thống đặt phòng cho phép nhân viên tìm đơn bằng ba trường:

~~~json
{
  "search": {
    "guestName": "O'Neil",
    "status": "confirmed"
  },
  "sort": {
    "field": "newest",
    "direction": "desc"
  }
}
~~~

API có yêu cầu chỉ trả về đơn thuộc `tenantId` của phiên đã xác thực. Hãy triển khai theo các bước:

1. **Schema:** `search.guestName` là string tối đa 100 ký tự, `search.status` thuộc enum, `sort.field` và `sort.direction` thuộc các lựa chọn đã công bố.
2. **Cấu trúc truy vấn:** dùng named parameters `:tenant_id`, `:guest_name` và `:status` trong các điều kiện giá trị.
3. **ORDER BY:** dùng mapping tĩnh `newest → created_at`, `guest → guest_name`; chiều `asc/desc` ánh xạ thành `ASC/DESC`.
4. **Quyền hạn:** lấy tenant ID từ phiên/backend, không lấy từ JSON hoặc hidden input.
5. **Thực thi:** dùng driver/ORM hỗ trợ named binding; không tự thay giá trị vào SQL text.
6. **Kiểm thử:** tên có dấu nháy đơn, giá trị `sort.field` ngoài danh sách, trường `status` sai kiểu, tài nguyên thuộc tenant khác, và bản ghi được lưu rồi truy vấn lại bởi job báo cáo.

Một truy vấn cấu trúc cố định có thể là:

~~~sql
SELECT id, guest_name, status
FROM reservations
WHERE tenant_id = :tenant_id
  AND guest_name = :guest_name
  AND status = :status
-- Mệnh đề ORDER BY được nối từ các hằng số trong allowlist của server.
~~~

Hãy mô tả rõ thư viện đang dùng sẽ nhận **mapping tham số** bằng API nào, và điều kiện gì khiến một trường không còn là dữ liệu bind được mà phải qua allowlist cú pháp.

## 21. Câu hỏi tự kiểm tra

1. Named parameter khác positional parameter ở điểm nào? Khả năng phòng SQL injection có khác về bản chất không?
2. Vì sao `:username` được viết trong chuỗi SQL chưa đủ chứng minh ứng dụng đang bind?
3. Trong Python `sqlite3`, cần truyền dữ liệu theo cách nào để `:username` thực sự có hiệu lực?
4. Khi một named parameter được dùng hai lần trong cùng câu SQL, cần lưu ý gì về thư viện và mapping?
5. Vì sao `ORDER BY :column` không phải cách chọn tên cột an toàn?
6. Khi nào có thể dùng f-string trong quá trình tạo SQL mà vẫn kiểm soát được ranh giới cú pháp?
7. Bind pattern cho `LIKE` có tự làm các ký tự `%` và `_` trở thành literal không?
8. Có thể truyền một Python list vào `:ids` trong mọi thư viện để biểu diễn `IN` không? Vì sao?
9. Với `NULL`, tại sao `column = :value` có thể không cho kết quả mong muốn?
10. Tại sao `tenant_id` được bind vẫn cần xuất phát từ ngữ cảnh đã xác thực?
11. Lưu tên người dùng bằng named parameters có ngăn được SQL injection trong job đọc lại sau này không?
12. Những kiểu injection nào nằm ngoài phạm vi bảo vệ của SQL named parameters?

## Kết luận

**Named parameter** là cách viết dễ đọc và dễ bảo trì của **parameterized SQL**, khi placeholder có tên được ràng buộc với giá trị qua driver/ORM/query library. Đúng API binding giúp dữ liệu từ form, API, database hoặc job không bị SQL parser diễn giải thành cú pháp. Tuy nhiên, tên bảng, tên cột, toán tử và các đoạn SQL động phải do mã nguồn đáng tin cậy lựa chọn; `LIKE`, `IN`, `NULL`, kiểu dữ liệu và quyền truy cập còn cần các quy tắc riêng. Hãy kiểm tra thư viện thực tế, dùng schema validation, bind tất cả giá trị có nguồn không tin cậy và kiểm thử cả lần lưu lẫn lần đọc sử dụng lại.
