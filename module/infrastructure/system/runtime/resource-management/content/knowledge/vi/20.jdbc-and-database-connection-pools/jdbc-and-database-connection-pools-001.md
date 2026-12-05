# Ownership của DataSource, Connection, Statement và ResultSet

## Vì sao JDBC cần ownership rõ ràng?

Một truy vấn JDBC có nhiều resource lồng nhau: ứng dụng lấy `Connection` từ `DataSource`, tạo `Statement` hoặc `PreparedStatement`, chạy SQL và nhận `ResultSet`. Mỗi resource có vòng đời riêng và phụ thuộc vào resource cha. Nếu quên đóng một `ResultSet`, `Statement` hoặc `Connection`, ứng dụng có thể giữ cursor, server-side statement, socket và connection pool slot lâu hơn cần thiết.

Trong ứng dụng dùng connection pool, `Connection` mà `DataSource.getConnection()` trả về thường là một **logical connection handle**. `Connection.close()` thường trả handle về pool để tái sử dụng; nó không nhất thiết đóng physical TCP connection tới database. Pool sở hữu physical connection và quyết định khi nào tạo, reset, evict hoặc đóng nó.

Mỗi resource cần một owner xác định:

- `DataSource`/pool có vòng đời gắn với application hoặc component.
- `Connection` được một operation/transaction mượn và phải được trả đúng lúc.
- `Statement` được tạo từ một connection và thuộc operation đang thực thi SQL.
- `ResultSet` được tạo từ statement và thuộc quá trình đọc kết quả.

Ownership rõ giúp tránh connection leak, cursor leak, dùng connection sau khi trả pool, chia sẻ JDBC object giữa thread và giữ transaction mở trong lúc chờ I/O khác.

## 1. Cây ownership và thứ tự vòng đời

```mermaid
flowchart TD
    A[Application / service lifecycle] --> B[DataSource / connection pool]
    B --> C[Physical DB connections]
    B --> D[Logical Connection lease]
    D --> E[Statement / PreparedStatement]
    E --> F[ResultSet]
    F --> G[Đọc và map rows]
    G --> H[Đóng ResultSet]
    H --> I[Đóng Statement]
    I --> J[Commit / rollback và đóng Connection]
    J --> K[Pool reset và tái sử dụng hoặc evict physical connection]
    A --> L[Shutdown pool sau khi ngừng nhận request]
```

Thông thường, thứ tự đóng là ngược thứ tự tạo: `ResultSet` → `Statement` → `Connection`. Khi kết thúc application, owner của pool mới đóng `DataSource`/pool sau khi các operation đang hoạt động đã được drain hoặc hủy theo chính sách shutdown.

### 1.1. Vai trò từng loại resource

| Resource | Ai tạo/cấp | Owner chịu trách nhiệm | Thời điểm đóng/trả |
|---|---|---|---|
| `DataSource` | Application/container/configuration | Application hoặc container quản lý pool | Khi service/application shutdown |
| Physical connection | Driver/pool | Connection pool | Khi evict, idle/max lifetime, lỗi hoặc pool shutdown |
| Logical `Connection` | `DataSource.getConnection()` | Operation/transaction mượn connection | Sau commit/rollback và khi không còn sử dụng |
| `Statement` | `Connection.createStatement()` | Operation tạo statement | Ngay sau khi thực thi và đọc kết quả xong |
| `PreparedStatement` | `Connection.prepareStatement()` | Operation tạo prepared statement | Khi không còn cần execute/reuse trong scope đó |
| `ResultSet` | `Statement.executeQuery()` | Code đọc kết quả | Khi đọc xong hoặc dừng sớm |

Một số JDBC driver tự đóng `ResultSet` hiện tại khi statement được đóng hoặc thực thi lại; đóng connection cũng đóng các statement liên quan. Đây là cơ chế đóng dây chuyền theo JDBC. Tuy vậy, code nên đóng từng resource bằng try-with-resources để vòng đời rõ, lỗi cleanup được quản lý và không phụ thuộc vào việc giữ resource cha lâu hơn cần thiết.

## 2. DataSource có vòng đời dài hơn request

`DataSource` là factory cấp connection. Trong ứng dụng server, thường tạo một instance dùng chung cho một cấu hình database và tái sử dụng qua nhiều request.

Không tạo `DataSource` hoặc connection pool mới trong mỗi request. Làm vậy sẽ:

- Tạo nhiều pool độc lập, khiến tổng connection vượt ngân sách database.
- Tăng TCP/TLS/authentication handshake và socket churn.
- Làm connection reuse kém.
- Gây khó khăn khi shutdown, theo dõi metric và phát hiện leak.

### 2.1. Ai đóng DataSource?

JDBC `DataSource` interface không định nghĩa `close()` như một method chuẩn. Vòng đời đóng pool phụ thuộc implementation/container:

- Nếu container/application server tạo và quản lý DataSource, container chịu trách nhiệm shutdown.
- Nếu ứng dụng tự tạo pool cụ thể, component sở hữu implementation đó phải gọi API shutdown/close của pool khi application dừng.
- Không gọi close pool từ repository hoặc request handler.

Ví dụ HikariCP:

```java
HikariDataSource dataSource = new HikariDataSource(config);
try {
    startApplicationServices(dataSource);
} finally {
    dataSource.close(); // Chỉ owner của pool gọi lúc shutdown.
}
```

Ví dụ này dùng API riêng của HikariCP; không thể áp dụng `close()` cho mọi implementation `DataSource`. Trong framework dependency injection, nên khai báo bean/lifecycle hook để framework đóng pool sau khi ngừng nhận request và chờ operation kết thúc.

### 2.2. Không nhầm DataSource với Connection

`DataSource` thường sống suốt đời service; `Connection` chỉ sống trong một operation hoặc transaction. Giữ một `Connection` trong field singleton để dùng lại qua nhiều request là lỗi thiết kế: connection có trạng thái transaction, isolation, auto-commit, warning, schema và cursor; nó không phải đối tượng dùng chung an toàn cho nhiều thread.

## 3. Connection là một lease từ pool

### 3.1. Lấy và trả connection

```java
try (Connection connection = dataSource.getConnection()) {
    // Dùng connection trong phạm vi operation này.
}
```

Khi `dataSource` là pool, `getConnection()` lấy một connection lease. `close()` trả logical connection về pool. Pool có thể:

- Kiểm tra connection còn hợp lệ.
- Rollback transaction chưa hoàn tất theo chính sách pool.
- Reset auto-commit, isolation, read-only, schema/catalog và state được pool quản lý.
- Trả physical connection về nhóm idle.
- Loại bỏ physical connection nếu lỗi hoặc đã quá tuổi.

Hành vi reset cụ thể phụ thuộc pool/driver. Code vẫn phải commit hoặc rollback rõ ràng; không dựa vào `close()` để quyết định kết quả transaction.

### 3.2. Không dùng connection sau close

Sau khi gọi `connection.close()`, logical handle đã được trả về pool. Không tiếp tục dùng nó, kể cả khi object Java vẫn còn reference. Pool có thể đã giao cùng physical connection cho operation khác qua một logical handle khác.

Không lưu `Connection`, `Statement` hoặc `ResultSet` vào cache, static field, singleton field hoặc trả chúng ra khỏi repository. Hãy trả dữ liệu đã map thành DTO/domain object, hoặc một abstraction streaming có ownership/lifecycle rõ ràng.

### 3.3. Connection không nên được chia sẻ giữa các thread

JDBC không cung cấp bảo đảm chung rằng một `Connection`, `Statement` hoặc `ResultSet` có thể được nhiều thread sử dụng đồng thời. Một connection có state chung: transaction, cursor, auto-commit, isolation và các lệnh đang thực thi. Hai thread dùng chung có thể xen kẽ statement, commit/rollback nhầm transaction hoặc làm đóng cursor của nhau.

Mỗi operation/transaction nên mượn connection riêng từ pool. Nếu cần phối hợp nhiều query trong cùng transaction, thực hiện tuần tự trên cùng connection trong một owner scope; không truyền connection cho task bất đồng bộ khác.

## 4. Statement và PreparedStatement thuộc Connection

`Statement` được tạo từ connection và dùng để thực thi SQL. `PreparedStatement` thêm parameter binding và thường là lựa chọn mặc định cho SQL có dữ liệu đầu vào.

```java
String sql = "SELECT id, email FROM customer WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return new Customer(resultSet.getLong("id"),
                    resultSet.getString("email"));
        }
        return null;
    }
}
```

Khi thoát scope, Java đóng `ResultSet`, sau đó `PreparedStatement`, rồi `Connection`. Đây là thứ tự phù hợp với quan hệ ownership.

### 4.1. Parameter binding và SQL injection

Không nối trực tiếp dữ liệu người dùng vào SQL:

```java
// Không an toàn: userInput có thể thay đổi cấu trúc SQL.
String sql = "SELECT * FROM customer WHERE email = '" + userInput + "'";
```

Dùng placeholder và bind parameter:

```java
String sql = "SELECT id, email FROM customer WHERE email = ?";
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, userInput);
    try (ResultSet resultSet = statement.executeQuery()) {
        // Map kết quả.
    }
}
```

Parameter binding tách dữ liệu khỏi cú pháp SQL. Placeholder thường dùng cho giá trị, không thay thế tên bảng, tên cột hoặc keyword; các phần SQL động như sort column cần allowlist.

### 4.2. Statement timeout và cancellation

`Statement.setQueryTimeout(seconds)` yêu cầu driver giới hạn thời gian thực thi statement theo contract JDBC. Giá trị `0` thường có nghĩa không giới hạn. Driver/database có thể khác nhau về mức độ hỗ trợ và cách hủy query.

`Statement.cancel()` cho phép một thread yêu cầu hủy statement đang thực thi nếu driver hỗ trợ. Cancellation là best-effort; sau khi cancel, cần đọc trạng thái lỗi, cleanup `ResultSet`/statement và kiểm tra connection có còn dùng được không. Không đóng toàn bộ `DataSource` để hủy một query.

## 5. ResultSet là cursor có vòng đời hữu hạn

`ResultSet` đại diện cho kết quả truy vấn và thường duy trì cursor ở driver/database. Nó phụ thuộc vào statement tạo ra nó; statement phụ thuộc connection.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT id, name FROM product WHERE active = ?")) {

    statement.setBoolean(1, true);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long id = resultSet.getLong("id");
            String name = resultSet.getString("name");
            processRow(id, name);
        }
    }
}
```

`next()` di chuyển cursor tới row kế tiếp; trả `false` khi hết kết quả. Không truy cập row sau khi result set đã đóng hoặc cursor đã được thay thế.

### 5.1. Không trả ResultSet ra ngoài repository

Đoạn code sau tạo lỗi ownership:

```java
ResultSet findRows() throws SQLException {
    Connection connection = dataSource.getConnection();
    PreparedStatement statement = connection.prepareStatement("SELECT ...");
    return statement.executeQuery(); // Connection/statement không còn owner rõ.
}
```

Caller không biết phải đóng những resource nào và có thể sử dụng result set sau khi connection đã bị đóng. Thay vào đó, map rows bên trong scope rồi trả DTO/list đã hoàn tất; với dữ liệu lớn, dùng streaming abstraction có `close()` rõ ràng và giữ toàn bộ connection/statement/result set cho đến khi consumer kết thúc.

### 5.2. Đóng ResultSet khi dừng đọc sớm

Nếu chỉ cần một vài row, vẫn phải đóng result set ngay khi đã đủ dữ liệu. `try-with-resources` đóng nó khi `break`, `return` hoặc exception thoát khỏi block.

Có thể dùng `Statement.setMaxRows()` để giới hạn số row driver trả theo contract; nhưng đây không phải giới hạn kích thước byte của từng row hoặc tổng payload. Cần giới hạn cả số row, kích thước cột lớn và tổng dữ liệu nếu query có thể trả dữ liệu lớn.

## 6. try-with-resources và xử lý exception

### 6.1. Đóng theo thứ tự ngược

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet resultSet = statement.executeQuery()) {
    while (resultSet.next()) {
        consume(resultSet);
    }
}
```

Java đóng resource theo thứ tự ngược với thứ tự khai báo. Khi `ResultSet` phụ thuộc `Statement` và `Statement` phụ thuộc `Connection`, thứ tự này phù hợp.

Nhiều driver cho phép đóng statement sẽ tự đóng result set hiện tại; đóng connection cũng đóng statement. Tuy nhiên, khai báo từng resource giúp ownership dễ đọc và đảm bảo cleanup ngay tại scope nhỏ nhất.

### 6.2. Exception khi close

`close()` có thể ném `SQLException`. Nếu thân `try` đã ném exception, lỗi khi close được giữ dưới dạng suppressed exception. Không nên bắt rồi bỏ qua mọi lỗi cleanup; cần log/metric có ngữ cảnh và quyết định connection có cần bị pool loại bỏ hay không.

Không giữ connection chỉ để thử close lại vô hạn. Với pool, gọi `Connection.close()` trả logical handle; nếu pool phát hiện physical connection lỗi, pool sẽ quyết định evict theo implementation.

### 6.3. Đừng tự quản lý close bằng nhiều finally lồng nhau nếu không cần

`try-with-resources` giảm nguy cơ quên đóng khi có nhiều đường return/exception. Nếu cần ownership chuyển qua callback/streaming API, hãy định nghĩa rõ ai gọi close và khi nào; không vừa để caller vừa để callee cùng nghĩ mình sở hữu resource.

## 7. Transaction và ownership của Connection

Transaction thuộc về một connection. Các statement thực thi trên connection đó tham gia cùng transaction khi auto-commit tắt.

### 7.1. Auto-commit

Connection JDBC mới thường mặc định `autoCommit=true`. Mỗi statement hoàn tất sẽ được commit như một transaction riêng theo semantics driver/database.

Khi cần nhiều câu SQL cùng thành công hoặc cùng rollback, tắt auto-commit, thực hiện các statement trên cùng connection rồi commit:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateInventory(connection, productId, quantity);
        insertOrder(connection, orderId, productId, quantity);
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

Nếu một bước thất bại, rollback trước khi connection được trả pool. Sau khi transaction kết thúc, `close()` trả connection lease về pool. Pool thường reset state như auto-commit khi trả về; cần kiểm tra cấu hình/implementation và không để trạng thái transaction rò rỉ sang borrower tiếp theo.

### 7.2. Không giữ transaction qua network call

Không gọi HTTP, gửi email, ghi object storage hoặc chờ message broker trong khi transaction database đang mở nếu có thể tránh. Transaction kéo dài giữ connection và có thể giữ row/table lock; downstream chậm sẽ làm database contention và pool exhaustion.

Mẫu thường tốt hơn:

1. Mở transaction ngắn, ghi trạng thái `PENDING` và outbox event.
2. Commit và trả connection về pool.
3. Worker thực hiện network call ngoài transaction.
4. Mở transaction mới để cập nhật kết quả nếu version/state còn hợp lệ.

Với workflow nhiều hệ thống, dùng outbox/saga/idempotency thay vì giữ JDBC connection trong suốt thời gian chờ remote.

### 7.3. Không chia sẻ transaction qua thread

Một transaction JDBC không tự lan sang thread mới. Nếu submit task sang executor trong khi connection đang ở transaction, task con không nên dùng connection đó đồng thời. Nếu task con cần query, nó phải có transaction/connection scope riêng và semantics commit độc lập.

Tránh tạo nested task chờ connection mới trong khi parent giữ connection lâu; pool nhỏ có thể bị starvation khi mọi connection đều bị parent giữ và parent chờ child lấy connection.

## 8. Streaming ResultSet và quản lý bộ nhớ

Query trả hàng triệu row không nên mặc định map toàn bộ vào một `List`. Streaming có thể giảm heap, nhưng giữ cursor, statement và connection lâu hơn.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT id, payload FROM event_log ORDER BY id")) {

    statement.setFetchSize(500); // Hint; driver có thể diễn giải khác nhau.

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            Event event = mapEvent(resultSet);
            process(event);
        }
    }
}
```

`setFetchSize()` là hint cho driver về số row nên lấy mỗi lần; không phải giới hạn tổng row và không bảo đảm mọi driver stream theo cùng cách. Một số driver cần cấu hình transaction/autocommit hoặc URL property riêng để dùng cursor/fetch streaming. Kiểm tra tài liệu database/driver đang triển khai.

### 8.1. Streaming giữ connection lâu hơn

Trong khi consumer xử lý từng row, connection vẫn được lease. Nếu `process(event)` gọi HTTP chậm hoặc chờ user input, connection và cursor có thể bị giữ lâu. Tách việc đọc batch nhỏ sang DTO/queue bounded rồi trả connection trước khi xử lý chậm, nếu semantics dữ liệu cho phép.

Không đọc nhanh toàn bộ kết quả vào một queue không giới hạn; queue sẽ thay thế heap list bằng backlog khác. Dùng bounded queue và backpressure.

### 8.2. Giới hạn kết quả

Áp dụng:

- Pagination/keyset pagination cho export lớn.
- Max rows hoặc page size.
- Max payload bytes và giới hạn cột BLOB/CLOB.
- Query timeout và overall deadline.
- Bounded downstream queue.
- Cancellation khi consumer không còn cần kết quả.

Offset pagination lớn có thể tốn chi phí database; keyset pagination thường phù hợp hơn khi duyệt dữ liệu tăng dần theo khóa ổn định.

## 9. Connection pool quản lý physical connection

Connection pool giữ sẵn physical connection và cấp logical handle cho borrower. Pool giúp tái sử dụng TCP/database session, nhưng là tài nguyên hữu hạn cần sizing.

Các cấu hình thường gặp:

| Cấu hình | Ý nghĩa |
|---|---|
| Maximum pool size | Số physical connection tối đa pool quản lý |
| Minimum idle | Số connection idle tối thiểu pool cố gắng duy trì |
| Connection/acquire timeout | Thời gian borrower chờ connection |
| Idle timeout | Tuổi idle trước khi connection có thể bị evict theo semantics pool |
| Max lifetime | Tuổi tối đa của physical connection |
| Validation/keepalive | Kiểm tra hoặc duy trì connection theo driver/pool |
| Leak detection threshold | Ngưỡng ghi cảnh báo khi connection bị mượn quá lâu ở pool có hỗ trợ |

Tên và semantics chính xác phụ thuộc pool. Không dùng `idleTimeout` như query timeout; không dùng `connectionTimeout` của pool như TCP connect timeout.

### 9.1. Tính pool size theo database budget

Database có giới hạn connection tổng. Phải trừ phần dành cho DBA/admin, replication, migration, monitoring, các service khác và safety headroom trước khi chia pool cho replica ứng dụng.

\[
C_{application}=C_{database}-C_{reserved}-C_{otherServices}-C_{headroom}
\]

\[
C_{perReplica}\le\left\lfloor\frac{C_{application}}{N_{maxReplicas}}\right\rfloor
\]

Ví dụ database cho phép 400 connection. Dành 40 cho admin/replication, 80 cho service khác và 40 headroom. Ứng dụng còn 240 connection. Nếu số replica tối đa (kể cả rollout surge) là 6, pool max sơ bộ không vượt 40 connection mỗi replica.

Đây là giới hạn tổng hợp. Nếu ứng dụng có nhiều `DataSource`, phải cộng pool size của tất cả datasource trên mỗi replica. Không cấu hình mỗi pool độc lập mà quên ngân sách DB chung.

### 9.2. Pool lớn hơn không phải lúc nào cũng nhanh hơn

Pool quá lớn có thể làm database chạy quá nhiều query đồng thời, tăng lock contention, context switching, memory và latency. Nếu database chỉ xử lý hiệu quả 40 query đồng thời, tăng pool lên 200 có thể làm tất cả chậm hơn.

Pool size cần dựa trên throughput, thời gian giữ connection, query mix, DB CPU/IO, lock wait và số replica. Theo dõi active/pending/idle và benchmark với tải thật.

### 9.3. Little's Law để ước lượng nhu cầu

Một ước lượng sơ bộ số connection đang được sử dụng:

\[
L=\lambda\times W
\]

Trong đó `λ` là số operation database hoàn tất mỗi giây và `W` là thời gian trung bình giữ connection (giây). Ví dụ 120 operation/giây, thời gian giữ connection trung bình 0,1 giây thì mức concurrent trung bình xấp xỉ 12 connection.

Đây không phải công thức chốt pool max. Cần cộng burst/headroom, xét p95/p99, transaction dài, query streaming, replica count và giới hạn DB. Giảm connection hold time thường hiệu quả hơn tăng pool vô hạn.

## 10. Timeout ở JDBC và connection pool

| Timeout | Giới hạn điều gì | Cấu hình thường gặp |
|---|---|---|
| Pool acquire timeout | Thời gian chờ lấy logical connection từ pool | `connectionTimeout` hoặc tương đương của pool |
| Login/connect timeout | Thời gian mở session/kết nối DB mới | `DataSource`/driver login timeout |
| Query timeout | Thời gian statement thực thi theo driver | `Statement.setQueryTimeout(seconds)` |
| Network timeout | Thời gian chờ phản hồi DB qua connection theo JDBC/driver | `Connection.setNetworkTimeout(executor, ms)` |
| Transaction timeout | Thời gian tối đa transaction được phép tồn tại | Framework/transaction manager hoặc DB policy |
| Idle timeout | Thời gian physical connection nằm idle trong pool | Pool setting |
| Max lifetime | Tuổi tối đa physical connection | Pool setting |

Các timeout này không thay thế nhau. Pool acquire timeout không giới hạn query sau khi connection đã được cấp; query timeout không giới hạn thời gian chờ connection từ pool.

### 10.1. Network timeout

`Connection.setNetworkTimeout(Executor, milliseconds)` được JDBC cung cấp để giới hạn thời gian connection hoặc object được tạo từ connection chờ phản hồi database theo contract. Driver phải hỗ trợ; timeout có thể khiến connection bị đánh dấu hỏng/đóng và không thể tái sử dụng.

Không dùng chung một executor đã shutdown cho network timeout. Cấu hình executor theo hướng dẫn driver/JDBC và kiểm thử hành vi khi timeout.

### 10.2. Query timeout và cancellation

`setQueryTimeout()` nhận giây nguyên; `0` thường có nghĩa không giới hạn. Một số driver chỉ gửi cancellation request tới database và server có thể mất thêm thời gian để dừng. Sau timeout/cancel, xử lý `SQLException`, rollback nếu transaction đang mở và trả connection theo đúng lifecycle.

### 10.3. Deadline tổng

Một request có thể mất thời gian ở pool acquire, query, đọc result set và xử lý kết quả. Dùng deadline tổng bằng monotonic clock; trước mỗi bước, tính phần thời gian còn lại và không bắt đầu query mới nếu deadline đã hết.

Nếu request bị hủy, gọi API cancellation phù hợp, đóng result set/statement và chỉ trả connection sau khi thao tác đã kết thúc theo driver contract. Không release connection lease chỉ vì caller ngừng chờ.

## 11. Connection leak và cách chẩn đoán

### 11.1. Connection leak là gì?

Connection leak xảy ra khi borrower lấy connection nhưng không trả nó về pool sau khi operation kết thúc. Các nguyên nhân phổ biến:

- Không đóng connection ở nhánh exception/return sớm.
- Giữ connection trong field hoặc cache.
- Trả `ResultSet` ra ngoài khiến connection phải sống lâu.
- Streaming consumer bị treo hoặc không đóng.
- Gọi network/CPU work lâu trong transaction.
- Bị block chờ lock trong khi giữ connection.
- Task bị cancel nhưng không cleanup statement/connection.
- Acquire connection thứ hai trong khi giữ connection thứ nhất rồi chờ task khác.

Khi pool hết connection, request mới chờ acquire timeout dù database có thể vẫn khỏe. Pool metrics cho thấy active/leased chạm max và pending tăng.

### 11.2. Leak detection threshold

Một số pool như HikariCP hỗ trợ leak detection threshold để ghi cảnh báo khi connection được mượn lâu hơn ngưỡng. Đây là công cụ chẩn đoán, không phải cơ chế tự động reclaim connection.

Một query hợp lệ hoặc streaming transaction dài cũng có thể vượt threshold và tạo cảnh báo giả. Hãy kiểm tra stack trace nơi borrow, thời gian giữ connection và hoạt động thực tế trước khi kết luận leak.

### 11.3. Metric nên theo dõi

| Metric | Dấu hiệu |
|---|---|
| Active/leased connections | Số connection đang được borrower giữ |
| Idle connections | Số physical connection sẵn sàng |
| Pending threads/acquire | Request đang chờ pool |
| Acquire latency/timeout | Pool thiếu capacity hoặc connection hold quá lâu |
| Connection usage duration | Operation nào giữ connection lâu |
| Query duration/timeout | Database xử lý chậm |
| Transaction age | Transaction mở quá lâu |
| Leak detection warnings | Borrower vượt ngưỡng giữ connection |
| Physical create/close/evict | Churn hoặc connection hỏng |
| DB active sessions/lock wait | Phân biệt pool nhỏ với database contention |

Không chỉ nhìn active connection. Kết hợp pending, idle, acquisition latency, query latency và database session/lock metrics để tìm nguyên nhân.

## 12. Những lỗi ownership thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Tạo pool mỗi request | Nhiều physical connection và socket churn | DataSource singleton/application lifecycle |
| Đóng DataSource trong repository | Làm hỏng pool dùng chung | Chỉ owner/container shutdown pool |
| Không đóng Connection | Pool exhaustion | try-with-resources ở operation boundary |
| Không đóng Statement/ResultSet | Cursor/driver resource bị giữ | Scope lồng nhau, đóng theo thứ tự ngược |
| Dùng Connection sau close | Logical handle đã được trả cho pool | Không để resource thoát khỏi owner scope |
| Chia sẻ Connection giữa thread | Transaction/cursor/state bị xen kẽ | Một connection cho một operation/transaction |
| Trả ResultSet ra ngoài | Caller không kiểm soát connection lifetime | Map DTO hoặc streaming scope có close rõ |
| Dựa vào close để tự commit | Transaction outcome không rõ | Commit/rollback rõ ràng |
| Giữ transaction qua HTTP | Giữ connection/row lock lâu | Transaction ngắn, outbox/saga |
| Pool max theo thread count | DB bị quá tải và contention tăng | Sizing theo DB budget và measured hold time |
| Nhầm acquire timeout với query timeout | Query vẫn có thể chạy lâu | Cấu hình riêng từng phase |
| Nghĩ leak detector tự thu hồi connection | Pool vẫn có thể cạn | Sửa ownership/cleanup; dùng warning để tìm call site |

## 13. Checklist review JDBC ownership

Trước khi merge code truy cập database, hãy kiểm tra:

1. Ai sở hữu DataSource và ai đóng pool khi shutdown?
2. DataSource/pool có được reuse thay vì tạo theo request không?
3. Mỗi `getConnection()` có một try-with-resources hoặc owner scope tương đương không?
4. `Connection` có bị lưu vào field, cache hoặc truyền sang thread khác không?
5. Statement/PreparedStatement có được đóng sau operation không?
6. ResultSet có được đóng và không thoát khỏi connection scope không?
7. Transaction có commit/rollback rõ trước khi trả connection không?
8. Có gọi network, chờ lock hoặc CPU work lâu trong transaction không?
9. Query/streaming có giới hạn rows, payload, fetch size và deadline không?
10. Pool acquire, login/connect, query và network timeout có được phân biệt không?
11. Pool max của mọi datasource trên mọi replica có nằm trong DB connection budget không?
12. Có theo dõi active/idle/pending, acquisition latency, transaction age và leak warning không?
13. Cancellation có đóng statement/result set và chỉ trả connection sau khi driver kết thúc thao tác không?
14. Đã test exception, early return, timeout, rollback, shutdown và pool exhaustion chưa?

## Kết luận

`DataSource`/pool thuộc application hoặc container lifecycle; `Connection` là lease thuộc một operation/transaction; `Statement` thuộc connection; `ResultSet` thuộc statement. Hãy đóng resource theo thứ tự ngược bằng try-with-resources, map dữ liệu trước khi trả khỏi scope và không chia sẻ JDBC object giữa các thread. Với pool, `Connection.close()` thường trả logical handle về pool thay vì đóng physical socket.

Commit/rollback transaction rõ ràng, giữ transaction ngắn, không gọi network khi đang giữ connection, giới hạn streaming và query, đồng thời sizing tất cả pool theo ngân sách database ở số replica tối đa. Theo dõi active/idle/pending, acquisition latency, query/transaction duration và leak warning để phát hiện pool exhaustion. Ownership rõ ràng giúp connection, cursor và physical session được thu hồi đúng lúc, tránh rò rỉ và giữ ổn định tài nguyên runtime.
