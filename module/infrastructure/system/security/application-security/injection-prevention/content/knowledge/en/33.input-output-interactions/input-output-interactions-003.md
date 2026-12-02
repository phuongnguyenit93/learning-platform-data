# Sanitization không thay parameterization: Giữ dữ liệu tách khỏi cú pháp từ input đến output

## 1. Tại sao “đã làm sạch” không đồng nghĩa “không thể injection”?

Một ứng dụng nhận tên khách hàng, xóa dấu nháy, dấu chấm phẩy hoặc từ khóa đáng ngờ rồi ghép chuỗi kết quả thành SQL:

```python
# KHÔNG NÊN: input vẫn được ghép thành SQL source.
def unsafe_search(conn, raw_name):
    cleaned = raw_name.replace("'", "").replace(";", "")
    sql = (
        "SELECT id FROM customers WHERE display_name = '"
        + cleaned + "'"
    )
    return conn.execute(sql).fetchall()
```

Lập luận “đã sanitize nên an toàn” bỏ qua ranh giới quan trọng: **giá trị do người dùng điều khiển vẫn nằm trong chuỗi cú pháp của câu lệnh**. Một bộ lọc ký tự không chứng minh nó bao phủ mọi SQL dialect, vị trí cú pháp, encoding, normalization hoặc thay đổi trong tương lai.

**Parameterization** làm điều khác: cấu trúc câu lệnh do chương trình quyết định, còn giá trị được đưa qua API bind parameters của driver/database.

```python
# NÊN: ví dụ SQLite với ? placeholder.
def safe_search(conn, name):
    return conn.execute(
        "SELECT id FROM customers WHERE display_name = ?",
        (name,),
    ).fetchall()
```

Ở đây `?` là placeholder mà driver xử lý, **không phải chỗ để ứng dụng tự nối chuỗi**. Một tên hợp lệ như `O'Connor` vẫn được giữ nguyên dữ liệu và không làm dấu `'` trở thành SQL delimiter.

**Thông điệp cốt lõi:** *Sanitization có thể hữu ích để chuẩn hóa hoặc loại bỏ nội dung không được phép trong một domain cụ thể; nó không thay parameterization ở những query/lệnh có khả năng tách dữ liệu khỏi cú pháp.*

Bài thuộc chương **Input và output relationship** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Phạm vi module là những lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này kết nối các nội dung ấy thành **một mô hình luồng dữ liệu nhiều trust boundaries**.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt input validation, canonicalization, sanitization, parameterization và output encoding.
2. Giải thích vì sao blacklist ký tự hoặc SQL keywords không thay prepared statements.
3. Viết SQL với driver bind parameters trong Python, Node.js, Java, .NET và Go.
4. Xử lý dynamic identifiers, sort, `IN` và `LIKE` mà không đưa raw input vào SQL structure.
5. Giữ NoSQL operators/field selectors trong code, không biến arbitrary JSON object thành query syntax.
6. Phân biệt SQL parameters với OS argv, XPath variables, GraphQL variables và template data binding.
7. Chọn HTML/XML/URL output encoding ở **đúng sink**, hiểu vị trí hợp lý của HTML sanitization.
8. Nhận diện second-order injection, double decoding và canonicalization mismatch.
9. Kết hợp binding với authorization, least privilege và resource limits.
10. Thiết kế test chứng minh **cấu trúc câu lệnh không đổi theo input**, không chỉ “lọc được ký tự xấu”.

## 2. Năm thao tác có mục tiêu khác nhau

| Thao tác | Trả lời câu hỏi | Ví dụ | Không bảo đảm |
| --- | --- | --- | --- |
| **Validation** | Dữ liệu có hợp schema/nghiệp vụ? | UUID, range số lượng, enum status | Safe SQL/HTML trong mọi context |
| **Normalization** | Có biểu diễn chuẩn theo hợp đồng? | Unicode NFC, chuẩn hóa ngày giờ | Không xảy ra injection sau một lần decode khác |
| **Sanitization** | Những phần nội dung nào được giữ/loại? | HTML rich text sanitizer theo allowlist | SQL được bind |
| **Parameterization** | Giá trị có tách khỏi cú pháp ngôn ngữ? | `WHERE id = ?` và bound value | Đúng quyền, query không quá đắt |
| **Output encoding** | Data được biểu diễn an toàn ở output context nào? | DOM `textContent`, XML attribute writer | Dữ liệu an toàn khi đưa vào parser khác |

Tên hàm `clean`, `sanitize`, `escape` hay `safe` không tự nêu **context**. Người review cần hỏi: **“An toàn cho parser nào, ở vị trí cú pháp nào, với representation và hợp đồng nào?”**

### 2.1. Validation thường nên reject thay vì tự sửa

Một mã `"A-B"` và `"AB"` có thể là hai tài nguyên khác nhau. Xóa dấu `-` khiến chúng thành một mã, làm sai identity/authorization. Nếu hợp đồng yêu cầu ASCII ID chỉ có ký tự nhất định, hãy reject giá trị ngoài grammar thay vì âm thầm lọc.

### 2.2. Normalization không phải injection defense tổng quát

Unicode normalization có thể giúp xử lý dữ liệu theo cùng representation. Nhưng NFC không biến một SQL string được nối thành prepared statement. Một bước decode/normalize **sau validation** có thể đổi ý nghĩa giá trị trước khi nó tới URL/path/query parser.

### 2.3. Sanitization có mục đích hợp lệ

Một ứng dụng cho phép **rich HTML** có thể dùng HTML sanitizer có policy allowlist tags/attributes/protocols. Đây là việc kiểm soát một tập markup được phép, khác với việc biến HTML thành SQL literal an toàn.

### 2.4. Output encoding diễn ra ở sink

Lưu logical data trong model/database. Khi ra HTML, XML, URL hoặc JavaScript, encode/serialize ở **ngữ cảnh đầu ra**. Không tạo một cột `already_safe` và tin nó trong mọi sink.

## 3. Trust boundary: data trở thành syntax ở đâu?

```mermaid
flowchart TD
    A["HTTP / file / queue / DB: untrusted data"] --> B["Protocol decode + validate"]
    B --> C["Typed domain values"]
    C --> D{"Sink?"}
    D -->|"SQL"| E["Fixed SQL + bind parameters"]
    D -->|"NoSQL"| F["Typed filter; operators from code"]
    D -->|"Process"| G["Trusted executable + argv"]
    D -->|"XPath"| H["Fixed XPath + variables"]
    D -->|"HTML/XML"| I["DOM/writer + output encoding"]
    E --> J["Authorization + least privilege + cost limits"]
    F --> J
    G --> J
    H --> J
    I --> J
    K["Không ghép user data vào cú pháp"] --- E
```

Ở mỗi bước phải xác định:
- **Nguồn:** người dùng, DB, partner, AI output, worker?
- **Representation:** bytes, JSON, Unicode, object, encoded fragment?
- **Parser:** SQL, shell, XPath, template, HTML, URL, XML, AI tool?
- **Ai kiểm soát grammar:** developer hay client?
- **Binding API:** giữ values ngoài query source được không?
- **Authorization:** principal có quyền thực hiện action trên resource không?
- **Availability:** request có thể tiêu thụ bao nhiêu CPU/RAM/network?

**Một giá trị qua validation vẫn chưa trở thành “trusted SQL fragment”.**

## 4. Vì sao blacklist dấu nháy, dấu chấm phẩy hoặc SQL keywords không đủ?

Một helper:

```python
def weak_sanitize(value):
    return (
        value.replace("'", "")
             .replace('"', "")
             .replace(";", "")
             .replace("--", "")
    )
```

không tạo cơ sở bảo mật vững chắc:
- SQL có nhiều dialect, literal/identifier rules.
- Injection không nhất thiết cần dấu `;` hoặc stacked statements.
- Một biến có thể nằm trong **numeric, LIKE, ORDER BY, identifier hoặc expression context**.
- Escape ở parser này không dùng được ở parser khác.
- Backend có thể decode/canonicalize lại.
- Filter làm mất dữ liệu hợp lệ như `O'Connor`.
- Một câu SQL mới có thể dùng value ở context chưa được dự tính.
- Từ khóa bị chặn có thể là nội dung hợp pháp của một search box.

### 4.1. Filter quote vô nghĩa cho numeric expression

```javascript
// KHÔNG NÊN: input raw thành SQL expression syntax.
const sql =
  "SELECT id FROM invoices WHERE amount > " + rawAmount;
```

Không có dấu quote bao quanh input; xóa dấu quote không giải quyết gì. Phải parse amount theo domain (integer/decimal, range, precision) **và bind như giá trị**.

### 4.2. Đừng chọn blacklist keywords làm thiết kế chính

Một regex chặn `SELECT`, `UNION` hoặc `DROP` có thể bỏ qua các đường biểu diễn khác, gây false positives, và không bảo vệ NoSQL/XPath/command injection. Nếu API không cần cho phép user viết query language, **đừng cho user điều khiển query source**.

## 5. Parameterized SQL thực sự đảm bảo điều gì?

Mô hình:

```text
Trusted SQL source:
    SELECT id, email FROM users WHERE email = ?

Untrusted value:
    "person@example.com"

Driver/database:
    evaluate parameter 1 as DATA, not SQL source
```

Driver có thể thực hiện binding bằng prepared statements phía server, wire-protocol parameter transfer hoặc cơ chế an toàn được API đảm bảo. **Đừng tự dùng `replace("?", value)` hoặc interpolation rồi gọi đó là prepared query.**

### 5.1. Binding áp dụng cho values, không phải mọi SQL syntax

Không thể dùng một value parameter để thay tên bảng/cột, keyword hoặc arbitrary SQL predicate trong hầu hết APIs. Ví dụ:

```sql
-- Không coi ? như tên cột ORDER BY tùy ý.
SELECT id FROM products ORDER BY ?;
```

Với dynamic sort, dùng **allowlist** map business option sang trusted identifier và direction, hoặc typed SQL AST builder. Giá trị trong `WHERE` vẫn phải bind.

### 5.2. Prepared không thay authorization

```sql
SELECT id, secret
FROM api_keys
WHERE owner_id = ?;
```

Nếu client cung cấp ID người khác và service không kiểm tra quyền, query có thể hoàn toàn parameterized mà vẫn là **BOLA/IDOR**. Owner/tenant cần đến từ principal đáng tin và resource policy.

### 5.3. Prepared không phải query cost limiter

Một bound `LIKE` pattern quá rộng hoặc một filter hợp cú pháp nhưng gây full-table scan vẫn có thể tạo DoS. Cần statement timeouts, result limits, indexes, pagination và quotas.

## 6. Python SQLite: so sánh sai và đúng

Tạo bảng minh họa:

```sql
CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL,
    tenant_id TEXT NOT NULL
);
```

**Không an toàn:**

```python
def search_unsafe(conn, name):
    sql = (
        "SELECT id FROM customers WHERE display_name = '"
        + name + "'"
    )
    return conn.execute(sql).fetchall()
```

**An toàn hơn:**

```python
def search(conn, name: str, verified_tenant_id: str):
    if type(name) is not str or len(name) > 120:
        raise ValueError("Invalid display name")

    return conn.execute(
        """
        SELECT id, display_name
        FROM customers
        WHERE display_name = ? AND tenant_id = ?
        """,
        (name, verified_tenant_id),
    ).fetchall()
```

`verified_tenant_id` ở đây phải đến từ authenticated server context, **không phải một tùy chọn arbitrary do client tự đặt**. Truy vấn được bind vẫn cần authorization.

### 6.1. Dữ liệu có dấu nháy phải được giữ nguyên

Tên `O'Connor` là một giá trị bình thường. Parameterized query giữ nguyên nó, còn blacklist dấu `'` sẽ biến thành `OConnor` và phá semantics. Hãy coi các dấu câu trong dữ liệu là **data**, không phải thứ cần xóa chỉ để DB query chạy.

### 6.2. Đừng tự viết hàm `quoteSql`

Một hàm escape SQL literals có thể đúng trong một số dialects/contexts, nhưng càng nhiều code tự lo quote thì càng phụ thuộc vào parser details. Bind parameter giải quyết ranh giới này đúng hơn. Trường hợp đặc biệt như trusted migration/DDL buộc tạo SQL text cần API identifier/literal quote của driver và review riêng.

## 7. PostgreSQL/psycopg: `%s` là driver placeholder

```python
from uuid import UUID

def get_document(conn, raw_id, principal):
    document_id = UUID(raw_id)

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, title
            FROM documents
            WHERE id = %s AND tenant_id = %s
            """,
            (document_id, principal.verified_tenant_id),
        )
        return cur.fetchone()
```

Trong psycopg, `%s` ở `cur.execute(sql, params)` do driver xử lý; nó **không phải Python string interpolation**.

```python
# KHÔNG NÊN:
sql = "SELECT id FROM documents WHERE id = '%s'" % raw_id

# KHÔNG NÊN:
sql = f"SELECT id FROM documents WHERE id = '{raw_id}'"

# NÊN:
cur.execute(
    "SELECT id FROM documents WHERE id = %s",
    (document_id,),
)
```

### 7.1. Dynamic identifier với `psycopg.sql`

```python
from psycopg import sql

SORT_KEYS = {
    "created": "created_at",
    "title": "title",
}

SORT_DIRECTIONS = {
    "asc": sql.SQL("ASC"),
    "desc": sql.SQL("DESC"),
}

def list_documents(cur, tenant_id, sort_key, direction):
    column = SORT_KEYS.get(sort_key)
    order = SORT_DIRECTIONS.get(direction)

    if column is None or order is None:
        raise ValueError("Unsupported sort option")

    query = sql.SQL("""
        SELECT id, title
        FROM documents
        WHERE tenant_id = %s
        ORDER BY {} {}
    """).format(sql.Identifier(column), order)

    cur.execute(query, (tenant_id,))
    return cur.fetchall()
```

`sql.Identifier` dùng để compose **identifier**, không phải bind value. `sql.SQL("ASC")`/`sql.SQL("DESC")` là trusted source literals; không chuyển raw user input vào `sql.SQL(...)`. Hợp đồng business chỉ cho những options trong map.

## 8. Node.js/pg: tách query text và values

```javascript
async function getOrder(pool, principal, rawId) {
  if (typeof rawId !== "string" || rawId.length > 80) {
    throw new TypeError("Invalid order ID");
  }

  const result = await pool.query({
    text: "SELECT id, status FROM orders " +
          "WHERE id = $1 AND tenant_id = $2",
    values: [rawId, principal.verifiedTenantId],
  });

  return result.rows[0] ?? null;
}
```

`$1`/`$2` là PostgreSQL placeholders do `pg` hỗ trợ. Thay bằng cách nối chuỗi như dưới đây là anti-pattern:

```javascript
// KHÔNG NÊN:
const text =
  "SELECT id FROM orders WHERE id = '" + rawId + "'";
await pool.query(text);
```

**Chú ý:** Plain JavaScript template literals có nội suy không tự động tạo SQL parameter binding. Một số tagged-template libraries có hỗ trợ binding an toàn, nhưng phải kiểm tra contract của library và tránh raw/unsafe fragments.

## 9. Java JDBC: `PreparedStatement`

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

public final class CustomerRepository {
    public static void lookup(
        Connection connection,
        String tenantId,
        String email
    ) throws Exception {
        String sql = """
            SELECT id, email
            FROM customers
            WHERE tenant_id = ? AND email = ?
            """;

        try (PreparedStatement ps =
                 connection.prepareStatement(sql)) {
            ps.setString(1, tenantId);
            ps.setString(2, email);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    String id = rs.getString("id");
                    String storedEmail = rs.getString("email");
                    // Tạo DTO với các trường đã duyệt.
                }
            }
        }
    }
}
```

Không thay `?` bằng `String.replace`, `String.format` hay nối chuỗi thủ công.

### 9.1. HQL/JPQL cũng có syntax injection

```java
// KHÔNG NÊN: HQL được tạo bằng user string.
String hql =
    "from Customer c where c.email = '" + email + "'";
```

Dùng named parameters:

```java
var query = entityManager.createQuery(
    "select c from Customer c where c.email = :email",
    Customer.class
);
query.setParameter("email", email);
```

ORM/criteria APIs có thể sinh binding đúng cách, nhưng raw SQL/HQL helpers hoặc dynamic fragments vẫn phải review. “Dùng ORM” không thay cho bằng chứng value/structure separation.

## 10. C#/.NET: typed SQL parameters

```csharp
using System.Data;
using Microsoft.Data.SqlClient;

public static async Task<string?> GetStatus(
    SqlConnection connection,
    string orderId,
    string trustedTenantId)
{
    const string sql = """
        SELECT status
        FROM dbo.Orders
        WHERE id = @orderId AND tenant_id = @tenantId
        """;

    await using var command = new SqlCommand(sql, connection);

    command.Parameters.Add("@orderId", SqlDbType.VarChar, 80)
        .Value = orderId;
    command.Parameters.Add("@tenantId", SqlDbType.VarChar, 80)
        .Value = trustedTenantId;

    object? result = await command.ExecuteScalarAsync();
    return result as string;
}
```

Khai báo type/length của parameters theo schema thật giúp tránh implicit conversions và hiệu năng kém; vẫn cần policy về principal/tenant.

## 11. Go `database/sql`: parameter values và cancellation

```go
package orders

import (
    "context"
    "database/sql"
)

type Order struct {
    ID     string
    Status string
}

func GetOrder(
    ctx context.Context,
    db *sql.DB,
    id string,
    tenantID string,
) (*Order, error) {
    const query = `
        SELECT id, status
        FROM orders
        WHERE id = ? AND tenant_id = ?
    `

    var item Order
    err := db.QueryRowContext(
        ctx, query, id, tenantID,
    ).Scan(&item.ID, &item.Status)

    if err != nil {
        return nil, err
    }
    return &item, nil
}
```

`?` phù hợp với một số SQLite/MySQL drivers; PostgreSQL drivers thường dùng `$1`/`$2`. Phải khớp placeholder với driver. `context.Context` hỗ trợ timeout/cancellation khi driver triển khai, nhưng không thay DB-side resource limits.

## 12. Dynamic SQL structure: không thể bind tên cột thì làm gì?

Những thành phần thường không bind như values:
- Tên bảng/cột/schema.
- SQL operators và sort direction.
- JOIN structure.
- Projection fields.
- Một predicate SQL nguyên vẹn.
- Một số DDL statements.

Không nên dùng hàm “sanitize identifier” để user chọn những tên bất kỳ trông hợp lệ về cú pháp. Cần **business allowlist**:

```javascript
const SORTS = new Map([
  ["created", "created_at"],
  ["total", "total_amount"],
]);
const DIRECTIONS = new Map([
  ["asc", "ASC"],
  ["desc", "DESC"],
]);

function sortFragment(sort, direction) {
  const col = SORTS.get(sort);
  const dir = DIRECTIONS.get(direction);

  if (!col || !dir) {
    throw new TypeError("Unsupported sort option");
  }

  // Cả col và dir đều là trusted code literals.
  return "ORDER BY " + col + " " + dir;
}
```

Giữ `WHERE` values ở dạng bound parameters, và dùng identifier composer nếu thư viện hỗ trợ. Map có thể phản ánh các choices của business UI; chúng không phải raw database object names do client tùy ý truyền.

### 12.1. Dynamic `IN` lists

Một list gồm ba ID có thể cần ba placeholders hoặc **array binding** nếu DB hỗ trợ. Ví dụ PostgreSQL:

```python
cur.execute(
    "SELECT id FROM orders WHERE id = ANY(%s)",
    (allowed_ids,),
)
```

`allowed_ids` cần giới hạn kiểu, số phần tử, quyền trên từng resource. Chuỗi `"1,2,3"` trong một placeholder là **một giá trị**, không tự trở thành SQL list. Không dùng `",".join(ids)` để ghép IDs thành syntax.

## 13. `LIKE`: khác biệt giữa SQL syntax injection và wildcard semantics

Bound parameter ngăn input trở thành SQL grammar:

```sql
SELECT id, name FROM products WHERE name LIKE ?;
```

Nhưng `%` và `_` có semantics **wildcard của LIKE**. Nếu app cần tìm literal substring, người dùng nhập `%` có thể làm kết quả rộng hơn mong đợi dù query an toàn trước SQL syntax injection.

Ví dụ với SQLite, vừa escape LIKE pattern, vừa bind value:

```python
def escape_like_literal(term: str) -> str:
    return (
        term.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
    )

def find_literal(conn, term: str):
    if type(term) is not str or len(term) > 100:
        raise ValueError("Invalid search term")

    pattern = "%" + escape_like_literal(term) + "%"

    return conn.execute(
        """
        SELECT id, name
        FROM products
        WHERE name LIKE ? ESCAPE '\\'
        LIMIT 100
        """,
        (pattern,),
    ).fetchall()
```

Ở đây hai lớp khác nhau:
1. `?` bind SQL value.
2. Escape `%`/`_`/escape char để người dùng không điều khiển **LIKE pattern syntax** ngoài ý định.

Semantics của `LIKE`/`ESCAPE`/collation phụ thuộc DB; áp dụng đúng driver/dialect. Nếu business thật sự cho phép wildcard search, hãy định nghĩa grammar và query budget, không buộc phải escape wildcard như literal.

## 14. Stored procedures: bound outer call vẫn có thể có dynamic SQL lỗi

Một API gọi một stored procedure bằng parameters chưa đủ nếu bên trong procedure nối user input thành SQL source.

```text
Application: CALL search_orders(:term)  [bound]
    -> stored procedure
    -> dynamic SQL concatenation          [unsafe]
    -> database parser
```

Khi viết procedure:
- Ưu tiên static SQL với bind parameters.
- Với dynamic SQL, dùng phương thức parameterized execution của engine (ví dụ `sp_executesql` hoặc `EXECUTE ... USING` khi phù hợp).
- Dynamic identifiers qua allowlist/trusted quoting.
- Function/definer owner chỉ có quyền cần thiết.
- Test actual procedure behavior, không chỉ outer call.
- Review schema search path/ownership và permissions.

**Mỗi lần dữ liệu được biến lại thành source text, ranh giới injection xuất hiện lại.**

## 15. NoSQL: JSON object có thể là query syntax

Một ứng dụng nhận một JSON object từ request rồi chuyển nguyên nó vào NoSQL driver:

```javascript
// KHÔNG NÊN: client quyết định toàn bộ filter object.
async function search(req, db) {
  return db.collection("orders")
    .find(req.body.filter)
    .toArray();
}
```

Dù JSON parse thành công, các keys và object structures có thể là **query operators**, không phải data thông thường. Một JSON sanitizer xóa vài ký tự không giới hạn được query capability.

Hướng đúng: user chọn **business values**, còn operator/field selector do code quyết định.

```javascript
async function listOrders(db, principal, request) {
  const allowed = new Set(["NEW", "PAID", "SHIPPED"]);

  if (
    typeof request.status !== "string" ||
    !allowed.has(request.status)
  ) {
    throw new TypeError("Invalid status");
  }

  const filter = {
    tenantId: principal.verifiedTenantId,
    status: { $eq: request.status },
  };

  return db.collection("orders")
    .find(filter, {
      projection: { _id: 0, id: 1, status: 1 },
    })
    .limit(100)
    .toArray();
}
```

`$eq` là operator cố định do server viết. `request.status` chỉ là string value, không được dùng làm raw field name, operator hay nested filter object.

Cần:
- Schema validate JSON types/nesting/keys.
- Không merge request object vào privileged filter.
- Không nhận arbitrary operators như một public contract ngầm.
- Giới hạn query cost, list sizes, timeouts.
- Authorization/tenant scoping độc lập.
- Dùng typed builders nếu framework cung cấp.



## 16. ORM và query builder: giá trị phải được bind đến tầng driver

ORM không tự đảm bảo mọi câu truy vấn đều an toàn. Một ORM thường cung cấp:
- Filter theo field/typed values.
- Criteria/AST query builder.
- Named/positional parameters.
- Raw SQL/HQL/JPQL fragments.
- Dynamic identifier helpers.
- Bulk update/insert operations.

Các APIs ở nhóm đầu có thể an toàn khi dùng đúng. Các helpers nhận **raw query source** vẫn có thể tạo injection nếu developer chèn input.

### 16.1. Review generated SQL và parameter array

Ví dụ pseudocode:

```text
query structure:
    SELECT id FROM products
    WHERE tenant_id = $1 AND category = $2

parameters:
    [trustedTenantId, clientCategory]
```

Một regression test hữu ích kiểm tra:
1. SQL structure không đổi khi input thay đổi.
2. Input xuất hiện trong **parameters**, không trong câu SQL source.
3. Dynamic column/table choices chỉ qua allowlist.
4. Nơi nào library dùng `unsafe/raw/literal` được review riêng.
5. Authorization và tenant restriction không bị bypass.

### 16.2. Mass assignment là lỗi khác

Đưa raw request JSON vào ORM entity có thể khiến client điều khiển `role`, `ownerId` hoặc `isAdmin`. Đây là lỗi **mass assignment**, không tự được sửa bởi SQL parameterization. Dùng dedicated request DTOs, field allowlists và service authorization.

## 17. OS command: argv array tách dữ liệu khỏi shell, nhưng option injection còn tồn tại

Một ứng dụng tạo shell command:

```python
# KHÔNG NÊN: dữ liệu tên file bị nối thành shell source.
import os

def unsafe_hash(path):
    os.system("sha256sum " + path)
```

Một sanitizer xóa `;` hoặc `&` không đủ để bao phủ cú pháp shell, whitespace, quoting, command substitutions hoặc sự khác biệt giữa các shells.

Tốt hơn là **không dùng shell khi không cần**:

```python
import subprocess
from pathlib import Path

def hash_file(path: Path) -> str:
    result = subprocess.run(
        ["/usr/bin/sha256sum", "--", str(path)],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return result.stdout
```

Ở đây:
- Executable path do code quy định.
- `subprocess.run([...], shell=False)` truyền argument vector, không tạo command string cho shell phân tích.
- `"--"` được **nhiều nhưng không phải tất cả** CLI hỗ trợ làm end-of-options marker.
- Filename vẫn cần path-root/ACL checks, không chỉ argv safety.
- Process chạy bằng least privilege và có timeout.
- Không cho client chọn arbitrary executable/options.

**Đây không phải SQL parameterization**, nhưng là một nguyên tắc tương đồng: chọn API giữ dữ liệu ở **argument boundary**, không làm nó trở thành câu lệnh shell.

### 17.1. Argument injection khác shell injection

Khi `shell=False`, một input bắt đầu bằng `-` vẫn có thể bị **chính chương trình được gọi** hiểu là option. Nếu tool không hỗ trợ `--`, phải dùng cấu trúc args/path handling phù hợp tool hoặc tránh CLI đó.

Không thay vấn đề này bằng regex cấm dấu `-` cho mọi tên file; một filename bắt đầu `-` có thể hợp lệ trong domain. Chọn API/protocol an toàn và policy rõ.

## 18. XPath/XQuery: XML escaping không thay variable binding

Một XPath expression được tạo bằng raw interpolation:

```python
# KHÔNG NÊN: user text trở thành XPath literal/source.
expression = "//customer[@name='" + name + "']"
rows = root.xpath(expression)
```

Dùng `xml_escape(name)` ở đây không giải quyết đúng parser: XPath sử dụng **expression grammar**, không phải XML attribute value grammar.

Với `lxml`:

```python
def find_customers(root, name):
    if type(name) is not str or len(name) > 120:
        raise ValueError("Invalid name")

    return root.xpath(
        ".//customer[@name = $wanted]",
        wanted=name,
    )
```

XPath expression do server viết cố định, `wanted` là variable value được binding theo API của processor.

### 18.1. Dynamic XPath selectors

Nếu user được chọn filter field, map các business keys như `"customerId"`/`"name"` sang XPath expressions do developer cố định. Không cho raw untrusted XPath expression dù đầu vào chỉ chứa ký tự “hợp lệ” theo XML grammar.

### 18.2. LDAP và XQuery có grammar riêng

LDAP filter strings có những quy tắc escaping như RFC 4515, còn distinguished names có quy tắc khác. XQuery có external variables trong nhiều processor. Không dùng SQL escape cho LDAP hoặc XML escape cho XQuery. Ưu tiên library APIs có binding, hoặc escaping đúng grammar tại vị trí cần nếu không có binding; giới hạn cấu trúc filter và quyền dữ liệu riêng.

## 19. GraphQL variables tách dữ liệu khỏi GraphQL document source

**Không an toàn:**

```javascript
// KHÔNG NÊN: client term thành một phần GraphQL source.
const query =
  'query { search(term: "' + userTerm + '") { id } }';
```

**Đúng hơn:**

```javascript
const query = `
  query Search($term: String!) {
    search(term: $term) { id }
  }
`;

const variables = { term: userTerm };
const result = await graphqlClient.request(query, variables);
```

Ở đây `query` là document do code quyết định; `userTerm` truyền dưới dạng variable. Nhưng nếu resolver lấy `term` rồi nối vào SQL, SQL injection vẫn xảy ra. **GraphQL variables chỉ bảo vệ GraphQL syntax**, không tự bảo vệ SQL/NoSQL/XPath hoặc authorization.

### 19.1. Custom scalar không thay parameterization

Một `SafeDocumentId` scalar có thể kiểm tra string length/charset/format. Đó là **validation**. Trong resolver vẫn phải dùng DB parameters, tenant ACL và query budgets. Nếu một service khác dùng ID theo context mới, không coi label “Safe” là quyền bỏ qua sink policy.

## 20. Template variable binding khác việc biến input thành template source

Một web template có cú pháp riêng:

```python
# Ý tưởng: template do developer sở hữu, data là variable.
render_template("greeting.html", name=user_name)
```

Trái lại:

```python
# KHÔNG NÊN: user text được thêm thành template SOURCE.
template_source = "Hello " + user_name
render_untrusted_template_source(template_source)
```

Nếu engine biên dịch `template_source`, untrusted text có thể được hiểu là **template syntax**. Đây là một dạng template injection/SSTI.

Cách phòng vệ:
- Template source do developer kiểm soát.
- User data đi qua template variables.
- Không cung cấp arbitrary template/function evaluation.
- Template runtime không nhận secrets/privileged objects không cần thiết.
- Khi tạo HTML, vẫn cần **HTML autoescaping đúng context**.
- Nếu user được phép viết template, phải có sandbox/capability threat model khác; **binding một vài biến không biến untrusted template thành trusted code**.

### 20.1. Output encoding khác template parameterization

Một template có autoescaping HTML giúp data không biến thành HTML markup trong những context được hỗ trợ. Nhưng nếu nội dung được đặt vào **JavaScript source, CSS hoặc URL attribute**, có thể cần API/context policy khác; autoescaping HTML text không phải một giải pháp chung cho mọi vị trí.

## 21. HTML sanitization có vị trí riêng — nhưng không phải SQL protection

Giả sử sản phẩm cho người dùng soạn rich text với `<strong>` và `<em>`. Có thể cần một HTML sanitizer theo allowlist, ví dụ:
- Chỉ giữ các tags được công bố.
- Bỏ event handler attributes.
- Kiểm soát URL schemes/hosts.
- Loại nội dung active/unsafe elements.
- Kiểm tra nested HTML/SVG/MathML theo sanitizer policy.
- Dùng thư viện đã kiểm thử, cập nhật version.

Đó là một **business decision về nội dung markup được phép**.

Sau khi sanitize HTML:
- Nếu lưu vào DB, vẫn dùng SQL parameters.
- Nếu hiển thị trong HTML, chọn đúng sanitized HTML insertion policy.
- Nếu ghi log, dùng structured logging và log-injection-safe representation.
- Nếu xuất CSV, áp spreadsheet formula-injection policy.
- Nếu gửi sang XML, dùng XML writer theo format mục tiêu.
- Nếu dùng làm email subject, dùng mail header APIs.
- Nếu dùng trong URL, parse/builder theo URL grammar.

### 21.1. HTML sanitizer không thay HTML output encoding cho plain text

Nếu sản phẩm **không cho phép rich markup**, chỉ cần coi user input là text, dùng `textContent` hoặc HTML output encoding đúng context. Không cần parse nó như HTML để rồi cố loại tags.

### 21.2. “Đã sanitize” vẫn chưa phải authorization

Một note chỉ chứa allowed HTML vẫn có thể mang dữ liệu của tenant khác, hoặc chứa một liên kết tới resource ngoài policy. Nội dung hợp lệ về markup không xác định người nhận có quyền xem hay không.

## 22. Canonicalization, decode và encode theo thứ tự

Một hệ thống có thể trải qua nhiều biến đổi:

```text
URL bytes
  -> percent decode
  -> JSON parse
  -> application normalize
  -> data model
  -> DB bind
  -> HTML/XML output encode
```

Nếu validation diễn ra **trước khi bước decode cuối cùng tạo ra representation được dùng**, policy có thể bị áp lên một giá trị khác với thực tế.

Ví dụ giá trị `%2F` có thể được xem là ba ký tự percent notation ở một tầng, rồi thành slash ở tầng khác khi URL decoder chạy.

### 22.1. Giữ một canonical representation theo từng domain

Với resource ID:
1. Xác định định dạng canonical.
2. Decode đúng theo protocol ở boundary có trách nhiệm.
3. Validate representation sẽ được service sử dụng.
4. Không decode lặp lại tùy tiện.
5. Không tự strip/trim/casefold làm đổi identity.
6. Dùng bind parameters hoặc API sink-safe sau validation.

**Mục tiêu không phải “decode cho đến khi chuỗi trông sạch”.** Mỗi lần decode có thể thay ý nghĩa và mở lại khả năng data thành syntax.

### 22.2. Double encoding và output contexts

Một chuỗi HTML-escaped như `&lt;strong&gt;` là **HTML source representation** cho literal text hoặc markup tùy vị trí. Nếu lưu nó như logical data và lại HTML-escape khi xuất, client có thể thấy `&lt;strong&gt;` thay vì `<strong>`.

Tương tự, URL-encoded string không phải generic “safe string” cho SQL; XML-escaped text không phải safe XPath literal.

**Lưu logical values; encode đúng một lần tại mỗi output sink** (không phải encode một lần cho cả vòng đời dữ liệu).

## 23. Second-order injection: nguồn database vẫn có thể là untrusted

Không phải injection chỉ xuất hiện ngay khi API nhận request. Một flow có thể:

```mermaid
flowchart TD
    A["User submits profile text"] --> B["Validation + parameterized INSERT"]
    B --> C["Database stores data unchanged"]
    C --> D["Nightly reporting worker reads value"]
    D --> E{"Worker uses value how?"}
    E -->|"Bind as value"| F["Safe SQL context"]
    E -->|"Concatenate into new query"| G["Second-order injection risk"]
    E -->|"XML/HTML writer"| H["Context-safe output"]
    E -->|"Raw template/source"| I["New injection boundary"]
```

Ở đây việc **INSERT ban đầu là parameterized** không chứng minh dữ liệu lưu trong DB trở thành trusted code. Khi worker đọc lại rồi ghép vào một SQL/XPath/template command, lỗi phát sinh ở **lần tiêu thụ thứ hai**.

### 23.1. Phòng vệ khi dữ liệu đi qua nhiều hệ thống

- DB records, queue messages và cache entries giữ nhãn “untrusted data” theo threat model.
- Consumer kiểm tra schema/authorization ở boundary sử dụng.
- Consumer chọn đúng sink API, không dựa vào sanitizer của producer.
- Mỗi pipeline có tests với dữ liệu chứa delimiter của parser tương ứng.
- Không lưu nhiều trường `raw`/`cleaned`/`safe` thiếu mô tả contract.

## 24. Authorization, least privilege và data exfiltration

Parameterized SQL ngăn thay đổi query grammar theo value nhưng không tự ngăn:
- Người dùng đọc ID của người khác.
- Người dùng cập nhật resource không sở hữu.
- Một endpoint export trả quá nhiều rows.
- Dữ liệu từ bảng secrets xuất hiện trong response hợp cú pháp.
- Service account có quyền rộng hơn workload cần.

**Phải kết hợp:**
1. Authentication của principal.
2. Authorization theo action/resource/tenant.
3. Query parameterization hoặc typed query builder.
4. DB role least privilege, read/write pools riêng khi phù hợp.
5. Result size/quota/rate controls.
6. Structured audit logging.
7. Error responses không lộ SQL/schema/stack traces.

Một query được prepared và đọc từ tài khoản chỉ đọc có thể vẫn là **vi phạm confidentiality** nếu role có quyền SELECT quá rộng.

## 25. WAF, sanitizer và denylist chỉ là lớp bổ sung

Một WAF hoặc rule chặn chuỗi SQL keywords có thể giúp nhận diện một số request bất thường, nhưng:
- Không hiểu mọi business schema.
- Không thấy được mọi second-order execution.
- Không thay kiểu parameter bind ở driver.
- Có thể có false positives/negatives.
- Bị ảnh hưởng bởi encoding/normalization/path parsing khác nhau.
- Không biết người gọi có quyền đọc tài nguyên cụ thể hay không.

**Thứ tự đúng:** sửa cấu trúc lời gọi API và authorization trước; WAF/IDS/rate limits là defense in depth, không là lý do giữ SQL string concatenation.

## 26. Kiểm thử: chứng minh data không thay đổi query structure

Một test như “khi input chứa dấu nháy thì API trả 400” **không chứng minh parameterization**. Nó có thể chỉ chứng minh một blacklist đang chặn một trường hợp, và đồng thời làm hỏng dữ liệu hợp lệ.

Kiểm thử mạnh hơn cần:
- Positive test với text chứa ký tự có ý nghĩa cú pháp (ví dụ dấu nháy) được lưu/tìm đúng.
- Test query text/parameter array nếu driver hoặc mock cho phép inspect.
- Test các loại dữ liệu numeric, UUID, Unicode, max length.
- Test SQL query structure không chứa raw user strings.
- Test dynamic field choices chỉ trong allowlist.
- Test tenant authorization.
- Test result limit và timeout.
- Test stored procedure/worker consumers, không chỉ controller.

### 26.1. Unit tests với SQLite in-memory

```python
import sqlite3

def make_test_db():
    conn = sqlite3.connect(":memory:")
    conn.execute("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            display_name TEXT NOT NULL,
            tenant_id TEXT NOT NULL
        )
    """)
    conn.executemany(
        """
        INSERT INTO customers
        (id, display_name, tenant_id)
        VALUES (?, ?, ?)
        """,
        [
            (1, "O'Connor", "tenant-A"),
            (2, "Lan & Co", "tenant-A"),
            (3, "O'Connor", "tenant-B"),
        ],
    )
    return conn

def test_apostrophe_is_data():
    conn = make_test_db()
    try:
        rows = search(conn, "O'Connor", "tenant-A")
        assert rows == [(1, "O'Connor")]
    finally:
        conn.close()

def test_tenant_scope_is_applied():
    conn = make_test_db()
    try:
        rows = search(conn, "O'Connor", "tenant-B")
        assert rows == [(3, "O'Connor")]
    finally:
        conn.close()
```

`search` là hàm parameterized ở mục 6. Test này chứng minh dấu nháy có thể nằm trong logical value và query vẫn đúng; nó **không thay các tests thực thi production driver** hay code review nếu app dùng SQL khác.

### 26.2. Test query object qua mock

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("uses PG bound values instead of SQL interpolation", async () => {
  const calls = [];

  const fakePool = {
    async query(command) {
      calls.push(command);
      return { rows: [] };
    },
  };

  const principal = { verifiedTenantId: "tenant-A" };
  const rawId = "O'Connor";

  await getOrder(fakePool, principal, rawId);

  assert.equal(calls.length, 1);
  assert.match(calls[0].text, /WHERE id = \$1/);
  assert.deepEqual(
    calls[0].values,
    ["O'Connor", "tenant-A"]
  );
  assert.equal(calls[0].text.includes(rawId), false);
});
```

`getOrder` là hàm Node.js `pg` ở mục 8. Test xác nhận **tách SQL text và bound values** ở tầng gọi driver. Vẫn cần database integration test để phát hiện behavior khác biệt của driver/ORM/version.

### 26.3. Test property thay vì một chuỗi “độc hại” cụ thể

Thay vì viết danh sách payload khai thác, có thể sinh input vô hại với:
- Apostrophe và double quote.
- Space, newline, tab.
- Ampersand, percent, underscore.
- Unicode và emoji.
- Chuỗi rỗng, max length.
- Text giống một câu lệnh nhưng phải được coi là **text data**.
- Giá trị invalid theo schema.

**Invariant:** với mọi giá trị hợp domain, **SQL statement structure giữ nguyên**, còn bound values thay đổi theo input. Với giá trị ngoài domain, app reject **trước khi tạo side effects**.

## 27. Test authorization và không có side effects ngoài quyền

Một implementation có parameterization đúng nhưng không kiểm tra quyền vẫn gây lộ dữ liệu.

Ví dụ test plan với hai tenants:
- Principal A được phép đọc order `O-42` của A → success.
- Principal B dùng cùng `O-42` → denied hoặc không thấy record theo policy.
- Principal A không được đặt `tenantId = "B"` qua request body để nâng scope.
- User chỉ có quyền read không được gọi mutation write.
- Thao tác thất bại không gửi email, ghi log nhạy cảm hoặc cập nhật DB trước authorization.
- Cache/DataLoader partition theo tenant/principal khi dữ liệu có quyền riêng.
- API errors không phân biệt resource existence nếu policy muốn tránh enumeration.

### 27.1. Parameterization không thay chính sách object ownership

Sử dụng một prepared query với `WHERE id = ?` là đúng syntax, nhưng nếu không có `tenant_id`/ACL hoặc service authorization, người dùng vẫn có thể truy xuất ID khác. **BOLA/IDOR là lỗi quyền**, không phải SQL injection.

## 28. Test multi-context transformations và nested consumers

Input có thể đi vào nhiều nơi:
1. REST API nhận JSON.
2. Application bind vào database.
3. Queue lưu event.
4. Worker tạo XML báo cáo.
5. UI hiển thị HTML.
6. Cron job tìm kiếm dữ liệu bằng một dynamic query.

Mỗi bước cần test riêng theo **parser mà nó gọi**:
- JSON parser chỉ chấp nhận đúng data types.
- Database INSERT/SELECT dùng bind parameters.
- Queue consumer không coi raw data là config/code.
- XML writer giữ text trong text nodes.
- UI dùng DOM text APIs hoặc HTML escaping.
- SQL được dựng từ allowlist và bound values.
- Authentication/authorization không bị đánh mất qua các dịch vụ.

### 28.1. Không dùng “đã sanitize upstream” làm bằng chứng

Một worker có thể được gọi từ nhiều producers. Nếu chỉ producer A sanitize còn producer B không, hoặc một migration thay logic normalize, consumer có thể xử lý sai. Consumer nên **bảo vệ chính sink của mình**, không phụ thuộc vào một chuỗi biến đổi không được kiểm soát ở nơi khác.

## 29. Ma trận kiểm thử tổng hợp

| Tình huống | Boundary | Kỳ vọng |
| --- | --- | --- |
| Tên `O'Connor` | SQL value binding | Tìm đúng dữ liệu, không xóa ký tự |
| Username chứa quote/semicolon | SQL binding | SQL structure không đổi |
| Numeric value hợp lệ | SQL expression | Parse đúng type và bind |
| Numeric value sai range | Domain validation | Reject |
| Sort field lạ | SQL structure | Reject bởi allowlist |
| Sort direction lạ | SQL structure | Reject |
| `IN` list quá dài | Query budget | Reject trước DB |
| `LIKE` literal chứa `%` | Pattern semantics | Escape wildcard theo contract |
| Raw NoSQL object với operator-like keys | NoSQL query builder | Không forward raw object |
| JSON `status` không phải string | NoSQL schema | Reject |
| ORM raw query helper | ORM boundary | Không dùng input nối query text |
| Stored procedure dynamic SQL | DB routine | Bind ở bên trong |
| Shell filename bắt đầu `-` | Process arguments | Option policy và argv |
| Shell command string từ user | Shell parser | Không sử dụng |
| XPath value chứa quote | XPath | Variable binding |
| LDAP filter arbitrary text | LDAP parser | Escape/bind theo filter grammar |
| GraphQL term chứa quote | GraphQL source | Truyền qua variables |
| Template input giống delimiters | Template engine | Chỉ là data variable |
| HTML text có `<`/`&` | DOM/HTML sink | Text encoding/textContent |
| Rich HTML có tag ngoài allowlist | HTML sanitizer | Reject/remove theo policy |
| XML text chứa `<`/`&` | XML sink | XML writer encode |
| URL query có `&` | URL builder | Component encoding đúng |
| Percent-encoded slash | Canonicalization | Không decode thêm sau validation ngoài contract |
| DB-sourced text đi vào worker SQL | Second-order | Vẫn bind parameters |
| Tenant A truy cập ID của B | Authorization | Reject/no data |
| Prepared query trả toàn bộ rows | Availability | Result/timeout limits |
| API dùng read-only account | DB least privilege | Không ghi nhưng vẫn hạn SELECT |
| WAF chặn từ khóa | Perimeter | Không thay prepared query |
| Query lỗi trả raw DB stack | Error handling | Không lộ thông tin |
| Library/DB version upgrade | Regression | Run unit/integration tests |

## 30. Case study: tìm kiếm đơn hàng và xuất báo cáo đa tenant

Một sản phẩm có:
- REST endpoint tìm kiếm đơn hàng theo `status`/`customerName`/`sortBy`.
- PostgreSQL database chứa nhiều tenants.
- Background worker xuất dữ liệu sang XML.
- Dashboard hiển thị tên khách hàng trong HTML.

### 30.1. Thiết kế yếu

```text
User input
  -> general sanitizer removes quotes and semicolons
  -> SQL string concatenation
  -> DB result
  -> XML string concatenation
  -> frontend innerHTML
```

Vấn đề:
- Input bị thay đổi và có thể sai business semantics.
- Sanitizer không biết SQL dialect/context.
- SQL source vẫn chịu ảnh hưởng của raw input.
- Tenant scoping có thể bị bypass nếu user chọn arbitrary tenant ID.
- XML source có thể bị thay đổi bởi ký tự `<`/`&`.
- HTML source có thể bị browser diễn giải như markup.
- WAF/blacklist chỉ che dấu lỗi thiết kế.
- Không có query limits hoặc quyền database rõ.

### 30.2. Thiết kế mục tiêu

```mermaid
flowchart TD
    A["HTTP JSON body"] --> B["Schema + semantic validation"]
    B --> C["Verified principal/tenant"]
    C --> D["Business sort/filter allowlist"]
    D --> E["Prepared SQL + bounded pagination"]
    E --> F["Tenant-scoped repository"]
    F --> G{"Output?"}
    G -->|"XML export"| H["XML writer; text/attributes"]
    G -->|"Web dashboard"| I["HTML text/DOM APIs"]
    J["Read-only DB account + query timeouts"] --> E
    K["Audit + quotas + data rights"] --> F
```

**Input contract:**

```json
{
  "status": "PAID",
  "customerName": "O'Connor",
  "sortBy": "created",
  "direction": "desc",
  "limit": 50
}
```

**Server behavior:**
1. Parse JSON và reject wrong types/unknown fields.
2. Lấy tenant từ authenticated principal.
3. Allowlist `status`, `sortBy`, `direction`.
4. Giới hạn `limit` trong range.
5. Dùng query builder với sort SQL fragment từ trusted literals.
6. Bind `customerName`, `status`, tenant và limit/offset theo driver.
7. Đọc bằng account có `SELECT` đúng views/tables.
8. XML exporter dùng serializer để đặt tên vào text nodes.
9. Frontend dùng `textContent` cho plain text.
10. Đối chiếu quyền export/download với tenant và resource.
11. Có statement timeout, result size và audit events.

### 30.3. Những gì parameterization **không** giải quyết trong case study

- Người dùng không có quyền export, dù query đúng cú pháp.
- Một `limit` quá lớn tiêu tốn tài nguyên.
- Report chứa PII không được phép.
- Worker dùng XML string concatenation.
- Frontend dùng `innerHTML` không an toàn.
- DataLoader/cache trả record của tenant khác.
- URL đến hệ thống nhận report được người dùng tự chọn, tạo SSRF.
- Logs chứa full query params/PII.

**Bảo vệ theo từng sink và từng quyền**, không dựa vào nhãn “đã sanitize”.

## 31. Anti-pattern thường gặp

| Anti-pattern | Vì sao sai? | Thay thế |
| --- | --- | --- |
| Xóa dấu quote rồi nối SQL | Data vẫn thành syntax | Prepared/bind parameters |
| Chặn các từ `SELECT`/`DROP` | Dialect/contexts đa dạng, false positives | Không cho user viết SQL source |
| Tự escape SQL bằng regex | Dễ sai dialect/encoding | Driver parameters |
| `String.format` cho HQL/JPQL | HQL data bị biến thành query | Named parameters |
| ORM dùng `raw/unsafe` với input | Bỏ qua binding | Typed builder/parameter API |
| Identifier sanitizer chỉ lọc ký tự | Vẫn cho chọn cột trái phép | Business allowlist |
| Bind `ORDER BY ?` và mong chọn cột | Parameter là value, không là identifier | Trusted identifier mapping |
| Ghép danh sách SQL `IN` bằng join | Values thành syntax | Multiple binds/array parameter |
| Bind `LIKE` nhưng bỏ pattern policy | Wildcard abuse rộng kết quả | LIKE escape khi literal search |
| Truyền raw JSON thành MongoDB filter | Client điều khiển operators | Typed filter và fixed operators |
| Bind outer stored procedure nhưng nối SQL bên trong | Tái tạo injection sink | Parameterize trong routine |
| Shell escape một vài ký tự | Không bao phủ shell grammar | Trusted executable + argv |
| `shell=False` nhưng cho arbitrary options | Argument injection | End-of-options/option allowlist |
| XML escape string cho XPath | Khác grammar | XPath variables |
| GraphQL variables rồi nối SQL ở resolver | Chỉ bảo vệ GraphQL source | SQL binding tại resolver |
| HTML sanitize rồi ghép SQL | HTML context khác SQL | SQL parameters |
| SQL bind rồi dùng `innerHTML` | XSS ở output sink | DOM text/HTML encoding |
| Pre-escape rồi lưu DB | Double encoding/identity changes | Lưu logical data |
| Decode nhiều lần sau validation | Policy representation mismatch | Canonicalize/validate trước use |
| Tin DB value là trusted code | Second-order injection | Bind ở consumer |
| Dùng WAF thay sửa code | Không thay trust boundary | Fix APIs và defense in depth |
| “Prepared” nhưng không authz | BOLA/IDOR vẫn tồn tại | Resource/tenant permissions |
| Query hợp lệ nhưng không có limits | Availability/DoS | Timeout, quota, pagination |
| Test chỉ chặn dấu quote | False confidence | Verify query structure + bound params |

## 32. Checklist code review: sanitization và parameterization

1. Input đến từ HTTP, file, queue, DB, webhook hay AI output?
2. Parser/decoder nào xử lý nó trước business validation?
3. Value có type, range, length và canonical contract rõ?
4. Có “sanitize” function chung nhưng không ghi context?
5. Dữ liệu có bị xóa/thay làm thay identity hoặc business semantics không?
6. Có string concatenation/interpolation trong SQL/HQL/JPQL không?
7. Mọi SQL **values** có đi qua driver bind API?
8. Có raw SQL/ORM/query builder escape hatch dùng untrusted text?
9. Dynamic identifiers/sort/operators có business allowlist?
10. Danh sách `IN` có bind từng value hoặc array đúng dialect?
11. `LIKE` wildcards có được xử lý theo hợp đồng tìm kiếm?
12. Stored procedures có dynamic SQL được parameterize bên trong?
13. NoSQL filter có operators/field names cố định từ code?
14. JSON object/array input có bị forward trực tiếp sang database?
15. Shell invocation có tránh raw command source và dùng argv?
16. Program option injection có được ngăn theo tool semantics?
17. Path/filename được ràng buộc vào đúng thư mục và ACL?
18. XPath/XQuery có dùng variables hoặc structured expressions?
19. LDAP filter/DN contexts có đúng escaping/binding riêng?
20. GraphQL document có cố định và input đi qua variables?
21. Template source có do developer kiểm soát?
22. HTML plain text có dùng output encoding/DOM text APIs?
23. Rich HTML có sanitizer allowlist được cập nhật đúng policy?
24. XML có dùng XML writer, không ghép raw tags?
25. URL/HTML attribute/JS/CSS contexts có encoder/policy riêng?
26. Có bước decode/normalize thêm sau validation không?
27. Database/queue content có bị tái sử dụng như code/query source không?
28. Authorization có xét principal/action/resource/tenant?
29. Database account có least privilege?
30. Query/process/resource limits có đầy đủ?
31. Error handling có giấu SQL/schema/stack traces và secrets?
32. Tests có positive data containing delimiters?
33. Tests có inspect query source và parameter arrays?
34. Tests có chứng minh dữ liệu tenant khác không lộ?
35. Tests có bao phủ workers, stored routines và output contexts?
36. Framework, driver, DB dialect upgrades có regression tests?

**Một tên biến `sanitizedInput` hoặc một lần gọi `escape()` không phải bằng chứng bảo mật.** Phải xem **data đi vào API nào và được API ấy đối xử là value hay syntax**.

## 33. Câu hỏi tự đánh giá

1. Sanitization và parameterization khác nhau về cơ chế như thế nào?
2. Vì sao chặn dấu nháy đơn không ngăn SQL injection trong mọi context?
3. Prepared statements xử lý dữ liệu chứa dấu nháy hợp lệ ra sao?
4. Vì sao dynamic ORDER BY không thể đơn giản bind như string value?
5. Business allowlist khác identifier character validation ở đâu?
6. Khi xây `IN` list, tại sao một placeholder không tự biến CSV thành nhiều SQL values?
7. Vì sao bound `LIKE` pattern vẫn cần xử lý wildcards theo domain?
8. HQL/JPQL/ORM có thể injection không và khi nào?
9. Một stored procedure dùng outer bind đã chắc chắn an toàn chưa?
10. Vì sao raw JSON filter có thể là NoSQL query syntax?
11. Typed NoSQL builder giúp gì nếu operator cố định trong code?
12. `subprocess.run([...], shell=False)` bảo vệ ranh giới nào?
13. Vì sao argv array vẫn cần kiểm soát option injection?
14. XPath variable binding khác XML escaping thế nào?
15. GraphQL variables giải quyết GraphQL injection nhưng không giải quyết SQL ở resolver vì sao?
16. Tại sao HTML sanitizer không được xem là SQL sanitizer?
17. HTML output encoding có cần khi data được đọc từ prepared SELECT không?
18. Cần làm gì khi người dùng được phép nhập rich HTML?
19. Vì sao một lần URL-decoding sau validation có thể làm thay nghĩa dữ liệu?
20. Second-order injection là gì? DB content có luôn đáng tin không?
21. Tại sao prepared query không thay tenant/owner authorization?
22. Một account read-only có ngăn lộ mọi dữ liệu qua SELECT không?
23. Parameterization có giới hạn CPU/time của query không?
24. Vì sao blacklist ở WAF chỉ là defense in depth?
25. Test chỉ xem response 400 khi có dấu nháy có đủ chứng minh prepared SQL không?
26. Làm sao test SQL query template giữ nguyên khi input thay đổi?
27. Vì sao cần kiểm thử dữ liệu tên người có dấu apostrophe?
28. Trong pipeline DB → XML → HTML, mỗi bước cần boundary protection gì?
29. Nếu một input user được dùng trong SQL và sau đó trong shell, có thể tái dùng một sanitizer không?
30. Mục tiêu bảo mật cốt lõi cần chứng minh tại mọi parser boundary là gì?

## 34. Tổng kết

**Sanitization không thay parameterization** bởi chúng giải quyết **hai vấn đề khác nhau**. Sanitization/normalization có thể thay đổi hoặc giới hạn nội dung theo một hợp đồng dữ liệu; parameterization giữ **giá trị tách khỏi cú pháp query/lệnh** thông qua API của parser/driver. Khi có bind API phù hợp, cách phòng injection chủ đạo là **giữ query structure do code kiểm soát và bind untrusted values**, không phải lọc ký tự để hy vọng chuỗi ghép thành lệnh vẫn an toàn.

Những ngoại lệ cấu trúc — tên cột, sort direction, table selection, query operators — cần **business allowlist và trusted identifier/query builders**, không phải một “generic SQL sanitizer”. Khi xử lý `LIKE`, cần phân biệt **SQL syntax safety** với **pattern semantics**: wildcard policy có thể cần thêm escaping nhưng bound parameter vẫn phải được giữ.

Nguyên tắc tương tự áp dụng ở các hệ khác: NoSQL dùng typed filters với operators cố định, OS commands dùng trusted executables và argv arrays, XPath/XQuery dùng variable binding, GraphQL dùng variables, template engines dùng data binding, còn HTML/XML/URL đầu ra dùng encoder/writer **đúng context**. Mỗi lần data được đưa vào một parser mới, phải xác định lại ranh giới. Data đã lưu trong DB hoặc queue vẫn có thể tạo **second-order injection** nếu bị ghép thành cú pháp ở consumer sau.

Cuối cùng, **binding không thay authorization, least privilege hay resource limits**. Một query prepared vẫn có thể đọc tài liệu tenant khác, trả quá nhiều rows hoặc làm hệ thống chậm nếu business permissions và query budgets không đúng. Kiểm thử cần chứng minh cả **cấu trúc lệnh không đổi theo input** và **người gọi không vượt quyền**.

**Câu hỏi review cốt lõi:** “Chúng ta chỉ *biến đổi chuỗi để nó trông sạch hơn*, hay đã dùng đúng API để đảm bảo dữ liệu **không thể trở thành cú pháp của parser đang gọi** — và sau đó đã kiểm tra quyền, giới hạn tài nguyên và output context chưa?”


