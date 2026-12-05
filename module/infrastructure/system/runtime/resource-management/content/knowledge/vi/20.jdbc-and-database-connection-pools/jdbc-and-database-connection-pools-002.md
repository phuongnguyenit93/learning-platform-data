# Đóng Connection logic và trả connection về pool

Trong ứng dụng dùng JDBC connection pool, một lời gọi `dataSource.getConnection()` thường không tạo một TCP connection mới tới database. Pool cấp cho ứng dụng một logical connection đại diện cho một physical connection đang được pool quản lý. Khi ứng dụng gọi `Connection.close()`, wrapper thường kết thúc lần mượn hiện tại, dọn trạng thái cần thiết và trả physical connection về pool để request khác sử dụng.

Vì vậy, `close()` là một phần bắt buộc của vòng đời connection. Nếu quên close, connection bị giữ ở trạng thái active dù query đã xong; pool dần hết connection và request mới phải chờ hoặc timeout. Nếu đóng sai ownership, ứng dụng có thể đóng pool dùng chung hoặc làm connection bị trả về khi task khác vẫn đang sử dụng.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm ở đây là phân biệt logical connection với physical connection và trả connection về pool đúng thời điểm.

## 1. Logical connection và physical connection

Khi dùng JDBC trực tiếp, không có pool:

~~~text
Application
    |
    | DriverManager / DataSource
    v
JDBC Connection
    |
    v
Database socket/session
~~~

Khi dùng pool:

~~~text
Application
    |
    | dataSource.getConnection()
    v
Logical Connection / Proxy
    |
    v
Connection Pool
    |
    +---- Physical JDBC Connection A ---- Database session
    |
    +---- Physical JDBC Connection B ---- Database session
    |
    +---- Physical JDBC Connection C ---- Database session
~~~

Pool giữ các physical connection và cấp một logical handle cho borrower. Handle có thể là proxy/wrapper chặn các lời gọi như close, commit, rollback, setAutoCommit và tạo Statement.

| Khái niệm | Ý nghĩa | Ai quản lý vòng đời |
|---|---|---|
| Logical connection | Handle ứng dụng nhận khi borrow từ pool | Code mượn connection phải close |
| Physical connection | Kết nối/session thực tới database | Pool/driver quản lý |
| DataSource/pool | Factory và bộ quản lý các physical connection | Application/container quản lý |
| Statement/ResultSet | Resource được tạo từ connection | Code sử dụng phải đóng |

Khi dùng pool, `connection.close()` thường không đóng socket database ngay. Nó trả logical connection về pool. Khi không dùng pool, close thường đóng kết nối vật lý hoặc giải phóng resource do driver quản lý.

Không nên suy luận implementation chỉ từ kiểu `Connection` vì proxy và wrapper vẫn triển khai interface JDBC chuẩn. Ứng dụng nên tuân thủ contract: borrower luôn close handle sau khi dùng; pool chịu trách nhiệm quyết định giữ lại hay loại bỏ physical connection.

## 2. Vì sao phải close ngay sau khi hoàn tất?

Connection là tài nguyên hữu hạn. Một physical connection có thể giữ:

- Database session và server-side state.
- Socket/file descriptor ở process ứng dụng và database.
- Transaction, lock hoặc snapshot đang hoạt động.
- Prepared statement/cache/session state.
- Bộ nhớ trong driver và pool.
- Một slot trong giới hạn concurrency của database.

Giả sử pool có 20 connection. Nếu 20 request cùng borrow connection và quên close, request thứ 21 không thể lấy connection dù 20 query trước đã hoàn tất. Ứng dụng có thể thấy pending borrower tăng, acquire latency cao và lỗi timeout.

Close sớm sau khi xong phần việc database giúp pool tái sử dụng connection và giảm thời gian giữ transaction/lock. Không giữ connection trong lúc gọi HTTP, gửi message, chờ queue hoặc thực hiện tính toán dài nếu công việc đó không cần database.

## 3. Dùng try-with-resources

Đây là cách mặc định để đảm bảo logical connection được close trên cả đường thành công và exception:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "select id, name from customer where id = ?")) {
    statement.setLong(1, customerId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return new Customer(
                    resultSet.getLong("id"),
                    resultSet.getString("name"));
        }
    }
}
~~~

Khi thoát khỏi block, Java đóng ResultSet, PreparedStatement và Connection theo thứ tự ngược với thứ tự khai báo. Nếu câu lệnh hoặc mapping ném exception, các resource vẫn được đóng. Nếu nhiều thao tác close cùng ném exception, exception chính được giữ và lỗi cleanup được thêm vào suppressed exceptions.

Khai báo nhiều resource trong cùng try-with-resources giúp thứ tự lifetime rõ ràng. Nếu ResultSet cần dùng sau block, phải chuyển dữ liệu cần thiết thành object độc lập trước khi đóng; không trả một ResultSet hoặc stream phụ thuộc connection đã được trả về pool.

### 3.1. Đóng theo thứ tự ownership

Thông thường:

1. Đóng ResultSet sau khi đọc xong.
2. Đóng Statement/PreparedStatement.
3. Đóng Connection để trả lease về pool.

Đóng connection thường kéo theo việc đóng các Statement và ResultSet còn gắn với nó theo JDBC contract/driver behavior. Tuy vậy, vẫn nên đóng resource con rõ ràng để thể hiện lifetime và tránh giữ cursor/server-side resource lâu hơn cần thiết.

Không đóng DataSource/pool trong request handler. DataSource dùng chung thuộc application lifecycle, không thuộc một request.

## 4. Transaction phải kết thúc trước khi close

Với connection có auto-commit bật, mỗi statement thường được commit riêng theo quy tắc của driver/database. Khi tắt auto-commit, ứng dụng đang điều khiển transaction và cần commit hoặc rollback rõ ràng.

Không dựa vào hành vi mặc định của pool khi connection được close với transaction chưa kết thúc. Kết quả khi close một connection có transaction đang hoạt động có thể phụ thuộc implementation; pool thường rollback để tránh đưa transaction dang dở cho borrower tiếp theo, nhưng ứng dụng phải tự quản lý transaction đúng cách.

### 4.1. Commit khi thành công, rollback khi lỗi

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateAccount(connection, fromId, -amount);
        updateAccount(connection, toId, amount);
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
~~~

Ví dụ rút gọn để minh họa transaction boundary. Trong code production, cần xác định rõ exception nghiệp vụ nào phải rollback, xử lý lỗi commit không rõ kết quả và không retry transaction không idempotent một cách mù quáng. try-with-resources vẫn close logical connection sau khi transaction đã commit hoặc rollback.

### 4.2. Không giữ transaction qua công việc bên ngoài database

Tránh:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    updateOrder(connection);
    callRemotePaymentService();
    publishMessage();
    connection.commit();
}
~~~

HTTP call hoặc message publish có thể chậm, timeout hoặc retry trong khi connection và transaction vẫn bị giữ. Điều này làm giảm pool capacity và có thể giữ database locks lâu.

Ưu tiên transaction ngắn: ghi thay đổi cần thiết, commit, close connection, rồi thực hiện phần việc bên ngoài. Nếu cần đảm bảo event được publish cùng transaction, cân nhắc transactional outbox hoặc một giao thức idempotent phù hợp thay vì giữ connection trong lúc chờ broker.

## 5. Reset trạng thái trước khi trả về pool

Một connection có trạng thái session. Borrower có thể thay đổi:

- Auto-commit.
- Transaction isolation.
- Read-only mode.
- Catalog/schema.
- Holdability.
- Network timeout.
- Client info hoặc session variables theo driver.
- Warning, savepoint hoặc trạng thái transaction.

Nếu trạng thái của borrower trước bị rò sang borrower sau, request tiếp theo có thể chạy ở isolation level sai, read-only ngoài ý muốn hoặc schema không đúng.

Pool thường chụp trạng thái ban đầu và reset một số thuộc tính khi logical connection close. Danh sách chính xác phụ thuộc pool, driver và cấu hình. Không giả định mọi session variable tùy biến đều được reset tự động.

### 5.1. Không tự reset tùy tiện sau khi close

Không gọi setter trên logical connection sau khi đã close. Một số wrapper sẽ ném SQLException; một số implementation có thể không còn đại diện cho physical connection đã mượn.

Nếu ứng dụng thay đổi schema/session variable, hãy khôi phục trong phạm vi connection còn được mượn, hoặc dùng cơ chế reset/init SQL mà pool hỗ trợ. Xác minh hành vi bằng tài liệu của pool và integration test với driver thực tế.

### 5.2. Transaction state cần được xử lý trước

Reset auto-commit không thay thế rollback. Nếu transaction đang mở, việc chuyển auto-commit hoặc close có thể có semantics khác nhau theo driver. Quy trình an toàn là kết thúc transaction bằng commit/rollback tường minh rồi mới close.

Không trả connection về pool trong trạng thái transaction dang dở, kể cả khi pool có cơ chế rollback phòng vệ.

## 6. Connection pool quản lý việc trả connection như thế nào?

Một pool thường có các trạng thái/nhóm:

- **Idle:** physical connection sẵn sàng cho borrower.
- **Active/in-use:** connection đang được một borrower sử dụng.
- **Pending borrowers:** thread đang chờ connection.
- **Evicted/broken:** physical connection cần loại bỏ và tạo lại.

Luồng cơ bản:

~~~text
getConnection()
      |
      v
Pool cấp logical handle
      |
      v
Application dùng connection
      |
      v
Connection.close()
      |
      v
Pool thu hồi logical handle
      |
      +---- reset state + kiểm tra connection ----> Idle
      |
      +---- connection hỏng/không hợp lệ ---------> Evict physical connection
~~~

Khi borrower gọi close, pool có thể:

1. Đánh dấu logical handle đã đóng để borrower không dùng tiếp.
2. Kiểm tra transaction hoặc rollback nếu cần theo implementation.
3. Reset trạng thái connection mà pool quản lý.
4. Clear warning/statement state và giải phóng resource phụ.
5. Trả physical connection về idle queue nếu hợp lệ.
6. Đánh thức borrower đang chờ.

Đây là mô hình khái niệm. Thứ tự và chi tiết reset phụ thuộc pool. Nếu reset thất bại hoặc connection bị đánh dấu broken, pool thường loại physical connection thay vì tái sử dụng.

## 7. Không đóng nhầm DataSource hoặc pool

DataSource thường được tạo một lần ở application/container scope và được nhiều request/repository dùng chung. Một request chỉ mượn Connection:

~~~java
try (Connection connection = dataSource.getConnection()) {
    performQuery(connection);
}
~~~

Không tạo pool rồi đóng nó trong mỗi request, cũng không gọi API close riêng của implementation sau mỗi query. Interface `DataSource` chuẩn không triển khai `AutoCloseable` nói chung; một số pool có phương thức close riêng. Chỉ application shutdown coordinator hoặc component sở hữu pool mới gọi API đó.

Khi shutdown:

1. Ngừng nhận request/job mới.
2. Chờ borrower đang hoạt động kết thúc trong deadline.
3. Xử lý task bị hủy và transaction đang mở.
4. Đóng pool theo API của implementation.
5. Ghi nhận connection còn active hoặc shutdown timeout.

Không đóng pool khi request khác vẫn đang mượn connection.

## 8. Connection không phải object dùng chung tùy ý giữa các thread

JDBC Connection thường đại diện cho một session có transaction và state mutable. JDBC không bảo đảm mọi driver cho phép nhiều thread dùng đồng thời cùng một Connection an toàn.

Quy tắc thực tế:

- Mỗi đơn vị công việc/transaction borrow một connection riêng.
- Dùng connection trên một thread/task tại một thời điểm.
- Không lưu connection vào static field hoặc singleton dùng chung.
- Không truyền connection sang callback bất đồng bộ rồi close ở thread khác trước khi callback hoàn tất.
- Không để task con tiếp tục dùng connection sau khi task cha đã trả về pool.

Nếu một công việc bất đồng bộ cần DB, task đó nên tự borrow/close connection trong scope riêng. Không truyền một logical connection qua nhiều executor task nếu không có giao thức ownership và transaction rõ ràng.

## 9. Không giữ Connection trong lúc chờ network hoặc queue

Một connection đang active làm giảm pool capacity kể cả khi thread không chạy query. Ví dụ:

~~~java
try (Connection connection = dataSource.getConnection()) {
    Customer customer = loadCustomer(connection, id);
    waitForRemoteService();
    writeAuditRecord(connection, customer);
}
~~~

Nếu remote service chậm, connection vẫn bị giữ. Với nhiều request, pool có thể hết connection dù database query rất nhanh.

Tách công việc:

~~~java
Customer customer;
try (Connection connection = dataSource.getConnection()) {
    customer = loadCustomer(connection, id);
}

waitForRemoteService();

try (Connection connection = dataSource.getConnection()) {
    writeAuditRecord(connection, customer);
}
~~~

Việc tách transaction có thể thay đổi semantics nhất quán dữ liệu. Nếu nghiệp vụ cần snapshot nhất quán, hãy thiết kế transaction boundary, optimistic version check hoặc outbox rõ ràng; không giữ connection xuyên network wait chỉ để tránh thiết kế consistency.

## 10. Statement và ResultSet cũng cần đóng

Connection close không phải lý do để bỏ qua cleanup resource con. Statement có thể giữ server cursor, prepared statement, result set, buffer hoặc protocol state.

Dùng nested try-with-resources:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement("select id from orders")) {
    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processId(resultSet.getLong(1));
        }
    }
}
~~~

Với batch/update, đóng statement ngay sau khi hoàn tất. Không lưu ResultSet vào field hoặc trả ResultSet ra khỏi repository layer; chuyển thành DTO/domain object độc lập trong lúc connection còn mở.

## 11. Phân biệt close, abort và pool eviction

Các thao tác có mục đích khác nhau:

| Thao tác | Ý nghĩa |
|---|---|
| `Connection.close()` | Kết thúc logical handle; với pool thường trả lease về pool |
| `Connection.abort(executor)` | Yêu cầu hủy connection theo JDBC API; pool/driver có thể loại bỏ physical connection |
| Pool eviction | Pool loại một physical connection khỏi tập tái sử dụng |
| DataSource/pool close | Đóng lifecycle của pool và các connection do pool quản lý |

Không dùng `abort()` như cách trả connection bình thường. Nó dành cho tình huống cần hủy connection; semantics cụ thể phụ thuộc driver/pool. Không gọi API vendor để đóng physical connection bên dưới proxy vì có thể phá bookkeeping của pool.

Nếu connection gặp lỗi mạng hoặc SQLState cho thấy session đã hỏng, để pool/driver đánh dấu broken theo integration phù hợp. Nếu ứng dụng tự unwrap physical connection rồi đóng trực tiếp, logical handle có thể vẫn được pool coi là active hoặc idle trong khi socket đã mất.

## 12. `isClosed()` không phải kiểm tra connection còn sống

`Connection.isClosed()` thường phản ánh logical handle đã được đóng hay chưa. Nó không phải phép kiểm tra toàn diện xem database session còn hoạt động hoặc network path có khỏe không.

`Connection.isValid(timeout)` là API JDBC để kiểm tra connection validity trong timeout, nhưng có thể phát sinh network/database work và behavior phụ thuộc driver. Pool thường có validation mechanism riêng như test query hoặc JDBC validation. Không gọi validation trước mọi query một cách thủ công nếu pool đã quản lý việc này.

Không giữ connection lâu rồi liên tục kiểm tra `isClosed()` để quyết định tái sử dụng. Mượn connection cho đúng scope, xử lý SQLException, close và để pool quản lý physical lifecycle.

## 13. Timeout và giới hạn thời gian giữ connection

Có nhiều loại timeout khác nhau:

| Timeout | Kiểm soát điều gì |
|---|---|
| Connection acquisition timeout | Thời gian chờ pool cấp logical connection |
| Statement/query timeout | Thời gian statement được phép thực thi theo driver/database |
| Network/socket timeout | Thời gian chờ hoạt động mạng theo driver |
| Transaction timeout | Thời gian transaction được phép tồn tại theo framework/database |
| Pool max lifetime | Tuổi tối đa của physical connection trước khi pool thay thế |
| Leak detection threshold | Ngưỡng cảnh báo một connection được giữ quá lâu |

Không nhầm leak detection threshold với timeout tự động đóng connection. Nhiều pool chỉ log cảnh báo khi connection được giữ quá lâu; chúng không nhất thiết thu hồi connection đang được ứng dụng sử dụng.

Đặt acquisition timeout để request không chờ vô hạn khi pool cạn. Đặt query/network timeout phù hợp và bảo đảm exception path rollback/close. Theo dõi thời gian giữ connection (borrow duration), không chỉ thời gian query.

## 14. Connection leak và cách phát hiện

Connection leak xảy ra khi code borrow connection nhưng không trả về pool đúng lúc. Nguyên nhân:

- Không dùng try-with-resources.
- Có return sớm hoặc exception path bỏ qua close.
- Callback giữ connection sau khi request hoàn tất.
- Connection được lưu trong field/static collection.
- Task bị cancel nhưng resource cleanup không chạy.
- Transaction chờ remote call hoặc queue quá lâu.
- Unwrap/đóng physical connection làm pool mất dấu handle.

Metric quan trọng:

- Active, idle và total connections.
- Pending borrowers và acquisition timeout count.
- Acquire latency p50/p95/p99.
- Borrow duration và số connection vượt leak threshold.
- Connection creation/destroy/eviction rate.
- Query/transaction duration.
- Số lần rollback khi close hoặc reset state thất bại nếu pool cung cấp.

Nếu active connection luôn gần max pool size trong khi database query time thấp, hãy tìm thời gian giữ connection ngoài query. Thread dump có thể cho thấy thread đang chờ HTTP, queue, lock hoặc future trong khi vẫn giữ connection.

## 15. Xử lý connection không hợp lệ hoặc close thất bại

`close()` có thể ném SQLException. Không bỏ qua lỗi này một cách im lặng vì pool có thể không nhận lại được logical handle hoặc cleanup physical connection có vấn đề.

Trong try-with-resources, nếu query đã ném exception và close cũng lỗi, lỗi close sẽ được gắn vào suppressed exceptions. Khi log, ghi cả exception chính và suppressed exceptions.

Nếu close lỗi:

1. Giữ nguyên exception chính của nghiệp vụ/query.
2. Ghi log close failure và SQLState/vendor code.
3. Để pool/driver xử lý eviction theo contract.
4. Không tự gọi close/abort nhiều lần qua physical handle đã unwrap.
5. Theo dõi active count và pool pending sau sự cố.

Không retry close vô hạn. Việc gọi close nhiều lần trên wrapper khác nhau có semantics khác nhau; để một owner chịu trách nhiệm cleanup đúng một lần.

## 16. Ví dụ repository trả DTO, không trả JDBC resource

Repository nên giữ Connection, Statement và ResultSet bên trong method:

~~~java
public Optional<Customer> findById(long id) throws SQLException {
    String sql = "select id, name from customer where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);

        try (ResultSet resultSet = statement.executeQuery()) {
            if (!resultSet.next()) {
                return Optional.empty();
            }

            Customer customer = new Customer(
                    resultSet.getLong("id"),
                    resultSet.getString("name"));
            return Optional.of(customer);
        }
    }
}
~~~

Method trả object độc lập với connection. Khi caller nhận DTO, connection đã được close logical và trả về pool. Caller không thể vô tình giữ ResultSet hoặc session state.

Nếu cần streaming nhiều dòng, API phải thể hiện rõ lifetime: stream/iterator sở hữu connection và caller bắt buộc close nó. Có thể dùng callback-scoped API để việc tiêu thụ diễn ra bên trong resource scope; tránh trả một stream lazy không có cơ chế close rõ ràng.

## 17. Những sai lầm thường gặp

1. **Nghĩ `Connection.close()` luôn đóng physical socket:** với pool, nó thường trả logical handle về pool.
2. **Không close vì nghĩ pool tự thu hồi:** pool không thể tái sử dụng lease vẫn đang active.
3. **Đóng DataSource trong mỗi request:** phá pool dùng chung.
4. **Close trước khi async callback kết thúc:** task khác dùng handle đã trả về pool.
5. **Không commit/rollback trước close:** để transaction dang dở và dựa vào implementation-specific cleanup.
6. **Giữ connection khi gọi HTTP hoặc chờ queue:** làm pool cạn dù DB rảnh.
7. **Chia sẻ một Connection giữa nhiều thread:** race transaction và session state.
8. **Trả ResultSet/Statement ra khỏi repository:** resource sống lâu hơn connection scope.
9. **Dùng `isClosed()` như health check:** logical state không chứng minh network/session còn khỏe.
10. **Dùng leak detection như auto-reclaim:** nhiều pool chỉ cảnh báo.
11. **Unwrap và đóng physical connection trực tiếp:** phá quản lý của pool.
12. **Bỏ qua SQLException từ close:** che dấu lỗi cleanup/eviction.
13. **Tăng max pool size để chữa leak:** tăng áp lực lên database và chỉ trì hoãn cạn pool.
14. **Đặt timeout chỉ ở query:** acquisition và thời gian giữ connection vẫn có thể quá dài.

## 18. Checklist trả connection về pool

- Mỗi lần `getConnection()` có đúng một owner chịu trách nhiệm close.
- Connection được dùng trong scope ngắn của một đơn vị công việc/transaction.
- try-with-resources bao phủ Connection, Statement và ResultSet.
- Commit khi thành công, rollback khi thất bại trước khi close.
- Không dựa vào pool reset để thay cho transaction management.
- Không giữ connection trong lúc chờ network, queue hoặc task khác.
- Không truyền connection sang callback sau khi owner đã close.
- Không chia sẻ một connection giữa các thread.
- Không đóng DataSource/pool từ request/repository.
- Không unwrap và đóng physical connection bên dưới pool.
- Acquisition/query/network timeout được phân biệt và cấu hình phù hợp.
- Theo dõi active/idle/pending, acquire latency và borrow duration.
- Leak detection được hiểu là cảnh báo theo implementation, không mặc định là auto-close.
- Close failure và suppressed exception được ghi nhận.
- Load test xác nhận connection được trả về pool sau cả success, exception, rollback và cancellation.

Đóng logical connection đúng lúc là thao tác trả lại một lease tài nguyên hữu hạn. Khi borrower dùng try-with-resources, kết thúc transaction rõ ràng, đóng resource con, không giữ connection qua công việc bên ngoài database và để pool quản lý physical connection, ứng dụng tránh được pool exhaustion và giảm thời gian giữ socket/session/transaction.
