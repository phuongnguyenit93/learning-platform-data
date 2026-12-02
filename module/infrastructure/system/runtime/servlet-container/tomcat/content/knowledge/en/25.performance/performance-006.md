# Keep-alive, kết nối dài và chi phí tài nguyên

Một dịch vụ Java trên Apache Tomcat có thể xử lý từng request khá nhanh nhưng vẫn bị chậm, mất kết nối hoặc hết tài nguyên khi số client tăng. Nguyên nhân đôi khi không nằm ở mã Servlet hay database, mà ở **cách các kết nối HTTP/TCP được tạo, tái sử dụng, giữ ở trạng thái nhàn rỗi và đóng**. Một cấu hình keep-alive quá ngắn tạo nhiều TCP/TLS handshakes, trong khi keep-alive quá dài có thể giữ hàng nghìn socket, file descriptor và bộ đệm mà không tạo ra request mới.

Trong chương **Hiệu năng** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, bài học này giải thích HTTP/1.1 persistent connections, cách Tomcat NIO/NIO2 quản lý socket nhàn rỗi, những tham số `keepAliveTimeout`, `connectionTimeout`, `maxKeepAliveRequests`, `maxConnections` và `maxThreads`, cùng sự khác biệt giữa HTTP/2, WebSocket, Servlet async, SSE và TCP keepalive. Bài cũng hướng dẫn đánh giá chi phí tài nguyên, cấu hình reverse proxy, quan sát bằng JMX/OS, kiểm thử tải và xử lý sự cố production.

**Thông điệp trọng tâm:** giữ kết nối lâu giúp giảm chi phí thiết lập kết nối **khi nó sẽ được tái sử dụng**, nhưng mỗi socket được giữ lại cũng tiêu thụ tài nguyên. Không có một timeout “tốt nhất” cho mọi hệ thống; lựa chọn phụ thuộc vào traffic, protocol, topology, giới hạn tài nguyên và mục tiêu độ trễ.

Ví dụ dùng **Apache Tomcat 11.0.29**. Các con số mặc định được nêu từ tài liệu phiên bản này; con số trong cấu hình ví dụ là giả định để giải thích và **không phải khuyến nghị universal**. Nếu dùng Tomcat 9/10, HTTP/2, proxy/CDN hoặc JDK khác, cần đối chiếu cấu hình và đo lại.

## 1. Hiểu đúng “keep-alive”: ba khái niệm dễ bị nhầm

### 1.1. HTTP persistent connection

Trong HTTP/1.1, **persistent connection** cho phép nhiều HTTP requests/responses lần lượt dùng **cùng một TCP connection**. Theo RFC 9112, persistence là hành vi mặc định của HTTP/1.1 khi không có `Connection: close` và việc framing thông điệp cho phép tái sử dụng an toàn.

```text
Không reuse:
Client --TCP/TLS-- GET /a --> Server --close
Client --TCP/TLS-- GET /b --> Server --close
Client --TCP/TLS-- GET /c --> Server --close

Có reuse:
Client --TCP/TLS-- GET /a --> Server
                  -- GET /b --> Server
                  -- GET /c --> Server
                  -- idle --> eventual close
```

Việc tái sử dụng giảm số lần TCP handshake, TLS handshake, tạo socket/SSL state và chi phí xử lý khởi tạo tại client, proxy và Tomcat.

### 1.2. TCP keepalive

**TCP keepalive** là cơ chế của hệ điều hành giúp gửi probe sau một khoảng thời gian socket không hoạt động để nhận biết peer đã mất. Nó **không** có nghĩa socket HTTP được tái sử dụng cho request mới. Khoảng probe thường do OS cấu hình, có thể khác xa `keepAliveTimeout` của Tomcat.

Tương tự, option của `curl --no-keepalive` thường liên quan tới **TCP keepalive probes**, không phải công tắc tắt HTTP/1.1 connection reuse. Muốn yêu cầu không tái sử dụng ở mức HTTP/1.1, dùng header `Connection: close` hoặc cấu hình HTTP client thích hợp.

### 1.3. WebSocket, SSE và streaming connection

“Long-lived connection” có thể mang ba nghĩa:

- **HTTP keep-alive idle:** request trước đã xong, socket chờ request kế tiếp.
- **Long-running HTTP response:** một request vẫn đang hoạt động, chẳng hạn SSE, streaming download hoặc Servlet async.
- **WebSocket upgraded connection:** HTTP 101 Upgrade đã chuyển sang luồng frame hai chiều; không còn chuỗi HTTP/1.1 requests thông thường.

Ba loại này có timeout, bộ đệm, thread và logic shutdown khác nhau. Không chỉnh `keepAliveTimeout` rồi kỳ vọng giải quyết mọi WebSocket/SSE disconnect.

### 1.4. Bảng phân biệt nhanh

| Khái niệm | Tầng | Mục đích | Tham số/cơ chế chủ yếu |
|---|---|---|---|
| HTTP/1.1 persistent connection | HTTP | Tái sử dụng socket cho nhiều request | `Connection: close`, `keepAliveTimeout`, `maxKeepAliveRequests` |
| TCP keepalive | TCP/OS | Phát hiện dead peer sau idle | `SO_KEEPALIVE` và OS TCP settings |
| HTTP/2 connection | HTTP/2 | Multiplex nhiều streams trên một connection | HTTP/2 keepAliveTimeout, stream limits |
| Servlet async/SSE | Servlet/HTTP | Một request sống lâu, có thể phát dữ liệu nhiều lần | `AsyncContext` timeout, app heartbeat, proxy idle |
| WebSocket | RFC 6455/Jakarta WebSocket | Gửi nhận message hai chiều trên một connection | WebSocket session idle/read/write timeout, Ping/Pong |
| TLS session resumption | TLS | Giảm chi phí handshake TLS mới | TLS session tickets/session IDs tùy implementation |

## 2. HTTP/1.1 persistent connections hoạt động như thế nào?

### 2.1. HTTP/1.1 mặc định có khả năng keep-alive

Một HTTP/1.1 request không nhất thiết cần header `Connection: keep-alive` để được giữ socket sau response:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Accept: application/json
```

Nếu server xử lý xong, có thể xác định ranh giới message và không bên nào yêu cầu đóng, client có thể gửi request tiếp theo trên cùng connection.

Ngược lại:

```http
GET /orders/42 HTTP/1.1
Host: orders.example.test
Connection: close
```

báo đây là request cuối trên connection đó. Server hoàn tất response rồi đóng theo quy tắc giao thức. Không được tiếp tục gửi request mới sau khi đã yêu cầu/nhận `Connection: close`.

### 2.2. Đóng sau response không đồng nghĩa cắt dữ liệu đang trả

Khi quyết định không giữ connection, Tomcat cần hoàn tất response hợp lệ trước khi đóng. Đóng một socket ngay giữa body có thể khiến client nhận dữ liệu thiếu hoặc TCP reset.

Theo HTTP/1.1, mọi message muốn tái sử dụng connection phải có cách xác định chính xác độ dài: `Content-Length`, chunked transfer coding hoặc framing thích hợp. Server không được diễn giải phần body request trước thành request tiếp theo; nếu request body chưa được đọc/xử lý đúng, connection có thể phải đóng.

### 2.3. Một connection phục vụ bao nhiêu requests?

Giả sử một browser dùng cùng connection để lần lượt lấy:

```text
GET /catalog
GET /catalog/42
POST /cart
GET /cart
```

Với keep-alive, có thể chỉ cần một TCP/TLS connection nếu các request phù hợp điều kiện reuse. Nhưng browser hoặc HTTP client cũng có thể mở nhiều connections song song, đổi origin, thay protocol, hoặc nhận lệnh close từ proxy/server.

**Persistent không có nghĩa “chỉ có một socket trên mỗi user”.**

### 2.4. Pipelining khác keep-alive

HTTP/1.1 **pipelining** cho phép gửi nhiều requests liên tiếp mà chưa chờ response trước; các responses phải giữ thứ tự tương ứng. Nó có vấn đề head-of-line blocking và không phổ biến bằng cơ chế multiplexing của HTTP/2.

Tomcat `maxKeepAliveRequests` áp dụng cho số HTTP requests có thể đi qua connection được giữ lại, kể cả trường hợp pipelining. Không tăng giới hạn này vì nghĩ nó làm “nhiều request song song” chạy trên cùng HTTP/1.1 socket; việc xử lý đồng thời phụ thuộc protocol và implementation.

## 3. Cái lợi của connection reuse và khi nào lợi ích giảm

### 3.1. Chi phí của một connection mới

Một HTTPS request qua Tomcat trực tiếp hoặc qua proxy có thể cần:

1. Chọn IP qua DNS nếu cache không có.
2. TCP three-way handshake hoặc thiết lập transport tương ứng.
3. TLS handshake, kiểm chứng certificate, tạo key schedule.
4. Cấp phát socket, connection state, buffer, đăng ký poller.
5. Parse HTTP headers, định tuyến Context/Servlet.
6. Xử lý ứng dụng, đọc/ghi response.
7. Đóng socket và dọn tài nguyên nếu không reuse.

Nếu dùng lại connection, các bước 2–4 thường được giảm đáng kể, và TLS không cần handshake mới trên **chính connection** đó.

### 3.2. Khi reuse có giá trị lớn

- Client gọi API liên tiếp với khoảng cách ngắn.
- Microservice gọi downstream bằng HTTP client có connection pool hợp lý.
- Proxy giữ upstream connections về Tomcat và có traffic đều.
- TLS handshake hoặc network RTT đáng kể.
- Ứng dụng có nhiều requests nhỏ mà thời gian thiết lập kết nối chiếm tỷ trọng lớn.

### 3.3. Khi giữ lâu có thể lãng phí

- Hàng chục nghìn client truy cập một lần rồi rời đi.
- Traffic burst cao nhưng giữa các burst im lặng lâu.
- Mobile clients đổi mạng, đi vào chế độ sleep.
- Proxy mở idle connections tới mọi node nhưng không dùng lại.
- Các app chạy trên VM/Pod với FD/memory budget nhỏ.
- Có client độc hại giữ socket idle để chiếm slots.

**Connection reuse chỉ có ích nếu xác suất có request kế tiếp trước khi timeout đủ lớn.** Nếu giữ lâu mà không có request mới, server trả “chi phí giữ chỗ” nhưng không nhận “lợi ích tái sử dụng”.

### 3.4. Ví dụ so chi phí

Giả sử một upstream thực hiện 20.000 HTTP requests/phút:

```text
Không reuse:
20.000 TCP connections mới/phút
≈ 333 TCP connections mới/giây

Nếu mỗi connection xử lý trung bình 20 requests:
1.000 TCP connections mới/phút
≈ 16,7 TCP connections mới/giây
```

Các số chỉ mô tả ý nghĩa của reuse, **không** khẳng định mỗi request tốn cố định bao nhiêu CPU hoặc milliseconds. Còn phụ thuộc RTT, TLS resume, các lớp proxy và TCP behavior.

## 4. Tomcat NIO/NIO2 giữ socket nhàn rỗi ra sao?

### 4.1. NIO không dùng một thread chờ riêng cho mỗi idle socket

Tomcat HTTP NIO/NIO2 dùng cơ chế I/O bất đồng bộ/non-blocking ở phần network readiness. Khi HTTP request đồng bộ chạy Servlet, thông thường cần thread để xử lý request. Sau khi response hoàn tất, một connection HTTP/1.1 được keep-alive có thể quay về trạng thái **chờ đọc request mới** qua poller/endpoint, không giữ riêng một request worker thread trong suốt thời gian nhàn rỗi.

```mermaid
flowchart TD
    A[Acceptor nhận TCP connection] --> B[Endpoint / poller theo dõi readiness]
    B --> C{Có request bytes?}
    C -->|Không| I[Idle keep-alive: giữ socket và state, không giữ riêng request thread]
    I -->|Có request hoặc timeout| C
    C -->|Có| P[Parse HTTP request]
    P --> W[Executor thread xử lý Servlet]
    W --> R[Hoàn tất response]
    R --> K{Có thể keep-alive?}
    K -->|Có| B
    K -->|Không| X[Đóng socket, thu hồi tài nguyên]
    C -->|Timeout| X
```

Đây là **sơ đồ khái niệm**, không phải tất cả trạng thái endpoint Tomcat. Các đường xử lý SSL handshake, sendfile, async dispatch và upgraded protocol có thể khác.

### 4.2. Chi phí của idle connection không bằng 0

Dù không chiếm một worker thread chuyên dụng, idle socket vẫn có thể giữ:

- TCP socket và file descriptor/handle.
- OS socket structures và các buffers.
- Trạng thái SSL/TLS nếu TLS kết thúc tại Connector đó.
- Tomcat socket wrapper, protocol/endpoint state và cấu trúc poller.
- Một phần buffer/processor object tùy phiên bản và cấu hình cache.
- State ở reverse proxy/LB và NAT trên đường kết nối.

Không coi 10.000 idle sockets là “miễn phí” chỉ vì `currentThreadsBusy` thấp.

### 4.3. NIO không làm logic Servlet tự bất đồng bộ

Nếu một Servlet gọi JDBC đồng bộ rồi chờ query 3 giây, worker thread vẫn có thể bị giữ trong khoảng chờ. Network NIO chỉ giúp quản lý I/O socket hiệu quả hơn; nó không tự biến JDBC call thành non-blocking.

Tương tự, Servlet async/virtual threads là **mô hình xử lý task** khác. Không lấy số connection tối đa làm số business requests có thể xử lý đồng thời.

## 5. Cấu hình Tomcat quan trọng nhất với keep-alive

### 5.1. Các mặc định của HTTP Connector Tomcat 11.0.29

| Thuộc tính | Mặc định trong tài liệu | Ý nghĩa |
|---|---|---|
| `connectionTimeout` | `60000` ms | Chờ request line sau khi accept; `server.xml` mẫu thường set `20000` ms |
| `keepAliveTimeout` | Bằng `connectionTimeout` nếu không chỉ định | Chờ request HTTP kế tiếp trên connection đang idle |
| `maxKeepAliveRequests` | `100` | Giới hạn số HTTP requests trên một connection khi giữ lại |
| `maxConnections` | `8192` | Số connections mà endpoint chấp nhận/xử lý đồng thời theo semantics Connector |
| `maxThreads` | `200` | Trần request processing threads nếu Connector dùng internal platform-thread pool |
| `minSpareThreads` | `10` | Số threads tối thiểu trong internal pool |
| `acceptCount` | `100` | Độ dài mong muốn của OS listen backlog khi limit đã đạt |
| `processorCache` | `200` | Số processor/request/response-related objects giữ lại để giảm phân bổ |
| `asyncTimeout` | `30000` ms | Default Servlet async request timeout |
| `connectionUploadTimeout` | `300000` ms | Timeout upload khi `disableUploadTimeout=false` |
| `disableUploadTimeout` | `true` | Mặc định không dùng upload timeout riêng |
| `useVirtualThreads` | `false` | Mặc định internal Executor không dùng virtual threads |

**Đây là defaults của Tomcat 11.0.29 HTTP Connector Standard Implementation**, không phải settings của HTTP/2, WebSocket, AJP, Nginx hay một service vendor-managed. File `server.xml` của một cài đặt thực tế có thể đã thay đổi.

### 5.2. `connectionTimeout` khác `keepAliveTimeout`

- `connectionTimeout`: khoảng chờ đầu vào request (đặc biệt request URI line) sau khi kết nối được chấp nhận; còn có tác động tới đọc request body theo điều kiện `disableUploadTimeout`.
- `keepAliveTimeout`: khoảng chờ **request tiếp theo sau khi request trước đã kết thúc**, trên một HTTP keep-alive connection.

Nếu không đặt riêng, Tomcat lấy `keepAliveTimeout` từ `connectionTimeout`. Vì vậy chỉ sửa `connectionTimeout` có thể vô tình đổi cả thời gian giữ socket idle.

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="15000" />
```

Ví dụ: 20 giây cho timeout connection/request line theo mô hình đã nói, 15 giây để chờ HTTP request tiếp theo khi idle. Không phải toàn bộ HTTP request đang xử lý sẽ bị hủy sau 15 giây.

### 5.3. Vì sao cần phân biệt default code và server.xml mẫu?

Tài liệu Tomcat 11 nêu `connectionTimeout` **mặc định là 60.000 ms**, đồng thời ghi chú file `server.xml` phân phối kèm Tomcat đã **đặt tường minh 20.000 ms**. Nếu chỉ trích “default 20 giây” có thể sai với Connector do chính bạn tạo và không set thuộc tính đó.

Quy tắc vận hành: xem **effective configuration** của đúng Connector/instance, không chỉ xem bảng default hoặc cấu hình copy từ Internet.

### 5.4. `maxKeepAliveRequests` không phải giới hạn người dùng

`maxKeepAliveRequests=100` nghĩa một connection có thể xử lý tới giới hạn request rồi được đóng theo chính sách Tomcat. Nó **không** giới hạn tổng RPS, số clients hay số kết nối đồng thời. Các trường hợp đặc biệt:

| Giá trị | Hiệu ứng |
|---:|---|
| `1` | Tắt HTTP/1.0 và HTTP/1.1 keep-alive/pipelining ở Connector |
| `100` | Default số HTTP requests/connection |
| `-1` | Không giới hạn số keep-alive/pipelined requests theo thuộc tính này |
| Giá trị hữu hạn lớn hơn | Cho phép tái sử dụng nhiều hơn trước khi đóng |

Đặt `-1` có thể giảm churn nếu clients dùng lại nhiều lần nhưng giữ allocation liên quan connection rất lâu. Không coi giá trị vô hạn mặc định là tối ưu; kiểm thử theo workload và memory.

### 5.5. Không đặt timeout vô hạn để chữa ngắt kết nối

Tomcat cho phép `keepAliveTimeout="-1"` biểu thị chờ vô hạn. Điều này có thể giữ socket không dùng rất lâu, tạo rủi ro exhaustion, làm rolling deployment/drain chậm và gây áp lực memory/FD.

**Khuyến nghị phương pháp:** bắt đầu từ timeout hữu hạn, đo reuse/idle ratio/connection churn và thay đổi từng bước. Chỉ dùng vô hạn trong mô hình đặc biệt có ràng buộc tài nguyên, ACL và chiến lược cleanup rõ ràng.

## 6. Ví dụ cấu hình HTTP/1.1 Connector có chủ đích

### 6.1. Mô hình triển khai

```text
Clients --HTTPS--> Reverse proxy 10.24.1.10
                           |
                           | HTTP/1.1 keep-alive :8080
                           v
                    Tomcat 10.24.0.15
                           |
                           v
                        orders.war
```

Giả định cổng Tomcat chỉ nhận traffic từ proxy đáng tin, không mở public; nếu backend đi qua mạng không được bảo vệ, cần dùng TLS/mTLS hoặc bảo vệ đường đi theo chính sách.

### 6.2. Fragment `server.xml`

```xml
<Connector
    address="10.24.0.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    keepAliveTimeout="25000"
    maxKeepAliveRequests="200"
    maxConnections="8192"
    maxThreads="200"
    minSpareThreads="10"
    acceptCount="100" />
```

Các số **mang tính minh họa**. Đặt `keepAliveTimeout=25000` không có nghĩa proxy phải dùng đúng 25 giây. Khi có upstream connection pool, nên cấu hình proxy đóng connection idle **sớm hơn** Tomcat để giảm khả năng proxy chọn một socket mà Tomcat vừa đóng; nhưng mọi idle connection pool vẫn phải xử lý socket stale bằng retry thích hợp.

### 6.3. Phải giữ nguyên phần cấu hình đang tồn tại

Đây không phải `server.xml` hoàn chỉnh. Khi áp dụng:

- Chọn đúng Connector nhận upstream traffic.
- Giữ các SSLHostConfig/UpgradeProtocol/Executor đang cần.
- Không sửa Connector khác chỉ vì copy snippet.
- Review bind address, firewall và thread pool hiện hữu.
- Thực hiện rollout staging và có khả năng rollback.

Một file có nhiều Connectors có thể có chính sách timeout khác nhau; đừng quy tất cả traffic vào một bộ thông số.

### 6.4. Khi dùng shared Executor

```xml
<Service name="Catalina">
    <Executor name="sharedExecutor"
              namePrefix="tomcat-exec-"
              maxThreads="300"
              minSpareThreads="30" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="sharedExecutor"
               connectionTimeout="20000"
               keepAliveTimeout="20000" />
</Service>
```

Đoạn này chỉ minh họa vị trí Executor và Connector trong `Service`; không phải cấu hình triển khai hoàn chỉnh.

Khi Connector tham chiếu Executor hợp lệ, các thuộc tính thread pool riêng của Connector (như `maxThreads`) **không còn quyết định số request threads**. Tomcat có thể báo chúng dưới dạng `-1` qua JMX để cho biết không được dùng. Phải đo/điều chỉnh Executor thực tế.

## 7. Ba giới hạn dễ nhầm: maxConnections, maxThreads, acceptCount

### 7.1. Mỗi giới hạn nằm ở một tầng

```mermaid
flowchart TD
    C[Clients mở TCP] --> OS[OS listen backlog / acceptCount]
    OS --> EP[Tomcat endpoint / maxConnections]
    EP --> P[Poller: active & idle connections]
    P --> EX[Executor threads / maxThreads]
    EX --> APP[Servlet/JSP/DB]
    P -->|Idle keep-alive| IDLE[Giữ socket, không dùng worker riêng]
```

Sơ đồ giản lược; trình tự chấp nhận/queue cụ thể phụ thuộc implementation, OS và cách Tomcat đạt connection limit.

### 7.2. `maxConnections`

`maxConnections` (default 8192) giới hạn số connections Tomcat chấp nhận và xử lý đồng thời theo HTTP Connector implementation. Khi đạt ngưỡng, Tomcat ngừng chấp nhận/xử lý thêm theo cơ chế được tài liệu hóa, trong khi OS có thể giữ những connection attempts trong listen backlog.

Nếu có 8.000 idle keep-alive sockets và giới hạn 8.192, sẽ còn rất ít headroom cho clients mới, bất kể số threads bận thấp. Số liệu minh họa; bản triển khai cần đo số socket thực tế và trạng thái endpoint.

Một lưu ý trong tài liệu: khi đạt giới hạn, Tomcat có thể chấp nhận thêm một connection rồi chặn xử lý nó cho tới khi count giảm. Không coi limit là một ranh giới 100% bằng đúng số sockets hiện tại trong mọi thời điểm.

### 7.3. `maxThreads`

Với Connector sử dụng internal platform-thread executor, `maxThreads=200` giới hạn request-processing threads. Một idle HTTP/1.1 keep-alive socket **thường không chiếm một thread** trong toàn bộ thời gian chờ.

Ngược lại, Servlet synchronous gọi downstream chậm có thể giữ thread lâu. Vì vậy:

```text
8,000 open connections
  80 requests đang thực sự xử lý
  7,920 connections đang chờ

=> Không có nghĩa 8,000 request-processing threads.
```

Nếu dùng Executor riêng, cần đọc các thuộc tính Executor thay vì dựa vào Connector `maxThreads`.

### 7.4. `acceptCount`

`acceptCount=100` là kích thước yêu cầu cho OS-provided listen queue khi connection limit đạt. OS có thể điều chỉnh hoặc bỏ qua kích thước yêu cầu; TCP backlog thực tế còn phụ thuộc `somaxconn`, SYN queue, kernel policy và môi trường container.

Không tăng `acceptCount` vô hạn để sửa một backend thiếu năng lực xử lý. Một backlog lớn có thể chỉ khiến clients chờ lâu hơn trước khi timeout, thay vì tăng throughput.

### 7.5. Minh họa các trạng thái bottleneck

| Hiện tượng | Connections | Threads busy | Khả năng |
|---|---|---|---|
| Gần maxConnections, threads rảnh | Rất cao, nhiều idle | Thấp | Idle sockets giữ slots quá nhiều |
| Connections vừa phải, threads bận gần max | Trung bình | Cao | Business thread/DB waits |
| New connects timeout/refused | Tăng nhanh | Có thể cao/thấp | Backlog/ACL/LB/connection cap |
| Latency tăng mà RPS không tăng | Thay đổi ít | Có thể cao | Downstream queue, lock, GC |
| Nhiều TLS handshakes/giây | Churn cao | Không nhất thiết cao | Keep-alive quá ngắn, LB churn, client behavior |

Cần dùng metrics đồng thời thay vì suy nguyên nhân từ một biểu đồ.

## 8. Ước lượng chi phí memory và file descriptor

### 8.1. Một connection được giữ ở nhiều nơi

Tại Tomcat và hệ điều hành:

```text
TCP connection
├── kernel socket state
├── receive/send buffers (OS, có thể tự điều chỉnh)
├── file descriptor / handle
├── Tomcat SocketWrapper / endpoint bookkeeping
├── poller registration / timers
├── TLS state/buffers (nếu TLS ở Tomcat)
└── HTTP protocol state, cached Processor tùy lifecycle
```

Không có con số “mỗi Tomcat keep-alive socket luôn tốn 16 KiB”. Giá trị phụ thuộc kernel TCP autotuning, TLS provider, traffic, Connector, direct buffers và thời điểm đo.

### 8.2. Mô hình tính budget minh họa

Giả sử ta **đo thực nghiệm** một workload và ước lượng thêm 32 KiB RAM trung bình cho mỗi idle connection trên một host (bao gồm phần chi phí liên quan mà phép đo phản ánh):

\[
20\,000 \times 32\,\text{KiB} = 640\,000\,\text{KiB} \approx 625\,\text{MiB}
\]

Đây là **ví dụ toán học**, không phải mức tiêu thụ thực của Tomcat 11. Khoản này có thể nằm ở JVM heap, direct memory, native allocations và kernel; `Runtime.totalMemory()` không thể quan sát đầy đủ tất cả.

Cần đo cả RSS của process, memory container, OS socket memory, heap/direct memory và số FDs.

### 8.3. Ràng buộc bởi OS và container

Một container có thể bị giới hạn bởi:

- File descriptors open-file limit (`ulimit -n`/service limits).
- Container memory/cgroup.
- Kernel socket memory, network namespace.
- Conntrack/NAT state nếu có.
- Limits từ LB/proxy phía trước.
- CPU và network bandwidth.
- JVM heap/direct memory/TLS allocations.

Nếu đặt `maxConnections=50000` nhưng process chỉ được mở khoảng 10.000 file descriptors, cấu hình không biến server thành hệ thống chịu được 50.000 sockets.

### 8.4. Kernel state sau khi đóng

TCP connection closure có thể để lại các trạng thái như `TIME_WAIT` trong kernel. Rất nhiều **new connections mỗi giây** có thể gây port pressure ở client/proxy, dù Tomcat đã đóng socket. Đặc biệt, reverse proxy dùng source port giới hạn để kết nối tới cùng backend IP:port có thể gặp giới hạn ephemeral ports/NAT.

Không tự điều chỉnh kernel sysctl giảm TIME_WAIT hoặc tái sử dụng ports thiếu kiểm chứng; ưu tiên sửa nguyên nhân connection churn trước.

### 8.5. Bộ đệm quá lớn cũng ảnh hưởng memory

Các tham số như `maxHttpRequestHeaderSize`, `maxHttpResponseHeaderSize` hoặc buffer sizes tạo khả năng giữ allocation lớn. Tomcat HTTP Connector docs nêu ví dụ nếu cho request header size tới 1 MiB và có 100 concurrent requests, phần header có thể tiêu thụ 100 MiB heap.

Đừng tăng giới hạn HTTP headers/body vô hạn để sửa lỗi 400 của client. Kiểm tra payload hợp lệ, cookie/header bloat, reverse proxy và kích thước thực.

## 9. TCP keepalive không thay thế HTTP timeout

### 9.1. TCP SO_KEEPALIVE probe hoạt động ở tầng mạng

Một OS có thể bắt đầu gửi TCP keepalive probe sau một khoảng idle dài rồi lặp lại để xem peer còn hoạt động. Mục tiêu chủ yếu là phát hiện half-open connections hoặc dead peers.

Điều này khác với yêu cầu sản phẩm “giữ HTTP connection chờ request mới tối đa 20 giây”. `keepAliveTimeout` của Tomcat có thể đóng connection sớm hơn nhiều trước khi OS TCP keepalive probe đầu tiên được gửi.

### 9.2. Bốn timer không giống nhau

| Timer | Phạm vi | Ý nghĩa |
|---|---|---|
| Tomcat HTTP `keepAliveTimeout` | Idle HTTP/1.1 connection | Chờ request kế tiếp |
| Tomcat `connectionTimeout` | Connection/request line và body theo cấu hình | Kiểm soát các khoảng đọc request cụ thể |
| OS TCP keepalive | TCP connection | Probe để phát hiện dead peer |
| Nginx `proxy_read_timeout` | Giữa hai lần đọc từ upstream response | Phát hiện upstream ngừng gửi dữ liệu |

Tương tự, TLS session lifetime/resumption và HTTP/2 stream/connection keepalive cũng có cơ chế riêng. Không đổi ngẫu nhiên một timeout vì tên có chữ “keepalive”.

### 9.3. Ví dụ lỗi do nhầm loại timeout

Một WebSocket thường bị đóng sau 60 giây im lặng khi đi qua Nginx. Người vận hành tăng Tomcat `keepAliveTimeout` từ 20 giây lên 5 phút nhưng không giải quyết được.

Vì sau HTTP Upgrade, WebSocket dùng tunnel lâu dài. Thủ phạm có thể là Nginx `proxy_read_timeout` hoặc timeout của CDN/LB, chứ không phải Tomcat HTTP idle keep-alive chờ request kế tiếp.

## 10. Nginx, HAProxy và load balancer cũng có keep-alive riêng

### 10.1. Hai hop là hai kết nối khác nhau

```text
Browser --- HTTPS persistent connection ---> Nginx
                                              |
                                              +--- HTTP/1.1 upstream keepalive ---> Tomcat
```

Nginx có thể duy trì connection pool phía **client-facing** và một pool riêng phía **upstream-facing**. Browser mở 2 connections không đồng nghĩa Nginx mở 2 connections tới Tomcat. Upstream reuse có thể làm số connections backend ít hơn số clients.

### 10.2. Ví dụ Nginx upstream keepalive

```nginx
upstream tomcat_backend {
    server 10.24.0.11:8080;
    server 10.24.0.12:8080;

    # Giới hạn cached IDLE connections trên mỗi worker, không phải total opens.
    keepalive 32;
    keepalive_timeout 15s;
    keepalive_requests 1000;
}

server {
    listen 443 ssl;
    server_name orders.example.test;

    # TLS certificate và policy được định nghĩa tại config thực.
    location / {
        proxy_pass http://tomcat_backend;

        # Hữu ích để tương thích Nginx nhiều phiên bản.
        proxy_http_version 1.1;

        # Không phát header Connection: close tới upstream.
        proxy_set_header Connection "";

        proxy_set_header Host orders.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host orders.example.test;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

Chỉ là fragment; còn cần SSL/certificate, default server/Host allowlist, mạng backend, error handling và logging. Với proxy đứng sau CDN, `$remote_addr` có thể là IP CDN; phải có proxy-trust config phù hợp nếu cần IP client thật.

### 10.3. Thận trọng với thay đổi mặc định theo phiên bản Nginx

Tài liệu Nginx hiện tại cho biết từ **1.29.7**, upstream keepalive caching có default `32` idle connections per worker, còn phiên bản cũ cần bật thủ công. `proxy_http_version` cũng có default HTTP/1.1 từ nhánh mới đó; nhiều cấu hình cũ phải bật `proxy_http_version 1.1` tường minh.

**Không giả định** Nginx phiên bản nào cũng có upstream keepalive on/off giống nhau. Đọc tài liệu đúng version và so với cấu hình hiệu lực.

### 10.4. `upstream keepalive 32` không giới hạn tổng 32 connections

Theo Nginx docs, `keepalive 32` giới hạn số **idle cached upstream connections trên mỗi worker**. Nó không phải tổng số active + idle connections mà worker có thể mở tới backend.

Ví dụ nếu 16 Nginx worker processes cùng cache 32 idle connections, khả năng số idle upstream sockets cao hơn nhiều so với 32. Và khi có traffic đồng thời, connections active chưa chắc nằm trong quota idle cache này.

### 10.5. Điều chỉnh thời gian theo từng phía

Ví dụ cấu hình có chủ ý:

```text
Nginx upstream keepalive_timeout: 15 s
Tomcat HTTP keepAliveTimeout:     25 s
Nginx proxy_read_timeout:        60 s (giữa các lần đọc upstream)
Client-facing keepalive:         theo policy frontend riêng
```

Chọn upstream idle cache timeout **ngắn hơn** Tomcat có thể giảm tình huống Nginx lấy connection từ cache vừa bị backend đóng. Nhưng timeout còn chịu race network và backend restart; HTTP client/proxy phải xử lý stale connections và retry **chỉ khi an toàn theo HTTP/idempotency**.

Không lấy các số trên làm tuning chung cho HTTP streaming/WebSocket. Đối với chúng, phải thiết kế timeout/hành vi riêng.

## 11. HTTP/2: một kết nối, nhiều streams

### 11.1. Điểm khác biệt cơ bản

HTTP/1.1 thường xử lý request/response theo sequence trên một connection; HTTP/2 hỗ trợ **multiplexing nhiều streams** đồng thời trên một TCP connection. Vì thế:

```text
HTTP/1.1:
Connection #1 -> Request A -> Response A -> Request B
Connection #2 -> Request C -> Response C

HTTP/2:
One TCP/TLS connection
  +-> Stream 1: Request A / Response A
  +-> Stream 3: Request B / Response B
  +-> Stream 5: Request C / Response C
```

Một connection có thể mang nhiều requests đồng thời, nhưng từng stream vẫn cần processing capacity.

### 11.2. Tomcat HTTP/2 UpgradeProtocol có timeout riêng

Tomcat 11 HTTP/2 được cấu hình như một `UpgradeProtocol` bên trong HTTP/1.1 Connector. Các thuộc tính quan trọng:

| HTTP/2 attribute | Mặc định tài liệu Tomcat 11 | Ý nghĩa |
|---|---:|---|
| `keepAliveTimeout` | `20000` ms | Chờ HTTP/2 frames khi không có active stream trước khi đóng connection |
| `maxConcurrentStreams` | `100` | Giới hạn số active streams mỗi connection |
| `maxConcurrentStreamExecution` | `20` | Số streams mỗi connection có thể lấy execution threads đồng thời |
| `initialWindowSize` | `65535` | Flow-control window khởi đầu |

**Không lấy `keepAliveTimeout` của HTTP/1.1 Connector làm mặc định của HTTP/2.** Hai thuộc tính cùng tên nhưng khác implementation và scope.

### 11.3. Ví dụ cấu hình HTTP/2

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <!-- SSLHostConfig / Certificate cấu hình theo TLS How-To. -->
    <UpgradeProtocol className="org.apache.coyote.http2.Http2Protocol"
                     keepAliveTimeout="20000"
                     maxConcurrentStreams="100"
                     maxConcurrentStreamExecution="20" />
</Connector>
```

Đây là fragment mô tả vị trí, **không** phải HTTPS Connector chạy được vì chưa có SSLHostConfig/Certificate hợp lệ. HTTP/2 ở edge không đồng nghĩa proxy cũng phải nói HTTP/2 với Tomcat; nhiều triển khai dùng HTTP/2 client-facing, HTTP/1.1 upstream.

### 11.4. Connection count khác stream count

Giả sử một HTTP/2 connection có 80 active streams. Nếu chỉ nhìn connection count bằng 1 rồi kết luận tải nhỏ là sai.

Cần theo dõi request throughput, active streams, executor saturation và bộ đệm/flow control, ngoài số connections.

### 11.5. HTTP/2 còn có giới hạn CPU/memory và fairness

Multiplexing giảm connection overhead nhưng có thể tạo pressure từ:

- Nhiều streams active cùng lúc.
- Flow control và buffer khi client đọc chậm.
- Header decompression/HPACK processing.
- Large headers hoặc quá nhiều control frames.
- CPU do TLS.
- Stream prioritization/queueing.

Không tăng `maxConcurrentStreams` vô hạn nếu max threads, memory hoặc downstream không đáp ứng. Một client đơn lẻ có thể tạo nhiều parallel work trên cùng socket.

## 12. WebSocket: khác HTTP keep-alive sau Upgrade

### 12.1. Khi nhận 101 Switching Protocols

Một WebSocket ban đầu dùng HTTP/1.1 Upgrade, rồi chuyển sang truyền WebSocket frames:

```http
GET /chat/ws HTTP/1.1
Host: chat.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
```

Khi handshake thành công:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

Đây là **upgraded connection**, không phải idle HTTP connection chờ request mới. Dùng HTTP `maxKeepAliveRequests` để “giới hạn số WebSocket messages” là sai.

### 12.2. Timeout WebSocket phù hợp

Tomcat WebSocket How-To mô tả:

- `jakarta.websocket.Session.setMaxIdleTimeout(long)`.
- `org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS`.
- `org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS`.
- `BLOCKING_SEND_TIMEOUT` và thời gian chờ close response.

Những thông số này phục vụ liveness/message I/O của WebSocket, không cùng nghĩa với Connector HTTP keepalive.

### 12.3. Chi phí tài nguyên của WebSocket

Mỗi active WebSocket connection có thể giữ:

- TCP/TLS/socket state.
- WebSocket Session + endpoint/user properties.
- Buffers, send queues và event subscriptions.
- Heartbeat/timers.
- Connection tại proxy/LB và broker-side state liên quan.

NIO giúp giữ nhiều sockets mà không cần một thread bị chặn trên mỗi idle connection, nhưng message callbacks, send queues và business tasks vẫn tiêu thụ CPU/thread/memory.

### 12.4. Khi backend chết

Load balancer không thể chuyển một WebSocket connection đang mở sang node khác. Client cần reconnect và khôi phục subscriptions/state, có backoff/jitter tránh reconnect storm.

Không suy luận HTTP sticky session sẽ tự “copy” live socket sang Tomcat khác. Keepalive tối ưu cho HTTP requests không thay thế thiết kế connection draining cho WebSocket.

## 13. SSE, streaming và Servlet async

### 13.1. Server-Sent Events giữ response đang mở

SSE thường dùng `Content-Type: text/event-stream`; server đẩy từng event trong cùng HTTP response. Nó không phải một chuỗi các HTTP requests trên idle keep-alive connection.

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

event: price
data: {"value": 42}

: heartbeat

```

Một dòng comment có thể được dùng làm heartbeat ứng dụng; khi proxy buffering bật, dữ liệu có thể không được flush đúng lúc, làm client/proxy coi stream là im lặng.

### 13.2. Servlet async giúp giải phóng request thread khi đang chờ

Ví dụ ý tưởng:

```java
AsyncContext async = request.startAsync();
async.setTimeout(60_000L);
// Logic phải complete() khi kết thúc; tạo task bằng managed executor
// và xử lý error/timeout/cleanup phù hợp.
```

Đoạn này chỉ minh họa API, không phải servlet hoàn chỉnh. Servlet async có thể giải phóng thread trong lúc request suspended, nhưng vẫn giữ response, connection, timeout state và đối tượng application. Nếu xử lý sai, có thể leak async contexts.

### 13.3. Không dùng `keepAliveTimeout` để điều khiển SSE lifetime

Một SSE response kéo dài 20 phút không có nghĩa Tomcat giữ idle HTTP keep-alive 20 phút. Request vẫn đang hoạt động. Những timeout liên quan:

- Servlet async timeout và application policy.
- Proxy read/send inactivity timeout.
- Client reconnection handling.
- Load balancer idle policy.
- Heartbeat/flush behavior.

### 13.4. Streaming response có thể gây head-of-line ở HTTP/1.1

Nếu một HTTP/1.1 connection đang truyền response lớn hoặc SSE stream liên tục, một request khác không nhất thiết được xử lý xen vào cùng connection như HTTP/2 streams. Client có thể mở connection khác.

SSE thường thích hợp với HTTP/2 khi browser/proxy hỗ trợ, nhưng vẫn phải giới hạn active streams và buffers. Không dùng cùng latency SLO cho một REST GET 50 ms và một stream chạy nhiều giờ.

## 14. Timeout khác nhau trên toàn tuyến có thể gây lỗi khó chẩn đoán

### 14.1. Một đường đi có nhiều chặng

```text
Browser
  -> CDN: client connection idle
  -> Load balancer: downstream/upstream idle
  -> Nginx: keepalive_timeout và upstream keepalive_timeout
  -> Tomcat HTTP: keepAliveTimeout
  -> Tomcat app: asyncTimeout / WebSocket session timeout
  -> JDBC/HTTP client: pool idle/connection/request timeout
```

Không có “một nút keep-alive” điều khiển tất cả những chặng này.

### 14.2. Mismatch thường gặp

| Triệu chứng | Khả năng |
|---|---|
| Nginx nhận reset khi reuse upstream socket | Tomcat đóng idle trước khi Nginx lấy từ cache |
| Browser GET lâu lâu thất bại sau idle | Edge/client reuse stale connection hoặc network NAT state mất |
| WebSocket rớt sau khoảng thời gian cố định | Proxy read timeout/CDN idle/WebSocket session timeout |
| SSE không có event trong một thời gian rồi đứt | Buffering/heartbeat/proxy inactivity |
| Một lần POST được xử lý nhưng client retry | Mất response lúc đóng connection hoặc timeout |
| Rất nhiều TIME_WAIT trên proxy | Connection churn lớn, idle reuse thấp |

Không chọn tăng tất cả timeouts lên 5 phút; cần tìm **hop phát sinh disconnect**.

### 14.3. Rủi ro stale pooled connection

Giả sử:

```text
Tomcat keepAliveTimeout:        10s
Nginx upstream idle cache TTL:  30s
```

Nếu Nginx chọn lại một socket mà backend đã đóng, lần sử dụng kế tiếp có thể gặp connection reset. Một HTTP client/proxy có thể tự retry **một số loại request an toàn**, nhưng retry POST tạo giao dịch phải có idempotency policy và không tự mặc định an toàn.

Đặt upstream cache TTL thấp hơn server idle timeout làm giảm rủi ro, nhưng network races/rolling restart vẫn cần được xử lý.

### 14.4. Đừng đồng nhất proxy_read_timeout với keepalive_timeout

Trong Nginx:

- `keepalive_timeout`: thời gian giữ một HTTP connection idle trong scope directive.
- `proxy_read_timeout`: khoảng chờ **giữa các lần đọc response từ upstream**, không phải tổng thời gian response.
- `proxy_send_timeout`: khoảng chờ giữa các lần ghi request tới upstream.
- `upstream keepalive_timeout`: khoảng giữ **idle cached upstream** connections.

Nếu backend đang tạo JSON chậm 90 giây mà không gửi response bytes, `proxy_read_timeout` có thể gây 504 dù upstream keepalive cache timeout đủ dài.

## 15. Tối ưu dưới tải: throughput, concurrency và Little's Law

### 15.1. Đo request throughput và latency trước

Ba metric tối thiểu:

- **RPS:** số HTTP requests hoàn thành hoặc đến trong một giây theo cùng population.
- **Request latency:** p50/p95/p99 và duration trung bình theo route.
- **Error rate:** 5xx/timeouts tại public edge và backend.

Khi connection reuse thấp, có thể thấy new connections/s và TLS handshakes/s cao dù RPS ổn định. Ngược lại, khi idle socket count cao, `maxConnections` có thể nghẽn ngay khi threads còn rảnh.

### 15.2. Ước lượng concurrency bằng Little's Law

Trong trạng thái ổn định, với cùng phạm vi đo:

\[
L \approx \lambda W
\]

- `L`: số requests đang ở trong hệ thống trung bình.
- `λ`: completed throughput (requests/second).
- `W`: mean response time (seconds).

Ví dụ:

```text
RPS = 400
Mean request time = 0.10 s
In-flight requests trung bình ≈ 400 * 0.10 = 40
```

Nếu có 5.000 HTTP keep-alive sockets nhưng chỉ 40 request in-flight, không cần 5.000 worker threads. Tuy nhiên vẫn cần đủ connections/FD/memory cho những socket đó.

### 15.3. Little's Law không thay mô hình idle connections

Little's Law có thể áp vào từng hệ thống con nếu định nghĩa đúng. Nếu lấy `W=0.10s` của request processing và dùng để tính 5.000 idle connections, kết quả sai vì lifetime idle khác request response time.

Muốn ước lượng idle connections, phải có arrival/reuse pattern, connection lifetime/timeout và đo socket states. Request RPS không đủ để suy ra connection count khi clients giữ socket qua nhiều request.

### 15.4. Capacity model có yếu tố traffic burst

Ví dụ một instance:

```text
MaxConnections (configured):      8192
Established/active TCP sockets:   7000
Busy request threads:             110 / 200
Idle keep-alive sockets:          6500 (ước lượng đo)
New connections per second:        300
HTTP RPS:                         900
```

Hệ thống chưa chạm `maxThreads`, nhưng khoảng trống ở connection limit không lớn. Nếu traffic burst tạo nhiều connections mới, có thể gặp backlog/connection failures trước khi worker threads đầy.

**Kết luận hợp lý:** tìm tại sao idle connections quá nhiều, xem proxy pooling và lifecycle, rồi cân nhắc timeout/connection budget. Không mặc nhiên tăng maxThreads để giải quyết.

### 15.5. Khi số node tăng, connection budget cũng tăng

Một reverse proxy có N workers, mỗi worker giữ tối đa M cached idle upstream connections **mỗi upstream group theo cơ chế config**, có thể tạo số socket idle đáng kể trên nhiều Tomcat nodes. Đồng thời client-facing connections và active upstream connections có phân phối khác.

Cần xem số sockets ở **mỗi Tomcat instance**, không nhân máy móc cấu hình proxy rồi coi đó là con số chính xác vì worker load balancing, connection reuse và topology thực tế tác động.

## 16. An toàn: slow clients, request smuggling và resource exhaustion

### 16.1. Idle keep-alive bình thường khác Slowloris

Một idle keep-alive connection đã **hoàn tất request trước** và đang đợi request mới. Một slow client attack có thể cố mở connections rồi gửi request headers từng byte, hoặc gửi request body rất chậm, nhằm chiếm connection slots/processing resources.

Cơ chế phòng vệ khác nhau:

- `keepAliveTimeout` giới hạn chờ request kế tiếp.
- `connectionTimeout` giới hạn một số giai đoạn đọc request line/body theo cấu hình.
- HTTP header count/size limits kiểm soát tài nguyên parse.
- Reverse proxy/WAF/rate limits có thể chặn slow/abusive clients sớm.
- Network ACL giảm rủi ro truy cập trực tiếp backend.
- OS backlog/FD/memory limits là hàng rào cuối.

Không giả định `keepAliveTimeout=5s` sẽ chặn mọi slow-header/slow-body attack.

### 16.2. Đọc request body và keep-alive reuse

Theo RFC 9112, muốn giữ connection persistent, thông điệp HTTP phải có framing rõ ràng. Server cần đọc hoặc xử lý đủ request body, hoặc đóng connection, nếu không những byte chưa đọc có thể bị hiểu sai thành request kế tiếp.

Tomcat có `maxSwallowSize` để giới hạn lượng request body được nuốt khi request upload bị hủy/trả lỗi trong một số trường hợp. Không set `maxSwallowSize=-1` vô điều kiện vì nó có thể tạo áp lực đọc body lớn.

### 16.3. Bảo vệ parsing và header limits

Các thuộc tính như `maxHttpRequestHeaderSize`, `maxHeaderCount`, `maxParameterCount`, `maxPostSize`, `maxSwallowSize` bảo vệ những bề mặt khác nhau.

Tăng hàng loạt các giới hạn vì client “thỉnh thoảng gửi cookie quá lớn” có thể làm memory footprint tệ hơn. Đánh giá payload hợp lệ, loại cookie thừa và giới hạn tại edge trước.

### 16.4. Timeout không thay rate limiting

Một client có thể mở/đóng connections nhanh và gửi requests hợp lệ nhưng với rate gây quá tải. Timeout chỉ giới hạn thời gian chờ, không kiểm soát RPS theo client hoặc service.

Cần phối hợp:

- Connection rate limit tại edge.
- HTTP request rate limit theo principal/tenant.
- Quota per user/API key.
- WAF/bot protection.
- Backpressure/queue limits.
- Circuit breaker cho downstream.
- Observability để phát hiện abuse và traffic hợp lệ tăng.

### 16.5. HTTP request smuggling là vấn đề framing/trust khác

Khi proxy và Tomcat diễn giải khác nhau `Content-Length`, `Transfer-Encoding` hoặc request boundaries, có nguy cơ request desynchronization. Đây không phải lỗi chỉ sửa bằng tăng/giảm keep-alive timeout.

Duy trì Tomcat/proxy được vá, cấu hình HTTP parsing nhất quán, giảm trường hợp traffic trực tiếp bypass proxy, và áp kiểm thử giao thức có kiểm soát. Không tắt parser validation để giữ connection thêm lâu.

## 17. Chu kỳ sống dài hơn của ứng dụng và shutdown/redeploy

### 17.1. Keep-alive idle khi drain

Khi muốn gỡ một Tomcat node khỏi load balancer:

1. Đánh dấu node draining/không ready để không nhận **new traffic**.
2. Proxy ngừng chọn node cho upstream requests mới.
3. Những requests đang xử lý được phép hoàn thành trong deadline.
4. Idle pooled connections tới node được đóng/không tái dùng.
5. Sau deadline, stop Connector/Tomcat theo quy trình.
6. Client/proxy reconnect sang node khỏe và retry an toàn khi thích hợp.

Một idle HTTP keep-alive socket không phải business session; có thể đóng khi cần mà không phải migrate state. Nhưng nếu request mới đang đến đúng lúc socket đóng, client/proxy cần xử lý stale connection.

### 17.2. WebSocket và SSE cần drain riêng

Nếu node có hàng nghìn WebSocket connections hoặc SSE streams sống hàng giờ, chỉ gỡ node khỏi LB không khiến chúng tự chuyển đi. Ứng dụng cần deadline, close/reconnect protocol và khôi phục subscriptions/events.

Đừng đợi mọi socket tự hết hạn vô hạn khi deploy security patch quan trọng.

### 17.3. HTTP/2 có cơ chế GOAWAY

HTTP/2 hỗ trợ frame `GOAWAY` để thông báo ngừng nhận streams mới trên connection, cho phép client mở kết nối mới. Tomcat HTTP/2 có `drainTimeout` liên quan đến quy trình gửi GOAWAY khi graceful close.

Không coi HTTP/2 GOAWAY giống `Connection: close` HTTP/1.1; chúng thuộc giao thức khác và client xử lý khác.

### 17.4. Không retry POST vô điều kiện sau connection reset

Một client có thể gặp reset khi server đã commit transaction nhưng response chưa tới client. Nếu tự retry non-idempotent operation, có thể tạo giao dịch trùng.

Dùng idempotency keys, transaction-state lookup và retry policy theo HTTP semantics. Keep-alive tối ưu không tự giải quyết duplicate business operations.

## 18. Quan sát connection reuse và resource cost bằng metrics

### 18.1. Metrics cần thu thập

| Nhóm | Metric gợi ý | Lưu ý |
|---|---|---|
| HTTP requests | Request/s, p95/p99, 4xx/5xx, bytes/s | Phân theo route/Connector |
| Connections | Active/established, new connections/s, idle connections | Kiểm tra nguồn đo và semantics |
| Threads | Current threads, busy threads, executor queue | Shared Executor khác Connector pool |
| Tomcat limits | Config maxConnections/maxThreads, rejected/new connection failures | Không có counter rejection giống nhau ở mọi exporter |
| OS networking | FDs, ESTABLISHED, TIME_WAIT, SYN backlog, conntrack | Đếm theo đúng namespace/port |
| TLS | New vs resumed handshakes, handshake time/failures | Collector/proxy phụ thuộc implementation |
| Reverse proxy | Upstream active/idle/reuse, 502/504, upstream connect time | Phân biệt traffic edge/backend |
| JVM | Heap, direct memory, RSS, GC pauses, CPU | Idle socket cost không chỉ heap |
| Streaming | Open SSE/WebSocket, lifetime, disconnect reasons | Không cộng với idle HTTP requests |
| Dependencies | JDBC pool wait, outbound HTTP pool, timeout | Backpressure ngoài Tomcat |

Tên metrics ở đây mang tính **gợi ý**, không khẳng định Tomcat 11 mặc định expose toàn bộ ở JMX/Prometheus.

### 18.2. JMX trên Tomcat

Một số MBeans thường quan tâm:

```text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
```

Tên ObjectName có thể khác theo address, port, protocol hoặc version. Quan sát:

- `currentThreadCount`, `currentThreadsBusy` (nếu dùng thread pool tương ứng).
- `connectionCount` hoặc connection-related attributes được endpoint expose.
- `requestCount`, `errorCount` và `processingTime` của GlobalRequestProcessor.
- Executor metrics nếu có shared Executor.

Không coi `requestCount` là số TCP connections hay số keep-alive reuses; đó là request count theo Connector semantics.

### 18.3. Linux kiểm tra sockets và FDs

Trên host/staging có quyền:

```bash
# Xem số TCP ESTABLISHED thuộc port backend 8080:
ss -tan state established '( sport = :8080 )'

# Xem socket states tổng quan (rất nhiều process có thể chia sẻ host):
ss -s

# Thống kê file descriptors của Tomcat process, chỉ nếu được phép:
ls /proc/<TOMCAT_PID>/fd | wc -l
```

Ký hiệu `<TOMCAT_PID>` cần thay bằng PID thật. Lệnh đầu chỉ là một hướng lọc OS-level, không cho biết socket nào là keep-alive idle; cần ghép với metric application/endpoint hoặc kết quả profiler/inspection được cho phép. Không chạy command dump trạng thái chi tiết toàn host ra ticket chứa IP/port nhạy cảm nếu chưa sanitize.

### 18.4. JVM thread dump không hiển thị mỗi idle socket như một blocked thread

Đối với NIO, nhiều idle sockets có thể được poller theo dõi, nên thread dump không có một Java thread chờ riêng cho mỗi socket.

Nếu thấy hàng trăm threads ở trạng thái WAITING trên database/lock, đó là vấn đề request processing; nếu thấy ít threads busy nhưng nhiều sockets, cần điều tra connection budget và timeout. Thread dump chỉ là một nguồn bổ sung, không thay network metrics.

### 18.5. JMX remote phải được bảo vệ

Nếu dùng JMX remote để thu metrics, không mở port quản trị ra Internet. Cấu hình authentication, TLS, firewall/bastion và quyền read-only thích hợp. Có thể dùng local agent/exporter thay vì remote JMX công khai.

## 19. Kiểm thử HTTP connection reuse bằng curl

### 19.1. Kiểm chứng reuse trong cùng một tiến trình client

`curl` thường có connection cache trong một lần invocation. Ví dụ:

```bash
# Trong một tiến trình curl, yêu cầu hai URLs cùng origin qua HTTP/1.1.
# Dùng -v để quan sát việc chọn/reuse connection.
curl --http1.1 --verbose \
  --output /dev/null \
  'https://staging.example.test/api/health' \
  --output /dev/null \
  'https://staging.example.test/api/health'
```

Trong verbose output, tìm thông báo tương tự “Re-using existing connection”/“Reuse” hoặc connection ID, tùy phiên bản curl. Nếu kết nối tới public edge, kết quả chỉ chứng minh **client ↔ edge** reuse, không tự chứng minh **edge ↔ Tomcat** reuse.

### 19.2. So với Connection: close

```bash
curl --http1.1 --verbose \
  --header 'Connection: close' \
  --output /dev/null \
  'https://staging.example.test/api/health' \
  --output /dev/null \
  'https://staging.example.test/api/health'
```

Với HTTP/1.1, header `Connection: close` yêu cầu đóng connection sau response. Một HTTP client có thể mở connection mới cho transfer kế tiếp. Không dùng `curl --no-keepalive` để test HTTP persistence vì nó nói về TCP probes.

### 19.3. Đo connection setup time

```bash
curl --http1.1 --silent --show-error \
  --output /dev/null \
  --write-out 'connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://staging.example.test/api/health'
```

Các giá trị `curl` thường tính từ đầu transfer đến mốc sự kiện (không nhất thiết là từng giai đoạn độc lập); chẳng hạn `time_appconnect` là thời điểm TLS handshake hoàn tất từ đầu transfer. Muốn lấy riêng chi phí TLS, có thể tính chênh lệch mốc phù hợp và chú ý connection reuse.

### 19.4. Không kết luận từ một request

Một request đơn lẻ có thể lệch vì DNS cache, TLS session resumption, CDN, route selection, JVM warm-up hoặc sự kiện GC. Nên:

- Warm up ứng dụng.
- Chạy nhiều vòng được kiểm soát.
- Giữ payload, concurrency và traffic mix tương đương.
- So histogram p50/p95/p99 và new connections/s.
- Đo cả endpoint backend và public edge nếu được phép.
- Xem resource cost trước khi quyết định.

## 20. Benchmark keep-alive theo hai kịch bản đối lập

### 20.1. Kịch bản A: traffic liên tục, request nhỏ

Giả định:

```text
RPS:                   2,000
Mean payload:          1 KiB
Client request gap:    < 1 second
RTT:                   đáng kể
TLS endpoint:          Nginx
Backend:               Tomcat HTTP/1.1
```

Trong kịch bản này, upstream keepalive thường có ích vì reuse rate cao. Mục tiêu là giảm new upstream connections/s và connect time mà không giữ quá nhiều idle connections. Tập trung đo CPU proxy/Tomcat, throughput, p95, 5xx, FD và connection churn.

### 20.2. Kịch bản B: rất nhiều client ít hoạt động

Giả định:

```text
50,000 clients truy cập một lần rồi nghỉ vài phút
Tomcat backend maxConnections=8192
Proxy có khả năng pool nhiều connections
```

Nếu giữ một socket backend cho mỗi client trong vài phút, Tomcat có thể nhanh chóng chạm connection limit. Nhưng proxy pooling có thể **không** giữ socket backend theo quan hệ một-một với client, nên phải đo số backend sockets thực tế trước khi kết luận.

Với kịch bản ít reuse, timeout ngắn hơn và giới hạn idle pool hợp lý có thể giảm footprint. Nhưng nếu quá ngắn, new connection churn/TLS overhead tăng. Cần tìm điểm cân bằng bằng benchmark.

### 20.3. Thiết kế ma trận kiểm thử

| Thử nghiệm | Biến thay đổi | Metrics cần quan sát |
|---|---|---|
| Baseline | Config hiện tại | RPS, p95/p99, 5xx, new conns/s |
| Keepalive ngắn | 5–10 s giả định | Socket idle, churn, CPU |
| Keepalive vừa | 15–30 s giả định | Reuse, FD, latency |
| Keepalive dài | 60–120 s giả định | RAM, maxConnections pressure |
| MaxKeepAliveRequests thấp/cao | 1/100/500 theo lab | New connections/s và throughput |
| Burst | Tăng arrival rate có giới hạn | Backlog/rejected/latency |
| Mixed clients | API, browsers, mobile pauses | Idle distribution và stale reuse |
| Node drain | Dừng nhận new requests, stop node | Reset/502/retry outcome |

Các khoảng trên là **tham số benchmark**, không phải recommendation chung. Chạy ở staging có quy mô đủ đại diện và không làm gián đoạn người dùng thật.

### 20.4. Một thay đổi mỗi vòng

Không đồng thời thay `keepAliveTimeout`, `maxConnections`, TLS mode, maxThreads và DB pool rồi cố quy kết kết quả cho keep-alive. Thay một nhóm biến có kiểm soát, so baseline và lưu config/release để rollback.

## 21. Phân tích một sự cố: nhiều socket idle, request mới timeout

### 21.1. Triệu chứng

Dịch vụ `orders` qua LB có:

```text
RPS bình thường:                    350
Tomcat currentThreadsBusy:          35 / 200
TCP ESTABLISHED tới Tomcat:       ~8100
Tomcat maxConnections:             8192
Proxy new upstream connections/s:    cao
Client error:                     spikes 502/connection timeout
```

Điểm bất thường: threads không bị nghẽn, nhưng connections gần trần.

### 21.2. Các giả thuyết

1. Proxy cache giữ nhiều idle upstream sockets không dùng.
2. Tomcat `keepAliveTimeout` quá dài so với reuse pattern.
3. Có HTTP clients mở connection rồi không reuse.
4. Có các long-running streaming/WebSocket sessions bị tính trong số sockets.
5. Một node bị rút khỏi LB nhưng sockets cũ chưa đóng.
6. FD/resource state bị rò rỉ trong proxy/app hoặc có clients bất thường.

### 21.3. Quy trình chẩn đoán

**Bước 1:** xác nhận số liệu per-node, không cộng nhầm sockets từ nhiều process.

**Bước 2:** xác định TCP peers: Nginx/LB hay clients trực tiếp? Nếu có clients trực tiếp ngoài chính sách, khắc phục trust boundary.

**Bước 3:** xác định tỷ lệ idle vs active/streaming, tuổi connection và reuse. `ss -tan` chỉ thấy TCP state, không tự cho idle HTTP state.

**Bước 4:** xem Nginx workers và upstream idle cache settings, phiên bản Nginx.

**Bước 5:** đối chiếu `keepAliveTimeout` của Tomcat và `keepalive_timeout` của proxy, cùng maxKeepAliveRequests.

**Bước 6:** xem FD, native memory, RSS, conntrack, TIME_WAIT, reset.

**Bước 7:** thử điều chỉnh idle pool/timeout **trên staging hoặc canary**.

**Bước 8:** xác minh p95/5xx/new connections/s sau thay đổi, không chỉ thấy open sockets giảm.

### 21.4. Không tăng maxThreads trong trường hợp này

Vì thread busy thấp và số sockets gần maxConnections, tăng `maxThreads` có thể không giúp. Tăng `maxConnections` chỉ có ý nghĩa nếu OS FD, memory và khả năng phục vụ đủ headroom; vẫn cần sửa cách connections tích tụ.

## 22. Phân tích sự cố ngược lại: keep-alive quá ngắn

### 22.1. Triệu chứng

Một cấu hình đặt:

```text
Tomcat keepAliveTimeout=1000 ms
Nginx upstream keepalive_timeout=30s
Client HTTP RPS ổn định
TLS handshakes hoặc TCP connects/s tăng mạnh
Nginx upstream prematurely closed/reset errors
```

Tomcat đóng idle socket sau 1 giây; proxy có thể thử tái sử dụng một socket đã bị đóng khi ứng dụng gửi request tiếp theo sau 2 giây.

### 22.2. Cần phân biệt nguyên nhân

- Có phải stale connection race thật hay backend reset vì deploy/kill?
- Proxy có tự retry safe request và che lỗi không?
- TLS terminate ở đâu? Nếu TLS dừng ở Nginx, TCP connect backend tăng nhưng **không nhất thiết** TLS handshake backend tăng.
- Có deploy mới, DNS/route thay đổi hoặc worker recycle cùng thời điểm không?
- HTTP/2 ở client nhưng HTTP/1.1 ở upstream có tái sử dụng riêng không?

### 22.3. Hướng xử lý

1. Đọc effective timeout ở từng hop.
2. Cho proxy idle TTL ngắn hơn Tomcat một khoảng có ý nghĩa.
3. Không đặt Tomcat idle timeout quá ngắn so với request gap thật.
4. Giữ bounded maxKeepAliveRequests và đủ resource budget.
5. Load test khi backend đóng sockets và khi stop/restart.
6. Chỉ retry requests đáp ứng idempotency policy.
7. Theo dõi new connections/s, p95/5xx và CPU của proxy/Tomcat.

### 22.4. Vì sao không dùng -1?

Đổi từ 1 giây sang vô hạn có thể che connection resets nhưng sẽ tích lũy idle sockets. Một khoảng hữu hạn được benchmark thường cân bằng tốt hơn.

## 23. Runbook khi connection pressure hoặc timeout tăng

### 23.1. Tình huống: RPS không đổi, connections tăng

1. Kiểm tra active vs idle sockets, protocol HTTP/1.1 vs HTTP/2/WebSocket.
2. So connection age/idle duration; có application streaming không.
3. Kiểm tra proxy keepalive pools và worker count.
4. Xem Tomcat `keepAliveTimeout`/`maxKeepAliveRequests`.
5. Xem OS FD, RSS, GC, direct memory, network states.
6. Xác nhận không có origin bypass hoặc client abuse.
7. Canary giảm idle TTL/pool quota hoặc giới hạn connection budget.
8. Đo lại new connections/s, latency, 502/504.

### 23.2. Tình huống: 502/504 tăng sau thay timeout

1. Phân biệt 502 do reset/refused với 504 do upstream response timeout.
2. So `proxy_read_timeout` với upstream operation duration.
3. Kiểm tra mismatch Tomcat/proxy idle TTL.
4. Kiểm tra TCP/TLS handshakes mới và stale retries.
5. Xem log Connector và proxy upstream error messages.
6. Rollback nếu thay đổi gây regression.
7. Kiểm tra PUT/POST retries có tạo duplicate operation không.

### 23.3. Tình huống: CPU TLS tăng

1. Xác định TLS terminate ở edge hay Tomcat.
2. Xem new connections/s, TLS handshakes/s, session resumption.
3. Kiểm tra có bị tắt HTTP keepalive bởi client/proxy config không.
4. Xem TLS cert/cipher/protocol changes và CPU cost.
5. Đo network RTT/latency và traffic mix.
6. Điều chỉnh reuse chính xác hop gây churn, không mặc nhiên tăng maxThreads.

### 23.4. Tình huống: node không drain xong

1. Xác định số idle HTTP sockets, active requests, WebSocket/SSE sessions.
2. Kiểm tra LB đã ngừng gửi connections/requests mới chưa.
3. Xác nhận connection pool của proxy đã được thu hồi hoặc stopped routing.
4. Cho requests đang xử lý hoàn tất trong deadline.
5. Với WS/SSE, dùng application reconnect/close protocol.
6. Đóng sau graceful deadline và theo dõi client retry/error.
7. Kiểm tra release mới không tạo reconnect storm.

### 23.5. Tình huống: threads bận nhưng connections không cao

1. Kiểm tra request latency và downstream spans.
2. Xem JDBC pool acquisition waits, slow SQL, HTTP client timeouts.
3. Đo busy threads/Executor queue trên đúng pool.
4. Phân biệt blocking Servlet vs async request.
5. Không tăng maxConnections như cách xử lý đầu tiên.
6. Thêm backpressure, timeout nghiệp vụ, tối ưu DB hoặc tăng capacity khi đo thấy cần.

## 24. Những sai lầm phổ biến

| Sai lầm | Vì sao sai? | Cách làm đúng |
|---|---|---|
| Coi HTTP keep-alive và TCP keepalive là một | Khác tầng và tác dụng | Phân biệt HTTP reuse vs OS probe |
| Coi `keepAliveTimeout` là thời gian tối đa của mọi request | Chỉ chờ request tiếp theo trên idle socket | Xem request/read/async/proxy timeouts |
| Coi `connectionTimeout` code default luôn là 20 giây | Tài liệu default 60s, server.xml mẫu set 20s | Đọc effective Connector config |
| Đặt `maxKeepAliveRequests=1` rồi nghĩ tăng tốc | Tắt reuse HTTP/1.x | Đo kết nối mới và RTT/TLS overhead |
| Đặt `maxKeepAliveRequests=-1` và `keepAliveTimeout=-1` bất kể load | Giữ tài nguyên không giới hạn theo hai chiều khác nhau | Dùng timeout hữu hạn và benchmark |
| Coi `maxConnections=maxThreads` | NIO có nhiều idle sockets mà ít threads | Theo dõi cả hai giới hạn |
| Tăng `maxThreads` để giải quyết socket idle đầy | Sai bottleneck | Xác định maxConnections/FD/pool |
| Tăng `acceptCount` để tăng throughput | Backlog chỉ giữ connection attempts | Giảm saturation thật |
| Coi mỗi idle socket tốn đúng một thread | NIO poller xử lý readiness | Đo FD/memory thay vì threads riêng |
| Coi `keepalive 32` của Nginx là trần active connections | Đây là cache **idle** per worker | Đo active + idle và worker count |
| Dùng `proxy_read_timeout` để điều khiển cached idle connections | Đó là thời gian chờ upstream response bytes | Dùng đúng upstream keepalive_timeout |
| Bỏ qua thay đổi defaults Nginx qua version | Config có thể thay behavior | So version docs và runtime |
| Dùng HTTP/1.1 keepAliveTimeout để sửa HTTP/2 idle | HTTP/2 có setting riêng | Đọc UpgradeProtocol HTTP/2 |
| Đếm HTTP/2 connections như HTTP requests | Một connection có nhiều streams | Đo streams và requests |
| Dùng HTTP keepalive để giữ WebSocket | Upgrade thành protocol khác | WS heartbeat/session idle |
| Dùng keepAliveTimeout để giới hạn SSE stream | SSE response vẫn active | App/async/proxy streaming timers |
| Giữ socket vô hạn để giảm handshake | Dễ exhaustion | Bounded idle timeout, pool capacity |
| Thấy FIN/TIME_WAIT thì coi lỗi | TCP closure bình thường có TIME_WAIT | Đo churn và errors tương quan |
| Tự bật retry cho POST sau stale connection | Có thể tạo giao dịch trùng | Idempotency key và retry policy |
| Đổi nhiều tuning knobs cùng lúc | Không biết biến nào cải thiện | Baseline, canary, từng thay đổi |
| Chỉ nhìn heap, bỏ qua kernel/socket memory | Idle sockets tốn off-heap/OS resources | RSS, FD, direct memory, kernel stats |
| Load test chỉ đo RPS, không đo opens/s | Che handshake churn hoặc idle pressure | Thu throughput, latency, sockets, memory |
| Coi timeouts càng dài càng ổn định | Có thể giữ kết nối chết, cản drain | Giới hạn hữu hạn theo SLO và traffic |

## 25. Checklist production

### HTTP Connector và thread/connection budget

- [ ] Biết Tomcat version, protocol (NIO/NIO2), Connector và Executor thực tế.
- [ ] `connectionTimeout` được đặt theo nhu cầu request line/body hợp lệ.
- [ ] `keepAliveTimeout` khác hoặc bằng connectionTimeout theo chủ đích, không để mặc định do quên.
- [ ] `maxKeepAliveRequests` hữu hạn hoặc -1 theo benchmark và policy.
- [ ] `maxConnections` phù hợp FD/memory headroom.
- [ ] `maxThreads`/shared Executor đủ tải đồng bộ, không bị nhầm với sockets.
- [ ] `acceptCount` phù hợp OS backlog, không dùng để che thiếu capacity.
- [ ] `processorCache` và HTTP header sizes được review khi memory/GC cao.
- [ ] Có limit cho upload/request body theo threat model.
- [ ] Không đặt vô hạn timeouts không có phương án thu hồi.

### Reverse proxy và LB

- [ ] Sơ đồ hop client → CDN → LB → Nginx → Tomcat được cập nhật.
- [ ] Biết TLS terminate ở đâu và backend có cần TLS/mTLS không.
- [ ] HTTP upstream reuse được bật/tắt có chủ đích.
- [ ] Biết Nginx keepalive settings/version chính xác.
- [ ] Hiểu `keepalive 32` là cached **idle** connections theo worker, không phải connection cap.
- [ ] Upstream idle TTL và Tomcat idle timeout được kiểm thử khi lệch nhau.
- [ ] `proxy_read_timeout` được phân biệt với HTTP keepalive idle.
- [ ] Không có backend port công khai ngoài yêu cầu.
- [ ] Stale pooled connections và retry chỉ xử lý an toàn theo HTTP semantics.

### Kết nối dài và giao thức khác

- [ ] HTTP/2 idle timeout/stream limits được xem riêng với HTTP/1.1.
- [ ] WebSocket có session idle, heartbeat và reconnect.
- [ ] SSE/streaming có async timeout và proxy heartbeat/flush phù hợp.
- [ ] Có giới hạn số active WS/SSE streams và send buffers.
- [ ] Rolling deployment có draining deadline hữu hạn.
- [ ] Client có retry/backoff/idempotency theo từng operation.
- [ ] Đã kiểm tra mobile/NAT/client pause và idle disconnect.

### Metrics, bảo mật và thử tải

- [ ] Thu RPS, p95/p99, 5xx, new connections/s, active/idle sockets.
- [ ] Thu Tomcat JMX request/ThreadPool/connection metrics trên đúng Connector.
- [ ] Theo dõi FDs, RSS, heap/direct memory, TIME_WAIT và CPU TLS.
- [ ] Có alerts maxConnections pressure, FD exhaustion và reset/502/504 spikes.
- [ ] Bảo vệ trước slow clients, header/body abuse và connection flood.
- [ ] Load test đủ cả traffic đều, burst, nhiều idle clients và failover.
- [ ] Mỗi tuning change có baseline, một biến, canary, rollback.
- [ ] Có runbook khi keepalive mismatches, threads busy hoặc LB timeout.
- [ ] Không đọc/ghi logs chứa credentials hay IP nhạy cảm lên kênh ngoài.

## 26. Những điểm cần nhớ

- **HTTP/1.1 keep-alive** tái sử dụng TCP connection cho nhiều HTTP requests; đây là mặc định phổ biến của HTTP/1.1 khi không yêu cầu đóng.
- **TCP keepalive** kiểm tra dead peer ở OS, không phải cơ chế HTTP connection reuse.
- **Idle keep-alive socket** thường không giữ riêng một Tomcat NIO worker thread, nhưng vẫn tốn FD, OS memory, buffers và endpoint/TLS state.
- Tomcat 11 default `maxKeepAliveRequests=100`; `1` tắt HTTP/1.x reuse, `-1` bỏ giới hạn số requests per connection.
- `keepAliveTimeout` mặc định theo `connectionTimeout`; default thuộc tính connectionTimeout là **60s**, còn `server.xml` mẫu Tomcat đặt **20s**.
- Tomcat HTTP Connector mặc định `maxConnections=8192`, `maxThreads=200` và `acceptCount=100`; các giới hạn có vai trò khác nhau.
- Shared Executor/virtual threads thay semantics thread budget; luôn xem pool thực tế.
- Một WebSocket/SSE connection sống lâu không phải idle HTTP/1.1 keep-alive.
- HTTP/2 có `keepAliveTimeout` và stream limits riêng; một connection có thể mang nhiều concurrent streams.
- Nginx có keepalive cho client và upstream riêng; `keepalive 32` upstream không giới hạn active connections.
- Cấu hình proxy idle cache TTL quá dài so với Tomcat idle timeout có thể tạo stale reuse/reset.
- Connection churn có thể gây nhiều TCP/TLS handshakes, TIME_WAIT và port/CPU pressure; keep-alive quá dài có thể gây resource exhaustion.
- Không coi `Connection: close` và FIN sau response là bug; phải xem status, reset và request correctness.
- Cần đo số sockets, RPS, latency, connection opens/s, FD, memory và 502/504 cùng nhau trước khi tuning.
- Không retry non-idempotent operation khi connection reset mà chưa có idempotency strategy.
- Chọn keep-alive bằng benchmark có kiểm soát, giới hạn hữu hạn, triển khai canary và rollback.

## Tài liệu tham chiếu chính thức

Các mặc định và ngữ nghĩa được đối chiếu với **Apache Tomcat 11.0.29, 09/11/2026**, RFC 9112 và tài liệu Nginx đang được công bố, truy cập ngày **28/11/2026**. Không dùng con số trong bảng mặc định thay cho việc kiểm tra `server.xml`/JMX hiệu lực của instance đang chạy.

- [Apache Tomcat 11 — HTTP Connector Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — HTTP/2 Upgrade Protocol Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html)
- [Apache Tomcat 11 — Executor (Thread Pool) Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html)
- [Apache Tomcat 11 — Monitoring and Managing Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 11 — WebSocket How-To](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html)
- [Apache Tomcat 11 — Valve Component / AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [RFC 9112 — HTTP/1.1, Connection Management](https://www.rfc-editor.org/rfc/rfc9112.html#section-9)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [NGINX — HTTP Upstream Module / keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [NGINX — HTTP Core Module / keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_timeout)
- [NGINX — HTTP Proxy Module / proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [Linux man-pages — tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html)
