# Giới hạn thời gian chờ lấy connection và số người chờ

JDBC connection là tài nguyên có giới hạn. Ứng dụng thường mượn connection từ một pool dùng chung thay vì mở kết nối vật lý cho từng câu SQL. Khi mọi connection trong pool đều đang được sử dụng, request mới phải chờ một connection được trả lại hoặc phải bị từ chối khi hết thời gian chờ.

Chỉ giới hạn số connection là chưa đủ. Nếu hàng nghìn request cùng xếp hàng chờ một pool nhỏ, các thread chờ vẫn giữ stack, request context, object và deadline; queue tăng có thể làm heap, thread và latency cùng tăng. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần đặt cả giới hạn thời gian chờ lẫn giới hạn số caller được phép chờ, đồng thời tính ngân sách connection trên toàn bộ instance của ứng dụng.

## 1. Connection pool quản lý tài nguyên nào?

Một JDBC connection thường đại diện cho một phiên làm việc với database qua socket TCP. Connection vật lý có thể giữ:

- Socket và file descriptor/handle của process.
- TCP state và network buffers trong kernel.
- Session, transaction state và prepared statement cache ở driver/database.
- Object Connection, Statement, ResultSet và buffer trong JVM.
- Một slot trong giới hạn connection của database.

Pool giữ một tập connection vật lý và cấp một logical Connection cho mỗi borrower. Khi borrower gọi close() trên connection do pool trả về, thông thường pool reset trạng thái phù hợp rồi đưa connection vật lý về trạng thái idle để tái sử dụng.

Vì vậy, close() trên pooled Connection thường là trả lease về pool, không phải đóng TCP connection ngay. Ứng dụng vẫn phải đóng logical connection sau mỗi lần dùng để pool biết slot đã được trả.

## 2. DataSource.getConnection() là một điểm chờ có thể block

JDBC chuẩn định nghĩa DataSource.getConnection() để lấy connection, nhưng không định nghĩa một tham số timeout chung cho mỗi lần lấy connection. Pool triển khai chính sách chờ riêng.

Với pool, lời gọi getConnection() có thể:

1. Lấy một connection idle có sẵn.
2. Chờ borrower khác trả connection.
3. Tạo connection vật lý mới nếu pool chưa đạt giới hạn và có thể mở thêm.
4. Chờ quá thời hạn rồi ném SQLException nếu không thể cấp connection.

Không xem getConnection() như một thao tác luôn tức thời. Đây là một điểm admission vào database và cần được tính vào ngân sách latency của request.

## 3. Phân biệt active, idle và pending

Hầu hết connection pool cung cấp một số khái niệm vận hành:

| Khái niệm | Ý nghĩa |
|---|---|
| Maximum pool size | Số connection vật lý tối đa pool được phép giữ |
| Active / in-use | Connection đang được borrower giữ |
| Idle / available | Connection đang ở pool và có thể cấp |
| Pending / waiting | Caller đang chờ connection |
| Acquisition wait | Thời gian từ lúc yêu cầu đến khi nhận connection |
| Connection hold time | Thời gian borrower giữ connection trước khi trả |

Ví dụ pool có maximum size là 20, active là 20 và idle là 0. Request tiếp theo phải chờ hoặc timeout. Nếu active là 12, idle là 8, caller có thể được cấp connection ngay.

Pending không phải connection. Nó là số caller đang chờ tài nguyên. Một pool có 20 connection nhưng 2.000 pending callers vẫn có thể làm ứng dụng quá tải.

## 4. Connection acquisition timeout là gì?

Acquisition timeout là thời gian tối đa caller được phép chờ pool cấp một connection. Khi hết thời hạn, pool trả lỗi để ứng dụng có thể xử lý overload thay vì chờ vô hạn.

Ví dụ với HikariCP:

~~~java
HikariConfig config = new HikariConfig();
config.setPoolName("orders-db");
config.setMaximumPoolSize(20);
config.setConnectionTimeout(800); // milliseconds
config.setValidationTimeout(500); // milliseconds

HikariDataSource dataSource = new HikariDataSource(config);
~~~

Các con số chỉ để minh họa, cần chọn theo latency budget và khả năng database. HikariCP dùng connectionTimeout để giới hạn thời gian caller chờ connection từ pool; validationTimeout đặt giới hạn cho kiểm tra connection và phải nhỏ hơn connectionTimeout.

JDBC không có một thuộc tính connectionTimeout tiêu chuẩn áp dụng cho mọi DataSource. Cấu hình thực tế phụ thuộc pool, driver và framework. Đọc đúng tài liệu của phiên bản đang triển khai.

## 5. Acquisition timeout không phải query timeout

Một request database có nhiều giai đoạn và mỗi giai đoạn cần timeout riêng:

| Timeout | Giới hạn điều gì? |
|---|---|
| Pool acquisition timeout | Thời gian chờ lấy logical connection từ pool |
| Physical connect timeout | Thời gian thiết lập TCP/session tới database khi tạo connection mới |
| Validation timeout | Thời gian kiểm tra connection có còn hợp lệ |
| Network/socket timeout | Thời gian chờ thao tác mạng theo khả năng driver |
| Statement query timeout | Thời gian thực thi một câu lệnh theo JDBC driver |
| Transaction timeout | Thời gian tối đa cho transaction theo framework/database |
| Request deadline | Tổng thời gian request được phép tồn tại |

Nếu acquisition timeout là 800 ms, caller có thể chờ tối đa khoảng thời gian đó để được cấp connection. Sau khi nhận connection, query vẫn có thể chạy lâu hơn nếu không có query/transaction/network timeout.

Ngược lại, query timeout không giúp request thoát khỏi hàng đợi pool. Nếu mọi connection đều bận, câu SQL chưa được gửi tới database và query timeout của Statement chưa có cơ hội áp dụng.

## 6. Vì sao số người chờ cũng cần giới hạn?

Thread đang chờ connection vẫn tiêu thụ tài nguyên:

- Thread stack và native thread resources.
- Request context, tracing span, security context và object trên heap.
- Bộ nhớ giữ bởi closure, future và callback.
- Một slot trong executor nếu task đang chạy đồng bộ.
- Thời gian deadline của request trong khi không có tiến triển.

Nếu hệ thống nhận request nhanh hơn khả năng database xử lý, pending queue sẽ tăng. Queue dài chỉ trì hoãn việc từ chối, đồng thời làm latency và memory pressure tăng. Khi timeout đồng loạt, client có thể retry và tạo thêm tải.

Giới hạn số connection bảo vệ database. Giới hạn số caller chờ bảo vệ ứng dụng. Cần cả hai.

## 7. Pool size và waiter limit là hai giới hạn khác nhau

Giả sử pool có 20 connection. Có thể chọn:

- Tối đa 20 caller đang giữ connection.
- Tối đa 30 caller chờ lấy connection.
- Caller thứ 51 bị từ chối ngay thay vì tiếp tục xếp hàng.

Số waiter tối đa không tự suy ra từ maximum pool size. Một số pool có cấu hình riêng cho queue hoặc số waiter; một số chỉ có acquisition timeout và để nhiều caller chờ bên trong implementation. JDBC không quy định một thuộc tính maxWaiters chung.

Ví dụ, HikariCP cung cấp maximumPoolSize và connectionTimeout, nhưng không nên giả định có một tham số cấu hình phổ quát để giới hạn chính xác số thread chờ. Nếu cần giới hạn admission, có thể đặt bulkhead/semaphore ở tầng ứng dụng trước khi gọi DataSource.

## 8. Bounded admission bằng bulkhead

Bulkhead giới hạn số request được phép đi vào vùng sử dụng database. Một mẫu đơn giản có thể giới hạn số caller chờ và số caller được phép giữ slot database.

~~~java
private final Semaphore dbPermits = new Semaphore(20, true);
private final Semaphore waiterSlots = new Semaphore(30, true);

@FunctionalInterface
interface SqlWork<T> {
    T run(Connection connection) throws Exception;
}

<T> T withDatabaseConnection(
        DataSource dataSource,
        Duration waitBudget,
        SqlWork<T> work) throws Exception {

    if (waitBudget.isNegative() || waitBudget.isZero()) {
        throw new SQLTimeoutException("No database wait budget remains");
    }

    // Chỉ cho phép tối đa 30 caller vào hàng đợi chờ permit.
    if (!waiterSlots.tryAcquire()) {
        throw new SQLTransientConnectionException(
                "Database wait queue is full");
    }

    boolean permit;
    try {
        permit = dbPermits.tryAcquire(
                waitBudget.toNanos(),
                TimeUnit.NANOSECONDS
        );
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw interrupted;
    } finally {
        waiterSlots.release();
    }

    if (!permit) {
        throw new SQLTransientConnectionException(
                "Timed out waiting for database permit");
    }

    try (Connection connection = dataSource.getConnection()) {
        return work.run(connection);
    } finally {
        dbPermits.release();
    }
}
~~~

Ví dụ lược bỏ import và xử lý exception ở tầng gọi. dbPermits phải là semaphore dùng chung cho tất cả đường truy cập cùng pool; không tạo mới theo request. waiterSlots.tryAcquire() không chờ, nên caller vượt giới hạn bị từ chối ngay. Caller đã lấy permit giữ nó cho đến khi Connection được đóng.

Đặt số dbPermits không lớn hơn phần connection pool dành cho workload này. Nếu các đường code khác gọi trực tiếp DataSource mà bỏ qua semaphore, bulkhead không còn kiểm soát được tổng concurrency. Nếu pool có connection dành riêng cho tác vụ nền hoặc health check, trừ phần reserve đó khỏi ngân sách permit.

Mẫu trên giới hạn hàng đợi ở tầng ứng dụng. DataSource.getConnection() vẫn có acquisition timeout riêng; cần cấu hình nó để xử lý tình huống pool không cấp connection dù application permit đã được lấy.

JDBC không cung cấp tham số deadline riêng cho từng lời gọi DataSource.getConnection(). Ví dụ trên giới hạn thời gian chờ application permit; sau đó pool vẫn áp dụng connectionTimeout cấu hình chung. Hãy đặt pool timeout và driver connect timeout sao cho chúng nằm trong request budget nhỏ nhất mà service cam kết. Nếu cần deadline khác nhau theo từng request, phải dùng API/pool có hỗ trợ phù hợp hoặc admission gate được thiết kế để không đưa caller vào pool khi ngân sách đã hết.

## 9. Đặt timeout theo deadline tổng của request

Không nên cộng nhiều timeout độc lập mà quên deadline end-to-end. Ví dụ request có 2 giây tổng, nhưng acquisition chờ 1 giây, query chờ 2 giây và retry thêm 2 lần thì request có thể sống lâu hơn nhiều so với mong đợi.

Dùng đồng hồ đơn điệu để tính thời gian còn lại:

~~~java
long deadline = System.nanoTime()
        + requestBudget.toNanos();

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new SQLTimeoutException("Request deadline exceeded");
}
~~~

System.nanoTime() phù hợp để đo duration vì không phụ thuộc đồng hồ lịch. Không dùng currentTimeMillis() để tính deadline nội bộ có thể bị ảnh hưởng bởi điều chỉnh giờ hệ thống.

Ở mỗi giai đoạn, tính lại remaining budget và không cấp cho giai đoạn sau thời gian lớn hơn phần còn lại. Cần tính cả thời gian chờ pool, tạo connection, query, commit/rollback và serialize response. Lưu ý DataSource.getConnection() không nhận remaining budget theo JDBC chuẩn; pool thường dùng một acquisition timeout chung. Đừng giả định timeout một Future bọc ngoài có thể dừng lời gọi lấy connection đang block. Nếu request đã hết deadline, cần ngăn bắt đầu bước tiếp theo và để pool/driver timeout hữu hạn kết thúc thao tác đang chờ.

## 10. Kết hợp pool timeout với physical connect timeout

Khi pool còn dưới maximum size, nó có thể tạo connection vật lý mới. Thao tác này bao gồm DNS, TCP connect, TLS nếu có và authentication database. Acquisition timeout và driver connect timeout phục vụ mục đích khác nhau.

Ví dụ driver có thể cung cấp connectTimeout hoặc socketTimeout qua JDBC URL/properties; tên và đơn vị phụ thuộc driver. Đặt connect timeout để một lần tạo connection mới không treo quá lâu, đồng thời đặt pool acquisition timeout để caller không chờ pool vô hạn.

Khi database mất kết nối, việc tạo connection mới có thể thất bại liên tục. Pool không nên được xem như cơ chế tự khôi phục vô hạn; cần retry có backoff, giới hạn số lần và circuit breaker/load shedding ở tầng ứng dụng nếu dependency lỗi kéo dài.

## 11. Statement timeout, network timeout và transaction timeout

Sau khi connection được cấp, đặt timeout cho công việc thực tế:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "select status from orders where id = ?")) {

    statement.setLong(1, orderId);
    statement.setQueryTimeout(2); // seconds

    try (ResultSet result = statement.executeQuery()) {
        if (result.next()) {
            return result.getString("status");
        }
        return null;
    }
}
~~~

setQueryTimeout() tính theo giây và hành vi hủy câu lệnh phụ thuộc JDBC driver/database. Nó không phải deadline cho toàn bộ transaction và không nhất thiết dừng mọi thao tác network đang diễn ra.

Connection.setNetworkTimeout(executor, milliseconds) có thể đặt giới hạn cho thời gian chờ thao tác database network theo JDBC API, nhưng cần xác minh driver hỗ trợ và hiểu ảnh hưởng tới connection khi timeout. Transaction timeout thường do framework hoặc database quản lý. Không dùng một timeout để thay thế tất cả các tầng.

## 12. Connection hold time ảnh hưởng trực tiếp đến pool capacity

Connection hold time là thời gian từ lúc borrower nhận connection đến lúc trả connection về pool. Trong khoảng này, connection không thể được caller khác dùng.

Hold time bao gồm:

- Thực thi SQL.
- Đọc ResultSet.
- Xử lý dữ liệu trong transaction.
- Chờ lock ở database.
- Các thao tác ứng dụng vô tình thực hiện khi vẫn giữ connection.

Nếu code gọi HTTP service, chờ user input hoặc xử lý file lớn trong khi giữ transaction/connection, pool capacity bị chiếm dù database không làm việc.

Giảm hold time bằng cách chỉ lấy connection khi sắp chạy database work, đọc dữ liệu cần thiết, commit/rollback và đóng connection sớm. Không giữ connection qua callback hoặc future dài hạn trừ khi protocol transaction thực sự yêu cầu.

## 13. Dùng try-with-resources để trả connection

Một connection lấy từ pool phải được đóng trong mọi đường kết thúc:

~~~java
void updateOrderTransaction(DataSource dataSource) throws Exception {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            updateOrder(connection);
            insertAudit(connection);
            connection.commit();
        } catch (Exception failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
            throw failure;
        }
    }
}
~~~

Khi đóng connection do pool quản lý, pool thường thu hồi lease và chuẩn bị connection để tái sử dụng. Nếu không đóng, slot vẫn bị xem là active và caller khác phải chờ đến timeout.

Đóng Statement và ResultSet cũng quan trọng. Dùng try-with-resources cho chúng để giải phóng cursor, server-side resources và driver buffers. Không trả Connection về pool khi ResultSet hoặc stream lấy từ ResultSet còn được sử dụng.

## 14. Tính connection budget trên tất cả replica

Maximum pool size là giới hạn cho một pool, không phải cho toàn hệ thống. Nếu ứng dụng có nhiều replica, tổng số connection có thể được tính gần đúng:

~~~text
total possible DB connections
    = replica count x pool size per replica
    + other application pools
    + jobs, migrations, monitoring and admin clients
~~~

Ví dụ 8 replica, mỗi replica có pool tối đa 20 connection, tạo ra khả năng mở 160 connection chỉ từ service đó. Nếu database có giới hạn 200, phần còn lại phải đủ cho service khác, background jobs, migration, monitoring và quản trị.

Khi autoscaling tăng replica, tổng pool capacity cũng tăng. Đừng chỉ kiểm tra pool size ở một pod. Tính theo số replica tối đa và mọi pool cùng trỏ tới database.

## 15. Chọn pool size theo workload, không theo số thread

Tăng pool size không tự động tăng throughput. Database có giới hạn CPU, IOPS, lock, memory và khả năng xử lý concurrent query. Quá nhiều connection có thể làm context switching, lock contention và query latency tăng.

Một ước lượng ban đầu có thể dùng Little’s Law:

~~~text
average concurrent connections
    = database operations per second
      x average connection hold time in seconds
~~~

Ví dụ service thực hiện 120 database operations mỗi giây và mỗi operation giữ connection trung bình 40 ms:

~~~text
120 x 0.040 = 4.8 concurrent connections
~~~

Đây là concurrency trung bình lý thuyết. Cần thêm headroom cho burst và biến động latency, nhưng phải xác minh bằng load test và metric database. Nếu query chậm do database CPU hoặc lock, tăng pool chỉ làm nhiều query cùng chờ ở database.

## 16. Wait queue và Little’s Law

Với một hàng đợi ổn định, Little’s Law mô tả:

~~~text
average waiters in queue
    = arrival rate
      x average queue waiting time
~~~

Nếu có 100 caller mỗi giây và thời gian chờ trung bình là 0,2 giây, trung bình có khoảng 20 caller chờ. Khi service rate giảm hoặc thời gian giữ connection tăng, queue có thể phình ra nhanh.

Đây là quan hệ trung bình trong hệ thống ổn định, không phải dự báo chính xác cho burst hoặc hệ thống đang mất ổn định. Dùng nó để hiểu trade-off: queue dài đồng nghĩa caller ở lại lâu hơn và giữ nhiều tài nguyên hơn.

## 17. Chọn waiter limit và overload policy

Waiter limit nên dựa trên latency budget, thread budget và tải burst mà ứng dụng có thể hấp thụ. Không chọn số rất lớn chỉ để tránh lỗi từ chối request.

Các chính sách thường dùng:

- **Fail fast:** từ chối ngay khi không còn admission slot.
- **Bounded wait:** cho phép chờ trong số lượng và thời gian giới hạn.
- **Priority lanes:** giữ capacity riêng cho workload quan trọng hoặc tác vụ vận hành.
- **Load shedding:** từ chối request ít ưu tiên khi database bão hòa.
- **Degrade:** trả dữ liệu cache hoặc chức năng hạn chế nếu nghiệp vụ cho phép.

Trả lỗi có kiểm soát như HTTP 503/429 ở tầng API thường tốt hơn giữ request trong queue vô hạn. Phản hồi cần nhất quán để client không retry ngay lập tức và tạo retry storm.

## 18. Công bằng, starvation và nhiều loại workload

Một hàng đợi FIFO/fair có thể giảm starvation nhưng không tự giải quyết khác biệt giữa query ngắn và transaction dài. Một workload batch có thể chiếm connection lâu và làm request tương tác chờ.

Có thể tách pool hoặc admission budget cho workload có đặc tính khác nhau, ví dụ request trực tiếp và background batch. Nhưng tổng maximum của các pool vẫn phải nằm trong connection budget database.

Không tạo nhiều pool cho cùng database mà không có lý do rõ. Mỗi pool có thể giữ idle connection, tăng số connection vật lý và làm khó quan sát. Nếu tách, đặt giới hạn và reserve rõ ràng.

## 19. Retry acquisition timeout có thể làm quá tải nặng hơn

Khi getConnection() timeout, retry ngay có thể tạo thêm caller vào cùng một hàng đợi. Nếu hàng đợi đã bão hòa, retry không tạo thêm capacity; nó chỉ kéo dài thời gian request và tăng tải.

Retry nên:

- Có giới hạn attempt và deadline tổng.
- Dùng exponential backoff và jitter.
- Chỉ retry khi lỗi có khả năng tạm thời.
- Không giữ connection hoặc transaction cũ khi retry.
- Không retry đồng loạt từ mọi replica.
- Kết hợp circuit breaker/load shedding nếu database không sẵn sàng.

Acquisition timeout thường là dấu hiệu pool đang bão hòa hoặc database không trả connection đủ nhanh. Trước khi retry, kiểm tra active connections, hold time, query latency và pending waiters.

## 20. Connection leak detection và acquisition timeout

Acquisition timeout báo caller không lấy được connection trong thời gian cho phép. Nó không xác định borrower nào đang giữ connection quá lâu.

Một số pool có leak detection threshold để log stack trace khi connection được giữ vượt ngưỡng. Đây là công cụ chẩn đoán; không phải cơ chế tự động thu hồi connection đang được sử dụng hợp lệ. Đặt threshold quá thấp có thể tạo cảnh báo giả với transaction dài hợp lệ.

Theo dõi hold time và log điểm mượn connection để tìm path không close. Kiểm tra cả đường exception, cancellation, timeout, early return và callback bất đồng bộ.

## 21. Metrics cần theo dõi

Một dashboard connection pool nên có:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| db_pool_active | Gauge | Số connection đang được mượn |
| db_pool_idle | Gauge | Số connection sẵn sàng |
| db_pool_max | Gauge | Maximum pool size |
| db_pool_pending | Gauge | Số caller đang chờ |
| db_pool_acquire_seconds | Histogram | Thời gian chờ lấy connection |
| db_pool_acquire_timeout_total | Counter | Số lần acquisition timeout |
| db_connection_hold_seconds | Histogram | Thời gian giữ connection |
| db_connection_creation_total | Counter | Số lần tạo connection vật lý |
| db_connection_creation_failure_total | Counter | Lỗi tạo connection |
| db_query_seconds | Histogram | Thời gian query |
| db_transaction_seconds | Histogram | Thời gian transaction |
| db_waiter_rejected_total | Counter | Số caller bị từ chối bởi admission gate |

Có thể lấy pool metrics qua MXBean hoặc Micrometer integration tùy pool/framework. Tên metric thực tế có thể khác. Label nên có cardinality thấp như pool name, database role và operation class; tránh SQL đầy đủ, user ID hoặc request ID làm label.

Quan sát pool cùng database metrics: active sessions, query latency, lock waits, CPU, I/O và connection limit. Pool pending cao có thể do query chậm, connection leak, database saturation hoặc pool quá nhỏ; cần đối chiếu chứ không chỉ tăng maximum.

## 22. Đọc dấu hiệu pool saturation

Một số mẫu triệu chứng:

| Quan sát | Khả năng cần kiểm tra |
|---|---|
| Active = max, idle = 0, pending tăng | Pool đang bão hòa |
| Acquire wait tăng, query latency cũng tăng | Database hoặc query chậm |
| Active = max, query latency thấp nhưng hold time cao | Ứng dụng giữ connection quá lâu |
| Pending tăng, database CPU thấp | Connection leak, pool sizing hoặc đường code giữ lease |
| Creation failures tăng | Database/network/authentication hoặc driver connect timeout |
| Acquisition timeout tăng sau autoscale | Tổng pool của replica vượt ngân sách database |
| Waiter rejection tăng | Admission gate đang bảo vệ ứng dụng khỏi overload |

Một ảnh chụp metric không đủ kết luận. Xem chuỗi thời gian, trace từng request và stack trace của borrower khi có leak detection.

## 23. Kiểm thử timeout và waiter bound

Kiểm thử nên bao gồm:

1. Pool có connection idle: caller nhận connection nhanh.
2. Tất cả connection đang bị giữ: caller chờ rồi nhận connection khi có slot.
3. Không có connection trả về trước deadline: acquisition timeout xảy ra.
4. Vượt waiter limit: caller mới bị từ chối ngay.
5. Thread chờ bị interrupt: waiter slot được trả và interrupt được bảo toàn.
6. getConnection() thất bại sau khi app permit được cấp: permit được release.
7. Query timeout hoặc network timeout: connection được xử lý theo contract của driver/pool.
8. Exception trong transaction: rollback/close và slot được trả.
9. Tăng replica: tổng pool capacity không vượt DB budget.
10. Database chậm hoặc mất kết nối: retry/backoff không tạo storm.

Dùng latch/barrier để điều khiển thời điểm giữ và trả connection trong test. Tránh dùng Thread.sleep() làm bằng chứng rằng queue đã đạt một trạng thái cụ thể.

## 24. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ giới hạn maximumPoolSize | Nhiều caller vẫn chờ và giữ thread/heap | Thêm waiter limit/admission control |
| Acquisition timeout quá dài | Request chờ lâu, queue giữ tài nguyên | Gắn với request deadline |
| Nhầm acquisition timeout với query timeout | Query vẫn có thể chạy lâu sau khi lấy connection | Đặt timeout theo từng giai đoạn |
| Tăng pool size khi DB đã bão hòa | Tăng contention và giảm throughput | Đo DB capacity và hold time |
| Không đóng Connection | Slot không quay về pool | try-with-resources trên mọi đường |
| Giữ connection khi gọi HTTP hoặc xử lý file | Hold time tăng, pool nhanh cạn | Thu hẹp transaction và connection scope |
| Retry timeout ngay lập tức | Retry storm và queue lớn hơn | Backoff, jitter, retry budget |
| Semaphore chỉ bảo vệ một phần code | Đường khác vẫn làm pool bão hòa | Dùng một admission gate chung cho pool |
| Mỗi replica cấu hình pool tối đa độc lập | Tổng connection vượt DB limit | Tính ngân sách theo replica tối đa |
| Coi leak detection là auto-recovery | Connection đang dùng hợp lệ có thể bị hiểu nhầm | Dùng để chẩn đoán, sửa ownership/cleanup |

## 25. Quy trình thiết kế giới hạn connection wait

1. **Đo workload:** request rate, query rate, query latency và connection hold time.
2. **Tính DB budget:** giới hạn database trừ phần dành cho admin, job và service khác.
3. **Chọn pool size:** tính tổng theo mọi replica và mọi pool.
4. **Đặt acquisition timeout:** không vượt phần ngân sách request còn lại.
5. **Đặt waiter limit:** xác định số caller có thể chờ mà không vượt thread/heap budget.
6. **Chọn overload policy:** bounded wait, fail fast, priority hoặc degrade.
7. **Đặt query/network/transaction timeout:** theo từng giai đoạn và khả năng driver.
8. **Giảm hold time:** connection chỉ được giữ trong phần database work cần thiết.
9. **Instrument:** active, idle, pending, acquire wait, hold time, timeout và rejection.
10. **Load test:** kiểm tra burst, database chậm, autoscaling, cancellation và recovery.

## 26. Checklist review

- [ ] Maximum pool size được tính theo tổng replica và tất cả pool.
- [ ] Có connection acquisition timeout hữu hạn.
- [ ] Có giới hạn số caller được phép chờ hoặc admission gate tương đương.
- [ ] Queue overflow có chính sách từ chối/degrade rõ ràng.
- [ ] Waiter và DB permit được release trong mọi đường thành công/lỗi/interrupt.
- [ ] Tất cả đường truy cập cùng pool tuân thủ một admission gate nếu dùng bulkhead.
- [ ] Pool timeout, driver connect timeout, query timeout và transaction timeout không bị nhầm lẫn.
- [ ] Request deadline được truyền qua các giai đoạn.
- [ ] Connection, Statement và ResultSet được đóng đúng scope.
- [ ] Không giữ connection trong lúc gọi dependency hoặc xử lý ngoài transaction.
- [ ] Retry có backoff, jitter, deadline và giới hạn attempt.
- [ ] Có metric active/idle/pending, acquire wait, hold time, timeout và rejection.
- [ ] Đã tính headroom cho migration, monitoring và tác vụ vận hành.
- [ ] Đã load test pool saturation, waiter bound, timeout và autoscaling.

Connection pool bảo vệ database bằng cách giới hạn số connection vật lý; acquisition timeout giới hạn thời gian một caller chờ; waiter limit bảo vệ ứng dụng khỏi hàng đợi quá dài. Hãy tính pool size trên toàn bộ replica, giới hạn số caller được phép chờ, gắn mọi timeout với deadline request và trả connection ngay sau khi database work kết thúc. Khi theo dõi đồng thời active, idle, pending, acquire wait và hold time, đội vận hành có thể phân biệt database chậm, pool quá nhỏ, connection leak và overload từ phía ứng dụng.

