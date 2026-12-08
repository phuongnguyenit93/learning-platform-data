# Phân tích thread dump, thời gian dừng JVM và tiến trình không đọc socket

Một dịch vụ Java trả lời HTTP bình thường trong nhiều phút, rồi đột ngột có 8–15 giây không trả dữ liệu. Load balancer ghi `upstream timeout`; TCP connection từ client đã **ESTABLISHED**; packet capture cho thấy server đã ACK một số byte nhưng sau đó quảng bá **TCP receive window rất nhỏ hoặc bằng 0**. Người trực ca nghi «mạng chập chờn» và tăng timeout. Một nguyên nhân hoàn toàn khác có thể đang diễn ra: **JVM dừng tất cả Java threads tại safepoint**, event loop bị chiếm bởi một callback đồng bộ, một pool xử lý bão hòa, hoặc application thread bị lock/đợi downstream và không tiếp tục đọc socket.

Ngược lại, thấy thread Java ở stack `SocketInputStream.read` cũng **không đủ** kết luận «ứng dụng không đọc socket»: nó có thể đang **thực hiện lệnh đọc và chờ peer gửi thêm dữ liệu**. Việc TCP ACK đến nơi cho biết kernel đã xử lý packet theo một mức nào đó; nó không tự chứng minh HTTP handler đã tiêu thụ, xử lý hay trả response. Vì vậy muốn xác định lỗi cần ghép **bằng chứng từ nhiều tầng trên cùng một timeline**.

Bài học thuộc chương **Ứng dụng Java** trong mô-đun **NETWORK_TROUBLESHOOTING**. Mục đích là thực hành chẩn đoán DNS, IP, routing, TCP, TLS và HTTP/gRPC ở tầng hệ thống và Java: đo đạc, phân tích gói tin và log để tìm nguyên nhân có thể chứng minh, **không thay cấu hình theo phỏng đoán**.

> **Phạm vi và an toàn:** Tất cả IP, hostname, tên process và timestamps dưới đây là ví dụ mô phỏng; `192.0.2.0/24`, `198.51.100.0/24` và `203.0.113.0/24` là các dải địa chỉ tài liệu, không phải server hoạt động. Một số lệnh `jcmd`, `jstack`, JFR, `kill -3`, `perf` hoặc `strace` dù nhằm chẩn đoán vẫn có thể gây overhead, yêu cầu attach privilege, tạo log lớn hoặc chứa dữ liệu nhạy cảm. Chỉ chạy theo chính sách production/incident response, với PID đúng, phạm vi hẹp và quyền được cấp. Các tùy chọn JVM và tool phụ thuộc **JDK version, OS, container và runtime flags**.

## 1. Mục tiêu và mô hình điều tra

Sau khi học, bạn có thể:

1. Đọc `Thread.State`, stack frames, monitor ownership/waiting và phân biệt **BLOCKED, WAITING, TIMED_WAITING, RUNNABLE**, không coi tên trạng thái là kết luận root cause.
2. Hiểu **JVM stop-the-world (STW), GC pauses, safepoints và time-to-safepoint**, ghép chúng với khoảng gián đoạn response.
3. Tách **socket buffer ở kernel**, dữ liệu đã được Java/NIO đọc vào userspace, hàng đợi event-loop, thread pool và downstream dependency.
4. Dùng `ss`/`tcpdump`, thread dumps, `jcmd`, GC logs/JFR và application metrics để trả lời: **packet đến chưa, JVM có được chạy không, có thread nào đang đọc socket và handler đang làm gì?**
5. Phân biệt **blocking IO, NIO selector, Netty/event loop, Servlet pool và virtual threads**; không áp số lượng OS threads để đếm mọi virtual tasks.
6. Chẩn đoán TCP **Recv-Q tăng, receive window zero, retransmission, ACK, RST**, không đánh đồng TCP flow control với packet loss.
7. Viết timeline và kết luận có **bằng chứng, giới hạn, phản chứng**, đồng thời đề xuất thay đổi có kiểm soát và kiểm chứng sau xử lý.

**Bốn nơi cần quan sát** đối với một lần treo:

| Tầng | Dữ liệu nên lấy | Câu hỏi chính |
| --- | --- | --- |
| **Client / proxy / LB** | Request ID, DNS/IP, TCP/TLS timestamps, HTTP/gRPC timeout | Client dừng ở connect, handshake, request write hay response read? |
| **Kernel TCP của máy Java** | Socket tuple, `Recv-Q`/`Send-Q`, TCP state, window, drops, packet capture | Byte/packet đã đến kernel và được ACK chưa? Socket buffer đang đầy hay không? |
| **JVM runtime** | Thread dumps nhiều mốc, GC/safepoint logs, JFR, CPU/GC/threads | JVM có paused, bận CPU, tranh lock, hết worker, bị kẹt event loop? |
| **Ứng dụng / dependency** | Handler spans, queue depth, active threads, DB/HTTP pool, logs | Dữ liệu đã được đọc khỏi kernel chưa, request đang chờ tài nguyên nào, ai trả response? |

~~~mermaid
flowchart LR
    C["Client / LB\nTCP + HTTP timers"] --> K["Kernel server\nTCP Recv-Q / ACK / window"]
    K --> J["Java socket read\nblocking / NIO / virtual thread"]
    J --> Q["Executor / event loop\nqueue / lock / scheduling"]
    Q --> H["HTTP/gRPC handler\nCPU / DB / downstream"]
    H --> O["Socket write / TLS\nresponse to client"]
    GC["JVM pause / safepoint"] -. "Tạm ngừng Java execution" .-> J
    GC -.-> Q
    GC -.-> H
~~~

Hình là logic tổng quát, **không** có nghĩa mọi framework luôn chuyển dữ liệu qua một queue tách biệt. Netty, Tomcat, Jetty, Loom/virtual threads và native transport có các cách khác nhau để dispatch; điều quan trọng là định vị **chặng đầu tiên không tiếp tục tiến triển**.

## 2. Một request mạng và ba đồng hồ cần ghép

Giả sử client gọi `https://api.example.test/orders` tới ứng dụng Java `192.0.2.20:8443`, đi qua một proxy. Có ít nhất ba nhóm thời gian:

- **Đồng hồ mạng:** SYN/SYN-ACK, TLS handshake, thời điểm byte payload tới kernel, ACK, receive-window updates, retransmission.
- **Đồng hồ JVM:** garbage collection, safepoints, VM operations, thread scheduling, CPU starvation/throttling.
- **Đồng hồ ứng dụng:** request queueing, handler start/end, DB/remote call, response write và flush.

Một độ trễ HTTP tổng có thể mô hình hóa:

\[
T_{\mathrm{client}} \approx T_{\mathrm{DNS}} + T_{\mathrm{connect}} +
T_{\mathrm{TLS}} + T_{\mathrm{request}} + T_{\mathrm{queue}} +
T_{\mathrm{handler}} + T_{\mathrm{response}}
\]

Đây là cách chia khái niệm, **không phải** công thức kế toán chính xác trong trường hợp HTTP/2 multiplexing, keepalive, handshake trước đó, overlap giữa ghi/đọc, retries hay proxies. Timeout 10 giây trên client có thể gồm nhiều lần thử hoặc bắt đầu sau khi connection đã established.

### 2.1. Timeline giả định của một sự cố

~~~text
14:02:10.000  Client kết nối TCP/TLS xong
14:02:10.040  Server kernel nhận HTTP request bytes; gửi ACK
14:02:10.050  JVM đạt safepoint; bắt đầu GC pause
14:02:10.500  Proxy chưa nhận response, còn chờ
14:02:12.000  Kernel Recv-Q của một số sockets tăng, nếu client gửi tiếp
14:02:15.500  GC pause kết thúc, Java threads tiếp tục
14:02:15.515  Application handler bắt đầu/tiếp tục chạy
14:02:15.700  Server gửi HTTP response
~~~

Nếu **GC/safepoint log** thật sự chỉ ra khoảng pause trùng với **không có Java handler progress**, đây là bằng chứng hỗ trợ pause gây chậm. Tuy nhiên một thread dump thu **sau** 14:02:15.500 có thể thấy tất cả threads bình thường; **không có thread BLOCKED** trong snapshot không bác bỏ STW trước đó. Nếu chỉ có proxy timeout mà không có log JVM, chưa thể quy kết GC.

### 2.2. So timestamp một cách khoa học

1. Ghi múi giờ/định dạng time của JVM, OS, proxy và collector; phân biệt **wall clock** với **monotonic uptime**.
2. Xác nhận NTP/clock sync hoặc độ lệch được biết. Khi khác host, không trừ timestamps thô để suy latency một chiều.
3. Ghép bằng **request ID, TCP 5-tuple, timestamp, HTTP/2 stream ID** nếu có và các packet anchors; có LB/NAT thì tuple trước và sau proxy có thể khác.
4. GC log có thể ghi **uptime** (ví dụ `[115.234s]`), so với wall time bằng JVM start time hoặc dùng cấu hình ghi cả hai.
5. Flow logs/metrics có **sampling, scrape intervals và aggregation windows**. Một spike 1 giây có thể không thấy trên metric 60 giây; «không thấy» phải gắn với độ phân giải đo.

## 3. TCP đã ACK nhưng Java không đọc: chuyện gì xảy ra?

TCP là giao thức stream. Một packet được peer gửi và phía server ACK là việc của TCP stack; ứng dụng **chưa nhất thiết** đã gọi `read()`/`recv()`/`SocketChannel.read()` để copy bytes khỏi kernel receive buffer.

### 3.1. Minh họa kernel receive buffer và receiver window

~~~mermaid
sequenceDiagram
    participant C as Client TCP
    participant K as Server kernel TCP
    participant J as Java reader/event loop
    participant H as Application handler
    C->>K: Segment DATA 8 KiB
    K-->>C: ACK bytes nhận
    Note over K,J: Recv-Q tăng nếu Java chưa đọc
    C->>K: Thêm DATA
    K-->>C: ACK + advertised window thu hẹp
    Note over K,C: Window có thể về 0 khi receive buffer đầy
    K-->>C: Zero Window advertisement (nếu điều kiện xảy ra)
    J->>K: read() sau khi được chạy
    K-->>J: Bytes từ receive buffer
    J->>H: Dispatch/parse request
    K-->>C: Window Update (khi có chỗ trống phù hợp)
    H-->>C: Response qua socket/proxy
~~~

**Cảnh báo mô hình:** TCP window không nhất thiết giảm về 0 cho mọi lần app chậm đọc. Receive buffer có auto-tuning, kernel thresholds/window scaling, ứng dụng có thể đã copy data khỏi kernel rồi bị kẹt **trong user-space queue**. Do đó `Recv-Q=0` **không đủ** chứng minh application handler đã xử lý request; `Recv-Q>0` cũng có thể là backlog rất ngắn giữa hai lần read bình thường.

### 3.2. `ss -tn` hiển thị gì khi ESTABLISHED?

Trên Linux, đối với socket **ESTABLISHED**, `Recv-Q` thường thể hiện bytes trong kernel receive queue **chưa được ứng dụng lấy ra**, còn `Send-Q` thể hiện bytes được gửi/đang chờ xác nhận theo semantics của tool/kernel. **Không áp cùng cách hiểu cho socket LISTEN** (cột queue tại LISTEN thường liên quan backlog). Dữ liệu đo có thể thay đổi từng millisecond và chịu offload/stack behavior.

~~~text
State   Recv-Q Send-Q Local Address:Port       Peer Address:Port
ESTAB   65536  0      192.0.2.20:8443          198.51.100.40:52510
ESTAB   0      0      192.0.2.20:8443          198.51.100.41:52511
LISTEN  0      512    0.0.0.0:8443             0.0.0.0:*
~~~

Ở dòng ESTAB đầu, **65.536 bytes** chưa được application receive path lấy ra tại thời điểm snapshot là dấu hiệu đáng chú ý. Nhưng nó không chứng minh Java đã dừng: có thể thread đang đọc chậm, application backpressure có chủ đích, receive-side CPU scheduling, TLS buffering hoặc handler load. Dòng LISTEN `Send-Q=512` ở đây **không phải** 512 bytes chờ ACK; đối với listening socket, các cột có nghĩa queue/backlog khác.

### 3.3. `TCP Zero Window` khác `TCP retransmission` và `HTTP/2 flow-control window`

| Quan sát | Ý nghĩa gần đúng | Phản chứng cần |
| --- | --- | --- |
| **Server advertised TCP window = 0** | Receiver TCP không còn dung lượng window để nhận thêm data tại thời điểm đó | Window scaling, kernel receive buffer, event-loop/reader progress |
| **Client zero-window probes** | Sender đang thăm dò xem receiver đã mở window lại chưa | Không đồng nghĩa packet bị mất bởi router |
| **Client retransmission** | Segment chưa được ACK đúng hạn từ góc nhìn sender | Congestion/loss, ACK path, PMTU, receiver behavior |
| **Server Recv-Q tăng** | Kernel có data chưa được user read tại snapshot | Có thể backlog tạm thời, application buffer staging |
| **HTTP/2 stream/connection flow-control window = 0** | Tầng HTTP/2 giới hạn DATA stream/connection; **khác TCP receive window** | Framework/application consumption và WINDOW_UPDATE frames |
| **gRPC streaming paused** | Có thể do HTTP/2 backpressure, app reader, cancellation/deadline | Không suy ngay thành TCP Zero Window |

TCP window cần giải mã với **window scaling** từ SYN/SYN-ACK; trị số raw trong packet field và effective window khác nhau. Wireshark có derived indicators giúp đọc, nhưng kết luận vẫn dựa vào toàn bộ handshake và time series. Khi pcap bắt giữa NAT/LB, phân biệt **TCP connection client→LB** với **LB→Java backend**: zero window ở frontend không tự chứng minh Java backend không đọc.

## 4. Bốn kiểu ứng dụng Java có thể đọc socket

| Mô hình | Thread/stack thường thấy | Khi «không đọc socket» cần xem |
| --- | --- | --- |
| **Blocking IO / Servlet worker** | `SocketInputStream`, `NioEndpoint`/`SocketChannelImpl`, server pool worker | Worker có đang thực sự blocked read hay bị chiếm bởi handler/DB/lock? |
| **NIO selector** | `Selector.select`, `EPoll.wait`/`epollWait`, reactor/event-loop | Selector thread có được schedule, loop delay, callback có block, channel có được read? |
| **Netty/Reactor async** | `NioEventLoop.run`, `AbstractChannelHandlerContext`, reactive operators | Event loop blocked, AutoRead/backpressure, offloading, buffer queue và downstream demand |
| **Virtual threads (JDK hỗ trợ)** | Java virtual thread stacks, carrier platform threads, park/pin behavior | Task virtual có đang park on IO, monitor contention/pinning, scheduler starvation? |

Đây là ví dụ **kiểu framework**, không phải danh sách stack bắt buộc. Tomcat/Jetty/Undertow/Netty/Reactor/Vert.x và JDK versions khác nhau có stack/native transport khác nhau. Một server sử dụng NIO vẫn có blocking handler; một blocking-IO server vẫn có acceptor/selector threads.

### 4.1. Thread chờ socket read không nhất thiết là sự cố

Ví dụ giả định trong thread dump:

~~~text
"http-worker-17" #92 daemon prio=5 tid=... nid=0x... runnable
   java.lang.Thread.State: RUNNABLE
    at sun.nio.ch.SocketDispatcher.read0(Native Method)
    at sun.nio.ch.SocketDispatcher.read(...)
    at sun.nio.ch.NioSocketImpl.implRead(...)
    at java.net.Socket$SocketInputStream.read(...)
~~~

Thread `RUNNABLE` trong Java dump **có thể đang bị block trong native socket read** chờ peer gửi bytes; nó **đang cố đọc**, không tự là «không tiêu thụ data». Nếu client chưa gửi full request body/headers, hành vi này là bình thường. Cần xem **kernel Recv-Q, TCP capture, request size, read timeout và stack changes qua nhiều snapshots**.

### 4.2. Event loop đứng trong callback làm các sockets không được đọc

~~~text
"reactor-http-epoll-2" #57 RUNNABLE
    at com.example.service.PriceService.calculateSlowly(PriceService.java:214)
    at com.example.http.PriceHandler.handle(PriceHandler.java:75)
    at io.netty.channel.AbstractChannelHandlerContext.invokeChannelRead(...)
    at io.netty.channel.epoll.EpollEventLoop.run(...)
~~~

Ví dụ này **gợi ý** handler đồng bộ đang chạy trên event-loop thread, có thể chặn xử lý các channels khác; cần xác nhận **CPU time, event-loop pending tasks/delay, nhiều thread snapshots, profiling hoặc tracing**. Nếu dòng `calculateSlowly` là tính toán nhẹ và dump rơi đúng thời điểm bình thường, một snapshot không đủ chứng minh event-loop blocked kéo dài.

### 4.3. Virtual threads và giới hạn thread dump truyền thống

Trong JDK có **virtual threads**, số lượng virtual tasks có thể lớn hơn nhiều số lượng platform threads. `jcmd <pid> Thread.print` và `jstack` theo phiên bản có thể không liệt kê mọi virtual thread/stack theo cách bạn mong đợi. Một số JDK hỗ trợ `Thread.dump_to_file` (định dạng text/JSON hoặc tùy version), nhưng **phải xem `jcmd <pid> help Thread.dump_to_file`** và quyền ghi trước khi dùng.

Không diễn giải «chỉ thấy 200 threads» là hệ thống chỉ có 200 concurrent requests khi app dùng virtual threads. Bổ sung **request concurrency, executor/virtual-thread metrics, JFR scheduling/pinning/park events** theo phiên bản, và đọc stack tại lớp framework thật.

## 5. Đọc Java thread dump: trạng thái chỉ là điểm bắt đầu

Thread dump chụp **stack và trạng thái tại một thời điểm** (có thể kèm locks, thread IDs, CPU statistics tùy JDK/tool). Để xác định thread **kẹt lâu**, cần so **nhiều snapshots** với cùng thread identity, chồng với GC/JFR/network evidence và xem thread đó có nằm trong **critical path** của request đang bị chậm không.

### 5.1. Bốn trạng thái Java phổ biến và cách đọc

| `Thread.State` | Định nghĩa gần đúng | Dấu hiệu thường gặp | Điều KHÔNG được tự suy |
| --- | --- | --- | --- |
| **RUNNABLE** | Thread có thể đang thực thi hoặc trong native execution theo JVM | CPU loop, selector, native socket read/write, JNI | «Đang ăn CPU 100%» hoặc «không block» |
| **BLOCKED** | Đợi monitor của `synchronized` để vào/reenter critical section | `waiting to lock <...>`, monitor owner thread | «Deadlock» nếu chỉ một snapshot |
| **WAITING** | Chờ vô thời hạn theo một cơ chế Java | `Object.wait`, `LockSupport.park`, `Thread.join`, queue.take | «Thread bị treo bất thường» nếu đây là idle pool |
| **TIMED_WAITING** | Chờ với timeout | `Thread.sleep`, `parkNanos`, `Object.wait(timeout)` | «Chỉ cần tăng timeout» hoặc mọi wait đều do mạng |
| **NEW / TERMINATED** | Chưa start hoặc đã kết thúc | Lifecycle | Không phải trạng thái xử lý I/O thường xuyên |

**Quan trọng:** Linux thread state `R/S/D` lấy từ `ps` hoặc `/proc` **không tương đương 1:1** với Java `Thread.State`. Thread Java `RUNNABLE` có thể tương ứng OS task đang sleep chờ native I/O; khi cần kiểm CPU, ghép `top -H`, per-thread CPU và native thread ID.

### 5.2. Frame nào mang ý nghĩa gì?

Ví dụ một worker đang chờ lock:

~~~text
"http-nio-8443-exec-37" #137 ... waiting for monitor entry
  java.lang.Thread.State: BLOCKED (on object monitor)
    at com.example.OrderCache.lookup(OrderCache.java:81)
    - waiting to lock <0x0000000735abcdf0> (a java.lang.Object)
    at com.example.OrderHandler.handle(OrderHandler.java:143)
~~~

Một thread khác giữ monitor đó:

~~~text
"cache-refresh-1" #67 ... runnable
  java.lang.Thread.State: RUNNABLE
    at com.example.OrderCache.refreshRemote(OrderCache.java:62)
    - locked <0x0000000735abcdf0> (a java.lang.Object)
~~~

Hai dòng cùng monitor identity **gợi ý lock contention**. Muốn kết luận cache refresh đang giữ lock quá lâu, so các dumps liên tiếp, CPU/remote-call durations, lock ownership và log. **Không dùng object ID giữa hai JVM/restarts như định danh ổn định**. Thread holding a monitor có thể ở `WAITING` trên điều kiện khác hoặc native IO; `RUNNABLE` không nhất thiết là đang chạy CPU.

### 5.3. Không nhầm thread pool rảnh với starvation

~~~text
"http-nio-8443-exec-18" ... WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.park(...)
    at java.util.concurrent.LinkedBlockingQueue.take(...)
    at java.util.concurrent.ThreadPoolExecutor.getTask(...)
~~~

Đây thường là **worker pool rảnh đợi task**, không phải request bị chặn. Một số frameworks có stack khác; kiểm **active threads, queue depth, submitted/completed task counts, rejection count và request latency** để nhận diện pool saturation. Không xem «95% WAITING» là ứng dụng không đọc socket khi đó có thể là phần lớn idle workers.

### 5.4. Khi nào gọi là deadlock?

Deadlock kiểu Java monitor/ownable synchronizer là một **chu trình chờ**:

~~~text
Thread-A giữ Lock-X và chờ Lock-Y
Thread-B giữ Lock-Y và chờ Lock-X
~~~

`jcmd Thread.print -l` hoặc `jstack -l` trong một số JDK có thể báo **Found one Java-level deadlock**; `ThreadMXBean.findDeadlockedThreads()` hỗ trợ phát hiện các loại lock mà API nhận biết. **Không phải mọi deadlock đều được detector phát hiện**: chờ I/O, external DB locks, distributed dependency cycles, CompletableFuture compositions hoặc native/JNI resources có thể tạo deadlock chức năng không thành chu trình monitor Java mà tool biết.

### 5.5. Ghép Native ID với OS thread

Trong các Java dumps kiểu HotSpot, `nid=0x...` là native OS thread ID thường hiển thị ở **hệ 16** trên Linux. Đổi sang số thập phân để ghép với `top -H -p <PID>` hoặc `ps -L -p <PID>`.

~~~bash
# Ví dụ convert 0x2b1c sang decimal bằng shell:
printf '%d\n' 0x2b1c

# Quan sát per-thread CPU trên Linux (read-only):
ps -L -p <PID> -o pid,tid,stat,pcpu,etime,comm
top -H -p <PID>
~~~

Không đồng nhất **Java thread ID `#137`**, `tid=0x...` trong VM metadata và **OS `nid`**. Thread names có thể trùng, đổi giữa releases hoặc bị framework dùng lại; khi so dumps hãy dùng **native thread ID + lifecycle + stack** và biết process có restart chưa. Với virtual threads, mapping một virtual task tới một carrier OS thread không cố định theo toàn bộ thời gian chạy.

## 6. Nhận diện các mẫu «không đọc socket» phổ biến trong Java

### 6.1. Executor pool bão hòa, accept vẫn hoạt động

Một HTTP frontend có acceptor/selector threads còn hoạt động, TCP connections được thiết lập, nhưng **worker pool xử lý request không có thread rảnh**. Các sockets có thể có dữ liệu trong kernel/Netty buffer trong khi handler chưa được schedule.

~~~text
ThreadPool:
  corePoolSize=32, maximumPoolSize=32
  activeCount=32, poolSize=32
  queueSize=10000, queuedTasks=9874
  completedTaskCount almost flat for 10 s

Example request worker:
  at com.example.OrderHandler.handle(OrderHandler.java:170)
  at com.example.CustomerClient.callDownstream(CustomerClient.java:55)
  at java.util.concurrent.CompletableFuture.join(...)
~~~

Chỉ số trên là **mô phỏng**. Nếu `activeCount=32` và queue tăng đều, ứng dụng đang thiếu năng lực xử lý hoặc bị chặn downstream/lock; không tự tăng maxPoolSize khi database/remote API cũng đang bão hòa. Trong một số server, network read event và request dispatch thuộc threads riêng, nên **Recv-Q có thể không tăng** dù application queue bão hòa: kernel reader vẫn lấy bytes vào userspace.

### 6.2. Netty event loop chạy blocking call

Các framework reactive/Netty thường kỳ vọng event-loop callbacks làm việc **không block lâu**. Chẳng hạn callback chờ JDBC sync, đọc file lớn, xử lý JSON nặng hoặc gọi `Thread.sleep` trên event loop làm chậm việc đọc/ghi trên **nhiều channels cùng loop**.

~~~text
"reactor-http-nio-3" RUNNABLE
    at com.example.ReportService.renderReport(ReportService.java:98)
    at com.example.ApiHandler.handle(ApiHandler.java:41)
    at reactor.core.publisher.Mono...(...)
    at io.netty.channel.nio.NioEventLoop.run(...)
~~~

**Kiểm chứng** bằng event-loop processing delay, pending tasks, JFR/CPU profile, 3–5 thread dumps và socket Recv-Q của những channels cùng loop. Nếu một snapshot nằm trong parsing bình thường, không đủ chứng minh block. Với Netty `autoRead=false` hoặc reactive backpressure, ứng dụng có thể **chủ động tạm đọc** vì consumer chưa demand; đó không nhất thiết là bug, nhưng vẫn có thể dẫn tới timeout nếu upstream/downstream contract không phù hợp.

### 6.3. Chờ connection pool database hoặc HTTP client

Ví dụ HikariCP pool hết connections:

~~~text
"http-worker-23" TIMED_WAITING (parking)
    at jdk.internal.misc.Unsafe.park(Native Method)
    at java.util.concurrent.locks.LockSupport.parkNanos(...)
    at com.zaxxer.hikari.pool.HikariPool.getConnection(...)
    at com.example.OrderRepository.find(...)
~~~

Đây là **worker chờ lấy DB connection**, không phải bằng chứng network TCP giữa client và Java bị mất. Thread khác có thể giữ DB connections và đang SQL slow/transaction leak. Kiểm **pool active/idle/pending/timeout metrics**, query durations, DB server responses, request traces và correlation với socket receive/write queues. Pool size tăng tùy tiện có thể làm database ngập connection.

### 6.4. Ứng dụng có lock convoy hay deadlock

Một lock dùng chung trong hot path có thể khiến hàng trăm handlers xếp hàng, tạo **head-of-line blocking**. Nếu một thread giữ synchronized lock trong lúc gọi network, các threads khác `BLOCKED` nhưng network TCP vẫn nhận ACK tại kernel.

~~~text
"worker-A" BLOCKED waiting to lock <0xABCD>
"worker-B" BLOCKED waiting to lock <0xABCD>
"worker-C" BLOCKED waiting to lock <0xABCD>
"slow-refresh" RUNNABLE locked <0xABCD> while executing remoteRefresh(...)
~~~

Xác minh owner lock kéo dài nhiều dumps, call timings và network/DB behavior của `slow-refresh`. Không tuyên bố Java monitor deadlock nếu không thấy chu trình chờ; trường hợp này có thể là **long critical section** hơn là deadlock.

### 6.5. GC pause và thread scheduling starvation có triệu chứng giống nhau

Cả **STW pause** lẫn **container bị CPU throttling nghiêm trọng** đều làm handlers không tiến triển, timeout đồng loạt. Nhưng GC logs có thể cho thấy không có pause dài, trong khi `cpu.stat` hoặc CPU scheduler metrics cho thấy container bị throttle; ngược lại 10s GC pause có thể xảy ra dù host vẫn có CPU rảnh.

Một event loop thread có `RUNNABLE` lúc dump chưa đủ để chọn giữa **CPU-bound loop**, **không được OS scheduling** và **native socket wait**. Xem CPU per-thread/OS scheduler, JVM execution samples, GC/safepoint logs và packet progression trước khi quy.

### 6.6. Ghi kết luận theo mức độ bằng chứng

| Phát hiện | Kết luận phù hợp | Chưa thể kết luận |
| --- | --- | --- |
| Nhiều workers `BLOCKED` cùng monitor, owner giữ lock qua 3 dumps | Lock contention có khả năng gây nghẽn request | Root cause owner chậm do CPU hay remote call nếu thiếu trace |
| Event loop có callback chậm trùng queue growth | Event loop delay liên quan backlog | Network underlay chắc khỏe tuyệt đối |
| Recv-Q tăng, reader progress dừng cùng GC pause | JVM pause là ứng viên mạnh gây chậm đọc | Đây là lỗi duy nhất cho mọi request |
| `SocketInputStream.read` chờ và Recv-Q 0 | Thread đang chờ peer gửi dữ liệu | JVM không đọc socket |
| HTTP worker pool queue tăng nhưng kernel Recv-Q 0 | App có thể đã nhận bytes vào userspace nhưng xử lý chậm | Mạng bị mất gói hoặc kernel không nhận |

## 7. GC và safepoint: «JVM dừng» thực sự nghĩa là gì?

**Stop-the-world** là khoảng thời gian JVM tạm dừng Java application threads để thực hiện một số VM/GC operations. Không phải mọi GC activity đều STW: collector hiện đại có các pha **concurrent** và các pha **pause**; thời gian giữa hai yêu cầu Java không tiến triển có thể còn bị ảnh hưởng bởi OS scheduling, I/O hoặc safepoint VM operations **không phải GC**.

### 7.1. Dấu hiệu từ unified JVM logging (JDK hỗ trợ)

Ví dụ giả định:

~~~text
[2026-12-08T14:02:10.050+0700][115.050s][info][gc,start] GC(204) Pause Young (Normal) ...
[2026-12-08T14:02:15.500+0700][120.500s][info][gc] GC(204) Pause Young ... 5450.000ms
~~~

Nếu gần mọi request ngừng tiến triển trong khoảng 14:02:10–14:02:15.5 và packet capture có TCP window pressure, đây là **correlation mạnh** giữa GC pause và application latency. Tuy nhiên phải xác nhận log thuộc **đúng JVM instance/PID**, clocks, collection pause duration và network flow. GC(204) chỉ là **ID sự kiện của JVM trong log này**, không phải mã nguyên nhân cố định.

### 7.2. Time-to-safepoint và actual pause

Một thao tác safepoint có thể có:

- **Thời gian đưa các Java threads tới safepoint** (synchronization/time-to-safepoint).
- **Thời gian thực hiện VM operation tại safepoint**.
- **Thời gian để threads tiếp tục sau pause**, chịu scheduler contention/cgroup throttling.

Nếu thời gian stop kéo dài nhưng GC phase ngắn, cần xem **safepoint logs** và native threads/JNI/no-safepoint regions tùy runtime. Không tự gọi một log `GC pause=20ms` là nguyên nhân cho gap 10 giây khi thiếu safepoint/scheduler evidence.

### 7.3. GC algorithms khác nhau và giới hạn tổng quát

| Collector / cơ chế | Ý nghĩa khi chẩn đoán | Cạm bẫy |
| --- | --- | --- |
| **G1** | Có pause young/mixed và các pha concurrent; đo actual pause durations | Không mặc định «mỗi GC là Full GC» |
| **Parallel GC / Serial GC** | Có thể tạo STW pauses tùy workload/heap | Không kết luận pause dài nếu chỉ thấy collection count tăng |
| **ZGC / Shenandoah** (khi JDK hỗ trợ) | Nhiều công việc concurrent, vẫn có safepoints/short pauses và overhead | Không gọi «zero pause tuyệt đối» hoặc loại trừ scheduler/GC effects |
| **Explicit GC / heap inspection** | Có thể gây pause hoặc overhead tùy VM/config | Không chạy `System.gc()`/heap dump làm phép thử production |
| **Safepoint không do GC** | JVM deoptimization/cleanup/các VM operations | GC-only metrics có thể bỏ sót |

**Kiểm collector/JDK version hiện hành** bằng `java -version` hoặc JVM command/flags được phép. Phân tích log theo **đúng collector và JDK**; các option JDK 8 và 9+ khác nhau đáng kể.

### 7.4. Đặt câu hỏi đúng

Khi có spike latency 8 giây, cần xác nhận: JVM có STW pause trùng khoảng đó không? Pause bắt đầu **trước hay sau** request đến? Có CPU throttling/host stall đồng thời? Threads có kẹt lock/DB độc lập không? **Một pause thật có thể là yếu tố góp phần, không nhất thiết là nguyên nhân duy nhất.**

## 8. Thu thread dump an toàn bằng jcmd/jstack và biết giới hạn

**Điểm đầu tiên:** xác nhận PID thực của Java application và JDK/JRE tooling có sẵn. Container có thể chạy Java dưới PID 1, nhưng PID 1 cũng có thể là shell/launcher; cùng Pod còn có sidecars. Đọc process tree, start time và command line trong phạm vi được phép thay vì đoán PID.

### 8.1. Quy trình quan sát trước khi attach

~~~bash
# Trên host Linux/container namespace được phép:
date -Is
ps -eo pid,ppid,lstart,etime,stat,pcpu,pmem,args

# Nếu có JDK tools và cùng security context:
jcmd -l

# Xác minh phiên bản/runtime:
java -version
~~~

`jcmd -l` đôi khi không thấy Java process vì **khác user, container PID namespace, attach disabled, image chỉ có JRE hoặc runtime không hỗ trợ**. Đừng kết luận JVM chết khi `jcmd` không liệt kê nó. `ps` cũng có thể bị PID namespace giới hạn; `jcmd` hoạt động tốt nhất trong môi trường/UID và quyền phù hợp với Java process. Đọc lệnh startup có thể lộ secrets trong command-line arguments; **redact** trước khi đưa vào ticket.

### 8.2. Chụp dump với jcmd và jstack (cân nhắc overhead)

~~~bash
# PID minh họa, cần thay bằng PID xác minh:
jcmd <PID> Thread.print -l

# Khi có jstack phù hợp JDK/OS:
jstack -l <PID>
~~~

Hai lệnh này **không phải thao tác miễn phí**: thread dump dài có overhead, quá trình attach/runtime synchronization có thể tạo biến động, đặc biệt JVM hàng nghìn threads hoặc đang không đáp ứng. Một số JDK flag/command khác nhau; nếu không biết syntax, dùng `jcmd <PID> help Thread.print`. Không cố lặp vô hạn khi attach không đáp ứng.

**Nên thu nhiều snapshot** khi được phê duyệt (ví dụ 3 lần cách nhau 3–5 giây trên một incident mà yêu cầu như vậy), ghi timestamp **ngay trước và ngay sau từng lần**. Nếu dump mất 2 giây để thu, ghi đó là **khoảng đo**, không coi toàn bộ dump là ảnh chụp tuyệt đối đúng một nanosecond. Khi hệ thống bị nghẽn, thao tác dump có thể hoàn thành sau khi pause kết thúc; một dump «bình thường» không loại trừ GC pause trước đó.

### 8.3. Đọc-only về mặt cấu hình khác «không có tác động»

| Công cụ | Dữ liệu | Tác động/rủi ro |
| --- | --- | --- |
| `jcmd <PID> Thread.print -l` | Java/platform thread stacks/monitors tùy JDK | Attach/VM handshake overhead, output có class names, metadata |
| `jstack -l <PID>` | Stack traces và lock info | Có thể tốn CPU, phụ thuộc attach/JDK compatibility |
| `kill -3 <PID>` trên Linux/HotSpot | Thường yêu cầu JVM xuất thread dump ra stderr/stdout | Dễ làm log lớn, không ghi vào terminal bạn tưởng, signal behavior phụ thuộc JVM |
| `jcmd <PID> GC.heap_info` | Tóm tắt heap metadata | Tác động thấp hơn heap dump nhưng vẫn là diagnostic command |
| `jcmd <PID> GC.class_histogram` | Phân bố instance/classes | Có thể yêu cầu heap traversal/stop-the-world, **không mặc định an toàn** |
| Heap dump / force GC | Chi tiết heap hoặc buộc collection | Có thể rất tốn CPU/disk/pause; không thực hiện chỉ để kiểm network |

**Không gửi `SIGQUIT/kill -3` như thao tác thay thế tự động** nếu cần tuân thủ giới hạn log/observability. JVM có thể tạo heap/thread dump theo flags khác nhau; Linux signal không thể coi là portable sang Windows. Trong lab hoặc sự cố được phép, hãy xác minh trước output sink (container stdout, systemd journal, logging sidecar), log rotation và tác động.

### 8.4. Cách phân tích 3 snapshots

Tạo bảng cho **threads liên quan tới request path**, không đếm tổng `RUNNABLE` rồi kết luận:

| Thread/identity | T0 stack/state | T+5 s | T+10 s | Ý nghĩa |
| --- | --- | --- | --- | --- |
| `reactor-http-nio-3` | `PriceService.calculateSlowly` RUNNABLE | Cùng stack | Cùng stack | Có dấu hiệu callback chạy quá lâu; cần CPU/JFR |
| `http-worker-21` | `HikariPool.getConnection` TIMED_WAITING | Cùng stack | Timeout, stack khác | Chờ DB pool có thể chặn handler |
| `http-worker-22` | `LinkedBlockingQueue.take` WAITING | Cùng | Cùng | Có thể là idle worker, chưa chứng minh nghẽn |
| `cache-refresh-1` | `locked <0x...>` | Giữ lock | Rời lock | Lock owner kéo dài, kiểm downstream |

**Thread names có thể bị tái sử dụng**, IDs đổi khi thread kết thúc/tạo mới; so PID/start time và native identity. Một virtual thread task có thể chuyển carrier, nên theo **virtual-thread identity/task/request trace** nếu JVM hỗ trợ. T0 và T+5 là ví dụ, không yêu cầu mọi production phải dump theo cadence đó.

### 8.5. Đọc thread-state counts cẩn thận

Số **WAITING** lớn trong worker pool có thể là bình thường. Số **BLOCKED** tăng mạnh cùng một monitor trên critical path đáng kiểm hơn. Số **RUNNABLE** cao đồng thời CPU/process near limit có thể gợi ý busy workers; nhưng nếu CPU thấp và OS threads sleep trong native socket read, đó lại là chờ I/O. Không dùng một thread-state histogram tách khỏi **OS CPU, queues, GC logs và packet evidence**.

## 9. Java Flight Recorder và GC/safepoint logs: đo pause, scheduling và I/O

Java Flight Recorder (**JFR**) có thể cung cấp **timed events và stack traces** giúp tránh suy diễn quá nhiều từ thread dump. Cấu hình `default`/`profile`, event settings và availability thay đổi theo JDK build; dữ liệu có thể chứa hostnames, SQL/URLs, method names hoặc request metadata, vì vậy cần phê duyệt và cơ chế lưu trữ phù hợp.

### 9.1. Chỉ đọc trạng thái JFR có sẵn trước

~~~bash
# Quan sát JFR recording status; không tự bật recording:
jcmd <PID> JFR.check

# Khám phá các tùy chọn đúng phiên bản:
jcmd <PID> help JFR.check
jcmd <PID> help JFR.start
~~~

Nếu JFR chưa bật, **không tự khởi động một recording production** trong bài thực hành chỉ đọc. Khi đội vận hành cho phép, dùng thời lượng và settings có kiểm soát, ngân sách disk/CPU và đường lưu giữ an toàn; không ghi file lên node quá đầy disk. Một số events (SocketRead/Write, monitor contention, thread park, execution sample, GC phases) phụ thuộc cấu hình threshold và runtime; việc **không thấy event** không tự chứng minh activity không xảy ra.

### 9.2. Những nhóm JFR events đáng xem

| Nhóm | Ví dụ loại dữ kiện | Câu hỏi |
| --- | --- | --- |
| **GarbageCollection / GCPhasePause** | Start time, duration, collector/phase | Có pause trùng latency gap không? |
| **Safepoint / VM operations** | Safepoint/VM operation timings khi có event/log | Thời gian stop có đến từ GC hay thao tác VM khác? |
| **ExecutionSample / CPU load** | Sampled stack traces, method hot spots | Event loop/handler bận tính toán hay bị scheduler delay? |
| **JavaMonitorEnter / JavaMonitorWait** | Monitor contention/wait duration (khi enabled) | Có owner lock gây chặn hàng loạt handlers? |
| **ThreadPark** | Park durations/stack (khi enabled) | Workers/virtual tasks chờ pool/lock/future bao lâu? |
| **SocketRead / SocketWrite** | Duration/bytes/remote address ở các IO paths có instrumentation | Thread đang chờ peer, đọc bao nhiêu, write bị block? |
| **Virtual-thread events** | Pinning/start/end/scheduling tùy JDK và settings | Có carrier pinning hoặc virtual task starvation? |

Tên chính xác, availability và overhead **khác giữa JDK versions**; hãy xem JFR event metadata của runtime đang chạy, không cài assumption rằng mỗi Netty native transport đều phát cùng `jdk.SocketRead` event.

### 9.3. Unified logging của JDK 9+ và JDK 8

Ví dụ **tùy chọn startup** cho một hệ thống lab/JDK tương thích:

~~~bash
# Ví dụ cấu hình khi KHỞI ĐỘNG một JVM trong LAB, không chạy lên process hiện có:
java '-Xlog:gc*,safepoint:time,uptime,level,tags' -jar app.jar
~~~

Khi muốn log ra file, phải có retention/rotation và kiểm disk; cú pháp `-Xlog`/tags có thể thay theo JDK/collector, kiểm `java -Xlog:help` với runtime. Với JDK 8, hệ thống logging có thể dùng các flags kiểu `-XX:+PrintGCDetails` và timestamp options **khác hoàn toàn** unified logging của JDK 9+. **Không thêm JVM startup flags vào production khi chưa có change approval**; ưu tiên sử dụng logs có sẵn.

Ví dụ một dòng GC log:

~~~text
[2026-12-08T14:02:15.500+0700][120.500s][info][gc] GC(204) Pause Young (...) 5450.000ms
~~~

Từ đó có thể nói JVM **báo** GC pause ~5.45s tại mốc tương ứng; không thể tự khẳng định vì sao GC pause dài (heap pressure, allocation rate, host scheduling, swapping, memory/cgroup pressure, collector options) nếu thiếu các metrics khác. Cần xét heap usage before/after, GC causes, allocation rate, CPU/container statistics và system logs.

### 9.4. Phân biệt JVM pause với Linux CPU throttling

Với container cgroup v2 (nếu quyền và đường mount cho phép), đọc-only:

~~~bash
# Ví dụ từ đúng container cgroup, path có thể khác:
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

`cpu.stat` có thể có `nr_throttled`, `throttled_usec` hoặc các counters khác; đọc **hai mẫu cách nhau một khoảng** để tính delta, không chỉ nhìn số tích lũy. Một số containers dùng cgroup v1 hoặc có mount/path khác; lệnh lỗi path không chứng minh không có throttling. Mức CPU **bình quân** thấp nhưng event loop bị scheduling delay vẫn có thể gây tail latency. GC pause và CPU throttling **có thể xảy ra cùng lúc**.

### 9.5. Một ví dụ phân biệt từ timestamp

~~~text
14:02:10.0  Java handler progress stops
14:02:10.1  GC log: pause begins
14:02:15.5  GC log: pause ends (5.4 s)
14:02:15.6  Handler resumes and sends response

=> Pause có tương quan thời gian mạnh; cần đối chiếu PID và network.

14:08:10.0  Handler progress stops
14:08:10.0–14:08:16.0  GC logs: không có long pause
14:08:10.0–14:08:16.0  cpu.stat throttled delta tăng mạnh
14:08:16.1  Handler resumes

=> Nghi CPU quota/scheduling pressure; không gọi đây là GC STW.
~~~

Một số JVM safepoints không hiện trong GC-only logs; khi có gap lớn không thấy GC, cần xem **safepoint logs** trước khi bác bỏ mọi JVM pause. Tránh suy từ correlation thành causation nếu còn DB/lock/network events cùng thời điểm.

## 10. Linux socket diagnostics: đọc đúng Recv-Q, Send-Q và kernel limits

Trên node chạy Java (hoặc **network namespace của container thật**), bắt đầu bằng công cụ read-only:

~~~bash
date -Is
ss -lnt
ss -tnp
ss -tin
ss -s

# Chỉ lọc TCP socket thuộc service port đã xác nhận:
ss -tin '( sport = :8443 )'
~~~

`ss -p` thường cần quyền phù hợp để hiển thị process/fd; không thấy process name do quyền **không nghĩa socket không thuộc Java**. `ss -tin` thông tin TCP internals có format tùy kernel/iproute2. `ss -s` là tổng quan namespace hiện tại, không đủ xác định process cụ thể.

### 10.1. Phân tích Recv-Q theo thời gian

Ba snapshot giả định cho cùng một TCP 5-tuple:

~~~text
T0    ESTAB Recv-Q=0     Send-Q=0   192.0.2.20:8443 198.51.100.40:52510
T+2s  ESTAB Recv-Q=65536 Send-Q=0   192.0.2.20:8443 198.51.100.40:52510
T+4s  ESTAB Recv-Q=131072 Send-Q=0  192.0.2.20:8443 198.51.100.40:52510
~~~

**Nếu** application đã được gửi dữ liệu liên tục và socket là server/backend đang điều tra, Recv-Q tăng qua các snapshots chứng minh **kernel còn dữ liệu chưa được userspace lấy ra** tại các thời điểm đó. Nó không nói chính xác **luồng Java** nào cần đọc hay liệu framework đang cố ý backpressure. So JFR/stack/active handler/selector/event loop, và kiểm socket fd ownership.

### 10.2. Giới hạn khi Recv-Q bằng 0

Recv-Q=0 **không loại trừ application không xử lý**: NIO reader có thể đã copy bytes vào pooled direct buffers/ByteBuf, TLS engine buffers hoặc HTTP parser, sau đó handlers kẹt hàng đợi. Khi này TCP receive window có thể vẫn mở nhưng **HTTP response latency tăng**. Cần metrics application queue depth, event loop processing, parser/h2 stream flow control và request span.

### 10.3. Send-Q tăng và chậm ghi response

Nếu Java đã tạo response và kernel có **Send-Q lớn** hoặc TCP retransmissions, vấn đề có thể ở **remote receiver không đọc, network congestion/packet loss/PMTU, proxy/LB flow control hoặc bandwidth**. Không mặc định server «không đọc request». Đối chiếu source/destination của socket và phía nào đang là TCP sender; `ss -tin` có các trường như `unacked`, `retrans`, `rto`, `cwnd` tùy kernel.

### 10.4. Socket buffers và TCP Zero Window

`SO_RCVBUF`, autotuning và TCP window scaling ảnh hưởng cách receiver quảng bá window. Đừng tự tăng `net.core.rmem_max` hoặc Java `Socket.setReceiveBufferSize` để «chữa» event-loop bị block: nó có thể chỉ cho phép tích tụ **nhiều bytes hơn trước khi zero window**, tăng memory usage mà không sửa reader scheduling. Tương tự, `SO_SNDBUF`/MSS/rmem không chữa một worker chờ DB connection.

### 10.5. Kernel packet backlog và CPU starvation

Nếu Recv-Q tăng đồng thời **socket drops hoặc backlog drops**, cần xem kernel counters và NIC queues (theo quyền), nhưng không đồng nhất socket Recv-Q với `netdev backlog`. Một host CPU-throttled có thể làm cả JVM và softirq/network processing trễ; lúc đó packet có thể bị drop **trước khi vào TCP socket**. Lệnh `ss` chỉ phản ánh sockets còn tồn tại, không mô tả mọi packet đã đi qua LB/firewall/CNI.

## 11. Ghép tcpdump/Wireshark với thread dump và ứng dụng Java

Một pcap đúng vị trí giúp phân biệt **client chưa gửi đủ bytes**, **server kernel nhận mà JVM chưa đọc**, **server không gửi response**, và **server đã gửi nhưng peer/đường mạng không ACK**. Nếu có reverse proxy, TLS offload hoặc Kubernetes Service/NAT, phải xác định **TCP 5-tuple ở đúng chặng**.

### 11.1. Chốt capture point và đúng socket

~~~text
Client public: 198.51.100.40:52510
Proxy frontend: 203.0.113.20:443
Proxy backend:  10.0.1.15:46100 → 192.0.2.20:8443
Java process:   192.0.2.20:8443

Client → Proxy: TCP connection A, TLS client-facing.
Proxy → Java:  TCP connection B, backend TLS/HTTP tùy cấu hình.

Trên máy Java cần kiểm connection B:
  10.0.1.15:46100 ↔ 192.0.2.20:8443

Không tìm source IP 198.51.100.40 trong backend pcap
nếu proxy đã tạo TCP connection mới với source 10.0.1.15.
~~~

Lệnh `ss -tnp`, proxy access logs và backend request IDs giúp xác định flow. Nếu client URL chạy qua HTTP/2, **nhiều requests/streams có thể multiplex qua một TCP connection**; một socket queue không ánh xạ 1:1 với một request ID. Trong gRPC streaming, một TCP connection có thể tồn tại hàng giờ và host/proxy thỉnh thoảng phát keepalive PING.

### 11.2. Capture giới hạn theo host/port

~~~bash
# Trong network namespace của Java backend, khi được cấp quyền:
sudo tcpdump -ni eth0 -s 200 -c 200 \
  'tcp and host 10.0.1.15 and port 8443'

# Nếu cần xem ICMP/ICMPv6 cùng traffic TCP trên đúng interface:
sudo tcpdump -ni eth0 -s 200 -c 250 \
  'tcp port 8443 or icmp or icmp6'
~~~

`-c` giới hạn số packet, `-s 200` chủ yếu thu headers và phần payload đầu; pcap vẫn có thể chứa metadata hoặc nội dung nhạy cảm. Không bắt **`-s 0`, toàn host, thời gian vô hạn** trên production khi chưa có phê duyệt. Linux có thể dùng **XDP/eBPF/offload** khiến hook capture không thấy mọi packet; kiểm capture counters/dropped packets và vị trí thực.

### 11.3. Dấu vết giả định của TCP Zero Window

~~~text
14:02:11.100 C→S  TCP 52510 > 8443, seq=1001:5097, len=4096
14:02:11.101 S→C  TCP 8443 > 52510, ack=5097, win=2048
14:02:11.150 C→S  TCP 52510 > 8443, seq=5097:7145, len=2048
14:02:11.151 S→C  TCP 8443 > 52510, ack=7145, win=0
14:02:12.000 C→S  TCP ZeroWindowProbe (theo phân tích Wireshark)
14:02:15.650 S→C  TCP Window Update, win>0
~~~

Đây là **mô phỏng ở một chặng TCP trực tiếp**, không phải output tcpdump/Wireshark nguyên văn. `win` trong IP/TCP header có thể là **raw window**; effective window cần tính **window scaling** và tình trạng của stream. Một **TCP Zero Window** do receiver quảng bá là dấu hiệu **receiver không sẵn sàng nhận thêm bytes vào TCP receive window** tại thời điểm đó, chưa xác định nguyên nhân (JVM pause, reader chậm, downstream backpressure, kernel resource pressure).

Nếu thời gian window bằng 0 **trùng** GC pause, Recv-Q tăng, JFR không thấy reader progress và các sockets khác cũng pause, đây là mối liên hệ mạnh. Nếu window chỉ bằng 0 ở **một** kết nối gRPC streaming trong khi JVM/threads khác khỏe, xem application consumer và HTTP/2 flow control ở stream đó.

### 11.4. Wireshark/TShark: lọc và diễn giải

Các display filters minh họa trong Wireshark:

~~~text
tcp.stream == 12
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.analysis.retransmission
tcp.analysis.zero_window_probe
tcp.flags.reset == 1
tcp.port == 8443
~~~

`tcp.stream` index chỉ có ý nghĩa trong **pcap đang mở**; không dùng index 12 của pcap A để tìm «cùng kết nối» trong pcap B. Các trường phân tích như `tcp.analysis.retransmission` là **suy luận của dissector từ packet sequence/timing**, có thể false positive nếu capture thiếu một hướng, offload hoặc out-of-order. Kết nối TLS mã hóa không cho đọc HTTP body dễ dàng trong pcap; dùng **request tracing/server metrics**, không mặc định giải mã payload production.

### 11.5. Các tổ hợp quan sát có sức phân biệt

| Network capture | `ss` | JVM/thread dumps | Giả thuyết ưu tiên |
| --- | --- | --- | --- |
| DATA đến + ACK, sau đó win→0 | Recv-Q tăng | GC pause trùng mọi threads stopped | JVM pause có thể làm reader ngừng |
| DATA đến + ACK, window vẫn mở | Recv-Q thường gần 0 | Handler pool queue tăng | Bytes đã vào userspace nhưng dispatch chậm |
| DATA chưa tới server | Không có corresponding Recv-Q | JVM bình thường | Client/proxy/path trước server, không đổ cho JVM |
| Server gửi DATA, client không ACK | Server Send-Q/retransmits tăng | Java writer đã hoàn tất write-to-kernel | Remote receive/path/PMTU/loss hoặc client |
| SYN đến, server RST ngay | LISTEN check | App socket không listen đúng port hoặc reject path | Port/listener/firewall; không quy do GC chỉ từ RST |
| TCP/TLS OK, HTTP/2 stream stall | TCP queues có thể bình thường | Consumer/backpressure hoặc handler waits | HTTP/2 flow control/request processing |

### 11.6. Vì sao ACK không chứng minh Java handler đã đọc?

TCP kernel gửi ACK khi nhận data theo state TCP; Java có thể chưa thực hiện read. Ở nhiều frameworks, dữ liệu còn có thể được NIO transport đọc vào direct buffers rồi chưa tới handler. Ngược lại, **không thấy ACK** có thể do đường về/network, socket buffer policy hoặc capture thiếu; cần quan sát **cả hai hướng**.

Muốn chứng minh Java **đã đọc và xử lý**, tốt nhất kết hợp **bytes-read metrics/transport instrumentation, application decode/dispatch events, request ID + handler spans**, không dùng ACK làm thay thế application log.

## 12. Blocking I/O, NIO selector, TLS và gRPC: không cùng một kiểu chặn

### 12.1. Blocking socket read: thread đang đợi peer

~~~text
"http-worker-17" RUNNABLE
  at sun.nio.ch.SocketDispatcher.read0(Native Method)
  at java.net.Socket$SocketInputStream.read(...)
~~~

Nếu Recv-Q≈0, client packet capture cho thấy **chưa gửi thêm bytes**, thread này có thể đang hoạt động đúng theo **blocking read contract**. Nó không phải ví dụ Java «không đọc socket», mà là Java **đang đợi dữ liệu**. Kiểm client request body đã hoàn tất chưa, HTTP `Content-Length`/chunking, half-close, proxy buffering, read timeout và TCP FIN/RST.

### 12.2. Selector ở `epollWait` có thể là hoàn toàn bình thường

~~~text
"nio-selector-1" RUNNABLE
  at sun.nio.ch.EPoll.wait(Native Method)
  at sun.nio.ch.EPollSelectorImpl.doSelect(...)
  at java.nio.channels.Selector.select(...)
~~~

Một selector **đang chờ readiness events** có thể là dấu hiệu idle, không phải kẹt. Nếu socket kernel có data nhưng selector liên tục không wake/đọc, kiểm **channel registration, interestOps, autoRead, selector wakeup, event-loop task starvation và framework bugs**; cần thu nhiều snapshots/counters trước khi kết luận kernel epoll broken. Readiness event không bảo đảm handler xử lý hết bytes; selector có thể chỉ copy dữ liệu qua userspace queue.

### 12.3. Đọc socket nhưng đẩy backlog xuống userspace

Trong một Netty HTTP server giả định:

~~~text
TCP receive buffer → Netty ByteBuf → HTTP decoder
   → queued reactive task → request handler → JDBC pool
~~~

`Recv-Q=0` và TCP window bình thường, nhưng reactive task queue hoặc thread pool pending tăng. Khi xử lý chậm vì DB pool, kết quả là HTTP timeout dù **network reader vẫn hoạt động**. Trường hợp này cần instrument **dispatch queue latency**, active vs pending handlers và downstream calls thay vì cố tăng TCP receive buffer.

### 12.4. TLS không phải chỉ một lần read/write

TLS record có thể dài hơn một TCP segment; TLS handshake có các lượt trao đổi; `SSLEngine.unwrap()`/`wrap()` có thể cần thêm bytes từ socket hoặc có output chờ gửi. Một stack ở `SSLEngine.unwrap` không tự chứng minh socket không đọc, vì nó có thể đang xử lý record đã nằm trong userspace. **Certificate verification, SNI/ALPN, mTLS và TLS renegotiation hoặc post-handshake behavior (tùy protocol/version)** có thể gây delay/lỗi khác TCP loss. Khi TLS handshake timeout, ghép TLS log, packet sizes và JVM CPU/GC thay vì mặc định network packet mất.

### 12.5. HTTP/2/gRPC multiplexing và flow control

HTTP/2 có **flow-control windows ở stream và connection level** riêng với TCP receive window. Nếu application gRPC không consume inbound stream hoặc không request demand, transport có thể ngừng gửi WINDOW_UPDATE cho một stream mà **TCP socket vẫn tiếp tục đọc các frames khác**.

~~~text
Client TCP connection → Java gRPC server
  Stream 7: response writes blocked bởi HTTP/2 window/demand
  Stream 9: request xử lý bình thường
  Stream 11: handler chờ database pool
~~~

Một TCP `Recv-Q` phản ánh toàn connection, **không chia theo HTTP/2 stream**. Với gRPC, xem **per-method queue/active, flow-control and deadline metrics**, server spans và channel/executor stats; không dùng «TCP zero window» như từ đồng nghĩa với «gRPC request not consumed». Tương tự deadline expiry ở gRPC có thể xảy ra dù TCP connection healthy.

### 12.6. Chẩn đoán khi Netty `autoRead=false`

Netty/framework có thể dùng read backpressure theo chủ đích: dừng đọc từ socket để giới hạn memory khi downstream chậm. Nếu `autoRead=false`, `Recv-Q` tăng và TCP window thu hẹp **có thể là cơ chế bảo vệ bình thường**, nhưng một cấu hình consumer demand lỗi có thể khiến không bao giờ resume. Cần kiểm:

- Ai/điều kiện nào tắt và bật auto-read; metric pending requests/bytes.
- Lúc downstream giảm backlog, có `read()`/demand tiếp tục không?
- Có timeout contract giữa client/proxy/server bị vi phạm vì tốc độ tiêu thụ chậm?
- Có event loop blocking hoặc JVM pause làm trì hoãn việc bật lại?

Không ép `autoRead=true` trên mọi connection để chữa symptom: có thể làm quá tải heap/direct memory và tăng nguy cơ OOM.

## 13. Containers và Kubernetes: xác định đúng PID, namespace và JVM

Java trong container làm việc chẩn đoán phức tạp hơn vì **PID namespace, network namespace, cgroup quota**, sidecars, ephemeral pods và LB/Ingress tạo nhiều TCP chặng.

### 13.1. Chọn đúng Pod và container

~~~bash
# Chỉ đọc Kubernetes objects trong namespace được giao:
kubectl config current-context
kubectl -n shop get pods -o wide
kubectl -n shop get pod java-api-abc -o yaml

# Kiểm container images/restarts và tình trạng:
kubectl -n shop describe pod java-api-abc
~~~

`shop/java-api-abc` là ví dụ. Một Pod có app container và sidecar proxy chia sẻ network namespace nhưng có **process namespaces không nhất thiết giống nhau** tùy cấu hình. Chạy `jcmd` vào sidecar có thể không thấy PID Java; chạy `ss` trong app container có thể thấy sockets cùng Pod nhưng không hiển thị owning PID nếu permission/PID namespace khác.

### 13.2. Lệnh quan sát từ đúng container

~~~bash
# Những lệnh này chỉ dùng khi container có tool và chính sách cho phép:
kubectl -n shop exec pod/java-api-abc -c app -- ps -ef
kubectl -n shop exec pod/java-api-abc -c app -- ss -tn

# Nếu image app có JDK tools và user đủ quyền:
kubectl -n shop exec pod/java-api-abc -c app -- jcmd -l
~~~

**Không mặc định PID 1 là JVM** nếu process tree dùng init/shell launcher. `kubectl exec` vào container chạy **một process mới** và có thể gây overhead, dù các lệnh quan sát không sửa Kubernetes objects. Nếu image distroless không có `sh/ps/jcmd/ss`, không tự đổi image, deploy privileged debug pod hay attach host netns khi chưa được phép.

### 13.3. CPU/memory cgroups và OOM

Một Java pod có CPU limit thấp so với tải event loops/GC threads có thể bị throttled; một pod có memory limit áp lực có thể xảy ra GC thường xuyên hoặc bị OOMKilled. Đọc:

~~~bash
kubectl -n shop get pod java-api-abc -o jsonpath='{.status.containerStatuses}{"\n"}'
kubectl -n shop describe pod java-api-abc

# Nếu metrics-server đang có và RBAC cho phép:
kubectl -n shop top pod java-api-abc --containers
~~~

`kubectl top` chỉ là snapshot/resource metric, có sampling/lag; không xác định time-to-safepoint hoặc CPU per Java thread. Pod restarts có thể làm **JVM uptime/GC IDs/thread IDs reset**, vì vậy ghi Pod UID, container ID và start time để tránh ghép logs của JVM cũ với pcap mới.

### 13.4. Mạng sidecar và proxy có thể khác Java socket

~~~text
External client → Ingress:443
Ingress → Sidecar proxy:15006/port được cấu hình
Sidecar → Java application:8080
Java application → DB:5432
~~~

Port numbers là ví dụ tùy mesh; không xem 15006 là universal. Java process có thể **không trực tiếp sở hữu socket TCP/443 của client**. Khi external requests timeout, đo từng chặng: LB/Ingress, sidecar-to-app và app-to-DB. `Recv-Q` của proxy socket không đồng nghĩa `Recv-Q` của Java backend. TLS termination/mTLS có thể thuộc mesh sidecar, không phải JVM; xem request IDs/trace IDs và service mesh metrics.

## 14. Quy trình điều tra 14 bước có thể lặp lại

Trước khi dùng thread dump, hãy định vị **tầng xảy ra chậm**; trước khi đổ cho mạng, hãy xem **dữ liệu đã vào kernel và người đọc Java có được schedule hay không**. Một quy trình hiệu quả nên thay đổi ít nhất có thể trạng thái cần quan sát.

1. **Ghi triệu chứng nghiệp vụ:** thời điểm bắt đầu/kết thúc, route HTTP/gRPC, client, HTTP status/gRPC code, timeout config và request ID; spike toàn dịch vụ hay chỉ vài connections?
2. **Xác định đúng process JVM:** host/container/namespace, PID, JDK/vendor/version, JVM startup time, app version/instance, backend IP:port, số lần restart.
3. **Phân chia TCP connections:** client→LB/proxy và proxy→Java; DNS/IPv4/IPv6, TLS termination, source IP:port sau NAT, backend server socket và 5-tuple cần theo dõi.
4. **Thu baseline hệ thống:** CPU/memory/disk/GC/thread counts, process CPU/per-thread CPU, container cgroup throttling, OS network errors/drops, event-loop lag, active/pending request counts.
5. **Xem GC và safepoint logs/JFR có sẵn:** tìm pauses/VM operations khớp timeline. Nếu logs không bật, ghi giới hạn; không vội bật profiling production.
6. **Thu thread dumps có điều kiện:** chọn đúng PID; khi được duyệt, lấy nhiều snapshots cách nhau có timestamp, giữ ngữ cảnh native thread IDs, monitors, pool/executor queues.
7. **Kiểm socket state/queues:** `ss -tnp` và `ss -tin` trong đúng netns, đặc biệt ESTABLISHED `Recv-Q`, `Send-Q`, retransmits và số connections; đọc nhiều samples cùng tuple.
8. **Đọc packet ở đúng chặng:** có TCP DATA tới server chưa, server ACK/window thế nào, client có gửi đủ headers/body, server có gửi response/RST/FIN?
9. **Ghép socket với Java reader path:** fd/PID nếu có, selector/event loop/worker/virtual thread, JFR SocketRead/Write nếu enabled, Netty/Servlet metrics, userspace queue.
10. **Định vị nơi request bị dừng:** trước socket read, giữa read và parser, queue dispatch, monitor lock, JDBC/HTTP client pool, remote dependency, response write.
11. **Loại trừ lỗi cạnh tranh:** network loss/PMTU, client gửi chậm, TLS/SNI, HTTP2 flow control, slow DB, CPU quota/throttling, GC, Linux scheduling/backpressure.
12. **Thử phản chứng tối thiểu:** từ cùng client/URL nhưng request nhỏ/lớn, một backend cụ thể so với LB, cold/new connection so với keepalive; giữ tối đa các biến không đổi và chỉ thử khi được phép.
13. **Đề xuất biện pháp theo nguyên nhân đã kiểm:** cải thiện listener/reader scheduling, offload blocking calls, giải lock, điều chỉnh pool/dependency/backpressure hoặc JVM GC/cgroup theo change control.
14. **Xác nhận sau thay đổi:** network queues và windows, event-loop delay, GC pause p95/p99/max, active/queued tasks, handler latency, error/timeout rate, memory/CPU, security/availability; có rollback.

### 14.1. Bảng phân loại triệu chứng nhanh

| Triệu chứng đầu vào | Hướng đo đầu tiên |
| --- | --- |
| DNS/TCP connect thất bại trước khi tới server | DNS/IP/route/firewall/LB, chưa cần JVM thread dump |
| TCP đến backend, server gửi RST ngay | Listener/port/host firewall, backlog/reject, service restarts |
| TCP established nhưng không có response byte | `ss` queues + GC/safepoint + handler trace + pcap |
| TCP window thu hẹp về zero ở **server receive side** | Java reader progress, Recv-Q, event-loop stall/GC/intentional backpressure |
| Server gửi DATA, client không ACK | Remote window/network loss/return path, Send-Q/retransmit |
| TCP/HTTPS pass, một gRPC method timeout | Handler/dependency/HTTP2 flow control/deadlines |
| Spike chỉ sau JVM restart/rolling deploy | PID/cold-start/JIT/classloading/GC/connection pool and backend selection |
| Spike chỉ khi CPU quota bị chạm | Cgroup throttling, scheduling, CPU-heavy handlers |

## 15. Cây quyết định kết hợp JVM và TCP

~~~mermaid
flowchart TD
    A["HTTP/gRPC timeout tại client"] --> B["Đúng backend JVM/PID,\nrequest ID và TCP connection?"]
    B --> C{"SYN/TLS đến backend Java?"}
    C -- "Không" --> D["Client/LB/DNS/route/firewall\nkhông vội phân tích GC"]
    C -- "Có" --> E{"TCP established và DATA đến kernel?"}
    E -- "Không" --> F["Connection state, TLS,\nrequest body/proxy path"]
    E -- "Có" --> G["Xem Recv-Q, receive window\nvà request trace"]
    G --> H{"Recv-Q tăng / zero window?"}
    H -- "Có" --> I["JVM GC/safepoint?\nevent-loop blocked? reader paused?"]
    H -- "Không" --> J["Userspace queue / worker pool /\nHTTP2 flow-control / DB"]
    I --> K{"JVM có pause trùng timeframe?"}
    K -- "Có" --> L["GC/safepoint evidence,\nCPU/memory/cgroup và pause cause"]
    K -- "Không" --> M["Thread dumps nhiều mốc,\nlock owner / event loop lag"]
    J --> N{"Server có cố ghi response?"}
    N -- "Không" --> O["Handler/DB/auth/downstream\nqueue/deadlock"]
    N -- "Có" --> P["Send-Q / remote window /\npacket loss / proxy"]
    L --> Q["Phản chứng + sửa có phê duyệt,\nđo lại same flow"]
    M --> Q
    O --> Q
    P --> Q
    D --> Q
    F --> Q
~~~

**Cây quyết định hướng xác định phép đo tiếp theo**, không tuyên bố chỉ có một nguyên nhân. Một JVM có thể có GC pause trùng lúc downstream DB chậm; Netty backpressure có thể làm Recv-Q tăng mà đó là kết quả của queue saturation, không phải nguồn gốc đầu tiên. Cần tìm **điểm đầu tiên không còn progress** trên timeline.

### 15.1. Ghi PASS/FAIL/UNKNOWN thay vì suy từ log không thấy

~~~text
H1: Client đã resolve đúng backend/frontend IP.
H2: TCP handshake hoàn tất ở connection client→proxy.
H3: Proxy/backend TCP handshake hoàn tất.
H4: Request DATA đã tới kernel Java.
H5: Java reader đã tiêu thụ bytes khỏi kernel.
H6: Framework đã dispatch request tới handler.
H7: Handler có worker/CPU và không bị lock/DB pool chặn.
H8: JVM không có pause/scheduling gap trùng thời điểm.
H9: Response đã được Java ghi vào socket.
H10: Proxy/client nhận được response.
~~~

**UNKNOWN là trạng thái có giá trị**, ví dụ không có JFR SocketRead event hoặc container không có jcmd; không được tự chuyển thành FAIL. Với HTTP/2/gRPC, H5/H6 phải xét nhiều streams cùng socket, không áp kiểu 1 TCP=1 request.

## 16. Mười hai ca chẩn đoán thực tế

### Ca A — GC pause làm kernel nhận bytes nhưng Java không tiến triển

**Triệu chứng:** Trong 6 giây, nhiều clients timeout đồng thời; TCP connections backend vẫn ESTABLISHED, trên host có Recv-Q tăng ở nhiều sockets và một vài TCP Zero Window. Sau đó response lại đến dồn dập.

**Bằng chứng:**

~~~text
14:02:10.050  JVM GC(204) pause starts
14:02:10.300  Multiple ESTAB sockets Recv-Q starts rising
14:02:12.000  TCP server advertised window approaches 0
14:02:15.500  JVM GC(204) pause ends, duration ~5.45 s
14:02:15.650  Recv-Q drains, TCP window update
14:02:15.700  HTTP handler resumes and responses continue
~~~

**Khoanh vùng:** Pause toàn JVM có tương quan rất mạnh với socket read stall, nhưng xác nhận đúng PID/JVM start, GC/safepoint logs, kernel packet progression và CPU/cgroup memory pressure. Không dùng dump thu lúc 14:02:16 rồi thấy threads `RUNNABLE` để bác bỏ pause đã kết thúc.

**Bước tiếp:** tìm nguyên nhân pause dài bằng heap/GC causes/allocation, host scheduling, memory pressure và collector settings; đo lại pause histogram và request p99 sau biện pháp được phê duyệt. Không sửa TCP receive buffer chỉ để kéo dài thời gian tới zero window.

### Ca B — Reactor event loop bị chặn bởi một lệnh JDBC đồng bộ

**Triệu chứng:** Một số connections cùng Netty event loop timeout, những event loops khác vẫn ổn. `ss` ghi Recv-Q tăng ở nhiều sockets; GC log không có pause dài.

**Thread dumps:** `reactor-http-nio-3` nhiều snapshots cùng stack `PriceHandler.handle → JdbcTemplate.queryForObject → socket read/DB wait`, event-loop delay metric tăng. Một số workers khác đang idle.

**Khoanh vùng:** Blocking JDBC call trên event-loop có thể làm transport callbacks của các channels cùng loop không tiến triển. Cần xác định framework dispatch (blocking call có được offload chưa), per-event-loop lag, JDBC latency và thread CPU. Nếu JDBC trên một boundedElastic pool riêng, stack có thể không chứng minh event loop bị chiếm.

**Hướng khắc phục:** Offload blocking work theo mô hình framework, đặt bounds cho concurrency/queue và cải thiện dependency; không ép Netty autoRead hoặc tăng event loop threads bừa bãi khi DB đã chậm.

### Ca C — JDBC connection pool cạn và HTTP worker pool xếp hàng

**Triệu chứng:** Request nhỏ/không dùng DB tốt; routes cần DB timeout. TCP ACK bình thường, Recv-Q gần 0 nhưng p95/p99 handler latency tăng mạnh.

**Bằng chứng:**

~~~text
Hikari pool: active=20, idle=0, pending=163
Java workers: nhiều thread TIMED_WAITING in HikariPool.getConnection
Request queue latency grows while kernel TCP receive queue stays low
DB logs: long transactions / slow queries
~~~

**Khoanh vùng:** Network reader có thể vẫn lấy bytes khỏi kernel và dispatch vào userspace, nhưng handlers bị chặn lấy connection. Không nhìn vào `Recv-Q=0` rồi nói «không có app issue», cũng không quy lỗi TCP packet loss.

**Hướng kiểm:** slow SQL/transaction duration, connection leaks, pool max vs DB capacity, pending requests và timeout budgets. Tăng pool mà không tăng năng lực DB có thể làm suy giảm toàn hệ thống.

### Ca D — Thread dump có `SocketInputStream.read` nhưng client chưa gửi body

**Triệu chứng:** Một worker RUNNABLE tại `SocketInputStream.read0` hơn 10 giây; client gửi HTTP headers với `Content-Length` lớn nhưng body upload nhỏ giọt hoặc mất kết nối giữa chừng.

**Bằng chứng:** Pcap cho thấy Java backend đã ACK toàn bộ bytes thực nhận; kernel Recv-Q≈0 và không có DATA mới; thread đang ở read chờ phần body tiếp theo. Không có dấu hiệu GC pause.

**Khoanh vùng:** JVM **đang đọc/chờ thêm dữ liệu**, không phải từ chối đọc. Điều tra client upload tốc độ, proxy buffering, mobile/network path, request timeout/body size contract, slowloris protection theo chính sách. Không cần tăng Java worker pool khi client không cung cấp bytes.

### Ca E — JVM thread `BLOCKED` vì monitor bị giữ trong call downstream

**Triệu chứng:** Hàng trăm requests treo, một số sockets Recv-Q tăng, các Java threads được dump ở `BLOCKED`. Một service-wide singleton cache có synchronized method.

**Bằng chứng:** Ba dumps chụp cách nhau vài giây chỉ ra nhiều workers `waiting to lock <0x...>`; một thread owner `locked <0x...>` liên tục, đang chạy `RemoteCacheRefresh.callPartner()` chờ network response. GC pause không trùng incident.

**Khoanh vùng:** Đây là **long critical section/lock convoy**. Có thể remote endpoint chậm, nhưng **giữ monitor qua remote call** làm nghẽn cả request path. Không được gọi deadlock nếu không có chu trình chờ; kiểm lock ownership và traces thật.

**Hướng kiểm:** giảm phạm vi synchronized, chuyển remote work ra khỏi critical section, xác định read/deadline behavior và queue capacity có kiểm soát. Không tắt mọi locks hay tăng toàn bộ thread pool.

### Ca F — Java-level deadlock thực sự

**Triệu chứng:** Hai threads xử lý requests đứng vĩnh viễn, pool dần hết workers. Dump/JMX phát hiện cycle:

~~~text
Thread-A owns monitor Lock-X; waits for Lock-Y.
Thread-B owns monitor Lock-Y; waits for Lock-X.
Tool: Found one Java-level deadlock (giả định phát hiện được).
~~~

**Khoanh vùng:** Đây là chu trình Java monitor lock, không phải mạng mất gói; client timeout là **hậu quả** worker không thể tiến triển. Ghi exact stacks và lock IDs từ cùng dump, code path, dấu hiệu deadlock detection, nhưng không tự gọi dump chứa một WAITING thread là deadlock.

**Hướng kiểm:** xem lock ordering/invariants, narrow critical sections, test concurrency. Một số external DB/distributed deadlocks **không được Java deadlock detector nhận diện**, cần traces ngoài JVM.

### Ca G — CPU quota throttling giống JVM pause

**Triệu chứng:** P99 latency của Java service có những «khoảng trống» 5 giây, thread dumps quanh thời điểm lỗi thường `RUNNABLE`, GC logs chỉ các pause vài chục ms. Cgroup CPU quota thấp hơn nhu cầu burst của app.

**Bằng chứng:** `cpu.stat nr_throttled/throttled_usec` tăng rất mạnh trong incident window; JVM CPU execution samples thưa, event-loop scheduling delay tăng; kernel nhận TCP bytes và Recv-Q tăng.

**Khoanh vùng:** Nghi **CPU throttling/scheduler contention**, không gán nhãn GC STW chỉ vì Java không tiến triển. Đối chiếu CPU limit/host load, throttling deltas, container CPU usage, runnable OS tasks và GC/safepoint. Thay CPU limits là thay đổi hạ tầng cần phê duyệt và đo lại hiệu năng/cost.

### Ca H — Proxy backend không đọc response, Java Send-Q tăng

**Triệu chứng:** Java đã ghi response, server-side TCP `Send-Q` tăng; packet capture cho thấy proxy/backend peer quảng bá receive window thấp hoặc không ACK một số segments. Trái lại Java backend `Recv-Q≈0`.

**Khoanh vùng:** Đây là vấn đề **chiều Java gửi, peer nhận** hoặc đường mạng/return ACK, không phải Java không đọc client request. Kiểm proxy event-loop/worker queue, network loss/PMTU, TLS backpressure, LB/backend TCP state và HTTP/2 flow control ở đúng connection.

**Hướng kiểm:** ghép `ss -tin` cả Java và proxy, TCP receive-window advertisements, retransmission, JFR SocketWrite nếu hỗ trợ, proxy logs. Đừng tăng Java `SO_RCVBUF` vì vấn đề nằm ở outbound write progress.

### Ca I — gRPC stream không demand: TCP khỏe nhưng stream ngừng

**Triệu chứng:** Một gRPC streaming method không trả thêm messages, còn unary healthcheck qua **cùng HTTP/2 connection** vẫn thành công. Kernel Recv-Q gần 0, TCP không báo Zero Window và GC/safepoint không có pause dài.

**Bằng chứng:** Per-stream metrics/logs cho thấy consumer downstream chưa request thêm messages hoặc chưa gửi HTTP/2 WINDOW_UPDATE thích hợp; một stream khác trên cùng TCP connection vẫn trao đổi frames.

**Khoanh vùng:** Đây là **backpressure/flow-control tại HTTP/2/application level**, không phải kernel TCP receive window. Kiểm demand/response observers, cancellation/deadlines, stream vs connection window, downstream processing và per-stream request IDs. Đừng diễn giải `Recv-Q=0` là mọi gRPC streams đã đọc.

### Ca J — Virtual threads: hàng nghìn tasks chờ nhưng carrier count nhỏ

**Triệu chứng:** 20.000 requests concurrency trên runtime sử dụng virtual threads; `top -H` chỉ thấy vài trăm OS threads, `jstack` truyền thống không chứa tất cả virtual task stacks như mong đợi; HTTP response time tăng khi DB pool cạn.

**Bằng chứng:** Application virtual-task concurrency, JFR/scheduler/park events (nếu hỗ trợ), backend pool pending và request tracing cho thấy nhiều virtual tasks đang park chờ connection.

**Khoanh vùng:** Không có đủ cơ sở kết luận threads «đã mất» chỉ vì platform thread dump không liệt kê từng virtual thread. Dùng các khả năng virtual-thread dump/profiling **đúng JDK**, xem `Thread.dump_to_file` support và event metadata, so executor/DB pool. **Pinning behavior thay đổi theo JDK**; không gán mọi monitor thành carrier pinning nếu runtime đã cải tiến.

### Ca K — Chỉ backend Java sau sidecar lỗi, phía client TLS vẫn thành công

**Triệu chứng:** External client TLS tới Ingress thành công, HTTP request được ghi ở sidecar nhưng JVM application không có request trace; sidecar-to-Java connection TCP established và có `Recv-Q` tăng tại socket Java.

**Bằng chứng:** Sidecar outbound data tới Java `:8080` có ACK, Java thread dumps cho thấy event-loop handler đang chờ lock, ứng dụng không bắt đầu route xử lý; CPU và GC bình thường. Một số proxy timeouts xảy ra trước khi Java gửi response.

**Khoanh vùng:** Có dấu hiệu lỗi **app reader/dispatch sau TCP ingress**, không phải certificate lỗi tại external client. Kiểm socket tuple giữa sidecar và Java, routing sidecar/iptables, event loop queue/monitor, và request correlation. **Không chuyển public Ingress port** để chữa Java callback bị nghẽn.

### Ca L — Request lớn treo: PMTU hay JVM không đọc?

**Triệu chứng:** TCP handshake và request 1 KiB thành công, response 1 MiB hay treo. Ở server, một số workers ở `RUNNABLE`; không có GC pause dài.

**Hai tập bằng chứng đối lập:**

~~~text
Kịch bản 1 — network/PMTU:
  Java đã ghi DATA tới kernel, Send-Q/retransmits tăng.
  Client không ACK các TCP segments lớn; ICMP Fragmentation Needed/PTB có dấu hiệu.
  → Kiểm path MTU, firewall ICMP, TCP MSS, VPN/LB overhead.

Kịch bản 2 — app/reader:
  Client DATA đã được server ACK, Recv-Q tăng và server quảng bá win=0.
  Java event loop cùng thời điểm đứng trong blocking callback.
  → Kiểm event loop, GC, backpressure hoặc worker/pool.
~~~

**Khoanh vùng:** Không dùng duy nhất quan hệ «payload lớn → timeout» để kết luận mạng hay JVM. Kiểm **bên nào đang là sender và receiver TCP tại chặng lỗi**, window của bên nào bằng 0, retransmission/ACK thực, GC/safepoint và application spans. Với TLS/HTTP/2, records/frames có thể được chia thành nhiều TCP segments; kích thước HTTP response không phải kích thước một IP packet.

### Bảng so sánh 12 ca

| Ca | Dữ kiện quyết định | Hướng điều tra ưu tiên |
| --- | --- | --- |
| A | GC pause trùng nhiều Recv-Q/window stalls | STW/GC/heap/cgroup |
| B | Một Netty event loop kẹt JDBC, nhiều channels ảnh hưởng | Event-loop blocking/offloading |
| C | Hikari pending lớn, Recv-Q nhỏ | DB pool/handler queue |
| D | Java đang `read()` nhưng client chưa gửi body | Client upload/proxy/request contract |
| E | Nhiều workers chờ một monitor owner | Lock convoy/long critical section |
| F | Chu trình lock ownership/wait | Java deadlock |
| G | CPU throttling tăng, GC pause nhỏ | CPU quota/OS scheduler |
| H | Java Send-Q tăng, peer chậm ACK/window | Remote receiver/network/write path |
| I | HTTP/2 stream không demand, TCP vẫn tốt | gRPC/H2 flow-control |
| J | Virtual tasks nhiều, platform threads ít | Loom scheduler/DB pool/pin events |
| K | Sidecar→Java DATA ACK, app không dispatch | JVM reader/queue/lock |
| L | DATA-size dependent; so Recv-Q vs Send-Q | Network PMTU hay Java reader |

## 17. Lab chỉ đọc: thu bằng chứng theo một cửa sổ thời gian

**Bài toán:** Một Java API ở `192.0.2.20:8443` nhận traffic từ proxy `10.0.1.15`. Clients report request timeouts 8 giây. Bạn được quyền đọc trên server/container và được phép chạy HTTP GET kiểm thử với tần suất giới hạn. Mục tiêu **không phải** bắt buộc tìm ra root cause trong một lần thử; mục tiêu là phân biệt rõ ba giả thuyết **GC pause**, **Java không đọc TCP**, **proxy/client không gửi dữ liệu**.

### Bước A — Khóa identity và cửa sổ đo

~~~text
Time window (UTC + local timezone):
App hostname, JDK build/version:
PID, process start/uptime, container ID/Pod UID:
Local IP:port, peer IP:port (backend leg):
Client request ID, URL/method, timeout budget:
Proxy/LB/frontend IP:port và backend target:
Restrictions: được/không được attach JVM, pcap, JFR:
~~~

Không thu một số thread dumps của **JVM instance mới** rồi ghép với packet của JVM cũ sau restart. Nếu app gồm nhiều replicas, một request đi tới replica A nhưng GC log từ replica B sẽ tạo tương quan giả; định danh instance và target selection là bắt buộc.

### Bước B — Đọc network và process baseline

~~~bash
# Từ host/netns đã xác minh:
date -Is
ps -eo pid,ppid,etime,stat,pcpu,pmem,args
ss -lnt
ss -tnp
ss -tin '( sport = :8443 )'
ss -s
~~~

Ghi **ba mẫu cùng TCP tuple** nếu symptom kéo dài, không tổng hợp `Recv-Q` của socket khác thành một time series. `ss -tnp` có thể không hiện process owner khi thiếu quyền. Nếu upstream đi qua sidecar hoặc NAT, cần kiểm lại source/destination tuple ở backend leg.

### Bước C — Đọc log JVM trước khi tác động

~~~bash
# Nếu đã có JDK tools và có quyền:
jcmd -l
jcmd <PID> VM.uptime
jcmd <PID> JFR.check

# Kiểm CPU per platform thread:
ps -L -p <PID> -o pid,tid,stat,pcpu,etime,comm
~~~

**Chưa cần** `jcmd GC.class_histogram`, heap dump, force GC hay khởi động JFR nếu chưa có phê duyệt. Lấy logs GC/safepoint **có sẵn** trong logging system đúng time window, xác định time format. Nếu không có logs, ghi **UNKNOWN** cho giả thuyết pause thay vì gọi không có pause.

### Bước D — Thu thread dumps có điều kiện và đánh dấu timestamp

Nếu quy trình production cho phép attach:

~~~bash
date -Is
jcmd <PID> Thread.print -l
date -Is

# Có thể lặp ở các thời điểm được phê duyệt để xem progress.
# Không tự chạy vòng lặp liên tục tạo dump không giới hạn.
~~~

Lưu chính xác **tên + native ID + state + stack + lock IDs/owners** của các threads liên quan. Trong báo cáo, chỉ trích một vài stack frames cần thiết; không đưa full dump vào tài liệu công khai. Thread dump rất lớn có thể khiến collector/logging chậm, phải tính thời gian thực hiện trong timeline.

### Bước E — Bắt packet hẹp nếu được phép

~~~bash
# Trên network interface của backend Java và đúng source proxy:
sudo tcpdump -ni eth0 -s 160 -c 150 \
  'tcp and host 10.0.1.15 and port 8443'
~~~

Kiểm traffic chiều proxy→Java, Java→proxy, TCP Seq/Ack, FIN/RST, Window Update/Zero Window. Đừng tự kết luận rằng packet không tồn tại khi capture có dropped counters, BPF sai, process traffic nằm trên loopback/mesh sidecar hoặc capture bắt sau proxy khác.

### Bước F — Ghép một dòng kết luận có thể bác bỏ

| Tình huống đo | Kết luận thận trọng |
| --- | --- |
| `Recv-Q` tăng, pcap DATA/ACK + Zero Window, GC pause cùng lúc | STW pause **có thể** khiến Java không read; kiểm JFR/GC exact PID, event-loop metrics |
| `Recv-Q` tăng nhưng không GC, event loop ở blocking call nhiều dumps | Nghi **reader scheduling/event loop blocked**; kiểm CPU/queue/owner |
| `Recv-Q≈0`, proxy gửi đầy đủ, worker pool pending nhiều | Nghi đã read vào userspace nhưng **dispatch/handler stuck** |
| `Recv-Q≈0`, worker đang `SocketInputStream.read`, proxy chưa gửi body | Java đang đợi peer, không phải Java bỏ đọc |
| `Send-Q` lớn, Java đã ghi response, peer window nhỏ | Nghi remote receiver/proxy hoặc return path/write-side issue |
| JFR/GC chưa bật và không có quyền capture | Trạng thái **UNKNOWN**, nêu dữ liệu cần có; không đoán GC hay network |

### Bước G — Kiểm tác động sau sự cố

Khi chưa sửa cấu hình, có thể so một khoảng **bình thường** với khoảng **lỗi**:

~~~text
Metric                         Healthy       Incident
HTTP p99 latency               120ms         8.2s
GC pause max                   30ms          5.45s
JVM process CPU                30%           20% (có thể thấp do STW)
Socket ESTAB Recv-Q p99        0 B           128 KiB
TCP zero-window events         0             87 (theo pcap/counter)
Handler completed requests/s   500           gần 0
DB connection pool pending     0             0
~~~

Đây là **dữ liệu mô phỏng để tập đọc**, không phải thresholds chung. `GC pause max` và p99 yêu cầu cùng observation window và nguồn. Event counts phụ thuộc sampling/capture; **nếu không có packet capture đầy đủ, không đưa ra số 0 một cách khẳng định**.

## 18. Câu hỏi tự đánh giá và đáp án nhanh

| Câu hỏi / dữ kiện | Cách hiểu đúng |
| --- | --- |
| TCP ESTABLISHED | Handshake đã hoàn tất tại tầng TCP; không bảo đảm Java handler đọc request |
| Client thấy TCP ACK cho request body | Kernel/peer TCP xử lý bytes ở mức ACK; không chứng minh app đã parse |
| Server ESTAB Recv-Q 65 KiB | Có bytes chưa được user-space đọc khỏi kernel tại snapshot, không tự xác định Java thread nào |
| Recv-Q 0 B | Không chứng minh app xử lý xong; dữ liệu có thể ở userspace buffers/queues |
| Send-Q tăng ở Java server | Kiểm chiều server gửi, peer receive window, ACK/loss/PMTU |
| TCP Zero Window do server quảng bá | Server receive window tại thời điểm đó không còn dung lượng khả dụng; cần tìm vì sao |
| HTTP/2 stream window bằng 0 | **Không phải** TCP receive window bằng 0 |
| Java thread RUNNABLE | Không đồng nghĩa đang dùng CPU; có thể native blocking read |
| `SocketInputStream.read` | Thread đang thực hiện/chờ read; không tự chứng minh app «không đọc» |
| `EPoll.wait/Selector.select` | Có thể idle đúng thiết kế; cần đo readiness/events/loop lag |
| WAITING ở `LinkedBlockingQueue.take` | Thường idle pool worker; không gọi deadlock chỉ từ đây |
| TIMED_WAITING ở HikariPool.getConnection | Có thể chờ DB pool; kiểm active/idle/pending |
| BLOCKED cùng monitor ở 100 threads | Gợi ý lock convoy; tìm owner và snapshots tiếp |
| Một thread BLOCKED | Không đủ kết luận deadlock |
| Java deadlock tool báo cycle lock | Bằng chứng mạnh cho Java-level lock deadlock, vẫn xem đúng scope |
| Một dump sau incident không thấy BLOCKED | Không bác bỏ GC pause/lock trước đó |
| Một dump event loop có callback app | Chưa chứng minh callback bị block lâu nếu thiếu thời lượng |
| GC count tăng | Không chứng minh có một long STW pause |
| GC log pause 5.45s cùng HTTP gap 5.5s | Correlation mạnh; phải ghép đúng JVM/time/flow |
| GC pause 20ms, app gap 10s | Xem safepoints khác, scheduling, locks, DB và network |
| CPU quota throttling tăng | Có thể làm Java không được schedule, không tự là GC STW |
| `jcmd -l` không thấy Java | Có thể khác user/PID ns/JRE/attach disabled; không chứng minh JVM chết |
| PID 1 trong container | Không mặc định là Java process |
| Virtual threads có nhiều hơn platform threads | Bình thường; không suy số requests từ `top -H` |
| JFR không thấy SocketRead | Có thể event chưa bật/threshold/native path không instrumented |
| JFR/Thread dump gây overhead | Có thể, cần authorization/cadence/log protection |
| `kill -3` | Có thể xuất dump ra JVM logs; cần kiểm sink/size/implementation trước |
| Full `ip xfrm state` hoặc unrelated tool | Không liên quan trực tiếp; không thu dữ liệu nhạy cảm theo thói quen |
| TLS handshake OK, HTTP 503 | Có HTTP component trả lỗi; xem proxy/backend/app |
| HTTP/2 multiplex | Một TCP socket có thể mang nhiều requests/streams |
| Netty autoRead=false | Có thể là backpressure đúng thiết kế hoặc bug không resume |
| GC log không có pause nhưng app stalls | Chưa bác bỏ mọi safepoint/scheduling issue nếu logs thiếu |
| TSO/GSO host pcap frame quá MTU | Không tự chứng minh wire packet oversize |
| TCP retransmission label trong Wireshark | Là inference cần kiểm capture completeness và sequence timeline |
| Container OOMKilled | JVM có thể restart; không ghép thread IDs trước/sau restart |
| Proxy-to-Java socket | Source IP/port có thể khác client public, phải phân biệt hai connections |
| HTTP response nhỏ OK, lớn fail | Cần phân biệt server Send-Q/loss/PMTU với handler/L7 timeout |
| Tăng `SO_RCVBUF` | Không giải quyết root cause event loop blocked; có thể chỉ trì hoãn Zero Window |

## 19. Bài tập phân tích tình huống có lời giải

### Bài A — Phân biệt TCP Zero Window và JVM GC pause

**Đề:** Client gửi nhiều chunks đến Java server. `ss` cho cùng socket:

~~~text
14:02:10   Recv-Q 0
14:02:12   Recv-Q 32768
14:02:14   Recv-Q 131072
14:02:16   Recv-Q 0
~~~

Pcap cho thấy server advertised window về 0 lúc 14:02:14 rồi gửi Window Update lúc 14:02:15.8. GC log cùng PID báo pause từ 14:02:10.1 đến 14:02:15.5. Một dump lúc 14:02:16 có threads RUNNABLE. Có được kết luận JVM không đọc socket do GC pause?

**Lời giải:** Có **bằng chứng tương quan rất mạnh**: trong khoảng GC STW, kernel Recv-Q tăng và receive window thu hẹp, sau pause queue được tiêu thụ. Dump 14:02:16 bình thường **không bác bỏ** pause trước đó. Tuy nhiên kết luận root cause đầy đủ còn cần xác minh đồng hồ/PID, event-loop scheduling, application bytes-read và client/request thực; không dùng một lần pcap nếu BPF/filter/capture gaps chưa kiểm. Sau đó điều tra vì sao GC pause dài và đo lại, không chỉ tăng SO_RCVBUF.

### Bài B — RUNNABLE ở socket read là đang đọc hay không đọc?

**Đề:** Java worker có:

~~~text
Thread.State: RUNNABLE
  at sun.nio.ch.SocketDispatcher.read0(Native Method)
  at java.net.Socket$SocketInputStream.read(...)
~~~

`ss` báo Recv-Q=0 cho socket đó. Client pcap chứng minh đã gửi HTTP headers với `Content-Length: 1000000` nhưng mới gửi 1024 bytes body. Có nên sửa JVM reader thread để «đọc nhanh hơn»?

**Lời giải:** **Không có căn cứ**. Thread đang chờ đọc các bytes mà client/proxy **chưa gửi**. Cần kiểm client upload rate/connection state, proxy buffering, app body/read timeout và HTTP request contract. `RUNNABLE` không đồng nghĩa thread đang tiêu CPU hay không chịu đọc; `Recv-Q=0` phù hợp kernel không có data mới.

### Bài C — Tắc event loop hay network drop?

**Đề:** Ba thread dumps cách nhau 4 giây cùng chỉ `reactor-http-nio-2` đang ở `BlockingPriceClient.fetch()`; event-loop delay lên 4200ms. Recv-Q của tám sockets gắn với backend tăng; pcap cho thấy inbound DATA được ACK và window thu hẹp, không thấy retransmission đáng kể. GC log không có long pause.

**Lời giải:** Gợi ý mạnh **event-loop bị block bởi đồng bộ call** khiến nhiều channels không được đọc. Cần xác nhận một event loop thật sự xử lý những channels đó, callback không offload, dependency latency, event-loop pending tasks và current CPU. Không chữa bằng cách tăng TCP receive buffer hoặc thay DNS; hướng xử lý là offload blocking work/giới hạn concurrency/timeout dependency theo mô hình framework được phê duyệt.

### Bài D — Recv-Q bằng 0 nhưng ứng dụng timeout

**Đề:** 500 requests/giây vào Java service. Kernel Recv-Q thường 0, không có zero-window; proxy đã gửi toàn bộ HTTP request. Handler queue có 2000 tasks; Hikari pool active=16/16, pending=150; đa số worker dumps ở `HikariPool.getConnection`. Vì sao Recv-Q=0 không chứng minh Java khỏe?

**Lời giải:** Network reader đã có thể **copy bytes vào userspace**, giải mã HTTP và đưa task vào queue; backend pool hết connections làm **handler không tiến triển**. TCP/kernel không giữ bytes chờ read nên Recv-Q nhỏ. Cần kiểm JDBC pool pending/active/timeout, slow queries, transaction leaks và request spans; tăng `SO_RCVBUF` không tác động DB pool capacity.

### Bài E — Lock convoy khác deadlock

**Đề:** 80 threads `BLOCKED waiting to lock <0xA>`. Một thread `owner` giữ `<0xA>` trong `refreshPrices()` chờ network API 9 giây rồi nhả; các threads sau đó chạy tiếp. Có phải Java deadlock không?

**Lời giải:** **Không nhất thiết**. Không có chu trình lock wait; mô tả là **long critical section/lock convoy**. Phải so nhiều dumps và owner stack, kiểm external API latency. Một deadlock đúng nghĩa cần chu trình chờ locks/resources được chứng minh; giải pháp có thể là tránh giữ monitor trong network call, giảm critical section và kiểm cache synchronization.

### Bài F — CPU throttling hay long GC?

**Đề:** API có latency gap 7 giây. GC logs chỉ hiện pause max 18ms trong cửa sổ đo, nhưng container `cpu.stat throttled_usec` tăng thêm nhiều giây (tính delta giữa hai samples), event loop delay tăng và process CPU bị giới hạn. Thread dumps cho thấy các workers RUNNABLE.

**Lời giải:** **CPU throttling/scheduling pressure** là giả thuyết đáng ưu tiên, không phải long GC được chứng minh. Kiểm safepoint logs (GC-only metrics có thể bỏ sót VM pauses khác), cgroup quota, host CPU scheduling, CPU per-thread và backpressure. `RUNNABLE` không cho biết thread đang được CPU schedule. Nếu cần thay CPU limit/requests, phải đánh giá cost/capacity và đo lại dưới tải tương đương.

### Bài G — TCP receive window hay HTTP/2 stream window?

**Đề:** Một gRPC streaming method bị treo, nhưng unary healthcheck qua cùng TCP connection vẫn thành công. `ss` của Java server ghi Recv-Q=0 và Send-Q nhỏ; TCP pcap không có Zero Window. Tracing gRPC cho thấy consumer của stream 7 chưa nhận tiếp messages và không phát thêm WINDOW_UPDATE cho stream đó.

**Lời giải:** Đây là **HTTP/2 per-stream backpressure/flow-control**, không phải TCP receiver window bị đầy. Một TCP socket có thể multiplex nhiều streams. Cần kiểm stream demand, application reader, HTTP/2 WINDOW_UPDATE, cancellation và deadline; không tăng TCP buffer size hay reset VPN vì cửa sổ của **giao thức tầng 7** khác TCP.

### Bài H — Phân tích ngược hướng Send-Q

**Đề:** Java đã gửi response lớn. Server `ss` cho socket Java `Send-Q=262144` và TCP retransmission counters tăng; kernel Recv-Q=0. Proxy peer có receive window bằng 0. Thread dump của Java writer đã rời method ghi, GC không pause.

**Lời giải:** Nghi vấn đầu tiên là **đường server ghi/peer không đọc**, không phải Java server không đọc client request. Cần proxy socket Recv-Q, event-loop/consumer progress, TCP ACK/window timeline ở cả hai đầu, network loss/PMTU và proxy buffering. Java write method đã trả về có thể chỉ nghĩa là **bytes đã được queue vào kernel**, chưa được remote ACK hoặc application đọc.

### Bài I — JDK virtual threads và giới hạn platform dump

**Đề:** Java 21 (giả định runtime có virtual threads) chạy 10.000 concurrent tasks. `ps -L` có 200 OS threads; `jstack` chỉ phản ánh một phần work, nhưng Hikari pending rất lớn. Có được kết luận 9.800 tasks đã mất?

**Lời giải:** **Không.** Virtual threads/tasks không có ánh xạ cố định 1:1 với OS platform threads; nhiều tasks có thể parked. Cần dùng virtual-thread-aware dump/events/metrics **đúng JDK**, kiểm JFR và request/DB pool queues. Trước khi dùng `Thread.dump_to_file`, xác nhận `jcmd <PID> help Thread.dump_to_file` và retention/storage permission. Không suy carrier pinning từ mọi `synchronized` một cách bất biến theo JDK version.

### Bài J — Ghép GC uptime và wall clock

**Đề:** JVM start time trong log là **14:00:15.000 +07:00**. GC log đánh dấu pause bắt đầu tại JVM uptime **115.050 s**, kết thúc tại **120.500 s**. Client log có timeout từ **14:02:10.100** đến **14:02:16.000**, clocks đã được đồng bộ. Tính khoảng wall-clock của pause và độ dài của nó.

**Lời giải:**

~~~text
JVM start:       14:00:15.000
Pause begins:    +115.050s → 14:02:10.050
Pause ends:      +120.500s → 14:02:15.500
Pause duration:  120.500 - 115.050 = 5.450s
Client timeout:  14:02:10.100 → 14:02:16.000
~~~

Khoảng pause **chồng phần lớn** cửa sổ client stall và là bằng chứng tương quan tốt, **không chứng minh duy nhất** timeout do GC nếu response còn phải qua handler/proxy/DB. Nếu JVM đã restart, uptime origin thay đổi; nếu clocks không đồng bộ, phép tính wall time phải nêu sai số.

### Bài K — Một socket Recv-Q tăng nhưng không có Java thread BLOCKED

**Đề:** Server kernel có Recv-Q tăng và window bằng 0; thread dump chụp được khi hiện tượng đang xảy ra không thấy thread `BLOCKED`. Thay vào đó event loop ở `RUNNABLE` thực hiện một hàm tính toán CPU nặng. Có thể loại trừ Java không đọc không?

**Lời giải:** **Không.** Thread có thể bận CPU hoặc chiếm event loop nên không chạy socket reader, dù không đợi monitor. `BLOCKED` chỉ một dạng chờ monitor; event-loop starvation có thể xảy ra với `RUNNABLE`. Cần per-thread CPU, JFR ExecutionSample/event-loop lag, các snapshots và TCP read/recv queue progression.

### Bài L — Đề xuất thay đổi và đánh giá thành công

**Đề:** Điều tra xác nhận route TCP tới Java tốt, GC/safepoint không có pause dài, nhưng một blocking database call nằm trên Netty event loop gây hàng loạt Recv-Q tăng. Team đề nghị thay đổi code để đưa DB work qua một bounded worker scheduler, có queue/backpressure rõ ràng. Những chỉ số cần đo lại?

**Lời giải:** Sau change được phê duyệt, kiểm **event-loop lag**, time per callback, **pending/active worker tasks**, DB pool pending/timeout và latency, **Recv-Q/max TCP Zero Window duration**, request throughput/error rate, HTTP/gRPC p95/p99/timeout rate, CPU/direct memory, circuit breaker/retries và GC pause impact. Kiểm under sustained load và burst, có rollback. Không chỉ nhìn «Recv-Q giảm» là thành công nếu application bắt đầu từ chối requests hoặc bộ nhớ tăng không kiểm soát.

### Thực hành thêm: mô hình metrics tối thiểu trong ứng dụng

Không có một `read()` hook chung cho mọi Java server; instrumentation phải theo framework và chặng transport thật. Có thể thiết kế một bộ sự kiện **không ghi payload nhạy cảm**:

~~~text
connection_id, request_id, backend_instance_id
tcp_or_transport_bytes_read_total
http_request_decode_completed_timestamp
handler_queued_timestamp
handler_started_timestamp
downstream_call_started/finished_timestamp
handler_completed_timestamp
response_write_requested_timestamp
response_write_completed_timestamp (tại tầng framework, không phải remote ACK)
~~~

Từ đó ước lượng:

\[
T_{\mathrm{dispatch\ queue}} =
T_{\mathrm{handler\ started}} - T_{\mathrm{handler\ queued}}
\]

\[
T_{\mathrm{handler}} =
T_{\mathrm{handler\ completed}} - T_{\mathrm{handler\ started}}
\]

**Cảnh báo:** Timestamps không phải lúc nào tuần tự trong streaming, asynchronous callbacks, retries hay HTTP/2 multiplex; `response_write_completed` của framework có thể chỉ là **write into socket/buffer**, không chứng minh remote peer đã đọc application message. Khi đo timers, ưu tiên **monotonic clock trong cùng process** để tính duration; dùng wall clock đã chuẩn hóa cho correlation giữa processes. Không log URL query/body, auth tokens hoặc database credentials.

## 20. Mẫu biên bản điều tra và ghi nhớ

### 20.1. Mẫu biên bản có thể kiểm toán

~~~text
Incident ID, người xử lý, thời gian bắt đầu/kết thúc và timezone:
Triệu chứng chính xác: DNS/connect/TLS/HTTP/gRPC timeout và error message:
Business impact, p95/p99/max, request rate, concurrent connections:
Client source/region/network, FQDN, requested IP:port, proxy/LB:
Client request ID, method/path, payload size, HTTP2 stream ID nếu có:
Backend host/pod/namespace, instance/PID, JVM uptime/start time:
JDK vendor/version, GC collector, application version/restart:
Frontend/proxy→backend TCP 5-tuple, TLS termination point:
Socket state, TCP Recv-Q/Send-Q samples và timestamps:
TCP window scaling, Zero Window/Update, ACK/RST/FIN/retransmission:
Packet capture interfaces, BPF filter, snaplen, packets dropped:
GC and safepoint events start/duration, logs provenance, time basis:
JFR enabled? relevant events/settings/thresholds, sampling limitations:
Thread dump snapshots at T0/T1/T2, collection overhead/time window:
Thread names/native IDs/state/stack/lock owner/monitor identities:
Framework: blocking IO/NIO/Netty/Servlet/virtual threads, app reader path:
Event loop lag, worker active/max, queue depth, rejections:
DB/HTTP pool active/idle/pending, downstream timings, retry budgets:
CPU per-thread / cgroup quota and throttling, OOM/restarts:
Application byte-read/dispatch/handler/write-progress metrics:
TLS/HTTP2/gRPC flow-control, stream demand, requests/responses:
Correlation: request ID, socket tuple, time alignment/clock uncertainty:
Đã chứng minh bằng evidence nào tại chặng nào (PASS):
Giả thuyết phù hợp nhưng chưa đủ dữ kiện:
Phản chứng và các khả năng đã loại trừ:
Thiếu quyền/tool/logs, attach disabled, capture gaps:
Thay đổi được đề xuất, owner, phạm vi ảnh hưởng và rollback:
Sau sửa: TCP queues/window, JVM pauses, pool queues, request latency:
An toàn: log redaction, dữ liệu khách hàng, bảo toàn auth/TLS/security:
Kết luận và những rủi ro còn lại:
~~~

### 20.2. Timeline mẫu để phân biệt ba nguyên nhân cạnh tranh

| Thời điểm giả định | Network | JVM / ứng dụng | Kết luận có thể rút ra |
| --- | --- | --- | --- |
| **14:00:00** | TCP/TLS established, Recv-Q nhỏ | Worker pool đủ chỗ, GC bình thường | Baseline đã có |
| **14:02:10** | Client DATA tới backend và được ACK | GC pause bắt đầu | App có nguy cơ chưa đọc/dispatch |
| **14:02:13** | Recv-Q tăng, server advertised win=0 | Java handlers không progress theo log | Có hiện tượng receiver-side backpressure |
| **14:02:15.5** | TCP Window Update, data tiếp tục | GC pause kết thúc | Correlation mạnh với GC pause |
| **14:08:00** | TCP ACK bình thường, Recv-Q≈0 | Hikari pending tăng, handler queue dài | Sự cố **khác**: userspace/DB pool chậm |
| **14:12:00** | Java Send-Q/retransmit tăng | Java đã gọi response write | Sự cố **khác**: remote receiver/path/write side |

**Không gộp ba đợt trên thành một root cause «network không ổn».** Một cùng response timeout có thể do ba cơ chế khác nhau. Kết luận cần gắn **thời điểm, source/target, PID và request ID**; GC pause ở 14:02 không giải thích queue Hikari ở 14:08 nếu không có bằng chứng liên quan.

### 20.3. Kết luận ba tầng của một sự cố

**Quan sát (fact):** «Tại backend JVM PID xác định, bốn TCP sockets ESTABLISHED có Recv-Q tăng. Pcap tại backend cho thấy proxy đã gửi DATA và được ACK; server receive window thu hẹp. Trong cùng cửa sổ, GC log của đúng process ghi pause 5.45 giây; sau pause có TCP Window Update và handler progress».

**Giả thuyết có căn cứ:** «JVM STW pause làm chậm đọc/dispatch socket, góp phần gây HTTP timeout và TCP receiver backpressure. Chưa kết luận GC là nguyên nhân duy nhất nếu có thread pool/dependency stalls khác».

**Phản chứng/kiểm sau sửa:** «Đo GC phase/heap/cgroup resource và event-loop lag, theo dõi network queues trong cùng test; sau thay đổi được phê duyệt, số request timeouts, pause max/p99, Recv-Q và zero-window durations phải cải thiện đồng thời; kiểm DB pool, CPU/memory và error handling không hồi quy».

### 20.4. Tiêu chuẩn trước khi đánh dấu hoàn thành

1. **Xác định được chặng lỗi:** trước TCP connect, trong TLS, tại socket reader, worker dispatch, handler/downstream hay response write/remote read.
2. **Không nhầm trạng thái Java:** RUNNABLE không tự là CPU-bound; WAITING có thể là idle; BLOCKED cần owner/monitor; một snapshot không tự chỉ ra stuck duration.
3. **Dữ liệu có cùng context:** đúng JVM PID/start, Pod/container, thread native ID, backend 5-tuple, time zone và clock alignment.
4. **JVM pause có evidence:** GC/safepoint log/JFR duration, không chỉ số GC count hoặc một thread dump sau incident.
5. **Network flow được phân biệt chiều:** Java receiver Recv-Q/window khác Java sender Send-Q/window của peer; HTTP/2 flow control khác TCP.
6. **Thử thực tế có ý nghĩa:** cùng client/URL/port/backend, đo request và response progression, so healthy vs incident; mọi extrapolation được nêu giới hạn.
7. **Bảo đảm vận hành:** không tăng memory/threads/buffers, khởi động profiling hoặc thay flags GC chỉ để có một chỉ số xanh mà không xét CPU, heap, throughput, latency và hệ thống downstream.
8. **Bảo đảm an toàn:** chỉ thu dumps/captures/logs thuộc quyền, che PII/tokens, không tạo file heap dump lớn hoặc debug pod đặc quyền khi chưa được phép; có rollback cho thay đổi thật.

### 20.5. Ghi nhớ

**Thread dump, GC logs và socket metrics không thay thế nhau.** Thread dump cho biết **luồng Java đang ở đâu tại thời điểm được chụp**; GC/safepoint logs/JFR cho biết **các khoảng JVM không tiến triển hoặc một số sự kiện scheduling/I/O**; `ss` và pcap cho biết **TCP nhận, ACK, buffer, window và retransmissions**. Chỉ khi ghép đúng 5-tuple, PID, request ID và timestamps mới có thể nói ứng dụng **chưa đọc** byte nào, đã đọc vào userspace nhưng **chưa xử lý**, hoặc đã ghi response mà **bên nhận/đường mạng** chưa tiếp nhận.

**Không kết luận từ một dấu hiệu đơn lẻ:** `SocketInputStream.read` có thể là một reader **đang chờ peer**; `EPoll.wait` có thể là event loop rảnh; `Recv-Q=0` có thể đi cùng hàng đợi handler dài; TCP ACK không phải xác nhận ứng dụng đọc; `RUNNABLE` không phải bảo đảm thread đang chạy CPU; một GC pause ngắn không giải thích mọi timeout dài; HTTP/2 window không phải TCP window.

Quy trình đáng tin cậy là **khóa đúng client/proxy/backend/PID → xác nhận TCP/TLS/HTTP chặng lỗi → theo dõi Recv-Q/Send-Q và TCP ACK/window → đọc thread dumps nhiều mốc cùng JFR/GC/safepoint/cgroup metrics → định vị socket reader/event loop/worker/lock/downstream → kiểm phản chứng với packet capture và request tracing → thay đổi có phê duyệt → đo lại p95/p99, GC, queues, CPU/memory và hành vi nghiệp vụ**. Khi chưa có bằng chứng của đúng luồng và thời điểm, **không tăng timeout, ép GC, tăng socket buffers, mở thêm threads hoặc đổi mạng theo phỏng đoán**.
