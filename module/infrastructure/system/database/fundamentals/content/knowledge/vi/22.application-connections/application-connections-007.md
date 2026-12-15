# JDBC, công cụ ánh xạ đối tượng và trách nhiệm của cơ sở dữ liệu

Một ứng dụng Java thường cần lưu người dùng, đơn hàng, thanh toán hoặc lịch sử hoạt động vào cơ sở dữ liệu. Ứng dụng phải mở kết nối, gửi câu lệnh SQL, truyền tham số, đọc kết quả và xử lý lỗi. Nếu có nhiều yêu cầu cùng chạy, ứng dụng còn phải quản lý transaction và giới hạn số kết nối để không làm DBMS quá tải.

**JDBC (Java Database Connectivity)** cung cấp API chuẩn để chương trình Java giao tiếp với cơ sở dữ liệu quan hệ. **ORM (Object-Relational Mapping)** như Hibernate giúp ánh xạ đối tượng trong Java sang bảng và hàng trong database. Cả hai đều giúp ứng dụng truy cập dữ liệu, nhưng chúng có vai trò khác nhau. Dù dùng JDBC thuần hay ORM, DBMS vẫn chịu trách nhiệm lưu trữ, thực thi SQL, bảo vệ tính toàn vẹn, điều phối transaction và quản lý truy cập đồng thời.

Bài thuộc chương **Kết nối ứng dụng** của **DATABASE_FUNDAMENTALS**. Người học sẽ hiểu đường đi từ ứng dụng Java tới DBMS, vai trò của JDBC driver và DataSource, cách dùng Connection/PreparedStatement/ResultSet, cách quản lý transaction và connection pool, nguyên lý ORM/JPA, các lỗi thường gặp như SQL injection và N+1 query, cùng ranh giới trách nhiệm giữa ứng dụng và database. Ví dụ dùng Java và PostgreSQL; cú pháp cấu hình hoặc chi tiết triển khai có thể khác theo driver, framework và DBMS.

Các đoạn Java dùng cú pháp Java 17 trở lên (gồm text block và switch expression); phần import, khởi tạo dependency injection và boilerplate không liên quan trực tiếp đã được lược gọn để tập trung vào API.

## 1. Ứng dụng kết nối cơ sở dữ liệu để làm gì?

Một ứng dụng nghiệp vụ thường có nhiều lớp:

- **Giao diện/API:** nhận yêu cầu từ người dùng hoặc hệ thống khác.
- **Business/service layer:** kiểm tra quy tắc nghiệp vụ và điều phối các bước xử lý.
- **Data access layer:** chuyển yêu cầu thành câu lệnh truy vấn hoặc thao tác ORM.
- **Database:** lưu dữ liệu, thực thi truy vấn, áp dụng ràng buộc và transaction.

Ví dụ, khi khách hàng đặt hàng, ứng dụng cần kiểm tra sản phẩm, tạo đơn, ghi chi tiết đơn và giảm tồn kho. Các thao tác liên quan cần được thực hiện trong một transaction để tránh trạng thái chỉ tạo được đơn nhưng chưa cập nhật tồn kho.

```mermaid
flowchart TD
    U["Người dùng / hệ thống khác"] --> API["API / Controller"]
    API --> S["Service: quy tắc nghiệp vụ"]
    S --> D["Data access: JDBC hoặc ORM"]
    D --> DR["JDBC driver / connection pool"]
    DR --> DB["DBMS: SQL, transaction, storage"]
    DB --> D
```

Ứng dụng gửi yêu cầu qua API truy cập dữ liệu; driver chuyển đổi lời gọi JDBC thành giao thức mà DBMS hiểu. Kết quả trả về theo chiều ngược lại.

### 1.1. JDBC là gì?

JDBC là tập API Java cho phép ứng dụng:

- Lấy kết nối tới database.
- Gửi SQL và truyền tham số.
- Đọc kết quả truy vấn.
- Bắt đầu, commit hoặc rollback transaction.
- Nhận thông tin lỗi từ driver/DBMS.
- Lấy metadata về kết quả và cấu trúc dữ liệu.

JDBC là **API**, không phải một database và cũng không phải một giao thức mạng duy nhất. Driver của từng DBMS triển khai API JDBC và xử lý giao tiếp cụ thể.

### 1.2. ORM là gì?

ORM là kỹ thuật ánh xạ giữa mô hình đối tượng và mô hình quan hệ. Ví dụ một lớp Java `Customer` có thể được ánh xạ tới bảng `customers`; mỗi đối tượng tương ứng một hàng, thuộc tính tương ứng cột và quan hệ đối tượng tương ứng khóa ngoại hoặc bảng liên kết.

ORM giúp giảm thao tác ánh xạ thủ công, quản lý vòng đời entity và sinh SQL cho các thao tác phổ biến. Nhưng ORM không loại bỏ SQL, index, transaction, constraint hay trách nhiệm thiết kế schema. Người phát triển vẫn cần hiểu truy vấn mà ORM tạo ra và tác động của nó tới DBMS.

### 1.3. JDBC và ORM không loại trừ nhau

Một ứng dụng có thể dùng ORM cho thao tác CRUD thông thường, JDBC/native SQL cho báo cáo phức tạp hoặc thao tác cần tối ưu đặc biệt. Điều quan trọng là quản lý chung transaction và kết nối một cách nhất quán, tránh để hai cơ chế ghi dữ liệu độc lập mà không cùng ranh giới transaction.

## 2. Đường đi từ Java tới DBMS

Khi ứng dụng cần truy vấn, các thành phần phối hợp như sau:

1. Ứng dụng yêu cầu một Connection từ DataSource hoặc DriverManager.
2. JDBC driver cung cấp kết nối tới DBMS.
3. Ứng dụng tạo Statement hoặc PreparedStatement.
4. Driver chuyển câu lệnh và tham số qua giao thức của DBMS.
5. DBMS phân tích, kiểm tra quyền, lập kế hoạch và thực thi SQL.
6. DBMS trả dữ liệu hoặc trạng thái lỗi.
7. Driver chuyển kết quả thành các đối tượng JDBC như ResultSet.
8. Ứng dụng đọc kết quả rồi đóng tài nguyên.

```mermaid
sequenceDiagram
    participant App as Java application
    participant DS as DataSource / Pool
    participant Driver as JDBC driver
    participant DB as DBMS
    App->>DS: getConnection()
    DS->>Driver: lấy hoặc tạo kết nối
    Driver->>DB: kết nối giao thức DB
    DB-->>Driver: xác nhận kết nối
    Driver-->>App: Connection
    App->>Driver: PreparedStatement + tham số
    Driver->>DB: SQL và bind values
    DB-->>Driver: rows / update count / error
    Driver-->>App: ResultSet hoặc kết quả
    App->>DS: close Connection
    Note over DS,DB: Với pool, close thường trả kết nối về pool
```

### 2.1. JDBC driver

Driver là lớp triển khai các giao diện JDBC cho một DBMS hoặc một giao thức tương thích. Ví dụ PostgreSQL có driver JDBC riêng. Driver đảm nhận việc:

- Tạo kết nối mạng và xác thực.
- Chuyển câu lệnh và tham số theo giao thức database.
- Nhận dữ liệu và chuyển kiểu dữ liệu sang kiểu Java.
- Báo lỗi theo SQLException và các lớp con.
- Hỗ trợ các tính năng JDBC mà driver/DBMS cung cấp.

Ứng dụng nên dùng phiên bản driver tương thích với Java và phiên bản DBMS đang triển khai. Không nên chép driver JAR tùy tiện vào source code; hãy quản lý dependency bằng Maven/Gradle hoặc hệ thống build của dự án.

### 2.2. DriverManager và DataSource

Hai cách phổ biến để lấy kết nối:

| Thành phần | Vai trò | Trường hợp thường gặp |
| --- | --- | --- |
| `DriverManager` | Tạo kết nối trực tiếp từ JDBC URL và thông tin xác thực | Ví dụ nhỏ, công cụ dòng lệnh, bài học |
| `DataSource` | Abstraction để cung cấp kết nối; có thể được cấu hình bằng pool hoặc container | Ứng dụng server, dịch vụ có nhiều request |

`DriverManager` đơn giản và hữu ích khi học API. Trong ứng dụng chạy lâu dài, thường cấu hình một `DataSource` có connection pool để tái sử dụng kết nối, đặt giới hạn và timeout.

### 2.3. JDBC URL và dependency

Ví dụ URL PostgreSQL:

```text
jdbc:postgresql://localhost:5432/shop
```

Ý nghĩa:

- `jdbc:postgresql`: loại JDBC driver.
- `localhost`: máy chủ database trong ví dụ.
- `5432`: cổng PostgreSQL mặc định thường dùng.
- `shop`: tên database.

Với Maven, tọa độ dependency của driver PostgreSQL là `org.postgresql:postgresql`. Quản lý phiên bản bằng dependency management/BOM hoặc phiên bản đã được dự án phê duyệt. Không đặt mật khẩu trực tiếp trong URL được commit vào repository.

## 3. Connection: tài nguyên kết nối tới database

`Connection` đại diện cho một phiên làm việc JDBC với database. Nó cung cấp khả năng tạo statement, cấu hình transaction, commit/rollback và lấy metadata.

Ví dụ đơn giản dùng DriverManager:

```java
String url = "jdbc:postgresql://localhost:5432/shop";

try (Connection connection =
         DriverManager.getConnection(url, dbUser, dbPassword)) {
    // Thực hiện truy vấn trong connection.
}
```

`dbUser` và `dbPassword` cần được lấy từ cấu hình bảo mật bên ngoài source code, chẳng hạn secret manager hoặc biến môi trường được quản lý an toàn.

### 3.1. Mở và đóng kết nối

Mỗi kết nối sử dụng tài nguyên ở cả ứng dụng và DBMS: socket, bộ nhớ, trạng thái session, transaction và đôi khi cả backend process. Nếu mở kết nối mà không đóng, ứng dụng có thể cạn connection hoặc DBMS đạt giới hạn kết nối.

Java hỗ trợ **try-with-resources** cho đối tượng triển khai `AutoCloseable`, bao gồm Connection, Statement và ResultSet. Tài nguyên được đóng tự động khi ra khỏi khối, kể cả khi có exception.

### 3.2. Đóng Connection khi dùng pool

Khi Connection đến từ connection pool, gọi `close()` thường không đóng socket vật lý ngay. Thay vào đó, pool thu hồi kết nối và đưa nó về trạng thái sẵn sàng cho request khác. Đây là lý do ứng dụng vẫn phải gọi `close()` trong khối try-with-resources: việc đó trả tài nguyên về pool.

Không giữ Connection trong field singleton hoặc chia sẻ cùng một Connection giữa nhiều request đồng thời. Một Connection có trạng thái transaction và session; chia sẻ tùy tiện có thể khiến các thao tác xen vào cùng transaction hoặc dùng chung statement/result set ngoài ý muốn.

### 3.3. Connection không phải đối tượng dùng vô hạn

Một connection có thể mất do network interruption, DBMS restart, failover, timeout hoặc cấu hình pool. Ứng dụng cần xử lý lỗi kết nối và lấy connection mới theo chính sách phù hợp. Không nên giả định một connection đã tạo lúc khởi động sẽ sống suốt vòng đời tiến trình.

## 4. Statement, PreparedStatement và ResultSet

JDBC cung cấp nhiều loại statement. Chọn đúng loại giúp câu lệnh rõ ràng, an toàn và dễ bảo trì.

| API | Mục đích | Đặc điểm |
| --- | --- | --- |
| `Statement` | Thực thi SQL không có bind parameter | Không nên nối chuỗi đầu vào người dùng vào SQL |
| `PreparedStatement` | Thực thi SQL có placeholder `?` | Truyền giá trị bằng setter; phù hợp truy vấn có tham số |
| `CallableStatement` | Gọi stored procedure/function theo khả năng DBMS | Dùng khi ứng dụng cần gọi routine ở database |

### 4.1. Truy vấn bằng PreparedStatement

```java
String sql = """
    SELECT customer_id, full_name, email
    FROM customers
    WHERE customer_id = ?
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, customerId);

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            long id = result.getLong("customer_id");
            String name = result.getString("full_name");
            String email = result.getString("email");

            // Chuyển dữ liệu sang DTO hoặc xử lý nghiệp vụ.
        }
    }
}
```

Tham số JDBC được đánh số từ 1. `setLong(1, customerId)` gán giá trị cho placeholder đầu tiên. Tên cột trong ResultSet có thể dùng để đọc dữ liệu dễ hiểu hơn vị trí cột.

### 4.2. Vì sao cần bind parameter?

Không an toàn:

```java
String sql =
    "SELECT * FROM customers WHERE email = '" + email + "'";
```

Nếu email đến từ đầu vào không tin cậy, chuỗi có thể làm thay đổi cấu trúc SQL. Đây là nguy cơ **SQL injection**.

An toàn hơn:

```java
String sql = "SELECT * FROM customers WHERE email = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, email);
    // Thực thi truy vấn.
}
```

PreparedStatement tách cấu trúc câu lệnh khỏi giá trị dữ liệu. Driver gửi câu lệnh với tham số theo cơ chế bind, giúp giá trị không bị diễn giải như một phần cú pháp SQL.

**Lưu ý:** placeholder `?` dùng cho giá trị, không dùng để thay tên bảng, tên cột hay từ khóa SQL. Nếu cần chọn cột sắp xếp động, hãy ánh xạ lựa chọn của người dùng sang danh sách identifier được cho phép, rồi ghép identifier đã kiểm soát vào câu SQL. Không nối trực tiếp chuỗi tùy ý.

### 4.3. ResultSet là con trỏ đọc kết quả

`ResultSet` thường bắt đầu trước hàng đầu tiên. Gọi `next()` để chuyển tới hàng tiếp theo; kết quả `true` nghĩa là có hàng, `false` nghĩa là hết dữ liệu.

Các getter như `getString`, `getLong`, `getBigDecimal`, `getTimestamp` đọc giá trị theo tên hoặc vị trí cột. Cần chọn kiểu Java phù hợp với kiểu dữ liệu SQL và chú ý giá trị NULL.

Ví dụ kiểm tra NULL với cột số:

```java
long value = result.getLong("optional_number");
if (result.wasNull()) {
    // Cột SQL có giá trị NULL.
}
```

Với một số kiểu dữ liệu, có thể dùng `getObject(column, JavaType.class)` khi driver hỗ trợ ánh xạ tương ứng. Đừng mặc định SQL NULL luôn được chuyển thành Java null qua các getter primitive; getter primitive có thể trả giá trị mặc định và cần kiểm tra `wasNull()`.

### 4.4. executeQuery, executeUpdate và execute

- `executeQuery()` dùng cho câu lệnh trả về một ResultSet, thường là SELECT.
- `executeUpdate()` dùng cho INSERT, UPDATE, DELETE hoặc DDL; trả số hàng bị tác động theo quy tắc driver/DBMS.
- `execute()` dùng khi loại kết quả có thể thay đổi hoặc cần xử lý nhiều dạng kết quả.

Đọc số hàng bị ảnh hưởng rất hữu ích để phát hiện trường hợp UPDATE không khớp hàng nào. Câu lệnh có thể chạy hợp lệ nhưng số hàng cập nhật bằng 0; ứng dụng cần quyết định đây là kết quả bình thường hay xung đột nghiệp vụ.

## 5. Ghi dữ liệu, generated key và batch

### 5.1. INSERT và lấy khóa được sinh

```java
String sql = """
    INSERT INTO customers (full_name, email)
    VALUES (?, ?)
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         sql, Statement.RETURN_GENERATED_KEYS)) {

    statement.setString(1, fullName);
    statement.setString(2, email);

    int affected = statement.executeUpdate();
    if (affected != 1) {
        throw new SQLException("Expected one inserted row");
    }

    try (ResultSet keys = statement.getGeneratedKeys()) {
        if (keys.next()) {
            long customerId = keys.getLong(1);
        }
    }
}
```

Khả năng và cách trả generated key phụ thuộc driver/DBMS. Với PostgreSQL, câu lệnh `INSERT ... RETURNING customer_id` cũng là cách phổ biến để lấy khóa được sinh.

### 5.2. Batch insert

Khi cần chèn nhiều hàng, batch giúp giảm số lần gửi yêu cầu qua mạng và có thể cải thiện throughput:

```java
String sql = """
    INSERT INTO order_items (order_id, product_id, quantity)
    VALUES (?, ?, ?)
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    for (OrderItem item : items) {
        statement.setLong(1, item.orderId());
        statement.setLong(2, item.productId());
        statement.setInt(3, item.quantity());
        statement.addBatch();
    }

    int[] counts = statement.executeBatch();
}
```

Batch không tự bảo đảm tất cả câu lệnh thuộc một transaction nguyên tử. Nếu nghiệp vụ yêu cầu tất cả cùng thành công hoặc cùng thất bại, hãy quản lý transaction rõ ràng và kiểm tra kết quả batch theo khả năng của driver.

## 6. Transaction qua JDBC

Transaction gom nhiều thao tác database thành một đơn vị logic. Các thuộc tính ACID thường được dùng để mô tả mục tiêu:

- **Atomicity:** các thay đổi trong transaction được commit cùng nhau hoặc rollback.
- **Consistency:** transaction hợp lệ phải giữ các ràng buộc và bất biến được database bảo vệ.
- **Isolation:** transaction đồng thời không được nhìn thấy mọi trạng thái tạm thời tùy tiện; mức cô lập quyết định bảo đảm.
- **Durability:** sau commit thành công, DBMS bảo đảm tính bền vững theo cấu hình và cam kết của hệ thống.

### 6.1. Auto-commit

JDBC Connection thường ở chế độ auto-commit theo mặc định. Khi đó, mỗi câu lệnh được thực thi như một transaction riêng theo hành vi driver/DBMS. Với một nghiệp vụ nhiều bước, cần tắt auto-commit và tự quản lý commit/rollback.

### 6.2. Ví dụ chuyển tiền

Giả sử chuyển 100.000 đồng từ tài khoản A sang tài khoản B. Cả hai thao tác phải cùng commit. Ví dụ dùng cập nhật có điều kiện để không cho số dư âm:

```java
String debitSql = """
    UPDATE accounts
    SET balance = balance - ?
    WHERE account_id = ?
      AND balance >= ?
    """;

String creditSql = """
    UPDATE accounts
    SET balance = balance + ?
    WHERE account_id = ?
    """;

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        int debited;
        try (PreparedStatement debit =
                 connection.prepareStatement(debitSql)) {
            debit.setBigDecimal(1, amount);
            debit.setLong(2, sourceAccountId);
            debit.setBigDecimal(3, amount);
            debited = debit.executeUpdate();
        }

        if (debited != 1) {
            throw new IllegalStateException(
                "Source account missing or insufficient balance");
        }

        int credited;
        try (PreparedStatement credit =
                 connection.prepareStatement(creditSql)) {
            credit.setBigDecimal(1, amount);
            credit.setLong(2, targetAccountId);
            credited = credit.executeUpdate();
        }

        if (credited != 1) {
            throw new IllegalStateException("Target account not found");
        }

        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

Trong ví dụ này, nếu bước ghi có lỗi hoặc kiểm tra nghiệp vụ thất bại, transaction được rollback. Khi kết thúc khối try, Connection được đóng hoặc trả về pool.

Trong hệ thống thực tế, còn phải xử lý trường hợp hai tài khoản giống nhau, số tiền không dương, độ chính xác tiền tệ, idempotency của yêu cầu, deadlock và lỗi kết nối trong lúc commit. Một lỗi mạng ngay sau khi gửi COMMIT có thể khiến client không biết transaction đã commit hay chưa; không nên tự động lặp thao tác chuyển tiền nếu chưa có cơ chế idempotency hoặc đối soát.

### 6.3. Isolation level qua JDBC

JDBC cung cấp các hằng số để đặt mức cô lập:

```java
connection.setTransactionIsolation(
    Connection.TRANSACTION_READ_COMMITTED
);
```

Các mức phổ biến gồm READ_UNCOMMITTED, READ_COMMITTED, REPEATABLE_READ và SERIALIZABLE. Mức được hỗ trợ và cách triển khai cụ thể tùy DBMS. PostgreSQL, ví dụ, xử lý READ_UNCOMMITTED như READ_COMMITTED.

Không nên đặt isolation level cao nhất cho mọi truy vấn theo thói quen. Hãy xác định bất biến cần bảo vệ, kiểm tra hành vi của DBMS và chuẩn bị xử lý serialization failure/deadlock nếu ứng dụng dùng mức cô lập mạnh.

## 7. SQLException và xử lý lỗi

Lời gọi JDBC có thể thất bại vì SQL sai, thiếu quyền, vi phạm constraint, timeout, mất kết nối hoặc xung đột transaction. Hầu hết lỗi JDBC được biểu diễn qua `SQLException` hoặc lớp con.

Thông tin hữu ích:

- `getMessage()`: thông điệp lỗi.
- `getSQLState()`: mã trạng thái SQL dạng chuỗi, nếu driver cung cấp.
- `getErrorCode()`: mã lỗi riêng của vendor.
- `getNextException()`: lỗi tiếp theo trong chuỗi exception.
- `getCause()`: nguyên nhân gốc nếu có.

### 7.1. Một số nhóm SQLSTATE thường gặp

| SQLSTATE class | Ý nghĩa khái quát | Hướng xử lý |
| --- | --- | --- |
| `08` | Lỗi kết nối | Kiểm tra mạng, DBMS, timeout và trạng thái pool |
| `23` | Vi phạm constraint toàn vẹn | Phân biệt dữ liệu đầu vào không hợp lệ, trùng khóa hoặc lỗi nghiệp vụ |
| `40` | Transaction rollback | Có thể cần rollback và retry toàn transaction với lỗi phù hợp |
| `42` | Lỗi cú pháp hoặc đối tượng SQL | Kiểm tra câu SQL, schema và quyền |
| `28` | Lỗi xác thực/authorization | Kiểm tra credential, role và quyền truy cập |

Đây là nhóm mã khái quát; mã cụ thể và khả năng retry phải dựa trên DBMS/driver. Không nên retry tất cả SQLException. Ví dụ lỗi cú pháp hoặc vi phạm constraint thường không tự hết khi thử lại.

### 7.2. Retry có giới hạn

Với deadlock hoặc serialization failure, DBMS có thể rollback một transaction. Ứng dụng có thể retry **toàn bộ transaction** nếu nghiệp vụ cho phép, có giới hạn số lần, backoff và cơ chế chống thực hiện lặp. Không retry riêng câu UPDATE cuối cùng nếu quyết định của nó dựa trên kết quả đọc đã cũ.

### 7.3. Ghi log có chọn lọc

Log cần đủ thông tin để điều tra: loại thao tác, correlation/request ID, thời gian, SQLSTATE, thời lượng và số hàng tác động. Tránh ghi mật khẩu, token, dữ liệu cá nhân nhạy cảm hoặc toàn bộ giá trị tham số không cần thiết. Khi cần truy vấn lỗi, dùng thông tin đã che/mã hóa theo chính sách dữ liệu.

## 8. Connection pool: quản lý nhiều kết nối đồng thời

Tạo một kết nối mạng mới cho mỗi truy vấn có thể tốn thời gian và tài nguyên. **Connection pool** duy trì một nhóm kết nối đã tạo; ứng dụng mượn kết nối khi cần và trả lại sau khi hoàn thành.

```mermaid
flowchart TD
    A["Request 1"] --> P["Connection pool"]
    B["Request 2"] --> P
    C["Request 3"] --> P
    P --> C1["Connection 1"]
    P --> C2["Connection 2"]
    P --> C3["Connection 3"]
    C1 --> DB["DBMS"]
    C2 --> DB
    C3 --> DB
```

### 8.1. Lợi ích

- Tái sử dụng kết nối đã xác thực.
- Giảm chi phí tạo/đóng kết nối vật lý.
- Giới hạn số connection ứng dụng mở tới DBMS.
- Phát hiện/loại bỏ một số kết nối hỏng theo cấu hình.
- Cung cấp timeout khi pool cạn, giúp ứng dụng phát hiện quá tải.

### 8.2. Cấu hình pool cần cân nhắc

| Tham số | Ý nghĩa | Rủi ro nếu cấu hình không phù hợp |
| --- | --- | --- |
| Maximum pool size | Số kết nối tối đa trong pool | Quá lớn làm DBMS cạn tài nguyên; quá nhỏ làm request chờ |
| Minimum idle | Số kết nối nhàn rỗi tối thiểu | Tăng tài nguyên nền nếu đặt quá cao |
| Connection timeout | Thời gian chờ mượn kết nối | Quá dài khiến request treo; quá ngắn gây lỗi giả khi tải tăng đột biến |
| Idle timeout | Thời gian giữ kết nối nhàn rỗi | Quá thấp có thể tạo/đóng kết nối liên tục |
| Max lifetime | Tuổi thọ tối đa của connection | Cần phối hợp với timeout, proxy và chính sách DBMS |
| Leak detection | Phát hiện connection bị giữ quá lâu | Ngưỡng quá thấp có thể tạo cảnh báo sai |

### 8.3. Ví dụ cấu hình DataSource bằng HikariCP

Một ứng dụng có thể cấu hình pool một lần lúc khởi động:

```java
HikariConfig config = new HikariConfig();
config.setJdbcUrl("jdbc:postgresql://db-host:5432/shop");
config.setUsername(dbUser);
config.setPassword(dbPassword);
config.setMaximumPoolSize(10);
config.setConnectionTimeout(3000);

HikariDataSource dataSource = new HikariDataSource(config);
```

Các con số chỉ minh họa. Kích thước pool cần dựa vào số instance ứng dụng, số request đồng thời, thời gian giữ connection, giới hạn DBMS và tải của các ứng dụng khác. Đóng DataSource/pool trong lifecycle shutdown của ứng dụng để giải phóng các kết nối và thread do pool quản lý.

### 8.4. Pool không làm DBMS có khả năng xử lý vô hạn

Nếu có 10 instance ứng dụng và mỗi instance cho phép 30 kết nối, tổng lý thuyết có thể lên tới 300 connection, chưa tính tác vụ nền và công cụ vận hành. Phải tính **tổng số kết nối trên toàn hệ thống**, không chỉ nhìn cấu hình của một instance.

Pool quá lớn có thể làm tăng context switching, bộ nhớ, tranh chấp và thời gian lập lịch ở DBMS. Pool quá nhỏ có thể làm request xếp hàng. Cần đo throughput, latency, pool wait time và mức sử dụng tài nguyên để điều chỉnh.

### 8.5. Giữ connection trong thời gian ngắn

Không giữ connection trong lúc chờ người dùng nhập liệu, gọi API ngoài lâu hoặc thực hiện tác vụ không cần database. Hãy lấy connection sát thời điểm cần truy cập, hoàn tất transaction nhanh và trả connection về pool. Nếu cần gọi dịch vụ ngoài trong một quy trình dài, cân nhắc thiết kế workflow/outbox thay vì giữ transaction database mở trong suốt thời gian chờ.
 

## 9. ORM và mô hình ánh xạ đối tượng

Trong mô hình quan hệ, dữ liệu nằm trong bảng, cột, khóa chính và khóa ngoại. Trong Java, ứng dụng thường làm việc với object, class, collection và quan hệ tham chiếu. ORM giúp ánh xạ hai mô hình.

| Mô hình quan hệ | Mô hình đối tượng |
| --- | --- |
| Table `customers` | Class `Customer` |
| Row | Một entity instance |
| Column `email` | Field/property `email` |
| Primary key | Entity identifier |
| Foreign key | Quan hệ tham chiếu hoặc association |
| Join table | Mapping quan hệ nhiều-nhiều |
| Transaction | Đơn vị công việc lưu thay đổi trong database |

ORM giảm lượng code chuyển đổi thủ công giữa ResultSet và object. Tuy nhiên, object graph và relational schema không hoàn toàn giống nhau; ORM cần quy tắc ánh xạ rõ ràng.

### 9.1. JPA là đặc tả, Hibernate là một triển khai

**Jakarta Persistence** (trước đây thường gọi là Java Persistence API/JPA) định nghĩa mô hình và API persistence cho Java. **Hibernate ORM** là một implementation phổ biến của đặc tả này, đồng thời có một số tính năng riêng.

Cần phân biệt:

- Jakarta Persistence định nghĩa các annotation và API chuẩn.
- Hibernate cung cấp engine ORM thực thi mapping, quản lý entity và sinh SQL.
- Spring Data JPA có thể cung cấp abstraction repository phía trên Jakarta Persistence.
- JDBC driver vẫn là lớp giao tiếp với DBMS ở phía dưới.

Dùng Spring Data JPA không có nghĩa ứng dụng bỏ qua JDBC; đường truy cập vẫn đi qua provider và JDBC driver để thực thi SQL.

### 9.2. Ví dụ entity

```java
@Entity
@Table(name = "customers")
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 200)
    private String fullName;

    @Column(nullable = false, unique = true)
    private String email;

    protected Customer() {
        // Constructor cho persistence provider.
    }

    public Customer(String fullName, String email) {
        this.fullName = fullName;
        this.email = email;
    }
}
```

Annotation mô tả cách entity được ánh xạ tới bảng và cột. Cấu hình tạo schema từ entity phụ thuộc provider và môi trường; ở production, nên quản lý thay đổi schema bằng migration có kiểm soát thay vì tự động tạo/xóa bảng mỗi lần ứng dụng khởi động.

### 9.3. Entity, persistence context và unit of work

ORM thường quản lý một **persistence context** (ngữ cảnh lưu trữ) trong một đơn vị công việc:

- Entity được tải vào context sẽ được theo dõi.
- Context duy trì identity map để cùng một định danh trong context thường tương ứng một instance được quản lý.
- Khi thuộc tính entity thay đổi, dirty checking có thể phát hiện khác biệt.
- Khi flush, provider tạo SQL INSERT/UPDATE/DELETE cần thiết.
- Transaction commit làm các thay đổi được xác nhận bởi DBMS.

Ví dụ khái quát:

```java
@Transactional
public void renameCustomer(long id, String newName) {
    Customer customer = entityManager.find(Customer.class, id);
    if (customer == null) {
        throw new CustomerNotFoundException(id);
    }

    customer.setFullName(newName);
    // Provider sẽ đồng bộ thay đổi khi flush/commit.
}
```

Trong ví dụ, không nhất thiết phải gọi một lệnh update tường minh. Entity đang được quản lý; provider phát hiện thay đổi và đồng bộ xuống database. Chi tiết thời điểm flush phụ thuộc cấu hình và ngữ cảnh transaction.

### 9.4. Lazy loading và eager loading

- **Lazy loading:** quan hệ/dữ liệu liên quan chỉ được tải khi ứng dụng truy cập.
- **Eager loading:** provider tải dữ liệu liên quan sớm theo mapping hoặc kế hoạch truy vấn.

Lazy loading có thể giảm dữ liệu tải không cần thiết, nhưng truy cập entity sau khi persistence context đã đóng có thể gây lỗi lazy initialization. Eager loading có thể tạo truy vấn lớn hoặc join nhiều bảng ngoài nhu cầu. Hãy chọn fetch plan theo use case và kiểm tra SQL thực tế.

### 9.5. N+1 query

Một lỗi hiệu năng thường gặp:

1. Truy vấn một lần lấy danh sách 100 đơn hàng.
2. Với mỗi đơn, ứng dụng truy cập customer.
3. ORM phát thêm một truy vấn cho từng customer chưa được tải.

Tổng cộng có thể là 1 + 100 truy vấn. Đây là **N+1 query problem**.

Cách xử lý có thể gồm fetch join, entity graph, batch fetching, projection/DTO hoặc viết truy vấn SQL phù hợp. Không phải lúc nào join tất cả quan hệ cũng tốt; join collection có thể làm nhân số hàng, tăng bộ nhớ và gây kết quả trùng. Cần chọn dữ liệu đúng với màn hình/nghiệp vụ.

## 10. Quan hệ entity và trách nhiệm giữ tính toàn vẹn

ORM có thể mô tả quan hệ trong object model, nhưng DBMS vẫn cần constraint để bảo vệ dữ liệu bất kể dữ liệu được ghi từ Java, công cụ SQL, batch job hay một dịch vụ khác.

Ví dụ một đơn hàng có nhiều dòng:

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(mappedBy = "order",
               cascade = CascadeType.PERSIST)
    private List<OrderItem> items = new ArrayList<>();
}

@Entity
@Table(name = "order_items")
public class OrderItem {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private Order order;
}
```

Mapping mô tả quan hệ trong ORM. Database vẫn nên có foreign key từ `order_items.order_id` tới `orders.id`, `NOT NULL` và các constraint cần thiết. `cascade` của ORM điều khiển lan truyền thao tác trong persistence context; nó không thay thế foreign key hoặc `ON DELETE CASCADE` của database. Hai loại cascade có ý nghĩa và thời điểm thực thi khác nhau.

### 10.1. Khóa lạc quan

ORM thường hỗ trợ optimistic locking bằng cột version:

```java
@Version
private long version;
```

Khi cập nhật, provider kiểm tra version hiện tại. Nếu một transaction khác đã thay đổi entity, update có thể không khớp version và provider báo optimistic locking failure. Điều này giúp phát hiện ghi đè cạnh tranh ở mức entity.

Optimistic locking không tự bảo vệ mọi bất biến trải trên nhiều hàng. Với quy tắc liên quan nhiều entity hoặc predicate, cần xem xét constraint, transaction isolation, khóa phù hợp hoặc thiết kế cập nhật nguyên tử.

### 10.2. ORM không xóa bỏ transaction

Một service có thể dùng annotation `@Transactional` hoặc API transaction của framework. Dù cách viết khác JDBC, DBMS vẫn thực thi transaction thực tế. Ứng dụng phải hiểu transaction bắt đầu ở đâu, kết thúc khi nào, exception nào gây rollback và thao tác nào có thể chạy ngoài transaction.

Không gọi API ngoài hoặc thực hiện công việc chậm trong một transaction dài nếu không cần thiết. Transaction kéo dài có thể giữ lock, snapshot và connection, làm tăng tranh chấp và giảm throughput.

## 11. JDBC thuần, ORM hay SQL trực tiếp?

Không có một công cụ phù hợp cho mọi thao tác. Hãy chọn dựa trên độ phức tạp truy vấn, yêu cầu kiểm soát SQL, mô hình domain và kỹ năng vận hành.

| Tiêu chí | JDBC thuần | ORM/JPA | Native SQL qua JDBC/ORM |
| --- | --- | --- | --- |
| Kiểm soát SQL | Rất rõ, tự viết câu SQL | Provider sinh phần lớn SQL | Chủ động viết SQL |
| Mapping object | Tự chuyển ResultSet sang object | Có mapping entity/relationship | Cần mapping kết quả |
| CRUD phổ biến | Nhiều code lặp hơn | Thường ngắn gọn | Tùy truy vấn |
| Truy vấn phức tạp/báo cáo | Linh hoạt | Có thể khó diễn đạt hoặc sinh SQL chưa tối ưu | Kiểm soát tốt |
| Quản lý entity lifecycle | Tự xử lý | Có persistence context/dirty checking | Thường không có entity lifecycle đầy đủ |
| Rủi ro hiệu năng | Tự chịu trách nhiệm câu SQL | N+1, fetch quá nhiều, flush ngoài ý muốn | Tự kiểm soát nhưng cần kiểm thử |
| Đường học | Cần hiểu JDBC và SQL | Cần hiểu ORM lẫn SQL | Cần hiểu SQL, driver và mapping |

### 11.1. Khi JDBC thuần phù hợp

- Truy vấn nhỏ, rõ và cần kiểm soát SQL.
- Batch import/export.
- Báo cáo hoặc truy vấn tối ưu theo DBMS.
- Thành phần thư viện cần ít abstraction.
- Ứng dụng muốn quản lý mapping tường minh.

### 11.2. Khi ORM phù hợp

- Domain có nhiều entity và quan hệ.
- CRUD chiếm phần lớn nghiệp vụ.
- Cần unit of work, dirty checking và mapping thống nhất.
- Nhóm phát triển có kỷ luật kiểm tra SQL và fetch plan.
- Transaction được quản lý rõ ở tầng service.

### 11.3. Kết hợp cả hai

Có thể dùng ORM cho thao tác domain thông thường, native query cho báo cáo và JDBC cho batch hoặc luồng dữ liệu lớn. Nếu cùng transaction, cần dùng cùng transaction manager/connection integration của framework để các thao tác thực sự thuộc cùng một transaction.

Tránh mở một Connection độc lập bằng DriverManager bên trong service đang chạy transaction ORM mà không cấu hình tích hợp. Nếu không, câu SQL JDBC có thể commit/rollback độc lập với entity manager, dẫn tới dữ liệu ở hai phần không nhất quán.

## 12. Phân chia trách nhiệm giữa ứng dụng và DBMS

Câu hỏi “logic nào nên nằm trong ứng dụng, logic nào nên nằm trong database?” không có một đáp án tuyệt đối. Nhưng có thể dùng một số nguyên tắc.

| Trách nhiệm | Ứng dụng | DBMS |
| --- | --- | --- |
| Nhận yêu cầu và phản hồi người dùng | Chính | Không |
| Quy tắc nghiệp vụ và luồng công việc | Chính | Hỗ trợ bằng constraint/transaction khi phù hợp |
| Kiểm tra dữ liệu đầu vào để phản hồi dễ hiểu | Chính | Kiểm tra lại bằng constraint quan trọng |
| Lưu trữ và truy xuất bền vững | Gửi yêu cầu | Chính |
| Primary key, foreign key, UNIQUE, CHECK, NOT NULL | Có thể mô tả trong migration/ORM | Thực thi và bảo vệ |
| Transaction và truy cập đồng thời | Chọn ranh giới, isolation, retry | Thực thi commit/rollback, lock, MVCC |
| Tối ưu truy vấn | Viết SQL, chọn index theo workload, đọc plan | Optimizer, execution engine, thống kê |
| Xác thực người dùng cuối | Chính | Không thay thế xác thực nghiệp vụ |
| Quyền database | Chọn credential/role phù hợp | Kiểm tra quyền và thực thi |
| Sao lưu, phục hồi, WAL/log | Phối hợp vận hành | Cung cấp cơ chế lưu trữ và recovery |
| Connection pool | Cấu hình và giám sát phía ứng dụng/proxy | Giới hạn và phục vụ connection |

### 12.1. Quy tắc nghiệp vụ và constraint dữ liệu

Ứng dụng nên kiểm tra sớm để trả thông báo dễ hiểu. Nhưng nếu quy tắc liên quan tính toàn vẹn dữ liệu, DBMS nên bảo vệ bằng constraint khi có thể.

Ví dụ, kiểm tra email đã tồn tại bằng SELECT trước khi INSERT không đủ để bảo đảm duy nhất: hai request có thể cùng kiểm tra và cùng thấy chưa tồn tại. Ràng buộc UNIQUE là hàng rào cuối cùng. Ứng dụng bắt lỗi trùng và chuyển thành phản hồi nghiệp vụ phù hợp.

### 12.2. Database không nên bị biến thành nơi chứa mọi logic ứng dụng

Stored procedure, trigger và function có ích cho một số quy tắc gần dữ liệu, nhưng đặt mọi luồng nghiệp vụ vào database có thể khiến logic khó kiểm thử, khó triển khai và phụ thuộc vendor. Ngược lại, đẩy toàn bộ ràng buộc ra ứng dụng khiến các đường ghi khác có thể phá dữ liệu.

Chọn vị trí theo tính chất logic: quy tắc toàn vẹn cần được mọi client tuân thủ nên bảo vệ ở DBMS; điều phối workflow, giao tiếp người dùng và tích hợp dịch vụ thường phù hợp ở application/service layer.

## 13. Bảo mật kết nối và truy vấn

Kết nối database là một ranh giới bảo mật quan trọng.

### 13.1. Quản lý credential

- Không commit username/password thật vào Git.
- Dùng secret manager hoặc cơ chế cấu hình được kiểm soát.
- Dùng tài khoản riêng cho từng ứng dụng hoặc môi trường.
- Cấp quyền tối thiểu cần thiết; tránh dùng superuser cho ứng dụng.
- Luân chuyển credential và thu hồi quyền khi không còn cần.

### 13.2. Mã hóa đường truyền

Khi ứng dụng kết nối database qua mạng, cấu hình TLS theo yêu cầu môi trường. Với PostgreSQL, `sslmode=require` yêu cầu mã hóa nhưng không tương đương xác minh đầy đủ danh tính máy chủ; ở môi trường cần xác thực server, cấu hình chế độ xác minh chứng chỉ/hostname phù hợp như `verify-full` và quản lý CA tin cậy.

Không tắt kiểm tra chứng chỉ chỉ để làm cho kết nối hoạt động trong production.

### 13.3. SQL injection và dynamic SQL

Luôn bind giá trị bằng PreparedStatement hoặc cơ chế parameter của ORM. Nếu cần tên cột/bảng hoặc chiều sắp xếp động, dùng allowlist:

```java
String orderBy = switch (requestedSort) {
    case "price" -> "price_vnd";
    case "name" -> "product_name";
    default -> "created_at";
};

String sql = """
    SELECT product_id, product_name, price_vnd
    FROM products
    ORDER BY
    """ + orderBy;
```

Ở đây, chuỗi được chọn từ các identifier cố định trong code, không phải nối trực tiếp input tùy ý của người dùng. Nếu có lựa chọn ASC/DESC, cũng phải ánh xạ sang hai giá trị được cho phép.

### 13.4. Phân quyền ở database

Dùng role riêng cho ứng dụng với quyền cần thiết như SELECT/INSERT/UPDATE trên schema hoặc bảng được phép. Migration có thể dùng tài khoản có quyền DDL riêng, còn runtime account chỉ có quyền thao tác cần thiết. Điều này giảm tác động nếu credential ứng dụng bị lộ.

## 14. Migration schema và vòng đời triển khai

Schema database thay đổi cùng ứng dụng: thêm cột, bảng, index, constraint hoặc thay đổi kiểu dữ liệu. ORM mapping chỉ mô tả kỳ vọng của code; nó không thay thế một quy trình quản lý thay đổi schema có kiểm soát.

**Database migration** lưu các thay đổi schema theo phiên bản và cho phép môi trường triển khai áp dụng theo thứ tự.

Một migration có thể tạo bảng và constraint, thêm cột mới, tạo index, chuyển dữ liệu sang cấu trúc mới, hoặc thêm constraint sau khi dữ liệu đã được làm sạch.

### 14.1. Triển khai thay đổi tương thích

Với hệ thống đang chạy nhiều phiên bản ứng dụng cùng lúc, thay đổi schema nên theo hướng tương thích:

1. Thêm cấu trúc mới mà phiên bản cũ vẫn hoạt động.
2. Triển khai ứng dụng có thể đọc/ghi cấu trúc mới.
3. Chuyển dữ liệu hoặc backfill.
4. Xác minh dữ liệu và hành vi.
5. Sau khi mọi phiên bản cũ đã rời hệ thống, mới loại bỏ cấu trúc cũ.

Đây thường được gọi là mô hình expand-and-contract. Không nên đổi tên/xóa cột ngay trong một lần triển khai nếu các instance cũ vẫn đang sử dụng cột đó.

### 14.2. Migration không đồng nghĩa mọi DDL đều rollback được

Khả năng transaction của DDL phụ thuộc DBMS và loại lệnh. Một số thao tác như tạo index đồng thời có quy tắc transaction riêng. Migration phải theo tài liệu DBMS, dự kiến thời gian khóa và tác động tới workload.

### 14.3. Ai chịu trách nhiệm migration?

Nhóm ứng dụng thường sở hữu migration cùng phiên bản code; DBA/platform team có thể review, cấp quyền, lập lịch và giám sát các thay đổi rủi ro. ORM có thể hỗ trợ tạo schema trong môi trường thử nghiệm, nhưng production cần quy trình migration có kiểm soát và có thể kiểm toán.

## 15. Kiểm thử kết nối và truy cập dữ liệu

Kiểm thử không chỉ xác nhận một câu SELECT chạy được. Cần kiểm tra đường đi từ cấu hình đến DBMS và các tình huống lỗi.

### 15.1. Các lớp kiểm thử

- **Unit test:** kiểm tra logic nghiệp vụ với dependency được thay thế hoặc mock phù hợp.
- **Integration test:** chạy với DBMS thật hoặc môi trường tương thích để xác minh SQL, mapping, constraint và transaction.
- **Migration test:** áp dụng migration từ schema trống hoặc phiên bản trước.
- **Concurrency test:** chạy nhiều transaction để kiểm tra race condition, unique constraint, deadlock và isolation.
- **Load test:** đo throughput, latency, pool wait và tài nguyên DBMS.

Mock JDBC có thể kiểm tra một số nhánh logic, nhưng không thay thế integration test cho SQL, kiểu dữ liệu, transaction và hành vi riêng của DBMS.

### 15.2. Kiểm tra các trường hợp quan trọng

- Kết nối thành công và thất bại.
- Credential sai hoặc hết hạn.
- Query timeout và network interruption.
- Không tìm thấy hàng.
- Vi phạm UNIQUE, FOREIGN KEY, CHECK hoặc NOT NULL.
- Transaction rollback khi bước giữa thất bại.
- Connection được trả lại pool sau exception.
- Batch có kết quả một phần hoặc lỗi.
- Hai request đồng thời sửa cùng một dữ liệu.
- ORM phát SQL đúng với fetch plan dự kiến.

## 16. Quan sát vận hành ứng dụng và database

Khi một request chậm, nguyên nhân có thể ở nhiều nơi: chờ connection pool, network, DBMS lập kế hoạch, khóa, I/O hoặc ứng dụng xử lý kết quả quá lâu. Cần quan sát cả hai phía.

| Chỉ số | Phía ứng dụng/pool | Phía DBMS |
| --- | --- | --- |
| Connection | active, idle, pending, timeout, acquisition latency | số session, giới hạn kết nối |
| Query | thời gian gọi, loại truy vấn, số hàng trả | slow query, execution plan |
| Transaction | thời gian giữ connection/transaction | transaction lâu, lock wait, deadlock |
| Error | SQLSTATE, timeout, connection reset | log lỗi, constraint violation |
| Resource | thread, heap, CPU | CPU, memory, I/O, cache, WAL |

Không log dữ liệu nhạy cảm chỉ để tăng khả năng debug. Dùng query fingerprint, tham số đã che, request ID và trace context để liên kết request với truy vấn.

### 16.1. Timeout ở nhiều tầng

Một request có thể chịu nhiều giới hạn: HTTP timeout, application timeout, pool acquisition timeout, JDBC query timeout và statement/lock timeout của DBMS. Cần cấu hình nhất quán để ứng dụng có thể dừng hoặc hủy thao tác đúng lúc.

Query timeout ở JDBC không phải lúc nào cũng bảo đảm transaction đã kết thúc theo trạng thái mong muốn. Sau lỗi timeout/cancel, cần xử lý transaction và trả connection về pool trong trạng thái sạch; pool/driver có thể loại bỏ connection không còn sử dụng được.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nối chuỗi input vào SQL | SQL injection | Bind parameter; allowlist identifier động |
| Không đóng ResultSet/Statement/Connection | Rò rỉ tài nguyên, cạn pool | try-with-resources |
| Giữ connection trong khi gọi API ngoài | Pool bị chiếm, request khác phải chờ | Thu hẹp thời gian giữ connection |
| Tạo connection mới cho từng câu SQL | Tốn handshake và tài nguyên | Dùng DataSource/pool phù hợp |
| Chia sẻ Connection giữa request/thread | Trạng thái transaction bị dùng chung | Mỗi đơn vị công việc lấy connection riêng |
| Dùng ORM mà không xem SQL sinh ra | N+1, tải dư dữ liệu, query chậm | Log/đo SQL, fetch plan, projection |
| Chỉ kiểm tra UNIQUE ở ứng dụng | Race condition | Constraint UNIQUE ở DBMS |
| Retry mọi lỗi database | Lặp lỗi vĩnh viễn hoặc lặp side effect | Phân loại SQLSTATE, retry có giới hạn |
| Trộn JDBC độc lập với ORM transaction | Hai phần commit/rollback khác nhau | Tích hợp cùng transaction manager |
| Dùng credential quyền cao | Tăng tác động khi lộ thông tin | Least privilege, role riêng |
| Thay đổi schema thủ công ngoài migration | Môi trường lệch nhau | Migration có phiên bản |
| Transaction quá dài | Lock wait, snapshot lâu, pool cạn | Giữ transaction ngắn, không chờ người dùng |

## 18. Bài tập thực hành kèm đáp án

### Bài 1 — Phân biệt JDBC và driver

JDBC có phải là driver PostgreSQL không?

**Đáp án:** Không. JDBC là API chuẩn của Java. PostgreSQL JDBC driver triển khai API đó và chuyển lời gọi thành giao tiếp mà PostgreSQL hiểu.

### Bài 2 — Chọn DataSource hay DriverManager

Một ứng dụng web phục vụ nhiều request đồng thời, cần giới hạn và tái sử dụng connection. Nên cân nhắc cách nào?

**Đáp án:** DataSource kết hợp connection pool thường phù hợp hơn việc gọi DriverManager để tạo kết nối vật lý liên tục.

### Bài 3 — Vì sao phải đóng Connection khi dùng pool?

Nếu close trả connection về pool, có cần gọi close không?

**Đáp án:** Có. Close báo rằng đơn vị công việc đã dùng xong connection và cho pool tái sử dụng nó. Không close sẽ giữ connection, làm pool cạn.

### Bài 4 — Ngăn SQL injection

Viết cách an toàn để tìm customer theo email.

**Đáp án:**

```java
String sql = "SELECT customer_id FROM customers WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
    try (ResultSet rs = ps.executeQuery()) {
        // Đọc kết quả.
    }
}
```

### Bài 5 — Placeholder có thay được tên cột không?

Có thể dùng `ORDER BY ?` để truyền tên cột từ người dùng không?

**Đáp án:** Không theo cách bind giá trị thông thường. Placeholder đại diện giá trị dữ liệu. Tên cột cần được chọn từ allowlist identifier đã kiểm soát.

### Bài 6 — ResultSet bắt đầu ở đâu?

Ngay sau executeQuery, con trỏ ResultSet đã đứng ở hàng đầu tiên chưa?

**Đáp án:** Thông thường chưa. Gọi `next()` để chuyển tới hàng đầu tiên và kiểm tra có hàng hay không.

### Bài 7 — Vì sao transaction chuyển tiền cần rollback?

Nếu đã trừ tiền tài khoản A nhưng cập nhật tài khoản B thất bại, phải làm gì?

**Đáp án:** Rollback transaction để việc trừ tiền không được commit một mình. Hai cập nhật thuộc cùng đơn vị nguyên tử.

### Bài 8 — Batch có tự nguyên tử không?

Gọi executeBatch có nghĩa tất cả hàng chắc chắn cùng commit không?

**Đáp án:** Không. Tính nguyên tử phụ thuộc transaction và driver/DBMS. Nếu cần all-or-nothing, quản lý transaction và rollback khi lỗi.

### Bài 9 — ORM có thay thế foreign key không?

Đã khai báo `@ManyToOne` trong entity thì có thể bỏ foreign key database không?

**Đáp án:** Không nên. Mapping ORM mô tả quan hệ cho provider; foreign key bảo vệ tính toàn vẹn cho mọi đường ghi vào database.

### Bài 10 — Nhận diện N+1

Một query lấy 50 order, rồi mỗi lần đọc customer lại phát một SELECT. Có thể có bao nhiêu query?

**Đáp án:** Có thể là 1 query lấy order cộng 50 query tải customer, tổng 51. Fetch join, entity graph, batch fetch hoặc projection có thể giảm số lần truy vấn.

### Bài 11 — Optimistic locking

Hai người cùng tải một entity có version 3. Người thứ nhất lưu thành version 4. Người thứ hai lưu bản version 3. Điều gì nên xảy ra?

**Đáp án:** Provider/DBMS cần phát hiện version không còn khớp và báo optimistic locking conflict thay vì âm thầm ghi đè thay đổi trước.

### Bài 12 — Quy tắc duy nhất

Ứng dụng SELECT kiểm tra email chưa tồn tại rồi INSERT. Hai request đồng thời cùng làm vậy. Cần bảo vệ ở đâu?

**Đáp án:** Dùng UNIQUE constraint/index trong DBMS. Ứng dụng vẫn có thể kiểm tra trước để phản hồi thân thiện, nhưng constraint xử lý race condition.

### Bài 13 — Pool quá lớn

Có 8 instance, mỗi instance pool tối đa 40 kết nối. Tổng số kết nối tối đa theo cấu hình ứng dụng là bao nhiêu?

**Đáp án:** 8 × 40 = 320, chưa tính kết nối từ job, DBA, monitoring hoặc dịch vụ khác. Cần so với giới hạn và khả năng DBMS.

### Bài 14 — Retry lỗi nào?

Một câu SQL sai cú pháp trả SQLSTATE class 42. Có nên retry tự động nhiều lần không?

**Đáp án:** Không. Lỗi cú pháp không tự hết khi retry. Chỉ retry các lỗi tạm thời/xung đột phù hợp và phải có giới hạn, backoff cùng idempotency.

### Bài 15 — JDBC và ORM trong cùng transaction

Một service dùng EntityManager cập nhật đơn hàng, rồi mở DriverManager Connection riêng để ghi audit. Có chắc hai thao tác cùng rollback không?

**Đáp án:** Không. Connection độc lập có thể dùng transaction riêng. Cần tích hợp JDBC với cùng transaction manager/connection của framework hoặc thiết kế một ranh giới transaction nhất quán.

## 19. Checklist trước khi đưa kết nối database vào vận hành

- [ ] JDBC driver tương thích với Java, DBMS và được quản lý dependency có phiên bản.
- [ ] DataSource/pool được cấu hình và đóng đúng vòng đời ứng dụng.
- [ ] Tổng giới hạn connection của mọi instance nằm trong ngân sách DBMS.
- [ ] Connection, Statement và ResultSet được đóng bằng try-with-resources.
- [ ] Không chia sẻ Connection giữa các request đồng thời.
- [ ] Giá trị đầu vào được bind bằng PreparedStatement hoặc parameter của ORM.
- [ ] Identifier động được kiểm soát bằng allowlist.
- [ ] Transaction có ranh giới ngắn, rõ và rollback khi bước cần thiết thất bại.
- [ ] Isolation level phù hợp DBMS và bất biến nghiệp vụ.
- [ ] Retry chỉ áp dụng cho lỗi có thể phục hồi; retry toàn transaction khi cần.
- [ ] ORM fetch plan đã được kiểm tra để tránh N+1 và tải dữ liệu dư.
- [ ] Constraint database bảo vệ các quy tắc toàn vẹn quan trọng.
- [ ] Credential được quản lý ngoài source code, role có quyền tối thiểu.
- [ ] TLS được cấu hình và xác minh theo yêu cầu môi trường.
- [ ] Schema được thay đổi bằng migration có phiên bản.
- [ ] Có timeout, log có chọn lọc, metric và trace cho connection/query.
- [ ] Integration/concurrency/load test chạy trên DBMS phù hợp với môi trường triển khai.

## 20. Tổng kết

JDBC, ORM và DBMS làm việc ở những lớp khác nhau nhưng phải phối hợp trong cùng một thiết kế truy cập dữ liệu:

1. **JDBC là API kết nối Java với database.** Driver triển khai API và giao tiếp với DBMS.
2. **DataSource và connection pool quản lý việc cấp phát kết nối.** Ứng dụng phải đóng tài nguyên đúng cách và giữ connection trong thời gian ngắn.
3. **PreparedStatement tách SQL khỏi giá trị đầu vào.** Bind parameter giúp chống SQL injection cho dữ liệu; identifier động cần allowlist.
4. **JDBC transaction và ORM transaction đều dựa trên transaction của DBMS.** Ranh giới commit/rollback, isolation và retry phải được thiết kế rõ.
5. **ORM ánh xạ object sang bảng và quản lý entity lifecycle.** Nó không thay thế SQL, constraint, index hay việc theo dõi truy vấn sinh ra.
6. **DBMS bảo vệ dữ liệu ở tầng lưu trữ.** Constraint, transaction, concurrency control, quyền truy cập, optimizer và recovery là những trách nhiệm cốt lõi.
7. **Ứng dụng chịu trách nhiệm điều phối nghiệp vụ và vận hành truy cập.** Credential, pool, timeout, migration, xử lý lỗi và quan sát phải được quản lý có chủ đích.

Một ứng dụng kết nối database tốt không chỉ là ứng dụng chạy được câu SELECT đầu tiên. Nó cần quản lý connection, transaction, truy vấn và lỗi đúng vòng đời; đồng thời để DBMS thực thi các bảo đảm toàn vẹn mà mọi client đều phải tuân theo. Hiểu rõ JDBC, ORM và trách nhiệm của database giúp xây dựng hệ thống Java dễ bảo trì, an toàn và hoạt động ổn định khi số lượng request tăng lên.
