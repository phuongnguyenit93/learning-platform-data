# Phân biệt ConnectException, SocketTimeoutException và lỗi kết nối bị reset

Một dịch vụ Java gọi API thanh toán `https://payments.internal.example:8443/charge`. Log ứng dụng lúc ghi `java.net.ConnectException: Connection refused`, lúc ghi `java.net.SocketTimeoutException: Read timed out`; sau khi nhà vận hành tăng timeout, lỗi chuyển thành `java.net.SocketException: Connection reset`. Ba thông báo này **không có cùng nguyên nhân**, và “tăng timeout” không giải quyết được một cổng không lắng nghe hoặc gói TCP RST từ proxy. Muốn khoanh vùng, trước hết phải biết Java đã đi đến **bước nào của yêu cầu**: phân giải DNS, chọn IP/route, mở TCP, bắt tay TLS, gửi HTTP, chờ byte đầu tiên hay tái sử dụng kết nối cũ.

Bài thuộc chương **Ứng dụng Java**, module `NETWORK_TROUBLESHOOTING`. Phạm vi là chẩn đoán dựa trên **stack trace, elapsed time, các timeout thực tế, socket states, packet capture, server/proxy logs** để phân biệt lỗi DNS/IP/routing/TCP/TLS/HTTP; tránh sửa cấu hình theo phỏng đoán. Ví dụ chủ yếu dùng `java.net.Socket` và Java HTTP Client (JDK 11+); với Apache HttpClient, OkHttp, Netty, Reactor Netty, JDBC hoặc framework, **exception bao ngoài có thể khác**, nên cần đọc **root cause** và phiên bản thư viện thực tế. Các hostname/IP trong bài chỉ là môi trường giả định; chạy thử chỉ trên host/port được phép.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận biết khi nào thường gặp `ConnectException`, `SocketTimeoutException`, `SocketException: Connection reset`, `EOFException`, `UnknownHostException` và `SSLHandshakeException`.
- Phân biệt **connection refused**, **TCP connect timeout**, **read timeout**, **peer reset**, **normal FIN/EOF**, **TLS alert** và **HTTP 4xx/5xx**.
- Giải thích vì sao `ConnectException` **không luôn đồng nghĩa “refused”**, và `SocketTimeoutException` **không luôn đồng nghĩa “server xử lý chậm”**.
- Đọc riêng các đồng hồ **DNS resolution, TCP connect, TLS handshake, pool lease, write, read/response, toàn request**, kể cả proxy/HTTP connection pooling.
- Tái hiện an toàn lỗi với Java socket mini-lab trên loopback, nhận diện giới hạn tính xác định do OS/JVM.
- Dùng `ss`, `ip route`, `getent`, `curl`, `tcpdump`/Wireshark, logs client/server và kiểm chứng từng bước thay vì đoán.
- Xử lý retry, pool reuse, idle timeout và timeout budgets mà không gây duplicate requests, thundering herd hoặc mở firewall rộng.
- Ghi biên bản chẩn đoán nêu **giai đoạn lỗi đầu tiên**, IP/port thực, exception chain, request ID và bằng chứng đối chiếu.

## 2. Đường đi của một lời gọi Java qua mạng

~~~mermaid
flowchart LR
  A["Ứng dụng Java<br/>HTTP/JDBC/gRPC client"] --> B["DNS/hostname resolution<br/>A/AAAA, JVM/OS cache"]
  B --> C["Lựa chọn remote IP<br/>routing, proxy, family"]
  C --> D["TCP SYN → SYN/ACK → ACK<br/>connect()"]
  D --> E["TLS handshake / ALPN<br/>nếu HTTPS"]
  E --> F["Gửi request<br/>write()"]
  F --> G["Chờ response<br/>read() / response headers"]
  G --> H["HTTP status / business result"]
~~~

**Quan trọng:** Đây là mô hình một request **mở kết nối TCP mới**. Trong ứng dụng thực, HTTP connection pool/HTTP/2 có thể **bỏ qua TCP connect và TLS handshake ở lần gọi kế tiếp** vì tái sử dụng socket; DNS/proxy/load balancer cũng có thể thay đường. HTTP/3 dùng QUIC/UDP, **không có TCP SYN/RST theo cùng mô hình**. Vì vậy phải xác nhận protocol và connection reuse trước khi gắn nhãn “ConnectException”.

### 2.1. Phân biệt TCP event với exception Java

| Mốc | Mẫu quan sát ở network | Lỗi Java có thể gặp | Không được suy ngay |
| --- | --- | --- | --- |
| DNS | Query không nhận IP hoặc NXDOMAIN | `UnknownHostException`, lỗi resolver thư viện | Cổng server đang đóng |
| TCP connect bị từ chối | SYN → RST/ACK hoặc reject tương đương | `ConnectException: Connection refused` | Chắc chắn chính backend app phát RST |
| TCP connect không hoàn tất | SYN retransmissions, không có SYN/ACK | `SocketTimeoutException: connect timed out` hoặc `ConnectException: Connection timed out` tùy API/OS | Tăng read timeout sẽ giúp |
| TCP established, không nhận dữ liệu trong thời hạn read | ACK/traffic có thể vẫn bình thường | `SocketTimeoutException: Read timed out` | Server chắc chắn treo, không có proxy |
| TCP bị reset khi đang truyền/đọc | Segment TCP RST ở một chiều | `SocketException: Connection reset`, đôi khi write error khác | Tên host trên RST chắc chắn là ứng dụng đích |
| TCP đóng trật tự | FIN/ACK, EOF | `InputStream.read() == -1`, có thể `EOFException` nếu protocol yêu cầu đủ byte | Đó là “reset” |
| TLS không xác minh/bắt tay | TLS alert/handshake failure | `SSLHandshakeException`, `SSLException` | DNS/TCP vẫn lỗi |
| HTTP server trả lỗi | HTTP response 401/403/429/503/504 | HTTP status trong response, hoặc HTTP client/framework ném lỗi riêng | TCP handshake thất bại |

**Một exception class là dấu hiệu ban đầu, không phải phán quyết nguyên nhân.** Client API, hệ điều hành, JNI/native transport, timeout flags và vị trí stack frame ảnh hưởng tới exception bạn thấy.

## 3. Java exception taxonomy: đọc đúng lớp và message

### 3.1. `java.net.ConnectException`

`ConnectException` là một lớp con của `SocketException` được dùng khi lỗi xảy ra trong thao tác **thiết lập kết nối TCP**. Message phổ biến:

~~~text
java.net.ConnectException: Connection refused
    at java.base/sun.nio.ch.Net.connect0(Native Method)
    ...
~~~

**“Connection refused”** thường tương ứng tình huống **không có listener** ở IP:port, hoặc firewall/load balancer chủ động **reject bằng TCP RST**. Nó cho thấy attempt TCP connect **không hoàn tất**, khác với request đã được gửi thành công rồi chờ response.

Tuy nhiên, trên một số OS/JDK/API, kết nối bị timeout cũng có thể xuất hiện dưới dạng `ConnectException: Connection timed out: connect`. **Không xây logic chẩn đoán theo nguyên tắc “ConnectException luôn là refused”.** Đọc **message, stack trace, elapsed time, connect timeout config và SYN/RST từ capture**.

### 3.2. `java.net.SocketTimeoutException`

`SocketTimeoutException` (kế thừa `java.io.InterruptedIOException`) cho biết **một thao tác socket đã vượt thời hạn** theo API. Hai ngữ cảnh rất khác nhau:

~~~text
java.net.SocketTimeoutException: Connect timed out
java.net.SocketTimeoutException: Read timed out
~~~

- **Connect timed out:** ví dụ `Socket.connect(remote, timeoutMs)` không hoàn tất connect trong thời hạn. Có thể do SYN không tới đích, SYN/ACK không về, route/firewall/VPN drop, backlog/health/network fabric hoặc địa chỉ sai.
- **Read timed out:** ví dụ `Socket.setSoTimeout(timeoutMs)` làm **blocking read** chờ dữ liệu quá thời hạn. TCP có thể **đã established**, TLS có thể đã xong và request có thể đã được server nhận. Cần xác định server có đọc/xử lý/đã gửi response không.

**Không đồng nhất read timeout với tổng thời gian xử lý HTTP.** Một `SO_TIMEOUT` thường giới hạn **mỗi blocking read** (thời gian chờ nhận dữ liệu ở lần gọi đó), không phải tự động là deadline của toàn request. Với streaming response, client có thể nhận một ít dữ liệu thường xuyên và kéo dài tổng thời gian mà không vi phạm individual read timeout. Các HTTP clients có thể triển khai **request/response timeout khác**.

### 3.3. `java.net.SocketException: Connection reset`

~~~text
java.net.SocketException: Connection reset
    at java.base/sun.nio.ch.NioSocketImpl.implRead(Native Method)
    ...
~~~

Thông thường, **một TCP socket đã được thiết lập bị reset/abort**, và ứng dụng thấy lỗi lúc `read()` hoặc `write()`. TCP RST có thể phát bởi **server process/kernel, reverse proxy, load balancer, firewall/NAT appliance** hoặc bị tạo trong một đường mạng bị reset/abort. Không có đủ cơ sở để nói “server đóng kết nối” nếu chưa xác định **ai gửi RST** và **tại thời điểm nào**.

Khi ghi dữ liệu lên kết nối đã bị đóng, Java cũng có thể báo `java.net.SocketException: Broken pipe` hoặc `Connection reset by peer` tùy OS/JDK, thao tác và socket state. `Broken pipe` thường tương ứng việc ghi lên đường pipe/socket phía peer không còn đọc; không phải bằng chứng duy nhất của TCP RST.

### 3.4. Những ngoại lệ cùng nhóm dễ làm sai chẩn đoán

| Exception / tín hiệu | Lớp vấn đề thường gặp | Cần kiểm |
| --- | --- | --- |
| `UnknownHostException` | Không phân giải hostname; NXDOMAIN, resolver unavailable, sai name | DNS server, A/AAAA, JVM/OS cache, proxy DNS |
| `UnresolvedAddressException` | NIO được đưa địa chỉ chưa resolve | Nguồn tạo `InetSocketAddress`, logic API |
| `NoRouteToHostException` | Không có đường đến host hoặc unreachable/reject tùy OS | Route, ICMP errors, VPN, firewall |
| `BindException: Address already in use` | Local bind/listen port bị chiếm | Local IP:port, TIME_WAIT/reuse, process |
| `BindException: Cannot assign requested address` | Local source address không có/không bind được | Source IP, NIC, ephemeral ports, SNAT |
| `SocketException: Too many open files` | FD exhaustion | Process FD limit, leaks, socket count |
| `EOFException` | Stream/protocol cần thêm byte nhưng peer đóng trật tự hoặc dữ liệu thiếu | FIN/ACK, protocol framing, TLS close_notify |
| `SSLHandshakeException` | TLS certificate/trust/SNI/protocol/hostname/handshake | TLS alert, SAN, CA, TLS version, clock |
| `SSLException: Connection reset` | TCP reset xảy ra trong TLS hoặc TLS layer bọc lỗi | Nguyên nhân gốc và packet timing |
| `HttpTimeoutException` / `HttpConnectTimeoutException` (JDK HTTP Client) | Timeout theo HTTP client API | Connect vs request budget, pooling, cause |
| HTTP 403/503/504 response | Máy chủ/proxy đã trả HTTP | HTTP headers, response origin, upstream status |

Nếu driver JDBC ném `SQLException`/`SQLTransientConnectionException`, hoặc Reactor Netty/Apache HttpClient ném lớp riêng, **phải đọc toàn bộ exception chain** đến `cause` thấp nhất và giai đoạn I/O. Java stack trace có thể chứa nhiều `Caused by`: lớp trên cùng **không nhất thiết** là lỗi mạng gốc.

## 4. Ba lỗi đại diện trên cùng một trục thời gian

~~~mermaid
sequenceDiagram
  participant C as Java client
  participant N as Mạng/Proxy
  participant S as Service
  Note over C,S: A. Refused trước khi established
  C->>N: TCP SYN
  N-->>C: TCP RST/ACK hoặc reject
  Note right of C: ConnectException: Connection refused
  Note over C,S: B. Read timeout sau khi đã kết nối
  C->>S: TCP handshake, TLS, HTTP request
  Note over S: Chưa gửi bytes response<br/>trong deadline read
  Note right of C: SocketTimeoutException: Read timed out
  Note over C,S: C. Abort/reset kết nối
  C->>S: TCP established, request
  S-->>C: TCP RST (hoặc middlebox tạo)
  Note right of C: SocketException: Connection reset
~~~

**Một timeout trong client có thể tiếp tục còn công việc ở server.** Ví dụ client read timeout sau 2 giây, đóng socket rồi retry `POST /charge`, trong khi server đã ghi xong thanh toán ở giây thứ 3. Nếu retry không có **idempotency key**, có thể tạo giao dịch trùng. Vì vậy chẩn đoán timeout luôn phải ghép **server request ID và hậu quả nghiệp vụ**, không chỉ TCP packets.

## 5. Connection refused: chẩn đoán theo IP:port cụ thể

Một TCP connect bị refused thường xảy ra nhanh, do peer hoặc thiết bị giữa đường trả lời bằng reject/reset. Hãy xác minh:

1. **Tên DNS** mà client dùng trả A/AAAA nào ở thời điểm lỗi? Có nhiều backend IP và chỉ một IP thiếu listener?
2. **Remote IP:port thực** sau load balancer, service discovery/proxy có đúng không? Service port khác target port?
3. **Process listener** có bind đúng địa chỉ không — `127.0.0.1:8080` khác `0.0.0.0:8080`; IPv4 và IPv6 bind cũng có thể khác.
4. **Ứng dụng đích** có đang restart/readiness transition, chưa mở listener, cạn file descriptors, lỗi socket listen?
5. **Firewall có REJECT** thay vì DROP không? REJECT TCP reset có thể tạo biểu hiện giống cổng đóng.
6. **Load balancer/reverse proxy** có upstream health/routing policy, port mapping, sidecar intercept không?

### 5.1. TCP refused không giống firewall DROP

~~~text
Refused thông thường:
  Client: SYN →
  Peer/network: ← RST, ACK
  Java connect: nhanh thất bại với "Connection refused".

DROP/blackhole thông thường:
  Client: SYN → [không có trả lời]
  Client: SYN retransmission →
  Java connect: đợi đến timeout, có thể trả Connect timed out.
~~~

**Không phải mọi RST là server app**: host firewall, L4 load balancer hoặc middlebox có thể tạo RST. Packet capture một phía chỉ thấy **địa chỉ nguồn của RST theo tuple**, chưa đủ chứng minh box vật lý đã tạo nó; NAT/proxy có thể che nguồn.

### 5.2. Bind IPv4/IPv6 và localhost

Ví dụ process server chỉ listen `127.0.0.1:8080`:

~~~text
Server VM:
  ss -ltnp → 127.0.0.1:8080 LISTEN

Local loopback:
  TCP 127.0.0.1:8080 → PASS

Client từ VM khác:
  TCP 10.10.1.20:8080 → REFUSED hoặc FAIL
~~~

Không sửa SG/NetworkPolicy ngay nếu **chính ứng dụng chỉ bind loopback**. Nếu server listen `[::1]:8080`, client IPv4 và IPv6 behavior còn phụ thuộc socket/OS settings; đừng giả định `localhost` luôn resolve/chọn cùng family trên mọi máy.

## 6. Connect timeout: SYN không hoàn tất hay API deadline?

**Connect timeout** là thất bại khi TCP connect chưa hoàn tất trong thời hạn được áp dụng. Nó khác **read timeout**, vì **chưa có connected socket để đợi payload**. Nhưng message/class phụ thuộc:

| Client/API | Mốc timeout | Exception thông thường (không bảo đảm tuyệt đối) |
| --- | --- | --- |
| `Socket.connect(InetSocketAddress, 1500)` | Chờ kết nối TCP | `SocketTimeoutException: Connect timed out` |
| `new Socket(host, port)` không explicit connect timeout | OS TCP connect retry/timeouts | Có thể `ConnectException: Connection timed out`, thời gian dài |
| JDK 11+ `HttpClient.Builder.connectTimeout` | Connect mới theo HTTP client | `HttpConnectTimeoutException` (kế thừa `HttpTimeoutException`) |
| Apache HttpClient 4/5 | Connect timeout theo bản thư viện/connection manager | Lớp `ConnectTimeoutException` của thư viện, có thể bọc cause |
| Netty/Reactor Netty | Connection establishment timeout | `ConnectTimeoutException` hoặc wrapper của framework |
| Connection pool đã reuse socket | Không có TCP connect mới | Connect timeout có thể **không chạy**, lỗi có thể ở read/write/response |

**Ghi chú:** `new InetSocketAddress(host, port)` có thể **phân giải DNS trước khi gọi `connect()`**; thời gian DNS lookup đó không nhất thiết bị giới hạn bởi connect timeout 1500 ms. Với các HTTP libraries, thời gian DNS/pool lease/TLS có thể được tính vào các timeout khác theo implementation/version. Đo rõ từng giai đoạn trước khi nói “connectTimeout=2s mà log mất 15s là bug”.

### 6.1. Các nguyên nhân thực tế cần phân loại

- Firewall/SG/NACL/CNI DROP TCP SYN hoặc drop SYN/ACK ở chiều về.
- Không có route/blackhole, policy routing hoặc VPN tunnel không đi đến target IP.
- DNS trả một **địa chỉ không reachable** trong nhiều A/AAAA.
- Load balancer không có healthy upstream hoặc route đến subnet sai; tùy LB có thể reject/reset/timeout.
- SYN backlog/syn cookies/server saturation; kết quả phụ thuộc OS/server config, **không tự quy mọi connect timeout cho overload**.
- Proxy connect bị timeout: **IP mà Java kết nối có thể là proxy**, không phải origin server.
- Cloud NAT/ephemeral port exhaustion, connection tracking state, transient routing.

### 6.2. Phép đo phải cùng nguồn với JVM

`curl` từ **laptop** đến hostname chạy không nói lên đường từ **Pod JVM**. Nếu JVM chạy trong container/VM, cần đo từ network namespace/host context tương ứng theo quyền; source IP có thể bị SNAT. Đối chiếu resolved addresses, route/SG/firewall và packet capture **ở cùng thời điểm** với connection attempt lỗi.

## 7. Read timeout: TCP đã connected nhưng thiếu bytes đúng hạn

Trong blocking `java.net.Socket`, `setSoTimeout(ms)` thiết lập timeout cho **read** trên input stream tương ứng. Ví dụ:

~~~java
Socket socket = new Socket();
socket.connect(new InetSocketAddress("10.10.1.20", 8080), 1500);
socket.setSoTimeout(3000);
int firstByte = socket.getInputStream().read(); // có thể chờ tối đa ~3000 ms
~~~

Nếu peer không gửi dữ liệu trong thời gian đó, read có thể ném `SocketTimeoutException: Read timed out`. **Socket không nhất thiết tự bị đóng** khi read timeout; client code/framework có thể quyết định đóng, retry hoặc tiếp tục, nhưng không nên tiếp tục tùy tiện với protocol state không rõ.

### 7.1. Read timeout chưa có nghĩa server nhận request

Ngay cả khi TCP connected, có thể:

- Request **chưa được client flush** hoặc kẹt ghi/flow control.
- TLS handshake còn chưa hoàn tất, framework ghi `Read timed out` trong bước TLS.
- HTTP request đã đi nhưng bị queue ở load balancer, proxy, server worker pool.
- Server xử lý chậm do DB, connection pool, GC/safepoint, thread starvation, lock.
- Server đã gửi response nhưng packet bị drop ở đường về, proxy buffering hoặc client chưa nhận.
- HTTP/2 stream-level flow control và response timeout diễn giải khác socket read timeout thô.

Phải ghép **server accept/request logs**, timings connect/write/read và request ID. Một `Read timed out` trong `SSLSocketInputRecord.read` có thể liên quan **TLS handshake/read**, không có nghĩa HTTP backend đã xử lý request.

### 7.2. First byte vs inactivity vs toàn request

Giả sử timeout read 2 giây, server stream 1 byte mỗi 1,5 giây trong 60 giây:

~~~text
Start 0.0s → byte1 1.5s → byte2 3.0s → ... → byte40 60.0s

Per-read SO_TIMEOUT = 2s:
  Các read có thể không timeout vì luôn có byte trong <2s.

Overall request deadline = 10s:
  Client ở mức HTTP framework có thể hủy trước khi stream hoàn tất.
~~~

Không dùng một tham số “read timeout” để chứng minh end-to-end latency budget được áp. Với deadline ứng dụng, cần có **absolute request timeout** hoặc tổng budget phù hợp, và kiểm semantics thư viện.

## 8. Connection reset: TCP RST, khác FIN và timeout

### 8.1. Kết nối đóng trật tự bằng FIN

~~~text
Client                       Server
  established TCP
  ---- HTTP request ---->
  <---- HTTP response ----
  <---- FIN (server normal close)
  ---- ACK ---->
  Java InputStream.read() có thể trả -1 (EOF).
~~~

EOF là **đã hết bytes của stream**, không mặc định là lỗi. Nhưng nếu ứng dụng đang đòi 100 bytes cho một frame mà peer mới gửi 20 bytes rồi FIN, codec có thể ném `EOFException` hoặc báo “premature EOF”. Phải xem protocol framing và việc **server có chủ đích đóng keep-alive** hay không.

### 8.2. Kết nối bị abort/reset bằng RST

~~~text
Client                       Server/proxy/middlebox
  established TCP
  ---- request ---->
  <---- RST (abort TCP state)
  Java read/write ném SocketException hoặc lỗi bọc.
~~~

`Socket.setSoLinger(true, 0)` ở một đầu thường là cách **đóng abortive** để tạo RST ở lab, nhưng thời điểm segment và exception phụ thuộc OS, buffering, race; không dùng production để tái hiện.

### 8.3. Phân biệt rõ reset khi read hay write

| Thời điểm | Dấu hiệu | Nguyên nhân đáng xét |
| --- | --- | --- |
| **Read** ngay sau HTTP request | `Connection reset` trước response | Server/proxy abort, idle pool stale, TLS mismatch hoặc reject |
| **Write** request lớn/stream | `Broken pipe`/`Connection reset` | Peer đã đóng, upload timeout, proxy body limit, flow/network |
| **Read** sau long idle | RST khi tái sử dụng pooled socket | LB/firewall/NAT idle timeout, stale connection reuse |
| **TLS handshake** | `SSLException` hoặc `SocketException: reset` | TLS policy, SNI/ALPN, proxy, transport reset |
| **Ngay sau TCP SYN** | RST/ACK, connect refused | Không phải “reset của established HTTP response” |

### 8.4. Ai có thể gửi RST?

- Server kernel/process khi ứng dụng abort hoặc đóng socket với dữ liệu chưa đọc/linger=0.
- L4/L7 proxy/gateway/LB khi upstream health, connection limits, route/policy, idle timeout.
- Stateful firewall/NAT khi trạng thái kết nối hết hạn và policy reject/reset.
- Network appliance chủ động terminate kết nối do inspection/security policy.
- Client JVM/kernel abort sau khi timeout/close; **RST ở capture phía server** có thể đến từ client, không phải server.

Phải ghi **hướng RST** (client→server hay server→client), tuple trước/sau NAT, seq/ack khi có quyền, và **capture gần cả hai đầu** nếu cần. Một `tcp.flags.reset == 1` không đủ để kết luận RST do chính backend application.

## 9. Cách đọc stack trace Java thay vì chỉ lấy dòng đầu

~~~text
com.example.PaymentGatewayException: upstream request failed
  at ...PaymentClient.charge(...)
Caused by: java.net.SocketException: Connection reset
  at ...NioSocketImpl.implRead(...)
  at ...SocketInputStream.read(...)
  at ...HttpClientConnection.readResponseHeader(...)
~~~

Đọc từ **cause sâu nhất lên trên**, đồng thời xác định:

1. **Client library + version:** JDK `java.net.http.HttpClient`, `HttpURLConnection`, Apache 4/5, OkHttp, Netty/Reactor, gRPC, JDBC driver.
2. **Stack frame gần socket:** `connect`/`finishConnect`, `read`, `write`, `SSLSocket`, `Pool`, `DnsResolver`.
3. **Message + timeout settings:** connect/read/response/request/pool-acquire timeout, retries và circuit breaker.
4. **Remote endpoint thực:** FQDN, A/AAAA tại request time, chosen remote IP:port, proxy/gateway/Service IP vs backend.
5. **Time correlation:** UTC và monotonic elapsed time; cùng request ID/trace ID phía app/server/proxy.
6. **Số attempts:** một logical request có thể có nhiều TCP attempts do retries, multi-IP fallback, pool eviction.
7. **Response HTTP có tồn tại không?** Một HTTP 503 có nội dung/headers là **response đã nhận**, không phải ConnectException.

### 9.1. Mẫu log tốt và mẫu log gây nhầm

~~~text
KHÔNG ĐỦ:
2026-12-08T09:10:10Z ERROR request timeout to payments

HỮU ÍCH (đã redacted):
2026-12-08T09:10:10.122Z WARN
  operation=POST /charge
  request_id=req-7b3c; attempt=2/3
  target=payments.internal.example:8443
  chosen_ip=10.10.1.20; proxy=none
  connect_timeout_ms=1500; read_timeout_ms=3000
  elapsed_ms=3005; phase=read_response_headers
  exception=java.net.SocketTimeoutException
  message="Read timed out"
  trace_id=...; source_pod=checkout-api-1
~~~

Không log bearer tokens, Authorization/Cookie headers, payment data, connection strings hoặc private keys. `chosen_ip` chỉ ghi nếu client thực sự cung cấp/được đo, không tự lấy IP mới từ DNS **sau khi incident đã xảy ra** rồi khẳng định đó là IP dùng khi lỗi.

## 10. Bảy loại thời hạn cần tách trong một Java HTTP call

| Đồng hồ | Bắt đầu/kết thúc gần đúng | Khi hết hạn có thể thấy | Thường **không** bao trùm |
| --- | --- | --- | --- |
| **DNS resolution** | Hostname → candidate IPs | `UnknownHostException`, resolver timeout, wrapper | Không phải mọi connect timeout giới hạn DNS |
| **Pool acquisition / lease** | Chờ socket còn dùng được từ HTTP/JDBC pool | Pool timeout/`TimeoutException`/wrapper | Chưa chắc đã thử TCP connect |
| **TCP connect** | SYN đến khi socket established | `ConnectException` hoặc connect-timeout exception | TLS, HTTP response, server processing |
| **TLS handshake** | ClientHello đến authenticated channel | `SSLHandshakeException`, timeout/wrapper | HTTP application time |
| **Write timeout** | Đưa request bytes qua socket/async pipeline | `SocketTimeoutException` hoặc client-specific write error | Chờ server phản hồi sau khi đã gửi |
| **Read/response timeout** | Chờ response bytes/headers hoặc inactivity | `SocketTimeoutException: Read timed out`/HTTP-specific | Không luôn là deadline toàn request |
| **Overall request deadline** | Từ request bắt đầu đến complete/cancel | `HttpTimeoutException`/`TimeoutException` tùy thư viện | Không mặc định tất cả client có hoặc cùng nghĩa |

**Tên và semantics thay đổi theo thư viện/version**, đặc biệt HTTP/2 stream multiplexing, proxy CONNECT và connection pool. Ví dụ khi client lấy một **pooled socket cũ**, giai đoạn TCP connect không chạy lần nữa. Lỗi read trên socket stale có thể là `Connection reset` hoặc `EOFException` ngay sau gửi request, dù `connectTimeout` đã đặt đúng.

### 10.1. Tính một budget thực tế

Giả sử user-facing SLA tối đa 4.000 ms cho một request:

~~~text
DNS + pool lease:       0–300 ms (budget quan sát, không bảo đảm cố định)
TCP connect:           <= 700 ms
TLS handshake:         <= 700 ms (nếu new connection)
Write + server + read: <= 1800 ms
Guard/overhead:        ~500 ms
Overall:               4000 ms
~~~

Đây là **ví dụ ngân sách thiết kế**, không phải cách Java tự phân chia thời gian. Nếu chọn `connectTimeout=5s`, `readTimeout=30s` và retry 3 lần trong SLA 4s, tổng thời gian thực có thể vượt xa SLA nếu không có **overall deadline** và **retry budget**. Ngược lại, connect timeout quá thấp dưới network RTT/TLS/network jitter có thể gây false positives. Lấy baseline từ số liệu thực chứ không copy cứng.

### 10.2. Deadline và retry budget

Một logical request có **1 lần gọi** nhưng nhiều attempts:

~~~text
Attempt 1: connect 900ms → timeout
Backoff 200ms
Attempt 2: connect 700ms → success; read 1800ms → timeout
Backoff 200ms
Attempt 3: TCP reuse? 50ms → HTTP 200

Total elapsed ≈ 900+200+700+1800+200+50 = 3850ms (+ overhead)
~~~

Nếu log chỉ ghi `readTimeout=2s`, con số 3850 ms không có gì mâu thuẫn: đó là **deadline mỗi attempt**, không phải tổng logical request. Đặt request-level deadline ở nơi chịu trách nhiệm SLA và đếm attempts, không chỉ tăng read timeout.

## 11. Java `Socket`: đặt connect timeout và read timeout đúng chỗ

Mã minh họa dưới đây dùng `java.net` blocking socket, **không** triển khai protocol HTTP/TLS. Đây chỉ là phép đo **TCP** tới endpoint đã được phê duyệt; gọi thẳng TCP/443 không kiểm TLS certificate hoặc HTTP.

~~~java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.net.ConnectException;
import java.net.SocketException;
import java.util.concurrent.TimeUnit;

public final class TcpProbe {
    public static void main(String[] args) {
        if (args.length != 2) {
            System.err.println("Usage: java TcpProbe <approved-host> <port>");
            return;
        }
        String host = args[0];
        int port = Integer.parseInt(args[1]);

        // Chú ý: InetSocketAddress(host, port) có thể thực hiện DNS lookup
        // TRƯỚC thời điểm connect được đo ở dưới.
        InetSocketAddress target = new InetSocketAddress(host, port);
        if (target.isUnresolved()) {
            System.err.println("DNS unresolved: " + host);
            return;
        }

        long start = System.nanoTime();
        try (Socket socket = new Socket()) {
            socket.connect(target, 1500); // TCP connect deadline ~1.5 giây.
            long connectMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - start);
            System.out.println("CONNECTED to " +
                    socket.getRemoteSocketAddress() + " in " +
                    connectMs + " ms");

            socket.setSoTimeout(3000);    // Giới hạn blocking read, KHÔNG
                                          // đặt deadline cho toàn request.
            // Không đọc bừa từ cổng HTTP/TLS: ví dụ này dừng ở TCP.
        } catch (SocketTimeoutException e) {
            System.err.println("Connect/read TIMEOUT: " + e);
        } catch (ConnectException e) {
            System.err.println("TCP connect failed: " + e);
        } catch (SocketException e) {
            System.err.println("Socket failure: " + e);
        } catch (IOException e) {
            System.err.println("Other I/O failure: " + e);
        }
    }
}
~~~

Chạy trên máy/lab có JDK và quyền dùng endpoint; compile theo JDK đang dùng, ví dụ `javac TcpProbe.java` rồi `java TcpProbe 10.10.1.20 8443`. **Không** probe host/port ngoài phạm vi được cấp phép. Để đo **DNS duration**, tạo mốc riêng **trước khi xây `InetSocketAddress`**, hoặc gọi `InetAddress.getAllByName(host)` có ghi timing; phải xác định cache hit/miss và các A/AAAA được trả, không cộng chồng các lần resolve rồi nói tất cả nằm trong connect.

### 11.1. Vì sao catch order quan trọng?

`ConnectException` là lớp con của `SocketException`. Nếu code catch `SocketException` **trước** `ConnectException` trong cùng try, nhánh catch ConnectException sẽ không reachable ở compile time. `SocketTimeoutException` là một nhánh IOException khác; hãy catch lớp **cụ thể** trước `IOException`. Tránh biến tất cả IOException thành một log “network timeout”.

### 11.2. Quy tắc đọc outcome

~~~text
CONNECTED:
  TCP handshake đã hoàn tất tới remote SocketAddress.
  Chưa có TLS, authentication, HTTP hoặc business transaction.

Connection refused:
  TCP connect bị từ chối nhanh; cần tìm listener/RST source.

Connect timed out:
  TCP handshake không hoàn tất trong deadline.

Read timed out:
  Chỉ có thể xuất hiện nếu code THỰC HIỆN blocking read
  sau socket.setSoTimeout(...). Ví dụ TcpProbe trên KHÔNG gọi read().
~~~

## 12. JDK 11+ `java.net.http.HttpClient`: exception và timeout

JDK HTTP Client hỗ trợ HTTP/1.1, HTTP/2, connection pooling, TLS và async send. Có hai APIs timeout quan trọng:

- `HttpClient.Builder.connectTimeout(Duration)`: timeout thiết lập **kết nối mới**; nếu connection pool reuse socket, nó không được áp như một fresh connect.
- `HttpRequest.Builder.timeout(Duration)`: timeout ở **mức request** của Java HTTP Client (liên quan thời gian thực thi request); đọc behavior cụ thể và stack traces khi body streaming/async; không coi nó là bản sao của `SO_TIMEOUT`.

Một connect timeout trong client này thường ném **`java.net.http.HttpConnectTimeoutException`**, subclass của `java.net.http.HttpTimeoutException`. Request timeout có thể ném `HttpTimeoutException`. Điều này cho thấy **tên class không giống `SocketTimeoutException`** dù đang chẩn đoán cùng giai đoạn mạng.

### 12.1. Ví dụ Java HTTP Client có exception handling cụ thể

~~~java
import java.io.IOException;
import java.net.ConnectException;
import java.net.SocketException;
import java.net.UnknownHostException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import javax.net.ssl.SSLHandshakeException;

public class HttpDiagnostic {
    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: java HttpDiagnostic <approved-https-url>");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
        HttpRequest request = HttpRequest.newBuilder(URI.create(args[0]))
                .timeout(Duration.ofSeconds(8))
                .GET()
                .build();

        long start = System.nanoTime();
        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            long elapsedMs = Duration.ofNanos(
                    System.nanoTime() - start).toMillis();
            System.out.printf("HTTP status=%d elapsedMs=%d%n",
                    response.statusCode(), elapsedMs);
        } catch (HttpConnectTimeoutException e) {
            System.err.println("HTTP connect timeout: " + e);
        } catch (HttpTimeoutException e) {
            System.err.println("HTTP request timeout: " + e);
        } catch (UnknownHostException e) {
            System.err.println("DNS failed: " + e);
        } catch (SSLHandshakeException e) {
            System.err.println("TLS handshake failed: " + e);
        } catch (ConnectException e) {
            System.err.println("TCP connect failed: " + e);
        } catch (SocketException e) {
            System.err.println("Socket I/O failed: " + e);
        } catch (IOException e) {
            System.err.println("Other I/O: " + e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt(); // giữ cờ hủy thread
            System.err.println("HTTP operation interrupted");
        }
    }
}
~~~

Mã trên dùng **GET** để giảm tác động, nhưng **chỉ** gọi endpoint chẩn đoán được chủ dịch vụ cho phép. Đừng thay thành `POST /charge` trên production để test lỗi. `HttpResponse.statusCode()==503` là **HTTP response**, **không tự ném** `ConnectException` hay `SocketTimeoutException`; các framework tùy config mới chuyển HTTP 4xx/5xx thành exception.

**Hạn chế:** JDK HTTP Client có proxy selector/system properties, redirects, HTTP/2, retries ở một số điều kiện và behavior timeout theo phiên bản. Mã là minh họa API cơ bản, **không thay thế** access logs, `cause` và actual remote tuple trong ứng dụng thực. Với body streaming/subscriber, request lifecycle cũng cần xem đầy đủ.

### 12.2. `HttpURLConnection` và `HttpsURLConnection`

~~~java
URL url = new URL("https://payments.internal.example:8443/health");
HttpURLConnection connection = (HttpURLConnection) url.openConnection();
connection.setConnectTimeout(2000);
connection.setReadTimeout(3000);
connection.setRequestMethod("GET");
try {
    int status = connection.getResponseCode();
    System.out.println("HTTP " + status);
    // 4xx/5xx có thể cần đọc getErrorStream() tùy hoàn cảnh.
} finally {
    connection.disconnect();
}
~~~

Đoạn trên giả định đã import `java.net.URL` và `java.net.HttpURLConnection`, và cần thêm exception handling/stream close thích hợp nếu dùng trong ứng dụng thật. `getResponseCode()` có thể kích hoạt **DNS/connect/TLS/HTTP**; xem stack trace nếu nó ném lỗi. `setReadTimeout` không biến thành overall HTTP deadline; `getErrorStream()` có thể chứa response body lỗi nếu server đã gửi HTTP response.

## 13. Apache HttpClient, OkHttp, Netty và Reactor: map theo ý nghĩa

**Không copy thuộc tính timeout giữa client libraries.** Bảng bên dưới là **khái niệm thường gặp**; tra cấu hình **phiên bản đang chạy** khi thực thi.

| Client | Giai đoạn timeout thường có | Điều cần phân biệt |
| --- | --- | --- |
| **Apache HttpClient 4.x** | Connection request/lease, connect, socket/read timeout | `connectionRequestTimeout` ≠ TCP `connectTimeout`; exception package `org.apache.http...` |
| **Apache HttpClient 5.x** | Pool lease, connection config connect/socket, request config response timeout | Property names/types khác 4.x; `org.apache.hc...` |
| **OkHttp** | `connectTimeout`, `readTimeout`, `writeTimeout`, `callTimeout` | `callTimeout` gần overall call budget; pool reuse không cần TCP connect mới |
| **Netty** | `CONNECT_TIMEOUT_MILLIS`, `ReadTimeoutHandler`, `WriteTimeoutHandler` | Asynchronous channels; handler timeout có semantics event-loop/inactivity |
| **Reactor Netty** | Connect timeout, `responseTimeout`, pool acquisition timeout | `responseTimeout` không mặc nhiên bao trùm DNS, pool lease và toàn request |
| **gRPC Java** | RPC deadline, keepalive, connect/backoff, status `UNAVAILABLE`/`DEADLINE_EXCEEDED` | gRPC Status có thể che `ConnectException`/RST trong cause |
| **JDBC/HikariCP** | JDBC `connectTimeout`/`socketTimeout`, pool `connectionTimeout` | Hikari `connectionTimeout` thường là **chờ lấy pooled DB connection**, không phải TCP connect |

### 13.1. HikariCP “connection timeout” không phải Java TCP connect timeout

~~~text
com.zaxxer.hikari.pool.HikariPool:
  Connection is not available, request timed out after 30000ms.

Possible phase:
  Application waited 30 seconds for a connection from Hikari pool.

Not yet proved:
  New TCP SYN to database was sent.
  Database port refused connection.
  Database DNS was slow.
~~~

Nguyên nhân có thể là connection leak, pool size nhỏ, DB queries chậm, transaction giữ connection lâu hoặc DB connectivity chậm khi pool cố tạo mới. Thu metrics `active/idle/pending/max`, driver cause và DB/network telemetry; đừng tự tăng connect timeout của TCP để chữa pool exhaustion.

### 13.2. Reactor/gRPC wrappers che root cause

~~~text
io.grpc.StatusRuntimeException: UNAVAILABLE: io exception
Caused by: io.netty.channel.AbstractChannel$AnnotatedConnectException:
  Connection refused: /10.10.1.20:8443

HOẶC

reactor.core.Exceptions$ReactiveException: ...
Caused by: io.netty.channel.ConnectTimeoutException: connection timed out
~~~

Tìm **cause**, `remote Address`, source identity, retry count và network event; không quy `UNAVAILABLE` thành DNS hoặc Java `SocketTimeoutException` khi không có bằng chứng. Với reactive streams, cancellation/deadline của subscriber có thể đóng socket và sinh reset ở phía peer.

## 14. DNS trong JVM và mối liên hệ với ConnectException

Java có thể cache kết quả `InetAddress` (A/AAAA và negative answers), theo **cấu hình bảo mật JVM/runtime** và OS/network stack. Một số security properties liên quan gồm `networkaddress.cache.ttl` và `networkaddress.cache.negative.ttl`; **defaults, override và đường cấu hình thay đổi theo JDK/vendor/version**. Không mặc định một giá trị TTL chung cho mọi JVM, và không dùng `-Dnetworkaddress.cache.ttl=0` như “cách sửa chuẩn” — đây không phải system property thông thường được bảo đảm tương đương Java security property trong mọi JDK.

### 14.1. Kịch bản một IP chết trong nhiều DNS answers

~~~text
payments.internal.example:
  A 10.10.1.20 — healthy
  A 10.10.1.21 — no listener TCP/8443

Client A picks 10.10.1.20:
  TCP connect PASS → HTTP success

Client B picks/caches 10.10.1.21:
  TCP connect REFUSED → ConnectException

Operator chạy nslookup 5 phút sau:
  chỉ thấy 10.10.1.20 do DNS rollout/TTL khác.
~~~

Đây có thể là **DNS pool/backends mismatch**, nhưng cần **chosen IP tại thời điểm exception** và DNS answers/caches từ chính JVM/Pod. Không lấy `nslookup` chạy sau incident làm bằng chứng “JVM cũng dùng IP đó”.

### 14.2. IPv4/IPv6 và Happy Eyeballs không đồng nhất

- `InetAddress.getAllByName` có thể trả A và AAAA theo thứ tự/OS/JVM preferences; client library quyết định cách thử từng địa chỉ.
- Một số HTTP clients dùng chiến lược fallback/happy-eyeballs, trong khi `Socket.connect` đơn lẻ thử **một endpoint address**; hành vi khác theo JDK/library.
- Kết quả có thể là một IPv6 connect timeout rồi IPv4 success, làm total elapsed tăng mà HTTP cuối cùng 200.
- Khi only IPv6 route lỗi, xóa AAAA hoặc tắt IPv6 trên production không phải quy trình chẩn đoán; kiểm IPv6 route, security group và address selection.

### 14.3. Phân biệt JVM DNS cache với OS DNS

~~~bash
# Linux host/container với các lệnh đã có:
cat /etc/resolv.conf
getent ahosts payments.internal.example
dig payments.internal.example A
dig payments.internal.example AAAA
~~~

`getent`/`dig` đo OS/libc/DNS behavior **tại lúc lệnh chạy**; JVM có thể đã cache khác. Muốn xác định actual IP của client, ưu tiên logs từ connection establishment/client transport (đã redact) và packet flow. Không tự restart JVM production để “xóa cache” nếu chưa có change approval.

## 15. Proxy và service mesh: IP client connect có thể không phải origin

~~~mermaid
flowchart LR
  J["Java app"] --> P{"HTTP_PROXY / PAC / mesh?"}
  P -->|"Direct"| O["Origin server<br/>payments:8443"]
  P -->|"HTTP CONNECT"| Q["Forward proxy<br/>proxy.corp:3128"]
  Q --> O
  P -->|"Sidecar/mesh"| M["Local/mesh proxy<br/>Envoy"]
  M --> O
~~~

Một `ConnectException: Connection refused` có thể xảy ra khi Java **kết nối tới proxy** (không phải payments origin); proxy cũng có thể trả `HTTP 502/503/504` hoặc reset **client-facing socket** do upstream thất bại. Với service mesh, sidecar có thể return `503 no healthy upstream` dù Kubernetes Service có endpoint Ready nhưng proxy cluster/subset rỗng; đó là HTTP response sau khi client kết nối proxy.

### 15.1. Đọc proxy settings an toàn

- JDK có `ProxySelector`, Java system properties như `https.proxyHost`/`https.proxyPort` hoặc app-specific proxy config; không mặc định tất cả libraries tự dùng `HTTPS_PROXY` giống `curl`.
- OkHttp/Apache/Netty/gRPC có thể có proxy config hoặc route manager riêng.
- `NO_PROXY`/nonProxyHosts là ngữ nghĩa thư viện, không bảo đảm wildcard/suffix giống nhau.
- Service mesh intercept outbound có thể thay actual TCP peer/route; bản thân Pod có container sidecar, waypoint hoặc egress gateway, tùy mesh mode.

**Không in toàn bộ environment hoặc `jcmd VM.system_properties` lên ticket chung**: proxy URL/Java properties có thể chứa credentials, tokens hoặc service endpoints nhạy cảm. Ghi **proxy enabled? host/port? bypass matched?** theo chính sách redact.

### 15.2. TCP failure trên client không đủ xác định chặng

| Chặng | Nếu lỗi | Bằng chứng |
| --- | --- | --- |
| JVM → forward proxy | `ConnectException` hoặc connect timeout | Socket peer IP là proxy, proxy listener/security |
| Proxy → origin | Proxy HTTP 502/503/504 hoặc reset client connection | Proxy upstream logs, origin TCP capture |
| JVM → sidecar outbound | Local TCP success, upstream vẫn lỗi | Sidecar/mesh route, cluster, policy verdict |
| Load balancer → backend | LB tạo RST/503 khi backend stale/unhealthy | Target group health, LB logs, backend listener |

## 16. TLS: handshake fail, TLS alert và TCP RST là ba thứ khác nhau

Khi URL dùng HTTPS:

~~~text
DNS → TCP connect → TLS ClientHello/ServerHello/certificate
    → TLS authentication/ALPN → HTTP request → HTTP response
~~~

- `SSLHandshakeException: PKIX path building failed`: certificate chain/trust validation, không phải TCP connect refused.
- `SSLHandshakeException: No subject alternative DNS name matching ...`: URL hostname/SNI/certificate identity mismatch.
- `SSLHandshakeException: Received fatal alert: handshake_failure`: đối chiếu TLS version/cipher/SNI/client cert/server policy; alert có thể do bên khác gửi.
- `SSLException: Connection reset` **trong TLS handshake**: transport bị reset, có thể do proxy policy, server abort, mTLS expectation, firewall hoặc route; phải có TLS/proxy logs và packet timing.
- Một TLS alert **không đồng nhất** với TCP RST: alert là thông điệp ở giao thức TLS (được mã hóa trong nhiều phiên TLS), còn RST là cờ TCP ở transport.

### 16.1. Kiểm TLS từ đúng nguồn, giữ SNI

~~~bash
# Chỉ chạy trên endpoint HTTPS được phép; không in secrets.
openssl s_client \
  -connect payments.internal.example:8443 \
  -servername payments.internal.example \
  -verify_hostname payments.internal.example \
  -brief

# HTTP/TLS có timeout giới hạn; không -k/--insecure.
curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'remote=%{remote_ip} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s status=%{http_code}\n' \
  https://payments.internal.example:8443/health
~~~

`openssl s_client` flags khác nhau theo phiên bản, `-verify_hostname` có thể không được hỗ trợ trên bản rất cũ; xác minh kết quả chain/certificate theo trust store. `curl` có thể dùng proxy env/NO_PROXY, và `remote_ip` có thể là **proxy IP**; ghi route thực. Một HTTP 401/403 của protected health endpoint có thể chứng minh TLS/HTTP responder hoạt động, nhưng **không phải health success**.

## 17. Connection pooling, idle timeout và stale sockets

Trong production, phần lớn HTTP/JDBC traffic dùng **connection pooling**. Các timeout giữa client, proxy, LB, firewall/NAT và backend thường khác nhau:

~~~text
Java pool giữ HTTP/1.1 idle connection:     120 s
Load balancer idle timeout (ví dụ):          60 s
Firewall/NAT idle flow state (ví dụ):         75 s

T=0: request thành công, socket idle trong pool.
T=65s: LB đã đóng hoặc quên trạng thái connection.
T=70s: Java pool tái sử dụng socket tưởng còn tốt.
        Read nhận EOF/RST hoặc write nhận Broken pipe.
~~~

Các giá trị trên là **giả định**, không phải defaults cho bất kỳ product. Một `SocketException: Connection reset` có thể xuất hiện **chỉ ở request đầu tiên sau thời gian nhàn rỗi**, còn retry trên TCP connection mới thành công. Dấu hiệu này gợi ý **keep-alive / idle timeout mismatch hoặc pool validation**, nhưng vẫn cần log/capture xác nhận, không tự coi đây là root cause.

### 17.1. Những giả thuyết thực tế

- Backend/LB đóng idle connection bằng FIN, client pool chưa phát hiện và reuse: có thể gặp EOF.
- LB/firewall reset idle connection bằng RST: client gặp Connection reset.
- HTTP/2 proxy gửi GOAWAY/stream reset: thư viện có thể bọc thành protocol exception, **không phải TCP RST**.
- JVM giữ socket nhưng DNS backend đã đổi: **pooled socket** vẫn nối tới IP cũ cho đến khi close.
- NAT mapping expire; traffic tiếp theo bị drop/reset theo thiết bị.
- Server rolling restart/termination chưa drain các connections đúng, một nhóm requests giữa rollout bị reset.

### 17.2. Các biện pháp khi đã chứng minh nguyên nhân

1. Căn chỉnh **pool idle TTL/keepalive/max lifetime** so với LB/NAT idle state theo thiết kế; ưu tiên client timeout ngắn hơn thời gian proxy/LB chủ động đóng để tránh socket stale.
2. Cấu hình **connection validation/reuse strategy**, retries giới hạn có jitter, metrics để xác minh.
3. Bật **graceful drain/termination** cho server và LB rollout khi phù hợp.
4. Với write operation như `POST /charge`, yêu cầu **idempotency key**, kiểm trạng thái server trước khi retry.
5. Giám sát retry volume, p95/p99, duplicate business side effects và error rate theo idle duration; không tăng max connections vô hạn.

**Cấm “sửa” bằng cách ép `Connection: close` cho toàn bộ traffic production** khi chưa đánh giá throughput, TLS CPU, socket TIME_WAIT và tải backend; biện pháp này có thể biến lỗi lẻ thành sự cố công suất.

## 18. Phân biệt server timeout, proxy timeout và JVM timeout

~~~mermaid
flowchart LR
  C["Java client<br/>readTimeout=3s"] --> P["API gateway/proxy<br/>upstreamTimeout=2s"]
  P --> S["Backend service<br/>DB response=5s"]
  P -->|"Có thể HTTP 504 ở 2s"| C
  C -. "Nếu proxy không trả trước 3s<br/>Java read timeout" .-> C
~~~

Nếu proxy trả HTTP 504 **trước 3s**, Java client **nhận HTTP response** (status 504); không nhất thiết ném `SocketTimeoutException`. Nếu proxy không trả được gì trong 3s, Java có thể **read timeout**. Nếu proxy reset TCP, Java có thể **Connection reset**. **Cùng upstream DB chậm** có thể tạo **ba triệu chứng khác nhau** tùy ranh giới timeout và hành vi proxy.

### 18.1. Bảng so sánh sự kiện

| Client thấy | Giai đoạn chứng minh được | Server/proxy cần đối chiếu |
| --- | --- | --- |
| `SocketTimeoutException: Read timed out` | Không có bytes mong đợi đúng hạn | Server có nhận request? Có response? Proxy buffering? |
| HTTP `504 Gateway Timeout` | HTTP response đã đến client | Proxy timeout/retry, upstream latency |
| HTTP `503 Service Unavailable` | HTTP responder đã từ chối/không có upstream | LB/mesh health, backend, rate limit/policy |
| `Connection reset` | Socket bị abort ở transport/IO | Ai phát RST? Khi nào? idle vs active? |
| `SSLHandshakeException` | TLS negotiation/verification không hoàn tất | SNI/cert/CA/mTLS/TLS alert |
| `ConnectException: refused` | TCP connect chưa established | Listener/port, firewall reject, LB target |

### 18.2. Không sửa timeout cho đến khi biết deadline ở đâu

Ví dụ client tăng `readTimeout` từ 3 giây lên 30 giây sẽ khiến user request kéo dài hơn nhưng **không sửa** proxy có upstream timeout 2 giây, hoặc server không listen port. Timeout tuning chỉ phù hợp sau khi xác định **SLO, root cause, queue limits, retry budget và tác động tài nguyên**.

## 19. Mini-lab Java: tạo refused, read timeout và reset trên localhost

Lab chạy **chỉ trên 127.0.0.1**, không cần Internet, Docker, quyền admin hoặc một backend thật. Nó minh họa **giai đoạn Java nhận exception**, không giả lập TLS, HTTP, proxy hoặc sự cố cloud. Có thể sử dụng Java 11+ source-file mode hoặc biên dịch bằng `javac`.

### 19.1. Một file `SocketFailureLab.java`

~~~java
import java.io.IOException;
import java.net.ConnectException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketException;
import java.net.SocketTimeoutException;

public class SocketFailureLab {
    private static final String HOST = "127.0.0.1";

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.out.println(
                "Usage: java SocketFailureLab.java refused|read-timeout|reset");
            return;
        }
        switch (args[0]) {
            case "refused":      refused();     break;
            case "read-timeout": readTimeout(); break;
            case "reset":        reset();       break;
            default: System.err.println("Unknown mode: " + args[0]);
        }
    }

    private static InetAddress loopback() throws Exception {
        return InetAddress.getByName(HOST);
    }

    private static void refused() throws Exception {
        int port;
        // Bind port động rồi đóng listener trước khi thử connect.
        try (ServerSocket temporary = new ServerSocket(0, 1, loopback())) {
            port = temporary.getLocalPort();
        }
        try (Socket client = new Socket()) {
            client.connect(new InetSocketAddress(loopback(), port), 400);
            System.out.println("Unexpected connection: another listener?");
        } catch (ConnectException e) {
            System.out.println("EXPECTED connect error: " + e);
        } catch (SocketTimeoutException e) {
            System.out.println("Connect timeout instead: " + e);
        }
    }

    private static void readTimeout() throws Exception {
        try (ServerSocket listener = new ServerSocket(0, 5, loopback())) {
            Thread server = new Thread(() -> {
                try (Socket accepted = listener.accept()) {
                    // TCP established, không gửi byte response trong 1200 ms.
                    Thread.sleep(1200);
                } catch (Exception e) {
                    System.err.println("Lab server: " + e);
                }
            }, "lab-read-timeout");
            server.start();

            try (Socket client = new Socket()) {
                client.connect(
                    new InetSocketAddress(loopback(), listener.getLocalPort()),
                    500);
                System.out.println("TCP CONNECTED");
                client.setSoTimeout(200);
                try {
                    int result = client.getInputStream().read();
                    System.out.println("read() returned: " + result);
                } catch (SocketTimeoutException e) {
                    System.out.println("EXPECTED read timeout: " + e);
                }
            }
            server.join();
        }
    }

    private static void reset() throws Exception {
        try (ServerSocket listener = new ServerSocket(0, 5, loopback())) {
            Thread server = new Thread(() -> {
                try (Socket accepted = listener.accept()) {
                    // Abortive close: thường phát TCP RST.
                    accepted.setSoLinger(true, 0);
                } catch (IOException e) {
                    System.err.println("Lab server: " + e);
                }
            }, "lab-reset");
            server.start();

            try (Socket client = new Socket()) {
                client.connect(
                    new InetSocketAddress(loopback(), listener.getLocalPort()),
                    500);
                client.setSoTimeout(700);
                try {
                    int result = client.getInputStream().read();
                    System.out.println("read() returned: " + result);
                } catch (SocketException e) {
                    System.out.println("Likely TCP reset: " + e);
                } catch (SocketTimeoutException e) {
                    System.out.println("Timing variation: " + e);
                }
            }
            server.join();
        }
    }
}
~~~

### 19.2. Chạy và diễn giải

~~~bash
# Java 11+ source-file mode:
java SocketFailureLab.java refused
java SocketFailureLab.java read-timeout
java SocketFailureLab.java reset

# Hoặc biên dịch và chạy:
javac SocketFailureLab.java
java SocketFailureLab read-timeout
~~~

| Mode | Kết quả thường gặp | Kết luận chính xác |
| --- | --- | --- |
| `refused` | `ConnectException: Connection refused` | TCP connect đến port không còn listener, **chưa connected** |
| `read-timeout` | `TCP CONNECTED` rồi `SocketTimeoutException: Read timed out` | Kết nối đã established; client đợi byte quá 200 ms |
| `reset` | `SocketException: Connection reset` | Đầu server abort TCP; lỗi hiển thị lúc read, tùy OS |

**Giới hạn:** Chế độ `refused` có race rất nhỏ nếu process khác bind lại port động. Chế độ `reset` có thể hiện EOF/timeout/SocketException khác nhau do scheduling, buffering và OS TCP implementation; **không cam kết chuỗi lỗi tuyệt đối**. Chế độ `read-timeout` giữ server chờ 1200 ms rồi đóng, còn client đặt SO_TIMEOUT 200 ms; đây là **read timeout**, không phải connect timeout. Không dùng `setSoLinger(true, 0)` để cố gây RST trên production.

### 19.3. Quan sát loopback nếu có quyền

~~~bash
# Linux lab: giới hạn snapshot và packet count.
sudo tcpdump -i lo -nn -tttt -s 96 -c 80 \
  'host 127.0.0.1 and tcp'
~~~

`refused` thường có SYN → RST/ACK; `read-timeout` có SYN/SYN-ACK/ACK và một khoảng im lặng (không có payload), sau đó FIN khi đóng; `reset` thường thấy RST từ listener side. **Không cần thu TLS/HTTP payload** cho mục tiêu của lab.

## 20. Linux: DNS, route, listener và socket state

### 20.1. Từ phía client JVM

~~~bash
# Trên đúng host/container nguồn, chỉ đọc, nếu công cụ sẵn có.
getent ahosts payments.internal.example
dig payments.internal.example A
dig payments.internal.example AAAA
ip -br address
ip -4 route get 10.10.1.20
ip -6 route

# TCP probe giới hạn khi được cấp phép: không kiểm TLS/HTTP.
nc -vz -w 3 10.10.1.20 8443

# Socket states/metrics tại thời điểm đo:
ss -tanp
ss -tin
~~~

`getent` và `dig` có thể trả **IP mới tại thời điểm chạy**, trong khi JVM còn cache một IP cũ. Không dùng kết quả query sau sự cố làm bằng chứng Java đã connect đúng IP ấy. `nc`/`dig` không có trong mọi distroless image; không tự cài package lên production container hoặc tạo privileged debug Pod nếu chưa được cho phép.

### 20.2. Kiểm listener trên server

~~~bash
# Trên backend server có quyền đọc:
ss -ltnp

# Các trường hợp binding:
# 127.0.0.1:8443  chỉ loopback IPv4
# 0.0.0.0:8443    wildcard IPv4
# [::1]:8443      chỉ loopback IPv6
# [::]:8443       wildcard IPv6; dual-stack tùy OS/socket config
~~~

Nếu process chỉ bind `127.0.0.1:8443`, client từ máy khác gọi `10.10.1.20:8443` có thể nhận `Connection refused`. Đây là **lỗi bind/listener**, không phải luôn cloud firewall. `ss -ltnp` cho thấy trạng thái **lúc đo**, không chứng minh listener đã tồn tại tại giây lỗi trước đó; cần server startup/restart/health logs.

### 20.3. TCP states và kernel metrics

~~~bash
ss -tan
ss -ti
ip -s link
~~~

| Trạng thái/field | Có thể gợi ý | Chưa thể kết luận |
| --- | --- | --- |
| `SYN-SENT` kéo dài | TCP connect chưa hoàn tất, packet/return path | Backend app đã ngừng mà không capture |
| `ESTAB` | TCP đã established | TLS/HTTP/app thành công |
| `CLOSE-WAIT` nhiều | Peer gửi FIN, local app chưa close | Peer phát TCP RST |
| `TIME-WAIT` nhiều | Nhiều TCP active-close/short-lived | Mặc định là leak hay SYN flood |
| `retrans`/`rto` tăng | Congestion/loss/route/PMTU có thể | Chính xác lỗi thuộc hop nào |
| `Send-Q/Recv-Q` cao | Backpressure hoặc app slow read/write | DB là nguyên nhân chính |

Không thay sysctl retries, socket buffers hoặc conntrack production chỉ vì `ss` có retransmissions.

## 21. Windows: đọc DNS và TCP từ đúng JVM host

~~~powershell
# Read-only trên máy Windows nguồn đã được cấp quyền:
Resolve-DnsName -Name payments.internal.example -Type A
Resolve-DnsName -Name payments.internal.example -Type AAAA
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4

# Phép TCP kiểm tra hostname và IP, không kiểm TLS/HTTP:
Test-NetConnection -ComputerName payments.internal.example -Port 8443 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.10.1.20 -Port 8443 -InformationLevel Detailed

# Quan sát sockets và process IDs:
Get-NetTCPConnection |
  Where-Object { $_.RemotePort -eq 8443 } |
  Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,State,OwningProcess
~~~

`Test-NetConnection` tạo connection thử **riêng** và không dùng JVM DNS cache/Java proxy/SSL trust store/HTTP pool; nó chỉ là một bằng chứng TCP từ cùng host. Windows packet capture bằng `pktmon`/`netsh trace` cần session, quyền và tạo file ETL, **không phải bước đọc không tác động**. Nếu chưa được phê duyệt capture, dùng flow/server logs đang có.

## 22. Kubernetes: không lấy node test thay Pod JVM

Một Java process chạy trong Pod có thể chịu đồng thời Kubernetes Service translation, CNI/NetworkPolicy, service mesh và backend app:

~~~mermaid
flowchart LR
  JVM["JVM trong source Pod"] --> NET["Pod netns / veth"]
  NET --> POL["CNI egress + NetworkPolicy"]
  POL --> SVC["Service VIP / EndpointSlice"]
  SVC --> MESH["Proxy/mesh nếu có"]
  MESH --> DEST["Backend Pod listener"]
~~~

Sơ đồ là **logic**, không biểu thị thứ tự bất biến của netfilter/eBPF, Service DNAT hay sidecar interception. Khi bắt gói cần biết nơi CNI áp policy và NAT xảy ra **trước/sau điểm capture**.

### 22.1. Thu metadata chỉ đọc

~~~bash
kubectl config current-context

# Source/destination Pods, IP, nodes, labels:
kubectl get pods -n checkout -o wide --show-labels
kubectl get pods -n payments -o wide --show-labels

# Service port/targetPort và backend endpoints:
kubectl get svc payments -n payments -o yaml
kubectl get endpointslices -n payments \
  -l kubernetes.io/service-name=payments -o yaml

# Tất cả Kubernetes NetworkPolicies ở hai đầu:
kubectl get networkpolicy -n checkout -o yaml
kubectl get networkpolicy -n payments -o yaml
~~~

Kiểm cả **egress source** và **ingress destination** theo Pod/namespace selectors, TCP/backend targetPort, CNI policy support. Kubernetes NetworkPolicy chuẩn thường **drop packet**, không trực tiếp tạo HTTP 403; mesh/proxy có thể trả 503 khi cluster upstream không có backend. Một Service không có endpoint có thể biểu hiện reset/timeout/reject khác nhau theo implementation; không giả định class exception cố định.

### 22.2. Test đúng Pod có lỗi nếu được phép

~~~bash
# Thay Pod và container bằng giá trị đã xác minh.
kubectl exec -n checkout pod/checkout-api-1 -c app -- \
  getent ahosts payments.payments.svc.cluster.local

kubectl exec -n checkout pod/checkout-api-1 -c app -- \
  nc -vz -w 3 payments.payments.svc.cluster.local 8443
~~~

`kubectl exec` chỉ phù hợp khi image **đã có công cụ** và người vận hành được cấp quyền. Không tự tạo privileged debug container trên production. Nếu cần chẩn đoán theo một Pod/node, hãy chọn **đúng source Pod** ghi trong exception logs, không chỉ deployment bất kỳ.

### 22.3. Service VIP và Pod IP không phải cùng phép thử

| Test | Kết quả | Hướng kiểm |
| --- | --- | --- |
| TCP tới backend Pod IP:8443 PASS | Listener trực tiếp reachable | Chưa chứng minh Service translation/mesh route |
| TCP tới Service VIP:443 FAIL | Chặng Service port/path khác | `port` vs `targetPort`, EndpointSlice, NAT/CNI/policy |
| DNS tên Service trả đúng ClusterIP | Phân giải được Service name | Chưa chứng minh backend Ready |
| HTTP Service trả 503 | Một HTTP responder đang lỗi | Gateway/mesh health, backend/proxy |
| Chỉ một source Pod thất bại | Có thể source policy/node/sidecar/pool | So Pod identity, node, chosen IP, logs |

Nếu muốn so HTTPS direct backend với Service, phải giữ **Host/SNI đúng** và chọn đúng backend targetPort; nếu không, một TLS certificate failure có thể bị nhận nhầm thành mạng lỗi.

## 23. Packet capture: biến exception thành TCP evidence

### 23.1. Bắt gói giới hạn tại interface/hop được phép

~~~bash
# Minh họa trên Linux; thay interface, remote IP và port thực.
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 150 \
  'host 10.10.1.20 and tcp port 8443'

# Chỉ khi cần so DNS và TCP:
sudo tcpdump -i eth0 -nn -tttt -s 160 -c 100 \
  '(tcp port 8443 or udp port 53 or tcp port 53)'
~~~

Trên Kubernetes overlay, capture physical `eth0` của node có thể thấy **outer VXLAN/Geneve**, không thấy inner Pod IP. `-i any` có thể lặp packets; eBPF drop trước điểm capture có thể khiến không thấy gói. Offloads TSO/GSO/GRO có thể làm packet size/checksum khác wire. **Không tự tắt offload production** để khớp output Wireshark.

### 23.2. Ba trace mẫu

~~~text
CASE A — REFUSED:
10:00:00.001  10.10.2.30:52340 → 10.10.1.20:8443  SYN
10:00:00.002  10.10.1.20:8443 → 10.10.2.30:52340  RST,ACK
Java: ConnectException: Connection refused.

CASE B — TCP CONNECT TIMEOUT:
10:01:00.001  10.10.2.30:52341 → 10.10.1.20:8443  SYN
10:01:01.001  10.10.2.30:52341 → 10.10.1.20:8443  SYN retrans
10:01:03.001  10.10.2.30:52341 → 10.10.1.20:8443  SYN retrans
Java: connect timed out (class tùy API/OS).

CASE C — ESTABLISHED THEN RESET:
10:02:00.001  10.10.2.30:52342 → 10.10.1.20:8443  SYN
10:02:00.003  10.10.1.20:8443 → 10.10.2.30:52342  SYN,ACK
10:02:00.004  10.10.2.30:52342 → 10.10.1.20:8443  ACK
10:02:00.010  10.10.2.30:52342 → 10.10.1.20:8443  request bytes
10:02:00.020  10.10.1.20:8443 → 10.10.2.30:52342  RST
Java: SocketException: Connection reset.
~~~

Đây là **trace minh họa**, không phải một lần đo thật. Một packet RST quan sát phía client **không chứng minh app backend tạo RST**; NAT, proxy, LB hoặc firewall có thể gửi nó. Cần ghi hướng RST, tuple **trước/sau NAT**, seq/ack nếu được phép, timestamps và capture points. Nếu client **read timeout trước**, rồi tự đóng/abort socket, một RST từ **client→server** có thể là **hậu quả timeout**, không phải nguyên nhân.

### 23.3. Wireshark display filters

~~~text
# TCP SYN mở connection:
tcp.flags.syn == 1 && tcp.flags.ack == 0

# TCP RST:
tcp.flags.reset == 1

# RST trên TCP port 8443:
tcp.port == 8443 && tcp.flags.reset == 1

# Wireshark retransmission heuristic:
tcp.analysis.retransmission

# DNS:
dns
~~~

Đọc theo `tcp.stream` và TCP 5-tuple. Wireshark có thể đánh dấu retransmission do thiếu packets trong capture hoặc reordering; **không lấy một nhãn làm bằng chứng đường mạng mất gói**.

### 23.4. So hai đầu khi có điều kiện

| Client capture | Server/proxy evidence | Giả thuyết ưu tiên |
| --- | --- | --- |
| SYN retrans, không SYN/ACK | Server không thấy SYN | Route/SG/CNI/VPN/drop trước đích |
| SYN retrans, không SYN/ACK | Server nhận SYN và gửi SYN/ACK | Return path/NAT/ACL hoặc điểm capture |
| SYN → RST/ACK | Không có listener | Closed port/firewall reject |
| Established → RST | Server app log abort/rollout | Server termination/close semantics |
| Established → RST | Proxy log idle timeout/upstream failure | LB/proxy/pool reuse |
| Established, read timeout | Server xử lý request chậm | Server queue/DB/GC/lock, response deadline |
| Established, read timeout | Server đã gửi response | Return path hoặc proxy buffering, check capture |

Ghép **request ID**, retry attempt, TCP tuple, NAT mapping, UTC time và đúng log của gateway/proxy/backend. Packet capture không đủ để tự xác minh TLS certificate, HTTP authorization hoặc DB latency.

## 24. Quan sát JVM: thread, pool, GC và application timing

Khi Java nhận read timeout, “mạng lỗi” chỉ là **một giả thuyết**. Server có thể đang queue requests vì thread pool đầy, DB pool chờ, GC pause, lock contention hoặc downstream chậm; client cũng có thể thiếu threads để xử lý response. Kết hợp **application metrics và JVM telemetry** với TCP timing.

### 24.1. Bộ chỉ số nên có

| Mảng | Chỉ số/quan sát | Vì sao liên quan |
| --- | --- | --- |
| Java client HTTP pool | active/idle/pending, max connections, keepalive age | Pending lease và socket stale có thể che connect/read cause |
| Java server thread pool | active threads, queue length, rejected tasks | TCP có thể established nhưng HTTP chưa được xử lý |
| Event loop Netty/Reactor | Event-loop delay, blocking calls, pending tasks | I/O event không được xử lý đúng hạn dù network có packet |
| JVM GC/CPU | GC pauses, CPU throttling, safepoint time | Response/read callback trễ, app stall |
| DB pool | Active/idle/wait time, leaked connections | Server latency do DB acquisition, không phải DNS/TCP |
| Proxy/LB | upstream connection errors, idle closes, 502/503/504 | Tách proxy reset/timeout khỏi backend |
| Kubernetes | restarts, readiness, endpoint changes, rollout | Backend mất listener/route tạm thời |
| TCP | SYN retrans, RTT/RTO, RST/FIN direction | Phân biệt lỗi vận chuyển với ứng dụng |

### 24.2. Java thread dump — đọc có kiểm soát

~~~bash
# Chỉ với đúng PID JVM và quyền quản trị, JDK tools đã có.
# Thread dump có thể chứa tên thread, stack frames và data nhạy cảm.
jcmd <JVM_PID> Thread.print
~~~

**Không chạy nguyên lệnh với ký hiệu `<JVM_PID>`**; thay bằng PID đúng. Thread dump/attach có thể gây overhead tạm thời, cần tuân theo production diagnostics policy; lệnh đọc stack **không có nghĩa hoàn toàn không tác động**. Khi không đủ quyền/phiên bản JDK không hỗ trợ attach, ưu tiên metrics/APM đã có.

Tìm dấu hiệu:

- Client threads đang chờ pool acquisition hơn là network connect.
- Nhiều threads ở `SocketInputStream.read`/`SSLSocketInputRecord.read` nhưng chưa phân biệt TLS hay HTTP.
- Server request threads bị block trong DB driver, lock, I/O downstream.
- Netty event-loop bị code blocking, queue saturated.
- Thread dump chụp **một thời điểm** không chứng minh trạng thái trong suốt thời gian timeout; cần multiple safe samples/APM traces khi được phép.

### 24.3. Cẩn trọng với debug logs và Flight Recorder

JDK có `javax.net.debug` cho TLS và Java Flight Recorder (JFR) cho các events runtime; tuy hữu ích, **bật debug logging/JFR recording là thao tác thay đổi hoạt động quan sát**, có thể tăng overhead, in thông tin chứng thư, hostname hoặc headers. Không tự bật `-Djavax.net.debug=all` hoặc `jcmd JFR.start` trên production; chỉ thu sau approval, với phạm vi, thời lượng, retention và redaction.

**Đặc biệt tránh** chia sẻ tràn lan output `jcmd VM.system_properties` hoặc environment dump, vì có thể chứa mật khẩu/connection string, token và URL nội bộ. Thu metrics được xác định trước và redact.

### 24.4. Ephemeral port exhaustion và file descriptor leak

Rất nhiều short-lived TCP connects có thể tạo nhiều `TIME-WAIT`, tiêu tốn ephemeral ports, FD hoặc state ở NAT. Kết quả có thể là `BindException: Cannot assign requested address`, `SocketException: Too many open files`, connection delays hoặc failures trong vài nguồn, **không nhất thiết là ConnectException refused từ backend**. Kiểm client socket count, connection pool stats, OS limits và network NAT/conntrack telemetry. **Không mở rộng ephemeral port range/sysctl bừa** trước khi tìm connection leak/thiết kế pooling.

## 25. Mười tình huống chẩn đoán từ lỗi Java

### Tình huống A — `ConnectException: Connection refused` sau rollout

**Triệu chứng:** Sau deploy, mọi request từ checkout tới payments Pod mới lỗi nhanh `Connection refused`; Pod cũ hoạt động.

**Bằng chứng:** DNS/Service phân giải đúng, EndpointSlice có Pod mới ở port 8443; `ss -ltnp` trong Pod mới chỉ listen `127.0.0.1:8443`, không bind Pod IP. Capture client SYN → RST/ACK; Java stack ở `connect0`.

**Kết luận:** **Backend listener bind sai** là nguyên nhân phù hợp, không phải read timeout. Đề xuất điều chỉnh bind address theo policy/triển khai được phê duyệt, kiểm HTTPS và readiness trên Pod IP, không mở firewall toàn subnet.

### Tình huống B — `Connect timed out` chỉ qua VPN/hybrid route

**Triệu chứng:** Java Socket.connect(timeout=2000) tới `10.80.12.45:443` hết khoảng 2 giây và ném `SocketTimeoutException: Connect timed out`; DNS private A đúng.

**Bằng chứng:** Route lookup cho remote IP chọn local Wi-Fi/không có tunnel prefix `10.80.0.0/16`; client capture thấy SYN retrans không SYN/ACK; server ở DC không thấy SYN.

**Kết luận:** **Route/tunnel policy thiếu** hoặc ACL theo đường source, không phải server xử lý HTTP chậm. Đưa prefix/route đúng vào change review với network team, không tăng read timeout.

### Tình huống C — `Read timed out` do backend chờ DB

**Triệu chứng:** TCP/TLS thành công; Java HTTP client read timeout 3 giây khi gọi `GET /orders`. Có request ID tương ứng tại backend.

**Bằng chứng:** Server access log nhận request lúc 10:00:00.100, DB pool wait 2.5s và query 2.0s, server bắt đầu gửi HTTP 200 lúc 10:00:04.600. Client timeout lúc 10:00:03.100; packet capture TCP established, không có response payload trước deadline.

**Kết luận:** **Backend latency/DB pool contention** vượt client read budget; không có chứng cứ DNS hay TCP connect lỗi. Cần xử lý năng lực/queue/DB query, điều chỉnh deadline theo SLO khi phù hợp, tránh chỉ tăng timeout.

### Tình huống D — Reset ở request đầu sau 60 giây idle

**Triệu chứng:** Request đầu tiên sau một phút idle báo `SocketException: Connection reset`; retry ngay lập tức trên fresh socket thành công.

**Bằng chứng:** Java pool giữ idle sockets 120s; LB idle close khoảng 60s theo chính sách; trace client reuse TCP tuple cũ rồi nhận RST, LB logs khớp close reason. Active traffic trên socket mới không lỗi.

**Kết luận:** **Stale connection reuse/idle timeout mismatch** rất phù hợp. Sau phê duyệt, căn pool max idle lifetime/validation với LB, nghiệm thu after-idle requests và retry budgets; không tắt pooling toàn hệ thống.

### Tình huống E — Lỗi TLS do client không gửi mTLS

**Triệu chứng:** TCP probe `nc` đến 8443 PASS nhưng Java HTTPS báo `SSLHandshakeException` hoặc `SSLException: Connection reset` ngay khi TLS handshake.

**Bằng chứng:** Server/proxy yêu cầu mutual TLS client certificate; Java client không có keystore/certificate hoặc SNI không đúng. Proxy TLS log ghi handshake reject; capture thấy TCP established rồi TLS alert hoặc RST.

**Kết luận:** **TLS identity/handshake mismatch**, không phải ConnectException hay IP route lỗi. Xác minh trust store, client cert, hostname/SNI và policy; không tắt hostname verification hoặc chuyển mTLS sang plaintext.

### Tình huống F — Một A/AAAA đích lỗi, có client thành công

**Triệu chứng:** 30% Java connects refused hoặc timeout, còn lại thành công. `payments.internal.example` trả nhiều IP và có rollout DNS.

**Bằng chứng:** Client logs/connection metrics chỉ ra fail khi chọn `10.10.1.21`, healthy khi chọn `10.10.1.20`; JVM DNS cache và resolver answers khác tại từng timestamp; Pod/backend .21 thiếu listener hoặc unreachable IPv6.

**Kết luận:** **DNS pool/backend health mismatch hoặc IP-family routing**, cần so Pod/EndpointSlice/DNS records và actual chosen IP, không quy tất cả clients cho timeout setting.

### Tình huống G — `HttpConnectTimeoutException` vs `HttpTimeoutException`

**Triệu chứng:** JDK `HttpClient` ghi `HttpConnectTimeoutException` khi connect tới một AZ lỗi; request khác dùng pooled connection báo `HttpTimeoutException` khi response chậm.

**Bằng chứng:** New connection attempt SYN không được SYN/ACK trong connect budget; reused connection ở luồng kia đã TCP established, application/server request chậm hơn overall request timeout.

**Kết luận:** Cùng thư viện Java nhưng **hai giai đoạn lỗi**: connect mới vs deadline request/response. Cần instrument connection reused/new và actual remote IP; không sửa một timeout tham số để chữa cả hai.

### Tình huống H — HikariPool chờ connection hết hạn

**Triệu chứng:** `SQLTransientConnectionException: HikariPool - Connection is not available, request timed out after 30000ms`.

**Bằng chứng:** Pool max=20, active=20, pending tăng; DB driver chưa tạo TCP connect mới trong cửa sổ đo; server thread dumps cho thấy transaction giữ connections lâu.

**Kết luận:** **Pool acquisition timeout** có thể do app/DB capacity/connection leak, chưa chứng minh `java.net.ConnectException`. Tối ưu ownership/transaction time và metrics trước khi tăng max pool.

### Tình huống I — HTTP 504 từ gateway bị ghi thành “socket timeout”

**Triệu chứng:** Ứng dụng log `Payment upstream timeout`, nhưng root trace cho thấy Java nhận `HttpResponse.statusCode() == 504`, không có `SocketTimeoutException`.

**Bằng chứng:** Gateway access log ghi upstream timeout 2s và trả HTTP 504, client receive headers sau 2.1s; Java read deadline 5s không hết. Backend cũng có slow DB queries.

**Kết luận:** **Gateway timeout/HTTP response**, không phải TCP client connect/read timeout. Điều tra gateway upstream deadline và backend latency, không đổi client `connectTimeout`.

### Tình huống J — Server thấy RST do client tự abort sau timeout

**Triệu chứng:** Server logs báo “Connection reset by peer”, nhóm backend cho rằng network chặn và gửi RST.

**Bằng chứng:** Client JVM read timeout sau 3s và đóng socket; capture ở server thấy **RST từ client IP** ngay sau mốc timeout, trong khi server đang chuẩn bị response ở 5s. Client logs ghi `SocketTimeoutException` **trước** server error.

**Kết luận:** Reset ở server là **hậu quả client hủy kết nối**, còn điểm đầu tiên khác mong đợi là latency/deadline phía client/ứng dụng. Ghép clocks và request ID trước khi truy trách nhiệm RST cho network.

### 25.1. Bảng tổng hợp nguyên nhân và hành động

| Ca | Java/HTTP symptom | Bằng chứng phân định | Lớp cần xử lý |
| --- | --- | --- | --- |
| A | ConnectException refused | SYN→RST, listener bind loopback | Backend listener |
| B | Connect timeout | SYN retrans, route không qua VPN | IP route/ACL |
| C | Read timeout | TCP/TLS OK, DB pool chậm | Backend/DB latency |
| D | Connection reset sau idle | Reused stale socket, LB idle close | Pool/LB config |
| E | SSLHandshakeException/reset | TLS cert/mTLS/SNI reject | TLS policy |
| F | Intermittent refused/timeout | Chosen IP khác nhau, một endpoint lỗi | DNS/endpoint health |
| G | HttpConnectTimeout vs HttpTimeout | New vs pooled connection | HTTP client timeout semantics |
| H | Hikari acquisition timeout | Pending pool, không TCP attempt mới | DB connection pool |
| I | HTTP 504 | Gateway gửi HTTP response | Gateway/upstream |
| J | Server sees reset | Client read timeout rồi abort | Client deadline/backend latency |

## 26. Cây quyết định: từ Java exception đến ranh giới đầu tiên lỗi

~~~mermaid
flowchart TD
  A["Java request thất bại"] --> B["Chốt request ID, UTC, target actual IP:port, proxy, retries"]
  B --> C{"Đã phân giải DNS?"}
  C -->|"UnknownHost/Unresolved"| D["DNS/JVM cache/A-AAAA/resolver/search/proxy"]
  C -->|"Có"| E{"Đã TCP established?"}
  E -->|"Không"| F{"SYN→RST hay SYN retrans?"}
  F -->|"SYN→RST"| G["Connect refused: listener, port, firewall REJECT, LB"]
  F -->|"SYN retrans"| H["Connect timeout: route, SG/NACL/CNI/VPN, return path"]
  E -->|"Có"| I{"TLS handshake completed?"}
  I -->|"Không"| J["TLS cert/SNI/CA/mTLS/alert hoặc TCP reset"]
  I -->|"Có / không TLS"| K{"Có HTTP response?"}
  K -->|"Có 4xx/5xx"| L["Application/proxy/gateway HTTP status và request ID"]
  K -->|"Không"| M{"Read timeout, RST, FIN/EOF?"}
  M -->|"Read timeout"| N["Client deadline, server queue/DB, packet return path"]
  M -->|"RST"| O["RST sender, connection pooling, LB idle, abort"]
  M -->|"FIN/EOF"| P["Normal close vs premature protocol EOF"]
  D --> Q["Ghép client/server/proxy metrics và capture"]
  G --> Q
  H --> Q
  J --> Q
  L --> Q
  N --> Q
  O --> Q
  P --> Q
  Q --> R["Sửa nguyên nhân hẹp, approval/rollback, positive + negative tests"]
~~~

**Không bắt đầu bằng exception class duy nhất.** Trong nhiều ứng dụng, `PaymentRequestException`/`CompletionException`/`ExecutionException` là wrapper, và client có thể retry; cần truy từ **root cause, phase, remote tuple và attempt**. Nếu có HTTP response 504, lớp network client có thể đã hoàn thành truyền nhận HTTP dù business request thất bại.

### 26.1. Một bảng “nhìn log rồi hỏi đúng câu”

| Log/exception thấy đầu tiên | Câu hỏi ưu tiên | Bằng chứng mạnh |
| --- | --- | --- |
| `UnknownHostException` | Hostname thực, DNS view/JVM cache nào? | DNS query/Rcode, actual name/IPs |
| `ConnectException: refused` | Endpoint nào gửi RST/không listen? | SYN→RST, listener/server rollout |
| `SocketTimeoutException: Connect timed out` | SYN/SYN-ACK đi đâu? | SYN retrans + route/firewall counters |
| `ConnectException: Connection timed out` | OS/API timeout tại TCP connect? | Connect stack frame, SYN retrans, elapsed |
| `SocketTimeoutException: Read timed out` | Request đã gửi và server có nhận không? | TCP/TLS established, app/proxy logs |
| `SocketException: Connection reset` | RST phát khi nào và hướng nào? | Two-sided capture + idle/pool/abort logs |
| `EOFException` | FIN đóng bình thường hay response incomplete? | FIN vs RST, bytes/frame length |
| `SSLHandshakeException` | SNI/certificate/CA/mTLS/TLS mode? | TLS alerts, proxy/server SSL logs |
| `HttpConnectTimeoutException` | New TCP attempt thực hay proxy connect? | JDK client phase, selected IP, SYNs |
| `HttpTimeoutException` | Deadline nào của request đã hết? | Overall request time, pool/retry timing |
| HTTP 504 từ proxy | Proxy đã trả response hay Java timeout? | Response code + gateway log upstream timeout |
| Hikari pool timeout | Pending pool/active connections, có SYN mới? | Pool metrics/DB queries, thread dump |

## 27. Bài tập đọc log và packet trace (28 câu có đáp án)

Các tình huống dưới đây là **mô phỏng**. Mỗi câu yêu cầu phân loại **giai đoạn lỗi**, bằng chứng tiếp theo và hành động an toàn — không tự mở firewall hoặc reset service.

### 27.1. Phân biệt exception class

**Câu 1.** `ConnectException: Connection refused` xuất hiện sau 8 ms, client TCP SYN tới `10.10.1.20:8443` nhận RST/ACK ngay. Có thể suy server đã xử lý HTTP không?

*Đáp án:* Không. TCP connect **chưa established**, không có HTTP request hợp lệ trên kết nối này. Cần kiểm listener/port/bind, host firewall REJECT, LB/mesh gateway RST, actual source of reset.

**Câu 2.** `SocketTimeoutException: Connect timed out` xuất hiện tại `Socket.connect(remote, 2000)` và SYN retrans được quan sát. Có nên tăng `setSoTimeout` không?

*Đáp án:* Không. `setSoTimeout` giới hạn **blocking read**, còn failure nằm ở **TCP connect**. Kiểm route, return path, SG/NACL/CNI/VPN và chosen IP.

**Câu 3.** `ConnectException: Connection timed out: connect` có thể xảy ra không, hay mọi connect timeout đều phải là `SocketTimeoutException`?

*Đáp án:* Có thể xảy ra tùy OS/JDK/Java API, đặc biệt connect không explicit timeout. Dựa **message/phase/elapsed/SYN** thay vì class duy nhất.

**Câu 4.** Java socket `connect()` thành công, `read()` sau 3s ném `SocketTimeoutException: Read timed out`. Server có chắc chưa nhận request không?

*Đáp án:* Chưa chắc. Request có thể đang queue/xử lý, TLS handshake còn chờ, packet response mất hoặc proxy buffering. Kiểm client write/flush và server request ID.

**Câu 5.** `SocketException: Connection reset` là packet TCP FIN hay RST?

*Đáp án:* Thường là **TCP RST/abort** đối với socket đã connected, nhưng exception bọc/OS có thể khác. FIN đóng có trật tự thường dẫn tới EOF (`read()==-1`), có thể thành `EOFException` nếu framing thiếu dữ liệu.

**Câu 6.** Java `InputStream.read()` trả `-1` sau server gửi FIN. Có nên log thành “Connection reset by peer”?

*Đáp án:* Không. `-1` là EOF; cần xem protocol/app có mong đợi thêm bytes hay không. FIN khác RST.

**Câu 7.** `SocketException: Broken pipe` xuất hiện khi upload lớn. Có phải backend không listen?

*Đáp án:* Không. Thường là **write trên kết nối đã đóng/bị hỏng**; kiểm peer/proxy close, request size, idle timeout, client write behavior và TCP capture, không quy thẳng cho bind/listener.

**Câu 8.** `UnknownHostException` và `ConnectException` ở hai requests khác nhau có cùng giai đoạn không?

*Đáp án:* Không. `UnknownHostException` liên quan **DNS resolution**, còn `ConnectException` liên quan **TCP connect**. Nếu client dùng proxy remote DNS, cần xác định ai đang resolve.

**Câu 9.** `SSLHandshakeException: PKIX path building failed` xảy ra sau SYN/SYN-ACK/ACK. Đầu tiên phải mở TCP/443 thêm không?

*Đáp án:* Không. TCP đã established; kiểm certificate trust chain, SNI, URL hostname, trust store, clock và TLS inspection.

**Câu 10.** JDK 11+ `HttpConnectTimeoutException` có phải là `SocketTimeoutException` không?

*Đáp án:* Không phải cùng class trực tiếp; `HttpConnectTimeoutException` là **subclass của `HttpTimeoutException`**, dùng bởi JDK HTTP Client. Hai exception có thể phản ánh cùng pha TCP connect timeout tùy API.

### 27.2. Timeout, pool và retry

**Câu 11.** `Socket.setSoTimeout(2000)` có giới hạn tổng thời gian HTTP streaming 2s không?

*Đáp án:* Không mặc định. Với blocking socket, thường là **per-read wait**; stream nhận byte thường xuyên có thể vượt 2s tổng. Cần overall deadline ở client/framework.

**Câu 12.** JDK `HttpClient.Builder.connectTimeout=2s` nhưng request reused HTTP/2 connection chờ 6s rồi fail. Có phải JDK bỏ qua cấu hình sai?

*Đáp án:* Không nhất thiết. Reuse connection **không cần TCP connect mới**, nên connect timeout không áp như fresh connect; kiểm request-level timeout, stream state và proxy/backend.

**Câu 13.** HikariPool báo “Connection is not available, request timed out after 30000ms”. Đó là SYN timeout 30s?

*Đáp án:* Không có căn cứ. Thường là **pool lease/acquisition timeout**. Kiểm active/idle/pending metrics, connection leaks, DB query latency và driver cause.

**Câu 14.** Client timeout sau 2s, server hoàn tất `POST /charge` sau 3s. Có thể retry POST ngay không?

*Đáp án:* Không retry mù quáng. Server có thể đã **commit** giao dịch. Cần idempotency key, API semantics và kiểm trạng thái operation/request ID.

**Câu 15.** Java pool idle timeout 120s, LB idle timeout 60s, reset chỉ ở request sau 70s idle. Giả thuyết?

*Đáp án:* **Stale pooled socket/idle mismatch** rất phù hợp; kiểm LB logs, TCP tuple/RST direction và reuse event. Điều chỉnh keepalive/lifetime/validation theo change review.

**Câu 16.** `connectTimeout=1500ms` nhưng total elapsed 8s dù không retry. Tại sao?

*Đáp án:* DNS resolution có thể diễn ra **trước `Socket.connect`**; pool lease, TLS, write/read và framework overhead có thể không thuộc connect budget. Ghi timings từng phase và library.

**Câu 17.** Client nhận HTTP 504 ở 2.1s, `readTimeout=5s`. Có nghĩa SocketTimeoutException đã xảy ra không?

*Đáp án:* Không. HTTP 504 là **response từ gateway/proxy** đã đến client; cần xem gateway upstream timeout/DB latency, không đồng nhất status 504 với Java socket exception.

**Câu 18.** Retry attempt #1 connect timeout, #2 read timeout, #3 HTTP 200. Có được coi chỉ một “HTTP 200 success” không?

*Đáp án:* Business request cuối có thể thành công, nhưng cần ghi **ba attempts**, time/error budget, backend side effects và retry inflation. Với mutation requests, một attempt trước có thể đã xử lý nghiệp vụ.

### 27.3. Packet capture, Kubernetes và nguyên nhân thật

**Câu 19.** Client capture thấy SYN retrans, server capture không thấy SYN. Có thể nói chắc server quá tải không?

*Đáp án:* Không. Ưu tiên route/SG/CNI/VPN/firewall trước server, đúng capture point/filter và NAT mapping. Server overload là giả thuyết chưa được chứng minh.

**Câu 20.** Client SYN retrans, server có nhận SYN và gửi SYN/ACK. Khả năng nào cần kiểm?

*Đáp án:* **Return path**, firewall/NACL, NAT, asymmetric routing hoặc capture gaps; không chỉ xem source→destination route.

**Câu 21.** Server capture thấy RST từ IP client **sau** client `Read timed out` 3s. Server có phải thủ phạm RST?

*Đáp án:* Không. Client có thể đóng/abort socket sau timeout. So UTC timestamps, TCP tuple và request lifecycle; RST phía server thấy có thể là hậu quả client cancellation.

**Câu 22.** TCP probe từ node Kubernetes PASS, Pod JVM bị `ConnectException`. Nên điều tra đâu?

*Đáp án:* **Pod network namespace, egress NetworkPolicy, Service targetPort/EndpointSlice, CNI, sidecar/mesh, chosen IP**. Node probe không đại diện Pod.

**Câu 23.** JVM gọi FQDN có hai A records; một IP không listen. `nslookup` sau incident chỉ trả IP tốt. Có kết luận cả hai lúc trước đều tốt không?

*Đáp án:* Không. JVM/OS DNS caches và DNS rollout khác thời điểm. Cần **chosen IP tại lỗi** và DNS answer có timestamp.

**Câu 24.** TCP `nc` tới HTTPS port 8443 PASS nhưng Java báo TLS handshake error. Có nên chỉnh NetworkPolicy?

*Đáp án:* Không có bằng chứng. TCP reachability có, kiểm SNI, SAN, CA, mTLS, TLS versions và proxy termination.

**Câu 25.** Java app gặp `Connection reset` lúc 2 MB vào upload, gateway log báo request body limit. Lớp nguyên nhân?

*Đáp án:* Gateway/application policy hoặc proxy body handling, không phải TCP connect. Kiểm HTTP `413 Payload Too Large` hoặc proxy reset behavior, limits và request path.

**Câu 26.** `ss -ltnp` bây giờ thấy listener, có chứng minh nó đã listen lúc 10 phút trước bị refused không?

*Đáp án:* Không. Cần startup/restart/health logs, deployment timeline và packet capture đúng cửa sổ lỗi.

**Câu 27.** HTTP/2 có stream reset frame, có luôn `tcp.flags.reset=1` không?

*Đáp án:* Không. HTTP/2 `RST_STREAM` là **frame L7** trên TCP connection còn có thể đang mở; khác TCP RST flag. Đọc HTTP/2/proxy logs và exception wrapper.

**Câu 28.** Khi nào được thay read timeout/connection pool/firewall production?

*Đáp án:* Khi đã xác định phase/endpoint/reset direction, có metrics/capture/log cùng request, đánh giá SLO, retry/idempotency, owner, change approval, rollback và positive/negative security tests.

## 28. Runbook thực địa 16 bước từ exception đến root cause

1. **Chốt yêu cầu:** loại operation (GET/POST/JDBC/gRPC), request/trace ID, UTC timestamp, client thread, service URL, protocol (TCP/TLS/HTTP/2), source workload/Pod/node.
2. **Thu exception chain nguyên vẹn:** class, message, tất cả `Caused by`, stack frame gần `connect/read/write/TLS/pool`, timeout elapsed và retry attempt. Không log secrets.
3. **Xác định thư viện và API version:** `Socket`, JDK `HttpClient`, Apache 4/5, OkHttp, Netty/Reactor, gRPC, JDBC. Map connect/read/response/pool/request timeout theo **semantics bản đó**, không theo tên config chung.
4. **Xác định DNS và địa chỉ thực:** FQDN, A/AAAA/JVM cache, chosen remote IP:port, HTTP proxy/mesh, address family và DNS resolution timing.
5. **Chốt status của TCP connect:** SYN/SYN-ACK/ACK, SYN→RST/ACK, SYN retrans, listener/backend readiness và route source/destination; không nhầm connectTimeout với readTimeout.
6. **Kiểm network path:** DNS IP route, remote IP route, SG/NACL/firewall/VPN, Kubernetes CNI egress+ingress, Service/EndpointSlice, NAT/return path.
7. **Nếu TCP chưa established:** đối chiếu `ConnectException refused` với RST/listener hoặc `Connect timed out` với missing SYN/ACK; không dùng HTTP app latency để giải thích trước khi có kết nối.
8. **Nếu TCP established:** kiểm TLS handshake/ALPN/SNI/certificate, proxy CONNECT, upstream mTLS; TLS alert khác TCP reset.
9. **Nếu TLS xong hoặc plaintext:** kiểm client write/flush, server accept/request ID, HTTP response status; nếu có HTTP 503/504 thì đã có HTTP responder.
10. **Nếu read timeout:** ghép backend queue/DB/GC/thread pool, proxy timeout/buffering, return path và connection timeout budget.
11. **Nếu reset:** xác định TCP RST direction/timestamp/issuer hop, stale pool/idle, server restart/abort, LB/firewall policy và client cancellation.
12. **Nếu FIN/EOF:** xác định expected close vs premature protocol framing; phân biệt HTTP/2 stream reset với TCP RST.
13. **Xác minh tài nguyên JVM:** HTTP/JDBC pool active/idle/pending, GC/CPU, thread pool/event loop, ephemeral ports, FD và retries, không tự restart process.
14. **Loại giả thuyết cạnh tranh:** dùng một healthy control endpoint, cùng source + protocol + thời gian, so backend/IP khác, không quét rộng ngoài phạm vi.
15. **Đề xuất thay đổi nhỏ nhất:** listener/bind, route/ACL, TLS trust/SNI, backend capacity, pool lifetime, timeout budget hoặc retry idempotency; có owner, approval, rollback.
16. **Nghiệm thu theo pha:** DNS→TCP→TLS→HTTP và business result, trên nhiều source/addresses nếu cần; kiểm error rates, response latency, connection pooling và negative security tests.

### 28.1. Lựa chọn “bước tiếp theo” theo dấu hiệu

| Dấu hiệu hiện tại | Bước ưu tiên có giá trị phân định cao |
| --- | --- |
| Refused từ một IP duy nhất | Kiểm listener/bind của đúng backend và SYN→RST source |
| Connect timeout ở một subnet | Kiểm route/firewall/drop + capture hai đầu |
| Read timeout sau release | So server request IDs/queue/DB latency và response write |
| Reset sau khoảng idle cố định | So client pool TTL với LB/NAT idle logs |
| TLS handshake error | SNI/certificate/CA/mTLS/ALPN, server TLS alert |
| Hikari connection timeout | Pool metrics/connection leaks/slow transactions |
| Browser/curl thành công, Java fail | Java proxy/JVM DNS/trust store/library/reuse khác |
| Chỉ gRPC fail | gRPC status/deadline, HTTP/2 streams và proxy behavior |

### 28.2. Những phép thử nên tránh khi chưa được ủy quyền

- Tự đổi `Socket.setSoTimeout(0)` (vô hạn) hoặc tăng tất cả timeout lên hàng phút để “thấy server sẽ làm gì”.
- Tắt hostname verification/certificate chain validation để thử TLS.
- Tắt connection pooling toàn cụm, đổi kernel sysctls, xóa conntrack hoặc mở firewall `0.0.0.0/0`.
- Khởi động lại toàn bộ server/Pod trước khi thu listener state, DNS cache, pool stats và timeline.
- Bắt packet toàn node với payload TLS/app secrets hoặc chạy privileged debug container không được phép.
- Retry mutation operations không có idempotency key; gây duplicate payments/orders.

## 29. Sửa lỗi có kiểm soát: phân nhóm biện pháp theo bằng chứng

| Nguyên nhân đã có chứng cứ | Biện pháp sau phê duyệt | Kiểm chứng và rủi ro |
| --- | --- | --- |
| Backend không listen trên Pod IP:port | Sửa bind/config/listener/startup readiness | TCP connect PASS đúng IP, không mở listener trái phép |
| Service targetPort/EndpointSlice sai | Sửa Service selector/port hoặc Pod readiness | Route Service VIP→backend đúng; không mở nhầm workload |
| Firewall/route DROP SYN/SYN-ACK | Sửa prefix/rule đúng source/destination/protocol/port | TCP handshake mới PASS, negative network access vẫn denied |
| DNS/JVM cache trỏ backend cũ | Sửa discovery/source of truth và cache lifecycle | Actual chosen IP đúng, không gây DNS load/loop |
| TLS CA/SNI/mTLS mismatch | Sửa trust/config/identity đúng policy | TLS verify PASS; plaintext/unauthorized client vẫn fail |
| Backend DB pool/queue latency | Tối ưu capacity/query/worker concurrency | Server p95/p99 giảm, không thổi phồng queue |
| LB idle timeout < client pool lifetime | Căn chỉnh client idle TTL/validation/drain | Fresh-after-idle requests PASS, không tăng connection storm |
| HTTP framework timeout khác SLO | Điều chỉnh connect/request/read budgets rõ nghĩa | Tổng deadline, retries và latency SLO đúng |
| HikariCP pool starvation | Xử lý connection leak/transaction lifetime/pool sizing | Active/pending giảm, DB capacity chịu được |
| Retry gây duplicate side effects | Idempotency key/operation status/retry policy | Không double-charge, bounded retries với jitter |

### 29.1. Positive test sau thay đổi

- Với backend được phép, cả DNS A/AAAA phù hợp và **chosen IP:port** được ghi đúng trong connection logs.
- **TCP connect** mới thành công không bị RST/refused hoặc SYN retrans kéo dài trên source/zone mục tiêu.
- **TLS** hostname/SNI/certificate chain verified, không cần `--insecure`.
- Request HTTP/JDBC/gRPC **đúng operation**, expected status và nội dung/side effect hợp lệ.
- Read/response/overall deadline hoạt động theo SLO; retries hạn chế, không tạo duplicate mutation.
- Pooled connections chạy ổn sau thời gian idle, không có spikes RST theo chu kỳ; connection count/CPU không tăng vô tội vạ.
- Node/Pod/backends affected và unaffected đều nằm trong ma trận xác minh; không lấy một request 200 làm “đã xong”.

### 29.2. Negative test sau thay đổi

- Nguồn/namespace/service account không được phép **vẫn không kết nối** trái policy, không có SG/NetworkPolicy allow-all.
- TLS validation/mTLS policy **vẫn từ chối** certificate hoặc identity sai (trong lab hoặc qua existing deny logs).
- HTTP authz vẫn từ chối unauthorized operation; HTTP 401/403 được phân loại đúng, không coi là network outage.
- Retry policy không retry POST thanh toán gây side effects khi chưa có idempotency protection.
- Timeout/circuit breaker vẫn chặn requests quá deadline, không tạo unbounded hangs hoặc resource exhaustion.

### 29.3. Rollback và theo dõi

1. Ghi source of truth của mọi thay đổi: JVM flags, client library config, Deployment, LB route/timeout, SG, Service, backend.
2. Chụp baseline error rate theo **exception class + phase + remote endpoint + attempt**, p95/p99, pool pending/active, proxy HTTP 5xx.
3. Chọn một cohort/canary và khung giám sát để giảm blast radius; rollback nếu connect resets/timeouts tăng hoặc security regression.
4. Theo dõi request count **sau retry**, duplicate transaction safeguards, queue length và CPU/TLS handshakes, không chỉ success rate.
5. Ghi kết luận có **mức chắc chắn** và điểm chưa kiểm; đặc biệt nếu không có packet capture/flow log hai đầu.

## 30. Mẫu biên bản điều tra lỗi mạng ứng dụng Java

~~~text
Incident ID, owner, UTC window, timezone/clock offset:
Environment, cluster/host/node/Pod, JVM vendor/version:
Client library/framework/version (JDK HTTP, Apache, OkHttp, Netty...):
Logical request ID/trace ID, method/action, path và protocol:
Source identity/IP/port, proxy/service mesh/VPN context:
Target URL/FQDN/port, A/AAAA answers tại request time:
Actual chosen remote IP:port, IPv4/IPv6, Service VIP vs Pod IP:
Java exception class/message, complete Caused by chain:
Stack frame phase: DNS / pool lease / connect / TLS / write / read:
Timeout config: DNS/pool/connect/TLS/write/read/response/overall:
Measured elapsedMs mỗi phase, overall elapsed, retries/attempts:
HTTP status/headers/request ID nếu server có trả response:
TCP connect: SYN, SYN/ACK, RST/ACK, retransmission, FIN/EOF:
RST direction, packet capture point, NAT/proxy mapping:
Route source→remote, firewall/CNI SG/NACL/NetworkPolicy:
Kubernetes Service/EndpointSlice, backend listener/bind/Ready:
Proxy/LB upstream cluster, idle timeout, pool connection age:
TLS SNI/ALPN, certificate SAN/trust, mTLS/client identity:
Server accept/request log timestamp, processing/DB/queue time:
HTTP/JDBC pool active/idle/pending, JVM GC/CPU/event-loop:
Capture filter/snaplen/packet drops, clocks synchronized:
Hypotheses supported/refuted and missing evidence:
First failure boundary and contributing causes/confidence:
Suggested change minimal scope, security/idempotency impact:
Owner, approval, baseline, rollout cohort, rollback:
Positive tests DNS→TCP→TLS→HTTP/business result:
Negative tests authorization/TLS/retry/timeout preserved:
Monitoring error rate by class/phase/IP/attempt and p95/p99:
~~~

### 30.1. Ví dụ kết luận về read timeout không quy lỗi DNS

> **Triệu chứng:** Java `checkout-api` gọi `GET /orders` trên `payments.internal.example:8443` đôi khi ném `java.net.SocketTimeoutException: Read timed out` sau khoảng 3.000 ms. Không có `ConnectException` trong các attempts bị lỗi.
>
> **Bằng chứng mạng:** Cùng request ID, TCP connect đã hoàn tất tới `10.10.1.20:8443`, TLS verification thành công và application gửi GET. Client capture không nhận HTTP response bytes trong 3 giây; proxy log cho thấy request đã tới backend, không có RST trước timeout. Các lần gọi từ Pod khác dùng cùng hostname vẫn có thể thành công.
>
> **Bằng chứng ứng dụng:** Backend nhận request ngay, nhưng Hikari pool pending tăng và một truy vấn DB chậm khiến response đầu tiên đến sau 4,5 giây. Client read budget là 3 giây và đã hủy connection. Server có thể ghi “broken pipe” khi cố gửi response sau thời điểm client hủy.
>
> **Kết luận:** **Backend latency do DB pool/slow query vượt read timeout** là nguyên nhân được chứng cứ ủng hộ mạnh. DNS và TCP connection establishment đã thành công; server-side broken pipe là **hậu quả** của client cancellation, không phải căn cứ server “bị mạng reset”.
>
> **Hướng xử lý:** Tối ưu truy vấn và pool/queue theo owner, đánh giá SLA/timeout budget, giữ retries/idempotency an toàn, giám sát p95/p99 và lỗi phân theo `phase=read_response` sau thay đổi. Không tăng DNS TTL hoặc mở firewall.

### 30.2. Ví dụ kết luận về TCP refused không quy lỗi TLS

> **Triệu chứng:** Chỉ Pod `payments-v2` mới rollout tạo `ConnectException: Connection refused` ở checkout; v1 hoạt động. Lỗi xảy ra nhanh, trước TLS ClientHello.
>
> **Bằng chứng:** EndpointSlice đã liệt kê Pod mới `10.10.1.21:8443` ở thời điểm lỗi, nhưng server `ss -ltnp`/startup logs cho thấy listener mới chỉ bind `127.0.0.1:8443`. Client capture ghi SYN→RST/ACK tới `10.10.1.21:8443`; root cause `java.net.ConnectException` ở `connect`. Không có SSLHandshakeException hoặc HTTP response.
>
> **Kết luận:** **Listener bind sai IP trên release v2** làm TCP connect bị refused; thay trust store/mTLS hoặc tăng read timeout không đúng lớp. Cần sửa bind/health/ready check có phê duyệt, xác minh TCP/TLS/HTTP từ Pod thật trước khi tiếp tục rollout.

## 31. Checklist ôn tập trước khi kết luận

| Câu hỏi | Bằng chứng/ghi chú |
| --- | --- |
| Biết chính xác Java client/driver/framework và phiên bản? | |
| Đã đọc hết `Caused by` và stack frame ở `connect/read/write/TLS`? | |
| Exception message có phải refused, connect timed out, read timed out hay reset? | |
| Đã xác nhận actual chosen IP:port, DNS A/AAAA và JVM cache chưa? | |
| Có proxy, service mesh, LB, NAT làm remote tuple thay đổi không? | |
| Request có dùng pooled/reused connection thay vì new connect không? | |
| Connect timeout, read timeout, request deadline và pool lease khác nhau? | |
| Có bao nhiêu attempts/retries, elapsed time của từng attempt? | |
| TCP SYN→SYN/ACK hay SYN→RST hoặc SYN retrans đã được kiểm? | |
| Nếu RST, đã xác định **hướng reset và điểm capture** chưa? | |
| FIN/EOF hay TLS alert/HTTP2 stream reset có bị nhầm TCP RST? | |
| Nếu read timeout, server có nhận request và gửi response không? | |
| HTTP response 4xx/5xx có được tách khỏi Java socket exception không? | |
| Kubernetes Pod/netns/NetworkPolicy/Service/EndpointSlice đúng nguồn? | |
| Có server bind/readiness/rolling update hoặc LB idle policy liên quan? | |
| Hikari/HTTP connection pool pending/idle, JVM GC/thread/event loop bình thường? | |
| Đã đồng bộ UTC/client-server/proxy request IDs và packet times? | |
| Đã xem TLS SNI/SAN/CA/mTLS mà không tắt verification? | |
| Retry mutation có idempotency key và tránh double commit không? | |
| Proposed change có least privilege, owner, approval, rollback? | |
| Positive/negative tests và SLO monitoring được xác định? | |

## 32. Ghi nhớ

**`ConnectException`, `SocketTimeoutException` và `Connection reset` chỉ là cửa sổ nhìn vào một phần của lời gọi mạng.** Trong thao tác Java TCP đơn giản, **`Connection refused`** thường xuất hiện khi **TCP connect bị từ chối trước established**; **`Connect timed out`** khi **TCP handshake không hoàn tất đúng hạn**; **`Read timed out`** khi **đã đến một thao tác read nhưng không nhận dữ liệu đúng deadline**; và **`Connection reset`** khi **socket bị abort/RST** ở một giai đoạn truyền nhận. **FIN/EOF, TLS alert, HTTP/2 RST_STREAM và HTTP 503/504 là những sự kiện khác**, không được gộp thành một lỗi.

**Không suy exception class là nguyên nhân cuối.** `ConnectException` có thể mang thông báo timeout tùy API/OS; HTTP clients có `HttpConnectTimeoutException`/`HttpTimeoutException` và pool lease timeouts riêng. **Read timeout không chứng minh server chưa xử lý request**, còn một reset server thấy có thể là hậu quả client đóng socket sau deadline. Đặc biệt với payment/order operations, **retry phải gắn idempotency**.

Trình tự đáng tin: **đọc đầy đủ stack trace + root cause → chốt DNS/JVM cache/chosen IP, proxy và timeout semantics → kiểm TCP handshake/RST/FIN ở đúng nguồn/hop → kiểm TLS, HTTP response và application timing → đối chiếu pool, server/proxy/LB/Kubernetes metrics, request IDs và packet capture → xác định ranh giới đầu tiên sai so với mong đợi → chỉ thay đổi đúng lớp có phê duyệt, rollback và negative tests**. Cách đó vừa rút ngắn thời gian tìm nguyên nhân vừa tránh việc “tăng mọi timeout, mở mọi cổng, rồi retry” mà không biết vì sao lời gọi Java thất bại.
