# Dùng truy vấn tham số hóa và tách dữ liệu khỏi câu lệnh

Một chuỗi mà người dùng nhập có thể chứa dấu nháy đơn, dấu phần trăm, chữ Unicode, ký tự xuống dòng hoặc những đoạn trông giống câu lệnh SQL. **Ứng dụng an toàn phải xử lý chuỗi ấy như dữ liệu**, không để nó quyết định cấu trúc câu lệnh. Khi giá trị được nối trực tiếp vào SQL text, một **lỗi SQL injection (SQLi)** có thể khiến database diễn giải một phần dữ liệu thành cú pháp truy vấn. Cách khắc phục chủ đạo là **xây dựng câu lệnh SQL với cấu trúc do ứng dụng kiểm soát và bind mọi giá trị động bằng parameter API của database driver**.

Chẳng hạn, hệ thống cho phép tìm đơn hàng theo mã **O'Reilly-001**. Dấu nháy đơn vốn là dữ liệu hợp lệ của người dùng, nhưng nếu được nối trực tiếp vào cặp dấu nháy SQL thì có thể phá chuỗi literal. Với **PreparedStatement**, dấu nháy nằm trong **tham số dữ liệu**, không thể kết thúc literal để thêm toán tử hoặc điều kiện SQL. Điều này cũng áp dụng với dữ liệu lấy từ message queue, file CSV, database, API bên thứ ba hoặc mã do hệ thống sinh ra, không riêng input HTTP.

Bài thuộc chương **Khắc phục và xác minh** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun giúp người học phân biệt **SAST** với **DAST**, lựa chọn kỹ thuật phát hiện lỗ hổng trong mã nguồn và ứng dụng chạy thật, đọc/xác minh cảnh báo, xử lý false positive và tích hợp **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Bài tập trung vào **dùng truy vấn tham số hóa và tách dữ liệu khỏi câu lệnh**, giải thích cách sửa đúng và chứng minh fix có hiệu lực qua unit/integration/security tests.

**Mục tiêu học tập:**

- Phân biệt **SQL template**, **parameter marker**, **bind value**, **identifier** và **SQL keyword**; giải thích vì sao dữ liệu không được trở thành cú pháp.
- Sửa mã Java/JDBC từ **Statement + string concatenation** sang **PreparedStatement + setXXX**, kể cả đọc, ghi và batch.
- Sử dụng **JdbcTemplate**, **NamedParameterJdbcTemplate**, **JPA/Hibernate JPQL/native query**, và biết giới hạn của query builders.
- Xử lý an toàn các phần phức tạp: **LIKE**, **IN**, **ORDER BY**, sort direction, LIMIT/OFFSET, nullable fields, optional filters và dynamic identifiers.
- Biết vì sao **stored procedure, ORM, validation, escaping, WAF** không tự bảo đảm chống SQLi.
- Giữ **authorization, tenant isolation, least privilege** song song với parameter binding; bind đúng không làm một query trái quyền trở thành hợp pháp.
- Xác minh fix bằng **CodeQL, Semgrep, ZAP, SQL logging có kiểm soát, Testcontainers/integration tests và CI/CD quality gate**; không đánh dấu thành công chỉ vì scanner im lặng.

> **Giới hạn an toàn:** Chỉ thực hành với database và API staging/lab được cấp quyền, có dữ liệu giả và backup/rollback. Không chạy active scan vào hệ thống production, không thử payload phá dữ liệu, không dùng tài khoản thật và không đưa SQL logs chứa PII/credentials vào ticket. Hostname **.test**, tenant, user và order ID dưới đây đều là ví dụ.

## 1. SQL injection xảy ra khi dữ liệu đi vào cú pháp

Database cần hai loại thông tin:

1. **Cấu trúc truy vấn**: SELECT/INSERT/UPDATE/DELETE, table, column, operator, JOIN, ORDER BY, WHERE logic.
2. **Giá trị dữ liệu**: mã đơn, email, trạng thái, giá, tenant ID, ngày bắt đầu/kết thúc, từ khóa tìm kiếm.

Khi tạo toàn bộ SQL bằng nối chuỗi, hai loại này bị trộn.

~~~java
// Không an toàn: input có thể làm thay đổi SQL text.
String code = request.getParameter("code");

String sql =
    "SELECT id, status FROM orders WHERE code = '" + code + "'";

try (Statement statement = connection.createStatement();
     ResultSet rs = statement.executeQuery(sql)) {
    // ...
}
~~~

Với code bằng **O'Reilly-001**, SQL có thể thành:

~~~sql
SELECT id, status
FROM orders
WHERE code = 'O'Reilly-001'
~~~

Lỗi parse xuất hiện do **dữ liệu chứa dấu nháy** chứ không phải vì người dùng tấn công. Một giá trị được chọn có chủ đích để thay đổi logic truy vấn có thể gây hệ quả nghiêm trọng hơn, tùy dialect, DB permissions và execution context.

### 1.1. Hình dung đường đi từ nguồn tới SQL sink

~~~mermaid
flowchart LR
    A["HTTP / file / queue / DB dữ liệu chưa tin cậy"] --> B["Controller / worker"]
    B --> C["Service transformations"]
    C --> D{"SQL construction"}
    D -- "Nối dữ liệu vào SQL text" --> E["SQL syntax có thể bị thay đổi"]
    D -- "Fixed template + typed bind" --> F["Dữ liệu chỉ giữ vai trò giá trị"]
    E --> G["Database parser / execution"]
    F --> G
~~~

**Nguyên tắc phòng vệ:** *SQL syntax được quyết định bởi code đáng tin; data values được truyền qua parameter bindings*. Giữ nguyên nguyên tắc ở tất cả layers, kể cả stored procedures và dynamic helpers.

### 1.2. SQLi không chỉ là biểu thức trong WHERE

| Nơi dữ liệu bị nối | Nguy cơ |
|---|---|
| WHERE condition | Thay đổi điều kiện lọc |
| UPDATE SET / WHERE | Sửa bản ghi ngoài dự định |
| INSERT values | Thay dữ liệu hoặc làm hỏng câu lệnh |
| ORDER BY | Chèn biểu thức SQL hoặc đổi semantics |
| LIMIT / OFFSET | Thay cấu trúc/chi phí truy vấn nếu không bind/validate |
| SELECT projection | Chọn biểu thức/cột không được phép |
| FROM table name | Truy cập bảng ngoài ý định |
| Stored procedure dynamic EXECUTE | Cú pháp nguy hiểm xuất hiện bên trong routine |
| JPQL/HQL query string | Injection vào ngôn ngữ truy vấn ORM |
| Native SQL trong ORM | SQLi như JDBC |
| Database function/operator dynamic arguments | Có thể ảnh hưởng cú pháp nếu lắp chuỗi không an toàn |

**Không phải mọi input ở từng vị trí đều được phép bind.** Giá trị thông thường bind được; tên bảng/cột và keywords cần giải pháp **allowlist/tập cấu trúc cố định**.

## 2. Cơ chế truy vấn tham số hóa hoạt động như thế nào?

Một parameterized query được thiết kế trước, với các **placeholder** ở vị trí cần dữ liệu.

~~~sql
SELECT id, status
FROM orders
WHERE tenant_id = ? AND code = ?
~~~

Ứng dụng sau đó truyền **tenantId** và **code** dưới dạng tham số, thay vì dùng string concatenation.

~~~text
SQL template (trusted application-controlled):
    SELECT id, status FROM orders WHERE tenant_id = ? AND code = ?

Bindings:
    parameter 1: tenant-A, SQL type VARCHAR
    parameter 2: O'Reilly-001, SQL type VARCHAR

Interpretation:
    code is a single data value.
    Its quote and punctuation are NOT SQL operators.
~~~

Driver/framework chịu trách nhiệm biểu diễn và truyền giá trị cho database đúng API/dialect. **Ứng dụng không tự đặt dấu nháy quanh placeholder**, không tự escape rồi nối vào chuỗi.

### 2.1. Cơ chế truyền parameter không nhất thiết giống nhau trên wire

Tùy database, driver và cấu hình, prepared/bound statements có thể dùng **server-side prepare**, protocol bind hoặc **client-side emulation** có xử lý literal theo chuẩn driver. Không nên khẳng định mọi JDBC PreparedStatement luôn gửi SQL và values thành hai packet vật lý riêng, hoặc luôn cache execution plan. Điều cần xác minh là **semantic binding an toàn của API/driver đang dùng**, không phải tên gọi PreparedStatement tự động bảo đảm mọi cách xây query an toàn.

**Một prepared statement có thể vẫn nguy hiểm** nếu biến SQL template được tạo từ input trước khi gọi prepareStatement.

### 2.2. Ví dụ phản chứng

~~~java
// SAI: input được nối vào template trước khi prepare.
String sql =
    "SELECT id FROM orders WHERE code = '" + userInput + "'";

PreparedStatement ps = connection.prepareStatement(sql);
ResultSet rs = ps.executeQuery();
~~~

Dù object mang tên **PreparedStatement**, **SQL text đã bị trộn**. Muốn an toàn, marker phải tồn tại trong **trusted template**, còn input chỉ được đưa vào **setXXX / parameter binding**.

## 3. JDBC PreparedStatement: sửa một truy vấn SELECT

### 3.1. Mã cũ không an toàn

~~~java
public Optional<Order> findByCodeUnsafe(
        Connection connection, String code) throws SQLException {

    String sql = "SELECT id, code, status FROM orders " +
                 "WHERE code = '" + code + "'";

    try (Statement statement = connection.createStatement();
         ResultSet rs = statement.executeQuery(sql)) {
        if (!rs.next()) {
            return Optional.empty();
        }
        return Optional.of(new Order(
                rs.getLong("id"),
                rs.getString("code"),
                rs.getString("status")));
    }
}
~~~

Nối dấu nháy đơn theo cách trên khiến dữ liệu ảnh hưởng cấu trúc câu lệnh. Không nên giữ mã này dù đầu vào hiện đã có regex kiểm tra.

### 3.2. Mã sửa dùng bind

~~~java
public Optional<Order> findByCode(
        Connection connection,
        String tenantId,
        String code) throws SQLException {

    String sql = """
        SELECT id, code, status
        FROM orders
        WHERE tenant_id = ? AND code = ?
        """;

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setString(1, tenantId);
        ps.setString(2, code);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                return Optional.empty();
            }

            return Optional.of(new Order(
                    rs.getLong("id"),
                    rs.getString("code"),
                    rs.getString("status")));
        }
    }
}
~~~

**Đặc điểm quan trọng:**

- SQL template có cấu trúc cố định.
- Dấu **?** dùng cho value, không nằm trong cặp nháy **'?'**.
- **setString(1, tenantId)** gắn giá trị vào placeholder thứ nhất; JDBC đánh index parameter từ **1**, không từ 0.
- **setString(2, code)** truyền dữ liệu nguyên vẹn, bao gồm dấu nháy.
- **try-with-resources** đóng statement/result set; không ảnh hưởng trực tiếp SQLi nhưng giúp quản lý tài nguyên.
- Code ví dụ dùng **Order record/class** đã được khai báo ở ứng dụng; đây là minh họa method, không phải project có thể chạy độc lập.
- Giá trị **tenantId** phải lấy từ **identity/membership đã xác minh phía server**, không từ request query tự khai báo; bind không thay authorization.

### 3.3. PreparedStatement không thay quyền dữ liệu

Một query này có thể miễn SQLi nhưng vẫn sai phân quyền:

~~~java
PreparedStatement ps = connection.prepareStatement(
    "SELECT id, amount FROM invoices WHERE id = ?");
ps.setLong(1, requestedInvoiceId);
~~~

Nếu caller A được phép chọn ID hóa đơn của B mà service không có tenant/object guard, vẫn có **BOLA/IDOR**. Parameterization chỉ làm **giá trị không phá cú pháp**, không quyết định dữ liệu người dùng được xem.

## 4. Bind đúng kiểu dữ liệu, không chỉ bind chuỗi

JDBC cung cấp các phương thức như:

| Dữ liệu | JDBC setter thường dùng | Lưu ý |
|---|---|---|
| Văn bản, code | setString | Giữ nguyên Unicode/dấu nháy |
| Số nguyên | setInt, setLong | Validate range, overflow |
| Tiền/decimal | setBigDecimal | Tránh dùng float cho tiền |
| Boolean | setBoolean | Tùy DB/dialect |
| Ngày/giờ | setDate, setTimestamp hoặc setObject kiểu phù hợp | Timezone/semantics rõ |
| UUID | setObject với UUID khi driver hỗ trợ | Không đoán kiểu từ String |
| Byte array | setBytes hoặc stream API phù hợp | Giới hạn kích thước |
| NULL | setNull(index, sqlType) hoặc setObject đúng type | NULL có semantics khác string rỗng |
| JSON/array | API driver/dialect thích hợp | Parameterize toàn JSON payload |

### 4.1. Ví dụ UPDATE có nhiều loại tham số

~~~java
String sql = """
    UPDATE invoices
       SET status = ?, updated_at = ?
     WHERE tenant_id = ? AND id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "PAID");
    ps.setTimestamp(2, Timestamp.from(Instant.now()));
    ps.setString(3, verifiedTenantId);
    ps.setLong(4, invoiceId);

    int updated = ps.executeUpdate();
    if (updated != 1) {
        // Decide not-found, concurrency, or forbidden by policy.
    }
}
~~~

**Không tự trả 200** nếu updated=0/khác kỳ vọng. Kiểm owner/tenant, optimistic locking, transaction và idempotency riêng. Không copy data từ bản ghi khác tenant chỉ vì query đã bind.

### 4.2. NULL và IS NULL

Trong SQL, **column = NULL** không có nghĩa như một phép so bằng giá trị thông thường. Dùng **IS NULL** hoặc **IS NOT NULL** với cấu trúc query do ứng dụng chọn.

~~~java
String sql = """
    SELECT id
    FROM orders
    WHERE tenant_id = ?
      AND archived_at IS NULL
    """;
~~~

Nếu bộ lọc optional null, code nên **chọn một template/fragment cố định** có hoặc không có điều kiện, rồi bind các values tương ứng; đừng nối trực tiếp input để tạo cú pháp.

### 4.3. Bind values không tự validate business rules

Số lượng âm, ngày cuối trước ngày đầu, hoặc mã đơn quá dài vẫn có thể là dữ liệu **không hợp nghiệp vụ** dù không gây SQLi. Phải áp **input validation** theo domain: type, length, range, allowlist khi phù hợp, và error response sạch.

## 5. SQL structure: đâu là vị trí có thể đặt parameter marker?

| Thành phần | Dùng bind marker? | Giải pháp |
|---|---|---|
| Giá trị so sánh trong WHERE | **Có** | WHERE code = ? |
| Giá trị INSERT/UPDATE | **Có** | VALUES (?, ?) |
| Pattern của LIKE | **Có** | LIKE ? với pattern bind |
| Giá trị giới hạn/offset | Tùy DB/dialect, thường có hỗ trợ | LIMIT ? OFFSET ? cùng validate |
| Phần tử trong IN | **Có** nhưng cần số marker phù hợp hoặc array API | Expand placeholders/NamedParameterJdbcTemplate |
| Table name trong FROM | **Không** | Fixed table hoặc allowlist mapping |
| Column name trong SELECT/WHERE | **Không** | Fixed field mapping |
| Column name trong ORDER BY | **Không** | Enum/allowlist mapping |
| ASC / DESC | **Không** | Enum/boolean chọn literal cố định |
| Từ khóa SQL, JOIN, UNION, operator | **Không theo cách dùng data values** | Code-defined alternatives |
| Query fragment cả chuỗi | **Không** | Không cho caller truyền raw SQL |
| Procedure name | Thường không được bind như data value | Allowlist các routine có quyền |
| JSON path expression | Tùy DB/API, cần phân biệt value với path syntax | Dùng function parameterization hoặc allowlist |

**Sai lầm phổ biến:** coi **ORDER BY ?** là cách đổi tên cột. Đây thường là **một biểu thức giá trị hằng**, không phải identifier mà database dùng để chọn column. Cấu trúc phải được ứng dụng ánh xạ trước.

### 5.1. Cấu trúc do code chọn có thể nối string không?

Có, **nối các đoạn SQL literal cố định được sở hữu bởi ứng dụng** khác với nối **input data**. Chẳng hạn, chọn một trong ba field đã review và đưa literal tương ứng vào ORDER BY:

~~~java
String orderBy = switch (sortField) {
    case "createdAt" -> "created_at";
    case "amount" -> "total_amount";
    case "status" -> "status";
    default -> throw new IllegalArgumentException("Unsupported sort field");
};

String sql = """
    SELECT id, created_at, total_amount, status
    FROM orders
    WHERE tenant_id = ?
    ORDER BY """ + orderBy + " ASC";
~~~

Ở đây **sortField không bao giờ được chèn nguyên văn**; chỉ **literal trong mapping** được đưa vào SQL. Nếu sortField khác tên dự kiến, phải fail closed.

## 6. Xử lý ORDER BY và chiều sắp xếp an toàn

Một API thường cho phép:

~~~text
GET /api/v1/orders?sort=createdAt&direction=desc
~~~

Phản ví dụ:

~~~java
String sql = "SELECT id FROM orders ORDER BY " +
             request.getParameter("sort") + " " +
             request.getParameter("direction");
~~~

Đây là **SQL structure injection** vì dữ liệu kiểm soát tên cột và keyword. Bind marker không thay thế được identifier, phải dùng **allowlist**.

### 6.1. Sửa dùng mapping cố định

~~~java
enum SortField {
    CREATED_AT, TOTAL_AMOUNT, STATUS
}

enum SortDirection {
    ASC, DESC
}

static String toSqlColumn(SortField field) {
    return switch (field) {
        case CREATED_AT -> "created_at";
        case TOTAL_AMOUNT -> "total_amount";
        case STATUS -> "status";
    };
}

static String toSqlDirection(SortDirection direction) {
    return direction == SortDirection.DESC ? "DESC" : "ASC";
}
~~~

Ghép từ **hai hàm trả literal đã biết**, không ghép chuỗi người dùng:

~~~java
String sql = """
    SELECT id, status, created_at
    FROM orders
    WHERE tenant_id = ?
    ORDER BY """ + toSqlColumn(field) +
             " " + toSqlDirection(direction) + ", id ASC";
~~~

**id ASC** tạo tie-break ổn định cho phân trang. Nhưng một field dù nằm trong enum vẫn cần **authorization theo field** nếu sản phẩm không cho một số role suy đoán dữ liệu nhạy cảm thông qua thứ tự.

### 6.2. Vì sao kiểm regex tên cột là chưa đủ?

Regex **[a-zA-Z_]+** có thể chặn nhiều ký tự SQLi, nhưng vẫn cho caller chọn tên cột không được phép, ví dụ **internal_status**. **Allowlist theo nghiệp vụ** tốt hơn kiểm chỉ syntax.

### 6.3. Mapping tên bảng và schema

Nếu ứng dụng có hai bảng report đã được duyệt:

~~~java
String table = switch (reportType) {
    case "daily" -> "orders_daily_report";
    case "monthly" -> "orders_monthly_report";
    default -> throw new IllegalArgumentException("Unknown report type");
};
~~~

Sau khi chọn table cố định, vẫn bind **tenantId, range, status**. Không lấy tenantId làm schema/table name rồi nối vào SQL; cách thiết kế multi-tenant schema cần server-side mapping bảo vệ, identifier quoting đúng dialect và least privilege.

## 7. JdbcTemplate trong Spring: dùng overload bind parameters

Spring **JdbcTemplate** hỗ trợ positional parameters. Khi dùng overload truyền **Object[]/varargs hoặc PreparedStatementSetter** với SQL template, framework sử dụng parameter binding theo JDBC API.

### 7.1. Không an toàn

~~~java
// Không an toàn.
String sql = "SELECT id FROM orders WHERE code = '" + code + "'";
return jdbcTemplate.queryForList(sql, Long.class);
~~~

### 7.2. An toàn với value markers

~~~java
public List<Long> idsByTenantAndCode(
        String verifiedTenantId, String code) {

    String sql = """
        SELECT id
        FROM orders
        WHERE tenant_id = ? AND code = ?
        """;

    return jdbcTemplate.queryForList(
        sql, Long.class, verifiedTenantId, code);
}
~~~

**Lưu ý:** Các overload API có thể thay đổi signature/deprecation theo version Spring. Xem documentation của phiên bản framework đang dùng. Điều phải giữ nguyên là **SQL template riêng** và các arguments được bind, không phải loại method name nào cũng tự an toàn.

### 7.3. Với RowMapper

~~~java
public List<OrderSummary> listOrders(
        String verifiedTenantId,
        String status) {

    String sql = """
        SELECT id, code, status
        FROM orders
        WHERE tenant_id = ? AND status = ?
        ORDER BY id
        """;

    return jdbcTemplate.query(
        sql,
        (rs, rowNum) -> new OrderSummary(
            rs.getLong("id"),
            rs.getString("code"),
            rs.getString("status")),
        verifiedTenantId,
        status
    );
}
~~~

**OrderSummary** là DTO ví dụ. **verifiedTenantId** phải lấy từ security context đã được xác minh; không dùng body/query tenantId để vượt quyền.

### 7.4. Phản ví dụ dùng JdbcTemplate nhưng vẫn SQLi

~~~java
String sql = "SELECT id FROM orders WHERE code = '" + input + "'";

// Truyền vào jdbcTemplate không cứu SQL text đã bị nối.
jdbcTemplate.queryForList(sql, Long.class);
~~~

Tên framework không làm một string query nguy hiểm thành an toàn. Cần review **đường hình thành SQL string**.

## 8. NamedParameterJdbcTemplate: biểu đạt tham số theo tên

Với query nhiều bộ lọc, positional index 1/2/3 dễ gắn nhầm. **NamedParameterJdbcTemplate** cho phép **:paramName**, framework chuyển sang các parameter bindings phù hợp.

~~~java
public List<OrderSummary> search(
        String verifiedTenantId, String status, Instant from) {

    String sql = """
        SELECT id, code, status
        FROM orders
        WHERE tenant_id = :tenantId
          AND status = :status
          AND created_at >= :fromTime
        ORDER BY id
        """;

    MapSqlParameterSource params = new MapSqlParameterSource()
        .addValue("tenantId", verifiedTenantId)
        .addValue("status", status)
        .addValue("fromTime", Timestamp.from(from));

    return namedParameterJdbcTemplate.query(
        sql, params,
        (rs, rowNum) -> new OrderSummary(
            rs.getLong("id"),
            rs.getString("code"),
            rs.getString("status")));
}
~~~

**Không để SQL text do người dùng cung cấp**, dù mọi phần giá trị khác được bind.

### 8.1. Reuse cùng parameter nhiều lần

~~~sql
SELECT id
FROM orders
WHERE tenant_id = :tenantId
  AND (
    code = :keyword
    OR external_reference = :keyword
  )
~~~

Một parameter được dùng ở hai biểu thức nhưng vẫn chỉ là **giá trị**. Spring chịu trách nhiệm biểu diễn các bindings cần thiết ở underlying statement.

### 8.2. Tránh nhầm tên parameter với identifier

~~~sql
-- Sai mục tiêu: placeholder là một giá trị, không phải tên cột.
SELECT id FROM orders ORDER BY :sortColumn
~~~

Cần mapping **sortColumn** sang literal cố định như mục 6, không truyền vào MapSqlParameterSource với kỳ vọng đổi cấu trúc SQL.

## 9. LIKE: bind parameter chưa đồng nghĩa tìm chuỗi literal

Trong SQL, toán tử **LIKE** hiểu **%** là không hoặc nhiều ký tự và **_** là một ký tự (tùy collation/dialect). Nếu pattern được bind qua PreparedStatement, input không thể đổi cú pháp của toàn câu SQL. Tuy vậy, **LIKE wildcards vẫn được diễn giải bên trong giá trị pattern**, khiến kết quả tìm kiếm có thể rộng hơn dự định.

### 9.1. Khi chủ đích cho wildcard search

~~~java
String pattern = "%" + searchText + "%";
String sql = """
    SELECT id, title
    FROM products
    WHERE tenant_id = ? AND title LIKE ?
    """;
return jdbcTemplate.query(
    sql, productRowMapper, verifiedTenantId, pattern);
~~~

Cách này chống **SQL injection** do dấu nháy hay biểu thức SQL bị chèn, nhưng nếu user gõ **%** thì đó vẫn là wildcard của LIKE. Nếu đây là yêu cầu tìm kiếm có wildcard, cần limit, timeout và mô tả chức năng cho người dùng.

### 9.2. Khi cần tìm đúng ký tự % và _

Nếu tìm literal **100% complete**, phải escape wildcard LIKE theo dialect. Ví dụ PostgreSQL dùng dấu **!** làm escape char:

~~~java
static String escapeLikeLiteral(String raw) {
    return raw.replace("!", "!!")
              .replace("%", "!%")
              .replace("_", "!_");
}

String pattern = "%" + escapeLikeLiteral(searchText) + "%";

String sql = """
    SELECT id, title
    FROM products
    WHERE tenant_id = ?
      AND title LIKE ? ESCAPE '!'
    """;

return jdbcTemplate.query(
    sql, productRowMapper, verifiedTenantId, pattern);
~~~

**Đây là hai lớp khác nhau:** value binding chống việc dữ liệu trở thành cú pháp SQL; escape wildcard điều chỉnh semantics của **LIKE**. Hàm escapeLikeLiteral **không thay thế parameter binding**. Test với dấu **%, _, !**, Unicode, dấu nháy và chuỗi rỗng trong database thử nghiệm.

## 10. IN: danh sách giá trị vẫn phải được bind

Một API lọc nhiều trạng thái thường dùng điều kiện **status IN (...)**. Không được nối raw danh sách từ request vào SQL text.

### 10.1. Không an toàn

~~~java
// Không an toàn: người dùng chi phối SQL text.
String sql =
    "SELECT id FROM orders WHERE status IN (" + csvFromRequest + ")";
~~~

### 10.2. NamedParameterJdbcTemplate mở rộng danh sách

~~~java
public List<Long> findIdsByStatuses(
        String verifiedTenantId, List<String> statuses) {

    if (statuses == null || statuses.isEmpty()) {
        return List.of(); // Explicit semantics for empty filter.
    }
    if (statuses.size() > 50) {
        throw new IllegalArgumentException("Too many statuses");
    }

    String sql = """
        SELECT id
        FROM orders
        WHERE tenant_id = :tenantId
          AND status IN (:statuses)
        ORDER BY id
        """;

    MapSqlParameterSource params = new MapSqlParameterSource()
        .addValue("tenantId", verifiedTenantId)
        .addValue("statuses", statuses);

    return namedParameterJdbcTemplate.queryForList(
        sql, params, Long.class);
}
~~~

Spring **NamedParameterJdbcTemplate** mở rộng danh sách thành số parameter markers phù hợp và bind từng phần tử; JDBC không có placeholder trực tiếp đại diện cho số lượng phần tử **IN** biến thiên theo cách phổ quát. Cần giới hạn kích thước, xử lý empty list theo contract, và kiểm giới hạn dialect/database.

### 10.3. Nếu tạo markers thủ công

~~~java
String markers = String.join(
    ", ", Collections.nCopies(ids.size(), "?"));

String sql = "SELECT id FROM orders " +
    "WHERE tenant_id = ? AND id IN (" + markers + ")";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, verifiedTenantId);
    for (int i = 0; i < ids.size(); i++) {
        ps.setLong(i + 2, ids.get(i));
    }
    // Execute query and read results.
}
~~~

Ở đây chỉ nối các literal **?** do code tạo; **không nối ID values**. Điều kiện tiên quyết: danh sách không rỗng, giới hạn độ dài, kiểu phần tử hợp lệ. **Bind không tự kiểm quyền** với các ID thuộc tenant khác; giữ điều kiện tenant hoặc authorization tương đương.

## 11. LIMIT/OFFSET: binding và kiểm tài nguyên

Nếu dùng PostgreSQL hoặc dialect hỗ trợ bind tại LIMIT/OFFSET:

~~~java
int size = Math.min(Math.max(requestedSize, 1), 100);
if (pageIndex < 0) {
    throw new IllegalArgumentException("Negative page index");
}
long offset = Math.multiplyExact((long) pageIndex, size);

String sql = """
    SELECT id, code, created_at
    FROM orders
    WHERE tenant_id = ?
    ORDER BY created_at DESC, id DESC
    LIMIT ? OFFSET ?
    """;

return jdbcTemplate.query(
    sql, orderRowMapper, verifiedTenantId, size, offset);
~~~

**Hai vấn đề khác nhau:** bind giá trị để tránh injection; validate độ lớn để tránh truy vấn tiêu thụ tài nguyên. Một parser số nguyên không tự bảo đảm pageSize hợp nghiệp vụ. Các dialect khác có syntax phân trang riêng; kiểm database thực tế.

Với dữ liệu lớn, cân nhắc **keyset pagination** dựa trên cursor đã được bind:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = ?
  AND (created_at, id) < (?, ?)
ORDER BY created_at DESC, id DESC
LIMIT ?
~~~

Cursor cũng cần được kiểm **tenant ownership và kiểu dữ liệu**, không được dùng để đoán object của user khác.

## 12. Bộ lọc động: chỉ nối fragment được code sở hữu

Một endpoint search có status, thời gian và amount optional:

~~~java
StringBuilder sql = new StringBuilder("""
    SELECT id, code, status, amount
    FROM orders
    WHERE tenant_id = :tenantId
    """);

MapSqlParameterSource params = new MapSqlParameterSource()
    .addValue("tenantId", verifiedTenantId);

if (status != null) {
    sql.append(" AND status = :status");
    params.addValue("status", status);
}

if (fromTime != null) {
    sql.append(" AND created_at >= :fromTime");
    params.addValue("fromTime", Timestamp.from(fromTime));
}

if (minAmount != null) {
    sql.append(" AND amount >= :minAmount");
    params.addValue("minAmount", minAmount);
}

sql.append(" ORDER BY id DESC");

return namedParameterJdbcTemplate.query(
    sql.toString(), params, orderRowMapper);
~~~

Cách này tạo query string động nhưng **chỉ bằng các SQL literals cố định**; toàn bộ data values nằm trong parameter source. Đừng dùng:

~~~java
if (status != null) {
    sql.append(" AND status = '" + status + "'");
}
~~~

**Một nhánh không bind** đủ để tạo lỗi dù các nhánh khác dùng parameters.

### 12.1. Optional filter và NULL

**status = :status** khi status null không tương đương **status IS NULL**. Thiết kế rõ ba trường hợp: **không lọc**, **lọc trường IS NULL**, **lọc một giá trị cụ thể**. Lựa chọn fragment từ code, không biến chuỗi của user thành SQL keywords.

### 12.2. Query builders và dynamic DSL

**jOOQ**, **Querydsl**, **JPA Criteria API** và những framework tương đương có thể sinh SQL từ biểu thức typed. Nhưng nếu code cho phép **raw SQL/plain SQL fragment**, nguy cơ quay lại. Tất cả field names, functions và order expressions được chọn động phải từ allowlist; các giá trị vẫn bind.

## 13. JPA/Hibernate: HQL/JPQL cũng bị injection nếu nối chuỗi

ORM không tự loại SQLi/HQL injection nếu query language string được xây từ user input.

### 13.1. Không an toàn

~~~java
String hql =
    "select o from OrderEntity o where o.code = '" + code + "'";

List<OrderEntity> orders =
    entityManager.createQuery(hql, OrderEntity.class)
                 .getResultList();
~~~

### 13.2. An toàn qua named parameters

~~~java
List<OrderEntity> orders = entityManager
    .createQuery("""
        select o
        from OrderEntity o
        where o.tenantId = :tenantId
          and o.code = :code
        """, OrderEntity.class)
    .setParameter("tenantId", verifiedTenantId)
    .setParameter("code", code)
    .getResultList();
~~~

**Tên entity/field** nằm trong template do code kiểm soát. Values dùng **setParameter**. Nếu dùng **createNativeQuery**, vẫn phải bind values và kiểm raw fragments.

### 13.3. JPA Criteria API

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<OrderEntity> cq =
    cb.createQuery(OrderEntity.class);

Root<OrderEntity> root = cq.from(OrderEntity.class);
cq.select(root).where(
    cb.equal(root.get("tenantId"), verifiedTenantId),
    cb.equal(root.get("code"), code));

return entityManager.createQuery(cq).getResultList();
~~~

Criteria giúp dựng expression tree thay string, nhưng **property paths** lấy từ input cần mapping vào các thuộc tính cho phép, không cho user tự chọn path nhạy cảm.

### 13.4. Spring Data JPA

~~~java
@Query("""
    select o
    from OrderEntity o
    where o.tenantId = :tenantId
      and o.code = :code
    """)
List<OrderEntity> findByTenantAndCode(
    @Param("tenantId") String tenantId,
    @Param("code") String code);
~~~

Spring Data derived queries và named parameters thường loại việc nối values vào query text. Nhưng custom native query, query string tự ghép, dynamic sort expression và raw SQL vẫn phải review. **ORM không tự quyết định quyền truy cập tenant**.

## 14. SQL mappers khác: MyBatis bind khác raw substitution

Một số framework hỗ trợ cả **parameter binding** và **text interpolation**. Với **MyBatis**, syntax **#{value}** thường tạo parameter binding, còn **dollar-brace text substitution** đưa text thẳng vào SQL; vì thế nếu user chi phối substitution thì nguy cơ SQL injection.

~~~xml
<!-- Mapper chỉ dùng value binding. -->
<select id="findByCode" resultType="OrderDto">
  SELECT id, code, status
  FROM orders
  WHERE tenant_id = #{tenantId}
    AND code = #{code}
</select>
~~~

Khi muốn thay tên bảng/cột bằng string, không được lấy input trực tiếp cho raw substitution. Tạo mapping chính xác ở phía ứng dụng với cấu trúc SQL được kiểm. Với mỗi framework/library, đọc đúng tài liệu version; không xem từ **mapper**, **ORM**, **repository** là bằng chứng tự động chống SQLi.

## 15. Stored procedure: bind lời gọi ngoài chưa đủ

Procedure có thể chạy static SQL an toàn, nhưng cũng có thể tạo dynamic SQL nguy hiểm **bên trong**.

### 15.1. Lời gọi chưa an toàn

~~~java
String sql =
    "{call update_order_status('" + orderCode + "', 'PAID')}";

CallableStatement cs = connection.prepareCall(sql);
cs.execute();
~~~

Đã dùng CallableStatement nhưng **orderCode được nối trước khi prepare**.

### 15.2. Gọi procedure bằng bind parameters

~~~java
try (CallableStatement cs =
         connection.prepareCall("{call update_order_status(?, ?)}")) {
    cs.setString(1, orderCode);
    cs.setString(2, "PAID");
    cs.execute();
}
~~~

Cách này bảo vệ giá trị ở **lời gọi bên ngoài**, chưa chứng minh những câu SQL mà procedure tự xây là an toàn.

### 15.3. PostgreSQL PL/pgSQL: EXECUTE ... USING

Khi procedure thực sự cần chọn tên bảng động, ví dụ PostgreSQL:

~~~sql
-- table_name phải đến từ allowlist tin cậy, không từ user trực tiếp.
EXECUTE format(
    'UPDATE %I SET status = $1 WHERE tenant_id = $2 AND id = $3',
    table_name
)
USING new_status, verified_tenant_id, order_id;
~~~

- **format với %I** quote SQL identifier theo PostgreSQL, nhưng **không cấp quyền cho phép sử dụng bảng ấy**. Vẫn kiểm allowlist và quyền.
- **USING** bind dữ liệu vào **$1, $2, $3**.
- Không dùng format thay cho bind với data values.
- **SECURITY DEFINER** procedures có thể chạy với quyền tăng; kiểm **search_path**, schema qualification, EXECUTE privileges và owner context.

**Không áp cú pháp PL/pgSQL này cho Oracle/SQL Server/MySQL** nếu chưa đọc dialect; mỗi DB có cơ chế dynamic SQL riêng.

## 16. Second-order injection: dữ liệu từng được lưu an toàn vẫn nguy hiểm

SQLi không chỉ đến trực tiếp từ HTTP request. Một chuỗi có thể được **INSERT bằng PreparedStatement**, sau đó bị **đọc lại và nối vào một câu SQL mới** ở worker.

~~~text
T0: User gửi reportTitle = "O'Reilly"
T1: INSERT reportTitle qua parameter binding
T2: Worker đọc reportTitle từ database
T3: Worker dùng reportTitle để nối SQL text trong một báo cáo khác
T4: SQLi xuất hiện ở bước T3, dù T1 an toàn
~~~

### 16.1. Không an toàn

~~~java
String reportTitle = reportRepository.loadTitle(reportId);

String sql =
    "SELECT id FROM reports WHERE title = '" + reportTitle + "'";

jdbcTemplate.queryForList(sql, Long.class);
~~~

### 16.2. Sửa

~~~java
String sql = """
    SELECT id
    FROM reports
    WHERE tenant_id = ? AND title = ?
    """;

jdbcTemplate.queryForList(
    sql, Long.class, verifiedTenantId, reportTitle);
~~~

**Bất cứ giá trị nào có thể chịu ảnh hưởng từ người ngoài vẫn là dữ liệu khi nó được dùng lại**: CSV, queue, email, API partner, JSON, DB, log, configuration của tenant. Trái lại, mapping enum sang literal SQL do code sở hữu là một lựa chọn cấu trúc có kiểm soát, không phải raw input.

## 17. Parameterization không đứng một mình: các lớp bảo vệ bổ sung

Một chương trình có thể dùng parameter binding toàn bộ values nhưng vẫn vi phạm bảo mật khi **truy vấn những dữ liệu người gọi không được phép xem**. Tương tự, một stored procedure hoặc ORM có query binding đúng nhưng chạy với DB account quá nhiều quyền sẽ tạo blast radius lớn nếu một đường SQLi khác còn tồn tại.

| Kiểm soát | Bảo vệ gì? | Không thay thế |
|---|---|---|
| **PreparedStatement / named binding** | Values không trở thành SQL syntax | Authorization |
| **Allowlist identifiers** | Dynamic column/table/sort chỉ từ tập được phép | Value binding |
| **Input validation** | Type, length, ranges, domain rules | Value binding |
| **Service authorization** | User/role/object/tenant permission | SQLi prevention |
| **Row-Level Security (RLS)** | Giới hạn các rows theo DB policy | SQL query binding và security context |
| **DB least privilege** | Giảm ảnh hưởng nếu có lỗi | Root cause fix |
| **Transaction / constraints** | Consistency và state transitions | Authz/SQLi phòng ngừa |
| **Query resource bounds** | Hạn chi phí của truy vấn | SQL syntax separation |
| **WAF/DB firewall** | Có thể chặn traffic/query bất thường | Fix triệt để tại code |
| **Secure logging** | Tránh rò parameters và SQL | Bảo vệ query semantics |

### 17.1. Validation không chứng minh đã loại SQLi

Một regex giới hạn mã đơn gồm chữ số/chữ cái là kiểm domain hữu ích. Tuy nhiên regex có thể đổi trong tương lai; một đường import hoặc worker có thể bỏ qua regex; và không phải mọi dữ liệu hợp lệ đều loại được dấu nháy.

**Quy tắc thiết kế:** *validate input theo nghiệp vụ, bind values bất kể đã validate hay chưa*. Không gắn nhãn **validate()** là sanitizer an toàn trong Semgrep/CodeQL khi nó không xử lý đúng nguy cơ SQLi.

### 17.2. Escaping thủ công không phải fix tương đương

~~~java
// Không khuyến nghị dùng làm phòng vệ SQLi.
String escaped = input.replace("'", "''");

String sql =
    "SELECT id FROM orders WHERE code = '" + escaped + "'";
~~~

Cách escape phụ thuộc **dialect, connection mode, encoding, literal context**, và có thể vỡ khi truy vấn được sửa hoặc chuyển DB. OWASP ưu tiên parameterization, không sử dụng manual escaping làm thiết kế phòng vệ chính. Escape dấu **%/_** trong LIKE chỉ là điều chỉnh wildcard, **khác hoàn toàn** escape SQL literal.

### 17.3. DB account tối thiểu và RLS

Một app đọc danh mục không cần quyền **DROP TABLE**, quản trị schema hoặc superuser. API tenant A không nên dùng DB connection bypass toàn bộ row policies nếu không cần. Nếu dùng PostgreSQL RLS:

- Test policy USING/WITH CHECK theo operation.
- Xác nhận role/connection không có **BYPASSRLS** ngoài dự định.
- Không tin tenantId do caller đưa vào session context.
- Kiểm connection pooling không làm rò context giữa requests.
- Bind values vẫn cần thiết cho mọi query.

**RLS đúng không biện minh cho việc nối SQL text**, vì injection có thể tác động đến biểu thức hoặc thao tác khác tùy quyền.

## 18. Quy trình sửa mã theo một finding SQLi

Khi CodeQL/Semgrep báo source→SQL sink hoặc ZAP thấy dấu hiệu SQLi:

~~~mermaid
flowchart TD
    A["Finding SQLi trên một query path"] --> B["Xác định source, sink, build, SQL dialect"]
    B --> C["Đọc toàn đường query construction"]
    C --> D{"Input có lọt vào cú pháp?"}
    D -- "Có" --> E["Chọn template cố định + bind values"]
    D -- "Identifiers cần động" --> F["Map allowlist cấu trúc"]
    E --> G["Kiểm mọi nhánh, procedure, ORM"]
    F --> G
    D -- "Không/Chưa rõ" --> H["Phân tích guard, SAST model, deployment"]
    H --> G
    G --> I["Unit tests + real DB integration"]
    I --> J["DAST an toàn + authz regressions"]
    J --> K["Retest SAST + deployment"]
    K --> L{"Đúng chức năng và an toàn?"}
    L -- "Không" --> C
    L -- "Có" --> M["Close với bằng chứng"]
~~~

### 18.1. Đọc data flow từ mọi nguồn

Không chỉ tìm chỗ **request.getParameter()**. Theo các nguồn:

- HTTP query/path/body, headers.
- CSV/Excel import hoặc file upload được parse.
- Event message/queue payload.
- Kết quả DB, cache hoặc object store đã lưu từ trước.
- Webhook và API bên thứ ba.
- Config do tenant admin chỉnh.
- Data transformation, helper, batch hoặc procedure.

### 18.2. Xác định mọi điểm tạo SQL text

Tìm qua repository/module **được phép đọc**:

- **Statement.executeQuery/executeUpdate/execute** với string do caller tạo.
- **Connection.prepareStatement** nhận biến query có thể đã bị nối.
- **JdbcTemplate.query/update/queryForList/execute** với SQL string động.
- **NamedParameterJdbcTemplate** với query fragments.
- **EntityManager.createQuery/createNativeQuery**.
- **Session.createQuery** trong Hibernate.
- Raw interpolation trong MyBatis hoặc query builder.
- DB stored procedures/functions có dynamic EXECUTE.
- Search/report/export/worker SQL không được scanner bao phủ.

**Không được “sửa một file cho qua scanner”** nếu cùng helper hoặc query pattern còn ở các endpoints khác.

### 18.3. Phân biệt SQL value và SQL structure trong bản vá

Ví dụ code cũ cho filter và order:

~~~java
String sql = "SELECT id FROM orders WHERE status = '" +
             status + "' ORDER BY " + sort;
~~~

Thiết kế sửa phải có **hai nhánh xử lý khác nhau**:

~~~text
status -> parameter binding value :status
sort   -> enum/allowlist mapping -> literal column name
~~~

Không dùng chung một hàm escapeSql cho cả hai. Nếu một yêu cầu sản phẩm không cần dynamic sort, **loại bỏ luôn đầu vào sort** và dùng cấu trúc fixed có thể đơn giản hơn.

### 18.4. Không đổi semantics ngoài dự định

Một bản vá injection có thể gây regression:

- Dấu nháy đơn trong mã hợp lệ bị từ chối thay vì được tìm đúng.
- LIKE trở thành tìm wildcard khác trước.
- NULL/empty list cho kết quả không tương đương.
- ORDER BY mất tie-break và pagination trùng dòng.
- Query hết sử dụng index vì kiểu bind sai.
- Role/tenant predicate vô tình bị bỏ.
- Update row count khác hoặc transaction rollback không đúng.
- Native query JPA thay đổi mapping result.

**Fix chỉ được coi thành công nếu vừa chặn thay đổi cú pháp do input, vừa duy trì hợp đồng nghiệp vụ hợp lệ.**

## 19. Thiết kế bộ dữ liệu và ma trận kiểm thử

Một phòng thử nghiệm PostgreSQL/Spring có hai tenant và dữ liệu giả:

~~~text
Tenant A:
  user-A1: viewer
  order-A1: code=ABC-001, status=NEW
  order-A2: code=O'Reilly-001, status=PAID

Tenant B:
  user-B1: viewer
  order-B1: code=ABC-001, status=PAID
  order-B2: code=TENANT-B-ONLY, status=NEW
~~~

**Hai tenant cố tình có một mã đơn trùng nhau** để test rằng truy vấn phải giữ tenant predicate.

### 19.1. Ma trận 25 trường hợp

| ID | Input và action | Kết quả mong đợi |
|---|---|---|
| P01 | A1 tìm code ABC-001 | Chỉ order-A1 |
| P02 | B1 tìm code ABC-001 | Chỉ order-B1 |
| P03 | A1 tìm O'Reilly-001 | Trả đúng A2, không SQL error |
| P04 | A1 tìm một code không có trong DB | Empty/not-found theo contract |
| P05 | A1 tìm code chỉ có ở B | Không tiết lộ B |
| P06 | Search input có dấu quote | Không đổi logic SQL |
| P07 | Search input có backslash | Là data value, không parse sai |
| P08 | Search input có Unicode | Tìm/không tìm theo collation hợp lệ |
| P09 | Search input chuỗi rỗng | Theo validation contract |
| P10 | Search code vượt max length | Validation error an toàn |
| P11 | LIKE input có % | Literal/wildcard theo yêu cầu thiết kế |
| P12 | LIKE input có _ và ! | Không bypass search semantics |
| P13 | IN danh sách hai statuses | Kết quả đúng hai statuses |
| P14 | IN danh sách rỗng | Kết quả đúng contract, không invalid SQL |
| P15 | IN quá nhiều elements | Từ chối sớm, không DoS |
| P16 | Sort field hợp lệ | ORDER BY đúng cột |
| P17 | Sort field không nằm allowlist | Từ chối, không chèn raw text |
| P18 | Sort direction không hợp lệ | Từ chối/default có chủ đích |
| P19 | Page size âm/quá lớn | Validation/clamp theo contract |
| P20 | Page index overflow | Từ chối an toàn |
| P21 | Một optional filter không có | Không mất tenant guard |
| P22 | Mọi optional filters kết hợp | Bind đủ, đúng thứ tự/kiểu |
| P23 | Worker đọc code từng lưu từ DB | Không second-order SQLi |
| P24 | Stored procedure nhận dữ liệu thử | Bind cả lời gọi và SQL bên trong |
| P25 | Update order B bằng identity A | Không side effect ngoài quyền |

**Không cần payload phá dữ liệu hoặc lặp hàng nghìn yêu cầu** để xác nhận parameter binding. Các trường hợp dấu nháy, percent và chuỗi có cấu trúc bất thường trong **fixture thử nghiệm** đủ để kiểm semantics; SAST/code review kiểm những đường dataflow còn lại.

### 19.2. Kiểm no side effect

Đối với UPDATE/DELETE bị từ chối:

1. Snapshot order-B1 trước request.
2. Dùng identity A1 đúng session và CSRF token nếu có.
3. Gửi một request fixture được phép thử.
4. Kiểm HTTP status/body.
5. Đọc lại B1 bằng identity B1 và so version/state.
6. Kiểm event queue/notification/audit nếu liên quan.
7. Nếu B1 đổi dù API trả 403, **FAIL về authorization**, không phải SQL injection đã được sửa.

## 20. Unit tests: điều cần assert và những gì không đủ

Unit test có thể bắt những regression về query builder:

- Dynamic sort key chỉ map vào literal hợp lệ.
- Invalid sort/direction bị từ chối.
- LIKE escape hàm xử lý **%, _, !** theo contract.
- Empty list trả đúng semantics mà không tạo **IN ()**.
- Optional filters không mất tenant predicate.
- Bind parameter count, indexes và types đúng với query.
- Null dùng **IS NULL** hoặc handler phù hợp.
- Tất cả code paths dùng bindings thay raw user text.

### 20.1. JUnit test cho LIKE pattern

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class LikePatternTest {
    @Test
    void escapesWildcardsForLiteralSearch() {
        assertEquals("100!% complete",
            escapeLikeLiteral("100% complete"));
        assertEquals("a!_b!!c",
            escapeLikeLiteral("a_b!c"));
    }
}
~~~

Đây là **test cho helper**, chưa chứng minh database hiểu **ESCAPE '!'** đúng. Cần integration test với DB dialect thực.

### 20.2. Unit test kiểm không nối input

Một cách thiết kế dễ kiểm là tách **QuerySpec** thành SQL template và params:

~~~text
QuerySpec:
  sql: "SELECT ... FROM orders WHERE tenant_id = :tenantId AND code = :code"
  parameters:
    tenantId = tenant-A
    code = O'Reilly-001
~~~

Assertion phải chứng minh **SQL template không chứa literal input**, và **param map chứa nguyên giá trị**. Nhưng nếu query có các fragments cấu trúc được chọn từ allowlist, so với tập các SQL templates được phép thay vì bắt mọi query text giống hệt một chuỗi.

### 20.3. Không mock luôn thứ cần kiểm

Một unit test mock JdbcTemplate để trả kết quả bất kể SQL string **không chứng minh** DB thực sự bind dữ liệu. Cần một số integration tests chạy qua **driver + DB thật cùng dialect** ở môi trường cô lập. H2/SQLite có thể hữu ích cho unit và smoke tests nhưng **khác PostgreSQL/MySQL/SQL Server** về syntax, escaping, functions, NULL và planner.

## 21. Integration tests trên database thật của lab

Một integration test tốt gồm:

- Cùng DB engine/dialect/version hoặc phiên bản tương thích có ý nghĩa với production.
- Schema/migration tương ứng build.
- Test data A/B, role/tenant fixtures và sample strings đặc biệt.
- Real data-access layer, connection pool, transaction boundaries.
- Positive/negative assertions, không chỉ response status.
- Driver/JDBC/ORM version được ghi lại.
- Rollback hoặc tạo database ephemeral cho mỗi CI run.
- Error logs được redact, không in token hoặc dữ liệu riêng.

### 21.1. Ví dụ test service dùng Spring

~~~java
@SpringBootTest
class OrderSearchIntegrationTest {

    @Autowired OrderRepository repository;

    @Test
    void matchesLiteralQuoteWithoutChangingQueryStructure() {
        var results = repository.search(
            "tenant-A", "O'Reilly-001");

        assertThat(results)
            .extracting(OrderSummary::code)
            .containsExactly("O'Reilly-001");
    }

    @Test
    void doesNotReadAnotherTenantsMatchingCode() {
        var results = repository.search(
            "tenant-A", "ABC-001");

        assertThat(results)
            .allMatch(o -> o.tenantId().equals("tenant-A"));
    }
}
~~~

Đây là **minh họa**; DTO, repository và database fixtures phải được khai báo trong ứng dụng thực. Test thứ hai cần đảm bảo tenant-B có một order với code giống hệt, tránh negative test không có đối tượng.

### 21.2. Testcontainers

**Testcontainers** có thể khởi tạo PostgreSQL container cho integration suite trong CI khi runner có quyền chạy container. Nhưng STEP 4 chỉ biên soạn nội dung, **không chạy Docker, Java/Gradle hoặc test suite**. Trong ứng dụng thật, khóa DB version và cấu hình test cho phép tái lập, không dùng image tag thay đổi tùy ý làm bằng chứng tương đương production.

### 21.3. Khi test giá trị có dấu quote vẫn PASS chưa đủ

Một query có thể đã được lọc để xử lý dấu quote nhưng vẫn nối input ở trường hợp khác. Vì vậy cần:

1. Review code để thấy SQL template và bind APIs.
2. Kiểm nhiều nhánh optional filters/sort/worker.
3. Integration tests với dữ liệu đặc trưng.
4. SAST rule/code flow retest.
5. DAST runtime test theo scope nếu endpoint có bề mặt web.

## 22. SAST: CodeQL và Semgrep phát hiện điều gì?

### 22.1. CodeQL Java query: java/sql-injection

CodeQL có query **java/sql-injection**, thường mô tả đường xây truy vấn từ input do user kiểm soát, áp dụng với JDBC/JPQL và các trường hợp được model. Kết quả có thể là **path-problem** hiển thị source, taint propagation và SQL sink.

**Khi triage:**

1. Kiểm **query ID**, query pack version và code commit.
2. Source input có từ HTTP hoặc persisted data không?
3. Đường taint có đi tới **SQL syntax string** hay chỉ **bind value**?
4. Guard có parameterize đúng trước sink không?
5. Code được deploy và reachable không?
6. Query có static structure và table/column allowlist không?
7. Có một nhánh khác vẫn nối string không?

**Một finding CodeQL được đóng không có nghĩa SQLi hết** nếu query config/parser/extraction bị lỗi hoặc đường mới nằm ngoài dataflow model.

### 22.2. Semgrep review-only rule nhỏ

Một rule minh họa để kiểm kê một số cuộc gọi **executeQuery** có chuỗi nối trực tiếp:

~~~yaml
rules:
  - id: java-review-sql-concat-at-execution
    languages: [java]
    severity: WARNING
    message: >
      Review SQL string concatenation at execution.
      Bind data values using PreparedStatement or a safe ORM API.
    pattern-either:
      - pattern: $STMT.executeQuery($A + $B)
      - pattern: $STMT.executeUpdate($A + $B)
~~~

**Đây là rule phạm vi hẹp, chưa được validate/test thực thi.** Nó có thể thấy code concat hai SQL literals an toàn, nhưng bỏ sót query được tạo trong helper hoặc builder rồi truyền qua biến. Không gọi nó là đầy đủ cho mọi SQLi.

Trước khi dùng làm CI gate:

- Tạo Semgrep test fixtures: unsafe concat vs safe prepared binding, dynamic fixed sort vs user-controlled sort, stored procedure call vs unsafe body.
- Chạy **semgrep --validate** và **semgrep --test** trên rule trong workflow chuyên biệt.
- Nếu dùng **taint mode**, model đúng **pattern-sources, pattern-sinks, propagators, sanitizers**; một sanitizer quá rộng có thể làm false negative.
- Giữ rule ID, version và exclusions.
- Không tắt toàn bộ SQLi rule vì một false positive ở code test.

### 22.3. False positive và false negative

| Tình huống | Cách hiểu |
|---|---|
| Semgrep thấy concat literal SQL fragments cố định | Có thể false positive với rule pattern-only |
| CodeQL theo taint từ request tới value parameter | Nếu thật sự được bind, không là SQL syntax injection |
| Source từ DB persisted field chưa được model | Có thể false negative second-order SQLi |
| Query nằm trong stored procedure body ngoài repo | App SAST thiếu coverage |
| ORM helper tạo raw SQL không nhận diện | Custom source/sink models cần bổ sung |
| SAST 0 finding nhưng extraction fail | SCAN_INCOMPLETE |
| SQLi finding biến mất sau sửa | Cần kiểm rule vẫn bật và scan đúng commit |

**Không định nghĩa input validation thông thường là sanitizer xóa taint SQLi**. Một regex không phải parameter binding.

## 23. DAST bằng OWASP ZAP: active scan và giới hạn bằng chứng

ZAP có rule **SQL Injection — Alert ID 40018**, thuộc **Active Scan Rules** (không phải passive-only). Rule có thể thử những biến thể input gây khác biệt response để phát hiện SQLi; một số rule chuyên biệt dùng timing theo database có giới hạn và độ nhiễu cao hơn.

**Quan trọng:**

- **ZAP Baseline** chủ yếu spider/passive, **không mặc định chạy active SQLi rule 40018**.
- Chỉ chạy active SQLi scans khi có approval về host, methods, rates, fixture, side effects và rollback.
- Không chạy test trên database hoặc tài khoản production.
- Chỉ test endpoints đã được cấp phép và đúng authenticated context.
- ZAP alert **Risk=High** không tự là verdict **CONFIRMED**; đọc evidence/behavior.
- Không có alert có thể do auth fail, endpoint không được khám phá, DB errors bị ẩn, rule thiếu coverage hoặc WAF chặn test.

### 23.1. Quy trình DAST xác minh sau sửa

1. Deploy fix lên staging dùng đúng build, schema và driver.
2. Dùng test user/tenant với quyền rõ ràng.
3. Gửi **baseline search hợp lệ** và xác nhận dữ liệu giả.
4. Gửi các **giá trị thử nghiệm có dấu nháy và ký tự đặc biệt** trong phạm vi đã được duyệt.
5. Kiểm response đúng hợp đồng, không DB syntax error hay data leakage.
6. Kiểm các lựa chọn sort, filter, IN, LIKE và stored procedure paths.
7. Quan sát DB logs an toàn để chắc prepared query/parameters dùng đúng cơ chế.
8. Khi được phép, chạy ZAP active SQLi rule 40018 ở môi trường kiểm thử cô lập và giới hạn.
9. Tái kiểm authorization A/B và side effects.
10. Ghi kết quả, scanner health và coverage; không dựa duy nhất vào “0 alerts”.

### 23.2. SQL error 500 chưa đủ kết luận SQL injection

Một lỗi 500 có thể do **schema mismatch, syntax bug trong code tĩnh, input type validation, DB unavailable**. Nếu response chứa SQL trace, đó có thể là **error disclosure** riêng. Cần xem query assembly, parameter binding, context và bằng chứng DB trước khi kết luận SQLi.

### 23.3. Không cần chứng minh bằng trích xuất dữ liệu thật

Bài kiểm phòng thủ chỉ cần evidence trong **lab có dữ liệu giả**, code/dataflow và tests. Không cố dump table, sửa tài khoản, đọc dữ liệu tenant thật hoặc dò DB metadata. Nếu có dấu hiệu truy cập dữ liệu thật, chuyển quy trình incident response.

## 24. Bằng chứng xác minh sửa lỗi SQLi phải có cả code và runtime

Một finding đã sửa nên có:

| Lớp | Bằng chứng |
|---|---|
| Code | Đã loại raw string concat ở source→SQL sink |
| API | SQL template tách khỏi bound values |
| Dynamic structure | Sort/table/column mapping từ fixed allowlist |
| Stored procedure | Bên trong không tạo raw SQL từ data |
| Runtime | Query hoạt động với input đặc biệt, không syntax errors |
| Authorization | Tenant A/B không lộ/đổi dữ liệu chéo |
| Regression | Unit/integration tests pass trên DB phù hợp |
| SAST | Semgrep/CodeQL quét đúng commit, rules còn bật |
| DAST | Endpoint được test trong staging đúng session/scope |
| Deployment | Fix commit hiện diện ở artifact/replicas liên quan |
| Observability | Log có correlation, không lộ bind values nhạy cảm |
| Ownership | Reviewer/owner, timestamp và quyết định đóng |

**SAST không báo + DAST không báo vẫn chưa đủ** nếu cả hai không quét được code path đó. Ngược lại, review kỹ thuật và integration test có thể cung cấp bằng chứng vững chắc để xác minh fix mà không cần một proof-of-exploit mang tính phá hoại.

## 25. Ví dụ xuyên suốt: khắc phục endpoint tìm đơn hàng đa thuê

Giả sử API thử nghiệm:

~~~http
GET /api/v1/orders?code=O%27Reilly-001&sort=createdAt&direction=desc
Authorization: Bearer [TEST_TOKEN_A]
~~~

Trong lab có **tenant-A, tenant-B**, cả hai đều có đơn mã **ABC-001**. Chỉ tenant-A có **O'Reilly-001**. Hệ thống muốn cho tìm theo code, lọc trạng thái, sắp xếp và phân trang.

### 25.1. Thiết kế cũ

~~~java
String code = request.getParameter("code");
String status = request.getParameter("status");
String sort = request.getParameter("sort");

String sql = "SELECT id, code, status FROM orders WHERE tenant_id = '" +
    request.getParameter("tenantId") + "'";

if (code != null) {
    sql += " AND code = '" + code + "'";
}
if (status != null) {
    sql += " AND status = '" + status + "'";
}

sql += " ORDER BY " + sort;

return jdbcTemplate.queryForList(sql);
~~~

**Có ít nhất ba nhóm vấn đề:**

1. **String concatenation từ các values** code/status/tenantId có khả năng biến dữ liệu thành SQL syntax.
2. **Sort structural fragment** từ user chưa qua allowlist.
3. **Tenant ID được tin trực tiếp từ request**, gây nguy cơ BOLA dù code được parameterized.

Nếu dùng **Statement.executeQuery** thay JdbcTemplate thì bản chất vấn đề không đổi.

### 25.2. Đặc tả sửa

~~~text
Input:
  code: optional string, length 1..64
  status: optional enum NEW/PAID/CANCELLED
  sort: CREATED_AT / STATUS / TOTAL_AMOUNT
  direction: ASC / DESC
  page size: 1..100
  cursor/page index: valid typed value

Authorization:
  tenantId được xác minh từ authenticated identity
  invoices/order reads kiểm đúng tenant và permission

SQL:
  fixed SELECT/FROM/WHERE tenant predicate
  optional filter fragments fixed in code
  all values passed via named parameters
  sort column/direction selected by allowlist mapping
  pagination values bound and bounded

Output:
  only allowed rows and fields
  no raw SQL / stack trace in error response
~~~

### 25.3. Bản sửa minh họa

~~~java
public List<OrderSummary> searchOrders(
        String verifiedTenantId,
        String code,
        String status,
        String requestedSort,
        boolean descending,
        int pageSize) {

    String column = switch (requestedSort) {
        case "createdAt" -> "created_at";
        case "status" -> "status";
        case "amount" -> "total_amount";
        default -> throw new IllegalArgumentException("Invalid sort");
    };

    if (pageSize < 1 || pageSize > 100) {
        throw new IllegalArgumentException("Invalid page size");
    }

    String direction = descending ? "DESC" : "ASC";

    StringBuilder sql = new StringBuilder("""
        SELECT id, code, status, total_amount, created_at
        FROM orders
        WHERE tenant_id = :tenantId
        """);

    MapSqlParameterSource params = new MapSqlParameterSource()
        .addValue("tenantId", verifiedTenantId);

    if (code != null && !code.isBlank()) {
        sql.append(" AND code = :code");
        params.addValue("code", code);
    }

    if (status != null) {
        sql.append(" AND status = :status");
        params.addValue("status", status);
    }

    sql.append(" ORDER BY ")
       .append(column)
       .append(" ")
       .append(direction)
       .append(", id DESC LIMIT :pageSize");

    params.addValue("pageSize", pageSize);

    return namedParameterJdbcTemplate.query(
        sql.toString(),
        params,
        orderSummaryRowMapper
    );
}
~~~

**Giới hạn ví dụ:**

- **verifiedTenantId** phải được lấy từ security service đã kiểm user/tenant membership, không phải HTTP tenantId chưa xác thực.
- **status** cần validate theo tập giá trị nghiệp vụ; parameter binding tự bảo vệ cú pháp nhưng không kiểm business state.
- Các chuỗi **column/direction** duy nhất có thể tới SQL text đến từ switch và literal cố định. Không đưa **requestedSort** trực tiếp vào SQL.
- **:pageSize** là parameter value; ví dụ hướng PostgreSQL/dialect hỗ trợ bind LIMIT.
- Class/method **OrderSummary, orderSummaryRowMapper, namedParameterJdbcTemplate** được giả định có trong ứng dụng; đây là ví dụ method chứ không phải project biên dịch độc lập.
- Error handling cần map IllegalArgumentException sang 400/422 theo API contract, không trả raw stack trace.
- Cần test input sai, không chỉ happy path.
- Sort theo một column có thể tạo side channel đối với field nhạy cảm; allowlist cần được review theo role.

### 25.4. So trước và sau ở ba lớp

| Tiêu chí | Trước sửa | Sau sửa |
|---|---|---|
| Values trong SQL text | code/status/tenantId nối chuỗi | :code/:status/:tenantId bound |
| Dynamic ORDER BY | Raw request sort | Fixed enum/switch mapping |
| Tenant isolation | Request tenantId được tin | Verified tenant context |
| Dấu nháy trong code | Có thể SQL parse error | Được xem như literal code |
| Query có optional filters | Nhiều đường nối input | Fixed fragments + params |
| Page size | Có thể không bounded | 1..100 và bind |
| SAST | Có nhiều concat sources | Giảm SQL syntax taint |
| DAST | Có thể quan sát lỗi input đặc biệt | Semantics ổn định trong lab |
| Side effect | Chưa xác minh | Regression no unauthorized change |

### 25.5. Cách review pull request

Reviewer nên hỏi:

1. Có biến user-controlled nào còn xuất hiện trong SQL text không?
2. Mọi dynamic identifiers có được chọn từ mapping fixed không?
3. Có một nhánh filter mới dùng string concatenation không?
4. Input từ queue/database có được bind như input HTTP không?
5. Stored procedure có dynamic SQL unsafe không?
6. Query builder có API raw SQL interpolation không?
7. Tenant context có được xác minh độc lập không?
8. Resource và row permissions đã được kiểm chưa?
9. LIKE/IN/NULL/ORDER BY/pagination có giữ behavior đúng không?
10. Test chạy trên đúng database dialect và đúng build không?

## 26. Tích hợp fix và verification vào CI/CD

~~~mermaid
flowchart TD
    PR["Pull request sửa SQL query"] --> A["Review source/sink + SQL structure"]
    A --> S["Semgrep + CodeQL SAST"]
    S --> U["Unit tests: validation, mapping, LIKE/IN"]
    U --> I["Real DB integration: bound values + tenant A/B"]
    I --> B["Deploy isolated staging build"]
    B --> D["Bounded DAST/ZAP per approval"]
    D --> E["Check authz, response, DB side effects"]
    E --> Q{"Assertions + scanner health OK?"}
    Q -- "Không" --> F["FAIL / REVIEW / INCOMPLETE"]
    F --> PR
    Q -- "Có" --> R["Merge/release + traceable evidence"]
    R --> T["Verify deployed artifact + regression"]
    T --> C["Close finding after independent retest"]
~~~

### 26.1. Phân chia test theo giai đoạn

| Thời điểm | Kiểm gì? | Giới hạn |
|---|---|---|
| PR | Query structure, Semgrep, CodeQL, unit tests | Chưa thấy gateway/runtime |
| Integration CI | Testcontainers DB, schema migration, A/B data | Có thể chậm hơn unit |
| Nightly staging | Search/report/export/worker và DB driver thật | Cần setup fixture/auth |
| Pre-release | DAST ZAP trong scope, runtime behavior | Active scan cần phê duyệt |
| Post-deploy verification | Fix version, service instances, logs | Không tự quét production |
| Regression/maintenance | New filters, ORM upgrades, stored procedure changes | Ruleset cần cập nhật |

### 26.2. Trạng thái gate

| Trạng thái | Khi nào | Hành động |
|---|---|---|
| **PASS** | Scanner/test chạy đầy đủ, assertions đạt trong scope | Lưu artifact |
| **FAIL** | Raw input làm thay đổi SQL structure, authz leak, regressions | Chặn release |
| **REVIEW** | SAST path đáng nghi nhưng context chưa rõ | Owner triage |
| **INCOMPLETE** | CodeQL extraction fail, ZAP không auth, DB unavailable | Không gọi PASS |
| **COVERAGE_GAP** | Chưa test stored procedure/export/worker dialect | Bổ sung |
| **BLOCKED_BY_POLICY** | Không có quyền active scan một endpoint | Không tự mở quyền |
| **RISK_ACCEPTED** | Rủi ro thật có phê duyệt, thời hạn và residual risk | Theo dõi và review |

**Không cho phép tắt SQLi rule hoặc bỏ test mới chỉ để pipeline xanh.** Nếu một case false positive, ghi evidence và suppress đúng fingerprint/nhánh với owner và thời hạn.

### 26.3. Những artifact nên lưu

~~~text
findingId / CWE candidate
source rule + version + scanRunId
commit / build / deployed artifact
database engine + version
driver / ORM / framework versions
affected query paths and SQL template fingerprints
safe positive and negative test IDs
tenant A/B fixture descriptions
SAST and DAST scan health and scope
reviewer / owner / retest date
sanitized evidence of bound values
remaining coverage gaps and risk exceptions
~~~

Không log **toàn bộ bind parameter values** nếu có PII/token. Đối với bằng chứng SQL separation, có thể lưu SQL template, số lượng tham số, kiểu và marker giả thay vì dữ liệu người dùng thật.

## 27. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Dùng PreparedStatement là luôn an toàn.” | Không nếu SQL string đã nối input trước prepare |
| “Mọi dấu ? đều chống SQLi.” | Marker phải nằm đúng vị trí value và có bind |
| “Có thể bind table/column name bằng ?.” | Identifier cần mapping allowlist/fixed structure |
| “ORM/JPA tự chặn injection.” | Nối HQL/JPQL/native SQL vẫn nguy hiểm |
| “JdbcTemplate tự sửa raw concat.” | Không nếu caller truyền SQL text đã bị trộn |
| “Escaping dấu nháy đủ rồi.” | Phụ thuộc dialect/context; binding mới là phòng vệ chính |
| “Validation chặt cho phép khỏi bind.” | Vẫn phải bind mọi data values |
| “LIKE bind rồi thì % thành ký tự thường.” | LIKE wildcard semantics vẫn hoạt động |
| “IN (:ids) là một string CSV.” | Phải bind từng value hoặc dùng API list expansion |
| “ORDER BY ? sẽ đổi cột.” | Không; placeholder là value, không phải identifier |
| “Stored procedure luôn an toàn.” | Nội bộ dynamic SQL có thể nối input |
| “Parameterization giải quyết BOLA.” | Tenant/object authorization độc lập |
| “Cơ sở dữ liệu đã lưu dữ liệu nên trusted.” | Second-order SQLi vẫn có thể xảy ra |
| “SAST không báo là đã fix.” | Có thể tool thiếu coverage hoặc bị disable |
| “ZAP SQLi rule là passive.” | Alert 40018 thuộc active scan; cần approval |
| “SQL error 500 chứng minh SQL injection.” | Cần code/dataflow và behavior evidence |
| “Client-side prepared statements luôn yếu.” | Cần đánh giá đúng driver/API semantics, không chỉ vị trí prepare |
| “Prepared statements luôn nhanh hơn.” | Planner/cache/driver quyết định; tối ưu hiệu năng cần đo riêng |
| “Bind tham số giải quyết toàn bộ dynamic query.” | Structural choices vẫn cần allowlist |
| “Chỉ cần unit test mock JDBC.” | Cần integration trên DB dialect thật |
| “Fix đã merge là finding đã đóng.” | Phải deploy và retest trong phạm vi bị ảnh hưởng |
| “Query log hiển thị values nên chắc có nối SQL.” | Log có thể render giá trị phục vụ debug; kiểm code/driver behavior |
| “Một tenantId bind là đủ.” | Nếu caller chọn tenantId trái quyền, vẫn có BOLA |
| “Tắt DAST để tránh noise.” | Giảm scope/rate, triage FP; không tự bỏ coverage |
| “Đã có WAF nên không cần sửa code.” | WAF chỉ là lớp bù trừ, không loại root cause |

## 28. Bài tập tình huống và hướng giải

### Bài A — PreparedStatement được gọi sau nối chuỗi

**Tình huống:** code tạo SQL bằng dấu cộng từ userInput, rồi gọi connection.prepareStatement(sql).

**Đáp án:** **Chưa an toàn**. Input đã nằm trong SQL syntax trước prepare. Đổi thành template với **?** và setString.

### Bài B — Giá trị có dấu nháy hợp lệ

**Tình huống:** mã đơn **O'Reilly-001** làm query cũ lỗi SQL parse.

**Đáp án:** Dùng **WHERE code = ?** và bind toàn giá trị. Không loại dấu nháy hợp lệ khỏi domain chỉ vì SQL parser.

### Bài C — ORDER BY do client chọn

**Tình huống:** endpoint nhận **sort=created_at** rồi nối thẳng vào ORDER BY.

**Đáp án:** Mặc dù cú pháp có vẻ hợp lệ, đây là raw structural input. Dùng **enum/allowlist mapping** với literal cố định, từ chối tên cột không được duyệt.

### Bài D — LIKE với dấu phần trăm

**Tình huống:** user tìm chữ **100% complete** nhưng server trả rất nhiều kết quả.

**Đáp án:** Binding đã bảo vệ SQL syntax; lỗi có thể ở **LIKE wildcard semantics**. Nếu yêu cầu tìm literal, escape %, _ và escape char rồi bind toàn pattern.

### Bài E — IN danh sách trống

**Tình huống:** query sinh **IN ()** và lỗi tại runtime.

**Đáp án:** Xác định semantics empty filter: trả empty result hoặc bỏ filter theo contract; không tạo invalid SQL. Với danh sách khác rỗng, dùng expansion/bind values.

### Bài F — Bộ lọc optional có một nhánh nối chuỗi

**Tình huống:** tenantId và code dùng parameters, status optional lại được append dưới dạng raw text.

**Đáp án:** Vẫn có SQLi candidate ở status path. Sửa tất cả nhánh để dùng parameter source.

### Bài G — TenantId bind nhưng user chọn B

**Tình huống:** query **WHERE tenant_id = ?** bind giá trị do user A nhập là B.

**Đáp án:** Không phải SQLi nhờ binding, nhưng có thể là **BOLA**. Lấy/kiểm tenant từ identity/membership server-side.

### Bài H — Stored procedure dùng dynamic SQL nội bộ

**Tình huống:** Java gọi procedure bằng CallableStatement có bindings nhưng procedure nối request field vào EXECUTE string.

**Đáp án:** Lỗi vẫn có **bên trong procedure**. Cần EXECUTE ... USING hoặc cơ chế dynamic SQL có bind theo dialect, và allowlist identifiers.

### Bài I — Second-order SQLi

**Tình huống:** dữ liệu từ file import được INSERT an toàn, worker sau đó nối vào SQL báo cáo.

**Đáp án:** Dữ liệu từ DB vẫn có thể bị user chi phối; worker phải bind như với input HTTP.

### Bài J — CodeQL không còn báo nhưng query vẫn lỗi

**Tình huống:** pipeline chuyển rule pack khiến java/sql-injection không chạy, số alert về 0.

**Đáp án:** **SCAN_INCOMPLETE/COVERAGE_GAP**, không phải fix verified. Kiểm query suite/extraction và retest code path.

### Bài K — ZAP 40018 báo High trên staging

**Tình huống:** ZAP có alert 40018 với evidence thay đổi response, nhưng chưa biết DB connection và input handling.

**Đáp án:** Điều tra theo code/driver/SQL template và fixture. Risk label chưa phải confirmed; chỉ active scan theo approval.

### Bài L — Nhóm muốn dùng escape quote ở mọi nơi

**Tình huống:** patch thay nháy đơn bằng hai nháy trước concat SQL.

**Đáp án:** Không nên chấp nhận là fix chính. Dùng parameterized API và bảo vệ structural input riêng, test dialect thật.

### Bài M — Query builder có raw SQL fragment

**Tình huống:** jOOQ/DSL tự bind values nhưng team thêm raw condition lấy từ request.

**Đáp án:** Kiểm API plain/raw SQL; không đưa client text vào structural fragment. Chuyển thành conditions do code sở hữu và bind data.

### Bài N — Mock test qua nhưng PostgreSQL lỗi

**Tình huống:** unit tests trên H2 PASS, production PostgreSQL khác cú pháp ESCAPE/array binding.

**Đáp án:** Thêm integration test với **đúng DB dialect** trong sandbox. Unit test không thay thế DB-level verification.

### Bài O — Fix search nhưng export worker vẫn nối SQL

**Tình huống:** endpoint search đã bind, report export chạy query cũ.

**Đáp án:** Fix chưa hoàn tất trên affected paths. Theo source→sink, thêm tests cho worker/export và chỉ đóng khi tất cả versions đã triển khai/retest.

### Bài P — Fix ảnh hưởng tính năng sort

**Tình huống:** developer loại ORDER BY hoàn toàn để hết cảnh báo, API pagination thay đổi thứ tự khó dự đoán.

**Đáp án:** Cần giữ contract: mapping allowlist với ORDER BY cố định/tie-break, không đánh đổi chức năng hợp lệ một cách tùy tiện.

### Bài Q — Driver log SQL kèm giá trị

**Tình huống:** SQL log hiển thị tên user được đặt trong dấu nháy, dù code dùng setString.

**Đáp án:** Một số logger render value cho debug. **Không kết luận SQLi chỉ dựa vào log**; kiểm API binding, SQL template và driver semantics, tắt log sensitive values trong production.

### Bài R — Prepared query nhưng quyền DB quá rộng

**Tình huống:** ứng dụng dùng PreparedStatement đúng nhưng kết nối bằng superuser.

**Đáp án:** Parameter binding sửa nguy cơ cấu trúc SQL trong query đó, nhưng **least privilege** còn thiếu. Hạn quyền DB và bổ sung control, không coi đó là cùng một lỗ hổng SQLi.

## 29. Câu hỏi tự đánh giá

**Câu 1.** SQL parameterization bảo vệ ranh giới nào?

**Đáp án:** Giữ cấu trúc truy vấn do ứng dụng kiểm soát tách khỏi các giá trị dữ liệu được bind.

**Câu 2.** Vì sao PreparedStatement vẫn có thể SQLi?

**Đáp án:** Vì SQL template có thể đã chứa raw user input trước khi prepare.

**Câu 3.** Dấu hỏi ? được dùng cho điều gì?

**Đáp án:** Placeholder cho một value theo database API, không phải tên bảng/cột hay keyword SQL.

**Câu 4.** Nên xử lý ORDER BY từ request ra sao?

**Đáp án:** Map sort key và direction tới literal allowlist của ứng dụng.

**Câu 5.** LIKE ? đã ngăn ký tự % làm wildcard chưa?

**Đáp án:** Chưa; muốn literal search phải escape LIKE wildcard riêng rồi bind.

**Câu 6.** NamedParameterJdbcTemplate có thể xử lý IN list thế nào?

**Đáp án:** Expand list thành các placeholders và bind từng value; cần kiểm kích thước/empty list.

**Câu 7.** Input validation có thể thay bind không?

**Đáp án:** Không. Validation theo domain và parameterization có trách nhiệm khác nhau.

**Câu 8.** HQL/JPQL được nối chuỗi có thể bị injection không?

**Đáp án:** Có. Dùng named/positional parameters hoặc typed Criteria API.

**Câu 9.** Gọi stored procedure bằng bind đủ chưa?

**Đáp án:** Chưa nếu procedure tạo dynamic SQL không bind bên trong.

**Câu 10.** Second-order SQLi là gì?

**Đáp án:** Dữ liệu được lưu trước, về sau bị dùng sai trong một SQL command mới.

**Câu 11.** Bind tenantId giúp chống BOLA không?

**Đáp án:** Không tự động; tenantId phải được xác minh phía server cùng authorization.

**Câu 12.** Alert ID 40018 thuộc loại ZAP nào?

**Đáp án:** SQL Injection Active Scan Rule; không chạy mặc định trong passive-only baseline.

**Câu 13.** Chỉ test dấu quote đã đủ xác minh fix chưa?

**Đáp án:** Chưa. Cần review đường SQL construction, các nhánh, stored procedures, tests và coverage.

**Câu 14.** Dùng H2 thay PostgreSQL trong mọi integration test có đủ không?

**Đáp án:** Không nếu khác dialect/driver/semantics. Có ít nhất các tests với database tương ứng môi trường triển khai.

**Câu 15.** Khi nào một finding SQLi được đóng?

**Đáp án:** Khi fix đúng root cause trên affected paths/builds, triển khai và independent retest gồm security/functional regression đạt, có evidence.

## 30. Checklist sửa và xác minh SQL parameterization

- [ ] Đã xác định input source và SQL/JPQL/HQL sink trên đúng build/commit.
- [ ] SQL syntax không nhận raw user-controlled data values.
- [ ] Tất cả values dùng PreparedStatement/bind API của framework.
- [ ] Không nối input trước khi gọi prepareStatement.
- [ ] Không dùng Statement thực thi raw SQL chứa input.
- [ ] JdbcTemplate overload có bind args thay raw concatenation.
- [ ] NamedParameterJdbcTemplate truyền params qua Map/SqlParameterSource.
- [ ] JPA/Hibernate Query dùng setParameter hoặc typed Criteria.
- [ ] Native queries trong ORM cũng được bind.
- [ ] Query builders không chèn raw fragment từ caller.
- [ ] MyBatis và SQL mappers khác dùng value binding, không raw substitution cho input.
- [ ] LIKE wildcard semantics được định nghĩa; literal search escape đúng dialect rồi bind.
- [ ] IN list được expand/bind, có giới hạn kích thước và xử lý empty list.
- [ ] ORDER BY columns và ASC/DESC từ allowlist cố định.
- [ ] Table/schema/column names động được kiểm ownership, allowlist và quote đúng dialect.
- [ ] LIMIT/OFFSET hoặc cursor được bind/typed và bounded.
- [ ] Optional filters chỉ nối SQL literal cố định và bind data.
- [ ] Null/IS NULL và kiểu dữ liệu được xử lý đúng.
- [ ] Stored procedure call được bind và nội bộ dynamic SQL đã review.
- [ ] Không có second-order SQLi trong workers/reports/imports.
- [ ] Validation là lớp bổ sung, không thay parameter binding.
- [ ] Không dùng manual SQL escaping làm fix chính.
- [ ] TenantId từ verified identity/authorization, không tin raw request.
- [ ] Test BOLA/IDOR song song với SQLi.
- [ ] DB account tuân least privilege, RLS/DB policies được kiểm nếu dùng.
- [ ] Query resource limits, timeouts, page size có policy.
- [ ] Error response không chứa SQL/query/secret/PII.
- [ ] Logs không ghi dữ liệu bind nhạy cảm ra hệ không được bảo vệ.
- [ ] Unit tests bao gồm quote, Unicode, %, _, !, null, optional filters.
- [ ] Integration tests dùng đúng dialect/schema/driver với dữ liệu test A/B.
- [ ] Positive cases vẫn hoạt động như contract.
- [ ] Negative cases và side-effect assertions đạt.
- [ ] Semgrep/CodeQL đã chạy đúng ruleset/commit, không skip.
- [ ] ZAP active rule 40018 chỉ chạy trong scope có phép, đúng auth/rate.
- [ ] Không suy 0 alerts thành an toàn khi scanner/DAST coverage thiếu.
- [ ] Fix đã được deploy lên affected environment chứ không chỉ merge.
- [ ] Retest độc lập có reviewer, timestamp và evidence.
- [ ] Findings false positive được review/suppress đúng phạm vi.
- [ ] Risk acceptance nếu có phải ghi owner, hạn và residual risk.
- [ ] CI/CD gate phân biệt PASS/FAIL/REVIEW/INCOMPLETE/COVERAGE_GAP.

## Tài liệu tham khảo

- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameterization, identifier allowlist, stored procedures, tránh manual escaping.
- [OWASP — Query Parameterization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Query_Parameterization_Cheat_Sheet.html) — ví dụ binding ở nhiều ngôn ngữ và thư viện.
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — validation không thay safe SQL API.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm quyền server-side độc lập với SQLi.
- [Oracle JDBC — Using Prepared Statements](https://docs.oracle.com/javase/tutorial/jdbc/basics/prepared.html) — PreparedStatement, placeholders và setter indexes.
- [Spring Framework — JDBC Data Access](https://docs.spring.io/spring-framework/reference/data-access/jdbc.html) — JdbcTemplate và NamedParameterJdbcTemplate.
- [Spring Framework — Passing Lists of Values for IN Clause](https://docs.spring.io/spring-framework/reference/data-access/jdbc/parameter-handling.html) — list expansion và giới hạn JDBC.
- [Jakarta Persistence — Query interface](https://jakarta.ee/specifications/persistence/) — typed queries và parameter binding.
- [Hibernate ORM — Query Language](https://docs.jboss.org/hibernate/orm/current/querylanguage/html_single/) — HQL và bindings.
- [PostgreSQL — Executing Dynamic Commands](https://www.postgresql.org/docs/current/plpgsql-statements.html#PLPGSQL-STATEMENTS-EXECUTING-DYN) — EXECUTE, USING, format với identifiers.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) — RLS và phạm vi quyền.
- [CodeQL — Query built from user-controlled sources](https://codeql.github.com/codeql-query-help/java/java-sql-injection/) — Java query ID java/sql-injection, source-to-sink evidence.
- [Semgrep — Taint Analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — sources, sinks, sanitizers và propagators.
- [OWASP ZAP — SQL Injection Active Rule 40018](https://www.zaproxy.org/docs/alerts/40018/) — cảnh báo SQLi active scan, risk, limitations.
- [OWASP ZAP — Active Scan Rules](https://www.zaproxy.org/docs/desktop/addons/active-scan-rules/) — các rule SQLi và giới hạn active testing.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp kiểm input/SQLi với phạm vi rõ.
- [CWE-89 — Improper Neutralization of Special Elements used in an SQL Command](https://cwe.mitre.org/data/definitions/89.html) — định nghĩa SQL injection.

**Ghi nhớ:** **Tách dữ liệu khỏi câu lệnh** nghĩa là **SQL template và structural choices do code sở hữu; mọi data value đi qua parameter binding**. PreparedStatement không cứu SQL text đã nối input trước đó; ORM, stored procedure, input validation hay WAF cũng không tự bảo đảm an toàn. Với **LIKE** cần phân biệt wildcard semantics; với **IN**, **ORDER BY**, dynamic identifiers và filters phải dùng đúng giải pháp khác nhau. Sau khi sửa, cần chứng minh **SQL syntax không bị input chi phối**, chức năng hợp lệ vẫn đúng, **tenant/object authorization không bị bỏ**, và Semgrep/CodeQL/ZAP cùng unit/integration tests đã kiểm đủ đường đi trên đúng build/deployment trước khi đóng finding.
