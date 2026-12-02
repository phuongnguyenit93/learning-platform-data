# Điều chỉnh số luồng theo đặc điểm tác vụ

Trong Apache Tomcat, **số worker thread không phải một nút vặn “càng lớn càng nhanh”**. Một ứng dụng xử lý JSON nhẹ và truy vấn database ngắn khác hẳn ứng dụng mã hóa ảnh, tạo báo cáo hoặc chờ nhiều HTTP service bên ngoài. Cùng cấu hình `maxThreads=200`, workload thiên về CPU có thể lãng phí tài nguyên do quá nhiều thread cạnh tranh CPU, còn workload I/O blocking có thể khiến nhiều thread ở trạng thái chờ và làm p99 tăng trước khi CPU đạt 100%.

Để điều chỉnh thread pool đúng cách, cần nhận diện **CPU-bound, I/O-bound và mixed workload**, phân biệt HTTP connection với worker thread, xác định những pool phía sau như JDBC và outbound HTTP, đo throughput/latency/saturation, rồi thay đổi có kiểm chứng trong môi trường staging. Với Servlet async hoặc virtual threads, mô hình chi phí thread thay đổi nhưng **giới hạn CPU, database, connection và downstream vẫn tồn tại**.

Mục tiêu bài học: hiểu chính xác các thành phần của Tomcat, có công thức ước lượng để đặt giả thuyết, có ví dụ cấu hình an toàn và biết lúc nào **không nên** tăng `maxThreads`.

## 1. Worker thread xử lý việc gì?

Trong một request Servlet đồng bộ điển hình:

1. Client kết nối tới HTTP/HTTPS Connector, có thể qua reverse proxy.
2. Connector đọc/parse yêu cầu HTTP và giao công việc cho worker.
3. Worker chạy Filter → Servlet/Controller → Service/DAO.
4. Ứng dụng tính toán CPU, gọi JDBC, HTTP downstream hoặc chờ lock.
5. Worker tiếp tục tạo response và trở lại pool để nhận request khác.

~~~mermaid
flowchart TD
    A[Client / Load balancer] --> B[Tomcat Connector]
    B --> C[Worker thread / Executor]
    C --> D[Filter / Servlet / Service]
    D --> E{Đặc điểm tác vụ}
    E --> F[CPU: parse / encode / transform]
    E --> G[I/O: JDBC / HTTP / file]
    E --> H[Đợi lock / queue / resource]
    F --> I[HTTP response]
    G --> I
    H --> I
    I --> J[Worker sẵn sàng nhận request tiếp]
~~~

Trong request đồng bộ, khi mã gọi blocking I/O như `DataSource.getConnection()` hoặc `HttpClient.send()`, **worker thường bị chiếm trong lúc chờ**. Với async API, công việc có thể tách sang executor khác; thread HTTP được giải phóng nhưng tác vụ thực vẫn cần tài nguyên.

Một thread đang bận chưa chắc đang dùng CPU. Một thread ở trạng thái WAITING chưa chắc có lỗi. Phải xem **stack, thời gian chờ, queue, CPU và throughput**.

## 2. Phân biệt CPU-bound, I/O-bound và mixed

| Đặc điểm | CPU-bound | I/O-bound blocking | Mixed workload |
|---|---|---|---|
| Thời gian chủ yếu | Tính toán CPU | Đợi mạng/disk/database | Xen kẽ tính toán và chờ |
| Ví dụ | Nén ảnh, mã hóa nội dung, render phức tạp | JDBC, HTTP API, file remote | Checkout: validation + SQL + payment |
| Khi tăng thread | Dễ tranh chấp CPU/context switching | Có thể tăng concurrency tới khi I/O nghẽn | Phải đo riêng từng giai đoạn |
| Chỉ dấu | CPU cao, profiler hot methods | Nhiều stack đợi pool/I/O, CPU thấp | Latency theo stage biến động |
| Bottleneck kế tiếp | CPU core, GC, thuật toán | DB pool, network, downstream | Tài nguyên yếu nhất pipeline |

**Phân loại theo thời gian thực tế, không theo tên API.** Một endpoint đọc database có thể nặng CPU do deserialize lượng dữ liệu lớn; một endpoint tạo báo cáo có thể chủ yếu chờ object storage.

Đo cả phân bố theo endpoint và tải thực tế. Không dựa vào một request chạy ở máy developer để xác định toàn bộ kiến trúc.

## 3. Concurrency khác throughput

- **Concurrency:** số đơn vị công việc cùng hiện diện trong hệ thống.
- **Throughput:** số request hoàn thành mỗi giây.
- **Latency:** thời gian từ khi request đến tới khi hoàn tất.
- **Saturation:** tài nguyên chạm giới hạn, gây chờ/queue/rejection.

Theo Little's Law, ở trạng thái tương đối ổn định:

\[
L \approx \lambda W
\]

Trong đó `L` là số công việc trung bình trong hệ thống, `lambda` là throughput, `W` là thời gian trung bình mỗi công việc tồn tại.

Ví dụ 100 request/giây, thời gian đáp ứng trung bình 0,20 giây:

~~~text
Average concurrency ~= 100 req/s x 0.20 s
                    ~= 20 concurrent requests
~~~

Đây là **ước lượng trung bình**, không trực tiếp suy ra `maxThreads=20`. Nó chưa phản ánh burst, hàng đợi, p99, async tasks, HTTP/2 streams hoặc headroom.

Nếu latency tăng lên 1 giây mà throughput vẫn 100 req/s, concurrency trung bình có thể lên khoảng 100. Tăng thread lúc đó có thể chỉ cho thêm request **chờ chung một bottleneck**, không làm tác vụ nhanh hơn.

## 4. Các giới hạn trên HTTP Connector

Ví dụ NIO Connector:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="160"
    minSpareThreads="16"
    maxConnections="8192"
    acceptCount="100"
    connectionTimeout="20000" />
~~~

Các giá trị trên chỉ minh họa cấu trúc, không phải sizing production. `address=127.0.0.1` phù hợp khi reverse proxy cùng host; với proxy ở host khác, dùng private interface và firewall phù hợp.

| Tham số | Giới hạn chính | Không đồng nghĩa |
|---|---|---|
| `maxThreads` | Worker threads cho Connector khi không dùng shared Executor | Số client socket hoặc số JDBC connection |
| `minSpareThreads` | Số thread dự phòng theo implementation | Số request buộc phải chạy |
| `maxConnections` | Connection đồng thời ở Connector theo implementation | Số request đang thực thi |
| `acceptCount` | Backlog liên quan socket khi áp lực cao | Queue servlet hoặc queue database |
| `connectionTimeout` | Timeout đọc/chờ dữ liệu connection theo protocol | Deadline controller hoặc SQL |

Với Tomcat NIO, một keep-alive socket nhàn rỗi không giữ worker thread riêng suốt thời gian chờ request tiếp. HTTP/2 multiplex nhiều stream qua một TCP connection. Vì vậy **không đặt `maxThreads=maxConnections`**.

## 5. maxThreads không phải tổng số thread JVM

JVM còn các nhóm thread khác:

- Tomcat acceptor, poller và I/O processing.
- Các Connector khác có pool riêng.
- Shared Executor nếu được cấu hình.
- Scheduler, timer, WebSocket background tasks.
- JDBC pool housekeeper, HTTP client executors.
- Garbage collector, JIT compiler và JVM service threads.
- Application `ExecutorService`, async Servlet và logging/metrics/tracing.

Nếu `maxThreads=200`, JVM hoàn toàn có thể có **hơn 200 threads**. Muốn giảm memory hoặc context switching, cần kiểm kê thread theo tên, stack và executor owner, không chỉ sửa Connector.

Không lấy `Thread.activeCount()` từ một ThreadGroup bất kỳ rồi gọi đó là số Tomcat workers chính xác.

## 6. Shared Executor và phạm vi ảnh hưởng

Một `Service` có thể có nhiều Connector dùng chung Executor:

~~~xml
<Service name="Catalina">
    <Executor
        name="sharedHttpPool"
        namePrefix="tomcat-http-"
        maxThreads="200"
        minSpareThreads="20" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedHttpPool" />

    <Connector
        port="8081"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedHttpPool" />

    <!-- Engine và các thành phần khác -->
</Service>
~~~

Đây là trích đoạn `server.xml`, không phải file cấu hình đầy đủ. Khi Connector trỏ tới `executor`, thuộc tính worker riêng như `maxThreads` trên Connector có thể không còn quyết định giới hạn thực tế: Executor quản lý worker pool.

**Ưu điểm:** chia sẻ worker capacity giữa nhiều Connector và giới hạn resource chung.

**Rủi ro:** một workload blocking chiếm Executor chung có thể làm một Connector/ứng dụng khác không nhận worker kịp. Cần kiểm tra `executor` reference và metrics của đúng Executor trước khi tuning.

## 7. CPU-bound: tăng thread có thể phản tác dụng

Giả sử mỗi request nén ảnh hoặc mã hóa dữ liệu mà hầu như không đợi I/O. Nếu instance được cấp 4 CPU cores hữu dụng qua container quota, tạo 200 runnable platform threads không biến CPU thành 200 cores.

Khi runnable threads vượt quá khả năng CPU:

- OS scheduler chuyển ngữ cảnh nhiều hơn.
- Cache locality có thể suy giảm.
- p95/p99 tăng dù throughput không tăng.
- Allocation và GC pressure có thể tăng.
- Endpoint ngắn bị tranh CPU với tác vụ dài.
- Queue tồn đọng tăng khi client retry.

Với CPU-bound workload, số **CPU-heavy jobs thực sự chạy đồng thời** thường cần giới hạn gần khả năng CPU phục vụ. Tuy vậy, **không áp dụng cứng `maxThreads = CPU cores`**: Tomcat workers còn xử lý I/O và các request khác.

Giới hạn CPU-heavy jobs qua bounded executor/bulkhead hoặc queue riêng có thể hữu ích hơn thay toàn bộ Connector thread pool.

## 8. Heuristic theo tỉ lệ chờ và tính toán

Một công thức tham khảo cho workload blocking:

\[
N_{\text{threads}} \approx N_{\text{CPU}} \left(1 + \frac{W}{C}\right)
\]

- `N_CPU`: CPU cores thực sự khả dụng.
- `W`: thời gian một công việc chờ I/O/resource.
- `C`: thời gian công việc tiêu CPU.
- `N_threads`: ước lượng ban đầu nhằm giữ CPU bận nếu công việc đủ độc lập.

Ví dụ 4 vCPU, mỗi request dùng 20 ms CPU và 80 ms chờ:

~~~text
CPU cores          = 4
Wait time W        = 80 ms
Compute time C     = 20 ms
Wait / Compute     = 4
Initial heuristic  = 4 x (1 + 4) = 20 threads
~~~

**Công thức không phải “giá trị chuẩn” cho production.** Nó giả định workload đồng nhất, các lần chờ độc lập và downstream còn capacity. Nó không xét p99, GC, CPU throttling, DB pool, request burst, lock hay queue.

Dùng giá trị làm **giả thuyết để đo trên staging**, không cấu hình một cách máy móc. Ví dụ database chỉ có 8 connection mà mọi request giữ connection lâu thì 200 workers chỉ làm tăng waiters.

## 9. CPU-bound: cách tối ưu trước khi tăng workers

1. Xác nhận CPU saturation bằng process CPU, container CPU throttling và host metrics.
2. Dùng JFR/profiler để tìm code tiêu CPU: parser, crypto, compression, mapping JSON, vòng lặp.
3. Đo throughput, p50/p95/p99 và error rate ở các mức concurrency.
4. Phân biệt workers **busy** với threads **runnable** và thời gian CPU.
5. Cải thiện thuật toán, caching, batching hoặc serialization trước khi thay concurrency.
6. Giới hạn tác vụ CPU-intensive trong một pool riêng nếu cần.
7. Thử nhiều mức `maxThreads` trong staging với CPU budget cố định.
8. Chọn mức đáp ứng SLO với headroom, không đơn thuần RPS lớn nhất.
9. Canary và kiểm tra lại dưới traffic thực.

Nếu một request tiêu tốn 4 giây CPU-time, tạo thêm worker không thể làm một máy 4-core xử lý vô hạn request tương tự cùng lúc.

## 10. I/O-bound: worker bị giữ khi chờ

Ví dụ mã JDBC blocking:

~~~java
public String loadStatus(String id) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement query = connection.prepareStatement(
             "SELECT status FROM orders WHERE id = ?")) {

        query.setString(1, id);
        try (ResultSet rs = query.executeQuery()) {
            return rs.next() ? rs.getString(1) : null;
        }
    }
}
~~~

Ví dụ minh họa cách trả JDBC connection; chưa bao gồm auth, mapping lỗi hay transaction nghiệp vụ.

Trong lúc `getConnection()` hoặc `executeQuery()` blocking, request worker có thể giữ thread. Khi tải tăng:

- Một số request đang giữ connection và chạy SQL.
- Request khác chờ connection.
- Nhiều worker tiếp tục bị chiếm dù không dùng CPU.
- Latency và timeout tăng trước khi CPU đạt 100%.

Tăng `maxThreads` có thể giúp nhiều request **được bắt đầu**, nhưng database pool và SQL latency vẫn quyết định thông lượng. Cần đo borrow wait, connection hold time, locks và query duration.

## 11. JDBC pool là giới hạn riêng

Ví dụ Tomcat JNDI DataSource với DBCP2:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="EXAMPLE_ONLY_USE_SECRET_MANAGER"
        maxTotal="30"
        maxWaitMillis="3000"
        maxIdle="10"
        minIdle="5" />
</Context>
~~~

Mẫu học tập chưa phải cấu hình production hoàn chỉnh. Không đưa password thật vào source control; cần secret source và JDBC driver classpath đúng. `javax.sql.DataSource` vẫn là namespace JDBC dù Tomcat 10.1 sử dụng `jakarta.servlet`.

| Pool | Giới hạn connection | Chờ mượn connection |
|---|---|---|
| Tomcat DBCP2 | `maxTotal` | `maxWaitMillis` |
| Tomcat JDBC Pool | `maxActive` | `maxWait` |
| HikariCP | `maximumPoolSize` | `connectionTimeout` |

Không copy tham số của pool này sang pool khác. Nếu app Spring Boot tự tạo HikariCP, pool JNDI do Tomcat khai báo có thể không phải resource thực sự dùng.

### 200 workers và 30 DB connections

~~~text
Tomcat worker threads         200 max
JDBC pool                      30 max
Concurrent requests need DB   150
Connections in-use             30
Many remaining workers        WAITING for DB pool
CPU                           may remain low
Tail latency                  grows
~~~

Tăng worker không làm SQL nhanh hơn. Tăng JDBC pool phải xét DB CPU/locks/connection budget **toàn cluster** và rolling surge.

## 12. Ngân sách DB connection toàn cluster

Nếu có 4 Tomcat nodes, mỗi node có pool tối đa 40 connection:

~~~text
Steady state:
  4 Tomcat nodes x 40 = 160 maximum DB connections

Rolling canary adds one node:
  5 Tomcat nodes x 40 = 200 maximum DB connections
~~~

Nếu DB chỉ có ngân sách 180 connection dành cho web tier, rolling canary có thể vượt ngân sách dù steady-state bình thường.

Cần tính:

- Số node tối đa khi autoscale/rolling surge.
- Số DataSource trong từng ứng dụng.
- Background jobs và ứng dụng khác cùng database.
- DB max sessions và CPU/I/O/lock capacity.
- Timeouts, retries, connection leak và transaction dài.
- Headroom dành cho maintenance/monitoring/migrations.

Một request không nhất thiết giữ một connection. Có request không dùng DB, có request dùng nhiều pool; đo connection concurrency thực thay vì dựa chỉ trên worker count.

## 13. Gọi HTTP downstream và blocking latency

Một request hỗn hợp:

~~~text
Validate request                       5 ms CPU
Call payment HTTP API                400 ms blocking
Write database                        20 ms
Prepare response                       5 ms CPU
~~~

Nếu mã dùng HTTP client blocking, worker có thể bị giữ suốt thời gian chờ. Khi payment API chậm:

- Busy threads tăng.
- Outbound HTTP connection pool có thể cạn.
- Request mới bị chặn trước khi tới controller.
- Client retries nhân thêm traffic.
- p99 tăng nhưng CPU Tomcat vẫn còn rảnh.

Trước khi tăng thread:

1. Đặt connect/read/request deadline cho outbound HTTP.
2. Đo số connection tối đa tới từng upstream.
3. Áp dụng circuit breaker/bulkhead khi phù hợp.
4. Retry giới hạn với backoff/jitter và idempotency.
5. Không giữ JDBC connection xuyên qua network call nếu có thể tránh.
6. Cân nhắc async nếu muốn giải phóng HTTP worker trong lúc chờ.

Tăng `maxThreads` không sửa được upstream rate limit hoặc API outage.

## 14. Mixed workload và bulkhead

Cùng một ứng dụng có thể phục vụ:

- `GET /products`: từ cache, 2 ms CPU.
- `POST /orders`: SQL và payment API, 100–800 ms.
- `POST /reports/export`: tạo báo cáo 10–30 giây.
- `GET /health/live`: phản hồi rất ngắn.

Nếu các request export dài chạy đồng bộ không giới hạn, chúng có thể chiếm hết HTTP workers và làm cả health endpoint timeout.

Giải pháp:

- Đưa export thành **background job** với queue hữu hạn, trả job ID.
- Dùng bounded executor chuyên cho CPU-heavy tasks.
- Giới hạn concurrency theo endpoint/user/tenant.
- Áp dụng timeouts và rate limit theo loại công việc.
- Tách service/worker tier nếu cần isolation mạnh.
- Theo dõi queue length, job age và failure rate.
- Kiểm tra shared Executor có phục vụ nhiều workload khác nhau không.

**Bulkhead** nghĩa là ngăn một nhóm tác vụ làm cạn toàn bộ tài nguyên của nhóm khác. Chỉ tăng thread count không tạo được bulkhead.

## 15. Khi queueing và overload bắt đầu

Khi request tới nhanh hơn tốc độ hoàn thành, hàng đợi tăng:

- Throughput có thể không tăng, latency tăng mạnh.
- Client timeout rồi retry, gây load feedback loop.
- More in-flight requests tiêu thụ heap/thread stacks.
- Khi dependency hồi phục, backlog tạo burst.
- Monitoring thấy nhiều workers bận nhưng chưa biết đang chờ ở đâu.

Phải phân biệt:

| Queue/chỗ chờ | Ví dụ | Metrics |
|---|---|---|
| OS socket backlog | Connections chờ accept | OS backlog, Connector |
| Worker availability | Request chờ thread | Executor active/busy/queue |
| JDBC pool | `getConnection()` đợi | Pool active/idle/borrow wait |
| HTTP client pool | Chờ outbound connection | HTTP client pool/timeout |
| Application job queue | Export chưa được xử lý | Queue age/depth |
| Database lock | Transaction chờ lock | DB wait events/slow queries |

`acceptCount` không phải backlog chung cho mọi request logic; `maxConnections` không phải số SQL chạy đồng thời.

## 16. Timeouts khác nhau theo tầng

| Timeout | Nơi áp dụng | Không tương đương |
|---|---|---|
| Connector `connectionTimeout` | Đọc/chờ dữ liệu HTTP theo protocol | Controller execution deadline |
| Proxy upstream timeout | Proxy chờ response backend | JDBC wait timeout |
| JDBC pool `maxWaitMillis` | Chờ mượn connection | SQL execution timeout |
| JDBC statement timeout | Driver/query | Tổng request deadline |
| Outbound HTTP timeout | Kết nối/đọc API ngoài | Worker queue time |
| Application deadline | Tác vụ nghiệp vụ theo policy | Một timeout thành phần duy nhất |
| Client timeout | Client bỏ cuộc | Backend chắc chắn đã hủy tác vụ |

Ví dụ mất cân đối:

~~~text
Browser timeout          2 seconds
Proxy upstream timeout   5 seconds
JDBC maxWait            10 seconds
DB statement timeout    60 seconds
~~~

Client có thể bỏ cuộc trong khi worker chưa mượn được connection. Server vẫn tiếp tục xử lý, làm saturation thêm nặng.

Phân bổ deadline từ mục tiêu người dùng và dùng cancel/retry/idempotency phù hợp. Không tăng timeout vô hạn chỉ để ngăn HTTP 504.
## 17. Servlet Async giải phóng worker, không xóa giới hạn I/O

Servlet hỗ trợ async processing, cho phép request rời HTTP worker ban đầu khi phần công việc còn lại xử lý ở một luồng hoặc cơ chế async khác.

Ví dụ minh họa sử dụng `AsyncContext.start()` để container sắp xếp tác vụ:

~~~java
@WebServlet(value = "/async/demo", asyncSupported = true)
public class AsyncDemoServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        AsyncContext context = request.startAsync();
        context.setTimeout(3000);

        context.start(() -> {
            try {
                response.setContentType(
                    "text/plain;charset=UTF-8");
                response.getWriter().write("DONE");
            } catch (IOException e) {
                getServletContext().log(
                    "Async response failed", e);
            } finally {
                context.complete();
            }
        });
    }
}
~~~

Đoạn trích minh họa lifecycle, cần imports, timeout/error listener, kiểm soát race giữa timeout và `complete()`, cơ chế cancel và tài nguyên thích hợp để dùng production. Không nên tạo một thread pool không giới hạn cho từng request.

Khi async task gọi JDBC blocking, **một thread của executor xử lý tác vụ vẫn có thể chờ database**, dù HTTP Connector worker ban đầu được giải phóng. Cần quan sát task executor, DB pool và số async requests đang tồn tại, không chỉ `currentThreadsBusy`.

Với công việc chờ hàng phút hoặc hàng giờ, queue/job worker riêng thường đáng tin cậy hơn việc giữ HTTP response async quá lâu.

## 18. Virtual threads: rẻ hơn khi chờ, không tăng năng lực database

Các bản Tomcat/JDK tương thích có thể dùng virtual thread executor, chẳng hạn `org.apache.catalina.core.StandardVirtualThreadExecutor` với Java 21+ theo hỗ trợ cụ thể của phiên bản Tomcat.

Ví dụ định hướng:

~~~xml
<Service name="Catalina">
    <Executor
        name="virtualExecutor"
        className="org.apache.catalina.core.StandardVirtualThreadExecutor" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="virtualExecutor" />

    <!-- Engine -->
</Service>
~~~

Đây là trích đoạn, phải kiểm tra tài liệu đúng phiên bản Tomcat, JDK và implementation trước khi triển khai.

Virtual threads giúp giảm chi phí gắn một platform thread cho nhiều tác vụ blocking I/O tương thích, nhưng:

- CPU-bound vẫn bị giới hạn bởi CPU cores.
- JDBC pool, SQL query capacity, lock contention vẫn hữu hạn.
- Outbound HTTP connection pool/rate limit không tự tăng.
- Hàng nghìn virtual threads có thể cùng chờ một tài nguyên, làm tăng memory/queue/timeouts.
- Thread-local, transaction scope, logging context và library cũ cần kiểm tra.
- Một số blocking/native/synchronized operations có thể ảnh hưởng khả năng carrier threads theo JDK/version.
- Admission control và quota downstream vẫn phải được thiết kế.

Không đổi sang virtual threads chỉ vì CPU thấp và HTTP chậm: trước hết xác định bottleneck ở scheduling, database pool hay upstream.

## 19. Keep-alive, HTTP/2 và WebSocket khác số worker

HTTP/1.1 keep-alive giữ connection mở giữa các request nhưng với NIO, idle socket không nhất thiết giữ một worker thread trong toàn bộ thời gian rảnh.

HTTP/2 có thể multiplex nhiều stream cùng lúc trên một TCP/TLS connection. Vì vậy:

- `maxConnections` không là maximum concurrent requests.
- Một connection nhàn rỗi không đồng nghĩa worker bận.
- Số active streams và HTTP request processing cần đo riêng.
- Các giới hạn stream của HTTP/2 có cấu hình/semantics riêng theo phiên bản.
- CPU-heavy hoặc blocking JDBC vẫn có thể bão hòa workers dù số TCP connections thấp.

WebSocket sau HTTP Upgrade có thể duy trì lâu dài nhưng không nhất thiết chiếm worker thread liên tục; message handling và gửi/nhận vẫn dùng tài nguyên runtime. Không tuning worker bằng cách đếm socket đang mở.

## 20. CPU quota của container, bộ nhớ và GC

Một Pod Kubernetes chạy trên host 32 cores có thể chỉ có quota 2 vCPU. Sizing theo số core host thay vì **capacity thực được cấp** sẽ tạo concurrency quá cao.

Theo dõi:

- Process CPU và container CPU throttling.
- GC pause duration, allocation rate và heap usage.
- Thread count, stack/native memory và OS limits.
- CPU run queue trong bối cảnh CPU quota.
- RSS, OOMKilled events, file descriptors.
- Số request chờ CPU so với chờ JDBC hoặc downstream.

Tăng platform threads thường làm tăng overhead stack và scheduling; nhưng không mặc định mỗi thread dùng trọn một kích thước stack cố định về mặt resident memory. Mức thực phụ thuộc JVM/OS và khả năng commit.

Nếu CPU throttling nhiều, tăng workers có thể làm p99 tệ hơn. Giải pháp có thể là tối ưu CPU per request, tăng CPU budget được phê duyệt hoặc scale-out thay vì chỉnh `maxThreads` tiếp.

## 21. Tải toàn cluster và ngân sách tài nguyên chung

~~~text
                   Load balancer
                   /      |      \
               Tomcat A Tomcat B Tomcat C
                4 vCPU   4 vCPU   4 vCPU
                JDBC 25  JDBC 25  JDBC 25
                      \   |   /
                       Database
~~~

Mỗi Tomcat có giới hạn worker/DB pool riêng, nhưng database và downstream API là tài nguyên chia sẻ. Khi tăng node hoặc workers:

- Tổng request concurrency có thể tăng.
- Tổng JDBC connections tối đa có thể tăng.
- API bên ngoài gặp rate limit hoặc quá tải.
- CPU tổng tăng nhưng throughput không tăng nếu database là bottleneck.
- Khi rút một node, những node còn lại có thể đột ngột bão hòa.

Capacity planning cần tính steady-state, autoscaling max, canary/rolling surge và background workers. Sizing một node có vẻ tốt không có nghĩa toàn cluster có thể dồn hàng nghìn request vào database.

## 22. Baseline trước khi thay bất kỳ tham số nào

| Nhóm | Metric | Ý nghĩa |
|---|---|---|
| Business | Request throughput, success/error rate | Thông lượng có ích |
| Latency | p50/p95/p99, timeout rate | Tail latency và SLO |
| Tomcat | Busy/current threads, queue, requests | Worker saturation |
| JVM | CPU, GC, heap, thread count | CPU/GC bottleneck |
| JDBC | Active/idle, borrow wait, pool timeouts | Database pool starvation |
| DB | Query latency, locks, CPU/I/O | Downstream capacity |
| Proxy | 502/503/504, retries, upstream latency | Lỗi không thấy trong Tomcat |
| Deployment | Node count, version, CPU limit | So sánh đúng điều kiện |

Cần baseline **trước và sau** thay đổi, với cùng workload và tài nguyên. Không đổi đồng thời thread count, JDBC pool, SQL, proxy timeout rồi không biết yếu tố nào gây kết quả.

Đo theo instance và endpoint; request health ngắn có thể che một export nặng CPU hoặc một endpoint checkout đợi DB lâu.

## 23. JMX và metrics của đúng Executor

Tomcat có MBean cho ThreadPool/Executor, Connector, RequestProcessor và những thành phần khác. Tên ObjectName/attribute có thể khác theo Tomcat version, protocol và cách cấu hình Executor.

Các chỉ số hữu ích:

- Current threads busy, thread count và max capacity thực tế.
- Queue depth/saturation nếu Executor expose.
- Request count, processing time, error count.
- Number of active HTTP/2 streams hoặc connection count theo hỗ trợ.
- Async requests vẫn chưa hoàn thành.
- JDBC pool active/idle/waiters và outbound HTTP pool.
- JVM CPU, GC, heap và thread states.

Khi Connector dùng shared Executor, đo tại **Executor hữu hiệu**, không chỉ đọc giá trị `maxThreads` của Connector rồi suy diễn.

JMX remote là bề mặt quản trị nhạy cảm. Không mở ra Internet chỉ để tạo dashboard; dùng kênh tin cậy, permission tối thiểu hoặc exporter đã được bảo vệ.

## 24. Thread dump, JFR và cách đọc chứng cứ

Trong môi trường được phép, một thao tác chẩn đoán JVM:

~~~bash
jcmd <JAVA_PID> Thread.print
~~~

Thay `<JAVA_PID>` bằng PID thật, bảo vệ thread dump vì stack có thể chứa thông tin nội bộ. `jcmd` cần JDK tools và quyền tiến trình phù hợp.

| Dấu hiệu | Giả thuyết | Xác minh |
|---|---|---|
| Nhiều worker RUNNABLE trong parsing/nén | CPU-bound | CPU profiler/JFR |
| Nhiều worker WAITING ở `getConnection()` | JDBC pool starvation | Pool active/waiters/DB query |
| Nhiều worker đợi socket read | External API latency | Upstream metrics và timeout |
| Threads BLOCKED ở cùng monitor | Lock contention | Lock owner/critical section |
| CPU throttling/GC pause tăng | Runtime thiếu capacity | CPU quota, GC log |
| Nhiều threads nhưng CPU thấp | Blocking/queue/resource wait | Stack sampling, executor metrics |

Một thread dump là ảnh chụp một thời điểm. Lấy vài mẫu hợp lý và so sánh cùng pool metrics/HTTP latency. Trạng thái WAITING có thể bình thường; đừng đánh giá chỉ bằng một stack.

Java Flight Recorder (JFR) có thể giúp tìm CPU hotspots, allocation, blocking và scheduling events theo hỗ trợ của JDK. Không bật recording quá chi tiết dài ngày trên production nếu chưa đánh giá overhead và bảo mật file ghi.

## 25. Quy trình benchmark có thể lặp lại

1. Xác nhận bản Tomcat/JDK, Connector protocol và shared Executor.
2. Chọn workload gần thực tế: tỷ lệ CPU-bound, I/O-bound, request sizes và cache behavior.
3. Xác định SLO: throughput cần đạt, p95/p99, error budget.
4. Warm up JVM, JIT và connection pools trước lượt đo chính.
5. Giữ cố định node count, DB capacity, proxies và release version.
6. Đo baseline tại nhiều mức concurrency tới điểm bắt đầu saturation.
7. Chỉ đổi **một tham số** mỗi lượt, ví dụ `maxThreads`.
8. Đo đủ dài để xuất hiện GC và pool behavior ổn định.
9. So sánh RPS, p95/p99, errors, CPU và các pool wait.
10. Chọn cấu hình đạt mục tiêu với headroom, thử burst và soak test.
11. Canary/rolling rollout, giám sát traffic thật, có rollback.
12. Ghi số liệu để không phải đoán lại trong lần upgrade sau.

Nếu DB đang chịu tải của hệ thống khác hoặc workload generator biến động, công bố giới hạn phép đo; đừng chọn một “giá trị tối ưu” không thể tái hiện.

## 26. Ví dụ load test bằng k6 trên staging

Ví dụ dành cho **môi trường thử nghiệm được phép**, dữ liệu giả và endpoint read-only. Chỉ chạy khi công cụ đã được cài và nhóm quản lý hạ tầng cho phép.

~~~javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
    stages: [
        { duration: "1m", target: 10 },
        { duration: "2m", target: 30 },
        { duration: "2m", target: 60 },
        { duration: "1m", target: 0 }
    ],
    thresholds: {
        http_req_failed: ["rate<0.01"],
        http_req_duration: ["p(95)<1000"]
    }
};

export default function () {
    const res = http.get(
        __ENV.TARGET_URL ||
        "https://staging.example.test/shop/products"
    );
    check(res, { "response status 200": r => r.status === 200 });
    sleep(0.2);
}
~~~

Ngưỡng p95 dưới 1.000 ms và failure rate 1% chỉ là ví dụ, không phải SLO cho mọi dịch vụ.

Đây là **closed-loop VU test**: request rate bị ảnh hưởng bởi latency và số VU. Khi response chậm, VU có thể phát request ít hơn, che overload. Nếu cần kiểm tra arrival rate/burst, dùng load generator có mô hình **open-loop arrival rate** và guardrails an toàn.

Đừng chọn winner bằng RPS duy nhất: so sánh p95/p99, error rate, CPU, busy threads và DB borrow wait.

## 27. Case study CPU-bound: tạo báo cáo nặng

**Bối cảnh:** API tạo ảnh/tài liệu chạy trên 4 vCPU, không dùng DB trong phần xử lý chính. Tăng concurrency làm throughput gần như không tăng.

~~~text
CPU utilization           ~ 95-100%
Throughput                gần như đứng yên
p95 latency               tăng mạnh
Runnable threads          nhiều
JDBC pool                 gần như idle
~~~

Đây là bằng chứng gợi ý **CPU saturation**. Tăng `maxThreads` sẽ cho nhiều tác vụ cùng tranh CPU hơn mà không tăng số core.

Hướng xử lý:

1. Profile CPU để tìm phần thuật toán tốn thời gian.
2. Giảm payload/độ phức tạp đầu ra theo yêu cầu nghiệp vụ.
3. Dùng bounded executor/job queue cho tác vụ dài.
4. Giới hạn số CPU-heavy jobs theo CPU budget.
5. Scale-out nếu công việc có thể phân chia và ngân sách cho phép.
6. Đo lại throughput/p95/p99 và tác động lên request nhẹ.

Với tỉ lệ báo cáo nặng nhỏ, quan sát ảnh hưởng lên endpoint bình thường đang dùng chung worker pool cũng quan trọng.

## 28. Case study I/O-bound: DB và payment

**Bối cảnh:** API tạo đơn dùng JDBC pool 25 connection, payment API thường mất 300–600 ms.

~~~text
Tomcat maxThreads        200
Busy workers             180
Process CPU               25%
JDBC active               25/25
JDBC borrow wait         cao
Payment API p95          650 ms
HTTP p99                 tăng
~~~

Không kết luận CPU còn dư 75% nên tăng `maxThreads` lên 500. Cần phân rã:

- Request đợi JDBC connection bao lâu?
- Có giữ connection trong lúc gọi payment API không?
- SQL bao lâu, có lock waits không?
- HTTP client pool có cạn không?
- Retry có đang nhân tải không?

Có thể cải thiện bằng cách thu ngắn transaction, trả connection trước outbound call, dùng outbox/workflow nếu nghiệp vụ cho phép, đặt deadline/bulkhead và kiểm soát concurrency.

Chỉ tăng workers khi **đã chứng minh thread availability là bottleneck thực và downstream có khả năng xử lý thêm**.

## 29. Tách workload dài khỏi request path

Giả sử ứng dụng có:

~~~text
GET  /api/products     < 100 ms thường lệ
POST /api/orders       100-500 ms, JDBC + HTTP
POST /api/export       10-30 s, CPU + file I/O
~~~

Một thiết kế tốt hơn giữ HTTP request mở lâu:

1. Ghi job export vào queue bền vững và có giới hạn.
2. Dùng job workers riêng, trạng thái job lưu trong storage.
3. Trả `202 Accepted` cùng job ID để client kiểm tra.
4. Dùng quota theo user/tenant và kiểm tra quyền khi tải file kết quả.
5. Áp dụng timeout và concurrency budget riêng cho orders.
6. Giữ Tomcat request threads tập trung tiếp nhận và trả response.
7. Giám sát queue age, job completion/error SLI.
8. Nếu dùng WebSocket báo tiến độ, bảo vệ auth và message flow riêng.

Với app nhỏ, Async Servlet có thể đủ. Với tác vụ dài và yêu cầu retry/khôi phục, job queue giúp isolation đáng tin hơn chỉ tăng thread count.

## 30. Triển khai production và rollback

Sau khi benchmark staging:

1. Ghi change ticket, cấu hình cũ/mới, giả thuyết và SLO.
2. Xác định sửa Connector hay shared Executor; không đổi sai nơi.
3. Kiểm tra CPU/memory/DB resources và các limits liên quan.
4. Chạy configtest để phát hiện lỗi cấu hình:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

5. Canary một node/tập nhỏ, bảo đảm LB route và session policy.
6. Theo dõi busy threads, error rate, p95/p99, CPU, GC, JDBC wait và proxy timeout.
7. Rollback nếu throughput không tăng, tail latency xấu, DB saturation hoặc lỗi mới tăng.
8. Chỉ mở rộng rollout sau một cửa sổ quan sát hợp lý.
9. Ghi kết quả và điều kiện workload mà cấu hình được chứng minh là phù hợp.

Configtest không chứng minh sizing tối ưu. Không đồng thời thay `maxThreads`, JDBC `maxTotal`, DB limits và proxy timeouts nếu muốn tìm nguyên nhân.

## 31. Troubleshooting theo triệu chứng

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Tăng maxThreads nhưng RPS không đổi | CPU/DB/upstream đã bão hòa | CPU, JDBC wait, API latency |
| Busy threads 100%, CPU thấp | Blocking I/O hoặc pool wait | Thread dump, DB/HTTP pools |
| CPU cao, ít threads busy | CPU-heavy hoặc quota throttling | CPU profiler, container quota |
| Thread count vượt maxThreads | Nhiều pool/JVM threads | Thread names và ownership |
| Sửa Connector maxThreads không hiệu lực | Connector dùng shared Executor | `executor` reference, JMX |
| Nhiều client connections nhưng ít busy workers | Keep-alive/NIO/HTTP2 | Connections vs streams |
| Tăng JDBC pool làm DB chậm hơn | Lock/CPU/IO contention | DB waits/query plans |
| p99 xấu khi concurrency tăng | Queueing và contention | Latency histogram, queue depth |
| Nhiều 504 ở proxy | Backend chờ DB/API quá lâu | Timeouts, retries, tracing |
| 503 tăng nhưng accepted latency tốt | Admission control quá chặt hoặc thiếu capacity | Reject rate và SLO |
| Virtual threads vẫn chậm | DB pool/CPU/downstream limits | Resource saturation |
| Export làm liveness timeout | CPU-heavy jobs/shared workers | Bulkhead, job queue |
| Một node chậm hơn | Config drift, quotas, warm-up, bad build | Per-node comparison |
| Rolling deploy gây DB exhaustion | Surge tăng tổng JDBC connections | DB global budget |

Một số metric “currentThreadsBusy=160” không nói đủ để quyết định sửa gì; cần biết **worker đang xử lý hay đang chờ tài nguyên nào**.

## 32. Checklist tuning theo đặc điểm tác vụ

- [ ] Đã phân loại CPU-bound/I/O-bound/mixed dựa trên profiling và request traces.
- [ ] Đã xác nhận Connector protocol và shared Executor có được dùng hay không.
- [ ] Biết khác biệt giữa `maxThreads`, `maxConnections`, `acceptCount`, keep-alive và HTTP/2 streams.
- [ ] Đã đo RPS, p50/p95/p99, error rate, CPU, GC và busy threads trước thay đổi.
- [ ] CPU cores được tính theo quota/capacity thực của instance/container.
- [ ] Không chọn `maxThreads = CPU cores` hoặc `maxThreads = JDBC maxTotal` làm quy tắc tuyệt đối.
- [ ] Có số liệu thời gian chờ I/O so với thời gian CPU.
- [ ] Đã đo JDBC borrow wait/hold time, HTTP client pool và DB lock waits.
- [ ] Tác vụ CPU-heavy/long-running được giới hạn bằng bounded executor hoặc job queue khi cần.
- [ ] Đã đặt timeouts, retries, rate limit và overload protection hợp lý.
- [ ] Không giữ JDBC connection trong lúc chờ API ngoài nếu có thể tránh.
- [ ] Async/virtual threads được đánh giá dựa trên implementation và downstream, không coi là tài nguyên vô hạn.
- [ ] Ngân sách JDBC/CPU/upstream quota được tính toàn cluster, gồm rolling surge.
- [ ] Dashboard có metrics theo node, Executor, Connector, JDBC, database và real traffic.
- [ ] Benchmark có warm-up, workload lặp lại, thay một biến và đo p95/p99.
- [ ] Đã có staging test cho burst, retry storm và soak.
- [ ] Canary/rollback được xác định khi điều chỉnh production.
- [ ] Không mở JMX hoặc diagnostic endpoint công khai chỉ vì cần giám sát.
- [ ] Kết quả sizing được lưu cùng workload, resources và release version đã thử.

**Kết luận:** Điều chỉnh số worker threads của Tomcat phải xuất phát từ **đặc điểm tác vụ và tài nguyên đang nghẽn**, không từ một con số khuyến nghị chung. Với CPU-bound, thêm thread có thể chỉ làm tăng cạnh tranh CPU; với blocking I/O-bound, nhiều thread giúp che thời gian chờ nhưng sớm đụng JDBC pool hoặc downstream. Shared Executor, async Servlet và virtual threads thay đổi cách phân phối công việc chứ không xóa giới hạn tài nguyên. Hãy đo throughput, p95/p99, CPU, busy threads, pool wait và lỗi trên cùng workload, thay đổi có kiểm chứng và giữ khả năng rollback để đạt hiệu năng production ổn định.



