# Tách connection acquisition timeout, query timeout và transaction timeout

Một thao tác JDBC có thể chờ ở nhiều giai đoạn: chờ lấy connection từ pool, tạo kết nối vật lý đến database, chờ database thực thi SQL, chờ network trả dữ liệu và hoàn tất transaction. Các khoảng chờ này giữ những tài nguyên khác nhau. Một request có thể hết thời gian chờ lấy connection dù database vẫn khỏe; một query có thể chạy lâu dù connection đã được cấp ngay; một transaction có thể vượt deadline vì gồm nhiều query, lock wait và thời gian xử lý giữa các query.

Vì vậy, không dùng một timeout duy nhất để thay thế tất cả. Connection acquisition timeout bảo vệ hàng chờ lấy connection; connect timeout bảo vệ việc tạo kết nối vật lý mới; query timeout giới hạn thời gian thực thi một statement theo khả năng của JDBC driver; transaction timeout giới hạn ngân sách của một đơn vị giao dịch theo transaction manager hoặc cấu hình database. Network timeout và application deadline bổ sung các giới hạn khác. Cần phối hợp chúng để tránh giữ connection, thread và transaction quá lâu.

## 1. Vòng đời một thao tác JDBC

Một request truy cập database thường đi qua các bước:

~~~text
Application admission
       |
       v
Get connection from DataSource
       |
       +---- wait for pool lease
       |
       +---- create physical DB connection if needed
       |           |
       |           +---- DNS / TCP / TLS / authentication
       |
       v
Begin or join transaction
       |
       v
Create and execute Statement
       |
       +---- wait for DB execution / locks
       |
       +---- fetch ResultSet over network
       |
       v
Commit or rollback
       |
       v
Close ResultSet / Statement / Connection
       |
       v
Return connection lease to pool
~~~

Một số bước có thể được thư viện gộp hoặc thực hiện lười. Ví dụ, pool có thể chỉ tạo physical connection khi cần; transaction manager có thể bắt đầu transaction khi connection được lấy hoặc khi câu SQL đầu tiên chạy. Tuy vậy, các loại timeout vẫn có mục tiêu riêng.

## 2. Phân biệt các timeout

| Timeout | Bảo vệ giai đoạn | Cấu hình thường nằm ở | Không thay thế |
| --- | --- | --- | --- |
| Connection acquisition timeout | Chờ lấy connection lease từ pool | Connection pool | Query execution, transaction duration |
| Connect timeout | Tạo physical connection mới đến DB | JDBC driver / DataSource | Chờ connection đang được giữ trong pool |
| Query timeout | Thực thi một Statement | JDBC Statement và driver | Tổng thời gian nhiều query hoặc toàn transaction |
| Network timeout | Chờ DB phản hồi một request qua network | JDBC Connection / driver | Pool acquisition hoặc nghiệp vụ end-to-end |
| Lock wait timeout | Chờ row/table/database lock | Database | Pool acquisition hoặc mọi loại query time |
| Transaction timeout | Tổng ngân sách của transaction | Transaction manager hoặc DB | Chắc chắn hủy mọi I/O đang chạy ở client |
| Application deadline | Toàn bộ công việc nghiệp vụ | Application | Tự động dừng operation nếu không có cancellation |

Tên option có thể khác nhau giữa các pool, driver, transaction manager và database. Khi cấu hình, cần đọc đúng API và phiên bản đang dùng.

## 3. Connection acquisition timeout

Connection acquisition timeout là thời gian tối đa caller chờ một connection khả dụng từ DataSource hoặc pool. Trong JDBC, ứng dụng thường lấy connection bằng DataSource.getConnection(). API DataSource chuẩn không có tham số Duration chung cho mỗi lần lấy connection; cách đặt timeout thường phụ thuộc pool implementation.

### 3.1. Vì sao phải chờ connection?

Pool có thể không cấp connection ngay vì:
- Tất cả connection đang được request khác mượn.
- Connection đang được tạo mới.
- Connection cũ đang được kiểm tra hoặc loại bỏ.
- Pool đạt maximum size.
- Connection bị giữ lâu do transaction hoặc ResultSet chưa đóng.
- Database không chấp nhận thêm connection.
- Pool đang phục hồi sau network failure.

Nếu pool không còn connection idle và không thể tạo thêm, caller sẽ chờ đến khi có connection được trả hoặc acquisition timeout hết hạn.

### 3.2. Acquisition timeout khác connect timeout

Giả sử pool có 20 connection:
- Nếu cả 20 connection đang được mượn, request thứ 21 phải chờ một lease được trả. Đây là pool acquisition wait.
- Nếu pool còn capacity và cần mở physical connection mới nhưng DB không phản hồi TCP connect, đây là connect phase.
- Nếu pool không cho tạo connection mới vì đã đạt max size, tăng connect timeout không giúp request thứ 21 lấy được connection.

Tùy implementation, thời gian tạo physical connection có thể nằm trong khoảng thời gian caller đang chờ lấy connection. Tuy nhiên, pool acquisition timeout và driver connect timeout vẫn là hai giới hạn khác nhau: một giới hạn caller chờ pool, một giới hạn thiết lập kết nối mới.

### 3.3. Cấu hình phụ thuộc pool

Một số tên cấu hình thường gặp:

| Pool | Cấu hình chờ lấy connection |
| --- | --- |
| HikariCP | connectionTimeout |
| Apache Commons DBCP | maxWaitMillis hoặc cấu hình Duration tương ứng theo phiên bản |
| c3p0 | checkoutTimeout |
| Tomcat JDBC Pool | maxWait |

Tên, đơn vị và semantics có thể đổi theo phiên bản. Hãy kiểm tra tài liệu của pool đang dùng. Không lấy một tên cấu hình của HikariCP rồi áp dụng cho DataSource khác.

### 3.4. Ví dụ với HikariCP

~~~java
HikariConfig config = new HikariConfig();
config.setJdbcUrl(jdbcUrl);
config.setUsername(username);
config.setPassword(password);

config.setMaximumPoolSize(20);
config.setConnectionTimeout(1_500);

HikariDataSource dataSource = new HikariDataSource(config);
~~~

Trong ví dụ, connectionTimeout đặt giới hạn thời gian caller chờ pool cấp connection theo semantics của HikariCP. Đây không phải query timeout và cũng không phải timeout TCP connect của JDBC driver.

Pool size cần dựa trên database capacity, số replica, workload và thời gian giữ connection. Tăng maximumPoolSize có thể giảm pool wait trong ngắn hạn nhưng đồng thời tăng số session và concurrency mà DB phải xử lý.

### 3.5. Giữ connection lâu làm pool cạn

Một connection lease nên chỉ tồn tại trong khoảng cần truy cập database. Không giữ connection trong lúc:
- Gọi HTTP service khác.
- Chờ user input.
- Sleep hoặc chờ một queue.
- Thực hiện xử lý CPU dài không cần DB.
- Gửi dữ liệu chậm cho client.
- Chờ Future trên cùng executor.

Đóng Connection trong try-with-resources thường trả lease về pool thay vì đóng physical connection. Nếu ResultSet hoặc Statement còn mở, chúng cũng cần được đóng để giải phóng cursor, server-side resource và trạng thái driver.

### 3.6. Pool acquisition timeout là tín hiệu quá tải

Nếu acquisition timeout tăng, điều tra:
- Active/leased connections.
- Idle/available connections.
- Pending waiters.
- Connection hold time.
- Query duration.
- Transaction duration.
- Connection leak warnings.
- DB max connections và số replica.

Không chỉ tăng timeout. Timeout dài hơn có thể làm nhiều request xếp hàng lâu hơn, giữ request context và thread lâu hơn, khiến heap và latency tăng.

## 4. Connect timeout khi tạo physical connection

Connect timeout giới hạn thời gian JDBC driver chờ thiết lập một kết nối vật lý mới đến database. Nó có thể liên quan DNS, TCP handshake, proxy, TLS hoặc authentication tùy driver và cách driver phân chia giai đoạn.

### 4.1. Connect timeout chỉ dùng khi cần tạo connection mới

Nếu pool cấp một connection idle đã có, không có TCP connect mới. Khi đó connect timeout không được dùng để giới hạn thời gian chờ pool lease.

Nếu pool phải tạo physical connection, driver connect timeout có thể áp dụng cho giai đoạn kết nối mới. Việc pool có đưa thời gian này vào acquisition budget hay không tùy implementation.

### 4.2. Cấu hình thường phụ thuộc JDBC driver

JDBC API chuẩn không có một thuộc tính connect timeout thống nhất cho mọi driver. Driver có thể hỗ trợ:
- Property trong JDBC URL.
- Properties truyền vào DriverManager.getConnection.
- DataSource-specific setter.
- Socket timeout hoặc TLS setting riêng.

Ví dụ tên property và đơn vị khác nhau giữa PostgreSQL, MySQL, SQL Server, Oracle và các driver khác. Không sao chép cấu hình giữa các driver nếu chưa kiểm tra tài liệu đúng phiên bản.

### 4.3. Connect timeout không phải query timeout

Một kết nối có thể được thiết lập trong 50 ms, nhưng query sau đó có thể chờ lock 20 giây. Tăng connect timeout không thay đổi thời gian database thực thi SQL.

Ngược lại, connect timeout quá dài có thể làm pool chờ tạo physical connection lâu khi database hoặc network đang lỗi. Cần phối hợp connect timeout với acquisition timeout và deadline tổng.

## 5. Query timeout trong JDBC

JDBC cung cấp Statement.setQueryTimeout(int seconds) để đặt số giây tối đa driver chờ một Statement thực thi theo khả năng của driver.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "select id, status from jobs where id = ?")) {

    statement.setQueryTimeout(3);
    statement.setLong(1, jobId);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processRow(resultSet);
        }
    }
}
~~~

setQueryTimeout nhận số giây nguyên. Giá trị 0 có nghĩa không giới hạn thời gian chờ theo API này. Nếu timeout hết hạn, driver phải ít nhất cố gắng hủy Statement đang thực thi và thường báo SQLException, có thể là SQLTimeoutException tùy driver.

### 5.1. Query timeout áp dụng cho từng Statement

Một transaction có thể thực hiện nhiều câu SQL:

~~~text
BEGIN
  UPDATE account       2 seconds
  INSERT ledger        1 second
  SELECT summary       2 seconds
COMMIT
~~~

Nếu mỗi Statement có query timeout 3 giây, tổng transaction vẫn có thể vượt 3 giây. Query timeout không phải transaction timeout.

Cần áp dụng timeout cho từng Statement được tạo trong transaction, hoặc dùng framework/transaction manager có cơ chế áp dụng query timeout cho các statement phù hợp. Không giả định timeout được đặt trên một statement tự động truyền sang statement tiếp theo.

### 5.2. Query timeout không luôn là thời gian lấy hết ResultSet

JDBC định nghĩa timeout quanh việc thực thi Statement, nhưng cách driver xử lý fetch dữ liệu, cursor và network có thể khác nhau. Với ResultSet lớn hoặc fetch size nhỏ, thời gian đọc hết hàng dữ liệu có thể kéo dài sau khi executeQuery trả về.

Nếu ứng dụng stream ResultSet lâu:
- Đặt giới hạn số row hoặc thời gian xử lý.
- Cấu hình network/socket timeout nếu driver hỗ trợ.
- Đóng ResultSet và Statement khi dừng sớm.
- Không giữ transaction và connection lâu hơn cần thiết.
- Kiểm tra driver có thực hiện fetch theo batch hay materialize toàn bộ kết quả.

Không dùng query timeout làm bảo đảm duy nhất cho tổng thời gian đọc một ResultSet lớn.

### 5.3. Driver có thể triển khai timeout khác nhau

JDBC yêu cầu driver cố gắng hủy Statement khi timeout, nhưng mức độ và thời điểm hủy phụ thuộc driver/database. Một số driver gửi cancel request đến server; một số cần network hoạt động để gửi tín hiệu cancel; một số có thể chỉ phát hiện timeout sau khi thao tác network trả về.

Vì vậy, test trên đúng driver và database:
- Query CPU-bound chạy lâu.
- Query chờ lock.
- Server không gửi response.
- ResultSet trả dữ liệu chậm.
- Connection bị reset trong lúc query.
- Cancel request được gửi khi thread gọi đang chờ.

### 5.4. Không dùng query timeout để thay thế lock timeout

Một query có thể chờ lock trong phần lớn thời gian. Query timeout giới hạn tổng thời gian thực thi Statement theo driver, còn lock wait timeout là giới hạn riêng của database cho việc chờ lock.

Ví dụ, PostgreSQL có statement_timeout và lock_timeout; idle_in_transaction_session_timeout giới hạn session nằm idle trong transaction. Đây là cấu hình server/database, không phải JDBC API portable. Tên và semantics thay đổi giữa các DBMS.

### 5.5. Query timeout theo framework

Framework như Spring JDBC có thể cho phép cấu hình query timeout ở JdbcTemplate hoặc áp dụng transaction timeout lên Statement. Cần kiểm tra cơ chế thực tế:
- Timeout có được đặt lên mọi Statement không?
- Có áp dụng cho batch, stored procedure và query stream không?
- Có được truyền qua DataSourceUtils/transaction-bound connection không?
- Có bị ghi đè bởi timeout riêng của statement không?

Đừng chỉ nhìn annotation hoặc cấu hình rồi giả định driver đã thực thi timeout đúng như mong muốn.

## 6. Network timeout của JDBC Connection

JDBC Connection có phương thức setNetworkTimeout(Executor, int milliseconds). Nó đặt thời gian tối đa driver chờ database phản hồi một request qua network theo semantics của JDBC.

~~~java
connection.setNetworkTimeout(timeoutExecutor, 2_000);
~~~

Network timeout khác query timeout:
- Query timeout nhắm vào Statement.
- Network timeout áp dụng cho việc chờ database response qua network theo Connection.
- Pool acquisition timeout xảy ra trước khi ứng dụng có Connection lease.
- Connect timeout áp dụng khi tạo physical connection mới.

Nếu network timeout hết hạn, driver có thể ném SQLException và Connection được đánh dấu đóng theo hợp đồng JDBC. Không tiếp tục sử dụng connection đó như thể vẫn khỏe; pool cần loại bỏ connection hỏng.

### 6.1. Chọn Executor cho network timeout

JDBC yêu cầu truyền Executor để driver sử dụng khi xử lý timeout/abort. Dùng executor phù hợp với lifecycle và không truyền một executor đã shutdown. Không tạo thread mới tùy tiện cho mỗi connection.

Executor này cần còn sống trong thời gian các connection sử dụng network timeout. Nếu ứng dụng sở hữu executor, phải shutdown sau khi các connection liên quan đã được đóng.

### 6.2. Network timeout không thay thế connect timeout

setNetworkTimeout áp dụng cho request qua một Connection đã tồn tại. Nó không giới hạn thời gian tạo physical connection trước khi Connection được trả về cho ứng dụng.

Cũng không coi nó là application deadline. Một transaction gồm nhiều round trip có thể kéo dài tổng thời gian hơn network timeout vì mỗi request riêng lẻ hoàn tất trong ngưỡng.

### 6.3. Không dùng network timeout quá thấp

Network timeout quá thấp có thể đóng connection khỏe trong lúc database đang tải cao hoặc network có jitter. Connection bị đóng có thể cần tạo lại, làm tăng connection churn và pool pressure.

Chọn giá trị dựa trên latency phân vị cao, network behavior và SLO; giữ khoảng dự phòng hợp lý.

## 7. Transaction timeout

Transaction timeout giới hạn thời gian một transaction được phép tồn tại theo transaction manager hoặc database. Một transaction có thể bao gồm nhiều Statement, lock wait, thao tác đọc/ghi và thời gian xử lý của ứng dụng.

JDBC Connection chuẩn không có phương thức setTransactionTimeout portable. Cách cấu hình phụ thuộc vào transaction management:
- JTA transaction manager.
- Spring transaction manager.
- Framework/container quản lý transaction.
- Database-side transaction/statement/session settings.

### 7.1. JDBC local transaction

JDBC cho phép bật transaction bằng cách tắt auto-commit:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        updateAccount(connection);
        insertLedger(connection);
        updateSummary(connection);
        connection.commit();
    } catch (SQLException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

Đoạn mã minh họa commit/rollback; nó không đặt transaction timeout. Ứng dụng cần giới hạn thời gian ở tầng transaction manager, database hoặc application deadline và áp dụng query timeout cho từng Statement nếu cần.

Nếu commit ném lỗi do network bị ngắt, trạng thái commit có thể không xác định từ phía client. Không mặc định rollback đã thành công hoặc transaction chắc chắn chưa commit; cần idempotency/reconciliation cho nghiệp vụ quan trọng.

### 7.2. JTA transaction timeout

Với JTA, transaction manager có thể cho phép đặt timeout trước khi bắt đầu transaction, ví dụ qua UserTransaction.setTransactionTimeout(seconds). Timeout này áp dụng theo contract của transaction manager cho transaction được bắt đầu sau đó.

Cách transaction manager xử lý timeout có thể là đánh dấu rollback-only, yêu cầu rollback hoặc hủy theo cơ chế của implementation. Không giả định nó luôn ngắt ngay một JDBC call đang block trong driver.

### 7.3. Spring transaction timeout

Spring cho phép đặt timeout trên transaction definition hoặc annotation, ví dụ:

~~~java
@Transactional(timeout = 5)
public void transferFunds(...) {
    debit();
    credit();
    writeAudit();
}
~~~

Timeout tính theo giây trong cấu hình phổ biến của Spring. Nó áp dụng khi method thực sự chạy trong transaction do transaction manager quản lý; self-invocation hoặc gọi method ngoài proxy có thể không kích hoạt annotation như kỳ vọng.

Timeout khai báo trên transaction definition chủ yếu áp dụng khi transaction manager tạo transaction mới. Nếu method tham gia một transaction đã tồn tại, timeout của transaction đang chạy thường tiếp tục chi phối; annotation ở method con không tự rút ngắn deadline của transaction cha. Cần kiểm tra propagation và cấu hình transaction manager khi có nested service call.

Việc timeout được áp dụng xuống JDBC Statement phụ thuộc transaction manager, DataSource và cách framework lấy connection. Hãy kiểm tra đúng cấu hình và test với query chậm; annotation không phải bảo đảm rằng mọi blocking network operation bị interrupt đúng thời điểm.

### 7.4. Transaction timeout không phải idle-in-transaction timeout

Transaction có thể đang thực thi query, chờ lock hoặc đang idle vì ứng dụng giữ connection và làm công việc khác. Database có thể cung cấp các setting riêng:
- Statement execution timeout.
- Lock wait timeout.
- Idle-in-transaction timeout.
- Transaction lifetime hoặc transaction age limit.

Các setting này không đồng nghĩa. Idle-in-transaction timeout nhằm xử lý session mở transaction nhưng không gửi lệnh trong một khoảng thời gian; nó không thay thế tổng transaction deadline.

### 7.5. Transaction dài giữ nhiều tài nguyên

Transaction dài có thể:
- Giữ connection khỏi pool.
- Giữ row/table lock.
- Giữ snapshot/MVCC version và làm vacuum/cleanup chậm ở một số DB.
- Giữ thread hoặc virtual thread.
- Giữ object và ResultSet trên heap.
- Tăng xác suất deadlock và lock contention.
- Làm rollback tốn thời gian hơn.

Giữ transaction ngắn và tránh gọi HTTP hoặc thực hiện CPU work dài trong transaction nếu không cần thiết. Đọc dữ liệu cần thiết, đóng ResultSet/Statement và hoàn tất transaction trước khi thực hiện thao tác ngoài DB nếu semantics nghiệp vụ cho phép.

## 8. Phối hợp timeout bằng một application deadline

Một request nghiệp vụ có thể có ngân sách tổng 2 giây. Không nên đặt acquisition 2 giây, query 2 giây và transaction 2 giây độc lập rồi kỳ vọng request kết thúc trong 2 giây.

Hãy tạo deadline monotonic một lần, sau đó tính thời gian còn lại trước mỗi giai đoạn:

~~~java
long deadlineNanos =
        System.nanoTime() + TimeUnit.SECONDS.toNanos(2);

long remainingNanos() {
    return deadlineNanos - System.nanoTime();
}
~~~

Dùng System.nanoTime để đo thời gian trôi qua, không dùng wall clock. Trong production, kiểm tra duration đầu vào, giới hạn giá trị tối đa và tránh overflow khi tính deadline.

### 8.1. Phân bổ ngân sách minh họa

| Giai đoạn | Ngân sách minh họa |
| --- | ---: |
| Admission và chờ connection | 150 ms |
| Tạo physical connection nếu cần | 300 ms |
| Query và lock wait | 900 ms |
| Commit/rollback và network | 250 ms |
| Xử lý kết quả | 200 ms |
| Safety margin | 200 ms |
| Tổng | 2.000 ms |

Các giai đoạn có thể chồng lấp hoặc được thư viện gộp; bảng chỉ giúp tư duy ngân sách. Khi cấu hình thực tế, phải đo phase latency và bảo đảm timeout cụ thể không vượt phần deadline còn lại.

### 8.2. Timeout query có đơn vị giây

Statement.setQueryTimeout nhận số giây nguyên, không nhận Duration. Nếu deadline còn 300 ms, đặt query timeout 1 giây sẽ vượt ngân sách tổng. JDBC API này không thể biểu diễn chính xác mọi sub-second budget.

Nếu cần deadline nhỏ hơn một giây, có thể cần:
- Database-side statement timeout có độ phân giải phù hợp.
- Driver-specific timeout.
- Cơ chế cancel có kiểm soát.
- Application deadline để ngăn bước tiếp theo.
- Network timeout phù hợp.

Không làm tròn timeout lên rồi tuyên bố đã bảo đảm deadline nghiêm ngặt.

### 8.3. Acquisition và transaction bắt đầu ở thời điểm khác nhau

Nếu lấy connection trước rồi mới bắt đầu transaction, thời gian chờ pool có thể không được tính vào transaction timeout của manager. Nếu framework quản lý cả việc lấy connection và bắt đầu transaction, thứ tự có thể khác.

Vì vậy, application deadline nên bắt đầu ở boundary nghiệp vụ, trước khi chờ pool. Transaction timeout là lớp bảo vệ bổ sung cho transaction, không phải đồng hồ tổng duy nhất.

## 9. Cancellation khi timeout

Timeout không tự động bảo đảm database ngừng xử lý ngay. Cần hiểu cơ chế cancellation ở từng tầng.

### 9.1. Statement.cancel

JDBC cung cấp Statement.cancel() để một thread có thể yêu cầu hủy Statement đang thực thi. Driver/database quyết định cách gửi cancellation và thời điểm dừng.

~~~java
statement.cancel();
~~~

Cancel có thể cần network round trip và có thể thất bại nếu connection đã mất. Nó không thay thế query timeout hoặc transaction rollback.

### 9.2. Future.cancel(true) không đủ để hủy query

Nếu JDBC call chạy trong executor và được bọc bằng Future, cancel(true) yêu cầu interrupt worker. Nhiều JDBC driver không dừng query chỉ vì thread bị interrupt.

Nếu ứng dụng cần hủy query:
- Giữ tham chiếu Statement để gọi cancel.
- Đặt query timeout.
- Dùng driver/database cancellation API nếu cần.
- Đóng hoặc abort connection theo policy khi driver bị kẹt.
- Rollback transaction nếu connection còn sử dụng được.
- Chờ operation thực sự kết thúc trước khi trả connection về pool.

Không release semaphore hoặc connection lease chỉ vì Future đã chuyển sang cancelled nếu JDBC call vẫn chạy.

### 9.3. Sau query timeout cần kiểm tra transaction state

Một số database đánh dấu transaction aborted sau statement timeout hoặc query error. Các statement tiếp theo có thể tiếp tục thất bại cho đến khi rollback.

Khi timeout:
1. Ngừng thực hiện statement tiếp theo.
2. Thử rollback nếu connection còn hợp lệ.
3. Đóng ResultSet và Statement.
4. Nếu connection hỏng hoặc network timeout xảy ra, để pool loại bỏ connection.
5. Không trả connection có transaction state không sạch về pool.
6. Ghi lại SQLState, vendor code và exception chain.

Pool thường reset một số state khi connection được trả lại, nhưng không thay thế rollback đúng cách của transaction hiện tại.

## 10. Retry ở đúng ranh giới

Retry một Statement bên trong transaction đang lỗi thường không an toàn. Transaction có thể đã bị đánh dấu rollback-only hoặc database đã rollback một phần theo semantics riêng.

Một chiến lược thường an toàn hơn:
1. Dừng transaction thất bại.
2. Rollback và đóng resource.
3. Lấy connection mới.
4. Bắt đầu transaction mới.
5. Chạy lại toàn bộ đơn vị nghiệp vụ nếu operation idempotent.
6. Giới hạn số lần retry và dùng backoff/jitter.
7. Dừng khi application deadline hết.

### 10.1. Timeout commit có trạng thái không chắc chắn

Nếu client mất network trong lúc commit, server có thể đã commit nhưng acknowledgement không đến được client. Retry toàn bộ transaction có thể tạo side effect trùng.

Với nghiệp vụ quan trọng, dùng idempotency key, unique business key, transactional outbox hoặc cơ chế reconciliation. Không coi timeout là bằng chứng transaction chưa commit.

### 10.2. Retry không chữa pool exhaustion

Nếu pool acquisition timeout xảy ra vì connection bị giữ quá lâu, retry ngay chỉ tạo thêm waiter. Trước tiên phải điều tra connection hold time, leak, transaction duration và query latency.

## 11. Quản lý connection và Statement lifecycle

Connection pool quản lý physical connection; ứng dụng mượn connection lease và trả lại bằng close. Các resource con như Statement và ResultSet cần được đóng theo thứ tự.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(SQL)) {

    statement.setQueryTimeout(2);
    statement.setLong(1, accountId);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processRow(resultSet);
        }
    }
}
~~~

Try-with-resources đóng ResultSet trước Statement rồi Connection theo thứ tự ngược khai báo. Khi dùng pool, Connection.close thường trả lease về pool. Không giữ Connection trong field dùng chung hoặc truyền cho task chạy song song nếu không có hợp đồng concurrency rõ ràng.

### 11.1. Không chia sẻ Connection đồng thời

Một Connection JDBC thường không nên được dùng đồng thời bởi nhiều thread. Driver có thể không hỗ trợ concurrent statements hoặc transaction semantics có thể bị trộn lẫn. Mỗi đơn vị công việc nên có ownership rõ ràng với connection lease riêng hoặc được điều phối tuần tự.

### 11.2. Không giữ connection qua network call

Ví dụ không tốt:
- Lấy connection.
- Đọc dữ liệu.
- Gọi HTTP API mất 5 giây.
- Cập nhật DB.
- Commit.

Nếu không cần transaction bao trùm HTTP call, hãy đóng transaction/connection trước khi gọi remote service. Giữ connection trong thời gian chờ network làm pool giảm capacity và có thể tạo deadlock tài nguyên giữa DB và HTTP pool.

### 11.3. Connection leak detection

Một số pool có leak detection threshold để log stack trace nếu connection được giữ lâu. Đây thường là công cụ chẩn đoán, không phải cơ chế tự thu hồi an toàn. Không dựa vào leak detector để thay try-with-resources hoặc transaction cleanup.

## 12. Pool sizing và ngân sách toàn fleet

Pool size phải phù hợp khả năng database, không chỉ số thread của ứng dụng.

~~~text
maximum DB connections from service
    = replica count × per-instance pool maximum
~~~

Ví dụ 8 replica, mỗi replica pool tối đa 20 connection, có thể tạo 160 physical connections từ service. Cần trừ phần DB connection dành cho admin, migration, monitoring, batch và các service khác.

### 12.1. Tăng pool không phải lúc nào cũng tăng throughput

Nếu DB đã bão hòa CPU hoặc I/O, tăng connection có thể:
- Tăng số query cạnh tranh lock.
- Tăng context switching ở DB.
- Tăng memory/session overhead.
- Làm latency p95/p99 xấu hơn.
- Tăng deadlock và timeout.

Pool nhỏ hơn nhưng concurrency phù hợp có thể tạo throughput ổn định hơn. Đo query latency, DB CPU, lock wait và connection utilization trước khi thay đổi max pool.

### 12.2. Connection hold time là chỉ số quan trọng

Pool capacity phụ thuộc thời gian mỗi connection được giữ. Nếu mỗi request giữ connection lâu hơn vì xử lý ngoài DB, pool có thể cạn dù query execution nhanh.

Theo dõi:
- Acquisition wait duration.
- Connection lease duration.
- Time spent executing SQL.
- Time spent fetching ResultSet.
- Time spent idle inside transaction.
- Time between last statement and commit/rollback.

Nếu lease duration lớn hơn nhiều query time, tìm đoạn code đang giữ connection mà không sử dụng.

## 13. Metrics và phân loại timeout

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Pool active/leased | Connection đang được mượn | Luôn chạm max |
| Pool idle/available | Connection sẵn sàng | Bằng 0 kéo dài |
| Pool pending/waiters | Caller chờ connection | Tăng liên tục |
| Acquisition latency | Thời gian lấy connection | p95/p99 tăng |
| Physical connect duration | Tạo connection mới | DNS/TCP/TLS/auth chậm |
| Query duration | Thời gian execute từng Statement | Query chậm hoặc lock wait |
| ResultSet fetch duration | Thời gian đọc hết kết quả | Fetch chậm hoặc result quá lớn |
| Transaction duration | Từ begin đến commit/rollback | Transaction giữ connection lâu |
| Rollback count | Transaction bị hủy | Tăng sau timeout hoặc lỗi |
| Query timeout count | Statement hết hạn | SQL hoặc DB capacity có vấn đề |
| Network timeout count | DB response quá chậm/mất kết nối | Network hoặc DB overload |
| Connection creation failure | Không tạo được physical connection | DB unavailable hoặc auth/network |
| Connection leak warning | Lease vượt threshold | Resource lifecycle sai |
| DB lock wait/deadlock | Chờ lock trong database | Transaction ordering/contention |

Ghi timeout theo phase, không chỉ ghi một message chung. Log nên có operation name, query category, pool name, endpoint/service, attempt, deadline còn lại, SQLState và vendor error code. Không log password, connection URL có secret hoặc bind values nhạy cảm.

## 14. Quy trình điều tra timeout trong production

Khi ứng dụng gặp SQL timeout hoặc pool wait:

1. Xác định exception type, SQLState, vendor code và giai đoạn lỗi.
2. Kiểm tra pool active, idle, pending và acquisition latency.
3. Đo connection lease duration và tìm connection bị giữ lâu.
4. Kiểm tra physical connect duration và lỗi DNS/TCP/TLS/authentication.
5. Xác định Statement nào timeout và thời gian execute.
6. Kiểm tra query plan, DB CPU, I/O, lock wait và deadlock.
7. Xem ResultSet có lớn hoặc fetch chậm không.
8. Đo transaction duration và thời gian idle-in-transaction.
9. Xác nhận rollback/cleanup đã xảy ra trước khi connection về pool.
10. Kiểm tra retry có làm tăng tải hoặc lặp side effect không.
11. So sánh tổng thời gian với application deadline.
12. Chỉ điều chỉnh timeout/pool size sau khi biết bottleneck.

## 15. Ví dụ phối hợp acquisition, query và transaction timeout

Ví dụ minh họa dùng HikariCP, JDBC query timeout và Spring transaction timeout. Các cấu hình thuộc những tầng khác nhau:

~~~java
HikariConfig poolConfig = new HikariConfig();
poolConfig.setJdbcUrl(jdbcUrl);
poolConfig.setMaximumPoolSize(16);
poolConfig.setConnectionTimeout(800);

HikariDataSource dataSource = new HikariDataSource(poolConfig);
~~~

Trong service:

~~~java
@Transactional(timeout = 4)
public Account loadAccount(long id) throws SQLException {
    Connection connection = DataSourceUtils.getConnection(dataSource);
    try {
        try (PreparedStatement statement =
                     connection.prepareStatement(
                             "select id, balance from account where id = ?")) {

            statement.setQueryTimeout(2);
            statement.setLong(1, id);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    return null;
                }
                return new Account(
                        resultSet.getLong("id"),
                        resultSet.getBigDecimal("balance"));
            }
        }
    } finally {
        DataSourceUtils.releaseConnection(connection, dataSource);
    }
}
~~~

Ví dụ này nhằm minh họa các lớp cấu hình, nhưng cần lưu ý khi dùng Spring:
- Khi transaction manager đã bind connection vào transaction, dùng DataSourceUtils để lấy connection theo transaction context.
- Gọi DataSourceUtils.releaseConnection trong finally; khi connection đang được bind vào transaction, Spring giữ connection đến khi transaction kết thúc, còn khi không được bind thì connection được trả/đóng đúng lifecycle.
- Không gọi Connection.close trực tiếp để tự kết thúc một connection transaction-bound; hãy để transaction manager quản lý lifecycle.
- Hikari connectionTimeout là thời gian chờ pool, query timeout là từng Statement, Spring transaction timeout là transaction scope.
- Driver và transaction manager phải hỗ trợ timeout theo semantics mong muốn.

Ví dụ sử dụng JdbcTemplate thường an toàn hơn vì framework quản lý connection/statement lifecycle:

~~~java
@Transactional(timeout = 4)
public Account loadAccount(long id) {
    return jdbcTemplate.queryForObject(
            "select id, balance from account where id = ?",
            (rs, rowNum) -> new Account(
                    rs.getLong("id"),
                    rs.getBigDecimal("balance")),
            id);
}
~~~

Cấu hình query timeout của JdbcTemplate có thể đặt ở template hoặc Statement settings theo phiên bản Spring. Kiểm tra rằng transaction timeout được áp dụng xuống Statement trong stack đang dùng; đừng suy ra chỉ từ annotation.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng connect timeout thay acquisition timeout | Request vẫn chờ pool cạn | Đặt pool acquisition timeout |
| Dùng query timeout thay transaction timeout | Nhiều query cộng lại vượt deadline | Đặt transaction timeout riêng |
| Dùng transaction timeout thay network timeout | JDBC call có thể vẫn block trong driver | Cấu hình network/driver timeout và cancellation |
| Nghĩ JDBC có API pool timeout portable | Cấu hình không có tác dụng với DataSource khác | Dùng setting của pool cụ thể |
| Đặt query timeout chỉ cho query đầu | Statement sau không được giới hạn | Áp dụng cho từng Statement hoặc framework |
| Coi query timeout là ResultSet fetch timeout | Đọc body lớn có thể kéo dài | Đo fetch và đặt network/application deadline |
| Retry ngay khi acquisition timeout | Tăng waiter và pool pressure | Điều tra hold time, giảm admission |
| Tăng pool size khi DB bão hòa | DB contention tăng | Đo DB capacity và concurrency |
| Giữ connection khi gọi HTTP | Pool cạn dù không query | Đóng transaction trước external call |
| Không rollback sau statement timeout | Connection có thể ở transaction state lỗi | Rollback hoặc loại bỏ connection |
| Nghĩ cancel Future sẽ dừng JDBC | Query có thể tiếp tục trên DB | Statement.cancel và driver-specific cancellation |
| Retry transaction sau commit timeout vô điều kiện | Side effect có thể bị lặp | Idempotency và reconciliation |

## 17. Checklist thiết kế

- [ ] Có connection acquisition timeout của pool.
- [ ] Có connect timeout của JDBC driver cho physical connection mới.
- [ ] Không nhầm pool wait với TCP connect.
- [ ] Đặt query timeout cho từng Statement quan trọng.
- [ ] Kiểm tra driver có hỗ trợ cancel khi query timeout.
- [ ] Phân biệt query execution với ResultSet fetch.
- [ ] Cấu hình network timeout nếu workload cần giới hạn DB response wait.
- [ ] Đặt transaction timeout ở transaction manager hoặc database.
- [ ] Đặt application deadline bao trùm admission, pool, SQL, commit và xử lý kết quả.
- [ ] Truyền remaining budget thay vì cấp timeout đầy đủ cho mỗi phase.
- [ ] Rollback và cleanup sau lỗi trước khi trả connection về pool.
- [ ] Không giữ connection trong lúc chờ HTTP, queue hoặc CPU work dài.
- [ ] Đóng ResultSet, Statement và Connection đúng owner.
- [ ] Tính pool maximum trên toàn bộ replica và DB connection budget.
- [ ] Theo dõi pool pending, lease duration, query, transaction và rollback metrics.
- [ ] Retry ở ranh giới transaction với backoff, deadline và idempotency.
- [ ] Kiểm thử pool exhaustion, connect failure, slow query, lock wait, slow fetch và commit failure.

Connection acquisition timeout, query timeout và transaction timeout bảo vệ các phạm vi khác nhau. Pool timeout giới hạn thời gian chờ một connection lease; query timeout giới hạn một Statement theo khả năng của driver; transaction timeout giới hạn một đơn vị giao dịch theo transaction manager hoặc database. Connect và network timeout bảo vệ các đoạn network riêng, còn application deadline giữ toàn bộ request trong ngân sách. Khi các timeout được cấu hình cùng ownership, rollback, pool sizing và retry policy, ứng dụng tránh giữ connection quá lâu và có thể xác định đúng tầng gây nghẽn thay vì chỉ tăng timeout hoặc pool size.
