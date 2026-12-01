# Column name allowlist: kiểm soát tên cột trong SQL cấu trúc động

> **Chương:** SQL cấu trúc động  
> **Bài học:** Column name allowlist  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — phòng chống injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Module bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này đi sâu vào trường hợp **tên cột SQL phải được chọn động**.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **tên cột là thành phần cú pháp SQL** và thường không thể thay bằng bind parameter như một giá trị trong `WHERE`.
2. Nhận diện vị trí người dùng có thể chi phối tên cột: `ORDER BY`, `SELECT`, `GROUP BY`, `UPDATE SET`, tìm kiếm theo trường và báo cáo động.
3. Thiết kế **column name allowlist** ánh xạ khóa nghiệp vụ công khai sang identifier hoặc biểu thức SQL cố định do server kiểm soát.
4. Kết hợp allowlist cấu trúc với **prepared statement** cho giá trị, validation, kiểm tra phân quyền và giới hạn tài nguyên.
5. Viết kiểm thử chứng minh input không thể thay đổi cấu trúc SQL ngoài những lựa chọn đã khai báo, đồng thời các chức năng hợp lệ vẫn hoạt động.
6. Phân biệt allowlist tên cột với escape/quote identifier, regex ký tự và các kiểm soát bảo mật khác.

## 1. Vấn đề: SQL có phần cấu trúc và phần giá trị

Xét chức năng liệt kê đơn hàng của một tenant, được phép sắp xếp theo ngày tạo hoặc tổng tiền:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = ?
ORDER BY created_at DESC;
```

Trong câu truy vấn này có hai nhóm khác nhau:

- **Dữ liệu:** `tenant_id` là giá trị của điều kiện lọc. Giá trị có thể được truyền bằng placeholder `?` hoặc cú pháp tương ứng của driver.
- **Cú pháp SQL:** `orders`, `tenant_id`, `created_at`, `DESC`, `ORDER BY` là những thành phần quyết định DB thực hiện truy vấn nào và theo thứ tự nào.

Một API có thể cần người dùng chọn `sort=created` hoặc `sort=total`. Nếu lấy nguyên chuỗi `sort` từ request rồi nối vào `ORDER BY`, ứng dụng đã trao cho người dùng quyền ảnh hưởng tới **cấu trúc của lệnh SQL**, vượt quá ý nghĩa “chọn một trong hai kiểu sắp xếp”.

**Column name allowlist** giải quyết đúng tình huống này: từ một **khóa được phép** do client chọn, server tự quyết định **tên cột SQL thực sự**.

## 2. Tại sao không bind tên cột bằng placeholder?

Prepared statement có thể bind các **giá trị**:

```sql
SELECT id, display_name
FROM customers
WHERE email = ?;
```

Nhưng với nhiều DBMS/driver, câu sau **không có nghĩa** “sắp xếp theo tên cột được gửi ở tham số”:

```sql
SELECT id, display_name
FROM customers
ORDER BY ?;
```

Placeholder tại đây đại diện cho **một biểu thức giá trị**, không phải tên cột được parser thay vào cấu trúc SQL. Tùy DBMS, câu truy vấn có thể bị từ chối hoặc đánh giá theo một giá trị hằng cho tất cả hàng, làm kết quả không được sắp xếp theo trường mong muốn.

Tương tự, không dùng `?` hoặc `$1` để thay tên bảng, identifier cột, keyword `ASC`/`DESC` hoặc một mảnh cú pháp tùy ý. Driver không phải “macro thay text”; nó có ranh giới **query structure vs. bound values**.

| Thành phần | Bản chất | Cách phòng vệ phù hợp |
|---|---|---|
| `WHERE email = ?` | Giá trị so sánh | Bind parameter |
| `WHERE tenant_id = ?` | Giá trị định danh tenant | Bind parameter + kiểm tra quyền |
| `LIMIT ?` hoặc `OFFSET ?` (khi DBMS/driver hỗ trợ) | Giá trị số | Kiểm tra kiểu, giới hạn, bind |
| `ORDER BY created_at` | Identifier cột | Chọn cột từ allowlist server |
| `SELECT display_name, created_at` | Danh sách cột | Ánh xạ từng trường được phép; hạn chế lộ dữ liệu |
| `UPDATE customers SET display_name = ?` | Tên cột và giá trị | Allowlist tên cột, bind giá trị |
| `ORDER BY ... ASC` | Keyword hướng sắp xếp | Enum `asc/desc` ánh xạ sang hằng `ASC/DESC` |
| `GROUP BY ...` | Cấu trúc nhóm | Allowlist tên trường/biểu thức nhóm |
| Tên bảng, schema hoặc alias | Identifier/quan hệ dữ liệu | Danh sách cố định hoặc query builder đáng tin; phân quyền theo ngữ cảnh |

**Không thể bind identifier** là lý do cần allowlist, không phải lý do để quay về nối chuỗi tùy ý.

## 3. Ví dụ lỗ hổng: ghép tên cột từ URL

Một API Node.js có chức năng sắp xếp kết quả:

```http
GET /api/customers?sort=created&direction=desc HTTP/1.1
Host: example.test
```

Cách viết dễ mắc lỗi:

```javascript
app.get("/api/customers", async (req, res) => {
  const sql =
    "SELECT id, display_name, created_at FROM customers " +
    "WHERE tenant_id = $1 ORDER BY " + req.query.sort +
    " " + req.query.direction;

  const result = await db.query(sql, [req.user.tenantId]);
  res.json(result.rows);
});
```

Dù `tenant_id` đã được bind bằng `$1`, hai trường `sort` và `direction` vẫn đang được nối vào SQL dưới dạng text. Người gửi request có thể chọn một chuỗi không phải tên cột đơn lẻ, ví dụ một biểu thức hay một đoạn cú pháp SQL. Khi DB parser nhận câu truy vấn hoàn chỉnh, hai giá trị ấy có thể bị diễn giải như **cấu trúc**, không phải dữ liệu.

Đây là SQL injection tại **vị trí identifier/keyword động**. Bảo vệ một phần `WHERE` không tự bảo vệ các vị trí khác.

Một “bản vá” chỉ kiểm tra `sort` gồm chữ, số, dấu gạch dưới vẫn chưa mô tả **cột nào thực sự được phép truy vấn**. Ví dụ `password_hash` có thể là identifier đúng cú pháp, nhưng tuyệt đối không phải một cột được client lựa chọn trong chức năng danh sách khách hàng.

## 4. Giải pháp chuẩn: ánh xạ khóa công khai sang cột cố định

Trước hết xác định hợp đồng API:

| Khóa client | Cột DB được phép | Ý nghĩa nghiệp vụ |
|---|---|---|
| `name` | `display_name` | Sắp xếp theo tên hiển thị |
| `created` | `created_at` | Sắp xếp theo thời gian tạo |
| `total` | `total_amount` | Sắp xếp theo tổng tiền |
| `direction=asc` | `ASC` | Tăng dần |
| `direction=desc` | `DESC` | Giảm dần |

Tên trong request **không cần trùng** tên cột trong DB. Việc tách hai lớp này vừa giúp bảo mật, vừa cho phép đổi schema mà không phá hợp đồng API.

### 4.1. Ví dụ Node.js + PostgreSQL

```javascript
const SORT_COLUMNS = Object.freeze({
  name: "display_name",
  created: "created_at",
  total: "total_amount"
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC"
});

function getAllowed(map, key) {
  return typeof key === "string" &&
         Object.prototype.hasOwnProperty.call(map, key)
    ? map[key]
    : undefined;
}

async function listOrders(db, tenantId, query) {
  const column = getAllowed(SORT_COLUMNS, query.sort);
  const direction = getAllowed(SORT_DIRECTIONS, query.direction);

  if (!column || !direction) {
    throw new Error("Unsupported sort parameters");
  }

  const sql =
    "SELECT id, display_name, created_at, total_amount " +
    "FROM orders WHERE tenant_id = $1 " +
    "ORDER BY " + column + " " + direction + ", id ASC " +
    "LIMIT $2";

  return db.query(sql, [tenantId, 100]);
}
```

Trong ví dụ này:

1. `query.sort` và `query.direction` chỉ dùng làm **khóa tra cứu**.
2. SQL chỉ nhận `column` và `direction` được lấy từ **hằng số do server định nghĩa**.
3. `tenantId` và giới hạn số bản ghi được bind như **giá trị**.
4. `id ASC` là tiêu chí phụ để phân trang/sắp xếp ổn định khi hai hàng trùng khóa chính.

Hệ thống thật cần xác thực/ủy quyền `tenantId` từ phiên đăng nhập đáng tin, không cho caller tự đặt tenant. Đối với ví dụ này, `display_name` là cột của bảng `orders` theo một **schema giả định**; triển khai thực tế phải chỉ dùng những cột tồn tại trong bảng đích hoặc biểu thức đã kiểm soát.

### 4.2. Vì sao phải kiểm tra khóa của chính object?

JavaScript object có thể có các thuộc tính kế thừa trên prototype. Kiểu kiểm tra `if (key in SORT_COLUMNS)` có thể nhận cả những tên không được khai báo trực tiếp trong mapping. Dùng `Object.prototype.hasOwnProperty.call` hoặc `Map` giúp kiểm tra **đúng các lựa chọn đã cấu hình**, tránh đọc các thuộc tính ngoài hợp đồng.

Đừng xem `Object.freeze` tự nó là cơ chế chống injection; nó chỉ giúp ngăn sửa các giá trị cấp đầu của object đó trong một số tình huống. Ranh giới quan trọng là **input không được trở thành SQL text tùy ý**.

## 5. Python: cách làm an toàn với sqlite3

Ví dụ danh sách sản phẩm, hỗ trợ sort theo `name` hoặc `newest`, hướng tăng/giảm:

```python
SORT_COLUMNS = {
    "name": "name",
    "newest": "created_at",
}
SORT_DIRECTIONS = {
    "asc": "ASC",
    "desc": "DESC",
}

def list_products(conn, tenant_id, sort_key, direction, limit=50):
    column = SORT_COLUMNS.get(sort_key)
    order = SORT_DIRECTIONS.get(direction)

    if column is None or order is None:
        raise ValueError("Invalid sorting option")

    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("Invalid page size")

    sql = (
        "SELECT id, name, created_at FROM products "
        "WHERE tenant_id = ? "
        f"ORDER BY {column} {order}, id ASC LIMIT ?"
    )
    return conn.execute(sql, (tenant_id, limit)).fetchall()
```

Chuỗi `f"ORDER BY {column} {order}"` trong ví dụ không đưa giá trị input thô vào SQL: `column` và `order` là **các hằng số được chọn từ mapping nội bộ**. Điều này khác căn bản với `f"ORDER BY {sort_key} {direction}"`.

Cũng cần chú ý: `sqlite3` cho phép bind các giá trị bằng `?`, nhưng **không** dùng `?` để đại diện cho tên cột. Với các driver khác, cú pháp placeholder và khả năng hỗ trợ `LIMIT` có thể khác; nên đối chiếu tài liệu của driver đang dùng.

### Khi nào nên dùng truy vấn cố định?

Nếu chỉ có hai cách sort và query ít phức tạp, có thể viết **hai câu SQL riêng biệt**, chọn câu phù hợp bằng nhánh điều kiện. Cách này tránh sinh SQL động và dễ review hơn. Allowlist là phương án cho trường hợp cần cấu trúc động thực sự, không phải yêu cầu phải ghép câu SQL ở mọi chức năng.

## 6. Identifier quoting và allowlist: không phải một

Một số thư viện cung cấp API quote identifier đúng cú pháp DBMS, chẳng hạn `sql.Identifier` của Psycopg (PostgreSQL), hoặc phương thức tương đương trong query builder. Identifier quoting bảo đảm ký tự bên trong được **biểu diễn như một identifier** thay vì phá vỡ cú pháp.

Tuy nhiên, câu hỏi **“cột có đúng cú pháp identifier không?”** khác với **“client có được phép chọn cột đó không?”**

Ví dụ một schema có cột `email`, `internal_note`, `password_hash`:

- Một thư viện có thể quote được cả ba cột.
- Nhưng API danh sách khách hàng chỉ nên cho client chọn `email` hoặc một cột khác **được công bố**.
- Nếu ứng dụng tự động quote **bất kỳ** tên cột nào người gửi yêu cầu, có thể tránh phá vỡ cú pháp nhưng vẫn để client thực hiện truy vấn trái hợp đồng, thăm dò cột nhạy cảm hoặc gây truy vấn tốn chi phí.

Quy tắc: **allowlist để quyết định quyền chọn cấu trúc; identifier quoting để biểu diễn cấu trúc đó đúng cú pháp**. Hai bước bổ sung cho nhau.

### Psycopg 3: identifier được chọn từ allowlist

```python
from psycopg import sql

SORT_COLUMNS = {
    "name": "display_name",
    "created": "created_at",
}
SORT_DIRECTIONS = {
    "asc": sql.SQL("ASC"),
    "desc": sql.SQL("DESC"),
}

def list_customers(cur, tenant_id, sort_key, direction):
    column = SORT_COLUMNS.get(sort_key)
    order = SORT_DIRECTIONS.get(direction)

    if column is None or order is None:
        raise ValueError("Unsupported sorting option")

    statement = sql.SQL(
        "SELECT id, display_name FROM customers "
        "WHERE tenant_id = %s ORDER BY {} {} LIMIT %s"
    ).format(
        sql.Identifier(column),  # Identifier: cột được phép.
        order                   # SQL keyword từ mapping hằng.
    )

    cur.execute(statement, (tenant_id, 100))
    return cur.fetchall()
```

Trong ví dụ, `sql.Identifier` quote identifier theo quy tắc PostgreSQL; `sql.SQL("ASC")`/`sql.SQL("DESC")` là các keyword **được tạo sẵn trong code**, không phải text client. `tenant_id` và `LIMIT` được bind bằng `%s` theo cơ chế driver.

Cần phân biệt API `sql.SQL(...)` với `sql.Identifier(...)` và `sql.Literal(...)`. Không đặt trực tiếp input người dùng vào `sql.SQL(input)`: nó biểu diễn **một fragment SQL**, không phải bộ lọc cấu trúc an toàn.

## 7. Column allowlist trong ORDER BY: nhiều hơn một cột

### 7.1. Cho chọn nhiều tiêu chí sort

Một API có thể cho client gửi:

```json
{
  "sort": [
    {"field": "status", "direction": "asc"},
    {"field": "created", "direction": "desc"}
  ]
}
```

Không nối các field/direction raw thành SQL. Thay vào đó:

1. Xác minh `sort` là mảng với số phần tử bị giới hạn, ví dụ 1–3.
2. Mỗi phần tử phải là object có đúng các trường mong đợi.
3. Mỗi `field` thuộc allowlist **của chính endpoint**.
4. Mỗi `direction` thuộc enum `asc/desc`.
5. Chuyển từng cặp thành fragment **từ hằng số server**.
6. Thêm tiêu chí phụ xác định thứ tự duy nhất khi phân trang, ví dụ `id ASC`.
7. Giới hạn số tiêu chí và độ phức tạp để tránh truy vấn tốn chi phí.

Với cùng field lặp lại nhiều lần, policy có thể từ chối hoặc loại trùng theo một quy tắc rõ. Đừng dùng `sort.join(",")` trực tiếp trên dữ liệu bên ngoài.

### 7.2. NULLS FIRST/LAST, collation và biểu thức sort

Trong PostgreSQL, `NULLS FIRST`/`NULLS LAST` và `COLLATE` cũng là cấu trúc truy vấn; nếu API cho phép lựa chọn, hãy map từ enum sang hằng SQL được định nghĩa sẵn.

Một cột hiển thị trong UI có thể cần biểu thức cố định, ví dụ:

```sql
ORDER BY LOWER(display_name) ASC
```

Lúc này mapping không nhất thiết là **một identifier**; có thể là **một lựa chọn sort expression cố định, được audit**:

```python
SORT_EXPRESSIONS = {
    "name": "LOWER(display_name)",
    "created": "created_at",
}
```

Tuy nhiên, không được lấy một biểu thức từ client rồi coi nó như “tên cột”. Một biểu thức SQL được định nghĩa trong code cần được review, có giới hạn hiệu năng và nếu có thể nên xây bằng AST/query builder thay vì chuỗi tự do.

### 7.3. Phân trang ổn định

Nếu nhiều bản ghi trùng `created_at`, chỉ `ORDER BY created_at DESC` có thể khiến thứ tự giữa các bản ghi trùng không ổn định. Khi dùng `LIMIT`/`OFFSET` hoặc keyset pagination, nên có tie-breaker xác định như `id`, và bảo đảm index, chiều sort và logic cursor phù hợp. Đây là **tính đúng đắn và ổn định của kết quả**, không phải bản thân phòng chống SQLi, nhưng ảnh hưởng chất lượng API sau khi sửa lỗ hổng.

## 8. Dynamic SELECT: tên cột cũng là ranh giới dữ liệu

Một endpoint export cho phép chọn trường:

```http
GET /api/customers/export?fields=id,name,created HTTP/1.1
Host: example.test
```

Nếu ghép nguyên chuỗi `fields` vào `SELECT`, client có thể chi phối cấu trúc truy vấn. Ngay cả khi escape/quote identifier đúng, client vẫn có thể chọn cột **không được phép xuất** nếu không có allowlist.

Ví dụ Node.js + PostgreSQL:

```javascript
const EXPORT_COLUMNS = Object.freeze({
  id: "id",
  name: "display_name",
  created: "created_at"
});

function buildExportSql(fields) {
  if (!Array.isArray(fields) ||
      fields.length < 1 || fields.length > 3) {
    throw new Error("Invalid field selection");
  }

  const selected = [];
  const seen = new Set();

  for (const field of fields) {
    if (typeof field !== "string" || seen.has(field) ||
        !Object.prototype.hasOwnProperty.call(EXPORT_COLUMNS, field)) {
      throw new Error("Invalid or duplicated export field");
    }
    seen.add(field);
    selected.push(EXPORT_COLUMNS[field]);
  }

  const sql = "SELECT " + selected.join(", ") +
              " FROM customers WHERE tenant_id = $1";

  return sql;  // Gọi db.query(sql, [authorizedTenantId]).
}
```

`selected` chỉ chứa tên cột từ danh sách nội bộ. Nhưng bảo mật dữ liệu còn yêu cầu:

- Allowlist phải được **thu hẹp theo vai trò/quyền** nếu các vai trò có quyền export khác nhau.
- Không lộ cột nội bộ hoặc PII chỉ vì schema DB có cột đó.
- Chỉ sử dụng `authorizedTenantId` từ nguồn tin cậy, bind điều kiện tenant.
- Xem xét giới hạn số dòng, phân trang, quy tắc export và rủi ro **CSV/formula injection** khi dữ liệu được xuất vào spreadsheet. Đây là rủi ro output sink **khác SQLi** và cần biện pháp theo định dạng.

**Không dùng `SELECT *` như cách tránh thiết kế allowlist** khi chức năng cần hạn chế dữ liệu lộ ra. Nó có thể xuất thêm trường sau thay đổi schema và gây rủi ro quyền riêng tư.

## 9. Dynamic UPDATE: chỉ cho sửa cột có quyền chỉnh sửa

Một API PATCH có thể nhận object các trường cần thay đổi:

```json
{
  "displayName": "Nguyễn An",
  "timezone": "Asia/Ho_Chi_Minh"
}
```

Lỗi thường gặp: lặp qua toàn bộ key từ body và tạo tên cột SQL động, khiến client có thể yêu cầu cập nhật `is_admin`, `tenant_id` hoặc trường không thuộc quyền thao tác. Đây có thể là **mass assignment**, và nếu ghép key thô thì còn có **SQL injection** tại vị trí tên cột.

Ví dụ mô hình xử lý theo allowlist:

```javascript
const EDITABLE_COLUMNS = Object.freeze({
  displayName: "display_name",
  timezone: "timezone"
});

function buildProfileUpdate(changes, profileId, tenantId) {
  if (changes === null || typeof changes !== "object" ||
      Array.isArray(changes)) {
    throw new Error("Expected object");
  }

  const entries = Object.entries(changes);
  if (entries.length < 1 || entries.length > 2) {
    throw new Error("Invalid number of fields");
  }

  const assignments = [];
  const values = [];

  for (const [key, value] of entries) {
    if (!Object.prototype.hasOwnProperty.call(EDITABLE_COLUMNS, key)) {
      throw new Error("Unsupported field");
    }

    if (typeof value !== "string" || value.length > 100) {
      throw new Error("Invalid field value");
    }
    // Thực tế cần validator riêng cho displayName và timezone.
    values.push(value);
    assignments.push(
      EDITABLE_COLUMNS[key] + " = $" + values.length
    );
  }

  values.push(profileId, tenantId);
  const idParam = values.length - 1;
  const tenantParam = values.length;

  const sql =
    "UPDATE profiles SET " + assignments.join(", ") +
    " WHERE id = $" + idParam +
    " AND tenant_id = $" + tenantParam +
    " RETURNING id, display_name, timezone";

  return { sql, values };
}
```

Tính an toàn về cấu trúc của ví dụ nằm ở chỗ:

- Key từ client chỉ được tra trong `EDITABLE_COLUMNS`.
- Phần `SET` được tạo từ hằng số và placeholder `$1`, `$2`...
- Mọi **giá trị cập nhật** đều được bind.
- Điều kiện `WHERE` nhận ID/tenant từ caller đã được validate/authorize, không từ raw SQL.
- Các cột nhạy cảm không nằm trong danh sách cho phép nên không thể được cập nhật qua API này.

Đối với triển khai thực tế, phải thêm **schema validation theo từng field**, kiểm tra chủ sở hữu bản ghi, xử lý tính đồng thời/phiên bản dữ liệu và tách chính sách chỉnh sửa của từng vai trò. Một cột có tên hợp lệ không đồng nghĩa caller có quyền sửa nó.

## 10. Dynamic WHERE/GROUP BY/HAVING: tên cột và toán tử đều cần kiểm soát

Không chỉ `ORDER BY` mới có identifier động. Một bộ lọc báo cáo có thể nhận:

```json
{
  "field": "total",
  "operator": "gte",
  "value": 1000
}
```

Thay vì dựng truy vấn từ text raw, ứng dụng nên ánh xạ:

- `field="total"` → cột `total_amount` từ **allowlist field**.
- `operator="gte"` → toán tử `>=` từ **allowlist operator**.
- `value=1000` → **tham số bind**, kèm kiểm tra kiểu và giới hạn.
- `groupBy`, nếu có, → danh sách biểu thức nhóm được phép, giới hạn số phần tử.

Ví dụ Python `sqlite3`:

```python
FILTER_COLUMNS = {
    "total": "total_amount",
    "quantity": "quantity",
}
OPERATORS = {
    "eq": "=",
    "gte": ">=",
    "lte": "<=",
}

def filter_orders(conn, tenant_id, field, operator, value):
    column = FILTER_COLUMNS.get(field)
    op = OPERATORS.get(operator)

    if column is None or op is None:
        raise ValueError("Unsupported filter")
    if type(value) not in (int, float) or not 0 <= value <= 1_000_000:
        raise ValueError("Invalid filter value")

    sql = (
        "SELECT id, total_amount FROM orders "
        f"WHERE tenant_id = ? AND {column} {op} ?"
    )
    return conn.execute(sql, (tenant_id, value)).fetchall()
```

Trong hệ thống thật, mỗi field có thể cần loại giá trị khác nhau (số nguyên, tiền tệ cố định, timestamp), enum toán tử khác nhau và giới hạn riêng. Đừng chỉ dùng **một validator số chung** cho tất cả các loại field.

Với `GROUP BY`/`HAVING`, còn phải kiểm tra tính đúng đắn của phép tổng hợp, quyền xem các chỉ số và chi phí query. Allowlist cấu trúc không tự ngăn truy vấn nặng, nên cần giới hạn độ phức tạp, thời gian và số bản ghi trả về.

## 11. Allowlist phải gắn với ngữ cảnh: không có “mọi cột trong database”

Một sai lầm thiết kế là truy vấn metadata DB để lấy **tất cả tên cột hợp lệ**, rồi coi mọi tên có thật đều được phép cho bất kỳ API nào. Điều đó chỉ xác minh tên tồn tại, **không chứng minh quyền chọn cột**.

Mỗi endpoint/use case cần allowlist riêng:

| Use case | Ví dụ các cột được phép | Không nên tự động cho phép |
|---|---|---|
| Danh sách khách hàng | `display_name`, `created_at` | `password_hash`, `internal_note` |
| Báo cáo bán hàng | `total_amount`, `created_at` | Cột hệ thống không liên quan |
| Cập nhật hồ sơ cá nhân | `display_name`, `timezone` | `role`, `tenant_id`, `is_admin` |
| Export công khai | Trường được công bố theo loại export | PII và cột nội bộ |
| Search theo trường | Trường được lập index và cho phép tìm | Expression tùy ý, cột bảo mật hoặc rất tốn chi phí |

Có thể có **nhiều lớp chính sách**: allowlist theo endpoint, theo tenant gói dịch vụ, theo vai trò và theo cấu hình feature flag. Chính sách cuối cùng phải là giao cắt những quyền thực sự được cho phép.

Không để tên bảng, schema hay tenant ID do client kiểm soát trực tiếp quyết định vùng dữ liệu. Nếu hệ thống multi-tenant dùng schema hoặc table riêng, cần ánh xạ tenant đã xác thực sang identifier do server quản lý và kiểm soát cấu trúc/quote thích hợp. Điều kiện `tenant_id` được bind khi dùng shared table; tên schema động cần chính sách riêng.

## 12. Những cách “phòng vệ” không đủ

### 12.1. Chỉ cấm dấu cách, dấu nháy hoặc dấu chấm phẩy

Một tên cột như `internal_note` không có ký tự đặc biệt nhưng vẫn có thể ngoài quyền của API. Blacklist ký tự có thể bỏ sót SQL expression không mong muốn hoặc phá chức năng hợp lệ.

### 12.2. Chỉ dùng regex cho identifier

Regex `^[A-Za-z_][A-Za-z0-9_]*$` kiểm tra một dạng cú pháp, không quyết định **đó có phải cột được phép** hay không. Regex có thể là kiểm tra bổ sung khi API bắt buộc hỗ trợ tên nội bộ do admin quản lý, nhưng **không thay allowlist theo nghiệp vụ**.

### 12.3. Quote identifier tùy ý từ client

Quote đúng giúp identifier không làm thoát cú pháp, nhưng có thể vẫn tạo truy vấn tới cột không được quyền dùng. **Identifier quoting ≠ authorization hoặc allowlist**.

### 12.4. Cố dùng placeholder thay identifier

`ORDER BY ?` có thể không sắp xếp theo cột như mong muốn. Không làm việc đó rồi kết luận query đã an toàn và đúng nghiệp vụ. Chọn cấu trúc từ server.

### 12.5. Chỉ tham số hóa WHERE

`WHERE tenant_id = $1` là tốt, nhưng phần `ORDER BY`, `GROUP BY`, `SELECT` hoặc `UPDATE SET` vẫn có thể nguy hiểm nếu ghép raw input.

### 12.6. Dùng ORM nhưng vẫn truyền raw order string

Một ORM có thể có API query builder an toàn và API raw/literal/unsafe. Cần xem đúng cách truyền cột và thứ tự trong ORM, không mặc định “ORM có sẵn là chống mọi SQLi”.

### 12.7. Dùng chung allowlist quá rộng

Allowlist “mọi cột trong bảng” có thể làm lộ trường nhạy cảm qua SELECT/export hay cho phép UPDATE trái quyền. Thiết kế theo tính năng, role và schema cụ thể.

## 13. ORM và query builder: ưu tiên đối tượng cấu trúc

Một số ORM cho phép tham chiếu cột qua đối tượng model/metadata thay vì tạo chuỗi SQL. Ví dụ với SQLAlchemy 2.x, server có thể ánh xạ key API sang **column expression** do code định nghĩa:

```python
from sqlalchemy import select, asc, desc

# Giả sử Customer là model ORM đã định nghĩa trước.
SORT_FIELDS = {
    "name": Customer.display_name,
    "created": Customer.created_at,
}

def build_customer_query(tenant_id, sort_key, direction):
    column = SORT_FIELDS.get(sort_key)
    if column is None:
        raise ValueError("Unsupported sort field")

    if direction == "asc":
        ordering = asc(column)
    elif direction == "desc":
        ordering = desc(column)
    else:
        raise ValueError("Unsupported direction")

    return (
        select(Customer.id, Customer.display_name)
        .where(Customer.tenant_id == tenant_id)
        .order_by(ordering, Customer.id.asc())
        .limit(100)
    )
```

Đây là ví dụ khái niệm; model `Customer` phải được định nghĩa trong dự án. Query builder tạo AST/biểu thức SQL từ **đối tượng cột được server chọn**, còn giá trị trong điều kiện được driver/ORM truyền qua cơ chế phù hợp.

Cần tránh `text(sort_key)`, raw SQL hoặc `getattr(Model, user_input)` mà không có allowlist: đó có thể là cách mở rộng ngoài ý định các attribute hoặc expression được truy vấn.

**Rủi ro vẫn còn ngoài SQLi:** chọn cột có dữ liệu nhạy cảm, index kém, chi phí truy vấn lớn hoặc phạm vi tenant sai. ORM giúp biểu diễn cấu trúc an toàn; chính sách quyền vẫn do ứng dụng quyết định.

## 14. Stored procedure và dynamic SQL trong database

SQL cấu trúc động không chỉ được tạo trong application code. Một stored procedure có thể nhận `sortColumn` hoặc `fieldName` rồi dựng SQL động bên trong:

```text
Application (bind input) -> Stored procedure
                                 |
                                 v
                        Builds dynamic SQL
                                 |
                                 v
                          Database executes
```

Nếu procedure ghép trực tiếp tên cột người dùng vào dynamic SQL, nguy cơ vẫn tồn tại **bên trong DB**, mặc dù phía application đã bind tham số cho lời gọi procedure.

Khi thay đổi stored procedure:

1. Quy định chính xác các trường được hỗ trợ; map key công khai sang tên cột cố định **bên trong procedure hoặc ở lớp đáng tin**.
2. Dùng cơ chế bind parameter của DBMS cho **giá trị** trong dynamic SQL (ví dụ các API thực thi với tham số).
3. Quote identifier bằng cơ chế DBMS khi thật sự cần sinh tên identifier, nhưng không bỏ qua allowlist.
4. Giới hạn quyền của procedure và tài khoản gọi, bảo đảm không mở ra schema/bảng ngoài phạm vi.
5. Kiểm thử bằng chính DBMS/version và quyền đang dùng; API dynamic SQL khác nhau giữa PostgreSQL, SQL Server, Oracle, MySQL...

**Không đồng nhất “gọi stored procedure bằng prepared statement” với “mọi truy vấn bên trong procedure đều an toàn”.** Cần review tận sink SQL cuối cùng.

## 15. Kiểm thử column name allowlist

Kiểm thử phải chứng minh **chỉ các cấu trúc được server khai báo** có thể đi vào SQL. Cần cả unit test mapping, integration test DB/ORM và kiểm thử quyền/data exposure.

### 15.1. Bộ ca kiểm thử nền tảng

| Đầu vào | Kết quả kỳ vọng |
|---|---|
| `sort=name` | Chọn `display_name` và trả dữ liệu sắp xếp đúng |
| `sort=created` | Chọn `created_at` đúng |
| `sort=total` nếu không thuộc endpoint hiện tại | Từ chối theo policy endpoint |
| `sort=password_hash` | Từ chối dù cột tồn tại |
| `sort=name DESC` | Từ chối vì không phải một key đã khai báo |
| `sort=name;...` | Từ chối vì không phải một key đã khai báo |
| `sort=__proto__` hoặc `constructor` | Không lấy nhầm thuộc tính kế thừa từ object mapping |
| `direction=asc` và `direction=desc` | Chỉ tạo keyword `ASC` hoặc `DESC` cố định |
| `direction` ngoài enum | Từ chối, không nối raw value |
| `fields=[id,name]` | Chỉ xuất cột được phép |
| `fields=[id,internal_note]` | Từ chối cột không được phép xuất |
| `PATCH` với `role` hoặc `tenantId` không được sửa | Từ chối, không tạo mệnh đề `SET` cho trường ngoài quyền |
| `WHERE` với tên chứa dấu nháy | Giá trị được bind, không làm thay đổi cú pháp |
| Tenant ID hợp lệ nhưng caller không có quyền | Không truy cập dữ liệu tenant khác |
| Trường sort hợp lệ nhưng truy vấn tốn thời gian | Có giới hạn kết quả, timeout và đánh giá index phù hợp |

Ký hiệu `sort=name;...` là ví dụ kiểm tra một chuỗi **không có trong allowlist**; không cần thử những thao tác phá hoại trên cơ sở dữ liệu thật. Hãy sử dụng môi trường được cấp phép và dữ liệu thử nghiệm.

### 15.2. Unit test cho mapping (Node.js)

```javascript
const assert = require("node:assert/strict");

const SORT_COLUMNS = Object.freeze({
  name: "display_name",
  created: "created_at"
});

function columnFor(key) {
  if (typeof key !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT_COLUMNS, key)) {
    throw new Error("Unsupported sort");
  }
  return SORT_COLUMNS[key];
}

assert.equal(columnFor("name"), "display_name");
assert.equal(columnFor("created"), "created_at");

for (const bad of [
  "password_hash",
  "name DESC",
  "name; unexpected",
  "__proto__",
  "constructor",
  "",
  null
]) {
  assert.throws(() => columnFor(bad), /Unsupported sort/);
}
```

Test này chỉ chứng minh **mapping chọn đúng giá trị**. Cần thêm integration test cho query thật để đảm bảo mọi caller sử dụng mapping, các giá trị `WHERE` được bind và chỉ đúng cột được phép xuất/sắp xếp.

### 15.3. Kiểm thử cấu trúc query và kết quả

Khi test ở tầng repository, xác minh:

- SQL được tạo **không chứa chuỗi input thô** ở vị trí identifier; chỉ chứa tên cột cố định.
- Giá trị nhạy cảm/đa ký tự được truyền qua mảng bind, không được nối vào query text.
- Sắp xếp có kết quả đúng và ổn định khi giá trị trùng nhau, dùng tie-breaker phù hợp.
- Query không để lộ cột ngoài policy, kể cả trong export và JSON response.
- Các đường gọi khác như batch, admin API hoặc webhook không bỏ qua allowlist.
- Việc đổi schema cột không tạo lỗi âm thầm hoặc làm mapping trỏ sai dữ liệu.
- Có kiểm tra ảnh hưởng đến hiệu năng của sắp xếp/lọc theo cột được phép; index và giới hạn trang phù hợp.

Không nên chỉ kiểm tra một regex “column có dạng chữ/số” rồi gọi là đã chống SQL injection.

## 16. Case study: API báo cáo theo trường do người dùng chọn

### Bối cảnh

Một trang quản trị hiển thị đơn hàng, có bộ lọc theo tổng tiền, sắp xếp theo ngày và cho chọn những cột xuất trong CSV. Client gửi:

```json
{
  "filter": {"field": "total", "op": "gte", "value": 500},
  "sort": {"field": "created", "direction": "desc"},
  "columns": ["id", "created", "total"]
}
```

### Thiết kế ban đầu có vấn đề

Backend nối `filter.field`, `sort.field` và từng giá trị trong `columns` trực tiếp vào SQL. Tham số `filter.value` được bind, nhưng **identifier động vẫn do client điều khiển**. Người gọi có thể yêu cầu trường không nằm trong hợp đồng hoặc đưa đoạn biểu thức ngoài ý định vào nơi DB parser hiểu là cú pháp.

### Thiết kế an toàn hơn

- Tách ba allowlist **theo vai trò**: `FILTER_FIELDS`, `SORT_FIELDS` và `EXPORT_FIELDS`. Một cột có thể hợp lệ để lọc nhưng không được phép xuất.
- `filter.op` được map từ enum `eq/gte/lte` sang toán tử hằng; validate kiểu/giới hạn của `filter.value`, rồi bind giá trị.
- `sort.field` chỉ được chuyển thành một cột/expression có sẵn; `direction` thành `ASC` hoặc `DESC`.
- `columns` được kiểm tra danh sách field hợp lệ, giới hạn số lượng và chống lặp; cấu trúc SELECT chỉ lấy các cột đã chọn và được phép.
- Luôn ràng buộc `tenant_id` hoặc quyền đối tượng theo danh tính xác thực, bind giá trị.
- Định nghĩa số trang/giới hạn kết quả và cách sắp xếp khi có giá trị bằng nhau.
- Khi xuất CSV, xử lý nội dung ô theo chính sách output (bao gồm rủi ro formula injection nếu dữ liệu có thể bị spreadsheet diễn giải), đây là một **sink khác** với SQL.

**Tổng kết tình huống:** một endpoint có thể có nhiều **vị trí cấu trúc SQL động khác nhau**. Không thể chỉ bảo vệ field sort mà quên projection, filter operator hoặc UPDATE. Mỗi vị trí phải có hợp đồng và mapping cụ thể.

## 17. Liên hệ các kiểu injection và ranh giới tin cậy

Column name allowlist là một ví dụ rất rõ của nguyên lý chung: **dữ liệu không đáng tin không được trở thành cú pháp điều khiển interpreter**.

- **SQL injection:** tên cột/tên bảng/operator/keyword do client ảnh hưởng cần allowlist cấu trúc; các giá trị trong `WHERE`/`UPDATE` phải bind.
- **NoSQL injection:** không để client tự định nghĩa toán tử hoặc pipeline tùy ý; dùng schema/DSL và dựng cấu trúc filter ở server.
- **OS command injection:** chọn executable/operation từ allowlist, truyền giá trị qua argv thay vì ghép lệnh shell.
- **LDAP/XPath injection:** giữ filter/expression do ứng dụng quyết định; escape hoặc bind giá trị theo grammar tương ứng.
- **Template injection và XSS:** template source và HTML markup là cấu trúc được parser đánh giá; dữ liệu xuất phải encode/sanitize theo ngữ cảnh.
- **Prompt injection:** văn bản không tin cậy không được cấp quyền quyết định công cụ hoặc chính sách; action/schema được kiểm tra phía server.

Một allowlist tên cột **không** thay parameterization, output encoding hay kiểm soát quyền ở các sink khác. Đây là một lớp bảo vệ **cấu trúc SQL động** có phạm vi rõ ràng.

## 18. Checklist review và triển khai

- [ ] Tất cả vị trí có cột động đã được tìm: `ORDER BY`, `SELECT`, `UPDATE SET`, `WHERE`, `GROUP BY`, `HAVING` và các truy vấn báo cáo.
- [ ] Request chỉ được chọn **khóa nghiệp vụ**, không được truyền nguyên mảnh SQL.
- [ ] Mỗi khóa được map sang **identifier/biểu thức cố định** do server định nghĩa và đã review.
- [ ] Mapping được giới hạn **theo endpoint, thao tác và quyền**, không tự cho phép mọi cột trong schema.
- [ ] Không dựa duy nhất vào regex tên identifier, blacklist ký tự hoặc quote identifier.
- [ ] Các giá trị dữ liệu vẫn được **bind parameter**; identifier động không bị thay bằng placeholder sai ngữ nghĩa.
- [ ] Các keyword `ASC/DESC`, operator, collation, `NULLS FIRST/LAST` nếu động đều được chọn từ enum/hằng.
- [ ] Với nhiều trường sort/projection, có giới hạn số phần tử, chống trùng và quy tắc tie-breaker.
- [ ] Có validation theo kiểu/độ dài/giới hạn và kiểm soát tài nguyên truy vấn.
- [ ] Kiểm tra quyền tenant/record, cột được xuất và trường được cập nhật; không nhầm allowlist với authorization.
- [ ] ORM/query builder không nhận raw text từ client; stored procedure và job nền được review ở sink thực sự.
- [ ] Có test cho giá trị hợp lệ, khóa lạ, cột nhạy cảm, key thuộc prototype, direction lạ và dữ liệu có ký tự đặc biệt.
- [ ] Integration test xác minh câu SQL thực tế, bind values, kết quả và giới hạn quyền.
- [ ] Khi schema thay đổi, mapping/test được cập nhật có chủ đích và đo ảnh hưởng tới index/performance.

## 19. Ghi nhớ

**Column name allowlist** là cơ chế giới hạn những **tên cột hoặc biểu thức truy vấn** mà phía ngoài có thể lựa chọn trong SQL cấu trúc động. Vì tên cột thuộc cú pháp SQL, nhiều prepared statement **không thể bind tên cột bằng placeholder** như một giá trị. Giải pháp là **ánh xạ khóa nghiệp vụ do client gửi sang cấu trúc SQL cố định của server**, còn mọi giá trị dữ liệu được **bind parameter**.

Một tên cột đúng cú pháp hoặc tồn tại trong database **chưa chắc được phép sử dụng**. Phải kiểm soát cột theo endpoint, chức năng và quyền người dùng; đồng thời kiểm thử các vị trí `SELECT`, `ORDER BY`, `WHERE`, `UPDATE` và stored procedure thực tế. Ranh giới an toàn được tạo bởi ba việc đi cùng nhau: **chỉ cho chọn cấu trúc đã định, truyền giá trị tách khỏi cú pháp và kiểm tra quyền truy cập tài nguyên**.
