# Phân biệt lần gọi đầu, kết nối nóng và TLS handshake

Một OrderService dùng Java 21 gọi Inventory qua HTTPS. Lần gọi đầu mất 230 ms; lần thứ hai cùng endpoint chỉ mất 28 ms; sau 40 giây nhàn rỗi, lời gọi thứ ba tăng lên 110 ms. Một người kết luận “TLS chậm 202 ms”, người khác cho rằng “kết nối nóng luôn có 28 ms”, và nhóm vận hành đề nghị tăng connection pool gấp mười. Cả ba kết luận đều **thiếu bằng chứng**: lần đầu có thể gồm tạo client/lớp JVM, tra DNS, TCP connect, TLS handshake, chọn HTTP/2 và khởi động phía server; request sau có thể dùng socket đang mở; request cuối có thể phải reconnect vì idle timeout nhưng được **TLS session resumption** hỗ trợ.

Bài thuộc chương **Hiệu năng** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — xây HTTP client tin cậy cho tích hợp dịch vụ: URI, header, method và response; xác thực, timeout, retry, kết nối; JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử mạng bất thường. Phạm vi bài tập trung **phân biệt lời gọi đầu, kết nối nóng và TLS handshake**, không nhầm độ trễ tổng với độ trễ thiết lập phiên bảo mật.

Ví dụ dùng **Java 21**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **Apache HttpClient 5**, **Spring RestClient**, **WebClient/Reactor Netty**, **JUnit 5** và các công cụ đo mạng. Các trị số latency trong bài chỉ minh họa, **không phải benchmark thực nghiệm hoặc SLO áp dụng cho mọi hệ thống**.

**Mục tiêu học tập:** Sau bài, có thể thiết kế thí nghiệm so sánh cold/warm một cách đúng đắn, hiểu khi nào TLS handshake thực sự xảy ra, đo từng đoạn đường đi, phân biệt TCP reuse với TLS session resumption, kiểm soát pool/lifecycle và phân tích latency p50/p95/p99 mà không hy sinh xác thực TLS.

## 1. Ba trạng thái không được gọi chung là “request đầu/chậm”

| Trạng thái | Có TCP connection mới? | Có TLS handshake mới? | Ý nghĩa |
|---|---|---|---|
| **First call trong process** | Thường có, nhưng không luôn | Thường có với HTTPS | Có thể cộng thêm JVM/client/server warm-up |
| **Warm connection reuse** | **Không**, dùng TCP socket còn sống | **Không**, dùng kênh TLS đã thiết lập | Tiết kiệm DNS/connect/handshake trên cùng connection |
| **New TCP + full TLS handshake** | Có | Có, full handshake | Ví dụ session chưa có/ticket không dùng được |
| **New TCP + resumed TLS handshake** | Có | Có, nhưng dạng rút gọn theo TLS version | Không phải connection reuse |
| **HTTP/2 new stream trên connection nóng** | Không | Không | Nhiều streams chia sẻ một HTTP/2 connection |
| **HTTP/1.1 mới sau Connection: close/idle eviction** | Có | Có nếu HTTPS | Pool buộc reconnect |
| **TLS được terminate ở proxy** | Tùy đoạn kết nối | Có thể ở client→proxy/proxy→origin riêng | Một HTTP call có nhiều trust/network hops |

**Điểm mấu chốt:** TLS session resumption **không** có nghĩa là TCP socket cũ vẫn còn. Nó là một handshake mới dùng thông tin phiên trước để giảm chi phí trong điều kiện giao thức và server cho phép. Ngược lại, một request qua kết nối nóng đã được mã hóa bằng TLS hiện hành **không cần handshake mới** cho mỗi HTTP request.

### 1.1. “First call” là một mô tả quan sát, không phải một pha giao thức

“Lần đầu” có thể mang các nghĩa khác nhau:

1. HTTP request đầu tiên kể từ khi JVM khởi động.
2. Request đầu tiên kể từ lúc tạo **một instance HttpClient mới**.
3. Request đầu tiên tới **một origin** (scheme, host, port).
4. Request đầu tiên sau khi DNS records hết hiệu lực/cache miss.
5. Request đầu tiên sau khi server/proxy cắt idle connection.
6. Request đầu tiên sau TLS certificate/credential rotation.
7. Request đầu tiên trên TCP connection mới, nhưng TLS đã từng có session ticket.
8. Request đầu tiên sau cold deployment của **downstream server**.

Mỗi trường hợp có nguyên nhân và cách đo khác nhau. Không đặt tên dashboard duy nhất `cold_tls_latency` cho tất cả những sự kiện này.

### 1.2. Cùng một client nhưng có thể nhiều connections

Một `HttpClient`, `RestClient` hay `WebClient` instance thường được reuse, nhưng có thể mở **nhiều socket/HTTP connections** cho cùng downstream khi tăng concurrency, khi connection bị idle/expired, proxy thay đổi, HTTP/2 max concurrent streams bị chạm, hoặc route/credentials khác. Vì vậy `client được giữ singleton` là **điều kiện hữu ích**, không phải bằng chứng mọi request đều đi qua connection nóng.

## 2. Phân rã độ trễ từ application tới upstream

Với lời gọi thành công trả body đầy đủ, một mô hình suy nghĩ gần đúng:

\[
T_{\text{end-to-end}}
= T_{\text{app-prep}}
+ T_{\text{pool-wait}}
+ T_{\text{dns}}
+ T_{\text{tcp-connect}}
+ T_{\text{proxy}}
+ T_{\text{tls}}
+ T_{\text{request-write}}
+ T_{\text{server+network}}
+ T_{\text{response-body}}
+ T_{\text{decode+validate}}
\]

Đây là **mô hình các khoản đóng góp**, không phải một phép cộng được mọi HTTP library ghi trực tiếp. Một số pha có thể chồng lấn (async, DNS cache, HTTP/2 multiplexing); TLS handshake bao gồm network round trips; request/response bytes có thể truyền trong nhiều vòng; proxy hoặc server xử lý cũng có queuing.

Nếu có retry, có thể bổ sung:

\[
T_{\text{logical call}}
\approx \sum_{i=1}^{A} T_{\text{attempt},i}
+ \sum_{j=1}^{A-1} T_{\text{backoff},j}
+ T_{\text{mapping/fallback}}
\]

trong đó \(A\) là số HTTP attempts. Lúc đó HTTP client metric của **một attempt** khác latency của **một logical operation**.

### 2.1. Timeline ví dụ: lần đầu

```mermaid
sequenceDiagram
    autonumber
    participant App as OrderService
    participant DNS as DNS/Resolver
    participant Net as TCP/Proxy
    participant TLS as TLS endpoint
    participant API as Inventory API
    App->>App: First call: initialization, codecs (possible)
    App->>DNS: Resolve inventory.partner.example
    DNS-->>App: IP addresses
    App->>Net: TCP SYN/connect
    Net-->>App: TCP established
    App->>TLS: TLS ClientHello + handshake
    TLS-->>App: Verified TLS session + ALPN
    App->>API: HTTP request
    API-->>App: HTTP headers + body
    App->>App: Decode, validate, map result
```

### 2.2. Timeline ví dụ: kết nối nóng

```mermaid
sequenceDiagram
    participant App as OrderService
    participant Conn as Existing TCP+TLS connection
    participant API as Inventory API
    App->>Conn: Lease/reuse existing connection or H2 stream
    Conn->>API: HTTP request
    API-->>Conn: HTTP response
    Conn-->>App: Response body
    Note over App,Conn: No new DNS/TCP/TLS establishment for this exchange
```

Ở trạng thái warm, vẫn có thể có pool wait, request encoding, mạng đến server, CPU và body decode. **Kết nối nóng không đồng nghĩa request luôn nhanh** nếu upstream chậm, có quota hoặc queue dài.

### 2.3. Timeline ví dụ: reconnect nhưng TLS resumed

```mermaid
sequenceDiagram
    participant App as OrderService
    participant Net as New TCP connection
    participant TLS as TLS endpoint
    participant API as Inventory API
    App->>Net: New TCP connect after idle close
    Net-->>App: Connected
    App->>TLS: New ClientHello with resumable session state
    TLS-->>App: TLS resumed handshake if accepted
    App->>API: HTTP request on NEW TCP/TLS connection
    API-->>App: HTTP response
    Note over App,TLS: Faster handshake may be possible; not socket reuse
```

Không thể khẳng định resumed thành công chỉ vì thời gian reconnect ngắn; cần TLS debug/event/protocol evidence.

## 3. Những gì làm lần gọi đầu chậm ngoài TLS

### 3.1. JVM/class initialization và JIT

Java 21 có thể thực hiện class loading, khởi tạo security providers/JSSE, Jackson codec initialization, logging/tracing initialization, lazy bean setup và JIT compilation ở những lần đầu. Khi benchmark lần đầu của application, các khoản này dễ bị gộp với DNS/TLS.

Ví dụ: `new ObjectMapper()` ở request path đầu tiên và tạo module mappings lần đầu có thể làm full end-to-end latency tăng; không phải TLS handshake.

**Thực hành:** Tách thời gian khởi tạo client/mappers khỏi HTTP call, cấu hình/cấp tài nguyên trước traffic thật nếu phù hợp. Đo production cold startup và steady-state **cả hai**, không cố loại cold startup khỏi SLO nếu người dùng thật chịu ảnh hưởng.

### 3.2. DNS resolution/caching

- Lần đầu tới hostname có thể cần DNS lookup.
- JVM/OS/resolver có thể cache records theo TTL và policy bảo mật.
- Cached DNS không nói TCP connection đang tồn tại.
- Một DNS entry còn cache vẫn có thể mở TCP/TLS mới.
- DNS cache TTL/split DNS/service discovery thay đổi có thể khiến “first call” một route mới chậm.

Không dùng `InetAddress.getByName()` trước mọi request chỉ để “warm DNS”: có thể làm lệch DNS metrics, sử dụng cache khác đường code thật hoặc stale IP. Cần thử theo thiết kế resolver/client.

### 3.3. TCP connect và network RTT

TCP handshake thông thường cần các gói SYN/SYN-ACK/ACK và có ảnh hưởng của RTT, congestion, packet loss, proxy/NAT/firewall. Nếu server đã từ chối/định tuyến sai, có thể timeout trước TLS. IPv4/IPv6 address selection và fallback cũng ảnh hưởng connect time.

Một `connectTimeout` đo/phủ phạm vi TCP connection establishment theo client library, **không tự chứng minh toàn bộ DNS+TLS+HTTP request đều nằm trong đó**.

### 3.4. HTTPS qua proxy

Với forward HTTP proxy cho HTTPS, client có thể cần:

1. Kết nối TCP tới proxy.
2. Gửi HTTP `CONNECT host:443` để tạo tunnel.
3. TLS handshake qua tunnel tới origin (hoặc tới thiết bị TLS inspection theo policy).
4. Gửi HTTP request trong kênh đã mã hóa.

Một HTTPS call qua corporate proxy có thể có nhiều round trips hơn direct connection. Không phân loại mọi latency thêm là “TLS chậm” khi proxy CONNECT/407/DNS cũng tham gia.

### 3.5. Server-side cold path

TLS handshake nhanh không đảm bảo response nhanh. Upstream có thể cold-start container, load model, khởi tạo DB pool/cache, compile template, xác thực token lần đầu. Một warm TCP/TLS connection vẫn gặp server-side cold latency.

Phân biệt qua: TLS/network phase timing, upstream server traces, readiness/cache metrics, TTFB và request body consumption. Đừng suy server cold từ một HTTP stopwatch duy nhất.

## 4. Kết nối nóng trong HTTP/1.1: keep-alive và pool

### 4.1. Connection reuse tiết kiệm gì?

Với HTTP/1.1 persistent connection, client có thể gửi request sau trên cùng TCP+TLS socket nếu:

- Response trước đã được đọc/đóng đúng cách để connection trở lại pool.
- Server/proxy cho phép keep-alive và chưa đóng socket.
- Pool không evict do max idle/max lifetime/TTL.
- Route/proxy/TLS identity tương thích.
- Client library không mở connection mới vì concurrency hoặc giới hạn per route.

Trong điều kiện đó, request thứ hai không phải chịu TCP connect + TLS handshake **lần nữa**.

### 4.2. Response body lifecycle là điều kiện tiên quyết

Một lỗi phổ biến:

```java
HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

// SAI nếu không bao giờ đọc/đóng body:
return response.statusCode();
```

Không tiêu thụ/đóng body có thể giữ tài nguyên, làm connection không tái sử dụng được hoặc gây pool saturation, tùy JDK client/protocol. Cách an toàn khi không cần body:

```java
HttpResponse<Void> response = http.send(
        request, HttpResponse.BodyHandlers.discarding());

int status = response.statusCode();
```

Nếu cần đọc stream:

```java
HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Read bounded body or consume stream as contract requires.
}
```

Khi đóng giữa body HTTP/1.1, socket **có thể không reuse** vì framing chưa được tiêu thụ; đóng stream là để tránh leak, không phải lời hứa socket sẽ luôn quay về pool.

### 4.3. Kết nối idle có thể chết mà client chưa biết

Proxy/NAT/load balancer có thể cắt idle connections; pool không nhất thiết biết ngay. Khi reuse socket đã bị remote đóng, request có thể gặp connection reset và phải reconnect. Trường hợp lỗi trước khi gửi/nhận dữ liệu khác với request POST đã tới upstream: **không auto retry side-effect operations** chỉ vì lỗi xảy ra trên socket reuse.

### 4.4. Keep-alive không phải “mở một socket vĩnh viễn”

Giữ rất nhiều idle sockets có chi phí file descriptors, memory, NAT entries, upstream connection quotas và certificate/credential rotation. Cần cân đối pool size, max idle time, max lifetime và connection eviction theo traffic/SLO/trust boundaries.

## 5. HTTP/2: stream reuse và multiplexing khác keep-alive HTTP/1.1

HTTP/2 cho phép nhiều request/response streams đồng thời chia sẻ **một TCP+TLS connection** sau negotiation (thường qua ALPN cho HTTPS).

| Thuộc tính | HTTP/1.1 | HTTP/2 |
|---|---|---|
| Một connection xử lý concurrent requests | Thường một active exchange mỗi connection nếu không pipelining | Nhiều streams có thể multiplex |
| TLS handshake per HTTP request | Không nếu keep-alive reuse | Không nếu connection đã tồn tại |
| Concurrency | Nhiều connections khi cần | Phụ thuộc max concurrent streams/flow control |
| Head-of-line blocking | HTTP/1.1 theo connection; TCP vẫn có HoL | Streams độc lập ở HTTP layer nhưng **TCP HoL vẫn còn** |
| Connection pooling | Thường giới hạn total/per-route connections | Cần hiểu streams/connection và connector policy |
| Protocol selection | HTTP/1.1 | TLS ALPN (thường) hoặc h2c ở môi trường hỗ trợ |

Không tuyên bố cứ request chạy HTTP/2 là mọi kết nối tự hot: server vẫn có thể đóng connection, gửi GOAWAY, clients có thể tạo connection mới hoặc routes khác nhau; packet loss trên TCP có thể ảnh hưởng tất cả streams trên connection.

### 5.1. Kiểm protocol thực tế trong JDK HttpClient

```java
HttpResponse<String> response =
        client.send(
            request, HttpResponse.BodyHandlers.ofString());

System.out.println(response.version());
```

Giá trị có thể là `HttpClient.Version.HTTP_2` hoặc `HTTP_1_1`. Cấu hình preference `version(HTTP_2)` **không bảo đảm** server, TLS/ALPN/proxy đều thương lượng HTTP/2.

### 5.2. Không đếm TCP sockets để suy số requests

Một HTTP/2 socket có thể xử lý nhiều concurrent streams; một biểu đồ leased connections thấp không có nghĩa load thấp. Đo active streams/requests, stream queue, flow-control pressure, p95/p99 và network errors. Ngược lại, HTTP/1.1 pool per-route có thể phải mở nhiều sockets cho 100 concurrent requests.

## 6. TLS handshake làm gì và tốn chi phí ở đâu?

TLS thiết lập kênh có:

- Thỏa thuận phiên bản và cipher suite.
- Xác thực chứng chỉ server và hostname; tùy cấu hình có mTLS client certificate.
- Trao đổi/thiết lập khóa, kiểm transcript và chứng minh hai phía sở hữu khóa thích hợp.
- Thương lượng ALPN (ví dụ h2/http1.1) khi hỗ trợ.
- Chi phí CPU mã hóa/chữ ký/xác minh, certificate chain, có thể OCSP/CRL theo cấu hình.
- **Network round trips** giữa client và server.

Sau khi handshake thành công, HTTP application data đi trong kênh mã hóa. **Mã hóa records vẫn tốn CPU** trên mọi request, nhưng khác với làm lại full TLS handshake.

### 6.1. TLS 1.2 và TLS 1.3 — mô hình RTT đơn giản

Đối với full handshake trong các điều kiện điển hình:

- **TLS 1.2**: handshake thường cần khoảng **2 RTT** trước khi application data có thể được trao đổi theo cách thông thường.
- **TLS 1.3**: full handshake thường cần khoảng **1 RTT** trước khi client gửi application data với khóa phù hợp.

Đây là **mô hình giao thức**, không phải công thức đo wall-clock tuyệt đối. Certificate validation, CPU, packet loss, network proxy, OCSP policy và biến thể handshake có thể làm số đo khác. Không cộng các RTT này một cách máy móc với TTFB nếu capture đã tính các thời gian chồng lấn.

### 6.2. TLS 1.3 không có nghĩa “zero handshake”

Một TLS 1.3 full handshake vẫn cần trao đổi và xác thực. Trong TLS 1.3, **0-RTT early data** là cơ chế riêng dùng PSK/resumption và có nguy cơ replay; **không** giả định Java 21 JDK HttpClient hay Spring RestClient/WebClient mặc định gửi HTTP requests bằng 0-RTT. Phải xác minh support/config và security policy; operations có side effects như Payment POST không nên tự được gửi qua 0-RTT.

### 6.3. Mutual TLS có thể làm handshake khác

Khi client phải trình certificate và chứng minh private-key possession, handshake có thêm xử lý/xác thực. Không so một mTLS Payment endpoint với Inventory chỉ server-authenticated TLS rồi quy toàn bộ chênh lệch cho “thư viện chậm hơn”; còn CPU, network route, pool, server load và cipher suites.

### 6.4. Số RTT không trực tiếp bằng thời gian request hoàn chỉnh

Nếu RTT ≈ 40 ms, một full TCP+TLS mới có thể có chi phí thiết lập đáng kể so với connection nóng. Nhưng response body 10 MB, upstream query 500 ms hoặc connection pool wait 800 ms còn làm total duration lớn hơn. Phải đo từng pha thay vì đo p95 HTTP rồi gọi toàn bộ là `TLS handshake time`.

## 7. TLS session resumption không phải TCP connection reuse

TLS resumption tận dụng session state/PSK hoặc session tickets theo phiên bản TLS và server configuration để rút ngắn handshake **trên một connection mới**.

| Cơ chế | TCP socket mới? | Handshake? | Điều kiện |
|---|---|---|---|
| Reuse existing TLS connection | Không | Không | Socket/TLS channel còn sống |
| TLS 1.2 session resumption | Có | Resumed handshake | Session state/IDs/tickets accepted |
| TLS 1.3 PSK resumption | Có | Resumed handshake | PSK/ticket accepted, context phù hợp |
| TLS 1.3 0-RTT early data | Có | Resumed + early data | Stack và server cho phép; replay safeguards |
| Full TLS handshake | Có | Full | Không resumed hoặc không khả dụng |

### 7.1. Resumption không được bảo đảm

Server có thể không cấp ticket, ticket hết hạn, rotation keys, thay TLS identity, không phù hợp session cache, hoặc policy/security cấm reuse. Client có thể không lưu/tái dùng session state theo route; một TLS termination proxy/load balancer có thể thay đổi node/keys. **Không dùng chênh lệch wall-clock để tuyên bố chắc chắn session resumed.**

### 7.2. SSLContext và session cache

Java JSSE có `SSLSessionContext`/session caches và các cấu hình TLS; khả năng resumption thực tế phụ thuộc implementation, TLS version, session tickets, endpoint/hostname, SSLContext reuse và server policy. Tạo mới `SSLContext` hoặc client mỗi request có thể làm mất cơ hội reuse state trong một số đường đi, nhưng không suy ngược rằng giữ singleton SSLContext luôn bảo đảm resumption.

### 7.3. Tránh “tối ưu” bằng cách tắt bảo mật

Không:

- Dùng `TrustManager` chấp nhận tất cả certificates.
- Tắt hostname verification.
- Gắn permissive SSLContext toàn cục để giảm handshake failures.
- Tự động bỏ pinning/trust policy khi server rotate chứng chỉ.
- Gửi idempotency-sensitive POST qua early data mà không kiểm replay protection.

Certificate validation là **mục đích bảo mật của TLS**, không phải overhead được phép bỏ qua. Tối ưu hợp lệ ưu tiên keep-alive, pools, routing, giảm unnecessary reconnect và cấu hình TLS an toàn.

## 8. “Nóng” có nhiều mức: warm process, DNS, TCP, TLS và server

Đề xuất đặt tên trạng thái có thể đo:

| Nhãn thí nghiệm | JVM/client | DNS | TCP | TLS | Server |
|---|---|---|---|---|---|
| `cold-process-first-request` | Mới | Chưa biết | Chưa biết | Chưa biết | Chưa biết |
| `warm-process-new-client` | Ấm | Có thể cache | Thường cần TCP riêng | Có thể full/resumed | Có thể warm |
| `warm-client-new-connection` | Reuse client | Có thể cache | **New** | Full hoặc resumed | Có thể warm |
| `hot-connection-sequential` | Reuse | Không lookup mới trên exchange | Reuse | Không handshake mới | Có thể warm |
| `hot-http2-concurrent-stream` | Reuse | Không lookup mới trên exchange | Reuse | Không handshake mới | Có thể warm |
| `idle-expired-reconnect` | Reuse | Có thể cached | New | Full/resumed | Có thể warm |
| `new-origin-first-call` | Reuse client | Có thể lookup mới | New | Full/resumed theo origin | Có thể warm |

**Bài học đo:** Đặt mục tiêu so sánh một biến, cố định các biến còn lại. Ví dụ muốn so full TLS với resumed TLS thì không thay cả server, chứng chỉ, network route và HTTP protocol trong cùng lần thử.

### 8.1. Các cặp so sánh hợp lệ

- **First call vs immediate second call**: minh họa chênh lệch nhưng **chưa xác định nguyên nhân**.
- **New connection full vs new connection resumed**: so session state/capture được xác minh.
- **Reuse TCP vs new TCP**: so connect/handshake overhead, cần chứng minh socket reuse/new.
- **HTTP/1.1 vs HTTP/2**: so protocol trong cùng network/headers/body/concurrency, ghi nhận protocol thực tế.
- **Warm throughput**: đo sau warm-up có kiểm soát và dưới concurrency budget, khác first-call latency.

### 8.2. Đừng lấy `curl` làm phép đo tương đương Java mà không xác minh

Một lệnh `curl` có resolver, TLS backend, connection caching, proxy env, HTTP/2 settings và cert store khác JSSE/Apache HC5/Reactor Netty. Curl timings hữu ích phân rã mạng, nhưng không chứng minh `JDK HttpClient.send()` có cùng handshake timing. Chỉ so sánh có kiểm soát khi đã đồng bộ TLS versions, route, proxy, HTTP protocol và trust config.

## 9. Thiết kế thí nghiệm: đo cùng một việc, thay đúng một điều kiện

Một benchmark đáng tin phải có **protocol, topology, load và phép đo** nhất quán.

### 9.1. Mẫu ghi số liệu

Với mỗi request/operation, ghi:

| Trường | Ví dụ | Lý do |
|---|---|---|
| `downstream` | inventory | Phân tách hệ thống đích |
| `operation` | get-stock | Không gộp GET nhỏ với file download |
| `iteration` | 0...99 | Biết request đầu và thứ tự |
| `client_instance_id` | client-A | Phân biệt new/reused HttpClient |
| `origin` | trusted origin alias | Phân biệt host/port/scheme |
| `http.version` | HTTP_1_1 / HTTP_2 | Xác minh protocol thực |
| `status/error_kind` | 200 / IO_ERROR | Không lọc mất failures |
| `elapsed_ms` | 31.8 | Duration quanh exchange đã định nghĩa |
| `body_bytes` | 2048 | So payload bằng nhau |
| `connection_id` | test-only ID | Khi cần chứng minh socket reuse |
| `tls_handshake_evidence` | full/resumed/none/unknown | Không suy từ stopwatch |
| `phase_timing` | DNS, connect, TLS, TTFB... | Nếu có network/JSSE instrumentation |
| `retry_attempt` | 1,2,... | Không nhầm latency của retry |
| `pool_pending` | 0 | Phân biệt queue với handshake |

Không gắn `client_instance_id`, raw URL, request ID hoặc connection ID vào **Prometheus metrics labels** ở production: chúng có cardinality cao. Trong **test dataset** có thể ghi định danh có kiểm soát để phân tích.

### 9.2. Bộ thí nghiệm có đối chứng

| Thử nghiệm | Setup | Điều cần xác minh |
|---|---|---|
| A — first call | New JVM + client, 1 GET | “Cold end-to-end”, không quy hết cho TLS |
| B — hot sequential | Giữ client, GET tiếp khi response hoàn tất | Same socket (H1) hoặc H2 connection, không handshake |
| C — idle reconnect | Ngừng vượt idle TTL theo controlled server | New socket, có thể TLS full/resumed |
| D — forced new connection | Tạo new connection bằng cơ chế có kiểm soát | Có handshake, đo protocol |
| E — resumed handshake | TLS session/ticket hợp lệ, new socket | Xác minh resumption, không mặc nhiên |
| F — parallel H1 | 20 concurrent GETs, same pool | Pool size/queue và nhiều TCP handshakes |
| G — parallel H2 | 20 concurrent streams | H2 multiplexing/flow control |
| H — slow server body | Headers nhanh, body drip | TTFB khác full-body |
| I — rotating proxy endpoint | Direct vs CONNECT | Proxy impact |
| J — high churn | Server closes/restarts connections | Reconnect/handshake rate tăng |

Không dùng side-effect endpoints như Payment POST để “benchmark 1.000 lần”; cần **read-only synthetic endpoint** hoặc sandbox có safety/idempotency semantics rõ. Không tạo tải cao lên dịch vụ đối tác thật ngoài quota/permission.

### 9.3. Kiểm soát các yếu tố gây nhiễu

- Cố định payload, method, HTTP version, TLS versions, request headers và response compression.
- Dùng same origin và DNS route hoặc ghi lại thay đổi DNS/remote address.
- Cố định/ghi nhận proxy, container CPU limits, network latency, client/server load.
- Tách JIT/client initialization bằng warm-up có ghi rõ số lần; không xóa cold data thật nếu SLO quan tâm.
- Thử nhiều lần cold process ở các phiên độc lập; một lần restart không tạo phân bố thống kê.
- Trộn thứ tự test scenarios/randomize có kiểm soát để tránh bias theo server load/thermal drift.
- Ghi cả errors/timeouts; đừng loại request chậm nhất vì “outlier” nếu không có nguyên nhân đo lường.
- Không đổi connection pool size cùng lúc với TLS version khi muốn xác định chênh lệch.
- Đồng bộ time windows và so sánh p50/p95/p99 với đủ samples; p99 của 10 requests rất dễ dao động.

## 10. JDK HttpClient Java 21: tái sử dụng instance cho các lời gọi HTTPS

JDK `java.net.http.HttpClient` được thiết kế để cấu hình và reuse, có connection management nội bộ. **Không tạo client mới cho mỗi HTTP request** chỉ để tiện viết code: điều đó thường tăng chi phí tạo resources và làm mất cơ hội connection reuse.

### 10.1. Tạo client tại application lifecycle

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(700))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();
```

- `connectTimeout` áp khi cần thiết lập connection; request trên connection đã mở không phải connect lại.
- `version(HTTP_2)` là **preference**, có thể dùng HTTP/1.1 tùy server/ALPN/proxy.
- `Redirect.NEVER` giúp tránh một số redirect hops ngoài ý muốn; nếu tự follow Location, phải kiểm origin/credentials.
- Client instance có lifecycle; Java 21 hỗ trợ `close()`/try-with-resources theo API HttpClient, nên đóng khi application shutdown, không mỗi request.
- Chỉ từ đoạn code này **không** biết kết nối nào hot hay TLS resumed. Phải đo thực tế.

### 10.2. Dùng lại client và đọc body hoàn chỉnh

```java
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

URI uri = URI.create(
        "https://inventory.partner.example/v1/health");

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(Duration.ofSeconds(4))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> first = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

HttpResponse<String> second = client.send(
        request,
        HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));
```

Đọc đủ String body giúp exchange kết thúc trước khi gọi tiếp. Với response streaming, phải đọc/đóng body đúng lifecycle. **Hai lần gọi cùng client không bảo đảm cùng socket** nếu server đóng, request factory route khác, HTTP/2 GOAWAY hoặc pool rules thay đổi.

### 10.3. Ví dụ công cụ đo đơn giản trong một process

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class SequentialHttpProbe {

    public static void main(String[] args)
            throws Exception {

        // Địa chỉ phải là HTTPS test endpoint được phép đo.
        URI uri = URI.create(
                "https://inventory.partner.example/v1/health");

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(1))
                .version(HttpClient.Version.HTTP_2)
                .build()) {

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(5))
                    .GET()
                    .build();

            for (int i = 0; i < 30; i++) {
                long start = System.nanoTime();

                try {
                    HttpResponse<Void> response = client.send(
                            request,
                            HttpResponse.BodyHandlers.discarding());

                    double millis = (
                            System.nanoTime() - start)
                            / 1_000_000.0;

                    System.out.printf(
                            "iteration=%d status=%d version=%s duration_ms=%.3f%n",
                            i,
                            response.statusCode(),
                            response.version(),
                            millis);

                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    throw ex;
                }
            }
        }
    }
}
```

**Giới hạn bài đo:** Đây là stopwatch của GET với body được bỏ qua và xử lý đến khi BodyHandler hoàn tất; **không** trả riêng DNS/TCP/TLS timing. Iteration 0 có thể chậm hơn không chỉ vì TLS. Lặp 30 lần không đủ để tin cậy p99; trên Internet phải tuân thủ quota và xem status code/response body semantics. Muốn so **full response decode**, dùng `BodyHandlers.ofString()` và JSON validation trong measured operation; không so kết quả của `discarding()` với file download.

### 10.4. Tạo client mới để “ép cold” là thí nghiệm chưa đủ

```java
for (int i = 0; i < 10; i++) {
    try (HttpClient oneOff = HttpClient.newHttpClient()) {
        // Execute one GET...
    }
}
```

Mẫu này chủ yếu đo **new client instance + network** so với reused instance. Nó **không bảo đảm** full TLS handshake mỗi lần: JSSE session state có thể được chia sẻ theo SSLContext/provider hoặc server chấp nhận resumption. JVM/DNS caches vẫn nóng, server side cũng có thể nóng. Muốn full-vs-resumed phải thiết kế TLS testbed và kiểm actual handshake evidence.

### 10.5. Không tái tạo client theo principal nếu chỉ cần request-local token

Đối với bearer-auth HTTP APIs, cùng HTTP transport có thể được reuse an toàn **nếu** per-request identity headers/cookie state được cô lập, TLS trust/proxy phù hợp và không có shared global session jar. Nếu dùng mTLS certificate/private key khác tenant, trust boundary có thể cần client/SSLContext riêng theo identity với resource caps. Không dùng static mutable `Authorization`/`Cookie` cho các users khác nhau.

## 11. Chứng minh TCP reuse và TLS handshake: stopwatch không đủ

### 11.1. Ba mức độ bằng chứng

| Mức | Quan sát | Kết luận được? |
|---|---|---|
| **Weak** | Request 2 nhanh hơn request 1 | Chỉ có duration giảm |
| **Moderate** | Server ghi cùng connection ID/remote port cho hai HTTP/1.1 requests | Có bằng chứng về TCP reuse trong test |
| **Strong** | Packet capture/TLS debug/transport events xác nhận handshake và session state | Có thể phân loại full/resumed/no handshake |

Không dùng chuỗi “lần hai 30 ms” để gán `tls_resumed=true` trong metrics; đo bằng event/network data đáng tin.

### 11.2. Test server ghi connection identifiers

Ở một local HTTP/1.1 testbed, server có thể ghi remote client IP:port cho mỗi request. Nếu **hai requests tuần tự** từ cùng client source IP/port và server có chứng cứ connection còn sống, chúng nhiều khả năng đi qua cùng TCP connection. Nếu remote port thay đổi, đó là connection mới. Cách nhìn này có giới hạn với proxies/NAT/HTTP/2; một request có thể đi qua proxy khiến source IP/port ở origin không phản ánh socket client.

Để kiểm **TLS handshake**, cần thêm log/event tại TLS terminator hoặc test HTTPS server; chỉ ghi remote port không chứng minh full hay resumed handshake.

### 11.3. JSSE TLS debug trong môi trường thử nghiệm

Khi cần thấy handshake trong JDK/JSSE, có thể bật diagnostic riêng tại test process:

```text
-Djavax.net.debug=ssl,handshake,session
```

**Cảnh báo:** TLS debug output có thể rất lớn, lộ hostname, certificate details và nhạy cảm với cấu hình/debug mode; không bật đại trà trong production hoặc đẩy raw logs vào hệ thống lưu trữ không được bảo vệ. Tìm bằng chứng `ClientHello/ServerHello`, protocol version, session tickets/PSK acceptance và negotiated ALPN, đối chiếu connection/test case. Một log SSL handshake ở app không cho biết full body HTTP hoặc business latency.

### 11.4. JFR và metrics của TLS/network

Java Flight Recorder có thể cung cấp các events liên quan TLS handshake, sockets và network khi được hỗ trợ/kích hoạt; tên event và fields phụ thuộc JDK/tooling. Dùng để xác nhận có handshake, protocol/cipher và thời điểm. Cần kiểm event enablement trong **Java 21 runtime** thực; không khẳng định `http.client.requests` của Micrometer mặc định xuất timer TLS-handshake riêng.

Packet capture (Wireshark/tcpdump) hữu ích cho DNS/TCP/TLS traffic, nhưng TLS 1.3 mã hóa nhiều chi tiết handshake và có proxy; hãy dùng debug từ test terminator/JSSE song song. Không chặn/ghi packet production chứa thông tin nhạy cảm ngoài policy.

### 11.5. Đừng nhận nhầm handshake của connection khác

Khi HTTP/2 pool mở connection thứ hai, handshake log có thể xuất hiện cùng lúc với một HTTP/2 stream **trên connection thứ nhất**. Vì thế phải correlate bằng origin, transport connection ID, timestamps và session context; không suy “request 5 bị handshake” chỉ vì log handshake nằm gần request 5.

## 12. Spring RestClient 6.1: một client bean, connection pool HC5 có kiểm soát

Spring `RestClient` là API đồng bộ; connection management/handshake do `ClientHttpRequestFactory` và HTTP engine bên dưới quyết định. Ví dụ dùng **Apache HttpClient 5** với Spring Boot 3.3 để sở hữu pool và timeout riêng cho Inventory.

### 12.1. Connection manager và timeouts

```java
import java.time.Duration;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.TimeValue;
import org.apache.hc.core5.util.Timeout;

var manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(40)
                .setMaxConnPerRoute(12)
                .setDefaultConnectionConfig(
                        ConnectionConfig.custom()
                            .setConnectTimeout(
                                    Timeout.ofMilliseconds(700))
                            .build())
                .build();

var requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(
                Timeout.ofMilliseconds(300))
        .setResponseTimeout(Timeout.ofSeconds(3))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .evictExpiredConnections()
        .evictIdleConnections(TimeValue.ofSeconds(30))
        .build();
```

- `setConnectionRequestTimeout`: **chờ thuê kết nối trong pool**, không phải TCP connect.
- `setConnectTimeout` trong connection config: TCP connection establishment, không mặc nhiên là toàn TLS handshake.
- `setResponseTimeout`: response-related timeout theo HC5 semantics, **không phải overall business deadline** cho retry/backoff/JSON decode.
- `setMaxConnTotal/PerRoute`: giới hạn concurrency theo resource pool; các servers/HTTP2 scenarios có semantics engine riêng.
- `evictIdleConnections`: có thể giảm stale sockets nhưng làm tăng số reconnect/handshakes nếu quá thấp; eviction không phải luôn có lợi.
- Proper client lifecycle/shutdown cần đóng `CloseableHttpClient`; ví dụ ở đây chưa đặt trong Spring bean để tránh giấu ownership.

### 12.2. RestClient dùng request factory đã cấu hình

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient inventoryRestClient = builder.clone()
        .baseUrl("https://inventory.partner.example")
        .requestFactory(
                new HttpComponentsClientHttpRequestFactory(apache))
        .build();
```

`builder` là **Spring-injected** `RestClient.Builder` (trong Spring Boot 3.3), giữ được auto-configured observation/converters nếu được quản lý đúng. `apache` là singleton/bean thuộc ứng dụng và cần đóng khi shutdown; không instantiate `CloseableHttpClient` trong mỗi handler/request. Khi có TLS proxy/mTLS trust khác nhau cho các upstream, không tự chia sẻ một pool hoặc credential context vô điều kiện.

### 12.3. Cần config riêng theo downstream chứ không một pool chung không quota

Inventory GET có thể cần pool lớn, response timeout ngắn. Payment POST cần policy idempotency, TLS identity/timeout khác. Một shared `CloseableHttpClient` chỉ phù hợp khi TLS/proxy/credentials/lifecycle và priority tương thích; trong high-load apps có thể cần riêng connection manager/bulkhead để request reports không starve payment.

### 12.4. Spring RestTemplate và HTTP Interface

`RestTemplate` có thể dùng cùng `HttpComponentsClientHttpRequestFactory`. Spring HTTP Interface proxy dùng underlying RestClient/WebClient adapter nên **connection reuse phụ thuộc transport đó**, không tự tạo pool mới chỉ vì dùng proxy. Test framework integration phải xác nhận injection bean/factory đúng.

## 13. Spring WebClient 6.1: Reactor Netty connection reuse và handshake

`WebClient` là fluent API; Reactor Netty `HttpClient`/`ConnectionProvider` thường quản lý connection pool cho nonblocking HTTP exchanges. Một `WebClient.Builder` được Spring Boot quản lý có thể được tùy chỉnh bằng `ReactorClientHttpConnector`.

### 13.1. Cấu hình pool có giới hạn

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider =
        ConnectionProvider.builder("pricing-outbound")
                .maxConnections(40)
                .pendingAcquireTimeout(
                        Duration.ofMillis(400))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(10))
                .build();

HttpClient netty = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 700)
        .responseTimeout(Duration.ofSeconds(3));

WebClient pricing = builder.clone()
        .baseUrl("https://pricing.partner.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
```

`builder` là Spring-injected WebClient.Builder. Demo không hiển thị toàn bộ TLS/proxy/codec configuration, tracing, DNS resolver hoặc connection provider shutdown. **Dispose provider theo lifecycle ứng dụng**, không tạo mỗi request. Chạy production cần đo pool active/idle/pending, acquire latency và max concurrency; đừng chọn maxConnections theo cảm tính.

### 13.2. Reactive publisher không khởi tạo kết nối khi chỉ được tạo

```java
Mono<String> publisher = pricing.get()
        .uri("/v1/health")
        .retrieve()
        .bodyToMono(String.class);

// Publisher có thể chưa thực thi network exchange.
// HTTP call bắt đầu khi subscribe.
String result = publisher.block();
```

Code chỉ minh họa **laziness**. Trong ứng dụng reactive, **không gọi `block()` trên Reactor event loop**; dùng `flatMap`/operators, `StepVerifier` trong tests, hoặc một boundary blocking được thiết kế riêng. Nếu muốn benchmark, đo từ **subscription** tới terminal completion/cancellation, không đo thời gian xây Mono.

### 13.3. WebClient cần consume/release response body

Một WebClient pipeline `bodyToMono(Dto.class)` giải mã body rồi hoàn tất; response body `Flux<DataBuffer>` cần quản lý backpressure/cancel/release khi downstream xử lý thủ công. Nếu ứng dụng hủy giữa body hoặc không consume response trong `exchangeToMono/Flux` theo contract, kết nối có thể không về pool hoặc buffer bị giữ. **Đừng coi `WebClient` singleton là bằng chứng connection reuse tốt khi body lifecycle sai.**

### 13.4. Response timeout của Reactor Netty không bằng end-to-end

`responseTimeout(Duration)` của Reactor Netty có semantics liên quan response I/O, **không** bao trùm mọi retry, application processing, pool acquire và downstream work bất kỳ. Dùng deadline ở tầng logical operation (ví dụ Reactor `timeout` đặt quanh đúng publisher) và bounded retry budget. Trong reactive chain, timeout/cancel còn có cleanup semantics.

### 13.5. So HTTP/1.1 và HTTP/2 trên WebClient có cần kiểm chứng?

Có. Protocol support/config khác theo Reactor Netty/TLS/ALPN; nếu muốn test HTTP/2, cần cấu hình client và local server thật sự negotiate HTTP/2 và xác nhận protocol qua server/transport logs. Không giả định `WebClient` mặc định dùng HTTP/2 chỉ vì service HTTPS hỗ trợ.

## 14. Timeout nào đo connection, timeout nào đo response?

| Timeout/budget | Bắt đầu/kết thúc (khái niệm) | Có bảo đảm đo handshake? |
|---|---|---|
| Pool acquire timeout | Chờ resource trong pool | Không; trước khi gửi/thiết lập |
| DNS resolver timeout | Tìm IP/route | Không; tùy resolver |
| TCP connect timeout | Bắt đầu TCP connect → established | Không bao toàn TLS |
| Proxy CONNECT timeout | Tạo tunnel qua proxy | Không bao toàn TLS origin |
| TLS handshake timeout | TLS negotiation/authentication | Chỉ nếu transport có policy riêng |
| Response timeout | Chờ phản hồi/đọc response tùy client | Không phải TLS-only |
| Request timeout | Một HTTP exchange theo client definition | Thường nhiều pha, không tách chúng |
| Full body consumption deadline | Đọc xong body/stream | Thường dài hơn TTFB |
| Overall logical deadline | Toàn adapter call, retries/backoff/decode | Cấp application |

### 14.1. JDK HttpClient

`HttpClient.Builder.connectTimeout(...)` chủ yếu quản lý kết nối mới; `HttpRequest.Builder.timeout(...)` đặt request timeout theo API. Nếu request dùng socket đang mở, connect timeout không được kích hoạt một lần nữa. Nếu response sử dụng `ofInputStream()`, phải tách deadline đọc body nếu cần: việc hoàn thành `send()` với InputStream handler không nhất thiết đồng nghĩa body đã tiêu thụ hết.

### 14.2. Apache HC5/RestClient

Phân biệt `connectionRequestTimeout` (pool lease), `connectTimeout` (TCP connect) và `responseTimeout` (response waiting). Kiểm theo HC5 version và request factory cụ thể. Một timeout lỗi kết nối có thể phát sinh từ DNS/TCP/proxy/TLS ở tầng khác; không label tất cả là `TLS_HANDSHAKE_TIMEOUT` nếu không có evidence.

### 14.3. Reactor Netty/WebClient

Thường cần connector connect timeout, response timeout, pool pending acquire timeout và overall Reactor publisher timeout riêng. Cùng một total request deadline có thể cắt giữa TLS handshake, response headers hoặc body streaming; hãy phân loại theo phase khi có evidence, không đoán từ exception message.

### 14.4. Deadline bao gồm retries

Ví dụ checkout có 3 giây, Inventory lần đầu 300 ms, Pricing lần đầu 2 giây và retry backoff 400 ms thì Payment gần hết deadline. Không reset 3 giây ở mỗi attempt. Kết nối nóng có thể tiết kiệm setup time nhưng không thay nguyên tắc **mỗi business operation phải có overall time budget**.

## 15. TLS security và performance phải đi cùng nhau

### 15.1. Server certificate/hostname verification

Câu hỏi không phải “làm sao bỏ validation để nhanh” mà là:

- Truststore có đúng CA/chain, không kéo lỗi PKIX kéo dài?
- Hostname có khớp SAN, SNI được gửi đúng origin?
- TLS versions/cipher suites tương thích, tránh negotiation failures?
- Certificate rotation có phối hợp graceful connection rotation không?
- mTLS client cert/keys có được cô lập theo identity đúng?
- Proxy TLS termination/inspection có được cho phép và trust đúng?

**Không tắt hostname verification hoặc chấp nhận mọi certificate để đo cold handshake**. Benchmark với cấu hình insecure không đại diện security/latency production.

### 15.2. Certificate rotation và socket nóng

Một kênh TLS đã thiết lập không tự “xác minh lại cert mới” cho mọi HTTP request; nếu server đổi certificate, existing connections có thể tiếp tục tới khi đóng, còn connections mới dùng certificate mới. Vì thế rotation, session resumption và max connection lifetime/idle eviction phải được test theo trust policy. Không dùng một kết nối nóng vô hạn để tránh phát hiện credential/cert rotation.

### 15.3. TLS session resumption cache và account isolation

Session reuse có tác động bảo mật/identity (đặc biệt với client certificates, session tickets, proxy identities). Reuse theo cùng TLS security context; không mix user delegation state hoặc mTLS identity khác nhau vào một connection chỉ để tối ưu handshake. Credential updates đôi khi cần đóng/kết nối lại có kiểm soát.

### 15.4. TLS 0-RTT là nguy cơ replay riêng

TLS 1.3 0-RTT early data có replay risk và cơ chế chống replay ở phía server. Một outbound payment POST hoặc operation có side effect không được tự cho phép early data vì muốn bớt RTT. **Trong ví dụ Java 21/Spring ở bài này không cấu hình 0-RTT**; đừng tuyên bố có/không có 0-RTT chỉ từ tên TLS 1.3. Xác minh stack support và policy thực tế.

## 16. Thực tế đo pha DNS, TCP, TLS bằng công cụ độc lập

### 16.1. curl timing — công cụ đối chiếu đường mạng

Một cách lấy timing phases từ curl:

```bash
curl --silent --show-error --output /dev/null \
  --write-out "dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n" \
  --http1.1 \
  https://inventory.partner.example/v1/health
```

Các trường này là **elapsed since transfer start**, không phải từng phần riêng sẵn sàng cộng. Với HTTPS direct, `time_appconnect - time_connect` đôi khi cho một ước lượng hữu ích về phần SSL/TLS sau connect; proxy, redirects, DNS, connection reuse và TLS backend có thể làm phép trừ đơn giản sai/ngộ nhận.

`curl` mỗi lần chạy là process mới và có resolver/TLS stack khác Java. Dùng cho **đối chiếu mạng**, không thay một Java benchmark với same instance/pool.

### 16.2. Proxy/redirect có thể biến một request thành nhiều exchanges

HTTP 301/302/307/308, 407 proxy authentication hoặc DNS fallback có thể thêm hops và TLS handshakes. Nếu curl/RestClient có redirect policy khác, chênh lệch total latency không phải do “Java ấm hơn curl”. Ghi full redirect chain/response status, đảm bảo không forward Authorization/Cookie sang host ngoài allowlist.

### 16.3. JDK network/TLS diagnostics

- JSSE debug cho handshake/session khi test có kiểm soát.
- JFR events nếu phiên bản/runtime hỗ trợ và đã bật.
- HTTP client implementation logs ở mức phù hợp, loại bỏ secrets.
- Server-side listener/connection logs và TLS terminator metrics.
- Packet capture trong môi trường được phép.
- Distributed traces: client span + proxy/server spans, nhưng mặc định **không** có đủ DNS/TCP/TLS detail.

Không dùng một ứng dụng log “SocketTimeoutException” rồi suy ra full TLS handshake chậm; exception có thể xuất hiện khi TCP connect, chờ response/body, pool hoặc network reset tùy API.

## 17. Test HTTPS cục bộ bằng JDK HttpsServer và HttpClient Java 21

Mục tiêu: gửi hai GET tuần tự tới cùng HTTPS endpoint trên loopback, đọc xong cả hai response, ghi các **source ports** nhìn thấy tại server và quan sát whether connection reuse occurred. Chỉ dùng giấy chứng nhận test được cấu hình tin cậy; **không** bật trust-all/disable hostname verification.

### 17.1. Chuẩn bị TLS materials trong test

Một bài test HTTPS an toàn cần:

- Test server private key + certificate có Subject Alternative Name (SAN) khớp hostname/IP dùng trong URI; ví dụ IP SAN 127.0.0.1 nếu truy cập qua `https://127.0.0.1`.
- Server `SSLContext` được khởi tạo từ test keystore.
- Client `SSLContext` được khởi tạo từ truststore **chỉ tin đúng test CA/certificate**.
- Cert/key trong kho test có nguồn gốc và vòng đời an toàn, không dùng private key production.
- Test server chạy trên ephemeral port và shutdown trong `finally`.

Không yêu cầu một trust manager "accept all"; làm vậy phá kiểm thử TLS trust và che các lỗi PKIX/hostname thật.

### 17.2. Ví dụ JUnit 5 với fixture SSLContext tin cậy

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpsConfigurator;
import com.sun.net.httpserver.HttpsServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import javax.net.ssl.SSLContext;
import org.junit.jupiter.api.Test;

class TlsConnectionReuseTest {
    @Test
    void observesTcpReuseAcrossTwoSequentialGets()
            throws Exception {

        // Các fixtures này phải dùng certificate/truststore
        // khớp IP SAN 127.0.0.1, không trust-all.
        SSLContext serverTls = TestTlsMaterials.serverContext();
        SSLContext clientTls = TestTlsMaterials.clientContext();

        HttpsServer server = HttpsServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.setHttpsConfigurator(
                new HttpsConfigurator(serverTls));

        AtomicInteger requestCount = new AtomicInteger();
        Set<Integer> remotePorts =
                ConcurrentHashMap.newKeySet();

        server.createContext("/health", exchange -> {
            requestCount.incrementAndGet();
            remotePorts.add(
                    exchange.getRemoteAddress().getPort());

            byte[] payload = "{}".getBytes(
                    java.nio.charset.StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, payload.length);
            try (var out = exchange.getResponseBody()) {
                out.write(payload);
            }
        });

        server.start();
        try (HttpClient client = HttpClient.newBuilder()
                    .sslContext(clientTls)
                    .version(HttpClient.Version.HTTP_1_1)
                    .build()) {

            URI url = URI.create(
                    "https://127.0.0.1:"
                    + server.getAddress().getPort()
                    + "/health");

            HttpRequest request =
                    HttpRequest.newBuilder(url).GET().build();

            HttpResponse<Void> first = client.send(
                    request,
                    HttpResponse.BodyHandlers.discarding());
            HttpResponse<Void> second = client.send(
                    request,
                    HttpResponse.BodyHandlers.discarding());

            assertEquals(200, first.statusCode());
            assertEquals(200, second.statusCode());
            assertEquals(2, requestCount.get());

            System.out.println(
                    "Observed source ports: " + remotePorts);
            // Cùng port ở controlled HTTP/1.1 test là
            // bằng chứng socket reuse. Nếu hai ports,
            // điều tra keep-alive, idle/close, pool rules.

        } finally {
            server.stop(0);
        }
    }
}
```

`TestTlsMaterials.serverContext()/clientContext()` là **test fixture giả định**, cần implement bằng keystore/truststore thực; snippet không tự compile nếu chưa có helper đó. `HttpsServer` nằm trong module `jdk.httpserver` khi chạy JPMS. Test server built-in này thích hợp minh họa HTTP/1.1, **không** phải HTTP/2/TLS resumption compliance harness.

**Diễn giải đúng:** Hai requests và một observed remote source port trong controlled test là bằng chứng mạnh về TCP reuse, nhưng không đo riêng nanosecond TLS handshake. Hai source ports khác nhau cho biết ít nhất kết nối đã thay đổi; để nói full hay resumed handshake phải xem JSSE/TLS terminator evidence. Nếu test qua NAT/proxy, port phía server có thể không phản ánh đúng socket của client.

### 17.3. Tạo tình huống reconnect có kiểm soát

Trong một bài test riêng, server có thể gửi header response `Connection: close` với HTTP/1.1 hoặc đóng connection sau response để buộc client tạo TCP mới. **Đặt header ở server**, không trực tiếp thêm `Connection` bằng `HttpRequest.Builder.header(...)` của JDK HttpClient, vì đây là một trong các restricted headers ở nhiều JDK implementations.

Cần quan sát:

1. GET thứ nhất hoàn tất.
2. Server xác nhận socket trước đóng.
3. GET thứ hai qua TCP connection mới.
4. JSSE/TLS diagnostics cho biết có handshake nào, full/resumed hay unknown.
5. Không suy “new TCP = full TLS” vì session resumption có thể xảy ra.

### 17.4. Vì sao không đơn giản assert một source port?

Ngay cả khi same client, network/server có thể đóng socket sau response hoặc một test harness có keep-alive settings khác. Nếu mỗi lần CI bắt buộc `assertEquals(1, remotePorts.size())`, test có thể flaky và kiểm một behavior **không được API HttpClient cam kết tuyệt đối**. Trong test performance chuyên dụng, có thể thiết lập contract của harness về persistent connection và xem không reuse là failure; nhưng trong unit suite phổ thông nên ghi diagnostics và test behavior/result. Test resumption thuộc một testbed với TLS instrumentation chặt hơn.

## 18. Tạo histogram so sánh cold và hot có đủ số mẫu

Một lệnh chạy 1 GET cold và 1 GET hot không đủ kết luận p95/p99. Hãy thu hai populations có điều kiện kiểm soát.

### 18.1. Kịch bản thí nghiệm minh họa

1. Khởi động **dedicated test server** cùng cert, route, payload và ổn định tải.
2. Đặt cùng response body (ví dụ JSON 1 KiB) và cùng HTTP version.
3. Chạy 50–100 independent cold-process trials, mỗi trial khởi động process/client mới theo protocol, ghi first-call latency.
4. Chạy warm-up 50 calls trên cùng client, rồi thu ít nhất vài trăm tới hàng nghìn warm calls (tùy mục tiêu p99 và độ biến động).
5. Tách kịch bản buộc new TCP full/resumed handshake, với TLS evidence thay vì đoán.
6. Trộn/chạy lại theo thứ tự ngẫu nhiên để giảm hiệu ứng server load/time-of-day.
7. Báo cáo số samples, failures, method, status, bytes, protocol, pool size, TLS version, server CPU, RTT và network environment.
8. Tính p50/p95/p99 **riêng theo population**, không gộp nhiều test phases.

**Không lấy hàng nghìn requests phát đồng thời rồi gọi đó là latency một hot connection**: lúc concurrency cao, pool wait và server queue xuất hiện. Kiểm sequential và concurrent **riêng**.

### 18.2. Kết quả giả lập (không phải số đo)

| Population | Số requests | p50 | p95 | p99 | Bằng chứng |
|---|---:|---:|---:|---:|---|
| New JVM + first GET | 100 | 184 ms | 263 ms | 301 ms | First-call end-to-end |
| New TCP + full TLS | 100 | 135 ms | 190 ms | 240 ms | Full handshake verified |
| New TCP + resumed TLS | 100 | 88 ms | 123 ms | 169 ms | Resumption verified |
| Hot HTTP/1.1 TCP+TLS | 1.000 | 30 ms | 48 ms | 72 ms | Same server-side TCP conn observed per sequence |
| Hot HTTP/2 stream | 1.000 | 28 ms | 53 ms | 83 ms | H2 negotiated, stream reuse |
| After idle close | 100 | 93 ms | 147 ms | 195 ms | New connection (resumption sometimes) |

Các số trên được **đặt ra để minh họa cách đọc bảng**, không phải benchmark của Java 21 hay TLS 1.3. Không lấy `184-30=154 ms` làm TLS handshake time: chênh lệch bao gồm JVM, DNS, TCP, proxy, server cache, negotiated protocol và nhiều yếu tố khác.

### 18.3. Cách tính tốc độ cải thiện

Với p50 cold 184 ms và p50 hot 30 ms, tỷ lệ chênh có thể biểu diễn:

\[
\text{relative reduction}
=\frac{184-30}{184}\times100\%
\approx83.7\%
\]

Nhưng đây là **tỷ lệ giảm end-to-end latency giữa hai populations**. Không báo “TLS được tối ưu 83,7%”. Cũng không cộng/trừ hai percentiles như công thức phân rã phase chính xác ở từng request.

### 18.4. Vì sao p99 có thể xấu dù pool reuse tốt?

- Connection pool đầy, nhiều requests chờ lease.
- Upstream server tail latency và DB queries.
- Packet loss, TCP retransmissions hoặc proxy throttling.
- DNS fallback/connect attempts hoặc TLS renegotiation/resumption differences trên connections mới.
- JSON decode/GC/direct-memory pressure.
- Retry/backoff sau 429/503.
- Deadline/cancel và metrics exclusion.
- Một số connections bị idle close/stale và phải reconnect.

Vì thế dashboard cần **p99 cùng pool pending, retry counts, TLS handshake counts, connection churn và errors**, không chỉ p99 “HTTP client”.

## 19. Little's Law, pool size và chi phí tạo connection

Một heuristic capacity cho ổn định dài hạn là **Little's Law**:

\[
L=\lambda W
\]

trong đó \(L\) là số operations trung bình đang ở hệ thống, \(\lambda\) throughput trung bình (operations/s) và \(W\) thời gian trung bình (s).

Nếu một downstream trả 600 GET/s và mỗi request chiếm 80 ms trong HTTP service path:

\[
L\approx600\times0.08=48
\]

Trung bình khoảng 48 requests đang trong HTTP-related path; với HTTP/1.1, pool per-route 10 sockets có thể trở thành bottleneck nếu mỗi connection chỉ xử lý một exchange và tải đạt 600/s. **Đây không phải công thức đặt maxConnPerRoute=48 bắt buộc**: response time còn bao queue, network, retries, workload burstiness; H2 multiplex có thể phục vụ nhiều streams/socket; upstream rate quotas giới hạn tăng connections.

### 19.1. Pool quá nhỏ

- Acquire wait tăng.
- p95/p99 logical HTTP operation tăng dù server response nhanh.
- Thread/virtual-thread hoặc reactive publisher chờ pending.
- Có thể timeout trước khi gửi request ra mạng.
- Nhiều người nhầm lỗi pool wait thành TLS handshake chậm vì request đầu sau burst bị timeout.

### 19.2. Pool quá lớn

- Nhiều concurrent TLS handshakes khi burst.
- CPU/chữ ký/certificate validation overhead tăng.
- Upstream load/rate quota tăng đột biến.
- File descriptors, memory, NAT entries và load balancer state tăng.
- H2 có thể bị quá nhiều connections mà không cải thiện throughput thực.
- Tăng pool có thể dời bottleneck từ client sang server/DB.

### 19.3. Đo churn và connection warm-up ratio

Một chỉ báo hữu ích:

\[
\text{new connection ratio}
=\frac{\#\text{new TCP connections}}{\#\text{HTTP requests}}
\]

Và riêng:

\[
\text{TLS handshake ratio}
=\frac{\#\text{TLS handshakes}}
{\#\text{HTTPS requests}}
\]

Các ratio chỉ có ý nghĩa khi cùng scope: origin, window, client fleet, HTTP version và cách đếm. Một HTTP/2 connection mới có thể phục vụ hàng trăm requests; ratio thấp là bình thường. Session resumption không làm handshake count bằng 0 cho new TCP, chỉ có thể giảm **loại/chi phí** handshake.

### 19.4. Idle TTL là một trade-off, không chỉ một số nhỏ hơn tốt hơn

Nếu pool idle eviction sau 10 giây mà traffic của một partner thưa mỗi 15 giây, gần như mọi call phải reconnect. Kéo idle time lên 5 phút có thể giảm cold calls nhưng cũng giữ nhiều sockets không dùng và đối mặt upstream idle policy thấp hơn. Cần đo incoming call interval distribution, upstream keep-alive timeout, NAT/proxy policy và resource cost rồi chọn TTL.

### 19.5. Virtual threads vẫn cần pool/bulkhead

Java 21 virtual threads giúp đơn giản hóa blocking HTTP concurrent tasks, nhưng không biến TCP/TLS handshakes, sockets hay upstream quota thành tài nguyên vô hạn. Không tạo 100.000 virtual threads cùng gọi downstream rồi kỳ vọng hot pool tự giải quyết; đặt concurrency cap, deadline, queues và retry budgets theo dependency.

## 20. TTFB, full-body và decoder: đo khi nào để không tự đánh lừa

Cùng một HTTPS connection nóng, GET report 100 MiB có thể lấy headers trong 40 ms nhưng tiêu thụ body mất vài giây.

### 20.1. Ba thời điểm khác nhau

| Thời điểm | Ví dụ | Ý nghĩa |
|---|---|---|
| Response headers received | 40 ms | Có thể phản ánh server TTFB |
| Body fully consumed | 5 s | Network transfer/buffering/streaming |
| DTO/file validated and published | 5,2 s | User-visible operation complete |

JDK `BodyHandlers.ofInputStream()` có thể trả response object khi stream đã sẵn sàng, trước khi đọc hết body. Do đó timing quanh `send()` và timing quanh `stream.readAllBytes()` không giống nhau. `ofString()` thường tiêu thụ đầy đủ body trước khi trả HttpResponse.

### 20.2. WebClient Mono/Flux

- `bodyToMono(Dto.class)` thường chờ đủ dữ liệu để decode một object.
- `bodyToFlux(DataBuffer.class)` có thể bắt đầu phát chunks trước khi full body hoàn tất.
- Ghi timer ở `WebClient.get().retrieve()...` **trước subscribe** chỉ đo construction.
- Ghi timer ở `doFinally` đo tới complete/error/cancel theo publisher boundary.
- Khi downstream subscriber cancel, release DataBuffers/connectors phù hợp; không đo “success” chỉ vì response headers là 200.

### 20.3. Không gộp file streaming với JSON lookup

Nếu chung metric `http.client.requests` có cả JSON GET 20 ms và file download 300 s, p95/p99 gộp không đại diện riêng cái nào. Nhãn `downstream/operation` low-cardinality giúp tách distributions. Khi cần, thêm full-transfer duration riêng và byte throughput.

### 20.4. Response compression có thể gây sai lệch quan sát

Một gzip response nhỏ trên wire nhưng decompress ra JSON rất lớn có thể chuyển bottleneck từ network sang CPU/memory/codec; thời gian TLS handshake không đổi đáng kể nhưng full operation p95 tăng. Test với compression on/off và actual decoded byte cap; không chỉ dựa vào Content-Length header (thường là compressed bytes hoặc vắng).

## 21. Các nguyên nhân kết nối phải tạo lại

| Tác nhân | TCP mới? | TLS mới? | Cần xác minh |
|---|---|---|---|
| Server/ALB idle timeout | Có khi request tiếp | Có cho HTTPS | Idle close logs, source port, handshake |
| Client pool max idle | Có | Có | Eviction policy |
| Client max lifetime/TTL | Có | Có | Connection aging |
| DNS host/IP đổi | Có thể | Có nếu endpoint khác/new socket | Resolver/route changes |
| TLS credential rotation | Có thể cần | Có | SSLContext/key material reload |
| Proxy route/credential đổi | Có | Có thể thêm tunnel TLS | Proxy connection logs |
| HTTP/2 GOAWAY | Có thể | Có trên replacement | GOAWAY/transport logs |
| HTTP2 stream concurrency reached | Có thể mở thêm conn hoặc queue | Có nếu new | H2 settings/pool |
| Network reset | Có sau failure | Có khi reconnect | TCP reset/timeout |
| Request body chưa được consume | Có thể gây pool starvation/new conn | Có khi new | Body lifecycle |
| Tắt client/đóng pool | Có | Có | Lifecycle |
| Một URI host khác | Thường có route riêng | Có cho HTTPS | Origin rules |
| Retry do HTTP 503 | Không nhất thiết | Không nhất thiết | Same/new connection per retry |

### 21.1. Không dùng Cookie/token chung để “tối ưu” TLS reuse

Một HTTP connection có thể chứa user-specific authentication ở cấp request, nhưng **CookieStore**, proxy credentials hoặc mTLS client identity cần được partition theo đúng principal/tenant/route. Không cố kết nối nóng bằng cách forward cookie của user A sang user B hoặc reuse client TLS identity giữa tenants không tương thích.

### 21.2. TLS handshake mỗi request có thể chỉ là triệu chứng

Nếu debug thấy gần như mỗi GET có handshake mới, có thể do:

- App tạo `HttpClient` mới mỗi request.
- `Connection: close` từ server hoặc intermediate proxy.
- Không đọc/đóng response body đúng.
- Idle TTL quá ngắn so request interval.
- Proxy/load balancer policy đóng connections.
- Pool max lifetime quá thấp.
- Mismatched origin/route/credential context.
- Transport bug/version/lifecycle.
- Load test generator tạo một client mỗi iteration.

Cần giải quyết nguyên nhân trước khi “giảm bảo mật TLS” hoặc tăng pool size ngẫu nhiên.

## 22. Các chỉ số cần theo dõi trong production

Dữ liệu theo **downstream và operation**, không gom mọi hosts.

| Metrics | Đơn vị | Giúp phát hiện |
|---|---|---|
| `http.client.requests` count/rate | calls / req/s | Tổng HTTP attempts |
| HTTP client p50/p95/p99 | ms/s | Tail latency |
| Logical outbound operation duration | ms/s | Retry/backoff/validation |
| New TCP connections | connections/s | Churn |
| Active/idle/pending connections | count | Pool saturation |
| Pool acquire latency p95/p99 | ms | Client-side wait |
| TLS full handshakes | events/s | Cold setup cost |
| TLS resumed handshakes | events/s | Session resumption effectiveness |
| TLS handshake failures | events/s | Cert/trust/negotiation issues |
| TLS handshake duration | ms | Chỉ khi đo đúng phase |
| HTTP protocol | H1/H2 | So sánh topologies |
| Retry attempts/backoff | count/ms | Amplification |
| DNS lookup duration/failures | ms/count | Resolver/caching issues |
| Connect duration/failures | ms/count | Network path |
| Response headers/body duration | ms | Server vs transfer |
| Decoded response bytes | bytes | Payload overhead |
| Breaker/bulkhead rejects | count | No-HTTP failures |
| JVM GC/CPU | %/pause | Classloading/decoder/client CPU |

**Không phải mọi client cung cấp toàn bộ metrics mặc định.** JDK HttpClient không tự xuất all TLS phase metrics vào Spring Actuator. Apache HC5, Reactor Netty và TLS terminator có APIs/events khác nhau; đo bằng nguồn có sẵn hoặc instrument testbed chuyên dụng thay vì tạo tên metrics giả.

### 22.1. Spring Boot 3.3 HTTP observation

Với auto-configured `RestClient.Builder`/`WebClient.Builder` và Actuator/Micrometer, có thể thấy HTTP client observation meter `http.client.requests`. Nó đo HTTP exchange theo observation boundary đã định nghĩa, **không mặc nhiên là riêng TLS handshake duration**.

### 22.2. Prometheus p95/p99 theo client hostname

Khi bật classic percentile histogram cho timer tương ứng, PromQL minh họa:

```promql
histogram_quantile(
  0.95,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

```promql
histogram_quantile(
  0.99,
  sum by (client_name, le) (
    rate(http_client_requests_seconds_bucket[5m])
  )
)
```

Nhãn `client_name` từ Spring HTTP client observation convention thường đại diện hostname; tên/nhãn exported thực có thể khác theo Micrometer/Prometheus version. Nếu cần logical downstream (inventory/pricing/payment), dùng low-cardinality trusted tag/config thay vì raw dynamic hostname. Các query **không tách được phần TLS** nếu HTTP timer chỉ có tổng exchange duration.

### 22.3. Handshake ratio và success-only bias

Một dashboard chỉ tính TLS handshake thành công sẽ bỏ qua handshake timeout/PKIX failures. Nếu server bị cert mismatch, p95 của các successful HTTP requests có thể trông tốt vì failures không có HTTP status 200. Theo dõi handshake **attempts, failures và timeout**, cùng logical operation errors. Không tự tạo status 503 cho TLS failure trước HTTP response.

## 23. Playbook chẩn đoán request đầu hoặc p99 đột ngột tăng

Khi ứng dụng báo “HTTP client lần đầu rất chậm”:

1. **Xác định kiểu first call**: first process, new client, new origin hay reconnect sau idle?
2. **Định nghĩa stopwatch**: từ trước gọi port, trước `HttpClient.send()`, tới headers, hay đọc xong body?
3. **Kiểm method/status/body bytes**: GET nhỏ hay file download, có redirects không?
4. **Kiểm HTTP protocol**: H1/H2 có như mong đợi? H2 ALPN negotiated hay fallback H1?
5. **Kiểm DNS**: có cache miss, resolution/IPv6 fallback, IP rotation?
6. **Kiểm TCP**: có new connect, connection reset, connect timeout, firewall/NAT?
7. **Kiểm proxy**: HTTPS CONNECT/407/TLS inspection/same route?
8. **Kiểm TLS debug/certs**: full/resumed/no handshake theo evidence, session tickets/trust failures?
9. **Kiểm source port/connection ID** từ test/server/transport logs để chứng minh reuse.
10. **Kiểm client lifecycle**: có tạo client/SSLContext/connector cho mỗi request không?
11. **Kiểm body lifecycle**: stream/DataBuffer có được consume/close/release không?
12. **Kiểm idle/max-lifetime policy**: client/server/proxy TTL không khớp?
13. **Kiểm pool acquire**: queue khi burst, leased/pending, concurrency quota?
14. **Kiểm server cold side**: application DB/cache/JIT, TTFB và server spans.
15. **Kiểm retry**: có 429/503/backoff làm logical latency cao hơn attempt không?
16. **Kiểm cancellation/deadline**: kết thúc do HTTP request timeout hay overall operation?
17. **Kiểm bảo mật**: cert rotation, SNI/SAN, mTLS, truststore, proxy identity?
18. **So cold/warm populations**: đủ samples, same server payload/route, no overloaded generator.
19. **Thử mitigation một thay đổi**: reuse client, adjust TTL, fix body close, pool/bulkhead, không tắt TLS.
20. **Đo lại**: p50/p95/p99, handshake/connect ratio, new connections, errors, CPU, memory.
21. **Ghi kết luận với evidence**: “new TCP + full TLS occurred at t=…” tốt hơn “TLS có vẻ chậm”.

### 23.1. Bảng triệu chứng, giả thuyết và phép kiểm chứng

| Triệu chứng | Giả thuyết cần kiểm | Bằng chứng/test |
|---|---|---|
| Chỉ request 0 chậm, các request sau nhanh | JVM/Jackson lazy init, DNS/TCP/TLS setup | Process cold trials, separate phase instrumentation |
| Mỗi request chậm như lần đầu | Không reuse connection hoặc server luôn chậm | TCP source ports, handshake count, response body cleanup |
| Request sau idle 30 giây chậm | Server/proxy/client idle close | Idle TTL matrix, connection-close logs |
| Gọi lần hai nhanh dù TCP mới | TLS session resumption hoặc server cache | Confirm new socket + TLS session evidence |
| H2 concurrency cao p99 tăng | Stream cap, flow control, TCP loss | Active streams, GOAWAY, flow metrics |
| H1 pool pending tăng | maxConnPerRoute thấp hoặc slow body | Pool lease/pending, body completion |
| TLS handshake failures tăng | Truststore/cert/SNI/proxy rotation | PKIX errors, handshake logs, certificate chain |
| TLS resumed rate thấp sau deploy | Session cache/ticket or context changes | JSSE session/terminator events |
| p95 response tốt, checkout p95 xấu | Retry backoff, app queue, decode | Logical span vs HTTP attempt span |
| HTTP 503 giảm nhưng timeouts tăng | Server overload hoặc retry path | 429/503, network phases, client deadline |
| Direct curl nhanh, Java chậm | Khác TLS backend, DNS, protocol, proxy, client init | Align test settings and endpoint |
| 0 HTTP errors nhưng nhiều logical failures | Circuit breaker OPEN/reject | Logical rejects + breaker states |
| Có nhiều new connections và CPU tăng | Pool churn/TLS handshake storm | Connection lifecycle and CPU profile |
| Sau thay chứng chỉ request đầu chậm | Validation/session resumption changes | Test new TLS handshakes, trust context |

### 23.2. Khi nào cần instrument TLS thật?

- Khi chi phí cold connection là phần lớn latency và bạn cần chứng minh cách cải thiện.
- Khi p99 tăng theo handshake rate/new TCP connections.
- Khi phải phân biệt full vs resumed TLS để tối ưu cache/termination.
- Khi có TLS handshake failures/certificate rotation hoặc mTLS bottleneck.
- Khi có proxy/ALB gây thiết lập phiên không mong muốn.

Nếu hệ thống chỉ có 10 req/ngày, TLS 120 ms có thể hợp lý; tối ưu pool có thể tốn chi phí hơn lợi ích. Đánh giá theo traffic, SLO, risk và complexity.

## 24. Load test: cold-start benchmark khác steady-state throughput

Một HTTP load generator cũng có HTTP client pool và TLS connection reuse của riêng nó; **cách cấu hình generator ảnh hưởng kết quả**.

### 24.1. Closed-loop và open-loop

**Closed-loop:** Mỗi worker gửi request, chờ response rồi mới gửi request tiếp. Khi server chậm, generator tự giảm arrival rate, có thể che queueing và tail latency dưới tải.

**Open-loop:** Generator phát traffic theo target arrival rate bất chấp thời gian response (trong resource budget), thích hợp mô phỏng burst/overload và phát hiện coordinated omission. Nhưng cần quản lý số in-flight requests/queues và giới hạn tải an toàn.

Một benchmark hiển thị p99=100 ms ở closed-loop không chứng minh p99 vẫn 100 ms ở 1.000 req/s open-loop. Sử dụng công cụ/harness ghi đủ scheduled-vs-observed timings khi phân tích coordinated omission.

### 24.2. Warm-up cần được mô tả, không chỉ loại bỏ âm thầm

Hai chế độ báo cáo:

- **Startup/cold p50/p95/p99:** traffic ngay sau deploy/horizontal scale up, bao gồm first handshake/JVM warm.
- **Steady-state p50/p95/p99:** sau warm-up, cùng clients/pool ổn định.

Nếu user request đầu sau deployment rất chậm, không thể báo chỉ steady-state đẹp rồi coi vấn đề không tồn tại. Trái lại, không dùng first-call overhead để đánh giá throughput của pool đã nóng mà không mô tả mẫu.

### 24.3. Concurrency ramp có thể gây TLS thundering herd

Khi 1.000 virtual users cùng gửi GET lần đầu tới một upstream:

- Pool mở nhiều new TCP connections nếu capacity cho phép.
- CPU TLS của client/server và network RTT tăng đồng thời.
- Queue pending acquire phát sinh nếu pool giới hạn.
- Proxy/ALB có thể throttle/tăng latency.
- Retry trên handshake/503 có thể khuếch đại tải.

Để test thực tế, dùng ramp-up có kiểm soát, budget max connections/inflight, theo dõi client CPU, server CPU, TLS termination metrics, network route và upstream quota. **Không** giải quyết bằng unlimited pool hoặc trust-all TLS.

### 24.4. Đo error rate với latency

Một service timeout sau 2 giây có thể khiến success-only p99 trông giảm vì slow calls bị loại. Báo:

- Attempt success/error counts.
- HTTP 4xx/429/5xx, transport/TLS failures.
- Timeout/cancel/retry rate.
- p50/p95/p99 cho all attempts và success-only nếu cần.
- Logical operation p95/p99 (gồm retries/backoff).
- Throughput achieved và requested load.
- Pool pending/inflight, new TCP connections, handshake count.

Một load test có “1000 req/s” trên dashboard nhưng 30% failures không nên được gọi throughput thành công 1000 req/s.

## 25. Case study: Inventory 100 ms rồi 25 ms, Payment 3 giây

### 25.1. Bối cảnh

OrderService gọi:

- **Inventory GET**: response JSON nhỏ, đọc nhiều lần, service-authenticated HTTPS.
- **Pricing POST quote**: response JSON, có rate quota và retries bounded theo contract.
- **Payment POST charge**: side effect, mTLS, không tự retry sau unknown outcome.
- **Reporting GET**: file streaming lớn, ít calls, deadline dài.

Một dashboard gộp cho thấy p95 outbound 110 ms, nhưng Payment p99 là 4 giây. Một kỹ sư đề xuất “warm tất cả connections mỗi 10 giây”, một người khác muốn buộc TLS 1.2 vì handshake có vẻ “nhanh hơn” trong một lần thử.

### 25.2. Dữ liệu minh họa đo được từ testbed (giả lập)

| Dependency/operation | First request | Hot connection p50 | Hot p95 | New TCP/s | TLS evidence |
|---|---:|---:|---:|---:|---|
| Inventory GET | 220 ms | 25 ms | 40 ms | 1 | Mostly reusable; cold TLS full |
| Pricing quote | 260 ms | 115 ms | 460 ms | 3 | Some reconnects; retries/429 |
| Payment charge | 350 ms | 260 ms | 2.800 ms | 0,2 | mTLS, tail from upstream/deadline |
| Reporting file | 190 ms TTFB | 2 s full body | 60 s full transfer | 0,01 | Streaming duration dominates |

Những số trên là **dữ liệu giả lập để luyện phân tích**, không phải chuẩn Java, Spring hoặc đối tác nào.

### 25.3. Phân tích từng vấn đề

**Inventory:** First 220 ms vs hot 25 ms rất đáng điều tra; cần phân rã DNS/TCP/TLS/JVM. Tần suất requests cao cho phép reuse; tối ưu hợp lý là giữ client/pool, đọc body xong, điều chỉnh idle TTL phù hợp. Không gọi 195 ms chênh lệch là handshake time khi chưa xác minh.

**Pricing:** Hot p95 còn 460 ms, nên chỉ tối ưu TLS handshakes không đủ; kiểm 429/retries, quota, pool pending và upstream response. Nếu quote POST có side effects, không tăng retry để “hạ p99” bừa.

**Payment:** Full TLS/mTLS có thể thêm latency ở new connection, nhưng hot p95 2,8 s cho thấy phần lớn tail không giải thích bởi handshake đơn thuần. Một timeout sau gửi POST có remote outcome unknown; không replay charge với key mới.

**Reporting:** 190 ms tới first byte là “nhanh” nhưng full transfer dài; nếu chỉ instrument TTFB, dashboard sẽ che disk/network throughput. Đo body completion/checksum và bounded memory riêng.

### 25.4. Chiến lược xử lý đúng thứ tự

1. Xác minh HTTP client/connection reuse và phase timing cho Inventory bằng testbed.
2. Xem failure/retry/429 và concurrency budget của Pricing.
3. Theo dõi Payment unknown outcomes, mTLS negotiation và downstream server spans; ưu tiên safety.
4. Tách Reporting streaming timer khỏi small JSON metrics.
5. Thử một thay đổi pool/idle timeout tại một thời điểm và so before/after trong cùng load.
6. Không chủ động gửi synthetic Payment POST để “giữ TLS ấm”; có side effects/quota/security.
7. Sau thay đổi, báo cả throughput, errors, p50/p95/p99, handshake ratio và connection count.

### 25.5. Sơ đồ quyết định vận hành

```mermaid
flowchart TD
    A["Request đầu hoặc p99 chậm"] --> B{"Có new TCP connection?"}
    B -->|"Không"| C["Pool wait / server / body / decode / retry"]
    B -->|"Có"| D{"Có TLS handshake evidence?"}
    D -->|"Không rõ"| E["Bổ sung JSSE/terminator/network instrumentation"]
    D -->|"Có"| F{"Full hay resumed?"}
    F -->|"Full"| G["Session/ticket/TLS policy + network RTT"]
    F -->|"Resumed"| H["Measure remaining TCP/proxy/server path"]
    E --> I["Re-run controlled benchmark"]
    G --> I
    H --> I
    C --> I
    I --> J["Compare samples, errors, tail and SLO"]
```

**Không có phép thử nào trong sơ đồ cho phép bỏ certificate validation**. Phải giữ cùng mức bảo mật ở baseline và optimized path.

## 26. Ma trận kiểm thử tính đúng của hiệu năng connection/TLS

| ID | Tình huống | Setup | Điều cần xác minh |
|---|---|---|---|
| P01 | JVM cold first GET | Fresh process | Chênh total end-to-end; không kết luận TLS-only |
| P02 | Same client immediate GET | Two GETs sequential | Body hoàn tất; connection evidence |
| P03 | New HttpClient mỗi request | Separate instances | Extra init/churn; không tự cho full TLS |
| P04 | HTTP/1.1 forced close | Server sends Connection: close | New TCP next request |
| P05 | Idle TTL shorter than gap | Wait beyond controlled TTL | Reconnect và latency distribution |
| P06 | Proxy closes idle | Proxy harness | Reconnection even if client pool idle |
| P07 | TLS session ticket accepted | Test TLS terminator | New TCP + resumed handshake |
| P08 | TLS session ticket rejected | Server policy/test mode | New TCP + full handshake |
| P09 | TLS 1.2 full vs TLS 1.3 full | Controlled protocol | RTT and security policy |
| P10 | TLS handshake cert invalid | Test truststore missing cert | Fail closed, no HTTP status fake |
| P11 | Hostname SAN mismatch | Test cert wrong SAN | SSL handshake/verification fail |
| P12 | mTLS missing client cert | Test server requires mTLS | Auth/TLS failure |
| P13 | Cert rotation | Switch test cert/CA | Policy and connection reload behavior |
| P14 | HTTP/2 ALPN | H2-enabled test server | Negotiated H2 actually used |
| P15 | H2 GOAWAY | Controlled server sends GOAWAY | Reconnect/stream retries with limits |
| P16 | H2 many concurrent streams | Stream concurrency limit | Queue and throughput measurement |
| P17 | H1 pool max=2 | 10 concurrent slow GETs | Pending acquire and deadline |
| P18 | H1 pool max=20 | Same workload | New conn/handshakes vs queue |
| P19 | Response body ignored | Stream not consumed | Pool pressure/leak regression |
| P20 | Response body consumed | Draining/closing | No leaked resource, reuse possible |
| P21 | Slow response headers | Server delays first byte | TTFB/response timeout classification |
| P22 | Slow streaming body | Headers fast, chunks slow | Full-body vs headers latency |
| P23 | JSON decode CPU heavy | Large valid payload | Decoder vs TLS setup distinguish |
| P24 | Compressed response | gzip small wire/large decode | CPU and memory budget |
| P25 | DNS cache miss/hit | Controlled resolver | Correct DNS attribution |
| P26 | IPv6 fail, IPv4 fallback | Controlled networking | Connect path latency |
| P27 | Proxy CONNECT | Test forward proxy | Tunnel/auth overhead |
| P28 | Redirect new origin | 302 to allowlisted host | Second TLS origin, no credential leak |
| P29 | Status 503 then 200 | Retry policy | Two HTTP attempts, one logical call |
| P30 | Payment POST timeout after body | Simulated remote commit | No blind replay; reconcile |
| P31 | Circuit breaker OPEN | Logical call rejected | No HTTP/TLS attempt |
| P32 | Server-side cache cold | Same client TCP hot | Server TTFB long despite no TLS |
| P33 | Client CPU throttled | Fixed server | TLS/decoder CPU influence |
| P34 | Many simultaneous cold calls | Ramp load | Handshake storm/CPU/pool behavior |
| P35 | No traffic after idle | Idle connection eviction | No data vs slow reconnect |
| P36 | Metric output | Prometheus/Actuator | p95 HTTP not mislabeled TLS phase |
| P37 | TLS debug disabled in prod | Logging config review | No sensitive verbose logs |
| P38 | Test endpoint has real cert trust | HTTPS loopback | No trust-all shortcuts |

### 26.1. Assertions bắt buộc của functional/performance tests

Không chỉ `elapsedMs < threshold` vì môi trường CI có thể nhiễu. Cần thêm asserts **deterministic behavior**:

- HTTP request count chính xác theo scenario.
- Request method, URI, TLS hostname/trust và payload đúng.
- Response body được consume/closed.
- Không có hung threads/connections sau test.
- Expected new socket/reuse events quan sát được khi harness kiểm soát.
- Full/resumed handshake classification có evidence.
- Không thêm retries ngoài budget.
- Không phát token/PII/TLS secret trong logs.
- Không dùng protocol yếu hoặc disable verification để đạt performance target.

### 26.2. Performance SLA threshold cần tách CI và môi trường có kiểm soát

Một `assertTrue(firstCallMillis < 100)` trên laptop/CI shared runner sẽ flaky. Thay bằng:

- **Functional CI:** tests đảm bảo configuration/reuse/lifecycle/error classification.
- **Controlled perf lab:** measure distributions, confidence intervals và regressions với stabilized load/network.
- **Staging soak/load:** verify pool resource pressure, retry rate, tail latency, error budget.
- **Production monitoring:** p95/p99 per downstream, cold reconnect ratio, TLS failures và SLO.

### 26.3. Chạy thử nghiệm không đồng nghĩa QA học thuật

Các snippets bài này là minh họa, không có lệnh test/build nào chạy trong bước viết nội dung. Khi triển khai thực hành, cần cung cấp test keystores/fixture, test dependencies và sandbox hạ tầng đúng theo security policy; kiểm chứng bằng chạy tests là việc của project thực hành, còn Content QA của pipeline đào tạo là STEP 6.

## 27. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| “Request 1 – Request 2 = TLS handshake time” | Gộp JVM, DNS, TCP, server warm, cache | Đo phase và TLS evidence |
| Gọi new HttpClient mỗi request | Pool churn, setup overhead | Reuse client theo lifecycle |
| Một singleton client có nghĩa một socket duy nhất | Hiểu sai concurrency/pool | Đo connections/streams thực |
| Nhầm new TCP resumed TLS với hot connection | Tính sai số handshake | Phân biệt socket reuse và session resumption |
| Nhầm TLS 1.3 = 0-RTT | Sai giao thức/bảo mật | 0-RTT riêng, kiểm support/replay policy |
| Buộc TLS 1.2 để “nhanh” dựa trên một sample | Có thể giảm bảo mật/sai kết luận | So có kiểm soát và giữ TLS security baseline |
| Tắt certificate validation/hostname verification | Credential interception, MITM | Truststore/SAN/CA đúng |
| Dùng permissive TrustManager trong test | Che PKIX bugs | Test CA/cert đúng SAN |
| Tự gắn HTTP `Connection: close` từ JDK request | Restricted header/behavior sai | Server-driven close trong harness |
| Không consume/close response stream | Pool leak, missed reuse | Drain/close đúng lifecycle |
| Xem HTTP status 200 là response body hoàn tất | Sai với streaming | Đo full-body consumption |
| Gọi `block()` trên Reactor event loop | Block/throttle event loop | Reactive operators hoặc đúng boundary |
| Đo WebClient Mono trước subscribe | Timer chỉ đo publisher creation | Đo subscription→terminal |
| Dùng một HTTP stopwatch để đo DNS/TLS riêng | Không có phase evidence | JSSE/TLS terminator/packet captures |
| Log raw TLS/headers ở production | Lộ host/certs/secrets, log bloat | Diagnostics cục bộ, redacted |
| Lấy trung bình p95 của cold+hot | Percentile aggregation sai | Tính lại từ samples/hist buckets |
| Tính p99 từ 5 requests | Nhiễu, gần maximum | Tăng samples, hiển thị count |
| Lọc bỏ lỗi timeout khỏi latency | p99 thành đẹp giả | Đo failures/logical outcomes |
| Đo chỉ warm rồi tuyên bố first call cũng nhanh | Bỏ cold-start experience | Dashboard cold và steady riêng |
| Tạo mỗi request là một TLS handshake | Tốn CPU/RTT | Client+connection reuse |
| Giữ idle sockets vô hạn | FD/NAT/resource cost, rotation khó | TTL/idle phù hợp |
| Chỉnh idle timeout thấp bất thường | New connection/handshake storm | So request intervals và upstream TTL |
| Tăng pool vô hạn khi p99 cao | Upstream overload/concurrency leak | Đo pending, quota, bulkhead |
| Coi connect timeout là TLS handshake timeout | Sai phạm vi timeout | Ghi boundary từng timeout |
| Coi Java HttpClient HTTP_2 preference là negotiated H2 | Báo nhầm protocol | Kiểm `HttpResponse.version()` |
| HTTP/2 socket ít nên tải thấp | Quên multiplexed streams | Đo active streams/requests |
| Warm connection luôn nhanh | Bỏ server slowness/GC/body | Đo TTFB/full-body/decoder |
| curl time_appconnect là handshake duration tuyệt đối | Cumulative timing, proxy | Phân rã có kiểm soát |
| Curl nhanh nên Java client “bug” | Stack/protocol/DNS khác nhau | Align configuration/topology |
| Retry mọi IOException trên Payment POST | Double side effects | Idempotency/reconciliation |
| Gắn user token vào global default headers | Cross-user credential leak | Per-request scoped auth |
| Dùng một CookieManager cho nhiều users | Cross-tenant session leak | Partition session state |
| Circuit breaker OPEN nhưng 0 HTTP errors = healthy | No network requests, logical failures | Đo rejects/operation failures |
| Benchmark với production credentials | Privacy/side effects/quota | Local test server/sandbox |
| Chỉ đo average latency | Che tail p95/p99 | Distributions và sample count |

## 28. Bảng quyết định tối ưu theo bottleneck thật

| Bằng chứng đo được | Hướng tối ưu có thể thử | Điều cần tránh |
|---|---|---|
| New TCP/TLS cho gần như mọi call | Reuse client, sửa body close, điều chỉnh idle/lifetime | Tắt TLS |
| DNS lookup nhiều/latency cao | Resolver/DNS cache policy, stable discovery | Pin IP tùy tiện, bỏ DNS rotation |
| Pool pending acquire p99 cao | Bounded pool sizing, bulkhead, giảm body hold time | Unlimited connections |
| TLS full handshake CPU cao khi cold burst | Ramp-up, giảm churn, resumption theo stack policy | 0-RTT với side-effect POST |
| TLS failed sau cert rotation | Truststore/CA/SAN/mTLS reload workflow | Trust-all manager |
| Hot connection p99 cao, handshake ít | Server latency, DB, rate quota, GC, body | Tăng SSL session cache vô căn cứ |
| HTTP/1.1 throughput bị pool chặn | Tune per-route pool, xem H2 nếu supported | Assume H2 always faster |
| HTTP/2 streams queue/GOAWAY | Tune connector/protocol, server limits | Tăng sockets không đo |
| Response body download lâu | Streaming, compression, bytes throughput | Gộp body latency vào TLS |
| Retry/backoff kéo dài logical p99 | Retry predicate, budget, jitter, quota | Retry mọi 503 nhiều tầng |
| Idle reconnect sau 30 giây | Align client/server/proxy idle policies | Keep forever bất chấp resource cost |
| Payment timeout sau POST | Reconcile remote state/idempotency | Blind replay charge |
| Startup first request chậm do JVM | App lifecycle warm-up/readiness nếu SLO cần | Gán toàn bộ vào TLS |
| Load test p99 đẹp nhưng actual p99 xấu | Check closed-loop/coordinated omission | Chỉ nhìn throughput achieved |
| One downstream p99 cao | Tách metrics per dependency/operation | Average all client latencies |

**Thứ tự ưu tiên:** bảo đảm tính đúng và bảo mật → xác định measurement boundary → tách bottleneck → điều chỉnh policy/lifecycle → đo lại → bảo vệ bằng test và SLO. Không tối ưu bằng “mẹo” làm sai identity, TLS trust hoặc HTTP idempotency.

## 29. Bài tập thực hành có hướng dẫn

### Bài tập A — First call, hot connection và reconnect

**Mục tiêu:** Phân biệt 3 trạng thái với Java 21.

1. Dùng local HTTPS test server có chứng chỉ SAN và client truststore đúng (như phần 17).
2. Tạo một `HttpClient`, gửi GET 1, GET 2 ngay sau khi đọc body và đóng response đúng cách.
3. Thu `System.nanoTime()` duration, HTTP version, request count và remote source port.
4. Thử server gửi `Connection: close` rồi lặp GET 3 để có new TCP connection.
5. Thu TLS handshake diagnostics để phân biệt resumed/full nếu server/client hỗ trợ.
6. Báo cáo: endpoint/HTTP version/TLS version, status, body bytes, durations, ports, handshake classification và bằng chứng.

**Tiêu chí đạt:** Không gọi GET 2 “TLS resumed” nếu nó dùng lại **cùng socket**. Không gọi GET 3 “full TLS” nếu chỉ chứng minh có new socket nhưng chưa có TLS evidence.

### Bài tập B — RestClient connection pool và idle eviction

**Mục tiêu:** So pool wait với network time.

1. Dùng Spring Boot 3.3 RestClient + Apache HC5 per-route max 2 trên local slow HTTP test server.
2. Gửi đồng thời 10 GETs mỗi response giữ body ~200 ms.
3. Đo total latency, request count, pool pending acquisition/leased nếu engine có instrumentation.
4. Thử max per-route 8 (giữ những tham số khác cố định).
5. So request throughput, p95, new TCP connections và CPU, không chỉ latency trung bình.
6. Trả về bảng kết luận “pool wait có/không bottleneck” kèm số liệu.

**Tiêu chí đạt:** Không mặc định pool lớn luôn tốt; nếu server chậm/quota giới hạn, tăng pool có thể làm tail không tốt hơn hoặc lỗi tăng.

### Bài tập C — WebClient và full body

**Mục tiêu:** Không nhầm response headers với full transfer.

1. Dùng `WebClient` nhận stream phản hồi từ local test server trả headers ngay nhưng gửi body chậm.
2. Đo event khi headers tới và khi Flux/Mono hoàn tất.
3. Dùng `StepVerifier` kiểm completion và cancellation.
4. Đảm bảo DataBuffer/connection được release khi cancel.
5. So p95 body consumption với p95 HTTP observation theo actual client instrumentation.

**Tiêu chí đạt:** Mô tả rõ Timer nào đo headers, Timer nào đo toàn body. Không đo thời gian tạo `Mono` rồi gắn nhãn “HTTP latency”.

### Bài tập D — TLS không được trade off thành insecure performance

**Mục tiêu:** Kiểm TLS trust đồng thời đánh giá handshake.

1. Server local dùng certificate hợp lệ theo test truststore.
2. Client với đúng truststore: success.
3. Client không tin CA hoặc hostname SAN sai: SSL verification fails.
4. Kiểm failed TLS handshake không có HTTP response code giả.
5. Nếu bật JSSE debug, giữ output trong môi trường test bảo vệ, dừng debug khi xong.
6. Không viết trust-all manager, không disable hostname verification.

**Tiêu chí đạt:** Test không dùng workaround insecure để làm latency tốt hơn; kết luận có evidence từ cert/handshake.

## 30. Checklist triển khai, đo và review

- [ ] Phân biệt rõ first JVM call, first client instance, first origin và reconnect.
- [ ] Không gọi chênh cold/hot duration là TLS handshake time.
- [ ] Tách TCP reuse, TLS full handshake và TLS session resumption.
- [ ] Biết TLS 1.2 full handshake và TLS 1.3 full handshake khác RTT điển hình.
- [ ] Không giả định 0-RTT được bật hoặc an toàn cho POST.
- [ ] Có chứng cứ protocol negotiated HTTP/1.1 hoặc HTTP/2.
- [ ] Ghi HTTP response status, size và body-consumption boundary.
- [ ] JDK HttpClient được reuse và đóng theo application lifecycle.
- [ ] Không tạo RestClient/WebClient/SSLContext/connection pool mỗi request.
- [ ] Apache HC5 có giới hạn total/per-route và pool acquire timeout.
- [ ] Reactor Netty có giới hạn connections/pending, max idle/lifetime hợp lý.
- [ ] Không trộn mTLS identities hoặc user session/cookie stores sai scope.
- [ ] Response bodies/streams/DataBuffers được tiêu thụ/close/release.
- [ ] Không assume server/proxy luôn giữ idle socket.
- [ ] Ghi nhận DNS cache, IPv4/IPv6, proxy CONNECT và redirect chain.
- [ ] TLS cert/SAN/hostname verification và mTLS policy giữ nguyên.
- [ ] Không dùng trust-all manager/disable TLS để tối ưu.
- [ ] Có test chứng minh socket reuse hoặc reconnect trong controlled harness.
- [ ] Chỉ kết luận full/resumed TLS khi có handshake/session evidence.
- [ ] Khi cần, dùng JSSE debug/JFR/terminator logs trong môi trường cho phép.
- [ ] Không ghi secrets hoặc verbose TLS logs đại trà ở production.
- [ ] Phân biệt pool wait, connect, TLS, response headers, full body và decode.
- [ ] Connect timeout không bị gọi nhầm handshake deadline.
- [ ] Có overall operation deadline gồm retries/backoffs và cancellation.
- [ ] Không retry blind POST có side effects, nhất là payment.
- [ ] Có per-downstream/operation metrics và error taxonomy rõ.
- [ ] Có p50/p95/p99 với sample count và same measurement boundary.
- [ ] Cold process và warm steady-state được báo riêng khi SLO cần.
- [ ] Percentiles không bị cộng/trung bình sai giữa nhiều instances/populations.
- [ ] Không lọc bỏ timeouts khỏi số liệu rồi báo hiệu năng đẹp.
- [ ] Có metrics connections active/idle/pending, new TCP, TLS attempts khi hỗ trợ.
- [ ] Có retry/circuit-breaker/bulkhead observations để tránh “no HTTP = healthy”.
- [ ] Benchmark giữ method/body/status, DNS/proxy/TLS and load cố định.
- [ ] Kiểm traffic quota/sandbox, không stress production hoặc Payment thật.
- [ ] Có test request count, connection lifecycle, forced idle close và cert mismatch.
- [ ] Khi chỉnh pool/idle timeout, đo trước/sau cùng điều kiện.
- [ ] Dùng nguồn official docs và verify client version/runtime behavior.
- [ ] Nội dung kiến thức được ghi; Content QA học thuật là bước pipeline khác.

## 31. Câu hỏi tự kiểm tra

1. “First HTTP call” có ít nhất những nghĩa khác nhau nào?
2. Vì sao lời gọi đầu thường chậm hơn lời gọi thứ hai?
3. Có thể khẳng định `T_first - T_second = T_TLS_handshake` không? Vì sao?
4. Reuse TCP+TLS connection khác TLS session resumption như thế nào?
5. TLS session resumption có mở TCP connection mới không?
6. TLS 1.3 full handshake thường cần bao nhiêu RTT theo mô hình giản lược?
7. TLS 1.2 full handshake thường cần bao nhiêu RTT theo mô hình giản lược?
8. Vì sao không tự mặc định Java 21 JDK HttpClient gửi 0-RTT?
9. 0-RTT có rủi ro gì với Payment POST?
10. mTLS client certificate có tác động gì tới handshake?
11. JVM class initialization/JIT/codec startup có thể che lỗi quy kết TLS ra sao?
12. DNS cache hit có chứng minh TCP connection hot không?
13. Một TCP socket hot có thể có upstream response chậm không?
14. Proxy CONNECT thêm những bước gì trước TLS origin?
15. Vì sao không dùng permissive TrustManager để đo “TLS nhanh”?
16. HTTP/1.1 keep-alive cần điều kiện gì để reuse connection?
17. Response stream chưa đọc/đóng có thể gây điều gì với pool?
18. Dùng JDK BodyHandlers.discarding() khác ofInputStream() thế nào?
19. HTTP/2 multiplexing có tạo TLS handshake riêng cho từng stream không?
20. HTTP/2 vẫn có TCP head-of-line blocking ở tầng nào?
21. Cấu hình `version(HTTP_2)` của JDK có đảm bảo H2 không?
22. Có cách nào kiểm protocol response thực tế trong JDK HttpClient?
23. Một HttpClient instance có thể mở nhiều TCP connections không?
24. Khi nào một socket idle bị server/proxy đóng?
25. Làm sao chứng minh TCP reuse trong local H1 testbed?
26. Vì sao cùng remote port không đủ chứng minh handshake full/resumed?
27. Những công cụ nào có thể ghi bằng chứng TLS handshake thật?
28. Vì sao không bật JSSE debug rộng rãi trong production?
29. JFR TLS event và HTTP timer khác nhau ở phạm vi đo nào?
30. Client connect timeout có giống TLS handshake timeout không?
31. Pool acquire timeout và TCP connect timeout khác nhau gì?
32. WebClient Mono được tạo có đồng nghĩa request được gửi không?
33. Tại sao không gọi `block()` trên Reactor event loop?
34. Reactor Netty maxIdleTime quá thấp ảnh hưởng latency ra sao?
35. RestClient với Apache HC5 cần config pool ở lớp nào?
36. Cách đóng Apache CloseableHttpClient/ConnectionProvider nên theo lifecycle nào?
37. Một p99 5 phút với 8 requests có đáng tin như 20.000 requests không?
38. Vì sao p95 full response khác p95 time-to-headers?
39. Retry backoff có thuộc HTTP attempt latency hay logical operation latency?
40. Circuit breaker OPEN có thể khiến HTTP request rate về zero nhưng ứng dụng vẫn lỗi không?
41. Công thức Little's Law áp dụng và giới hạn với HTTP/2 như thế nào?
42. Khi pool per-route quá nhỏ, latency nào tăng?
43. Vì sao unlimited connections không chắc giảm p99?
44. TLS session tickets có thể bị invalid bởi những yếu tố nào?
45. Certificate rotation có làm existing hot TLS connection tự xác minh lại cert không?
46. Direct curl và JDK HttpClient có thể dùng stack TLS/DNS/proxy khác nhau ra sao?
47. Curl time_appconnect là elapsed phase hay riêng handshake duration?
48. Số handshake mỗi giây và tỷ lệ new connections per request cho ta biết gì?
49. Làm sao tạo test forced reconnect mà không thêm restricted Connection header từ JDK request?
50. Tại sao Payment POST timeout không đồng nghĩa payment failed?
51. Vì sao performance test nên giữ status, method, body bytes và TLS config cố định?
52. Coordinated omission trong closed-loop benchmark là gì?
53. Khi cold p50 cao nhưng warm p99 cũng cao, nên điều tra những hệ thống nào?
54. Khi so hai configurations, vì sao không average percentile riêng từng population?
55. Lý do nào cần giữ một SLO riêng cho cold startup traffic?

## 32. Tài liệu chính thức và chuẩn kỹ thuật

Các nguồn dưới đây là **điểm đối chiếu API và semantics**, không thay thế việc chạy test theo JDK, Spring, HTTP library và TLS terminator cụ thể của dự án.

- **Java SE 21 HttpClient:** [HttpClient Javadoc](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — build, reuse, `connectTimeout`, HTTP version, lifecycle.
- **Java SE 21 HttpRequest:** [HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — URI/method/request timeout; kiểm restricted headers.
- **Java SE 21 HttpResponse:** [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `ofString`, `discarding`, `ofInputStream` và body consumption.
- **Java Secure Socket Extension (JSSE):** [Oracle Java 21 JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html) — SSLContext, SSLSession, certificates, trust management và TLS diagnostics.
- **TLS 1.3:** [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446) — handshake, PSK resumption, session tickets, 0-RTT/replay considerations.
- **TLS 1.2:** [RFC 5246](https://www.rfc-editor.org/rfc/rfc5246) — full/abbreviated handshake của TLS 1.2.
- **HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) — request methods, status, idempotency, connection behavior context.
- **HTTP/1.1:** [RFC 9112](https://www.rfc-editor.org/rfc/rfc9112) — HTTP/1.1 message framing, persistence/connection management.
- **HTTP/2:** [RFC 9113](https://www.rfc-editor.org/rfc/rfc9113) — streams, multiplexing, flow control, GOAWAY.
- **Spring Framework 6.1 RestClient:** [REST Clients Reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) và [RestClient.Builder Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html) — request factories/builders.
- **Spring WebClient:** [WebClient Reference](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — reactive HTTP clients, connectors và body lifecycle.
- **Spring Boot 3.3:** [Actuator Metrics](https://docs.spring.io/spring-boot/3.3/reference/actuator/metrics.html) — `http.client.requests` observation và auto-configured builders.
- **Apache HttpClient 5:** [Apache HttpComponents Client 5](https://hc.apache.org/httpcomponents-client-5.5.x/index.html) — connection manager, connection and response timeouts, pooling.
- **Reactor Netty:** [HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html) — `ConnectionProvider`, `responseTimeout`, TLS/transport config và lifecycle.
- **Micrometer:** [Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html), [Histogram/Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) — percentiles/p95/p99 và aggregation boundaries.
- **Prometheus:** [Histograms and Summaries](https://prometheus.io/docs/practices/histograms/), [histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile) — percentiles từ classic histogram buckets.
- **Java Flight Recorder:** [JFR Runtime Guide for JDK 21](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder.html) — flight recording/event APIs; xác minh TLS events trên runtime sử dụng.

**Lưu ý phiên bản:** Đối với Spring Boot 3.3 + Spring Framework 6.1/Java 21, HTTP client request factories và transport versions thực tế có thể phụ thuộc dependency management (BOM). Hãy kiểm HttpClient SSLContext/HTTP version, Apache HC5 timeout overloads, Reactor Netty pool semantics, JFR event availability và Prometheus exporter trong dự án thực. Không khẳng định code demo là phép thử handshake hoàn chỉnh khi fixture TLS chưa có hoặc chưa chạy.

**Ghi nhớ:** **Lời gọi đầu, kết nối nóng và TLS handshake là ba khái niệm khác nhau.** Request đầu có thể mang nhiều khoản chi phí ngoài TLS; một request trên TCP/TLS socket nóng **không làm handshake mới**, còn một request trên TCP mới có thể dùng **TLS session resumption** nhưng vẫn cần handshake rút gọn. Với Java 21, hãy tái sử dụng HttpClient/RestClient/WebClient cùng connection pools được giới hạn; tiêu thụ/đóng response body đúng lifecycle; quan sát DNS, TCP, proxy CONNECT, TLS, ALPN, HTTP protocol, TTFB, full body và server work riêng khi cần. Chỉ kết luận full/resumed handshake từ **evidence giao thức**, không từ chênh lệch stopwatch. Đo cold và warm thành hai populations, theo dõi p50/p95/p99 cùng sample count, errors, pool pending và retry; tối ưu dựa trên bottleneck thật mà **không bỏ xác minh chứng chỉ, làm rò credentials hay tự retry các POST có side effects**.
