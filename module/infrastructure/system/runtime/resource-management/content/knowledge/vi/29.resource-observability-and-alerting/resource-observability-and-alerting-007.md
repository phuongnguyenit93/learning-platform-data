# Đo connection pool active, idle, pending và acquisition time

Connection pool tái sử dụng các kết nối vật lý tới database hoặc dịch vụ bên ngoài. Pool giúp giảm chi phí tạo kết nối và giới hạn số kết nối đồng thời, nhưng nó cũng là một tài nguyên hữu hạn. Khi connection bị giữ quá lâu, query chậm hoặc tải tăng đột biến, caller phải chờ connection; nếu không quan sát đúng các trạng thái của pool, đội vận hành có thể nhầm pool saturation với database latency, executor starvation hoặc rò rỉ connection.

Bốn tín hiệu cần đọc cùng nhau là **active**, **idle**, **pending** và **acquisition time**. Active cho biết số connection đã được mượn; idle cho biết số connection sẵn sàng; pending cho biết số caller đang đợi; acquisition time cho biết thời gian caller cần để nhận được connection. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, các chỉ số này giúp kiểm soát socket, file descriptor, thread, transaction và connection capacity theo đúng vòng đời.

## 1. Connection pool quản lý điều gì?

Connection pool giữ một tập connection vật lý đã được tạo tới database hoặc remote service. Application mượn một connection để thực hiện operation, sau đó đóng logical connection để trả nó về pool.

Với JDBC, code thường gọi DataSource.getConnection(). Khi dùng pool, đối tượng Connection được trả về thường là proxy/wrapper. Gọi close() trên wrapper thường trả connection về pool thay vì đóng socket vật lý ngay lập tức.

Pool có thể quản lý:

- Tạo và xác thực connection vật lý.
- Số connection tối thiểu và tối đa.
- Phân phối connection cho caller.
- Theo dõi connection đang được mượn.
- Loại bỏ connection lỗi hoặc quá tuổi.
- Chờ hoặc từ chối caller khi hết capacity.
- Timeout acquisition và validation.

Pool không tự làm query nhanh hơn và không bảo đảm database có thể xử lý mọi connection đang mở. Tăng pool size có thể làm database chịu tải cao hơn mà throughput không tăng.

## 2. Bốn trạng thái cần quan sát

| Chỉ số | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| Active | Connection đang được caller mượn | Có bao nhiêu connection đang được sử dụng? |
| Idle | Connection đang ở pool và có thể cấp phát | Còn connection sẵn sàng không? |
| Pending | Caller/thread đang chờ connection | Có bao nhiêu request không lấy được connection ngay? |
| Acquisition time | Thời gian từ yêu cầu mượn tới lúc nhận connection | Caller phải đợi bao lâu để có connection? |

Nên quan sát thêm total, maximum, minimum, usage time, creation time và timeout count nếu pool hỗ trợ.

Các tên metric và semantics chi tiết có thể khác giữa HikariCP, Apache Commons DBCP, c3p0 và pool do application server cung cấp. Hãy kiểm tra tài liệu của đúng implementation và phiên bản.

## 3. Active connections

Active là số connection đã được pool cấp cho caller và chưa được trả lại. Với JDBC, connection thường vẫn active từ getConnection() thành công cho tới khi caller gọi close() trên wrapper.

Active cao có thể là dấu hiệu tải cao hợp lệ. Nó cũng có thể cho thấy:

- Query hoặc transaction chạy lâu.
- Caller quên close connection.
- Code giữ connection trong lúc gọi HTTP hoặc xử lý CPU.
- Thread bị block trong khi vẫn giữ connection.
- Connection được giữ qua nhiều bước nghiệp vụ không cần thiết.

Không kết luận có leak chỉ vì active gần maximum trong một thời điểm. Hãy xem active duration, acquisition time, pending và query/transaction latency trong cùng cửa sổ.

## 4. Idle connections

Idle là số connection đã được tạo và đang sẵn sàng cho caller mượn. Idle cao không nhất thiết là lãng phí; pool có thể duy trì một lượng idle để xử lý burst mà không cần tạo connection mới.

Idle bằng 0 có thể bình thường khi tải đều và pool đang sử dụng hết capacity. Nếu idle bằng 0 cùng active chạm maximum và pending tăng, pool đang bão hòa.

Nếu idle luôn cao trong khi active thấp, có thể pool được cấu hình lớn hơn nhu cầu hoặc minimumIdle cao. Nhưng trước khi giảm pool, xem burst, thời gian tạo connection và khả năng database chịu được đợt mở kết nối đồng thời.

## 5. Pending callers

Pending là số caller đang chờ pool cấp connection. Trong nhiều pool, đây là số thread đang đợi connection, không phải số task đang nằm trong executor queue.

Pending tăng thường cho thấy demand vượt số connection có thể cấp ngay. Nguyên nhân có thể là:

- Active đã chạm maximum.
- Connection được giữ lâu.
- Database query chậm.
- Transaction hoặc lock wait kéo dài.
- Connection creation bị chậm.
- Pool đang loại bỏ hoặc validate connection.
- Nhiều caller đến cùng lúc trong một burst.

Pending cao kéo dài thường là tín hiệu saturation đáng quan tâm hơn một snapshot active cao đơn lẻ.

## 6. Total, maximum và minimum

Total thường biểu thị tổng số connection vật lý đang tồn tại trong pool; về trạng thái ổn định, total thường bằng active cộng idle. Trong lúc pool tạo hoặc đóng connection, số liệu có thể thay đổi giữa các lần scrape.

Maximum là số connection pool được phép duy trì đồng thời. Minimum hoặc minimumIdle là mức pool cố gắng duy trì theo policy của implementation.

Không cộng pending vào total. Pending là caller chờ được cấp connection, không phải connection đã tồn tại.

## 7. Acquisition time là gì?

Acquisition time là thời gian caller mất từ lúc yêu cầu connection tới lúc pool trả connection thành công. Với JDBC, có thể đo quanh lời gọi DataSource.getConnection().

Thời gian này có thể bao gồm:

- Chờ connection đang được caller khác trả về.
- Chờ pool tạo connection mới khi còn capacity.
- Một phần validation hoặc handoff tùy implementation.
- Scheduling delay của thread đang gọi.

Acquisition time không phải query execution time. Query chỉ bắt đầu sau khi caller đã nhận connection và gửi statement.

Đọc định nghĩa metric của pool cụ thể: một số instrumentation đo thời gian acquisition theo API boundary, một số khác có thể tách creation và usage thành timer riêng.

## 8. Acquisition latency và connection usage time khác nhau

Hai timer trả lời hai câu hỏi khác nhau:

| Timer | Đo khoảng nào? | Dùng để chẩn đoán |
|---|---|---|
| Acquisition time | Từ yêu cầu mượn tới lúc nhận connection | Pool wait, creation hoặc validation delay |
| Usage time | Từ lúc nhận tới lúc trả connection | Caller giữ connection bao lâu |
| Query duration | Từ lúc thực thi query tới lúc hoàn tất | Database/query performance |
| Transaction duration | Từ lúc bắt đầu tới commit/rollback | Transaction scope và lock holding |

Nếu acquisition time tăng nhưng usage time bình thường, có thể pool thiếu capacity tạm thời hoặc connection creation chậm. Nếu usage time tăng, connection đang bị giữ lâu; hãy kiểm tra query, transaction, application processing và cleanup.

## 9. Ví dụ đọc các trạng thái pool

Giả sử pool có maximum 30 connection:

| Tình huống | Active | Idle | Pending | Cách đọc ban đầu |
|---|---:|---:|---:|---|
| Tải thấp | 4 | 20 | 0 | Còn nhiều connection sẵn sàng |
| Tải ổn định cao | 28 | 2 | 0 | Gần saturation nhưng caller chưa phải chờ đáng kể |
| Pool bão hòa | 30 | 0 | 18 | Có 18 caller đang chờ |
| Query/transaction chậm | 30 | 0 | 75 | Connection bị giữ lâu, backlog đang tăng |
| Sau khi tải giảm | 8 | 22 | 0 | Pool đã giải phóng capacity |

Đây là snapshot minh họa. Một lần scrape không cho biết xu hướng hoặc nguyên nhân. Cần xem time series, acquisition histogram và usage duration.

## 10. Tỷ lệ sử dụng pool

Một chỉ số dẫn xuất phổ biến:

~~~text
pool utilization = active / maximum
~~~

Ví dụ active 24 trên maximum 30 tương đương 80% utilization.

Utilization cao trong thời gian ngắn có thể bình thường. Utilization cao kéo dài cùng pending và acquisition p95/p99 tăng là dấu hiệu pool không còn headroom.

Không đặt alert chỉ dựa vào utilization. Pool có thể 100% active mà không có pending nếu demand vừa khớp capacity; ngược lại, acquisition time có thể tăng do tạo connection chậm dù active chưa chạm maximum.

## 11. Vì sao active cao chưa chắc là leak?

Active là số connection đang được mượn, không phải số connection bị thất lạc. Một workload batch có thể hợp lệ khi dùng gần hết pool trong một khoảng thời gian.

Để phân biệt tải hợp lệ và leak, quan sát:

- Connection usage time có tăng bất thường không?
- Có connection giữ lâu hơn ngưỡng dự kiến không?
- Thread dump cho thấy caller đang ở đâu?
- Query/transaction có chậm hoặc bị lock không?
- Active có giảm sau khi burst kết thúc không?
- Có cảnh báo leak detection và stack trace borrow không?

Leak thường biểu hiện qua connection không được trả lại sau khi operation kết thúc hoặc thời gian giữ vượt xa contract. Một query chậm vẫn có thể giữ connection hợp lệ nhưng cần xử lý như bottleneck.

## 12. JDBC phải đóng connection trong mọi đường thực thi

Dùng try-with-resources để đóng ResultSet, Statement và Connection:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "select status from orders where id = ?")) {

    statement.setLong(1, orderId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return resultSet.getString("status");
        }
    }
}
~~~

Thứ tự đóng theo cấu trúc try-with-resources giúp ResultSet và Statement được đóng trước Connection. Với pool, close() trả logical connection về pool.

Không giữ connection qua network call hoặc CPU-heavy processing nếu query phase đã xong. Đọc dữ liệu cần thiết, đóng resource rồi thực hiện bước tiếp theo.

## 13. Đo acquisition time ở tầng ứng dụng

Nếu pool không cung cấp timer phù hợp, có thể đo quanh getConnection() bằng monotonic clock:

~~~java
long started = System.nanoTime();

try (Connection connection = dataSource.getConnection()) {
    long acquiredAt = System.nanoTime();
    long acquireNanos = acquiredAt - started;

    acquisitionTimer.record(
            acquireNanos,
            TimeUnit.NANOSECONDS
    );

    return executeQuery(connection);
}
~~~

Ví dụ giả định acquisitionTimer là timer đã được đăng ký với metrics library. Dùng System.nanoTime() để đo duration, không dùng currentTimeMillis().

Nếu getConnection() ném SQLException hoặc timeout, cần ghi nhận acquisition failure/timeout riêng; không chỉ ghi timer cho các lần thành công. Không gắn SQL, user ID hoặc connection ID làm metric label.

## 14. Đo usage time và bảo đảm cleanup

Usage time đo từ lúc nhận connection tới khi trả về pool. Có thể instrument bằng wrapper hoặc pool metrics tracker; tránh thêm nhiều wrapper nếu pool đã cung cấp timer.

~~~java
Connection connection = dataSource.getConnection();
long acquiredAt = System.nanoTime();

try (Connection managedConnection = connection) {
    return executeQuery(managedConnection);
} finally {
    long heldNanos = System.nanoTime() - acquiredAt;
    connectionUsageTimer.record(
            heldNanos,
            TimeUnit.NANOSECONDS
    );
}
~~~

Mốc acquiredAt được lấy sau khi getConnection() thành công nên acquisition failure không bị tính thành usage time. Trong code production, bảo đảm connection được đóng ngay cả khi khởi tạo instrumentation có lỗi; cách instrument wrapper cũng cần tránh đo trùng với timer usage do pool đã xuất.

## 15. Pool timeout và acquisition timeout

Acquisition timeout là thời gian tối đa caller được chờ connection. Khi hết thời gian, pool thường ném exception hoặc trả lỗi theo API.

Với HikariCP, connectionTimeout giới hạn thời gian getConnection() chờ connection. Các pool khác có tên cấu hình và semantics khác.

Timeout cần nhỏ hơn hoặc bằng phần deadline còn lại của request. Nếu request chỉ còn 100 ms nhưng pool timeout là 5 giây, caller có thể bị giữ lâu hơn SLA.

Khi timeout, ghi metric và trả lỗi overload phù hợp. Không retry ngay trong vòng lặp; retry cần backoff, jitter và retry budget.

## 16. Pending tăng: kiểm tra nguyên nhân theo thứ tự

Khi pending tăng, bắt đầu bằng các tín hiệu dễ xác minh:

1. Active có bằng maximum không?
2. Idle có về 0 không?
3. Acquisition p95/p99 tăng từ lúc nào?
4. Usage time có tăng không?
5. Query latency và database wait có tăng không?
6. Có connection creation/validation failure không?
7. Thread pool caller có bị block hoặc starvation không?
8. Có traffic burst hoặc retry storm không?

Nếu active chưa chạm maximum nhưng pending vẫn cao, kiểm tra semantics metric, pool fairness, connection creation, validation, giới hạn per-route hoặc nhiều pool/partition khác nhau. Không mặc định pending luôn phải bằng 0 khi idle dương trong mọi implementation.

## 17. Connection leak detection

Một số pool có leak detection threshold. Với HikariCP, leakDetectionThreshold có thể log cảnh báo khi connection được mượn lâu hơn ngưỡng cấu hình; nếu connection sau đó được trả về, log có thể ghi nhận connection đã được trả.

Cảnh báo này là công cụ chẩn đoán, không phải bằng chứng chắc chắn rằng connection bị leak. Một query dài hoặc transaction hợp lệ cũng có thể vượt threshold.

Leak detection không tự động đóng connection chỉ vì vượt threshold. Cần đọc stack trace nơi borrow, kiểm tra đường code có close trong mọi nhánh và xác định connection có được giữ trong lúc chờ dependency khác hay không.

## 18. HikariCP metrics và JMX

HikariCP có thể cung cấp pool state qua JMX hoặc metrics integration. Những metric thường gặp gồm:

- Active connections.
- Idle connections.
- Total connections.
- Threads awaiting connection.
- Connection acquisition timer.
- Connection usage timer.
- Connection creation timer.
- Connection timeout counter.

Với Micrometer, tên metric thường có prefix như hikaricp.connections và hậu tố theo loại gauge/timer/counter; khi xuất Prometheus, quy tắc đặt tên có thể được chuẩn hóa khác. Tên chính xác phụ thuộc phiên bản, registry và binder.

HikariPoolMXBean cũng có các giá trị active, idle, total và threads awaiting connection. JMX chỉ nên mở trong phạm vi truy cập được kiểm soát; không expose management endpoint công khai.

## 19. Metrics cho pool khác nhau có thể không cùng semantics

Không giả định mọi connection pool đo pending, acquisition và usage giống nhau.

Ví dụ:

- Một pool đếm thread đang block.
- Pool khác đếm request acquisition đang chờ.
- Một timer gồm cả connection creation.
- Pool khác tách creation và wait time.
- Một pool báo timeout counter; pool khác chỉ xuất exception log.
- Một datasource proxy có thể thêm thời gian instrumentation.

Ghi rõ implementation/version và metric source trong dashboard. Nếu đổi pool library, xác minh lại semantics trước khi giữ nguyên alert thresholds.

## 20. Dashboard pool tối thiểu

Một dashboard hữu ích nên hiển thị theo từng pool:

| Metric | Kiểu | Mục đích |
|---|---|---|
| connections_active | Gauge | Số connection đang mượn |
| connections_idle | Gauge | Số connection sẵn sàng |
| connections_total | Gauge | Tổng connection hiện có |
| connections_max | Gauge | Capacity tối đa |
| connections_pending | Gauge | Caller đang chờ |
| connection_acquire_seconds | Histogram/Timer | Phân phối acquisition latency |
| connection_usage_seconds | Histogram/Timer | Phân phối thời gian giữ |
| connection_creation_seconds | Histogram/Timer | Thời gian tạo connection |
| connection_timeout_total | Counter | Số lần acquisition timeout |
| connection_leak_suspected_total | Counter | Cảnh báo giữ connection quá ngưỡng |

Metric names là quy ước nội bộ; dùng tên thực tế của instrumentation. Histogram/Timer nên có p50, p95, p99 và bucket phù hợp với SLA.

## 21. Alert theo saturation, latency và timeout

Alert nên kết hợp nhiều tín hiệu:

- Active gần maximum kéo dài.
- Pending lớn hơn 0 và tăng liên tục.
- Acquisition p95/p99 vượt ngân sách.
- Connection timeout counter tăng.
- Usage time tăng hoặc có long-held connection.
- Database query latency, lock wait hoặc CPU tăng.
- Pool creation/validation failures tăng.

Một cảnh báo active > 90% trong vài giây có thể quá nhạy với burst. Chọn duration và threshold dựa trên workload, SLA và thời gian pool có thể phục hồi.

Cần có alert riêng cho pending/acquisition latency và timeout rate; đây thường là tín hiệu caller đã bị ảnh hưởng trực tiếp.

## 22. Pool sizing theo database capacity

Không đặt maxPoolSize chỉ dựa trên số CPU hoặc số thread của application. Cần tính ngân sách connection ở cấp deployment:

~~~text
maximum application connections
    = maxPoolSize per replica x maximum replica count
      + other services/pools
      + operational reserve
~~~

Tổng này phải nằm trong database connection budget và còn headroom cho admin, migration, monitoring, replication hoặc workload khác.

Nếu có nhiều datasource hoặc pool trong một process, cộng tất cả pool. Autoscaling làm tổng connection tăng theo replica count; local maxPoolSize không phải global cap.

## 23. Tăng pool size không luôn tăng throughput

Database có capacity xử lý hữu hạn. Nhiều connection đồng thời có thể làm tăng:

- Context switching và memory ở database.
- Lock contention.
- Query queueing.
- Buffer/cache pressure.
- I/O contention.
- Transaction overlap.

Nếu database đã bão hòa, tăng pool chỉ cho phép nhiều query cạnh tranh hơn và có thể làm acquisition/query latency xấu hơn.

Tăng pool chỉ sau khi đo database headroom, query concurrency, lock wait và throughput. Đôi khi giảm pool size giúp latency ổn định hơn.

## 24. Quan hệ giữa application thread pool và connection pool

Nếu có 100 worker blocking JDBC nhưng pool chỉ có 20 connection, tối đa khoảng 20 worker có thể giữ connection; các worker khác có thể chờ ở pool. Điều này không nhất thiết sai, nhưng pending và thread count phải được giới hạn.

Nếu connection pool có 100 connection nhưng executor chỉ có 10 worker, pool có thể giữ nhiều idle connection và database phải duy trì chúng mà throughput vẫn bị giới hạn bởi executor.

Thiết kế nên thống nhất:

- Worker concurrency.
- Connection pool maximum.
- Per-request deadline.
- Pool acquisition timeout.
- Queue capacity.
- Transaction/usage duration.

Không để hàng trăm worker chờ connection vô thời hạn.

## 25. Không giữ connection khi gọi downstream khác

Một lỗi phổ biến là mở transaction, lấy connection, đọc một phần dữ liệu rồi gọi HTTP service chậm trước khi commit/close. Trong lúc chờ network, connection vẫn active và chiếm pool capacity.

Tách các phase nếu semantics nghiệp vụ cho phép:

1. Query và đọc dữ liệu cần thiết.
2. Commit/close transaction và trả connection.
3. Gọi remote service.
4. Mở transaction mới nếu cần ghi kết quả.

Không thể tách mọi transaction vì consistency requirements, nhưng cần nhận diện rõ thời gian giữ connection và lý do giữ.

## 26. Long transaction và lock wait

Transaction kéo dài có thể giữ connection active dù application code không liên tục chạy query. Nó cũng có thể giữ lock, snapshot hoặc transaction state ở database.

Khi active cao và usage time dài, kiểm tra:

- Transaction age.
- Lock wait và deadlock.
- Query plan và scan lớn.
- Cursor/ResultSet chưa đóng.
- Batch size.
- Application chờ user hoặc remote service trong transaction.
- Commit/rollback path khi exception.

Đo connection usage time cùng database transaction metrics để phân biệt pool leak với transaction dài.

## 27. Connection creation và validation time

Khi pool cần tạo connection mới, thao tác có thể phải đi qua DNS, TCP connect, TLS, authentication và database handshake. Connection creation chậm có thể làm acquisition time tăng ngay cả khi pool chưa đầy.

Validation cũng có thể tốn thời gian nếu connection idle lâu hoặc database/network chậm. Theo dõi creation time, validation failure và connection churn.

Các cấu hình như maxLifetime, idleTimeout, keepaliveTime và validationTimeout phụ thuộc pool. Đặt chúng theo database/network policy và tránh làm nhiều connection hết hạn cùng lúc nếu pool có thể tạo churn. HikariCP có cơ chế lifetime attenuation để giảm đồng bộ expiration trong một số phiên bản; vẫn nên kiểm tra behavior cụ thể.

## 28. Connection lifetime và idle timeout

maxLifetime giới hạn tuổi tối đa của connection vật lý trong một số pool. idleTimeout có thể loại connection idle dư thừa khi pool lớn hơn minimumIdle. keepaliveTime có thể kiểm tra hoặc giữ connection idle hoạt động theo policy của pool.

Các cấu hình này không thay thế acquisition timeout hoặc query timeout. Chúng quản lý vòng đời connection vật lý, trong khi acquisition timeout quản lý thời gian caller chờ và query timeout quản lý operation database.

Không đặt maxLifetime dài hơn giới hạn server/proxy nếu connection bị đóng trước bởi tầng ngoài. Cũng không đặt quá ngắn khiến pool liên tục tạo connection mới.

## 29. Pool partitioning và nhiều datasource

Một service có thể có pool riêng cho read/write, tenant tier hoặc database khác nhau. Điều này giúp cô lập workload nhưng tổng connection phải được tính trên mọi pool và replica.

Nếu dùng pool per tenant, số pool, maintenance task và idle connection có thể tăng theo tenant count. Với nhiều tenant, shared pool có per-tenant concurrency gate thường dễ kiểm soát hơn.

Mỗi pool cần dashboard và alert riêng, nhưng dashboard tổng cũng phải cho biết aggregate capacity để tránh nhìn từng pool riêng mà bỏ qua tổng connection tới database.

## 30. Timeout và retry khi acquisition thất bại

Acquisition timeout có thể là dấu hiệu pool saturation. Retry ngay trên cùng request có thể tạo thêm waiter và làm pool tệ hơn.

Khi acquisition timeout:

- Ghi nhận pool name và timeout outcome.
- Không giữ tài nguyên khác trong lúc retry.
- Kiểm tra deadline còn đủ không.
- Retry chỉ khi policy cho phép và có backoff/jitter.
- Giới hạn retry budget.
- Không retry lỗi cấu hình hoặc authentication vĩnh viễn.

Nếu caller hết deadline, trả lỗi phù hợp và dừng operation. Không xếp lại cùng request vào queue không giới hạn.

## 31. Phân biệt pool saturation với database saturation

| Pool signal | Database signal | Hướng điều tra |
|---|---|---|
| Active max, pending tăng | Query latency bình thường | Có thể pool nhỏ hoặc burst; kiểm tra sizing/worker |
| Active max, pending tăng | Query latency/lock wait cao | Database hoặc transaction bottleneck |
| Active thấp, acquisition cao | Connection creation chậm | DNS/connect/TLS/auth/validation |
| Active max, usage time cao | Query duration bình thường | Application giữ connection ngoài query |
| Active thấp, pending thấp | Database latency cao | Bottleneck nằm ở DB hoặc network khác |
| Timeout tăng sau deploy | DB metrics ổn định | Kiểm tra pool config, leak, worker và traffic pattern |

Đây là ma trận định hướng. Cần trace một request và đối chiếu timestamp giữa application, pool và database.

## 32. Thread dump hỗ trợ chẩn đoán pending

Khi pending tăng, thread dump có thể cho thấy worker đang chờ trong pool acquisition hoặc đang giữ connection trong một operation khác.

Tìm:

- Thread stack đang gọi DataSource.getConnection().
- Thread chờ lock hoặc monitor trong code giữ connection.
- Thread chờ HTTP/network trong transaction.
- Worker bị block vì executor hoặc semaphore khác.
- Số lượng thread có cùng stack pattern.

Thread dump là snapshot; kết hợp nhiều snapshot cách nhau một khoảng để phân biệt thread đang tiến triển và thread bị treo. Không tạo dump liên tục không giới hạn vì artifact cũng tiêu thụ storage.

## 33. Metrics theo pool và cardinality

Nếu service có nhiều pool, gắn label pool name có tập giá trị hữu hạn như orders-read, orders-write hoặc reporting. Tránh label bằng JDBC URL đầy đủ, SQL, connection ID, user ID hoặc tenant ID không giới hạn.

Một pool label cần ổn định qua deploy. Khi pool name thay đổi liên tục theo tenant/request, metrics time series sẽ tăng rất nhanh.

Tenant-level diagnosis nên dùng log/trace hoặc top-N report có giới hạn; dashboard vận hành chính nên giữ cardinality thấp.

## 34. Quy trình điều tra pool saturation

1. **Xác nhận pool:** ghi pool implementation, version, max/min và timeout.
2. **Đọc state:** active, idle, pending, total và maximum.
3. **Đọc latency:** acquisition p50/p95/p99, usage và creation time.
4. **Kiểm tra timeout:** counter và exception rate.
5. **Kiểm tra caller:** thread dump, request deadline và transaction scope.
6. **Kiểm tra database:** query duration, lock wait, active sessions, CPU và I/O.
7. **Kiểm tra lifecycle:** close path, leak detection và connection churn.
8. **Kiểm tra tổng deployment:** maxPoolSize nhân maximum replicas cộng các client khác.
9. **Áp dụng load control:** bounded worker/queue, acquisition timeout, bulkhead và load shedding.
10. **Xác minh recovery:** pending về thấp, acquisition latency giảm, active/usage ổn định.

Không tăng maxPoolSize trước khi biết database còn capacity hay không.

## 35. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ theo dõi active | Không thấy waiter và latency | Theo dõi idle, pending và acquisition |
| Coi pending là executor queue | Chẩn đoán sai tầng nghẽn | Xác minh metric semantics |
| Coi active cao là leak | Điều tra nhầm workload hợp lệ | Xem usage time và borrow stack |
| Không đóng JDBC resource | Active tăng dần, pool cạn | try-with-resources |
| Giữ connection khi gọi HTTP | Pool slot bị chiếm lâu | Tách transaction/remote phase |
| Tăng pool theo CPU count | Database quá tải | Sizing theo database budget |
| Chỉ nhìn một replica | Tổng connection vượt DB limit | Tính maximum replica count |
| Acquisition timeout quá dài | Request thread bị giữ | Gắn timeout với deadline |
| Retry ngay khi timeout | Pending và tải tăng thêm | Backoff, jitter, retry budget |
| Bỏ qua creation time | Nhầm connection setup chậm với pool saturation | Theo dõi creation/validation |
| Leak threshold quá thấp | Cảnh báo giả với query hợp lệ | Chọn threshold theo usage distribution |
| Expose JMX công khai | Rò rỉ thông tin vận hành | Bảo vệ management endpoint |

## 36. Checklist review

- [ ] Đã xác định pool implementation và version.
- [ ] Active, idle, pending, total và maximum có semantics rõ.
- [ ] Pending được hiểu là caller chờ pool, không mặc định là executor queue.
- [ ] Acquisition time được phân biệt với query duration và usage time.
- [ ] Có acquisition histogram p50/p95/p99.
- [ ] Có acquisition timeout counter và alert.
- [ ] JDBC Connection, Statement và ResultSet được đóng trong mọi đường lỗi.
- [ ] Không giữ connection trong lúc chờ remote call hoặc backoff nếu không cần.
- [ ] Có leak detection và hiểu rằng cảnh báo không tự đóng connection.
- [ ] Có creation/validation metrics để phát hiện connection churn.
- [ ] Pool timeout không vượt request deadline.
- [ ] Worker count, pool max và queue capacity được sizing cùng nhau.
- [ ] Tổng pool capacity tính theo maximum replica count và mọi datasource.
- [ ] Database còn headroom trước khi tăng pool size.
- [ ] JMX/metrics endpoint có access control.
- [ ] Dashboard có active, idle, pending, acquisition, usage và timeout.
- [ ] Labels có cardinality hữu hạn.
- [ ] Đã test burst, slow query, lock wait, connection creation failure và leak path.

Active cho biết connection đang được sử dụng; idle cho biết connection sẵn sàng; pending cho biết caller đang chờ; acquisition time cho biết độ trễ để lấy connection. Hãy quan sát chúng cùng usage time, creation time, query latency và database capacity. Khi pool bão hòa, cần tìm lý do connection bị giữ lâu hoặc tạo chậm, kiểm soát waiter bằng timeout/deadline và tính tổng connection trên toàn deployment trước khi thay đổi pool size.

