# Nhận diện pool cạn, kết nối rò rỉ và tái sử dụng kết nối đã hết hiệu lực

Dịch vụ Java xử lý khoảng 200 yêu cầu mỗi giây. Sau một đợt deploy, thời gian phản hồi tăng đột biến; thread dumps cho thấy nhiều luồng đang chờ lấy connection. Log xuất hiện `Timeout waiting for connection from pool`, `Connection is not available`, đôi lúc lại là `Connection reset` ngay khi gửi request đầu tiên sau quãng thời gian nhàn rỗi. Một phương án khắc phục được đưa ra: “Tăng pool từ 20 lên 200, bật retry mọi request và restart ứng dụng mỗi đêm”.

Đó là cách chữa theo triệu chứng, có thể khiến downstream quá tải và che lỗi thực sự. **Cạn pool**, **rò rỉ connection** và **tái sử dụng connection hết hiệu lực** là ba nhóm hiện tượng khác nhau. Chúng có thể cùng xuất hiện, nhưng cách xác minh và sửa phải dựa trên thời điểm lỗi, connection lifecycle, pool metrics, JVM state và đường TCP/TLS thực tế.

Bài thuộc chương **Ứng dụng Java**, trong mô-đun **NETWORK_TROUBLESHOOTING**. Tinh thần của mô-đun là nhận diện triệu chứng, khoanh vùng phạm vi, kiểm tra DNS, IP/routing, TCP, TLS và HTTP bằng công cụ đo, packet capture và log, thay vì thay đổi cấu hình theo phỏng đoán. Bài sử dụng cả **HTTP connection pools** (JDK HttpClient, Apache HttpClient, OkHttp, Reactor Netty) lẫn **JDBC pool** (HikariCP) để làm rõ phần chung và phần khác. Các API/config/metric có thể thay đổi theo phiên bản thư viện; ví dụ phụ thuộc thư viện là minh họa và cần đối chiếu version đang chạy.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích các trạng thái `active/leased`, `idle/available`, `pending/waiting`, `max` và phân biệt connection vật lý với handle logic được mượn.
2. Dùng metrics, thread dumps, timers và request traces để phân biệt **pool saturation**, **resource leak**, **long hold**, **slow downstream**, **thread starvation** và **stale reuse**.
3. Đọc đường đi một yêu cầu: **chờ pool → tạo/reuse connection → DNS/TCP/TLS → ghi request → đọc response → trả connection**.
4. Nhận diện các dấu vết `ConnectionPoolTimeoutException`, `SQLTransientConnectionException`, `NoHttpResponseException`, `SocketException: Connection reset`, EOF và TLS errors trong đúng ngữ cảnh.
5. Giải thích vì sao HTTP/2 multiplexing, giới hạn streams, per-route pool, connection reuse và keep-alive làm số TCP sockets khác số requests đồng thời.
6. Kiểm tra JDBC connections/transactions/ResultSet/Statement và HTTP response body/stream; sử dụng `try-with-resources` đúng cách.
7. Phân biệt `pool acquisition timeout` với `connect timeout`, `TLS handshake timeout`, `read/response timeout` và `end-to-end deadline`.
8. Đối chiếu `maxLifetime`, `maxIdleTime`, keep-alive, idle eviction, validation-on-borrow và timeout của load balancer, database hoặc NAT.
9. Thu và giải thích bằng chứng từ HikariMXBean/JMX/Micrometer, Apache HttpClient/Netty metrics, JVM thread dumps/JFR, `ss`, `lsof`, `tcpdump` và server logs.
10. Thiết kế lab và ca sự cố có đối chứng, giới hạn tải, lưu evidence, thay đổi hẹp, canary và rollback; kiểm tra lại nghiệp vụ, không chỉ hết exception.

Các log, số lượng connections, hostnames, IPs và mốc thời gian dưới đây là ví dụ giả định. Các dải `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` và tên `api.example.com` chỉ dành cho tài liệu. Chỉ phát traffic và thu thread dump/packet captures trong môi trường được phép; thông tin pool có thể gắn database credentials, internal hosts và dữ liệu nhạy cảm.

## 2. Ba nhóm lỗi chính: không gộp thành “mạng chậm”

### 2.1. Pool cạn (pool exhaustion)

Mọi connection đủ điều kiện đều đang **leased/active**, hoặc pool không tạo được thêm connection trong giới hạn, nên các requests mới phải chờ `acquire/borrow`. Khi vượt thời gian chờ, chúng thất bại **trước khi có connection để gửi request**.

~~~text
Pool max = 20
Leased/active = 20
Idle/available = 0
Pending/waiting borrowers = 80
Acquire p95 = 1,900 ms
Acquire timeout = 2,000 ms
~~~

Kết luận bước đầu: **pool đang bão hòa**. Chưa kết luận pool quá nhỏ vì còn phải biết 20 connections ấy được giữ do truy vấn hợp lệ chậm, rò rỉ, lock DB, DNS/TCP chậm, upstream tải cao, hoặc thao tác blocking không trả resources.

### 2.2. Rò rỉ connection (connection leak)

Một request **mượn** connection nhưng không trả đúng thời điểm do quên `close`, exception đi qua nhánh cleanup, response body không được đóng/đọc hết, transaction bị treo hoặc logic async/cancellation bỏ quên resources. Pool thấy connection vẫn leased. Một connection có thể sống ở socket OS nhưng **không thể dùng cho borrower khác**.

Cần phân biệt:
- **Leak thật:** Đường thực thi có thể không bao giờ hoàn trả handle, kể cả khi công việc đáng ra đã kết thúc.
- **Long hold:** Công việc thực sự chưa kết thúc, ví dụ DB query 60 giây hoặc HTTP streaming kéo dài; không tự gọi leak.
- **Intentional reservation:** Pool/driver giữ resource để phục vụ streaming/transaction theo thiết kế; cần SLO/capacity tương ứng.

Một ngưỡng “connection held 30 seconds” chỉ là **cảnh báo nghi leak**, không phải bằng chứng không còn cách nào trả connection.

### 2.3. Tái sử dụng connection đã hết hiệu lực (stale pooled connection)

Pool giữ một TCP/TLS connection nhàn rỗi để reuse. Trong thời gian idle, backend/load balancer/firewall/NAT có thể đóng connection bằng FIN/RST hoặc xóa state âm thầm. Pool chưa nhận biết việc đó, hoặc phát hiện quá muộn, nên lần sử dụng tiếp theo có thể gặp `EOF`, `Connection reset`, `Broken pipe` hay read timeout.

~~~text
14:00:00 — Client hoàn tất HTTP response; socket được đưa về idle pool
14:01:00 — LB idle timeout hoặc NAT state expires
14:02:00 — Client lấy socket cũ từ pool
14:02:00 — Request đầu tiên gặp EOF/RST hoặc timeout
14:02:01 — New TCP connection khác lại thành công
~~~

Dấu hiệu gợi ý: **lỗi đầu tiên sau khoảng idle, retry trên connection mới có thể pass**, pool không nhất thiết maxed out. Tuy nhiên RST/EOF cũng có thể do server crash, TLS shutdown, deploy, proxy hoặc race bình thường; phải có packet/log timing để gọi là stale reuse.

### 2.4. Ma trận nhận diện nhanh

| Tín hiệu | Pool cạn | Leak/long hold | Stale reuse |
| --- | --- | --- | --- |
| Leased/active | Thường chạm max | Có thể tăng dần và không giảm | Có thể thấp/bình thường |
| Idle | Thường bằng 0 | Giảm tới 0 sau thời gian | Có thể còn nhiều |
| Pending acquisition | Tăng | Tăng sau khi hết tài nguyên | Không nhất thiết tăng |
| Acquisition latency | Cao, nhiều timeout | Cao sau khi leak tích lũy | Thường không phải tín hiệu chính |
| Error phổ biến | Wait/borrow timeout | Leak warning, wait timeout về sau | EOF/RST/no response/timeout lúc reuse |
| Khi tăng pool tạm | Có thể trì hoãn sự cố | Chỉ kéo dài thời gian tới khi cạn | Thường không chữa stale |
| Sau thời gian nhàn rỗi | Không nhất thiết xấu hơn | Leak còn giữ | Thường dễ tái hiện |
| New connection trực tiếp | Có thể pass | Có thể pass ngoài pool | Thường pass nếu backend khỏe |
| Bằng chứng trọng tâm | Metrics + per-request hold time | Borrow/return traces, stack/close paths | PCAP FIN/RST/NAT idle/lifetime |

Đây là **pattern**, không phải bộ phân loại tuyệt đối. Có thể xảy ra nhiều lỗi cùng lúc, chẳng hạn long-held JDBC connections gây pool queue và lỗi HTTP stale qua một gateway khác.

## 3. Mô hình connection lifecycle: mượn, dùng và hoàn trả

### 3.1. Pool giữ tài nguyên nào?

Một connection pool thường quản lý **đối tượng kết nối có chi phí tạo lập**, thay vì tạo mới cho mọi request.

- **HTTP/1.1:** TCP/TLS persistent connection có thể phục vụ nhiều requests tuần tự, tùy keep-alive và response framing.
- **HTTP/2:** Một TCP/TLS connection có thể multiplex nhiều HTTP/2 streams; giới hạn stream concurrency không đồng nghĩa số TCP sockets. HTTP/2 GOAWAY/stream resets có semantics riêng.
- **JDBC:** Pool giữ connections tới database. `Connection` được application lấy thường là **proxy/logical handle**; gọi `close()` hợp lệ trả về pool, không nhất thiết đóng ngay socket vật lý.
- **Redis/message broker/gRPC:** Có pooling/multiplexing/channel behavior khác; không áp máy móc số lượng “1 request = 1 socket”.

### 3.2. Trạng thái trong một pool điển hình

~~~mermaid
flowchart LR
  REQ["Request đến"] --> BORROW{"Có idle connection?"}
  BORROW -->|Có| LEASE["Borrow / lease"]
  BORROW -->|Không| CREATE{"Chưa đạt max và tạo được?"}
  CREATE -->|Có| CONN["DNS / TCP / TLS / authentication"]
  CONN --> LEASE
  CREATE -->|Không| QUEUE["Pending acquire queue"]
  QUEUE -->|Được giải phóng trước timeout| LEASE
  QUEUE -->|Hết deadline| FAIL["Acquire timeout"]
  LEASE --> WORK["Execute request / query"]
  WORK --> RELEASE{"Response/ResultSet đóng đúng?"}
  RELEASE -->|Có, connection healthy| IDLE["Return to idle pool"]
  RELEASE -->|Lỗi, expired, close requested| EVICT["Discard / close physical connection"]
  RELEASE -->|Không| HOLD["Leased indefinitely / long-held"]
  IDLE --> BORROW
~~~

Các pool implementation khác nhau ở chuyện create, validation, eviction, retry, pending queue và connection limits; sơ đồ là mô hình tư duy, không phải state machine chính thức của một thư viện.

### 3.3. Các đồng hồ quan trọng

~~~text
Request start
  |-- [A] Wait to borrow connection (acquire/pool wait)
  |-- [B] DNS lookup (nếu tạo kết nối mới)
  |-- [C] TCP connect (nếu tạo kết nối mới)
  |-- [D] TLS handshake/auth (nếu áp dụng)
  |-- [E] Write request/query
  |-- [F] Wait first response byte / DB execution
  |-- [G] Consume response body / ResultSet
  |-- [H] Return/close logical handle
Request complete
~~~

**Đo riêng [A] và [E–G]** là then chốt. Một phép đo tổng “HTTP 2s” không cho biết 1,9s chờ pool hay 1,9s chờ backend. Với HTTP keep-alive, [B–D] có thể không chạy trong lần request đó; với JDBC, auth/handshake thường chỉ xảy ra khi tạo physical connection mới.

### 3.4. Return không có nghĩa physical close

Ví dụ JDBC HikariCP:

~~~text
Application:
  Connection c = dataSource.getConnection()  // mượn logical handle
  ...
  c.close()                                   // trả handle cho pool

Pool:
  connection idle để borrower tiếp theo reuse
  hoặc retire/close physical connection nếu expired/broken
~~~

Như vậy “mở 20 connection rồi đóng 20 lần” từ góc nhìn application **không đồng nghĩa** OS thấy 20 TCP FIN ngay. Đừng chẩn đoán JDBC leak chỉ vì sockets vẫn ESTABLISHED sau request; đó có thể là pooling hoạt động đúng.

## 4. Metrics bắt buộc khi nghi pool cạn

### 4.1. Leased, idle, pending, max

| Metric | Diễn giải | Bẫy |
| --- | --- | --- |
| `max connections` | Trần pool được phép cấp theo config, có thể tổng hoặc per-route | Không đồng nghĩa current capacity của backend |
| `active / leased / in-use` | Connections/handles đang được mượn | Có thể bao gồm long-lived streaming hoặc transactions hợp lệ |
| `idle / available` | Connections có thể tái sử dụng theo policy | Idle chưa chắc healthy; cũng có thể đang được validate/evict |
| `pending / waiting` | Borrowers đang đợi | Đôi khi được đo bằng thread/async queue, semantics thư viện khác |
| `total / allocated` | Physical connections hiện quản lý | Không nhất thiết bằng active + idle tại mọi thời điểm vì creating/closing |
| `acquire duration` | Thời gian từ request lease đến lấy được | Phải phân biệt có bao gồm connect/validation không |
| `creation duration` | DNS/TCP/TLS/auth khi tạo mới | Có thể tăng vì downstream hoặc network, không vì leak |
| `usage/hold duration` | Thời gian giữ connection | Lâu có thể do slow query, streaming hoặc code leak |
| `idle duration / age` | Khoảng không sử dụng / tuổi physical connection | Liên quan stale reuse/lifetime, không cho biết health một cách chắc chắn |

Với HTTP/2, metrics “connections active” và “streams pending” có thể không map 1:1. Với Apache HttpClient, **max per route** có thể chặn requests tới một origin trong khi `total leased` còn xa `max total`. Với JDBC, mỗi connection không multiplex hàng chục truy vấn đồng thời theo cùng cách HTTP/2.

### 4.2. Đừng chỉ nhìn trung bình

Theo dõi tại cùng cửa sổ UTC:
- P50/P95/P99 acquisition latency và số lần acquire timeout.
- `leased`, `idle`, `pending`, `max` của **đúng pool instance và route/host**.
- Request concurrency, ingress QPS, error rate, retries, timeout budget.
- Hold time / query duration / downstream response latency.
- Physical connection create/evict/reuse/validation, lỗi connect/TLS.
- Backend max connections, queue, CPU, GC pause, DB locks, server keepalive/lifetime và LB idle timeout.

Một snapshot `leased=20, max=20` ở đỉnh lưu lượng chưa đủ chứng minh leak: có thể là nhu cầu đồng thời hợp lệ. Cần **diễn biến theo thời gian** và xem connections có trả về sau khi tải giảm không.

### 4.3. Little's Law: lý do 20 connection có thể không đủ

Với hệ thống ổn định, trung bình concurrency \(L\) gần bằng arrival rate \(\lambda\) nhân thời gian giữ resource \(W\):

\[
L \approx \lambda W
\]

Giả sử throughput 100 requests/giây, một request giữ một JDBC connection **0,10 giây**:

\[
L \approx 100 \times 0{,}10 = 10\ \text{connections}.
\]

Nếu DB chậm làm thời gian giữ tăng lên **0,50 giây** với cùng throughput:

\[
L \approx 100 \times 0{,}50 = 50.
\]

Một pool max 20 sẽ có pending queue và timeouts, **dù application không leak**. Khi tải đột ngột hoặc latency distribution có đuôi dài, cần capacity headroom, giới hạn concurrency và SLO; công thức không phải cách chọn max pool duy nhất. Nếu arrival rate vượt throughput ổn định, queue tăng và Little's Law ở steady state không thể áp mù quáng.

## 5. Các loại timeout và deadline phải tách riêng

### 5.1. Ma trận timeout

| Loại timeout | Bắt đầu/kết thúc khi nào | Ví dụ triệu chứng |
| --- | --- | --- |
| **Pool acquisition / connection request** | Chờ lấy lease từ pool | `Timeout waiting for connection from pool`; Hikari wait timeout |
| **DNS resolution** | Lookup hostname | `UnknownHostException`, resolver stalls |
| **TCP connect** | Tạo socket mới, SYN/SYN-ACK | `ConnectException` / `SocketTimeoutException: connect timed out` |
| **TLS handshake** | TLS negotiation/cert/mTLS | `SSLHandshakeException` hoặc timeout |
| **Response/read** | Chờ nhận/đọc dữ liệu sau khi gửi | `SocketTimeoutException: Read timed out` |
| **Query execution** | Chạy câu SQL ở DB | JDBC query timeout/SQL exception, không đồng nghĩa pool wait |
| **Idle timeout / keep-alive idle** | Không dùng socket trong một khoảng | LB/DB/NAT close hoặc eviction |
| **Max lifetime / TTL** | Tuổi physical connection từ khi được tạo | Pool retire để tránh dùng socket quá già |
| **End-to-end deadline** | Tổng thời gian nghiệp vụ được phép | Request deadline exceeded, cancellation |

Tên config và độ bao phủ khác nhau giữa HikariCP, Apache HttpClient 5, OkHttp, Reactor Netty, JDK HttpClient, database drivers và proxy. **Không giả định `connectTimeout` giới hạn thời gian chờ pool**, cũng không giả định `readTimeout` là tổng deadline nghiệp vụ.

### 5.2. Cấu trúc timeout budget

Một request có SLO/deadline 2.000 ms cần chia rõ:
- Chờ pool một khoảng hợp lý.
- Nếu phải tạo physical connection: DNS + connect + TLS/auth.
- Server processing/response body consumption.
- Retry/backoff (nếu được phép), serialization và overhead ứng dụng.

Ví dụ **minh họa không phải default**: acquisition ≤200ms, connect ≤300ms, response ≤1.000ms, còn buffer cho serialization/GC/retries. Không cộng cứng nếu nhiều timer overlap; kiểm semantics của thư viện và tổng deadline thực tế. Tránh đặt pool wait 30s trong khi request end-to-end deadline chỉ 2s, khiến threads chờ sau khi caller đã bỏ cuộc.

### 5.3. Retry có thể làm pool cạn nặng hơn

Khi pool đang cạn, tự động retry mọi request có thể tăng số công việc chờ, tăng connection churn và gây **retry storm** tới backend. Cần retry budget, exponential backoff có jitter, giới hạn concurrency, circuit breaker và kiểm idempotency. Một POST đã đến server nhưng response bị mất **không được retry vô điều kiện** vì có thể tạo side effect hai lần; cân nhắc idempotency key hoặc application reconciliation.

## 6. HTTP connection pools: per-route, keep-alive và HTTP/2

### 6.1. HTTP/1.1 persistence không có nghĩa mọi response đều reuse được

Client thường tái sử dụng TCP connection cho requests kế tiếp nếu server/proxy cho phép persistent connection, response body được **tiêu thụ hoặc đóng hợp lệ**, connection không bị đánh dấu broken và không vượt lifetime/idle policy. Một response body bị bỏ dở có thể buộc client phải **đóng socket vật lý** thay vì đưa về idle; với một số client implementation, không đóng body sẽ giữ resource indefinitely.

Đọc các yếu tố:
- Header `Connection: close` trong HTTP/1.1 có thể báo connection sẽ đóng, tùy hop/protocol.
- Response framing đúng (`Content-Length`, chunked, END_STREAM ở h2) là điều kiện để biết body kết thúc.
- Streamed response không có kết thúc ngay cần lifecycle/cancellation được quản lý.
- Keep-alive timeout của server/LB/proxy có thể ngắn hơn pool idle timeout.

### 6.2. Per-route quota

Giả sử HTTP pool config:

~~~text
maxTotal = 100
maxPerRoute = 10

Call traffic:
  api-a.example.com:443   300 concurrent requests
  api-b.example.com:443    10 concurrent requests

Observed:
  leased total = 12
  pending for api-a = 250
  idle for unrelated routes = 30
~~~

Trong mô hình pool có **per-route limit**, `api-a` có thể bị giới hạn tại 10 connections dù tổng pool còn capacity. Không tăng `maxTotal` rồi kết luận đã chữa đúng bottleneck nếu `maxPerRoute` vẫn 10. Route identity có thể gồm scheme/host/port/proxy/TLS context tùy client; đọc metric **per route**, không chỉ tổng.

### 6.3. HTTP/2 multiplex và stream limits

HTTP/2 cho phép nhiều logical streams trên cùng TCP/TLS connection; giới hạn đồng thời streams (ví dụ peer `SETTINGS_MAX_CONCURRENT_STREAMS`) có thể gây pending/queued requests **dù OS chỉ thấy vài TCP sockets**. GOAWAY, RST_STREAM và stream flow-control có thể ảnh hưởng từng request mà không bắt buộc đóng toàn connection.

~~~text
HTTP/1.1 conceptual:
  10 concurrent requests -> có thể cần tới ~10 active sockets

HTTP/2 conceptual:
  10 concurrent streams -> có thể dùng 1 TCP/TLS connection
  nếu peer stream limit và client implementation cho phép
~~~

Không suy “pool size 1 luôn đủ” cho HTTP/2; throughput, flow-control, peer limits, failover, CPU, requests streaming và client policies có thể đòi nhiều connections/channels.

### 6.4. Proxy và gateway làm thay đổi pool target

Ứng dụng Java có thể gửi HTTP CONNECT qua corporate proxy, Service Mesh sidecar hoặc Envoy egress. Pool quản lý kết nối tới **proxy** hoặc tunnel, còn proxy tạo một connection khác tới origin. Khi app báo timeout, phải biết đang chờ **client HTTP pool**, proxy upstream pool, backend DB pool hay NAT state. Một thông báo `upstream reset before response started` trong proxy không tự đồng nghĩa Java connection pool cạn.

## 7. JDBC pool: connection, transaction và ResultSet

### 7.1. Close logical Connection trả về pool

JDBC `DataSource.getConnection()` có thể trả proxy handle của pooled connection. `Connection.close()` từ application **hoàn trả** hoặc vô hiệu hóa logical handle theo pool; physical socket có thể được giữ để reuse. Với HikariCP, cần để pool quản lý lifecycle/eviction, không gọi `DriverManager.getConnection()` ở mỗi request rồi nhầm nó là cùng pool.

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class UserRepository {
    private final DataSource dataSource;

    public UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean userExists(long userId) throws SQLException {
        String sql = "SELECT 1 FROM users WHERE id = ?";
        try (Connection c = dataSource.getConnection();
             PreparedStatement stmt = c.prepareStatement(sql)) {
            stmt.setLong(1, userId);
            stmt.setQueryTimeout(2); // seconds; driver/database semantics vary
            try (ResultSet rs = stmt.executeQuery()) {
                return rs.next();
            }
        }
    }
}
~~~

`try-with-resources` đóng `ResultSet`, `PreparedStatement` và logical `Connection` kể cả khi có exception. `setQueryTimeout` có hiệu quả/semantics phụ thuộc JDBC driver/DB; không thay **pool acquisition timeout** hoặc end-to-end deadline. SQL/schema chỉ minh họa; cần index và query plan theo DB thật.

### 7.2. Transaction lâu chưa chắc leak

~~~text
HTTP request starts
  -> borrow JDBC connection
  -> begin transaction
  -> query
  -> call remote HTTP service (holds connection while waiting)
  -> update
  -> commit
  -> return connection
~~~

Nếu remote service mất 10 giây, JDBC connection bị giữ 10 giây dù query chỉ 20ms. Cách cải thiện thường là **thu hẹp transaction scope**, không giữ DB connection khi gọi HTTP không cần nằm trong transaction, kiểm business consistency/locking/compensation. Tự tăng max pool có thể làm DB nhận quá nhiều sessions và tệ hơn.

### 7.3. Leak detector là tín hiệu, không phải phán quyết

HikariCP có cơ chế cảnh báo khi một connection được borrow quá lâu so với `leakDetectionThreshold`. Log có thể ghi call stack tại thời điểm mượn, hữu ích để biết đường code giữ connection. Nhưng:
- Transaction dài hợp lệ cũng có thể bị cảnh báo.
- Một connection được trả về sau khi threshold có thể tạo bản ghi “previously reported leaked ... returned to pool” (cách diễn đạt tùy version).
- Không có cảnh báo không loại trừ leak nếu threshold cao, logging tắt hoặc lỗi ở client pool khác.
- Bật threshold quá thấp có thể tạo noise, overhead và thông tin nhạy cảm; chỉ dùng có kế hoạch.

### 7.4. Đừng tăng JDBC pool chỉ vì nhiều HTTP threads

Đối với một DB instance, tổng connection pressure = số replicas × maximumPoolSize, cộng các clients khác và admin/maintenance sessions. Ví dụ 20 replicas × 50 connections đã có thể tạo **1.000 DB sessions** trước batch jobs. Phải so DB `max_connections`, CPU, locking, connection overhead, traffic shaping và p95 latency, không điều chỉnh mỗi instance độc lập như không có giới hạn phía DB.

## 8. Resource ownership: close gì và khi nào?

### 8.1. Quy tắc chủ sở hữu

- Ai lấy **JDBC Connection** phải bảo đảm trả pool trong `finally` hoặc `try-with-resources`, trừ khi lifecycle được giao cho framework quản lý.
- Ai mở **HTTP streaming response** phải consume/close theo contract; không trả response body bất tận cho layer khác nếu không bàn giao trách nhiệm đóng.
- Ai tạo HTTP client/pool cấp ứng dụng phải **reuse** và shutdown khi application đóng; không tạo client mới mỗi request.
- Ai dùng futures/reactive streams cần bảo đảm cleanup ở cả success, error và cancellation, không chỉ success.
- Ai mở WebSocket/SSE/gRPC stream dài hạn phải tính đúng **long-lived resource reservations**, không kết luận leak chỉ vì connection còn mở.

### 8.2. Ví dụ anti-pattern JDBC

~~~java
// MINH HỌA LỖI — KHÔNG DÙNG TRONG PRODUCTION
Connection c = dataSource.getConnection();
PreparedStatement st = c.prepareStatement(sql);
ResultSet rs = st.executeQuery();
if (!rs.next()) {
    return null; // Connection/Statement/ResultSet chưa được close
}
~~~

Đây là **đường leak thật** nếu framework không tự cleanup và code không có `finally`. Cách sửa đúng là `try-with-resources` ở mục 7.1. Nếu exception xảy ra khi mượn connection trước `try`, cần đảm bảo constructor/resource acquisition ordering phù hợp.

### 8.3. Lỗi leak không phải do TCP keep-alive

TCP keepalive là cơ chế kernel probes đối với một socket; HTTP keep-alive là khả năng reuse HTTP connection; pool connection lifetime/validation là tầng khác. Bật TCP keepalive **không thể trả một JDBC Connection mà Java code đang giữ**, và tăng `maxLifetime` không tự sửa nhánh quên `close`.

### 8.4. Framework transaction cần hiểu ownership

Trong Spring transaction management (hoặc container-managed transactions), framework thường checkout/bind và trả connection theo transaction scope. Code gọi `dataSource.getConnection()` thủ công hoặc mở transaction ngoài `@Transactional` có thể thay đổi ownership. Không đóng physical connection mà framework đang quản lý theo cách bypass proxy; không giữ transaction trong long-running async task không cùng context. Truy vết từ transaction begin/commit/rollback tới connection borrow/return bằng instrumentation phù hợp.



## 9. JDK HttpClient: tái sử dụng client và đóng response stream

### 9.1. Dùng một HttpClient dài hạn thay vì tạo mới liên tục

Từ Java 11, `java.net.http.HttpClient` cung cấp HTTP/1.1 và HTTP/2 client, quản lý kết nối và tái sử dụng theo implementation. Mỗi lần tạo một `HttpClient` mới theo request có thể tạo connection pools/lifecycle riêng, làm tăng TCP/TLS handshakes, sockets và chi phí DNS/proxy. Nên thiết kế một hoặc vài clients sống theo ứng dụng, phân tách khi security/proxy/config khác nhau.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HealthProbe {
    // Java 11+; dùng chung theo vòng đời dịch vụ.
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .version(HttpClient.Version.HTTP_2)
            .build();

    public static int status(String url) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> response = CLIENT.send(
                request, HttpResponse.BodyHandlers.ofString());
        // BodyHandlers.ofString thu toàn body; chỉ dùng cho payload nhỏ.
        return response.statusCode();
    }
}
~~~

Cấu hình `version(HTTP_2)` là **ưu tiên/khả năng đàm phán**, không bảo đảm origin/proxy dùng HTTP/2: giao thức thực còn tùy TLS ALPN/h2c/implementation. Với phiên bản JDK khác nhau, lifecycle/close/shutdown APIs khác; không giả định `HttpClient` của Java 11–17 có cùng AutoCloseable API như bản mới.

### 9.2. Streaming response phải được đóng hoặc tiêu thụ

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class StreamingProbe {
    private static final HttpClient CLIENT = HttpClient.newHttpClient();

    public static int downloadAndDiscard(String url) throws Exception {
        HttpRequest req = HttpRequest.newBuilder(URI.create(url))
                .timeout(Duration.ofSeconds(10))
                .GET().build();

        HttpResponse<InputStream> resp =
                CLIENT.send(req, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = resp.body()) {
            body.transferTo(OutputStream.nullOutputStream());
        }
        return resp.statusCode();
    }
}
~~~

`BodyHandlers.ofInputStream()` trả stream mà caller **phải quản lý**. Với response lớn, streaming dài hoặc SSE, phải có giới hạn bytes/time/cancellation và chịu trách nhiệm closing body; đoạn trên chỉ dùng cho **endpoint thử nghiệm nhỏ được cấp phép**. Đóng stream sớm có thể khiến underlying HTTP/1.1 socket bị hủy thay vì reuse; **đóng đúng resource** và **giữ lại physical connection** không phải lúc nào cũng cùng kết quả. Không bỏ mặc stream chỉ để “giữ keep-alive”.

### 9.3. CompletableFuture và cancellation

Async HTTP request có thể hoàn tất exceptional hoặc bị cancel. Nếu subscriber/response body được trả cho người gọi, hãy ghi rõ **ai hủy/close và ở nhánh nào**. Một `CompletableFuture.orTimeout` tạo lỗi timeout ở abstraction cấp trên không chắc driver/network stack dừng mọi I/O tức thì; đo actual pending work, cancellation propagation và pool leases. Tránh dùng futures không được await/observe rồi tăng pool cho hết triệu chứng.

## 10. HikariCP: cấu hình, metrics và phát hiện giữ connection quá lâu

### 10.1. Những tham số chủ yếu

| HikariCP setting | Vai trò | Điều không tự chữa được |
| --- | --- | --- |
| `maximumPoolSize` | Trần physical connections của pool | DB lock/slow query, leak, network timeout |
| `minimumIdle` | Mức idle pool cố duy trì theo config | Không bảo đảm các connection luôn healthy |
| `connectionTimeout` | Thời gian chờ mượn connection từ pool | Query/TCP connect/read end-to-end deadline |
| `validationTimeout` | Giới hạn validation nếu thực hiện | Race connection bị đóng ngay sau validate |
| `idleTimeout` | Evict idle vượt policy, đặc biệt khi pool có idle surplus | Không thu hồi connection đang leased |
| `maxLifetime` | Retirement policy theo tuổi physical connection | Không cắt ngang một JDBC connection đang in-use tùy lifecycle |
| `keepaliveTime` | Kiểm/giữ sống connection **nhàn rỗi** theo Hikari lifecycle | Leak của connection đã mượn; mọi NAT timeout |
| `leakDetectionThreshold` | Cảnh báo suspected long checkout | Không chứng minh leak và có thể false positives |

HikariCP config units có nhiều tham số tính bằng **milliseconds**, nhưng không suy các default/minimum/relationships từ trí nhớ: xác nhận phiên bản thư viện trước khi triển khai. Đặc biệt `idleTimeout` có tác dụng giới hạn khi pool điều chỉnh idle; nếu thiết lập pool kích thước cố định, ý nghĩa có thể khác kỳ vọng. `maxLifetime`/`keepaliveTime` cần đồng bộ với backend/infra timeout và database policies.

### 10.2. Cấu hình Hikari minh họa, không phải production baseline

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class DatabasePoolFactory {
    public static HikariDataSource create() {
        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl(System.getenv("JDBC_URL"));
        cfg.setUsername(System.getenv("JDBC_USER"));
        cfg.setPassword(System.getenv("JDBC_PASSWORD"));

        cfg.setMaximumPoolSize(20);
        cfg.setMinimumIdle(5);
        cfg.setConnectionTimeout(2_000);      // chờ borrow: 2 giây
        cfg.setValidationTimeout(1_000);      // thời gian validate
        cfg.setIdleTimeout(300_000);          // ví dụ 5 phút
        cfg.setMaxLifetime(1_200_000);        // ví dụ 20 phút
        cfg.setLeakDetectionThreshold(10_000);// cảnh báo giữ >10s

        return new HikariDataSource(cfg);
    }
}
~~~

Cần dependency HikariCP, JDBC driver phù hợp, DB thật và environment variables; **không chạy ví dụ với secrets hardcoded hoặc tự đặt trong production**. Đây chỉ là giá trị để giải thích semantics, không phải khuyến nghị sizing. Cấu hình keepalive/connectionTestQuery nếu dùng phải theo driver, DB, timeout của LB/proxy và phiên bản Hikari; không đặt một validation query đắt làm nóng pool và đổ lỗi latency mạng.

### 10.3. Đọc MXBean từ pool thật

~~~java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

public final class PoolObservation {
    public static void logSummary(HikariDataSource ds) {
        HikariPoolMXBean pool = ds.getHikariPoolMXBean();
        if (pool == null) {
            return; // datasource chưa khởi tạo hoặc trạng thái không hỗ trợ
        }
        System.out.printf(
                "active=%d idle=%d total=%d waiting=%d%n",
                pool.getActiveConnections(),
                pool.getIdleConnections(),
                pool.getTotalConnections(),
                pool.getThreadsAwaitingConnection());
    }
}
~~~

Nếu Spring inject `DataSource` qua wrapper/proxy, không ép cast nó thành `HikariDataSource` một cách tùy tiện. Dùng cơ chế metrics do framework/instrumentation công bố cho đúng bean/pool name. `getThreadsAwaitingConnection()` phản ánh threads chờ ở Hikari trong snapshot, không phải request backlog của toàn service.

### 10.4. Kết quả giả định và cách đọc

~~~text
t=00s active=4 idle=11 total=15 waiting=0
t=30s active=20 idle=0 total=20 waiting=15
t=60s active=20 idle=0 total=20 waiting=52
t=90s active=20 idle=0 total=20 waiting=70
t=120s active=20 idle=0 total=20 waiting=70
Traffic incoming đã giảm nhưng active không giảm.
~~~

Tín hiệu nghi **long-held connections hoặc leak** mạnh hơn so với một spike khi đang tải. Cần thread dumps và hold-duration traces/DB query logs để phân biệt code quên close với DB bị khóa lâu. Nếu active giảm về 2 trong 10 giây sau khi traffic giảm, đó có thể là **pool saturation tạm thời**, không phải leak.

### 10.5. Transaction timeout không đồng nghĩa connection timeout

JDBC `Connection` được mượn và tạo transaction có thể chờ row lock hoặc network I/O. `connectionTimeout` của Hikari chỉ chi phối **borrow/wait**, không làm SQL query tự hết hạn. Xem query timeout, transaction timeout, lock wait timeout, socket/read timeout của JDBC driver và DB kill/idle session settings. Đo thời gian giữ connection từ `getConnection` đến `close` để hiểu vì sao pool cạn.

## 11. Apache HttpClient 5: leased/available/pending và giới hạn per-route

### 11.1. Sơ đồ usage

Apache HttpComponents HttpClient 5 có `PoolingHttpClientConnectionManager`, hỗ trợ tổng connection limit và per-route limit. Các APIs cụ thể dưới đây thuộc dòng HttpClient 5 **classic**; không áp nguyên xi vào HttpClient 4.x hoặc async client có API khác.

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.pool.PoolStats;
import org.apache.hc.core5.util.Timeout;

public final class HttpPoolExample {
    public static void runOnce() throws Exception {
        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setMaxConnTotal(80)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        // Vòng đời thực: giữ client theo app, đóng khi shutdown.
        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .evictExpiredConnections()
                .build()) {
            HttpGet get = new HttpGet("https://api.example.com/health");
            int code = client.execute(get, response -> {
                EntityUtils.consume(response.getEntity());
                return response.getCode();
            });
            System.out.println("HTTP status=" + code);

            PoolStats stats = manager.getTotalStats();
            System.out.printf(
                    "leased=%d available=%d pending=%d max=%d%n",
                    stats.getLeased(), stats.getAvailable(),
                    stats.getPending(), stats.getMax());
        }
    }
}
~~~

Đây là **mẫu API phụ thuộc bản HttpClient 5.x cụ thể**, cần dependency đúng và endpoint thử nghiệm được cấp phép. Một số overloads/deprecations và timeout config có thể đổi theo bản; xác nhận javadoc của build đang dùng. `execute` với response handler giúp xử lý/đóng resource theo contract; nếu tự lấy streaming response, phải đọc/close theo API tương ứng. `manager.getTotalStats()` chỉ là snapshot tại thời điểm in; nếu in **sau** khi response hoàn tất, leased có thể đã về 0. Muốn đo saturation phải quan sát theo thời gian khi load đang chạy.

### 11.2. Timeout “connection request” khác “connect”

`setConnectionRequestTimeout` là thời gian chờ borrow từ pool. `connect timeout` là thời gian TCP connect khi phải tạo physical connection (API cấu hình có thể thuộc ConnectionConfig/manager hoặc request config tùy bản). `responseTimeout` chi phối nhận response theo semantics của client, không tự là tổng RPC deadline. Nếu error xuất hiện ngay ở `pending acquire`, đổi socket connect timeout không phải phương án khắc phục trực tiếp.

### 11.3. Per-route làm total stats đánh lừa

Nếu `leasedTotal=10/80` nhưng `pendingRoute=60` cho `api-a:443` và `leasedRoute=10/10`, bottleneck nằm ở **per-route cap** hoặc endpoint response chậm. Kiểm `manager.getStats(route)` theo route đúng của client, kể cả proxy route, bên cạnh tổng pool. Không tăng maxTotal một cách mù quáng.

### 11.4. Evict expired/idle và stale validation

HttpClient 5 có cơ chế connection lifetime, idle eviction/validation và keep-alive strategy tùy version/config. Cần cân đối với server/LB idle timeout. Eviction chỉ tác động connections **không đang leased** hoặc theo quy tắc implement; nó không thể buộc code ứng dụng trả một response stream bỏ quên.

## 12. OkHttp: quản lý Response và giới hạn Dispatcher

### 12.1. Một client dùng lại

~~~java
import okhttp3.ConnectionPool;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import java.util.concurrent.TimeUnit;

public final class OkHttpExample {
    private static final ConnectionPool POOL =
            new ConnectionPool(10, 5, TimeUnit.MINUTES);

    private static final OkHttpClient CLIENT = new OkHttpClient.Builder()
            .connectionPool(POOL)
            .connectTimeout(3, TimeUnit.SECONDS)
            .readTimeout(5, TimeUnit.SECONDS)
            .callTimeout(10, TimeUnit.SECONDS)
            .build();

    public static int status(String url) throws Exception {
        Request req = new Request.Builder().url(url).get().build();
        try (Response response = CLIENT.newCall(req).execute()) {
            // Nếu đọc body, dùng đúng API/giới hạn bytes theo use case.
            return response.code();
        }
    }
}
~~~

`Response.close()` được gọi nhờ `try-with-resources`, quan trọng vì response body/connection resources phải được xử lý đúng. Mẫu chỉ giải thích resource lifecycle, không có cơ chế logging/metrics đầy đủ; cần dependency OkHttp và endpoint hợp lệ. Không tạo mới `OkHttpClient` trên mỗi request.

### 12.2. Pool metrics và dispatcher không giống nhau

OkHttp `ConnectionPool.connectionCount()` và `idleConnectionCount()` cho biết số connections vật lý ở pool theo API; chúng không cung cấp đầy đủ `leased/pending per route` giống Apache HttpClient. OkHttp `Dispatcher` có giới hạn concurrency và hàng đợi **đối với asynchronous calls** (ví dụ `maxRequests`, `maxRequestsPerHost`); synchronous calls do caller thread quản lý, không nên suy mọi pool/acquire hoạt động như Dispatcher queue.

Một queue `Dispatcher.queuedCallsCount()` tăng có thể do async concurrency limit, không phải pool vật lý hết sockets. Dùng `Dispatcher.runningCallsCount()`, request latency, call failure và connection event telemetry để kiểm nguyên nhân.

### 12.3. HTTP/2 chia sẻ connection

Với HTTP/2, nhiều calls có thể chia sẻ TCP connection. Số physical connections nhỏ trong `ConnectionPool` không tự đồng nghĩa pool starvation; cần biết stream concurrency/flow-control, connection health, body consumption và async queue. Một GOAWAY/stream reset có thể là lifecycle bình thường trong rolling deployment; retry semantics vẫn cần kiểm idempotency.

## 13. Reactor Netty và reactive pools: pending không chỉ là threads

### 13.1. ConnectionProvider có hàng đợi async

Ví dụ concept với Reactor Netty HTTP client:

~~~java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

public final class NettyPoolExample {
    public static HttpClient build() {
        ConnectionProvider provider = ConnectionProvider.builder("outbound-api")
                .maxConnections(50)
                .pendingAcquireMaxCount(100)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .metrics(true)
                .build();

        // provider phải được chia sẻ và dispose khi app shutdown.
        return HttpClient.create(provider)
                .responseTimeout(Duration.ofSeconds(5));
    }
}
~~~

Ví dụ là API kiểu Reactor Netty 1.x; một số method/metrics khác nhau theo version, và production nên đăng ký provider làm managed bean, disposal chính xác ở shutdown. `pendingAcquireMaxCount` là giới hạn borrowers chờ, không trực tiếp là số TCP sockets. Một client được tạo theo request có thể tạo nhiều connection providers vô tình.

### 13.2. Event loop blocking làm chẩn đoán sai

Trong WebFlux/Reactor Netty, code blocking DB/HTTP chạy trên event-loop threads có thể làm response callback chậm, connection không được trả, pending acquisitions tăng. Khi đó “pool cạn” có thể là hậu quả **event-loop starvation**. Thread dump/log có thể thấy event loops chạy blocking JDBC/file I/O hay `Thread.sleep` không đúng scheduler. Sửa việc blocking/cancellation propagation và giới hạn concurrency trước khi tăng max connections.

### 13.3. Metrics thường gặp

Các metrics với tiền tố dạng `reactor.netty.connection.provider.*` có thể có `active.connections`, `idle.connections`, `pending.connections` hoặc pending acquire timer theo version/config. Không hardcode dashboard metric name từ bài này mà không kiểm metrics thực xuất qua Micrometer/Actuator; labels name/id/remote address và pool provider instance rất quan trọng. Đặc biệt reactive client có thể đăng ký nhiều pools theo host/remote; tổng service count không chỉ là một pool.

## 14. Khi một idle socket đã “chết” mà pool chưa biết

### 14.1. Graceful close và abrupt reset

**FIN** biểu diễn TCP half-close/graceful shutdown ở một chiều; **RST** từ chối/hủy connection nhanh. Server/LB có thể gửi FIN khi idle timeout, client TCP stack nhận và biết connection đóng, nhưng race giữa idle eviction và checkout vẫn có thể khiến app nhìn thấy EOF ở request tiếp theo. Nếu RST xảy ra, exception thường là reset; **không phải mọi RST là stale reuse**.

~~~text
t0    Request #1 hoàn tất; socket vào idle pool
t+50  Backend/LB quyết định idle timeout, gửi FIN hoặc RST
t+60  Pool checkout socket cũ trong race/không validate
t+60  Request #2 thất bại ngay trong write/read
t+61  New TCP/TLS connection success
~~~

Packet capture tại client, gateway và server giúp phân biệt “server chủ động close khi idle” với “client tự gửi RST do early body close”. Nên ghi 5-tuple và thời điểm trước/sau reuse.

### 14.2. Silent drop ở NAT/firewall

Stateful NAT/firewall có thể **xóa mapping** sau idle mà không gửi FIN/RST tới endpoint. Guest OS vẫn thấy `ESTABLISHED`, pool tưởng socket hợp lệ; khi app gửi data mới, packet/reply không đến ⇒ retransmission và timeout. TCP keepalive probes có thể giúp phát hiện half-open theo OS settings nhưng **không** bảo đảm phát hiện trước deadline nghiệp vụ, và không tự sửa app holding resource.

### 14.3. Stale reuse khác TCP CLOSE_WAIT

`CLOSE_WAIT` trên client cho biết peer đã gửi FIN và local TCP stack chưa đóng local socket. Nếu có nhiều CLOSE_WAIT kéo dài, nghi **application chưa close socket/stream** sau peer close hoặc lifecycle vấn đề; không đồng nhất với pool cạn. Một số connection states như `TIME_WAIT` là cơ chế TCP bình thường sau active close, không tự chứng minh leak.

### 14.4. Tại sao “retry một lần là pass” chưa đủ?

Retry thường tạo connection mới hoặc chọn endpoint khác, nên có thể pass khi stale idle socket bị loại bỏ. Nhưng nó cũng có thể pass vì backend recover, DNS chọn IP khác, leader election hoàn tất hoặc tải giảm. Cần kiểm event: attempt 1 **reused aged connection?** attempt 2 **new connection?**, packet FIN/RST, route/endpoint và thời gian idle. Không bật retry cho POST/non-idempotent calls mà không có idempotency handling.

## 15. Keep-alive, max age, idle timeout và validation policy

### 15.1. Các loại thời gian không đồng nghĩa

| Cấu hình | Đếm từ đâu | Tác dụng thường gặp |
| --- | --- | --- |
| Client pool maxIdleTime | Lần sử dụng cuối/đưa vào pool | Evict socket idle lâu |
| Client maxLifeTime/TTL | Tạo physical connection | Hạn chế reuse socket quá già |
| Server keep-alive idle timeout | Lần data/HTTP request phù hợp | Đóng persistent connection không hoạt động |
| LB/proxy idle timeout | Không có traffic trên flow theo policy | FIN/RST hoặc delete state |
| NAT mapping idle TTL | Last packet/connection state theo NAT | Hết mapping; có thể silent |
| DB idle session timeout | Session không có thao tác theo DB | Server đóng session |
| Pool keepalive/validation | Lịch health check hoặc checkout | Phát hiện một số broken sockets |
| TCP keepalive | OS TCP idle probes theo config | Phát hiện half-open, không là HTTP keep-alive |

Tất cả giá trị **phụ thuộc sản phẩm và phiên bản**. Không lấy một idle timeout có vẻ hợp lý (ví dụ 60s) rồi gán cho AWS ALB, NGINX, Envoy, DB, NAT và Java client đồng loạt. Đọc config và log thực.

### 15.2. Nguyên tắc cấu hình phòng stale reuse

Nếu biết chắc LB đóng idle connections sau 60s, client có thể evict/validate idle connections **trước ngưỡng** theo chính sách có headroom, kết hợp retry an toàn khi có race. Nhưng các thiết bị trung gian khác có timeout ngắn hơn; cần tìm **minimum effective idle threshold dọc path**. Cấu hình quá thấp gây connection churn, DNS/TCP/TLS overhead và NAT port pressure; quá cao tăng xác suất reuse broken sockets.

### 15.3. Validation-on-borrow không hoàn toàn loại trừ race

Một pool/DB driver kiểm socket trước checkout vẫn có khoảng **time-of-check/time-of-use**: peer có thể đóng sau validate nhưng trước query. Health check có thể false healthy khi chỉ kiểm TCP open mà app service đang fail. Để khắc phục cần phối hợp timeout/lifetime/validation, app-level idempotent retry và backend deploy/draining policies; không kỳ vọng một `isValid()` đảm bảo connection bất tử.

### 15.4. HikariCP idle keepalive khác active transaction

Hikari keepalive thường kiểm **idle connections**, không chen vào một transaction đang dùng connection. Khi DB/PG proxy đóng idle sessions, pool có thể kiểm và thay; khi app giữ connection lâu và không chạy query, pool khó tự ý thay vì sẽ phá transaction state. Ghi server-side `idle_in_transaction_session_timeout` hoặc chính sách tương đương (nếu DB dùng) và xử lý transaction scope; không bật Hikari keepalive để chữa active long holds.

## 16. Lỗi Java thường gặp: exception có ý nghĩa hạn chế

| Exception/log ví dụ | Lớp nghi vấn đầu tiên | Chưa thể kết luận |
| --- | --- | --- |
| `SQLTransientConnectionException: Connection is not available, request timed out` | Borrow JDBC pool timeout | DB host unreachable hay code leak cụ thể |
| `Timeout waiting for connection from pool` / `ConnectionPoolTimeoutException` | HTTP pool acquisition queue | TCP SYN timeout của backend |
| `java.net.ConnectException: Connection refused` | TCP RST/active reject, service port/listener | Packet silently dropped hoặc DNS luôn sai |
| `java.net.SocketTimeoutException: connect timed out` | New TCP connect không hoàn tất | DNS/return path/firewall nào drop |
| `java.net.SocketTimeoutException: Read timed out` | Chờ response bytes | Pool acquisition timeout |
| `java.net.SocketException: Connection reset` | TCP RST trên socket đang dùng | Nhất thiết stale reuse; có thể deploy/proxy/server crash |
| `java.net.SocketException: Broken pipe` | Write trên socket bị đóng/reset | Nhất thiết server crash hay LB idle |
| `EOFException` / unexpected end of stream | Response đóng sớm/thiếu bytes | Nhất thiết network fault; framing/server cũng có thể lỗi |
| `NoHttpResponseException` (Apache HttpClient) | Peer không gửi valid HTTP response, có thể stale reuse | Mọi HTTP servers down |
| `SSLHandshakeException` | TLS negotiation/trust/mTLS/ALPN | TCP route chưa tồn tại |
| `UnknownHostException` | DNS/name resolution | Pool thiếu capacity |
| `RejectedExecutionException` | Thread/executor queue/rejection | HTTP pool max đã chạm |
| `TimeoutException` / `CancellationException` | Deadline/cancellation tại abstraction | Remote chắc chắn không xử lý request |

Exception names, message và stacktrace có thể thay theo JDBC driver, Apache HC4/HC5, OkHttp, Reactor Netty và JDK. **Log một exception là bằng chứng về điểm phát hiện lỗi, không luôn là nơi lỗi phát sinh**: một response timeout có thể do server thread starvation; một borrow timeout có thể là hậu quả DB query chậm.

### 16.1. Gắn exception với giai đoạn request

~~~text
Request ID = 8f2... (minh họa)
pool.acquire.start  09:10:00.000
pool.acquire.ok     09:10:01.800
tcp.connect         skipped (reused socket)
http.request.sent   09:10:01.810
http.response.start 09:10:01.830
response.closed     09:10:01.835
request.end         09:10:01.840

Total = 1,840 ms
Pool wait = 1,800 ms
Backend HTTP = 25 ms
~~~

Nếu chỉ nhìn tổng 1,84s, dễ đổ lỗi backend network chậm. Thực tế phần lớn thời gian **đã mất trước khi network request được gửi**, nên ưu tiên pool queue/hold duration, không tăng TCP connect timeout.



## 17. JVM thread dumps: borrower đang chờ, đang giữ hay bị kẹt?

### 17.1. Thu thread dump có kiểm soát

Trên host/container có quyền và JDK tools tương thích JVM, đọc PID và thu **một vài snapshots có UTC**:

~~~bash
# Ví dụ Linux, chỉ dùng với JVM process đã được phép kiểm tra.
jcmd -l

# Thay PID bằng Java process ID thật.
jcmd PID Thread.print -l

# Nếu dùng jstack và quyền phù hợp:
jstack -l PID
~~~

`jcmd -l`/`jstack` có thể không hoạt động ở image JRE/distroless, khác namespace PID, thiếu quyền attach hoặc JVM đã bật hạn chế. Không vì vậy mà kết luận service “không có threads”. Trong container, lấy PID theo namespace/process đã xác nhận; không attach JVM khác vì các services có tên gần giống.

Thread dumps có thể chứa stack, class names, hostnames, SQL/query text, request attributes; áp dụng chính sách dữ liệu nội bộ. Lấy vài samples cách nhau phù hợp hơn một dump duy nhất. Không thu dumps liên tục nhiều phút ở production khi chưa đánh giá overhead.

### 17.2. Nhận diện waiting borrower

Trong HikariCP, Apache HttpClient, Netty hoặc framework async, stack/async traces có thể cho thấy các nơi chờ connection (tên methods thay version):

~~~text
HTTP request worker thread:
  ... Awaiting connection lease / acquire
  ... Pool.getConnection / leaseConnection

JDBC request worker:
  ... HikariPool.getConnection
  ... DataSource.getConnection

Separate worker thread:
  ... executeQuery / socketRead / remote HTTP call
~~~

Không đồng nhất thread state `WAITING` với “connection leak”: Java threads có thể WAITING trong thread pool, scheduler, queue, backpressure bình thường. Phải xem **stack tại điểm chờ**, pool `leased/idle/pending` và request IDs.

### 17.3. Tìm các luồng đang giữ tài nguyên

Một thread bị kẹt ở `PreparedStatement.executeQuery` hoặc `SocketInputStream.read` trong khi đang giữ JDBC connection có thể làm những threads khác chờ pool. Một thread giữ monitor/transaction lock cũng có thể gây hold dài. Cần connection borrow traces và instrument wrapper để liên kết **lease ID (không chứa secret)** với call stack, transaction ID và application request ID.

Thread dump **không thể luôn cho biết chính xác object Connection nào đang leased**, đặc biệt khi app dùng virtual threads hoặc async/reactive callbacks. Dùng instrumentation/metrics/provider-specific diagnostics thay vì suy từ tên thread.

### 17.4. Virtual threads và event loops

Java virtual threads (trong các bản JDK hỗ trợ) cho phép số lượng tasks lớn hơn platform threads, nhưng **không làm tăng số physical DB connections**. Nếu hàng nghìn virtual threads chờ `DataSource.getConnection()`, pool max vẫn là trần; thread dump truyền thống có thể không hiển thị đầy đủ virtual threads tùy JDK/tool. Dùng JFR/virtual-thread-aware diagnostics theo version. Với event-loop clients, một ít platform threads bị blocking có thể làm release callbacks chậm và queue tăng, dù số threads không lớn.

## 18. Java Flight Recorder, GC và CPU: các nguyên nhân gián tiếp

### 18.1. Đo thay vì đoán

JDK Flight Recorder (JFR) có thể cung cấp Java socket read/write events, allocation, thread scheduling, locks, GC và runtime observability theo phiên bản/settings. Một số events cần bật và có thể không phản ánh mỗi I/O operation hoặc mọi native/Netty path. Không mặc định JFR có “pool acquire event” sẵn cho Hikari/HttpClient: cần instrumentation của ứng dụng/library.

Ví dụ **chỉ sau khi được phép**:

~~~bash
# Lệnh minh họa; tạo một file JFR trên máy người vận hành.
jcmd PID JFR.start name=network-diagnosis settings=profile duration=60s filename=network-diagnosis.jfr

# Xem trạng thái recording với đúng PID.
jcmd PID JFR.check
~~~

JFR là công cụ chẩn đoán có thể có overhead và chứa dữ liệu nội bộ. Chỉ lưu file với scope/retention/permissions phù hợp; nếu JVM/JDK không hỗ trợ tùy chọn, dùng `jcmd PID help JFR.start` theo runtime thực. Không chạy profilings nặng cùng incident khi service đang quá tải mà chưa có assessment.

### 18.2. GC pause làm pending tăng nhưng không nhất thiết leak

Khi stop-the-world GC kéo dài, application callbacks/releases bị trễ; pool pending queue có thể tăng cùng request latency. Điều này không tự nói connection leak; đối chiếu **GC pause timeline** với leased/pending/throughput. Nếu GC xử lý xong, active connections nhanh chóng trở về mức bình thường thì ưu tiên memory/GC pressure hoặc overload, không đổi Hikari maxLifetime như fix.

### 18.3. CPU throttling và executor starvation

Trong container, CPU quota/throttling có thể làm xử lý response body, completion/cancellation hoặc application thread progress chậm. Pool leases giữ lâu hơn, tạo secondary pool exhaustion. Thu CPU, throttling, run queue, thread pool active/queued, event-loop stalls và application histograms cùng thời điểm. Tăng pool không tăng CPU của backend hoặc giải quyết blocking loops.

### 18.4. JFR socket event và wire packet khác nhau

Socket read/write JFR có thể cho biết Java thread đang chờ I/O hoặc thời lượng. Nhưng Netty async operations và kernel buffering có semantics khác, và JFR event “write x bytes” không chứng minh remote host đã nhận x bytes. Đối chiếu packet capture, TCP retransmission, server logs nếu cần quy lỗi network.

## 19. Linux TCP states và file descriptors: hỗ trợ, không thay pool metrics

### 19.1. Đọc sockets theo PID/remote endpoint

Trong Linux host/container có quyền:

~~~bash
# Tổng quan TCP states.
ss -s

# Các TCP sockets, process/pid nếu có quyền.
ss -tanp

# Ví dụ lọc một remote port/host bằng text, kiểm tuple thực.
ss -tanp | grep ':443'

# File descriptors và socket ownership, có thể cần lsof cài sẵn.
lsof -Pan -p PID -iTCP

# Giới hạn resource của process.
cat /proc/PID/limits
~~~

Tên `PID` là placeholder. Trong container, `ss` có thể nhìn **network namespace hiện tại**, không thấy toàn host hoặc Pod khác. Không dùng host `ss` pass để loại trừ app Pod/sidecar namespace; cần chọn vantage phù hợp.

### 19.2. TCP states gợi ý điều gì?

| State | Ý nghĩa chung | Không tự kết luận |
| --- | --- | --- |
| `ESTABLISHED` | TCP connection đã thiết lập ở stack local | App đã borrow/consume thành công |
| `SYN-SENT` | Đang thử kết nối, chờ SYN-ACK | Pool acquisition đang chờ |
| `CLOSE-WAIT` | Peer đã gửi FIN; local chưa đóng hẳn | Chắc chắn JVM leak; cần stack/FD timeline |
| `FIN-WAIT-1/2` | Local đã khởi đầu close, chờ hoàn tất | Mọi sockets đều stuck |
| `TIME-WAIT` | TCP bảo vệ việc tái sử dụng tuple sau close | Bản thân nó là leak; có thể bình thường |
| `LAST-ACK` | Local chờ ACK cuối cho FIN | Điều kiện pool saturation cụ thể |
| `CLOSED` | Không còn established flow | Socket API đã được trả về pool đúng logic |

`ESTABLISHED` count có thể **lớn hơn, nhỏ hơn hoặc không tương quan tuyến tính** với leased/pending vì HTTP/2, multiple remote targets, proxy sockets, server-side connections, idle keep-alive và JDBC logical handles.

### 19.3. “Too many open files” và ephemeral ports

Nếu file descriptors đạt process `ulimit -n` hoặc ephemeral source ports/SNAT ports bị cạn, tạo TCP connections mới có thể thất bại, làm pool connect failures và queue tăng. Đây **không hẳn là logical connection leak**; kiểm FD count theo thời gian, OS resource logs, `ss` states và caller retry/churn. Đừng tăng file descriptor limit/ephemeral port range toàn host chỉ để che ứng dụng tạo/không đóng sockets liên tục.

### 19.4. Lấy mẫu theo đúng process và time

Ví dụ snapshot:

~~~text
09:00 JVM PID=1234, pool leased=4/20, idle=12, pending=0
09:05 JVM PID=1234, pool leased=20/20, idle=0, pending=65
09:05 ss: ~24 TCP connections tới DB:5432, nhiều ESTABLISHED
09:05 jcmd Thread.print: requests chờ DataSource.getConnection
09:05 DB: 20 sessions từ service, 18 đang chờ row lock
~~~

Đọc hợp lý: JDBC pool bị bão hòa, nguyên nhân trực tiếp có thể là **DB lock contention** giữ connections lâu, không cần gọi 20 sockets ESTABLISHED là “leak”. Muốn kết luận cần DB query/lock/transaction evidence.

## 20. Packet capture: nhận diện stale FIN/RST và silent blackhole

### 20.1. Capture cùng source, destination và port

Khi có quyền trong lab hoặc môi trường production được duyệt:

~~~bash
# Chỉ capture flow thử nghiệm tới target đã được phép.
sudo tcpdump -ni any 'host 192.0.2.20 and tcp port 443'

# Nếu lưu PCAP, giới hạn size/duration và bảo vệ nội dung.
# Khi có TLS, payload thường được mã hóa nhưng metadata vẫn nhạy cảm.
~~~

Địa chỉ `192.0.2.20` chỉ là ví dụ, **không chạy trực tiếp tới địa chỉ tài liệu**. PCAP ở phía client có thể không thấy RST nếu middlebox xóa state âm thầm; cần route/NAT/flow logs hai phía và repeat after idle.

### 20.2. So hai requests có và không có thời gian idle

~~~text
t=00s: client opens TCP/TLS connection #A, HTTP 200
t=01s: response fully closed, connection enters idle pool
t=75s: LB idle policy removes mapping (evidence from config/log)
t=90s: client reuses #A, TCP data retransmitted / connection reset
t=91s: client creates connection #B, handshake OK, HTTP 200
~~~

Để kết luận stale reuse, cần xác nhận **socket A được reuse**, timeout của một middlebox thật, selected endpoint không đổi và failure nằm trong lifecycle idle. Nếu client tự tạo connection B mỗi lần nhưng vẫn fail, ưu tiên route/TLS/backend hoặc DNS thay vì stale pool.

### 20.3. FIN/RST timeline

~~~text
Pattern graceful idle close:
  Server: FIN -> client
  Client: ACK
  Client should eventually close/recycle socket according to pool policy

Pattern abortive close:
  Server/proxy: RST -> client
  Java: read/write fails with reset/EOF (semantics vary)

Pattern silent NAT blackhole:
  No FIN/RST visible at client
  Pool socket appears ESTABLISHED
  After reuse, client data retransmissions; no reply
~~~

Không mọi FIN có nghĩa connection “ngay lập tức không thể đọc”: TCP half-close là theo hướng; HTTP response framing và client semantics quyết định có reuse được không. Không nên suy lỗ hổng bảo mật hoặc lỗi kernel từ một FIN sau idle; đó có thể là behavior bình thường.

### 20.4. Wireshark display filters

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.lost_segment
tcp.stream == N
ip.addr == 192.0.2.20 && tcp.port == 443
~~~

Các biểu thức trên là **Wireshark display filters**, không phải BPF capture filters dùng nguyên xi với tcpdump. TCP sequence/ACK/relative times, số lần retransmits và direction giúp liên kết exception Java với wire events. Với HTTP/2 multiplex, một TCP stream có nhiều logical HTTP/2 streams; PCAP không tự gán Java request ID nếu không có tracing/log correlation.

## 21. Observability thiết kế đúng: hạn chế high cardinality và thiếu context

### 21.1. Bảng metric → mục đích

| Metric | Nhãn/tags nên dùng | Tránh |
| --- | --- | --- |
| Pool active/idle/pending/max | Service, pool name, client/backend group | Raw username/password, full URL chứa token |
| Pool acquire duration histogram | Pool name, endpoint group, outcome | Per-request UUID làm time-series label |
| Connection hold duration | Pool name, operation class | Đưa SQL raw chứa PII vào metric tags |
| New connect/TLS time | Remote service group, IP family | Toàn IP:ephemeral port làm cardinality bùng nổ |
| Timeout/error count | Phase acquire/connect/read/TLS, error class | Gộp tất cả vào một nhãn "network" |
| Retry attempts | Method safety class, downstream, outcome | Chỉ đếm success cuối cùng mà bỏ failed attempts |
| Server downstream latency | Route/template, status class | Full path chứa user IDs |
| JVM GC/event loop metrics | JVM instance/pod/region | In ra heap dump không bảo mật |
| LB/NAT idle resets | Gateway/target group/zone | Xem mọi TCP RST đều là leak |

### 21.2. Trace một request qua pool

~~~text
trace_id=trace-123  (giá trị minh họa)
HTTP ingress          t=0ms
DB acquire start      t=5ms
DB acquire success    t=640ms      acquire=635ms
DB execute            t=650..670ms
DB connection returned t=675ms     hold=35ms
Outbound HTTP acquire t=680ms
HTTP write            t=690ms
HTTP first byte       t=730ms
Response closed       t=740ms
Application end       t=745ms
~~~

Ở đây DB **acquisition wait** chiếm ~635/745ms, còn DB hold chỉ 35ms. Nếu chỉ báo “database query 20ms” thì chưa lý giải p95 latency; phải hiển thị pool pending và borrower hold của requests khác. Traces phải dùng cùng clock/method instrumentation, không log secrets.

### 21.3. Theo dõi một pool instance, không gộp replicas mù quáng

Với 10 replicas, mỗi pool max 20, một instance có leased 20/20 và pending 80 trong khi 9 instances khác idle. Tổng bình quân leased có thể trông khỏe dù một Pod luôn timeout. Dashboard cần per-instance/pod breakdown, pool name, remote origin/route và thời gian. Sizing global phải xét tổng downstream capacity; không tăng mọi replicas vì một instance mất network path.

### 21.4. Logging borrow/return có điều kiện

Khi nghi leak, instrument tại data access layer để ghi **borrow time, return time, operation, sanitized stack trace** với sampling. Không log credentials, full SQL parameters, HTTP Authorization/Cookie hoặc response content. Sampling phải đủ phát hiện giữ bất thường nhưng không bão log hoặc làm CPU tăng thêm trong incident.

## 22. Quy trình khoanh vùng mười hai bước

1. **Chốt symptom**: exception nguyên văn, request ID/trace, giai đoạn fail, thời điểm UTC, số replicas/hosts, sau deploy hay sau idle, tỷ lệ và p95.
2. **Xác định pool chính xác**: JDBC, HTTP/1.1 per route, HTTP/2 streams, Reactor/Netty, Redis hay proxy pool; biết framework và phiên bản.
3. **Đọc cấu hình có hiệu lực**: maxTotal/perRoute/minIdle, pending cap, acquisition/response/connect timeout, idle/lifetime/keepalive, LB/DB idle policy.
4. **Đọc metrics theo thời gian**: active/leased, idle, pending, allocated, acquisition/hold/connect/response histograms, reuses/evictions.
5. **Phân loại hiện tượng**: pool đang full? Borrowers wait? Connections giữ mãi hay trả chậm? Lỗi chỉ sau idle/first request?
6. **Thu thread dump/JFR có giới hạn**: xác định waiters, holder stacks, DB locks/event-loop blocking/GC pauses, số snapshots phù hợp.
7. **Kiểm resource ownership**: JDBC `try-with-resources`, HTTP response body close/consume, cancellation/error branches, app-scoped client lifecycle.
8. **Đo downstream thực**: DB query/transaction duration/locks, HTTP selected target/status, proxy/LB health, CPU/load/connection cap.
9. **Kiểm OS/network nếu thấy connect/reset/EOF**: source namespace/NIC, socket states, FIN/RST/SYN/retrans, NAT/LB idle timeout, DNS/IPv4/IPv6.
10. **Thực hiện đối chứng an toàn**: requests dưới tải thấp/cao, sau idle và trên connection mới, cùng host/port/identity, giới hạn số kết nối.
11. **Sửa đúng tầng**: close leaked handles; giảm hold/locking; tune perRoute/concurrency; idle eviction/validation; sửa LB/NAT/DB idle mismatch; retry chỉ khi an toàn.
12. **Hậu kiểm**: leases giảm khi tải giảm, pending/acquisition p95 hồi phục, stale error giảm, downstream throughput/capacity ổn, TLS/HTTP/SQL nghiệp vụ thành công.

### 22.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
  A["Lỗi ở giai đoạn nào?"] -->|Acquire/borrow| P["Đọc leased/idle/pending/per-route"]
  A -->|TCP connect/TLS| C["DNS/TCP/TLS + selected endpoint"]
  A -->|Read/first response after idle| S["Inspect stale reuse / server/LB/NAT close"]
  P --> B{"Leased tăng và không hồi?"}
  B -->|Có| L["Trace holders, leak hoặc transaction dài"]
  B -->|Không| O["Burst/concurrency + downstream latency"]
  C --> N["Network path, listener, handshake, timeout phase"]
  S --> I["FIN/RST/blackhole evidence; idle/lifetime/validation"]
  L --> V["Close/transaction fix, verified return"]
  O --> V
  N --> V
  I --> V
  V --> H["Canary + metrics + business validation"]
~~~

Nếu exception là `Read timed out` nhưng leased/pending cũng tăng, có thể **read slowness là nguyên nhân làm leases bị giữ lâu**, sau đó acquire timeout là hậu quả. Một root cause có thể xuất hiện ở nhiều nhánh; không fix tất cả bằng cách tăng pool.

### 22.2. Thử nghiệm phân biệt sự kiện xảy ra khi nào

~~~text
Probe A: 5 RPS liên tục, không idle > 5s
Probe B: 5 RPS, rồi idle 90s, gọi lại 1 request
Probe C: 50 concurrent requests trong lab có approval
Probe D: direct new connection tới cùng backend ngoài shared pool
Probe E: same source với response body tiêu thụ/close đầy đủ
~~~

Không chạy các phép thử đồng thời khiến chính bài kiểm gây overload; giữ source/dest/protocol/URL/identity nhất quán. Nếu chỉ B fail request đầu sau idle còn A pass, ưu tiên stale idle reuse. Nếu C fail và leased/pending chạm max, ưu tiên saturation. Nếu pool maxed out ngay cả sau khi stop test, nghi unreturned/leaked handles hoặc long blocking operations.

## 23. Lab có giới hạn: tạo saturation để học cách đọc metrics

### 23.1. Điều kiện an toàn

Lab dùng Java 17+ và thư viện HikariCP + H2 in-memory database (chọn versions tương thích theo build). **Không cần DB production**, không đòi access network bên ngoài. Nếu build không có dependency, code là minh họa dùng để học chứ không phải script tự chạy; không tạo project/file khác trong bài này. Mọi thông số chỉ để tạo hiện tượng trong môi trường thử nghiệm.

### 23.2. Bài thử giữ connection lâu có cleanup

~~~java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

import java.sql.Connection;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class PoolPressureLab {
    public static void main(String[] args) throws Exception {
        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl("jdbc:h2:mem:pool_lab;DB_CLOSE_DELAY=-1");
        cfg.setUsername("sa");
        cfg.setMaximumPoolSize(2);
        cfg.setMinimumIdle(0);
        cfg.setConnectionTimeout(500); // milliseconds, wait for pool

        try (HikariDataSource ds = new HikariDataSource(cfg)) {
            ExecutorService workers = Executors.newFixedThreadPool(6);
            try {
                List<Future<?>> tasks = new ArrayList<>();
                for (int i = 0; i < 6; i++) {
                    tasks.add(workers.submit(() -> {
                        try (Connection c = ds.getConnection()) {
                            // Simulate a long hold, NOT a missing close.
                            Thread.sleep(1_500);
                        } catch (Exception ex) {
                            System.out.println(ex.getClass().getSimpleName());
                        }
                    }));
                }
                for (Future<?> task : tasks) {
                    task.get();
                }
                HikariPoolMXBean mx = ds.getHikariPoolMXBean();
                System.out.println("active=" + mx.getActiveConnections()
                        + " idle=" + mx.getIdleConnections()
                        + " waiting=" + mx.getThreadsAwaitingConnection());
            } finally {
                workers.shutdown();
                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    workers.shutdownNow();
                }
            }
        }
    }
}
~~~

Kết quả có thể thay theo scheduling: một số tasks mượn được connection, các tasks khác sẽ timeout khi chờ >500ms. **Không có leak trong code này**, vì `try-with-resources` trả connection sau khi ngủ; nó minh họa **long hold gây pool exhaustion**. Theo dõi metrics **trong lúc chạy**, không chỉ snapshot cuối khi active đã về 0. Không dùng `Thread.sleep` trong transaction production.

### 23.3. Thí nghiệm quan sát leak warning

Trong một lab khác, có thể bật `leakDetectionThreshold` trên Hikari và cố tình giữ một handle qua thời gian threshold **nhưng cuối cùng vẫn close**, để xem cảnh báo và việc hoàn trả. Đừng giữ connection vô hạn hoặc bỏ close trong code đem vào production. Bằng chứng trọng tâm là **borrow stack + hold duration + return event**, không phải chỉ log “leak detected”.

### 23.4. Lab stale connection cần middlebox/proxy kiểm soát

Trong một lab có HTTP server và reverse proxy riêng, cấu hình **proxy idle timeout ngắn hơn client pool idle policy**, gửi một GET, idle lâu hơn threshold rồi gửi GET tiếp. Quan sát:
- Proxy gửi FIN/RST hay xóa state âm thầm?
- Client nhận biết close và tạo connection mới đúng cách?
- Request sau idle có thất bại không, và ở phase nào?
- Client đã đóng/tiêu thụ body từ request trước chưa?

**Không bảo đảm lab luôn phát sinh lỗi**: client pool khỏe có thể nhận FIN/evict tự động, nên chính kết quả “không stale dù server đóng” cũng là bài học. Muốn mô phỏng silent NAT blackhole cần network isolation được kiểm soát bởi chủ lab, không drop packets trên production firewall.

### 23.5. Tiêu chí lab pass

Lab đạt khi người học:
- Ghi được timestamp của pool active/idle/pending và exception class.
- Phân biệt **long hold** trong code H2 với **unreturned logical handle**.
- Chỉ ra acquisition timeout xảy ra trước khi database query bắt đầu.
- So được sau khi tasks trả connection, active giảm.
- Nêu rõ việc tăng maxPool tạm có thể che triệu chứng nhưng không chữa leak/DB slow query.
- Với stale lab, ghi packet FIN/RST hoặc absence + retry/new connect và không kết luận vượt evidence.

## 24. Bảng triage theo signature

| Signature | Nên thu thêm | Nguyên nhân ưu tiên kiểm | Không nên làm ngay |
| --- | --- | --- | --- |
| Leased=max, idle=0, pending tăng | Hold duration, thread/DB locks, QPS | Saturation, long hold, leak | Tăng pool toàn bộ replicas |
| Leased gần max ngay cả sau hết tải | Borrow/return traces, stack, open transactions | Leak/unreturned handle hoặc blocked work | Restart định kỳ như fix |
| Pending tăng dù total leased thấp | Per-route stats, executor queue, HTTP/2 streams | Per-route cap, async queue, stream limit | Chỉ tăng maxTotal |
| Read timeout tăng và pool đầy sau đó | First-byte/downstream p95, DB locks | Slow downstream giữ leases | Gộp thành pool bug |
| First request sau 90s idle fail, request 2 pass | TCP FIN/RST, LB idle policy, reuse logs | Stale reuse/idle expiry/race | Retry mọi POST vô hạn |
| Socket ESTABLISHED nhưng không reply | PCAP retrans, NAT state/return path | Silent state expiry/blackhole | Chỉ bật pool validation |
| CLOSE_WAIT tăng | FD ownership, stream close paths | Local app chưa close after peer FIN | Tăng ulimit mà không kiểm code |
| TIME_WAIT tăng theo connection churn | Client lifecycle, new TCP rate, LB/NAT ports | Per-request clients/short idle/pool fragmentation | Gọi mọi TIME_WAIT là leak |
| SQLTransientConnectionException | Hikari MXBean, DB sessions, locks | Borrow wait; cần tìm cause of holds | Tăng JDBC query timeout |
| HTTP NoHttpResponseException | Idle age, peer FIN/RST, proxy logs | Stale reuse hoặc abrupt close | Khẳng định DNS lỗi |
| RST trên new connection | Listener/remote deploy/LB health/host firewall | Active reset, service policy | Quy stale pool mà không có reuse |
| Leak warning nhưng connection returned | Operation duration và threshold | Long transaction hoặc false positive | Bắt mọi long transaction là leak |
| Reactive pending tăng, event loop 100% | Thread dump/blocked tasks, Netty metrics | Event loop starvation | Tăng maxConnections không giới hạn |
| JFR GC pauses cùng pending spike | Heap/CPU/GC + pool trend | CPU/GC slowness | Chỉ đổi TCP timeout |
| HTTP/2 streams pending, TCP sockets ít | SETTINGS, stream limits/flow-control | HTTP/2 multiplex bottleneck | Dùng socket count làm pool leased |



## 25. Tình huống A — Pool cạn do tải tăng, không có connection leak

**Bối cảnh giả định:** Java API có HikariCP max 16 connections mỗi replica. Trong giờ nhập dữ liệu, DB latency tăng và pool acquisition bắt đầu timeout.

~~~text
Before burst (per replica):
  QPS using DB = 60/s
  connection hold p95 = 120ms
  Hikari active = 8/16, idle = 8, waiting = 0

During burst:
  QPS using DB = 120/s
  connection hold p95 = 600ms
  Hikari active = 16/16, idle = 0, waiting = 60
  acquisition p95 = 1,800ms; connectionTimeout = 2,000ms
  DB CPU > 90%, slow queries rising

After burst:
  active = 4/16, waiting = 0
~~~

**Phân tích:** pool full trong lúc tải cao nhưng **active trở lại baseline sau khi tải giảm**. Đây phù hợp saturation do nhu cầu đồng thời và DB chậm, **chưa có bằng chứng leak**. Theo Little's Law, 120 requests/giây × 0,6 giây giữ connection trung bình có thể tạo nhu cầu ~72 concurrent leases; con số này chỉ xấp xỉ khi rate/hold time đo được đúng và hệ đang ổn định.

**Cần kiểm:** request concurrency, per-replica arrival rate, DB query/lock time, acquisition/hold histograms, retry behavior và tổng connection budget ở database. Phân biệt slow query **khi đã có connection** với wait do không còn connection.

**Thay đổi đúng tầng:** tối ưu DB/query, giới hạn concurrency/bulkhead, cải thiện backpressure/retry; chỉ tăng pool trong giới hạn DB sessions và khi chứng minh nhu cầu hợp lệ. Không tăng pool 10 replicas lên 500 mỗi replica rồi làm DB quá tải.

**Hậu kiểm:** waiting và acquisition p95 giảm, active về baseline sau peak, downstream CPU/error rate ổn, SQL và nghiệp vụ pass.

## 26. Tình huống B — JDBC connection rò tại nhánh early return

**Bối cảnh giả định:** code repository mượn JDBC connection rồi return sớm khi không tìm thấy user; nhánh đó không đóng `Connection`, `Statement` và `ResultSet`. Sau mỗi request 404, một handle tiếp tục bị leased.

~~~text
UTC       Hikari active/20   idle   waiting
09:00           3           10       0
09:05           8            5       0
09:10          15            0      10
09:15          20            0      70
09:20          20            0     120

Traffic đã giảm nhưng active vẫn 20.
Borrow-stack của cảnh báo leak trỏ về UserRepository.findById.
Code review: Missing close/finally on "not found" return path.
~~~

**Phân tích:** long-term active increase, không hoàn trả khi workload kết thúc và **code path rõ ràng thiếu cleanup** là bằng chứng leak. Một leak warning đơn lẻ chưa đủ, nhưng evidence borrow/return, code review và metrics trend thống nhất.

**Sửa:** dùng `try-with-resources` bao bọc mọi handle, kể cả đường return sớm, exception và cancellation. Test nhánh found/not found/SQL error. Không tăng `maximumPoolSize` vì sẽ chỉ kéo dài thời gian đến khi pool cạn.

**Hậu kiểm:** active giảm sau request, waiting về 0, không còn borrowed connection bỏ quên; tổng DB sessions dưới giới hạn khi nhiều replicas.

## 27. Tình huống C — Long transaction phát leak warning nhưng vẫn trả connection

**Bối cảnh giả định:** Hikari `leakDetectionThreshold` 10s. Một Java transaction mượn JDBC connection, cập nhật DB rồi gọi remote HTTP API; upstream chậm 40 giây trước khi trả response. Transaction hoàn tất và close connection sau 41 giây.

~~~text
10:00:00   Borrow JDBC connection; begin transaction
10:00:00   SQL update A: 15ms
10:00:01   Remote HTTP call blocks for 40 seconds
10:00:10   Hikari suspected leak warning
10:00:41   Commit; logical Connection.close(); return to pool
10:00:41   Pool metrics active decreases; waiting resumes
~~~

**Phân tích:** đây là **long hold**, chưa phải leak vĩnh viễn. Pool warning là tín hiệu hữu ích vì một transaction đang giữ scarce resource quá lâu. Long hold có thể giữ DB locks và gây pool saturation cho requests khác, ngay cả khi code luôn close.

**Kiểm chứng:** transaction/request traces, remote HTTP latency, DB lock/wait, borrow/return logs, timing của leak warning và return event. Cảnh báo không có return event sau timeout có thể là leak hoặc work thực vẫn đang kẹt — cần stack.

**Sửa:** thiết kế lại transaction scope, không giữ DB connection qua remote HTTP call khi business semantics cho phép; cân nhắc outbox/saga/compensation cho distributed consistency, request deadline, retry idempotent. Không chỉ tắt leak detector để hết log.

**Hậu kiểm:** hold p95 và DB lock durations giảm, transaction correctness giữ nguyên, pending acquisition và slow requests giảm khi remote upstream chậm.

## 28. Tình huống D — Apache HttpClient vướng maxPerRoute dù maxTotal còn dư

**Bối cảnh giả định:** outbound HttpClient 5 classic dùng `maxTotal=100`, `maxPerRoute=10`. Billing API chậm đột ngột và callers tới cùng route chờ quá lâu.

~~~text
Total pool stats:
  leased=13, available=25, pending=65, max=100

Route billing-api.example.com:443:
  leased=10, available=0, pending=65, max=10

Response p95 billing API:
  4.5 seconds, formerly 100ms

Pool connection request timeout:
  2 seconds
~~~

**Phân tích:** số leased tổng thấp **không phủ định route-specific saturation**. Tại route billing, 10/10 connections đang busy, 65 borrowers pending. Nhưng nguyên nhân sâu hơn có thể là upstream response latency tăng hoặc response body không được close, không nhất thiết per-route cap đặt quá nhỏ.

**Kiểm chứng:** exact `HttpRoute` (scheme/host/port/proxy), per-route pending/leased, response time, client handler/stream close, backend request IDs, retries, downstream capacity.

**Sửa:** tối ưu upstream, xử lý body lifecycle và concurrency; điều chỉnh per-route quota khi có capacity headroom. Không chỉ tăng maxTotal. **Hậu kiểm:** acquire p95, route pending và HTTP SLO hồi phục mà backend không quá tải.



## 29. Tình huống E — OkHttp Response không được close trên nhánh lỗi

**Bối cảnh giả định:** Java service dùng OkHttp gọi file API. Khi response code là 404, code return sớm mà không đóng `Response`. Khi lượng 404 tăng, response bodies và kết nối không được cleanup đúng cách, FD/socket/connection pool usage biến động và request latency tăng.

**Mẫu anti-pattern:**

~~~java
// CỐ TÌNH SAI để phân tích, KHÔNG DÙNG trong production.
Response resp = client.newCall(request).execute();
if (resp.code() == 404) {
    return null; // Không close Response/body
}
return resp.body().string(); // Nhánh success cũng không close Response
~~~

**Dữ liệu điều tra:**

~~~text
App logs:
  Increased 404 responses after a feature deploy

Code:
  Response is never closed in the 404 branch

OkHttp:
  Connection counts/idle and Dispatcher metrics change
  More new connections or retained resources
  Some long waits and resource warnings
~~~

**Phân tích:** lỗi quản lý HTTP response resources khác JDBC leak, nhưng cùng cơ chế **resource borrowed mà không released hợp lệ**. Tác động tới sockets/pool còn phụ thuộc HTTP/1.1 vs HTTP/2, version và body semantics. Không khẳng định luôn đúng tỷ lệ “1 unclosed response = 1 leaked socket” nếu thiếu instrumentation.

**Sửa:**

~~~java
import java.io.IOException;
import okhttp3.Request;
import okhttp3.Response;

// Client được tạo dùng chung, không new OkHttpClient() ở mỗi request.
try (Response response = client.newCall(request).execute()) {
    if (response.code() == 404) {
        return null;
    }
    if (!response.isSuccessful()) {
        throw new IOException("HTTP " + response.code());
    }
    return response.body() == null
            ? ""
            : response.body().string();
}
~~~

Đối với payload lớn, không dùng `string()` đọc toàn body vào RAM; stream với giới hạn và cleanup phù hợp. **Hậu kiểm:** tất cả success/error/cancel paths close response, connection usage hồi phục sau burst, không tăng TCP churn và business semantics 404 đúng.

## 30. Tình huống F — HTTP idle socket bị LB đóng trước khi client evict

**Bối cảnh giả định:** Java HTTP connection pool giữ idle connections dài hơn load balancer upstream. Server/LB đóng idle connection sau một khoảng ngắn (ví dụ 60 giây theo config đã được xác minh). Request liên tục pass, nhưng request đầu tiên sau 90 giây nhàn đôi lúc gặp EOF/RST.

~~~text
t=00s   HTTP response 200, body fully consumed
t=01s   Connection A enters idle pool
t=61s   LB idle close, sends FIN/RST according to behavior
t=90s   Client checks out A in a race; request fails early
t=91s   Client establishes B; new request succeeds

Pool:
  leased below max
  pending acquisition approximately zero
Exception:
  NoHttpResponseException / unexpected EOF / Connection reset
~~~

**Phân tích:** pattern phù hợp **stale reuse sau idle** nhưng cần xác nhận connection A thực được reuse, LB close event và timestamp/5-tuple khớp. Một Java client khỏe có thể quan sát FIN rồi loại bỏ idle connection, vì vậy chỉ biết LB idle 60s **không bảo đảm** request 90s sẽ lỗi. Một RST khác có thể do server crash/deploy hoặc proxy.

**Kiểm chứng:** so request ngay sau idle 5s/30s/90s với cùng endpoint, PCAP FIN/RST, connection IDs/ages, LB idle setting, exception phase, selected DNS target, client reuse/new-connect metrics.

**Sửa:** cấu hình idle eviction/validation và max lifetime ngắn hơn effective idle timeout (có headroom), close/consume body, xử lý race bằng retry có giới hạn cho idempotent request. Không bật retry vô hạn cho POST. **Hậu kiểm:** first-after-idle error rate về baseline mà không tạo TCP/TLS handshakes/CPU/NAT pressure bất thường.

## 31. Tình huống G — NAT/firewall xóa state âm thầm, OS vẫn ESTABLISHED

**Bối cảnh giả định:** service có connection HTTP keep-alive qua stateful NAT/firewall. Sau 5 phút idle, NAT mapping hết hạn mà không gửi FIN/RST. JVM thấy TCP socket vẫn `ESTABLISHED`; pool không biết flow thực đã bị quên ở middlebox.

~~~text
09:00  Client creates TCP connection A, GET /health => 200
09:01  Connection A returned to idle pool
09:06  NAT idle mapping removed silently (hypothesis)
09:08  Client reuses A, sends TCP data
09:08  PCAP: retransmissions, no response, no FIN/RST
09:08  Client read timeout
09:09  New TCP connection B with new mapping, HTTP 200
~~~

**Phân tích:** absence of FIN/RST + TCP retransmissions sau idle + NAT state/timeout telemetry tương ứng gợi ý **silent state expiry**. Chỉ nhìn `ss ESTABLISHED` không xác minh khả năng end-to-end deliver. Tuy nhiên cùng triệu chứng có thể xuất hiện khi remote target thay đổi, return route sai hoặc server overload; muốn quy NAT phải có matched evidence ở boundary/vantage.

**Kiểm chứng:** timestamps, source/destination/pre-post-NAT tuples, NAT mapping timeout/logs, client và server captures, new connection behavior, selected IP/port, pool idle age và network policy. Không sửa whole-node TCP keepalive trước khi biết path.

**Sửa:** điều chỉnh idle eviction/validation, app heartbeat/TCP keepalive nếu phù hợp chi phí/lifetime, hoặc NAT timeout theo kiến trúc có approval. Idempotent retry có budget; với giao dịch không idempotent phải xử lý duplicate side effects và request outcome ambiguity. **Hậu kiểm:** probes sau idle dài hơn old threshold pass, NAT state và request latency ổn, không tạo heartbeat flood.

## 32. Tình huống H — Reactor Netty pending tăng vì event-loop bị block

**Bối cảnh giả định:** WebFlux service dùng Reactor Netty ConnectionProvider max 50. Một change chạy JDBC blocking call trực tiếp trên reactive event-loop thread, kéo dài callback/response consumption. Pending acquisition tăng, team tưởng pool quá nhỏ và muốn đặt max 500.

~~~text
Netty pool:
  active near max=50
  pending acquisition rising
  pending timeouts increasing

Thread dump/JFR:
  event-loop threads blocked in JDBC or Thread.sleep

Backend:
  TCP connect RTT mostly normal for completed requests
  API processing p95 normal for received requests

After fixing event-loop blocking:
  pending falls, completion latency improves
~~~

**Phân tích:** nếu event-loop không tiến triển, HTTP responses/cancellation/release callbacks bị trì hoãn; pool queue là **hậu quả**. Vẫn phải loại trừ backend chậm hoặc HTTP/2 stream flow-control. Không thể chữa blocking thread bằng cách chỉ tăng physical connection count.

**Kiểm chứng:** JFR/Netty event-loop/blocking diagnostics, Reactor connection provider metrics, pending/active, app traces response consumption, CPU throttling, backend received vs client initiated requests và timeouts.

**Sửa:** chuyển blocking I/O sang scheduler/worker pool phù hợp hoặc dùng nonblocking DB/client, giới hạn concurrency, propagate cancellation/timeout và close response đúng cách. Không tạo unbounded pending queue. **Hậu kiểm:** event-loop latency, pool pending, application p95, backend load và error rate đạt SLO dưới workload tương đương.



## 33. Ba mươi bài tập tự kiểm tra có đáp án

### Bài 1 — Phân biệt leased và TCP socket

JDBC pool Hikari có `active=0, idle=10, total=10`. Trên OS thấy 10 connections `ESTABLISHED` tới DB. Đây có phải leak không?

**Đáp án:** Chưa. Connections có thể đang idle trong pool để reuse; `close()` của logical JDBC Connection trả về pool chứ không nhất thiết đóng physical TCP. Chỉ nghi leak khi leased tăng không giảm hoặc resource ownership thiếu cleanup.

### Bài 2 — Chạm max và pending tăng

Pool max 20, leased=20, idle=0, pending=80. Có thể kết luận chắc pool quá nhỏ không?

**Đáp án:** Không. Có **pool saturation**, còn nguyên nhân có thể là tải cao hợp lệ, queries chậm, long transactions, leak, thread starvation hoặc backend giới hạn. Đo hold time và throughput/DB latency trước khi sizing.

### Bài 3 — Phân biệt long hold và leak

Một JDBC Connection được borrow 45 giây vì transaction gọi upstream chậm, sau đó close thành công. Hikari leak detector đã cảnh báo ở giây 10. Có phải leak vĩnh viễn?

**Đáp án:** Không. Đây là long hold; warning là tín hiệu suspected leak nhưng connection đã returned. Nên thu hẹp transaction scope và kiểm upstream latency/timeout.

### Bài 4 — Công thức concurrency

Một service xử lý ổn định 80 operations/giây, mỗi operation giữ một connection trung bình 0,25 giây. Nhu cầu concurrency trung bình ước bao nhiêu?

**Đáp án:** \(L \approx \lambda W = 80 \times 0{,}25 = 20\) active connections. Đây là trung bình ở steady state, không bao gồm tail latency, bursts, headroom và limits phía downstream.

### Bài 5 — Pool wait khác TCP connect

Client bị `Timeout waiting for connection from pool` sau 2 giây. Có thể nói SYN bị firewall chặn 2 giây đó không?

**Đáp án:** Không. Request có thể chưa mượn được socket để gửi TCP SYN. Thu acquire/leased/pending metrics; nếu physical connection creation cũng đang diễn ra, tách connect duration riêng.

### Bài 6 — Hikari connectionTimeout

`connectionTimeout=2000ms` của Hikari có cắt SQL query đang chạy sau 2 giây không?

**Đáp án:** Không. Nó liên quan chờ lấy connection từ pool. Query/transaction/read timeout của driver/DB và end-to-end deadline là các tầng khác.

### Bài 7 — Per-route Apache HttpClient

`maxTotal=100`, `maxPerRoute=10`; `leasedTotal=10` và `pending=100` cho cùng API host. Vì sao tăng maxTotal lên 200 chưa giải quyết?

**Đáp án:** Route đó vẫn bị cap 10. Xem per-route stats, hold time, upstream latency, response closure; chỉ tăng per-route nếu backend capacity và concurrency policy cho phép.

### Bài 8 — HTTP/2 một socket, nhiều requests

OS thấy 1 TCP/TLS connection nhưng ứng dụng có 30 concurrent HTTP/2 requests. Đó có phải đếm socket sai không?

**Đáp án:** Không. HTTP/2 multiplex logical streams trên TCP; peer stream concurrency/flow-control và client queue là những limits khác số physical sockets.

### Bài 9 — HTTP/2 GOAWAY

Sau rolling deploy, client log có GOAWAY và một số requests được thử lại. Có thể gắn ngay là pool leak không?

**Đáp án:** Không. GOAWAY có thể là graceful drain HTTP/2; kiểm stream IDs, application retries, exceptions, connection lifetime và idempotency. Pool leak đòi evidence unreturned resources.

### Bài 10 — JDBC code early return

Code `Connection c = ds.getConnection(); if (notFound) return null;` nhưng không `finally`. Sửa cách nào?

**Đáp án:** Dùng `try (Connection c = ds.getConnection()) { ... }` và đóng Statement/ResultSet qua try-with-resources. Test success, no data và exception paths.

### Bài 11 — Java HttpClient ofInputStream

JDK HttpClient dùng `BodyHandlers.ofInputStream()`. Tại sao caller phải quản lý InputStream?

**Đáp án:** Stream có lifecycle gắn response/connection. Đọc hoặc close hợp lệ để giải phóng resource; bỏ mặc stream có thể làm connection không reuse/được trả đúng lúc. Đóng sớm có thể đóng physical socket thay vì reuse.

### Bài 12 — OkHttp response không close

OkHttp code return ngay khi HTTP status 404 nhưng không close Response. Hậu quả có thể là gì?

**Đáp án:** Response body/connection resources không được cleanup hợp lệ; FD/socket churn hoặc retained resources/queue issues tùy protocol/client version. Dùng `try-with-resources` và xử lý body đúng ngay ở error branch.

### Bài 13 — Dispatcher và pool trong OkHttp

`Dispatcher.queuedCallsCount()` tăng nhưng `ConnectionPool.idleConnectionCount()` vẫn còn. Có thể nói physical pool cạn không?

**Đáp án:** Chưa. Dispatcher có giới hạn async concurrency độc lập với connection pool; cần kiểm queued vs running calls, stream limits, source identity và response progress.

### Bài 14 — Reactor Netty pending

Pending acquires tăng, event-loop threads đều đang thực hiện blocking JDBC. Nguyên nhân ưu tiên kiểm là gì?

**Đáp án:** Event-loop starvation làm callbacks/cancellation/connection release chậm. Sửa blocking placement/scheduling và giới hạn concurrency; không chỉ tăng maxConnections.

### Bài 15 — HikariMXBean reading

`active=20, idle=0, total=20, threadsAwaitingConnection=50`. Có thể khẳng định có 50 TCP connections ở trạng thái SYN-SENT không?

**Đáp án:** Không. Đây là 50 Java threads chờ borrow logical JDBC Connection; họ chưa nhất thiết tạo socket hay gửi SYN.

### Bài 16 — Leak detector false positive

Hikari cảnh báo suspected leak sau 10s và sau 20s log cho biết connection returned. Kết luận gì?

**Đáp án:** Một connection đã bị giữ lâu hơn threshold nhưng được hoàn trả. Kiểm long transactions/DB locks/upstream calls; warning không chứng minh leak vĩnh viễn.

### Bài 17 — Keep-alive của TCP vs HTTP

Bật OS TCP keepalive có tự trả JDBC Connection mà code quên close về pool không?

**Đáp án:** Không. OS keepalive kiểm trạng thái TCP; application ownership/Connection.close cần thực hiện riêng. HTTP keep-alive và pool idle TTL cũng là các tầng khác.

### Bài 18 — FIN sau idle

PCAP cho thấy LB gửi FIN sau idle timeout. Có thể chắc request kế tiếp sẽ fail không?

**Đáp án:** Không. Pool/client có thể nhận FIN và evict socket trước reuse. Chỉ kết luận stale nếu có evidence socket đã đóng được checkout rồi lỗi.

### Bài 19 — RST không đồng nghĩa stale

Newly created connection ngay trong TCP connect nhận RST từ server. Có đủ gọi stale pool không?

**Đáp án:** Không. Connection chưa từng reusable idle. Ưu tiên listener/port, active reject, LB health hoặc server deployment; xác định RST source.

### Bài 20 — Silent NAT state expiration

`ss` vẫn báo ESTABLISHED, client gửi data nhưng liên tục retransmit sau idle. Có chắc TCP path khỏe không?

**Đáp án:** Không. NAT/firewall có thể xóa mapping âm thầm. Cần packet captures hai phía, NAT logs/idle policy, return route và time correlation.

### Bài 21 — CLOSE_WAIT

Java process có nhiều TCP sockets `CLOSE_WAIT` kéo dài. Nguyên nhân nghi gì?

**Đáp án:** Peer đã gửi FIN, local application chưa close socket đúng lúc hoặc giữ stream/socket; kiểm FD ownership, thread stacks, code close/response lifecycle. Nhưng CLOSE_WAIT count một mình chưa chứng minh logical JDBC pool leak.

### Bài 22 — TIME_WAIT

Nhiều TIME_WAIT xuất hiện sau khi code tạo mới HTTP client theo mỗi request. Có phải mỗi TIME_WAIT là leak?

**Đáp án:** Không. TIME_WAIT là trạng thái TCP bình thường; số lượng cao có thể biểu hiện connection churn/không reuse. Tối ưu client lifecycle, pool idle policies và NAT/ephemeral port resource; đừng gọi tất cả là leak.

### Bài 23 — Read timed out và pending cùng tăng

HTTP client read timeout khi backend chậm; ngay sau đó HTTP pool pending cũng tăng. Lỗi nào có thể đến trước?

**Đáp án:** Backend slow response làm leased connections giữ lâu, pending acquisition tăng rồi timeout. Cần trace timeline và request phases; “pool cạn” có thể là hậu quả.

### Bài 24 — Retry khi stale POST

Một POST đã được gửi xong nhưng response bị EOF do connection reset. Có thể retry ngay không?

**Đáp án:** Không tự động nếu side effect không idempotent. Server có thể đã xử lý POST; cần idempotency keys, outcome reconciliation và retry policies an toàn.

### Bài 25 — Validate healthy rồi vẫn fail

Pool kiểm `Connection.isValid()` thành công lúc t0 nhưng query lúc t1 bị reset. Có mâu thuẫn không?

**Đáp án:** Không. Peer/LB có thể đóng socket trong race time-of-check/time-of-use hoặc ứng dụng có lỗi khác; validation không đảm bảo mọi request kế tiếp.

### Bài 26 — MaxLifetime có cắt transaction không?

Một Hikari JDBC connection đang chạy transaction dài vượt `maxLifetime`. Có thể dựa vào maxLifetime để tự ngắt transaction đó đúng lúc không?

**Đáp án:** Không nên. Hikari quản lý retirement của physical connections và thường không retire một in-use connection giữa transaction theo cách đơn giản. Dùng transaction/query/deadline controls riêng, giảm long holds.

### Bài 27 — Sizing theo replicas

Service có 15 replicas, mỗi Hikari pool max 30. Chỉ riêng service này có thể tạo tối đa bao nhiêu DB connections trước các clients khác?

**Đáp án:** Tối đa khoảng \(15 \times 30 = 450\) physical connections theo pools, nếu mọi pool đạt max; còn tùy trạng thái/lifecycle. Phải so DB max sessions và workload chung trước khi tăng max.

### Bài 28 — JFR và network packet

JFR báo socket write hoàn thành 10 KB nhưng server không thấy HTTP request. Có thể nói server đã nhận 10 KB không?

**Đáp án:** Không. Socket write hoàn thành ở Java/OS không chứng minh bytes đã được nhận/xử lý bởi peer. Kiểm TCP ACK/retransmission/PCAP/server logs và proxy/NAT path.

### Bài 29 — Pool metrics sau tải giảm

Pool active vẫn max 10 phút sau khi test ngừng. Giải pháp đầu tiên là restart service không?

**Đáp án:** Không, trừ khi cần giảm thiệt hại khẩn cấp theo incident protocol. Thu thread dumps/borrow stacks, DB transactions, outstanding streams, cancellation paths và close traces; restart có thể làm mất evidence và leak tái diễn.

### Bài 30 — Điều kiện đóng incident

Sau khi tăng pool max, không còn `Timeout waiting for connection`, nhưng backend p99 tăng và retry rate cao. Đã khắc phục hoàn toàn chưa?

**Đáp án:** Chưa. Cần xác minh root cause, leased/idle/pending trở về mức có headroom, borrower hold time, downstream CPU/locks, TLS/HTTP/SQL business success, retry load và rollback/safety controls. Hết exception nhờ tăng max có thể che overload và khiến sự cố xuất hiện ở tầng khác.



## 34. Mẫu biên bản điều tra pool, leak và stale reuse

Dùng mẫu này cho **một pool và một nhóm downstream thực** ở đúng JVM instance. Nếu có nhiều HTTP clients/JDBC pools, ghi thành những bảng riêng; không so `active` của JDBC với `pending` của Netty rồi kết luận cùng tài nguyên.

~~~text
INCIDENT:
Ticket / owner / severity / UTC start-end:
Business impact, failed endpoints, request rate, error ratio:
Exact exception class/message and full causal chain (sanitized):
First occurrence after deployment, idle period, load spike or restart:
App version/commit, Java/JDK version, library versions:
Environment, node/pod/region/AZ, affected replicas:
Were retries or circuit breakers already active?

POOL IDENTITY:
Type: HikariCP JDBC / Apache HC5 / OkHttp / Reactor Netty / JDK HttpClient:
Pool instance name, target route/DB host, proxy/mesh path:
Total/per-route max, minIdle, pending queue limit:
Effective acquisition/connect/TLS/read/response/call deadlines:
Idle timeout, maxLifeTime, keepalive, validation, leak threshold:
Physical connection creation and app client lifecycle:
HTTP/1.1 or HTTP/2, multiplex/stream peer limits:
Server/LB/DB/NAT idle/absolute timeout and policy:

TIMELINE / METRICS:
UTC sample interval and scrape rate:
Active/leased at T0/T1/T2, idle, pending/waiting, allocated, max:
Per-route active/pending/max if available:
Acquisition latency p50/p95/p99 and timeouts:
Connection hold duration p50/p95/p99:
Physical connect/TLS time and creation errors:
Downstream query/HTTP first-byte/full-body latency:
Request arrival concurrency and actual throughput:
Retry/backoff/cancel rate and queue size:
GC pause, CPU throttle, event-loop stalls:
Backend DB sessions/locks/slow queries or HTTP target health:
Connections returned after traffic subsided? When?

RESOURCE OWNERSHIP:
JDBC Connection / Statement / ResultSet get/close lifecycle:
Transaction begin/commit/rollback and remote HTTP calls inside:
HTTP response stream fully consumed/closed or intentionally streaming:
Async future/reactive onComplete/onError/onCancel release paths:
Application-scoped pool/client or per-request client creation:
Hikari leak warning borrow stack and return event:
Thread dumps/JFR snapshots and holder stacks:
Suspected leak vs legitimate long hold evidence:

NETWORK / STALE REUSE:
Actual DNS selected A/AAAA, source NIC/Pod IP, remote IP:port:
HTTP client->proxy->backend TCP legs, selected target:
One request succeeds then idle for how long:
Connection ID/5-tuple, age, idle duration before checkout:
Server/LB/NAT/DB effective idle timeout:
Client pool idle/TTL/validation settings:
TCP FIN/RST/EOF/retransmissions or lack thereof:
Did first request after idle fail? Did new connection pass?
Guest OS ss/socket state, FD count and limits:
Client capture and server/NAT/LB logs with same UTC:
Any NAT/SNAT translation and return route ambiguity:
Packet capture completeness, proxy/mesh or offload limitations:

HYPOTHESIS TEST:
Is pool active=max with pending? For which route/pool?
Did active return to baseline after load?
Is code path missing close? What test reproduces it?
Is long hold due lock/query/upstream?
Did server/NAT close idle socket earlier than client eviction?
Is exception before borrow, during connect, during read or after response?
Did alternate endpoint/IPv4-v6/protocol change across retries?
What observations would falsify each hypothesis?
What evidence is missing or unobservable?

CHANGE:
Root cause confirmed or leading hypothesis:
Smallest code/config change and why:
Connection close/transaction scope/idle-validation/pool size/concurrency:
Downstream capacity budget: replicas x max connections:
TLS/HTTP idempotency and retry policy:
Owner/security/review, blast radius and rollback:
Canary/traffic cap/stop criteria:
Will change increase connection churn or NAT/DB port pressure?

POST-CHANGE:
Same source/route/pool/URL/protocol under same test conditions:
Acquisition p95/p99, active/idle/pending/max and hold times:
After load falls, active returns and no unexpected waiting:
After long idle, first request and new TCP connection pass:
Response/ResultSet close in success/exception/cancellation paths:
Real TCP/TLS/HTTP or SQL/business operation success:
Downstream CPU/DB sessions/LB/NAT state within capacity:
No retry storm/duplicate POST/new latency regression:
Negative controls/security constraints retained:
UTC validated, reviewer, unresolved unknowns:
~~~

### 34.1. Ví dụ kết luận chưa đủ bằng chứng

“Pool max 20 đang full, chắc HikariCP leak. Tăng max lên 200 và restart sẽ hết.”

**Thiếu:** leased có hồi về khi tải giảm không, hold durations, DB query/locks, borrow/return traces, total connections across replicas và backend capacity. Restart có thể xóa triệu chứng tạm nhưng mất evidence; tăng max có thể gây thêm DB pressure.

### 34.2. Ví dụ kết luận có căn cứ: true JDBC leak

“Trong cửa sổ 09:00–09:20 UTC, Hikari active của instance `api-3` tăng từ 3/20 lên 20/20, idle về 0 và threadsAwaitingConnection tăng tới 120 dù ingress QPS đã giảm. Leak detector nhiều lần ghi borrow stack ở `UserRepository.findById`; test nhánh not-found cho thấy `Connection` không được close vì early return, trong khi nhánh found hoàn trả. Code change dùng try-with-resources cho Connection/Statement/ResultSet ở mọi nhánh. Canary trước/sau với cùng workload xác nhận active về baseline, waiting=0 và no borrow timeout; DB session budget vẫn phù hợp. Chưa có bằng chứng network TCP lỗi.”

Báo cáo này chỉ hợp lệ khi **stack, code path, metrics và canary thực sự được kiểm**. Không copy những thông số ví dụ này vào incident thật như chứng cứ.

### 34.3. Ví dụ kết luận có giới hạn: suspected stale reuse

“Các requests liên tục tới `api.example.com:443` thành công; khi idle 90 giây, request đầu từ instance `api-2` có `NoHttpResponseException`, retry trên một TCP connection mới có HTTP 200. PCAP cho thấy socket cũ đã nhận FIN trước lần reuse, nhưng chưa có LB logs để khẳng định FIN từ LB nào; client pool idle TTL dài hơn ngưỡng idle được công bố của proxy. Bằng chứng ủng hộ stale reuse/race, cần xác nhận proxy hop/connection identity. Đề xuất giảm idle reuse age trong canary và đo first-after-idle failure rate, new TCP/TLS handshake count, tránh retry POST không idempotent.”

Cách trình bày này phân biệt **điều đã quan sát** với **giả thuyết về nơi đóng**; không tuyên bố chắc root cause khi chưa có matching middlebox evidence.

## 35. Checklist nghiệm thu

- [ ] Bài học đúng tiêu đề **“Nhận diện pool cạn, kết nối rò rỉ và tái sử dụng kết nối đã hết hiệu lực”** trong chương **Ứng dụng Java**.
- [ ] Đã phân biệt HTTP client pool, HTTP/2 streams, JDBC Hikari pool, proxy/NAT pools và executor queues.
- [ ] Có tên **pool instance, route/DB target, library/JDK version, app replica** của lỗi.
- [ ] Phân biệt connection vật lý, logical JDBC handle, HTTP streaming response và active request.
- [ ] Có `active/leased`, `idle`, `pending/waiting`, `total`, `max` và interval/tags đúng.
- [ ] Xem per-route max/pending cho HTTP/1.1 khi có nhiều upstream hosts.
- [ ] Không coi số TCP sockets là số HTTP/2 concurrent streams.
- [ ] Phân biệt acquisition/pool-wait, DNS, TCP connect, TLS, read/response, DB query và end-to-end deadline.
- [ ] Đọc exception class/message/causal chain, không gán mọi `timeout` thành lỗi route.
- [ ] Có request/operation trace đo borrow wait và hold duration riêng.
- [ ] Có tải vào (QPS/concurrency), p95/p99 latency, retry/error rate và backend capacity.
- [ ] Kiểm pool active có **hồi về sau khi tải giảm** để phân biệt saturation với suspected leak.
- [ ] Không gọi một leak warning hoặc long transaction là leak vĩnh viễn khi đã có return evidence.
- [ ] Tìm đường code quên close ở early return/exception/cancellation, không chỉ success path.
- [ ] Với JDBC, đóng `Connection`, `Statement`, `ResultSet` bằng ownership và try-with-resources phù hợp.
- [ ] Với HikariCP, hiểu logical close trả pool; physical TCP có thể vẫn ESTABLISHED.
- [ ] Với Hikari, kiểm `maximumPoolSize`, `minimumIdle`, `connectionTimeout`, `maxLifetime`, `idleTimeout`, `keepaliveTime` và `leakDetectionThreshold` theo version.
- [ ] Với Spring/framework transactions, hiểu ownership và transaction boundaries trước khi đóng resource.
- [ ] Không giữ JDBC transaction qua remote HTTP/network call dài nếu không có lý do nghiệp vụ chính đáng.
- [ ] Đã kiểm DB query/locks/transaction time và DB max session budget qua **tất cả replicas**.
- [ ] Với HTTP response streaming, có close/consume trên success, error và cancellation.
- [ ] Không tạo mới HTTP client/pool mỗi request nếu cần reuse và không có yêu cầu isolation.
- [ ] Với OkHttp, không nhầm Dispatcher queued calls với physical connection pool exhaustion.
- [ ] Với Reactor Netty, có kiểm event-loop blocking, pending queue, cancellation và backpressure.
- [ ] Với HTTP/2, có xem multiplex, stream concurrency/flow-control/GOAWAY trước khi suy từ socket count.
- [ ] Đã đọc thread dumps/JFR/OS sockets từ **đúng PID, container network namespace và UTC**.
- [ ] Phân biệt `ESTABLISHED`, `CLOSE_WAIT`, `TIME_WAIT`, `SYN-SENT`, không đồng nhất tất cả với leak.
- [ ] Có kiểm FD/ephemeral ports/SNAT port exhaustion khi TCP creation thất bại.
- [ ] Nếu lỗi sau idle, đã đo idle duration, client TTL/validation và LB/NAT/DB idle timeout.
- [ ] Có evidence socket được reuse hay newly connected, không chỉ dựa vào một `Connection reset`.
- [ ] Kiểm FIN/RST/silent timeout bằng PCAP/flow logs đúng target/time, không dùng ping thay TCP.
- [ ] Đã nhận biết TCP keepalive không tự sửa code không trả JDBC/HTTP resources.
- [ ] Cấu hình idle eviction/keepalive/lifetime có headroom nhưng không tạo connection churn quá mức.
- [ ] Nếu retry lỗi stale, giới hạn retry budget, backoff và idempotency; không retry POST vô điều kiện.
- [ ] Không tăng pool max tùy tiện vượt DB/backend/NAT capacity, và không xóa/flush all connection states để thử.
- [ ] Lab và probes ở môi trường được phép, có timeout/concurrency limit, không DDoS downstream.
- [ ] Log/JFR/PCAP đã loại secrets và PII; metric tags không dùng full URL, request ID hoặc SQL params raw.
- [ ] Bản sửa có owner, impact assessment, canary, stop criteria, rollback và baseline trước/sau.
- [ ] Hậu kiểm đúng ứng dụng/route: acquisition p95, leased/idle/pending, hold time, first-after-idle, TCP/TLS/HTTP/SQL result.
- [ ] Khi tải giảm, pool trở lại trạng thái bình thường; khi idle lâu, request đầu không lỗi hơn baseline.
- [ ] Downstream DB/HTTP SLO, CPU/session capacity, retry ratio và security controls không regression.
- [ ] Biên bản ghi rõ **bằng chứng**, **kết luận có điều kiện**, **phần còn chưa chứng minh**, không quy lỗi chỉ theo tên exception.

**Nguyên tắc cốt lõi:** **Pool cạn là trạng thái thiếu connection cho borrower; leak là tài nguyên không được trả; stale reuse là socket được tái sử dụng khi đường TCP/TLS thực tế đã mất hiệu lực.** Muốn phân biệt chúng, hãy quan sát **leased–idle–pending và acquire/hold duration**, theo dấu đường `borrow → use → close/return`, rồi đối chiếu JVM thread/JFR với TCP FIN/RST, NAT/LB idle policy và response thực. Khi pool đầy, hãy hỏi **ai đang giữ connections và vì sao**; khi request đầu sau idle lỗi, hãy hỏi **socket nào được reuse và peer/giữa đường đã đóng khi nào**. Chỉ thay đổi đúng tầng — lifecycle code, transaction scope, concurrency, idle/TTL/validation hoặc network middlebox — sau khi có chứng cứ và kiểm lại nghiệp vụ, không tăng pool hay bật retry vô hạn theo phỏng đoán.

