# Đánh giá tải trên database, socket và heap khi tăng concurrency

Virtual thread cho phép Java tạo một thread cho mỗi tác vụ blocking mà không cần giữ một platform thread của hệ điều hành trong suốt thời gian chờ. Điều này giúp xây dựng server xử lý nhiều request đồng thời theo mô hình thread-per-request, đặc biệt khi request thường chờ HTTP, JDBC, socket hoặc file I/O.

Tuy nhiên, virtual thread không làm tài nguyên phía sau trở nên vô hạn. Một ứng dụng có thể tạo rất nhiều virtual thread nhưng vẫn chỉ có vài chục database connection, một số lượng hữu hạn socket/file descriptor, giới hạn băng thông và một ngân sách heap nhất định. Khi tăng concurrency, nhiều virtual thread có thể cùng chờ connection, giữ request payload trong heap hoặc mở quá nhiều kết nối tới dịch vụ ngoài.

Do đó, cần đánh giá concurrency theo từng loại tài nguyên. Giới hạn tổng request đang xử lý; đặt quota riêng cho database, từng dịch vụ HTTP và các tác vụ tốn bộ nhớ; đặt timeout và backpressure; sau đó load test để xác nhận throughput, latency, heap, socket và connection pool vẫn nằm trong ngân sách.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và buffer; kiểm soát vòng đời cấp phát/thu hồi, đặt timeout, giới hạn tải, theo dõi JVM/container và xử lý nghẽn hoặc rò rỉ. Trọng tâm là đánh giá tác động lên database, socket và heap khi tăng số tác vụ đồng thời bằng virtual thread.

## 1. Virtual thread thay đổi chi phí thread, không xóa giới hạn tài nguyên

Virtual thread là thread được JVM lập lịch trên một nhóm platform thread gọi là carrier thread. Khi virtual thread thực hiện thao tác blocking được JVM hỗ trợ, nó thường có thể unmount khỏi carrier để carrier xử lý virtual thread khác. Khi thao tác sẵn sàng tiếp tục, virtual thread được mount lại để chạy.

| Đặc điểm | Platform thread | Virtual thread |
|---|---|---|
| Ánh xạ với OS thread | Thường một-một | Nhiều virtual thread dùng chung một số carrier thread |
| Stack | Stack native gắn với OS thread | Stack được quản lý theo stack chunk trên heap |
| Chi phí tạo/chờ | Cao hơn, chịu giới hạn OS thread | Thấp hơn cho nhiều tác vụ blocking |
| Tác vụ CPU-bound | Chạy theo số core và scheduler | Vẫn cạnh tranh CPU và carrier |
| Blocking I/O | Có thể giữ OS thread trong lúc chờ | Nhiều API blocking của JDK có thể unmount virtual thread |
| Tài nguyên bên ngoài | Vẫn cần socket, connection, buffer | Vẫn cần socket, connection, buffer |

Virtual thread giúp giảm chi phí duy trì nhiều luồng chờ I/O. Nó không tăng số database connection, giới hạn file descriptor, throughput của remote service hoặc dung lượng heap của container.

### 1.1. Một virtual thread cho mỗi tác vụ

Từ JDK 21, virtual thread đã là API final. Có thể tạo executor theo mô hình một virtual thread cho mỗi task:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest(request));
}
~~~

Executor này không phải thread pool có số worker cố định. Mỗi task được giao một virtual thread riêng; không nên dùng nó như cơ chế tự giới hạn concurrency. Nếu producer submit hàng trăm nghìn task, ứng dụng có thể tạo hàng trăm nghìn virtual thread và giữ lượng lớn task/request context trong heap.

Không cần pool virtual thread để tái sử dụng thread như platform thread pool. Hãy tạo virtual thread cho từng tác vụ, nhưng giới hạn số tác vụ được nhận và số thao tác đồng thời tới dependency bằng admission control, semaphore, rate limit hoặc quota phù hợp.

### 1.2. Virtual thread không làm CPU-bound work chạy nhanh hơn

Virtual thread phù hợp với nhiều workload có thời gian chờ I/O. Với phép tính CPU-bound, số virtual thread lớn không làm tăng số core. Nếu tạo quá nhiều tác vụ tính toán cùng lúc, chúng vẫn cạnh tranh CPU và có thể làm request latency xấu đi.

Hãy phân loại workload:

- I/O-bound: nhiều thời gian chờ socket/database; virtual thread có thể giúp tăng concurrency với chi phí thread thấp hơn.
- CPU-bound: phần lớn thời gian chạy tính toán; giới hạn concurrency gần ngân sách CPU và cân nhắc executor CPU-bound.
- Mixed: tách giai đoạn I/O và tính toán, áp dụng giới hạn riêng cho từng giai đoạn.

## 2. Concurrency là số công việc đang tồn tại cùng lúc

Concurrency là số request/task đang được xử lý hoặc đang chờ hoàn tất tại một thời điểm. Nó khác throughput (số request hoàn thành trong một đơn vị thời gian) và khác số thread OS.

Định luật Little cho hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số công việc trung bình đang ở trong hệ thống (in-flight concurrency).
- \(\lambda\): throughput trung bình, ví dụ request/giây.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, dịch vụ hoàn thành trung bình 500 request/giây và mỗi request ở trong hệ thống trung bình 0,4 giây:

\[
L = 500 \times 0.4 = 200
\]

Hệ thống có khoảng 200 request đang tồn tại cùng lúc ở trạng thái ổn định. Nếu latency tăng lên 2 giây trong khi throughput giữ 500 request/giây, số request in-flight trung bình có thể tăng lên khoảng 1.000.

Điều này giải thích vì sao dependency chậm có thể làm heap và số virtual thread tăng nhanh ngay cả khi request rate không đổi. Các request ở lâu hơn, giữ nhiều object và resource lâu hơn.

Little's Law là quan hệ trung bình trong hệ thống ổn định; không dùng nó để dự đoán chính xác burst, tail latency hoặc hệ thống đang quá tải không ổn định. Cần load test và đo p95/p99 để chọn giới hạn thực tế.

## 3. Lập ngân sách concurrency theo từng lớp

Một giới hạn tổng duy nhất thường không đủ. Một request có thể đồng thời dùng heap, database connection, outbound socket, file descriptor và CPU. Mỗi lớp có capacity khác nhau.

| Lớp tài nguyên | Câu hỏi cần trả lời | Cơ chế kiểm soát |
|---|---|---|
| Request/in-flight | Có bao nhiêu request được xử lý cùng lúc? | Admission control, concurrency limit |
| Database | Có bao nhiêu query/transaction được chạy đồng thời? | Connection pool, semaphore, query timeout |
| Outbound HTTP/socket | Có bao nhiêu request/kết nối tới từng dependency? | HTTP client pool, per-host limit, rate limit |
| Heap | Mỗi request giữ bao nhiêu object/payload? | Payload limit, bounded queue, streaming |
| File descriptor | Process có thể mở bao nhiêu socket/file? | OS limit, connection reuse, close đúng lifecycle |
| CPU | Có bao nhiêu công việc tính toán cùng lúc? | CPU executor, admission control |
| Remote service | Dependency chịu được bao nhiêu request/giây và đồng thời? | Quota, circuit breaker, backpressure |

Một mô hình capacity đơn giản:

\[
\text{Accepted concurrency}
\le
\min(
\text{request budget},
\text{database budget},
\text{socket budget},
\text{heap budget},
\text{remote-service budget}
)
\]

Trong thực tế, mỗi request có thể dùng các tài nguyên khác nhau. Vì vậy, thường cần giới hạn tổng request và thêm quota theo từng dependency thay vì lấy một con số duy nhất cho toàn ứng dụng.

## 4. Database connection pool là giới hạn quan trọng

Virtual thread không tạo thêm database connection. Nếu connection pool có tối đa 30 connection, tại một thời điểm chỉ có tối đa khoảng 30 connection được cấp từ pool đó. Hàng nghìn virtual thread có thể cùng chờ connection, giữ request context, payload và stack chunk trong heap.

Hệ quả khi tăng concurrency mà không giới hạn database:

- Số virtual thread chờ connection tăng.
- Thời gian acquire connection tăng.
- Request giữ heap lâu hơn.
- Queue nội bộ của pool và queue ở tầng ứng dụng tăng.
- Database có thể bị quá tải do quá nhiều query/transaction đồng thời.
- Latency tăng kéo theo số request in-flight tăng theo Little's Law.

### 4.1. Không dùng số virtual thread làm số connection

Không tạo một database connection cho mỗi virtual thread rồi giả định database có thể phục vụ tất cả. Connection là tài nguyên đắt và thường có giới hạn ở database server, network và pool.

Một thiết kế thường dùng:

- Dùng connection pool dùng chung, có maximum size rõ ràng.
- Giữ connection trong thời gian query/transaction cần thiết.
- Đóng connection bằng try-with-resources để trả về pool.
- Đặt connection acquisition timeout và query/statement timeout.
- Giới hạn số request đang thực hiện DB bằng semaphore hoặc quota.
- Theo dõi active, idle, pending connection và thời gian acquire.

Ví dụ minh họa giới hạn số thao tác DB:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.RejectedExecutionException;
import javax.sql.DataSource;

final class CustomerRepository {
    private final DataSource dataSource;
    private final Semaphore dbPermits = new Semaphore(24);

    CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    Customer findById(long id) throws Exception {
        if (!dbPermits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException("Database đang quá tải");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(
                     "select id, name from customer where id = ?")) {
            statement.setLong(1, id);
            statement.setQueryTimeout(2);

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return null;
                }
                return new Customer(
                        result.getLong("id"),
                        result.getString("name"));
            }
        } finally {
            dbPermits.release();
        }
    }
}
~~~

Đây là ví dụ minh họa; Customer là kiểu nghiệp vụ của ứng dụng. dbPermits nên nhỏ hơn hoặc bằng capacity dành cho ứng dụng trong connection pool. Mọi đường truy cập DB cần tuân thủ cùng quota nếu muốn giới hạn tổng; một semaphore riêng cho từng repository có thể không bảo vệ được pool dùng chung.

Nếu tryAcquire hết thời gian, request bị từ chối sớm thay vì chờ vô hạn. Nếu nghiệp vụ cần chờ, có thể dùng thời gian chờ ngắn và có giới hạn; nhưng các virtual thread chờ permit vẫn tồn tại và giữ request state/heap.

### 4.2. Không giữ connection khi không cần

Không giữ connection trong lúc gọi HTTP khác, chờ người dùng, xử lý file lớn hoặc thực hiện CPU work dài nếu transaction không yêu cầu. Connection bị giữ lâu làm giảm capacity cho request khác.

Một flow thường dùng:

1. Acquire connection.
2. Thực hiện query/transaction cần thiết.
3. Đọc dữ liệu cần thiết hoặc stream theo cơ chế có giới hạn.
4. Commit/rollback và đóng resource.
5. Thực hiện công việc không cần DB sau khi connection đã được trả.

Nếu phải giữ transaction qua nhiều bước, đánh giá thời gian transaction, lock contention và số connection đồng thời. Tăng virtual thread có thể làm nhiều transaction cùng tồn tại hơn và tăng lock wait ở database.

### 4.3. Theo dõi database pool và database server

Theo dõi tối thiểu:

- Maximum/total/active/idle connections.
- Pending borrowers hoặc số thread/task chờ connection.
- Connection acquisition latency và timeout count.
- Query duration, transaction duration và query timeout.
- Database CPU, active session, lock wait, deadlock và connection limit.
- Số connection mở theo từng replica và tổng trên toàn cụm.

Nếu mỗi replica có pool 30 connection và chạy 20 replica, tổng capacity cấu hình có thể lên tới 600 connection. Phải tính theo toàn cụm và đối chiếu giới hạn database server; không chỉ xem từng container.

## 5. Socket và outbound HTTP khi concurrency tăng

Mỗi kết nối TCP có thể tiêu thụ file descriptor, socket state, kernel memory và buffer gửi/nhận. Virtual thread có thể chờ socket hiệu quả hơn về carrier thread, nhưng socket vẫn là tài nguyên hữu hạn.

Nếu mỗi request tạo một HTTP client hoặc socket mới:

- File descriptor tăng.
- Handshake và TLS setup tăng CPU/latency.
- Socket ở trạng thái TIME_WAIT có thể tăng sau khi đóng nhiều kết nối ngắn.
- Ephemeral port có thể bị sử dụng nhanh.
- Kernel socket buffer và connection tracking tiêu thụ tài nguyên.
- Remote service có thể từ chối kết nối hoặc rate-limit.

### 5.1. Tái sử dụng HTTP client và connection

Tạo HTTP client dùng chung theo cấu hình và lifecycle của ứng dụng thay vì tạo client cho mỗi request. Tái sử dụng keep-alive connection, connection pool và TLS session theo khả năng của client.

Với HTTP/2, nhiều request có thể multiplex trên một kết nối, nhưng vẫn có giới hạn concurrent streams, flow control và capacity của remote service. Không coi một socket HTTP/2 là khả năng phục vụ vô hạn.

Đặt giới hạn phù hợp:

- Maximum connections tổng và theo host/route.
- Maximum concurrent requests hoặc streams.
- Connect timeout, response/read timeout và deadline tổng thể.
- Idle connection timeout và eviction.
- Giới hạn retry và backoff.
- Response body size và thời gian tiêu thụ body.

Luôn đóng/consume response body theo API client để connection được trả về pool. Nếu body không được đóng, connection có thể bị giữ và pool cạn dù request đã nhận header.

### 5.2. Giới hạn riêng theo remote service

Một ứng dụng có thể gọi nhiều dịch vụ với capacity khác nhau. Dùng một semaphore chung cho tất cả outbound calls có thể khiến dịch vụ chậm chiếm hết permit của dịch vụ nhanh.

Nên đặt quota riêng theo dependency:

- Payment API: giới hạn concurrency theo quota nhà cung cấp.
- Search API: giới hạn khác theo latency và rate limit.
- Object storage: giới hạn theo băng thông và số upload đồng thời.
- Internal service: giới hạn theo capacity đã thống nhất.

Ngoài concurrency limit, dùng rate limit khi remote service quy định request/giây. Concurrency limit kiểm soát số request đang tồn tại; rate limit kiểm soát tốc độ gửi request. Hai cơ chế bổ sung cho nhau.

### 5.3. File descriptor và giới hạn OS

Trên Linux, socket và file đang mở tiêu thụ file descriptor. Kiểm tra giới hạn tiến trình bằng:

~~~bash
cat /proc/<pid>/limits
ls /proc/<pid>/fd | wc -l
~~~

Max open files thường phản ánh RLIMIT_NOFILE. Container có thể kế thừa giới hạn từ runtime/host. Nếu FD count tiến gần limit, việc mở socket/file mới có thể thất bại dù heap và virtual thread vẫn còn capacity.

Đừng chỉ tăng ulimit -n để xử lý lỗi. Kiểm tra FD theo loại, connection reuse, response body cleanup, file stream close và socket leak trước.

## 6. Heap tăng theo số request đang tồn tại

Virtual thread không dùng một native stack cố định cho mỗi thread như platform thread, nhưng mỗi virtual thread vẫn có object và stack chunk được quản lý trên heap. Quan trọng hơn, nó giữ các biến cục bộ và object mà tác vụ đang tham chiếu.

Một request có thể giữ:

- Request/response object, DTO và authentication context.
- Payload JSON hoặc byte array.
- Query parameters, result set đã materialize và entity graph.
- Buffer gửi/nhận, compression state và TLS-related objects.
- Lambda/callback, future, tracing context và ThreadLocal values.
- Kết quả trung gian trong pipeline.

Khi concurrency tăng, lượng object đang sống có thể tăng gần tỷ lệ với số request in-flight, tùy payload và thời gian giữ dữ liệu.

Một ước lượng ngân sách:

\[
\text{In-flight heap}
\approx
\text{Concurrent requests}
\times
\text{Average retained bytes per request}
\]

Ví dụ, nếu mỗi request đang xử lý giữ trung bình 300 KiB object/payload và có 2.000 request đồng thời:

\[
2{,}000 \times 300\ \text{KiB}
\approx 586\ \text{MiB}
\]

Đây chỉ là ước lượng working set cho phần request đang tồn tại; chưa tính cache, shared object, framework, heap overhead, allocation tạm và các vùng JVM khác. Dùng retained heap và heap profile để đo trên workload thật.

### 6.1. Không materialize payload lớn cho mọi request

Nếu hàng nghìn virtual thread cùng đọc một file hoặc response lớn vào byte array, heap có thể cạn dù thread scheduling hoạt động tốt.

Các biện pháp:

- Đặt giới hạn request body và response body.
- Dùng streaming thay vì đọc toàn bộ payload vào heap.
- Xử lý theo chunk có kích thước giới hạn.
- Không giữ result set/entity graph lâu hơn cần thiết.
- Giải phóng buffer/response body ngay sau khi xử lý.
- Đặt concurrency riêng cho upload, download, export và batch lớn.

### 6.2. ThreadLocal trong virtual thread

Virtual thread có thể sử dụng ThreadLocal, nhưng không nên xem chúng như worker pool được tái sử dụng. Mỗi virtual thread có thể giữ một bản sao giá trị ThreadLocal trong suốt vòng đời của nó. Nếu tạo rất nhiều virtual thread và mỗi thread giữ object lớn, heap usage tăng đáng kể.

Không đặt cache lớn, connection, buffer pool hoặc object đắt tiền vào ThreadLocal trên virtual thread. Ưu tiên dependency injection, object scope theo request hoặc cơ chế context phù hợp. Nếu ThreadLocal được dùng, xóa giá trị khi kết thúc scope khi cần và không dùng nó làm nơi giữ tài nguyên cần close.

### 6.3. Virtual thread stack và -Xss

Stack của virtual thread được quản lý theo các stack chunk trên heap và có thể co giãn theo nhu cầu. Không nhân số virtual thread với -Xss để tính native stack budget như với platform thread. -Xss chủ yếu cấu hình stack của platform/carrier thread trong môi trường HotSpot; nó không phải giới hạn tổng memory cho virtual thread.

Virtual thread vẫn có thể giữ nhiều stack frame và object reference khi đang chờ. Một request bị block lâu có thể giữ toàn bộ object graph còn được tham chiếu bởi stack. Vì vậy, timeout và giới hạn in-flight vẫn cần thiết.

## 7. Admission control trước khi tạo quá nhiều công việc

Một virtual thread cho mỗi task không có nghĩa ứng dụng phải chấp nhận mọi task. Admission control quyết định có nhận thêm công việc hay không dựa trên capacity hiện tại.

Các cơ chế:

- Giới hạn tổng request in-flight.
- Giới hạn concurrency theo route/tenant/dependency.
- Rate limit theo client hoặc API key.
- Bounded queue cho công việc có thể chờ.
- Từ chối sớm khi capacity hết.
- Backpressure để producer giảm tốc.

Ví dụ giới hạn tổng request được nhận:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

final class RequestDispatcher implements AutoCloseable {
    private final Semaphore requestSlots = new Semaphore(500);
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();

    boolean submit(Request request) {
        if (!requestSlots.tryAcquire()) {
            return false;
        }

        try {
            executor.submit(() -> {
                try {
                    handle(request);
                } finally {
                    requestSlots.release();
                }
            });
            return true;
        } catch (RejectedExecutionException rejected) {
            requestSlots.release();
            throw rejected;
        }
    }

    @Override
    public void close() throws InterruptedException {
        executor.close();
    }
}
~~~

Đây là ví dụ minh họa cho giới hạn tổng số task được submit nhưng chưa hoàn tất. Ví dụ dùng ExecutorService.close(), có từ JDK 19; virtual thread đã final từ JDK 21. Trong ứng dụng thực tế, Request cần có kích thước body đã được giới hạn trước khi giữ lâu trong closure; cần xác định cách trả HTTP 429/503 khi submit trả false; và lifecycle server phải dừng nhận request trước khi đóng executor. Executor virtual thread không tạo pool worker cố định, nên semaphore mới là giới hạn concurrency ở đây.

Nếu semaphore được dùng với tryAcquire(timeout), các virtual thread chờ permit vẫn tồn tại và giữ context. Với tải lớn, từ chối sớm hoặc dùng queue có capacity rõ ràng thường dễ dự đoán hơn cho heap.

## 8. Giới hạn theo từng dependency bằng bulkhead

Bulkhead tách capacity để một dependency chậm không chiếm toàn bộ ứng dụng. Ví dụ:

| Resource | Giới hạn minh họa | Vì sao |
|---|---:|---|
| Tổng request in-flight | 500 | Giữ heap và tổng công việc trong ngân sách |
| DB query đồng thời | 24 | Phù hợp số connection dành cho ứng dụng |
| Payment API | 20 | Theo quota và latency dịch vụ |
| Search API | 60 | Theo capacity và giới hạn của search cluster |
| Export lớn | 4 | Payload/heap mỗi tác vụ lớn |
| CPU-heavy report | 6 | Theo CPU quota và benchmark |

Các con số chỉ minh họa, không phải cấu hình mặc định. Phải lấy capacity từ database, remote service, CPU quota, heap profile và load test. Khi số replica thay đổi, tổng concurrency toàn cụm cũng thay đổi; cần tính lại quota theo replica.

Không đặt tất cả semaphore bằng cùng một giá trị. Database và API ngoài có capacity, latency và quota khác nhau. Nếu một request gọi nhiều dependency, xác định thứ tự acquire và release để tránh giữ permit không cần thiết hoặc tạo chu trình chờ.

## 9. Timeout, deadline và cancellation

Virtual thread làm việc chờ dễ mở rộng hơn nhưng không làm thao tác chờ tự kết thúc. Nếu một remote call không timeout, virtual thread có thể tồn tại lâu và giữ heap/resource.

Đặt timeout ở nhiều lớp:

- Request deadline tổng thể.
- Database connection acquisition timeout.
- Query/statement timeout.
- HTTP connect timeout.
- HTTP response/read timeout.
- Connection pool acquire timeout.
- Semaphore acquire timeout.
- Timeout cho shutdown và background task.

Deadline tổng thể cần giảm theo thời gian đã dùng ở các bước trước. Không đặt mỗi bước một timeout dài độc lập khiến tổng thời gian vượt SLA.

Khi timeout hoặc client disconnect:

1. Hủy task nếu công việc không còn cần thiết.
2. Đảm bảo cancellation truyền tới API I/O khi API hỗ trợ.
3. Đóng response body, statement, result set và connection.
4. Trả permit/semaphore trong finally.
5. Không retry vô hạn; dùng backoff, giới hạn số lần và deadline.

Interrupt không bảo đảm dừng được mọi native call hoặc thư viện không hợp tác. Cần kiểm tra API cụ thể và có cơ chế timeout ở tầng socket/database.

## 10. Virtual thread, carrier thread và pinning

Virtual thread được scheduler của JVM lập lịch trên carrier platform thread. Nếu virtual thread thực hiện thao tác blocking có thể unmount, carrier được giải phóng cho virtual thread khác. Nhưng có trường hợp virtual thread bị pin vào carrier, làm giảm khả năng tận dụng scheduler.

Các điểm cần lưu ý theo JDK:

- Trên JDK 21–23, blocking trong một số vùng synchronized có thể pin virtual thread vào carrier.
- Từ JDK 24, JEP 491 thay đổi monitor implementation để virtual thread có thể unmount trong phần lớn trường hợp dùng synchronized.
- Native method và một số thao tác native/foreign có thể vẫn pin carrier; kiểm tra tài liệu và JFR của JDK đang chạy.

Pinning kéo dài có thể làm carrier bị chiếm dù virtual thread đang chờ. Không thay mọi synchronized bằng ReentrantLock một cách máy móc; hãy đo bằng JFR và chỉ thay đổi khi có bằng chứng pinning gây nghẽn trên JDK mục tiêu.

Các thuộc tính scheduler như jdk.virtualThreadScheduler.parallelism và jdk.virtualThreadScheduler.maxPoolSize điều chỉnh scheduler carrier của HotSpot. Đây không phải quota database/socket và không thay thế admission control. Không tăng scheduler parallelism để che dependency chậm hoặc pool DB cạn.

## 11. Theo dõi virtual thread và tài nguyên

ThreadMXBean truyền thống chủ yếu cung cấp số liệu platform thread. Không dùng getThreadCount() như tổng số virtual thread đang sống.

Các nguồn quan sát hữu ích:

- Java Flight Recorder (JFR) với các event virtual thread start/end/pinned khi được bật trong recording.
- Thread dump hỗ trợ virtual thread trên JDK phù hợp.
- Bộ đếm ứng dụng: request in-flight, task started/completed/cancelled, semaphore permits và queue depth.
- Metrics connection pool: active/idle/pending, acquire latency và timeout.
- HTTP client metrics: active connection, pending request, stream count và response time.
- Heap/GC: heap used/committed, allocation rate, post-GC live set và pause.
- OS/container: RSS, file descriptor, socket count, CPU throttling và memory limit.

### 11.1. JFR và thread dump

JFR có thể giúp xác định virtual thread bị pin, thời gian chạy và các sự kiện thread tùy cấu hình JDK. Có thể ghi recording ngắn trong tải thử hoặc lúc sự cố, sau đó đối chiếu timestamp với DB pool, HTTP client và heap metrics.

Ví dụ khởi động recording:

~~~bash
jcmd <pid> JFR.start name=virtual-thread-load settings=profile duration=2m filename=/tmp/virtual-thread-load.jfr
~~~

Tên event và mức chi tiết phụ thuộc JDK/JFR configuration. Kiểm tra recording có chứa các event mong muốn, đặc biệt event pinning, trước khi dựa vào kết quả.

### 11.2. Metric cần dashboard

| Nhóm | Metric |
|---|---|
| Virtual task | In-flight, started, completed, rejected, cancelled |
| Admission | Permit available/used, rejected count, wait duration |
| Database | Active/idle/pending connection, acquire time, query latency, timeout |
| HTTP/socket | Active connection, pending request, per-host concurrency, response latency |
| Heap/GC | Used/committed/max, post-GC live set, allocation rate, pause |
| CPU | Process CPU, container CPU throttling, run queue |
| OS | Open FD, socket state, ephemeral port pressure, RSS |
| Remote dependency | Error rate, rate limit, latency, saturation signal |

Đặt cảnh báo theo xu hướng và ngưỡng gần capacity, không chỉ theo số virtual thread. Một hệ thống có 100.000 virtual thread chờ có thể không có 100.000 OS thread, nhưng vẫn có thể giữ heap lớn và gây overload ở dependency.

## 12. Load test khi tăng concurrency

Không tăng concurrency từ vài trăm lên hàng chục nghìn trong một bước rồi chỉ nhìn throughput. Hãy tăng tải theo từng nấc và đo đồng thời các lớp tài nguyên.

Quy trình đề xuất:

1. **Xác định workload:** tỷ lệ request đọc/ghi DB, gọi HTTP, payload size, thời gian CPU và thời gian chờ.
2. **Đo baseline:** platform/virtual task, heap, GC, DB pool, socket, FD, CPU và latency ở tải hiện tại.
3. **Đặt giới hạn đầu tiên:** tổng in-flight, DB permits, per-host HTTP concurrency và payload max.
4. **Tăng concurrency theo nấc:** ví dụ 100, 200, 400, 800; mỗi nấc đủ lâu để hệ thống ổn định.
5. **Đo throughput và tail latency:** request/giây, p50/p95/p99, timeout và rejection.
6. **Đo database:** active/pending connections, query duration, lock wait, CPU và connection limit.
7. **Đo socket:** active connections, pending requests, FD count, connection reuse và remote errors.
8. **Đo heap:** retained bytes/request, allocation rate, post-GC live set, GC pause và container RSS.
9. **Tìm điểm bão hòa:** xác định tài nguyên nào chạm ngưỡng đầu tiên và latency bắt đầu tăng nhanh.
10. **Kiểm tra tải hỗn hợp:** tăng một dependency latency hoặc tạo burst để xem bulkhead và timeout có bảo vệ phần còn lại không.
11. **Kiểm tra sau tải:** xác nhận connection, FD, task và heap trở về mức ổn định; kiểm tra không có resource leak.
12. **Chọn giới hạn production:** thấp hơn điểm bão hòa, có headroom cho burst và biến động.

Tăng tải theo concurrency và theo request rate là hai phép thử khác nhau. Một test giữ concurrency cố định giúp quan sát capacity; một test tăng arrival rate giúp tìm điểm queue bắt đầu tăng và hệ thống mất ổn định.

## 13. Ví dụ tính ngân sách cho một dịch vụ

Giả sử một replica có:

- Heap budget dành cho request in-flight: 600 MiB.
- Retained memory trung bình đo được cho một request: 300 KiB.
- Connection pool dành cho ứng dụng: 30 connection.
- Giới hạn DB query đồng thời: 24 để giữ một phần capacity cho tác vụ nền/điều hành.
- Outbound payment API cho phép tối đa 20 request đồng thời.

Ước lượng giới hạn heap:

\[
\frac{600 \times 1024\ \text{KiB}}{300\ \text{KiB/request}}
\approx 2{,}048\ \text{requests}
\]

Đây chỉ là trần lý thuyết cho phần request heap đã đo, chưa trừ biến động payload, cache, framework, allocation tạm và headroom. Vì DB chỉ cho phép 24 query đồng thời và payment API 20 request đồng thời, tổng request concurrency phải được điều chỉnh theo tỷ lệ workload và thời gian giữ từng dependency.

Nếu 40% request cần DB và mỗi request giữ connection trung bình 100 ms, 500 request/giây tạo khoảng:

\[
500 \times 0.4 \times 0.1 = 20
\]

DB operation in-flight trung bình theo Little's Law. Nếu query latency tăng lên 500 ms, con số có thể tăng lên 100; DB semaphore 24 sẽ tạo backpressure hoặc từ chối sớm, giúp không đẩy hàng trăm request chờ connection vào pool.

Số liệu ví dụ không phải khuyến nghị cấu hình. Dùng latency phân phối, peak traffic, transaction duration, payload và tổng số replica để tính ngân sách thực tế.

## 14. Những sai lầm thường gặp

1. **Coi virtual thread là tài nguyên miễn phí:** chúng vẫn giữ object, stack chunk, context và resource.
2. **Dùng virtual thread thay cho giới hạn tải:** số task có thể tăng không kiểm soát.
3. **Tạo connection cho mỗi virtual thread:** database và pool sẽ bị quá tải.
4. **Để hàng nghìn task chờ DB pool:** heap bị giữ dù thread OS không tăng tương ứng.
5. **Tạo HTTP client/socket theo request:** tăng FD, handshake và socket pressure.
6. **Không đóng response body:** connection không được trả về pool.
7. **Chỉ giới hạn connection mà không giới hạn request:** request vẫn có thể tích tụ trong heap.
8. **Materialize payload lớn:** số request in-flight tăng kéo theo heap tăng.
9. **Dùng ThreadLocal giữ cache lớn:** mỗi virtual thread có thể giữ một bản sao context.
10. **Nhầm -Xss là giới hạn stack cho từng virtual thread:** virtual thread dùng stack chunk trên heap.
11. **Tăng scheduler parallelism để chữa DB chậm:** tăng carrier không tăng database capacity.
12. **Không đặt timeout/cancellation:** virtual thread tiếp tục tồn tại và giữ resource.
13. **Chỉ dùng concurrency limit mà bỏ rate limit:** vẫn có thể vượt quota request/giây.
14. **Tính capacity theo từng replica mà quên tổng cụm:** tổng connection và outbound request có thể vượt giới hạn dependency.
15. **Chỉ kiểm tra throughput:** tail latency, timeout và heap có thể đã xấu đi trước khi throughput giảm.

## 15. Checklist trước khi tăng concurrency

- Đã xác định JDK và hỗ trợ virtual thread của các thư viện đang dùng.
- Đã phân loại workload CPU-bound và I/O-bound.
- Đã đo retained heap trung bình và tail size của request.
- Đã đặt giới hạn tổng request in-flight và payload size.
- Đã đặt maximum DB connections, DB semaphore và acquisition/query timeout.
- Đã tái sử dụng HTTP client, đặt per-host connection/request limit và response timeout.
- Đã kiểm tra file descriptor, socket count và connection reuse.
- Đã đặt rate limit, concurrency limit, rejection và backpressure.
- Đã bảo đảm response body, statement, result set, connection và buffer được đóng.
- Đã kiểm tra ThreadLocal và object graph được virtual thread giữ khi chờ.
- Đã theo dõi JFR, pinning, heap/GC, DB pool, socket, FD và CPU.
- Đã load test theo nấc và xác định điểm bão hòa.
- Đã tính quota theo tổng số replica và dependency capacity toàn cụm.
- Đã kiểm tra hệ thống trở về trạng thái ổn định sau khi tải giảm.

## 16. Tiêu chí hoàn thành

Một dịch vụ dùng virtual thread có thể tăng concurrency an toàn khi:

- Số virtual thread được kiểm soát bằng admission policy phù hợp với workload.
- DB connection pool và số query đồng thời không vượt capacity database.
- Outbound socket, HTTP connection, file descriptor và remote request có giới hạn.
- Heap budget tính đến request in-flight, payload, stack chunk và object được giữ khi chờ.
- Timeout, deadline, cancellation và cleanup hoạt động trên cả đường thành công lẫn lỗi.
- Workload CPU-bound có quota riêng và không bị nhầm với khả năng mở rộng I/O.
- JFR/thread dump và metric ứng dụng đủ để quan sát virtual thread và pinning.
- Load test xác nhận p95/p99 latency, throughput, heap, GC, DB, socket và CPU đạt mục tiêu.
- Capacity được tính lại khi thay đổi số replica, pool size hoặc quota remote service.

Virtual thread giúp ứng dụng duy trì nhiều tác vụ chờ I/O với chi phí platform thread thấp hơn. Khả năng đó chỉ chuyển điểm nghẽn sang những tài nguyên hữu hạn khác nếu không có giới hạn phù hợp. Khi tổng request, database, socket và heap đều có ngân sách riêng, đồng thời timeout, backpressure và telemetry được triển khai đầy đủ, ứng dụng có thể tăng concurrency mà vẫn giữ được latency và độ ổn định của runtime.
