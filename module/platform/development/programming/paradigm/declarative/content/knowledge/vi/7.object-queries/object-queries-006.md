# Tham số hóa giá trị thay vì ghép chuỗi điều kiện

Khi ứng dụng truy vấn cơ sở dữ liệu theo dữ liệu người dùng nhập, ta thường cần thay đổi giá trị tìm kiếm theo từng lần gọi. Một cách dễ viết nhưng nguy hiểm là ghép trực tiếp giá trị vào chuỗi SQL. Cách đúng là giữ cấu trúc câu truy vấn cố định và truyền giá trị qua **tham số truy vấn** (*query parameters* hoặc *bind parameters*).

Tham số hóa giúp tách hai loại thông tin: câu SQL mô tả phép truy vấn cần thực hiện, còn giá trị tham số cung cấp dữ liệu cụ thể cho lần thực thi. Cơ sở dữ liệu hoặc driver xử lý giá trị theo kiểu dữ liệu của nó, không diễn giải nội dung giá trị như một phần cú pháp SQL. Điều này hỗ trợ an toàn, tính đúng đắn, khả năng tái sử dụng câu truy vấn và đôi khi cả hiệu năng.

## 1. Vì sao không nên ghép giá trị vào SQL?

Giả sử ứng dụng cần tìm tài khoản theo email. Cách ghép chuỗi có thể trông như sau:

```java
String sql = "SELECT account_id, email FROM accounts "
    + "WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);
```

Đoạn mã đặt dữ liệu đầu vào trực tiếp vào cú pháp SQL. Nếu giá trị chứa dấu nháy đơn, ký tự đặc biệt hoặc một đoạn cú pháp SQL, câu truy vấn được tạo có thể thay đổi ý nghĩa hoặc lỗi cú pháp. Trường hợp nguy hiểm hơn là dữ liệu không tin cậy có thể làm thay đổi điều kiện truy vấn, truy cập bản ghi ngoài phạm vi hoặc thực hiện thao tác mà ứng dụng không dự định.

Đây là nguồn phổ biến của **SQL injection**. Vấn đề không nằm ở việc chuỗi đầu vào “xấu” hay “tốt”; vấn đề là ứng dụng đã trộn dữ liệu với ngôn ngữ điều khiển truy vấn. Một tên người dùng hợp lệ cũng có thể chứa ký tự làm hỏng câu SQL nếu được nối trực tiếp.

Ngoài rủi ro bảo mật, ghép chuỗi còn khiến việc xử lý dấu nháy, ngày giờ, số thập phân và giá trị `NULL` dễ sai. Hai truy vấn chỉ khác giá trị nhưng được tạo thành hai chuỗi khác nhau cũng có thể làm giảm cơ hội tái sử dụng kế hoạch truy vấn của hệ quản trị.

## 2. Tham số hóa tách cú pháp khỏi dữ liệu

Với JDBC, dùng `PreparedStatement` và dấu `?` làm vị trí tham số:

```java
String sql = """
    SELECT account_id, email
    FROM accounts
    WHERE email = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            long accountId = result.getLong("account_id");
            String accountEmail = result.getString("email");
            // Xử lý bản ghi đã tìm thấy
        }
    }
}
```

Ở đây:

- Chuỗi SQL xác định cấu trúc truy vấn: lấy cột nào, từ bảng nào và so sánh thuộc tính nào.
- Dấu `?` là vị trí nhận một giá trị tham số.
- `setString(1, email)` truyền giá trị cho tham số thứ nhất theo kiểu chuỗi.
- Driver truyền giá trị riêng với câu lệnh để cơ sở dữ liệu xử lý như dữ liệu, không phải cú pháp SQL.

Thứ tự đánh số tham số JDBC bắt đầu từ 1. Nếu câu truy vấn có nhiều dấu `?`, cần gán đúng thứ tự:

```java
String sql = """
    SELECT order_id, total
    FROM orders
    WHERE customer_id = ?
      AND status = ?
      AND total >= ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, customerId);
    statement.setString(2, "PAID");
    statement.setBigDecimal(3, minimumTotal);
}
```

Việc gán kiểu dữ liệu rõ ràng giúp driver truyền giá trị phù hợp với cột và biểu thức. Câu truy vấn vẫn giữ nguyên cấu trúc khi `customerId`, trạng thái hoặc ngưỡng tiền thay đổi.

## 3. Prepared statement hoạt động như thế nào?

Ở mức khái quát, quá trình thực thi một câu truy vấn có tham số thường gồm các bước:

```mermaid
flowchart TD
    A[SQL template và placeholder] --> B[Driver gửi câu lệnh cùng cấu trúc]
    B --> C[Database phân tích và kiểm tra]
    C --> D[Bind các giá trị tham số]
    D --> E[Chọn hoặc dùng kế hoạch thực thi]
    E --> F[Thực thi với dữ liệu đã bind]
    F --> G[Trả kết quả]
```

Các chi tiết giao thức và thứ tự nội bộ phụ thuộc driver, cơ sở dữ liệu và chế độ chuẩn bị câu lệnh. Một số driver chuẩn bị câu lệnh phía máy chủ; một số có thể mô phỏng prepared statement ở phía client hoặc trì hoãn việc chuẩn bị. Vì vậy, không nên giả định mọi lần gọi `prepareStatement` đều tạo một kế hoạch máy chủ được lưu lâu dài.

Điều quan trọng đối với lập trình viên là hợp đồng tách biệt câu lệnh và giá trị. Driver biết đâu là placeholder và truyền giá trị theo giao thức phù hợp. Nếu ứng dụng tự nối dữ liệu vào chuỗi SQL trước khi gọi `prepareStatement`, việc dùng API này không còn bảo vệ được phần đã ghép.

## 4. Tham số chỉ thay thế giá trị, không thay thế cấu trúc SQL

Placeholder thông thường đại diện cho một **giá trị** trong biểu thức. Nó không thể thay thế tên bảng, tên cột, từ khóa, toán tử hay hướng sắp xếp.

Ví dụ sau không hoạt động theo ý định:

```sql
SELECT *
FROM ?
WHERE customer_id = ?;
```

Tham số đầu tiên không thể được bind thành tên bảng. SQL cần biết cấu trúc quan hệ trong giai đoạn phân tích câu lệnh; giá trị bind được xử lý ở vị trí dữ liệu.

Tương tự, không thể dùng một placeholder để thay tên cột hoặc toán tử:

```sql
SELECT *
FROM orders
ORDER BY ?;
```

Trong nhiều hệ quản trị, câu lệnh trên sắp xếp theo một giá trị hằng được bind cho mọi hàng, chứ không chọn cột theo tên truyền vào. Cần xây dựng phần cấu trúc động theo một tập lựa chọn đã được kiểm soát.

### 4.1. Chọn cột sắp xếp bằng allowlist

Nếu người dùng được chọn sắp xếp theo ngày tạo hoặc tổng tiền, hãy ánh xạ lựa chọn sang một trong những tên cột cố định:

```java
String orderColumn = switch (sortField) {
    case "created" -> "created_at";
    case "total" -> "total_amount";
    default -> "created_at";
};

String direction = descending ? "DESC" : "ASC";

String sql = "SELECT order_id, total_amount, created_at "
    + "FROM orders "
    + "WHERE customer_id = ? "
    + "ORDER BY " + orderColumn + " " + direction;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, customerId);
    // Thực thi và đọc kết quả
}
```

`sortField` không được nối trực tiếp vào SQL. Ứng dụng chỉ chọn từ các tên cột được định nghĩa sẵn. Hướng sắp xếp cũng được chọn từ hai hằng `ASC` hoặc `DESC`.

Đây là **allowlist**: chỉ những lựa chọn đã được cho phép mới có thể trở thành cấu trúc truy vấn. Với phần cấu trúc động khác như tên bảng, tên schema, toán tử hoặc tên hàm, hãy áp dụng nguyên tắc tương tự. Nếu có thể, thiết kế truy vấn cố định hoặc dùng API query builder có kiểm soát.

### 4.2. Tránh dùng dữ liệu đầu vào làm fragment SQL

Không nên cho phép caller truyền một chuỗi tùy ý như `"created_at DESC; ..."` rồi nối vào câu truy vấn. Việc kiểm tra bằng regex đơn giản thường khó bao quát hết cú pháp của từng hệ quản trị. Một tập enum hoặc ánh xạ từ lựa chọn nghiệp vụ sang fragment cố định dễ kiểm soát hơn.

Nếu cần xây dựng truy vấn động với nhiều điều kiện tùy chọn, hãy tạo các mảnh cú pháp từ danh sách điều kiện đã định nghĩa trong mã, đồng thời bind riêng tất cả giá trị tương ứng. Không lấy cả đoạn `WHERE`, `ORDER BY` hoặc `JOIN` do người dùng cung cấp rồi ghép trực tiếp.

## 5. Tham số hóa nhiều điều kiện tùy chọn

Giả sử màn hình tìm đơn hàng cho phép lọc theo khách hàng, trạng thái và khoảng thời gian. Không nên tạo câu truy vấn bằng cách nối giá trị vào điều kiện. Có thể tạo cấu trúc điều kiện từ các lựa chọn hợp lệ và giữ một danh sách giá trị bind:

```java
StringBuilder sql = new StringBuilder("""
    SELECT order_id, customer_id, status, created_at
    FROM orders
    WHERE 1 = 1
    """);

List<Object> parameters = new ArrayList<>();

if (customerId != null) {
    sql.append(" AND customer_id = ?");
    parameters.add(customerId);
}

if (status != null) {
    sql.append(" AND status = ?");
    parameters.add(status);
}

if (fromDate != null) {
    sql.append(" AND created_at >= ?");
    parameters.add(fromDate);
}

if (toDate != null) {
    sql.append(" AND created_at < ?");
    parameters.add(toDate);
}

try (PreparedStatement statement = connection.prepareStatement(sql.toString())) {
    for (int i = 0; i < parameters.size(); i++) {
        statement.setObject(i + 1, parameters.get(i));
    }
    // Thực thi và đọc kết quả
}
```

Ở ví dụ này, mã chỉ nối các fragment SQL cố định do chương trình sở hữu. Các giá trị như mã khách hàng, trạng thái và ngày giờ được bind riêng. Trong mã sản xuất, có thể dùng các hàm bind có kiểu rõ ràng thay vì `setObject` tổng quát, và cần bảo đảm kiểu của từng phần tử tương ứng với placeholder.

Một lựa chọn khác là giữ một câu truy vấn cố định với điều kiện tùy chọn:

```sql
SELECT order_id, customer_id, status, created_at
FROM orders
WHERE (:customer_id IS NULL OR customer_id = :customer_id)
  AND (:status IS NULL OR status = :status);
```

Ví dụ này dùng cú pháp named parameter giả định của một số framework; SQL thuần JDBC không hỗ trợ trực tiếp cú pháp `:name` theo cách portable. Cách viết điều kiện tùy chọn có thể làm optimizer khó ước tính hoặc tận dụng chỉ mục trong một số hệ thống. Khi số tổ hợp điều kiện ít và quan trọng về hiệu năng, tạo một số mẫu truy vấn cố định có thể tốt hơn.

## 6. IN và danh sách tham số

Một placeholder đại diện cho một giá trị, không tự mở rộng thành danh sách nhiều giá trị. Ví dụ:

```sql
SELECT order_id, status
FROM orders
WHERE status IN (?);
```

Nếu bind chuỗi `"PAID,PENDING"` vào dấu `?`, cơ sở dữ liệu xem đó là một giá trị chuỗi duy nhất, không phải hai phần tử của danh sách.

Với JDBC, có thể tạo đúng số placeholder từ số phần tử, nhưng từng giá trị vẫn phải được bind riêng:

```java
List<String> statuses = List.of("PAID", "PENDING");

String placeholders = String.join(
    ", ", Collections.nCopies(statuses.size(), "?")
);

String sql = "SELECT order_id, status FROM orders "
    + "WHERE status IN (" + placeholders + ")";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (int i = 0; i < statuses.size(); i++) {
        statement.setString(i + 1, statuses.get(i));
    }
}
```

Phần được tạo động chỉ là số lượng dấu `?`, không phải nội dung giá trị. Với danh sách rỗng, không nên tạo `IN ()` vì cú pháp có thể không hợp lệ hoặc khác nhau giữa các hệ quản trị. Hãy định nghĩa rõ nghiệp vụ: danh sách rỗng có nghĩa là không lọc, không trả hàng nào hay không hợp lệ; sau đó xử lý riêng trước khi tạo SQL.

Một số cơ sở dữ liệu hỗ trợ array parameter, table-valued parameter hoặc kiểu bảng tạm để truyền danh sách hiệu quả hơn. Các cách này phụ thuộc hệ quản trị và driver.

## 7. LIKE, ký tự đại diện và escaping

Tham số hóa ngăn giá trị được diễn giải thành cú pháp SQL, nhưng không tự loại bỏ ý nghĩa đặc biệt của ký tự wildcard trong `LIKE`. Trong SQL:

- `%` khớp với không hoặc nhiều ký tự.
- `_` khớp với một ký tự.

Ví dụ tìm email bắt đầu bằng một tiền tố:

```java
String sql = "SELECT account_id, email "
    + "FROM accounts WHERE email LIKE ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, prefix + "%");
}
```

Nếu `prefix` có chứa `%` hoặc `_`, các ký tự đó vẫn là wildcard theo ngữ nghĩa `LIKE`. Nếu yêu cầu là tìm chuỗi literal đúng như người dùng nhập, cần escape ký tự wildcard và khai báo ký tự escape:

```sql
SELECT account_id, email
FROM accounts
WHERE email LIKE ? ESCAPE '!';
```

Trước khi bind, thay `!` thành `!!`, `%` thành `!%` và `_` thành `!_`, theo đúng thứ tự xử lý để tránh escape hai lần. Ký tự escape có thể chọn khác nếu ứng dụng quy định rõ. Quy tắc chi tiết cần tương thích với dialect SQL đang sử dụng.

Phân biệt hai yêu cầu: “tìm chuỗi có chứa mẫu do người dùng nhập” và “tìm chính xác các ký tự người dùng nhập”. Cả hai đều có thể dùng bind parameter, nhưng cách tạo pattern khác nhau.

## 8. NULL và tham số truy vấn

Trong SQL, `NULL` biểu diễn giá trị chưa biết hoặc không áp dụng. So sánh `column = NULL` không trả về `TRUE`; kết quả là `UNKNOWN`. Vì vậy, truy vấn sau không tìm được hàng có `email` là `NULL`:

```sql
SELECT account_id
FROM accounts
WHERE email = ?;
```

Nếu bind `NULL` vào placeholder, điều kiện vẫn là phép so sánh bằng với `NULL`, không tự chuyển thành `IS NULL`. Để tìm giá trị thiếu, hãy dùng cú pháp riêng:

```sql
SELECT account_id
FROM accounts
WHERE email IS NULL;
```

Nếu ứng dụng có hai chế độ “lọc email bằng giá trị” và “tìm email chưa có”, hãy mô hình hóa chúng thành hai nhánh truy vấn rõ ràng. Không dùng `NULL` như một ký hiệu ngầm để vừa có nghĩa “bỏ qua điều kiện”, vừa có nghĩa “tìm giá trị NULL”, trừ khi hợp đồng API định nghĩa rõ và câu SQL được thiết kế tương ứng.

## 9. Named parameters trong ORM và query builder

JDBC dùng placeholder vị trí `?`. Nhiều framework cung cấp tham số có tên để mã dễ đọc hơn.

### 9.1. JPA / JPQL

Ví dụ JPQL dùng named parameter:

```java
TypedQuery<Account> query = entityManager.createQuery(
    "SELECT a FROM Account a WHERE a.email = :email",
    Account.class
);

query.setParameter("email", email);
List<Account> accounts = query.getResultList();
```

Tên `:email` liên kết với giá trị được truyền qua `setParameter`. ORM chịu trách nhiệm chuyển JPQL thành SQL phù hợp với hệ quản trị đang dùng và bind giá trị đúng cách.

Nếu cần đúng một kết quả, JPA có API `getSingleResult()` với hợp đồng riêng: có thể ném `NoResultException` khi không có kết quả và `NonUniqueResultException` khi có nhiều hơn một kết quả. Nếu chấp nhận 0..N, dùng `getResultList()`; nếu muốn 0..1, có thể dùng API hoặc lớp ứng dụng xử lý số lượng một cách tường minh.

### 9.2. Criteria API

Criteria API biểu diễn cấu trúc truy vấn bằng đối tượng thay vì ghép chuỗi:

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Account> cq = cb.createQuery(Account.class);
Root<Account> account = cq.from(Account.class);

ParameterExpression<String> emailParameter =
    cb.parameter(String.class, "email");

cq.select(account)
  .where(cb.equal(account.get("email"), emailParameter));

TypedQuery<Account> query = entityManager.createQuery(cq);
query.setParameter("email", email);
List<Account> result = query.getResultList();
```

Các API Criteria giúp tạo điều kiện có cấu trúc và bind giá trị theo kiểu. Tuy nhiên, khi lựa chọn thuộc tính động, ứng dụng vẫn phải giới hạn lựa chọn vào các thuộc tính được phép; không biến dữ liệu tùy ý thành đường dẫn thuộc tính.

### 9.3. Query builder và mapper

Các thư viện query builder hoặc mapper thường hỗ trợ tham số hóa, nhưng cách dùng cụ thể khác nhau. Cần kiểm tra xem API đang gọi là:

- Phương thức bind giá trị, chẳng hạn `eq("email", email)`.
- Phương thức chèn fragment SQL thô, chẳng hạn `raw(...)` hoặc `literal(...)`.
- Phương thức chọn identifier, bảng hoặc cột từ metadata.

Không phải mọi phương thức có tên “parameter”, “value” hoặc “expression” đều có cùng hợp đồng. Khi sử dụng fragment SQL thô, hãy xem đó là cú pháp cần được kiểm soát và review riêng.

## 10. Kiểu dữ liệu và chuyển đổi tham số

Bind parameter không chỉ là truyền một chuỗi. Hãy dùng kiểu phù hợp với cột và ý nghĩa dữ liệu:

| Kiểu dữ liệu ứng dụng | JDBC API thường dùng |
|---|---|
| Chuỗi | `setString` |
| Số nguyên | `setInt`, `setLong` |
| Số thập phân chính xác | `setBigDecimal` |
| Boolean | `setBoolean` |
| Ngày | `setDate` hoặc API ngày giờ tương ứng |
| Timestamp | `setTimestamp` hoặc kiểu thời gian được driver hỗ trợ |
| Dữ liệu nhị phân | `setBytes`, `setBinaryStream` |
| Giá trị NULL | `setNull(index, sqlType)` |

Với tiền tệ, thường nên dùng `BigDecimal` thay vì `double` để tránh sai số dấu phẩy động. Với thời gian, cần xác định rõ cột lưu ngày, thời điểm UTC hay thời điểm có múi giờ; driver và hệ quản trị có thể có cách ánh xạ kiểu khác nhau.

Khi bind `NULL`, một số driver cần biết kiểu SQL đích:

```java
statement.setNull(1, Types.VARCHAR);
```

Nếu dùng `setObject(index, null)` mà không chỉ định kiểu, khả năng suy luận có thể khác theo driver. Hãy dùng API kiểu rõ ràng khi cần tính tương thích.

## 11. Tham số hóa và kế hoạch truy vấn

Khi cấu trúc câu SQL giữ nguyên và chỉ thay giá trị bind, hệ quản trị hoặc driver có thể tái sử dụng câu lệnh đã chuẩn bị hoặc kế hoạch thực thi. Điều này có thể giảm chi phí phân tích và tối ưu lặp lại.

Tuy nhiên, không nên hiểu rằng prepared statement luôn nhanh hơn trong mọi trường hợp. Việc chuẩn bị, lưu cache, chính sách driver, hệ quản trị và đặc tính truy vấn đều ảnh hưởng. Một số hệ thống chọn kế hoạch dựa trên giá trị tham số hoặc có vấn đề nhạy với tham số (*parameter sensitivity/parameter sniffing*): cùng một câu truy vấn nhưng giá trị A khớp ít hàng còn giá trị B khớp rất nhiều hàng, khiến một kế hoạch không tối ưu cho cả hai.

Khi truy vấn chậm:

1. Xác nhận câu truy vấn và kiểu bind đúng.
2. Kiểm tra kế hoạch thực thi với các giá trị đại diện cho dữ liệu phổ biến và dữ liệu lệch.
3. Xem thống kê, chỉ mục, cardinality estimate và số hàng thực tế.
4. Kiểm tra cơ chế cache/prepare và hành vi của driver.
5. Chỉ dùng hint hoặc chiến lược đặc thù hệ quản trị khi có bằng chứng và có kế hoạch kiểm thử.

Tham số hóa trước hết là hợp đồng đúng đắn và an toàn. Tối ưu hiệu năng cần đo lường riêng.

## 12. Tham số hóa trong các thao tác ghi dữ liệu

Bind parameter cũng cần được dùng với `INSERT`, `UPDATE` và `DELETE`:

```java
String sql = """
    UPDATE accounts
    SET display_name = ?, updated_at = ?
    WHERE account_id = ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, displayName);
    statement.setTimestamp(2, Timestamp.from(updatedAt));
    statement.setLong(3, accountId);

    int changedRows = statement.executeUpdate();
}
```

Giá trị được bind riêng; cấu trúc cập nhật vẫn cố định. Số hàng bị ảnh hưởng có thể là 0, 1 hoặc nhiều tùy điều kiện `WHERE`. Ứng dụng nên kiểm tra số hàng theo hợp đồng nghiệp vụ, ví dụ yêu cầu cập nhật đúng một tài khoản.

Với thao tác nhiều bước cần tính nhất quán, tham số hóa không thay thế giao dịch. Nếu cần cập nhật tài khoản và ghi lịch sử trong cùng một đơn vị công việc, hãy dùng transaction với commit/rollback phù hợp. Câu lệnh an toàn về injection vẫn có thể cập nhật sai dữ liệu nếu điều kiện hoặc ranh giới giao dịch sai.

## 13. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| Dùng `PreparedStatement` là tự động an toàn dù vẫn nối chuỗi đầu vào | Phần nối trực tiếp vẫn có thể tạo injection; phải bind giá trị và kiểm soát fragment cấu trúc |
| Placeholder có thể thay tên bảng hoặc tên cột | Placeholder thông thường chỉ đại diện giá trị |
| Một placeholder nhận cả danh sách cho `IN` | Mỗi giá trị cần placeholder riêng hoặc cơ chế array/table parameter của hệ quản trị |
| Bind `NULL` làm `column = ?` tương đương `IS NULL` | So sánh với NULL vẫn là UNKNOWN; cần `IS NULL` |
| Bind parameter tự escape wildcard trong LIKE | `%` và `_` vẫn là wildcard theo ngữ nghĩa LIKE; cần escape nếu muốn tìm literal |
| Prepared statement luôn nhanh hơn | Có thể tái sử dụng parse/plan, nhưng hiệu năng phụ thuộc driver, database và phân bố tham số |
| ORM luôn tham số hóa mọi chuỗi | API raw fragment hoặc native SQL có thể yêu cầu kiểm soát riêng |

## 14. Kiểm thử và review truy vấn có tham số

Khi kiểm thử, không chỉ dùng giá trị đơn giản như `alice@example.com`. Hãy bao gồm:

- Chuỗi chứa dấu nháy đơn, dấu gạch chéo và ký tự Unicode.
- Chuỗi rỗng, khoảng trắng và giá trị có độ dài lớn.
- Giá trị có `%` hoặc `_` khi dùng `LIKE`.
- Giá trị `NULL` và các trường hợp không có bộ dữ liệu tương ứng.
- Số thập phân có nhiều chữ số, giá trị âm hoặc biên kiểu số.
- Ngày giờ qua ranh giới ngày, múi giờ và thời điểm daylight-saving nếu hệ thống có sử dụng.
- Danh sách `IN` rỗng, một phần tử và nhiều phần tử.
- Các lựa chọn identifier không hợp lệ khi xây dựng phần cấu trúc động.

Trong review, hãy xác minh:

1. Mọi giá trị đầu vào đều đi qua API bind parameter.
2. Không có giá trị không tin cậy được nối trực tiếp vào SQL.
3. Tên bảng, cột, toán tử và hướng sắp xếp động chỉ đến từ allowlist.
4. Placeholder được bind đủ, đúng thứ tự và đúng kiểu.
5. `NULL`, wildcard và danh sách rỗng có ngữ nghĩa rõ ràng.
6. Truy vấn dùng quyền tối thiểu và giới hạn dữ liệu phù hợp.
7. Log không ghi lộ thông tin nhạy cảm trong tham số, như mật khẩu, token hoặc dữ liệu cá nhân.
8. Truy vấn được kiểm tra trên dữ liệu đại diện và kế hoạch thực thi khi hiệu năng quan trọng.

Một bài kiểm thử tốt có thể xác nhận chuỗi chứa ký tự đặc biệt được tìm như một giá trị bình thường, không làm thay đổi cấu trúc truy vấn. Tuy nhiên, kiểm thử không thay thế việc kiểm tra code path và API thực sự dùng bind parameter.

## 15. Checklist thiết kế truy vấn có tham số

1. Cấu trúc SQL có thể giữ cố định không?
2. Những phần nào là giá trị dữ liệu và cần bind?
3. Có phần cấu trúc động như cột sắp xếp, bảng hoặc toán tử không; nếu có, allowlist ở đâu?
4. Mỗi placeholder có được gán đúng thứ tự và kiểu dữ liệu không?
5. Danh sách `IN` có thể rỗng hoặc có kích thước thay đổi không?
6. Điều kiện `NULL` và `LIKE` có được diễn đạt đúng nghiệp vụ không?
7. API JDBC, ORM hoặc query builder đang dùng có thực sự bind giá trị hay chèn raw SQL?
8. Có cần transaction cho nhiều thao tác ghi liên quan không?
9. Có kiểm tra kế hoạch truy vấn với các giá trị tham số đại diện không?
10. Log và lỗi có tránh làm lộ dữ liệu nhạy cảm không?

Tham số hóa là cách giữ ranh giới rõ ràng giữa cấu trúc truy vấn và dữ liệu đầu vào. Khi câu SQL mô tả cố định phép truy vấn còn giá trị được bind riêng theo kiểu, ứng dụng giảm nguy cơ SQL injection, tránh lỗi định dạng và làm hợp đồng truy vấn dễ kiểm tra hơn. Với cấu trúc SQL cần thay đổi, hãy chọn từ các phương án được kiểm soát; không biến dữ liệu đầu vào thành cú pháp truy vấn tùy ý.
