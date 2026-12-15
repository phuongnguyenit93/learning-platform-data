# Tham số hóa truy vấn và phân biệt giá trị dữ liệu với cú pháp SQL

> **Chương:** Nền tảng SQL  
> **Module:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa/ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục, kết nối và vận hành dữ liệu.  
> **Ví dụ:** PostgreSQL, Python với `psycopg 3`, Node.js với `pg`, Java với JDBC. Placeholder và chi tiết giao thức có thể khác nhau giữa driver và DBMS.

Giả sử một ứng dụng tìm khách theo mã: người dùng nhập `C001` hoặc tên khách `O'Brien`. Mã và tên là **dữ liệu**. Chúng không được trở thành **mảnh cú pháp SQL** do tình cờ chứa dấu nháy, dấu phần trăm, từ khóa hoặc ký tự khác. Nguyên tắc này là nền tảng của **truy vấn tham số hóa (parameterized query)**: chương trình xác định câu SQL, còn giá trị thay đổi được truyền riêng bằng API bind parameters của driver.

Tham số hóa giúp tránh nhiều kiểu **SQL injection**, giảm lỗi xử lý dấu nháy và kiểu dữ liệu. Tuy nhiên, nó **không tự xác thực quyền truy cập, không chọn đúng tenant, không giới hạn tài nguyên, không đảm bảo giá trị nghiệp vụ hợp lệ** và không thay thế giao dịch hay ràng buộc khóa. Bài học này làm rõ cả cách dùng và giới hạn.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **keyword**, **operator**, **identifier**, **SQL expression** và **data value**.
2. Giải thích vì sao nối dữ liệu nhập vào SQL text có thể làm thay đổi cấu trúc truy vấn.
3. Viết `SELECT`, `INSERT`, `UPDATE`, `DELETE` tham số hóa trong PostgreSQL và các driver thông dụng.
4. Hiểu vì sao tham số **không đại diện cho tên bảng, tên cột, từ khóa hoặc chiều ORDER BY**.
5. Chọn cách xử lý an toàn khi cần sort, filter và identifier động.
6. Xử lý `LIKE`, danh sách `IN/ANY`, `NULL`, kiểu thời gian, số tiền và JSON đúng nghĩa.
7. Phân biệt **bind parameter** và **server-side prepared statement**; đánh giá hiệu năng bằng số liệu.
8. Kết hợp validation, phân quyền, tenant isolation, constraint và transaction.
9. Kiểm thử bằng dữ liệu đặc biệt, tình huống ghi đồng thời và dữ liệu sai miền.
10. Rà soát truy vấn trong code review bằng checklist có thể áp dụng lại.

## 2. Câu lệnh SQL và giá trị dữ liệu là hai lớp khác nhau

Xét ví dụ:

```sql
SELECT customer_id, full_name
FROM customers
WHERE tenant_id = 10
  AND customer_code = 'C001'
ORDER BY created_at DESC
LIMIT 20;
```

| Thành phần | Ví dụ | Bản chất |
|---|---|---|
| Keyword | `SELECT`, `FROM`, `WHERE`, `ORDER BY` | Cú pháp do chương trình quyết định |
| Operator | `=`, `AND`, `>`, `IN` | Phép toán SQL |
| Identifier | `customers`, `customer_code` | Tên bảng/cột/schema |
| Fragment cấu trúc | `ORDER BY created_at DESC` | Cột và chiều sắp xếp |
| Literal | `10`, `'C001'`, `20` | Giá trị dữ liệu |
| Placeholder | `$1`, `$2`, `$3` | Vị trí cho một **giá trị** được bind |

Câu SQL tham số hóa:

```sql
SELECT customer_id, full_name
FROM customers
WHERE tenant_id = $1
  AND customer_code = $2
ORDER BY created_at DESC
LIMIT $3;
```

Ứng dụng truyền riêng các giá trị `[10, 'C001', 20]`. Chỉ **giá trị** thay đổi; chương trình không phải tạo lại câu SQL bằng cách chèn `'C001'` vào chuỗi lệnh.

Câu hỏi phân loại rất hữu ích: **“Đầu vào của người dùng chỉ đổi giá trị để so sánh, hay đòi đổi tên cột/bảng hoặc phép toán?”** Vế đầu có thể bind. Vế sau cần một cơ chế xây dựng cú pháp được kiểm soát.

## 3. SQL injection: khi dữ liệu bị phân tích thành cú pháp

Đây là cách xây truy vấn không nên sử dụng:

```python
# MINH HỌA SAI - đừng áp dụng.
code = get_code_from_request()
query = (
    "SELECT customer_id FROM customers "
    "WHERE customer_code = '" + code + "'"
)
cursor.execute(query)
```

Nếu `code` chứa dấu nháy đơn, việc nối chuỗi có thể làm kết thúc literal. Nếu đầu vào còn chứa các đoạn trông giống toán tử SQL, parser có thể đọc chúng thành **một phần câu điều kiện** thay vì mã khách. Một chuỗi có cấu trúc như `' OR '1'='1` minh họa vì sao việc đặt dữ liệu vào SQL text là sai ranh giới.

Vấn đề không chỉ là chủ ý tấn công: `O'Brien` là tên người hợp lệ nhưng có thể khiến câu SQL nối chuỗi bị sai cú pháp. Chuỗi Unicode, dấu gạch chéo ngược, ký tự điều khiển, số có phần thập phân và giá trị `NULL` cũng phơi bày lỗi khi ứng dụng tự biểu diễn literal SQL.

**Tham số hóa không phải “tự escape tốt hơn” mà là không cho dữ liệu tự tham gia xây cú pháp.** Không thay thế nó bằng regex cấm dấu nháy, hàm thay ký tự, hay danh sách từ khóa bị chặn.

### 3.1. Những lớp kiểm soát khác nhau

- **Bind parameters:** bảo vệ ranh giới SQL–dữ liệu.
- **Input validation:** mã, kiểu, độ dài, miền trạng thái có hợp lệ không.
- **Authorization:** người gọi có quyền với hàng/cột/tenant này không.
- **Database constraints:** khóa và miền dữ liệu có được bảo vệ kể cả khi ứng dụng lỗi không.
- **Transactions:** nhiều thay đổi liên quan có nguyên tử không.
- **Resource controls:** truy vấn có vượt giới hạn thời gian, số dòng hoặc độ phức tạp không.

Không lớp nào thay thế hoàn toàn lớp khác.

## 4. Mô hình hoạt động của bind parameters

Luồng khái niệm:

1. Ứng dụng tạo **SQL template** với placeholder ở những vị trí giá trị hợp lệ.
2. Giá trị được chuyển thành kiểu dữ liệu của driver và truyền **riêng** khỏi việc tự ghép SQL.
3. Driver và DBMS phối hợp thực thi template với các giá trị đã bind.
4. DBMS vẫn áp dụng kiểm tra quyền, FK, UNIQUE, CHECK, giao dịch và kế hoạch truy vấn.

```mermaid
flowchart LR
    A["Request<br/>customer_code, limit"] --> B["Validate + authorize"]
    B --> C["Danh sách tham số<br/>[tenantId, code, limit]"]
    D["SQL template cố định<br/>WHERE code = $2"] --> E["DB driver"]
    C --> E
    E --> F[("PostgreSQL")]
    F --> G["Rows / SQLSTATE / transaction"]
```

Các driver có thể khác nhau về cơ chế chuẩn bị, mã hóa, truyền tham số và thời điểm tạo plan, nhưng ứng dụng **không được tự ghép đầu vào không tin cậy vào SQL text**.

### 4.1. Placeholder không được đặt trong literal

Sai:

```sql
-- '$1' là chuỗi văn bản, không phải tham số $1.
SELECT customer_id FROM customers
WHERE customer_code = '$1';
```

Đúng trong cú pháp PostgreSQL phù hợp:

```sql
SELECT customer_id FROM customers
WHERE customer_code = $1;
```

**Một placeholder biểu diễn giá trị, không đại diện cho một đoạn SQL tùy ý.** Giá trị của `$1` có thể là văn bản, số, thời điểm, `NULL` hoặc mảng có kiểu; không thể tự biến thành tên bảng hoặc `ORDER BY`.

## 5. Lược đồ thực hành PostgreSQL

Sử dụng database học tập riêng. Hai tenant có thể có cùng `customer_code`; bài này cần phạm vi tenant để minh họa giới hạn giữa tham số hóa và phân quyền.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL CHECK (tenant_id > 0),
    customer_code TEXT NOT NULL,
    full_name TEXT NOT NULL
        CHECK (char_length(btrim(full_name)) > 0),
    email TEXT,
    city TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('active', 'inactive')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_customers_tenant_code
        UNIQUE (tenant_id, customer_code),
    CONSTRAINT uq_customers_tenant_id
        UNIQUE (tenant_id, customer_id)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL CHECK (tenant_id > 0),
    customer_id BIGINT NOT NULL,
    order_code TEXT NOT NULL,
    order_status TEXT NOT NULL CHECK (
        order_status IN ('draft', 'confirmed', 'cancelled')
    ),
    amount_vnd NUMERIC(14,0) NOT NULL
        CHECK (amount_vnd >= 0),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, order_code),
    CONSTRAINT fk_orders_customer_same_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers(tenant_id, customer_id)
);
```

Khóa ngoại ghép kiểm tra rằng đơn thuộc khách trong cùng tenant. Nó **không** kiểm tra người dùng hiện tại có quyền truy cập tenant đó. Ứng dụng phải cung cấp tenant từ **ngữ cảnh xác thực** chứ không tin hoàn toàn ID do client nhập.

### 5.1. Dữ liệu mẫu

```sql
INSERT INTO customers
    (tenant_id, customer_code, full_name,
     email, city, status, created_at)
VALUES
    (10, 'C001', 'Lan', 'lan@example.test',
     'Hà Nội', 'active',
     TIMESTAMPTZ '2026-10-01 09:00:00+07'),
    (10, 'C002', 'Minh', NULL,
     'Đà Nẵng', 'active',
     TIMESTAMPTZ '2026-10-02 09:00:00+07'),
    (10, 'C003', 'O''Brien', 'ob@example.test',
     'Hà Nội', 'inactive',
     TIMESTAMPTZ '2026-10-03 09:00:00+07'),
    (20, 'C001', 'Hoa', 'hoa@example.test',
     'Huế', 'active',
     TIMESTAMPTZ '2026-10-04 09:00:00+07');

INSERT INTO orders (
    tenant_id, customer_id, order_code,
    order_status, amount_vnd, placed_at
)
SELECT v.tenant_id, c.customer_id,
       v.order_code, v.order_status,
       v.amount_vnd, v.placed_at::TIMESTAMPTZ
FROM (VALUES
    (10::BIGINT, 'C001', 'O100', 'confirmed',
     950000::NUMERIC, '2026-10-05 12:00:00+07'),
    (10::BIGINT, 'C001', 'O101', 'draft',
     150000::NUMERIC, '2026-10-06 12:00:00+07'),
    (10::BIGINT, 'C002', 'O102', 'confirmed',
     250000::NUMERIC, '2026-10-07 12:00:00+07'),
    (20::BIGINT, 'C001', 'O200', 'confirmed',
     700000::NUMERIC, '2026-10-08 12:00:00+07')
) AS v(
    tenant_id, customer_code, order_code,
    order_status, amount_vnd, placed_at
)
JOIN customers AS c
    ON c.tenant_id = v.tenant_id
   AND c.customer_code = v.customer_code;
```

Tóm tắt:

| tenant_id | customer_code | full_name | email | Số đơn |
|---:|---|---|---|---:|
| 10 | C001 | Lan | lan@example.test | 2 |
| 10 | C002 | Minh | `NULL` | 1 |
| 10 | C003 | O'Brien | ob@example.test | 0 |
| 20 | C001 | Hoa | hoa@example.test | 1 |

Trong script tĩnh để tạo dữ liệu mẫu, `'O''Brien'` là literal SQL có dấu nháy được escape theo SQL. **Đây không phải lời khuyên tự escape dữ liệu API rồi ghép vào SQL**; dữ liệu API phải bind.

## 6. Thử nghiệm trực tiếp với `PREPARE` trong PostgreSQL

Để nhìn rõ tham số `$1`, `$2`:

```sql
PREPARE find_customer(BIGINT, TEXT) AS
SELECT customer_id, customer_code, full_name
FROM customers
WHERE tenant_id = $1
  AND customer_code = $2;

EXECUTE find_customer(10, 'C001');
EXECUTE find_customer(20, 'C001');

DEALLOCATE find_customer;
```

Lần thứ nhất trả **Lan**, lần thứ hai trả **Hoa**. Template SQL không đổi; giá trị thay đổi.

`PREPARE` ở đây là cú pháp PostgreSQL để chuẩn bị câu lệnh trên **session database**. Khi dùng thư viện như `psycopg` hoặc `pg`, driver có API và cách biểu diễn placeholder riêng. Đừng lấy nguyên placeholder từ tài liệu PostgreSQL rồi áp vào mọi driver.

### 6.1. Đặt placeholder đúng vị trí

Đúng:

```sql
WHERE tenant_id = $1
  AND customer_code = $2
LIMIT $3
```

Sai ý nghĩa:

```sql
WHERE customer_code = '$2'
```

Vì `'$2'` là một literal văn bản chứa hai ký tự `$` và `2`.

## 7. Python `psycopg 3`: dùng `%s`

Với `psycopg 3`, placeholder phổ biến là `%s`; biến giá trị đi vào tuple thứ hai của `execute`:

```python
import psycopg

def find_customer(dsn: str, tenant_id: int, code: str):
    query = """
        SELECT customer_id, customer_code, full_name
        FROM customers
        WHERE tenant_id = %s
          AND customer_code = %s
    """
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(query, (tenant_id, code))
            return cur.fetchone()
```

**Không đặt `%s` trong dấu nháy**, và không thực hiện phép nội suy chuỗi Python trước khi gọi driver:

```python
# SAI: giá trị đã được ghép thành SQL.
query = "SELECT * FROM customers WHERE customer_code = '%s'" % code
cur.execute(query)

# ĐÚNG: câu SQL và giá trị tách riêng.
cur.execute(
    "SELECT * FROM customers WHERE customer_code = %s",
    (code,)
)
```

Dấu phẩy ở `(code,)` rất quan trọng: trong Python đó là tuple **một phần tử**. Với hai tham số sử dụng `(tenant_id, code)`.

### 7.1. Tên có dấu nháy

```python
with psycopg.connect(dsn) as conn:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT customer_code, full_name
            FROM customers
            WHERE tenant_id = %s
              AND full_name = %s
            """,
            (10, "O'Brien")
        )
        print(cur.fetchall())
```

Đây là dữ liệu **đúng nghĩa**, trả khách C003. Lập trình viên không cần cấm ký tự `'` trong tên chỉ để tránh SQL injection.

### 7.2. Không dùng `%s` cho identifier

Mẫu `SELECT * FROM %s` với giá trị `"customers"` **không chọn bảng customers**. `%s` đại diện một **giá trị**, không phải tên bảng. Phần identifier động được xử lý riêng ở phần 11.

## 8. Node.js `pg`: `$1` và `values`

```javascript
import pg from "pg";

const pool = new pg.Pool({
  connectionString: process.env.DATABASE_URL
});

async function findCustomer(tenantId, code) {
  const query = {
    text:
      "SELECT customer_id, customer_code, full_name " +
      "FROM customers " +
      "WHERE tenant_id = $1 AND customer_code = $2",
    values: [tenantId, code]
  };
  const result = await pool.query(query);
  return result.rows[0] ?? null;
}

const row = await findCustomer(10, "C001");
```

Chỉ số tham số của `pg` bắt đầu từ 1: `$1` tương ứng `values[0]`, `$2` tương ứng `values[1]`.

Không làm:

```javascript
// SAI: input trở thành mảnh SQL text.
const unsafe =
  "SELECT customer_id FROM customers WHERE customer_code = '" +
  req.query.customer_code +
  "'";
await pool.query(unsafe);
```

Thay bằng:

```javascript
const result = await pool.query(
  "SELECT customer_id FROM customers " +
  "WHERE tenant_id = $1 AND customer_code = $2",
  [authenticatedTenantId, req.query.customer_code]
);
```

Một chuỗi nhiều dòng hoặc template literal dùng để **viết SQL tĩnh** là bình thường; nguy cơ xuất hiện khi **nội suy dữ liệu không tin cậy vào text** thay vì mảng values.

### 8.1. Giá trị có kiểu vẫn cần được kiểm tra

Một HTTP query parameter thường là chuỗi. Trước khi bind:

- Kiểm tra `tenantId` là số nguyên hợp lệ và được lấy từ phiên đã xác thực.
- Kiểm tra độ dài/cú pháp `customer_code` theo hợp đồng.
- Phân biệt chuỗi `"false"` với boolean `false`.
- Kiểm tra giới hạn `limit` và số phần tử mảng lọc.
- Với tiền, dùng cách biểu diễn chính xác và validate trước khi DB ép kiểu.

Driver giúp truyền giá trị đúng ngữ cảnh SQL; nó không tự suy luận mọi chính sách nghiệp vụ.

## 9. Java JDBC và `PreparedStatement`

JDBC dùng dấu `?` và đánh số tham số **từ 1**:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public class CustomerRepository {
    private final DataSource ds;

    public CustomerRepository(DataSource ds) {
        this.ds = ds;
    }

    public String findName(long tenantId, String code)
            throws SQLException {
        String sql = """
            SELECT full_name
            FROM customers
            WHERE tenant_id = ?
              AND customer_code = ?
            """;

        try (Connection conn = ds.getConnection();
             PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setLong(1, tenantId);
            stmt.setString(2, code);
            try (ResultSet rs = stmt.executeQuery()) {
                return rs.next() ? rs.getString("full_name") : null;
            }
        }
    }
}
```

Ví dụ trên dùng **Java text blocks**. `setLong`, `setString` đặt dữ liệu theo vị trí, không tạo chuỗi literal SQL thủ công.

Đừng nhầm `PreparedStatement` với mọi lời hứa hiệu năng: việc chuẩn bị và tái sử dụng kế hoạch phụ thuộc DBMS, driver và connection. Giá trị chính trước tiên là **truy vấn có cấu trúc kiểm soát được**.

## 10. Bind trong `INSERT`, `UPDATE` và `DELETE`

Bất kỳ câu ghi nào nhận dữ liệu từ API đều cần giữ SQL text tách khỏi dữ liệu.

### 10.1. Thêm khách

```sql
INSERT INTO customers (
    tenant_id, customer_code, full_name,
    email, city, status
)
VALUES ($1, $2, $3, $4, $5, $6)
RETURNING customer_id, customer_code;
```

Ví dụ giá trị:

```text
[10, "C004", "Lê O'Brien", null, "Hà Nội", "active"]
```

Ứng dụng gửi `null` ở tham số email; DB hiểu `NULL`, không phải chuỗi `'null'`. Ràng buộc `CHECK` và `UNIQUE(tenant_id, customer_code)` vẫn được áp dụng.

### 10.2. Sửa đúng tenant

```sql
UPDATE customers
SET full_name = $3
WHERE tenant_id = $1
  AND customer_code = $2
RETURNING customer_id, full_name;
```

Nếu bỏ `tenant_id = $1`, câu lệnh có thể sửa cả khách `C001` của tenant 10 lẫn tenant 20. **Dù tất cả giá trị đã bind, câu SQL vẫn sai về phân quyền và phạm vi.**

### 10.3. Xóa có điều kiện

```sql
DELETE FROM customers
WHERE tenant_id = $1
  AND customer_code = $2
  AND status = 'inactive'
RETURNING customer_id;
```

Đây chỉ là ví dụ cú pháp: FK có thể ngăn xóa khách đang có đơn, và hệ thống thực có thể yêu cầu giữ lịch sử hoặc ẩn danh. `RETURNING` giúp kiểm tra có hàng nào được tác động.

### 10.4. Xung đột ghi và lỗi constraint

Nếu hai request đồng thời tạo cùng mã ở một tenant, chính `UNIQUE(tenant_id, customer_code)` bảo vệ kết quả. Tham số hóa không tự chặn trùng.

PostgreSQL dùng SQLSTATE `23505` cho `unique_violation`, `23503` cho `foreign_key_violation`, `23514` cho `check_violation` và `23502` cho `not_null_violation`. Ứng dụng cần phân loại lỗi và phản hồi hợp lý, tránh đưa nguyên câu SQL hoặc dữ liệu nhạy cảm vào thông báo cho người dùng.

## 11. Identifier động: tên bảng và tên cột không phải là giá trị

Với câu “chọn tìm khách theo mã hoặc email”, một số lập trình viên muốn làm:

```sql
-- SAI ý nghĩa: $1 không thể biến thành tên cột.
SELECT customer_id
FROM customers
WHERE $1 = $2;
```

Nếu `$1='customer_code'`, nó là **chuỗi văn bản**, không phải cột `customers.customer_code`. `FROM $1` cũng không phải cách chọn bảng.

### 11.1. Cách dễ kiểm toán: chọn giữa các SQL cố định

```python
QUERIES = {
    "code": """
        SELECT customer_id, full_name
        FROM customers
        WHERE tenant_id = %s AND customer_code = %s
    """,
    "email": """
        SELECT customer_id, full_name
        FROM customers
        WHERE tenant_id = %s AND email = %s
    """,
}

def search_customer(cur, field, tenant_id, value):
    sql_text = QUERIES.get(field)
    if sql_text is None:
        raise ValueError("Trường tìm kiếm không hỗ trợ")
    cur.execute(sql_text, (tenant_id, value))
    return cur.fetchall()
```

`field` chỉ chọn **nhánh mà chương trình định nghĩa**. `value` vẫn bind.

### 11.2. Khi thực sự cần identifier được xây có kiểm soát

`psycopg.sql.Identifier` quote identifier theo đúng ngữ cảnh của PostgreSQL:

```python
from psycopg import sql

ALLOWED_COLUMNS = {
    "code": "customer_code",
    "email": "email",
    "city": "city",
}

def search_dynamic_column(cur, field, tenant_id, value):
    column = ALLOWED_COLUMNS.get(field)
    if column is None:
        raise ValueError("Cột không được hỗ trợ")

    query = sql.SQL("""
        SELECT customer_id, full_name
        FROM customers
        WHERE tenant_id = %s
          AND {} = %s
    """).format(sql.Identifier(column))

    cur.execute(query, (tenant_id, value))
    return cur.fetchall()
```

Phân biệt:

- `sql.Identifier(column)` giúp biểu diễn **tên cột** đúng cú pháp.
- `%s` và tuple cung cấp **giá trị**.
- `ALLOWED_COLUMNS` xác định **cột nào nghiệp vụ cho phép truy vấn**.

Chỉ quote identifier không có nghĩa tự cho phép người dùng đọc mọi cột nhạy cảm. Còn cần **allowlist và phân quyền**. Không dùng `sql.SQL(user_input)` vì nó tạo **mảnh SQL thô**, không làm sạch dữ liệu đầu vào.

### 11.3. Tên schema nhiều phần

Trong PostgreSQL, `"public"."customers"` không tương đương một identifier `"public.customers"`. Khi dùng API xây identifier, mỗi thành phần schema/table cần được biểu diễn đúng, ví dụ `sql.Identifier("public", "customers")` nếu thư viện hỗ trợ. Không nhận tên schema tùy ý từ request và tự nối vào SQL.

## 12. `ORDER BY` động: whitelist cột và chiều sắp xếp

Giả sử UI cho phép sắp theo **tên** hoặc **ngày tạo**, theo **tăng/giảm**.

`ORDER BY $1` với giá trị `'created_at'` không có nghĩa sắp xếp theo cột `created_at`. Parameter là **một giá trị**, không phải identifier; cú pháp có thể bị từ chối hoặc không có tác dụng sắp cột như kỳ vọng.

```python
from psycopg import sql

SORT_COLUMNS = {
    "name": "full_name",
    "created": "created_at",
}

SORT_DIRECTIONS = {
    "asc": sql.SQL("ASC"),
    "desc": sql.SQL("DESC"),
}

def list_customers(cur, tenant_id, sort_by, direction, limit):
    column = SORT_COLUMNS.get(sort_by)
    order = SORT_DIRECTIONS.get(direction.lower())

    if column is None or order is None:
        raise ValueError("Tùy chọn sắp xếp không hỗ trợ")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit phải trong 1..100")

    query = sql.SQL("""
        SELECT customer_id, customer_code, full_name, created_at
        FROM customers
        WHERE tenant_id = %s
        ORDER BY {} {}, customer_id ASC
        LIMIT %s
    """).format(
        sql.Identifier(column),
        order
    )

    cur.execute(query, (tenant_id, limit))
    return cur.fetchall()
```

Trong ví dụ:

- Cột lấy từ `SORT_COLUMNS`, không từ chuỗi input tự do.
- Chiều chọn từ đúng hai mảnh SQL `ASC`/`DESC` cố định.
- `tenant_id` và `limit` là **giá trị được bind**.
- `customer_id ASC` tạo thứ tự phụ ổn định khi tên hoặc ngày tạo giống nhau.

**Không bao giờ biến toàn bộ giá trị `sort_by` từ request thành `ORDER BY` raw SQL.**

## 13. Tìm kiếm `LIKE` và `ILIKE`: chú ý wildcard

`LIKE` sử dụng `%` cho “0 hoặc nhiều ký tự” và `_` cho “một ký tự”. Trong PostgreSQL, `ILIKE` hỗ trợ so sánh không phân biệt chữ hoa/thường theo quy tắc locale/collation.

```sql
SELECT customer_code, full_name
FROM customers
WHERE tenant_id = $1
  AND full_name ILIKE $2;
```

Giá trị `$2='%Lan%'` là một **pattern được bind**. An toàn về ranh giới SQL, nhưng `%` vẫn có **ngữ nghĩa wildcard của LIKE**.

### 13.1. Tìm nguyên văn khác tìm pattern

Nếu người dùng nhập `a_b` để tìm chính xác đoạn có dấu gạch dưới, không nên để `_` đóng vai wildcard. Cần **escape ngôn ngữ pattern** rồi bind toàn bộ kết quả. Đây không phải việc escape literal SQL.

PostgreSQL với ký tự escape `!`:

```sql
SELECT customer_code, full_name
FROM customers
WHERE tenant_id = $1
  AND full_name ILIKE $2 ESCAPE '!';
```

Node.js:

```javascript
function literalContainsPattern(term) {
  const escaped = term
    .replaceAll("!", "!!")
    .replaceAll("%", "!%")
    .replaceAll("_", "!_");
  return "%" + escaped + "%";
}

const result = await pool.query(
  "SELECT customer_code, full_name FROM customers " +
  "WHERE tenant_id = $1 AND full_name ILIKE $2 ESCAPE '!'",
  [tenantId, literalContainsPattern(searchText)]
);
```

Nếu nhập `50%`, ký tự `%` bên trong input được chuyển thành `!%`, nghĩa là dấu phần trăm **nguyên văn**. Phần trăm do ứng dụng thêm hai đầu vẫn là wildcard để tìm chứa.

Đối với bộ dữ liệu lớn, pattern `'%term%'` có thể cần chỉ mục/công cụ tìm kiếm chuyên dụng; bind không làm mọi truy vấn chứa chuỗi tự nhanh.

## 14. Danh sách thay đổi độ dài: `IN` và `ANY`

Khi có đúng hai trạng thái:

```sql
SELECT order_code
FROM orders
WHERE tenant_id = $1
  AND order_status IN ($2, $3);
```

Khi số trạng thái thay đổi và PostgreSQL nhận kiểu mảng:

```sql
SELECT order_code
FROM orders
WHERE tenant_id = $1
  AND order_status = ANY($2::TEXT[]);
```

Node.js `pg`:

```javascript
const statuses = ["confirmed", "draft"];

const result = await pool.query(
  "SELECT order_code FROM orders " +
  "WHERE tenant_id = $1 " +
  "AND order_status = ANY($2::TEXT[])",
  [10, statuses]
);
```

**`IN ($1)` với `$1='confirmed,draft'` không có nghĩa hai phần tử.** Một tham số biểu diễn một **giá trị**, không phải danh sách placeholder tự mở rộng.

### 14.1. Danh sách rỗng

Trong PostgreSQL, `= ANY(ARRAY[]::TEXT[])` không khớp giá trị nào. Ngược lại, `IN ()` là cú pháp sai. API cần quy định danh sách rỗng nghĩa là **không chọn hàng nào**, không được vô tình xóa bộ lọc và trả toàn bộ tenant.

### 14.2. Danh sách rất lớn

Tham số hóa mảng vài trăm ngàn ID không tự bảo đảm truy vấn rẻ. Cần kiểm tra độ dài input, kế hoạch truy vấn, memory, giới hạn thời gian và cân nhắc bảng tạm, batch hay join khi thích hợp. **An toàn cú pháp khác với kiểm soát tài nguyên.**

## 15. `NULL`: bind giá trị thiếu không tự làm phép bằng đúng

Giả sử Minh có `email IS NULL`. Nếu `$1=NULL` thì:

```sql
SELECT customer_code
FROM customers
WHERE email = $1;
```

không trả Minh, vì `NULL = NULL` tạo `UNKNOWN` trong logic SQL. Muốn tìm email thiếu:

```sql
SELECT customer_code, full_name
FROM customers
WHERE tenant_id = $1
  AND email IS NULL;
```

PostgreSQL hỗ trợ so sánh null-safe:

```sql
SELECT customer_code
FROM customers
WHERE tenant_id = $1
  AND email IS NOT DISTINCT FROM $2;
```

Nếu `$2` là `NULL`, nó khớp các hàng email `NULL`. Nhưng phải xác định hợp đồng API:

- **Không có trường email filter:** bỏ điều kiện.
- **Tìm khách không có email:** `email IS NULL`.
- **Tìm đúng một email cụ thể:** `email = $n`.
- **So sánh bao gồm hai phía cùng NULL:** `IS NOT DISTINCT FROM` khi đúng nghiệp vụ.

Không dùng `NULL` một cách nhập nhằng cho tất cả tình huống. Khi placeholder không có ngữ cảnh đủ để DBMS xác định kiểu, có thể cần `$1::TEXT` hay cast tương đương.

## 16. Kiểu dữ liệu, ép kiểu và giá trị bind

Driver đưa giá trị sang DB nhưng DB vẫn áp ràng buộc kiểu/cột. Ứng dụng cần kiểm tra trước khi ghi.

### 16.1. Số tiền

Trong bảng mẫu, `amount_vnd NUMERIC(14,0)` có scale bằng 0. Nếu client gửi `250000.49`, PostgreSQL có thể làm tròn khi gán vào cột. **Tham số hóa không ngăn chuyển đổi mất phần lẻ**; phải xác nhận nghiệp vụ có cho phép không.

Nên dùng kiểu decimal hoặc số nguyên đơn vị nhỏ nhất để biểu diễn tiền. JavaScript `Number` không thể chính xác với mọi số nguyên lớn; khi cần, dùng kiểu/bộ chuyển đổi an toàn phù hợp driver.

```sql
UPDATE orders
SET amount_vnd = $3::NUMERIC
WHERE tenant_id = $1
  AND order_code = $2;
```

`::NUMERIC` là **cú pháp do code quy định**; `$3` là dữ liệu.

### 16.2. Ngày giờ và múi giờ

```sql
SELECT order_code, placed_at
FROM orders
WHERE tenant_id = $1
  AND placed_at >= $2::TIMESTAMPTZ
  AND placed_at <  $3::TIMESTAMPTZ;
```

Mốc bắt đầu/kết thúc được bind là các thời điểm đã xác định rõ múi giờ. Với báo cáo tháng, khoảng **nửa mở [start, end)** tránh bỏ sót cuối ngày, nhưng cần tính ngày biên theo múi giờ nghiệp vụ trước.

### 16.3. Boolean và chuỗi HTTP

Chuỗi `"false"` từ query string không phải boolean JavaScript `false`. Hàm `Boolean("false")` cho `true` vì chuỗi không rỗng. Hãy parse theo tập giá trị được cho phép, sau đó mới bind kiểu boolean. **Lỗi kiểu dữ liệu không được tham số hóa tự chữa**.

### 16.4. JSONB

Nếu mở rộng schema bằng cột `preferences JSONB`, có thể dùng:

```sql
-- Cột preferences được giả định đã được thêm trước.
UPDATE customers
SET preferences = $3::JSONB
WHERE tenant_id = $1
  AND customer_code = $2;
```

Phía ứng dụng validate object và bind JSON phù hợp API driver, ví dụ `JSON.stringify(validatedObject)` trong Node.js khi cần gửi chuỗi JSON. `::JSONB` chỉ định kiểu dữ liệu; nó không thay việc kiểm tra schema JSON, giới hạn kích thước và thông tin nhạy cảm được phép lưu.

## 17. `LIMIT`, `OFFSET`, phân trang và hạn mức

Giá trị `LIMIT` và `OFFSET` được bind ở vị trí phù hợp:

```sql
SELECT customer_id, customer_code, full_name, created_at
FROM customers
WHERE tenant_id = $1
ORDER BY created_at DESC, customer_id DESC
LIMIT $2 OFFSET $3;
```

Ứng dụng vẫn phải giới hạn `limit` (ví dụ 1..100) và `offset` không âm. `ORDER BY` cần một khóa phụ để kết quả ổn định. `OFFSET` rất lớn có thể tốn chi phí đi qua nhiều hàng dù chỉ lấy 20 kết quả.

### 17.1. Keyset pagination

Khi đọc trang kế tiếp theo thời gian tạo, một cách khác:

```sql
SELECT customer_id, customer_code, full_name, created_at
FROM customers
WHERE tenant_id = $1
  AND (
       created_at < $2::TIMESTAMPTZ
       OR (
           created_at = $2::TIMESTAMPTZ
           AND customer_id < $3
       )
  )
ORDER BY created_at DESC, customer_id DESC
LIMIT $4;
```

`$2` là thời điểm của hàng cuối trang trước, `$3` là ID của nó. Trang đầu dùng một nhánh query không có điều kiện cursor. Mọi giá trị cursor/limit đều được bind; điều kiện và cột sort vẫn do chương trình kiểm soát.

## 18. Bộ lọc tùy chọn: tạo mảnh SQL tĩnh, bind toàn bộ giá trị

Với API có thể lọc theo city hoặc status, có thể dùng một template:

```sql
SELECT customer_id, customer_code, full_name
FROM customers
WHERE tenant_id = $1
  AND ($2::TEXT IS NULL OR city = $2)
  AND ($3::TEXT IS NULL OR status = $3);
```

Trong API này, `NULL` được dùng để **bỏ filter**. Nếu cần tìm giá trị NULL thật, phải thiết kế lại quy ước. Mặt khác, điều kiện `OR` tùy chọn có thể làm query planner chọn kế hoạch không phù hợp; hãy kiểm tra dữ liệu lớn.

### 18.1. Tạo truy vấn từ một số mảnh cú pháp cố định

Node.js:

```javascript
function buildCustomerQuery({ tenantId, city, status }) {
  const clauses = ["tenant_id = $1"];
  const values = [tenantId];

  if (city !== undefined) {
    values.push(city);
    clauses.push("city = $" + values.length);
  }

  if (status !== undefined) {
    values.push(status);
    clauses.push("status = $" + values.length);
  }

  return {
    text: [
      "SELECT customer_id, customer_code, full_name",
      "FROM customers",
      "WHERE " + clauses.join(" AND "),
      "ORDER BY customer_id"
    ].join("\n"),
    values
  };
}

const query = buildCustomerQuery({
  tenantId: authenticatedTenantId,
  city: "Hà Nội",
  status: "active"
});

const result = await pool.query(query);
```

Trong đoạn này, `"city = $" + values.length` chỉ tạo **placeholder index** từ số lượng tham số; giá trị `city` không xuất hiện trong `text`. Tất cả cột và toán tử đều do chương trình định nghĩa.

**Không nhận trực tiếp chuỗi `WHERE` từ HTTP và nối vào SQL.** Nếu cần filter phức tạp, hãy định nghĩa một cú pháp filter hạn chế, parser và AST, allowlist cột/toán tử và bind các literal; không giao toàn quyền viết SQL cho client phổ thông.

## 19. `UPSERT`, tính duy nhất và idempotency

PostgreSQL:

```sql
INSERT INTO customers (
    tenant_id, customer_code, full_name,
    email, city, status
)
VALUES ($1, $2, $3, $4, $5, $6)
ON CONFLICT (tenant_id, customer_code)
DO UPDATE SET
    full_name = EXCLUDED.full_name,
    email = EXCLUDED.email,
    city = EXCLUDED.city,
    status = EXCLUDED.status
RETURNING customer_id, customer_code;
```

Query tham số hóa này chỉ phù hợp nếu **cùng mã khách mới được phép cập nhật bản ghi cũ**. `ON CONFLICT` có thể ghi đè dữ liệu khác trước đó nếu hai yêu cầu gửi cùng mã nhưng nội dung khác; đó là quyết định nghiệp vụ.

**Đừng đồng nhất bind parameters, upsert và idempotency.** Với thanh toán hoặc thao tác tài chính, cần một khóa yêu cầu duy nhất, kiểm tra tính tương đương request lặp, trạng thái giao dịch và bảo vệ bằng constraint/transaction.

## 20. Tham số hóa trong giao dịch và dùng đúng kết nối

Tính nguyên tử không tự đến từ việc mỗi statement đã có placeholder. Các câu trong một transaction phải chạy trên **cùng client/kết nối**.

```javascript
const client = await pool.connect();

try {
  await client.query("BEGIN");

  const result = await client.query(
    "INSERT INTO orders " +
    "(tenant_id, customer_id, order_code, order_status, amount_vnd) " +
    "VALUES ($1, $2, $3, $4, $5) RETURNING order_id",
    [tenantId, customerId, orderCode, "draft", amountVnd]
  );

  const orderId = result.rows[0].order_id;

  // Nếu ghi thêm audit/outbox, vẫn dùng client này.
  await client.query("COMMIT");
  return orderId;
} catch (error) {
  await client.query("ROLLBACK");
  throw error;
} finally {
  client.release();
}
```

`pool.query` có thể lấy kết nối khác. Không dùng `pool.query` cho bước thứ hai rồi kỳ vọng nó nằm trong transaction đã mở qua `client.query`.

Ứng dụng có nhiều worker phải quản lý timeout, deadlock, retry toàn giao dịch khi cần và không trả thành công trước khi commit. Đối với gửi sự kiện qua broker sau khi commit, có thể cần **transactional outbox** để tránh lỗi dual write.

## 21. Tham số hóa khác prepared statement và khác tối ưu hiệu năng

**Parameterized query** là cách truyền giá trị tách khỏi cấu trúc. **Prepared statement** là biểu diễn câu SQL đã được chuẩn bị để có thể dùng với tham số, với cách cache và vòng đời phụ thuộc DBMS/driver.

Không phải ứng dụng nào bind tham số cũng cần tự chạy câu `PREPARE`. Ngược lại, gọi `PREPARE` không an toàn nếu trước đó code đã **ghép dữ liệu không tin cậy thành SQL text**.

### 21.1. Plan chung và plan theo giá trị

PostgreSQL có thể dùng **generic plan** hoặc **custom plan** trong một số ngữ cảnh prepared statement. Nếu tenant 10 có 100 hàng còn tenant 20 có hàng chục triệu, một kế hoạch chung có thể không tối ưu cho cả hai. Cần đo theo **phân bố dữ liệu thật**, không chỉ một truy vấn nhỏ.

### 21.2. Kiểm tra kế hoạch

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, customer_code, full_name
FROM customers
WHERE tenant_id = 10
  AND customer_code = 'C001';
```

`EXPLAIN ANALYZE` thực thi truy vấn để đo. Với dữ liệu lớn, xem số hàng ước lượng/thực tế, loại scan, số buffer hit/read và thời gian. Kết quả chạy một lần không thay thế p95/p99 của endpoint trong workload thực tế.

Ràng buộc `UNIQUE(tenant_id, customer_code)` đã có chỉ mục hỗ trợ trong PostgreSQL; không tự tạo một chỉ mục trùng chỉ vì truy vấn chuyển sang bind parameters.

### 21.3. Một truy vấn đúng cú pháp vẫn có thể chậm

`ILIKE '%abc%'`, `OFFSET` sâu, sort theo cột không có index hoặc lọc bằng nhiều `OR` đều có thể gây tốn tài nguyên. Bind không làm chúng tự nhanh hơn. Thứ tự xử lý là: **đúng ngữ nghĩa và quyền → bind an toàn → đo thực tế → tối ưu SQL/index**.

## 22. ORM, query builder và raw SQL

ORM/query builder thường cung cấp cách bind dữ liệu, nhưng không tự làm mọi API trở nên an toàn:

- Các phương thức `raw` có thể nhận chuỗi SQL ghép trực tiếp.
- Tên cột/identifier hoặc chiều sắp xếp động thường cần allowlist.
- Interpolation trong tagged template có thể là **giá trị** hoặc **SQL fragment** tùy thư viện.
- `LIKE`, JSON path, biểu thức đặc thù có quy tắc riêng.
- Giá trị bind an toàn không thay thế tenant scope và quyền.

Khi review, hãy phân biệt **biến được đưa vào parameter list** với **biến được đưa vào SQL text**. Nếu là SQL text, hỏi tiếp: nó đến từ **một nhánh code/allowlist** hay từ input không tin cậy? **Tên thư viện không đủ để kết luận mã an toàn.**

## 23. Tenant và phân quyền: tham số hóa không thay thế kiểm soát truy cập

Query sau có bind an toàn nhưng có thể đọc khách ngoài phạm vi tenant:

```sql
SELECT customer_id, full_name, email
FROM customers
WHERE customer_id = $1;
```

Trong hệ thống nhiều tenant, một phiên người dùng chỉ được truy cập một số tenant. Cần áp phạm vi đó:

```sql
SELECT customer_id, full_name, email
FROM customers
WHERE tenant_id = $1
  AND customer_id = $2;
```

**`$1` phải đến từ ngữ cảnh quyền đã xác thực**, không phải chỉ là `tenantId` tự nhận từ request. PostgreSQL **Row-Level Security** có thể tăng lớp bảo vệ nếu được cấu hình đúng, nhưng vẫn phải kiểm tra cách ứng dụng kết nối, role DB và session context.

### 23.1. Quyền tối thiểu và hạn mức

- Tài khoản API không dùng quyền `SUPERUSER` chỉ để đọc/ghi nghiệp vụ.
- Tách quyền migration/schema khỏi quyền ứng dụng khi phù hợp.
- Không cho API phổ thông chạy SQL do người dùng tự cung cấp.
- Giới hạn `limit`, kích thước danh sách, timeout và tần suất truy vấn.
- Không log mật khẩu, token, email hoặc nội dung thanh toán không cần thiết.
- Kiểm tra số hàng bị cập nhật và SQLSTATE, thay vì dựa vào việc query “không báo lỗi”.

Một truy vấn không thể bị SQL injection vẫn có thể có lỗi **IDOR/BOLA** nếu thiếu kiểm soát đối tượng mà người dùng được phép truy cập.

## 24. Kiểm thử: vừa bảo vệ cú pháp, vừa bảo vệ ý nghĩa

| Đầu vào/tình huống | Điều cần chứng minh |
|---|---|
| `C001` ở tenant 10 | Chỉ trả Lan, không trả Hoa ở tenant 20 |
| `O'Brien` | Dấu nháy nằm trong **giá trị**, không thay đổi SQL |
| Chuỗi giống điều kiện SQL | Không bị hiểu lại thành toán tử hoặc chú thích |
| Chuỗi trống/Unicode | Hợp đồng validation và encoding rõ ràng |
| `50%` hoặc `a_b` | Phân biệt tìm literal và pattern wildcard |
| Mảng lọc rỗng | Không bỏ filter làm trả toàn bộ dữ liệu |
| `NULL`/field thiếu | Phân biệt `IS NULL`, không filter và giá trị cụ thể |
| Số tiền có phần lẻ | Không âm thầm làm tròn sai chính sách |
| Timestamp khác múi giờ | Có kết quả đúng ở ranh giới thời gian |
| `limit` cực lớn | Bị chặn theo hạn mức |
| Hai request ghi trùng mã | `UNIQUE` bảo vệ không trùng |
| Transaction có một bước lỗi | Rollback đúng, không commit một nửa |

### 24.1. Unit test query builder

Với hàm `buildCustomerQuery` từ phần 18:

```javascript
const q = buildCustomerQuery({
  tenantId: 10,
  city: "O'Brien",
  status: "active"
});

if (!q.text.includes("city = $2")) {
  throw new Error("Thiếu placeholder city");
}
if (q.text.includes("O'Brien")) {
  throw new Error("Đã ghép dữ liệu vào SQL text");
}
if (q.values[1] !== "O'Brien") {
  throw new Error("Sai thứ tự tham số");
}
```

Test này kiểm tra **cấu trúc text/values**, không thay thế integration test với PostgreSQL. Test tích hợp cần kiểm tra truy vấn thực sự trả đúng hàng, constraint được thực thi và việc xử lý transaction an toàn.

### 24.2. Log an toàn và quan sát

Nên log tên truy vấn, thời gian, số hàng, trạng thái, mã lỗi và trace ID. Chỉ log giá trị tham số nếu cần và được phép theo chính sách; phải che/mã hóa trường nhạy cảm. **Không đưa nguyên raw SQL chứa dữ liệu người dùng** vào trang lỗi công khai.

Không thử các đầu vào gây phá hoại trên production. Sử dụng database kiểm thử với dữ liệu seed rõ ràng.

## 25. Sơ đồ quyết định khi một tham số xuất hiện trong query

```mermaid
flowchart TD
    A["Đầu vào làm thay đổi SQL?"] --> B{"Chỉ là giá trị?"}
    B -->|Có| C["Validate giá trị và bind qua driver"]
    B -->|Không| D{"Identifier / keyword / SQL fragment?"}
    D -->|Có| E{"Có allowlist và quyền?"}
    E -->|Không| X["Từ chối / đổi API contract"]
    E -->|Có| F["Chọn fragment tĩnh / quote identifier đúng"]
    C --> G["Test kết quả, tenant, constraint"]
    F --> G
    G --> H["Đo plan/giới hạn tài nguyên và log phù hợp"]
```

Mấu chốt: **không có một “hàm escape mọi thứ”** đúng cho cả literal, identifier, pattern và raw fragment. Mỗi kiểu đầu vào có trách nhiệm riêng.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Nối code từ request vào `WHERE` | Dữ liệu trở thành SQL text | Bind qua placeholder |
| Đặt `'$1'` hoặc `'%s'` trong dấu nháy | Thành literal, bind sai | Placeholder đứng ở vị trí giá trị |
| Dùng `$1` thay tên bảng/cột | Không trở thành identifier | Allowlist + identifier API |
| Dùng `ORDER BY $1` với giá trị `created_at` | Không chọn cột sort đúng | Chọn cột và chiều từ tập cho phép |
| Tin `LIKE` bind tự tìm ký tự `%` nguyên văn | Wildcard làm kết quả rộng | Escape pattern rồi bind |
| `IN ($1)` với `'a,b'` | Không phải hai phần tử | Dùng `ANY($1::TEXT[])` hoặc placeholders an toàn |
| `email = $1` với `NULL` | Không khớp email thiếu | `IS NULL` hoặc null-safe logic |
| Không validate số tiền trước khi ép NUMERIC | Có thể làm tròn sai | Decimal/số nguyên đơn vị nhỏ nhất, validate |
| Lọc ID nhưng quên tenant | Rủi ro đọc/sửa chéo tenant | Scope tenant và quyền |
| Dùng `pool.query` giữa transaction `client.query` | Không cùng kết nối/giao dịch | Dùng cùng client |
| Coi `PREPARE` là thay thế `UNIQUE`/FK | Vẫn có lỗi dữ liệu | DB constraints + transactions |
| Coi mọi `raw SQL` từ ORM tự an toàn | Có thể nối input thô | Review SQL text và parameters |
| Không giới hạn size input/`LIMIT` | Tốn tài nguyên, timeout | Validation, timeout, quota |
| Log mọi bind values | Rò rỉ dữ liệu cá nhân | Giảm/che thông tin log |

## 27. Bài tập tự luyện kèm đáp án

### Bài 1 — Phân biệt cú pháp và giá trị

Câu `SELECT full_name FROM customers WHERE tenant_id=10 AND customer_code='C001'`: đâu là identifier và đâu là giá trị?

**Đáp án:** `customers`, `full_name`, `tenant_id`, `customer_code` là identifier; `10` và `'C001'` là giá trị; `SELECT/FROM/WHERE/AND/=` là cú pháp/toán tử.

### Bài 2 — Python nối chuỗi

Sửa `"WHERE customer_code='" + code + "'"` thành psycopg 3 an toàn.

**Đáp án:**

```python
cur.execute(
    "SELECT customer_id FROM customers WHERE customer_code = %s",
    (code,)
)
```

### Bài 3 — Placeholder trong dấu nháy

`WHERE customer_code = '$1'` có bind mã khách từ `$1` không?

**Đáp án:** Không. `'$1'` là chuỗi literal. Phải dùng placeholder không nằm trong dấu nháy.

### Bài 4 — Tên có dấu nháy

`O'Brien` có phải bị cấm vì nguy cơ SQL injection?

**Đáp án:** Không. Đó có thể là tên hợp lệ. Bind giá trị qua driver và kiểm tra quy tắc tên của nghiệp vụ.

### Bài 5 — Tên cột động

Người dùng chọn tìm theo `email` hay `customer_code`. Tại sao không bind tên cột vào `$1`?

**Đáp án:** Placeholder là giá trị, không là identifier. Chọn một trong các câu SQL cố định hoặc dùng allowlist + identifier quoting, rồi bind giá trị so sánh.

### Bài 6 — Sắp xếp

Giao diện chọn `created desc`. Có thể dùng `ORDER BY $1` với `$1='created_at DESC'` không?

**Đáp án:** Không. Cột và chiều là cấu trúc SQL; chọn chúng từ allowlist. `tenant_id` và `limit` vẫn bind.

### Bài 7 — LIKE nguyên văn

Người dùng nhập `50%` nhưng muốn tìm chính chuỗi có dấu phần trăm. Cần làm gì?

**Đáp án:** Escape wildcard `%` trong ngôn ngữ pattern theo `ESCAPE` đã chọn, rồi bind toàn bộ pattern.

### Bài 8 — Danh sách trạng thái

Viết PostgreSQL lọc `confirmed` và `draft` bằng một mảng tham số.

**Đáp án:**

```sql
SELECT order_code
FROM orders
WHERE tenant_id = $1
  AND order_status = ANY($2::TEXT[]);
```

`$2` là giá trị mảng chứa hai trạng thái.

### Bài 9 — NULL

Nếu email Minh là `NULL`, `WHERE email = $1` với `$1=NULL` có trả Minh không?

**Đáp án:** Không. Dùng `IS NULL` hoặc `IS NOT DISTINCT FROM` nếu yêu cầu so sánh null-safe.

### Bài 10 — Tham số và tenant

Truy vấn bind an toàn `WHERE customer_id = $1` có chắc không đọc chéo tenant không?

**Đáp án:** Không. Phải áp tenant/quyền từ ngữ cảnh xác thực, ví dụ `WHERE tenant_id=$1 AND customer_id=$2`.

### Bài 11 — Kiểu tiền

Bind `250000.49` vào `NUMERIC(14,0)` có bảo đảm không làm tròn sai nghiệp vụ không?

**Đáp án:** Không. PostgreSQL có thể chuyển scale và làm tròn; phải validate hoặc chọn kiểu tiền phù hợp trước.

### Bài 12 — Transaction

Vì sao sau `BEGIN` bằng `client.query` không dùng `pool.query` cho lệnh ghi tiếp theo?

**Đáp án:** Pool có thể chọn kết nối khác. Tất cả bước trong transaction phải dùng cùng client.

### Bài 13 — Prepared statement

Prepared statement có luôn nhanh hơn query không chuẩn bị không?

**Đáp án:** Không. Phụ thuộc kế hoạch, dữ liệu, chỉ mục, driver và tần suất chạy. Cần đo thực tế.

### Bài 14 — Ghi đồng thời

Hai request cùng bind và `INSERT` mã khách trùng. Cơ chế nào chặn được hai hàng trùng cùng tenant?

**Đáp án:** `UNIQUE(tenant_id, customer_code)` ở database. Một request có thể nhận `23505`.

### Bài 15 — Filter tùy chọn

Trong `WHERE ($2 IS NULL OR city=$2)`, `NULL` có nghĩa là gì theo quy ước ví dụ?

**Đáp án:** Bỏ điều kiện lọc city. Nếu cần tìm những hàng có city `NULL` phải dùng quy ước khác và truy vấn phù hợp; đừng nhập nhằng giữa “không filter” và “lọc giá trị thiếu”.

### Bài 16 — Kiểm thử đầu vào

Vì sao chỉ test code `C001` chưa đủ?

**Đáp án:** Cần ký tự đặc biệt, dấu nháy, Unicode, `NULL`, wildcard `LIKE`, danh sách rỗng, tenant khác, giá trị sai kiểu, constraint và transaction.

### Bài 17 — Raw SQL của ORM

Tại sao sử dụng ORM không đảm bảo mọi truy vấn đều đã bind an toàn?

**Đáp án:** Thư viện thường có raw fragment, identifier động và interpolation nhiều ngữ cảnh. Cần kiểm tra từng API: giá trị đi vào parameters hay SQL text.

### Bài 18 — Giới hạn tài nguyên

`LIMIT $1` với số `1000000` đã bind: có nên cho phép vô điều kiện không?

**Đáp án:** Không. Bind chỉ bảo vệ cú pháp; cần giới hạn kích thước trang, chi phí truy vấn, timeout và phân trang phù hợp.

## 28. Checklist trước khi đưa truy vấn vào hệ thống

1. SQL text có được xây từ **mảnh cú pháp do code kiểm soát** không?
2. Có bất kỳ input người dùng nào đang bị **nối/nội suy trực tiếp** vào SQL text không?
3. Placeholder đúng cú pháp driver và **không bị đặt trong dấu nháy** không?
4. Cặp thứ tự/kiểu giữa SQL placeholders và danh sách values có khớp không?
5. Tên bảng/cột/schema động có allowlist, quote identifier và kiểm tra quyền không?
6. `ORDER BY` có dùng cột/chiều từ mảnh SQL tĩnh không?
7. `LIKE` có làm rõ tìm literal hay tìm wildcard không?
8. `IN/ANY` có xử lý danh sách rỗng, một phần tử và rất dài không?
9. `NULL` có phân biệt “bỏ filter”, “tìm NULL” và “so sánh null-safe” không?
10. Giá trị tiền, timestamp, boolean, JSON và Unicode có validation kiểu/miền không?
11. Từng query có áp đúng phạm vi tenant và quyền của người gọi không?
12. Có đủ PK/FK/UNIQUE/CHECK để bảo vệ dữ liệu khi ứng dụng gặp race condition không?
13. Các câu trong một transaction có dùng cùng connection/client không?
14. Có chính sách idempotency/retry và phân loại SQLSTATE không?
15. `LIMIT`, kích thước mảng, timeout và số phép nối có được giới hạn không?
16. Có kiểm thử SQL text/values và integration test với DBMS không?
17. Log có đủ để debug nhưng không tiết lộ dữ liệu nhạy cảm không?
18. Đã đo query plan/index và chi phí thực tế trên workload đại diện chưa?

## 29. Ghi nhớ cốt lõi

**Tham số hóa là ranh giới rõ ràng giữa cú pháp SQL và giá trị dữ liệu.** Mã khách, tên, ngày giờ, tiền, trạng thái, cursor, danh sách lọc được bind bằng API của driver: `$1` với `pg`, `%s` với `psycopg`, `?` với JDBC. Giá trị không được tự trở thành tên bảng, từ khóa, toán tử hay một biểu thức SQL mới.

Khi phải thay đổi cấu trúc, ví dụ tên cột, `ORDER BY` hoặc loại bộ lọc, hãy chọn **cú pháp từ allowlist** và quote identifier đúng ngữ cảnh. Khi xử lý `LIKE`, `ANY`, `NULL`, tiền hay timestamp, vẫn cần giải thích **ngữ nghĩa dữ liệu**, không chỉ “đã bind nên an toàn”.

Cuối cùng, tham số hóa **không thay thế** authorization theo tenant, validation, constraint, transaction, idempotency, kiểm thử và giám sát. Trong **DATABASE_FUNDAMENTALS**, đây là thói quen nền để viết ứng dụng kết nối cơ sở dữ liệu **đúng, an toàn, kiểm thử được và vận hành đáng tin cậy**.
