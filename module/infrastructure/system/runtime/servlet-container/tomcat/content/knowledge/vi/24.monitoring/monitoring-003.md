# Theo dõi kết nối, luồng bận và hàng đợi

## 1. Mục tiêu: nhận biết Tomcat đang nghẽn ở đâu

Apache Tomcat là servlet container cho ứng dụng web Java. Một instance nhận TCP connections, phân tích HTTP request, cấp worker threads để chạy Servlet/Filter và kết nối tới database, cache hoặc remote API. Khi người dùng gặp timeout, bottleneck có thể nằm ở **reverse proxy, kernel TCP backlog, Connector, Executor hoặc tài nguyên phụ thuộc**.

Chương **Giám sát** tập trung vào ba loại tín hiệu:

1. **Kết nối:** số socket đang mở, keep-alive nhàn rỗi, kết nối mới, các giới hạn và lỗi accept.
2. **Luồng bận:** số worker threads đang thực thi tác vụ so với giới hạn hiệu dụng; lý do các thread không trả về pool.
3. **Hàng đợi:** request hoặc kết nối đang chờ ở đâu, chờ bao lâu và có bị timeout trước khi tới Servlet không.

Không có một metric “Tomcat queue” duy nhất đại diện cho toàn bộ đường đi. Việc tăng `maxThreads` sẽ không chữa một TCP backlog đầy, và tăng `acceptCount` sẽ không làm database xử lý nhanh hơn.

Mục tiêu thực hành: xác định phạm vi đo, đọc các MBean/JMX và thông tin OS, thiết kế dashboard cùng runbook, kiểm thử trên staging và chọn hướng tối ưu phù hợp với nguyên nhân.

## 2. Sơ đồ đường đi của HTTP request

~~~text
Browser / API client
        |
     TCP/TLS
        |
        v
Reverse proxy / load balancer
  - downstream connections
  - upstream connections
  - pending requests / retry
        |
        v
Kernel TCP listen socket
  - SYN handling
  - accept backlog
        |
        v
Tomcat Connector (NIO)
  - acceptor and poller
  - maxConnections
        |
        v
Executor / worker pool
  - busy threads
  - task queue (if available)
        |
        v
Servlet / Filter / Framework
  - application locks
  - JDBC pool wait
  - remote API latency
        |
        v
Response via proxy to client
~~~

| Lớp chờ | Thành phần sở hữu | Dấu hiệu thường thấy |
|---|---|---|
| Proxy/upstream | Reverse proxy hoặc LB | Upstream wait, connect timeout, 502/503/504 |
| TCP backlog | OS/kernel | Recv-Q trên LISTEN, ListenDrops/Overflows |
| Connection admission | Tomcat Connector | Open connections so với maxConnections |
| Executor | Worker pool | Busy/max threads, pending tasks nếu có |
| Servlet/DB/API | Application/dependency | Traces, query wait, timeout, BLOCKED threads |
| Client | Browser/SDK | End-to-end latency, retry, TCP connect time |

Một request bị proxy từ chối có thể **không xuất hiện** trong Tomcat requestCount. Ngược lại, một request tới Tomcat nhưng chưa được worker xử lý có thể không xuất hiện trong bộ đo thời gian xử lý Servlet. Vì vậy luôn đối chiếu dữ liệu ở nhiều tầng.

## 3. TCP connection không đồng nghĩa HTTP request

HTTP/1.1 keep-alive cho phép nhiều request dùng một socket:

~~~text
TCP connection #42
  GET /orders -> 200
  idle keep-alive
  GET /status -> 200
  idle keep-alive
~~~

Socket vẫn mở khi không có Servlet logic đang chạy. Trên NIO, worker thread không nhất thiết bị giữ bận trong toàn bộ thời gian socket idle.

Phân biệt:

- **Open/active connections:** socket do Connector duy trì.
- **Keep-alive idle:** socket đợi request tiếp theo.
- **Busy worker threads:** threads đang thực thi tác vụ theo Executor.
- **In-flight requests:** HTTP requests chưa hoàn tất; async request có thể chưa chiếm worker liên tục.
- **Throughput/RPS:** request/giây ở điểm đo.
- **Latency:** độ trễ từ mốc bắt đầu đến mốc kết thúc của cùng một tầng.

Ví dụ 4.000 connections, 3.500 keep-alive idle và 70 busy workers có thể hoàn toàn bình thường. Đây là dữ liệu minh họa; không suy ra chính xác số idle chỉ bằng phép trừ trong hệ thống có WebSocket, HTTP/2 và Servlet async.

## 4. Acceptor, poller, worker trong Tomcat NIO

Với `org.apache.coyote.http11.Http11NioProtocol`, luồng khái niệm:

~~~text
TCP listen socket
       |
     acceptor
       |
  accepted socket
       |
    NIO poller
       |
 readable/writable event
       |
  dispatch to Executor
       |
    worker thread
       |
 HTTP / Servlet processing
       |
 socket idle or closed
~~~

- **Acceptor:** nhận TCP connection từ kernel khi được phép.
- **Poller:** theo dõi sự kiện đọc/ghi mà không cần gắn một worker với mỗi socket idle.
- **Executor/worker:** thực thi các tác vụ cần CPU hoặc chờ synchronous I/O.
- **Keep-alive:** socket có thể quay lại poller sau một request.

Sơ đồ là mô hình học tập, không phải mô tả đúng tuyệt đối mọi phiên bản, NIO2, TLS backend, WebSocket hoặc virtual thread Executor. Khi điều tra phải xác định Connector và Executor **đang chạy**.

## 5. Ba tham số quan trọng của Connector

| Thuộc tính | Phạm vi | Không phải |
|---|---|---|
| `maxConnections` | Số connection Connector có thể chấp nhận/quản lý theo implementation | Số worker threads |
| `maxThreads` | Giới hạn worker khi Connector sử dụng pool nội bộ | Số TCP sockets |
| `acceptCount` | Backlog yêu cầu cho TCP listening socket | Số task Java chờ thread |
| `minSpareThreads` | Worker dự phòng theo chính sách pool | Request queue |
| `connectionTimeout` | Thời gian chờ I/O theo logic protocol handler | End-to-end SLA |
| `keepAliveTimeout` | Chờ request tiếp theo trên connection keep-alive | Thời gian chạy Servlet |

Ví dụ Connector thử nghiệm:

~~~xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxConnections="5000"
           maxThreads="200"
           minSpareThreads="25"
           acceptCount="200"
           connectionTimeout="20000"
           keepAliveTimeout="15000" />
~~~

**Không lấy đây là cấu hình production mặc định.** Mức tối ưu phụ thuộc số replica, CPU, memory, FD limit, JDBC pool, client protocol và SLO. Giá trị mặc định/semantics chi tiết cũng có thể đổi theo nhánh Tomcat hoặc protocol implementation.

Nếu Connector dùng một `<Executor>` được đặt tên, `maxThreads` trực tiếp trên Connector có thể không còn là giới hạn worker hiệu dụng.

## 6. Đọc maxConnections đúng cách

`maxConnections` không có nghĩa có thể chạy từng ấy request Java đồng thời. Kết nối có thể nhàn rỗi, là WebSocket, HTTP/2 multiplex hoặc còn đang xử lý TLS/HTTP.

Khi giới hạn connections đạt ngưỡng, Tomcat có thể không nhận thêm socket ngay, khiến kết nối mới chờ ở backlog hoặc bị lỗi theo hành vi OS/Tomcat. Trong một số tình huống request trên keep-alive socket đã mở vẫn có thể tiếp tục được xử lý.

Những chi phí đi kèm:

- Một socket tiêu thụ file descriptor, buffer kernel và trạng thái ứng dụng.
- TLS thêm bộ đệm và trạng thái mã hóa.
- WebSocket giữ kết nối lâu dù không dùng worker liên tục.
- Proxy giữ upstream connections cho reuse, nên số client socket có thể khác số Tomcat socket.

Khi connection count gần giới hạn nhưng busy threads thấp, trước tiên kiểm tra keep-alive timeout, số WebSocket sessions, HTTP/2, FD/memory và số kết nối upstream từ proxy; **không vội tăng maxThreads**.

## 7. Worker busy, worker current và worker maximum

Ba đại lượng khác nhau:

~~~text
currentThreadsBusy = 180
currentThreadCount = 200
effectiveMaxThreads = 200
~~~

Trong ví dụ, gần 90% worker capacity đang được dùng nếu các số liệu thuộc **cùng pool**. Điều đó chưa đủ để kết luận nguyên nhân.

Cần đặt cạnh:

- RPS và p95/p99 latency.
- CPU usage/throttling và GC pauses.
- JDBC pool active/idle/waiters.
- Remote API timeouts.
- Thread states như RUNNABLE, WAITING, BLOCKED.
- Executor queue depth nếu implementation expose.

Worker bận có thể đang chờ database, không phải tiêu thụ CPU. Tăng worker từ 200 lên 400 khi DB pool chỉ cho 20 connections có thể làm nhiều request bị kẹt lâu hơn.

## 8. Khi dùng named Executor

Tomcat hỗ trợ khai báo `<Executor>` cho Connector sử dụng:

~~~xml
<Service name="Catalina">
    <Executor name="appWorkers"
              namePrefix="catalina-exec-"
              maxThreads="200"
              minSpareThreads="25"
              maxQueueSize="500" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="appWorkers"
               maxConnections="5000"
               acceptCount="200" />

    <!-- Engine và Host ở đây -->
</Service>
~~~

Đây là cấu hình minh họa của loại Executor có các thuộc tính nêu trên, **không phải server.xml hoàn chỉnh**.

Kiểm tra:

1. Connector dùng pool nội bộ hay Executor tên `appWorkers`?
2. Executor đó có dùng chung cho HTTP và HTTPS Connector khác?
3. MBean nào chứa busy/current/max worker thực tế?
4. Có queue công việc không và queue có giới hạn không?
5. Nếu queue đầy, request bị từ chối theo cơ chế nào?

Các tham số như `maxQueueSize` không áp dụng cho mọi Executor. Không thể lấy busy workers từ một pool chia cho maxThreads của pool khác rồi coi là utilization chính xác.

## 9. Kernel accept backlog khác Executor queue

~~~text
Incoming TCP connections
          |
    SYN/handshake
          |
  Kernel accept backlog  <-- acceptCount (requested)
          |
        accept()
          |
   Tomcat connection
          |
    Dispatch work
          |
    Executor task queue  <-- nếu implementation sử dụng
          |
      Worker thread
~~~

- `acceptCount` liên quan kích thước backlog yêu cầu khi listen, bị OS giới hạn theo policy như `net.core.somaxconn` trên Linux.
- SYN backlog và accept queue là hai cơ chế kernel cần phân biệt.
- Executor task queue chứa tác vụ chờ worker, không chứa TCP handshake.
- Proxy có thể có một hàng đợi upstream khác ở bên ngoài JVM.

Đừng ghi biểu đồ “Tomcat queue = 200” chỉ vì `acceptCount=200`. Giá trị này không đo số HTTP requests đang chờ trong Java.

## 10. Executor queue và tác động tới độ trễ

Khi tất cả workers đang bận, một loại Executor có thể giữ các task chờ:

~~~text
HTTP task ready
       |
   submit work
       |
 +-----+------+
 |            |
free worker  busy workers
 |            |
execute       v
           task queue
              |
         worker becomes free
              |
           execute
~~~

Các hệ quả:

- Queue tăng trước khi HTTP 503 hoặc timeout tăng rõ.
- Thời gian chờ queue có thể không được tính trong latency đo từ Controller.
- Task tồn đọng có thể tiêu tốn heap và giữ reference tới request.
- Client/proxy có thể đã timeout trước khi task được xử lý.
- Queue vô hạn không làm tăng năng lực phục vụ bền vững.

Queue depth có được xuất qua JMX hay không phụ thuộc Executor/phiên bản. Nếu không có metric, phải ghi “không có dữ liệu” và dùng proxy latency, busy threads, tracing hoặc instrumentation bổ sung; không tự điền số 0.

## 11. Proxy queue: lỗi có thể xảy ra trước Servlet

~~~text
Client -> Reverse proxy -> upstream queue -> Tomcat
~~~

Một HTTP 502/503/504 có thể do proxy phát ra:

| HTTP status | Khả năng cần điều tra |
|---|---|
| 502 | Backend reset/connection failure hoặc response không hợp lệ |
| 503 | Không có backend, proxy bị giới hạn hoặc service unavailable |
| 504 | Upstream timeout |

Không thể quy mọi 503 cho Tomcat worker pool. Theo dõi edge RPS, pending requests, upstream connections, retries, connect/response time cùng Tomcat requestCount. Khi edge RPS vẫn cao nhưng Tomcat requestCount/s giảm, request có thể đang chờ hoặc bị loại bỏ tại proxy/network.

**Chỉ số ở mỗi tầng phải được xác minh trên implementation thực đang chạy.**

## 12. HTTP keep-alive: nhiều connections nhưng không nhiều workers

HTTP/1.1 keep-alive cho phép nhiều HTTP requests dùng lại một TCP connection:

~~~text
Socket #1:
  GET /api/a -> 200
  idle keep-alive
  GET /api/b -> 200
  idle keep-alive
~~~

Trong thời gian idle, socket không cần chiếm worker thread liên tục trong mô hình NIO. Vì vậy:

- Open connections cao có thể bình thường trong hệ thống nhiều client giữ socket.
- Hạ `keepAliveTimeout` có thể giải phóng sockets nhanh hơn, nhưng làm tăng TCP/TLS handshake và connection churn.
- Tăng keep-alive timeout giảm reconnect nhưng giữ FD/memory cho các client không hoạt động.
- Proxy có thể có pool keep-alive ở chặng proxy–Tomcat khác hẳn số kết nối client–proxy.

Theo dõi open connections, idle age/keep-alive nếu có, new connection rate, CPU/TLS overhead và FD. Không thay timeout chỉ dựa vào một biểu đồ connection count.

## 13. HTTP/2 làm tỷ lệ request/connection thay đổi

HTTP/2 multiplex nhiều streams trên một connection:

~~~text
One TCP/TLS connection
  |- stream 1: GET /a
  |- stream 3: POST /b
  |- stream 5: GET /c
  |- stream 7: GET /d
~~~

Số connections có thể thấp trong khi nhiều requests vẫn đồng thời thực thi, nên:

- Connection count thấp **không có nghĩa** ứng dụng ít bận.
- Busy workers và request latency vẫn có thể cao.
- Giới hạn concurrent streams và flow control là các ràng buộc bổ sung.
- Proxy có thể nói HTTP/2 với browser và HTTP/1.1 với Tomcat; backend không nhìn thấy client HTTP/2 connection count.

Khi rollout đổi protocol/ALPN, cần ghi nhận phiên bản và kiến trúc TLS termination trước khi so sánh connection count ở hai giai đoạn. Nếu HTTP/2 làm connection count giảm và RPS tăng, đây có thể là kết quả đúng của multiplexing.

## 14. WebSocket, SSE và Servlet async

Các kết nối sống lâu hoặc async làm việc đếm busy threads trở nên tinh tế:

| Workload | TCP connection vẫn mở? | Worker giữ bận liên tục? |
|---|---|---|
| Servlet đồng bộ đang chạy | Thường có | Thường có |
| HTTP keep-alive nhàn rỗi | Có | Không cần |
| WebSocket idle | Có | Không cần |
| SSE/long polling | Có | Không nhất thiết |
| Servlet `AsyncContext` đang chờ | Có thể | Không nhất thiết |
| HTTP/2 nhiều streams | Một TCP connection | Có thể có nhiều tasks |

Khi kết nối tăng nhưng busy thấp, kiểm tra số WebSocket clients, connection duration, idle timeout/heartbeat, async requests và giới hạn file descriptors. Đừng kết luận thiếu threads.

Trong các hệ thống WebSocket, thêm metric về active sessions, close codes, reconnects và outbound buffer/backpressure. Chỉ số socket tổng không mô tả đầy đủ trải nghiệm real-time.

## 15. JMX MBeans để đo Connector và workers

Tomcat có các MBean hỗ trợ giám sát request processing, thread pool và một số thành phần khác. ObjectName thay đổi theo Connector, Engine/Service, phiên bản và Executor.

| Nhóm MBean | Ví dụ ObjectName | Dữ liệu hữu ích |
|---|---|---|
| ThreadPool | `Catalina:type=ThreadPool,name="http-nio-8080"` | `currentThreadsBusy`, `currentThreadCount` và giới hạn thread khi có |
| GlobalRequestProcessor | `Catalina:type=GlobalRequestProcessor,name="http-nio-8080"` | `requestCount`, `errorCount`, `processingTime`, `bytesReceived`, `bytesSent` |
| Executor | `Catalina:type=Executor,name=appWorkers` (tùy cấu hình) | Threads/active/queue nếu implementation xuất |
| Manager | MBean Session Manager | Active sessions, created/expired tùy Manager |
| RequestProcessor | Các request processor tương ứng | Chi tiết request phục vụ điều tra |

Không mặc định mọi thuộc tính sẽ có trên mọi bản Tomcat. Nếu Connector dùng HTTPS, AJP, NIO2 hoặc Executor khác, tên và khả năng expose metric có thể thay đổi.

Quy trình vận hành đúng: **liệt kê MBean trên instance đang chạy**, xác nhận thuộc tính, đơn vị, phạm vi (mỗi Connector hay shared pool), rồi mới tạo metric mapping/dashboard. Không thiết kế một metric quan trọng bằng cách đoán tên từ blog.

## 16. Diễn giải busy/current/max threads

Ví dụ tại ba thời điểm:

| Thời gian | Busy | Current | Effective max | Diễn giải |
|---|---:|---:|---:|---|
| 10:00 | 25 | 75 | 200 | Nhiều worker còn rảnh |
| 10:05 | 120 | 170 | 200 | Tải tăng |
| 10:10 | 195 | 200 | 200 | Có khả năng worker saturation kéo dài |

Một tỷ lệ thường được dùng:

~~~text
worker utilization ≈ busyThreads / effectiveMaxThreads
~~~

Nhưng phải có busy và max của **cùng một pool**. Nếu Executor `appWorkers` phục vụ cả HTTP và HTTPS, mẫu số phải là giới hạn của Executor đó; không lấy `maxThreads` của Connector không còn hiệu lực.

Busy threads cao chưa phải bằng chứng CPU-bound. Threads có thể bận vì chờ JDBC pool, database query, HTTP client timeout, lock hoặc GC pause. Cần đối chiếu CPU, latency p95/p99, RPS, errors và dependency waits.

Với virtual thread Executor ở các phiên bản hỗ trợ, số lượng/sự bận của platform threads có semantics khác pool cố định; không áp công thức truyền thống mà không kiểm tra implementation.

## 17. GlobalRequestProcessor và throughput

Những số liệu thường hữu ích:

- `requestCount`: tổng requests được Tomcat Connector đếm.
- `errorCount`: errors theo định nghĩa processor; không nhất thiết tương đương mọi HTTP 4xx/5xx tại proxy.
- `processingTime`: thời gian xử lý tích lũy theo đơn vị/semantics của MBean.
- `bytesReceived` và `bytesSent`: số byte đọc/ghi theo phạm vi processor.
- `maxTime` hoặc dữ liệu tương tự: thời gian xử lý lớn nhất được ghi nhận.

Nếu counter được lấy tại cùng Connector và cùng khoảng:

~~~text
Tomcat RPS = delta(requestCount) / delta(seconds)

Tomcat error ratio =
  delta(errorCount) / delta(requestCount)
~~~

Phải xử lý reset khi Tomcat restart. Dùng các hàm `rate`, `increase` hoặc tương đương trong hệ thống time-series khi có counter reset. Đừng lấy chênh lệch số tích lũy thô qua một lần restart rồi tạo RPS âm.

Khi Tomcat requestCount/s giảm trong lúc client requests vẫn tăng, có thể request đang chờ/bị từ chối ở proxy, TCP hoặc phía trước điểm đo Tomcat.

## 18. Thời gian xử lý trung bình và p95/p99

Nếu đã xác nhận `processingTime` được xuất bằng milliseconds:

~~~text
delta(processingTime) = 30,000 ms
delta(requestCount) = 100 requests

Average processing time ≈ 300 ms/request
~~~

Đây chỉ là ví dụ với giả định hai counter tương ứng và cùng phạm vi. **Trung bình không thay thế p95/p99**: một số request cực chậm có thể bị che bởi nhiều request nhanh.

Muốn biết tail latency, dùng histogram/tracing hoặc dữ liệu request duration có khả năng tính quantiles. Nhớ tách:

- Client end-to-end latency.
- Proxy upstream connect/wait/response time.
- Tomcat/Servlet processing time.
- Database/query/remote API latency.

Một Servlet trả trong 20 ms không có nghĩa client đã đợi 20 ms nếu request từng bị queue 2 giây tại proxy.

## 19. Little's Law và capacity planning

Trong hệ thống tương đối ổn định:

\[
L \approx \lambda W
\]

Ở đây `L` là số công việc hiện diện trung bình, `λ` là throughput/giây và `W` là thời gian trung bình công việc nằm trong **cùng hệ thống đang xét**.

Ví dụ 100 request/giây, thời gian ở trong phạm vi đo khoảng 0,2 giây thì số request hiện diện trung bình xấp xỉ 20.

Không lấy kết quả này để mặc định `maxThreads=20`. Còn burst traffic, p99, thời gian queue, worker blocking, CPU và headroom. Nếu W đo từ client nhưng L chỉ đo busy Tomcat workers, hai đại lượng không cùng phạm vi nên không thể áp dụng trực tiếp.

Khi throughput đã chững mà latency/queue tăng, hệ thống có thể đã tới giới hạn năng lực. Tăng queue không tạo thêm throughput bền vững.

## 20. Quan sát TCP listen backlog với ss

Trên Linux, dùng lệnh chỉ đọc trong host/network namespace phù hợp:

~~~bash
ss -ltnp
ss -ltnp '( sport = :8080 )'
~~~

Với socket LISTEN trên Linux, `ss -ltn` thường hiển thị:

- **Recv-Q**: số connections đang chờ ứng dụng accept tại thời điểm quan sát.
- **Send-Q**: kích thước listen backlog hiệu dụng.

Ví dụ giả lập:

~~~text
State  Recv-Q Send-Q Local Address:Port
LISTEN     0    200 10.20.10.5:8080
LISTEN   180    200 10.20.10.6:8080
~~~

Dòng thứ hai cho thấy accept queue gần giới hạn **ở thời điểm lấy mẫu**. Nó không phải Java Executor queue. Nếu xảy ra ngắn trong vài mili giây, một lần lấy mẫu có thể bỏ sót.

Thử quan sát Linux counters:

~~~bash
nstat -az | grep -E 'ListenOverflows|ListenDrops'
~~~

Các counter này có thể là tổng từ lúc kernel hoạt động; xem **tốc độ tăng**, tương quan với client connect errors và proxy log. Nếu thấy backlog đầy và drops tăng, kiểm tra acceptor, maxConnections, kernel backlog, FD và GC/process stall.

## 21. Trạng thái TCP và file descriptors

Một số lệnh đọc-only:

~~~bash
ss -ant
ss -s
ss -ant state established '( sport = :8080 )'
~~~

| TCP state | Giải thích khái quát |
|---|---|
| LISTEN | Socket server chờ TCP connection |
| ESTABLISHED | TCP connection đã được thiết lập |
| SYN-RECV | Giai đoạn bắt tay TCP |
| CLOSE-WAIT | Peer đã gửi FIN; phía local chưa đóng xong |
| FIN-WAIT-* | Đang trong quá trình đóng |
| TIME-WAIT | TCP giữ trạng thái sau đóng theo protocol |

Không có trạng thái nào tự chứng minh Servlet worker đang bận. `TIME-WAIT` cao có thể do connection churn; `CLOSE-WAIT` tăng kéo dài có thể gợi ý lỗi cleanup nhưng cần đối chiếu process.

Theo dõi FD count, giới hạn service (`ulimit -n` trên Linux tùy cách khởi động), socket memory và kernel buffer. Nếu FD limit thấp hơn nhiều so với `maxConnections`, process có thể gặp `Too many open files` trước khi chạm ngưỡng Connector.

Cũng cần kiểm tra cả IPv4 và IPv6, vì một listener wildcard IPv6 có thể không được đếm đúng khi chỉ lọc địa chỉ IPv4.

## 22. Reverse proxy TLS termination tạo hai tập sockets

~~~text
Browser -- HTTPS:443 --> Proxy -- HTTP:8080 --> Tomcat
~~~

Ở đây:

- Browser–proxy có TLS connections do edge sở hữu.
- Proxy–Tomcat có upstream connection pooling và keep-alive riêng.
- 2.000 client connections có thể dùng một tập upstream sockets ít hơn nhiều.
- `connectionCount` của Tomcat không phải số người dùng hay browser tabs.

Nếu reverse proxy nói HTTP/2 với browser nhưng HTTP/1.1 với backend, Connector Tomcat không thể dùng client-side HTTP/2 streams để giải thích số socket backend.

Khi phân tích request timeout, đặt upstream queue/connect time của proxy cạnh worker/connection metrics của Tomcat. Nếu proxy chặn request, Tomcat counters có thể không thay đổi.

## 23. OS/JVM và resource limits là lớp thứ tư

Ngoài Connector và Executor, cần theo dõi:

- CPU usage và CPU throttling khi chạy trong cgroup/container.
- Heap usage, allocation rate, GC pause.
- RSS/memory limit, OOM kill/restarts.
- File descriptors và socket buffers.
- Thread stack memory và native memory.
- Network packet drops hoặc DNS issues.
- JDBC/HTTP client connection pools ở outbound side.

Nếu 200 workers tranh CPU trong Pod có CPU limit rất nhỏ, tăng maxThreads lên 400 có thể chỉ tăng context switching. Ngược lại, CPU thấp không chứng minh khỏe nếu workers đang chờ database hoặc lock.

Thông tin OS cần được thu thập tại **đúng host/Pod/network namespace**. Đếm sockets từ host mà không xác định Pod có thể gộp nhiều Tomcat instances và gây kết luận sai.

## 24. JMX/exporter: bảo mật và tên metric

Một JMX exporter có thể chuyển MBean attributes thành time-series. Metric names không phải mặc định giống nhau trên mọi hệ thống: chúng phụ thuộc rule, exporter và phiên bản.

Ví dụ tên **tự chuẩn hóa**, không khẳng định có sẵn:

~~~text
tomcat_connector_busy_threads{node="a",connector="http-nio-8080"} 185
tomcat_connector_max_threads{node="a",connector="http-nio-8080"} 200
tomcat_connector_open_connections{node="a",connector="http-nio-8080"} 3400
~~~

Nếu đã định nghĩa các tên này, PromQL minh họa:

~~~promql
tomcat_connector_busy_threads
/
clamp_min(tomcat_connector_max_threads, 1)
~~~

Với request counter được chuẩn hóa:

~~~promql
sum by (service, connector) (
  rate(tomcat_connector_requests_total[5m])
)
~~~

Không dùng `rate` cho gauge busy threads. Nếu thiếu metric, cần cảnh báo scrape fail/missing series, không quy đổi thành 0.

JMX có thể cung cấp MBean operation quản trị, nên **không expose remote JMX public**. Ưu tiên exporter cục bộ, kênh mạng bảo vệ, TLS/auth nếu cần, và không cấp credential Tomcat Manager có quyền deploy cho collector.

## 25. Số liệu dạng queue phải ghi rõ nguồn

Một dashboard không nên chỉ có nhãn `queue=12`. Hãy ghi cụ thể:

| Metric/khái niệm | Nguồn | Cách đọc |
|---|---|---|
| Kernel listen queue | `ss` hoặc OS exporter | Connections đang chờ accept |
| Executor pending tasks | MBean/instrumentation nếu có | Java tasks đang chờ worker |
| Proxy upstream pending | Proxy/LB | Request hoặc connection chờ upstream |
| JDBC pool waiters | DataSource/JDBC exporter | Java threads đang chờ DB connection |
| Remote client pool pending | HTTP client metrics | Work chờ connection ra ngoài |

Một con số queue thấp ở Tomcat không có nghĩa không có nghẽn, vì công việc có thể đang xếp hàng ở proxy hoặc database pool. Và một số queue không được expose mặc định; nếu thiếu metric, cần mô tả khoảng trống đo lường.

**Đo đúng hàng đợi là tiền đề để tối ưu đúng tầng.**

## 26. Thiết kế dashboard từ trải nghiệm người dùng xuống tài nguyên

Một dashboard hữu ích cho mỗi Connector nên có các hàng:

| Nhóm | Biểu đồ | Câu hỏi |
|---|---|---|
| Traffic | Edge RPS, Tomcat RPS, bytes in/out | Có request bị giữ trước backend không? |
| Latency | End-to-end p50/p95/p99, upstream time, app duration | Độ trễ phát sinh ở tầng nào? |
| Threads | Busy/current/effective max | Worker pool có bão hòa không? |
| Connections | Open, maxConnections, new connection rate | Có quá nhiều idle sockets hoặc chạm giới hạn? |
| Queues | Proxy pending, OS Listen-Q, Executor pending nếu có | Workload đang chờ ở đâu? |
| JVM | CPU, throttling, heap, GC, FD | Có giới hạn tài nguyên khác không? |
| Dependencies | JDBC pool wait, DB query latency, remote API | Vì sao worker chờ? |
| Availability | Readiness, restarts, proxy 502/503/504 | Có ảnh hưởng thực sự đến dịch vụ? |

Nên có **per-node** và **cluster aggregate**. Một node bị bão hòa có thể bị che khi xem trung bình cả cluster. Mỗi metric cần label có cardinality hợp lý như `service`, `environment`, `node`, `connector` và `deployment_version`.

Không dùng session ID, user ID, URL chứa mã khách hàng hoặc request ID làm label metric. Chúng tạo số chuỗi thời gian rất lớn và có thể làm lộ dữ liệu.

## 27. Đọc biểu đồ cùng giới hạn đang có hiệu lực

Đường “busy threads=180” thiếu ý nghĩa nếu không có max:

~~~text
Node A: busy 180, effective max 200 -> 90%
Node B: busy 180, effective max 400 -> 45%
~~~

Hai node xử lý khác nhau dù số busy bằng nhau. Do đó:

- Thu thập cấu hình thực hoặc metadata đáng tin cậy cho giới hạn pool.
- Khi dùng Executor, lấy max ở Executor chứ không đoán từ Connector.
- Khi canary có version mới/giới hạn khác, tách theo node/version.
- Khi metric max bị thiếu, hiển thị unknown thay vì mặc định một giá trị.
- Xem thread count, busy và CPU cùng nhau để phân biệt bận xử lý với pool đang giữ sẵn nhiều threads.

Với connections cũng cần đối chiếu `maxConnections`, FD limit và proxy pool limit. Nếu HTTP/2 hoặc WebSocket thay đổi workload, đường connection count không còn so sánh trực tiếp với giai đoạn chỉ có HTTP/1.1.

## 28. Alerting dựa trên triệu chứng và nguyên nhân

Một chiến lược cảnh báo cần tránh việc mọi spike đều trở thành incident:

| Mức | Điều kiện ví dụ | Hành động |
|---|---|---|
| Theo dõi | Busy/max > 75% kéo dài, latency vẫn đạt SLO | Đánh giá capacity |
| Cảnh báo | Busy/max > 90% trong 5 phút **và** p95 tăng | Điều tra queue/dependency |
| Khẩn cấp | Client timeouts, proxy errors tăng và backend không theo kịp | Kích hoạt incident runbook |
| Tài nguyên | FD gần limit, kernel listen drops tăng | Điều tra socket/OS |
| Mất quan sát | Exporter scrape failed hoặc metric quan trọng biến mất | Sửa telemetry pipeline |

Ngưỡng 75%, 90% và 5 phút chỉ là **ví dụ**, không phải SLO chuẩn. Cần chọn theo baseline, khả năng autoscale, p99 và thời gian phục hồi của hệ thống.

Không alert nặng chỉ vì connection utilization cao ở một dịch vụ WebSocket có hàng nghìn socket idle theo thiết kế. Hãy kiểm tra connect errors, file descriptors, memory, active sessions và request latency.

Nên nhóm alert theo nguyên nhân chung; nếu database outage làm 20 Tomcat node cùng busy cao, cần một incident chung thay vì 20 cuộc gọi không có thêm thông tin.

## 29. Worker saturation do CPU và do blocking I/O

Hai trạng thái có thể cùng hiện 190/200 workers busy:

**CPU-bound workload**

~~~text
Busy threads : 190 / 200
CPU          : high
JDBC wait    : low
p99 latency  : high
~~~

Có thể do JSON encoding, compression, regex, tính toán, GC hoặc thuật toán không hiệu quả. Tăng maxThreads khi CPU đã bão hòa có thể làm context switching tăng và throughput giảm.

**Blocking I/O workload**

~~~text
Busy threads : 190 / 200
CPU          : moderate/low
JDBC wait    : high
p99 latency  : high
~~~

Có thể do database query chậm, transaction locks, remote API timeouts hoặc không mượn được JDBC connection. Tăng worker chỉ đẩy thêm công việc tới tầng phụ thuộc và kéo dài queue.

Phải xem thread states, JDBC pool metrics, query latency, lock contention, CPU, heap/GC cùng một timeline. Không kết luận dựa vào một ảnh chụp busy threads.

## 30. Thread dump và Java Flight Recorder

Trong môi trường được phép quản trị:

~~~bash
jcmd <PID> Thread.print
~~~

`<PID>` là placeholder, không được chạy nguyên xi. Có thể sử dụng JFR hoặc `jstack` tương ứng JDK/permission.

Các dấu hiệu:

- Nhiều worker RUNNABLE trong cùng CPU-heavy method.
- Nhiều worker WAITING/TIMED_WAITING ở chỗ borrow JDBC connection.
- Nhiều worker BLOCKED trên một application lock/monitor.
- Nhiều worker chờ network read từ remote service.
- Workers rảnh nhưng client connect timeout: xem proxy, listen backlog, maxConnections hoặc network.
- GC pause kéo dài trùng thời điểm request timeout.

Tên thread như `http-nio-8080-exec-*` là gợi ý, không thay thế việc đọc stack. Nếu dùng named Executor, tên thread có thể khác.

Thread dump và JFR có thể chứa tên lớp, địa chỉ endpoint, query hoặc dữ liệu nhạy cảm. Chỉ thu thập có kiểm soát, lưu ở vùng bảo vệ, tránh dump dày đặc gây quá tải và không chia sẻ raw diagnostic artifact công khai.

## 31. CPU throttling, GC và memory làm méo số liệu

Trong Kubernetes/container cần quan sát thêm:

- CPU usage **và** throttling khi có CPU limit.
- JVM heap/GC pause và allocation rate.
- Container RSS/memory limit, OOM kill và restart count.
- Native memory cho thread stacks, TLS buffers và socket resources.
- FD limit, socket buffer và network drops.
- Node-specific issues như DNS hoặc disk I/O.

Ví dụ một Pod bị giới hạn 1 CPU đang chạy CPU-bound workload; tăng worker từ 200 lên 400 không làm CPU capacity tăng hai lần. Với database-bound workload, tăng CPU limit cũng không chữa được JDBC pool wait.

Đo theo từng Pod/instance thay vì chỉ lấy CPU average toàn cluster; một node cấu hình lệch hoặc gặp GC pressure có thể gây tail latency dù average cluster vẫn đẹp.

## 32. Runbook chẩn đoán theo tín hiệu

| Triệu chứng | Nguyên nhân khả dĩ | Bước tiếp theo |
|---|---|---|
| Busy cao, CPU cao, RPS chững | CPU-bound code hoặc throttling | CPU/JFR, GC, cgroup limits |
| Busy cao, CPU thấp, JDBC wait cao | DB pool/query/lock | Pool active/waiters, DB latency |
| Connections cao, busy thấp | Keep-alive, WebSocket, async, HTTP/2 | Idle age, protocol distribution, FD |
| Listen-Q gần đầy, drops tăng | Kernel accept backlog/connection admission | maxConnections, acceptor, OS limits |
| Executor pending tăng | Worker bị chậm hoặc thiếu capacity | Thread dump, dependency waits |
| Proxy 504 tăng, Tomcat RPS không tăng | Upstream queue/network/proxy timeout | Proxy logs/metrics và backend health |
| CLOSE-WAIT tăng | Socket cleanup không đầy đủ | App network code/lifecycle |
| FD count tăng không giảm | Socket/file leak hoặc giữ connection lâu | FD breakdown, GC, keep-alive |
| Một node lỗi, các node khác ổn | Config drift, GC, network, pool leak | Per-node dashboard và version |
| Cả cluster cùng lỗi | Shared dependency hoặc edge | DB/Redis/IAM/proxy/network |

Đi theo thứ tự **client → proxy → TCP/Connector → Executor → Servlet → dependency**. Không tăng các giới hạn Tomcat khi request thực tế chưa đi đến Tomcat.

## 33. Tăng tham số nào, trong điều kiện nào?

**Nếu maxConnections gần đầy:** xác nhận socket nào giữ tài nguyên lâu, có nhiều idle keep-alive/WS hay không, FD/memory đủ không, proxy reuse thế nào. Sau đó mới tăng maxConnections hoặc điều chỉnh connection lifetime.

**Nếu worker busy gần max và CPU còn khả năng:** trước tiên tìm lý do worker bận. Nếu bottleneck là thread concurrency thật và downstream đủ sức chịu tải, mới cân nhắc tăng effective maxThreads theo canary.

**Nếu Executor queue tăng:** ưu tiên giảm thời gian phục vụ, hạn chế retry storms, đưa giới hạn queue/admission hợp lý và tối ưu dependency. Queue vô hạn không tạo thêm throughput.

**Nếu accept backlog đầy:** kiểm tra OS listen queue, ListenDrops, maxConnections, acceptor stall, burst traffic và proxy connection pooling; tăng acceptCount chỉ có tác dụng trong điều kiện kernel/Connector hỗ trợ và không giải quyết worker hoặc DB yếu.

**Nếu JDBC pool wait cao:** tối ưu truy vấn/transaction, sizing pool theo tổng cluster, dùng timeout và giới hạn concurrency; không tăng maxThreads ngay.

Tất cả thay đổi cần đo trước/sau về throughput, p95/p99, errors, memory và downstream load, đồng thời có rollback.

## 34. Readiness, autoscale và tránh tự gây outage

Một instance có thể vẫn liveness OK nhưng readiness NOT_READY nếu không thể nhận request mới theo hợp đồng ứng dụng. Nhưng không nên làm liveness phụ thuộc trực tiếp vào database nếu outage tạm thời khiến orchestrator restart tất cả Tomcat.

Khi autoscaling:

1. CPU-based autoscaling có thể bỏ sót workload chủ yếu chờ I/O.
2. RPS/latency/queue metrics có thể hữu ích nếu được đo chính xác.
3. Scale Tomcat làm tăng tổng số JDBC pools, có thể vượt DB max connections.
4. Replica mới cần bootstrap/health READY trước khi nhận traffic.
5. Scale-in cần drain HTTP requests, session/WebSocket theo policy.
6. Khi dependency chung đang quá tải, thêm replica và retry có thể làm tình trạng tệ hơn.

Không dùng một `busyThreads > 90%` ngắn ngủi để tự động loại mọi node ra khỏi load balancer. Cần tách overload kéo dài, GC pause ngắn và shared dependency outage, đồng thời bảo vệ khả năng phục hồi của cluster.

## 35. Bài thực hành: đo tải trên staging

**Mục tiêu:** hiểu vì sao socket count, busy workers và queue không tăng giống nhau. Chỉ thực hiện trên hệ thống thuộc quyền quản trị và có giới hạn tải.

### Chuẩn bị

1. Dùng Tomcat NIO với ứng dụng test có endpoint nhẹ và endpoint I/O chậm có giới hạn.
2. Ghi lại Connector, Executor và `maxConnections`/`maxThreads`/`acceptCount` đang có hiệu lực.
3. Thu thập JMX ThreadPool/GlobalRequestProcessor, proxy logs, OS listen queue, FD, CPU, GC.
4. Nếu có JDBC, giám sát borrow wait và query latency.
5. Chọn mức tải tối đa cho staging, thời gian mỗi lượt và nút dừng an toàn.

### Thử nghiệm A: endpoint nhẹ

Tăng concurrency theo từng nấc. Quan sát RPS, p95/p99, busy/max, CPU, connection count và errors. Xác định điểm throughput bắt đầu chững.

### Thử nghiệm B: dependency chậm

Trong lab, mô phỏng một remote API hoặc database chậm nhưng có timeout hữu hạn. Busy workers có thể tăng dù CPU thấp; queue và p99 tăng sau đó. Không gây tải cố ý lên database production.

### Thử nghiệm C: keep-alive/WebSocket idle

Giữ nhiều socket nhàn rỗi với số lượng được phép; so sánh connection count với busy threads và FD. Thử thay keepAliveTimeout trong lab để thấy trade-off giữa socket reuse và connection churn.

### Thử nghiệm D: proxy queue

Giới hạn backend concurrency của proxy thử nghiệm hoặc mô phỏng node ít capacity. So sánh client timeout, proxy pending, Tomcat RPS và kernel listen queue. Không flood mạng hoặc quét cổng ngoài phạm vi được phép.

Bảng ghi chép:

| Giai đoạn | RPS | p95/p99 | Busy/max | Open conn | Queue/Listen-Q | Error |
|---|---|---|---|---|---|---|
| Baseline | Đo | Đo | Đo | Đo | Đo | Đo |
| Medium | Đo | Đo | Đo | Đo | Đo | Đo |
| High | Đo | Đo | Đo | Đo | Đo | Đo |
| Recovery | Đo | Đo | Đo | Đo | Đo | Đo |

Không lấy kết quả load test `/health` làm khả năng chịu tải của endpoint SQL nghiệp vụ. Health thường nhẹ hơn nhiều.

## 36. Timeline một incident điển hình

~~~text
10:00  Edge RPS 1000, busy 70/200, p95 120 ms
10:05  Database query latency tăng
10:06  JDBC borrow wait tăng, busy 190/200
10:07  p95 tăng 1.5 giây, proxy pending tăng
10:08  Client timeout và proxy 504 tăng
10:10  Tomcat requestCount/s giảm
10:12  Database phục hồi, backlog giảm dần
~~~

Dữ liệu giả này cho thấy Tomcat RPS giảm lúc 10:10 **không có nghĩa** client gửi ít request. Các request có thể chờ hoặc bị từ chối trước backend.

Tăng maxThreads từ 200 lên 400 có thể làm nhiều request hơn tranh database đang chậm. Hướng giải quyết nên tập trung query/DB/pool, giới hạn retry và admission trước, rồi đánh giá worker capacity sau.

Khi điều tra cần xem deployment timeline, proxy logs, Tomcat metrics, JVM/GC, database và upstream API như một chuỗi sự kiện có mốc thời gian.

## 37. Những hiểu lầm cần tránh

**“10.000 connections cần 10.000 workers.”** Không đúng với NIO/keep-alive/WebSocket/HTTP2.

**“acceptCount là số HTTP requests chờ trong Java.”** Sai; đó là listen backlog được yêu cầu tại kernel.

**“currentThreadCount bằng currentThreadsBusy.”** Sai; pool có thể giữ nhiều idle threads.

**“Connector maxThreads luôn là giới hạn hiệu dụng.”** Không chắc nếu có shared Executor hoặc thread model khác.

**“CPU thấp nghĩa là server khỏe.”** Sai khi threads bị block bởi DB, API hoặc lock.

**“RPS Tomcat giảm tức là người dùng ít gửi request.”** Không chắc; proxy/network có thể đang giữ request.

**“Tăng queue size giúp tăng throughput.”** Không; queue dài tăng latency và memory, throughput phụ thuộc service capacity.

**“Mọi Tomcat đều có JMX queueSize.”** Sai; metric phụ thuộc Connector/Executor/version.

**“Chỉ cần mở JMX public để monitor.”** Không; JMX có thể cấp quyền quản trị và phải được bảo vệ.

## 38. Checklist giám sát production

**Kiến trúc và cấu hình**

- Biết đúng Tomcat/Java version, Connector protocol và loại Executor đang dùng.
- Xác nhận effective maxThreads, maxConnections và acceptCount.
- Phân biệt HTTP/1.1, HTTP/2, WebSocket, Servlet async và keep-alive.
- Biết TLS termination point và reverse proxy connection pooling.
- Tính limits theo từng instance và tổng cluster, kể cả rolling update.

**Thu thập**

- JMX ThreadPool/Executor: busy/current/max và queue nếu có.
- GlobalRequestProcessor: requestCount, errorCount, processingTime, bytes.
- Proxy: edge/upstream RPS, pending, connect/response latency và 502/503/504.
- OS: listen backlog, ListenDrops/Overflows, TCP states, FD limits.
- JVM: CPU/throttling, heap, GC pause, RSS và process restart.
- Dependency: JDBC wait/active, SQL/remote API latency, DB locks.
- Xác minh tên metric, đơn vị, gauge/counter và reset/missing semantics.

**Vận hành**

- Có dashboard per-node và cluster aggregate, đặt giới hạn cạnh giá trị đo.
- Alert theo user impact, latency/error và saturation kéo dài.
- Không biến metric missing thành 0.
- Có runbook cho accept backlog, Executor queue, thread blocking và DB pool.
- Dùng JFR/thread dump có quyền và bảo vệ dữ liệu.
- Load test trên staging theo ngân sách cho phép.
- Canary và đo trước/sau khi thay Connector/Executor; chuẩn bị rollback.
- Không công khai Tomcat Manager, JMX hoặc metrics endpoint nhạy cảm.

## 39. Kết luận

Giám sát Apache Tomcat hiệu quả đòi hỏi tách rõ **kết nối TCP đang mở**, **worker threads đang bận** và **các hàng đợi nằm ở những tầng khác nhau**. `maxConnections`, `maxThreads` và `acceptCount` là ba ranh giới khác nhau; hiểu sai chúng có thể khiến một thay đổi cấu hình chuyển nghẽn sang tầng tiếp theo thay vì cải thiện hệ thống.

Một dashboard đáng tin cậy phối hợp JMX ThreadPool/Executor và GlobalRequestProcessor với proxy metrics, kernel backlog, JVM CPU/GC, JDBC pool và latency từ client. Khi incident xảy ra, hãy hỏi “request đang chờ ở đâu?” trước khi hỏi “nên tăng tham số nào?”. **Mục tiêu của giám sát không chỉ là biết Tomcat gần giới hạn, mà là giải thích được nguyên nhân và lựa chọn biện pháp cải thiện throughput, tail latency và độ ổn định của ứng dụng Java trong production.**
