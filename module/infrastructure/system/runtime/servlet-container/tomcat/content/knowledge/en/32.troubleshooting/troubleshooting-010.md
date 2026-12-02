# Request treo do cạn luồng, khóa hoặc chờ cơ sở dữ liệu

Một dịch vụ web Java chạy trên Apache Tomcat có thể giữ CPU ở mức thấp, tiến trình JVM vẫn sống và cổng HTTP vẫn mở, nhưng người dùng liên tục thấy trình duyệt quay vòng, request timeout hoặc reverse proxy trả 504. Nguyên nhân thường không nằm ở Connector đã “chết”, mà ở **các công việc bên trong request không thể tiến lên**: hết worker threads, tranh chấp lock Java, thiếu JDBC connections, câu SQL bị chặn bởi transaction khác, hoặc một hệ thống downstream không có timeout.

Bài học này hướng dẫn **đi từ triệu chứng đến bằng chứng**, lần theo request qua Tomcat và dependency, phân biệt thread exhaustion với lock contention và database wait, rồi chọn cách khôi phục an toàn. Không nên chữa một request treo bằng cách tăng đồng loạt maxThreads, kích hoạt restart loop hoặc kill database sessions tùy tiện: những thao tác đó có thể che nguyên nhân, làm tăng lượng công việc bị kẹt và mở rộng phạm vi sự cố.

Bài thuộc chương **Chẩn đoán sự cố** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, phục vụ mục tiêu học kiến trúc và vận hành Apache Tomcat như Servlet container cho ứng dụng web Java: HTTP Connector, Servlet lifecycle, ThreadPool/Executor, classloader và WAR, session/JNDI, TLS, logging, monitoring, hiệu năng và troubleshooting production. Các ví dụ tập trung vào Tomcat 10.1.x trên Java 17/21, Java Servlet API dùng namespace jakarta.servlet.*; tên endpoint, PID, hostname và chỉ số đều là dữ liệu giả định để học, không đại diện cho một hệ thống đang hoạt động.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

- Vẽ đường đi của một HTTP request qua proxy, Connector/Executor, Servlet/Filter, pool JDBC và database.
- Phân biệt **số connections**, **threads đang bận**, **requests đang chờ**, **pool JDBC pending**, **lock contenders** và **query/transaction waits**.
- Thu thập bằng chứng trước khi restart: timestamps, request IDs, HTTP metrics, JMX, JVM thread dumps, JDBC pool metrics, PostgreSQL wait events và blockers.
- Đọc thread state RUNNABLE, BLOCKED, WAITING, TIMED_WAITING mà không suy luận nhầm RUNNABLE = đang dùng CPU.
- Phân biệt Java monitor deadlock với database lock waits và queueing do pool hết connections.
- Thiết lập timeout tại đúng tầng, giới hạn concurrency, bảo đảm resource cleanup và backpressure.
- Thực hành tái hiện tình huống trên staging có kiểm soát, lập hypothesis và kiểm chứng sửa lỗi bằng load/fault tests.
- Sử dụng incident runbook giảm ảnh hưởng khách hàng, bảo toàn tính đúng dữ liệu và tránh thao tác nguy hiểm lên production.

**Kết quả mong muốn không chỉ là “request hết treo”:** phải nhận diện nơi request dừng, lý do tài nguyên bị giữ, thời gian chờ, những request khác bị ảnh hưởng, và chứng cứ cho thấy thay đổi đã ngăn tái diễn.

## 2. Request đi qua những tầng nào?

~~~mermaid
flowchart LR
    C[HTTP client] --> P[Proxy / Ingress / LB]
    P --> CN[Tomcat HTTP Connector]
    CN --> EX[Executor / request worker]
    EX --> SF[Filters / Servlet / Spring]
    SF --> AC[Application locks / queues]
    SF --> CP[JDBC DataSource pool]
    CP --> DB[DB session / SQL / locks]
    SF --> DN[HTTP / RPC downstream]
    DB --> CP
    CP --> SF
    SF --> EX
    EX --> CN
    CN --> P
    P --> C
~~~

Một request đồng bộ chiếm worker thread từ lúc Tomcat bắt đầu xử lý đến khi Servlet/Filter hoàn thành request. Nếu code gọi một phương thức JDBC và chờ 30 giây, worker đó thường **không phục vụ request khác trong thời gian chờ**, dù CPU của JVM gần như không tăng. Với Servlet asynchronous hoặc virtual-thread executor, cơ chế giữ tài nguyên có thể khác; không giả định mọi connection đều có một platform thread bị giữ.

### 2.1. Các trạng thái phải tách riêng

| Khái niệm | Ví dụ | Không được suy ra |
|---|---|---|
| TCP connections | 8.000 sockets keep-alive | 8.000 active Servlet invocations |
| Busy HTTP workers | 200 threads đang xử lý task | 200 threads đang tiêu thụ CPU |
| Pending executor work | 500 tasks trong queue | Tất cả đã đến Servlet |
| Hikari active connections | 20 connections được application mượn | Cả 20 đang chạy SQL |
| Hikari pending threads | 100 callers đợi connection | Database hiện có 100 queries active |
| PostgreSQL active backend | SQL đang thực hiện hoặc chờ event | CPU database chắc chắn cao |
| PostgreSQL idle in transaction | Transaction mở và chờ client | Session an toàn, không giữ locks |
| HTTP 504 | Proxy hết thời gian chờ upstream | Chính Tomcat trả status 504 |

**Thread starvation** là tình trạng không còn năng lực xử lý một khối lượng công việc mới; **lock contention** là nhiều tác vụ chờ quyền sở hữu một khóa; **database wait** có thể là chờ pool, chờ connection/network, chờ SQL hoàn thành, chờ row lock, chờ I/O hoặc bị transaction khác khóa. Những hiện tượng có thể xuất hiện nối tiếp nhau.

### 2.2. Sơ đồ tác động dây chuyền

~~~mermaid
flowchart TB
    A[Transaction giữ row lock quá lâu] --> B[DB queries chờ lock]
    B --> C[JDBC connections được giữ lâu]
    C --> D[JDBC pool active=max, idle=0]
    D --> E[Servlet workers chờ getConnection]
    E --> F[Tomcat busy threads=max]
    F --> G[Request queue / HTTP timeouts]
    G --> H[Client retries và tăng tải]
    H --> D
~~~

Điểm xuất phát là **một transaction/lock phía database**, nhưng symptom người dùng thấy lại giống “Tomcat thiếu threads”. Nếu chỉ tăng maxThreads, nhiều callers sẽ đồng thời chờ JDBC pool, queue dài thêm và bộ nhớ/latency tệ hơn.

## 3. Dấu hiệu đặc trưng của từng loại treo

| Quan sát | Giả thuyết thường gặp | Cần kiểm chứng thêm |
|---|---|---|
| Tomcat currentThreadsBusy gần max | Worker saturation | Threads đang ở đâu qua dumps; executor nào thực dùng |
| CPU JVM thấp, busy threads cao | I/O/pool/lock wait | Thread stacks, socket/DB waits |
| CPU JVM cao, nhiều RUNNABLE stacks | Hot loop/serialization/GC/CPU | top -H, JFR CPU, GC logs |
| Thread dumps có nhiều BLOCKED trên cùng monitor | Java synchronized contention | Thread đang giữ monitor, lock owner |
| Nhiều WAITING tại AQS/ReentrantLock | Java lock/condition/pool | Owner, lock graph, context stack |
| Nhiều stacks ở HikariPool.getConnection | JDBC pool starvation | active/idle/pending; connection holder |
| JDBC pool active=max, DB query count thấp | Leaked/idle-in-tx/slow holders | DB sessions, transaction boundaries |
| pg_stat_activity wait_event_type=Lock | PostgreSQL lock wait | pg_blocking_pids, blocker transaction |
| DB active queries lâu, wait=IO | Slow I/O/query | Query plan, DB disk/IO metrics |
| Proxy 504, Tomcat request còn chạy | Upstream deadline ngắn hơn xử lý | Request ID traces và timeout ladder |
| Thread states bình thường nhưng client treo | Network/proxy/client/readiness | Hop-by-hop timing, packet capture được phép |

Không chọn root cause chỉ dựa vào một dòng stack hoặc một biểu đồ tại một thời điểm. **Lấy nhiều snapshots theo timeline** vì nguyên nhân có thể chuyển từ DB lock → JDBC queue → Tomcat worker saturation trong vài giây.

## 4. Quy trình điều tra trong những phút đầu

Khi có incident, nhiệm vụ đầu tiên là **giảm tác động mà không xóa bằng chứng**.

### 4.1. Xác định phạm vi

Hỏi và ghi vào incident log:

- Bắt đầu lúc nào (timestamp + timezone), có deploy/restart/config/DB migration nào trước đó?
- Chỉ một endpoint, một tenant, một node, một availability zone hay toàn dịch vụ?
- Người dùng thấy timeout ở client, proxy 499/502/503/504, hay app trả 5xx?
- Có spike của RPS, retries, HTTP connections, JDBC pool, slow queries hoặc database locks?
- Các nodes mới/old versions có cùng triệu chứng không?

Ghi timestamp rõ để đồng bộ log Tomcat, proxy, DB và traces. Đồng hồ sai hoặc timezone khác có thể khiến một request bị so với nhầm SQL session.

### 4.2. Hạn chế hành động phá chứng cứ

Trước khi làm restart/kill, ưu tiên chụp nhanh:

- Dashboard: RPS, p95/p99, 5xx/timeouts, busy threads, queue, pool saturation.
- 2–3 JVM thread dumps cách nhau ngắn, có bảo vệ dữ liệu.
- Các query/transactions đang chờ và blocker relations ở DB.
- Tomcat/JVM/DB versions, MainPID, deploy/config revision.
- 1–3 request IDs hoặc traces thể hiện critical path.

Trong sự cố nghiêm trọng, bảo toàn availability vẫn là ưu tiên; nếu cần rollback hoặc drain ngay, hãy lấy tối thiểu bằng chứng khả thi không gây tải lớn rồi thực hiện mitigation theo runbook. Không đợi thu một heap dump nhiều GB trong khi traffic đang sụp đổ.

### 4.3. Bảo vệ thông tin khi điều tra

Thread dumps, SQL text, HTTP headers, heap dumps và JFR có thể chứa usernames, token, JWT, cookie hoặc dữ liệu giao dịch. Chỉ thu trên hệ được ủy quyền, giới hạn người đọc và retention. Không đưa raw JSESSIONID, JDBC passwords, Authorization headers hoặc user data vào ticket công khai.

### 4.4. Chọn một request đại diện

Ví dụ:

~~~text
Request ID:          r-incident-0042
Endpoint:            POST /inventory/api/reservations
Proxy receive:       14:05:00.000
Tomcat received:     14:05:00.012
Entered DB call:     14:05:00.040
Proxy timeout:       14:05:30.000
Tomcat still active: 14:05:30.100
DB wait:             transaction lock
~~~

Đây là dữ liệu minh họa. Mỗi mốc phải có bằng chứng từ trace/log/metrics hoặc được đánh dấu là suy đoán. Nếu chưa có distributed tracing, request ID ở proxy/app logs và DB application_name có thể giúp correlation; không truyền secret qua application_name.

## 5. Timeouts ở đâu và có nghĩa gì?

Một request end-to-end chịu nhiều deadline, **không có một biến timeout chung**:

~~~text
Client total deadline
  -> proxy connect/read/write timeout
     -> Tomcat socket/connect/read/async timeout
        -> application deadline
           -> pool acquisition timeout
              -> JDBC connection/socket/query timeout
                 -> DB statement_timeout / lock_timeout
~~~

Ví dụ client timeout 20 giây, proxy 30 giây, app chờ SQL 90 giây: client đã bỏ cuộc nhưng Tomcat thread vẫn có thể giữ connection/DB workload lâu hơn nếu app không phát hiện cancellation. Điều này tạo “zombie work” và làm cạn threads/pool dưới retries.

### 5.1. Không đánh đồng từng timeout

| Timeout | Tác dụng điển hình | Không tự giải quyết |
|---|---|---|
| TCP connect timeout | Giới hạn thời gian mở kết nối | Query đang chạy chậm sau khi đã connected |
| Tomcat connectionTimeout | Chờ network request data ở Connector theo semantics version/config | Thời gian xử lý toàn Servlet |
| Tomcat asyncTimeout | Timeout mặc định cho Servlet async | Mọi synchronous request |
| Proxy upstream read timeout | Chờ dữ liệu response từ backend | DB query tiếp tục chạy bên trong |
| Hikari connectionTimeout | Chờ mượn connection từ pool | Query trên connection đã mượn |
| JDBC driver socketTimeout | Network read/write theo driver | App lock hoặc DB lock nội bộ nếu không được cancel phù hợp |
| Statement/query timeout | Giới hạn thời gian SQL execution/cancel theo driver/DB | Toàn bộ HTTP request nếu còn work khác |
| PostgreSQL lock_timeout | Giới hạn thời gian chờ lock | Query chậm do CPU/I/O không chờ lock |
| PostgreSQL statement_timeout | Giới hạn statement duration | Không tương đương timeout cho entire transaction |

Tên thuộc tính/đơn vị và cách interruption khác theo Tomcat/JDBC driver/DB version. Khi đặt timeout, kiểm tra semantics ở **đúng phiên bản** và test đường lỗi. Một timeout ở tầng trên **không luôn tự hủy** công việc ở tầng dưới.

### 5.2. Phân biệt hết deadline với từ chối tải

- Proxy 504 thường cho biết upstream không trả lời trước deadline cấu hình.
- HTTP 503 có thể do load balancer không có backend ready, app overload hoặc filter/circuit breaker.
- Nginx status 499 (không thuộc HTTP chuẩn) thường chỉ client đóng connection.
- Java SocketTimeoutException có thể xuất hiện ở driver HTTP hoặc JDBC, phải đọc stack.
- SQLSTATE 57014 ở PostgreSQL thường phản ánh query được cancel, ví dụ statement timeout hoặc thao tác hủy; xem message/cause cụ thể.

Không quy trách nhiệm cho Tomcat chỉ vì 504 xuất hiện trên dashboard; cần theo request ID từ proxy tới Servlet/DB.

## 6. Cạn Tomcat worker threads: tìm đúng Executor

### 6.1. NIO Connector không có nghĩa Servlet không chiếm thread

Tomcat NIO/NIO2 xử lý nhiều phần I/O mạng theo cơ chế non-blocking, đặc biệt việc chờ keep-alive/readiness trên socket. Tuy nhiên **một synchronous Servlet request đang thực thi vẫn cần worker** trong phần lớn thời gian xử lý. Nếu Servlet gọi JDBC hoặc một HTTP API blocking, worker có thể bị giữ suốt lúc chờ.

Các khái niệm cần phân biệt:

- **maxThreads:** giới hạn số request-processing platform threads của Connector **khi dùng internal executor**.
- **maxConnections:** giới hạn số connections Connector chấp nhận/xử lý theo implementation, không đồng nghĩa số đồng thời đang chạy Servlet.
- **acceptCount:** kích thước backlog socket accept từ OS trong những điều kiện đã đạt giới hạn kết nối; kernel có thể áp giới hạn thực khác.
- **connectionTimeout:** liên quan hoạt động I/O network ở Connector, không tự đặt deadline cho mọi Servlet code.
- **keepAliveTimeout:** thời gian chờ request kế tiếp trên persistent connection, không phải thời gian SQL.

Theo HTTP Connector documentation cho Tomcat 10.1, maxThreads mặc định của internal pool thường là 200. **Nếu Connector tham chiếu shared Executor, thuộc tính maxThreads trên Connector sẽ bị bỏ qua**, và JMX có thể báo giá trị -1 để cho thấy nó không có hiệu lực. Đừng tăng maxThreads trên Connector trong khi pool đang dùng thực nằm ở một Executor riêng.

### 6.2. Connector với internal thread pool

~~~xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           address="127.0.0.1"
           maxThreads="200"
           maxConnections="8192"
           acceptCount="100"
           connectionTimeout="20000" />
~~~

Ví dụ đặt trong Service của server.xml, các giá trị là minh họa. Giới hạn 200 worker threads có thể làm 200 synchronous requests đồng thời đang xử lý; điều đó **không** bảo đảm 200 requests/s hay 200 CPU cores đang được dùng.

### 6.3. Connector dùng shared Executor

~~~xml
<Service name="Catalina">
    <Executor name="inventoryExecutor"
              namePrefix="inventory-http-"
              maxThreads="240"
              minSpareThreads="24"
              maxQueueSize="500" />

    <Connector port="8080"
               protocol="HTTP/1.1"
               executor="inventoryExecutor"
               maxConnections="8192"
               acceptCount="100" />
    <!-- Các Engine/Host/Context thực còn nằm trong Service. -->
</Service>
~~~

Đây là cấu trúc **minh họa thành phần**, không phải server.xml production hoàn chỉnh. Khi dùng Executor named, kiểm tra đúng className/queue/maxThreads và tên Connector đang reference. Với StandardThreadExecutor, maxQueueSize giới hạn số **runnable tasks đang queue trong executor**, khác với kernel backlog acceptCount hay JDBC pool pending. Nếu queue quá lớn, latency có thể tăng rất lâu trước khi overload hiển thị; nếu quá nhỏ, load spike có thể làm task rejection. Phải benchmark theo SLO và implementation thay vì copy số 500.

### 6.4. Shared Executor làm đổi phạm vi ảnh hưởng

Nếu nhiều Connectors hoặc web applications chia sẻ một Executor, một ứng dụng giữ workers quá lâu có thể ảnh hưởng cả các Context khác. Với một Connector, request worker thread thường xử lý requests của nhiều webapps trong Host/Engine; không có quota worker riêng mặc định cho từng WAR.

Khi thấy /health trả timeout dù business endpoint khác bị kẹt, có thể health cũng cần cùng worker pool. **Một readiness endpoint tốt có thể vẫn không chạy được khi toàn bộ pool đã bận**; vì vậy liveness chỉ dựa vào một HTTP endpoint có thể gây restart storm nếu bị starvation.

### 6.5. HTTP/2 và Servlet async

HTTP/2 multiplexing tăng số streams/requests trên ít TCP connections, nhưng không xóa giới hạn CPU, workers, downstream pools. Servlet 3+ async có thể giải phóng request worker sau khi startAsync, song async work có thể lại dùng Executor khác hoặc blocking calls; timeout và cleanup vẫn bắt buộc.

Với Tomcat 10.1 trên Java 21+, StandardVirtualThreadExecutor là một lựa chọn khác để xử lý tasks bằng virtual threads. Cơ chế này có giới hạn và điểm nghẽn riêng, không tự biến JDBC/DB pool thành vô hạn. Vì vậy khi đo capacity, phải ghi **loại Executor đang chạy** thay vì áp phép tính platform threads cho mọi phiên bản.

## 7. Quan sát Tomcat bằng JMX và HTTP metrics

### 7.1. MBeans cần biết

Tomcat exposes MBeans cho ThreadPool, GlobalRequestProcessor và các components khác, nhưng **ObjectName/attribute chính xác có thể đổi theo Connector protocol, domain, version hoặc exporter mapping**. Ví dụ dạng phổ biến:

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
~~~

Trong một instance dùng shared Executor, quan sát metrics của chính Executor và Connector, không đọc Connector maxThreads bị ignored rồi suy pool có giới hạn bằng 0 hoặc -1. Đọc MBeans thực qua JConsole/JMX exporter đã được bảo vệ, không mở remote JMX không auth/TLS ra Internet.

### 7.2. Các nhóm tín hiệu

| Nhóm | Đo điều gì | Phân tích |
|---|---|---|
| Worker busy | currentThreadsBusy hoặc executor active threads | Bao nhiêu request tasks đang chiếm workers |
| Worker capacity | currentThreadCount/maxThreads hoặc max active | Đã sát saturation chưa |
| Task queue | Queue length/rejected tasks nếu exporter có | Backpressure/rejection có diễn ra không |
| Connector connections | Connections open/limit theo protocol | Socket pressure khác worker pressure |
| Request processor | requestCount, errorCount, processingTime | Throughput/errors và tổng processing |
| Application | In-flight requests by endpoint, duration histogram | Điểm nghẽn ở endpoint nào |
| JDBC | Active, idle, pending, acquisition time | Pool starvation và latency |
| JVM | CPU, GC pauses, after-GC heap, native threads | CPU-bound vs waiting/resource |

**Mọi số đo cần có định nghĩa.** RequestCount tăng không nghĩa requests đều thành công; processingTime tổng hợp không thay histogram p99; open connections không tương đương active Servlet invocations. Nếu exporter không công bố queue depth thì không suy từ biểu đồ vắng mặt rằng queue = 0.

### 7.3. Vẽ timeline thay vì snapshot duy nhất

~~~text
14:00 request latency p99 tăng từ 300ms lên 5s
14:01 JDBC active tăng tới 20/20, idle còn 0
14:02 JDBC pending tăng 0 -> 150
14:03 Tomcat workers busy tăng 80 -> 200
14:04 proxy 504 xuất hiện; client retries đẩy RPS lên
~~~

Đây là số liệu minh họa. Thứ tự trên gợi ý pool/DB gây áp lực lên Tomcat, nhưng phải xác nhận thread dumps và DB sessions để tìm nguyên nhân **vì sao 20 connections bị giữ lâu**. Nếu DB đang idle mà app giữ connection trong lúc gọi HTTP downstream, root cause có thể nằm ngoài database.

### 7.4. Baseline cần có lúc hệ thống khỏe

Ghi trước incident: mỗi Connector đang dùng Executor nào; maxThreads, queue policy; request p50/p95/p99; JDBC maximumPoolSize; median/peak borrowed duration; SQL query latency; DB max_connections/lock wait; CPU/thread count. Không có baseline sẽ dễ coi một con số “busy=70” là lỗi dù đó là hoạt động bình thường theo traffic.

## 8. Lấy thread dump an toàn khi request treo

### 8.1. Chọn đúng JVM PID

Trên Linux có systemd:

~~~bash
systemctl status tomcat-inventory.service --no-pager
systemctl show tomcat-inventory.service -p MainPID -p SubState
ps -eo pid,ppid,user,comm,args | grep '[j]ava'
~~~

Phải xác nhận PID thực sự thuộc Tomcat incident; host có thể chạy nhiều JVMs. Nếu JVM trong container, PID host và PID namespace có thể khác nhau; sử dụng công cụ đúng namespace/container. Không chẩn đoán bằng cách gửi tín hiệu đến mọi process java.

### 8.2. jcmd Thread.print

Với JDK công cụ tương thích và quyền cùng user/group phù hợp:

~~~bash
# Thay 12345 bằng PID JVM đã xác nhận, không dùng PID mẫu trên host thật.
sudo -u tomcat jcmd 12345 Thread.print -l > /secure/incident/thread-01.txt
~~~

Đường /secure/incident là thư mục minh họa do operator được phép quản lý; dữ liệu thread dump có thể nhạy cảm. Command cần quyền write từ shell thực hiện redirect: nếu sudo chỉ áp cho jcmd mà người mở shell không có quyền ghi file, redirect vẫn thất bại. Thiết kế output ownership/quyền trước khi chạy; có thể chạy trong shell bảo mật hoặc stream tới collector đã được ủy quyền.

Trước khi dùng tùy chọn, xác nhận:

~~~bash
jcmd 12345 help Thread.print
~~~

Tùy JDK version, syntax/options của diagnostic commands có thể khác. Attach có thể bị disable và jcmd có thể fail do container isolation, JVM options, security policy hoặc user mismatch. **Không** khẳng định đó là bằng chứng process không sống.

### 8.3. Chụp nhiều thời điểm

Một chiến lược nhẹ:

~~~text
Thread dump A tại T0
Thread dump B tại T0 + 5s
Thread dump C tại T0 + 10s
~~~

Các thời gian chỉ minh họa. Dựa trên SLA/impact, có thể chụp ít hơn; đừng lấy dump mỗi vài mili-giây từ hàng trăm nodes. So sánh cùng thread name/ID hoặc stack signatures: một thread ở cùng một JDBC read qua nhiều snapshots có khả năng stuck/waiting lâu hơn một stack chỉ xuất hiện một lần.

### 8.4. Fallback bằng tín hiệu Java

Trên nhiều HotSpot JVMs, gửi SIGQUIT (ví dụ kill -3 PID trên Unix) in thread dump vào standard error/logs. Đây là thao tác **chẩn đoán**, khác SIGTERM và SIGKILL, nhưng cần kiểm tra JVM/launcher/logging để biết output xuất hiện ở đâu. Trong systemd foreground, thường tìm trên journal; với catalina.sh start có thể nằm ở catalina.out.

Không gửi tín hiệu bừa đến một process chưa xác định hoặc vào cluster production khi chưa được phép. Nếu organization policy cấm signals, dùng JMX/JFR/tooling được phê duyệt.

### 8.5. JFR và các công cụ khác

Java Flight Recorder có thể giúp xác định Java monitor blocked events, thread parking, socket reads, execution samples, allocations và một số JDBC/application-specific events khi instrumentation hỗ trợ. Bật recording với duration/settings phù hợp và bảo vệ file JFR. Không giả định **JFR tự động ghi lại SQL text, DB blockers hay mọi virtual thread**; events tùy JDK/config/application instrumentation.

JVM thread dumps là snapshots, còn JFR/traces là dữ liệu theo thời gian. Dùng kết hợp để giảm xác suất kết luận sai do stack được chụp ở một khoảnh khắc đặc biệt.

### 8.6. Dùng top -H và ps -L khi nghi CPU

~~~bash
top -H -p 12345
ps -L -p 12345 -o pid,tid,stat,pcpu,comm
~~~

Đây là cách nhận diện Linux thread tiêu thụ CPU. Để map TID sang dump dạng nid hex, cần chuyển đổi định dạng số và đối chiếu JVM/OS thread mapping đúng JDK; không tự đoán từ tên thread. Với virtual threads, ánh xạ OS thread riêng cho mỗi virtual thread **không tồn tại**, nên cách làm này chỉ thấy carrier/platform threads.

## 9. Đọc thread states mà không suy luận nhầm

### 9.1. Những trạng thái chính

| Java Thread.State | Ý nghĩa khái quát | Ví dụ stack |
|---|---|---|
| RUNNABLE | Đang được JVM xem là thực thi/runnable, có thể ở native I/O | socketRead0, database driver read, code CPU |
| BLOCKED | Chờ vào một synchronized monitor | Blocked waiting to lock object |
| WAITING | Chờ không có deadline Java-level | Object.wait, LockSupport.park, Future.get |
| TIMED_WAITING | Chờ có thời hạn | sleep, parkNanos, timed wait |
| NEW/TERMINATED | Chưa start hoặc đã kết thúc | Không đại diện ongoing HTTP worker |

**RUNNABLE không đồng nghĩa CPU-bound.** Một platform thread đọc socket trong native I/O có thể hiển thị RUNNABLE trong dump nhưng sử dụng CPU thấp. Ngược lại, một pool thread WAITING trong queue vì không có task là trạng thái khỏe, không phải request bị treo.

### 9.2. Stack signature: JDBC acquisition wait

~~~text
"http-nio-8080-exec-87" WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(...)
    at com.zaxxer.hikari.pool.HikariPool.getConnection(...)
    at com.zaxxer.hikari.HikariDataSource.getConnection(...)
    at com.example.inventory.OrderRepository.save(...)
    at com.example.inventory.OrderServlet.doPost(...)
~~~

Đây là **stack rút gọn minh họa**, không phải output byte-for-byte của một JDK. Nếu nhiều request threads cùng đợi ở getConnection, pool đang gây queueing. Root cause vẫn có thể là transaction locks, slow SQL, connection leak hoặc downstream call giữ connection lâu; cần pool metrics và DB evidence.

### 9.3. Stack signature: Java synchronized monitor

~~~text
"http-nio-8080-exec-12" BLOCKED (on object monitor)
    at com.example.inventory.InventoryCache.get(...)
    - waiting to lock <0x...> (a java.lang.Object)

"http-nio-8080-exec-03" RUNNABLE
    at com.example.inventory.InventoryCache.refresh(...)
    - locked <0x...> (a java.lang.Object)
    at com.example.inventory.InventoryServlet.doGet(...)
~~~

Giá trị 0x là ví dụ. So sánh monitor ID để tìm **owner**: thread có locked monitor cùng ID có thể đang giữ khóa mà thread khác đợi. Nhưng stack dump không phải luôn liệt kê lock owner ở mọi tình huống, đặc biệt java.util.concurrent locks/virtual threads; cần thêm JFR/trace hoặc Java lock info.

### 9.4. Stack signature: downstream socket read

~~~text
"http-nio-8080-exec-35" RUNNABLE
    at sun.nio.ch.SocketDispatcher.read0(Native Method)
    at java.net.SocketInputStream.read(...)
    at org.postgresql.core.VisibleBufferedInputStream.readMore(...)
    at org.postgresql.core.PGStream.receiveChar(...)
    at com.example.inventory.InventoryRepository.find(...)
~~~

Class/method names phụ thuộc JDK và JDBC driver, nên đây là ví dụ khái niệm. Thread đang ở read của PostgreSQL driver có thể chờ server trả query result, network hoặc DB lock; cần đối chiếu pg_stat_activity, backend PID, wait_event và network metrics.

### 9.5. Không kết luận deadlock khi chỉ thấy BLOCKED

Nhiều threads chờ một synchronized lock **có thể là contention bình thường** hoặc một thread giữ monitor quá lâu; deadlock chỉ xảy ra khi có vòng chờ mà không tác vụ nào có thể tiến lên. Java ThreadMXBean deadlock detection giúp phát hiện một số deadlocks của monitors/ownable synchronizers, nhưng không phát hiện mọi distributed/DB/external wait cycle.

### 9.6. Pool threads WAITING trong getTask là bình thường

~~~text
"http-nio-8080-exec-19" WAITING (parking)
    at java.util.concurrent.ThreadPoolExecutor.getTask(...)
~~~

Đây thường là worker rảnh đang chờ task, **không phải request treo**. Một dump có 200 WAITING threads ở getTask nhưng HTTP latencies cao sẽ gợi ý request đang kẹt trước worker, trong proxy/accept queue, hoặc trên Executor khác; phải xác minh đúng pool.

## 10. Java lock contention: ai đang giữ khóa?

### 10.1. Chờ synchronized monitor

Một Servlet hoặc singleton service có thể dùng synchronized để bảo vệ cache hoặc một object dùng chung:

~~~java
public final class InventoryCache {
    private final Object refreshMonitor = new Object();

    public InventorySnapshot refresh() {
        synchronized (refreshMonitor) {
            // Đọc / tính toán dữ liệu và cập nhật cache.
            return recomputeSnapshot();
        }
    }

    private InventorySnapshot recomputeSnapshot() {
        throw new UnsupportedOperationException("Ví dụ minh họa");
    }
}
~~~

Đây là snippet minh họa, không phải implementation chạy được đầy đủ. Nếu recomputeSnapshot gọi DB, HTTP client hoặc xử lý rất lâu trong synchronized block, mọi request cùng muốn refresh phải đợi. Lock giúp bảo vệ đồng thời nhưng phạm vi quá rộng có thể làm **cả Executor bận chỉ vì một monitor**.

### 10.2. Chẩn đoán đúng owner và contender

Trong thread dumps:

1. Nhóm threads có cùng stack location và cùng monitor ID.
2. Xác định thread đang **giữ** monitor (dòng locked ID) hoặc owner qua JVM tooling.
3. Đọc stack của owner: CPU loop, JDBC read, HTTP downstream hay nested lock?
4. So sánh các snapshots để thấy owner có di chuyển không.
5. Đối chiếu endpoint/correlation IDs để biết mức độ lan rộng.

Không kết luận rằng synchronized là lỗi chỉ vì có BLOCKED threads. Khóa ngắn với throughput ổn định là bình thường; vấn đề là contention duration, số contenders và khả năng tiến lên của owner.

### 10.3. ReentrantLock, Semaphore, Condition

Các primitives thuộc java.util.concurrent.locks thường sử dụng AbstractQueuedSynchronizer và LockSupport. Thread có thể hiện WAITING/TIMED_WAITING ở park, **không phải BLOCKED**, khi chờ ReentrantLock.lock hoặc Semaphore.acquire. Với tryLock(timeout) thường có deadline và status TIMED_WAITING.

Hãy đọc call path tới lock acquisition, không chỉ chữ WAITING. Cùng LockSupport.park có thể là idle thread trong executor queue, JDBC pool wait hoặc một lock thực sự đang tranh chấp.

### 10.4. Đừng giữ lock khi gọi I/O bên ngoài

Thiết kế dễ gây treo:

~~~text
lock(cache)
  -> SELECT database
  -> call payment API
  -> serialize large object graph
unlock(cache)
~~~

Giải pháp thường là tách lấy snapshot/commit state ngắn khỏi phần I/O blocking, giảm critical section, dùng immutable data và optimistic versioning nếu phù hợp. Tuy nhiên **không bỏ khóa tùy tiện** nếu nó đang bảo vệ tính đúng nghiệp vụ; phải thiết kế lại invariant và test concurrent writes.

### 10.5. synchronized trên HttpSession

Một số ứng dụng synchronize trên session object để xử lý hai tabs cùng user. Điều này có thể serialize mọi request có cùng cookie, khiến request dài khóa tất cả request kế tiếp của user đó. Không dùng synchronized(session) làm distributed lock khi hệ thống có nhiều Tomcat nodes: mỗi node có object/reference riêng.

Đối với business-critical updates, dùng DB transaction/version, unique constraint, idempotency key hoặc optimistic concurrency, không coi Java monitor là giải pháp xuyên nodes.

## 11. Java deadlock: vòng chờ khác với contention

### 11.1. Mô hình hai khóa

~~~text
Thread A: đã lock inventory -> chờ order
Thread B: đã lock order     -> chờ inventory
                         ↓
                  Vòng chờ A ↔ B
~~~

Nếu không có timeout/interruption hoặc intervention phù hợp, cả hai không tiến được. Những threads khác cùng chờ một trong hai locks có thể khiến Tomcat busy threads tăng dần tới max dù bản thân deadlock chỉ xuất phát từ hai threads.

### 11.2. Dấu hiệu trong dump

HotSpot thread dump có thể có mục:

~~~text
Found one Java-level deadlock:
...
~~~

Nhưng không phải mọi dump đều phát hiện mọi dạng deadlock: ví dụ một thread chờ network response sẽ không được JVM biết rằng downstream response lại phụ thuộc vào thread kia. Java-level deadlock detection thường liên quan object monitors và ownable synchronizers được JVM theo dõi.

### 11.3. ThreadMXBean

Java Management API có ThreadMXBean.findDeadlockedThreads() khi JVM hỗ trợ, trả IDs của threads tham gia monitor/ownable synchronizer deadlock được phát hiện. Cần bảo đảm API được dùng trong môi trường cho phép và không gọi nó liên tục như một công cụ thay tracing.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();
long[] deadlocked = threads.findDeadlockedThreads();
boolean detected = deadlocked != null && deadlocked.length > 0;
~~~

Code trên minh họa API call; **không tự sửa deadlock**. Kết quả null không chứng minh không có PostgreSQL deadlock, distributed deadlock hoặc custom lock wait vô hạn.

### 11.4. Cách sửa dựa trên invariant

- Thiết lập **thứ tự khóa toàn cục**: luôn lấy inventory trước order hoặc ngược lại.
- Giảm số locks được giữ đồng thời và thời gian giữ lock.
- Dùng tryLock có timeout/rollback khi bài toán cho phép.
- Tránh synchronized gọi callback bên ngoài khiến thứ tự khóa không kiểm soát.
- Dùng DB transaction/optimistic locking cho business state xuyên request/nodes.
- Thêm concurrency test nhiều lần và đo contention ở staging.

Nếu chuyển từ Java lock sang DB lock, cần tiếp tục kiểm tra DB lock order/transaction isolation; deadlock không biến mất mà có thể chuyển tầng.

### 11.5. PostgreSQL deadlock khác Java deadlock

PostgreSQL có cơ chế phát hiện deadlock trong lock manager và có thể abort một transaction với SQLSTATE 40P01 theo deadlock detection policy. Java deadlock trên monitors thường không được Tomcat tự phá. Khi thấy SQLSTATE 40P01, cần retry **toàn bộ transaction** có điều kiện, có backoff và idempotency, không retry một statement tùy tiện ở giữa transaction đã abort.

## 12. JDBC connection pool starvation

### 12.1. Pool là một tài nguyên hữu hạn

Giả sử:

~~~text
Hikari maximumPoolSize = 20
activeConnections     = 20
idleConnections       = 0
threadsAwaitingConnection = 140
Tomcat busyWorkers     = 180 / 200
~~~

Những con số chỉ minh họa. HikariCP khi hết idle connections và pool đạt maximumPoolSize sẽ khiến getConnection chờ tối đa connectionTimeout trước khi SQLException. **Waiting for connection khác waiting for SQL result**: người chờ pool chưa được cấp JDBC Connection, nên chưa gửi query của request đó tới DB.

### 12.2. Ba nguyên nhân pool active=max thường gặp

1. **Slow holders:** queries/transactions quá lâu hoặc bị DB locks khiến connections chưa được trả.
2. **Connection leak:** application quên close Connection/ResultSet/Statement hoặc giữ resource qua async lifecycle.
3. **Pool sizing mismatch:** concurrency và thời gian giữ connection quá lớn so với DB capacity/pool, dù query không bất thường.

Đôi khi còn có **downstream call bên trong transaction**: connection đã được checkout nhưng thread lại chờ HTTP API 15 giây; database session có thể hiện idle in transaction, chứ không chạy SQL. Đây là lý do không được suy active=20 nghĩa DB có 20 queries đang dùng CPU.

### 12.3. Hikari metrics

Tên metrics tùy Micrometer/exporter, nhưng logic cần:

| Metric logic | Ý nghĩa |
|---|---|
| active | Connections đang được mượn |
| idle | Connections rảnh |
| total | Tổng connections pool hiện có |
| pending | Callers đang chờ mượn |
| acquisition duration | Thời gian lấy Connection |
| usage/borrow duration | Thời gian giữ Connection |
| timeout count | Số lần chờ quá connectionTimeout |

So sánh borrow duration p95/p99 với query latency: nếu hold time rất cao nhưng DB query durations thấp, xem application đang giữ connection trong lúc chờ gì khác.

### 12.4. Connection leak và try-with-resources

Code dễ gây leak:

~~~java
Connection connection = dataSource.getConnection();
PreparedStatement ps = connection.prepareStatement(sql);
ResultSet rs = ps.executeQuery();
// Một exception ở đây có thể bỏ qua close nếu không dùng finally.
~~~

Một pattern an toàn hơn:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(sql);
     ResultSet rows = statement.executeQuery()) {

    while (rows.next()) {
        consumeRow(rows);
    }
}
~~~

Trong ví dụ code cần tồn tại biến sql, dataSource và hàm consumeRow theo app thực; đây là pattern cleanup, không phải chương trình standalone. Với Spring/JPA/Hibernate hoặc JTA, framework có thể sở hữu connection/transaction; **không gọi close thủ công lên một connection đang do transaction manager quản lý** nếu contract cấm. Mục tiêu là rõ resource ownership và release tại thời điểm đúng.

### 12.5. Leak detection chỉ là tín hiệu

HikariCP có leakDetectionThreshold để log cảnh báo khi một connection được giữ quá ngưỡng. **Cảnh báo không kết luận leak đã xảy ra:** một query dài hợp lệ cũng khiến connection bị mượn lâu. Bật với ngưỡng hợp lý ở staging/incident theo quyền, kiểm tra overhead và stack checkout; không để ngưỡng quá thấp gây log spam.

### 12.6. Tăng maximumPoolSize có nguy hiểm?

Có. Nếu DB đã quá tải, tăng pool từ 20 lên 100 có thể tạo thêm locks/queries, I/O và context switching; latency tổng thể tăng. Nếu DB max_connections còn thấp và nhiều services cùng kết nối, tăng một pool có thể làm service khác hết connection.

Quy trình đúng: đo **DB CPU/I/O/lock waits/connection limit**, pool acquisition latency, query hold time và request rate. Tăng pool chỉ khi có headroom và load test chứng minh cải thiện. Nhiều khi **giảm thời gian giữ connection** có giá trị hơn tăng số lượng.

### 12.7. Connection timeout không phải query timeout

~~~text
maximumPoolSize=20
connectionTimeout=2000 ms
~~~

Điều đó chỉ giới hạn thời gian một caller chờ lấy connection từ pool khoảng 2 giây (theo configuration Hikari). Khi đã có connection, query có thể kéo dài hơn nếu không có JDBC/statement/database timeout khác. Không đặt connectionTimeout=2s rồi cho rằng mọi HTTP request sẽ dưới 2s.

## 13. Transaction boundaries và giữ connection quá lâu

### 13.1. Anti-pattern: gọi HTTP downstream trong transaction

~~~text
POST /checkout
  -> BEGIN transaction
  -> SELECT ... FOR UPDATE
  -> call payment provider (20 seconds)
  -> UPDATE inventory
  -> COMMIT
~~~

Trong 20 giây chờ payment provider, transaction có thể giữ row locks và JDBC connection, làm mọi checkout khác chờ. Nếu client timeout và retry, hệ thống có thể lại giữ thêm sessions/connections và làm tăng nguy cơ duplicate payment nếu không có idempotency.

### 13.2. Hướng thiết kế an toàn

- Xác định ranh giới giao dịch nhỏ nhất bảo vệ tính đúng dữ liệu.
- Tránh network I/O chậm trong cùng DB transaction nếu architecture có thể tách.
- Dùng idempotency keys, state machine và outbox/inbox pattern khi workflow nhiều hệ thống.
- Đặt deadlines cho HTTP downstream và DB queries riêng.
- Tránh holding connection qua CPU-heavy serialization, file upload hoặc long polling.
- Khi rollback/cancel phải đóng tài nguyên và khôi phục transaction state đúng.

Không đơn giản “commit sớm” rồi thực hiện thanh toán mà không thiết kế invariant: tách transaction có thể gây oversell/duplicate business actions. Cần hiểu mô hình nhất quán và xác thực bằng test.

### 13.3. Spring @Transactional và self-invocation

Trong ứng dụng dùng Spring proxies, @Transactional thường được áp qua proxy; self-invocation trong cùng bean có thể không qua proxy, khiến transaction boundary khác dự kiến. Ngoài ra transaction propagation REQUIRES_NEW có thể mượn thêm connection khi connection bên ngoài còn giữ, làm pool cần headroom và có nguy cơ deadlock/pool starvation nếu concurrency cao.

Kiểm tra transaction manager thực, propagation, isolation, timeout, flush timing và cách framework cấp/trả connections. Không suy từ một annotation rằng connection đã trả ngay khi một method kết thúc nếu transaction bao ngoài vẫn còn.

### 13.4. Open Session in View và lazy loading

Với ORM/JPA, Open Session in View có thể giữ persistence context dài đến cuối request, và lazy-loading có thể phát SQL khi render view/serialize JSON. Điều này làm DB access diễn ra ở điểm operator không đoán trước. Một session mở không luôn đồng nghĩa connection đang được checkout toàn thời gian (phụ thuộc framework/connection handling mode), nên cần trace borrow/return thật.

Giải pháp là xác định truy vấn, fetch strategy và transaction boundaries có chủ đích; không gọi nhiều SQL bất ngờ trong response serialization.

## 14. PostgreSQL: phân biệt query chậm và query bị khóa

### 14.1. Đọc pg_stat_activity bằng quyền phù hợp

Với PostgreSQL và account được cấp quyền giám sát, dùng câu lệnh **chỉ đọc**:

~~~sql
SELECT pid,
       usename,
       application_name,
       state,
       wait_event_type,
       wait_event,
       now() - query_start AS query_age,
       now() - xact_start AS transaction_age,
       pg_blocking_pids(pid) AS blocking_pids,
       left(query, 160) AS query_excerpt
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY query_age DESC NULLS LAST;
~~~

Đây là query staging/incident mẫu, không phải lệnh cần chạy liên tục mỗi giây trên production. **query_excerpt có thể chứa dữ liệu/PII hoặc SQL literals**, nên hạn chế người xem, không xuất báo cáo công khai và có thể bỏ hẳn cột query khi chính sách bảo mật yêu cầu. PostgreSQL giới hạn dữ liệu quan sát được theo quyền; nếu account không được phép xem sessions khác, kết quả có thể thiếu thông tin.

### 14.2. Các cột nói gì?

| Cột | Ý nghĩa | Dễ hiểu sai |
|---|---|---|
| pid | Backend process ID trong PostgreSQL | Không phải JVM PID |
| state | active, idle, idle in transaction... | active không luôn đang dùng CPU |
| wait_event_type | Loại wait đang xảy ra: Lock, IO, Client... | NULL không chứng minh query nhanh |
| wait_event | Event cụ thể, thay theo version | Một event không nói toàn bộ timeline |
| query_start | Bắt đầu query hiện tại hoặc query cuối | Với state idle, có thể là query trước |
| xact_start | Thời điểm transaction hiện tại bắt đầu | Có thể NULL nếu không có transaction |
| pg_blocking_pids(pid) | Các backend PIDs đang chặn lock acquisition | Không phải danh sách mọi SQL liên quan |
| application_name | Tên client application do kết nối đặt | Dữ liệu phải được cấu hình/đối chiếu |

Với state=idle in transaction, backend có thể đang chờ app gửi command mới **vẫn giữ transaction/locks**. Đây là một trong những nguồn blockers rất nguy hiểm: user request hoặc background job đã mở transaction rồi bị kẹt ở HTTP downstream.

### 14.3. Không chỉ lọc state=active

Nếu bạn chỉ tìm những sessions active lâu, có thể bỏ sót session **idle in transaction** đang giữ khóa và chặn cả cụm. Hãy nhìn cả query_age, xact_start, wait_event_type và blockers. Thời gian query_age có thể khác transaction_age rất nhiều; transaction mở 30 phút có thể thực hiện SQL gần đây hoặc đang idle.

### 14.4. pg_blocking_pids tốt hơn tự ghép pg_locks thiếu chính xác

PostgreSQL cung cấp pg_blocking_pids để tìm blocker PIDs cho một backend đang chờ. Việc tự join pg_locks theo locktype, relation, mode có thể bỏ sót transactionid locks, fast-path locks hoặc thứ tự lock conflicts. Dùng pg_blocking_pids trước để phân loại nhanh; chỉ phân tích pg_locks sâu hơn khi thực sự cần và đủ hiểu cấu trúc.

### 14.5. Phân biệt nguyên nhân trong DB

| DB observation | Giả thuyết | Bước tiếp |
|---|---|---|
| active + Lock wait | Bị transaction khác chặn | pg_blocking_pids, xact_age blocker |
| active + IO wait | Chờ disk/storage read/write | DB storage latency, query plan |
| active, wait_event NULL, CPU cao | Query CPU-bound | EXPLAIN/pg_stat_statements trong môi trường phù hợp |
| idle in transaction lâu | App giữ transaction mở | Trace connection holder, transaction code |
| Nhiều sessions idle | Pool keep-alive bình thường hoặc overprovision | Pool metrics, DB connection budget |
| Session count gần max_connections | Quá nhiều pools/callers | Per-service max pool, DB limits |
| Network timeout từ JDBC, DB query không còn | Network partition/timeout/cancel | Socket metrics, query ID, retry policy |

Một số wait events hoặc semantics khác giữa PostgreSQL versions; luôn đối chiếu tài liệu version đang dùng.

## 15. Tìm blocker và xử lý database lock waits

### 15.1. Query mối quan hệ waiter → blocker

~~~sql
SELECT waiting.pid AS waiter_pid,
       waiting.application_name AS waiter_app,
       waiting.state AS waiter_state,
       waiting.wait_event_type AS waiter_wait_type,
       blockers.blocker_pid,
       blocking.state AS blocker_state,
       blocking.application_name AS blocker_app,
       now() - blocking.xact_start AS blocker_transaction_age
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL unnest(
    pg_blocking_pids(waiting.pid)
) AS blockers(blocker_pid)
LEFT JOIN pg_stat_activity AS blocking
    ON blocking.pid = blockers.blocker_pid
WHERE waiting.datname = current_database()
ORDER BY blocker_transaction_age DESC NULLS LAST;
~~~

Query chỉ đọc, nhằm xác định **ai đang bị chặn** và **blocker nào đang giữ transaction lâu**. Một backend có thể bị nhiều blockers; blocker hiện tại có thể lại đang chờ backend khác, tạo chuỗi blocker → waiter. Với prepared transactions hoặc parallel query, có chi tiết cần xem thêm trong tài liệu PostgreSQL; không coi mỗi wait một thread duy nhất.

### 15.2. Kết nối đúng Java request tới DB session

Có thể instrument app ghi nhận:

- Request ID/trace ID ngắn, không phải session token.
- DataSource pool name, application_name.
- PostgreSQL backend PID cho connection nếu driver hỗ trợ; có thể lấy bằng SELECT pg_backend_pid() trên **cùng connection** khi debug.
- Transaction start/end timestamps và SQL operation identifier.
- JDBC acquisition/borrow/usage durations.

Không chạy SELECT pg_backend_pid() trên một connection bất kỳ rồi gắn nó vào HTTP request khác. Với connection pool, backend PID chỉ liên quan **connection checkout hiện tại**, có thể được tái sử dụng bởi nhiều requests theo thời gian.

### 15.3. Không dùng pg_terminate_backend theo cảm tính

Một transaction đang giữ lock có thể thuộc payment/inventory migration hoặc hệ thống khác; hủy ngay có thể rollback công việc lâu, phá giao dịch đang chạy và gây retries/lock storms. Nếu cần can thiệp:

1. Xác định owner/application, blocker PID và transaction effects.
2. Kiểm tra đã có timeout/cancellation phù hợp hoặc có thể yêu cầu owner rollback/commit an toàn.
3. Nhận phê duyệt incident DBA/application owner.
4. Chọn biện pháp ít tác động nhất theo DB runbook.
5. Theo dõi backlog có giảm, pool connections có được release, HTTP p99 phục hồi không.

PostgreSQL có pg_cancel_backend (thường hủy query) và pg_terminate_backend (kết thúc session), nhưng chúng **không tương đương** và không phải lệnh đầu tiên cho mọi sự cố. Không đưa ra hướng dẫn kill tất cả sessions theo điều kiện state hoặc query age.

### 15.4. Lock timeout và statement timeout

Ví dụ policy trong một transaction PostgreSQL test:

~~~sql
BEGIN;
SET LOCAL lock_timeout = '1s';
SET LOCAL statement_timeout = '5s';
-- Các SELECT/UPDATE/INSERT thực tế, với bind parameters.
COMMIT;
~~~

Đây là ví dụ cấu hình transaction-scoped. SET LOCAL chỉ có tác dụng trong transaction hiện tại; không tự khiến Java HTTP request kết thúc ngay khi statement timeout. Khi server cancel statement, JDBC/framework phải xử lý exception, rollback transaction và trả error contract hợp lệ. Không đặt lock_timeout cao hơn hoặc bằng statement_timeout rồi cho rằng luôn có insight rõ về lock wait: statement timeout có thể nổ trước.

### 15.5. idle_in_transaction_session_timeout

PostgreSQL có timeout cho session idle nhưng vẫn mở transaction. Dùng như guardrail chống transaction bị bỏ quên, **không** dùng để thay application cleanup. Cần test tác động tới frameworks/long-running jobs và kết nối pool: server đóng session có thể khiến app gặp exception rồi phải loại connection lỗi khỏi pool.

### 15.6. Cơ chế deadlock ở DB

Khi hai transactions khóa tài nguyên theo thứ tự đối nghịch, PostgreSQL có thể phát hiện deadlock và abort một transaction. Điều đó khác với một request đang bị **long lock wait** mà không có cycle: DB không thể tự biết ứng dụng muốn chờ tối đa bao lâu nếu policy timeout không được đặt.

Chỉ retry transient concurrency errors khi transaction có thể retry an toàn, idempotency và deadline rõ. Không retry vô hạn một request client đã timeout rồi tạo thêm nhiều transaction.

## 16. Slow SQL: không phải mọi database wait đều do khóa

### 16.1. Các nguyên nhân thường gặp

- Query plan quét bảng lớn, index thiếu hoặc statistics stale.
- N+1 queries do ORM lazy loading.
- Disk latency, WAL/checkpoint pressure hoặc storage saturation.
- Connection setup/TLS/DNS/network bị chậm.
- Sort/hash/aggregation sử dụng memory quá ít, spill sang disk.
- DB CPU quá tải hoặc contention nội bộ khác.
- Vacuum/autovacuum, maintenance và long transactions ảnh hưởng throughput.

**Một thread Java đang ở socket read của JDBC không nói được query bị lock hay chậm do plan/I/O.** Phải xem PostgreSQL state/wait events và metrics.

### 16.2. EXPLAIN và rủi ro thực thi

EXPLAIN mô tả estimated plan; EXPLAIN ANALYZE **thực sự thực thi** câu lệnh và có thể gây writes/locks/CPU/I/O. Với SELECT nặng cũng có thể làm hệ thống chậm. Chỉ chạy EXPLAIN ANALYZE trên staging hoặc môi trường/transaction được DBA phê duyệt và hiểu side effects; không copy nguyên SQL update/delete production vào EXPLAIN ANALYZE một cách thiếu cân nhắc.

### 16.3. pg_stat_statements và sampling

Khi extension pg_stat_statements được bật bởi DBA, có thể xem aggregated query statistics để tìm fingerprints chậm, calls/mean/max durations; dữ liệu aggregation và reset windows có giới hạn. Dùng kết hợp DB query plans, lock waits và application traces; không dùng SQL literal containing PII trong exported dashboards.

### 16.4. N+1 trong Servlet request

Một GET /orders tưởng chỉ làm một query nhưng ORM lặp qua 100 orders và fetch items từng đơn, tạo 101 queries. Under low load mỗi query 3 ms, tổng có thể chấp nhận; khi DB latency tăng, tổng request time tăng theo số queries và Tomcat workers bị giữ lâu.

Đo SQL count/request và durations qua instrumentation, dùng batch fetch hoặc query phù hợp, không chỉ tăng maxThreads. Query optimization cần giữ đúng data access boundaries và tránh over-fetch/DB memory spikes.

### 16.5. Đừng sửa slow SQL bằng pool lớn hơn

Khi một query chậm 10s do index thiếu, tăng pool size có thể khiến nhiều cùng loại queries chèn lên DB, tăng I/O contention và kéo request time dài hơn. Ưu tiên sửa query/index/batch size, giảm concurrent demand và có admission control; chỉ chỉnh pool sau load test chứng minh DB headroom.

## 17. Ứng dụng chờ hệ thống downstream chứ không phải DB

Không phải mọi request treo đều liên quan SQL. Một Servlet có thể gọi HTTP payment service, Redis, message broker hoặc file system NFS:

~~~text
http-nio-exec-41 -> HttpClient.send()
                   -> Socket read / SSL read
                   -> Waiting for remote response
~~~

Nếu downstream không có connection/read/total timeout, worker có thể bị giữ vô hạn trong một số failure modes. Nếu application còn giữ JDBC transaction trong lúc gọi downstream, nó làm pool/DB lock starvation nghiêm trọng hơn.

### 17.1. Metrics nên có

- Outbound HTTP connection acquisition, connect, TLS handshake, response wait durations.
- Request timeout/cancellation/error rates theo dependency.
- Circuit breaker state, bulkhead concurrency, retry attempts, retry budgets.
- Connection pool active/pending của HTTP client (khác JDBC pool).
- Distribution of downstream duration by endpoint và trace span.

### 17.2. Retry có thể biến sự cố nhỏ thành lớn

Client timeout sau 5 giây nhưng retry ngay 3 lần; mỗi attempt tạo request/DB work mới và không hủy attempt trước. Dưới traffic cao, retries nhân tải làm nghẽn nhiều hơn. Cần deadline propagation, bounded retries, exponential backoff/jitter và idempotency; không retry các POST tạo tác động không đảo ngược nếu chưa có design chống trùng.

### 17.3. Circuit breaker khác bulkhead

Circuit breaker giới hạn các calls tới một dependency đang lỗi dựa trên failures/latency; bulkhead giới hạn số concurrent calls/threads/permits dành cho một nhóm công việc để bảo vệ phần còn lại. Có thể cần cả hai, nhưng phải test fail-fast status và không để infinite queue.

### 17.4. Thread dump cũng có thể chỉ ra file/I/O

Một thread đang chờ file lock, DNS resolution, SSL handshake, NFS read hoặc slow disk có thể làm request treo với CPU thấp. Khi đã loại trừ DB pool và Java locks, xem OS socket/file metrics, driver/library stack và network path. Không cố ép mọi sự cố vào ba nguyên nhân đầu tiên chỉ vì tên bài.

## 18. Thiết kế timeout theo ngân sách end-to-end

### 18.1. Một deadline chung và các timeout cục bộ

Giả sử API reservation đặt deadline ứng dụng 8 giây trong môi trường ví dụ. Một thiết kế khái niệm:

~~~text
Client timeout:             12s
Proxy upstream timeout:     10s
Application total deadline:  8s
JDBC acquire timeout:        0.8s
SQL statement timeout:       3s
Outbound API timeout:        3s
Response/other budget:       phần còn lại
~~~

Các ngưỡng là **ví dụ để hiểu thứ tự ngân sách**, không phải khuyến nghị chung. Thực tế SQL và HTTP API có thể chạy tuần tự hoặc song song, overhead thay đổi, và một timeout của một call có thể bắt đầu khi request đã tiêu tốn phần lớn total deadline. Cần tính **remaining time** và không cho bước sau dùng full timeout bất chấp tổng deadline đã gần hết.

### 18.2. Những điều timeout phải bảo đảm

- Không giữ worker/thread/connection vô hạn vì downstream không phản hồi.
- Không trả “success” nếu transaction đã rollback hoặc operation chưa xác định.
- Có cách cancel/bỏ công việc còn chạy sau khi caller đã timeout.
- Có cleanup trong finally và rollback transaction theo đúng ownership.
- Có status/error code nhất quán để clients quyết định retry.
- Không tạo retry storm hoặc duplicate side effects.

**Timeout không bảo đảm tự động rollback cả workflow.** Một remote payment API có thể đã xử lý giao dịch dù client local nhận timeout. Dùng idempotency và reconciliation để xác định kết quả trước khi retry.

### 18.3. JDBC và database layers

Trong Java JDBC, Statement.setQueryTimeout(...) thường đặt thời gian tối đa query theo đơn vị giây khi driver hỗ trợ. JDBC connection acquisition timeout thuộc pool riêng; socketTimeout/connectTimeout thuộc driver; statement_timeout/lock_timeout là policies bên PostgreSQL. Cách một driver thực hiện cancellation, reconnect và transaction state cần kiểm tra theo phiên bản.

Không tự suy rằng gọi Statement.cancel chắc chắn SQL dừng ngay hoặc DB transaction đã rollback. Khi driver/network không thể nhận ACK của cancel, app cần xử lý outcome không xác định và không dùng connection lỗi trở lại pool nếu đã bị hỏng.

### 18.4. Tomcat Servlet async timeout

~~~java
AsyncContext async = request.startAsync();
async.setTimeout(5000); // milliseconds
~~~

Đây là snippet đặt trong Servlet đã cấu hình asyncSupported, không phải solution đầy đủ. Phải đăng ký AsyncListener và bảo đảm complete/dispatch/error response theo contract; timeout event không tự bảo đảm application task bị hủy. Với synchronous doGet/doPost, asyncTimeout của Connector **không** biến thành tổng request deadline.

### 18.5. Khi proxy timeout ngắn hơn app

Nếu proxy trả 504 ở 30 giây còn app cho query chạy 120 giây, những request đã mất khách hàng vẫn chiếm DB connections. Giải pháp là thiết kế inner timeout/deadline thấp hơn outer deadline với đủ budget cho response propagation, và chủ động cancel work khi điều kiện cho phép. Không tăng proxy timeout lên 120 giây như giải pháp đầu tiên cho mọi sự cố: nó giữ client connections lâu và có thể làm tải tệ hơn.

### 18.6. Timeout và transaction retry

Nếu transaction bị rollback vì lock timeout/serialization failure, retry có thể hợp lý với một operation idempotent và có retry budget. Retry **toàn bộ transaction** khi cần đảm bảo snapshot/lock state mới, không chạy lại chỉ câu SQL cuối giữa transaction đã abort. Với HTTP request đã gần deadline, return fail-fast/pending state có thể phù hợp hơn retry tiếp.

## 19. Biện pháp giảm tác động khi đang incident

### 19.1. Ưu tiên bảo toàn năng lực phục vụ

Tùy nguyên nhân và quyền vận hành:

1. Dừng/giới hạn các background jobs hoặc traffic source làm tăng request queuing.
2. Bật/điều chỉnh rate limiting ở ingress hoặc admission control để hạn chế overload.
3. Bảo vệ endpoints quan trọng bằng bulkheads/queues có giới hạn.
4. Rollback release/config nghi gây lock contention hoặc query regression.
5. Drain một node lỗi khỏi LB khi cụm còn đủ capacity và có phương án session state.
6. Khôi phục database blocker theo runbook DBA khi đã xác minh tác động giao dịch.

Không đồng thời restart toàn bộ Tomcat cluster và kill hàng loạt DB connections. Những thao tác này có thể phá dữ liệu đang xử lý, làm mất session và gây connection storm khi các nodes trở lại.

### 19.2. Tại sao thêm worker threads có thể làm xấu hơn

Nếu 200 workers đều chờ 20 JDBC connections, tăng maxThreads lên 400 cho phép 200 request khác bước vào và chờ thêm. Queue length, memory, timeout và retries có thể tăng; DB vẫn có 20 active connections. Tăng threads chỉ hợp lý khi workers là bottleneck độc lập, downstream có capacity và load test chứng minh lợi ích.

### 19.3. Tại sao tăng JDBC pool cũng có thể làm xấu hơn

Nếu 20 DB connections đang bị locks do một transaction không commit, tăng lên 100 có thể tạo nhiều waiters phía DB, tăng số backend và pressure. Hãy xử lý blocker/transaction lifetime trước; sau đó mới đánh giá pool size với DB headroom.

### 19.4. Khi nào restart Tomcat có ích?

Restart có thể giải phóng local locks, leaked resources hoặc một state hỏng trong JVM, nhưng nó cũng **xóa thread dumps/stack evidence**, kết thúc in-flight work, mất local HttpSession và gây connection re-establishment. Nếu một blocker ở database vẫn còn hoặc client retries không đổi, hệ thống có thể lại bão hòa ngay sau restart.

Khi phải restart:

- Có duyệt incident và được phép trên node đó.
- Thu tối thiểu thread dump/pool/DB evidence trước nếu khả thi.
- Drain traffic và cân nhắc session affinity/HA.
- Restart **một node** rồi xác minh readiness/SLO trước khi tiếp tục.
- Kiểm tra DB workload và connection count sau restart.

Không tự bật Restart=always như cách chữa application deadlock: process bị kẹt vẫn có thể active, systemd không tự phát hiện “request không tiến lên” nếu thiếu watchdog/health logic phù hợp.

### 19.5. Cân nhắc breaker/fail-fast thay vì queue vô hạn

Một queue nhận vô hạn công việc trong lúc dependencies down có thể khiến p99 tăng tới phút, sau đó OOME. Giới hạn in-flight concurrency, queue bounded và trả 429/503 theo hợp đồng có thể tốt hơn giữ 10.000 requests không thể hoàn thành. Nhưng backpressure policies cần phân loại endpoints ưu tiên và tránh làm mất các tác vụ bắt buộc đã được chấp nhận.

### 19.6. Bảo vệ tính đúng dữ liệu khi giảm tải

Đừng drop/abort một payment/order request nếu application đã cam kết xử lý và không có cơ chế trạng thái để khách hàng tra cứu sau. Với giao dịch quan trọng, có thể trả 202 với durable job ID rồi thực hiện bất đồng bộ, hoặc trả lỗi cho request chưa được tiếp nhận. Quyết định thuộc workflow/business semantics, không phải một tham số Tomcat đơn lẻ.

## 20. Servlet async, virtual threads và các giới hạn mới

### 20.1. Async không tự làm SQL nhanh hơn

Servlet async cho phép rời khỏi request thread sau startAsync và sau này complete/dispatch response. Nhưng nếu chạy JDBC blocking trên một Executor nhỏ, vẫn có khả năng nghẽn chính Executor đó. Nếu async task không complete, request giữ resources và có thể hết timeout.

Ví dụ luồng:

~~~text
Tomcat request worker
  -> startAsync()
  -> submit task to background executor
  -> worker returns

Background task
  -> JDBC getConnection()
  -> execute SQL
  -> async.complete()
~~~

Cần kiểm soát background executor size, task queue, cancellations và database pool. Không triển khai CompletableFuture.supplyAsync mặc định trên common ForkJoinPool rồi cho rằng nó phù hợp mọi blocking JDBC workload; đo contention với những tasks khác đang dùng chung pool.

### 20.2. Async timeout và cancellation

Khi client đóng kết nối hoặc async request timeout:

- Servlet container có thể phát event cho AsyncListener.
- Application task có thể còn chạy nếu không được cancel/interrupt.
- JDBC statement có thể cần timeout/cancel riêng.
- Connection/transaction phải release ngay khi workflow thực sự kết thúc.

Không coi AsyncContext.complete() là tương đương cancel một DB query đang giữ lock; chúng là hai thao tác ở hai tầng khác nhau.

### 20.3. Virtual threads giải quyết loại giới hạn nào?

Trên Java 21+, Tomcat 10.1 hỗ trợ StandardVirtualThreadExecutor. Virtual threads giúp giảm chi phí **platform thread per blocking request** trong các trường hợp JVM có thể unmount virtual thread khỏi carrier khi blocking. Nhưng:

- JDBC pool vẫn hữu hạn.
- DB vẫn có giới hạn connections/CPU/locks.
- Một lock/transaction sai vẫn có thể treo hàng nghìn virtual threads.
- Heap/object allocations, per-request state và queueing vẫn tồn tại.
- Native/blocking operations, synchronized pinning và thread-local-heavy code có thể làm giảm lợi ích (mức hỗ trợ/thay đổi theo JDK version).

Nếu chỉ theo dõi số OS threads sau khi chuyển sang virtual threads, có thể bỏ sót hàng nghìn virtual tasks đang chờ. Dùng structured telemetry, JFR và virtual-thread-aware diagnostics theo JDK đang chạy.

### 20.4. Pinning và JDK version

Trong một số JDK phiên bản đầu hỗ trợ virtual threads, blocking trong synchronized/native sections có thể pin carrier threads; những bản JDK sau có thể thay đổi behavior. Không viết một câu khẳng định pinning luôn xảy ra trên mọi JDK, cũng không dùng kết quả Java 21 áp y nguyên cho Java 25+; kiểm tra JDK release notes và công cụ của đúng JVM.

### 20.5. Một phép thử đúng với virtual threads

So sánh platform-thread Executor và virtual-thread Executor trên staging với:

- Cùng Tomcat patch/JDK và WAR behavior, chỉ đổi Executor mode.
- Cùng JDBC maximumPoolSize, DB latency/locks.
- Cùng RPS distribution và timeout policy.
- CPU/RSS/heap, number of active virtual tasks, carrier thread usage và p99.

Nếu DB pool pending vẫn tăng và p99 không cải thiện, điều đó hợp lý: bottleneck nằm ở DB/lock, không nằm ở chi phí platform threads.

### 20.6. Không bỏ yêu cầu giới hạn đồng thời

Virtual threads rẻ hơn platform threads không đồng nghĩa mở vô hạn simultaneous requests. Dùng Semaphore/bulkhead, connection pool và rate limiting để bảo vệ downstream; hiểu rằng Semaphore.acquire cũng có thể tạo hàng đợi virtual tasks lớn nếu không có admission control ở tầng trước.

## 21. Phân biệt CPU-bound, GC pauses và wait-bound

### 21.1. CPU thấp không chứng minh JVM khỏe

Một process Tomcat có CPU trung bình 10% nhưng toàn bộ 200 HTTP workers đang chờ database có thể không phục vụ request mới. Ngược lại, CPU 95% và high throughput có thể là tải thực hợp lệ, dù p99 vẫn cần được kiểm tra. Phải đọc CPU cùng:

- Busy workers và executor queue.
- DB pool pending/active.
- Thread dumps/JFR wait and CPU samples.
- JVM GC pauses và heap after-GC.
- Downstream latency, DB query wait events.
- Host CPU throttling/steal và kernel scheduler pressure.

**Không xử lý tất cả high CPU bằng tăng maxThreads.** Nếu request đang CPU-bound, thêm threads có thể tăng context switching và latency.

### 21.2. Stop-the-world GC có thể giống “cả JVM treo”

Khi GC stop-the-world pause lớn, nhiều Java threads tạm dừng cùng lúc, HTTP requests tăng latency đột ngột. Dấu hiệu:

- GC logs/JFR có long pause tại thời điểm p99 spike.
- CPU/heap/allocation rate thay đổi tương ứng.
- Thread dumps chụp ngoài pause có thể không cho thấy lock/DB waits kéo dài.
- JDBC pool chưa chắc pending cao trước sự kiện.

Thu GC logs với cùng timestamp/tracing. Phân biệt GC root cause do heap pressure, session objects, allocations, large responses hoặc native memory; không tăng -Xmx bằng đúng container limit mà thiếu Metaspace/direct/thread memory headroom.

### 21.3. CPU throttling của container/cgroup

Nếu JVM chạy trong Kubernetes/container có CPU limits thấp, Tomcat có thể bị throttled và mọi request mất nhiều wall-clock time dù logic vẫn tiến. Dấu hiệu có thể là CPU usage bị chặn gần quota, throttling metrics tăng, p99 cao nhưng DB waits không nổi bật. Không coi Thread.State.RUNNABLE nhiều là deadlock.

### 21.4. OS swapping và native memory

Swap pressure, disk I/O cao, page faults, native thread exhaustion hoặc file descriptor exhaustion cũng làm requests chậm/treo. Kiểm tra cùng với Tomcat logs/JVM metrics, nhưng tránh dùng một command gây scan/copy toàn memory trong lúc production gần OOM. Heap dumps có thể lớn và chứa PII; chỉ thu khi có quyền, đủ disk và giá trị chẩn đoán.

### 21.5. Cân nhắc CPU profiling so với thread dumps

- Thread dump: phù hợp để thấy call stacks/waits/lock contenders tại thời điểm chụp.
- JFR: phù hợp xem events/samples theo thời gian, allocation, monitor, socket.
- CPU profiler: phù hợp xác định methods chiếm CPU, có overhead và quyền cần xét.
- DB query plan: phù hợp xác định chi phí SQL, không trả lời việc Java đang BLOCKED.

Mỗi công cụ giải quyết **một câu hỏi riêng**. Không dùng heap dump như giải pháp đầu tiên khi có bằng chứng rõ một JDBC connection pool đang pending.

## 22. Sizing bằng Little's Law và thời gian giữ tài nguyên

### 22.1. Công thức trung bình

Trong một hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- L: số công việc trung bình đang trong hệ.
- λ: throughput hoàn tất trung bình theo số công việc/giây.
- W: thời gian mỗi công việc nằm trong hệ, tính bằng giây.

Little's Law không dự đoán trực tiếp p99, và chỉ nên áp vào trạng thái đo ổn định với định nghĩa cùng boundary. Với request được xử lý qua hệ có retries/queues, số requests trong hệ và throughput phải được định nghĩa rõ.

### 22.2. Ví dụ worker budget

Giả sử một Tomcat có 200 worker threads, mọi requests đều synchronous và mỗi request **giữ worker trung bình** 200 ms; giới hạn throughput lý tưởng do worker occupancy xấp xỉ 200/0,2 = 1.000 requests/s, trước khi xét CPU/DB/network. Nếu dependency chậm làm thời gian giữ worker tăng thành 5 giây, giới hạn lý tưởng giảm còn 200/5 = 40 requests/s.

| Thời gian giữ worker (avg) | 200 workers — lý tưởng request/s |
|---:|---:|
| 0,2 giây | 1.000 |
| 1 giây | 200 |
| 5 giây | 40 |
| 10 giây | 20 |

Đây là **ước lượng upper bound đơn giản**, không phải capacity đo thật: app có nhiều endpoints, CPU/GC, async, keep-alive, queueing, context switching và database pools. Khi tải đến gần giới hạn, queueing latency/p99 thường tăng trước khi hệ thống đạt một throughput lý tưởng.

### 22.3. Ví dụ pool JDBC 20 connections

Nếu mỗi request giữ connection trung bình 0,4 giây, 20 slots có khả năng phục vụ khoảng 50 checkouts/giây ở giới hạn lý tưởng do connection occupancy. Nếu hold duration tăng lên 2 giây vì lock waits, giới hạn chỉ còn khoảng 10 checkouts/giây.

~~~text
JDBC max pool 20
Before: checkout hold 0.4s -> theoretical 50/s
After:  checkout hold 2.0s -> theoretical 10/s
Incoming demand: 60/s
Result: growing pending queue / timeouts unless admission control
~~~

Không suy rằng tăng pool size lên 120 là solution: DB có thể chỉ xử lý được 10/s do lock contention. Tìm tại sao hold duration tăng và bảo vệ queue trước.

### 22.4. Queue length và tail latency

Nếu λ vượt service capacity trong một khoảng, backlog tích lũy. Chờ trong queue có thể làm deadline hết **trước khi request bắt đầu Servlet**, trong khi CPU thấp. Một queue “không giới hạn” chỉ dời failure từ request rejection sang timeout/OOME. Chọn bounded queue theo maximum acceptable latency, arrival burst và retry budget, không chỉ theo số tasks tối đa bộ nhớ còn chứa được.

### 22.5. Cách sizing đúng với workload nhiều loại

Không lấy một average duration chung cho:

- GET health 2 ms.
- GET items 100 ms.
- POST checkout 1–3 s.
- Long-polling 30 s.
- File upload/download dài nhiều giây.

Tách bằng endpoint class, synchronous vs async, downstream resource class và p95/p99 hold durations. Một nhóm requests chậm hiếm nhưng giữ connection 60 giây có thể chi phối pool starvation dù overall average latency còn đẹp.

### 22.6. Đo trước và sau khi sửa

Trước sửa: λ, W, busy workers, pending DB pool, SQL wait durations, DB blockers và p99. Sau sửa: cùng workload, cùng phiên bản runtime và query data distribution, thêm failure injection để chứng minh timeout/backpressure. Không kết luận thành công chỉ vì lần thử sau có ít traffic hơn.

## 23. Dashboard và cảnh báo phục vụ điều tra

### 23.1. Một dashboard phải thấy cả chuỗi

~~~text
USER / EDGE
  RPS • 499/502/503/504 • p50/p95/p99 • in-flight • retries
TOMCAT
  Busy workers / max • queue • connection count • errors
APPLICATION
  Endpoint duration • Java lock waits • downstream spans
JDBC POOL
  Active / idle / pending • borrow duration • acquisition timeout
DATABASE
  Active/idle in transaction • blockers • locks • IO/CPU
JVM / HOST
  CPU • GC pauses • after-GC heap • RSS • native threads
~~~

Panel nên có labels version, node, Context/app, poolName và DB service. Không tổng hợp mọi pools thành một con số nếu chúng phục vụ nhiều DataSources khác nhau. Đối với multiple JDBC pools, pool A có thể hết connection trong khi pool B rảnh.

### 23.2. Metrics cần instrument ngoài Tomcat mặc định

Tomcat JMX có request/thread metrics nhưng **không tự ghi chi tiết transaction/SQL durations hoặc Java lock wait của từng business operation**. Application nên instrument:

- Request duration và in-flight theo route template, không dùng raw user ID trong labels.
- JDBC pool acquire/usage time, active/idle/pending.
- SQL logical operation duration, timeouts, retries (không gắn query literals làm labels).
- Wait time cho application locks/semaphores.
- Outbound HTTP dependency name/response status/timeout.
- Transaction duration, rollback, deadlock/lock timeout counters.

Cardinality quá cao (label theo request ID, user ID, full URL) có thể làm metrics backend quá tải, tạo sự cố mới. Request IDs nên nằm trong traces/logs có sampling.

### 23.3. PromQL mẫu với metrics do ứng dụng tự khai báo

Những tên dưới đây là **ví dụ custom metrics**, không phải metric mặc định của Tomcat/Hikari:

~~~promql
# Request p99 theo route; yêu cầu histogram đã được instrument
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(inventory_http_request_duration_seconds_bucket[5m])
  )
)
~~~

~~~promql
# Số request đang xử lý theo pod
sum by (instance) (
  inventory_http_inflight_requests
)
~~~

~~~promql
# Số lần JDBC acquisition timeout / giây
sum by (pool) (
  rate(inventory_jdbc_acquire_timeout_total[5m])
)
~~~

Nếu exporter không có các metrics đó, PromQL sẽ trả No data. **No data không đồng nghĩa không có timeout.** Cần xác định exporter, metric names/units/labels đúng runtime; đối với Hikari Micrometer có thể có tên chuẩn hóa khác tùy registry/version.

### 23.4. Alert theo tác động

| Alert class | Trigger logic gợi ý | Hành động |
|---|---|---|
| Page — user impact | p99/timeout/5xx vượt SLO bền vững | Incident response, mitigate traffic |
| Warning — worker saturation | Busy workers gần max + queue tăng | Thread dump, downstream waits |
| Warning — JDBC starvation | Active=max, idle=0, pending tăng | Identify holders, DB blockers |
| Warning — DB lock waits | wait_event_type=Lock tăng, long transactions | DBA/app investigation |
| Warning — deadlock | SQLSTATE 40P01 hoặc JVM deadlock found | Retry correctness, lock order review |
| Warning — resource | GC pause/RSS/cgroup/fd gần limit | JVM/OS capacity investigation |
| Warning — telemetry | Exporter/JMX data missing | Restore observation, no false PASS |

Đặt ngưỡng theo baseline/SLO và kết hợp nhiều tín hiệu. Đừng page chỉ vì active=max trong 1 giây khi pool có thể hoạt động bình thường dưới burst và không có pending/latency. Alert phải có owner, runbook, suppression window và kiểm soát no-data.

### 23.5. Traces có thể chỉ ra critical path

~~~text
POST /reservations        12.5s
  authentication          0.02s
  deserialize body        0.01s
  borrow JDBC             0.50s
  SELECT FOR UPDATE       10.8s (DB wait Lock)
  write response          0.01s
  remaining overhead      ...
~~~

Không cộng durations của những spans chạy song song như thể tất cả tuần tự. Một trace có thể lấy mẫu và không cover mọi requests; cần histogram/metrics để đánh giá population. SQL statement names nên được sanitized; không log thẻ thanh toán/token/PII vào traces.

## 24. Thực hành staging: tạo một request bị kẹt có kiểm soát

Thực hành này dành cho **Tomcat, database và dữ liệu giả trong môi trường cô lập**. Không cố giữ lock trên database production, chặn mạng chung hay tải quá capacity của máy người khác. Giới hạn số requests/threads, đặt deadline và có phương án cleanup.

### 24.1. Mô hình lab

~~~mermaid
flowchart LR
    L[Bounded HTTP load client] --> T[Tomcat staging: inventory.war]
    T --> H[HikariCP max=4]
    H --> PG[PostgreSQL test DB]
    T --> OBS[JMX + thread dumps + app logs]
    PG --> DBS[pg_stat_activity + pg_blocking_pids]
~~~

**Bài lab đặt pool nhỏ có chủ ý**, không copy max=4 sang production. Tomcat có thể dùng Executor riêng với maxThreads=20 trên staging để quan sát rõ saturation từ vài requests, nhưng chỉ đặt qua cấu hình test đã được quản lý và có giới hạn.

### 24.2. Chuẩn bị endpoints có kiểm soát

Gợi ý có một controller/Servlet test-only cung cấp:

- GET /lab/fast: trả ngay, không gọi DB.
- GET /lab/db-read: SELECT đơn giản trên DB test.
- GET /lab/db-hold?duration=...: giữ connection trong một khoảng tối đa nhỏ có quota.
- GET /lab/lock-wait: truy vấn một row đang bị khóa bởi transaction của test.

**Không đưa các endpoint cố tình giữ lock/connection vào WAR phát hành production** hoặc expose ngoài private staging. Tham số duration phải validate giới hạn cứng; tuyệt đối không cho người dùng tự chọn sleep vô hạn.

### 24.3. Lab A — baseline khỏe

1. Khởi động Tomcat/DB test, xác minh readiness.
2. Gửi 1 request/giây đến /lab/fast và /lab/db-read.
3. Ghi p95, workers busy, JDBC active/idle/pending, PostgreSQL state.
4. Chụp một thread dump để thấy idle workers ở executor getTask.

Kỳ vọng: ít pending, latency thấp, ThreadPool có spare workers; thread dumps không có nhiều requests giữ JDBC hoặc Java locks kéo dài.

### 24.4. Lab B — pool starvation không có DB slow query

Trong một fixture riêng, giữ cả 4 JDBC connections trong một thời gian **giới hạn**, không thực hiện SQL trong lúc giữ. Gửi thêm vài requests tới /lab/db-read. Quan sát:

- Hikari active=4, idle=0, pending tăng.
- Thread dump của callers mới ở HikariPool.getConnection.
- PostgreSQL có thể thấy nhiều sessions idle hoặc idle in transaction tùy code.
- HTTP latency tăng dù CPU/DB query CPU thấp.

Khi holder release connections, pending và latency phải hạ. Kết luận từ case này: **pool starvation có thể do app giữ connection** ngay cả khi database không có slow query.

### 24.5. Lab C — PostgreSQL lock wait

Dùng database test với một row giả, tạo transaction A cập nhật row và giữ chưa commit trong thời gian được giới hạn; transaction B cố cập nhật cùng row. Thu pg_stat_activity/pg_blocking_pids và thread dumps.

~~~sql
-- Session A trên DB test:
BEGIN;
UPDATE inventory_test
SET reserved = reserved + 1
WHERE id = 100;
-- Giữ transaction có kiểm soát trong vài giây; sau đó ROLLBACK.
ROLLBACK;
~~~

~~~sql
-- Session B trên DB test, chạy khi A chưa ROLLBACK:
BEGIN;
SET LOCAL lock_timeout = '2s';
UPDATE inventory_test
SET reserved = reserved + 1
WHERE id = 100;
ROLLBACK;
~~~

Đoạn SQL minh họa cần bảng/row test tồn tại; không chạy trực tiếp trong cùng một psql session vì nó không tạo contention. Khi lock_timeout kích hoạt, transaction B có thể chuyển sang trạng thái aborted; ROLLBACK là cleanup đúng. **Không tạo transaction mở vô hạn**: thiết kế harness có finally và deadline cưỡng chế, đảm bảo rollback.

### 24.6. Lab D — Java monitor contention

Tạo một test-only singleton có một synchronized section tối đa 2 giây, gửi 5 concurrent requests. Chụp thread dumps, xác định owner/contenders, đối chiếu wall-clock latencies và CPU thấp. Sau đó thay thiết kế để giảm thời gian giữ lock mà vẫn bảo vệ invariant; đo lại p99.

Không để synchronized sleep không giới hạn hay tạo một Java deadlock không thể recover trong Tomcat service chung. Nếu muốn luyện phát hiện deadlock thực sự, dùng **JVM test process riêng có timeout/kill cleanup được quản lý**, không chạy trên node đang phục vụ traffic.

### 24.7. Lab E — hủy request và cleanup

Đặt client timeout ngắn hơn thời gian xử lý cố ý, hủy connection của một request và kiểm tra:

- JDBC statement/connection có được giải phóng sau deadline đúng không?
- App có tiếp tục chạy “zombie work” một thời gian vô hạn không?
- Có duplicate side effects nếu client retry?
- Servlet AsyncContext được complete/cancel theo policy?
- Pool pending/worker busy có trở về baseline không?

Nếu test client timeout mà server vẫn tiếp tục xử lý, đừng chỉ tăng client timeout; cần thiết kế cancellation/idempotency/transaction lifecycle phù hợp.

### 24.8. Lab F — kiểm chứng thay đổi

Chọn một fix duy nhất: thêm timeout cho JDBC acquisition, giảm thời gian giữ lock, giới hạn queue, hoặc sửa transaction scope. Chạy lại cùng workload; so:

| Chỉ số | Trước sửa | Sau sửa cần quan sát |
|---|---|---|
| p95/p99 request | Cao khi lock/pool saturated | Giảm hoặc fail-fast đúng |
| Busy workers | Sát max kéo dài | Trở về headroom |
| JDBC pending | Tăng dần | Bounded/zero khi ổn |
| DB blockers | Long blocker | Được resolve/giới hạn |
| Errors | 504/timeouts mơ hồ | Contract rõ với owner |
| Cleanup | Connections/threads còn giữ | Release đúng khi timeout |
| Business state | Có khả năng ghi trùng/lost update | Đúng invariant/idempotency |

**Không kết luận PASS chỉ vì request nhanh hơn sau khi bỏ bớt validation hoặc transactional safety.** Mục tiêu là đúng nghiệp vụ trong giới hạn thời gian và tài nguyên.

## 25. Ma trận thử nghiệm và tiêu chí chấp nhận

Một kế hoạch kiểm thử không thể chỉ có happy-path 200. Những trường hợp sau giúp xác nhận recovery và tính đúng sau khi sửa thread/pool/DB bottleneck.

| Kịch bản | Tín hiệu đầu vào | Kỳ vọng và evidence |
|---|---|---|
| Bình thường | Request rate thấp | Busy headroom, pool pending=0, p99 trong SLO |
| Short burst | Tải tăng có giới hạn | Queue bounded, p99/rejection theo policy |
| JDBC slow query | SQL trả chậm trong staging | Statement timeout/cleanup, clear error contract |
| JDBC pool exhausted | Active=max, idle=0 | Acquisition timeout, không giữ worker vô hạn |
| Leaked connection fixture | Một resource không đóng trong test riêng | Detect borrow duration, cảnh báo, teardown |
| Java lock contention | Nhiều requests cùng monitor | Owner/contenders xác định qua dumps |
| Java deadlock | JVM test process riêng | Tool phát hiện trong phạm vi hỗ trợ, có cleanup |
| PostgreSQL row lock wait | Session A giữ row, B chờ | pg_blocking_pids, lock_timeout/rollback |
| PostgreSQL deadlock | Hai transactions lock ngược thứ tự | SQLSTATE 40P01, retry toàn transaction có giới hạn |
| DB idle in transaction | App mở transaction rồi chờ downstream | Transaction age, owner được nhận diện |
| Downstream HTTP timeout | Stub chậm/không phản hồi | Timeout, cancel, bulkhead, idempotency |
| Proxy timeout | Proxy hạn trước app | Không để orphan JDBC work kéo dài |
| Client disconnect | Hủy connection giữa response | Resource cleanup, không leak threads |
| Servlet async timeout | Async task không trả trong deadline | Listener/error/complete behavior |
| Memory/GC pressure | Load bounded với size distribution | Không nhầm GC pause với DB lock |
| Executor saturation | Busy=max, pending queue tăng | Backpressure/reject minh bạch, bảo vệ core endpoints |
| Rolling deploy | Node đi xuống có in-flight work | Draining, request cancellation, session behavior |

### 25.1. SLO và tính đúng nghiệp vụ đi cùng nhau

Ví dụ một checkout API có SLO p99 dưới 2 giây nhưng bắt buộc đảm bảo không đặt hai đơn cho cùng một idempotency key. Việc giảm lock timeout có thể trả lỗi nhanh hơn, nhưng không đạt yêu cầu nếu client retry làm nhân đôi đơn hàng. Vì vậy gate cần cả performance **và business correctness assertions**.

### 25.2. Tái hiện dưới tải kiểm soát

Khi test pool/thread starvation, phải ghi workload composition, concurrency, request rate, DB data size, versions, timeout policy và server resource limits. Giữ số concurrent requests đủ nhỏ để không vượt quota staging; không tái hiện bằng cách mở hàng nghìn socket trên shared production service.

### 25.3. Phân biệt lỗi do test harness

Một CI failure có thể do test DB container không chạy, Docker memory thấp, port collision hoặc leak từ fixture trước. Không kết luận app đã deadlock nếu chưa phân biệt “Tomcat target chưa start” với “request đã vào Servlet nhưng bị khóa”. Harness failure vẫn phải được khắc phục trước khi báo test PASS.

## 26. Incident runbook production: từ phát hiện đến phục hồi

### 26.1. Pha 1 — xác nhận customer impact và thời gian

1. Mở incident theo severity/SLO được định nghĩa.
2. Ghi start time/timezone, cluster/node/tenant/endpoints bị ảnh hưởng.
3. So sánh proxy/client timeouts, Tomcat busy/queue, DB pool active/pending, DB wait events.
4. Xác nhận có deploy/config/DB migration/traffic spike ở cùng thời điểm.
5. Chọn một request trace/log correlation để theo từ client tới DB.

Đừng giả định 504 là do database nếu JDBC pool vẫn bình thường và thread dumps chỉ ra outbound HTTP call.

### 26.2. Pha 2 — thu bằng chứng tối thiểu

~~~text
T0:
  Capture RPS, p95/p99, 5xx/504, busy/max workers
  Capture JDBC active/idle/pending/acquisition time
  Capture DB active/idle-in-tx/wait_event and blockers
  Capture current Tomcat/JDK/WAR/config identifiers

T0 + few seconds:
  Thread dump 1
  Thread dump 2
  Thread dump 3 when safe/needed
~~~

Nếu load đang nguy hiểm, giảm bớt dumps và ưu tiên mitigation. Cấp quyền file chặt; thread dumps và SQL text có thể chứa thông tin nhạy cảm. Không chạy toàn bộ các lệnh trên mọi JVM đồng thời nếu incident ảnh hưởng hàng trăm nodes.

### 26.3. Pha 3 — chọn nhánh nguyên nhân

~~~mermaid
flowchart TD
    A[Request latency / timeout tăng] --> B{Workers busy gần max?}
    B -->|Có| C[Thread dumps: phần lớn worker ở đâu?]
    C --> D{getConnection?}
    D -->|Có| E[JDBC pool + DB holder investigation]
    D -->|Không| F{BLOCKED / LockSupport lock?}
    F -->|Có| G[Java lock owner / deadlock]
    F -->|Không| H[Socket read / CPU / GC / downstream]
    B -->|Không| I[Proxy/connection/async/other executor queues]
    E --> J{DB Lock wait?}
    J -->|Có| K[pg_blocking_pids và transaction owner]
    J -->|Không| L[Slow SQL / leaked connection / HTTP call]
~~~

Một nhánh không loại trừ tất cả nhánh khác: DB locks có thể gây pool exhaustion rồi worker saturation; khi tìm được nguyên nhân upstream, vẫn kiểm tra effects downstream để chắc chắn recovery hoàn tất.

### 26.4. Pha 4 — mitigation được phép

Chọn biện pháp ít rủi ro nhất có thể:

- Giảm load/stop noisy background jobs hoặc dùng rate limiting có kiểm soát.
- Thực hiện rollback bản WAR/query/config mới nghi gây regression.
- Dùng bulkhead/circuit breaker nếu hệ thống có sẵn và policy hỗ trợ.
- Với DB lock blocker, mời DBA/app owner xác minh transaction, cân nhắc cancel/rollback theo runbook.
- Nếu chỉ một Tomcat node bị hỏng state và cụm còn đủ capacity, drain và restart node sau khi thu bằng chứng.
- Nếu nghi systemic DB failure, tránh restart toàn cluster gây thundering herd.

**Không chỉnh maxThreads, Hikari maximumPoolSize, statement_timeout và proxy timeout cùng lúc**: điều đó làm khó đánh giá tác dụng và có thể tăng tải lên dependency đang lỗi.

### 26.5. Pha 5 — xác minh phục hồi

Không kết thúc incident chỉ vì hệ thống trả 200 sau restart. Kiểm tra ít nhất:

- Request p95/p99, timeout/5xx trở về SLO.
- Executor busy/queue xuống mức có headroom.
- Hikari active/pending/borrow duration phục hồi.
- PostgreSQL blocker chains và long transactions đã được giải quyết.
- Throughput/client retries ổn định; DB CPU/I/O không tăng vọt.
- Không có duplicate payment/order, stale session/auth hoặc side effects thiếu kiểm soát.
- Các nodes mới có readiness và không bị restart loop.

### 26.6. Pha 6 — postmortem và phòng ngừa

Ghi primary/root cause, contributing causes, khoảng tác động, timeline, detection gap, đúng sai của hypothesis và remediation owner. Cụ thể hóa hành động:

- Bổ sung thread/pool/SQL wait metrics và tracing.
- Chặn application I/O trong lock/transaction scope quá rộng.
- Đặt deadlines/limits và test cancellation.
- Tối ưu query/index hoặc transaction ordering.
- Giới hạn queues/retries và chuẩn hóa SLO-based alert.
- Thêm integration/concurrency tests tái hiện lỗi.

Không dùng kết luận “Tomcat hết threads” làm root cause cuối nếu thread exhaustion chỉ là hệ quả của DB lock bị giữ 30 giây.

## 27. Các tình huống minh họa thực tế

Các case dưới đây được dựng để luyện suy luận kỹ thuật, **không phải incident logs từ production cụ thể**.

### 27.1. Case A — CPU thấp nhưng mọi HTTP request treo

Tomcat có 200 workers, CPU 12%, currentThreadsBusy ~200. Nhiều thread dumps đều ở HikariPool.getConnection. Pool active=20/20, pending=180; PostgreSQL có một backend idle in transaction 4 phút đang giữ locks.

**Chuỗi nguyên nhân:** transaction chưa đóng → DB locks → connections bị giữ → pool hết → Servlet workers chờ → proxy 504. **Xử lý:** DBA/app owner kiểm tra blocker transaction và rollback/cancel an toàn; sửa code để không giữ transaction qua remote call, thêm timeout và integration test. **Không xử lý gốc** bằng tăng maxThreads lên 400.

### 27.2. Case B — Một lock Java làm nghẽn mọi route

InventoryCache.refresh() giữ synchronized monitor trong khi fetch dữ liệu HTTP 8 giây. Tất cả requests khác, kể cả GET đơn giản, đều vào refresh() và BLOCKED trên monitor ID giống nhau.

**Bằng chứng:** owner thread stack gọi HttpClient.send bên trong synchronized; nhiều contenders trên cùng object monitor, CPU thấp. **Xử lý:** chuyển I/O ngoài critical section, dùng immutable snapshots/double-check hoặc optimistic update có test concurrency. Không chỉ tăng pool HTTP client.

### 27.3. Case C — Deadlock Java hai khóa order và inventory

Thread A lấy inventoryLock rồi muốn orderLock; Thread B lấy orderLock rồi muốn inventoryLock. JVM deadlock section hoặc ThreadMXBean phát hiện vòng chờ. Tomcat threads còn lại dần đầy vì requests xếp hàng.

**Xử lý:** thống nhất lock acquisition order, giảm nested locks, thêm concurrent integration tests. Restart một node có thể tạm giải phóng deadlock nhưng sẽ lặp lại dưới tải tương tự nếu code không đổi.

### 27.4. Case D — Nâng JDBC pool làm DB tệ hơn

Hikari maximumPoolSize tăng từ 20 lên 80 để giảm pending. DB đã gần connection/IO capacity, 80 queries cùng quét bảng lớn làm disk wait và lock contention tăng; response p99 tệ hơn.

**Xử lý:** quay lại giới hạn có headroom, tối ưu SQL/index, sử dụng read replicas/query batching nếu mô hình cho phép, test capacity của DB và kiểm tra queue admission. Pool lớn chỉ giúp khi DB có đủ năng lực thực.

### 27.5. Case E — Query nhanh nhưng connection checkout lâu

DB query p95 chỉ 30 ms, nhưng Hikari usage duration p95 là 15 giây. Thread dumps cho thấy application gọi outbound fraud service 14 giây khi transaction còn mở, DB session chủ yếu idle in transaction.

**Xử lý:** tách transaction khỏi call network hoặc thiết kế workflow có outbox/idempotency; timeout fraud client và không giữ JDBC connection trong lúc chờ. Không làm index tuning khi DB query vốn nhanh.

### 27.6. Case F — Retry storm sau proxy 504

Proxy timeout 20 giây, app query timeout 90 giây, client retry 3 lần. Mỗi request cũ vẫn giữ SQL connection sau khi proxy trả 504; chỉ trong vài phút, pending queue tăng và hệ thống mất khả năng tự phục hồi.

**Xử lý:** cấu hình deadline ladder, bounded retry budgets, cancellation/bulkhead, response contract cho ambiguous outcomes và idempotency. Không tăng proxy timeout lên 180 giây chỉ để che query kéo dài.

### 27.7. Case G — Hikari leak detection báo false-positive

Connection được giữ 4 giây do một report query hợp lệ; leakDetectionThreshold đặt 2 giây và log cảnh báo. Developer kết luận connection leak mặc dù active giảm ngay khi query kết thúc.

**Xử lý:** xác minh checkout/release events, SQL duration, usage histogram và traces trước khi kết luận; cân nhắc optimize report query hoặc điều chỉnh threshold. Log leak detection là **suspected leak**, không phải xác nhận tài nguyên không được close.

### 27.8. Case H — GC pause gây timeout dù không có lock

Một WAR deploy mới tạo lượng objects lớn khi serialize JSON; GC pause tăng 6 giây, một loạt requests timeout. JDBC pool pending không tăng đáng kể, Java monitor contention thấp.

**Xử lý:** phân tích allocation/JFR/GC logs và heap/memory budget, giảm allocations, thử GC/JDK tuning trên staging. Không sửa PostgreSQL locks nếu không có DB blocker evidence.

### 27.9. Case I — Health endpoint bị starvation

Application business workers bị chặn ở một REST call xuống hệ thống khác. Health endpoint dùng cùng Tomcat Executor, không được phân thread, nên readiness timeout; orchestrator restart mọi pods và tạo thêm connection storms.

**Xử lý:** cấu hình timeouts/bulkhead cho dependency, phân biệt liveness/readiness và tránh liveness phụ thuộc vào HTTP handler dễ starvation như một tín hiệu duy nhất. Có canary test để bảo đảm restart policy không phóng đại sự cố.

### 27.10. Case J — PostgreSQL row lock bởi một migration

Một schema/data migration giữ transaction trên bảng inventory quá lâu. Trước đó GET nhanh, sau migration nhiều UPDATE chờ wait_event_type=Lock; Hikari active=max và Tomcat worker saturation xảy ra tiếp theo.

**Xử lý:** DBA/app owner đánh giá migration transaction và khả năng rollback/cancel; tách migration batches, dùng timeout/lock acquisition policy và chạy tại window phù hợp. Không khởi động lại Tomcat nếu blocker nằm ngoài JVM.

### 27.11. Case K — Virtual threads không cứu được DB pool

Tomcat chuyển StandardThreadExecutor sang StandardVirtualThreadExecutor trên Java 21; số OS platform threads giảm nhưng 5.000 virtual requests vẫn chờ Hikari maximumPoolSize=20 và DB lock chain dài.

**Xử lý:** giới hạn in-flight DB operations, tối ưu transaction/query, giảm retries và có admission control. Không coi virtual threads là thay thế DB concurrency management.

### 27.12. Case L — Thread dump có nhiều WAITING nhưng không có cạn worker

Operator thấy 100 threads WAITING và kết luận deadlock; thực tế tất cả là idle Executor workers ở ThreadPoolExecutor.getTask, currentThreadsBusy thấp. Request treo xảy ra ở proxy DNS routing hoặc một upstream khác.

**Xử lý:** phân biệt idle waiting với contender stack, kiểm tra actual connected backend, proxy logs/hop timings và Tomcat request counts. Không restart JVM chỉ vì dump có nhiều WAITING.

## 28. Những nhầm lẫn và phản ứng sai thường gặp

**“CPU thấp nghĩa Tomcat không bị quá tải.”** Không. Threads có thể chờ lock, socket hoặc JDBC pool mà tiêu thụ CPU rất ít.

**“maxThreads=200 nghĩa server luôn xử lý được 200 requests/s.”** Sai. maxThreads là số threads, còn throughput phụ thuộc worker occupancy time, CPU, DB, I/O và queues.

**“Tất cả connections đang mở đều chiếm một Tomcat request worker.”** Không. NIO keep-alive connections có thể idle và không giữ Servlet thread.

**“Nếu Connector có executor riêng thì maxThreads trên Connector vẫn có hiệu lực.”** Không theo Tomcat HTTP Connector documentation: khi dùng named Executor, Connector thread attributes tương ứng bị bỏ qua.

**“acceptCount là kích thước hàng đợi application.”** Không. Nó liên quan OS socket accept backlog khi đạt điều kiện giới hạn connections; khác Executor queue và JDBC pool wait queue.

**“maxConnections là số SQL queries đồng thời.”** Không. Đó là số connections HTTP theo Connector; JDBC pool và DB có limits riêng.

**“Tăng maxThreads sẽ chữa mọi request treo.”** Không. Nếu tất cả workers chờ DB pool, tăng workers chỉ thêm waiters.

**“Tăng maximumPoolSize JDBC chắc chắn nhanh hơn.”** Không. DB có thể quá tải hoặc lock conflict nhiều hơn khi có thêm connections.

**“Hikari active=max nghĩa cả max queries đang chạy CPU.”** Không. Application có thể giữ connections trong khi chờ HTTP hoặc idle transaction.

**“Pool pending lớn chứng minh PostgreSQL đang slow.”** Chưa đủ. Có thể application không trả connections hoặc pool sizing mismatch.

**“Hikari leakDetectionThreshold log thì chắc chắn connection leak.”** Không. Query hợp lệ nhưng lâu cũng phát cảnh báo.

**“Connection.close nghĩa đóng TCP socket vật lý ngay.”** Với connection pool, close thường là trả logical connection vào pool; DB backend có thể tiếp tục idle/reuse.

**“Nếu pool connectionTimeout=2 giây thì API tối đa 2 giây.”** Không. Đó là thời gian chờ mượn connection, không bao gồm query, downstream calls, queueing và response.

**“SocketTimeoutException chỉ có một nguyên nhân.”** Không. Xem stack và driver; HTTP client read timeout khác JDBC network read timeout.

**“Tomcat connectionTimeout là timeout tổng cho Servlet code.”** Không. Đây là Connector connection/I/O timeout, không thay application total deadline.

**“Proxy 504 có nghĩa Tomcat chủ động trả 504.”** Không nhất thiết. Proxy có thể tạo 504 khi upstream chậm, trong khi Tomcat vẫn xử lý.

**“Client đóng kết nối thì Java task và SQL tự bị hủy.”** Không đảm bảo. Cần thiết kế cancellation và timeouts theo từng tầng.

**“RUNNABLE nghĩa thread đang dùng CPU.”** Không. Thread đang chờ native socket I/O có thể mang state RUNNABLE.

**“WAITING nghĩa deadlock.”** Không. Pool worker idle ở getTask thường đang WAITING là bình thường.

**“BLOCKED đồng nghĩa deadlock.”** Không. BLOCKED thường là chờ synchronized monitor; deadlock cần vòng chờ.

**“Deadlock detector Java sẽ phát hiện PostgreSQL deadlocks.”** Không. JVM chỉ thấy locks nó quản lý; DB deadlock được DB xử lý và phản ánh qua SQL error.

**“Có 100 threads BLOCKED thì cần kill thread owner.”** Không nên kill Java threads tùy tiện. Tìm root cause, thiết kế lock/cancellation, rollback hoặc restart có kiểm soát nếu cần.

**“Một thread dump đủ chứng minh request đứng yên.”** Không chắc. So sánh các snapshots/timeline và trace để thấy tiến độ hoặc cùng stack signature.

**“Thread dumps là dữ liệu vô hại.”** Không. Chúng có thể lộ app strings, SQL, secrets và cấu trúc hệ thống, cần bảo vệ.

**“pg_stat_activity active nghĩa query đang dùng CPU.”** Không. Active backend có thể đang chờ Lock/IO/Client event.

**“pg_stat_activity idle in transaction là bình thường nên bỏ qua.”** Có thể giữ locks lâu và chặn writers khác, cần xem transaction age/owner.

**“Một PostgreSQL query blocker PID là JVM process PID.”** Không. Backend PID thuộc PostgreSQL; JVM/Tomcat có PID khác.

**“SQL timeout có nghĩa transaction đã rollback hoàn toàn.”** Không tự động ở mọi stack. Cần xử lý exception/transaction state và commit/rollback rõ.

**“pg_cancel_backend và pg_terminate_backend tương đương.”** Không. Một thao tác cancel query, một thao tác kết thúc backend/session; đều cần quyền và đánh giá tác động.

**“Tìm query chậm bằng EXPLAIN ANALYZE không làm gì đến database.”** Sai. EXPLAIN ANALYZE thực thi câu lệnh và có thể gây side effects.

**“Chỉ cần rollback một SQL statement rồi retry phần còn lại.”** Không an toàn khi transaction bị abort; cần retry toàn transaction theo policy/idempotency.

**“Synchronized trên HttpSession là khóa xuyên cluster.”** Không. Mỗi JVM có object riêng; session replication không đồng bộ monitor.

**“Migrate sang virtual threads là hết pool starvation.”** Không. Connection pool/DB/lock capacity vẫn hữu hạn.

**“Async Servlet không dùng threads nữa.”** Nó có thể giải phóng request worker lúc chờ, nhưng asynchronous work vẫn cần resources/threads/queues.

**“Circuit breaker và retry đều làm hệ thống ổn định hơn nếu bật tối đa.”** Không. Retry không giới hạn có thể nhân tải, breaker sai threshold có thể từ chối traffic tốt.

**“Tăng proxy timeout luôn giải quyết p99.”** Chỉ làm clients chờ lâu hơn nếu root cause vẫn tồn tại, thậm chí tăng resource occupancy.

**“Restart Tomcat là root-cause fix.”** Có thể là mitigation tạm; phải chứng minh nguyên nhân gây deadlock/connection retention đã được sửa.

**“Nếu Tomcat process alive, health check chắc chắn pass.”** Health endpoint cũng có thể bị starvation bởi cùng worker pool; readiness/liveness cần thiết kế cẩn thận.

**“Chỉ theo dõi average latency đủ phát hiện request treo.”** Không. p95/p99, timeouts, queue depth và long transactions quan trọng hơn average trong tail problems.

**“Có một lần test staging PASS nghĩa production không bao giờ kẹt.”** Không. Race, DB data distribution, traffic mix, GC và network topology thay đổi; cần monitoring và fault tests theo rủi ro.

## 29. Checklist production cho request hangs

### 29.1. Quan sát và khả năng correlation

- [ ] Có request IDs/traces giữa proxy, Tomcat, application, JDBC và DB khi phù hợp.
- [ ] Đồng hồ/timezone giữa các nodes được đồng bộ, incident timestamps chính xác.
- [ ] Có HTTP RPS/p50/p95/p99, 4xx/5xx/504, in-flight và retry metrics.
- [ ] Có currentThreadsBusy/maxThreads hoặc Executor active/capacity đúng pool.
- [ ] Có queue depth/rejections cho Executor nếu runtime/exporter hỗ trợ.
- [ ] Có Connector connections và file descriptor metrics, không đánh đồng với busy workers.
- [ ] Có Hikari active/idle/pending/acquisition/usage/timeout metrics.
- [ ] Có PostgreSQL sessions, long transactions, wait_event_type và blocker visibility theo quyền.
- [ ] Có JVM CPU/GC/after-GC heap/RSS/native threads và container throttling.
- [ ] Có protected incident channel cho thread dumps, logs và SQL excerpts.

### 29.2. Tomcat và Java concurrency

- [ ] Đã xác định Connector dùng internal pool hay named shared Executor.
- [ ] Giá trị maxThreads ở **pool đang có hiệu lực**, không đọc một field ignored.
- [ ] Executor queue bounded và rejection policy đã được load test.
- [ ] Servlet/Filter không giữ synchronized lock trong long JDBC/HTTP calls nếu có thể tránh.
- [ ] Các monitors/ReentrantLocks/Semaphores có owner và lock acquisition order rõ.
- [ ] Không có blocking vô hạn trên Future.get/CountDownLatch.await/LockSupport.park.
- [ ] Application executors/async contexts được shutdown/complete đúng lifecycle.
- [ ] Có strategy cho virtual threads nếu Java 21+ được bật, bao gồm DB concurrency limits.
- [ ] Không dùng Tomcat restart policy thay cho application deadlock handling.

### 29.3. JDBC và transaction

- [ ] JDBC maximumPoolSize tính theo tổng kết nối của mọi nodes và DB capacity.
- [ ] Connection acquisition timeout hữu hạn, có metric khi chạm ngưỡng.
- [ ] Connection borrow duration p95/p99 được theo dõi.
- [ ] Connection/Statement/ResultSet được đóng theo resource ownership.
- [ ] Transaction không chứa calls external network chậm nếu workflow có thể tách.
- [ ] @Transactional propagation/isolation/timeout phù hợp và đã test dưới concurrency.
- [ ] Có trace/metrics phân biệt pool wait với query execution wait.
- [ ] SQL query/lock/network timeout có hợp đồng và exception handling rõ.
- [ ] DB long transactions/idle in transaction được cảnh báo theo đúng workload.
- [ ] Retry các database concurrency errors có idempotency và deadline.

### 29.4. Database và downstream

- [ ] DBA/app owner có runbook xác định blockers qua pg_stat_activity/pg_blocking_pids.
- [ ] Không terminate database backends tùy tiện hoặc chạy destructive diagnostics.
- [ ] Có query plan/statistics/slow query monitoring theo DB policy.
- [ ] Query/index/schema changes có load/concurrency tests.
- [ ] External HTTP clients có connect/read/total deadline và cancellation policy.
- [ ] Circuit breakers/bulkheads/rate limits có thresholds đã được đánh giá.
- [ ] Các request có side effects có idempotency key hoặc reconciliation phù hợp.
- [ ] Proxy timeout và application timeout được phối hợp để tránh orphan work.
- [ ] Dependency chưa sẵn sàng không tạo infinite retries/restart storms.

### 29.5. Incident và kiểm thử

- [ ] Có bảng triage từ proxy → Connector → worker → Java lock → JDBC → DB.
- [ ] Có quyền và hướng dẫn lấy thread dumps/JFR an toàn, không lộ secrets.
- [ ] Có cách lấy 2–3 snapshots để nhận diện stack bị kẹt lâu.
- [ ] Có playbook giảm tải, drain/canary, rollback với approval đúng.
- [ ] Không restart cả cluster đồng thời nếu sẽ gây mất availability/session.
- [ ] Có staging lab cho pool starvation, Java monitor contention và DB lock wait.
- [ ] Có timeout/cancel/client retry tests với dữ liệu giả.
- [ ] Có integration tests khẳng định cả latency và business correctness.
- [ ] Sau mitigation, kiểm tra DB blockers/pool queue/worker headroom trước khi đóng incident.
- [ ] Postmortem ghi root cause, detection gaps, follow-up owner và deadline.

### 29.6. Một bản ghi incident hoàn chỉnh nên có

~~~text
incident_id:              INC-STAGING-EXAMPLE
start_time_utc:           <timestamp UTC>
affected_endpoints:       <route templates>
affected_nodes:           <node IDs>
tomcat_version:           <exact patch>
jdk_version:              <exact build>
war_revision:             <artifact hash>
executor_type:            <StandardThreadExecutor / other>
busy_threads_at_peak:     <measured>
jdbc_pool_active_peak:    <measured>
jdbc_pool_pending_peak:   <measured>
db_wait_event:            <measured>
db_blocking_pids:         <protected evidence>
thread_dump_references:   <restricted file IDs>
mitigation:               <what changed, when>
customer_impact:          <timing, SLO, affected functions>
business_correctness:     <verified outcome>
root_cause:               <evidence or explicitly unknown>
prevention_actions:       <owners and deadlines>
~~~

Tài liệu hóa evidence an toàn; nếu root cause chưa xác định, ghi rõ **chưa xác định** và các giả thuyết còn mở, không tạo một nguyên nhân nghe hợp lý nhưng không có bằng chứng.

## 30. Tài liệu tham khảo chính thức và hướng đọc

### 30.1. Tomcat / Servlet

- [Apache Tomcat 10.1 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): maxThreads, maxConnections, acceptCount, connectionTimeout, asyncTimeout và named Executor behavior.
- [Apache Tomcat 10.1 — Executor Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): StandardThreadExecutor, maxQueueSize và StandardVirtualThreadExecutor.
- [Apache Tomcat 10.1 — Monitoring and Management](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html): JMX MBeans, request/connector monitoring và quản trị an toàn.
- [Apache Tomcat 10.1 — Manager Application](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html): trạng thái ứng dụng và giao diện quản lý; không mở Manager công khai.
- [Apache Tomcat 10.1 — Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI handlers, Catalina logs, stdout/stderr và đường dẫn log.
- [Apache Tomcat 10.1 — Realm Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/realm.html): authentication và những điểm chung với Connector/Context runtime.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): synchronous/async request lifecycle, AsyncContext, Filter dispatch, HttpSession và request handling.

### 30.2. Java / JVM concurrency

- [Java SE 21 — Thread.State](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.State.html): RUNNABLE, BLOCKED, WAITING và TIMED_WAITING definitions.
- [Java SE 21 — jcmd command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): Thread.print, JFR commands và diagnostic command syntax.
- [Java SE 21 — ThreadMXBean](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/ThreadMXBean.html): monitors, thread info và deadlock detection capabilities.
- [Java SE 21 — LockSupport](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/locks/LockSupport.html): park/unpark và Java AQS-based waiting.
- [Java SE 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): virtual-thread scheduling, blocking, scalability limitations và diagnostics theo JDK.
- [Java SE 21 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/): profiling/event recording API; cách bật recording thực tế phải theo JDK/config.

### 30.3. JDBC và database

- [HikariCP — Official Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): maximumPoolSize, connectionTimeout, leakDetectionThreshold và connection lifecycle.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): pg_stat_activity, wait_event_type/wait_event và các biểu đồ stats.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): row/table/advisory locks và deadlock behavior.
- [PostgreSQL — Lock Management Functions](https://www.postgresql.org/docs/current/functions-info.html): pg_blocking_pids, pg_cancel_backend, pg_terminate_backend và session information.
- [PostgreSQL — Client Connection Defaults](https://www.postgresql.org/docs/current/runtime-config-client.html): statement_timeout, lock_timeout, idle_in_transaction_session_timeout.
- [PostgreSQL — EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html): execution plans và tác động của ANALYZE.
- [Spring Framework — Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html): REQUIRED/REQUIRES_NEW và nguy cơ connection pool exhaustion.

### 30.4. Monitoring và resilience

- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram_quantile, phân phối latency và cardinality considerations.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): instrumentation latency/percentiles/histograms theo registry.
- [OpenTelemetry — Java Instrumentation](https://opentelemetry.io/docs/languages/java/): HTTP/JDBC tracing và context propagation, phụ thuộc instrumentation/version.
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): khái niệm resource exhaustion và resilience; không thay cho capacity test.

**Lưu ý về phiên bản:** Các trang Tomcat 10.1 phản ánh tài liệu cho nhánh và có thể thay đổi theo bản vá; PostgreSQL docs/current cũng chuyển theo bản đang mới nhất. Khi điều tra incident, lưu **Tomcat exact patch, JVM build, JDBC driver/Hikari version và PostgreSQL major version**, rồi đối chiếu tài liệu tương ứng trước khi áp thuộc tính/câu lệnh. Những snippets Java/XML/SQL/PromQL trong bài là ví dụ giảng dạy, **chưa được thực thi trên một dịch vụ cụ thể** trong quá trình soạn; một số endpoint, metric names, permissions hoặc test tables là giả định và phải được kiểm chứng khi đưa vào hệ thống thật.

**Kết luận:** Request treo trong Tomcat là một **triệu chứng xuyên nhiều tầng**, không phải một lỗi duy nhất của HTTP Connector. Một PostgreSQL transaction giữ row lock có thể khiến SQL calls kéo dài, JDBC pool cạn, Servlet worker threads bị chiếm hết và proxy trả 504 dù JVM CPU thấp. Chẩn đoán đúng cần nối timeline proxy/request IDs với Tomcat Executor metrics, nhiều thread dumps/JFR, Hikari borrow/pending, PostgreSQL pg_stat_activity và pg_blocking_pids để tìm **tài nguyên đầu tiên không được giải phóng hoặc không thể tiến lên**. Cách sửa bền vững thường là rút ngắn lock/transaction scope, tối ưu SQL, đóng connection đúng, đặt deadline và cancellation ở đúng tầng, giới hạn queues/retries và thiết kế backpressure/idempotency. Chỉ tăng maxThreads, mở rộng pool hoặc restart hàng loạt có thể tạm che triệu chứng nhưng làm sự cố nặng hơn. Với thực hành staging có kiểm soát, dashboard/runsheet rõ ràng và rollback theo quyền, đội vận hành có thể phục hồi dịch vụ nhanh hơn mà vẫn bảo vệ tính đúng dữ liệu và availability.
