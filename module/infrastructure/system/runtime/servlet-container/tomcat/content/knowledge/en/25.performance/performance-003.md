# Phân biệt nghẽn CPU, I/O, thread pool và connection pool

Một ứng dụng Java chạy trên Apache Tomcat có thể phản hồi chậm dù CPU còn rảnh, và cũng có thể có CPU cao trong khi số HTTP connections rất ít. Nếu chỉ nhìn một chỉ số như CPU usage, heap hoặc số request đang xử lý, người vận hành dễ tăng sai tham số: thêm Servlet threads khi database đã cạn connections, tăng JDBC pool khi truy vấn SQL đang chậm, hoặc tăng heap khi thực chất một luồng CPU-bound đang chiếm toàn bộ core.

**Chẩn đoán hiệu năng** là xác định request đang tiêu tốn thời gian ở đâu, tài nguyên nào đạt giới hạn trước tiên, và giới hạn đó có phải nguyên nhân trực tiếp hay hệ quả của một nghẽn khác. Bài học thuộc chương **Hiệu năng** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, trong bối cảnh vận hành Tomcat như servlet container cho ứng dụng Java web: từ Connector và vòng đời Servlet, classloader, WAR, session, JNDI tới TLS, logging, giám sát và xử lý sự cố production.

Trọng tâm là phân biệt **nghẽn CPU**, **nghẽn I/O**, **cạn worker thread pool của Tomcat** và **cạn connection pool** (đặc biệt JDBC). Các nguồn nghẽn này có thể xuất hiện đồng thời và tạo hiệu ứng dây chuyền. Mục tiêu không phải thuộc một bảng “CPU cao thì tăng CPU”, mà là có **quy trình thu thập bằng chứng, xác nhận giả thuyết và thử thay đổi có kiểm soát**.

## 1. Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Mô tả hành trình HTTP request qua Tomcat Endpoint, Executor/worker, Servlet, JDBC pool, database và response.
2. Phân biệt **throughput**, **latency**, **concurrency**, **utilization**, **queueing** và **saturation**.
3. Đọc dấu hiệu CPU-bound, blocking I/O, Servlet thread exhaustion và database connection pool exhaustion.
4. Hiểu rằng thread trạng thái `RUNNABLE` trong Java **không chắc đang thực thi CPU**, và CPU thấp không có nghĩa application đang khỏe.
5. Thu thập JMX metrics cho Connector/Executor, database pool metrics, JVM CPU/GC, OS CPU, disk/network và downstream latency.
6. Dùng thread dump, JFR, CPU profiling và connection/SQL metrics để chứng minh request đang chờ ở đâu.
7. Phân biệt `maxThreads`, `maxConnections`, `acceptCount`, `maxTotal`, `maxActive` và các timeout theo đúng tầng.
8. Giải thích vì sao tăng pool sai cách có thể làm p99 latency xấu hơn hoặc gây quá tải database.
9. Thiết kế thử nghiệm an toàn trên staging, ghi baseline và kiểm tra kết quả sau khi điều chỉnh.
10. Xây dựng runbook xử lý hiệu năng production không cần suy đoán từ một biểu đồ đơn lẻ.

## 2. Bốn loại nghẽn không phải bốn lỗi độc lập

| Loại nghẽn | Tài nguyên/giới hạn chính | Request thường đang làm gì? | Dấu hiệu gợi ý |
|---|---|---|---|
| **CPU** | CPU cores, CPU quota, scheduler | Parse, serialize JSON, mã hóa, nén, xử lý thuật toán, GC | CPU utilization/throttling cao, profile có hot methods |
| **I/O** | Disk, network, database/remote response time | Chờ socket read/write, filesystem, downstream call | Latency downstream tăng, I/O wait/queue hoặc TCP retransmission |
| **Thread pool** | Tomcat Connector/Executor worker threads | Request chờ được phân worker hoặc workers đang bận lâu | `currentThreadsBusy` gần giới hạn, queue/latency tăng |
| **Connection pool** | JDBC/HTTP-client connections, database capacity | Chờ mượn DB/HTTP connection hoặc pool không có connection hợp lệ | Active pool gần max, waiters/borrow timeout tăng |

Một failure chain thường gặp:

~~~mermaid
flowchart LR
    DB[Database query slows down] --> P[JDBC connections held longer]
    P --> Q[Pool fully borrowed]
    Q --> W[Servlet workers block on getConnection]
    W --> T[Tomcat worker pool saturated]
    T --> R[Request latency and 503/timeout increase]
~~~

Ở đây biểu đồ **thread pool đầy là hậu quả**, không phải nguyên nhân đầu tiên. Tăng `maxThreads` sẽ cho nhiều request cùng chờ JDBC pool; tăng `maxTotal` có thể tạo thêm nhiều query đổ vào database vốn đã chậm. Hướng xử lý là phân biệt giai đoạn nào bị kéo dài trước và dữ liệu nào xác nhận.

### 2.1. Bốn câu hỏi mở đầu

Trước khi chỉnh cấu hình:

1. **Request có vào Tomcat chưa?** Nếu chưa, phải kiểm tra proxy, load balancer, TCP/TLS/Connector và các giới hạn kết nối.
2. **Request đang chạy hay đang xếp hàng?** Phân biệt đợi thread, đợi connection, đợi I/O và chạy CPU.
3. **Giới hạn nào chạm trần?** CPU quota, Tomcat workers, DB pool, HTTP client pool, database sessions, disk/network hay một hàng đợi khác?
4. **Nghẽn bắt đầu từ đâu?** Correlate thời điểm traffic tăng, deploy, GC, DB slow query, downstream outage và các metrics liên quan.

## 3. Dòng chảy một request qua Tomcat

~~~mermaid
flowchart TD
    CL[Client] --> PX[Reverse proxy / load balancer]
    PX --> EP[Tomcat Connector Endpoint and socket]
    EP --> PP[HTTP parser / protocol processor]
    PP --> EX[Worker Executor]
    EX --> FL[Filters / Servlet / framework]
    FL --> CPU[Application CPU work]
    FL --> JP[JDBC connection pool]
    FL --> HP[Outgoing HTTP client connection pool]
    JP --> DB[(Database)]
    HP --> API[Remote API]
    CPU --> RESP[HTTP response]
    DB --> RESP
    API --> RESP
    RESP --> PX
~~~

Sơ đồ là mô hình chức năng, không phải thứ tự cố định của mọi Servlet. Với synchronous Servlet, worker thường được chiếm trong khi code chờ I/O. Với Servlet async, non-blocking I/O hoặc framework reactive, một request có thể rời worker rồi được tiếp tục bởi callback/thread khác; do đó **không mặc định một request bằng một worker từ đầu đến cuối**.

### 3.1. Connection khác request khác worker

Trong HTTP/1.1 keep-alive, một TCP connection có thể phục vụ nhiều request **theo thời gian**. Với HTTP/2, nhiều streams có thể hoạt động đồng thời trên một TCP/TLS connection. Tomcat NIO dùng cơ chế non-blocking socket I/O; điều này **không tự động** biến JDBC hay Servlet code đồng bộ thành non-blocking.

| Đối tượng | Ví dụ | Không nên đồng nhất với |
|---|---|---|
| TCP connection | Kết nối giữa proxy và Tomcat | HTTP request count |
| HTTP/2 stream | Request/response độc lập trên h2 connection | TCP connection |
| Tomcat worker thread | Thread thực thi/dispatch request processing | Connection hoặc session |
| Servlet request | Một đơn vị xử lý HTTP | Database transaction |
| JDBC connection | Physical/logical connection tới DB | HTTP/TCP connection của client |
| DB query | Một hoặc nhiều statements trong transaction | Toàn bộ thời gian request |

Nếu `maxConnections` cao nhưng `maxThreads` nhỏ, Tomcat có thể giữ nhiều sockets đồng thời trong khi chỉ có số worker hữu hạn để chạy synchronous application code. Nếu `maxThreads` lớn nhưng JDBC pool nhỏ, worker có thể bận chờ pool.

### 3.2. Thời gian được tiêu ở nhiều chặng

Mô hình khái niệm:

~~~text
End-to-end latency
  = client/proxy/network and queueing
  + time before Tomcat dispatch (if any)
  + application work and waits
  + response transmission
~~~

Trong application:

~~~text
Servlet time
  = CPU execution
  + blocking I/O waits
  + waiting for DB/HTTP connections
  + lock/queue/condition waits
  + scheduling/GC and other overhead
~~~

Không cộng thẳng **p99 của từng thành phần** để suy ra p99 end-to-end: các phân vị không cộng tuyến tính khi thành phần biến thiên/correlate. Để tách thành phần, cần per-request spans hoặc sample traces có đồng hồ nhất quán, sau đó đối chiếu metrics tổng hợp.

## 4. Định nghĩa các đại lượng trước khi đo

| Đại lượng | Ý nghĩa | Cách thể hiện |
|---|---|---|
| **Throughput** | Số request hoàn tất theo thời gian | requests/s hoặc transactions/s |
| **Response time/latency** | Thời gian từ điểm đo tới lúc response hoàn tất | ms, p50/p95/p99 |
| **Concurrency** | Số request/tác vụ đang active cùng lúc | In-flight requests |
| **Utilization** | Phần thời gian một tài nguyên bận | CPU %, active/max pool |
| **Saturation** | Tài nguyên hết khả năng nhận thêm việc mà không phải chờ hoặc từ chối | Queue depth, waiting count, rejects, timeout |
| **Error rate** | Tỷ lệ request lỗi theo định nghĩa SLO | 5xx, connect errors, timeouts |
| **Service time** | Thời gian tài nguyên thực sự phục vụ công việc | CPU ms per request, DB query execution |
| **Queue wait** | Thời gian request chờ trước khi được phục vụ | Pool acquire ms, executor queue delay |

Một số chỉ số cần phân biệt *rate* và *gauge*: `requestCount` là counter tích lũy; phải lấy chênh lệch theo thời gian mới suy requests/s. `currentThreadsBusy` là gauge hiện thời; một snapshot thoáng qua không đủ chứng minh saturation liên tục.

### 4.1. Little's Law giúp hiểu nghẽn

Với hệ thống ổn định và cùng phạm vi đo, quan hệ cơ bản:

\[
L = \lambda W
\]

trong đó:

- \(L\): số công việc trung bình đang tồn tại trong hệ thống đang xét.
- \(\lambda\): throughput trung bình (request/s).
- \(W\): thời gian trung bình một request ở trong hệ thống (giây).

Ví dụ: service hoàn tất trung bình `200 requests/s`, response time trung bình `0,25 s`, thì số request in-flight trung bình xấp xỉ `50`. Nếu latency tăng lên `1 s` trong khi throughput giữ ở `200 requests/s`, in-flight có thể tăng lên `200`. Đây là trực giác vì sao request chờ database lâu có thể làm Tomcat worker pool đầy mà CPU vẫn thấp.

**Điều kiện:** Little's Law giả định trung bình trên cùng phạm vi, hệ thống ổn định và không bỏ sót những request bị reject. Đây là công cụ diễn giải, không thay thế telemetry thực. Khi hệ thống đang phát sinh outage hoặc queue tăng không giới hạn, không áp dụng con số như một định luật sizing tức thời.

### 4.2. Queueing và “vách” p99

Khi một tài nguyên tiến gần mức tối đa, thời gian chờ hàng đợi có thể tăng rất nhanh. Ví dụ pool có 20 DB connections và mỗi transaction chiếm connection lâu hơn vì database lock, throughput hữu ích không nhất thiết tăng nếu thêm requests; thay vào đó waiters tăng, timeout xảy ra và p99 latency vọt lên.

Nên theo dõi **throughput + latency + error rate + utilization + saturation** đồng thời. CPU 80% riêng lẻ không nói được hệ thống có nghẽn; CPU 80% cùng CPU throttling, queue tăng và p99 cao lại là một câu chuyện khác.

## 5. Phân biệt CPU-bound và I/O-bound

**CPU-bound:** workload chủ yếu bị giới hạn bởi lượng phép tính CPU có thể thực hiện trong một khoảng thời gian. Khi tăng concurrency, số CPU cores hoặc CPU quota không đủ khiến tasks cạnh tranh CPU.

**I/O-bound:** workload dành nhiều thời gian đợi dữ liệu từ disk, network hoặc external service; một worker có thể đang chờ rất lâu mà hầu như không tiêu CPU.

### 5.1. Dấu hiệu CPU-bound

- CPU utilization cao **theo đúng core/quota được cấp cho process/container**.
- CPU throttling ở cgroup nếu container bị giới hạn quota.
- Thread CPU time tăng, CPU profile có hot methods phù hợp với workload.
- Tăng request load khiến queue/latency tăng, throughput chạm trần.
- Thêm worker threads không tăng throughput tương xứng, context-switch overhead có thể cao hơn.
- JFR có nhiều samples trong serialization, compression, cryptography, regex, computation hoặc GC.

### 5.2. Dấu hiệu I/O-bound

- CPU process có thể thấp/trung bình dù response time cao.
- Nhiều request chờ JDBC socket read, HTTP client, filesystem hoặc network.
- Per-dependency p95/p99 latency, TCP retransmissions hoặc disk read/write latency tăng.
- Thread dumps có nhiều stack lặp ở socket read, JDBC driver, HTTP client hoặc I/O waits.
- DB query time tăng trước khi Tomcat thread pool đầy.
- Thay đổi downstream latency ảnh hưởng rõ rệt end-to-end time.

### 5.3. Một bảng đối chiếu

| Quan sát | CPU nghẽn | I/O nghẽn |
|---|---|---|
| Process CPU | Thường cao so với quota | Có thể thấp |
| Request duration | Tăng khi CPU scheduling/GC bận | Tăng do chờ downstream/disk/network |
| Thread CPU time | Tăng đáng kể ở hot threads | Ít tăng so với wall-clock request time |
| Thread dump | Nhiều runnable tasks có CPU work thực | Socket/JDBC/lock waits, nhưng trạng thái JVM cần diễn giải |
| Profile | Hot CPU method/call tree | Wall-time profiler/trace cho biết waits |
| Cách kiểm chứng | JFR CPU events, OS per-thread CPU | Timings downstream, DB slow query, network/disk metrics |
| Thay đổi có thể giúp | Tối ưu thuật toán, CPU capacity, giảm work | Giảm I/O latency, batching, timeout, cache phù hợp |

**Quan trọng:** một Java thread được báo `RUNNABLE` **có thể đang chờ native I/O** và không chiếm CPU liên tục. Ngược lại, thread `WAITING` có thể đợi lock/condition do CPU-bound thread giữ quá lâu. Phải kết hợp stack + thread CPU deltas + OS metrics để suy nguyên nhân.

## 6. Nghẽn CPU: chẩn đoán theo process, thread và call stack

Một biểu đồ CPU cao là tín hiệu ban đầu, **không phải kết luận**. Cần trả lời: CPU cao ở process nào, trên bao nhiêu cores, có vượt container quota không, thread nào thực sự tiêu CPU, và code/GC nào làm việc đó?

### 6.1. CPU utilization trong Linux và container

Một số công cụ quan sát trên Linux (chỉ dùng khi được phép trên host/container của mình):

~~~bash
# Chụp nhanh mức CPU và bộ nhớ của process
top -p <PID>

# Thống kê CPU per-thread nếu procps top hỗ trợ
top -H -p <PID>

# Đo process CPU theo khoảng lấy mẫu nếu có sysstat
pidstat -p <PID> -u 1

# Tổng quan CPU, run queue, context switch, blocked tasks
vmstat 1
~~~

`<PID>` là placeholder cho PID Tomcat thật, không dán ký tự angle brackets vào shell khi chạy. Lệnh phụ thuộc hệ điều hành, quyền và packages đã cài; trong Windows hoặc container hardened có thể không dùng trực tiếp được.

Một process Java nhiều threads có thể được `top` hiển thị hơn `100%` CPU vì một logical CPU core tương ứng khoảng `100%` trong cách hiển thị thường gặp. Ngược lại, một container giới hạn **1 CPU** có thể bị throttling khi đạt quota dù host còn nhiều core rảnh.

### 6.2. CPU quota và throttling

Đối với Tomcat chạy trong container:

~~~text
Host: 16 logical CPUs
Tomcat container CPU quota: 1.5 CPUs
Java process uses 1.5 CPUs continuously
~~~

Nếu đọc **host-level CPU = 10%** rồi kết luận process chưa chạm CPU limit, bạn có thể bỏ sót cgroup throttling. Hãy kiểm tra container CPU usage so với request/limit/quota, throttled periods/time và CPU shares/weight của nền tảng đang dùng.

CPU saturation trong môi trường giới hạn tài nguyên phải được đánh giá theo **CPU được phép sử dụng**, không theo tổng CPU của máy chủ.

### 6.3. CPU utilization cao do ứng dụng hay GC?

CPU có thể bị tiêu bởi:

- Logic nghiệp vụ có vòng lặp nhiều phép tính, regex backtracking hoặc algorithm độ phức tạp cao.
- JSON/XML serialize/deserialize và mapping object.
- TLS, compression/gzip, hashing, encryption.
- Logging quá nhiều, synchronous appenders, format string và stacktrace.
- Garbage collection do allocation pressure, heap pressure hoặc cấu hình GC.
- Runtime/JIT compilation và hoạt động nền của JVM.

Không khẳng định “CPU cao do GC” chỉ vì heap usage cao. Cần quan sát **GC pause times, allocation rate, GC CPU, JFR events**, thời điểm GC và CPU process.

### 6.4. Dùng Java Flight Recorder (JFR)

JFR có thể ghi samples/events để phân tích CPU hot methods, allocation, thread parks, monitor contention và một số I/O events. Ví dụ với JDK có `jcmd`:

~~~bash
# Xem các lệnh JFR hỗ trợ ở JVM hiện hành
jcmd <PID> JFR.check

# Trên môi trường staging được phép, bắt đầu recording có thời lượng giới hạn
jcmd <PID> JFR.start name=tomcat-perf settings=profile duration=60s filename=/tmp/tomcat-perf.jfr
~~~

Lệnh không được chạy trong bài viết; đây là hướng dẫn minh họa. Cần kiểm tra JDK/version, quyền ghi file và overhead. Một số event/setting có chi phí đáng kể; chọn cấu hình được hỗ trợ, thời lượng ngắn, và lưu file recording ở nơi có quyền truy cập hạn chế vì recording có thể mang class names, paths và dữ liệu nhạy cảm khác.

JFR **sampling** cho biết phân bố CPU work theo stack, không tự biến mọi sample thành root cause. Đối chiếu thời điểm record với load, GC và request traces; nếu hệ thống ít request, một background thread có thể chiếm top CPU samples dù không liên quan route đang chậm.

### 6.5. Hot threads và hexadecimal nid

Thread dumps thường có `nid=0x...`, trong khi Linux tools có thể hiển thị thread ID dạng thập phân. Có thể đổi cơ số để đối chiếu *native thread ID* khi JDK/OS cung cấp thông tin đó. Không dựa duy nhất vào **tên thread** (ví dụ `http-nio-8080-exec-17`): thread name có thể được tái sử dụng, và một task có thể chạy trên các threads khác nhau.

Thay vì một snapshot, thu CPU per-thread trong khoảng ngắn và so với một vài dumps/JFR samples. Thread chạy code hot method liên tục thường có CPU time tăng mạnh; thread chờ socket read có wall time lớn nhưng CPU time tăng ít.

## 7. Nghẽn I/O: phân biệt disk, network và downstream

“I/O chậm” không phải một chẩn đoán đủ cụ thể. Nó có thể là:

- File upload/download lớn qua network.
- Disk I/O đọc file, ghi log hoặc temporary file.
- JDBC chờ database execute query/trả rows.
- HTTP client chờ remote API.
- DNS resolution hoặc TLS handshake tới downstream.
- TCP retransmissions, receive window nhỏ hoặc client đọc response chậm.
- Lock của database: ứng dụng thấy socket read chậm nhưng gốc nằm ở DB transaction contention.

### 7.1. OS-level disk và network

Trên Linux có quyền phù hợp:

~~~bash
# Theo dõi disk throughput, IOPS và latency nếu có sysstat
iostat -xz 1

# Process I/O counters và disk traffic
pidstat -p <PID> -d 1

# Socket state / TCP statistics
ss -s
ss -tan
~~~

Quan sát:

| Metric | Ý nghĩa | Lưu ý |
|---|---|---|
| Disk read/write latency | Độ trễ thiết bị hoặc storage backend | Cao khi volume bão hòa hoặc backend chậm |
| Disk queue depth | Số thao tác I/O chờ | Cần so với IOPS/latency và loại storage |
| IOPS / throughput | Cường độ I/O | Cao không tự đồng nghĩa nghẽn |
| TCP retransmission | Dữ liệu phải gửi lại | Có thể là loss/congestion |
| Network RTT | Thời gian đi-về tới dependency | Quan trọng với nhiều sequential round trips |
| Downstream p95/p99 | Thời gian HTTP/DB call | Có thể bao gồm queue ở phía server kia |
| Open sockets / CLOSE_WAIT | Trạng thái connections | Có thể phát hiện client leak hoặc close handling sai |

`iowait` CPU là thời gian CPU idle khi có I/O block pending theo semantics hệ điều hành; **không phải phần trăm thời gian tất cả Java threads đang chờ disk**. I/O bottleneck vẫn có thể tồn tại khi `iowait` thấp vì CPU đang bận hoặc vì remote DB/network wait không phản ánh thành disk iowait trên Tomcat host.

### 7.2. Dấu hiệu JDBC I/O chậm

Một request có thể dành `30 ms` lấy JDBC connection và `900 ms` chờ query trả kết quả. Khi đó **đây không phải** connection pool exhaustion; pool đã cấp connection nhanh, nhưng connection bị giữ lâu vì database execute/query/network.

Cần phân tách:

~~~text
DB acquire wait:      30 ms
SQL execution + rows: 900 ms
Application mapping: 20 ms
Other work:          50 ms
Total approximately: 1000 ms
~~~

Để biết query chậm do SQL planner, lock, CPU/disk hoặc network, phải dùng **database metrics**, slow query logs, query plans và lock wait monitoring ở database. Thread dump phía Tomcat có thể chỉ cho thấy đang ở `SocketInputStream.read` hoặc JDBC driver class; nó không phân biệt query đang chạy CPU, đợi lock hay chậm mạng bên DB.

### 7.3. Đo từng chặng của outbound HTTP

Nếu Servlet gọi một API bên ngoài, cần quan sát riêng:

- Chờ có connection trong HTTP client pool.
- DNS lookup.
- TCP connect và TLS handshake.
- Thời gian chờ server bắt đầu trả response.
- Download/stream response body.

Một số HTTP client có metrics/timings cho từng giai đoạn. Nếu chỉ thấy `client.execute()` mất 2 giây, chưa thể biết nghẽn do pool, DNS, connect, remote API hay client đọc chậm.

HTTP client connection pool là **một connection pool khác** JDBC pool; nó có giới hạn per-route và total riêng. Một request chờ HTTP-client pool có thể làm Tomcat worker bận tương tự chờ JDBC pool, nhưng sửa `maxTotal` của DBCP không giúp gì.

### 7.4. Slow client và response writes

Một ứng dụng streaming hoặc gửi response lớn có thể bị client/proxy đọc chậm; network send buffers hoặc HTTP/2 flow control khiến response writes bị chặn. Khi đó CPU thấp, worker có thể chờ I/O (hoặc callback scheduling), số kết nối đang hoạt động tăng.

Cần đo outbound bytes, duration response, client/network RTT, HTTP/2 stream flow-control waits và proxy buffers. Đừng tự tăng `maxThreads` khi thực tế proxy/client không tiêu thụ dữ liệu nhanh bằng ứng dụng tạo ra.

### 7.5. Lưu ý về logs như I/O bottleneck

Một synchronous file appender ghi hàng nghìn log entries mỗi request có thể bão hòa disk I/O và tăng CPU format/serialization. Do đó log level, appender queue, log shipping/rotation và disk throughput cũng thuộc performance diagnosis. Nhưng **không tắt audit/security logging tùy tiện**; cần thiết kế sampling, structured log và non-blocking buffering phù hợp, không bỏ dữ liệu cần tuân thủ.

## 8. Nghẽn Tomcat worker thread pool

Tomcat Connector/Executor cấp threads để xử lý request. Với synchronous Servlet, thời gian một request giữ thread thường gồm cả CPU và blocking waits. Nếu hầu hết threads đều bận, request mới có thể chờ, được xử lý chậm hoặc bị từ chối theo giới hạn/queue/timeout cấu hình.

### 8.1. Các khái niệm cấu hình

| Thuộc tính / thành phần | Chức năng | Không nhầm với |
|---|---|---|
| Connector `maxThreads` | Số request processing threads tối đa khi Connector dùng internal executor | Số TCP connections |
| Connector `minSpareThreads` | Số threads dự phòng tối thiểu theo implementation | Request queue depth |
| Shared `Executor` | Thread pool dùng chung cho một hoặc nhiều Connectors | JDBC connection pool |
| Executor `maxThreads` | Thread limit khi external Executor điều khiển | Connector maxThreads nếu Connector không tự quản lý |
| Connector `maxConnections` | Giới hạn số connections Tomcat chấp nhận/quản lý theo protocol/implementation | Active HTTP requests/streams |
| Connector `acceptCount` | Backlog/connection acceptance khi đã tới ngưỡng, phụ thuộc OS và Endpoint | FIFO queue dành riêng cho Servlet work |
| `connectionTimeout` | Timeout theo network/read/connection semantics của Connector/version | End-to-end business request timeout |

Tomcat có thể sử dụng internal Executor hoặc một `<Executor>` riêng được Connector tham chiếu. Khi dùng shared Executor, nhiều cấu hình thread của Connector có thể bị bỏ qua hoặc không còn có hiệu lực theo cách bạn kỳ vọng. **Phải đọc topology đang chạy**, không chỉ nhìn một `maxThreads` trong `server.xml`.

### 8.2. Ví dụ Connector với internal thread pool

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="20"
    maxConnections="5000"
    acceptCount="100"
    connectionTimeout="20000" />
~~~

Các giá trị là **ví dụ thử nghiệm**, không phải đề xuất cấu hình mặc định tối ưu cho production. Một số thuộc tính có semantics khác với HTTP/2/AJP/NIO2 hoặc khi sử dụng shared Executor. Cần xác minh đúng nhánh Tomcat và Connector protocol. `acceptCount` không phải “số request bị xếp hàng tối đa” theo nghĩa một queue nghiệp vụ độc lập; nó liên quan tới quá trình chấp nhận connection/socket backlog và giới hạn của hệ điều hành.

### 8.3. Ví dụ shared Executor

~~~xml
<Service name="Catalina">
    <Executor name="sharedWorkers"
              namePrefix="tomcat-shared-"
              maxThreads="240"
              minSpareThreads="24" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedWorkers"
        connectionTimeout="20000" />

    <!-- Engine và Host khác đã được cấu hình trong Service thực tế. -->
</Service>
~~~

Đoạn này chỉ minh họa vị trí Executor và Connector, **không phải** `Service` đầy đủ; không tạo trùng Service khi sửa cấu hình hiện có. Nếu có nhiều Connectors tham chiếu `sharedWorkers`, chúng cạnh tranh cùng thread capacity. Khi đó một Connector bận có thể ảnh hưởng Connector khác.

### 8.4. Dấu hiệu thread saturation

- `currentThreadsBusy` sát `currentThreadCount` và gần effective `maxThreads` lâu dài.
- Executor task queue/queued requests tăng nếu implementation expose metrics.
- Proxy có thể thấy `502/503/504`, reset hoặc upstream timeout tùy tầng.
- Request latency p95/p99 tăng mạnh dù không có dấu hiệu CPU saturating.
- Thread dumps cho thấy nhiều worker giữ connection/lock hoặc chờ downstream.

**Nếu busy/max gần 100% không đủ kết luận nghẽn thread pool là root cause.** Quan sát thread đang làm gì và từ lúc nào; nếu 190/200 workers cùng chờ JDBC pool size 20, thủ phạm có thể ở DB/pool.

### 8.5. HTTP/2 và async Servlet

Một HTTP/2 connection có nhiều streams; `maxConnections` không giới hạn số active streams theo cách `maxThreads` giới hạn workers. Tomcat có `Http2Protocol` với các tham số stream concurrency/execution riêng theo version; nếu dùng HTTP/2 cần theo dõi streams và worker pool cùng nhau.

Servlet 3.1 non-blocking I/O hoặc `AsyncContext` cho phép một số request giải phóng worker trong lúc đợi, nhưng chỉ khi ứng dụng/libraries thực sự non-blocking. Nếu code async gọi một thư viện JDBC đồng bộ trên cùng limited thread pool, blocking vẫn xảy ra; chỉ chuyển nơi chờ, **không xóa latency/downstream bottleneck**.

## 9. Nghẽn connection pool: DB và HTTP client

Trong Tomcat, “connection pool” thường ám chỉ JNDI JDBC DataSource hoặc pool do framework quản lý, nhưng còn có outgoing HTTP connection pool, Redis pool, messaging pool. Mỗi loại có **giới hạn và metric riêng**.

### 9.1. DBCP 2 qua JNDI

Ví dụ Resource trong Context:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.test:5432/orders"
        username="orders_app"
        password="LAB_ONLY_REPLACE_WITH_SECRET"
        maxTotal="24"
        minIdle="4"
        maxIdle="12"
        maxWaitMillis="3000"
        testOnBorrow="true"
        validationQuery="SELECT 1" />
</Context>
~~~

Đây là cấu hình **lab**; không dùng mật khẩu mẫu hoặc đưa secret thật vào repository. Trong production phải bảo vệ Context descriptor, secrets và JDBC TLS. `maxTotal` là số connections pool có thể quản lý cùng lúc (active và idle), **không** phải số HTTP requests.

### 9.2. Các tên tham số không thể trộn giữa pools

| Pool | Giới hạn connections | Borrow timeout |
|---|---|---|
| Tomcat DBCP 2 | `maxTotal` | `maxWaitMillis` |
| Tomcat JDBC Pool | `maxActive` | `maxWait` |
| HikariCP | `maximumPoolSize` | `connectionTimeout` (mili giây) |

Với Tomcat JDBC Pool, `maxWait` là thời gian chờ mượn connection; với HikariCP, `connectionTimeout` không phải Connector `connectionTimeout`. Các implementation có giá trị mặc định, validation, eviction và metrics khác nhau. **Đọc đúng factory/implementation đang chạy**, không áp tên thuộc tính của một pool cho pool khác.

### 9.3. Dấu hiệu pool exhaustion

- Pool active connections sát `maxTotal` hoặc `maxActive`.
- Idle connections gần 0 trong lúc có nhu cầu.
- Pending/waiting borrowers tăng; `getConnection()` mất nhiều thời gian.
- Borrow timeout/SQLException tăng.
- Thread dumps có nhiều workers bị park/chờ bên trong pool implementation.
- CPU Tomcat có thể vẫn thấp; DB có thể nhanh, chậm hoặc đã đạt connection/session limit.

### 9.4. Pool full không tự có nghĩa pool quá nhỏ

Ba trường hợp khác nhau:

| Kịch bản | Quan sát | Hướng xử lý |
|---|---|---|
| Pool quá nhỏ so với DB capacity và workload | Borrow wait cao, DB còn headroom, transactions ngắn | Cân nhắc tăng pool có kiểm chứng |
| Connection leak | Active connections không giảm sau khi traffic dừng | Sửa `close()`, cleanup async/error paths |
| Slow queries / locks | Active connections giữ lâu, DB wait/query time cao | Tối ưu SQL, indexes, locks và transaction duration |

Tăng `maxTotal` trong hai trường hợp sau có thể làm tình hình tệ hơn. Pool full cũng có thể do DB connection creation thất bại (authentication, network) khiến pool không nạp đủ connections dù các threads cần.

### 9.5. Connection lifetime và logic ứng dụng

Đúng:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps =
         connection.prepareStatement("SELECT status FROM orders WHERE id = ?")) {
    ps.setLong(1, orderId);
    try (ResultSet rs = ps.executeQuery()) {
        // Xử lý kết quả; connection sẽ được trả lại sau khối try.
    }
}
~~~

Sai về quản lý resource:

~~~java
Connection connection = dataSource.getConnection();
// Nếu exception xảy ra trước khi close, connection bị giữ.
performBusinessWork(connection);
// Không có finally/try-with-resources.
~~~

Với pool, `Connection.close()` thường **trả logical connection về pool**, không nhất thiết đóng physical TCP connection. Không chia sẻ một `Connection` làm field của Servlet nhiều threads, hoặc giữ connection suốt thời gian chờ API/network khác nếu transaction không yêu cầu.

### 9.6. Borrow wait khác query time

Một request có thể có:

~~~text
HTTP request enters Servlet
  -> wait 1500 ms in dataSource.getConnection()
  -> execute SQL 20 ms
  -> map result 3 ms
  -> respond
~~~

Đó là pool acquire bottleneck. Nếu ngược lại:

~~~text
getConnection() completes in 2 ms
  -> SQL execution blocks for 1500 ms
  -> respond
~~~

đó là **downstream DB/SQL latency**, dù hậu quả cuối cùng vẫn có thể là pool connections bị chiếm lâu và các request sau phải chờ.

### 9.7. HTTP client connection pool

Một ứng dụng gọi nhiều outbound HTTP services có thể cạn connections của HTTP client dù JDBC pool còn trống. Kiểm tra metrics như leased/available/pending connections, total/max per route, pending acquire time và response read time theo **đúng HTTP library** đang dùng (Apache HttpClient, Reactor Netty, OkHttp, JDK HttpClient, v.v.).

Không dùng JDBC pool metrics để kết luận về outbound HTTP. Tên `connectionTimeout` trong các thư viện cũng khác nhau: có thể là connect-to-host timeout, acquire timeout hoặc timeout đọc response.

## 10. Bộ metrics tối thiểu để phân biệt nghẽn

Khi hệ thống chậm, tối thiểu cần thấy **cùng một time window** của bốn nhóm metrics. Nếu dashboard Tomcat đo 1 phút còn database đo 15 phút, hoặc timestamps lệch timezone, dễ suy quan hệ nhân quả sai.

| Tầng | Metrics cốt lõi | Nguyên nhân cần xác minh |
|---|---|---|
| Client/LB | RPS, status, p50/p95/p99 latency, upstream connect/read time, retry | Độ trễ xảy ra trước/sau Tomcat |
| Tomcat Connector/Executor | Busy/current threads, effective max, connections, requestCount/errorCount/processingTime | Nghẽn dispatch, worker, socket |
| JVM/process | Process CPU, thread CPU, CPU throttling, GC pauses, allocation rate | CPU work, memory pressure, GC |
| JDBC pool | Active, idle, max, borrow wait, pending borrowers, borrow timeouts | Pool size, leaks, slow transactions |
| Database | Active sessions, queries/sec, SQL p95/p99, lock waits, CPU, disk latency | DB là nguồn chậm đầu tiên hay không |
| Outgoing HTTP pool | Leased/idle/pending, connection acquisition wait, remote latency | Chờ remote pool hay remote service |
| OS/storage/network | CPU run queue, disk latency, IOPS, network RTT/loss/retransmits | Vấn đề hạ tầng bên dưới |

**Ưu tiên tỷ lệ và số tuyệt đối cùng nhau**: `busyThreads=180` chỉ có nghĩa sát trần nếu effective `maxThreads` khoảng `200`; nếu max là 1000 thì vẫn còn headroom. Tương tự `activeConnections=20` chỉ là saturation nếu pool max khoảng 20 và có waiters.

### 10.1. JMX của Tomcat

Tomcat có nhiều MBeans qua JMX. Với cấu hình HTTP NIO thông thường, bạn có thể thấy các object names tương tự:

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
~~~

Các thuộc tính thường liên quan:

| JMX MBean / attribute | Cách đọc |
|---|---|
| ThreadPool `currentThreadCount` | Số threads trong pool được báo cáo |
| ThreadPool `currentThreadsBusy` | Số workers đang bận theo implementation |
| ThreadPool `connectionCount` | Số connections ở Connector khi có attribute này |
| ThreadPool `maxThreads` | Giá trị thread cap (cần lưu ý Executor nếu dùng) |
| GlobalRequestProcessor `requestCount` | Counter request đã xử lý |
| GlobalRequestProcessor `errorCount` | Counter lỗi theo semantics Tomcat |
| GlobalRequestProcessor `processingTime` | Tổng thời gian xử lý requests theo bộ đo |
| GlobalRequestProcessor `maxTime` | Thời gian xử lý lớn nhất được quan sát |

Tên MBean, attribute, cách tính và việc chúng xuất hiện khác theo phiên bản Tomcat, protocol, shared Executor và configuration. Không assume có thể truy vấn `queueSize` hoặc `connectionCount` ở mọi môi trường. **Liệt kê MBeans thực tế và kiểm tra documentation/version**, sau đó xác nhận metric nào được exporter publish.

### 10.2. Tính requests/s từ counter

Giả sử `requestCount` tăng từ `120000` lên `126000` trong 60 giây, throughput xấp xỉ `100 requests/s`. Đừng lấy `requestCount=126000` và hiển thị “126000 requests/s”.

Với Prometheus/Micrometer, dùng rate/increase function phù hợp loại counter. Khi Tomcat restart counter reset, exporter/query engine phải xử lý reset; nếu không có thể xuất hiện spikes giả.

### 10.3. p99 không thể suy từ mean

Giả sử 99% requests phản hồi rất nhanh nhưng 1% chờ pool 5 giây. Average có thể vẫn “đẹp” trong khi người dùng bị timeout. Cần đo histogram hoặc latency distribution và tính p95/p99 từ dữ liệu thích hợp. Một phép lấy trung bình của p99 từng node không cho p99 toàn cluster chính xác.

Nếu dùng OpenTelemetry/Prometheus, lưu ý histogram buckets, sampling và label cardinality; route labels nên là **template**, không phải raw URL chứa IDs.

### 10.4. Một bảng phân tích đồng thời

| Quan sát | CPU | Busy workers | JDBC active/max | JDBC wait | DB query latency | Giả thuyết mạnh |
|---|---|---|---|---|---|---|
| A | Cao/quota full | Cao | Thấp | Thấp | Thấp | CPU bottleneck |
| B | Thấp | Cao | Full | Cao | Bình thường | JDBC pool bottleneck hoặc leak |
| C | Thấp | Cao | Full | Cao | Rất cao | DB/SQL chậm kéo theo pool/thread |
| D | Thấp | Cao | Thấp | Thấp | Thấp | Chờ I/O khác, locks hoặc HTTP client pool |
| E | Thấp | Thấp | Thấp | Thấp | Bình thường | Chậm ở proxy/network/queue trước Tomcat |

Bảng là gợi ý để **hình thành giả thuyết**, không phải classifier tuyệt đối. Ví dụ CPU cao + JDBC pool full vẫn có thể xảy ra khi DB query chậm và ứng dụng liên tục retry/serialize; cần thêm timeline/trace.

## 11. Thread dump: nhìn wait state và call stack cùng lúc

Thread dump cho biết stacks và trạng thái JVM threads ở một thời điểm. Đây là công cụ quan trọng để phân biệt **nhiều workers đang chạy CPU**, **đang chờ JDBC pool**, **đang chờ socket read** hay **kẹt lock**.

### 11.1. Thu thread dumps

Trên JDK hỗ trợ:

~~~bash
# In toàn bộ Java thread stacks từ process đang chạy
jcmd <PID> Thread.print

# Tùy JDK, jstack cũng cung cấp snapshot threads
jstack <PID>
~~~

Chỉ thực hiện khi có quyền và quy trình cho phép. Dumps có thể chứa class names, SQL statements, paths và dữ liệu nội bộ; lưu trong vị trí hạn chế truy cập. Đừng paste toàn bộ production thread dump vào ticket công khai hoặc hệ thống AI bên ngoài nếu chưa được phê duyệt.

### 11.2. Thu nhiều snapshots để nhìn chuyển động

Một snapshot chỉ nói một thread đang ở đâu đúng lúc chụp, không biết nó ở đó 1 ms hay 20 giây. Nếu có thể, thu vài snapshots cách nhau một khoảng phù hợp và đối chiếu với:

- Request/trace IDs nếu có công cụ gắn tương quan.
- Per-thread CPU deltas.
- Pool active/wait queue và DB query metrics.
- JVM GC pause và OS CPU throttling.

Thread chờ cố định cùng một `Future.get()`/`Object.wait()` nhiều lần khác thread thay đổi stack liên tục do request bình thường. Tuy nhiên, một thread pool worker chờ queue khi không có việc là trạng thái **bình thường**, không phải lỗi.

### 11.3. Java Thread.State và diễn giải

| Trạng thái | Ý nghĩa chung | Không nên kết luận ngay |
|---|---|---|
| `RUNNABLE` | Đang runnable ở cấp Java VM, có thể chạy hoặc đang trong native code | Không chắc đang tiêu CPU |
| `BLOCKED` | Chờ vào monitor `synchronized` | Không phải mọi I/O wait |
| `WAITING` | Chờ vô thời hạn theo JVM primitive/park | Không luôn là deadlock |
| `TIMED_WAITING` | Chờ có timeout như sleep/park | Không luôn là inefficiency |
| `NEW` | Thread chưa chạy | Thường không liên quan saturation |
| `TERMINATED` | Thread đã kết thúc | Không có nghĩa request trước đó thành công |

Ví dụ **worker bình thường rảnh** có thể xuất hiện ở `ThreadPoolExecutor.getTask()`, park/wait trong queue. Nếu tất cả workers được báo WAITING nhưng queue rỗng và latency bình thường, không có saturation.

### 11.4. Stack minh họa: chờ connection pool

~~~text
"http-nio-8080-exec-43" TIMED_WAITING
  at jdk.internal.misc.Unsafe.park(...)
  at java.util.concurrent.locks.LockSupport.parkNanos(...)
  at ...commons.pool2...borrowObject(...)
  at ...BasicDataSource.getConnection(...)
  at com.example.orders.OrderRepository.find(...)
  at com.example.orders.OrderServlet.doGet(...)
~~~

Đây là stack **minh họa đã giản lược**, không phải tên đầy đủ hay trạng thái được bảo đảm ở mọi DBCP/JDK. Nó gợi ý worker đang đợi pool **cấp connection**, chưa chắc đang chờ database execute SQL.

### 11.5. Stack minh họa: đang đọc từ JDBC socket

~~~text
"http-nio-8080-exec-57" RUNNABLE
  at sun.nio.ch.SocketDispatcher.read0(Native Method)
  at ...SocketInputStream.read(...)
  at org.postgresql.core.PGStream.receiveChar(...)
  at org.postgresql.core.v3.QueryExecutorImpl.processResults(...)
  at com.example.orders.OrderRepository.search(...)
~~~

Thread có thể được JVM đánh `RUNNABLE` trong native socket read, nhưng CPU time thực tế thấp. Cần đối chiếu DB slow queries, lock waits và network RTT trước khi gọi đây là Java CPU bottleneck.

### 11.6. Stack minh họa: lock contention

~~~text
"http-nio-8080-exec-61" BLOCKED (on object monitor)
  at com.example.orders.InMemoryLedger.update(...)
  - waiting to lock <0x...>
~~~

Nhiều workers `BLOCKED` trên một monitor có thể tạo saturation dù CPU process thấp. Cần tìm thread giữ monitor, hiểu critical section, external calls bên trong lock và mức tranh chấp; đừng chỉ tăng thread pool. Một profiler/wait contention event có thể phù hợp hơn việc nhìn một dump.

### 11.7. CPU hot worker

~~~text
"http-nio-8080-exec-9" RUNNABLE
  at com.example.pricing.PriceCalculator.evaluate(...)
  at com.example.pricing.PriceCalculator.evaluate(...)
  at com.example.orders.OrderService.quote(...)
~~~

Nếu thread này có CPU time tăng nhanh và JFR cho thấy cùng hot method chiếm nhiều samples, bạn có bằng chứng về CPU-bound code (có thể có thuật toán đệ quy tốn CPU). Nếu chỉ xuất hiện một lần trong dump, chưa đủ kết luận.

## 12. Phân biệt bốn triệu chứng qua timeline

Để tìm **nguyên nhân đầu tiên**, cần so thứ tự xuất hiện:

~~~mermaid
sequenceDiagram
    participant DB as Database
    participant JP as JDBC pool
    participant TP as Tomcat worker pool
    participant LB as Load balancer
    Note over DB: Lock waits and query latency increase
    DB-->>JP: Physical connections held longer
    Note over JP: Active=max; borrow waiting grows
    JP-->>TP: getConnection blocked
    Note over TP: Busy workers approach max
    TP-->>LB: Request processing latency increases
    Note over LB: 504 and retry spikes
~~~

Nếu DB query latency tăng **trước** pool wait rồi worker saturation, DB/SQL là nghi phạm gốc. Nếu ngược lại Tomcat CPU quota bị throttle, requests chạy chậm rồi DB transaction duration tăng, CPU có thể là nguồn ban đầu.

### 12.1. Dấu hiệu nhân quả và phản ứng dây chuyền

| Thứ tự | Điều quan sát | Giả thuyết |
|---|---|---|
| (1) | CPU throttling tăng | CPU quota bị chạm |
| (2) | Worker occupancy tăng | Mỗi request bị kéo dài |
| (3) | JDBC active tăng | Transaction giữ connection lâu hơn |
| (4) | Pool borrow wait tăng | Request mới xếp hàng |
| (5) | Proxy timeouts tăng | Hệ quả đến người dùng |

Trong chuỗi này, JDBC pool đầy **có thể là hậu quả của CPU nghẽn**, không nhất thiết là nguyên nhân. Trường hợp khác: slow DB query có thể là bước (1). Cần timeline đo cùng độ phân giải và request traces để suy đúng.

### 12.2. Vì sao cần đo CPU time và wall-clock time

Giả sử một request mất `1200 ms` wall time:

~~~text
CPU executing business code:   30 ms
Wait for JDBC pool:           800 ms
SQL execution:               300 ms
Other waits/overhead:         70 ms
Total wall time:             1200 ms
~~~

Tăng CPU cores sẽ ít giúp nếu pool wait 800 ms. Ngược lại, một request mất 800 ms CPU trên container quota 1 core và không gọi downstream thì tăng JDBC connections cũng không giúp.

Với asynchronous/parallel processing, tổng CPU time của nhiều threads có thể vượt wall-clock request time; phép cộng trên chỉ minh họa trường hợp sequential, không phải công thức chung của mọi pipeline.

## 13. Tomcat maxThreads, maxConnections, acceptCount và backpressure

Các tham số này được nhắc đến cùng nhau nhưng **cấp phát/giới hạn tài nguyên khác nhau**:

~~~mermaid
flowchart TD
    C[Incoming TCP connections] --> AC[OS accept backlog and Tomcat Endpoint]
    AC --> MC{maxConnections capacity}
    MC -->|accepted| H[HTTP parser / connection handling]
    MC -->|limit reached| Q[Connection acceptance waits/refusals]
    H --> TH{Worker available}
    TH -->|yes| APP[Servlet work]
    TH -->|no| TQ[Executor queue / dispatch delay]
    APP --> JP{JDBC connection available}
    JP -->|yes| DB[(Database)]
    JP -->|no| PW[Pool borrow wait]
~~~

Sơ đồ khái quát, không biểu diễn chi tiết native socket backlog, epoll/selectors hay internal queues của từng phiên bản.

### 13.1. maxConnections

`maxConnections` thường giới hạn số connections Tomcat nhận và xử lý đồng thời qua Connector, với chi tiết khác nhau theo connector implementation. Đối với HTTP/2, một connection có thể mang nhiều streams nên **connection count không bằng active request count**.

Nếu connection count sát trần nhưng busy workers thấp, cần điều tra keep-alive, idle connections, WebSocket/long-lived sessions, slow clients hoặc số connections từ proxy. Tăng workers không tự giải quyết thiếu connection slots.

### 13.2. acceptCount

`acceptCount` liên quan backlog của connection requests khi Tomcat không thể chấp nhận thêm connections theo trạng thái hiện tại. Hành vi thực tế chịu ảnh hưởng OS listen backlog, kernel limits và Connector Endpoint. Nó **không** phải một HTTP request queue với timeout, FIFO và cách phân phối xác định cho mọi traffic.

Khi có connection refusals hoặc long SYN/accept queues, cần đo TCP metrics, load balancer connect timeouts và backend listener. Không cứ thấy p99 cao là tăng `acceptCount`.

### 13.3. maxThreads

`maxThreads` giới hạn số request processing threads khi Connector dùng thread pool nội bộ; nếu có shared Executor, tham số có hiệu lực cần kiểm tra ở Executor. Tăng workers:

- Có thể tăng concurrency **nếu các requests chủ yếu chờ I/O và downstream còn capacity**.
- Có thể làm giảm throughput nếu CPU-bound vì thêm context switching.
- Có thể làm nặng thêm DB pool/DB locks nếu cho nhiều transactions chạy/đợi hơn.
- Có thể tăng memory do stacks và request state.

Do đó, không điều chỉnh thread limit tách rời CPU quota, pool sizing, request latency và downstream saturation.

### 13.4. Queueing và load shedding

Một queue quá lớn có thể giấu vấn đề bằng cách giữ nhiều request rồi timeout sau đó. Mô hình tốt thường có **bounded queues, backpressure, concurrency limits và timeout budgets** theo khả năng downstream, thay vì nhận không giới hạn mọi requests.

Tùy mô hình triển khai, có thể dùng:

- Reverse proxy/ingress giới hạn concurrency và rate.
- Bounded application executors và queue size.
- Circuit breaker cho downstream hỏng.
- HTTP `429 Too Many Requests` hoặc `503 Service Unavailable` khi phù hợp với hợp đồng API.
- Timeout và retry budgets có giới hạn.

Các status code không tự xác định được error origin; proxy và ứng dụng có thể cùng trả 503. Cần correlation ID và metrics để xác định tầng nào từ chối request.

## 14. Timeout: cùng một từ nhưng nhiều tầng khác nhau

Một ứng dụng có thể có hàng chục timeouts: TCP connect, TLS handshake, HTTP read, Servlet async, chờ borrow connection, JDBC statement, transaction, database idle session và proxy response timeout. **Đổi timeout ở sai tầng không làm request chạy nhanh hơn**; chỉ khiến lỗi xuất hiện sớm hoặc muộn.

| Timeout | Thành phần | Nó thường giới hạn gì? |
|---|---|---|
| Proxy upstream connect timeout | Reverse proxy | Đợi thiết lập kết nối tới Tomcat |
| Proxy read/response timeout | Reverse proxy | Đợi một phần/toàn response theo semantics proxy |
| Connector `connectionTimeout` | Tomcat Connector | Network read/connection timeout theo protocol/version |
| Servlet async timeout | `AsyncContext`/web framework | Thời gian chờ xử lý async theo hợp đồng |
| JDBC pool `maxWaitMillis` | Tomcat DBCP 2 | Chờ mượn một connection từ pool |
| Tomcat JDBC Pool `maxWait` | Tomcat JDBC Pool | Chờ mượn connection |
| HikariCP `connectionTimeout` | HikariCP | Chờ lấy connection từ Hikari pool |
| JDBC driver connect timeout | JDBC driver | Thiết lập physical DB connection |
| JDBC driver socket/read timeout | JDBC driver | Chờ hoạt động socket tới DB |
| JDBC `Statement.setQueryTimeout()` | Driver | Thời gian query/statement theo giây, tùy driver |
| DB statement/lock timeout | Database | Cắt truy vấn/lock wait theo chính sách DB |
| App transaction timeout | Framework/transaction manager | Tổng transaction theo hợp đồng |

Timeout là **giới hạn**, không phải tuning để cải thiện service time. Nếu query cần 900 ms mà proxy chỉ chờ 100 ms, người dùng gặp timeout dù DB hoạt động đúng theo tải; tăng proxy timeout có thể cần thiết cho nghiệp vụ nhưng không thay query speed hoặc concurrency budget.

### 14.1. Timeout ngân sách end-to-end

Một request có SLO p99 `1.5 giây` có thể phải đi qua:

~~~text
Proxy connect to Tomcat
 -> Tomcat worker acquire/dispatch
 -> JDBC pool acquire
 -> SQL query
 -> remote HTTP call
 -> serialize and send response
~~~

Nếu mỗi tầng tự có timeout 5 giây và có retries, request có thể tồn tại lâu hơn mục tiêu latency rất nhiều. Thiết kế deadline/budget tổng và per-stage phù hợp; khi deadline gần hết, dừng việc không cần thiết và tránh retry vô hạn.

### 14.2. Cancel và timeout không giống close

Khi client mất kết nối hoặc proxy timeout, Servlet code có thể vẫn đang thực thi SQL hoặc HTTP call. Một timeout ở tầng proxy **không bảo đảm** statement/transaction tự hủy. Cần cấu hình cancellation/timeout tại downstream, cleanup trong `finally` và thiết kế idempotency để không gây duplicate writes khi retry.

`Statement.setQueryTimeout()` tùy driver/database mà có thể dùng cancel request, socket timeout hoặc phương pháp khác; không giả định statement bị kill đúng mili giây trên mọi hệ.

### 14.3. Phân biệt pool acquisition timeout với connect timeout

Ví dụ:

~~~text
Timeout waiting for idle object
~~~

thường gợi ý **borrow wait** trong pool. Trong khi:

~~~text
Connection refused
Connection timed out
Too many connections
~~~

có thể gợi ý physical DB connection/network/DB limits. Cần đọc nested exception/SQLState và logs thay vì áp một giải pháp chung “tăng timeout”.

## 15. Garbage collection và memory pressure: nguồn nghẽn phụ

Bài học tập trung vào CPU, I/O và pools, nhưng **GC hoặc memory pressure** có thể là nguyên nhân khiến cả CPU và request latency xấu đi.

### 15.1. GC pause và throughput

Khi JVM thực hiện một số giai đoạn stop-the-world GC, application threads có thể tạm dừng. Một request đang chờ DB sẽ không được xử lý tiếp dù database đã trả response. Nếu GC pauses dài/tần suất cao, request p99 và queue có thể tăng.

Theo dõi:

- GC pause duration và frequency.
- Allocation rate, old-gen occupancy, heap after GC.
- Process CPU dùng cho GC/JIT/application.
- Heap sizing so với container memory limit.
- OutOfMemoryError hoặc process bị OOM killer.

Đừng tăng `-Xmx` khi chưa biết process có bị memory pressure hay không; heap quá lớn với container memory limit không đủ headroom có thể gây OOM kill. Java process còn dùng off-heap/direct buffers, thread stacks, metaspace và native allocations.

### 15.2. Cấu hình GC logging (minh họa)

Với JDK hỗ trợ Unified Logging:

~~~text
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Đây là ví dụ option JVM cần được áp dụng qua cơ chế startup/cấu hình được phê duyệt và đảm bảo directory có quyền ghi. Cú pháp/khả năng tương thích khác giữa JDK 8 và JDK hiện đại. Ghi GC log có volume/IO overhead; không bật mọi tag TRACE khi chỉ cần theo dõi pause.

### 15.3. Heap dump và dữ liệu nhạy cảm

Heap dump có thể chứa passwords, tokens, session data, HTTP request bodies và objects nghiệp vụ. Chỉ thu khi được phép và trong kho lưu trữ hạn chế quyền. Trong nhiều tình huống performance, có thể bắt đầu từ **GC metrics/JFR allocation profiling** trước khi cần heap dump.

## 16. Lock contention và thread starvation không do CPU/I/O thuần túy

Một worker có thể chờ monitor/lock, semaphore, synchronized block hoặc CompletableFuture. Đây là một dạng **synchronization contention**, không hẳn là CPU-bound hay network I/O-bound. Tuy nhiên hậu quả thường là `currentThreadsBusy` tăng và requests xếp hàng.

Ví dụ không tốt:

~~~java
public class OrderCache {
    private final Object lock = new Object();

    public String readAndRefresh() {
        synchronized (lock) {
            // Sai nếu phương thức gọi network/database chậm dưới lock.
            return fetchFromRemoteService();
        }
    }

    private String fetchFromRemoteService() {
        throw new UnsupportedOperationException("Example only");
    }
}
~~~

Đoạn code minh họa anti-pattern, **không** chạy như ứng dụng hoàn chỉnh. Một request giữ lock trong lúc chờ remote API có thể khiến hàng chục threads khác `BLOCKED`, dù CPU và JDBC pool đều còn rảnh.

### 16.1. Phân biệt ba loại thời gian chờ

| Chờ cái gì? | Stack/metric thường thấy | Hướng xử lý |
|---|---|---|
| Pool capacity | `getConnection()`, `borrowObject()`, pending waiters | Leak, max pool, query duration |
| Remote I/O | Socket read, HTTP client response, SQL execution | Network, downstream, timeout |
| Lock/condition | `synchronized`, `ReentrantLock`, `Future.get()` | Critical section, producer/consumer, deadlock |

JFR có monitor enter/thread park events hữu ích, còn thread dumps cho biết nhiều threads đang đợi cùng object/lock. **Tăng maxThreads** có thể làm số thread chờ lock nhiều hơn, không tăng tốc critical section.

### 16.2. Deadlock khác starvation

**Deadlock:** nhiều threads hoặc resources chờ lẫn nhau, không thể tiếp tục nếu không có can thiệp. `jcmd Thread.print`/deadlock detection có thể giúp với một số kiểu Java monitor/ownable synchronizer.

**Starvation:** task không được cấp thread/resource đủ lâu vì pool/budget bị chiếm hoặc ưu tiên công việc lệch. Không nhất thiết có cycle deadlock. Một async task bị submit vào chính fixed-size Executor mà worker hiện tại đang chờ kết quả của task ấy có thể tạo thread starvation deadlock.

### 16.3. Khi mọi worker chờ một HTTP API

Đừng mở rộng Tomcat thread pool vô hạn nếu remote API có concurrency limit nhỏ. Giới hạn số outbound calls, dùng bulkhead/semaphore, timeouts, circuit breaker, bounded queue và asynchronous design đúng cách. Nếu ứng dụng có lựa chọn degradation, hãy trả response được thiết kế trước thay vì treo tới proxy timeout.

## 17. CPU, I/O, thread và connection pool: cây quyết định

~~~mermaid
flowchart TD
    S[Latency or errors increase] --> Q{Is traffic reaching Tomcat?}
    Q -->|No| P[Inspect LB, TCP, TLS, Connector acceptance]
    Q -->|Yes| C{Process CPU saturates quota?}
    C -->|Yes| CP[Profile CPU, GC and throttling]
    C -->|No| T{Tomcat workers busy near effective max?}
    T -->|No| O[Inspect proxy waits, downstream async work, locks and network]
    T -->|Yes| J{JDBC or outbound pool borrow waits?}
    J -->|Yes| D{Slow query or connection held long?}
    D -->|Yes| DB[Investigate DB/remote latency and leaks]
    D -->|No| POOL[Validate pool size against downstream capacity]
    J -->|No| W[Thread dumps, locks, socket I/O and request traces]
~~~

Cây quyết định rút gọn giúp chọn hướng thu thập, **không thay thế việc kiểm tra các trường hợp đồng thời**. CPU có thể cao *và* JDBC pool đang cạn; một issue có thể xuất hiện đầu tiên và issue còn lại là hậu quả.

### 17.1. Nguyên tắc xác nhận giả thuyết

Giả thuyết tốt có ba thành phần:

1. **Quan sát có thể đo:** “90% workers đang chờ pool borrow, p99 acquire time tăng.”
2. **Giải thích cơ chế:** “20 JDBC connections bị giữ bởi SQL lock, khiến workers không mượn được.”
3. **Phép kiểm chứng an toàn:** “DB lock wait metrics tăng trước pool wait; sau khi xử lý lock ở staging, acquire time giảm.”

Tránh tuyên bố không thể kiểm chứng như “Tomcat chậm vì máy yếu” hoặc “pool cần lớn hơn” nếu không có dữ liệu.

### 17.2. Bảng quan sát - bằng chứng bổ sung - hành động

| Hiện tượng | Cần thu thêm | Không nên làm ngay |
|---|---|---|
| CPU 100% của container | Throttling, thread CPU, JFR, GC | Tăng maxThreads |
| Busy workers gần max | Thread dumps, pool wait, downstream traces | Tăng maxThreads trước khi xem wait |
| JDBC active/max=100% | Borrow wait, transactions, DB sessions, leaks | Tăng maxTotal vô điều kiện |
| DB query p99 cao | Slow query, lock wait, index/query plan | Chỉ tăng Tomcat timeout |
| Socket read wait cao | Network RTT/loss, downstream server status | Khẳng định CPU yếu vì RUNNABLE |
| 504 ở proxy | Response origin, upstream timings, application work | Chỉ tăng proxy timeout |
| RPS thấp, latency cao | Load profile, LB routing, saturation/queue | Kết luận service không có tải |
| GC pauses cao | Allocation rate, heap/GC events, memory limit | Tăng heap không đo |
| Connection count cao, workers rảnh | Keep-alive, h2/WebSocket, idle sockets | Tăng threads/DB pool |
| High 5xx under retries | Retry counts, idempotency, downstream errors | Tăng số retry |

## 18. Một ví dụ thực tế: database chậm làm Tomcat tưởng như nghẽn threads

Giả sử một service có:

~~~text
Tomcat worker maxThreads = 200
JDBC DBCP2 maxTotal      = 20
Normal DB query duration = 30 ms
Traffic target           = 150 req/s
~~~

Khi một index bị thiếu hoặc một transaction giữ lock, query duration tăng lên khoảng `1 giây`. Các connections bị giữ lâu hơn, JDBC pool chạm `maxTotal=20`. Tomcat vẫn có nhiều threads, nhưng những request mới không lấy được connection nên dần dần `currentThreadsBusy` tiến tới 200.

Triệu chứng có thể:

~~~text
Tomcat CPU           = 25% of quota
Tomcat busy workers  = 198 / 200
JDBC active          = 20 / 20
JDBC idle            = 0
JDBC borrow wait p99 = 3000 ms
DB lock wait         = high
Proxy 504            = increasing
~~~

**Kết luận tạm thời:** không phải Java CPU-bound. Worker saturation là hậu quả của JDBC pool bị chiếm; pool bị chiếm vì SQL/DB lock. Phải xác minh bằng DB queries/locks và request traces.

**Không nên:** tăng Tomcat `maxThreads` lên 600 và `maxTotal` lên 120 ngay. Những thay đổi ấy có thể cho nhiều transactions đồng thời cạnh tranh lock/database hơn, tạo cascade.

**Nên:** xử lý lock/query ở database, giảm transaction duration, áp statement timeout/bounded borrow, tạm giới hạn concurrency nếu cần, kiểm tra retry budgets và chỉ điều chỉnh pool sau load testing có bằng chứng.

## 19. Ba tình huống tương tự nhưng cần cách sửa khác

### 19.1. Case A: tính toán CPU quá nặng

Trạng thái giả lập:

~~~text
Container CPU limit     = 2 CPUs
Container CPU usage     = approximately 2 CPUs
CPU throttling          = increasing
Tomcat busy workers     = 140/200
JDBC active/max         = 4/30
DB query p95            = stable
JFR top CPU method      = ReportSerializer.writeLargeJson
~~~

Vấn đề không nằm ở JDBC pool. Một request tạo báo cáo lớn cần nhiều CPU; giới hạn CPU làm tăng wall time và backlog. Hướng xử lý:

1. Profile serialization/allocation/GC và xác nhận CPU consumption per report.
2. Giới hạn kích thước report, pagination/streaming, batch/buffer phù hợp.
3. Caching precomputed results nếu dữ liệu cho phép.
4. Giới hạn concurrency của tác vụ CPU-bound nặng.
5. Tăng CPU quota/replicas sau khi đã có benchmark phù hợp; chú ý DB pressure sau scale.

Thêm workers quá nhiều có thể làm OS chạy nhiều threads tranh giành 2 CPUs mà throughput không tăng.

### 19.2. Case B: Tomcat workers đầy vì outbound HTTP

Trạng thái giả lập:

~~~text
CPU process                  = 20%
Tomcat busy workers          = 195/200
JDBC active/max              = 3/30
Outgoing HTTP pool leased    = 50/50
Outgoing HTTP pool pending   = 145
Remote API p99               = 2.5 s
~~~

Đây có thể là nghẽn **HTTP client connection pool** hoặc remote API bị chậm. Muốn biết yếu tố đầu tiên, đo acquire wait của HTTP pool và response time sau khi mượn được connection. Nếu remote API p99 tăng trước, tăng HTTP pool có thể chỉ làm remote quá tải.

Biện pháp gồm bounded concurrency, request deadline, timeout, circuit breaker, cache/degraded response và tối ưu upstream. Một Tomcat worker đang chờ HTTP client vẫn chiếm thread nếu code đồng bộ, dù CPU rảnh.

### 19.3. Case C: connection slots hết nhưng worker threads còn dư

Trạng thái giả lập:

~~~text
Tomcat connections          = near maxConnections
Tomcat busy worker threads  = 15/200
JDBC pool active            = 2/30
Many idle keep-alive or long-lived connections
New connections have high connect latency
~~~

Đây không phải một trường hợp trực tiếp của thread/DB pool exhaustion. Cần kiểm tra keep-alive, WebSocket, HTTP/2 streams, reverse proxy backend pooling và connection lifecycle. Tăng `maxThreads` sẽ không trực tiếp tăng `maxConnections` hoặc giảm idle sockets.

Nếu tăng `maxConnections`, phải đánh giá file descriptor limits, memory/socket buffers, CPU/network capacity, proxy/client timeouts và policy chống slow clients. Không tăng chỉ để “có thêm kết nối” khi lỗi gốc là connection leak.

### 19.4. Case D: một synchronized block làm nghẽn cả ứng dụng

~~~text
CPU process            = 35%
JDBC active            = 5/40
Tomcat busy workers    = 190/200
Thread dump            = many BLOCKED on one monitor
Owner thread           = waiting for remote API inside synchronized block
~~~

Tăng cả Tomcat/JDBC pool đều không sửa được lock contention. Cần giảm critical section, không gọi I/O chậm trong lock, xem xét immutable data/concurrent structures và đo lock contention sau thay đổi.

## 20. Đo riêng thời gian mượn connection và thời gian sử dụng

Đối với ứng dụng Java, việc thêm **timers theo giai đoạn** là một cách đơn giản để tránh nhầm pool acquire với SQL execution.

### 20.1. Ví dụ repository có timing ở hai giai đoạn

~~~java
package com.example.orders;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countOpenOrders() throws SQLException {
        long acquireStart = System.nanoTime();

        try (Connection connection = dataSource.getConnection()) {
            long acquireEnd = System.nanoTime();

            String sql = "SELECT COUNT(*) FROM orders WHERE status = ?";
            long sqlStart = System.nanoTime();

            try (PreparedStatement statement =
                         connection.prepareStatement(sql)) {
                statement.setString(1, "OPEN");
                statement.setQueryTimeout(2);

                try (ResultSet results = statement.executeQuery()) {
                    results.next();
                    long result = results.getLong(1);

                    long sqlEnd = System.nanoTime();
                    recordTiming("db.acquire.ms",
                            elapsedMs(acquireStart, acquireEnd));
                    recordTiming("db.query_and_fetch.ms",
                            elapsedMs(sqlStart, sqlEnd));
                    return result;
                }
            }
        }
    }

    private static long elapsedMs(long start, long end) {
        return TimeUnit.NANOSECONDS.toMillis(end - start);
    }

    private static void recordTiming(String name, long millis) {
        // Ví dụ minh họa: thay bằng MeterRegistry/metrics client.
        // Không log mỗi giá trị vào stdout trong production.
    }
}
~~~

Code trình bày rõ **mốc trước/sau getConnection()** và mốc trước/sau SQL + fetch. Nhưng vì việc ghi metrics nằm sau `executeQuery()` thành công, **những lỗi/timeout sẽ không được đo đầy đủ**. Production instrumentation phải dùng `finally` hoặc timer sample quanh từng giai đoạn và ghi outcome/error label an toàn; không để telemetry tạo thêm exception hoặc kéo dài transaction.

Một phiên bản tối ưu cần:

- Theo dõi acquire success/failure/timeouts riêng.
- Đo duration ngay cả khi `getConnection()` hoặc SQL ném exception.
- Không dùng SQL parameters hay user IDs làm metric labels.
- Dùng histogram/timer có ngưỡng phù hợp SLO.
- Đóng connection trong mọi code paths.

### 20.2. Vì sao không dùng `System.currentTimeMillis()`?

Để đo **elapsed duration**, `System.nanoTime()` là đồng hồ monotonic phù hợp; wall clock `currentTimeMillis()` có thể bị điều chỉnh bởi NTP hoặc clock changes. Sau khi đo, có thể quy đổi sang milliseconds cho metrics.

Không đưa `nanoTime()` thô vào distributed trace để so sánh giữa các máy vì giá trị mốc của mỗi process không được dùng làm timestamp cross-host.

### 20.3. Một thiết kế metrics có cardinality thấp

~~~text
db_pool_acquire_duration_seconds{pool="orders-read"} histogram
db_query_duration_seconds{statement="orders.count_open"} histogram
http_server_request_duration_seconds{route="orders.list",method="GET"} histogram
tomcat_executor_busy_threads{connector="http-nio-8080"} gauge
~~~

Đây là **tên metric minh họa**, không phải API cố định mà Tomcat luôn expose. Các labels như `route`, `statement` và `pool` nên lấy từ danh sách hữu hạn do ứng dụng cấu hình. Không đặt raw URL, SQL statement chứa parameters, email, request ID hoặc `JSESSIONID` vào metric labels vì gây dữ liệu nhạy cảm và bùng nổ time-series cardinality.

### 20.4. Dùng tracing khi cần diễn giải một request

Một trace có thể mô tả:

~~~text
HTTP GET /orders/{id}      1200 ms
 ├── auth and routing        15 ms
 ├── DataSource acquire     850 ms
 ├── SQL SELECT             250 ms
 └── response serialize     85 ms
~~~

Các thời gian trên là giả lập; trong trường hợp tuần tự, chúng có thể cộng gần end-to-end span. Nếu spans lồng nhau hoặc chạy song song, **không cộng tất cả span durations** như tổng latency. Tracing cũng phải tránh raw URL, Authorization headers, SQL parameters, exception messages chứa credentials.

## 21. Điều chỉnh tài nguyên theo thứ tự hợp lý

Tuning nên được coi là **một phép thử giả thuyết**, không phải một loạt tham số “tăng cho nhanh”.

### 21.1. Khi xác nhận CPU-bound

Thứ tự gợi ý:

1. Xem CPU quota/core utilization, GC và JFR hot methods.
2. Giảm công việc CPU không cần thiết: thuật toán, JSON payload size, nén/trùng lặp parse, logging.
3. Tăng caching hoặc precomputation khi consistency/privacy cho phép.
4. Giới hạn concurrency của job CPU-heavy.
5. Tăng CPU capacity/replicas nếu workload đã được tối ưu hợp lý và downstream còn headroom.
6. Load test xác nhận throughput tăng, p99 và error rate giảm, không tạo nghẽn DB mới.

### 21.2. Khi xác nhận I/O-bound

1. Tách giai đoạn disk, DB, network, downstream API.
2. Điều tra endpoint/query cụ thể và upstream health.
3. Giảm số round trips, batching/pagination, payload size, query latency/lock.
4. Thêm timeout và bounded concurrency phù hợp.
5. Xem cơ chế async/non-blocking cho những tác vụ I/O thích hợp, nhưng không coi nó là thay thế capacity downstream.
6. Đo lại tail latency và số connections/requests in-flight.

### 21.3. Khi xác nhận thread pool bottleneck

1. Xác định Connector có dùng shared Executor không; đo effective pool size.
2. Xem busy workers, queueing, CPU quota và thread dumps.
3. Xử lý nguyên nhân giữ threads lâu: DB/HTTP waits, synchronized lock, blocking file writes, CPU hotspots.
4. Xem xét `maxThreads`/Executor queue/bulkhead khi downstream và CPU còn capacity.
5. Tránh thread count lớn không kiểm soát; đo thread stack memory/context switching và throughput.
6. So sánh error rate và p99 theo cùng workload.

### 21.4. Khi xác nhận connection pool bottleneck

1. Đo active/idle/waiters/borrow timeouts của **đúng pool**.
2. Phân biệt leak, SQL chậm, remote connection creation failure và pool max quá thấp.
3. Sửa code resource cleanup và transaction duration trước khi mở pool.
4. Kiểm tra database/session limits, số Tomcat nodes và các pools khác đang kết nối.
5. Chọn cap/pending queue/borrow timeout theo DB capacity; dùng backpressure thay vì mở vô hạn.
6. Nếu tăng pool, thử theo bước nhỏ và đo DB latency, lock waits, CPU và p99 ở các nodes.

### 21.5. Không đổi quá nhiều biến một lúc

Ví dụ thay đồng thời:

~~~text
maxThreads 200 -> 600
DBCP maxTotal 20 -> 100
Proxy timeout 2s -> 20s
Replica count 3 -> 6
~~~

nếu hệ thống nhanh hơn hoặc chậm đi, bạn không biết tham số nào gây ra. Thay đổi có kiểm soát, giữ **baseline, giả thuyết, predicted effect, metrics và rollback** cho từng bước. Khi incident cần mitigation khẩn cấp, có thể nhiều thay đổi tạm thời, nhưng phải ghi lại và đánh giá nguyên nhân sau đó.

## 22. Thiết kế load test để không tự tạo kết luận sai

Một phép test tốt cần workload đại diện và ranh giới rõ.

### 22.1. Những điều phải quyết định trước

- Số users/clients, request mix (GET, POST, upload, streaming).
- Response payload size và tỷ lệ cache hits/misses.
- Kết nối HTTP/1.1 keep-alive hay HTTP/2 multiplexing.
- Tỷ lệ reads/writes, database transaction mix, dữ liệu test.
- CPU/memory quotas, JVM/GC settings, số Tomcat replicas.
- Downstream DB/API capacity và các timeout đang áp dụng.
- Warm-up đủ cho JIT, classloading, pool initialization và cache.
- Load generator không phải nguồn nghẽn.

Đừng dùng một endpoint trả chuỗi `OK` từ bộ nhớ để suy năng lực của một API gọi database và remote API; endpoint ấy bỏ qua các bottlenecks chính.

### 22.2. Test theo các giai đoạn

~~~mermaid
flowchart TD
    B[Baseline under low load] --> W[Warm-up and stable traffic]
    W --> S[Gradually increase request rate]
    S --> O[Observe CPU, I/O, threads and pools]
    O --> K{SLO breached or saturation?}
    K -->|No| S
    K -->|Yes| F[Freeze load and capture diagnostics]
    F --> H[Form root-cause hypothesis]
    H --> C[Change one controlled parameter]
    C --> R[Repeat same representative test]
    R --> D[Compare before and after]
~~~

Nên có một ngưỡng dừng test theo p99, error rate, CPU/DB headroom và hệ thống staging khác. Không chạy stress/load test trên production hoặc hạ tầng dùng chung khi chưa có phê duyệt và capacity isolation.

### 22.3. Open-loop và closed-loop load

- **Closed-loop:** mỗi simulated client thường chờ response trước khi gửi request mới. Khi latency tăng, rate tạo request tự giảm, có thể **che** overload.
- **Open-loop:** load generator cố gửi request theo rate đã định; dễ quan sát queueing khi hệ thống không xử lý kịp, nhưng cần cấu hình chặn làm ngập ngoài chủ đích.

Phải ghi **achieved request rate**, arrival rate, completed rate và errors. Nếu tool chỉ gửi được 100 RPS khi đặt mục tiêu 500 RPS vì chính load generator bị nghẽn, không thể kết luận Tomcat “chỉ chịu được 100 RPS”.

### 22.4. Coordinated omission và tail latency

Một số benchmark tools bỏ qua thời gian lẽ ra requests phải được gửi khi client bị chậm, dẫn tới latency histogram nhìn đẹp hơn thực tế. Chọn công cụ/thiết kế load test biết điểm này và đo từ phía client **với arrival schedule phù hợp**, không chỉ server handler duration.

Thành công của tuning phải thể hiện ở **end-to-end** p95/p99, throughput và error rate, không chỉ việc một internal timer giảm.

### 22.5. Giữ dữ liệu và trạng thái ổn định

Nếu test thực hiện nhiều writes, database có thể tích lũy dữ liệu, index/locks/cache thay đổi khiến lần test sau không tương đương lần trước. Dùng dataset ổn định, isolation và cleanup strategy. Với session-heavy workload, đo skew do sticky sessions để tránh so sánh sai capacity giữa nodes.

## 23. Thực hành chẩn đoán theo bốn nguồn nghẽn

Các bài thực hành dưới đây dùng **Tomcat staging/lab được phép**, dữ liệu giả và tài nguyên được cô lập. Không cố ý gây cạn CPU, database connections, file descriptors hoặc mạng trên production. Phải đặt giới hạn thời gian, mức tải và điều kiện dừng rõ ràng.

### Bài 1: CPU-bound Servlet

Tạo một servlet lab chỉ thực hiện phép tính số học có giới hạn thay vì truy vấn database:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/lab/cpu")
public class CpuLabServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        long result = 0;
        // Chỉ chạy trong lab và giới hạn iterations cố định.
        for (int i = 1; i <= 100_000; i++) {
            result += (i * 37L) % 97L;
        }

        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().println(result);
    }
}
~~~

Thí nghiệm:

1. Chạy ở traffic thấp, ghi baseline p95 latency và CPU process.
2. Tăng load **theo bước nhỏ**, xem CPU usage so với CPU quota.
3. Quan sát throughput có plateau không và p99 tăng lúc nào.
4. Thu JFR CPU samples trong lab, tìm `CpuLabServlet.doGet` hoặc hot method phù hợp.
5. Giảm iterations (thay workload có kiểm soát) và đo lại.

Đây là toy workload để thấy mối quan hệ, không phải benchmark tuyệt đối của JVM. JIT có thể tối ưu phép tính và CPU profile có thể thay đổi theo build/JDK; nếu kết quả không tạo CPU load kỳ vọng, điều chỉnh workload trong lab nhưng **không dùng infinite loop**.

**Câu hỏi:** Khi CPU đã chạm quota, tăng `maxThreads` có cải thiện throughput không? Vì sao context switching có thể tăng?

### Bài 2: Blocking I/O nhưng CPU thấp

Trong lab, dùng một mock downstream có thời gian chờ cố định (ví dụ 300 ms) và một Servlet đồng bộ gọi client HTTP tới mock server. Không dùng `Thread.sleep` trên production để giả lập lỗi. Ghi:

~~~text
Tomcat CPU
Tomcat currentThreadsBusy
Outgoing HTTP acquire time
Outgoing HTTP response time
End-to-end p95/p99
~~~

Khi tăng số concurrent clients, quan sát busy workers tăng dù CPU có thể thấp. Nếu HTTP client pool có cap riêng, đo thời gian chờ mượn connection để phân biệt **HTTP-client pool bottleneck** với mock server processing delay.

**Câu hỏi:** Dùng Servlet async có giảm worker occupancy không nếu tác vụ outbound HTTP vẫn chạy bằng blocking library trên một Executor riêng với cap nhỏ?

### Bài 3: JDBC pool exhaustion có giới hạn

Trên database lab, dùng DBCP 2 `maxTotal=2` và `maxWaitMillis=1500`, không chạy load lớn. Mở hai transactions lab và giữ connections tạm thời theo kịch bản test có deadline, rồi thử mượn connection thứ ba:

~~~text
Pool maxTotal       = 2
Pool active         = 2
Pool idle           = 0
Third borrow        = waits / times out if no connection returns
~~~

Quan sát thời gian `getConnection()` và thông báo timeout. Sau đó đóng một connection trong `finally`/try-with-resources; xác nhận borrow thứ ba có thể thành công.

**Câu hỏi:** CPU có nhất thiết cao khi `maxTotal` chạm trần không? Những worker nào đang chờ và thể hiện ra sao trong thread dump?

### Bài 4: DB query chậm nhưng pool vẫn cấp connection nhanh

Trong staging, tạo dataset nhỏ và một câu SQL hoặc mock DB response có delay có kiểm soát theo khả năng database test. Đo riêng:

~~~text
db.acquire.ms
db.query_and_fetch.ms
db.total.ms
~~~

So sánh trường hợp pool còn idle với trường hợp nhiều requests giữ connection vì query chậm. Chú ý DB lock wait/cancellation và cleanup. Không sử dụng lệnh lock table hoặc sleep lâu trên database dùng chung.

**Câu hỏi:** Query latency tăng ở thời điểm nào so với pool borrow wait và currentThreadsBusy?

### Bài 5: Thread pool saturation bằng mô hình an toàn

Trong một Tomcat lab riêng, đặt internal Executor/Connector `maxThreads` nhỏ và workload có response delay bounded, rồi gửi requests với concurrency tăng vừa phải. Quan sát:

| Dữ liệu | Khi thấp tải | Khi tới cap |
|---|---|---|
| currentThreadsBusy | Dưới giới hạn | Có thể sát giới hạn |
| Request latency | Ổn định | Tăng vì chờ |
| CPU | Tùy workload | Không nhất thiết cao |
| DB pool active | Tùy workload | Có thể vẫn thấp |
| Error rate | Gần 0 | Có thể xuất hiện timeouts/rejections |

Không suy currentThreadsBusy phản ánh mọi queueing nếu dùng một framework async/virtual-thread design khác; xác định Executor topology đang thử.

**Câu hỏi:** Khi worker saturation xuất hiện, thread dumps cho thấy workers đang làm CPU, chờ socket hay bị `BLOCKED` trên lock?

### Bài 6: Connection count cao nhưng worker count thấp

Sử dụng client keep-alive trong staging để mở một số HTTP connections trong giới hạn đã phê duyệt, gửi rất ít requests rồi giữ idle. Đo connection count và busy worker threads.

**Kỳ vọng:** số TCP connections có thể tăng mà số busy workers vẫn thấp. Với HTTP/2, so sánh một connection chứa nhiều request streams để thấy thêm sự khác biệt.

**Câu hỏi:** Tại sao số TCP connections không phải số simultaneous Servlet requests?

### Bài 7: JFR và nhiều thread snapshots

Trong lab, bắt đầu JFR recording có thời lượng ngắn, chụp ba thread dumps trong một thời điểm workload ổn định, đo process/thread CPU cùng giai đoạn. Phân loại:

- CPU samples trong code tính toán.
- Stack đang chờ JDBC pool.
- Stack đang đọc network.
- Stack `BLOCKED` trên một monitor.
- Idle executor worker chờ queue.

Đừng diễn giải mọi WAITING là nghẽn; idle workers cần chờ công việc là bình thường.

### Bài 8: Tính capacity toàn cụm

Giả sử:

~~~text
Number of Tomcat instances = 5
DBCP maxTotal per instance = 30
Other services DB budget   = 40
Admin/migration reserve    = 10
~~~

Số connections tối đa có thể được yêu cầu nếu cả năm pools đều full là `5 × 30 = 150`. Cộng phần dành cho services khác và reserve được budget `200` theo giả định.

Thử thay pool maxTotal lên 60: potential connections tăng thành `300` chỉ cho Tomcat, chưa tính services khác. Nếu database không chịu được concurrency đó, tăng pool có thể gây overload dù Tomcat hết borrow timeout.

**Câu hỏi:** Khi rolling/blue-green deployment có thêm nodes trong thời gian chuyển tiếp, connection budget phải thay đổi thế nào?

### Bài 9: Kiểm tra timeout budgets

Trên mock downstream staging, đặt response delay trong một khoảng giới hạn. Định nghĩa proxy timeout, Servlet async timeout (nếu dùng), HTTP client read timeout, JDBC query timeout và pool acquire timeout sao cho có một request deadline rõ ràng. Ghi nhận timeout ở tầng nào được kích hoạt.

**Câu hỏi:** Nếu proxy timeout trước nhưng SQL vẫn đang chạy, hệ thống có thể tiêu tốn resource thêm bao lâu?

### Bài 10: Báo cáo nguyên nhân và kết quả

Với mỗi bài, lập bản ghi:

~~~text
Hypothesis:
  "Application slow because JDBC pool borrow wait rises."

Evidence:
  "Pool active=max, waiters > 0, getConnection p99 high,
   SQL execution p99 stable, Tomcat CPU low."

Change:
  "Fixed connection leak and shortened transaction duration."

Validation:
  "Under same load, acquire p99 down, errors down,
   database CPU/locks stable, no new thread saturation."
~~~

Một thí nghiệm chỉ được coi là hữu ích nếu biết **trước/sau** và có thể loại trừ những biến gây nhiễu chính.

## 24. Runbook production: xác định nghẽn mà không gây thêm sự cố

### 24.1. Phút đầu: ổn định và định phạm vi

1. Xác định người dùng/route/tenant bị ảnh hưởng, service và environment.
2. Ghi thời điểm bắt đầu, SLO bị vi phạm, RPS, error rate, p95/p99.
3. Xác minh có deploy, traffic spike, certificate/secret rotation, DB maintenance hoặc proxy thay đổi gần đó không.
4. Kiểm tra các nodes: một node xấu hay toàn cụm xấu?
5. Xem LB health, active backends và retries; tránh load balancer tự dồn traffic vào vài nodes.
6. Giữ baseline metrics/traces; không restart toàn cluster trước khi lấy bằng chứng nếu chưa có yêu cầu khẩn cấp an toàn.

### 24.2. Phân loại theo tài nguyên

| Nếu thấy | Ưu tiên làm tiếp |
|---|---|
| CPU quota full/throttling | JFR/CPU profile, GC, hot code, traffic mix |
| Busy threads gần max, CPU thấp | Thread dump, JDBC/HTTP pool wait, locks |
| JDBC active=max | Borrow wait, DB query duration, connection leak |
| DB slow queries/locks tăng | DB metrics/locks/index, slow transactions |
| Connections gần max, workers rảnh | Keep-alive/idle/long-lived connections, proxies |
| Không có request tới Tomcat | LB/proxy/TCP/TLS/Connector acceptance |
| GC pause tăng đột biến | GC logs, allocation/heap limit, JFR |
| Chỉ một node chậm | Thread dump/node config, noisy neighbor, GC, file/network |
| Tất cả nodes chậm | Shared DB/dependency, load spike, common deployment |

### 24.3. Phép can thiệp giảm tác hại

Tùy quyền và quy trình incident:

- Giảm traffic cho node xấu hoặc đưa nó vào draining/maintenance nếu còn healthy capacity.
- Rate limit/load shed để ngăn queue và retry storm.
- Tạm thời disable một route/job CPU-heavy theo feature flag đã chuẩn bị trước.
- Circuit break hoặc degraded mode với dependency đang lỗi.
- Rollback deployment gần đây nếu có bằng chứng và rollback an toàn với schema/state.
- Scale capacity nếu tài nguyên thực sự thiếu và downstream còn headroom.

Không thay `maxThreads`/`maxTotal` trên mọi node cùng lúc nếu chưa hiểu nguyên nhân. Một thao tác thay server.xml có thể yêu cầu restart và khiến capacity giảm trong thời điểm hệ thống đang chịu tải.

### 24.4. Sau khi ổn định

1. So sánh pre/post latency/error/RPS và saturation metrics.
2. Xác minh root cause bằng timeline: CPU/DB/I/O thay đổi trước hay pool/thread?
3. Điều chỉnh threshold, dashboard và alerts: busy worker, pool wait, DB lock, CPU throttling.
4. Bổ sung bounded timeouts, concurrency limits, connection cleanup và SLO tests.
5. Ghi lại incident hypothesis, evidence, fix và rollback criteria.
6. Đưa regression load test vào staging để ngăn cấu hình tương tự tái diễn.

## 25. Những nhầm lẫn nguy hiểm

**“CPU thấp nghĩa là Tomcat còn rảnh.”** Sai. Threads có thể bận chờ JDBC pool, HTTP API, lock hoặc slow client; CPU thấp là điều thường gặp trong nghẽn I/O.

**“Thread `RUNNABLE` tức là đang chạy CPU.”** Không chắc. JVM có thể hiển thị RUNNABLE trong native socket I/O; cần per-thread CPU deltas/JFR.

**“Tăng maxThreads luôn tăng RPS.”** Không. CPU, JDBC pool và downstream có thể không đủ capacity; threads nhiều gây thêm context switching/queueing.

**“maxConnections = maxThreads.”** Sai. HTTP keep-alive và HTTP/2 cho nhiều connections/streams độc lập với worker count; cần đo hai giới hạn riêng.

**“acceptCount là queue dành cho Servlet requests.”** Sai. Nó liên quan socket connection acceptance/backlog theo Connector/OS.

**“JDBC pool đầy tức là nên tăng maxTotal.”** Không. Có thể do SQL chậm, lock, connection leak hoặc DB connection creation failure.

**“DB query chậm và pool borrow chậm là cùng một metric.”** Không. `getConnection()` acquire wait xảy ra trước hoặc trong pool; SQL execution xảy ra sau khi có connection.

**“connectionTimeout của Connector là query timeout.”** Sai. Cùng tên timeout nhưng khác tầng và mục tiêu.

**“Đã dùng NIO nghĩa là mọi Servlet không chiếm thread khi chờ DB.”** Sai. NIO socket processing không tự làm JDBC driver hoặc framework sync thành nonblocking.

**“Thêm virtual threads sẽ chữa DB connection pool exhaustion.”** Không. Nếu runtime/framework Tomcat có hỗ trợ virtual threads ở một phiên bản/JDK cụ thể, virtual threads có thể giảm chi phí chờ của một số tác vụ nhưng **không tăng số connections hoặc throughput DB**. Cần vẫn dùng semaphore/pool và bounded concurrency, xem vấn đề pinning/driver support theo JDK/version.

**“Nhiều HTTP/2 streams chỉ dùng một worker.”** Sai. Streams có thể được xử lý đồng thời, tùy worker/async model và HTTP/2 settings.

**“Thấy nhiều thread WAITING là deadlock.”** Sai. Idle pool workers thường chờ queue; deadlock cần bằng chứng về cycle/ownership.

**“Process CPU chỉ 25% nên CPU không nghẽn.”** Có thể sai nếu một thread đơn luồng đang dùng hết một core, hoặc CPU quota/host metric bị đọc lệch phạm vi.

**“Tăng timeout là tối ưu hiệu năng.”** Không. Nó có thể giảm timeout errors nhưng tăng request lifetime, queue và resource consumption; phải sửa service time/saturation.

**“Tăng retries giúp hệ thống bền hơn.”** Có thể gây retry storm và duplicate writes. Cần retry budget, idempotency và deadlines.

**“p99 toàn cụm bằng trung bình p99 của từng node.”** Sai. Quantiles cần được tính từ phân phối/histogram tổng hợp phù hợp.

**“Load test trả 200 thì hệ thống chịu tải.”** Không đủ. Cần representative workload, tail latency, error budget, saturation và DB/headroom.

## 26. Checklist vận hành và tối ưu

- [ ] Phân biệt traffic đến proxy hay đã tới Tomcat, biết chính xác hop cần đo.
- [ ] Ghi baseline RPS, p50/p95/p99, error rate và in-flight requests trước khi tuning.
- [ ] Đo CPU theo process/container quota, không chỉ host CPU; có CPU throttling metrics.
- [ ] Có GC pause/allocation metrics và alert khi memory pressure bất thường.
- [ ] Biết Connector dùng internal pool hay shared Executor; đọc effective thread limit.
- [ ] Theo dõi `currentThreadsBusy`, thread count, connection count và task queue nếu có.
- [ ] Không đồng nhất TCP connections, HTTP/2 streams, workers và JDBC connections.
- [ ] Biết tên JMX MBeans/metrics thật theo Tomcat version, tránh hardcode giả định.
- [ ] Đo JDBC active/idle/max, borrow wait, borrow timeouts và connection create errors.
- [ ] Đo outgoing HTTP client pool riêng; không chỉ quan sát DBCP.
- [ ] Tách SQL query time, lock wait, DB connection creation và JDBC pool acquisition.
- [ ] Có thread dump/JFR workflow được phê duyệt, bảo vệ dữ liệu nhạy cảm trong artifacts.
- [ ] Diễn giải Java Thread.State cùng stack và thread CPU deltas.
- [ ] Không tăng `maxThreads` khi chưa biết worker đang chờ gì.
- [ ] Không tăng `maxTotal` trước khi loại trừ SQL chậm/leak/DB capacity.
- [ ] Query/transaction/borrow/connect/proxy timeout budgets được thiết kế riêng.
- [ ] Connection được đóng bằng try-with-resources trên cả success/error/timeout paths.
- [ ] Không giữ JDBC connection khi đang chờ remote HTTP service nếu không cần.
- [ ] Có bounded concurrency, queue, retry budget và circuit breaker cho dependency.
- [ ] Đánh giá impact của GC, logging sync I/O, CPU hotspot và lock contention.
- [ ] Metrics labels dùng route templates/statement IDs, không raw URL/PII.
- [ ] Load test đại diện workload, warm-up, host/container quota và data state.
- [ ] Load generator không phải bottleneck; đo arrival rate và achieved throughput.
- [ ] Có điều kiện dừng load test và rollback mọi thay đổi production.
- [ ] Tính database connection budget cho tất cả replicas/pools, kể cả rollout overlap.
- [ ] Có bảng diễn giải timeline để phân biệt root cause và các nghẽn dây chuyền.
- [ ] Sau tuning, so sánh **end-to-end SLO**, error rate và saturation ở các tầng.

## 27. Ghi nhớ

**CPU bottleneck** xảy ra khi CPU execution/quota là giới hạn; cần đo CPU thực tiêu thụ và hot methods/GC. **I/O bottleneck** xảy ra khi request chờ disk, database, network hoặc external services; CPU có thể thấp dù latency rất cao. **Thread pool bottleneck** là trạng thái Tomcat không còn đủ workers hoặc dispatch capacity; nó có thể là kết quả của CPU, I/O hoặc lock chậm. **Connection pool bottleneck** là lúc JDBC/outbound client không cấp connection kịp; nguyên nhân có thể là pool cap quá nhỏ, leak, transaction chậm hoặc downstream capacity.

Khi các chỉ số cùng xấu đi, hỏi **“điều gì xấu đi đầu tiên?”**: DB query latency, acquire wait, worker occupancy, CPU throttling hay proxy timeouts. Kết hợp metrics cùng time window, JMX, JFR/thread dumps, DB locks/slow queries và tracing. Chỉ thay đổi `maxThreads`, `maxConnections`, `maxTotal`, timeout hoặc CPU/replicas sau khi có giả thuyết có thể kiểm chứng.

Tuning tốt là **giảm thời gian giữ tài nguyên và hạn chế công việc đồng thời theo capacity thực**, không chỉ nâng mọi giới hạn. Quan sát thêm p95/p99, errors, database pressure và throughput sau mỗi thay đổi để tránh chuyển nghẽn từ tầng Tomcat sang database hoặc reverse proxy.

## Tài liệu tham khảo

- [Apache Tomcat – The HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `maxThreads`, `maxConnections`, `acceptCount` và Connector lifecycle.
- [Apache Tomcat – The Executor Component](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html): internal/shared Executor, workers, queues và giới hạn thread.
- [Apache Tomcat – JNDI DataSource HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/jndi-datasource-examples-howto.html): DataSource và JDBC connection pooling.
- [Apache Tomcat – JDBC Connection Pool](https://tomcat.apache.org/tomcat-11.0-doc/jdbc-pool.html): pool factory, maxActive, maxWait, validation và metrics.
- [Apache Tomcat – HTTP/2 Upgrade Protocol](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html): stream concurrency và HTTP/2 connection behavior.
- [Apache Commons DBCP 2 – Configuration](https://commons.apache.org/proper/commons-dbcp/configuration.html): `maxTotal`, `maxWaitMillis`, abandoned connection và validation.
- [Oracle Java – JDK Flight Recorder and JFR](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder.html): events/profiling và recording.
- [Oracle Java – jcmd tool](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): thread, JFR và JVM diagnostic commands.
- [Java Thread.State API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.State.html): `RUNNABLE`, `BLOCKED`, `WAITING` và `TIMED_WAITING`.
- [HikariCP configuration](https://github.com/brettwooldridge/HikariCP): `maximumPoolSize`, `connectionTimeout` và pool metrics.
- [Google SRE Book – Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/): latency, traffic, errors và saturation.

Những ví dụ lệnh/config dùng Tomcat, JDK và công cụ Linux hiện đại; thuộc tính JMX, cấu hình thread, HTTP/2, virtual threads, pool factory và timeout semantics có thể thay đổi theo **Tomcat 9/10.1/11, JDK, Connector và framework**. Phải đối chiếu đúng phiên bản đang vận hành và không chạy thử nghiệm gây tải hoặc thu thập dữ liệu nhạy cảm trên production ngoài quy trình được phê duyệt.
