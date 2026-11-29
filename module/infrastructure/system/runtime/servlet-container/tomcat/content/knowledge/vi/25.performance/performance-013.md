# Tránh tăng giới hạn đồng loạt khiến quá tải chuyển sang tầng khác

Một hệ thống Apache Tomcat chậm thường khiến người vận hành muốn tăng ngay `maxThreads`, `maxConnections`, `acceptCount`, kích thước JDBC pool hoặc số worker ở reverse proxy. Cách làm “tăng tất cả giới hạn cho chắc” thường không tăng năng lực xử lý thực. Nó chỉ cho phép **nhiều công việc đang chờ hơn** đi sâu vào ứng dụng, database và dịch vụ phụ thuộc. Hậu quả có thể là p95/p99 tăng mạnh, heap/native memory cao, connection pool bị cạn, DB bị khóa, retry storm hoặc cả cụm Tomcat gặp lỗi cùng lúc.

Trong module vận hành Tomcat như servlet container cho ứng dụng Java web, một quyết định tuning đúng phải trả lời: **cổ chai nằm ở tài nguyên nào, giới hạn hiện tại đang bảo vệ tài nguyên gì, tải sau khi mở giới hạn sẽ được hấp thụ ở tầng nào và kết quả đo có cải thiện SLO thực không?**

> **Nguyên tắc:** Đừng tăng một giới hạn chỉ vì thấy hàng chờ. Phải xác định nơi đang tiêu thụ công suất, nơi đang đợi và chi phí giữ thêm request trong hệ thống. Thử **một thay đổi có giả thuyết** rồi đo end-to-end trước khi tiếp tục.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt throughput, concurrency, hàng đợi, latency, saturation và **goodput**.
- Giải thích vì sao tăng `maxThreads` ở Tomcat có thể đẩy nghẽn sang JDBC pool hoặc database.
- Đọc đúng `maxThreads`, `maxConnections`, `acceptCount`, `maxQueueSize`, `keepAliveTimeout` và Executor dùng chung.
- Dùng quan hệ Little's Law để ước lượng mức công việc đang tồn đọng mà không nhầm nó với capacity.
- Tính ngân sách đồng thời ở nhiều instance: thread/connection, JDBC pool, DB `max_connections`, CPU và downstream.
- Thiết kế bounded queues, backpressure, admission control, rate limits, bulkheads và thời gian chờ hữu hạn.
- Nhận biết hệ quả của retries, connection storms, HTTP/2 streams, Servlet async và virtual threads.
- Đo p95/p99, queue wait, pool wait, request errors, CPU/GC, DB locks thay vì chỉ đo số kết nối.
- Lập kế hoạch load test, canary, rollback và xử lý incident khi quá tải đã lan sang tầng khác.
- Tránh điều chỉnh sai các giới hạn mang chức năng **bảo mật và bảo vệ bộ nhớ**.

## 1. Một hệ thống nhiều hàng đợi, không phải một thread pool

Hình dung một request gọi API đặt hàng:

~~~text
Client
  |
  |  [1] request arrival / client concurrency
  v
Reverse proxy / Load balancer
  | [2] upstream pool, rate limit, retries, pending requests
  v
Tomcat TCP Connector (NIO/NIO2)
  | [3] maxConnections; OS listen backlog / acceptCount
  | [4] request processor / Executor maxThreads + task queue
  v
Filter -> Servlet -> Business service
  | [5] application semaphore, async executor, locks
  v
JNDI DataSource / JDBC pool
  | [6] maxTotal, wait queue, connection acquire timeout
  v
Database
  | [7] max connections, CPU, I/O, transactions, row locks
  v
External services / search / payment / cache
  | [8] per-host pool, concurrency, retries, timeouts
  v
Response quay lại qua Tomcat và proxy
~~~

Mỗi khối có tốc độ xử lý, số công việc có thể giữ đồng thời, dung lượng hàng chờ và chính sách lỗi khác nhau. Khi tầng [4] nhận thêm 400 request nhưng tầng [6] vẫn chỉ cung cấp 20 JDBC connections, **số request đợi tăng** chứ không có thêm DB queries hoàn thành. Nếu DB đã bão hòa, tăng cả pool có thể làm DB tạo nhiều active sessions, tăng lock contention và chậm hơn nữa.

**Cổ chai (bottleneck)** là tài nguyên ràng buộc throughput/goodput ở tải hiện tại; nó không bắt buộc trùng vị trí khách hàng nhìn thấy lỗi. Một proxy 504 có thể bắt nguồn từ query giữ khóa trong database, không phải do proxy thiếu worker.

### 1.1. Tách rõ bốn khái niệm

| Khái niệm | Ý nghĩa | Câu hỏi phải hỏi |
|---|---|---|
| **Throughput** | Request/operation hoàn thành mỗi giây | Có tăng sau tuning không? |
| **Goodput** | Operation hữu ích **thành công đúng hạn**, không tính retry trùng/timeout | Người dùng nhận được thêm kết quả có giá trị không? |
| **Concurrency / in-flight** | Số công việc cùng tồn tại trong một thời điểm | Công việc nào đang chạy, công việc nào chỉ đợi? |
| **Latency** | Thời gian từ điểm bắt đầu tới điểm kết thúc đã định nghĩa | p50/p95/p99 ở client, proxy hay Tomcat? |
| **Queue depth / wait** | Số lượng và thời gian chờ trước khi được xử lý | Chờ ở Executor, pool, DB lock hay upstream? |
| **Saturation** | Mức sử dụng so với năng lực xử lý hữu ích | CPU/threads/connections đang đến giới hạn nào? |

RPS cao nhưng người dùng nhận 504, hoặc nhiều POST được retry rồi tạo thao tác trùng, **không phải hiệu năng tốt**. Goodput và SLO quan trọng hơn số lượng request “đã nhận vào hệ thống”.

## 2. Ví dụ xuyên suốt: mở rộng Tomcat nhưng database không theo kịp

Giả sử một cụm production minh họa gồm:

| Thành phần | Giá trị giả định ban đầu |
|---|---:|
| Số Tomcat instances | 4 |
| `maxThreads` mỗi Tomcat (không có shared Executor) | 200 |
| Tổng request worker threads tối đa theo cấu hình | 800 |
| JDBC `maxTotal` mỗi instance | 20 |
| Tổng connections tiềm năng từ 4 pool | 80 |
| DB `max_connections` | 100 |
| Connection dành cho jobs, admin, dịch vụ khác | 30 |
| Connection còn có thể cấp an toàn cho cụm | Khoảng 70 |

Chỉ riêng hai bảng đã thấy **ngân sách bị vênh**: bốn pool có thể cố mở tới 80 kết nối, trong khi DB còn khoảng 70 slot sau khi đã tính những client khác. Đây chưa kể một WAR có nhiều DataSource, job nền hoặc instance đang rollout.

Một phản ứng vội vàng là nâng:

~~~text
Tomcat maxThreads : 200 -> 500 / instance
Tomcat maxConnections: 8192 -> 16000 / instance
DBCP maxTotal     : 20 -> 60 / instance
DB max_connections: 100 -> 300
Proxy retries     : 1 -> 3
~~~

Sau đó, tổng request worker threads có thể tới 2.000, tổng pool connections 240, số client được giữ lại ở phía trước lớn hơn và mỗi lỗi backend có thể sinh thêm retry. Việc DB cho phép 300 sessions **không làm CPU, IOPS, log flush, locks hoặc query execution nhanh gấp ba**. Nhiều transaction chạy cùng lúc có thể kéo dài thời gian giữ connection và làm thành vòng xoáy nghẽn.

### 2.1. Một kết quả minh họa sau “tuning” sai

| Chỉ số | Trước | Sau mở đồng loạt | Cách hiểu |
|---|---:|---:|---|
| Throughput thành công | 250 req/s | 260 req/s | Tăng ít |
| p95 ở client | 180 ms | 1.200 ms | Trải nghiệm xấu hơn nhiều |
| JDBC waiters | 8 | 180 | Hàng chờ chuyển xuống pool |
| DB query p95 | 80 ms | 650 ms | DB contention tăng |
| JVM RSS | 1,7 GiB | 2,8 GiB | Giữ nhiều thread/request/buffer hơn |
| Proxy 504 | 0,3% | 6% | Goodput có thể giảm |

**Tất cả số trên chỉ là giả lập để diễn giải nguyên lý**, không phải benchmark hoặc default Tomcat. Bảng không chứng minh cấu hình 200/20 phù hợp với mọi ứng dụng; nó cho thấy cần đo **đồng thời nhiều tầng** để xác định tuning có tốt hay không.

## 3. Hiểu đúng các giới hạn của HTTP Connector

Tomcat 10.1/11 dùng HTTP Connector NIO/NIO2 với nhiều cơ chế: socket connections, hàng đợi kết nối của OS và request-processing tasks. Những thuộc tính dễ bị đánh đồng:

| Thuộc tính | Giới hạn cái gì? | Điều **không** thể suy ra |
|---|---|---|
| `maxThreads` | Số platform worker threads xử lý request của **internal Executor** | Không phải số TCP connections, không phải DB connections |
| `maxConnections` | Số connections Connector nhận/xử lý đồng thời theo implementation | Không đồng nghĩa số requests đang sử dụng Servlet thread |
| `acceptCount` | OS-provided listen backlog khi maxConnections đã chạm ngưỡng | Không phải business request queue hay Java Executor queue |
| `maxQueueSize` | Runnable tasks chờ Executor xử lý (theo implementation hỗ trợ) | Không mở rộng CPU, DB hoặc tốc độ hoàn thành |
| `connectionTimeout` | Thời gian đợi dữ liệu request trên kết nối theo quy tắc Connector | Không phải deadline end-to-end của nghiệp vụ |
| `keepAliveTimeout` | Thời gian giữ kết nối chờ request kế tiếp | Không chứng minh request processing đang bận |
| `maxKeepAliveRequests` | Số requests được phép tái sử dụng một connection trước khi đóng | Không phải RPS hay tổng số requests của server |

Theo tài liệu HTTP Connector Tomcat 11, request đồng bộ thông thường cần một thread trong thời gian xử lý. Khi threads đã sử dụng hết, Tomcat có thể tiếp tục nhận connections tới `maxConnections`; sau đó kết nối mới có thể nằm trong OS queue tương ứng với `acceptCount`. Khi backlog OS cũng đầy, kết nối bị từ chối hoặc timeout. Đó là **nhiều lớp điều khiển riêng biệt**, không phải “tăng acceptCount là thêm servlet capacity”.

### 3.1. Connection đang mở không phải request đang chạy

- HTTP/1.1 keep-alive có thể giữ connection khi client chưa gửi request mới.
- Một connection HTTP/2 có thể có nhiều active streams, nên một connection không tương đương một request.
- Servlet asynchronous processing có thể giải phóng request thread trong lúc chờ, nhưng request và các buffer/state vẫn chiếm tài nguyên.
- Connection idle có memory/socket overhead, không nhất thiết chiếm một worker thread của NIO.

Vì vậy, thấy `connectionCount` cao chưa chắc cần nâng `maxThreads`; ngược lại, `currentThreadsBusy/maxThreads` gần 100% cần phân tích stacks để biết threads đang tính CPU, đợi DB hay khóa.

### 3.2. Nếu gắn shared Executor, Connector maxThreads bị bỏ qua

Tomcat cho phép khai báo `<Executor>` trong `<Service>`, **trước `<Connector>`**:

~~~xml
<Service name="Catalina">
    <Executor name="appRequestPool"
              className="org.apache.catalina.core.StandardThreadExecutor"
              namePrefix="app-req-"
              maxThreads="160"
              minSpareThreads="20"
              maxQueueSize="200" />

    <Connector port="8080"
               address="127.0.0.1"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="appRequestPool"
               maxConnections="2000"
               acceptCount="100"
               connectionTimeout="10000" />

    <!-- Engine hiện hữu ở đây; không tạo Engine thứ hai. -->
</Service>
~~~

Đoạn trên **chỉ là một fragment minh họa**, cần gộp vào Service/Engine hiện có, dùng đúng địa chỉ private/loopback và kiểm thử trước production. `maxThreads=160` và `maxQueueSize=200` **không phải khuyến nghị mặc định**; phải xác định qua tải thật, giới hạn DB, CPU, latency và chính sách shedding.

Khi Connector dùng `executor="appRequestPool"`, `maxThreads` đặt trực tiếp trên Connector **không còn điều khiển số threads**. Tomcat có thể báo `maxThreads=-1` cho Connector qua JMX để chỉ thuộc tính này không được dùng; phải xem Executor thực. Nếu nhiều Connector cùng dùng một Executor, chúng chia sẻ thread budget, nên tải một đường AJP/HTTPS có thể ảnh hưởng đường còn lại.

### 3.3. Hàng đợi bị giới hạn vẫn có trade-off

`StandardThreadExecutor.maxQueueSize` giới hạn số runnable tasks chờ; mặc định được tài liệu Tomcat 11 mô tả là `Integer.MAX_VALUE`. Hàng đợi lớn có thể che một spike ngắn nhưng cũng giữ nhiều request đến mức tất cả cùng hết deadline. Hàng đợi nhỏ tạo backpressure/rejection sớm hơn, giảm memory và tail latency **nếu** tầng trước xử lý lỗi và retry đúng cách.

Không coi cấu hình `maxQueueSize=200` tự động biến mọi overload thành HTTP 503 đẹp. Hành vi reject của executor, Connector và proxy phải được thử nghiệm trên **đúng phiên bản Tomcat và HTTP protocol**; quan sát exception, status, connection reset và upstream retry trước khi rollout.

## 4. Little's Law: tăng công việc tồn đọng không tăng công suất

Trong hệ thống ổn định và khi các đại lượng đo cùng phạm vi, **Little's Law**:

\[
L = \lambda W
\]

Trong đó:

- `L`: số công việc trung bình đang tồn tại trong phạm vi đo (đang chờ **và** đang phục vụ).
- `λ`: throughput/arrival rate trung bình của công việc hoàn thành trong điều kiện ổn định.
- `W`: thời gian trung bình một công việc đi qua phạm vi đó.

Ví dụ ở ngưỡng cân bằng **300 requests/giây**, request ở lại toàn hệ thống **0,2 giây** trung bình, thì:

\[
L = 300 \times 0.2 = 60\ \text{requests}.
\]

Nếu throughput vẫn khoảng 300 req/s nhưng latency tăng lên 1,2 giây, số request đang tồn đọng trung bình có thể gần:

\[
L = 300 \times 1.2 = 360\ \text{requests}.
\]

Hệ thống đã giữ gấp nhiều lần số công việc nhưng **không thực hiện được nhiều công việc có ích hơn mỗi giây**. Hàng đợi phình to có thể biểu hiện thành nhiều platform threads, futures, queue entries, connections, request buffers và session state.

**Điều kiện quan trọng:** đây là quan hệ trung bình **trong một hệ thống ổn định**, không phải cách tính trực tiếp trong tình huống arrival rate vượt capacity khiến queue tăng không giới hạn. Khi hệ thống mất ổn định hoặc có nhiều timeout/retry/drop, phải xác định lại loại arrival/completion, thời gian đo và điểm ranh giới; không dùng công thức để hứa “cấu hình 360 threads”.

### 4.1. Công suất phụ thuộc service time tại tài nguyên thật

Giả sử một DB pool có 20 connections, mỗi transaction giữ connection trung bình 50 ms. Chỉ xét **connection occupancy** trong mô hình giả định, số transaction/giây tối đa theo phép chia đơn giản:

\[
\frac{20}{0.05\ \text{s}} \approx 400\ \text{transactions/s}.
\]

Đây **không phải khả năng DB đã được đo**: DB CPU, lock waits, log flush, query mix và IO có thể khiến throughput tối đa thấp hơn. Nếu query trở nên chậm và giữ connection trung bình 200 ms, cùng pool 20 connections chỉ cho cận trên lý thuyết khoảng 100 transactions/s trước khi tính các overhead khác.

Tăng Tomcat `maxThreads` từ 200 lên 500 không cải thiện thời gian giữ DB connection. Tệ hơn, nếu tăng JDBC `maxTotal` đẩy DB vào lock contention và kéo dài service time, capacity thực có thể giảm.

## 5. Phân biệt bottleneck CPU-bound, I/O-bound và queue-bound

| Dấu hiệu | Giả thuyết ưu tiên | Vì sao tăng threads có thể sai |
|---|---|---|
| CPU gần trần, các request threads RUNNABLE trong tính toán | CPU-bound code/serialization/crypto | Thêm threads gây context switch, GC và tranh CPU |
| Nhiều threads đợi `DataSource.getConnection()` | JDBC pool bão hòa hoặc connection leak | Thêm Tomcat threads tạo thêm waiters |
| DB CPU/IO hoặc lock waits rất cao | Query/transaction/DB capacity | Tăng pool có thể tăng cạnh tranh DB |
| Nhiều threads chờ remote HTTP client | Downstream chậm/timeout quá dài | Thêm threads tăng concurrent outbound calls |
| Queues tăng nhưng CPU/DB không quá tải | Hoạt động serialize, lock global, external rate limit | Cần xác định lock/admission bottleneck |
| RPS giảm nhưng TCP connections tăng | Slow clients/keep-alive/long requests | Thêm `maxConnections` giữ nhiều sockets/buffers |
| Proxy 504, Tomcat access log ghi 200 muộn | Backend xử lý xong sau proxy deadline | Hàng chờ/timeout lệch tầng, không nhất thiết thiếu threads |
| Memory/RSS tăng mạnh sau tuning | Thread stacks, request headers, buffers hoặc queued tasks | Giới hạn lớn hơn làm tổng resident/in-flight state tăng |

Không suy một nguyên nhân từ **một** metric. `RUNNABLE` trong thread dump không đồng nghĩa đang chiếm CPU liên tục; OS thread CPU samples/JFR giúp xác minh. DB pool `active=maxTotal` cũng có thể là bình thường trong một spike ngắn; cần kết hợp thời gian chờ và error rates.

## 6. Sai lầm số một: tăng maxThreads khi mọi request đang đợi DB

Ví dụ một thread dump rút gọn:

~~~text
"http-nio-8080-exec-52" WAITING/TIMED_WAITING
    at ...Object.wait(...)
    at ...BasicDataSource.getConnection(...)
    at ...CatalogRepository.findOrders(...)
    at ...CatalogServlet.doGet(...)
~~~

Đây chỉ là **stack giả lập**, không có nghĩa mọi JDBC pool đều ghi đúng các frame này. Nếu nhiều worker stacks lặp ở vị trí mượn connection, Tomcat đang **đợi pool**, không phải xử lý song song hữu ích. Tăng worker threads:

1. Cho thêm request vào Servlet.
2. Request mới gọi `DataSource.getConnection()` rồi lại chờ.
3. Số queued/waiting request và timeout tăng.
4. Bộ nhớ, thread scheduling và load proxy tăng.
5. Người dùng nhận 504 hoặc client ngắt kết nối trước khi có response.

Đường sửa đúng là điều tra **vì sao connection không được trả hoặc không chạy xong**: query chậm, lock waits, transaction quá dài, leak, DB unavailable, pool sizing hoặc tải đột biến. Sau đó mới tính chuyện thay đồng thời ở các tầng cần thiết.

### 6.1. Hạn chế thời gian giữ connection

Trong Java Servlet/JDBC:

~~~java
// Pseudocode Java hợp lệ về cấu trúc; lỗi được xử lý ở tầng gọi.
try (java.sql.Connection connection = dataSource.getConnection();
     java.sql.PreparedStatement ps = connection.prepareStatement(
         "SELECT id, status FROM orders WHERE id = ?")) {
    ps.setLong(1, orderId);
    ps.setQueryTimeout(1); // JDBC driver hỗ trợ khác nhau, đơn vị giây.
    try (java.sql.ResultSet rs = ps.executeQuery()) {
        // Trích dữ liệu cần thiết rồi trả connection về pool.
    }
}
~~~

`Connection.close()` với pooled DataSource thường **trả connection về pool**, không shutdown cả pool. Không giữ connection xuyên qua gọi HTTP downstream chậm nếu transaction không cần DB trong khoảng đó. JDBC `setQueryTimeout` không phải cơ chế bảo đảm tuyệt đối trên mọi driver; thử nghiệm cancellation/transaction rollback/connection cleanup thật.

## 7. Sai lầm thứ hai: tăng maxConnections và acceptCount để “nhận mọi request”

`maxConnections` liên quan socket connections, bao gồm kết nối keep-alive idle. `acceptCount` điều khiển **hàng đợi socket của OS khi maxConnections đã đạt**, không phải số request đang chờ `Servlet.service()`.

Khi tăng chúng đồng loạt:

- Socket/file descriptors và network buffers có thể tăng.
- Request/header buffers, TLS state và processor caches có thể tăng memory.
- Clients được giữ kết nối lâu hơn, nhưng request vẫn phải chờ ThreadPool/DB.
- Proxy có thể tiếp tục bơm tải vì không nhận tín hiệu quá tải sớm.
- Hàng đợi OS lớn khiến lỗi hiện ra **trễ**, không làm request hoàn thành trước deadline.

Không phải cứ tăng backlog là tăng latency: ở burst ngắn, backlog đúng kích thước có thể hấp thụ biến động. Nhưng phải kiểm thử burst duration, deadline và throughput thực; queue dài vượt quá time budget chỉ tạo “nơi để request hết hạn”.

### 7.1. Keep-alive và connection cost

Nếu clients dùng keep-alive, Connector có thể giữ rất nhiều connections dù request threads không bận. Điều chỉnh `keepAliveTimeout`, proxy connection pool và traffic behavior cần cân bằng giữa giảm TCP/TLS handshakes với giảm sockets/FD/memory. Đặt `keepAliveTimeout=-1` (không giới hạn) hoặc `maxConnections=-1` (bỏ giới hạn với NIO/NIO2) là những thay đổi cần xét kỹ về tài nguyên và DoS risk; đừng dùng như cách sửa 502/504 mặc định.

### 7.2. Giới hạn bảo vệ bộ nhớ không nên mở bừa

Ngoài `maxConnections` còn có `maxHttpRequestHeaderSize`, `maxPartCount`, `maxPartHeaderSize` và `maxSwallowSize`. Chúng bảo vệ request parsing và memory, không chỉ là “giới hạn hiệu năng”. Tài liệu HTTP Connector Tomcat 11 nhấn mạnh rằng mở rộng header buffer có thể làm memory footprint tăng theo concurrency; multipart limits còn có chi phí memory đáng kể.

Nếu gặp `Request header is too large` hoặc file upload bị reject, **đừng tăng mọi giới hạn lên hàng chục MB**. Trước hết kiểm tra headers/cookies thừa, HTTP contract, proxy config và loại request. Chọn giá trị nhỏ nhất cần thiết, thử memory impact với worst-case concurrent uploads và giữ security bounds.

## 8. Hàng đợi Executor: hấp thụ burst hay chôn deadline?

Một hàng đợi **có ích** khi lượng request tăng đột ngột trong thời gian ngắn rồi giảm, còn service rate dài hạn vẫn lớn hơn arrival rate. Nó **có hại** khi tải trung bình vượt khả năng phục vụ trong nhiều giây/phút.

Ví dụ giả lập:

~~~text
Tải đến:         500 req/s
Năng lực phục vụ: 300 req/s
Chênh lệch:      +200 request bị dồn mỗi giây

Sau 5 giây:  khoảng 1.000 request chưa được phục vụ
Sau 20 giây: khoảng 4.000 request chưa được phục vụ
~~~

Số trên là xấp xỉ trong mô hình đơn giản, bỏ qua timeout/drop/retry và biến thiên service time. Vấn đề không nằm ở queue là 1.000 hay 5.000: nếu arrival rate liên tục cao hơn service capacity, **bất kỳ queue hữu hạn nào cũng sẽ đầy**, còn queue vô hạn sẽ tích tụ độ trễ và bộ nhớ.

### 8.1. Bounded queue + load shedding

Một thiết kế backpressure có:

1. Số công việc **đang phục vụ** hợp lý theo tài nguyên downstream.
2. Queue đủ cho burst có ý nghĩa nhưng không dài quá latency budget.
3. Khi đầy, từ chối hoặc giảm tốc sớm, trả response rõ ràng nếu có thể.
4. Client/proxy có chính sách retry giới hạn và tuân thủ idempotency.
5. Monitoring đếm **rejected/queued/waited work** để biết tải đã vượt capacity.

Nhớ rằng mỗi Executor implementation khác nhau. `StandardThreadExecutor.maxQueueSize` không tự cài đặt rate limiter theo user, không tự tách traffic quan trọng và không bảo đảm HTTP status cụ thể khi task bị reject; hành vi phải thử trên thực tế.

## 9. JDBC pool: maxTotal không phải tốc độ database

Tomcat JNDI DataSource thường dùng DBCP 2, có những thuộc tính phổ biến:

| Thuộc tính DBCP 2 | Ý nghĩa | Sai lầm thường gặp |
|---|---|---|
| `maxTotal` | Connection đang được cấp tối đa từ một pool | Tăng tương ứng với maxThreads mà không xét DB |
| `maxWaitMillis` | Thời gian chờ borrow khi không còn connection | Đặt `-1`/infinite khiến request đợi rất lâu |
| `minIdle`/`maxIdle` | Giữ kết nối rảnh | Giữ quá nhiều connections trên mỗi node |
| `initialSize` | Kết nối tạo lúc khởi tạo pool | Khởi tạo đồng thời nhiều node gây connection storm |
| `validationQuery`/`testOnBorrow` | Kiểm tra connection trước khi dùng | Query validation nặng tăng latency/DB load |
| `removeAbandonedOnBorrow` và liên quan | Tùy cơ chế xử lý connection nghi leak | Bật không thận trọng có thể thu hồi connection dùng hợp lệ |

Các tên này áp dụng cho DBCP2-style factory; **HikariCP, Tomcat JDBC Pool và custom factories có thuộc tính khác**. Đừng copy trực tiếp `maxTotal` và `maxWaitMillis` sang mọi pool rồi kết luận cấu hình được áp dụng.

### 9.1. Ví dụ pool có giới hạn hữu hạn

Trong **Context của ứng dụng lab**, không tự tạo Context khác nếu đã có:

~~~xml
<Resource name="jdbc/Orders"
          auth="Container"
          type="javax.sql.DataSource"
          factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal.example:5432/orders"
          username="orders_app"
          password="REPLACE_WITH_MANAGED_SECRET"
          initialSize="0"
          maxTotal="15"
          minIdle="2"
          maxIdle="10"
          maxWaitMillis="500"
          validationQuery="SELECT 1"
          testOnBorrow="true" />
~~~

`maxTotal=15` và `maxWaitMillis=500` là số cho **lab để học bounded waiting**, không phải quy tắc production. Database JDBC driver cần được container/factory nạp, secret phải qua cơ chế quản lý được triển khai thực tế và đường kết nối database cần TLS/quyền phù hợp.

Nếu triển khai 4 instances với pool 15, tổng tiềm năng là **60 connections**. Vẫn phải tính những pool khác, jobs, backup, admin users, failover/rolling surge và khả năng DB phục vụ thực, chứ không chỉ so 60 với `max_connections=100`.

### 9.2. Pool wait khác query time

Thời gian một request dùng database gồm ít nhất:

~~~text
Request tại Servlet
  |
  +--> chờ mượn JDBC Connection (pool wait)
  |
  +--> gửi query và chờ DB (query/lock/network)
  |
  +--> xử lý ResultSet, commit/rollback
  |
  +--> connection.close() -> trả vào pool
~~~

Nếu pool wait cao mà query time và DB CPU thấp, có thể có long-held connections, connection leak hoặc connection allocation issue. Nếu query time/DB lock wait cũng cao, tăng pool thường làm DB contention lớn hơn. Giải pháp có thể là tối ưu query/index, rút ngắn transaction, tách slow queries sang queue/job khác hoặc giới hạn tác vụ song song.

## 10. Pool dùng chung và tính tổng theo fleet

Nếu một Tomcat có hai WAR dùng cùng global JNDI DataSource qua `ResourceLink`, chúng **chia sẻ một pool và một failure domain** ở JVM đó; không phải mỗi WAR có nguyên `maxTotal` riêng. Nếu hai WAR tự khai báo hai Resource local, mỗi Resource có thể có pool riêng, làm tổng kết nối tăng.

Ví dụ capacity budget cần ghi:

~~~text
DB max_connections = 120              (giả định)
Reserve operational/admin = 15
Batch jobs + background services = 25
Tomcat candidate budget = 80

Four Tomcat nodes * 15 = 60 connections
Headroom for rolling/other pools = 20 connections
~~~

Phân chia này chỉ là **bài toán minh họa**, không phải “80 connections bảo đảm DB khỏe”. Các phiên bản DB, memory per connection, query cost và lock contention có thể khiến 80 connections là quá nhiều. Một node mới được autoscale có thể mở thêm pool mà không có sự thay đổi thủ công trên node cũ.

### 10.1. Khi tăng replicas cũng là tăng tải downstream

Scaling từ 4 lên 8 Tomcat có thể:

- Tăng số connection pools, idle connections và mức connection khởi tạo.
- Tăng tổng request concurrency tới cùng DB/external service.
- Tăng retry và cache warm-up traffic trong giai đoạn rollout.
- Tăng số session/temporary data cần lưu nếu ứng dụng không stateless.

Horizontal scaling cải thiện năng lực khi bottleneck nằm **trong các Tomcat instances** (CPU, heap, local threads) và downstream có headroom. Nếu bottleneck là DB chung, thêm node có thể chỉ kéo nhiều khách cùng đợi DB.

## 11. Dịch vụ downstream: connection pool, retry và circuit breaker

Nhiều Servlet gọi HTTP/gRPC tới payment, search, inventory hoặc identity service. Mỗi client library có pool kết nối/giới hạn concurrent calls và timeout riêng. Khi Tomcat tăng workers:

- Outbound concurrent requests có thể tăng tương ứng.
- Downstream rate limit (429), queue hoặc thread pool có thể bão hòa.
- Client giữ Servlet thread trong thời gian chờ downstream.
- Retry của ứng dụng/proxy/client nhân lưu lượng đúng lúc downstream yếu nhất.

### 11.1. Retry amplification

Giả sử 1.000 requests gốc tới service A, và mỗi request lỗi được retry thêm **hai lần**. Trong trường hợp xấu nhất, downstream B có thể thấy gần **3.000 attempts** thay vì 1.000, trước khi tính retries của các hop khác.

~~~text
Client (retry) -> Gateway (retry) -> Tomcat (retry) -> Downstream
                  ^                   ^
           Mỗi lớp đều có thể nhân thêm attempts
~~~

Đừng để **mọi tầng tự retry** mà không có budget chung. Quy định một tầng chịu trách nhiệm retry, retry những thao tác được phép (idempotent hoặc có idempotency key/deduplication), có backoff + jitter, timeout hữu hạn và retry budget. Khi downstream đang bị rate-limit, tăng `maxThreads` và số retry đồng loạt là cách làm overload lan rộng.

### 11.2. Circuit breaker và bulkhead

**Circuit breaker** ngừng gọi nhanh khi downstream đang lỗi theo threshold/timeout đã chọn, cho phép phục hồi thay vì để mọi request treo. **Bulkhead** giới hạn số tác vụ song song cho một dependency hoặc operation class, không để một endpoint rất chậm chiếm hết pool phục vụ endpoint khác.

Những cơ chế này cần đặt đúng nơi và đo `open/half-open`, rejected rate, latency, success rate. Không bật breaker mà không có fallback/business semantics; nhiều thao tác thanh toán không thể đơn giản “trả 200 giả” khi downstream bị ngắt.

## 12. HTTP/2 và nhiều request trên một connection

Với HTTP/2, một TCP/TLS connection có thể mang nhiều streams đồng thời. Vì thế `maxConnections` của Connector càng không phải giới hạn tổng số requests đang thực thi. Tomcat HTTP/2 Upgrade Protocol có những thuộc tính riêng:

| Thuộc tính HTTP/2 | Vai trò | Điểm cần tránh |
|---|---|---|
| `maxConcurrentStreams` | Số active streams tối đa trên **một connection** | Không nhân nhầm với total concurrent requests của cả node |
| `maxConcurrentStreamExecution` | Số streams cùng được cấp execution threads trên một connection | Mở rộng có thể đẩy thêm load xuống application/DB |
| `initialWindowSize` | HTTP/2 flow-control window ban đầu | Không giải quyết bottleneck DB/query |
| `keepAliveTimeout` | Thời gian chờ frames khi không có active streams | Không phải thời gian xử lý Servlet |

Theo tài liệu Tomcat 11, các default thường là `maxConcurrentStreams=100` và `maxConcurrentStreamExecution=20`. Đó là **mức trần trên từng connection**, không có nghĩa toàn bộ Tomcat chỉ cho phép 20 hay 100 requests. Mở giới hạn streams có thể làm áp lực lên Executor, heap, downstream và flow-control buffers dù số TCP connections không thay đổi đáng kể.

Ví dụ cấu hình khái niệm:

~~~xml
<!-- Nằm bên trong Connector HTTP(S) đã cấu hình đúng. -->
<UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol"
                 maxConcurrentStreams="100"
                 maxConcurrentStreamExecution="20" />
~~~

Đừng coi các con số là mục tiêu tuning; thử trên phiên bản Tomcat cụ thể, traffic HTTP/2 thật và có ALPN/TLS phù hợp. Nếu proxy terminate HTTP/2 rồi gửi HTTP/1.1 tới Tomcat, các giới hạn HTTP/2 **trên Tomcat** không phải nút thắt của đoạn proxy → backend.

## 13. Servlet async và virtual threads không xóa bottleneck downstream

Trong mô hình synchronous servlet trên platform threads, request handler có thể giữ một worker thread suốt thời gian đợi I/O. Hai cơ chế giảm chi phí giữ platform threads:

- **Servlet asynchronous API:** cho phép tách lifecycle của request khỏi thời gian nắm giữ request thread trong những pha bất đồng bộ. Việc code xử lý thế nào, completion/timeout và tài nguyên còn giữ là trách nhiệm ứng dụng.
- **Virtual threads** của Java (JDK 21+) với Tomcat implementation hỗ trợ: cho phép nhiều blocking operations với chi phí thread nhẹ hơn platform threads trong nhiều tình huống.

Tuy nhiên:

1. Database chỉ phục vụ số query/connection trong năng lực thực.
2. Downstream service vẫn có rate limit, CPU, connection pool và latency.
3. Đối tượng request, session, buffer và business state vẫn chiếm bộ nhớ.
4. Số operation đang chờ có thể tăng rất lớn nếu không có semaphores/bulkheads/deadlines.
5. Virtual threads có thể bị pinning ở một số đoạn code, làm giảm lợi ích kỳ vọng, tùy JDK/library.

### 13.1. Lưu ý Tomcat và Java version

Tomcat 11 hỗ trợ `StandardVirtualThreadExecutor` và một số cấu hình Connector `useVirtualThreads` khi dùng internal executor, với **JDK hỗ trợ virtual threads**. Nếu gắn Executor riêng, tùy chọn `useVirtualThreads` trên Connector bị bỏ qua giống các thuộc tính thread của internal executor. `StandardVirtualThreadExecutor` tạo virtual thread theo tác vụ, **không cung cấp `maxThreads` giống StandardThreadExecutor**.

Đây là **thay đổi concurrency model**, không phải phép tăng miễn phí năng lực DB. Khi chuyển sang virtual threads, đặt **giới hạn tác vụ in-flight ở tầng ứng dụng/DB** và test load/timeout. Không sao chép cấu hình cho JDK 17 rồi kỳ vọng virtual threads chạy theo cách của JDK 21+.

### 13.2. Async timeout không phải application deadline

`asyncTimeout` là giá trị mặc định của request async theo Servlet container, không tự hủy một JDBC query hoặc downstream request bị treo. Khi request bị timeout:

- Phải propagate cancellation/deadline nơi có hỗ trợ.
- Đóng/rollback transaction, trả connection và dọn resources.
- Tránh để tác vụ nền vẫn tiêu thụ DB dù HTTP client đã rời đi.
- Kiểm chứng xử lý race giữa response complete, timeout và lỗi.

Tăng `asyncTimeout` trên toàn hệ thống chỉ để hết lỗi timeout có thể giữ rất nhiều state thêm thời gian, **chuyển tải từ request threads sang heap/futures/downstream**.

## 14. Timeouts phải có ngân sách, không cùng tăng lên vô hạn

Các timeout khác nhau bảo vệ các đoạn khác nhau. Một thiết kế có mục tiêu client deadline là **3 giây** có thể đặt ngân sách tham khảo:

~~~text
Client deadline end-to-end:              3.0 s
  Proxy + network + serialization:        0.3 s (budget)
  Application business processing:        2.2 s (budget)
    JDBC pool wait tối đa:                0.15 s
    DB query/query-lock budget:           0.70 s
    Outbound HTTP call budget:            0.80 s
    Logic/other headroom:                 0.55 s
  Additional safety margin:               0.5 s
~~~

Đây là **ngân sách minh họa**, không phải cấu hình tự động áp dụng. Nếu các operation chạy song song, cách cộng thay đổi; khi có retries, phải tính cả thời gian backoff và attempt tiếp theo. Cần phân biệt:

| Timeout | Nơi áp dụng | Không nên hiểu là |
|---|---|---|
| Proxy upstream connect | Kết nối tới backend | Business request deadline |
| Proxy read/request | Đợi response/data từ Tomcat | Giới hạn JDBC pool |
| Tomcat `connectionTimeout` | Một số pha đọc dữ liệu trên connection | Giới hạn tổng thời gian Servlet |
| DBCP `maxWaitMillis` | Đợi connection rảnh | Query execution timeout |
| JDBC driver/socket/query timeout | Giao tiếp DB / thực thi query theo driver | Bảo đảm transaction tự rollback mọi tình huống |
| HTTP client connect/read/call timeout | Outbound request tới dependency | Tự giới hạn số concurrent calls |
| Servlet `asyncTimeout` | Vòng đời request async | Hủy mọi background computation |

Đừng đổi mọi giá trị thành 60 giây chỉ để lỗi timeout biến mất: bạn có thể biến một outage nhanh thành hàng nghìn request treo lâu và cạn tài nguyên. Ngược lại, timeout quá ngắn so với SLO hợp lý cũng có thể kích hoạt retries làm hệ thống bão hòa. Chọn timeouts dựa trên phân bố latency, downstream contracts và failure tests.

### 14.1. Timeout bị vượt nhưng tác vụ vẫn chạy

Khi client hoặc proxy đã bỏ request, Tomcat/ứng dụng **có thể vẫn đang xử lý** phần DB/outbound. Điều này gây “zombie work”: tải không còn mang lại kết quả cho client nhưng tiếp tục chiếm worker hoặc connection. Nếu business operation có thể hủy an toàn, hãy truyền deadline/cancellation xuống các lời gọi, đảm bảo cleanup. Với transaction/payment có side effects, không hủy tùy tiện rồi retry nếu chưa có idempotency semantics.

## 15. Backpressure, load shedding và admission control

**Backpressure** là cơ chế yêu cầu tầng gửi giảm tốc hoặc chờ khi tầng nhận không đủ năng lực. Với HTTP service, không phải hop nào cũng hỗ trợ phản hồi backpressure liên tục; thường cần **admission control** hoặc từ chối sớm khi vượt budget.

Những lớp điều khiển có thể dùng:

| Lớp | Cơ chế | Tác dụng | Điều phải đo |
|---|---|---|---|
| API gateway/proxy | Rate limiting theo tenant/client, queue bound | Chặn burst ngay trước backend | 429/503, queue time, retries |
| LB/backend pool | Health/readiness và concurrency cap | Tránh chuyển request vào node nghẽn | Backend health, in-flight, drops |
| Tomcat Executor | `maxThreads`/`maxQueueSize` | Giới hạn tasks và waiters | Busy threads, rejections, task wait |
| Servlet/application | Semaphore/bulkhead theo endpoint hoặc dependency | Cô lập slow operation, bảo vệ DB | Permit wait/reject, endpoint goodput |
| JDBC pool | `maxTotal`/`maxWaitMillis` | Giới hạn DB connection occupancy | Active, idle, waiters, borrow timeout |
| DB/service | Connection/query budgets, quota, lock timeout | Bảo vệ tài nguyên downstream | CPU, wait events, query latency |

**Một reject nhanh có chủ đích đôi khi tốt hơn một timeout muộn.** HTTP `429 Too Many Requests` phù hợp rate limit theo client/tenant; `503 Service Unavailable` có thể phản ánh overload/temporary unavailability ở server. `Retry-After` có thể giúp caller biết lúc nên thử lại khi thật sự có căn cứ; nhưng không được đảm bảo mọi caller tuân thủ. Không lạm dụng 429/503 như phương án chữa lỗi nghiệp vụ.

### 15.1. Bulkhead ở application (ví dụ ý tưởng)

Ví dụ Java Servlet có thể dùng một `Semaphore` để giới hạn số request chạy thao tác DB cực đắt. Pseudocode chỉ thể hiện cơ chế, chưa bao gồm response mapping, metrics và cancellation production:

~~~java
private final java.util.concurrent.Semaphore expensiveQuerySlots =
        new java.util.concurrent.Semaphore(8, true);

void runExpensiveQuery() throws Exception {
    if (!expensiveQuerySlots.tryAcquire()) {
        throw new ServiceBusyException("Too many expensive queries");
    }
    try {
        // Thực hiện query/operation với deadline hữu hạn.
        // Không giữ permit lâu hơn thời gian cần thiết.
    } finally {
        expensiveQuerySlots.release();
    }
}
~~~

`ServiceBusyException` ở đây là **kiểu minh họa chưa định nghĩa**, để nhấn mạnh phải ánh xạ lỗi sang HTTP response hợp lệ hoặc cơ chế nghiệp vụ phù hợp. Với permit chỉ được acquire khi success, `finally release()` có thể trả lại permit đúng. Nếu cần chờ ngắn, dùng `tryAcquire(timeout, unit)` và **đo wait time**; không chờ vô hạn.

Trong hệ thống dùng nhiều Tomcat nodes, semaphore per-JVM không tự thành global limit. Nếu downstream có ngưỡng chung 60 concurrent operations, phải phân phối budget theo node/traffic, dùng rate limiting tập trung hoặc cơ chế điều phối phù hợp khi autoscale.

### 15.2. Load shedding có tác dụng nhưng không miễn phí

Khi từ chối sớm, error rate có thể tăng rõ trên dashboard nhưng phần còn lại của dịch vụ trở nên ổn định hơn, p99 được kiểm soát và database tránh sập. Cần nhìn **goodput, tỷ lệ thành công của luồng quan trọng và tổng lỗi theo user**; không chỉ ép mục tiêu “0% 503”. Giải thích policy trong runbook và cho phép rollback nếu shedding đang loại request có ưu tiên cao.

## 16. Bulkhead/fairness giữa endpoint quan trọng và tác vụ nặng

Một vấn đề thường gặp: `/checkout` có ít request nhưng yêu cầu SLO cao, còn `/report/export` giữ JDBC connection nhiều giây. Khi dùng một shared Executor và một pool lớn:

- Export jobs chiếm hết threads/DB connections.
- Checkout requests xếp hàng, dù CPU chưa bão hòa.
- Tăng `maxThreads` chỉ làm thêm checkout requests cùng đợi DB.
- Nâng `maxTotal` có thể tăng DB lock contention do export queries.

Phương án tốt hơn là **giới hạn export concurrency riêng**, dùng job queue/batch worker, chia DB read replica nếu đúng use case, có resource budget theo tenant/endpoint hoặc tách các Context/instances khi đủ lý do vận hành.

| Traffic | SLO | Chính sách thử nghiệm |
|---|---|---|
| `/health/ready` | Phải phản ánh readiness đúng | Không tạo JDBC/session không cần thiết |
| `/checkout` | Phản hồi nhanh, ít lỗi | Ưu tiên capacity, idempotency, deadline rõ |
| `/catalog/search` | Cho phép degrade mức độ nhất định | Cache/fallback khi search dependency chậm |
| `/reports/export` | Chạy dài, có thể async/job | Queue bounded riêng, quota và progress tracking |

Không ưu tiên một endpoint bằng cách cho nó **bỏ qua mọi giới hạn**: endpoint quan trọng vẫn có thể làm DB sập nếu nguồn tải không được chặn.

## 17. Thread/queue nhiều hơn tiêu thụ bộ nhớ và CPU như thế nào?

Khi tăng giới hạn, hãy tính tài nguyên giữ bởi:

- **Platform threads:** stack reservation, scheduler metadata, thread-local variables, parked tasks.
- **Connections:** socket descriptors, TLS state, read/write buffers, keep-alive cache.
- **Queued tasks:** request/response references, user/session data, buffers, pending futures.
- **JDBC connections:** memory và threads/processes ở database, driver state.
- **Request body/uploads:** buffers, multipart metadata, temporary files, disk I/O.
- **HTTP/2 streams/async:** nhiều in-flight requests trên ít TCP connections, có state riêng.

Không lấy `-Xss * số threads` rồi tuyên bố đó chính xác là JVM RSS: reserved stack và committed/resident pages khác nhau, còn JVM có heap, metaspace, direct memory và native allocations. Tuy nhiên, tăng threads không bao giờ là “miễn phí” về tài nguyên.

### 17.1. Ví dụ chi phí request-header buffer

Tài liệu Tomcat HTTP Connector nêu rằng nếu đặt `maxHttpRequestHeaderSize` quá cao, Tomcat có thể giữ request processors/buffers để tái sử dụng. Ví dụ header size 1 MiB với 100 concurrent requests có thể dùng khoảng **100 MiB heap** riêng cho request headers, trước các chi phí khác. Khi nâng đồng thời `maxConnections`, `processorCache`, buffer sizes và header limit, kiểm tra tổng memory impact và worst-case traffic, nhất là HTTP/2/multipart.

### 17.2. Hạn chế CPU trong container

Container có CPU quota/cgroup limits. Tomcat đặt `maxThreads=500` trên một pod giới hạn 2 vCPU không làm pod có 500 core. Khi CPU throttling xuất hiện, threads nhiều có thể tạo queue/context-switch/GC cao. Hãy đo `CPU usage`, `CPU throttling`, run queue, GC pause và latency từng pod, không suy số threads từ số request client mà không biết CPU budget.

## 18. Dashboard phải nhìn được chỗ “chuyển nghẽn”

Chỉ theo dõi Tomcat `currentThreadsBusy` là không đủ. Một dashboard cho một request path quan trọng nên kết hợp:

| Tầng | Metrics/Logs | Dấu hiệu overload đang chuyển |
|---|---|---|
| Client/SLO | Request success, p95/p99, deadline exceeded | User latency tăng dù RPS vẫn ngang |
| Proxy/LB | Upstream queue, connect/read latency, 502/503/504, retry attempts | Backend không hấp thụ nổi tải |
| Tomcat Connector | `currentThreadsBusy`, `currentThreadCount`, `connectionCount`, request/errorCount | Thread hoặc connection saturation |
| Shared Executor | Active threads, queue depth, completed/rejected tasks nếu exporter hỗ trợ | Nhiều tasks chờ, rejections tăng |
| Servlet/app | Time by method/endpoint, in-flight, async tasks, locks | Operation đắt chiếm capacity |
| JDBC pool | Active/idle, waiters, borrow wait p95, borrow errors | Nghẽn dịch vào pool |
| Database | CPU, active sessions, query p95, lock wait, IOPS, slow SQL | Nghẽn dịch vào DB |
| Outbound clients | Active/idle connections, pending acquire, timeout, 429/5xx | Nghẽn dịch vào dependency |
| JVM/OS | Heap/RSS, GC pause, thread count, FD, CPU throttling | Giới hạn cấu hình biến thành memory/CPU pressure |

Tên MBeans cụ thể thay đổi theo Connector, Executor, pool factory và phiên bản. Ví dụ Tomcat thường có nhóm `Catalina:type=ThreadPool,*` và `Catalina:type=GlobalRequestProcessor,*`; phải đọc đúng instance. Nếu dùng shared Executor, cần xem Executor thay vì tưởng `maxThreads=-1` của Connector có nghĩa “không có giới hạn”.

### 18.1. Counter và duration phải đúng đơn vị

`requestCount`, `errorCount` và nhiều metric GC là **counters tích lũy từ khi JVM chạy**. Hãy tính rate/delta trong cùng process lifetime, không nối counters qua restart. `AccessLogValve` `%D` tính mili giây trên Tomcat 9 nhưng micro giây trên Tomcat 10.1/11; khi có hỗ trợ, dùng `%{ms}T` để ghi rõ milliseconds hoặc chuẩn hóa trong log pipeline.

### 18.2. Quy tắc nhìn cả numerator và denominator

Nếu thêm shedding, raw 5xx có thể tăng nhưng **thời gian xử lý request đã được nhận** giảm. Ngược lại, chỉ đo p95 của request 200 mà bỏ timeout sẽ khiến dashboard có vẻ “đẹp” khi nhiều request đã bị drop. Mỗi chỉ số phải gắn denominator, time window, labels phiên bản/instance và điều kiện thành công rõ ràng.

## 19. Cách tìm bottleneck thực qua một cuộc điều tra

Trình tự khi latency tăng:

1. **Xác định cửa sổ thời gian và phạm vi:** route, client cohort, node, release version, proxy, Tomcat version/JDK.
2. **Xác minh SLO:** p95/p99 từ client hoặc proxy, errors, goodput và retries, không chỉ Tomcat internal duration.
3. **Đọc hiện trạng:** rate in/out, active threads, connectionCount, Executor queue, DB pool waiters, DB queries/locks.
4. **Thu bằng chứng có thể mất:** thread dumps/JFR/GC logs khi node gần treo, trước khi restart theo runbook.
5. **Ghép nguyên nhân:** nếu worker đang đợi DB, phân biệt thiếu pool, query chậm, lock waits hoặc connection leak.
6. **Đặt một giả thuyết có thể bác bỏ:** ví dụ “giảm thời gian giữ DB connection sẽ giảm pool borrow p95”.
7. **Chọn một thay đổi giới hạn:** query/index, app concurrency, pool sizing hoặc threads, không đổi tất cả.
8. **Canary + load test:** đo cùng traffic mix và p95/p99, timeouts, CPU, query waits, retries.
9. **Dừng/rollback** nếu bottleneck dời xuống tầng khác hoặc user SLO xấu đi.
10. **Ghi kết quả**: baseline, config diff, evidence, test protocol, người phê duyệt và follow-up.

### 19.1. Bảng phân loại triệu chứng thực tế

| Quan sát đồng thời | Điều *nên* làm trước | Điều *không* nên làm ngay |
|---|---|---|
| Busy threads cao, pool wait cao | Thread dumps, JDBC leak/query analysis | Nhân đôi `maxThreads` |
| DB lock waits cao, DB CPU thấp | Tìm transaction/lock owner, tối ưu query/order | Tăng cả pool và `max_connections` |
| CPU pod 100%, DB rảnh | JFR/profile, giảm work per request, xem CPU quota | Tăng threads lên gấp ba |
| Socket/FD sát limit, threads không bận | Kiểm tra keep-alive, slow clients, LB connection reuse | Bỏ `maxConnections` vô hạn |
| Proxy retry count tăng, service success giảm | Retry budget/circuit breaker, phân loại 5xx | Tăng retry và timeout |
| Executor queue sâu, CPU thấp | Kiểm tra blocking/locks/external I/O, queue wait | Chỉ tăng `maxQueueSize` |
| Chỉ export endpoint làm checkout chậm | Bulkhead, split workloads, query budgets | Một pool lớn cho mọi endpoint |

## 20. Thiết kế kiểm thử tải để kiểm chứng thay đổi

Một bài test hữu ích phải trả lời **có nâng goodput dưới SLO hay chỉ chứa thêm requests?** Tránh test chỉ đo max RPS khi server trả mọi request trong nhiều giây hoặc test chỉ request GET cache hit.

### 20.1. Điều kiện nền cần cố định

- Giữ nguyên WAR/image digest, JDK/Tomcat, CPU/RAM limit, database size, schema và warm-up.
- Cùng TLS termination, proxy routing, keep-alive/HTTP2 settings, authentication và cache policy.
- Dùng traffic mix thật: read/write, transactions, JSON size, uploads, sessions, long-running endpoints.
- Ghi DB/query timings và downstream limits; không coi DB test là production DB nếu dữ liệu nhỏ hơn nhiều.
- Cố định test client capacity; generator bị bão hòa có thể cho số liệu sai.

### 20.2. Phân biệt closed-loop và constant arrival rate

Trong closed-loop test, mỗi virtual user chờ request trước hoàn thành rồi mới gửi request tiếp. Khi server chậm, **arrival rate tự giảm**, dễ che mức overload. Constant-arrival-rate test cố gắng giữ lượng request đến theo kế hoạch dù server chậm; nó giúp kiểm tra queues/rejections nhưng cũng dễ tạo incident nếu chạy vào môi trường không được phép.

Trình tự lab gợi ý:

| Pha | Arrival rate mong muốn (giả định) | Quan sát |
|---|---:|---|
| Warm-up | 100 req/s | JIT/cache/pool readiness, không tính là steady state |
| Baseline | 200 req/s | p95/p99, RPS, all-layer metrics |
| Near saturation | 300 req/s | Queue/pool wait có bắt đầu tăng? |
| Brief burst | 450 req/s trong 15 giây | Queue hấp thụ rồi tiêu hết hay kéo dài? |
| Overload | 550 req/s trong 30 giây | Shed sớm? goodput? retry storm? |
| Recovery | 150 req/s | Hàng chờ có thoát và metric trở lại baseline? |

Tất cả chỉ là **khung test với số giả lập**. Phải xác định ngưỡng dựa trên năng lực lab, tránh stress production không được phép. Dừng test khi disk/memory/DB logs/replication lag hoặc latency vượt giới hạn an toàn.

### 20.3. Những chỉ số bắt buộc so giữa A và B

1. Request arrival rate, completed rate, **goodput**, success/error/timeout ratio.
2. Client p50/p95/p99 và proxy upstream latency.
3. Tomcat busy threads, connectionCount, queue wait/rejects và HTTP/2 streams nếu dùng.
4. JDBC pool active, idle, waiters, acquisition p95, timeout.
5. DB CPU/locks/query p95, active transactions, IO/replication.
6. Outbound service wait/latency/retry attempts.
7. JVM CPU/GC/RSS/FD và container throttling.
8. **Recovery time** sau spike, không chỉ số liệu trong spike.

Nếu B cải thiện throughput nhưng p99, errors và DB lock waits xấu đi, **B có thể không đạt SLO dù RPS tăng**. Ghi rõ tiêu chí chấp nhận trước test để không hợp lý hóa kết quả sau khi đo.

## 21. Một ví dụ thay đổi có kiểm soát

Giả sử metrics cho thấy:

- Proxy p95 900 ms, DB borrow p95 600 ms.
- Tomcat worker busy 180/200, nhưng CPU Tomcat chỉ 45%.
- JDBC pool active 20/20 trong giờ cao điểm.
- DB lock wait tăng mạnh khi export job chạy.
- Thời gian query bình thường 70 ms, lúc export cao điểm 550 ms.

**Giả thuyết:** báo cáo export giữ DB connection/locks lâu khiến request thông thường xếp hàng. Việc tăng Tomcat `maxThreads` sẽ không giảm pool wait.

Hành động có kiểm soát:

1. Thu stack traces/DB slow queries để biết export giữ connection trong pha nào.
2. Giới hạn export concurrency, chuyển export sang background queue có quota và timeout.
3. Tối ưu query/index, rút ngắn transaction hoặc dùng read replica nếu contract DB cho phép.
4. Giữ Tomcat/JDBC limits tạm thời, canary thay đổi vào một node hoặc một nhóm request.
5. Đo `pool_borrow_p95`, `checkout_p95`, DB lock waits, goodput và rejected export requests.
6. Chỉ khi pool không còn bottleneck và CPU/threads thật sự là giới hạn, mới cân nhắc tuning tiếp.

Nếu không thể phân chia workloads, một **pool riêng** cho hoạt động nặng có thể giảm lây lan; nhưng pool riêng vẫn cùng truy cập DB, nên **DB capacity và quyền ưu tiên** cần được thiết kế và đo.

### 21.1. Vì sao không sửa đồng loạt?

Nếu cùng lúc tăng maxThreads, maxConnections, JDBC pool, query timeout và retry count, ta không biết thay đổi nào tạo tác động, và khi rollback cũng khó chọn phần cần phục hồi. Thay đổi **một tham số/một cơ chế mỗi vòng** giúp có khả năng so sánh, nhưng một số thay đổi phối hợp là cần thiết để đảm bảo an toàn (ví dụ đồng bộ timeout budget và admission control). Trong trường hợp đó, định nghĩa rõ **một gói thay đổi có giả thuyết duy nhất**, không ghép “mở mọi thứ”.

## 22. Canary, rollback và an toàn khi thay server.xml

Thay đổi `Connector`, `Executor` hoặc factory attributes thường cần khởi động lại instance hoặc redeploy Context phù hợp. Dùng quy trình triển khai đã kiểm chứng, không sửa một loạt node rồi cùng restart.

### 22.1. Một quy trình rollout gợi ý

1. Lưu bản cấu hình nguồn và giá trị đang có; kiểm tra thuộc tính thực sự được phiên bản Tomcat hỗ trợ.
2. Chọn một node có traffic đại diện; drain theo LB và đánh giá session/state.
3. Thay đổi **đúng tham số** đã xác định, không “cộng thêm vài tối ưu khác”.
4. Chạy `configtest`, khởi động node, xác minh Executor/Connector/JMX values và application readiness.
5. Cho 5% traffic vào canary nếu LB hỗ trợ, quan sát đủ thời gian có ý nghĩa.
6. Tăng dần traffic với guardrails về error budget, p95/p99, pool wait, memory và DB utilization.
7. Rollback ngay nếu reject/timeout, DB lock waits hoặc SLO xấu hơn.
8. Cập nhật runbook và documentation; rollout các node còn lại có khoảng cách để DB không bị connection storm.

Tỷ lệ 5% chỉ minh họa cách canary, không phải con số phù hợp mọi cụm. Một node không nhận đủ traffic mix có thể cho kết luận sai.

### 22.2. Đừng bỏ qua restart impact

Restart Tomcat có thể làm session trong RAM mất, pool connections được tạo lại, JMX counters reset và cache warm-up làm tăng CPU/DB load. Nếu nâng `initialSize` pool và restart đồng loạt 12 pods, số kết nối mới có thể tăng dồn trong vài giây. Cần readiness/startup delays, connection warm-up, load balancer drain và staggered rollout, không kết luận tuning thất bại chỉ vì spike trong lúc khởi động.

## 23. Runbook khi đã xảy ra overload lan tầng

Khi hệ thống đang lỗi, mục tiêu là **ngăn lan truyền, giữ bằng chứng rồi phục hồi**:

### 23.1. Nhận diện trong vài phút đầu

1. Xác định backend/service ảnh hưởng, tuyến LB, thời điểm và release gần nhất.
2. Thu proxy status/latency/retries, Tomcat threads/queue, JDBC active/wait, DB CPU/locks, downstream timeouts, OS memory.
3. Lấy 1–2 thread dumps hoặc JFR snapshot nếu an toàn; tránh heap dump/full GC trên node đang quá tải.
4. Kiểm tra request bị retry/timeout nhưng work vẫn chạy; ghi lại mức độ tăng tải do retries.
5. Xác định change gần nhất: thread limits, replicas, pool sizing, timeouts, retry policies, DB migration.

### 23.2. Biện pháp giảm áp lực có mục tiêu

- Nếu **retry storm**, hạn chế retries tại nơi kiểm soát được và đảm bảo caller nhận thông tin lỗi.
- Nếu **endpoint nặng chiếm pool**, áp dụng rate limit/bulkhead riêng hoặc tạm dừng batch job theo policy.
- Nếu **một node hỏng**, drain node đó và giữ đủ replicas phục vụ, không restart toàn fleet.
- Nếu **DB lock contention**, xác định owner transaction và khôi phục tại DB theo runbook, không chỉ tăng connections.
- Nếu **memory/FD thiếu**, giảm in-flight/keepalive ở lớp phù hợp và kiểm tra resource leak, không bỏ mọi giới hạn.
- Nếu **downstream lỗi diện rộng**, shed sớm/degrade những chức năng được phép thay vì để mọi request chờ tới timeout.

Không tắt authentication, mở port quản trị, vô hiệu TLS validation hoặc nâng giới hạn parser nguy hiểm để “giải quyết hiệu năng”.

### 23.3. Sau khi lưu lượng ổn định

Xác nhận backlog đã cạn, pool wait giảm, DB active sessions trở lại hợp lý, p95/p99 và **goodput** đạt mục tiêu. Ghi lý do phục hồi: “đã giảm export concurrency” hoặc “đã tắt retries tầng gateway”, **không** khẳng định root cause nếu chưa có bằng chứng. Lập issue sửa lâu dài, bổ sung chaos/failure test và guardrails.

## 24. Các anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm | Cách thay thế |
|---|---|---|
| Tăng `maxThreads`/`maxConnections`/`acceptCount` cùng lúc | Không biết bottleneck nào được cải thiện; tăng memory/queue | Đo, chọn một giới hạn có giả thuyết |
| Tăng JDBC `maxTotal` bằng đúng Tomcat `maxThreads` | DB connections quá nhiều, lock contention | Định ngân sách DB theo fleet/queries |
| Đặt `maxWaitMillis=-1` ở mọi pool | Request có thể đợi vô hạn | Wait timeout theo deadline budget |
| Tăng mọi timeout lên 60–120 giây | Giữ thêm công việc vô ích | End-to-end deadline và cancellation |
| Tăng retry trên proxy lẫn ứng dụng | Amplification khi backend đang lỗi | Một retry budget có backoff/jitter |
| Dùng queue vô hạn để “không drop request” | Queue bùng memory/tail latency | Bounded queue + shedding |
| Bật virtual threads rồi bỏ mọi limit | Downstream và heap vẫn giới hạn | Bulkhead/DB budget, monitor in-flight |
| Thêm nhiều Tomcat pods khi DB bão hòa | Gây connection/cache-warm storm | Fix query/pool/DB, scale khi downstream có headroom |
| Đếm connections như active requests | Keepalive/HTTP2 làm sai mô hình | Xem streams, in-flight, busy threads |
| Chỉ nhìn p95 requests thành công | Che timeout/drop/retry | SLO end-to-end + errors + goodput |
| Cho một endpoint export chiếm mọi worker | Làm checkout nghẽn | Per-endpoint bulkhead/queue |
| Tăng header/multipart size vô hạn | Heap/memory/DoS impact | Giữ parser/security limits có kiểm chứng |
| Rollout mọi node đồng loạt | Không có canary, gây DB connection storm | Staggered rollout và rollback |

## 25. Bài thực hành: từ hàng đợi Tomcat đến JDBC/DB

**Điều kiện lab:** hai Tomcat instances độc lập, một database test có dữ liệu giả, reverse proxy tùy chọn, quyền thu JMX/GC/access logs, một HTTP load generator **được phép dùng trên lab**. Không chạy bài tập overload trên production hoặc hệ thống chia sẻ với dữ liệu thật.

### Pha A — Baseline

1. Deploy một ứng dụng có endpoint nhanh `/catalog/items` và endpoint đọc/ghi DB `/checkout/test` không tạo side effect thật.
2. Ghi phiên bản Tomcat/JDK, CPU/memory limit, `maxThreads`/Executor, `maxConnections` và cấu hình pool.
3. Chạy tải nhỏ dưới capacity, quan sát completed RPS, p50/p95/p99, error rate, pool borrow p95, DB query time, active threads.
4. Dùng `AccessLogValve` với `%{ms}T` trên Tomcat 10.1/11 và correlation ID an toàn để xác minh end-to-end measurement.

### Pha B — Mở maxThreads đơn độc trên bản lab

1. Giữ JDBC pool nhỏ, tạo query có độ trễ **hữu hạn và kiểm soát được** (ví dụ 150 ms).
2. Tăng Tomcat `maxThreads` trên node test theo bước nhỏ, **không đổi DB pool**.
3. So sánh p95 JDBC borrow, `currentThreadsBusy`, DB CPU/query time, requests completed và errors.
4. Ghi lại khi throughput không tăng nữa nhưng in-flight/queue/waiters tiếp tục tăng.

### Pha C — Backpressure có chủ đích

1. Trả `maxThreads` về baseline; dùng một Executor queue bound hoặc application bulkhead có đánh giá.
2. Dùng arrival rate gần capacity rồi overload có giới hạn thời gian.
3. Quan sát rejected requests xảy ra sớm hay timeout muộn, goodput, DB health và thời gian phục hồi sau spike.
4. Nếu client có retry, kiểm tra retry budget và idempotency; không retry không kiểm soát request viết.

### Pha D — Tăng pool và kết luận

1. Chỉ khi DB thật sự có headroom, nâng `maxTotal` một bước nhỏ và giữ các biến khác ổn định.
2. Đo query latency/DB locks, đếm số connection toàn fleet, p95/p99 và goodput.
3. Nếu DB latency xấu đi dù pool wait giảm, ghi nhận **bottleneck đã dịch chuyển**.
4. Khôi phục config lab, ghi bảng so sánh và giải thích thay đổi nào thực sự cải thiện SLO.

### 25.1. Bảng kết quả học viên cần điền

| Kịch bản | maxThreads | maxTotal | Completed RPS | p95 client | Pool wait p95 | DB query p95 | Rejections/timeouts |
|---|---:|---:|---:|---:|---:|---:|---|
| Baseline | ... | ... | ... | ... | ... | ... | ... |
| Threads ↑ | ... | giữ | ... | ... | ... | ... | ... |
| Queue bound | ... | giữ | ... | ... | ... | ... | ... |
| Pool ↑ (có headroom) | giữ | ... | ... | ... | ... | ... | ... |

Không gán trước kết quả cho học viên: số đo phụ thuộc workload, môi trường, database và cách load generator tạo request. Giá trị bài học là **biết giải thích nguyên nhân**, không phải tìm một `maxThreads` duy nhất “đúng”.

## 26. Checklist production trước bất kỳ lần nâng giới hạn nào

- [ ] Nêu rõ symptom, SLO, time window và node/release ảnh hưởng.
- [ ] Biết giới hạn đang điều khiển connection, thread, queue, DB pool hay HTTP/2 streams.
- [ ] Kiểm tra shared Executor thực, không chỉnh `Connector.maxThreads` bị bỏ qua.
- [ ] Đo throughput **và goodput**, client p95/p99, errors và retries.
- [ ] Có metric queue wait/rejections, threads busy, pool active/wait và DB query/locks.
- [ ] Tính tổng pool capacities trên toàn fleet, kể cả autoscale/rolling surge.
- [ ] Phân biệt request đồng bộ, async, virtual threads, keepalive và HTTP/2 multiplexing.
- [ ] Có deadline/timeout budget và retry policy không gây amplification.
- [ ] Mọi queue/connection pool có ngưỡng/budget hợp lý; không chuyển hết sang vô hạn.
- [ ] Giữ giới hạn parser/header/upload cần cho security và memory protection.
- [ ] Tách operation nặng với endpoint quan trọng bằng admission/bulkhead khi cần.
- [ ] Thử burst, sustained overload, DB chậm, node failover và recovery trên lab.
- [ ] Chỉ thay một cơ chế có giả thuyết mỗi vòng; nếu phải đổi phối hợp, mô tả gói thay đổi.
- [ ] Canary/restart/drain và rollback được chuẩn bị, tránh tăng connection storm.
- [ ] Không tăng retries/timeout như cách che nguyên nhân 502/503/504.
- [ ] Theo dõi CPU quotas, RSS, GC, file descriptors và downstream capacity.
- [ ] Đặt ngưỡng dừng/rollback nếu goodput, SLO hoặc DB health xấu đi.
- [ ] Có post-change evidence và chủ sở hữu cho follow-up tối ưu query/architecture.

## 27. Những điểm cần nhớ

- **Giới hạn bảo vệ tài nguyên**, không chỉ là trở ngại throughput. Tăng chúng không tự tạo thêm năng lực xử lý.
- `maxThreads`, `maxConnections`, `acceptCount` và `maxQueueSize` thuộc các hàng chờ/nguồn lực khác nhau; không phải các biến có thể nhân đồng loạt.
- Nếu Connector dùng shared Executor, các thuộc tính thread của Connector không còn là nguồn điều khiển thực.
- JDBC `maxTotal` giới hạn connection occupancy, không quyết định tốc độ DB query; tăng pool có thể tăng lock contention.
- Little's Law giúp thấy throughput không tăng nhưng concurrency/latency có thể tăng mạnh khi giữ thêm công việc chờ.
- HTTP/2, Servlet async và virtual threads thay đổi cách sử dụng thread/connection, **không** loại bỏ giới hạn DB, memory hoặc downstream.
- Bounded queues, load shedding, bulkheads, deadline và retry budgets có thể giữ **goodput** ổn định khi quá tải.
- Đo các tầng cùng thời điểm: proxy, Tomcat, Executor, application, JDBC pool, DB, JVM/OS và downstream.
- Chỉ chọn tăng giới hạn khi có headroom, giả thuyết và canary/load-test xác nhận người dùng hưởng lợi.

## Tài liệu tham khảo

- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)
- [Apache Tomcat 11 — Executor (Thread Pool)](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html)
- [Apache Tomcat 11 — HTTP/2 Upgrade Protocol](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html)
- [Apache Tomcat 11 — JNDI Resources: DataSource Pool](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — JNDI Datasource How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Java SE — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)
- [RFC 9110 — HTTP Semantics (429/503, retry behavior)](https://www.rfc-editor.org/rfc/rfc9110)

Hiệu năng tốt không phải là một Tomcat giữ được **nhiều request cùng lúc nhất**, mà là hệ thống hoàn thành **nhiều công việc hữu ích đúng thời hạn** mà không đẩy quá tải từ Connector sang JDBC, database và các dịch vụ khác. Đặt giới hạn đúng, quan sát hàng chờ ở từng tầng và tăng công suất ở **đúng cổ chai** là cách cải thiện bền vững.
