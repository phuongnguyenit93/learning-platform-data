# Parameterized query với JDBC hoặc JPA

## Mục tiêu và phạm vi

SQL injection xảy ra khi dữ liệu không tin cậy làm thay đổi cấu trúc câu lệnh SQL. Lỗi thường xuất hiện khi ứng dụng nối chuỗi từ request vào câu query, hoặc dùng ORM nhưng vẫn ghép input vào JPQL, HQL hay native SQL. Một giá trị đáng lẽ chỉ là dữ liệu có thể bị database diễn giải thành cú pháp, điều kiện, toán tử hoặc một câu lệnh khác.

Parameterized query tách cấu trúc câu lệnh khỏi giá trị dữ liệu. Ứng dụng viết SQL/JPQL với placeholder cố định, sau đó bind giá trị bằng API của driver hoặc persistence framework. Database/driver xử lý giá trị theo kiểu dữ liệu thay vì ghép nó vào source SQL. Đây là biện pháp phòng chống SQL injection nền tảng cho Java, áp dụng được với JDBC, JPA và các thư viện dựa trên chúng.

Bài học thuộc chương **Java thực hành** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này hướng dẫn kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON. Trong truy cập database, cần giữ input ở vai trò value, kiểm tra kiểu/miền giá trị theo nghiệp vụ và không cho input điều khiển cú pháp SQL.

Nguyên tắc cốt lõi:

- Dùng `PreparedStatement` của JDBC hoặc parameter binding của JPA cho mọi giá trị dữ liệu.
- Không nối input vào SQL/JPQL rồi mới gọi API prepare hoặc bind parameter.
- Placeholder chỉ đại diện cho value; không thể bind tên bảng, tên cột, từ khóa, toán tử hay hướng sắp xếp.
- Với phần cấu trúc động, chọn từ allowlist cố định do server định nghĩa.
- ORM không tự động loại bỏ SQL injection nếu ứng dụng dùng query string động hoặc native SQL không an toàn.
- Kiểm thử query bằng input có dấu nháy, ký tự đặc biệt, Unicode và payload canary; đồng thời xác minh quyền DB ở mức tối thiểu.

## 1. Vì sao nối chuỗi SQL nguy hiểm?

SQL có cấu trúc gồm từ khóa, tên bảng/cột, toán tử, điều kiện và literal. Nếu ứng dụng ghép một chuỗi do người dùng kiểm soát vào query, dữ liệu có thể trở thành một phần của cú pháp.

Ví dụ không an toàn:

```java
String sql = "SELECT id, email FROM users WHERE email = '"
        + emailFromRequest + "'";

Statement statement = connection.createStatement();
ResultSet rs = statement.executeQuery(sql);
```

Nếu `emailFromRequest` chứa dấu nháy hoặc biểu thức SQL, chuỗi query cuối cùng có thể mang ý nghĩa khác với dự định ban đầu. Việc kiểm tra email bằng regex trước đó không thay thế parameter binding: validation có thể có lỗi, quy tắc có thể thay đổi hoặc field khác không được validate.

Không sửa ví dụ bằng cách tự thay dấu nháy, xóa dấu chấm phẩy hoặc escape thủ công. Quy tắc escape phụ thuộc database, charset, SQL mode và vị trí value trong câu lệnh. Dùng API bind parameter.

### 1.1. Prepared statement tách code và data

Với parameterized query, SQL template được xác định trước:

```sql
SELECT id, email FROM users WHERE email = ?
```

Giá trị được gửi riêng:

```java
PreparedStatement ps = connection.prepareStatement(
        "SELECT id, email FROM users WHERE email = ?");
ps.setString(1, emailFromRequest);
ResultSet rs = ps.executeQuery();
```

Placeholder `?` là vị trí của một value. Nội dung `emailFromRequest` không thể đóng dấu nháy để thêm điều kiện SQL; nó được bind như dữ liệu của parameter.

Prepared statement có thể được parse/prepare ở driver hoặc database tùy driver và cấu hình. Lợi ích bảo mật đến từ việc dùng đúng API binding và giữ query structure tách khỏi values; không phụ thuộc vào việc database có giữ statement server-side lâu dài hay không.

### 1.2. Parameter binding không thay validation

Bind parameter ngăn value thay đổi cú pháp query, nhưng không đảm bảo value hợp lệ về nghiệp vụ. Ví dụ:

- `quantity = -500` vẫn là một value được bind an toàn về cú pháp nhưng có thể sai nghiệp vụ.
- `tenantId` có thể được bind an toàn nhưng nếu lấy từ request thay vì principal đã xác thực, truy vấn vẫn có thể đọc dữ liệu tenant khác.
- Chuỗi tìm kiếm có thể chứa `%` hoặc `_`; chúng là wildcard của `LIKE`, không phải SQL injection nhưng có thể mở rộng kết quả ngoài ý muốn.
- Một số kiểu dữ liệu có thể bị chuyển đổi hoặc làm tròn theo driver/database; cần kiểm tra range và precision.

Vì vậy pipeline đúng gồm parse, validate, authorize và bind. Không dùng parameterization như lý do bỏ qua kiểm tra quyền hoặc giới hạn.

## 2. JDBC với PreparedStatement

JDBC cung cấp `PreparedStatement` để bind giá trị theo vị trí. Query text nên là chuỗi tĩnh hoặc được tạo từ các mảnh cấu trúc đã allowlist; input không được nối trực tiếp vào đó.

### 2.1. SELECT với một parameter

```java
String sql = "SELECT id, email, display_name "
        + "FROM users WHERE email = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, emailFromRequest);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            String email = rs.getString("email");
            String displayName = rs.getString("display_name");
            // Map sang DTO; không serialize nguyên ResultSet.
        }
    }
}
```

Chỉ số parameter trong JDBC bắt đầu từ `1`, không phải `0`. Dùng try-with-resources để đóng statement và result set. Connection thường do transaction manager hoặc connection pool quản lý; không đóng connection mượn từ pool bên trong method nếu transaction framework sở hữu nó.

### 2.2. INSERT và UPDATE

```java
String sql = "INSERT INTO customer (email, display_name, active) "
        + "VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
    ps.setString(2, displayName);
    ps.setBoolean(3, active);
    int affected = ps.executeUpdate();
    if (affected != 1) {
        throw new IllegalStateException("Unexpected insert count");
    }
}
```

UPDATE cũng bind tất cả giá trị:

```java
String sql = "UPDATE customer SET display_name = ?, active = ? "
        + "WHERE id = ? AND tenant_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, displayName);
    ps.setBoolean(2, active);
    ps.setLong(3, customerId);
    ps.setLong(4, authenticatedTenantId);
    int affected = ps.executeUpdate();
    // Diễn giải 0/1 rows theo API contract và authorization policy.
}
```

`authenticatedTenantId` phải lấy từ principal/tenant context đã được xác thực và kiểm tra quyền, không lấy một giá trị tùy ý từ body. Parameterization bảo vệ cú pháp; điều kiện tenant vẫn phải được thiết kế đúng để ngăn IDOR/cross-tenant access.

### 2.3. Bind đúng kiểu dữ liệu

Chọn setter tương ứng với kiểu cột và kiểu domain:

| Kiểu dữ liệu | JDBC binding thường dùng | Lưu ý |
| --- | --- | --- |
| VARCHAR/TEXT | `setString()` | Kiểm tra độ dài và Unicode theo contract. |
| INTEGER | `setInt()` | Kiểm tra range trước khi bind. |
| BIGINT | `setLong()` | Không parse số lớn qua floating point. |
| BOOLEAN | `setBoolean()` | Không chuyển string bằng truthiness. |
| DECIMAL/NUMERIC | `setBigDecimal()` | Chọn precision/scale; tránh `double` cho tiền. |
| DATE | `setDate()` | Xác định timezone/semantic date rõ. |
| TIMESTAMP | `setTimestamp()` hoặc API thời gian phù hợp | Quy định timezone và precision. |
| BINARY/BLOB | `setBytes()` hoặc stream API | Có giới hạn kích thước và quota. |
| SQL NULL | `setNull(index, Types.TYPE)` | Chỉ rõ SQL type khi cần. |

Ví dụ decimal:

```java
BigDecimal amount = new BigDecimal(request.amount());
if (amount.scale() > 2 || amount.signum() < 0) {
    throw new ValidationException("Invalid amount");
}

try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE invoice SET amount = ? WHERE id = ?")) {
    ps.setBigDecimal(1, amount);
    ps.setLong(2, invoiceId);
    ps.executeUpdate();
}
```

Validation phải kiểm tra thêm precision, scale, maximum và quy tắc tiền tệ của domain. Không tạo `BigDecimal` từ `double` nếu cần biểu diễn thập phân chính xác; dùng string decimal đã validate hoặc integer minor units theo contract.

### 2.4. Bind NULL

Trong JDBC, `null` cần được xử lý có chủ đích. Có thể dùng `setNull()` với SQL type:

```java
ps.setNull(1, Types.VARCHAR);
```

Một số driver cho phép `setObject(index, null)` nhưng việc suy luận type có thể khác nhau. Khi gặp lỗi type inference hoặc database cần type cụ thể, dùng `setNull` với `Types` phù hợp.

Không biến chuỗi rỗng thành NULL hoặc ngược lại nếu API contract không quy định. `NULL`, empty string và field không được gửi có thể mang semantics nghiệp vụ khác nhau.

### 2.5. Generated keys

Khi insert cần ID do database sinh, dùng API generated keys thay vì nối câu query khác hoặc tự đoán ID:

```java
String sql = "INSERT INTO customer (email) VALUES (?)";

try (PreparedStatement ps = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, email);
    ps.executeUpdate();

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (keys.next()) {
            long newId = keys.getLong(1);
        }
    }
}
```

Generated key vẫn cần được kiểm tra quyền khi dùng ở request tiếp theo. ID không phải bằng chứng rằng người gọi sở hữu record.

## 3. Nhiều parameters và điều kiện động

Query thường có nhiều điều kiện tùy chọn. Hãy giữ cấu trúc SQL do server tạo từ các mảnh cố định, còn mọi value được bind.

```java
String sql = "SELECT id, status, created_at FROM orders "
        + "WHERE tenant_id = ? AND status = ? AND created_at >= ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authenticatedTenantId);
    ps.setString(2, validatedStatus);
    ps.setTimestamp(3, Timestamp.from(fromInstant));
    try (ResultSet rs = ps.executeQuery()) {
        // Map kết quả.
    }
}
```

Nếu điều kiện tùy chọn, chỉ thêm fragment từ code tĩnh đã review và thêm placeholder tương ứng. Không thêm nguyên chuỗi điều kiện do client gửi như `filter`, `where` hoặc `sortExpression`.

### 3.1. IN clause với danh sách

JDBC `PreparedStatement` không tự mở rộng một placeholder thành nhiều giá trị. `IN (?)` với một parameter chứa chuỗi `"1,2,3"` chỉ là một value, không phải ba ID.

Tạo đúng số placeholder dựa trên số phần tử, nhưng chỉ bind các giá trị:

```java
List<Long> ids = validatedIds;
if (ids.isEmpty()) {
    return List.of();
}

String placeholders = String.join(",",
        Collections.nCopies(ids.size(), "?"));
String sql = "SELECT id, status FROM orders WHERE id IN ("
        + placeholders + ") AND tenant_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    int index = 1;
    for (Long id : ids) {
        ps.setLong(index++, id);
    }
    ps.setLong(index, authenticatedTenantId);

    try (ResultSet rs = ps.executeQuery()) {
        // Map kết quả.
    }
}
```

Phần được nối vào query là dấu `?` do ứng dụng tự tạo từ số lượng đã giới hạn; không có value người dùng nào được nối. Giới hạn số ID, ví dụ tối đa vài trăm theo workload và giới hạn parameter của database. Với danh sách rất lớn, cân nhắc temporary table, table-valued parameter hoặc cơ chế bulk phù hợp database.

Với danh sách rỗng, chọn semantics rõ ràng: trả kết quả rỗng hoặc tạo predicate luôn false. Không tạo `IN ()` rồi phụ thuộc database xử lý ra sao.

### 3.2. LIKE và wildcard

Parameter binding ngăn value trở thành cú pháp SQL, nhưng ký tự `%` và `_` vẫn có ý nghĩa wildcard bên trong `LIKE`. Nếu yêu cầu là tìm literal substring, phải escape wildcard theo quy tắc SQL/DB đang dùng.

Ví dụ dùng `!` làm escape character:

```java
static String escapeLikeLiteral(String value) {
    return value
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
}

String sql = "SELECT id, title FROM documents "
        + "WHERE title LIKE ? ESCAPE '!'";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "%" + escapeLikeLiteral(searchText) + "%");
    try (ResultSet rs = ps.executeQuery()) {
        // Map kết quả.
    }
}
```

Escape character và cú pháp `ESCAPE` cần được kiểm thử với database dialect đang dùng. Nếu sản phẩm muốn hỗ trợ wildcard search, có thể cho phép `%`/`_` có chủ đích; khi đó cần giới hạn pattern và bảo vệ query cost.

### 3.3. Dynamic ORDER BY

Không thể bind tên cột hoặc hướng sắp xếp như một value:

```java
// Sai kỳ vọng: dấu ? không đại diện cho identifier.
String sql = "SELECT id, email FROM users ORDER BY ?";
```

Database thường xem parameter đó như một giá trị hằng, không phải tên cột. Không khắc phục bằng cách nối `sort` từ request.

Thay vào đó, ánh xạ lựa chọn client sang fragment cố định:

```java
enum UserSort {
    EMAIL, CREATED_AT
}

String sortColumn = switch (validatedSort) {
    case EMAIL -> "email";
    case CREATED_AT -> "created_at";
};

String direction = descending ? "DESC" : "ASC";
String sql = "SELECT id, email FROM users ORDER BY "
        + sortColumn + " " + direction + " LIMIT ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, validatedLimit);
    // Execute.
}
```

Ví dụ giả định `validatedSort` là enum do server tạo sau khi parse allowlist, còn `descending` là boolean đã validate. Mọi fragment được nối đều đến từ tập literal cố định trong source code. Không dùng trực tiếp giá trị string của client, kể cả sau khi đã trim hoặc đổi chữ hoa/thường.

Áp dụng nguyên tắc tương tự cho tên bảng, tên schema, cột, toán tử, `ASC`/`DESC`, tên function và các phần cấu trúc SQL khác. Nếu identifier phải động, dùng allowlist ánh xạ từ logical key sang identifier đã cấu hình; quoting identifier theo dialect chỉ là lớp bổ sung, không thay allowlist.

## 4. Transaction, batching và resource limits trong JDBC

Parameterized query không tự bảo đảm transaction đúng hoặc chống DoS. Cần quản lý connection, transaction và kích thước batch.

### 4.1. Transaction

```java
try {
    connection.setAutoCommit(false);

    try (PreparedStatement debit = connection.prepareStatement(
            "UPDATE account SET balance = balance - ? "
                    + "WHERE id = ? AND balance >= ?");
         PreparedStatement credit = connection.prepareStatement(
            "UPDATE account SET balance = balance + ? WHERE id = ?")) {

        debit.setBigDecimal(1, amount);
        debit.setLong(2, fromAccountId);
        debit.setBigDecimal(3, amount);
        int debited = debit.executeUpdate();
        if (debited != 1) {
            throw new IllegalStateException("Debit not applied");
        }

        credit.setBigDecimal(1, amount);
        credit.setLong(2, toAccountId);
        int credited = credit.executeUpdate();
        if (credited != 1) {
            throw new IllegalStateException("Credit not applied");
        }

        connection.commit();
    }
} catch (SQLException | RuntimeException ex) {
    connection.rollback();
    throw ex;
}
```

Đây là ví dụ minh họa transaction; trong ứng dụng dùng framework transaction manager, hãy để framework sở hữu begin/commit/rollback. Production code cần khôi phục trạng thái auto-commit khi tự quản lý connection, xử lý rollback failure và tránh giữ lock quá lâu. Cần kiểm tra ownership, currency, precision, idempotency và concurrency; parameter binding chỉ bảo vệ SQL values.

### 4.2. Batch operations

Batch giúp giảm round-trip nhưng vẫn cần bind từng value và giới hạn batch size:

```java
String sql = "INSERT INTO audit_marker (tenant_id, event_code) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    int count = 0;
    for (AuditMarker marker : validatedMarkers) {
        ps.setLong(1, authenticatedTenantId);
        ps.setString(2, marker.eventCode());
        ps.addBatch();

        if (++count % 200 == 0) {
            ps.executeBatch();
        }
    }
    ps.executeBatch();
}
```

Batch size cần được giới hạn theo memory, transaction duration, database limits và retry semantics. Không nhận một list không giới hạn từ client. Với audit bắt buộc, bảo đảm durability và xử lý lỗi batch theo contract.

### 4.3. Query timeout và kết quả

Đặt query timeout phù hợp cho query có thể bị input làm chậm:

```java
ps.setQueryTimeout(5);
```

Đây là timeout theo đơn vị giây của JDBC; behavior cụ thể phụ thuộc driver. Cũng cần giới hạn page size, list length, date range, wildcard pattern và concurrency. Dùng pagination ổn định và không trả hàng triệu row vào memory.

## 5. JPA và JPQL parameter binding

JPA hỗ trợ parameter binding trong JPQL. Dùng named parameter giúp query dễ đọc và giảm lỗi gán nhầm vị trí.

### 5.1. Named parameters với EntityManager

```java
String jpql = "SELECT u FROM User u "
        + "WHERE u.email = :email AND u.active = :active";

TypedQuery<User> query = entityManager.createQuery(jpql, User.class);
query.setParameter("email", emailFromRequest);
query.setParameter("active", true);

List<User> users = query.getResultList();
```

Parameter `:email` là value; nó không thể thay đổi entity name hoặc field name. JPQL dùng tên entity/attribute trong model, không nhất thiết trùng tên bảng/cột vật lý.

### 5.2. UPDATE và DELETE

```java
int updated = entityManager.createQuery(
        "UPDATE User u SET u.displayName = :name "
        + "WHERE u.id = :id AND u.tenantId = :tenantId")
    .setParameter("name", validatedDisplayName)
    .setParameter("id", userId)
    .setParameter("tenantId", authenticatedTenantId)
    .executeUpdate();
```

Bulk JPQL update/delete thường bỏ qua một số hành vi lifecycle/cascade của entity và có thể làm persistence context chứa state cũ. Cần flush/clear hoặc refresh theo transaction design, kiểm tra row count và đảm bảo điều kiện tenant/authorization nằm trong query hoặc đã được xác minh phù hợp.

### 5.3. Collection parameter trong JPQL

JPQL hỗ trợ collection-valued parameter trong `IN`:

```java
List<Long> ids = validatedIds;
if (ids.isEmpty()) {
    return List.of();
}

TypedQuery<User> query = entityManager.createQuery(
        "SELECT u FROM User u WHERE u.id IN :ids "
        + "AND u.tenantId = :tenantId", User.class);
query.setParameter("ids", ids);
query.setParameter("tenantId", authenticatedTenantId);
List<User> result = query.getResultList();
```

Xử lý danh sách rỗng trước khi chạy query vì provider/database có thể xử lý khác nhau. Giới hạn số phần tử để tránh vượt parameter limit hoặc tạo query tốn kém.

## 6. JPA Criteria API

Criteria API tạo query từ object model thay vì nối chuỗi query text. Nó hữu ích khi có nhiều filter tùy chọn, nhưng vẫn phải kiểm tra kiểu, allowlist field và authorization.

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<User> cq = cb.createQuery(User.class);
Root<User> user = cq.from(User.class);

List<Predicate> predicates = new ArrayList<>();
predicates.add(cb.equal(user.get("tenantId"), authenticatedTenantId));
predicates.add(cb.equal(user.get("active"), true));

if (emailFilter != null) {
    predicates.add(cb.equal(user.get("email"), emailFilter));
}

cq.select(user).where(predicates.toArray(Predicate[]::new));
List<User> result = entityManager.createQuery(cq).getResultList();
```

Giá trị `emailFilter` được truyền thành expression value, không ghép vào query string. Tuy nhiên `user.get("tenantId")` vẫn là tên attribute. Không lấy tên attribute từ client rồi truyền thẳng vào Criteria API. Dùng enum/allowlist ánh xạ sort/filter key sang metamodel attribute cố định.

### 6.1. Dynamic sorting với Criteria

```java
Path<?> sortPath = switch (validatedSort) {
    case EMAIL -> user.get(User_.email);
    case CREATED_AT -> user.get(User_.createdAt);
};

Order order = descending ? cb.desc(sortPath) : cb.asc(sortPath);
cq.orderBy(order);
```

Ví dụ dùng static metamodel `User_` để giảm lỗi tên field. `validatedSort` phải là enum/allowlist; không chuyển chuỗi tự do thành path động.

## 7. Spring Data JPA

Spring Data JPA hỗ trợ bind parameters trong repository query. Named parameter qua `@Param` giúp liên kết rõ ràng:

```java
public interface UserRepository extends JpaRepository<User, Long> {
    @Query("SELECT u FROM User u WHERE u.email = :email")
    Optional<User> findByEmail(@Param("email") String email);

    @Modifying
    @Query("UPDATE User u SET u.active = :active WHERE u.id = :id")
    int updateActive(@Param("id") long id,
                     @Param("active") boolean active);
}
```

Không nối input vào annotation query bằng cách tạo query string động ở service. `@Query` với JPQL parameterized thường dễ review vì query structure nằm cố định trong source.

### 7.1. Native query

Spring Data có thể chạy native SQL:

```java
@Query(value = "SELECT * FROM users WHERE email = :email",
       nativeQuery = true)
Optional<User> findNativeByEmail(@Param("email") String email);
```

Named parameter binding vẫn bảo vệ value nếu provider hỗ trợ đúng cách cho dialect/driver. Native query vẫn là SQL; các identifier, fragment và expression động cần allowlist như JDBC. Không giả định native query an toàn chỉ vì nằm trong annotation.

### 7.2. SpEL và query expression

Spring Data hỗ trợ một số biểu thức SpEL trong query annotation. Chỉ dùng expression đã review, không nối chuỗi input vào SpEL hoặc cho client điều khiển expression source. Expression engine là một ngôn ngữ thực thi riêng; parameter binding SQL không bảo vệ việc đánh giá expression.

Không cho phép request gửi tên property hoặc biểu thức SpEL tự do để query framework đánh giá. Nếu cần chọn filter/sort, map mã lựa chọn sang tập thuộc tính đã định nghĩa.

## 8. Native SQL với JPA

Native SQL có thể cần cho query đặc thù database hoặc tối ưu hiệu năng. Dùng `setParameter()` cho mọi value:

```java
Query query = entityManager.createNativeQuery(
        "SELECT id, email FROM users WHERE tenant_id = :tenantId "
        + "AND status = :status");
query.setParameter("tenantId", authenticatedTenantId);
query.setParameter("status", validatedStatus);

List<?> rows = query.getResultList();
```

JPA native query có khác biệt về hỗ trợ named/positional parameters và collection expansion giữa provider/dialect. Theo specification, positional parameter trong native SQL có cú pháp và quy tắc riêng so với JPQL; hãy dùng cách được provider hỗ trợ và integration-test với database production. Không giả định `IN (:ids)` sẽ tự mở rộng collection trong mọi native query.

Nếu cần danh sách động trong native SQL, có thể tạo placeholder count từ số phần tử đã giới hạn và bind từng value bằng API provider phù hợp, hoặc dùng JDBC/temporary table/array parameter theo database. Không nối giá trị list vào chuỗi SQL.

### 8.1. Stored procedures

Stored procedure không tự động an toàn. Gọi procedure bằng `CallableStatement` hoặc API JPA stored procedure và bind parameters. Bên trong procedure, nếu có dynamic SQL được tạo bằng nối chuỗi, injection vẫn có thể xảy ra.

Review cả code ứng dụng lẫn stored procedure:

- Input parameters có được dùng như values hay nối vào dynamic SQL?
- Có dùng `EXECUTE IMMEDIATE`, `PREPARE` hoặc cơ chế tương đương với chuỗi không tin cậy không?
- Dynamic table/column/order fragment có allowlist không?
- Procedure chạy với quyền database nào?
- Có trả lỗi/record chứa thông tin nội bộ không?

## 9. Những phần SQL không thể parameterize

Parameter chỉ bind giá trị. SQL grammar có những thành phần phải là một phần của query structure:

| Thành phần | Có thể bind bằng `?`/`:name`? | Cách xử lý |
| --- | --- | --- |
| String/number/date value trong WHERE | Có | JDBC/JPA parameter. |
| Value trong INSERT/UPDATE | Có | Parameter binding. |
| Giá trị trong `LIMIT`/`OFFSET` | Tùy database/driver có hỗ trợ parameter tại vị trí đó | Bind nếu được hỗ trợ; vẫn validate range. |
| Table/schema name | Không | Allowlist logical key → identifier cố định. |
| Column name | Không | Allowlist field/sort enum → metamodel/fragment. |
| `ASC`/`DESC` | Không | Boolean/enum → literal cố định. |
| Operator (`=`, `LIKE`, `IN`, ...) | Không | Chọn từ enum/branch code cố định. |
| SQL expression/function | Không | Không nhận expression tự do; map lựa chọn sang code cố định. |
| Whole WHERE/ORDER BY fragment | Không | Xây dựng từ các fragment đã review, bind mọi values. |

Không dùng identifier quoting làm giải pháp duy nhất. Cách quote khác nhau giữa database; identifier hợp lệ vẫn có thể cho phép người dùng truy vấn bảng/cột mà họ không được quyền chọn. Allowlist và authorization mới là kiểm soát chính.

## 10. SQL injection thứ cấp và các nguồn dữ liệu khác

Input không chỉ đến trực tiếp từ HTTP request. Dữ liệu có thể được lưu trong database rồi dùng trong query khác sau này. Đây là second-order SQL injection: giá trị ban đầu được lưu như data, nhưng một job/report/admin tool sau đó nối nó vào SQL động.

Các nguồn cần xem là untrusted:

- Giá trị đã lưu từ request cũ.
- Import CSV/Excel hoặc file upload.
- Message queue/event payload.
- Dữ liệu từ upstream API.
- Tên cột, filter hoặc query config do tenant/admin tạo.
- Dữ liệu được copy từ hệ thống legacy.

Parameterized query cần được dùng ở mọi lần tạo query, không chỉ endpoint public. Không có khái niệm “đã lưu trong database nên giờ là trusted SQL”.

## 11. Quyền database và nguyên tắc least privilege

Ngay cả khi mọi query đã parameterize, lỗi logic hoặc injection ở một đường khác vẫn có thể xảy ra. Database account của ứng dụng nên có quyền tối thiểu:

- Service đọc chỉ có `SELECT` trên schema/table cần thiết.
- Service ghi chỉ có `INSERT`/`UPDATE`/`DELETE` cần cho chức năng.
- Không dùng tài khoản DBA/root hoặc quyền tạo user/schema nếu ứng dụng không cần.
- Tách credentials theo service/environment và xoay vòng theo quy trình.
- Hạn chế quyền stored procedure, view và schema theo mục đích.
- Dùng tenant isolation/RLS nếu phù hợp nhưng vẫn kiểm tra tenant ở application layer.
- Không log connection string, password hoặc token database.

Least privilege giới hạn tác động khi một query hoặc code path bị khai thác. Nó không thay parameter binding hay authorization.

## 12. Transaction và authorization

Parameterized query không ngăn IDOR hoặc truy cập dữ liệu ngoài tenant. Mọi query nhạy cảm cần gắn điều kiện ownership/scope từ principal đã xác thực:

```java
String sql = "SELECT id, amount FROM invoice "
        + "WHERE id = ? AND tenant_id = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, invoiceId);
    ps.setLong(2, authenticatedTenantId);
    try (ResultSet rs = ps.executeQuery()) {
        // Xử lý kết quả theo policy.
    }
}
```

Không tin `tenant_id` do client gửi chỉ vì nó được bind an toàn. `authenticatedTenantId` phải được xác định từ identity/session đã xác minh. Với thao tác update/delete, kiểm tra row count và semantics 0 row theo policy không tiết lộ resource.

Transaction cần bảo vệ tính nhất quán giữa kiểm tra quyền, đọc trạng thái và ghi thay đổi. Với thao tác nhạy cảm, cân nhắc locking/optimistic versioning để tránh race condition. Không giữ transaction mở trong khi chờ user hoặc network call.

## 13. Logging và lỗi database

Không ghi query cùng tất cả parameter values một cách mặc định. Query parameters có thể chứa email, token, PII, password reset code hoặc dữ liệu tài chính.

Logging an toàn nên:

- Ghi query name/operation ID hoặc repository method thay vì raw SQL khi không cần.
- Ghi số rows, duration, database error code đã allowlist và request ID.
- Redact hoặc bỏ parameter values nhạy cảm.
- Không trả `SQLException.getMessage()` hoặc database vendor detail cho client.
- Giới hạn độ dài log field và neutralize control characters.
- Giữ stack trace/diagnostic detail trong log nội bộ có quyền hẹp.

Với SQL exception, map constraint/driver code qua adapter có kiểm soát. Không phân loại bằng substring message. Unknown database exception thường trở thành lỗi server chung, còn response công khai không chứa tên bảng, query hoặc hostname.

## 14. Kiểm thử parameterized query

Kiểm thử phải chạy với database engine/dialect thực tế hoặc môi trường integration tương đương. Unit test chỉ xác minh helper không đủ để chứng minh ORM/provider binding đúng.

### 14.1. Test value không thay đổi query structure

Với mỗi field được bind, test các giá trị:

- Dấu nháy đơn và kép.
- Dấu gạch chéo ngược và ký tự phân cách.
- Chuỗi giống SQL keyword hoặc comment.
- Unicode, dấu tiếng Việt và ký tự ngoài BMP.
- Chuỗi rỗng, `null`, giá trị rất dài.
- Number biên, decimal precision và overflow.

Xác minh các giá trị được lưu/tìm kiếm như data, không thay đổi số cột, điều kiện hoặc hành vi query. Dùng canary vô hại trong test; không cần chạy payload phá hoại trên hệ thống production.

### 14.2. Test dynamic identifiers

- Sort key hợp lệ được map sang cột allowlist.
- Sort key không biết bị từ chối.
- Hướng sort chỉ nhận enum/boolean hợp lệ.
- Không có đường code nào nối raw identifier từ request.
- Filter field chỉ chọn metamodel/fragment đã định nghĩa.

### 14.3. Test IN, LIKE và pagination

- Danh sách IN rỗng, một phần tử, nhiều phần tử và vượt maximum.
- Không vượt giới hạn parameter của database.
- LIKE literal `%`, `_` và escape character được xử lý theo contract.
- Wildcard search nếu được phép có giới hạn pattern/cost.
- LIMIT/OFFSET có range, integer và maximum.
- Pagination ổn định khi sort và filter thay đổi.

### 14.4. Test JPA/JDBC integration

- JDBC `PreparedStatement` bind đúng thứ tự và kiểu.
- JPQL named parameter hoạt động với provider đang dùng.
- Native query binding hoạt động với dialect production.
- Collection parameter trong JPQL và native query có behavior đã test.
- Stored procedure bind parameters và dynamic SQL nội bộ được review.
- Transaction rollback khi một bước thất bại.
- Tenant scope và authorization không thể bị override từ request.
- Database account không có quyền vượt yêu cầu service.

### 14.5. Regression và observability

- Kiểm tra response lỗi không lộ SQL/driver message.
- Log không chứa password/token hoặc raw parameter nhạy cảm.
- Query timeout và pagination giới hạn chi phí.
- Dependency/provider upgrade không làm thay đổi binding behavior ngoài dự kiến.
- Test không phụ thuộc H2 nếu production dùng database có dialect/semantics khác, trừ khi H2 chỉ là một lớp test bổ sung.

## 15. Lỗi triển khai thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Nối input vào SQL rồi gọi `prepareStatement()` | Query structure đã bị thay đổi trước khi prepare. | SQL template tĩnh và bind values riêng. |
| Dùng `Statement` cho query có input | Dữ liệu có thể trở thành cú pháp SQL. | `PreparedStatement` hoặc parameterized ORM API. |
| Nghĩ `?` có thể thay tên cột/bảng | Identifier không được bind; query có thể sai hoặc chuyển sang nối chuỗi nguy hiểm. | Allowlist identifier và sort direction. |
| Bind một chuỗi comma-separated vào `IN (?)` | Database nhận một value thay vì danh sách. | Tạo placeholder count hoặc collection parameter phù hợp. |
| Không xử lý danh sách rỗng | SQL không hợp lệ hoặc semantics khác nhau theo DB. | Trả rỗng hoặc predicate false theo contract. |
| LIKE bind nhưng không xử lý wildcard | Người dùng có thể mở rộng kết quả tìm kiếm ngoài ý muốn. | Escape `%`/`_` nếu cần literal search. |
| Dùng ORM rồi nối JPQL/native SQL | ORM không tự bảo vệ query string động. | Named/positional parameter binding. |
| Stored procedure nối dynamic SQL | Injection vẫn xảy ra bên trong procedure. | Bind value trong procedure và allowlist identifier. |
| Lấy tenant/owner từ request | Truy vấn có thể đúng cú pháp nhưng sai authorization. | Lấy scope từ principal đã xác thực. |
| Dùng `double` cho tiền | Sai precision và rounding. | `BigDecimal` hoặc integer minor units. |
| Log SQL parameters không redact | Lộ PII, token và dữ liệu nhạy cảm. | Log operation metadata và redaction. |
| Database account có quyền DBA | Tăng tác động khi có lỗi hoặc compromise. | Least privilege theo service. |

## 16. Checklist review

- [ ] Mọi value từ request, file, queue, database hoặc upstream đều được bind parameter khi đưa vào query.
- [ ] Không có input được nối vào SQL/JPQL/HQL/native query trước khi prepare.
- [ ] JDBC dùng `PreparedStatement` và setter đúng kiểu; parameter index bắt đầu từ 1.
- [ ] JPA dùng named/positional parameter hoặc Criteria API với value binding.
- [ ] Không serialize/execute exception hoặc SQL detail trong response client.
- [ ] Table/column/schema/function/operator/order direction được chọn từ allowlist server-side.
- [ ] Query structure không nhận raw `where`, `sort`, `filter` hoặc expression từ client.
- [ ] IN list có xử lý empty, maximum size và database parameter limits.
- [ ] LIKE wildcard được xử lý theo semantics sản phẩm; escape khi cần literal search.
- [ ] Native query, stored procedure và dynamic SQL bên trong procedure đã được review.
- [ ] Tenant/owner/resource scope lấy từ principal đã xác thực; parameter binding không bị nhầm với authorization.
- [ ] Numeric, decimal, date/time, null và binary values được validate theo domain.
- [ ] Transaction, row count, concurrency và retry/idempotency được thiết kế phù hợp.
- [ ] Query timeout, pagination, batch size và result size có giới hạn.
- [ ] Database credentials dùng least privilege và không xuất hiện trong log.
- [ ] Có integration tests với database/dialect production cho binding, dynamic identifier, IN, LIKE và error paths.
- [ ] Log/response không làm lộ raw SQL, parameter secrets hoặc vendor detail.

## Kết luận

Parameterized query với JDBC hoặc JPA giữ value tách khỏi SQL structure và là kiểm soát nền tảng chống SQL injection. JDBC cần dùng `PreparedStatement` với setter đúng kiểu; JPA cần named/positional parameter hoặc Criteria API. Placeholder không thể thay table/column name, operator hay sort direction, nên phần cấu trúc động phải được chọn từ allowlist cố định. Tiếp tục validate range, kiểm tra authorization từ principal, giới hạn list/pattern/query cost, dùng transaction đúng cách và bảo vệ log/database credentials. Kiểm thử integration với database thực tế giúp xác nhận driver/provider đang bind đúng và các đường native query, stored procedure không tạo lỗ hổng phụ.
