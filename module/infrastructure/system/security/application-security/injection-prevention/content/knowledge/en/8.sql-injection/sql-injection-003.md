# PreparedStatement: tách dữ liệu khỏi cú pháp SQL để phòng chống SQL injection

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích cơ chế **SQL injection** và vì sao `PreparedStatement` với tham số ràng buộc (*bound parameters*) là một biện pháp phòng thủ cốt lõi.
2. Viết truy vấn `SELECT`, `INSERT`, `UPDATE` và `DELETE` an toàn bằng JDBC `PreparedStatement`, đặt placeholder đúng chỗ và gán giá trị theo kiểu dữ liệu.
3. Nhận diện các trường hợp **không thể** dùng placeholder thay tên bảng, tên cột, toán tử hoặc toàn bộ biểu thức `ORDER BY`; áp dụng allowlist cho phần cú pháp động.
4. Xử lý đúng các tình huống `LIKE`, danh sách `IN`, `NULL`, phân trang và batch mà vẫn giữ giá trị dữ liệu tách biệt với SQL.
5. Phân biệt việc dùng `PreparedStatement` đúng cách với việc chỉ tạo một đối tượng `PreparedStatement` nhưng SQL đã bị nối chuỗi không an toàn.
6. Thiết kế kiểm thử xác nhận dữ liệu độc hại không làm thay đổi câu truy vấn, đồng thời kiểm tra quyền truy cập và kết quả nghiệp vụ.

## 1. Vấn đề mà PreparedStatement giải quyết

Trong một ứng dụng, SQL là **ngôn ngữ điều khiển** dùng để truy vấn và thay đổi dữ liệu. Giá trị người dùng nhập vào là **dữ liệu**. SQL injection xảy ra khi chương trình ghép dữ liệu không tin cậy vào chuỗi SQL, khiến database có thể hiểu một phần giá trị đó như cú pháp của truy vấn.

Xét endpoint tìm tài khoản bằng email:

```java
// KHÔNG AN TOÀN: email đi vào cấu trúc SQL bằng nối chuỗi.
String email = request.getParameter("email");
String sql = "SELECT id, email FROM users WHERE email = '" + email + "'";

try (Statement stmt = connection.createStatement();
     ResultSet rs = stmt.executeQuery(sql)) {
    // Xử lý kết quả.
}
```

Giả sử client truyền:

```text
' OR '1'='1
```

Khi ghép chuỗi, điều kiện truy vấn có thể biến thành:

```sql
SELECT id, email FROM users WHERE email = '' OR '1'='1'
```

Ý nghĩa truy vấn đã đổi: điều kiện `OR` có thể làm nhiều bản ghi khớp hơn dự kiến. Một giao diện web hoặc mobile có validate email vẫn không bảo vệ được API, vì request có thể được tạo trực tiếp từ bên ngoài ứng dụng.

**PreparedStatement** giải quyết ranh giới giữa **cấu trúc câu SQL** và **giá trị được truyền vào**. Thay vì đưa `email` vào câu SQL, nhà phát triển đặt marker `?` và gán giá trị bằng API của driver:

```java
String sql = "SELECT id, email FROM users WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email); // JDBC đánh số tham số bắt đầu từ 1.
    try (ResultSet rs = ps.executeQuery()) {
        // Xử lý kết quả.
    }
}
```

Lúc này chuỗi `' OR '1'='1` là **giá trị của một tham số**, không trở thành toán tử `OR` của SQL. Truy vấn chỉ tìm bản ghi có email bằng chính chuỗi đó.

## 2. PreparedStatement hoạt động như thế nào?

Ở mức lập trình, code cung cấp **SQL template** với các vị trí tham số và **giá trị của tham số** một cách riêng biệt. JDBC driver và database chịu trách nhiệm thực hiện phép ràng buộc đúng ngữ nghĩa.

```mermaid
flowchart TD
    U["Input HTTP: email do client gửi"] --> V["Parse, kiểm tra kiểu / độ dài"]
    V --> P["ps.setString(1, email)"]
    S["SQL cố định: WHERE email = ?"] --> Q["PreparedStatement / JDBC driver"]
    P --> Q
    Q --> D["Database thực thi với tham số là dữ liệu"]
    D --> R["Kết quả theo quyền của người gọi"]
```

Một số hệ quản trị và driver chuẩn bị, parse hoặc lưu kế hoạch thực thi ở server; một số driver có thể mô phỏng một phần cơ chế chuẩn bị ở phía client. Vì vậy không nên khẳng định **mọi** `PreparedStatement` đều được compile trước ở server hoặc luôn nhanh hơn truy vấn thường. Giá trị bảo mật là **hợp đồng truyền dữ liệu như tham số**, với điều kiện driver được triển khai và cấu hình đúng; khả năng tái sử dụng kế hoạch thực thi là lợi ích hiệu năng tùy hoàn cảnh.

Để code an toàn, cần giữ ba sự thật:

1. **Cú pháp SQL do ứng dụng kiểm soát.** Người gửi request không được cung cấp một đoạn SQL hoàn chỉnh.
2. **Dữ liệu đi vào placeholder.** Driver chuyển các giá trị theo kiểu mà không cho nội dung đó đổi cấu trúc truy vấn.
3. **Quyền truy cập được xử lý riêng.** `PreparedStatement` không biết người gọi có quyền xem hoặc sửa bản ghi nào; điều kiện quyền phải được xác định từ ngữ cảnh xác thực/ủy quyền đáng tin cậy.

## 3. Cấu trúc JDBC PreparedStatement cơ bản

Trong Java, lớp `java.sql.PreparedStatement` kế thừa `Statement`, được tạo thông qua `Connection.prepareStatement(sql)`. Các tham số được đánh số **từ 1**, theo vị trí của dấu `?` từ trái sang phải.

```java
String sql =
    "SELECT id, total_cents FROM orders " +
    "WHERE owner_id = ? AND status = ? AND total_cents >= ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authenticatedUserId);
    ps.setString(2, "PAID");
    ps.setLong(3, 100_000L);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            long cents = rs.getLong("total_cents");
            // Chỉ xử lý bản ghi đã thỏa điều kiện của truy vấn.
        }
    }
}
```

Trong ví dụ:

- `authenticatedUserId` phải đến từ session/token đã được **xác minh phía server**, không đến từ header `X-User-Id` hay body do client tự khai.
- `status` nên được kiểm tra theo enum được phép trước khi bind; `PAID` ở ví dụ là giá trị cố định.
- `total_cents` dùng số nguyên đơn vị nhỏ nhất để giảm rủi ro sai số khi xử lý tiền; vẫn phải kiểm tra phạm vi giá trị theo nghiệp vụ.
- `try-with-resources` đóng `PreparedStatement` và `ResultSet` đúng cách, kể cả khi xảy ra ngoại lệ.

### Các API JDBC thường dùng

| API | Mục đích | Lưu ý |
| --- | --- | --- |
| `connection.prepareStatement(sql)` | Tạo câu SQL có placeholder | Không ghép dữ liệu vào `sql` trước khi gọi |
| `ps.setString(i, value)` | Bind chuỗi ở vị trí `i` | Nội dung chuỗi không trở thành SQL |
| `ps.setInt/setLong(i, value)` | Bind số nguyên | Kiểm tra phạm vi trước khi chuyển từ input |
| `ps.setBigDecimal(i, value)` | Bind số thập phân có độ chính xác tùy ý | Phù hợp cho số tiền/định lượng decimal theo schema |
| `ps.setBoolean(i, value)` | Bind boolean | Không dùng truthiness từ chuỗi `"false"` |
| `ps.setNull(i, sqlType)` | Bind SQL `NULL` | Chọn `java.sql.Types` phù hợp với cột |
| `ps.setObject(i, value, sqlType)` | Bind theo kiểu SQL được chỉ định | Hỗ trợ và cách ánh xạ phụ thuộc driver |
| `ps.executeQuery()` | Truy vấn trả về `ResultSet` | Thường dùng với `SELECT` |
| `ps.executeUpdate()` | Thực thi thay đổi, trả số hàng bị ảnh hưởng | Thường dùng với `INSERT`, `UPDATE`, `DELETE` |
| `ps.addBatch()/executeBatch()` | Thực thi nhiều bộ tham số | Kiểm soát số lượng batch và transaction |

Không bọc marker trong dấu nháy đơn. `WHERE email = '?'` là SQL so sánh với ký tự `?` ở dạng string literal, **không phải placeholder**. Dùng `WHERE email = ?` và `setString`.

## 4. Viết SELECT an toàn và kiểm tra quyền

Ví dụ repository truy xuất đơn hàng theo ID và chủ sở hữu:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

record OrderSummary(long id, long totalCents) {}

class OrderRepository {
    private final DataSource dataSource;

    OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    Optional<OrderSummary> findOwnedOrder(
            long orderId, long authenticatedUserId) throws SQLException {
        String sql =
            "SELECT id, total_cents FROM orders " +
            "WHERE id = ? AND owner_id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {

            ps.setLong(1, orderId);
            ps.setLong(2, authenticatedUserId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new OrderSummary(
                    rs.getLong("id"),
                    rs.getLong("total_cents")
                ));
            }
        }
    }
}
```

Phương thức này chỉ nhận ID đã được chuyển sang `long` an toàn và danh tính đã xác thực. Nó bind cả hai giá trị, đồng thời thêm điều kiện `owner_id = ?` để tránh người dùng đọc đơn hàng của người khác bằng cách đoán ID. Trong hệ thống phức tạp, phân quyền có thể nằm ở policy/service hoặc row-level security; điểm cốt lõi là phải kiểm tra quyền trên **chính tài nguyên đang yêu cầu**.

**PreparedStatement phòng SQL injection; điều kiện quyền phòng truy cập trái phép.** Hai lớp này độc lập và đều cần thiết. Việc query trả về `Optional.empty()` cũng giúp không lộ sự tồn tại của đơn hàng không thuộc phạm vi người gọi, nếu hợp đồng API chọn cách trả về `404`.

## 5. INSERT, UPDATE, DELETE và transaction

Các thao tác ghi dữ liệu cũng cần tham số hóa, kiểm tra quyền và xử lý trạng thái nghiệp vụ:

```java
String sql =
    "UPDATE orders SET delivery_note = ? " +
    "WHERE id = ? AND owner_id = ? AND status = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, validatedNote);
    ps.setLong(2, orderId);
    ps.setLong(3, authenticatedUserId);
    ps.setString(4, "PENDING");

    int changed = ps.executeUpdate();
    if (changed != 1) {
        // Không có đơn hàng hợp lệ/quyền hợp lệ, hoặc trạng thái đã đổi.
        // Xử lý theo hợp đồng nghiệp vụ.
    }
}
```

Ví dụ `INSERT` với kiểu dữ liệu ràng buộc rõ ràng:

```java
String insertSql =
    "INSERT INTO feedback (order_id, author_id, message) VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(insertSql)) {
    ps.setLong(1, validatedOrderId);
    ps.setLong(2, authenticatedUserId);
    ps.setString(3, validatedMessage);
    ps.executeUpdate();
}
```

Trong hệ thống thật, thao tác tạo feedback còn phải xác minh user có quyền ghi nhận đánh giá cho đơn hàng, tránh tạo trùng nếu nghiệp vụ yêu cầu, và giới hạn độ dài nội dung.

Với giao dịch gồm nhiều bước phụ thuộc nhau, dùng `Connection.setAutoCommit(false)`, `commit()` và `rollback()` phù hợp. Transaction không thay thế parameterization; nó giữ **tính nhất quán của nhiều thay đổi**. Khi cập nhật và xóa, kiểm tra số hàng bị ảnh hưởng, áp dụng kiểm soát cạnh tranh và chính sách quyền để không vô tình sửa các hàng ngoài dự kiến.

## 6. Phần nào KHÔNG được thay bằng placeholder?

Placeholder đại diện cho **giá trị biểu thức**, không thay thế tùy ý cấu trúc của SQL. Câu lệnh như `ORDER BY ?` không có nghĩa dấu `?` sẽ trở thành tên cột do client chọn; trong một số database nó đơn giản là giá trị hằng dùng để sắp xếp hoặc bị từ chối.

Các thành phần sau cần cách xử lý khác:

| Thành phần động | Vì sao không bind như value? | Cách xử lý |
| --- | --- | --- |
| Tên bảng, tên cột, schema | Là identifier thuộc cú pháp | Ánh xạ từ enum/allowlist server, có thể dùng API quote identifier đúng dialect |
| `ASC`, `DESC`, `NULLS FIRST` | Là từ khóa điều khiển thứ tự | Chọn một trong các biểu thức hằng |
| Toán tử SQL | `=`, `<`, `>` là cú pháp | Dùng enum phép so sánh được phép, code chọn operator |
| Biểu thức `ORDER BY` hoàn chỉnh | Có thể chứa nhiều cú pháp | Bảng ánh xạ khóa nghiệp vụ sang biểu thức tin cậy |
| Danh sách nhiều phần tử `IN` | Một dấu `?` thường đại diện một giá trị | Tạo đúng số marker `?` từ **số lượng đã kiểm tra**, bind từng phần tử |
| Tên procedure/function động | Chọn đối tượng thực thi | Chỉ cho phép những chức năng cố định được nghiệp vụ phê duyệt |

### Sắp xếp theo allowlist

Ứng dụng chỉ cho phép `newest`, `oldest` và `total`:

```java
String orderBy = switch (sortKey) {
    case "newest" -> "created_at DESC";
    case "oldest" -> "created_at ASC";
    case "total"  -> "total_cents DESC";
    default -> throw new IllegalArgumentException("sort không hợp lệ");
};

String sql =
    "SELECT id, total_cents FROM orders WHERE owner_id = ? " +
    "ORDER BY " + orderBy + " LIMIT ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authenticatedUserId);
    ps.setInt(2, pageSize);
    // executeQuery() ...
}
```

Đoạn nối chuỗi trong `ORDER BY` là chấp nhận được ở đây vì biến `orderBy` **chỉ lấy một trong ba hằng số của chương trình**, không lấy một đoạn SQL do client cung cấp. Ví dụ dùng Java 17+ với switch expression.

### Tên bảng động

Nếu ứng dụng có nhiều bảng báo cáo, đừng ghép `req.getParameter("table")` vào SQL. Hãy chuyển lựa chọn như `sales` hoặc `inventory` thành **một tên bảng cố định** hoặc chọn các truy vấn hoàn chỉnh được định nghĩa sẵn. Quote identifier có ích khi xây dựng SQL, nhưng **không** phải cơ chế phân quyền cho phép đọc mọi bảng mà caller chọn.

## 7. Danh sách IN an toàn

Nếu số lượng ID thay đổi theo request, không thể bind toàn bộ chuỗi `"1,2,3"` vào một marker rồi mong database xem đó là ba ID. Với JDBC dạng chuẩn, hãy tạo số dấu `?` từ **số phần tử** đã kiểm tra, sau đó bind từng ID:

```java
import java.util.Collections;
import java.util.List;

List<Long> ids = validatedOrderIds; // Đã kiểm tra từng ID và số lượng.
if (ids.isEmpty()) {
    return List.of(); // Hợp đồng: danh sách trống => không có kết quả.
}
if (ids.size() > 100) {
    throw new IllegalArgumentException("Quá nhiều ID");
}

String placeholders = String.join(
    ", ", Collections.nCopies(ids.size(), "?")
);
String sql =
    "SELECT id FROM orders WHERE owner_id = ? " +
    "AND id IN (" + placeholders + ")";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authenticatedUserId);
    for (int i = 0; i < ids.size(); i++) {
        ps.setLong(i + 2, ids.get(i));
    }
    try (ResultSet rs = ps.executeQuery()) {
        // Đọc kết quả.
    }
}
```

Chuỗi nối vào SQL chỉ gồm `?` và `,` do **code tự sinh**, hoàn toàn không chứa các ID do client cung cấp. Mỗi ID được truyền bằng `setLong`.

Một số database/driver có API bind array hoặc table-valued parameter; có thể dùng nếu được hỗ trợ. Cần đọc tài liệu theo database và driver để biết kiểu array và cú pháp cụ thể. Luôn đặt giới hạn số phần tử, tránh query quá lớn hoặc vượt giới hạn tham số của database.

## 8. LIKE: parameterization an toàn cú pháp, nhưng wildcard vẫn có ý nghĩa

Ví dụ tìm tên sản phẩm:

```java
String sql =
    "SELECT id, name FROM products WHERE name LIKE ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "%" + searchTerm + "%");
    // executeQuery() ...
}
```

Câu lệnh đã **chống SQL injection** vì `searchTerm` được bind. Tuy nhiên, trong `LIKE`, ký tự `%` và `_` là **wildcard**. Nếu người dùng nhập `%` và nghiệp vụ yêu cầu tìm dấu phần trăm nguyên văn, truy vấn phía trên sẽ tìm rộng hơn dự kiến. Đây là vấn đề **ngữ nghĩa tìm kiếm**, không phải SQL injection.

Một cách xử lý theo SQL hỗ trợ `ESCAPE`:

```java
static String escapeLike(String value) {
    return value.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
}

String sql =
    "SELECT id, name FROM products WHERE name LIKE ? ESCAPE '!'";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "%" + escapeLike(searchTerm) + "%");
    // executeQuery() ...
}
```

Ở đây `!` được dùng làm ký tự escape cho mẫu `LIKE`; cú pháp và hỗ trợ cụ thể cần xác minh theo database/driver. Biện pháp **bảo vệ cú pháp** vẫn là `PreparedStatement`; `escapeLike` chỉ đảm bảo wildcard được diễn giải đúng yêu cầu nghiệp vụ.

## 9. NULL, kiểu dữ liệu và ranh giới parse

Giá trị bind phải có kiểu tương ứng với cột và quy tắc nghiệp vụ:

```java
import java.sql.Types;

String sql =
    "INSERT INTO customers (name, middle_name) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, validatedName);
    if (validatedMiddleName == null) {
        ps.setNull(2, Types.VARCHAR);
    } else {
        ps.setString(2, validatedMiddleName);
    }
    ps.executeUpdate();
}
```

Đối với mệnh đề lọc, **`column = NULL` không tương đương `column IS NULL`** trong SQL. Nếu nghiệp vụ muốn lọc giá trị rỗng, cần chọn cấu trúc `IS NULL` bằng code hoặc viết điều kiện có ngữ nghĩa rõ, thay vì bind `null` vào `column = ?` rồi kỳ vọng nó hoạt động như phép so sánh thông thường.

Trước khi gọi `setInt`, `setLong`, `setBigDecimal` hay `setString`, cần xử lý input:

- JSON `number` không tự bảo đảm là số nguyên đúng phạm vi; parse và kiểm tra trước khi chuyển kiểu Java.
- Query/header thường được đọc như chuỗi; chuyển số/boolean theo quy tắc đã công bố, không dựa vào ép kiểu mơ hồ.
- Giới hạn độ dài, kích thước danh sách, độ chính xác thập phân và dữ liệu bất thường để giảm rủi ro lạm dụng tài nguyên.
- Đối với timestamp và date, dùng kiểu thời gian rõ ràng (`LocalDate`, `LocalDateTime`, `OffsetDateTime`) và API driver tương ứng; kiểm tra múi giờ theo hợp đồng.
- Đối với quyền truy cập, lấy `userId`, `role` và `tenantId` từ nguồn đã xác thực hoặc kiểm tra quyền của người gọi trước khi bind.

**PreparedStatement không thay thế input validation.** Nó giữ câu SQL an toàn về cú pháp, còn validation và nghiệp vụ bảo đảm dữ liệu được phép chấp nhận.

## 10. Tránh các anti-pattern tạo cảm giác an toàn giả

### 10.1. Ghép SQL trước rồi mới prepare

```java
// VẪN KHÔNG AN TOÀN:
String sql =
    "SELECT id FROM users WHERE email = '" + email + "'";
PreparedStatement ps = connection.prepareStatement(sql);
```

Đối tượng được tạo có tên `PreparedStatement`, nhưng dữ liệu đã trở thành SQL trước lúc tạo nó. Không có marker `?` nào để driver bind giá trị.

### 10.2. Tự thay thế marker bằng chuỗi

```java
// KHÔNG LÀ PARAMETERIZATION:
String sqlTemplate = "SELECT id FROM users WHERE email = ?";
String sql = sqlTemplate.replace("?", "'" + email + "'");
```

Việc thay thế thủ công không tương đương việc gọi `ps.setString(1, email)`. Không tự xây cơ chế escape dấu nháy và placeholder bằng regex/string replacement; nó dễ sai với encoding, kiểu dữ liệu, ký tự đặc biệt và dialect SQL.

### 10.3. Dùng raw SQL trong ORM

```java
// Ví dụ ý tưởng không an toàn: ORM không tự biết phần nào là dữ liệu.
String jpql =
    "SELECT u FROM User u WHERE u.email = '" + email + "'";
entityManager.createQuery(jpql);
```

Với JPQL và nhiều ORM, dùng tham số có tên:

```java
List<User> users = entityManager.createQuery(
    "SELECT u FROM User u WHERE u.email = :email", User.class
).setParameter("email", email).getResultList();
```

Các API `nativeQuery`, `raw`, `literal` hoặc đoạn SQL động của query builder cần được audit riêng. Dùng ORM không tự giải quyết việc đặt tên bảng, cột hoặc phép sắp xếp từ đầu vào.

### 10.4. Stored procedure và SQL động bên trong

Gọi stored procedure bằng `CallableStatement` có tham số thường là cách truyền dữ liệu an toàn tới procedure. Tuy nhiên, nếu **bên trong procedure** nối các tham số vào chuỗi và thực thi SQL động, lỗ hổng injection vẫn tồn tại ở tầng database. Khi cần SQL động trong procedure, phải sử dụng cơ chế bind/parameterization mà hệ quản trị hỗ trợ và danh sách identifier được phép.

### 10.5. Second-order SQL injection

Dữ liệu được lưu bằng `PreparedStatement` vẫn là dữ liệu không tin cậy ở thời điểm sử dụng sau này. Chẳng hạn một tên báo cáo từ client được lưu an toàn trong database, nhưng ngày hôm sau service lấy tên đó ra và nối vào SQL động. Injection có thể xuất hiện ở **lần sử dụng thứ hai**, dù thao tác lưu ban đầu đã tham số hóa.

Không đánh giá an toàn chỉ theo nguồn “đã đọc từ database”. Hãy kiểm tra mọi điểm dữ liệu đi vào cú pháp SQL, kể cả job nền, báo cáo, log và hệ thống import.

## 11. Transaction, batch và hiệu năng

`PreparedStatement` còn hỗ trợ `addBatch()` để gửi nhiều bộ tham số:

```java
String sql =
    "INSERT INTO audit_events (actor_id, action) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (AuditEvent event : validatedEvents) {
        ps.setLong(1, event.actorId());
        ps.setString(2, event.action());
        ps.addBatch();
    }
    ps.executeBatch();
}
```

Với batch, cần giới hạn số lượng và kích thước, xử lý lỗi từng thao tác theo hợp đồng và dùng transaction khi các bản ghi phải được ghi nhất quán. Giá trị vẫn phải được bind cho **từng bộ tham số**; không ghép nhiều bộ `VALUES` trực tiếp từ chuỗi client.

Về hiệu năng, một hệ thống có thể hưởng lợi từ tái sử dụng SQL template, giảm parse/plan hoặc giảm lưu lượng nhờ hỗ trợ của driver và database. Nhưng một truy vấn có thể chậm do thiếu index, chọn kế hoạch thực thi không phù hợp hoặc danh sách tham số quá dài. Đừng bỏ tham số hóa để tối ưu khi chưa đo đạc; nếu cần tối ưu, hãy dùng công cụ đo hiệu năng và cơ chế database được hỗ trợ.

Không ghi trực tiếp toàn bộ `PreparedStatement` cùng giá trị nhạy cảm vào log. Các driver có thể hiển thị giá trị bind trong debug output; cần che mật khẩu, token, số thẻ và thông tin cá nhân. Khi xử lý lỗi SQL, trả lỗi API nhất quán, tránh lộ truy vấn, stack trace và thông tin nội bộ cho client.

## 12. Kết hợp PreparedStatement với defense in depth

```mermaid
flowchart LR
    A["HTTP body / query / header"] --> B["Parser & schema validation"]
    B --> C["Authenticated principal"]
    C --> D["Authorization & business rules"]
    D --> E["PreparedStatement + bind values"]
    E --> F["DB với quyền tối thiểu"]
    F --> G["Output encoding và phản hồi"]
```

Một luồng có trách nhiệm nên:

1. **Parse input theo hợp đồng:** kiểm tra kiểu, độ dài, số lượng và giá trị hợp lệ; tránh giải mã lặp làm bộ kiểm tra và nơi dùng hiểu khác nhau.
2. **Xác thực và phân quyền:** xác minh session/token; kiểm tra quyền ở mức hàng, tenant, đối tượng và hành động.
3. **Chỉ đưa value vào marker:** mọi cấu trúc không bind được phải được chọn từ code server, không ghép thẳng từ request.
4. **Giới hạn tài khoản database:** chỉ cấp `SELECT`, `INSERT`, `UPDATE`, `DELETE` theo chức năng cần thiết; tránh ứng dụng dùng tài khoản quản trị DB.
5. **Kiểm soát tài nguyên:** rate limit, timeout, paging, giới hạn số phần tử và kích thước truy vấn/batch.
6. **Bảo vệ đầu ra:** dữ liệu truy xuất bằng SQL an toàn vẫn có thể gây XSS khi hiển thị HTML. Render text hoặc output encoding theo ngữ cảnh.
7. **Ghi log phù hợp:** lưu kết quả xử lý, mã lỗi và correlation ID có cấu trúc; che dữ liệu bí mật.

SQL injection chỉ là một loại injection. `PreparedStatement` **không** bảo vệ trực tiếp shell command, LDAP, XPath, HTML, template hay prompt AI. Những sink này cần API và kỹ thuật phòng vệ riêng như tham số hóa biểu thức, DOM text/output encoding, giới hạn quyền công cụ và tách dữ liệu khỏi chỉ dẫn.

## 13. Kiểm thử PreparedStatement và khả năng truy cập dữ liệu

Kiểm thử nên chạy trên môi trường được phép, dùng dữ liệu mẫu và tài khoản có quyền thử nghiệm. Gửi request trực tiếp đến API để xác nhận cả **cú pháp truy vấn** lẫn **quyền nghiệp vụ**.

| Trường hợp | Input minh họa | Kết quả cần chứng minh |
| --- | --- | --- |
| Email thông thường | `person@example.test` | Query trả kết quả đúng với email |
| Dấu nháy trong chuỗi | `O'Brien@example.test` | Truy vấn không lỗi cú pháp; dấu nháy là dữ liệu |
| SQL injection điển hình | `' OR '1'='1` | Không mở rộng kết quả; dữ liệu được bind như value |
| SQL comment/metacharacter | Chuỗi có `--`, `;` | Không biến thành comment hoặc lệnh SQL khác |
| Chuỗi rỗng/null | `""`, `null` | Hoạt động theo hợp đồng kiểu và SQL NULL; không tự đổi predicate |
| Sắp xếp không hợp lệ | `sort=created_at DESC; ...` | Không trở thành SQL text; từ chối ngoài allowlist |
| Danh sách ID rỗng | `ids=[]` | Không dựng `IN ()` sai; trả tập rỗng theo hợp đồng |
| Nhiều ID | `ids=[1,2,3]` | Mỗi phần tử vào một marker; giới hạn số lượng hoạt động |
| Wildcard tìm kiếm | `search=%` hoặc `_` | Kết quả theo chính sách tìm literal/wildcard; không SQL injection |
| ID hợp lệ nhưng sai chủ | ID đơn hàng thuộc tài khoản khác | Không xem/sửa được bản ghi dù query tham số hóa |
| Tenant tự khai | Thay `tenantId`/header do client gửi | Không làm thay đổi phạm vi dữ liệu được phép |
| Đường ORM raw | Đầu vào được dùng ở query native/JPQL | Mọi value vẫn bind, không ghép vào raw SQL |
| Dữ liệu đã lưu rồi dùng lại | Tên báo cáo lưu trước đó chứa ký tự SQL | Job nền dùng lại vẫn tham số hóa; không second-order injection |

### Kiểm thử tích hợp thay vì chỉ tìm chuỗi SQL lỗi

Một ca kiểm thử chỉ kiểm tra HTTP `200` hoặc `400` là chưa đủ. Cần xác nhận tập bản ghi trả về, số hàng thay đổi, trạng thái giao dịch và quyền truy cập đúng như dự kiến. Nếu có thể, kiểm tra log truy vấn hoặc mock driver ở mức integration để chứng minh SQL template giữ nguyên và giá trị được chuyển qua danh sách tham số.

Ví dụ khi review đoạn code:

```java
// Đúng: một SQL template cố định và một giá trị bind.
String sql = "SELECT id FROM products WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, inputName);
    // ...
}
```

Việc kiểm thử nên tìm thêm nơi input được nối vào `Statement.executeQuery(sql)`, `Connection.prepareStatement(dynamicSql)`, `ORDER BY`, `IN`, query ORM raw hoặc SQL động bên trong stored procedure. Một truy vấn được bind an toàn nhưng bỏ qua phân quyền vẫn là lỗi bảo mật cần xử lý.

## 14. Bài tập tình huống

Một API tìm hóa đơn nhận `customerId`, `status`, `sort` và `minAmount` từ request. Mã hiện tại như sau:

```java
String sql =
    "SELECT id, total_cents FROM invoices WHERE customer_id = " +
    request.getParameter("customerId") +
    " AND status = '" + request.getParameter("status") + "'" +
    " ORDER BY " + request.getParameter("sort");

PreparedStatement ps = connection.prepareStatement(sql);
ResultSet rs = ps.executeQuery();
```

**Câu hỏi:** Tại sao vẫn có SQL injection dù code tạo `PreparedStatement`? Hãy đề xuất cách sửa và mô tả ít nhất hai kiểm soát bổ sung ngoài parameterization.

**Gợi ý đáp án:**

1. Code đã ghép cả `customerId`, `status` và `sort` thành SQL trước khi `prepareStatement`; JDBC không có marker để bind các giá trị, nên việc tạo đối tượng `PreparedStatement` không đủ.
2. Xác định `customerId` từ tài khoản đã xác thực hoặc kiểm tra người gọi có quyền đối với customer được yêu cầu. Kiểm tra `minAmount` là số hợp lệ, phạm vi phù hợp; `status` thuộc enum do nghiệp vụ hỗ trợ.
3. Viết truy vấn `WHERE customer_id = ? AND status = ? AND total_cents >= ?`; bind bằng `setLong`, `setString`, `setLong` theo đúng vị trí.
4. Chỉ cho phép `sort=newest|oldest|amount` rồi ánh xạ thành biểu thức `ORDER BY` cố định. Không đưa `sort` từ request trực tiếp vào câu SQL.
5. Giới hạn trang kết quả bằng `LIMIT` và phân trang phù hợp, áp dụng rate limit, account DB quyền tối thiểu và xử lý lỗi không lộ SQL.
6. Kiểm thử chuỗi chứa dấu nháy, toán tử SQL, sort ngoài danh sách và một `customerId` thuộc người khác; xác nhận dữ liệu được trả về theo đúng quyền.

Một phiên bản truy vấn cốt lõi:

```java
String orderBy = switch (validatedSort) {
    case "newest" -> "created_at DESC";
    case "oldest" -> "created_at ASC";
    case "amount" -> "total_cents DESC";
    default -> throw new IllegalArgumentException("Invalid sort");
};

String sql =
    "SELECT id, total_cents FROM invoices " +
    "WHERE customer_id = ? AND status = ? AND total_cents >= ? " +
    "ORDER BY " + orderBy + " LIMIT ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, authorizedCustomerId);
    ps.setString(2, validatedStatus);
    ps.setLong(3, validatedMinimumCents);
    ps.setInt(4, validatedPageSize);
    try (ResultSet rs = ps.executeQuery()) {
        // Xử lý kết quả đã qua điều kiện quyền.
    }
}
```

Ví dụ dùng cú pháp `LIMIT ?` trong hệ quản trị hỗ trợ bind limit, chẳng hạn PostgreSQL; cần điều chỉnh theo SQL dialect và driver của hệ thống thực tế.

## Ghi nhớ

**PreparedStatement là biện pháp phòng chống SQL injection bằng cách tách cấu trúc SQL khỏi giá trị đầu vào.** Tạo SQL template với marker, bind dữ liệu bằng `setString`, `setLong` và các phương thức tương ứng; không ghép input thành câu lệnh trước khi prepare. Với tên cột, tên bảng, toán tử hay `ORDER BY`, dùng allowlist và biểu thức cố định của server. Với `LIKE`, `IN`, `NULL` và truy vấn động, hiểu rõ ngữ nghĩa của mỗi tham số. Bảo vệ đầy đủ còn cần validation, phân quyền, tài khoản database quyền tối thiểu, kiểm soát tài nguyên, output encoding và kiểm thử hành vi thực tế.
