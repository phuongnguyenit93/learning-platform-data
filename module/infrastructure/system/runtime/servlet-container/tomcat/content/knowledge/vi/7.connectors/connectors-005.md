# maxConnections, acceptCount và các điểm chờ kết nối

Khi Apache Tomcat nhận nhiều kết nối cùng lúc, không phải mọi kết nối đều được xử lý ngay. Một phần có thể đang chờ trong hàng đợi TCP của hệ điều hành, một phần đã được Tomcat nhận nhưng chưa có request thread phù hợp, còn một phần đang được Servlet xử lý hoặc đang chờ database và dịch vụ phía sau. Muốn điều chỉnh Connector đúng cách, cần phân biệt **số kết nối được duy trì**, **số request có thể xử lý đồng thời** và **độ dài hàng đợi chờ kết nối**.

Ba tham số thường được nhắc cùng nhau là:

- `maxConnections`: giới hạn số kết nối mà Connector quản lý tại một thời điểm.
- `maxThreads`: giới hạn số thread xử lý request đồng thời khi Connector dùng thread pool nội bộ; nếu gắn một Executor riêng thì cấu hình thread thuộc Executor.
- `acceptCount`: độ dài backlog cho các yêu cầu kết nối TCP đang chờ được chấp nhận khi khả năng xử lý đã bận.

`acceptCount` không làm Tomcat xử lý được nhiều request hơn. Nó chỉ quyết định hệ thống có thể hấp thụ một đợt kết nối đến trong thời gian ngắn dài đến đâu trước khi client bắt đầu gặp timeout hoặc bị từ chối. Nếu tăng hàng đợi mà năng lực xử lý phía sau không đổi, thời gian chờ có thể dài hơn.

## 1. Một kết nối đi qua những điểm chờ nào?

Với một HTTP request đi qua TCP, đường đi khái quát có thể mô tả như sau:

```mermaid
flowchart TD
    C[Client hoặc reverse proxy] --> N[Network và TCP handshake]
    N --> K1[Kernel SYN queue]
    K1 --> K2[Kernel listen accept backlog]
    K2 --> A[Tomcat Acceptor]
    A --> MC{Còn slot maxConnections?}
    MC -->|Có| P[Poller / Endpoint quản lý socket]
    MC -->|Không| W[Chờ slot kết nối được giải phóng]
    W --> P
    P --> Q[Request được phân phối]
    Q --> E[Executor hoặc request thread pool]
    E --> S[Filter và Servlet xử lý]
    S --> D[Database, HTTP client, dịch vụ phụ thuộc]
    D --> R[Response trả về client]
```

Đây là sơ đồ khái niệm. Chi tiết accept, poller và dispatch phụ thuộc Connector implementation như NIO, NIO2 hoặc APR/native và phiên bản Tomcat. Tuy vậy, nó cho thấy một request có thể phải chờ ở nhiều lớp khác nhau:

1. **TCP handshake:** client và server thiết lập kết nối. Kết nối chưa hoàn tất handshake có thể nằm trong hàng đợi SYN của kernel.
2. **Listen backlog:** kết nối TCP đã hoàn tất handshake nhưng ứng dụng chưa gọi `accept()` để nhận socket có thể chờ trong hàng đợi accept của kernel.
3. **Giới hạn kết nối của Connector:** Tomcat quản lý số socket đang mở theo `maxConnections`. Khi đạt giới hạn, khả năng nhận kết nối mới bị điều tiết cho đến khi có slot.
4. **Request dispatch và worker:** socket đã tồn tại nhưng request cần được phân phối đến thread hoặc Executor để xử lý.
5. **Tầng ứng dụng và dependency:** Servlet có thể tiếp tục chờ database connection pool, HTTP client pool, message broker hoặc lock trong ứng dụng.

Các hàng đợi này có đơn vị và thời điểm khác nhau. Không thể cộng `acceptCount + maxConnections + maxThreads` để suy ra số request đang được phục vụ. Một socket keep-alive có thể không có request đang chạy; một request đang chạy có thể chờ database; một HTTP/2 connection có thể mang nhiều stream đồng thời.

## 2. Phân biệt ba tham số quan trọng

| Tham số | Đơn vị/đối tượng giới hạn | Nó kiểm soát điều gì? | Khi đạt giới hạn |
|---|---|---|---|
| `maxConnections` | Số kết nối mạng đang được Connector quản lý | Số socket đồng thời mà endpoint cho phép duy trì/nhận xử lý | Kết nối mới phải chờ slot hoặc chờ trong backlog; khi không còn chỗ chờ, client có thể timeout hoặc bị từ chối |
| `maxThreads` | Số worker thread | Số tác vụ request có thể thực thi đồng thời bằng thread pool đó | Request phải chờ được dispatch hoặc chờ worker rảnh; latency tăng |
| `acceptCount` | Số yêu cầu kết nối chờ trong listen backlog | Khả năng hấp thụ burst kết nối trước khi ứng dụng nhận chúng | Kernel có thể từ chối kết nối mới hoặc client timeout |

### 2.1. `maxConnections`: giới hạn socket đồng thời

`maxConnections` đặt giới hạn số kết nối mà Connector có thể quản lý tại cùng một thời điểm. Với NIO/NIO2, một socket mở không đồng nghĩa với một thread bị giữ liên tục. Tomcat dùng I/O non-blocking và poller để theo dõi socket; worker thread thường được dùng khi có request cần xử lý.

Điều đó có nghĩa là một Connector có thể duy trì nhiều kết nối hơn số `maxThreads`, đặc biệt khi nhiều client đang giữ HTTP keep-alive nhưng tạm thời không gửi request. Ví dụ, 5.000 socket keep-alive có thể đang mở trong khi chỉ 100 request thực sự cần worker thread tại một thời điểm.

Khi đạt `maxConnections`, Tomcat hạn chế nhận thêm kết nối cho đến khi có slot được giải phóng. Các kết nối mới có thể phải chờ ở backlog của hệ điều hành; nếu backlog cũng đầy, client có thể nhận `Connection refused`, timeout hoặc lỗi kết nối tùy trạng thái mạng và hệ điều hành.

Một số điểm cần lưu ý:

- Giá trị `-1` thường biểu thị không đặt giới hạn ở mức Connector; không nên hiểu là hệ điều hành có tài nguyên vô hạn.
- Giá trị mặc định phụ thuộc Connector implementation và phiên bản Tomcat. Hãy kiểm tra tài liệu đúng phiên bản đang vận hành.
- Kết nối keep-alive vẫn tiêu thụ socket, file descriptor/handle và bộ nhớ dù không giữ worker thread trong suốt thời gian idle.
- Reverse proxy có thể gom nhiều client connection thành một số lượng backend connection khác; số người dùng không bằng số socket Tomcat nhìn thấy.
- HTTP/2 multiplex nhiều stream trên một TCP connection. `maxConnections` đếm connection ở tầng transport, không phải số HTTP/2 stream hay số request đang chạy.

### 2.2. `maxThreads`: năng lực xử lý request đồng thời

`maxThreads` giới hạn số worker thread trong thread pool nội bộ của Connector. Mỗi request đồng bộ cần một worker trong khoảng thời gian xử lý. Nếu tất cả worker đều bận, request mới phải chờ được xử lý. Với Servlet asynchronous processing, ứng dụng có thể gọi `startAsync()` rồi nhả worker thread trong lúc chờ I/O; AsyncContext vẫn còn hoạt động và có thể dispatch lại để tiếp tục xử lý. Vì vậy, số async request đang tồn tại cũng không nhất thiết bằng số worker thread đang bận.

Ví dụ, một ứng dụng có `maxThreads=200`, nhưng mỗi request giữ worker trong 1 giây do chờ database. Trong điều kiện lý tưởng, giới hạn này tương ứng khoảng 200 request đang xử lý đồng thời; thông lượng thực tế còn phụ thuộc CPU, I/O, lock, dependency và thời gian xử lý.

Tăng `maxThreads` có thể giúp tận dụng CPU khi workload thường xuyên chờ I/O, nhưng tăng quá cao cũng có chi phí:

- Mỗi thread cần stack và tài nguyên native; số thread lớn làm tăng bộ nhớ tiêu thụ.
- Context switching tăng khi có quá nhiều thread runnable.
- Database và dịch vụ phía sau có thể bị dồn tải bởi nhiều request đồng thời.
- Khi dependency chậm, nhiều thread bị giữ chờ sẽ làm hệ thống khó phục hồi.

Nếu dùng `<Executor>` riêng, số thread được điều khiển bởi Executor. Trong trường hợp đó, thuộc tính `maxThreads` đặt trên Connector không còn là nơi điều khiển thread pool; cần chỉnh cấu hình Executor được tham chiếu bằng thuộc tính `executor`.

### 2.3. `acceptCount`: backlog của kết nối TCP

`acceptCount` là độ dài hàng đợi yêu cầu kết nối đến khi các khả năng xử lý của Connector đang bận. Với TCP endpoint, Tomcat chuyển giá trị này cho cơ chế listen/bind của hệ điều hành làm backlog. Khi backlog đầy, hệ điều hành có thể từ chối kết nối mới hoặc client phải chờ đến khi hết thời gian timeout.

Backlog hữu ích khi có burst ngắn: nhiều client cùng mở kết nối trong một khoảng thời gian ngắn nhưng năng lực accept của server sẽ giải phóng nhanh sau đó. Nếu tải đến cao hơn năng lực phục vụ trong thời gian dài, backlog sẽ đầy dù đặt lớn đến đâu.

Backlog không phải hàng đợi HTTP request trong ứng dụng. Nó cũng không phải giới hạn tổng số socket đang mở. Khi một kết nối đã được accept và trở thành socket do Tomcat quản lý, nó thuộc phạm vi `maxConnections`; request trên socket sau đó được dispatch đến worker hoặc Executor.

Trên Linux, giá trị backlog thực tế có thể bị giới hạn bởi `net.core.somaxconn`. Hàng đợi SYN cho handshake chưa hoàn tất là một cơ chế khác, có liên quan đến các tham số TCP như `net.ipv4.tcp_max_syn_backlog`. Không nên thay `somaxconn` hoặc `tcp_max_syn_backlog` một cách máy móc chỉ vì thấy `acceptCount` nhỏ.

## 3. Ví dụ cấu hình HTTP Connector

Một cấu hình NIO minh họa:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="8000"
    maxThreads="300"
    acceptCount="200"
    connectionTimeout="10000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100" />
```

Ý nghĩa:

- `maxConnections="8000"`: cho phép Connector quản lý tối đa khoảng 8.000 connection đồng thời theo giới hạn endpoint.
- `maxThreads="300"`: thread pool nội bộ có tối đa 300 worker xử lý request đồng thời.
- `acceptCount="200"`: đặt backlog yêu cầu kết nối ở mức 200; giá trị hiệu lực còn phụ thuộc giới hạn của hệ điều hành.
- `connectionTimeout="10000"`: giới hạn thời gian chờ ban đầu để client gửi request line sau khi kết nối được nhận, theo đơn vị mili giây.
- `keepAliveTimeout="15000"`: thời gian chờ request tiếp theo trên một kết nối keep-alive.
- `maxKeepAliveRequests="100"`: giới hạn số request được phục vụ trên một kết nối keep-alive trước khi đóng kết nối; giá trị và cách dùng cần đối chiếu phiên bản.

Đây chỉ là ví dụ để giải thích các tham số, không phải cấu hình tối ưu chung. Giá trị thật phải dựa trên tải đo được, loại Connector, reverse proxy, giới hạn hệ điều hành và năng lực database. Không nên tăng cả ba tham số cùng lúc rồi kết luận hệ thống đã được mở rộng.

### 3.1. Dùng Executor riêng

Nếu muốn chia sẻ một thread pool giữa nhiều Connector, có thể khai báo Executor:

```xml
<Executor
    name="tomcatThreadPool"
    namePrefix="catalina-exec-"
    maxThreads="300"
    minSpareThreads="25" />

<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    executor="tomcatThreadPool"
    maxConnections="8000"
    acceptCount="200"
    connectionTimeout="10000" />
```

Ở ví dụ này, `maxThreads` và `minSpareThreads` thuộc Executor. Connector sử dụng Executor qua tên `tomcatThreadPool`. Khi nhiều Connector chia sẻ Executor, tổng tải request của chúng cùng cạnh tranh một nhóm worker; cần tính tổng workload thay vì xem mỗi Connector có một pool riêng.

Executor có thể có hàng đợi tác vụ riêng. Hàng đợi này khác với TCP listen backlog `acceptCount`. Nếu hàng đợi Executor quá lớn, request có thể chờ rất lâu và chiếm bộ nhớ dù không có lỗi kết nối rõ ràng. Cần quan sát độ dài queue, thời gian chờ và chính sách từ chối task của cấu hình Executor đang dùng.

## 4. Keep-alive, timeout và số kết nối mở

HTTP keep-alive cho phép tái sử dụng một kết nối TCP cho nhiều request tuần tự trong HTTP/1.1. Điều này giảm chi phí TCP handshake và TLS handshake, nhưng giữ socket mở lâu hơn.

Các tham số liên quan:

| Tham số | Vai trò | Ảnh hưởng |
|---|---|---|
| `connectionTimeout` | Thời gian chờ request line ban đầu sau khi accept kết nối | Quá dài có thể giữ kết nối chậm; quá ngắn có thể ảnh hưởng client mạng chậm |
| `keepAliveTimeout` | Thời gian chờ request kế tiếp trên kết nối keep-alive | Quá dài làm tăng socket idle; quá ngắn làm tăng reconnect và TLS handshake |
| `maxKeepAliveRequests` | Số request tối đa trên một kết nối keep-alive | Giới hạn thời gian sống theo số request của connection |
| `maxConnections` | Tổng connection do Connector quản lý | Bao gồm connection đang xử lý và nhiều connection idle keep-alive |

Đặt `keepAliveTimeout` quá lớn có thể khiến nhiều socket idle chiếm `maxConnections`. Đặt quá nhỏ có thể khiến reverse proxy và client phải mở lại kết nối thường xuyên, làm tăng CPU cho TLS và TCP handshake. Cần phối hợp timeout giữa client, load balancer/reverse proxy và Tomcat; timeout ở proxy thường cần lớn hơn hoặc tương thích với backend timeout theo chiến lược đã chọn.

HTTP/2 có multiplexing: nhiều stream có thể cùng hoạt động trên một TCP connection. Vì vậy, số socket không phản ánh trực tiếp số request đồng thời. Khi dùng HTTP/2, cần xem thêm giới hạn stream đồng thời, flow control, tải TLS và năng lực worker; không dùng `maxConnections` như một giới hạn stream.

## 5. Những điểm chờ bên ngoài Tomcat

Khi Connector đã nhận kết nối và request thread bắt đầu chạy, request vẫn có thể phải đợi các tài nguyên khác:

```mermaid
flowchart LR
    A[Tomcat worker thread] --> B{Database connection available?}
    B -->|Có| C[Chạy SQL]
    B -->|Không| D[Chờ DB pool]
    D --> B
    C --> E{HTTP client connection available?}
    E -->|Có| F[Gọi service khác]
    E -->|Không| G[Chờ HTTP client pool]
    G --> E
    F --> H[Trả response]
```

Ví dụ, Tomcat có 300 worker thread nhưng DataSource chỉ cho phép 30 kết nối database. Nếu 200 request cùng cần truy vấn DB, một phần request sẽ chờ connection pool. Tăng `maxThreads` lên 600 có thể làm số request chờ DB tăng thêm, trong khi thông lượng database không đổi.

Các điểm chờ thường gặp:

- **Database pool:** số kết nối tối đa, thời gian chờ lấy connection và thời gian query.
- **HTTP client pool:** giới hạn kết nối tới từng upstream, connect timeout và response timeout.
- **Message broker:** giới hạn consumer, prefetch và tốc độ xử lý message.
- **Lock hoặc synchronized section:** các request tranh chấp cùng một vùng dữ liệu.
- **CPU:** xử lý nặng, mã hóa, nén hoặc garbage collection làm worker thread bận lâu.
- **File và network I/O:** thao tác đồng bộ hoặc dịch vụ bên ngoài chậm.

Do đó, khi `currentThreadsBusy` cao, cần kiểm tra thread dump và thời gian chờ dependency để xác định worker đang chạy CPU hay đang block. Chỉ nhìn số thread bận không đủ để kết luận cần tăng `maxThreads`.

## 6. Cách ước lượng năng lực đồng thời

Một công thức hữu ích từ định luật Little là:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số request trung bình đang ở trong hệ thống.
- \(\lambda\): tốc độ request đến, tính bằng request/giây.
- \(W\): thời gian trung bình một request ở trong hệ thống, tính bằng giây.

Ví dụ, nếu hệ thống nhận 300 request/giây và thời gian xử lý trung bình là 0,2 giây:

\[
L = 300 \times 0.2 = 60
\]

Tức là trung bình có khoảng 60 request đang trong quá trình xử lý hoặc chờ. Đây là ước lượng cho request concurrency; số socket mở có thể cao hơn nhiều do keep-alive, hoặc thấp hơn số request đồng thời trong trường hợp HTTP/2 multiplexing.

Để chọn giới hạn:

1. Đo request rate, latency trung bình và p95/p99 ở tải thực tế.
2. Đo số request đồng thời, số socket established và số connection idle keep-alive.
3. Xác định giới hạn của database pool, HTTP client pool, CPU, RAM và file descriptor.
4. Đặt `maxThreads` theo năng lực xử lý request và dependency; đặt `maxConnections` theo số socket đồng thời cần duy trì.
5. Đặt `acceptCount` để hấp thụ burst ngắn có chủ đích; không dùng nó để che giấu quá tải kéo dài.
6. Chạy load test với mẫu request giống production, theo dõi latency, lỗi và queue ở từng lớp.

## 7. Quan sát các hàng đợi và giới hạn

### 7.1. Chỉ số trong Tomcat

Thông qua JMX, các MBean của Connector/ThreadPool và GlobalRequestProcessor có thể cung cấp các chỉ số như:

| Chỉ số | Ý nghĩa |
|---|---|
| `currentThreadCount` | Số worker thread hiện có |
| `currentThreadsBusy` | Số worker thread đang bận |
| `maxThreads` | Giới hạn worker thread của pool |
| `connectionCount` | Số connection đang được theo dõi, nếu MBean/endpoint cung cấp |
| `requestCount` | Tổng request đã xử lý trong khoảng đời MBean |
| `processingTime` | Tổng thời gian xử lý request theo cách tính của MBean |
| `maxTime` | Thời gian xử lý lớn nhất được ghi nhận |
| `errorCount` | Số request được ghi nhận là lỗi |

Tên ObjectName và tập thuộc tính có thể thay đổi theo phiên bản, Connector và cách dùng Executor. Ví dụ MBean thường gặp là `Catalina:type=ThreadPool,name="http-nio-8080"` và `Catalina:type=GlobalRequestProcessor,name="http-nio-8080"`; hãy tra cứu MBean thực tế trên instance thay vì giả định tên luôn giống nhau.

Các dấu hiệu đáng chú ý:

- `currentThreadsBusy` liên tục gần `maxThreads`: request thread pool có thể đang bão hòa.
- `connectionCount` gần `maxConnections`: Connector sắp hết slot socket.
- Latency tăng nhưng thread busy thấp: có thể nghẽn ở accept/backlog, proxy, mạng hoặc request chưa được dispatch.
- Thread busy cao cùng thời gian DB pool wait cao: điểm nghẽn có thể ở database.
- Error rate tăng cùng `Connection refused` hoặc timeout: kiểm tra backlog, listener, giới hạn connection và upstream.

### 7.2. Quan sát backlog trên Linux

Lệnh sau hiển thị socket đang listen:

```bash
ss -lntp
```

Với socket ở trạng thái `LISTEN`, cột `Recv-Q` thường thể hiện số kết nối đã hoàn tất đang chờ ứng dụng accept; `Send-Q` thể hiện backlog tối đa được cấu hình/áp dụng cho listener. Đây là góc nhìn kernel tại thời điểm lấy mẫu, không phải số request HTTP đang chờ trong Tomcat worker pool.

Kiểm tra giới hạn backlog:

```bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
```

Hai giá trị trên liên quan đến các hàng đợi TCP khác nhau. `somaxconn` có thể giới hạn backlog mà ứng dụng yêu cầu; `tcp_max_syn_backlog` liên quan hàng đợi kết nối chưa hoàn tất handshake. Hệ điều hành, kernel và cấu hình mạng có thể làm giá trị thực tế khác với `acceptCount` trong `server.xml`.

Kiểm tra giới hạn file descriptor của service:

```bash
cat /proc/<PID>/limits | grep -i 'open files'
ls /proc/<PID>/fd | wc -l
```

Mỗi socket thường tiêu thụ một file descriptor. Nếu `maxConnections` được đặt cao nhưng `LimitNOFILE` hoặc giới hạn tiến trình quá thấp, Tomcat có thể gặp lỗi mở socket/file trước khi đạt giới hạn cấu hình.

### 7.3. Quan sát trên Windows

Có thể kiểm tra socket và PID đang listen bằng:

```powershell
Get-NetTCPConnection -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess

Get-NetTCPConnection -State Established |
    Group-Object LocalPort |
    Select-Object Name, Count
```

Các lệnh này giúp xem số kết nối theo cổng và xác định tiến trình sở hữu listener. Để điều tra queue và backlog sâu hơn, dùng công cụ giám sát TCP của Windows hoặc bộ công cụ network tracing phù hợp; không suy ra `acceptCount` chính xác chỉ từ số kết nối Established.

## 8. Các dấu hiệu quá tải thường gặp

| Triệu chứng | Điểm nghẽn có thể | Hướng kiểm tra |
|---|---|---|
| Client nhận `Connection refused` | Không có listener, backlog đầy hoặc firewall từ chối | Kiểm tra port listen, `acceptCount`, OS backlog và firewall |
| Client connect timeout | Backlog/handshake quá tải, mạng hoặc proxy chậm | Đo connect time ở client và proxy; kiểm tra TCP queue |
| Tomcat có nhiều connection nhưng ít thread busy | Nhiều keep-alive idle hoặc connection chờ request | Kiểm tra `keepAliveTimeout`, `maxConnections` và proxy pooling |
| Thread busy luôn chạm `maxThreads` | Worker pool bão hòa hoặc dependency chậm | Xem thread dump, DB pool wait, HTTP client và CPU |
| Tăng `acceptCount` nhưng latency xấu hơn | Request xếp hàng lâu hơn trong burst kéo dài | Đo queue wait và giảm tải/scale out thay vì chỉ tăng backlog |
| Lỗi `Too many open files` trên Linux | File descriptor limit thấp | Kiểm tra `/proc/PID/limits`, systemd `LimitNOFILE` và socket count |
| Nhiều thread nhưng thông lượng không tăng | CPU bão hòa, lock contention hoặc dependency giới hạn | Xem CPU, GC, thread dump và pool phía sau |
| Backend Tomcat khỏe nhưng proxy báo 502/504 | Proxy timeout, backend connection pool hoặc health check sai | Đối chiếu proxy metrics và thời gian phản hồi backend |

## 9. Quy trình tuning an toàn

Thay đổi các giới hạn kết nối nên theo một vòng đo lường có thể lặp lại:

1. **Lập baseline:** ghi nhận request rate, latency p50/p95/p99, error rate, thread busy, connection count, CPU, heap, DB pool và socket state.
2. **Xác định điểm nghẽn:** phân biệt cạn worker thread, cạn connection slot, backlog đầy, giới hạn file descriptor hay dependency chậm.
3. **Chọn một tham số:** thay đổi `maxConnections`, `maxThreads`, `acceptCount` hoặc timeout theo giả thuyết cụ thể; tránh đổi tất cả cùng lúc.
4. **Kiểm tra giới hạn hệ điều hành:** backlog cap, open files, socket/port capacity, memory và CPU.
5. **Load test có kiểm soát:** tăng tải theo từng nấc, giữ workload và thời gian đo ổn định; theo dõi cả client, proxy, Tomcat và database.
6. **Đánh giá:** thông lượng có tăng không, p95/p99 có xấu đi không, error rate và queue wait thay đổi thế nào?
7. **Triển khai có thể rollback:** lưu cấu hình cũ, cập nhật từng node hoặc rolling restart, kiểm tra health sau mỗi lần thay đổi.

Không nên đặt `acceptCount` thật lớn để tránh client nhìn thấy lỗi. Nếu năng lực xử lý chỉ đạt 500 request/giây nhưng tải đến duy trì 900 request/giây, hàng đợi sẽ tăng cho đến khi đầy; backlog lớn chỉ kéo dài thời gian trước khi từ chối và có thể khiến client timeout sau khi đã chờ lâu.

Khi một node thường xuyên chạm giới hạn dù đã tối ưu request và dependency, cân nhắc scale out thêm Tomcat instance phía sau load balancer. Scale out cũng cần kiểm tra tổng connection pool database và các giới hạn tập trung; thêm node có thể làm số kết nối database tăng theo cấp số nhân nếu mỗi node giữ pool lớn.

## 10. Bài toán minh họa

Một dịch vụ nhận khoảng 400 request/giây. Thời gian xử lý trung bình là 250 ms, nhưng p95 là 900 ms. Mỗi request thường gọi database; pool DB của mỗi Tomcat có tối đa 40 connection. Tomcat có cấu hình `maxThreads=200`, `maxConnections=8000`, `acceptCount=100`.

Theo định luật Little, số request đang ở trong hệ thống trung bình xấp xỉ:

\[
L = 400 \times 0.25 = 100
\]

Con số 100 là mức concurrency trung bình ước lượng, không phải yêu cầu đặt `maxThreads=100`. Các request chậm ở p95 có thể làm số request đồng thời tăng cao trong giờ cao điểm. Đồng thời, chỉ 40 request trên một instance có thể giữ connection DB cùng lúc; các request còn lại có thể chờ pool.

Nếu `currentThreadsBusy` thường xuyên ở mức 180–200 và thread dump cho thấy nhiều thread chờ lấy DB connection, tăng `maxThreads` từ 200 lên 400 có thể làm hàng đợi DB dài hơn. Cần kiểm tra query time, pool wait, số connection DB toàn cụm và khả năng tăng năng lực database trước. Nếu `connectionCount` chỉ khoảng 1.000 và thread busy thấp, tăng `maxConnections` lên 12.000 sẽ không giải quyết vấn đề.

Nếu trong vài giây có một burst khiến `ss -lnt` cho thấy `Recv-Q` của listener tiến gần `Send-Q`, có thể cần điều chỉnh backlog và giới hạn OS sau khi xác nhận acceptor bị chậm. Nếu queue tăng liên tục trong thời gian dài, cần giảm arrival rate, tối ưu xử lý hoặc scale out; tăng backlog chỉ trì hoãn lúc hệ thống từ chối kết nối.

## 11. Checklist trước khi thay đổi Connector

- [ ] Đã xác định Connector implementation đang dùng (NIO, NIO2 hoặc APR/native) và phiên bản Tomcat.
- [ ] Đã phân biệt `maxConnections`, `maxThreads`, `acceptCount` và queue của Executor.
- [ ] Đã đo socket active/idle, request concurrency và thread busy.
- [ ] Đã kiểm tra `keepAliveTimeout`, `connectionTimeout` và hành vi connection pooling của reverse proxy.
- [ ] Đã kiểm tra backlog limit của hệ điều hành và file descriptor limit.
- [ ] Đã xác định DB pool, HTTP client pool và dependency nào có thể trở thành điểm nghẽn.
- [ ] Đã load test với workload đại diện và theo dõi p95/p99, error rate, throughput.
- [ ] Có cấu hình cũ, kế hoạch rolling restart và phương án rollback.

## Kết luận

`maxConnections` giới hạn socket mà Connector quản lý, `maxThreads` giới hạn request worker có thể chạy đồng thời, còn `acceptCount` điều khiển backlog kết nối TCP đang chờ được accept. Sau khi kết nối vào Tomcat, request vẫn có thể chờ Executor, database pool hoặc dịch vụ phía sau. Tuning hiệu quả bắt đầu bằng việc xác định request đang chờ ở lớp nào, đo queue và latency, rồi điều chỉnh đúng giới hạn tương ứng. Hàng đợi lớn hơn chỉ hấp thụ burst ngắn; nó không thay thế năng lực xử lý thực tế.
