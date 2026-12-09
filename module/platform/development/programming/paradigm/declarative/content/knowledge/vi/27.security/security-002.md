# Tham số hóa truy vấn và phòng tránh chèn mã SQL

SQL injection (chèn mã SQL) xảy ra khi dữ liệu do người dùng kiểm soát bị ghép vào câu SQL theo cách khiến database diễn giải một phần dữ liệu đó như cú pháp hoặc cấu trúc truy vấn. Kẻ tấn công có thể làm thay đổi điều kiện lọc, mở rộng phạm vi bản ghi, bỏ qua kiểm tra đăng nhập, đọc dữ liệu ngoài quyền hoặc sửa/xóa dữ liệu nếu tài khoản database được cấp quyền tương ứng.

Cách phòng vệ cốt lõi là **tách cấu trúc câu lệnh khỏi giá trị dữ liệu**. Hãy viết câu SQL với placeholder cho các giá trị, sau đó truyền giá trị qua API bind parameter của driver hoặc framework. Database nhận biết phần nào là cú pháp đã được xác định và phần nào chỉ là dữ liệu. Không dùng nối chuỗi, nội suy chuỗi hoặc format string để đưa input vào vị trí value trong SQL.

Tham số hóa là biện pháp nền tảng, nhưng không tự giải quyết mọi vấn đề bảo mật. Placeholder thường chỉ thay thế được value, không thay thế tên bảng, tên cột, từ khóa, toán tử hoặc hướng sắp xếp. Những phần cấu trúc động phải được chọn từ allowlist do ứng dụng kiểm soát. Ứng dụng vẫn cần authorization, validation, least privilege, quản lý lỗi và kiểm thử bảo mật.

Bài học này trình bày cách SQL injection xuất hiện, cách bind parameters hoạt động, cách xử lý các phần truy vấn động, và cách áp dụng nguyên tắc đó trong JDBC, ORM, query builder, stored procedure và DSL sinh SQL.

## 1. SQL injection là gì?

Một ứng dụng thường nhận dữ liệu từ request, form, file, message hoặc một hệ thống khác rồi dùng dữ liệu đó trong truy vấn. Rủi ro xuất hiện khi ứng dụng ghép dữ liệu vào source SQL trước khi database phân tích câu lệnh.

Ví dụ truy vấn đăng nhập không an toàn:

~~~java
String sql =
    "SELECT id FROM users WHERE username = '"
    + username
    + "' AND password_hash = '"
    + passwordHash
    + "'";

Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
~~~

Ở đây username và passwordHash trở thành một phần của văn bản SQL. Nếu input chứa ký tự có ý nghĩa trong grammar SQL, nó có thể làm thay đổi cách parser hiểu câu lệnh.

Vấn đề không nằm ở việc input có ký tự đặc biệt hay không. Vấn đề là ứng dụng để dữ liệu điều khiển cấu trúc truy vấn.

### 1.1. Ranh giới code và data

Một truy vấn an toàn giữ cấu trúc cố định:

~~~sql
SELECT id
FROM users
WHERE username = ?
  AND password_hash = ?;
~~~

Ứng dụng bind giá trị qua API:

~~~java
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, username);
statement.setString(2, passwordHash);

ResultSet result = statement.executeQuery();
~~~

Database/driver xử lý các giá trị như dữ liệu của parameter. Chúng không được ghép thành một đoạn cú pháp SQL mới.

### 1.2. Vì sao kiểm tra ký tự không đủ?

Một cách làm yếu là xóa dấu nháy, dấu chấm phẩy hoặc một số chuỗi bị coi là nguy hiểm. Cách này dễ bỏ sót:

- Cách biểu diễn literal khác nhau giữa dialect.
- Encoding và Unicode.
- Comment syntax.
- Kiểu dữ liệu và implicit conversion.
- Stored procedure hoặc dynamic SQL ở tầng khác.
- Input được lưu rồi dùng lại ở một thời điểm khác.
- Các ngữ cảnh SQL khác nhau như string, numeric, identifier hoặc LIKE pattern.

Denylist ký tự không thể thay thế bind parameters. Validation vẫn cần thiết cho nghiệp vụ và cấu trúc, nhưng không phải cơ chế escape SQL tổng quát.

## 2. SQL injection gây ra tác động gì?

Mức độ tác động phụ thuộc vào câu truy vấn và quyền của database account.

Các hậu quả có thể gồm:

- Đăng nhập hoặc kiểm tra quyền sai.
- Đọc hàng ngoài phạm vi người dùng.
- Bỏ qua tenant filter.
- Thay đổi hoặc xóa dữ liệu.
- Tạo tài khoản hoặc thay đổi quyền nếu DB role cho phép.
- Làm lộ dữ liệu qua lỗi hoặc thời gian phản hồi.
- Gây tải lớn hoặc khóa dữ liệu.
- Tác động tới các bảng khác nếu cùng account có quyền rộng.

### 2.1. SQL injection không chỉ xảy ra ở màn hình đăng nhập

Nguồn input có thể đến từ:

- Search box.
- Bộ lọc báo cáo.
- Tham số sắp xếp.
- API pagination.
- Import CSV.
- Webhook.
- Message queue.
- Job định kỳ.
- Cấu hình tenant.
- Dữ liệu được nhập từ hệ thống đối tác.

Không nên coi input nội bộ là đáng tin chỉ vì nó không đến trực tiếp từ browser. Dữ liệu có thể được lưu từ một nguồn bên ngoài rồi đi qua nhiều service trước khi trở thành query parameter.

### 2.2. Injection và authorization là hai vấn đề khác nhau

Bind parameter bảo vệ cấu trúc SQL khỏi việc value biến thành cú pháp. Nó không tự giới hạn người dùng được đọc những hàng nào.

Ví dụ query an toàn về injection:

~~~sql
SELECT *
FROM invoices
WHERE tenant_id = ?
  AND invoice_id = ?;
~~~

Nếu ứng dụng bind tenant_id lấy từ request mà không kiểm tra quyền, người dùng vẫn có thể yêu cầu invoice của tenant khác. Tenant identity phải lấy từ authenticated context và authorization phải được áp dụng ở server-side.

## 3. Prepared statement và bind parameter

Prepared statement là cơ chế cho phép ứng dụng gửi câu SQL có placeholder rồi bind giá trị cho từng placeholder.

Quy trình khái niệm:

~~~text
SQL template with placeholders
          |
          v
Parse / prepare statement
          |
          v
Bind typed parameter values
          |
          v
Execute statement
          |
          v
Return rows or update count
~~~

Ví dụ:

~~~sql
SELECT order_id, total
FROM orders
WHERE customer_id = ?
  AND status = ?;
~~~

Ứng dụng truyền customer ID và status qua API driver.

### 3.1. Bind parameter làm gì?

Parameter binding cho database biết:

- Câu lệnh có cấu trúc nào.
- Placeholder nằm ở đâu.
- Giá trị nào được gắn với từng placeholder.
- Kiểu dữ liệu của parameter nếu driver/API cung cấp.

Value được xử lý như dữ liệu theo protocol của driver. Nó không thể tự đóng dấu nháy để kết thúc literal rồi thêm một toán tử mới vào grammar của câu lệnh.

### 3.2. Prepared statement không nhất thiết luôn là server-side plan cache

Tên API PreparedStatement không bảo đảm mọi driver đều dùng cùng một chiến lược nội bộ. Một số driver có thể emulate hoặc chuyển đổi một phần ở client; database có thể prepare, cache hoặc replan tùy hệ quản trị và cấu hình.

Điều quan trọng là dùng API parameter binding được driver hỗ trợ đúng cách, không tự dựng SQL bằng chuỗi. Với hệ thống quan trọng, kiểm tra tài liệu driver và cấu hình thực tế để hiểu protocol, type mapping và plan caching.

### 3.3. Kiểu dữ liệu của parameter

Bind đúng kiểu giúp tránh implicit cast không mong muốn và giữ semantics rõ.

~~~java
PreparedStatement statement = connection.prepareStatement(
    "SELECT order_id FROM orders WHERE customer_id = ? AND created_at >= ?"
);

statement.setLong(1, customerId);
statement.setTimestamp(2, Timestamp.from(startTime));
~~~

Không nên chuyển mọi giá trị thành String rồi để database tự suy luận. Dùng setLong, setBigDecimal, setTimestamp, setBoolean hoặc API kiểu tương ứng khi có thể.

### 3.4. Null parameter

SQL có semantics riêng cho NULL. Điều kiện column = NULL không tương đương column IS NULL; kết quả so sánh thường là UNKNOWN.

Nếu muốn tìm hàng có cột null, viết:

~~~sql
WHERE optional_code IS NULL
~~~

JDBC có thể bind SQL NULL bằng setNull với JDBC type phù hợp, nhưng bind NULL vào placeholder của biểu thức optional_code = ? vẫn tạo kết quả UNKNOWN, không tìm các hàng null. Nếu cần điều kiện tùy chọn, hãy thiết kế câu truy vấn rõ ràng hoặc tạo các biến thể query cố định. Không ghép từ khóa IS NULL từ input.

## 4. JDBC: dùng PreparedStatement đúng cách

JDBC cung cấp PreparedStatement để bind giá trị theo vị trí placeholder.

Ví dụ:

~~~java
String sql = """
    SELECT order_id, total
    FROM orders
    WHERE customer_id = ?
      AND status = ?
      AND created_at >= ?
    ORDER BY created_at DESC
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);
    statement.setString(2, status.name());
    statement.setTimestamp(3, Timestamp.from(startTime));

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            long orderId = result.getLong("order_id");
            BigDecimal total = result.getBigDecimal("total");
            // Map kết quả vào DTO.
        }
    }
}
~~~

Các giá trị được bind riêng. Cấu trúc SQL nằm trong source do ứng dụng kiểm soát.

### 4.1. Parameter index bắt đầu từ 1

Trong JDBC, index của parameter bắt đầu từ 1. Cần bảo đảm thứ tự bind khớp với thứ tự placeholder. Với query dài, có thể đặt hằng số hoặc wrapper có tên để giảm lỗi truyền nhầm vị trí.

### 4.2. Không nối value trước khi prepare

Đoạn sau vẫn không an toàn:

~~~java
String sql = "SELECT * FROM users WHERE email = '" + email + "'";
PreparedStatement statement = connection.prepareStatement(sql);
~~~

Dù biến được gọi là PreparedStatement, SQL đã bị ghép trước khi prepare. Không có placeholder nào để bind.

Cách đúng:

~~~java
String sql = "SELECT * FROM users WHERE email = ?";
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
~~~

### 4.3. Tái sử dụng statement

Có thể dùng cùng một prepared statement để bind nhiều bộ giá trị nếu driver và lifecycle cho phép:

~~~java
String sql = "INSERT INTO audit_events(event_type, actor_id) VALUES (?, ?)";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (AuditEvent event : events) {
        statement.setString(1, event.type());
        statement.setLong(2, event.actorId());
        statement.addBatch();
    }

    statement.executeBatch();
}
~~~

Mỗi batch entry chứa values riêng. Không ghép dữ liệu từng event vào SQL string.

### 4.4. Parameter type và precision

Với tiền tệ, dùng BigDecimal và kiểu DECIMAL/NUMERIC phù hợp thay vì floating-point hoặc String không có contract. Với timestamp, xác định timezone và loại SQL temporal type. Parameterization bảo vệ cấu trúc, còn type correctness vẫn cần được thiết kế.

## 5. ORM và named parameters

ORM hoặc query framework có thể cung cấp named parameter để tránh bind theo vị trí.

Ví dụ JPQL/HQL-style:

~~~java
String jpql = """
    SELECT o
    FROM Order o
    WHERE o.customerId = :customerId
      AND o.status = :status
    """;

List<Order> result = entityManager
    .createQuery(jpql, Order.class)
    .setParameter("customerId", customerId)
    .setParameter("status", status)
    .getResultList();
~~~

Named parameters giúp code dễ đọc và giảm nhầm vị trí. Cần dùng API parameter của framework, không nội suy giá trị vào JPQL/HQL/SQL.

### 5.1. ORM không tự động làm mọi query an toàn

Một ORM có thể có cả API an toàn lẫn API nhận raw SQL. Rủi ro xuất hiện nếu dùng:

- String interpolation.
- Raw query nối input.
- Dynamic native SQL.
- HQL/JPQL ghép chuỗi.
- Custom repository tự dựng câu lệnh.

Hãy kiểm tra API cụ thể: nó có bind value hay chỉ nhận một string đã hoàn chỉnh?

### 5.2. Criteria API và query builder

Criteria API hoặc query builder thường biểu diễn query thành cấu trúc object/AST. Khi builder được thiết kế đúng, values được truyền thành parameter và identifiers/operators được quản lý bằng metadata hoặc enum.

Tuy nhiên, builder không tự an toàn nếu có escape hatch kiểu raw SQL string hoặc literal SQL fragment. Mọi raw fragment phải được review như code SQL tin cậy.

### 5.3. Entity property không phải SQL identifier tùy ý

ORM thường map property Java sang column theo metadata. Hãy dùng metamodel hoặc enum mapping có sẵn thay vì nhận tên property từ request rồi đưa trực tiếp vào order by hoặc native query.

## 6. Placeholder chỉ dành cho value, không thay thế cấu trúc SQL

Một hiểu lầm phổ biến là có thể bind bất kỳ phần nào của câu SQL.

Ví dụ sau không hoạt động theo ý nghĩa bind tên bảng:

~~~sql
SELECT * FROM ? WHERE id = ?;
~~~

Placeholder của prepared statement thường đại diện value expression, không phải identifier. Database cần biết tên bảng và cột khi parse/resolve query.

Các phần thường không thể bind như value:

- Tên schema, table hoặc column.
- Từ khóa như ASC/DESC.
- Tên operator.
- Một số phần cú pháp như JOIN type.
- Một đoạn predicate hoặc SQL fragment.
- Một danh sách identifier.

Đừng thay placeholder bằng cách nối chuỗi input. Hãy chọn cấu trúc từ tập lựa chọn cố định.

## 7. Dynamic ORDER BY: dùng allowlist

Giả sử giao diện cho phép người dùng chọn sắp xếp theo ngày tạo, tổng tiền hoặc trạng thái.

Không an toàn:

~~~java
String sql =
    "SELECT order_id, total FROM orders ORDER BY "
    + request.sortField()
    + " "
    + request.direction();
~~~

sortField và direction là cấu trúc SQL. Không thể bind chúng như value.

Cách an toàn là map lựa chọn nghiệp vụ sang fragment cố định:

~~~java
enum OrderSort {
    CREATED_AT("created_at"),
    TOTAL("total"),
    STATUS("status");

    private final String column;

    OrderSort(String column) {
        this.column = column;
    }

    String column() {
        return column;
    }
}

enum SortDirection {
    ASC,
    DESC
}
~~~

Sau khi parse request thành enum hợp lệ:

~~~java
String sql = """
    SELECT order_id, total, status, created_at
    FROM orders
    ORDER BY %s %s
    LIMIT ?
    """.formatted(sort.column(), direction.name());

PreparedStatement statement = connection.prepareStatement(sql);
statement.setInt(1, pageSize);
~~~

Ở đây sort.column() chỉ có thể trả một trong các identifier do code định nghĩa; direction chỉ có ASC hoặc DESC từ enum. pageSize vẫn được bind như value.

Không dùng toUpperCase() hoặc regex đơn giản để biến chuỗi bất kỳ thành identifier hợp lệ. Allowlist là quyết định cấu trúc có chủ đích.

### 7.1. Allowlist cần từ chối giá trị không hợp lệ

Nếu request gửi sort field không được hỗ trợ, trả lỗi validation hoặc dùng default được tài liệu hóa. Không nối nguyên văn giá trị lạ và cũng không âm thầm biến nó thành một SQL fragment.

### 7.2. Identifier quoting chỉ là lớp bổ sung

Một số database hỗ trợ quote identifier bằng dấu hoặc quy tắc riêng. Quoting đúng theo dialect có thể bảo vệ identifier khỏi va chạm keyword hoặc ký tự đặc biệt, nhưng không thay thế allowlist và authorization.

Một identifier hợp lệ về cú pháp vẫn có thể trỏ tới bảng mà người dùng không được phép truy cập.

## 8. Dynamic table hoặc schema name

Một số ứng dụng multi-tenant dùng schema riêng hoặc partition table. Nếu cần chọn table/schema động, hãy ánh xạ tenant hoặc resource type đã được xác thực sang identifier nội bộ.

~~~java
Map<TenantTier, String> schemaByTier = Map.of(
    TenantTier.STANDARD, "tenant_standard",
    TenantTier.ENTERPRISE, "tenant_enterprise"
);

String schema = schemaByTier.get(authenticatedTenant.tier());
if (schema == null) {
    throw new IllegalArgumentException("Unsupported tenant tier");
}

String sql = "SELECT id, status FROM "
    + quoteIdentifier(schema)
    + ".orders WHERE id = ?";
~~~

quoteIdentifier phải dùng cơ chế đúng theo database dialect. Giá trị schema đến từ mapping do ứng dụng kiểm soát, không lấy trực tiếp từ request. ID vẫn được bind.

JDBC không có một hàm quoteIdentifier phổ quát dùng an toàn cho mọi dialect. Hãy dùng API metadata/dialect của thư viện đã được kiểm chứng hoặc một implementation riêng theo database; không tự viết quy tắc quoting bằng cách thay dấu nháy. Allowlist mapping vẫn là bước quyết định identifier nào được phép dùng.

Nếu database hỗ trợ row-level security hoặc tenant discriminator, cân nhắc dùng một schema/table chung với tenant predicate và authorization policy rõ. Chọn schema động không thay thế kiểm soát tenant.

## 9. Dynamic IN clause và danh sách giá trị

SQL thường cần lọc theo danh sách ID:

~~~sql
SELECT order_id, total
FROM orders
WHERE order_id IN (?, ?, ?);
~~~

Số placeholder phải tương ứng số phần tử. Có thể tạo số lượng dấu ? dựa trên kích thước danh sách, nhưng mọi phần tử vẫn được bind riêng.

~~~java
List<Long> ids = request.orderIds();

if (ids.isEmpty()) {
    return List.of();
}

String placeholders = String.join(
    ",",
    Collections.nCopies(ids.size(), "?")
);

String sql = """
    SELECT order_id, total
    FROM orders
    WHERE order_id IN (%s)
    """.formatted(placeholders);

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (int i = 0; i < ids.size(); i++) {
        statement.setLong(i + 1, ids.get(i));
    }
    // Execute và map result.
}
~~~

Chuỗi placeholders chỉ được tạo từ số lượng phần tử, không chứa giá trị người dùng. Cần giới hạn kích thước danh sách để tránh query quá lớn hoặc vượt giới hạn parameter của database.

### 9.1. Danh sách rỗng

IN () không hợp lệ trong nhiều dialect. Xử lý danh sách rỗng ở application theo semantics nghiệp vụ: trả danh sách rỗng, hoặc tạo predicate luôn false. Không để input rỗng làm phát sinh query sai.

### 9.2. Danh sách rất lớn

Với hàng nghìn hoặc hàng trăm nghìn ID, nhiều placeholder có thể gây query dài và plan kém. Tùy database, cân nhắc:

- Array parameter.
- Table-valued parameter.
- Temporary table.
- Staging table.
- Join với relation chứa các ID.
- Batch theo kích thước có kiểm soát.

Các cơ chế này có semantics và cú pháp riêng. Dù chọn cách nào, values vẫn phải được truyền bằng API an toàn.

## 10. LIKE pattern và ký tự wildcard

Bind parameter bảo vệ cấu trúc SQL, nhưng không tự loại bỏ ý nghĩa wildcard của LIKE.

Ví dụ:

~~~sql
WHERE display_name LIKE ? ESCAPE '\'
~~~

Nếu người dùng nhập % hoặc _, database có thể hiểu chúng là wildcard. Đây không nhất thiết là SQL injection, nhưng có thể làm tìm kiếm rộng hơn yêu cầu và gây tốn tài nguyên.

Nếu nghiệp vụ muốn tìm chuỗi literal, cần escape wildcard theo quy tắc của database và khai báo ESCAPE phù hợp. Cách viết escape character và string literal phụ thuộc dialect; ví dụ trên cần được kiểm tra theo database đang dùng. Việc escape LIKE pattern là xử lý semantics của pattern, không thay thế parameter binding.

### 10.1. Phân biệt hai lớp

- Parameter binding ngăn value trở thành cú pháp SQL.
- LIKE escaping quy định % và _ được hiểu là wildcard hay ký tự thường.

Không dùng một lớp thay cho lớp kia.

## 11. Stored procedure và dynamic SQL

Stored procedure có thể giúp đóng gói truy vấn và quyền truy cập, nhưng không tự miễn nhiễm SQL injection.

Procedure dùng static SQL với parameter thường dễ bảo vệ:

~~~sql
-- Pseudocode; syntax varies by database
SELECT order_id, total
FROM orders
WHERE customer_id = p_customer_id;
~~~

Rủi ro xuất hiện khi procedure dựng dynamic SQL bằng nối chuỗi:

~~~text
dynamic_sql = "SELECT ... WHERE name = '" + input + "'"
execute(dynamic_sql)
~~~

Cần dùng cơ chế parameter cho dynamic statement mà database cung cấp, đồng thời allowlist identifier nếu query structure phải thay đổi.

### 11.1. Bind value trong dynamic SQL

Một số database hỗ trợ EXECUTE ... USING, sp_executesql hoặc API tương đương để bind giá trị. Cú pháp khác nhau theo hệ quản trị; hãy dùng đúng cơ chế native và không tự format literal.

### 11.2. Stored procedure vẫn cần authorization

Một procedure chạy với quyền owner/definer có thể có quyền rộng hơn caller. Cần xem execution context, ownership chaining, definer/invoker rights và quyền trên object được tham chiếu.

Chỉ expose procedure cần thiết và kiểm tra quyền nghiệp vụ trong đúng boundary.

## 12. Second-order SQL injection

Second-order injection xảy ra khi dữ liệu ban đầu được lưu như dữ liệu bình thường, nhưng về sau một đoạn code khác lấy dữ liệu đó rồi ghép vào SQL động.

Ví dụ:

1. Người dùng lưu tên báo cáo hoặc filter definition.
2. Ứng dụng lưu giá trị vào database.
3. Job sau đó đọc giá trị này.
4. Job ghép nó vào dynamic query.
5. Database diễn giải dữ liệu đã lưu như SQL syntax.

Dữ liệu lưu trong database không tự trở nên đáng tin. Khi đưa vào query mới, vẫn phải bind như value hoặc map sang cấu trúc allowlist.

### 12.1. Tin dữ liệu nội bộ là sai lầm

Nguồn dữ liệu có thể đã qua validation nhưng vẫn không nên được coi là SQL code. Validation có thể thay đổi theo thời gian, dữ liệu có thể được import từ nguồn khác hoặc một service khác có thể ghi giá trị không qua cùng quy tắc.

Hãy giữ ranh giới code/data ở mọi lần tạo query, không chỉ ở request đầu tiên.

## 13. Query builder và DSL sinh SQL an toàn

Trong hệ thống declarative, người dùng có thể viết query DSL hoặc filter object rồi compiler chuyển thành SQL. Khi đó, compiler phải giữ cấu trúc AST và values tách biệt.

Ví dụ DSL:

~~~text
from orders
where customerId == :customerId
  and status in :statuses
order by createdAt desc
limit :pageSize
~~~

AST có thể gồm:

- Table reference đã resolve qua catalog.
- Comparison node.
- Parameter node.
- Membership node.
- Sort node với enum direction.
- Limit node.

Compiler tạo SQL template:

~~~sql
SELECT order_id, customer_id, status, created_at
FROM orders
WHERE customer_id = ?
  AND status IN (?, ?)
ORDER BY created_at DESC
LIMIT ?;
~~~

Sau đó trả về cặp:

~~~text
SqlCommand
  sqlTemplate: "SELECT ... WHERE customer_id = ? ..."
  parameters:
    - customerId
    - status[0]
    - status[1]
    - pageSize
~~~

Không nên compiler thành một chuỗi SQL đã nội suy tất cả values.

### 13.1. Identifier phải được resolve từ catalog

Tên table/field trong DSL nên được resolve thành symbol hoặc metadata đã được cấp quyền. Nếu source cho phép người dùng viết tên field, compiler cần kiểm tra field đó tồn tại và caller có quyền truy cập.

Không nối raw identifier từ request vào SQL chỉ vì DSL parser đã parse được token đó.

### 13.2. Operator và function phải nằm trong allowlist

DSL nên hỗ trợ một tập operator/function được định nghĩa. Không cho người dùng chèn raw SQL fragment trừ khi đó là code tin cậy được review và có boundary riêng.

### 13.3. Query builder không bảo vệ khỏi logic authorization sai

Một query builder có thể parameterize mọi value nhưng vẫn sinh query thiếu tenant predicate hoặc truy cập cột nhạy cảm. Compiler cần kết hợp schema, authorization context và policy bắt buộc ở server-side.

### 13.4. Tách compile-time và runtime values

Compile-time structure gồm table, column, operator, join graph và ordering mode đã được xác thực. Runtime values gồm ID, ngày, chuỗi tìm kiếm và page size.

Giữ hai nhóm này tách biệt giúp review, cache plan và audit query dễ hơn.

## 14. Những trường hợp truy vấn động thường gặp

| Trường hợp | Cách xử lý |
|---|---|
| Giá trị equality/range | Bind parameter |
| Giá trị INSERT/UPDATE | Bind parameter |
| LIMIT/OFFSET | Bind nếu dialect/driver hỗ trợ; kiểm tra range |
| Tên cột ORDER BY | Map allowlist sang identifier cố định |
| ASC/DESC | Enum allowlist |
| Tên table/schema | Catalog hoặc mapping tin cậy; quote theo dialect |
| Danh sách IN | Tạo placeholder theo số phần tử và bind từng value |
| LIKE pattern | Bind value và escape wildcard nếu cần semantics literal |
| Operator/function | Enum/registry allowlist |
| Raw SQL fragment | Tránh; chỉ dùng code tin cậy có review và contract rõ |

### 14.1. LIMIT và OFFSET

Một số database/driver cho phép bind LIMIT/OFFSET như value; một số dialect hoặc vị trí cú pháp có khác biệt. Hãy kiểm tra hỗ trợ cụ thể và validate page size trong range hợp lý.

Dù được bind, page size quá lớn vẫn có thể gây denial of service hoặc truy vấn tốn kém.

### 14.2. Filter tùy chọn

Nếu có nhiều filter tùy chọn, có thể xây query từ các fragment cố định do code tạo và bind mỗi value. Không dùng một input chứa cả đoạn WHERE do client gửi.

Một cách khác là dùng query cố định với predicate dạng optional, nhưng điều này có thể ảnh hưởng plan và index usage. Chọn theo semantics, performance và khả năng maintain.

### 14.3. Multi-sort

Nếu hỗ trợ nhiều cột sắp xếp, map từng lựa chọn sang enum/identifier đã biết. Giới hạn số sort key và kiểm tra duplicate/conflicting options. Bind direction như value thường không có tác dụng vì ASC/DESC là cú pháp.

## 15. Validation, authorization và least privilege

Parameterization là một hàng rào ở tầng query construction. Một ứng dụng an toàn cần nhiều lớp:

### 15.1. Validation theo miền

Validate:

- ID có đúng format.
- Page size nằm trong giới hạn.
- Enum nằm trong tập giá trị hợp lệ.
- Date range không quá rộng nếu nghiệp vụ giới hạn.
- Danh sách ID không vượt max size.
- Chuỗi tìm kiếm có độ dài hợp lý.
- Sort key thuộc allowlist.

Validation nhằm bảo vệ semantics và tài nguyên. Nó không thay thế bind parameters.

### 15.2. Authorization ở server-side

Quyền truy cập phải dựa trên authenticated identity và policy có thẩm quyền. Không tin tenantId, userId, role hoặc ownerId do client gửi nếu server có thể xác định chúng từ session/token đã xác thực.

Với multi-tenant query, áp dụng tenant boundary nhất quán và cân nhắc row-level security nếu database hỗ trợ.

### 15.3. Least privilege cho database account

Tài khoản ứng dụng chỉ nên có quyền cần thiết:

- Read-only service không cần INSERT/UPDATE/DELETE.
- Service nghiệp vụ chỉ ghi các bảng được giao.
- Không dùng superuser hoặc schema owner cho request thông thường.
- Hạn chế quyền tạo function, extension, schema hoặc role.
- Tách migration credentials khỏi runtime credentials.
- Dùng credential rotation và secret management.

Nếu query bị khai thác, least privilege giảm phạm vi thiệt hại.

### 15.4. Tách quyền đọc và ghi khi phù hợp

Một service chỉ đọc báo cáo có thể dùng role read-only. Job cập nhật dữ liệu có thể dùng role riêng với quyền cụ thể. Tách account giúp audit và containment tốt hơn.

### 15.5. Transaction không tự sửa lỗi authorization

Transaction bảo đảm tính nguyên tử của thao tác được thực hiện, nhưng nếu câu query đã thiếu tenant predicate thì transaction vẫn có thể commit dữ liệu ngoài quyền.

## 16. Error handling và logging an toàn

Không trả raw database error cho client. Error có thể tiết lộ:

- Tên bảng/cột.
- Schema.
- Query fragment.
- Constraint.
- Database version.
- Dữ liệu hoặc giá trị nhạy cảm.

Client nên nhận lỗi ổn định, ví dụ INVALID_FILTER hoặc REQUEST_NOT_ALLOWED. Server có thể log diagnostic có kiểm soát.

### 16.1. Không log full parameter values mặc định

Log query template/fingerprint và parameter types hoặc metadata đã redaction. Không ghi password, token, PII hoặc payload tài chính chỉ để debug.

### 16.2. Phân biệt lỗi syntax và lỗi nghiệp vụ

Lỗi syntax từ query do server sinh có thể là bug ứng dụng. Lỗi constraint violation có thể là xung đột nghiệp vụ. Lỗi permission có thể là policy mismatch. Không gom mọi lỗi thành query failed rồi retry vô hạn.

### 16.3. Không đưa query error thành oracle

Thông báo khác nhau quá chi tiết có thể giúp người dùng suy đoán cấu trúc database. Giữ thông báo public ở mức cần thiết; chi tiết nội bộ chỉ dành cho log được bảo vệ.

## 17. Kiểm thử phòng tránh SQL injection

Kiểm thử cần xác nhận cả hai điều: input không thể thay đổi cấu trúc query và ứng dụng vẫn giữ đúng semantics.

### 17.1. Unit test cho query builder

Kiểm tra:

- SQL template không chứa runtime value.
- Parameter list đúng thứ tự và kiểu.
- Sort key chỉ đến từ allowlist.
- Direction chỉ là ASC/DESC.
- Identifier động được resolve từ catalog.
- Empty IN list có semantics xác định.
- Page size và filter range được giới hạn.

### 17.2. Integration test với database thật hoặc tương thích

Dùng input chứa dấu nháy, dấu gạch, Unicode, comment-like text và chuỗi giống cú pháp SQL. Xác nhận chúng được lưu/tìm như dữ liệu literal và không thay đổi cấu trúc truy vấn.

Không chỉ assert query không ném exception; cần kiểm tra kết quả và số hàng bị tác động.

### 17.3. Test dynamic identifier

Thử sort key hoặc table name không có trong allowlist. Ứng dụng phải từ chối hoặc dùng default được tài liệu hóa. Không được nối nguyên văn input vào SQL.

### 17.4. Test second-order injection

Lưu một giá trị có ký tự đặc biệt qua đường nhập dữ liệu bình thường, sau đó kích hoạt job/report dùng lại giá trị đó. Xác nhận lần sử dụng sau vẫn bind value hoặc resolve allowlist.

### 17.5. Test authorization độc lập

Dùng user ở tenant A yêu cầu record thuộc tenant B. Query có parameter binding nhưng vẫn phải từ chối theo authorization. Đây là test khác với SQL injection.

### 17.6. Test quyền database

Kiểm tra role runtime không thể thực hiện DDL, đọc bảng nhạy cảm hoặc ghi bảng ngoài scope. Đừng chỉ review migration role; xác nhận credential thực tế mà service dùng.

### 17.7. Static analysis và code review

Tìm các pattern rủi ro:

- Nối input vào SQL string.
- String.format hoặc text block interpolation tạo SQL.
- Statement.execute với query động.
- Raw query APIs.
- Dynamic ORDER BY/table/column.
- Stored procedure tạo SQL bằng concatenation.
- Helper escape tự viết.

Static scan có thể tạo false positive/negative. Cần review data flow từ nguồn input đến query sink.

## 18. Những hiểu lầm thường gặp

### 18.1. “Đã dùng PreparedStatement nên mọi thứ an toàn”

Nếu SQL string đã nối input trước khi tạo PreparedStatement, query vẫn không an toàn. PreparedStatement cần placeholder và bind value riêng.

### 18.2. “Chỉ cần xóa dấu nháy đơn”

SQL dialect, encoding, context và cú pháp khác nhau. Tự escape rất dễ sai. Dùng parameter binding.

### 18.3. “Tên cột cũng bind được bằng ?”

Placeholder thông thường đại diện value, không đại diện identifier hoặc keyword. Dùng allowlist mapping.

### 18.4. “ORM tự bảo vệ tất cả query”

ORM có thể cung cấp raw SQL escape hatch. Kiểm tra cách API nhận parameter và cách dynamic fragments được tạo.

### 18.5. “Input đã validate thì có thể nối vào SQL”

Validation nghiệp vụ không làm input trở thành SQL code đáng tin. Vẫn bind values.

### 18.6. “Stored procedure không thể bị SQL injection”

Dynamic SQL trong procedure vẫn có thể bị injection nếu ghép input thành source query.

### 18.7. “Dữ liệu trong database là trusted”

Second-order injection cho thấy dữ liệu lưu trữ vẫn có thể trở thành nguồn input không tin cậy ở query khác.

### 18.8. “Parameterization thay thế authorization”

Bind parameter giữ query structure an toàn; authorization quyết định caller được truy cập resource nào. Cần cả hai.

## 19. Quy trình xây dựng truy vấn an toàn

1. **Xác định query intent.** Liệt kê bảng, cột, join, filter, sort và output cần thiết.
2. **Tách structure và values.** Identifier/operator/order là cấu trúc; ID, chuỗi, ngày, số là value.
3. **Viết template cố định.** Dùng placeholder cho mọi runtime value.
4. **Bind theo kiểu.** Chọn API set phù hợp với SQL type.
5. **Allowlist phần cấu trúc động.** Map enum/domain choice sang identifier hoặc fragment cố định.
6. **Resolve identifier qua schema/catalog.** Kiểm tra tồn tại và quyền truy cập.
7. **Validate semantics và tài nguyên.** Range, page size, list size, date window.
8. **Áp dụng authorization.** Tenant/user scope lấy từ server-side identity.
9. **Dùng least privilege.** Runtime DB role chỉ có quyền tối thiểu.
10. **Quản lý transaction.** Đảm bảo atomicity nghiệp vụ nhưng không nhầm transaction với authorization.
11. **Xử lý lỗi và log an toàn.** Redact values và trả error ổn định.
12. **Kiểm thử injection và logic access.** Unit, integration, second-order và authorization tests.
13. **Review raw SQL boundary.** Kiểm tra mọi escape hatch trong ORM, DSL và stored procedure.
14. **Theo dõi query behavior.** Dùng fingerprint, plan và metrics không lộ dữ liệu nhạy cảm.

## 20. Checklist review

- [ ] Runtime values không được nối trực tiếp vào SQL source.
- [ ] Mọi value dùng placeholder và bind API.
- [ ] Parameter được bind đúng thứ tự và kiểu.
- [ ] Không tạo PreparedStatement từ string đã nội suy input.
- [ ] Dynamic table/column/sort/direction đến từ allowlist.
- [ ] Identifier quoting theo đúng dialect nếu cần.
- [ ] IN list được bind từng value hoặc dùng typed collection mechanism.
- [ ] Empty list và list lớn có semantics/limit rõ.
- [ ] LIKE wildcard được xử lý đúng semantics.
- [ ] Stored procedure không ghép input vào dynamic SQL.
- [ ] Second-order input vẫn được xử lý như data.
- [ ] DSL/query builder giữ AST structure và parameters tách biệt.
- [ ] Authorization và tenant scope được áp dụng server-side.
- [ ] Runtime DB account tuân least privilege.
- [ ] Error response không tiết lộ query/schema/secret.
- [ ] Logs redaction và retention phù hợp.
- [ ] Có unit, integration, authorization và second-order tests.
- [ ] Raw SQL escape hatch được review và giới hạn.

## 21. Nguyên tắc ghi nhớ

SQL injection xuất hiện khi dữ liệu bị nhập vào cấu trúc truy vấn như một phần cú pháp. Parameter binding giữ query structure cố định và truyền values riêng qua driver. Đây là biện pháp chính cho mọi giá trị runtime, dù giá trị đến từ browser, message, file, database hay một service nội bộ.

Placeholder không thay thế identifier hoặc keyword. Với ORDER BY, table/schema, operator và các fragment động, hãy dùng allowlist, metadata có thẩm quyền và quoting theo dialect khi cần. ORM, query builder, DSL compiler và stored procedure vẫn cần giữ ranh giới structure/data ở mọi tầng.

**Tham số hóa bảo vệ cấu trúc truy vấn; authorization bảo vệ phạm vi dữ liệu; least privilege giới hạn thiệt hại nếu có lỗi.** Kết hợp cả ba, xử lý second-order input, kiểm thử query động và log an toàn để xây dựng đường truy cập dữ liệu đáng tin cậy.
