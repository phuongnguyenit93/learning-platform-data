# Nối user input vào query: anti-pattern phá vỡ ranh giới dữ liệu và cú pháp

## 1. Anti-pattern “nối user input vào query” là gì?

**Nối user input vào query** là việc đưa dữ liệu không đáng tin cậy vào **chuỗi nguồn của một truy vấn** bằng cách cộng chuỗi, nội suy chuỗi, format string hoặc dựng biểu thức động mà không bảo toàn ranh giới giữa **giá trị** và **cú pháp điều khiển**.

Ví dụ, ứng dụng nhận `email` từ HTTP request và ghép nó trực tiếp vào SQL:

```python
# ANTI-PATTERN — không dùng cho hệ thống thật.
email = request.json["email"]
sql = "SELECT id FROM users WHERE email = '" + email + "'"
cursor.execute(sql)
```

Vấn đề **không nằm ở dấu cộng tự thân**. Nó nằm ở việc dữ liệu từ request trở thành một phần **SQL source text** trước khi database parser nhận truy vấn. Dấu nháy và những ký tự có ý nghĩa trong cú pháp SQL sẽ được diễn giải như **cấu trúc của lệnh** thay vì chỉ là nội dung của email.

Đúng hơn, SQL text và dữ liệu phải đi trên **hai đường tách biệt**:

```python
# MẪU ĐÚNG — placeholder style phụ thuộc DB driver.
email = request.json["email"]
cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
```

Đây là ví dụ placeholder kiểu `%s` của một số Python DB drivers, điển hình là psycopg. **Không** tự thay `%s` bằng string formatting; driver mới là nơi bind giá trị qua API phù hợp.

### Kết luận sớm

**Input validation** và giới hạn kích thước giúp giảm trường hợp dữ liệu sai format; **parameterized queries** giúp giá trị không thể bị diễn giải thành cấu trúc SQL. Hai việc này bổ sung nhưng không thay nhau.

Trong module **Injection Prevention**, anti-pattern này không chỉ xuất hiện ở SQL: **NoSQL query operators, LDAP filters, XPath expressions, full-text query grammars và các dynamic query APIs** có thể gặp vấn đề tương tự khi dữ liệu được đưa vào cú pháp điều khiển.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **user-supplied value** với **query structure** và xác định data-flow từ nguồn chưa tin cậy tới query sink.
2. Giải thích vì sao **concatenation, interpolation, escaping không theo ngữ cảnh và blacklist** có thể tạo SQL injection.
3. Sửa những ví dụ nối chuỗi thành **prepared statements, bound parameters, typed query builders** theo API cụ thể.
4. Xử lý đúng những thành phần **không thể bind như value**: tên bảng/cột, `ORDER BY`, hướng sắp xếp, operators, một số SQL keywords.
5. Thiết kế các trường hợp đặc biệt: `LIKE`, danh sách `IN`, dynamic filters, pagination, date ranges và search grammar.
6. Nhận diện query injection trong **ORM raw interfaces, stored procedures, migration scripts và second-order flows**.
7. Phân biệt SQL injection với **NoSQL operator injection, LDAP filter injection, XPath injection và query-language injection**.
8. Bổ sung **authorization, tenant isolation, least-privilege DB roles, query budgets và logging** để giảm tác động.
9. Viết **negative tests, property-based tests, integration tests và code review checklist** nhằm ngăn regression.

## 3. Dữ liệu và cú pháp là hai loại input khác nhau

Một truy vấn gồm **cấu trúc** do lập trình viên quyết định và **giá trị** xuất phát từ application/user:

```sql
SELECT id, email
FROM users
WHERE tenant_id = $1
  AND email = $2
ORDER BY created_at DESC
LIMIT $3;
```

Ở đây:

| Thành phần | Vai trò | Có nên lấy raw từ user? |
| --- | --- | --- |
| `SELECT`, `FROM`, `WHERE`, `ORDER BY` | SQL grammar | Không |
| `users`, `email`, `created_at` | Identifiers được application quyết định | Không lấy raw; map từ allowlist |
| `tenant_id` filter | Điều kiện authorization | Bắt buộc từ trusted auth context |
| `$1`, `$2`, `$3` | Value placeholders kiểu PostgreSQL | Có thể bind dữ liệu sau validation |
| `DESC` | SQL keyword/hướng sort | Chọn từ enum/allowlist |
| Giá trị email | Plain data | Bind qua driver |
| Giá trị limit | Numeric parameter | Range-check và bind nếu driver/dialect hỗ trợ |

**Prepared statement** cho phép database/driver xử lý giá trị là **value**, không parse lại value như một phần SQL grammar. Điều đó quan trọng ngay cả khi giá trị chứa dấu nháy, khoảng trắng, comment markers hoặc các ký tự Unicode đặc biệt.

### Cảnh báo về placeholders

Không có một cú pháp placeholder đúng cho mọi driver:

- PostgreSQL `pg`: `$1`, `$2`.
- Python psycopg: thường `%s` hoặc named placeholders.
- Java JDBC: `?` và index 1-based.
- Go `database/sql`: phụ thuộc driver, ví dụ PostgreSQL `$1`, SQLite `?`.
- Microsoft SQL Server với `SqlParameter`: `@name`.
- Một số ORM cung cấp API binding riêng.

**Không copy SQL placeholder sang framework khác mà không kiểm tra driver semantics.**

## 4. Ranh giới tin cậy: source → transformation → query sink

Một phân tích an toàn nên theo dõi **nơi dữ liệu bắt nguồn** và **khi nào nó trở thành query source**.

```mermaid
flowchart TD
    U["User / webhook / file / queue / database-stored text"] --> V["Type/schema/domain validation"]
    V --> A["Authenticated principal + resource authorization"]
    A --> B{"Dữ liệu là value hay SQL structure?"}
    B -->|"Value"| P["Bind via driver / query builder parameters"]
    B -->|"Identifier / operator / direction"| W["Select from trusted allowlist mapping"]
    P --> S["Trusted query template / AST"]
    W --> S
    S --> D["Database parser + execution"]
    D --> O["Bounded, authorized result"]
    U -.-> X["ANTI-PATTERN: raw string interpolation"]
    X -.-> D
```

### Các nguồn không đáng tin thường bị bỏ qua

- Query params, form fields, JSON bodies.
- Cookies, headers, search text và uploaded filenames.
- Queue/webhook payloads từ hệ thống tích hợp.
- Email, chat messages, comments và file contents.
- Giá trị **đã lưu trong database** nhưng vốn có nguồn gốc từ user.
- Tool output, LLM-generated query strings hoặc report template inputs.
- Cấu hình theo tenant mà chính tenant có quyền sửa.

**“Đã đến từ database” không có nghĩa là trusted SQL syntax.** Database có thể chỉ lưu một chuỗi user đã nhập từ tuần trước; nếu lấy chuỗi đó nối vào dynamic query ở bước sau, đó là **second-order injection**.

### Query sink là gì?

Một *sink* là API/thành phần diễn giải source thành query language, ví dụ:

- `connection.query(sqlText)`, `cursor.execute(sqlText)` hoặc `Statement.executeQuery(sqlText)`.
- ORM `rawQuery`/`createNativeQuery`/`literal`/unsafe raw query.
- Stored procedure dùng dynamic SQL source.
- MongoDB/NoSQL APIs nhận operator objects/expressions từ caller.
- LDAP filter search và XPath evaluation.
- Lucene/query-string/full-text parsers.

Khi review, không chỉ tìm từ `execute`; cần xem **API nào dựng grammar từ dữ liệu** và các wrappers/service helpers xung quanh.

## 5. Vì sao nối chuỗi tạo lỗ hổng injection?

### Một query dễ bị thao túng

```js
// ANTI-PATTERN: query text được tạo bằng dữ liệu người dùng.
const email = req.body.email;
const sql =
  "SELECT id FROM users WHERE email = '" + email + "'";
const result = await db.query(sql);
```

Giả sử người dùng gửi email có dấu nháy đơn, như `o'reilly@example.invalid`. Chuỗi SQL có thể bị **lỗi cú pháp** vì dấu nháy bên trong làm thay đổi cấu trúc string literal. Từ đây, một attacker có thể tìm cách đưa các token có ý nghĩa trong SQL grammar vào truy vấn.

**Điểm hỏng chính xác:** application tạo một **SQL source string hoàn chỉnh** trước khi đưa cho database. Database parser **không có metadata nào** nói phần nào là dữ liệu user cần được coi như một value.

### Một test vô hại đủ để chứng minh ranh giới

Thay vì thử một payload phá hoại, ta có thể nhập:

```text
email = o'reilly@example.invalid
```

Với code nối chuỗi, query có thể lỗi. Với prepared statement, giá trị được truyền nguyên vẹn như một **email string**, và database không phải parse dấu nháy đó thành SQL structure. **Query validity** phải không phụ thuộc những ký tự hợp lệ trong value.

### Hậu quả có thể nghiêm trọng hơn lỗi cú pháp

Nếu dynamic source bị điều khiển, tùy driver, SQL grammar, database role, statement type và quyền, ứng dụng có thể gặp:

- Truy cập kết quả ngoài filter hoặc tenant dự kiến.
- Sửa/xóa dữ liệu ngoài object được authorize.
- Bypass một số checks trong query.
- Truy vấn đắt tiền gây tài nguyên/DB DoS.
- Lộ thông tin qua error/timing/response differences.
- Trong môi trường quá quyền, tác động lên schema, metadata hoặc các chức năng DB nhạy cảm.

**Không khẳng định mọi SQLi đều cho phép thực thi nhiều statements hoặc OS commands.** Điều đó phụ thuộc DB engine/driver/settings/privileges; phòng vệ đúng là **không cho data trở thành query grammar**.

## 6. Phân biệt validation, parameterization và authorization

Ba lớp đều cần nhưng giải quyết ba vấn đề khác nhau:

| Lớp | Câu hỏi | Cách thực hiện |
| --- | --- | --- |
| **Validation** | Dữ liệu có đúng type/range/format không? | JSON schema, email length, enum, numeric bounds |
| **Parameterization** | Giá trị có thể biến thành SQL syntax không? | Driver binds, prepared statement, typed parameters |
| **Authorization** | Người dùng có được phép đọc/sửa tài nguyên này không? | Trusted tenant/user scope, object ACL, DB role/RLS |

### Một query vẫn sai quyền dù đã bind

```sql
-- Bind đúng nhưng thiếu tenant/ownership filter:
SELECT id, email FROM users WHERE email = $1;
```

Giả sử user A chỉ được xem records tenant A. Prepared statement ngăn injection, nhưng query trên vẫn có thể đọc record thuộc tenant B nếu application không enforce scope.

### Một query có tenant filter nhưng vẫn nguy hiểm nếu nối source

```python
# ANTI-PATTERN: tenant_id từ auth context nhưng email vẫn nối SQL source.
sql = (
    "SELECT id FROM users WHERE tenant_id = "
    + str(current_tenant_id)
    + " AND email = '" + request_email + "'"
)
```

Việc có một filter do server tạo **không cứu được** phần raw user input được nối vào cùng query grammar. Giải pháp là **bind cả tenant value và email value**.

### Bắt buộc giữ tenant ID ở trusted context

Không lấy `tenant_id` từ raw query param rồi tin là đã authorize chỉ vì nó là integer hợp lệ. Giá trị tenant/owner được resolve từ **authenticated principal và policy**, sau đó mới bind vào query.

## 7. Những hình thức nối dữ liệu nguy hiểm thường gặp

Không chỉ có dấu cộng:

| Pattern | Ví dụ khái niệm | Vấn đề |
| --- | --- | --- |
| String concatenation | `"WHERE id = " + id` | Value thành grammar |
| Template interpolation | Backtick/string template chèn `id` | Tương tự concatenation nếu API không tự bind |
| Format string | `"WHERE x = '{}'".format(x)` | Escape/bind không do driver xử lý |
| ORM raw SQL | `queryRawUnsafe(rawSql)` | Bỏ abstraction bind |
| Manual SQL escape | Thay dấu nháy hoặc blacklist vài token | Không bao phủ dialect/context/encoding |
| Dynamic identifier | `"ORDER BY " + sortField` | Identifier không bind được như value |
| Dynamic filter operator | `"WHERE price " + op + " ?"` | `op` là grammar, không phải value |
| SQL fragments từ DB | Đọc cấu hình `whereClause` rồi nối query | Second-order injection |
| Query builder `literal` | Dùng raw fragment thay typed AST | Cấu trúc do input điều khiển |
| Raw JSON NoSQL query | Chuyển request JSON thành DB filter object | User chọn operator/query grammar |

### Một ghi chú về template strings

Không thể kết luận mọi dấu `${value}` là nguy hiểm. **Tagged SQL templates** của một số ORM có thể tự bind interpolated values, trong khi một JS template string thường chỉ tạo text. Phải kiểm tra **API chính xác** và nơi interpolation xảy ra:

```js
// Không an toàn: template string thông thường -> raw SQL text.
const sql = `SELECT id FROM users WHERE email = '${email}'`;
await db.query(sql);

// An toàn: placeholder + value array của node-postgres.
await db.query(
  "SELECT id FROM users WHERE email = $1",
  [email]
);
```

**Câu hỏi review:** *Value có được truyền cho driver dưới dạng parameter tách biệt, hay được kết xuất thành text trước khi SQL parser nhận truy vấn?*

## 8. SQL parameter binding làm gì và không làm gì?

**Binding** giúp database/driver giữ giá trị như một **typed data value**. Ví dụ:

```sql
SELECT id, email
FROM users
WHERE tenant_id = $1
  AND email = $2;
```

Sau đó ứng dụng truyền **mảng/tuple values** cho driver. Không cần tự đưa dấu nháy quanh `$2`; driver xử lý serialization/escaping/protocol phù hợp.

### Cơ chế có thể khác nhau

- Server-side prepared statements sử dụng một prepared execution protocol/handle.
- Một số driver có thể thực hiện client-side parameter handling hoặc emulated prepares.
- ORM/query builder có thể tạo parameter placeholders và bind bên dưới.

**Không phụ thuộc việc API “có tên prepared” mà bỏ kiểm tra chi tiết.** Cần biết driver xử lý values như dữ liệu, không phải chèn raw literal vào source bằng cách tự dựng chuỗi thiếu an toàn.

### Những thứ binding không giải quyết

1. **Tên bảng/cột, hướng sort và SQL keywords** không phải value placeholders.
2. **User có quyền đọc record đó không** vẫn do authorization.
3. **Độ dài input, số filters, query cost** vẫn cần budgets.
4. **`LIKE` wildcard semantics** không bị tự escape chỉ vì bind.
5. **Full-text query operators** bên trong một string có thể vẫn được language-specific parser diễn giải.
6. **Output rendering** cần contextual encoding nếu query result được chèn vào HTML/CSV/URL.
7. **DB driver/ORM configuration** vẫn phải cập nhật, hạn chế privileges và test.

**Quy tắc:** *bind values; allowlist structure; authorize resources; bound execution cost.*

## 9. Node.js với PostgreSQL `pg`: tránh template interpolation

### Sai: SQL source phụ thuộc request body

```js
// ANTI-PATTERN: không sử dụng.
async function findUserUnsafe(pool, req) {
  const email = req.body.email;
  const sql =
    "SELECT id FROM users WHERE email = '" + email + "'";
  return pool.query(sql);
}
```

### Đúng: query text và values tách biệt

```js
async function findUser(pool, principal, email) {
  if (typeof email !== "string" || email.length > 320) {
    throw new Error("INVALID_EMAIL");
  }
  const { rows } = await pool.query(
    `SELECT id, email
     FROM users
     WHERE tenant_id = $1
       AND email = $2
     LIMIT 1`,
    [principal.tenantId, email]
  );
  return rows[0] ?? null;
}
```

Đối với `node-postgres`, `$1`/`$2` là placeholders; mảng thứ hai là **bound values**. `principal.tenantId` phải lấy từ authenticated context. Input không được sử dụng để dựng SQL text.

### Một vài điểm kiểm tra thêm

- `pool.query` với SQL text chứa raw `email` **không** trở nên an toàn chỉ vì chạy qua connection pool.
- Nếu dùng `client.query({ text, values, name })` để tái sử dụng prepared statement, cần giữ SQL structure và types nhất quán.
- Không đưa cả bảng/column name vào placeholder rồi kỳ vọng driver hiểu chúng là identifiers; `FROM $1` không phải cách chọn tên bảng.
- Dùng query timeout/statement timeout theo workload và quota cho input length/list size.
- Không log full values khi có PII; có thể log query template ID, duration, affected row count và error class.

## 10. Python psycopg 3: `execute(sql, params)` thay vì f-string

### Sai

```python
# ANTI-PATTERN
sql = f"SELECT id FROM users WHERE email = '{request_email}'"
cur.execute(sql)
```

### Đúng

```python
def find_user(connection, tenant_id: str, email: str):
    if not isinstance(email, str) or len(email) > 320:
        raise ValueError("INVALID_EMAIL")
    with connection.cursor() as cur:
        cur.execute(
            """SELECT id, email
               FROM users
               WHERE tenant_id = %s
                 AND email = %s
               LIMIT 1""",
            (tenant_id, email),
        )
        return cur.fetchone()
```

### Các lỗi dễ mắc trong psycopg

```python
# KHÔNG làm như sau: Python format hoàn tất SQL text.
# cur.execute("SELECT ... WHERE email = '%s'" % email)

# KHÔNG bao `%s` trong dấu nháy trong SQL source.
# cur.execute("SELECT ... WHERE email = '%s'", (email,))

# ĐÚNG: `%s` không có quotes và tuple một phần tử có dấu phẩy.
cur.execute("SELECT id FROM users WHERE email = %s", (email,))
```

Nếu cần **dynamic identifiers** trong psycopg 3, dùng API `psycopg.sql.Identifier` cho **trusted/allowlisted identifier names**; `sql.Identifier` không cấp quyền chọn tên bảng tùy ý từ user.

```python
from psycopg import sql

SORT_COLUMNS = {
    "created": "created_at",
    "email": "email",
}

def list_users(cur, tenant_id, sort_key):
    col = SORT_COLUMNS.get(sort_key)
    if col is None:
        raise ValueError("INVALID_SORT_FIELD")
    query = sql.SQL(
        "SELECT id, email FROM users WHERE tenant_id = %s "
        "ORDER BY {} ASC LIMIT %s"
    ).format(sql.Identifier(col))
    cur.execute(query, (tenant_id, 50))
    return cur.fetchall()
```

**Phân biệt:** `sql.Identifier` quote identifier đúng theo dialect; **allowlist** quyết định identifier nào được phép dùng. Hai bước này không thay nhau.

## 11. Java/JDBC: `PreparedStatement` thay `Statement`

### Sai

```java
// ANTI-PATTERN — không dùng input để ghép SQL source.
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
Statement stmt = connection.createStatement();
ResultSet rows = stmt.executeQuery(sql);
```

### Đúng

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class UserQueries {
    public static Long findUserId(
        Connection connection, String tenantId, String email
    ) throws SQLException {
        if (email == null || email.length() > 320) {
            throw new IllegalArgumentException("INVALID_EMAIL");
        }

        String sql = """
            SELECT id
            FROM users
            WHERE tenant_id = ? AND email = ?
            """;

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {
            statement.setString(1, tenantId);
            statement.setString(2, email);
            statement.setMaxRows(1);
            try (ResultSet rows = statement.executeQuery()) {
                return rows.next() ? rows.getLong(1) : null;
            }
        }
    }
}
```

### Điều cần lưu ý

`PreparedStatement` chỉ an toàn khi **SQL template cố định** và ta bind mọi value có nguồn không đáng tin. Trường hợp sau vẫn là anti-pattern:

```java
// Sai: chuẩn bị statement sau khi đã ghép input vào source.
PreparedStatement statement = connection.prepareStatement(
    "SELECT id FROM users WHERE email = '" + email + "'"
);
```

Tên API không quyết định an toàn; **data flow trước khi gọi API** mới là thứ cần kiểm tra.

Java `String.length()` đếm UTF-16 code units, không phải UTF-8 bytes hoặc grapheme clusters. Giới hạn 320 ở ví dụ chỉ là contract minh họa; production cần validation theo mục đích lưu trữ thực tế.

## 12. C#/.NET: `SqlParameter`, EF Core và nội suy có tham số

### ADO.NET an toàn

```csharp
using Microsoft.Data.SqlClient;

async Task<long?> FindUserIdAsync(
    SqlConnection connection,
    string tenantId,
    string email,
    CancellationToken cancellationToken)
{
    const string sql = """
        SELECT TOP (1) id
        FROM dbo.users
        WHERE tenant_id = @tenantId AND email = @email
        """;

    using var command = new SqlCommand(sql, connection);
    command.Parameters.Add("@tenantId",
        System.Data.SqlDbType.NVarChar, 64).Value = tenantId;
    command.Parameters.Add("@email",
        System.Data.SqlDbType.NVarChar, 320).Value = email;

    object? result = await command.ExecuteScalarAsync(cancellationToken);
    if (result is null || result is DBNull)
        return null;
    return Convert.ToInt64(result);
}
```

Đây là ví dụ **SQL Server** với `@tenantId`, `@email`. Khi dùng các RDBMS/providers khác, syntax, parameter types và schema phải theo dialect thực tế. Việc chọn type/length cụ thể cũng giúp tránh implicit conversions hoặc query-plan issues, nhưng cần khớp DB schema.

### EF Core: APIs khác nhau, semantics khác nhau

```csharp
// An toàn: LINQ xây query expression tree và provider bind values.
var rows = await db.Users
    .Where(u => u.TenantId == tenantId && u.Email == email)
    .Select(u => new { u.Id, u.Email })
    .Take(1)
    .ToListAsync(cancellationToken);

// An toàn khi dùng đúng API FormattableString của EF Core.
var rows2 = await db.Users
    .FromSqlInterpolated(
        $"SELECT * FROM dbo.users WHERE tenant_id = {tenantId} AND email = {email}"
    )
    .ToListAsync(cancellationToken);
```

**Cẩn trọng:** `FromSqlInterpolated` có semantics bind parameters cho nội suy **giá trị**. Nếu trước đó ép biểu thức thành một `string` đã format hoặc chuyển sang một raw API không bind, ranh giới có thể mất.

```csharp
// ANTI-PATTERN: interpolated SQL trở thành raw string trước khi chạy.
string unsafeSql =
    $"SELECT * FROM dbo.users WHERE email = '{email}'";
var rows = await db.Users.FromSqlRaw(unsafeSql).ToListAsync();
```

Ngay cả `FromSqlInterpolated` không thể bind tên cột/bảng như values; dynamic structure cần mapping allowlist.

## 13. Go `database/sql`: placeholders phụ thuộc driver

```go
package store

import (
    "context"
    "database/sql"
    "errors"
)

func FindUserID(
    ctx context.Context,
    db *sql.DB,
    tenantID string,
    email string,
) (int64, error) {
    if len(email) == 0 || len(email) > 320 {
        return 0, errors.New("invalid email")
    }

    var id int64
    err := db.QueryRowContext(
        ctx,
        `SELECT id FROM users
         WHERE tenant_id = $1 AND email = $2`,
        tenantID, email,
    ).Scan(&id)
    return id, err
}
```

Ví dụ dùng **PostgreSQL-style** placeholders. `database/sql` chỉ định API truyền arguments; **driver** quyết định cú pháp placeholder. Với SQLite có thể là `?`, SQL Server có thể khác; không đổi kiểu DB chỉ bằng việc sửa imports.

### Các anti-pattern thường gặp

```go
// ANTI-PATTERN
// query := fmt.Sprintf("SELECT id FROM users WHERE email = '%s'", email)
// db.QueryRowContext(ctx, query)

// ĐÚNG: static SQL text + args, với DB driver phù hợp.
row := db.QueryRowContext(
    ctx,
    "SELECT id FROM users WHERE email = $1",
    email,
)
_ = row
```

Giới hạn `len(email)` trong Go đếm **UTF-8 bytes**, không tự tương đương số code points. Để đặt deadline, caller cấp `context.Context` với timeout; query driver cần hỗ trợ cancellation và DB vẫn cần server-side statement/resource budgets theo policy.

## 14. PHP PDO: `prepare` và `execute`, không tự quote data

```php
<?php
function findUser(PDO $pdo, string $tenantId, string $email): ?array
{
    if (strlen($email) > 320) {
        throw new InvalidArgumentException('INVALID_EMAIL');
    }
    $stmt = $pdo->prepare(
        'SELECT id, email FROM users ' .
        'WHERE tenant_id = :tenant_id AND email = :email LIMIT 1'
    );
    $stmt->execute([
        ':tenant_id' => $tenantId,
        ':email' => $email,
    ]);
    $row = $stmt->fetch(PDO::FETCH_ASSOC);
    return $row === false ? null : $row;
}
```

**Chú ý:** PDO hỗ trợ nhiều drivers; cấu hình **emulated prepares** khác với native server prepares. Khi audit, xác minh driver, cách parameter binding thực thi và những trường hợp SQL text còn được xây raw.

`PDO::quote` hoặc tự thêm quotes không phải chiến lược chính; dùng **parameters** cho values. Đồng thời, parameterization không thay **tenant authorization** hoặc query result limit.

## 15. ORM không tự chữa raw query interpolation

ORM thường giúp tạo query dạng expression/AST có parameterization. Nhưng nhiều ORM cũng cung cấp **escape hatches** để viết SQL text trực tiếp.

| Framework | Mẫu an toàn thường dùng | Vùng nguy hiểm cần review |
| --- | --- | --- |
| Prisma | Typed `findMany`/`where`; tagged `$queryRaw` đúng semantics | `$queryRawUnsafe`, tự tạo raw query |
| TypeORM | Repository/QueryBuilder with parameters | Interpolated `query(sql)`, raw fragments |
| Sequelize | `where` objects, `bind`/replacements theo docs | `literal` nhận user-controlled text |
| SQLAlchemy | Expression API, `text(...)` + `bindparams` | f-string trong `text`, `literal_column` từ user |
| Hibernate/JPA | JPQL named parameters, Criteria API | `createNativeQuery` ghép input, HQL dynamic source |
| EF Core | LINQ, `FromSqlInterpolated` | `FromSqlRaw` nhận formatted string |
| Django ORM | `filter`/`exclude`, safe annotations | `raw`/`extra`/`RawSQL` với input trong source |
| GORM | Structured `Where("x = ?", value)` | `Raw(fmt.Sprintf(...))` và raw clauses |
| Laravel | Query builder/parameter binding | `DB::raw` với raw input |

### Một dấu hiệu review quan trọng

Thấy `$queryRaw`, `query()` hoặc `text()` **chưa đủ để kết luận nguy hiểm**. Cần xác định:

1. Source text có là constant/trusted template không?
2. User values có truyền qua binding API không?
3. Identifiers/operators có được chọn từ whitelist không?
4. Có wrapper nào format value thành string **trước khi** gọi binding API không?
5. Có tests kiểm tra SQL structure invariant khi input chứa quote, Unicode hoặc dấu phân cách không?

**Một ORM call bị dùng sai vẫn có thể tạo query injection, dù ORM không có CVE.**

## 16. Prisma: tagged template khác raw string

### Mẫu đúng

```ts
const rows = await prisma.$queryRaw`
  SELECT id, email
  FROM users
  WHERE tenant_id = ${tenantId}
    AND email = ${email}
`;
```

Trong **tagged template `$queryRaw`** của Prisma, interpolated **values** được xử lý như parameters. Điều này **khác** việc dựng một plain string:

```ts
// ANTI-PATTERN: tạo SQL text hoàn chỉnh, rồi chạy unsafe raw API.
const rawSql =
  "SELECT id FROM users WHERE email = '" + email + "'";
const rows = await prisma.$queryRawUnsafe(rawSql);
```

### Một bẫy: template values không biến thành identifiers

```ts
// KHÔNG dùng tagged value placeholder để tự chọn tên bảng/cột từ user.
// const rows = await prisma.$queryRaw`SELECT * FROM ${tableName}`;
```

Nếu business phải chọn một trong vài bảng/columns, định nghĩa **các query branches/query constants** rõ ràng hoặc map từ server-side allowlist, không chèn raw text do user cung cấp vào query source.

### Khi cần dynamic SQL fragments

Prisma và các ORM có helpers cho trusted SQL fragments; **không** tạo fragment tin cậy từ arbitrary user string. Review `Prisma.raw`, các helpers literal/raw và dynamic fragment composition theo phiên bản library; chỉ cho phép literals/identifiers do code chọn.

## 17. SQLAlchemy và TypeORM: phân biệt expression APIs với raw strings

### Python SQLAlchemy

```python
from sqlalchemy import select

def users_by_email(session, user_table, tenant_id, email):
    statement = (
        select(user_table.c.id, user_table.c.email)
        .where(user_table.c.tenant_id == tenant_id)
        .where(user_table.c.email == email)
        .limit(1)
    )
    return session.execute(statement).first()
```

Ở đây SQLAlchemy tạo **SQL expression tree**, bind values tương ứng. Nếu phải viết text SQL:

```python
from sqlalchemy import text

statement = text(
    "SELECT id FROM users WHERE tenant_id = :tenant AND email = :email"
)
row = session.execute(
    statement,
    {"tenant": tenant_id, "email": email},
).first()
```

**Sai:** `text(f"SELECT ... WHERE email = '{email}'")`. Việc bọc một f-string đã nối giá trị bằng `text()` **không chuyển ngược giá trị thành parameter**.

### TypeORM QueryBuilder

```ts
const users = await repository
  .createQueryBuilder("u")
  .where("u.tenantId = :tenantId", { tenantId })
  .andWhere("u.email = :email", { email })
  .limit(1)
  .getMany();
```

Đây là named parameter binding trong QueryBuilder. **Sai** nếu nối `email` trực tiếp vào predicate:

```ts
// ANTI-PATTERN
queryBuilder.where("u.email = '" + email + "'");
```

### Cảnh báo phạm vi

Các ví dụ giả định entities, columns và quyền tenant đã được thiết lập. QueryBuilder không tự ngăn **user được chọn unrestricted relation/table**, và ORM không thay row-level authorization, database permissions hay query cost limits.

## 18. Dynamic table/column identifiers: không bind như value

Một người dùng muốn chọn sort field hoặc một báo cáo được cấu hình chọn tên cột. Không thể giả định SQL parameters thay tên identifier:

```sql
-- Ý tưởng sai: $1 là bound value, không phải tên cột để parser dùng.
SELECT id, email FROM users ORDER BY $1;
```

Trong một số dialect, biểu thức `ORDER BY $1` có thể được hiểu là sort theo một **constant parameter**; nó không tự biến thành column name mà user gửi. Vì vậy, thậm chí nếu không gây injection, kết quả vẫn **sai semantics**.

### Mẫu đúng: mapping từ tên UI đến constant SQL identifier

```js
const SORT_COLUMN_SQL = Object.freeze({
  created: "created_at",
  email: "email",
  name: "display_name",
});

function selectSortColumn(userChoice) {
  if (
    typeof userChoice !== "string" ||
    !Object.hasOwn(SORT_COLUMN_SQL, userChoice)
  ) {
    throw new Error("INVALID_SORT_FIELD");
  }
  return SORT_COLUMN_SQL[userChoice];
}

const column = selectSortColumn(req.query.sortBy);
const sql =
  "SELECT id, email FROM users WHERE tenant_id = $1 ORDER BY " +
  column +
  " ASC LIMIT $2";
const rows = await pool.query(sql, [principal.tenantId, 50]);
```

Trong ví dụ này, có string concatenation nhưng **nguồn của phần được nối là một constant thuộc mapping do ứng dụng định nghĩa**. **Không có raw user input chảy vào SQL syntax**. Chính yếu tố này phân biệt việc xây query an toàn với anti-pattern.

### Khi phải quote identifiers

Một thư viện SQL composition như psycopg `sql.Identifier` hoặc API identifier của ORM có thể **quote identifier theo dialect**. Nhưng quote đúng không đồng nghĩa có quyền dùng identifier đó. Cho user chọn một cột chứa secrets dù đã quote đúng vẫn vi phạm authorization.

### Không cho user chọn schema hoặc bảng tùy ý

Nếu sản phẩm chỉ cho xem ``orders` và ``invoices`, dùng allowlist theo **business operation**. Không mở API `{"table":"any_table"}` rồi dựa vào identifier-escaping để tuyên bố an toàn.

## 19. `ORDER BY`: cột và hướng sắp xếp đều là cấu trúc

Một anti-pattern phổ biến:

```js
// ANTI-PATTERN
const sql = "SELECT * FROM orders ORDER BY " +
  req.query.sortField + " " + req.query.sortDirection;
```

Vấn đề là **hai trường client có thể điều khiển SQL grammar**. Cần kiểm soát cả cột, hướng sort và đôi khi null-ordering/collation.

### Mẫu an toàn

```js
const ORDER_BY = {
  created: "created_at",
  total: "total_amount",
  status: "status",
};
const DIRECTIONS = { asc: "ASC", desc: "DESC" };

function getOrderParts(sortBy, direction) {
  if (!Object.hasOwn(ORDER_BY, sortBy) ||
      !Object.hasOwn(DIRECTIONS, direction)) {
    throw new Error("INVALID_SORT");
  }
  return [ORDER_BY[sortBy], DIRECTIONS[direction]];
}

const [column, direction] = getOrderParts(
  req.query.sortBy, req.query.direction
);
const sql =
  "SELECT id, total_amount FROM orders WHERE tenant_id = $1 " +
  "ORDER BY " + column + " " + direction + " LIMIT $2";
const result = await pool.query(sql, [principal.tenantId, 100]);
```

### Còn vấn đề hiệu năng

Sort theo một expression đắt hoặc cột không có index có thể dẫn tới DoS ngay cả khi không SQLi. Business allowlist nên bao gồm **allowed orderings theo workload**, query plan/bounds và size limits, không chỉ identifier name.

### Cẩn trọng với enum expansion

Nếu developer sau này thêm `sortBy=rawSql` hoặc một key có value lấy từ config cho tenant sửa được, assumption “mapping trusted constants” không còn đúng. Review **nguồn gốc của mapping values** và bảo vệ config khỏi untrusted mutation.

## 20. Dynamic filter operators: chọn từ enum, không nối nguyên ký hiệu

Một API tìm kiếm cần cho user chọn `>=`, `<=` hoặc `=`. Operators là **cú pháp**, không bind như text values.

### Sai

```python
# ANTI-PATTERN
sql_text = "SELECT * FROM products WHERE price " + request_op + " %s"
cursor.execute(sql_text, (price,))
```

### Đúng với allowlist

```python
OPS = {
    "at_least": ">=",
    "at_most": "<=",
    "exact": "=",
}

def products_by_price(cursor, tenant_id, op_key, price):
    operator = OPS.get(op_key)
    if operator is None:
        raise ValueError("INVALID_OPERATOR")
    if not isinstance(price, (int, float)) or isinstance(price, bool):
        raise ValueError("INVALID_PRICE")

    query = (
        "SELECT id, price FROM products "
        "WHERE tenant_id = %s AND price " + operator + " %s "
        "LIMIT %s"
    )
    cursor.execute(query, (tenant_id, price, 100))
    return cursor.fetchall()
```

### Cân nhắc numeric semantics

Ví dụ trên minh họa source/structure boundary, nhưng tài chính thực tế nên dùng **decimal/numeric type chuẩn**, giới hạn range và precision; Python float có vấn đề biểu diễn số thập phân. Validate negative values, NaN, infinity và numeric parser behavior theo hợp đồng nghiệp vụ.

**Không cần tạo arbitrary SQL DSL** chỉ vì user muốn ba operators. Với ít biến thể, viết ba query branches cố định cũng là thiết kế đơn giản, dễ review và test.

## 21. `IN` lists: giới hạn số phần tử và bind từng value

Một API nhận nhiều IDs có thể sai khi build:

```python
# ANTI-PATTERN: dữ liệu trở thành SQL source.
sql_text = "SELECT * FROM orders WHERE id IN (" + ",".join(ids) + ")"
cursor.execute(sql_text)
```

### PostgreSQL: bind array value với `ANY`

```python
def find_orders(cursor, tenant_id: str, ids: list[int]):
    if not isinstance(ids, list) or len(ids) > 100:
        raise ValueError("INVALID_ID_COUNT")
    if any(type(item) is not int or item <= 0 for item in ids):
        raise ValueError("INVALID_ID")
    if not ids:
        return []

    cursor.execute(
        """SELECT id, status
           FROM orders
           WHERE tenant_id = %s
             AND id = ANY(%s::bigint[])""",
        (tenant_id, ids),
    )
    return cursor.fetchall()
```

`ANY(%s::bigint[])` là **PostgreSQL-specific** và phải được driver sử dụng đúng. Một số engines/drivers không hỗ trợ bind cả array như một parameter; chúng có thể cần helper mở rộng placeholders `(?, ?, ...)` có kiểm soát.

### Kích thước danh sách phải được chặn

Bind values giúp ngăn query source injection, nhưng một request chứa hàng triệu IDs vẫn có thể gây **memory, network, parse, plan và execution DoS**. Cần max items, dedup nếu nghiệp vụ cho phép, rate/tenant quotas và query timeout.

### Empty list semantics

Không tự đổi empty list thành `IN ()` nếu dialect không hỗ trợ. Quyết định theo nghiệp vụ: trả zero results, reject empty request hoặc một query branch rõ. **Không** dùng điều kiện luôn đúng làm fallback vô tình bỏ filter.

## 22. `LIKE`: parameterization ngăn SQLi, không chặn wildcard logic

Một query tìm tên bằng `LIKE` thường gặp hai vấn đề:

1. **SQL injection:** input bị nối vào SQL source.
2. **Pattern manipulation:** ký tự `%` và `_` trong input được SQL LIKE hiểu là wildcards.

**Binding chỉ giải quyết vấn đề thứ nhất.** Nếu sản phẩm muốn tìm **literal substring**, cần escape những ký tự wildcard theo dialect và dùng `ESCAPE` đúng quy tắc.

### PostgreSQL/Python: tìm literal substring

```python
def escape_like_literal(value: str) -> str:
    # Dùng '!' làm escape char; escape ! trước, sau đó % và _.
    return (
        value.replace("!", "!!")
             .replace("%", "!%")
             .replace("_", "!_")
    )

def search_names(cur, tenant_id: str, user_text: str):
    if not isinstance(user_text, str) or len(user_text) > 128:
        raise ValueError("INVALID_QUERY")
    pattern = "%" + escape_like_literal(user_text) + "%"
    cur.execute(
        """SELECT id, name
           FROM users
           WHERE tenant_id = %s
             AND name LIKE %s ESCAPE '!'
           ORDER BY id
           LIMIT %s""",
        (tenant_id, pattern, 50),
    )
    return cur.fetchall()
```

**Kiểm tra `LIKE ... ESCAPE '!'` theo dialect/driver thực tế.** Dùng ký tự escape khác backslash giúp tránh phụ thuộc cấu hình xử lý backslash của SQL string literal, nhưng mỗi engine vẫn có giới hạn và chi tiết semantics riêng; không áp y nguyên cho SQL Server, SQLite hoặc MySQL mà không test. Nếu application cung cấp wildcard search có chủ đích, cho phép pattern grammar được định nghĩa và giới hạn complexity riêng.

### SQL injection vs search semantics

Một user nhập `%` có thể trả rất nhiều records nếu không escape, nhưng **không chứng minh SQL injection**; đó là **search behavior/authorization/performance policy**. Tương tự, việc escape `%` không thay parameterization cho SQL grammar.

## 23. Pagination, bounds và query cost

Một `LIMIT` lấy từ user cần được parse thành integer có range trước khi bind. `OFFSET` quá sâu hoặc sort theo cột không index có thể gây query DoS mà không có injection.

```ts
function validatePageSize(value: unknown): number {
  if (!Number.isInteger(value) || value < 1 || value > 100) {
    throw new Error("PAGE_SIZE_OUT_OF_RANGE");
  }
  return value;
}

const pageSize = validatePageSize(req.body.pageSize);
const rows = await pool.query(
  "SELECT id, created_at FROM orders " +
  "WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT $2",
  [principal.tenantId, pageSize]
);
```

Để pagination ổn định, cân nhắc **keyset/cursor pagination** và index theo access pattern. Authorization filter luôn được áp theo principal, không lấy tenant ID từ raw request.

### Output lớn cũng tiêu thụ tài nguyên

`LIMIT 100` không tự giới hạn bytes nếu mỗi row chứa JSON/blob lớn. Dùng projection, max output bytes, response streaming và bounded serialization theo workload. Điều này là **DoS mitigation** bổ sung cho anti-SQLi.

## 24. Optional filters: xây AST/conditions thay vì query fragments do user viết

Một search form có thể cho nhập email, status, created-after và sort. Không để client gửi `whereClause` hoặc raw SQL fragments.

### PostgreSQL/Node: xây điều kiện từ trusted constants

```js
function buildOrderSearch(principal, filters) {
  const conditions = ["tenant_id = $1"];
  const values = [principal.tenantId];

  if (filters.status !== undefined) {
    if (!["OPEN", "PAID", "CANCELLED"].includes(filters.status)) {
      throw new Error("INVALID_STATUS");
    }
    values.push(filters.status);
    conditions.push("status = $" + values.length);
  }

  if (filters.after !== undefined) {
    // Application phải validate ISO date/time semantics trước khi bind.
    const parsed = new Date(filters.after);
    if (!Number.isFinite(parsed.getTime())) {
      throw new Error("INVALID_DATE");
    }
    values.push(parsed);
    conditions.push("created_at >= $" + values.length);
  }

  const text =
    "SELECT id, status, created_at FROM orders WHERE " +
    conditions.join(" AND ") +
    " ORDER BY created_at DESC LIMIT 100";
  return { text, values };
}
```

Ở đây query text **được ghép từ các chuỗi constant thuộc code**, còn status/date/tenant đều nằm trong `values`. Đây là dynamic SQL composition **có thể an toàn** khi business structure được giới hạn rõ.

### Cần thêm những checks nào?

- Strict schema: unknown fields bị reject, không cho arbitrary nested filters.
- Query conditions count, string lengths, timestamp bounds.
- Tenant authorization và DB role privileges.
- Timeout, index và result-size budget.
- Tests chứng minh mọi request values không xuất hiện trong query source.

### Không dùng “clean SQL fragments” từ client

API có input `{"where":"status='OPEN'"}` là nguy hiểm dù phía server có giới hạn độ dài. Nếu cần filter ngôn ngữ phong phú, xây **typed DSL/AST** rồi compile bằng allowlisted operators/fields; không nhận SQL syntax tùy ý.

## 25. Stored procedures: stored không đồng nghĩa parameterized

Stored procedure có thể giúp đóng gói logic ở DB, nhưng **không mặc nhiên ngăn injection**. Một procedure nhận user input và ghép vào SQL source vẫn gặp cùng vấn đề.

### PostgreSQL PL/pgSQL: value parameter trong dynamic SQL

```sql
-- ANTI-PATTERN (mô phỏng): ghép email thành SQL literal.
-- EXECUTE 'SELECT id FROM users WHERE email = ''' || p_email || '''';

-- Mẫu an toàn khi dynamic SQL thật sự cần:
CREATE OR REPLACE FUNCTION find_user_id(
    p_tenant_id text,
    p_email text
)
RETURNS TABLE (id bigint)
LANGUAGE plpgsql
AS $function$
BEGIN
    RETURN QUERY EXECUTE
        'SELECT u.id FROM users AS u ' ||
        'WHERE u.tenant_id = $1 AND u.email = $2'
    USING p_tenant_id, p_email;
END;
$function$;
```

`EXECUTE ... USING` ở PL/pgSQL giữ `p_tenant_id` và `p_email` như **values**. Trong ví dụ, dynamic SQL không thật sự cần: một static `RETURN QUERY SELECT ... WHERE ...` có thể đơn giản và dễ audit hơn.

### Nếu procedure phải chọn table name

PostgreSQL có `format('%I', identifier)` hoặc `quote_ident` để quote identifiers và `USING` để bind values. **Bắt buộc** chọn identifier từ **trusted allowlist** trước, thay vì để user chọn mọi table trong database.

### Quyền procedure cần review

Một `SECURITY DEFINER` function chạy với quyền owner; nếu dùng dynamic query source từ untrusted input, hậu quả có thể nghiêm trọng hơn. Kiểm tra **search_path**, function ownership, definer role, gọi qua tenant scope và các privileges không cần thiết. Stored procedure không thay least privilege.

## 26. Second-order injection: dữ liệu đã lưu vẫn có thể trở thành query source

Một hệ thống có thể đã parameterize lúc ghi data vào DB nhưng sau đó dùng data đó để dựng query khác:

```text
User enters report filter text
    ↓
Application stores filter string as a value (safe INSERT)
    ↓
Background report job loads the stored string
    ↓
Job concatenates it into SELECT WHERE clause (unsafe)
    ↓
Database parses stored text as SQL grammar
```

Điểm quan trọng: **lần ghi an toàn không chứng minh lần sử dụng sau an toàn**. Dữ liệu ở DB, cache hoặc queue cần giữ provenance và được đối xử như data khi đi vào interpreter mới.

### Ví dụ anti-pattern

```python
# Stored preferences do tenant chỉnh được.
saved_where = report_record["custom_where"]

# ANTI-PATTERN: report filter trở thành SQL source.
sql = "SELECT id FROM orders WHERE tenant_id = %s AND " + saved_where
cursor.execute(sql, (tenant_id,))
```

### Sửa theo product contract

Thay vì lưu SQL source, lưu một **typed filter document**:

```json
{
  "field": "status",
  "operator": "equals",
  "value": "PAID"
}
```

Khi chạy, server validate schema, map `field` và `operator` từ allowlist do code sở hữu, bind `value` như parameter. Nếu nhiều filters, giới hạn depth/count/boolean operators và compile AST có kiểm soát.

### Nơi second-order thường xuất hiện

- Report builders và saved filters.
- Scheduled ETL jobs sử dụng tên bảng/cột người dùng cấu hình.
- Notification templates với query metadata.
- Legacy CSV import đưa text vào stored procedures.
- Support ticket notes được chuyển thành search predicates.
- LLM tool output được lưu rồi tái sử dụng như SQL/NoSQL query DSL.
- Queue message có “sqlWhere” do service khác gửi.

**Rule review:** Bất kỳ dữ liệu nào có thể bị người dùng sửa **ở bất cứ thời điểm nào** không được tự thành trusted syntax chỉ vì đã được lưu bởi server.

## 27. Vì sao escaping, blacklist và regex “lọc ký tự” không đủ?

**Query parameterization** nên là biện pháp chính cho values. Những cách tự sửa input thường tạo false confidence:

### A — Xóa dấu nháy

```python
# ANTI-PATTERN: chỉ loại bỏ apostrophe rồi ghép SQL text.
clean = raw_input.replace("'", "")
sql = "SELECT * FROM orders WHERE order_id = " + clean
```

Không có quotes trong numeric context nên việc xóa apostrophe **không đảm bảo giá trị chỉ là integer**. Ngay cả với string context, các database dialects, escaping rules và encodings phức tạp khiến manual escaping dễ sai.

### B — Blacklist vài SQL keywords

Chặn `SELECT`, `UNION` hoặc `DROP` có thể gây false positives với dữ liệu hợp lệ và bỏ sót nhiều loại injection không sử dụng chính các keywords đó. Blacklist cũng không bảo đảm protection khi có comment syntax, whitespace, alternate encodings hoặc case folding.

### C — HTML escaping cho SQL

`&amp;` hoặc `&#39;` thuộc **HTML context**, không phải SQL query parser. HTML output encoding không thay SQL binding. SQL escaping không thay HTML output encoding khi render kết quả.

### D — URL encoding hoặc Base64

Chúng chỉ là **representations**. Nếu decoded text sau đó được ghép vào SQL, injection risk vẫn tồn tại.

### E — “Đã regex allowlist”

Một strict validator có thể hữu ích: ví dụ business ID phải thuộc grammar chữ số `[0-9]{1,18}`. Nhưng đó là **input validation**, không nên thay bind parameters, vì domain rules có thể thay đổi hoặc một pathway khác bỏ qua validator.

### F — Driver quote function

Các hàm quote literal/identifier của driver có thể cần trong **trường hợp rất đặc biệt**, nhưng phải chọn đúng dialect/encoding/context. Đối với values, sử dụng **binding API** để giảm gánh nặng tự dựng SQL source. Đối với identifiers, quote **cùng allowlist**.

### G — WAF hoặc SQLi signature scanner

WAF giúp giảm traffic đáng ngờ nhưng không thay source-to-sink fix; nó không hiểu mọi ORM query APIs, second-order flows hoặc DB-specific semantics. Cần **negative tests** ở application/database boundary.

## 28. NoSQL operator injection: query object cũng là một ngôn ngữ

Không phải chỉ có SQL text mới có injection. Document databases thường nhận **structured query objects** chứa operators như `$eq`, `$in`, `$gt`, `$regex`, aggregation expressions hoặc scripting features.

### Sai: tin nguyên raw request object làm filter

```js
// ANTI-PATTERN: client kiểm soát cả operator grammar.
const query = { email: req.body.email };
const user = await collection.findOne(query);
```

Nếu API cho phép `req.body.email` là object, client có thể đưa vào **một operator object** thay vì plain email string (tùy driver/ODM và schema/casting behavior). Không thể dựa vào việc object nhìn “giống JSON” để tuyên bố nó chỉ là dữ liệu.

### Đúng: kiểm type và dựng filter bằng code

```js
function validateEmail(value) {
  if (typeof value !== "string" || value.length > 320) {
    throw new Error("INVALID_EMAIL");
  }
  return value;
}

async function findUser(collection, principal, input) {
  const email = validateEmail(input.email);
  return collection.findOne({
    tenantId: principal.tenantId,
    email: { $eq: email },
  }, {
    projection: { _id: 1, email: 1 },
  });
}
```

Ở đây query **structure/operators** là hằng số của ứng dụng; email là một string value đã type-check; tenant ID đến từ auth context. Với MongoDB, cần kiểm tra type của tenant ID/schema, indices, query timeouts và giới hạn kết quả.

### Giới hạn của `$eq`

Việc dùng `$eq` rõ ràng có thể giúp structure tường minh, nhưng không thay security nếu attacker vẫn có thể gửi tùy ý **whole query filter** qua API khác. Mọi đường xây query phải đi qua typed schema/allowlisted operators.

## 29. MongoDB: sort/projection/aggregation vẫn cần allowlists

MongoDB queries có thể phát sinh vấn đề khi API nhận raw objects cho:

- `filter` với operator tree.
- `sort` và `projection` keys.
- `update` operators như `$set`, `$unset`, `$inc`.
- Aggregation pipeline stages.
- `$regex` và text-search expressions.

### Sai: người dùng cung cấp pipeline

```js
// ANTI-PATTERN
const pipeline = req.body.pipeline;
const rows = await collection.aggregate(pipeline).toArray();
```

Một pipeline tùy ý có thể thay đổi truy vấn và có thể chứa các stages/operators không thuộc quyền business, gây data exposure hoặc resource exhaustion. Quyền thực phụ thuộc database credentials và các stage đang hỗ trợ.

### Đúng: tự dựng pipeline theo business fields

```js
function validatePeriod(value) {
  if (!["day", "week", "month"].includes(value)) {
    throw new Error("INVALID_PERIOD");
  }
  return value;
}

const period = validatePeriod(req.body.period);
const groupFormat = {
  day: "%Y-%m-%d",
  week: "%G-%V",
  month: "%Y-%m",
}[period];

const pipeline = [
  { $match: { tenantId: principal.tenantId, status: "PAID" } },
  {
    $group: {
      _id: {
        $dateToString: { format: groupFormat, date: "$createdAt" },
      },
      count: { $sum: 1 },
    },
  },
  { $sort: { _id: 1 } },
  { $limit: 31 },
];
const results = await collection.aggregate(pipeline).toArray();
```

**Business caveat:** Đây là pipeline minh họa. Weekly format và date/timezone semantics phải được kiểm tra theo MongoDB server version; index/query explain/budget cần được tối ưu cho dữ liệu thật. Điểm bảo mật là **server-owned structure** và **validated value selection**.

### Updates cũng cần whitelist

Không nhận `req.body.update` rồi dùng nguyên trong `updateOne` nếu API chỉ cho sửa `displayName`. Thay vì vậy, đọc field hợp lệ, type-check và tạo `{$set:{displayName:...}}` từ code, kèm tenant/owner filter. Đây là ranh giới giữa query operator injection và **mass assignment/authorization abuse**.

## 30. JSON keys và NoSQL DSL: type validation không đủ nếu cấu trúc tùy ý

Một API nhận:

```json
{
  "filter": {
    "status": "OPEN"
  }
}
```

Nếu contract chỉ cho phép `status`, đừng chấp nhận tùy ý nested operators và fields rồi chỉ kiểm JSON tổng dưới 64 KiB.

### Schema whitelist

```ts
type OrderFilter = {
  status?: "OPEN" | "PAID";
  createdAfter?: string;
};

function validateFilter(input: unknown): OrderFilter {
  if (input === null || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("INVALID_FILTER");
  }
  const obj = input as Record<string, unknown>;
  const keys = Object.keys(obj);
  if (keys.length > 2 ||
      keys.some(k => !["status", "createdAfter"].includes(k))) {
    throw new Error("UNKNOWN_FILTER_FIELD");
  }
  if (obj.status !== undefined &&
      obj.status !== "OPEN" && obj.status !== "PAID") {
    throw new Error("INVALID_STATUS");
  }
  if (obj.createdAfter !== undefined &&
      (typeof obj.createdAfter !== "string" ||
       obj.createdAfter.length > 64)) {
    throw new Error("INVALID_DATE");
  }
  return {
    status: obj.status as OrderFilter["status"],
    createdAfter: obj.createdAfter as string | undefined,
  };
}
```

**Quan trọng:** TypeScript types không xác thực runtime input. Hàm trên có **runtime checks**, nhưng date semantics, duplicate JSON keys, prototype pollution khi dùng object-spread/merge, maximum depth và authorization vẫn cần review.

### Không đồng nhất injection với mass assignment

Nếu user sửa một property nghiệp vụ không được phép vì ORM update nhận toàn `req.body`, đó có thể là **mass assignment**. Nếu user điều khiển `$set`/`$where`/query syntax, đó là **NoSQL operator/query injection**. Cả hai có thể xuất hiện cùng lúc.

## 31. LDAP filter injection: đây là filter grammar, không phải SQL

LDAP filters có cú pháp riêng, thường thấy những phần tử như `(&(...)(...))`, wildcard và escape theo **LDAP filter encoding**. Nếu application ghép raw username vào filter, dữ liệu có thể trở thành một phần của **LDAP filter structure**.

### Anti-pattern

```java
// ANTI-PATTERN: không dùng raw user value để tạo filter source.
String filter = "(&(objectClass=person)(uid=" + userUid + "))";
```

### Hướng phòng vệ

- Ưu tiên LDAP client/SDK hỗ trợ **filter construction/escaping đúng context**, ví dụ builder tạo equality filter từ value đã được mã hóa đúng.
- Không nhầm **LDAP DN escaping** với **LDAP filter escaping**; hai grammar khác nhau.
- Allowlist attribute names nếu application cho chọn field.
- Giới hạn query scope, base DN, search depth, attributes và result count.
- Bind/escape values theo LDAP filter syntax khi API không có binding abstraction.
- Kiểm tra account lookup và authorization: tìm thấy user không tự chứng minh user có quyền.

### Ví dụ khái niệm với filter builder

```text
Trusted structure:
  AND(
    equality("objectClass", "person"),
    equality("uid", validatedUserUid)
  )

Result:
  LDAP filter compiled by a trusted library
```

**Không tự copy SQL backslash/quote rules sang LDAP.** Việc ghép raw input vào cú pháp filter là cùng anti-pattern **data→grammar**, nhưng escaping/binding phải theo interpreter thực.

## 32. XPath và XQuery: tránh nối user text thành predicate

Một XML app có thể tìm user bằng XPath. Anti-pattern:

```python
# ANTI-PATTERN: tạo XPath source từ dữ liệu user.
xpath = "//user[email='" + email + "']"
nodes = tree.xpath(xpath)
```

Ở đây `email` đi thẳng vào **XPath expression string**. Một dấu nháy hợp lệ trong dữ liệu đã có thể phá literal syntax, tương tự SQL source concatenation.

### API hỗ trợ XPath variables

Ví dụ với **lxml**:

```python
def users_by_email(tree, email: str):
    if not isinstance(email, str) or len(email) > 320:
        raise ValueError("INVALID_EMAIL")
    return tree.xpath("//user[email=$targetEmail]", targetEmail=email)
```

Lxml hỗ trợ variable binding cho XPath; `$targetEmail` là XPath variable reference và `targetEmail=email` truyền value. Cần xác minh API/namespace behavior theo thư viện đang dùng.

### Ngoài XPath injection

XML parser vẫn cần cấu hình **tắt external entities/DTD** khi không cần, hạn chế document size/depth, bảo vệ file/network access. Binding XPath values **không tự chặn XXE hoặc XML entity expansion**.

### XPath structure động

Nếu user chọn field `email` hay `username`, map từ enum đến trusted XPath expression. Không ghép raw node names hoặc entire path tùy ý vào source chỉ vì thư viện không hỗ trợ bind XPath steps.

## 33. Full-text search và Lucene query syntax

Elasticsearch/OpenSearch, Lucene và một số database full-text features hỗ trợ **query-string grammar** với operators, wildcards, ranges, boosts, grouping hoặc field selectors.

### Hai kiểu tính năng rất khác nhau

- **Plain-text search:** user nhập văn bản, ứng dụng muốn tìm các từ đó.
- **Advanced query editor:** user được phép nhập cú pháp query language giới hạn theo tài liệu.

Nếu sản phẩm chỉ cần **plain text**, đừng tự động đưa chuỗi vào một parser query DSL quá mạnh.

### Elasticsearch-style Query DSL với structure do ứng dụng sở hữu

```js
function buildSearchRequest(principal, rawText) {
  if (typeof rawText !== "string" ||
      rawText.length < 1 || rawText.length > 256) {
    throw new Error("INVALID_SEARCH_TEXT");
  }
  return {
    size: 30,
    query: {
      bool: {
        filter: [
          { term: { tenantId: principal.tenantId } }
        ],
        must: [
          { match: { title: { query: rawText } } }
        ],
      },
    },
  };
}
```

Ở đây app chọn field, filter và query type; user text chỉ là value. Nếu chuyển sang `query_string` hoặc API với advanced syntax, cần explicit grammar/field allowlist, complexity limits và test theo engine version.

### Một chuỗi có thể gây query-language injection dù SQL đã bind

Ví dụ PostgreSQL full-text API có những function xử lý **web-style search queries** và những function nhận cú pháp query expression trực tiếp. Một bound string vẫn được **full-text parser** diễn giải theo grammar riêng. Bind ngăn **SQL syntax injection**, nhưng không tự chặn **query DSL manipulation**. Hãy chọn parser/operation phù hợp UX contract.

## 34. GraphQL/OData và các query APIs khác

GraphQL/OData cũng có **query grammar và authorization requirements**. Nếu frontend cho user kiểm soát nguyên truy vấn hoặc URL filter expression, không chỉ quan tâm liệu chuỗi có dấu nháy.

### GraphQL

**Tốt:** client gửi biến qua GraphQL variables theo schema và server enforce **field/resolver authorization**, depth/complexity budgets.

```graphql
query UserByEmail($email: String!) {
  users(email: $email) {
    id
    email
  }
}
```

`$email` là GraphQL variable, **không tự thay** resolver-side SQL binding. Nếu resolver lấy email rồi nối vào SQL, vẫn có SQL injection ở tầng sau.

### OData-style filters

Một service nhận raw `$filter` có thể cho phép language operators/field paths rộng hơn business contract. Nếu chỉ hỗ trợ tìm theo status, dùng typed query params và server-generated expression/allowlist thay vì tin mọi raw `$filter`.

### Aggregation/report DSL

Khi sản phẩm yêu cầu cấu hình truy vấn nâng cao, thiết kế **AST/typed DSL** với:

1. Tập operators được công bố và có owner.
2. Field registry theo resource/tenant permissions.
3. Value types/ranges/array sizes.
4. Max depth/node count/aggregation groups và execution time.
5. Compiler từ AST sang parameters/driver query builder.
6. Tests cho unknown operators/fields và logic authorization.

**Không cần đưa raw SQL đến browser chỉ để có màn hình lọc dữ liệu linh hoạt.**

## 35. LLM-generated queries: model output cũng là dữ liệu chưa tin cậy

Một ứng dụng cho LLM đề xuất truy vấn database có thêm trust boundary:

```text
Authenticated user intent
   → LLM proposes a query plan
   → structured schema validator
   → business authorization and field allowlists
   → trusted compiler with bound values
   → read-only, scoped DB execution
   → bounded and redacted output
```

### Anti-pattern

```python
# ANTI-PATTERN: mô hình sinh SQL text, backend chạy với role rộng.
# raw_sql = llm_response["sql"]
# admin_db.execute(raw_sql)
```

Ngay cả khi user không chủ đích tấn công, model có thể bị **prompt injection** từ tài liệu/tool result nó đã đọc. **Model-generated SQL text không phải trusted SQL source**, và một câu trả lời “đã kiểm tra an toàn” do model tự ghi không phải authorization.

### Mẫu thay thế

LLM chỉ đề xuất **typed intent** trong schema:

```json
{
  "operation": "list_orders",
  "filters": {
    "status": "PAID"
  },
  "sort": "created_desc",
  "pageSize": 25
}
```

Broker/server validate operation, principal, tenant, fields, date ranges và query cost; sau đó compile bằng query builders/bind values. Nếu sản phẩm thực sự cần text-to-SQL tổng quát, phải có **read-only database accounts, query restrictions/SQL AST policy, isolated executor, human approval ở actions nhạy cảm và runtime audit**; chỉ một prompt “chỉ SELECT” không đủ.

### Không nhầm “read-only” với không có rủi ro

Read-only queries vẫn có thể **đọc dữ liệu trái quyền** hoặc gây DoS. Chặn data exfil ở result/output scope, áp tenant authorization và bounded query execution.

## 36. Query builders và typed AST là công cụ phòng vệ, không phải bảo chứng

Query builder thường làm tốt việc:

- Tạo SQL structure từ **trusted API calls**.
- Bind scalar values/arrays theo dialect.
- Quote identifiers đã được ứng dụng chọn.
- Hỗ trợ clauses/traversals có typed representation.

Nhưng nếu application biến raw user text thành **literal SQL fragment**, query builder không tự bảo vệ nữa.

### So sánh

| Dữ liệu client được phép chọn | Cách đúng |
| --- | --- |
| Email | Bound string value |
| Tenant ID | Server resolves authorization context rồi bind |
| Filter enum `status` | Map enum tới known field, bind value |
| Sort key | Map UI key tới trusted column constant |
| Sort direction | Map enum tới `ASC` hoặc `DESC` |
| Number of rows | Validate bounded integer rồi bind |
| Search phrase | Bind plain data hoặc dùng restricted query DSL |
| Advanced filters | Typed AST, allowlisted grammar và complexity budget |
| Table name | Chỉ business-scoped table registry, không raw input |
| Full SQL statement | Không cung cấp cho untrusted clients trong CRUD APIs |

### AST validation khác string escaping

Với AST, ta có thể **đếm nodes, xác minh field permissions, enforce depth và types** trước khi compile. Escaping một raw SQL string không cung cấp được cùng mức semantic control.

### Ranh giới ở compiler cuối

Ngay cả DSL tốt vẫn có thể injection nếu compiler cuối làm:

```python
# ANTI-PATTERN trong compiler DSL: value lại bị nối source.
compiled = "WHERE status = '" + node["value"] + "'"
```

Vì vậy test phải theo **toàn tuyến AST → generated SQL + values → DB**, không dừng ở JSON schema.

## 37. Tenant isolation: parameterization và authorization phải đi cùng nhau

Giả sử API trả thông tin `orders` và người dùng chỉ có quyền xem tenant của mình. Hai query sau có tính chất khác nhau:

```sql
-- Query được bind nhưng thiếu tenant restriction:
SELECT id, status FROM orders WHERE id = $1;

-- Query bind cả object ID và tenant scope do server xác định:
SELECT id, status
FROM orders
WHERE tenant_id = $1
  AND id = $2;
```

Query thứ hai bảo vệ tốt hơn trước **cross-tenant data access**, nhưng chỉ khi `tenant_id` đến từ **trusted principal/session authorization**, không lấy nguyên từ request.

### `WHERE tenant_id = $1` cũng có thể chưa đủ

- Một stored procedure chạy với database owner quyền rộng có thể bypass application scope.
- Một lối truy cập khác tới bảng không áp tenant filter.
- Một background job dùng shared database role nhưng quên context.
- Một administrative export task được cho phép quá rộng.
- Cấu hình cache key không gắn tenant, làm leak kết quả giữa users.

### Row-Level Security (RLS)

Trên PostgreSQL, **RLS** có thể hỗ trợ thực thi tenant predicate tại database level khi thiết kế và triển khai đúng. Nhưng application vẫn phải:

1. Dùng **DB role tối thiểu**, không `BYPASSRLS`.
2. Cẩn trọng owner/table privileges, `FORCE ROW LEVEL SECURITY` khi phù hợp.
3. Thiết lập tenant context an toàn theo request/transaction.
4. Không dùng session state dễ **leak giữa pool connections**.
5. Không tin custom session variable là chống được arbitrary SQL injection nếu role có thể tự sửa biến.
6. Test với DB role thực, cross-tenant fixtures và background workers.

**RLS là defense in depth, không thay parameterized queries.**

## 38. Least-privilege DB role để giảm blast radius

Nếu user input vẫn bị nối vào query, quyền rộng làm hậu quả tệ hơn. DB role nên chỉ có các privileges cần cho workload:

| Workload | Quyền thường cần | Quyền cần tránh nếu không cần |
| --- | --- | --- |
| Read-only reporting | `SELECT` trên dữ liệu được authorize | `UPDATE`, `DELETE`, DDL, role management |
| Order update API | `SELECT`/`UPDATE` giới hạn schema/tables | Admin, table ownership, arbitrary schemas |
| Authentication lookup | `SELECT` tối thiểu với filtered columns | Đọc mọi user secrets/keys |
| Background migration | DDL theo controlled workflow | Public request handler chạy bằng migration role |
| Template/LLM query sandbox | Read-only, scoped views/resources | Database owner, superuser, file/network privileges |

### Quyền không phải chỉ là một câu GRANT

Cần kiểm tra views, stored procedures, `SECURITY DEFINER` functions, default privileges, schema usage, roles inherited và extensions. Một role được cấp quyền thực thi function có thể gián tiếp thao tác ngoài bảng nó không được quyền truy cập trực tiếp.

### Tách danh tính theo workload

Không dùng cùng database owner cho:

- Web request handlers.
- Async workers xử lý file user.
- Reporting/analytics exports.
- Migrations/schema changes.
- Tool executor cho AI agents.

Việc tách roles theo workload làm giảm phạm vi ảnh hưởng khi một đường query bị lạm dụng. Kết hợp network policies, secrets scoping và audit; parameterization vẫn là biện pháp chính ở query boundary.

## 39. Performance và DoS: query nhỏ nhưng đắt vẫn nguy hiểm

SQL injection và query resource exhaustion là hai loại rủi ro khác nhau nhưng có thể liên quan. **Bound query values** giúp giữ structure, song không giới hạn số lượng rows/CPU khi nghiệp vụ nhận input hợp lệ.

### Những ngân sách cần xem xét

- Max request/field bytes, list length và filter count.
- Query depth/boolean operator count trong dynamic DSL.
- DB statement timeout và pool connection timeout.
- Max result rows, pagination và serialized response bytes.
- Allowed sort columns/indices và query plan baseline.
- Concurrency/rate limits theo principal/tenant.
- Memory quota cho report workers hoặc query executors.
- Cancellation propagation khi client disconnect.

### Truy vấn điều kiện broad

Một user nhập search term rỗng hoặc wildcard hợp lệ có thể trả quá nhiều records. Đây không nhất thiết SQL injection. Product contract cần định nghĩa:

```text
empty search → reject or return recent scoped records only
max pageSize → 100
filters → limited enum values and list count
unbounded export → separate approved background job
query duration → bounded by database/resource policy
```

### Không chữa query injection bằng timeout

Timeout có thể hạn chế một số tình huống DoS nhưng không ngăn một query sai quyền trả dữ liệu trong vài mili giây. **AuthZ và binding** phải đứng trước performance mitigation.

## 40. Error handling và logging: không để query injection thành data leak khác

Các lỗi DB thường chứa SQL fragments, constraint names, table names hoặc thông tin nội bộ. Một ứng dụng không nên trả **raw DB exception** cho client, đặc biệt khi request chứa PII.

### Response đơn giản, có correlation

```json
{
  "code": "QUERY_NOT_ALLOWED",
  "message": "Không thể xử lý yêu cầu tìm kiếm này.",
  "requestId": "req-fixture-042"
}
```

### Structured telemetry

```json
{
  "event": "database.query.rejected",
  "operation": "orders.search",
  "reasonCode": "UNKNOWN_SORT_FIELD",
  "queryTemplateId": "order-search-v3",
  "roleCategory": "tenant-read",
  "requestId": "req-fixture-042",
  "policyVersion": "query-policy-v6",
  "sideEffectsObserved": false
}
```

Các values là **fixtures**, không phải log thật. `sideEffectsObserved: false` chỉ dùng khi instrumentation đủ để khẳng định. Nếu chưa thể xác minh, dùng `UNKNOWN`/`NOT_OBSERVED` theo schema thay vì suy luận.

### Nên ghi gì?

- Query template ID/fingerprint **không chứa raw values**.
- Service, operation, DB role class, policy version.
- Duration, rows affected/returned nếu được phép, error class.
- Number of bound parameters, bounded input lengths theo metric histogram.
- Request/trace correlation ID đã kiểm soát.

### Không nên ghi gì?

- SQL text có giá trị PII/secrets bị nối trực tiếp.
- Passwords, authorization headers, API tokens, session cookies.
- Raw user query string không giới hạn vào log line.
- Query results/private records toàn bộ chỉ để debug.
- Metric labels chứa user email, free-form filters hoặc tenant IDs có cardinality cao.

### Query logging có thể vô tình làm lộ bound values

Một số ORM/debug plugins có chế độ **parameter logging**. Đảm bảo production configs, telemetry SDK, APM traces và exception handlers **không tự động đẩy values nhạy cảm** ra hệ thống khác. Nếu cần forensic access, dùng RBAC, audit và retention phù hợp.

## 41. Dấu hiệu code review và phương pháp tìm đường source-to-sink

### Bắt đầu từ nguồn dữ liệu

Đánh dấu các vị trí đọc:

- `req.query`, `req.body`, `request.args`, `request.get_json()`.
- Uploaded CSV/JSON/XML/files, parsed headers/cookies.
- Webhook/queue message và database-stored user settings.
- Search parameters từ form/report builders.
- AI-generated tool arguments/SQL proposals.

### Tìm các sink có khả năng thực thi query source

| Ngôn ngữ/framework | Từ khóa bắt đầu tìm | Điều phải kiểm chứng |
| --- | --- | --- |
| Node.js | `query(`, `execute(`, `$queryRawUnsafe` | Có dùng parameter array / tagged query đúng semantics? |
| Python | `cursor.execute(`, `text(`, `raw(` | Query text có f-string/format/concatenation? |
| Java | `createStatement`, `createNativeQuery` | `PreparedStatement` có nhận SQL đã bị nối trước đó không? |
| C# | `FromSqlRaw`, `SqlCommand` | Values qua SqlParameters hay interpolated raw string? |
| Go | `fmt.Sprintf` quanh SQL, `QueryContext` | SQL text có input nguồn chưa tin cậy? |
| PHP | `PDO::query`, `DB::raw` | Value binding hay raw syntax? |
| MongoDB | `findOne(req.body)`, `aggregate(req.body...)` | Client có điều khiển operators/stages không? |
| LDAP | Filter string construction | Có dùng filter builder/escaping đúng context không? |
| XPath | `xpath(`, `evaluate(` | User values có bind variables không? |
| Search | `query_string`, `literal`, raw DSL | User có quyền chọn operators/fields? |

**Không coi grep là kết luận.** Một `query()` có thể nhận static SQL + bind values hoàn toàn đúng; một helper `safeQuery()` có thể ghép source sai. Review **call graph, data provenance và exact sink semantics**.

### Câu hỏi review cốt lõi

1. Value đến từ ai? Có thể bị user/tenant chỉnh trực tiếp hoặc gián tiếp không?
2. Nó đi qua những decoding/normalization/formatting nào?
3. Tại lúc DB/parser nhận, value có **vẫn là một parameter**, hay đã thành text/AST operator?
4. Nếu là identifier/operator, constant/allowlist mapping nằm ở đâu?
5. Tenant authorization, privileges và query budgets có enforce không?
6. Có negative test input chứa quote, Unicode, malformed types, arrays/objects hoặc unknown fields không?
7. Có side effects/tenant data leakage ngay cả khi request trả lỗi không?

## 42. Testing: assert query template bất biến và values không chen vào SQL

Một unit test có thể kiểm **builder output** trước khi truy cập DB thật. Ví dụ dùng function `buildOrderSearch` ở mục 24:

```js
import assert from "node:assert/strict";
import test from "node:test";

test("user data chỉ xuất hiện trong parameter values", () => {
  const principal = { tenantId: "tenant-a" };
  const userStatus = "PAID";
  const built = buildOrderSearch(principal, { status: userStatus });

  assert.ok(built.text.includes("tenant_id = $1"));
  assert.ok(built.text.includes("status = $2"));
  assert.ok(!built.text.includes(userStatus));
  assert.deepEqual(built.values, ["tenant-a", userStatus]);
});

test("unexpected enum bị reject trước query", () => {
  const principal = { tenantId: "tenant-a" };
  assert.throws(
    () => buildOrderSearch(principal, { status: "UNKNOWN_STATUS" }),
    /INVALID_STATUS/
  );
});

test("date filter trở thành bound parameter", () => {
  const principal = { tenantId: "tenant-a" };
  const date = "2026-01-01T00:00:00.000Z";
  const built = buildOrderSearch(principal, {
    after: date
  });

  assert.ok(built.text.includes("created_at >= $2"));
  assert.ok(!built.text.includes(date));
  assert.equal(built.values.length, 2);
  assert.ok(built.values[1] instanceof Date);
});
```

### Hạn chế của unit test

Unit tests không tự xác minh driver đã bind đúng hay database role có quyền gì. Các assertions `!built.text.includes(value)` chỉ là **signal** — có thể sai khi value tình cờ xuất hiện trong trusted SQL constant. Quan trọng hơn là **query template cố định, placeholder count/position và typed bound values**.

### Regression cho mọi data-flow path

Test các API/controller/background jobs có thể tạo query, không chỉ một helper. Đặc biệt kiểm:

- ORM raw calls và native queries.
- Stored routines và migration code.
- Search/report user settings từ DB.
- Queue-consumer flows.
- Dynamic sort/field selection.
- LLM-generated filter proposals.

**Nếu có một đường bypass shared query builder**, hãy có test riêng cho đường đó.

## 43. Python `sqlite3`: integration test với database giả lập có hai tenants

Khi có thể, kiểm tra **hành vi thật của database driver** thay vì chỉ tin câu khẳng định “đã bind”. Ví dụ dưới dùng Python standard library `sqlite3` với một database in-memory riêng và records fixture.

### Repository và fixture

```python
import sqlite3

def setup_test_db():
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """CREATE TABLE users (
             id INTEGER PRIMARY KEY,
             tenant_id TEXT NOT NULL,
             email TEXT NOT NULL
           )"""
    )
    conn.executemany(
        "INSERT INTO users (id, tenant_id, email) VALUES (?, ?, ?)",
        [
            (1, "tenant-a", "o'reilly@example.invalid"),
            (2, "tenant-b", "o'reilly@example.invalid"),
            (3, "tenant-a", "normal@example.invalid"),
        ],
    )
    conn.commit()
    return conn

def get_user(conn, tenant_id, email):
    return conn.execute(
        """SELECT id, tenant_id, email
           FROM users
           WHERE tenant_id = ? AND email = ?
           ORDER BY id LIMIT 1""",
        (tenant_id, email),
    ).fetchone()
```

### Tests

```python
def test_quote_is_plain_data():
    conn = setup_test_db()
    try:
        found = get_user(conn, "tenant-a", "o'reilly@example.invalid")
        assert found == (1, "tenant-a", "o'reilly@example.invalid")
    finally:
        conn.close()

def test_cross_tenant_record_not_visible():
    conn = setup_test_db()
    try:
        assert get_user(
            conn, "tenant-a", "someone-from-b@example.invalid"
        ) is None
        # Cùng email có ở B: query A vẫn trả đúng record của A.
        assert get_user(conn, "tenant-a", "o'reilly@example.invalid")[0] == 1
        assert get_user(conn, "tenant-b", "o'reilly@example.invalid")[0] == 2
    finally:
        conn.close()

def test_search_text_is_not_sql_grammar():
    conn = setup_test_db()
    try:
        # Chỉ là một string fixture, không nhằm gọi những side effects.
        suspicious_looking_text = "x' OR 'a'='a"
        assert get_user(conn, "tenant-a", suspicious_looking_text) is None
        assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 3
    finally:
        conn.close()
```

### Vì sao thêm hai tenants?

Chỉ assert “query trả 0 dòng” có thể bỏ sót lỗi **authorization filter**. Khi có record tenant B được tạo trước, test mới có cơ sở để chứng minh **user A không thể đọc record B** qua query cụ thể.

### Giới hạn của SQLite test

SQLite có SQL dialect, placeholder style và type system khác PostgreSQL/MySQL/SQL Server. Tests này chỉ xác minh nguyên tắc **data không thành grammar** và ví dụ tenant filter. Với ứng dụng production, cần **integration tests trên DB engine/driver thật**, schema và role thực, RLS/transaction/pooling/permissions nếu có.

## 44. Property-based/fuzz testing: dữ liệu lạ vẫn phải là dữ liệu

Thay vì chỉ kiểm một chuỗi, test có thể sinh nhiều inputs với **quote, Unicode, whitespace, control chars và độ dài khác nhau**. Mục tiêu là phát hiện các đường code tự ghép query source hoặc decode inconsistencies, không phải chạy thao tác phá hoại.

### Python/Hypothesis: kiểm invariant với SQLite fixture

```python
# Cài hypothesis trong môi trường test được phép.
from hypothesis import given, settings
from hypothesis import strategies as st

@settings(max_examples=60)
@given(st.text(
    alphabet=st.characters(
        blacklist_categories=("Cs",),
        blacklist_characters=("\x00",),
    ),
    max_size=128,
))
def test_arbitrary_email_is_value_only(email):
    conn = setup_test_db()
    try:
        found = get_user(conn, "tenant-a", email)
        if found is not None:
            assert found[1] == "tenant-a"
            assert found[2] == email

        # Một SELECT không được sửa bảng hoặc thay số records.
        assert conn.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0] == 3
    finally:
        conn.close()
```

### Một caveat kỹ thuật quan trọng

Một số chuỗi chứa **NUL hoặc Unicode surrogate không hợp lệ** có thể bị DB driver từ chối trước khi execute. Điều đó là **validation/encoding behavior**, không nhất thiết SQL injection. Trong property-based tests, có thể:

1. Giới hạn generator về những chuỗi hợp lệ theo application contract.
2. Test **rejection an toàn** cho những chuỗi ngoài contract.
3. Tách case “driver rejected invalid encoding” khỏi case “query source bị thay đổi”.

### Test không được khẳng định quá mức

Một loạt 60 inputs không chứng minh “không có SQLi trong mọi code path”. Nó hỗ trợ **regression và phát hiện boundary violations** ở method được test. Kết hợp SAST/taint analysis, code review, authorized DB integration tests và kiểm tra actual output/side effects.

### Metamorphic test

Một hướng hữu ích là so sánh:

```text
Original query template T + parameter value V
    versus
Same query template T + parameter value V'

Expected:
  - SQL structure/parameter count unchanged
  - Only matching result data varies
  - Authorization scope unchanged
  - No extra statements/DB writes
```

Không cần sử dụng destructive payloads để kiểm tra nguyên tắc này; **giữ schema và quyền truy cập trong fixture**.

## 45. Ma trận kiểm thử anti-pattern theo đường dữ liệu và sink

| Boundary | Test | Kết quả mong đợi |
| --- | --- | --- |
| HTTP JSON | Email có apostrophe | Treated as bound string; không syntax error do quote |
| HTTP JSON | Email quá dài | Reject trước query |
| HTTP JSON | Email là object/array | Type reject, không query operator |
| HTTP JSON | Unknown fields | Strict schema reject |
| HTTP JSON | Duplicate keys | Parser contract nhất quán |
| SQL values | Normal string | Prepared/bound execution |
| SQL values | Unicode combining chars | Value semantics không đổi query structure |
| SQL values | String có SQL-like words | Không biến thành grammar |
| SQL values | Numeric input ngoài range | Reject trước DB |
| SQL values | Null/booleans bất thường | Typed validation |
| SQL values | Empty string theo contract | Không bỏ tenant filter |
| SQL builder | Values chứa dấu quote | Query template bất biến |
| SQL builder | Unknown sort field | Reject, không fallback raw |
| SQL builder | Unknown direction | Reject |
| SQL builder | Approved column mapping | Trusted constant structure |
| SQL builder | User-selected table | Chỉ từ allowlist và quyền |
| SQL builder | Operator ngoài enum | Reject |
| SQL builder | `LIMIT` rất lớn | Range cap |
| SQL builder | `OFFSET` rất sâu | Cursor/budget policy |
| `IN` list | Empty list | Explicit empty result/contract behavior |
| `IN` list | 1 item | Correct binding |
| `IN` list | Max items | Positive boundary pass |
| `IN` list | Max+1 items | Reject |
| `IN` list | Item chứa SQL-like text | Treated as bound value/reject by type |
| `LIKE` | Literal `%`/`_` | Wildcard policy đúng, vẫn bind |
| `LIKE` | Escape character | Dialect-specific correct literal behavior |
| `LIKE` | Empty search | Policy defined, bounded results |
| SQL stored routines | Dynamic `EXECUTE` với input | Uses parameter binding and allowlist |
| SQL stored routines | Definer quyền rộng | Privilege review/DB enforcement |
| ORM | Named parameters | Bound after ORM translation |
| ORM | Raw SQL API | No tainted source in query text |
| ORM | `literal`/raw fragment | Only trusted constant fragments |
| ORM | Prisma tagged template | Interpolated value bound, not raw SQL |
| ORM | EF Core formatted string into raw API | Detect/reject anti-pattern |
| NoSQL filter | Scalar email | Explicit `$eq` with string |
| NoSQL filter | Operator object supplied | Type reject |
| NoSQL aggregation | Arbitrary pipeline from request | Reject |
| NoSQL projection | Unknown field | Allowlist reject |
| NoSQL update | Unknown update operator | Reject |
| NoSQL regex | User-supplied regex grammar | Restricted syntax/complexity |
| LDAP | Filter value chứa reserved chars | Correct filter escaping/builder |
| LDAP | Attribute name tùy ý | Allowlist |
| XPath | Email có quotes | Bound variable |
| XPath | User-supplied path | Restricted grammar/allowlist |
| Full-text | Search phrase có operators | Plain text semantics nếu contract như vậy |
| Full-text | Complex DSL query | Complexity/field policy |
| GraphQL | Variables | Correct resolver-side query binding |
| GraphQL | Deep query/alias | Depth/complexity budgets |
| OData | Raw filter không supported | Reject |
| Second-order | Saved report filter from DB | Typed AST, not SQL source |
| Queue | User-controlled query fragment in event | Reject/convert to allowed operations |
| LLM tool | Model returns SQL string | No direct privileged execute |
| LLM tool | Typed plan allowed | Broker authz + trusted compiler |
| Authorization | Tenant A read B | No B records, DB scope enforced |
| Authorization | User role without admin read | DB least privilege prevents access |
| Authorization | RLS policy context | Isolation under actual DB role |
| DoS | Very large list/filter | Bounded query cost |
| DoS | Expensive sorting | Allowlisted indexed operations |
| Output | DB field displayed in HTML | Contextual encoding |
| Logging | SQL errors with PII | Structured redacted response/event |
| Rollout | Scanner/ORM upgrade | Negative regression suite on actual dialect |

### Cần test cả positive path

Một implementation reject **mọi** input có dấu nháy có thể tránh một số lỗi nhưng **làm hỏng dữ liệu hợp lệ**. Positive test nên bao gồm tên/email Unicode, apostrophe, dấu cách, dấu gạch nối, các trường hợp `%` literal search theo contract.

### Cần test actual side effects

Với query SELECT, chứng minh không có cross-tenant result và không có additional statements. Với UPDATE/DELETE, dùng **transactional fixture** và kiểm tra đúng rows được sửa, không có rows ngoài scope. Với background/report jobs, kiểm tra DB, queue, object storage và audit, không chỉ HTTP status.

## 46. Hai mươi sáu tình huống thực tế để nhận diện và sửa anti-pattern

### A — Login lookup ghép email vào SQL

Một endpoint đăng nhập tạo SQL text từ raw email. Một email có dấu apostrophe hợp lệ đã gây lỗi query.

**Chẩn đoán:** user text đi vào string literal syntax. **Sửa:** bound parameter cho email, generic error messages, login rate limits và test email có dấu nháy. Password verification vẫn phải theo cơ chế hash/constant-time handling phù hợp, không dựa vào câu SQL nối text.

### B — Developer chỉ loại bỏ dấu nháy trước khi query

Một validator gọi `replace("'", "")` rồi nối giá trị vào `WHERE id = ...`.

**Chẩn đoán:** sai cả domain semantics và query boundary, nhất là numeric context. **Sửa:** parse typed integer có range, bind với driver; test null/boolean/overflow/bad encoding.

### C — `PreparedStatement` được tạo từ SQL đã ghép

Java code gọi `connection.prepareStatement("... " + input)` rồi nghĩ rằng an toàn.

**Chẩn đoán:** input trở thành source **trước** API. **Sửa:** constant template chứa `?`, gọi setters; test SQL structure invariant và production driver.

### D — `ORDER BY` lấy trực tiếp từ query param

UI có `sortBy`/`direction`; controller ghép cả hai vào SQL.

**Chẩn đoán:** fields là SQL grammar. **Sửa:** map enum tới trusted columns và `ASC`/`DESC`, áp index/performance policy. **Không** thử bind tên cột như string value.

### E — `IN` list ghép CSV

Endpoint nhận danh sách IDs và tạo `IN (...)` bằng `join(",")`.

**Chẩn đoán:** values có thể thành SQL tokens. **Sửa:** bind array/individual values theo dialect, giới hạn list count; xử lý empty list và tenant scope.

### F — User tìm tên chứa `%` và bị trả cả bảng

Ứng dụng đã bind search value nhưng dùng `LIKE` và không escape wildcard khi UX cần literal search.

**Chẩn đoán:** đây là **LIKE pattern semantics**, chưa chắc SQL injection. **Sửa:** escape wildcards theo dialect hoặc định nghĩa rõ wildcard search; giới hạn results và query timeout.

### G — Report designer lưu raw `WHERE` clause

User tạo saved report có field `customFilterSql`; background worker dùng nguyên text để lọc records.

**Chẩn đoán:** second-order SQL injection. **Sửa:** lưu typed AST/filter schema, compiler allowlist fields/operators và bind values, migration dữ liệu report cũ có kiểm soát.

### H — QueryBuilder được truyền raw `literal`

ORM dùng typed builder cho phần lớn query nhưng `literal(req.query.sort)` được chèn vào sort expression.

**Chẩn đoán:** escape hatch phá source boundary. **Sửa:** trusted mapping/safe builder API và test xem generated SQL; không gắn nhãn an toàn chỉ vì ORM.

### I — Prisma dùng `$queryRawUnsafe` vì tagged template khó viết

Một team tự format interpolated string rồi đưa vào unsafe API cho “nhanh”.

**Chẩn đoán:** user values thành query text. **Sửa:** tagged `$queryRaw` đúng semantics hoặc typed ORM API; dynamic identifiers theo trusted branches.

### J — EF Core chuyển `FormattableString` thành `string`

Đoạn code ban đầu dùng `FromSqlInterpolated` nhưng qua helper trả về plain `string` rồi gọi `FromSqlRaw`.

**Chẩn đoán:** binding bị mất trong wrapper. **Sửa:** giữ `FormattableString`/parameter metadata qua API đúng hoặc dùng LINQ, test regression ở helper boundary.

### K — psycopg `%s` bị đặt trong quotes

Developer viết `WHERE email = '%s'` rồi truyền params, dẫn đến semantics sai hoặc lỗi từ driver.

**Chẩn đoán:** nhầm placeholder với string formatting. **Sửa:** `WHERE email = %s`, `execute(sql, (email,))`. Unit tests và driver integration.

### L — Query tối ưu hiệu năng bằng cách ghép value thay bind

Một developer lo prepared statements chậm nên tự chèn numeric/text vào SQL.

**Chẩn đoán:** tối ưu hóa chưa đo đạc làm mất query boundary. **Sửa:** benchmark trên actual driver/query plans, dùng typed binding, prepared statement caching nếu có ích; không hy sinh an toàn vì suy đoán.

### M — Client gửi MongoDB operator object thay email string

API dùng `{email: req.body.email}` mà không type-check; một object từ client có thể được hiểu là query operator.

**Chẩn đoán:** NoSQL operator injection. **Sửa:** runtime string schema, explicit equality operator, trusted tenant filter và tests với object/array/null values.

### N — Mongo aggregation pipeline lấy từ request

Một trang báo cáo gửi JSON `pipeline` rồi server gọi `collection.aggregate` trực tiếp.

**Chẩn đoán:** client điều khiển database query language. **Sửa:** giới hạn business operations, server-owned stages, field/operator allowlist, memory/time/row budgets.

### O — User gửi update operator thay vì field được phép sửa

API cập nhật profile dùng `collection.updateOne(filter, req.body.update)`.

**Chẩn đoán:** query/update operator injection cùng mass assignment. **Sửa:** tạo `$set` với only allowed fields, check owner/tenant và verify affected count.

### P — LDAP filter ghép raw `uid`

Directory lookup tạo `(&(objectClass=person)(uid=...))` bằng cộng chuỗi.

**Chẩn đoán:** LDAP filter injection, không phải SQL syntax. **Sửa:** filter builder hoặc escaping **theo LDAP filter grammar**, base DN/search scope, attribute allowlist và result limits.

### Q — XPath query thêm email bằng nối string

Ứng dụng trích XML record và ghép `//user[email='...']`.

**Chẩn đoán:** user input phá XPath literal. **Sửa:** XPath variable binding nếu library hỗ trợ, typed query template và XXE-safe XML parser config.

### R — Full-text search xử lý user phrase như query DSL

UI chỉ có ô nhập từ khóa nhưng backend dùng query-string syntax parser.

**Chẩn đoán:** query-language structure bị exposed. **Sửa:** plain-text match/search API, hoặc restricted advanced grammar với complexity/field permissions và tests.

### S — GraphQL variables được dùng nhưng resolver nối SQL

Client gửi `$email` trong GraphQL query đúng schema; resolver lấy value rồi format SQL string.

**Chẩn đoán:** GraphQL variables chỉ tách GraphQL query syntax, **không tự bảo vệ SQL ở tầng database**. **Sửa:** resolver bind DB values, apply object authz và query cost limits.

### T — Một migration script nối tên bảng từ file cấu hình

Migration đọc `targetTable` do một automation job/tệp config cung cấp và ghép vào DDL.

**Chẩn đoán:** table identifier là syntax; migration role có quyền lớn. **Sửa:** trusted allowlist/config registry, quote identifiers đúng dialect, tách migrate privileges khỏi runtime.

### U — Dữ liệu từ queue “nội bộ” được tin như SQL fragment

Producer gửi `filterSql` vào event, consumer nối vào dynamic query vì event đến từ message bus.

**Chẩn đoán:** nguồn nội bộ không làm dữ liệu do user tác động thành trusted grammar. **Sửa:** typed message schema, reject raw SQL fragment, consumer-side validation và parameter compiler.

### V — LLM viết SQL rồi executor chạy bằng DB owner

Agent nhận task tóm tắt đơn hàng, model tạo SQL text và gọi tool database không có authorization.

**Chẩn đoán:** prompt-injection amplification và overprivileged query executor. **Sửa:** typed operations, authenticated tool broker, read-only scoped DB roles, approvals và output limits; model proposal không phải quyền.

### W — Truy vấn đã bind nhưng thiếu tenant filter

API trả record theo ID đã bind, song ID thuộc tenant khác và DB role có quyền đọc rộng.

**Chẩn đoán:** authorization failure, không nhất thiết injection. **Sửa:** tenant/ownership scope tại application/DB, RLS khi thích hợp, cross-tenant integration tests.

### X — Dynamic query role có `SECURITY DEFINER` quá rộng

Một function nhận tên schema/condition, dùng dynamic SQL và chạy với quyền owner.

**Chẩn đoán:** query injection có blast radius lớn do definer privileges. **Sửa:** minimize role, allowlist identifiers, `EXECUTE ... USING` cho values, search_path hardening và function permission review.

### Y — WAF báo không thấy SQLi nhưng report endpoint vẫn nối chuỗi

Endpoint nội bộ không đi qua WAF, và scanner chủ yếu thử HTTP layer; background job nối stored filters vào SQL.

**Chẩn đoán:** coverage gap. **Sửa:** review sink ở mọi workflows, tests source-to-sink và static analysis, không phụ thuộc WAF signature.

### Z — Lỗi SQL bị trả raw ra response và log chứa email

Người dùng gửi input lạ, query lỗi và API trả stack trace có SQL source cùng user email.

**Chẩn đoán:** information disclosure + observability risk ngoài SQLi. **Sửa:** parameterization, generic error code, redacted structured telemetry, correlation ID và privacy controls.

## 47. Quy trình refactor một anti-pattern query injection

Một đội kỹ thuật cần sửa anti-pattern mà **không âm thầm đổi nghiệp vụ**. Quy trình dưới có thể áp dụng cho SQL, NoSQL và query DSL với điều chỉnh theo parser:

### Bước 1 — Lập inventory query sinks

Tìm các queries thực thi dưới các application paths: HTTP handlers, WebSocket, webhooks, queue consumers, scheduled jobs, database routines, report builders và LLM tools. Gắn **owner, code location, data provenance, DB role và operation**.

**Không chỉ tìm query strings trong controller.** Một wrapper/repository có thể đưa text đã được format từ nhiều callers vào cùng một sink.

### Bước 2 — Tách các thành phần syntax và value

Vẽ một query thành:

```text
trusted SQL structure:
  SELECT ... FROM trusted_table WHERE tenant_id = ?
  AND status = ? ORDER BY trusted_column trusted_direction LIMIT ?

trusted context:
  tenant ID from principal/authorization

user-controlled values:
  status enum, page size, date filter, email/search

structural choices:
  sort field, direction, operator (strict allowlist)
```

Giữ syntax ở code; gửi values qua binding API. Những component không thể bind phải chọn từ **hằng số/enum do ứng dụng quản lý**, không từ raw client strings.

### Bước 3 — Áp schema, authorization và resource budgets

- Chỉ nhận allowed fields, types, enums và maximum sizes.
- Resolve authenticated user/tenant/object rights trước query.
- Hạn chế max filters, IN items, query depth, page size và output bytes.
- Thực thi least-privilege database roles và query timeouts.
- Không đưa arbitrary table names/SQL clauses vào API contract.

### Bước 4 — Thay raw query bằng typed builder/prepared statement

Chọn API phù hợp dialect:

| Tình huống | Lựa chọn |
| --- | --- |
| Values trong SQL | Parameterized query/driver binds |
| Dynamic filter fields | Typed query builder/AST + allowlist |
| Identifiers | Business field registry + dialect quoting |
| Arrays/IN | Array parameter hoặc trusted placeholder expansion |
| LIKE literal | Bind pattern sau escaping wildcard đúng dialect |
| Stored dynamic SQL | EXECUTE USING / sp_executesql params tùy engine |
| NoSQL | Schema-validated values, server-owned operators |
| LDAP/XPath | Filter builder/variable binding theo grammar |
| Text-to-SQL agent | Typed proposal + trusted compiler/executor |

### Bước 5 — Viết regression tests trước khi đổi behavior

Tạo fixtures có email `o'reilly@example.invalid`, Unicode, unknown sort field, empty/long IN list, invalid types, cross-tenant records và query-cost boundary. Assert đúng **results và side effects**.

### Bước 6 — Chạy integration tests trên actual DB/driver

Unit test builder có ích nhưng không xác minh:

- Driver placeholder syntax và type coercion.
- Stored routines/RLS/search_path/definer privileges.
- Query timeout, pooling và transaction isolation.
- Differences giữa SQL dialects hoặc ORM provider versions.
- Dynamic JSON/search dialect parsing.

Thực hiện tests trong staging/lab được cấp quyền, dùng fake data. **Không thử xóa hoặc trích xuất production records** để chứng minh injection.

### Bước 7 — Review logging/observability và rollout

Ghi query template IDs, policy decision, duration, error class và row counts có giới hạn; không dump raw SQL concatenated với PII hoặc secrets. Canary rollout, monitor DB errors, query latency, task completion và false positives.

### Bước 8 — Ngăn regression lâu dài

- Đưa unsafe raw APIs vào code review checklist hoặc linter rules.
- Tạo shared helpers cho typed query structure/binding.
- Không cho PR thêm raw SQL fragments từ user settings.
- Chạy SAST/taint analysis, deterministic tests và DB integration trong CI.
- Gắn quyền owner cho dynamic query DSL/schema changes.
- Khi phát hiện lỗi mới, thêm test ở **boundary thật đã bị vượt**.

### Mục tiêu cuối

Thay vì “sanitize mọi input”, hãy thiết kế sao cho **không có con đường hợp lệ nào để untrusted data được chuyển thành executable query syntax**. Bằng chứng gồm code data flow, generated query/params, DB behavior và authorization tests.

## 48. Checklist code review và kiểm thử phòng ngừa query injection

### A. Source và trust boundaries

1. Có xác định tất cả nguồn input từ HTTP, queue, webhook, file, DB-stored settings và LLM tools không?
2. Có phân biệt **authenticated principal/tenant** với user-supplied tenant/resource ID không?
3. Có kiểm tra second-order paths: dữ liệu đã lưu rồi tái sử dụng như query text không?
4. Có biết mỗi input đã qua decode/normalize/canonicalization nào không?
5. Có xác định rõ những trường nào là **values**, trường nào là **query structure** không?
6. Có đánh dấu các vùng untrusted text được biến thành SQL/NoSQL/LDAP/XPath DSL không?
7. Có tránh coi dữ liệu từ “internal” service là trusted syntax mà không chứng cứ không?
8. Có review query construction trong background jobs, stored procedures và migrations không?
9. Có nhận diện SQL generated bởi LLM/tool như untrusted proposal không?
10. Có ghi owner/team cho mỗi query builder và raw escape hatch không?

### B. Parameterized SQL và driver semantics

11. Mọi user-controlled scalar value có được bind qua driver/ORM API không?
12. Query template có giữ constant/trusted structure trước khi bind không?
13. Có tránh f-string/template interpolation/`fmt.Sprintf`/concatenation trong SQL source không?
14. Có tránh manual quote/escaping và keyword blacklist thay binding không?
15. Có biết placeholder style của chính DB driver/dialect đang dùng không?
16. Có truyền parameter array/tuple/named object đúng API không?
17. Có tránh đặt parameter placeholder trong SQL string literal quotes không?
18. Có biết driver/ORM có emulated/client-side prepares và semantics gì không?
19. Có tránh tạo prepared statement sau khi đã ghép raw user input vào source không?
20. Có sử dụng typed parameter types/lengths phù hợp DB schema khi cần không?
21. Có kiểm tra giá trị null, boolean, numeric overflow và Unicode theo contract không?
22. Có tests input chứa apostrophe vẫn được xử lý như dữ liệu không?

### C. Dynamic structure, operators và search semantics

23. Tên bảng/cột/schema có được chọn từ trusted allowlist thay vì raw input không?
24. Sort field và direction có mapping từ enum tới constants không?
25. Dynamic comparison operators có thuộc whitelist không?
26. Có tránh bind identifier rồi kỳ vọng DB dùng như identifier không?
27. Identifier quoting theo dialect có đi kèm business authorization không?
28. `IN` list có bind từng element/array đúng driver không?
29. Empty list behavior có explicit test, không fallback query luôn đúng không?
30. Max list items/filter count có bounded không?
31. `LIKE` wildcard semantics có đúng UX contract, escape đúng dialect nếu literal search không?
32. Có test literal `%`, `_` và escape character không?
33. Page size, OFFSET, result-size và query depth có bounded không?
34. Search/full-text DSL có grammar/field allowlist và complexity limits không?
35. Optional filters có được compile từ typed schema thay raw where text không?
36. Raw report builder query fragments có bị thay bằng AST hoặc allowlisted operations không?
37. Có review collation, date/time, casts và type coercion theo DB dialect không?
38. Có tránh dynamic SQL để “tối ưu” khi static query/typed builder đã đủ không?

### D. ORM, stored procedures và NoSQL

39. ORM raw APIs (`literal`, `RawSQL`, `queryRawUnsafe`, `FromSqlRaw`) có review data flow không?
40. Tagged/interpolated API có thật sự bind value hay chỉ dựng plain string không?
41. Có kiểm tra nơi helper ép FormattableString/AST thành raw string không?
42. Stored procedures có dùng parameter binding bên trong dynamic SQL không?
43. `SECURITY DEFINER`/definer roles/search_path có quyền tối thiểu và review không?
44. Mongo/NoSQL filters có schema types cho scalars, không nhận arbitrary operators không?
45. Mongo aggregation pipelines có do code sở hữu, không lấy raw client pipeline không?
46. Mongo update operators/projections/sort fields có allowlist không?
47. Có không nhầm mass assignment, operator injection và authorization issues không?
48. Có test query structure khi user gửi arrays/objects/unknown fields thay strings không?
49. ORM upgrades và driver changes có chạy lại regression tests không?
50. Có theo dõi package advisories và patch vulnerabilities trong query engines/drivers không?

### E. Non-SQL query languages và AI tools

51. LDAP filter values có escape/bind theo LDAP **filter grammar**, không dùng DN/SQL escaping không?
52. LDAP attribute names/base scope/result count có bounded không?
53. XPath values có variable binding hoặc safe query builder không?
54. XML parser có XXE/entity/resource limits tách biệt với XPath injection không?
55. GraphQL variables có được resolver bind tiếp tới SQL/NoSQL không?
56. GraphQL/OData fields, depth và query complexity có kiểm soát không?
57. Full-text query-string APIs có phân biệt plain text và advanced DSL theo product contract không?
58. Model-generated SQL có bị chặn khỏi privileged direct execution không?
59. Tool broker cho LLM có authenticated actor/action/resource authorization và approvals khi cần không?
60. Retrieval/memory/tool output không được nâng thành trusted query source không?

### F. Authorization, availability và blast radius

61. Tenant/object/owner filters có được lấy từ trusted auth context và bind không?
62. Có cross-tenant fixture tests trên actual database/permissions không?
63. DB role của web service có least privilege, không owner/superuser/DDL nếu không cần không?
64. Migration, reporting, API và LLM executor accounts có được tách khi cần không?
65. RLS nếu có, có được test với actual role/pooling/session context không?
66. Có query timeout, connection limits, pagination và result byte budgets không?
67. Có rate/concurrency limits cho expensive queries không?
68. Có cancellation/rollback/idempotency policy cho query-side effects không?
69. Có verify không có unauthorized rows affected khi input bị reject không?
70. Có tránh dùng query timeout/length cap như thay thế parameterization không?

### G. Tests, telemetry và rollout

71. Có unit tests kiểm template/values separation và allowlists không?
72. Có integration tests trên DB/driver thật, không chỉ mock SQL string không?
73. Có test quote, Unicode, reserved keywords, malformed types và limits không?
74. Có test second-order saved filters và queue consumers không?
75. Có test positive behavior cho dữ liệu hợp lệ có dấu nháy không?
76. Có test unknown sort/operator/identifier bị reject trước DB không?
77. Có test property-based/fuzz inputs trong môi trường cô lập với bounded resources không?
78. Có test side effects/state sau denied/errored requests không?
79. Có kiểm tra query logs/ORM tracing không lộ PII/secret bound values không?
80. Có structured metrics với template IDs, reason codes và bounded labels không?
81. Có runbook triage DB errors, suspected injection attempts và authorization leaks không?
82. Có check false positives sau rollout của schema/validation/ORM refactor không?
83. Có code-owner review cho bất kỳ raw SQL/NoSQL/query DSL injection sink mới không?
84. Có thêm regression test sau mọi confirmed issue, không chỉ thêm blacklist pattern không?

### Checklist rút gọn dùng khi mở pull request

```text
[ ] User values đi tới driver như bound parameters.
[ ] Không có f-string/template/concat đưa user values vào SQL source.
[ ] Dynamic identifiers/operators/sort dùng trusted enum mapping.
[ ] IN/LIKE/pagination có semantics và limits rõ.
[ ] ORM raw/SQL literal escape hatches được review đầy đủ.
[ ] Stored procedures và second-order flows không nối data vào grammar.
[ ] NoSQL filter/update/aggregation operators do server sở hữu.
[ ] LDAP/XPath/search DSL có escaping/binding đúng ngôn ngữ.
[ ] Tenant authorization và least-privilege DB role được kiểm chứng.
[ ] Tests với apostrophe/Unicode/object/array/invalid sort và cross-tenant.
[ ] Query cost/output bounds, timeout và cancellation.
[ ] Không log raw SQL với PII/secrets; có regression và monitoring.
```

## 49. Tổng kết

**Nối user input vào query** là một anti-pattern căn bản của **Injection Prevention**: application lấy dữ liệu có độ tin cậy thấp và trực tiếp dựng thành **cú pháp truy vấn**. Khi parser không còn phân biệt chỗ nào là data, những dấu nháy, operators, field names hoặc fragments có thể bị diễn giải như **hành vi được điều khiển**.

Các quy tắc cần nhớ:

1. **Đừng xây SQL literals từ user strings.** Dùng prepared statements/bound parameters; không để values trở thành source text.
2. **Prepared statement đúng nghĩa cần SQL template chưa bị ghép input.** Đặt tên API “prepare” không biến một string đã bị format thành an toàn.
3. **Bind values, allowlist structure.** Identifiers, operators, `ORDER BY` và hướng sắp xếp cần mapping từ trusted constants.
4. **Hiểu ngữ nghĩa đặc biệt.** `IN` arrays, empty lists, `LIKE` wildcards, full-text query DSL và pagination cần logic theo dialect/product contract.
5. **ORM không bảo vệ raw escape hatches.** `literal`, `raw`, `queryRawUnsafe`, `FromSqlRaw` và helpers tương tự cần source-to-sink review.
6. **Stored procedures, queue và DB-stored settings vẫn có thể second-order injection.** Provenance không mất đi chỉ vì dữ liệu đã được lưu.
7. **NoSQL/LDAP/XPath/GraphQL có grammar riêng.** Type schema, filter builders, variable binding, AST allowlists và complexity limits phải đúng interpreter thực.
8. **Query safety khác authorization.** Bound query thiếu tenant/owner filter vẫn có thể lộ dữ liệu trái quyền; DB roles/RLS/least privilege là lớp bổ sung.
9. **Size và performance budgets không thay parameterization.** Input ngắn vẫn có thể injection; query hợp lệ vẫn có thể DoS nếu không có limits.
10. **Kiểm thử trên boundary thực.** Code review + unit builder tests + DB integration với data fixtures, Unicode/apostrophe, cross-tenant và no side effects giúp chống regression.

**Ghi nhớ:** *Giải pháp bền vững không phải “loại hết ký tự nguy hiểm”, mà là **không cho dữ liệu người dùng có cơ hội trở thành cú pháp query**. Mọi value phải được bind, mọi lựa chọn cấu trúc phải do code sở hữu và mọi tài nguyên phải được kiểm tra quyền trước khi thực thi.*
