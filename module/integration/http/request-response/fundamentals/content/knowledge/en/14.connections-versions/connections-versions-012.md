# Nhóm kết nối (connection pool) và giới hạn song song của thư viện

Một ứng dụng Java gọi API thanh toán, danh mục sản phẩm và tra cứu vận chuyển. Ban đầu mọi request đều nhanh. Khi có 300 yêu cầu đồng thời, thời gian chờ `GET /v1/products/42` tăng vọt dù handler origin chỉ mất 20 ms; biểu đồ kết nối cho thấy **20 kết nối đang được sử dụng, 200 tác vụ chờ cấp kết nối**. Thay đổi `connectTimeout` không giúp gì: phần lớn yêu cầu **chưa hề bắt đầu kết nối TCP mới**, mà đang chờ một slot từ **connection pool**.

Một tình huống khác: client dùng HTTP/2 và giữ **một TCP/TLS connection** nhưng chạy nhiều request streams đồng thời. Nếu chỉ đếm sockets, ta có thể nhầm “một connection = một request”, rồi tăng pool vô hạn mà không hiểu giới hạn **concurrent streams**, flow control hoặc queueing ở upstream.

**Connection pool** là tập tài nguyên kết nối mà HTTP client, reverse proxy hoặc server quản lý để **tái sử dụng** kết nối đã thiết lập và **giới hạn** số kết nối/tác vụ đồng thời. Nhưng “connection”, “request”, “stream”, “thread” và “user session” là các đơn vị **khác nhau**; số lượng cho phép ở mỗi lớp không tự suy ra từ lớp khác.

Bài này thuộc chương **Kết nối và phiên bản** của module **HTTP request–response fundamentals**: ta sẽ theo dõi hành trình URL → method/headers/body → kết nối → response/status → cache/redirect/content negotiation và phân loại đúng lỗi truyền tải/timeout. Mục tiêu thực hành là chọn một giới hạn đồng thời **đủ tải nhưng có kiểm soát**, đọc metrics thực tế, và retry không gây trùng giao dịch.

## 1. Kết quả học tập

Sau khi học xong, bạn có thể:

1. Phân biệt **connection pool**, **socket TCP/QUIC**, **HTTP connection**, **HTTP/2/3 stream**, **outstanding request**, **worker thread** và **HTTP session**.
2. Vẽ vòng đời của pooled connection: **create → lease/acquire → use → release → idle → reuse/evict**.
3. Giải thích giới hạn **max total connections**, **per-route/per-origin connections**, **pending-acquire queue** và **request concurrency**.
4. So sánh HTTP/1.1 keep-alive/sequential reuse với HTTP/2 multiplexing và HTTP/3 QUIC streams.
5. Nhận ra **HTTP/2 SETTINGS_MAX_CONCURRENT_STREAMS** khác **pool size** và **flow-control windows**.
6. Nhận ra QUIC **MAX_STREAMS** / **MAX_DATA** / **MAX_STREAM_DATA** và giới hạn ứng dụng khác nhau.
7. Phân biệt **pool acquisition timeout**, DNS/connect/TLS timeout, response/read timeout và total deadline.
8. Giải thích vì sao **response body phải được tiêu thụ hoặc đóng/hủy đúng cách** để không giữ lease/stream quá lâu.
9. Hiểu các vấn đề stale connection, idle timeout, TTL, LB, GOAWAY, connection migration và TLS handshakes.
10. Dùng Java 17 `HttpClient`, `CompletableFuture`/bounded concurrency và Apache HttpClient 5 để minh họa các dạng giới hạn.
11. Chẩn đoán bằng active/idle/leased/pending, protocol thực, p95/p99, retry count và server traces.
12. Vận dụng đúng HTTP semantics với cache, redirects, authentication, content negotiation, lỗi `429`/`503`/`504`, lost response và idempotency.

## 2. Định nghĩa: pool không phải một kết nối lớn vô hạn

Một HTTP client có thể cần gọi cùng origin nhiều lần:

```text
https://api.example.test/v1/products/42
https://api.example.test/v1/products/43
https://api.example.test/v1/reviews?productId=42
```

Nếu mỗi request đều tạo TCP connection và TLS handshake mới, latency và tài nguyên tăng. Pool giữ những kết nối có thể dùng lại để request sau **không phải luôn trả giá DNS/connect/TLS setup từ đầu**.

### 2.1. Một mô hình pool thường gặp

```mermaid
flowchart TD
    A["Application request tasks"] --> B["Connection manager / pool"]
    B --> C{"Có kết nối phù hợp còn capacity?"}
    C -->|"Có"| D["Lease/reuse connection hoặc mở stream"]
    C -->|"Không, còn quyền tạo"| E["Tạo TCP/TLS hoặc QUIC connection"]
    C -->|"Không, đã đạt giới hạn"| Q["Pending-acquire queue có giới hạn"]
    Q --> D
    Q --> T["Acquire timeout / cancellation"]
    E --> D
    D --> U["Gửi HTTP request và nhận response"]
    U --> R{"Response/stream đã kết thúc và resource được release?"}
    R -->|"Có, reusable"| I["Idle pooled connection / stream capacity mới"]
    R -->|"Không reusable"| X["Close / evict"]
    I --> B
```

Sơ đồ khái niệm: ở HTTP/2/3, một **connection có thể có nhiều streams hoạt động**, nên “lease” có thể là **cấp một stream slot**, không nhất thiết độc quyền toàn bộ connection như client HTTP/1.1 phổ biến.

### 2.2. Các từ dễ gây nhầm

| Thuật ngữ | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| **TCP connection** | Một đường byte-stream TCP | Transport HTTP/1.1 và HTTP/2 thường dùng |
| **QUIC connection** | Một QUIC association trên UDP | Transport HTTP/3, có streams và connection IDs |
| **Pooled connection** | Connection do manager giữ/quản lý | Có thể idle hoặc active, tái sử dụng theo policy |
| **Lease/acquire** | Quyền sử dụng tài nguyên pool | Một H1 connection hoặc stream capacity phù hợp |
| **HTTP/2 stream** | Stream ID trong một H2 connection | Một request–response thông thường |
| **HTTP/3 request stream** | Client-initiated QUIC bidi stream | Request và response trên hai chiều của cùng stream |
| **In-flight request** | Request chưa hoàn tất | Có thể đang queue trước khi mở connection/stream |
| **Worker thread** | Tài nguyên thực thi | Có thể xử lý I/O đồng bộ hoặc callback; không đồng nghĩa connection |
| **User session** | Cookie/token/app state | Không đồng nghĩa TCP/QUIC connection |

Một người dùng có thể có nhiều connections; một connection có thể chuyên chở requests của nhiều người dùng trong môi trường service-to-service/proxy đủ điều kiện. Không dùng connection ID như identity để phân quyền.

## 3. Vì sao tái sử dụng kết nối quan trọng?

### 3.1. Chi phí mỗi connection

Nếu tạo kết nối mới, client có thể phải thực hiện:

1. DNS resolution, nếu chưa có kết quả dùng được.
2. TCP handshake **hoặc** QUIC connection establishment.
3. TLS handshake, certificate/hostname validation, ALPN, hoặc TLS 1.3 tích hợp QUIC.
4. Khởi tạo HTTP/2 SETTINGS/connection state hoặc HTTP/3 control/QPACK streams.
5. Gửi request và nhận response.
6. Giải phóng connection hoặc đưa vào pool nếu còn reusable.

Không phải tất cả bước luôn tốn cùng số RTT: DNS cache, TLS resumption, keep-alive, 0-RTT trong điều kiện phù hợp và client/network stack thay đổi chi phí.

### 3.2. Giữ kết nối có ích nhưng không miễn phí

- Mỗi TCP socket/QUIC connection dùng memory/buffers và tài nguyên hệ điều hành.
- TLS/QUIC có crypto state, stream/context tables.
- Idle connections có thể bị server/LB/NAT đóng.
- Kết nối lâu sống có thể dính một backend không còn phù hợp sau rollout.
- Quá nhiều connections tạo contention, quá ít gây queue/latency.
- HTTP/2/3 multiplexing giảm số connections cần cho một lượng concurrency nhất định, nhưng **không xóa giới hạn về streams hoặc băng thông**.

### 3.3. Bối cảnh request–response không đổi

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Content-Length: 9

{"id":42}
```

Nếu connection được reuse, **method/path/status/body vẫn giữ ngữ nghĩa HTTP**. Pool không biến `GET` thành `POST`, cũng không quyết định dữ liệu có được cache hay retry an toàn.

## 4. Vòng đời của một pooled HTTP/1.1 connection

HTTP/1.1 persistent connections cho phép một connection xử lý nhiều lượt request–response **theo thời gian**. Các client H1 phổ biến không dùng pipelining mặc định; một connection được lease cho một request đang hoạt động, rồi có thể trả về pool khi response đã đọc/hoàn tất đúng cách.

```mermaid
sequenceDiagram
    autonumber
    participant A as Application
    participant P as HTTP Client Pool
    participant O as Origin

    A->>P: GET /v1/products/42
    P->>P: Không có idle connection phù hợp
    P->>O: TCP connect + TLS/ALPN http/1.1
    P->>O: GET /v1/products/42
    O-->>P: HTTP/1.1 200 + Content-Length: 9
    P-->>A: Status/headers/body
    A->>P: Đọc đủ body hoặc release theo API
    Note over P: Connection được đánh giá reusable và chuyển idle
    A->>P: GET /v1/products/43
    P->>O: Reuse TCP connection, gửi GET mới
    O-->>P: HTTP/1.1 200 + body
```

### 4.1. “Đã nhận headers” chưa đủ để trả connection về pool

Nếu response có `Content-Length: 1000000` nhưng ứng dụng mới đọc 20 bytes, HTTP/1.1 client **không được gửi request mới trên cùng byte stream như thể response cũ đã kết thúc**. Phần response body còn lại sẽ bị nhầm là bytes của response mới.

Tùy thư viện:

- **Consume đến cuối body** có thể giúp tái sử dụng connection.
- **Close response/body** có thể giúp giải phóng lease nhưng đôi khi phải **đóng connection** thay vì reuse nếu body chưa đọc hết.
- **Cancel** có thể giải phóng resources với cách xử lý khác nhau theo H1/H2/H3.
- Đọc hết body nhưng vẫn giữ application references/streams không đúng cách cũng có thể giữ tài nguyên.

Luôn kiểm tra hợp đồng response/entity/stream của **thư viện cụ thể**; không suy rằng cứ gọi `close()` là socket chắc chắn được giữ reusable.

### 4.2. HTTP/1.1 keep-alive khác pool size

- **Persistent connection**: một TCP connection có thể được reuse.
- **Pool size**: số connections manager cho phép giữ/tạo.
- **Client concurrency**: số request tasks thực sự được thực hiện.
- **Pipelining**: gửi nhiều requests trên một H1 connection trước khi nhận final response; final responses phải theo FIFO. Không phải cách đa số client hiện đại mặc định xử lý H1.

Ví dụ pool tối đa 10 H1 connections và 100 requests cùng lúc: **không có nghĩa 100 requests đều lập tức gửi trên 10 connections**. Với một outstanding request trên mỗi H1 connection, tối đa khoảng 10 requests có thể đang sử dụng connections và phần còn lại chờ/sang chính sách khác.

### 4.3. Reuse là quyền, không phải cam kết

Server có thể gửi `Connection: close`, đóng idle socket, timeout hoặc đổi backend. Client cần kiểm tra connection còn hợp lệ; **stale idle connection** có thể gây lỗi khi reuse. Một request fail trên reused connection có thể chưa tới server, hoặc có thể đã được server xử lý một phần: **không tự retry POST chỉ vì socket cũ**.

## 5. Giới hạn max total và per-route/per-origin

Nhiều HTTP client libraries hoặc reverse proxies hỗ trợ ít nhất hai nhóm giới hạn:

- **Max total connections**: số connections tối đa pool có thể quản lý đồng thời trên toàn manager.
- **Max connections per route**: số connections tối đa tới một route/đích được thư viện định nghĩa.

`Route` là khái niệm **phụ thuộc thư viện**: có thể liên quan target host, proxy hop, TLS/tunnel và network route. Đừng mặc định `per-route` luôn trùng `per-origin` theo RFC hay trùng `per-service` trong kiến trúc microservices.

### 5.1. Ví dụ pool H1

Giả sử (hoàn toàn minh họa):

```text
maxTotalConnections = 20
maxConnectionsPerRoute = 8

Route A: api.example.test    dùng 8 connections
Route B: auth.example.test   dùng 6 connections
Route C: shipping.example.test dùng 4 connections

Total in use: 18 / 20
```

- Route A đã đạt **per-route=8**, dù tổng pool còn 2 slots.
- Route B có thể tạo thêm connection nếu tổng/per-route còn cho phép.
- Tổng 20 có thể đầy trong khi riêng route C chưa đạt 8.
- Request chờ **acquire pool slot** có thể chưa gửi DNS/connect/HTTP HEADERS.
- Cấu hình giới hạn có thể còn bao gồm pending queue cap, TTL, idle eviction, chính sách fairness và connection reuse.

### 5.2. Sơ đồ hai mức giới hạn

```mermaid
flowchart TD
    P["Pool max total = 20"] --> A["Route A max 8"]
    P --> B["Route B max 8"]
    P --> C["Route C max 8"]
    A --> A1["8 active → request A9 phải chờ"]
    B --> B1["6 active → có thể mở thêm nếu total còn"]
    C --> C1["4 active → có thể mở thêm nếu total còn"]
```

Giới hạn toàn cục và giới hạn theo route là **cùng áp dụng**, không phải lấy số lớn hơn của hai giá trị.

### 5.3. Per-origin khác per-host và per-IP

Một HTTP origin về mặt URI thường xác định theo **scheme + host + port**. Hai URLs sau không tự là cùng origin:

```text
https://api.example.test/v1/p
https://api.example.test:8443/v1/p
```

Tuy nhiên pool grouping của một thư viện có thể chi tiết hơn hoặc khác cách định nghĩa origin. HTTP/2 connection coalescing có thể tái sử dụng connection cho nhiều authorities nếu thỏa certificate/origin/security/routing requirements. Không giả định mọi request chung IP đều reuse một connection.

## 6. Pending acquire queue: hàng đợi trước khi request ra mạng

Khi mọi connections/stream slots phù hợp đang bận, thư viện có thể:

1. **Queue** request chờ tài nguyên.
2. **Tạo thêm connection** nếu chính sách cho phép.
3. **Fail fast** khi không còn capacity hoặc queue đầy.
4. **Đợi đến acquire timeout**.
5. **Cancel** request nếu total deadline hoặc user action hết hiệu lực.

```mermaid
sequenceDiagram
    participant C as Application
    participant P as Client Pool
    participant O as Origin

    C->>P: GET /fast (task B)
    Note over P: Route đang có 8/8 connections active
    P-->>C: Pending acquire (chưa gửi HEADERS)
    Note over O: Chưa nhận request B
    Note over P: Một request A hoàn tất, lease được release
    P->>P: Cấp kết nối cho B
    P->>O: Gửi HTTP request B
    O-->>P: HTTP 200 + body
    P-->>C: Response hoàn tất
```

### 6.1. Queue delay khác server latency

```text
Tạo request:         t = 0 ms
Được cấp pool lease: t = 700 ms
Gửi HTTP HEADERS:    t = 705 ms
Origin handler start:t = 710 ms
Origin handler done: t = 730 ms
Nhận response đủ:    t = 750 ms
```

Ở ví dụ giả định này, **700 ms chờ ở client pool** và chỉ khoảng 20 ms xử lý handler. Tăng timeout cho SQL hoặc “tối ưu JSON parser” không đánh vào nguyên nhân chính.

### 6.2. Không nhầm pool queue với rate limit

- **Pool queue**: client chưa có connection/stream resource; request có thể **chưa gửi ra mạng**.
- **Rate limit**: gateway/application có thể trả **HTTP `429 Too Many Requests`** cho request đã nhận.
- **Server overload**: có thể trả `503` hoặc làm chậm queue handler.
- **Gateway upstream timeout**: có thể trả `504`.
- **Client acquire timeout**: thường là lỗi client/thư viện, **không có HTTP status do origin tạo**.

Đừng map mọi acquire timeout thành “server 504” khi gateway chưa hề nhận request.

### 6.3. Pending queue phải có giới hạn và cancellation

Nếu application tạo 100.000 `CompletableFuture` trong khi chỉ có 10 pool slots, một pending queue vô hạn có thể giữ memory, deadlines, request bodies và references. Cần **bounded admission/queue**, backpressure và hủy task đã quá deadline.

“Pool chỉ có 10 connections” **không đảm bảo** application chỉ có 10 tasks đang tồn tại.

## 7. Một sơ đồ đầy đủ: acquire, connect, send, receive, release

```mermaid
flowchart TD
    A["Request được tạo"] --> B{"Client có quyền chạy request?"}
    B -->|"Chưa"| Q0["Application queue / semaphore"]
    Q0 --> B
    B -->|"Có"| C{"Pool có reusable connection/stream slot?"}
    C -->|"Có"| U["Lease hoặc cấp stream"]
    C -->|"Không, còn tạo được"| N["DNS/connect/TLS/QUIC"]
    C -->|"Không, đã đạt max"| Q1["Pool pending queue"]
    Q1 --> C
    Q1 --> X["Acquire timeout/cancel"]
    N --> U
    U --> S["Gửi request HEADERS/body"]
    S --> R["Nhận status, headers, body"]
    R --> D{"Response hoàn chỉnh hoặc được hủy/đóng đúng?"}
    D -->|"Có"| P["Release slot; reuse hoặc close connection"]
    D -->|"Không"| L["Giữ stream/lease, có thể stall"]
    L --> D
```

Hãy gắn timestamps cho từng đoạn. Một request có thể mất 2 giây vì **queue acquire** mà không hề có TLS handshake mới, hoặc có thể mất 2 giây vì **connect/handshake** trong khi pool còn slots.

## 8. Timeouts: tên na ná nhau, phạm vi khác nhau

Một SDK có thể đặt nhiều loại timeout:

| Deadline/timeout | Bắt đầu ở đâu? | Khi hết hạn |
| --- | --- | --- |
| **Application queue wait** | Chờ semaphore/bounded executor | Task có thể chưa gọi HTTP client |
| **Connection-request/acquire timeout** | Chờ lease/stream capacity từ pool | Có thể chưa gửi network request |
| **DNS resolution timeout** | Tra cứu host theo client resolver | Không có kết quả endpoint |
| **Connect timeout** | Thiết lập TCP/QUIC connection theo thư viện | Không thiết lập được kết nối đúng hạn |
| **TLS handshake timeout** | Trao đổi TLS handshake | Certificate/ALPN/handshake chưa hoàn tất |
| **Response/read timeout** | Chờ headers/bytes theo client policy | Có thể đã gửi request |
| **Idle timeout** | Connection nhàn rỗi theo policy | Có thể bị đóng/evict khi không hoạt động |
| **Total request deadline** | Từ lúc request bắt đầu theo contract | Phải bao trùm queue/connect/response nếu thiết kế như vậy |
| **Gateway upstream timeout** | Proxy đợi origin | Proxy có thể tạo HTTP `504` |
| **Server processing deadline** | Handler/backend operation | Có thể trả HTTP `503`/`504` hoặc hủy theo policy |

Tên chính xác khác theo library/framework. Ví dụ “socket timeout” thường liên quan read inactivity trên TCP, **không phải** pool acquire timeout. Một số API có “response timeout” đếm tới first bytes/headers, không bao trùm toàn bộ streaming body; cần đọc contract của implementation.

### 8.1. Total deadline phải xét cả thời gian queue

```text
Deadline kinh doanh:     1.000 ms
Application queue wait:    400 ms
Pool acquire wait:         300 ms
Connect/TLS (nếu có):      100 ms
Còn lại cho response:      200 ms
```

Nếu mỗi tầng lại có timeout 1.000 ms độc lập và được dùng tuần tự, end-to-end có thể vượt xa deadline người dùng. Nên phân phối **time budget** rõ ràng và propagate/cancel khi quá hạn.

### 8.2. Timeout không chứng minh origin chưa xử lý

Nếu request đã được gửi, origin có thể đã commit database rồi response bị mất. Khi retry `POST`, cần **idempotency key được server triển khai** hoặc đối soát. Không dùng “pool timeout” làm giả định rằng **mọi** requests chưa đến server: phải biết timeout xảy ra **trước hay sau send**.

## 9. HTTP/1.1: pool size và parallelism thường gần nhau, nhưng không đồng nhất hoàn toàn

Với HTTP/1.1 client thông thường không pipelining, **một active HTTP transaction trên một connection**. Ví dụ:

```text
maxConnectionsPerRoute = 5

t=0:   GET /slow  trên connection A
t=0:   GET /fast  trên connection B
t=0:   GET /image trên connection C
t=0:   GET /stock trên connection D
t=0:   GET /cart  trên connection E
t=0:   GET /reviews → pending-acquire queue
```

Khi A hoàn tất và được release, `/reviews` có thể sử dụng A. Tuy nhiên:

- Connection đã trả `Connection: close` hoặc bị peer đóng có thể không reusable.
- Proxy hoặc server có limits khác.
- Pool chưa chắc phân phối lease theo FIFO; fairness tùy implementation.
- Client có thể dùng connection khác khi redirect sang authority khác.
- HTTP/1.1 pipelining là trường hợp riêng nhưng ít được dùng do FIFO response ordering và độ phức tạp.

### 9.1. HTTP/1.1 pipelining không phải cách tăng pool capacity

Pipelining cho phép nhiều requests outstanding trên **một H1 connection**, nhưng final responses phải theo thứ tự requests. `GET /fast` có thể phải đợi response `/slow` trước nó dù handler nhanh, gây HTTP-level **head-of-line blocking**.

Không coi pipelining là tương đương multiplexing H2/H3, cũng không mặc định Java 17 `HttpClient.sendAsync` tạo H1 pipeline.

## 10. HTTP/2: một connection có nhiều request streams

HTTP/2 định nghĩa **streams** với IDs; nhiều HTTP requests có thể đồng thời đi trên **cùng TCP/TLS connection**. Response stream B có thể hoàn tất trước stream A.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: Một TCP/TLS connection có ALPN h2
    C->>S: Stream 1 GET /large
    C->>S: Stream 3 GET /fast
    C->>S: Stream 5 GET /other
    S-->>C: Stream 3 :status=200 + DATA + END_STREAM
    S-->>C: Stream 5 :status=200 + DATA + END_STREAM
    S-->>C: Stream 1 :status=200 + DATA + END_STREAM
```

Với cùng một H2 connection, số **connections = 1** nhưng **active request streams = 3**. Vì vậy tính “pool size = 1, max parallel requests = 1” là **sai** nếu H2 stack cho multiplexing.

### 10.1. SETTINGS_MAX_CONCURRENT_STREAMS

HTTP/2 peer có thể quảng bá `SETTINGS_MAX_CONCURRENT_STREAMS`: **số streams đồng thời do peer mở** mà endpoint chấp nhận trên connection.

Ví dụ minh họa:

```text
H2 connection C1:
  Server advertised MAX_CONCURRENT_STREAMS = 2

  Stream 1: GET /events      đang open
  Stream 3: GET /download    đang open
  GET /fast                 cần chờ slot/new connection theo policy

  Stream 3 closed
  Stream 5: GET /fast       có thể được mở
```

**Đó là giới hạn request streams trên H2 connection**, khác số H2 TCP connections mà pool cho phép. Client có thể queue, tạo H2 connection khác nếu policy cho phép hoặc từ chối request.

### 10.2. Không có “100 streams” mặc định bắt buộc cho mọi H2 server

Một số implementations đặt giá trị mặc định cụ thể, nhưng **HTTP/2 không yêu cầu mọi server hỗ trợ đúng 100 concurrent streams**. Cần xem SETTINGS thực nhận và config runtime.

### 10.3. Flow-control windows khác stream count

HTTP/2 có DATA flow control:

- **Per-stream window**.
- **Per-connection window**.
- `WINDOW_UPDATE` cấp thêm DATA byte credit.
- `SETTINGS_INITIAL_WINDOW_SIZE` liên quan stream initial window.

`MAX_CONCURRENT_STREAMS=100` không có nghĩa một stream được gửi 100 MB; `WINDOW_UPDATE` tăng bytes không mở thêm stream slot.

### 10.4. H2 trên TCP vẫn có transport HOL

Một H2 connection có nhiều streams, nhưng frames truyền qua **một TCP ordered byte stream**. Khi mất TCP segment, các bytes phía sau có thể phải chờ retransmission trước khi TLS/H2 parser nhận được, làm nhiều streams bị stall.

Tăng số connections H2 có thể phân tách một số stalls trong workload, nhưng cũng tăng TLS/CPU/memory/congestion overhead. **Không tăng pool H2 vô hạn chỉ để chống TCP HOL**, phải đo packet loss/RTT và tail latency.

## 11. HTTP/3: connection pool quản lý QUIC và request streams

HTTP/3 chạy trên **QUIC/UDP** và dùng các **client-initiated bidirectional QUIC streams** cho HTTP requests; một QUIC connection có thể có nhiều streams.

```mermaid
flowchart TB
    C["QUIC connection A\nTLS 1.3/ALPN h3"] --> R0["Bidi stream 0\nGET /products/42"]
    C --> R4["Bidi stream 4\nGET /reviews"]
    C --> R8["Bidi stream 8\nPOST /orders"]
    C --> U1["Uni control stream"]
    C --> U2["Uni QPACK encoder/decoder streams"]
```

Khác với H2:

- HTTP/3 request stream IDs client bidi ví dụ `0,4,8,...`.
- QUIC có **`MAX_STREAMS`** (bidi/uni credits) để giới hạn số streams được khởi tạo.
- QUIC có `MAX_STREAM_DATA` và `MAX_DATA` để giới hạn **bytes/stream và bytes/connection**.
- QUIC có congestion control và stream-level reassembly; không dùng TCP byte-order HOL, nhưng shared limits vẫn tồn tại.
- HTTP/3 control/QPACK streams cũng dùng **unidirectional stream credits**.

### 11.1. QUIC MAX_STREAMS không giống hoàn toàn H2 MAX_CONCURRENT_STREAMS

`MAX_STREAMS` cấp **hạn mức số streams được phép khởi tạo** theo loại, có thể tăng khi peer phát hành thêm credits. Không chỉ đơn thuần đếm active streams giống HTTP/2 SETTINGS.

```text
QUIC peer cho MAX_STREAMS bidi = 2
  Được mở client bidi streams 0 và 4.

Stream 0 đã đóng:
  Chưa mặc nhiên được mở stream 8 nếu MAX_STREAMS chưa tăng.

Peer tăng MAX_STREAMS bidi = 3:
  Có thể mở stream 8.
```

Vì vậy client HTTP/3 library có thể có policy request concurrency riêng **ngoài** QUIC transport stream credits.

### 11.2. QUIC connection cũng không phải vô hạn bandwidth

Nhiều streams dùng chung **connection congestion control**, path, memory và flow-control budgets. Nếu browser có 300 requests, “H3 multiplexing” không bảo đảm 300 responses được gửi đồng thời không chờ.

## 12. Thư viện HTTP client có thể áp những tầng giới hạn nào?

```mermaid
flowchart TD
    A["Application tasks"] --> G["Application semaphore / bounded queue"]
    G --> P["Client pool per-route/total connection limits"]
    P --> H2["H2 stream concurrency/remote SETTINGS"]
    P --> H3["H3 QUIC stream-initiation credits"]
    P --> H1["H1 one active request/connection (thường gặp)"]
    H2 --> W["H2 DATA flow-control + TCP"]
    H3 --> Q["QUIC stream/connection flow-control + congestion"]
    H1 --> TCP["TCP receiver/congestion"]
    W --> O["Gateway/backend queues"]
    Q --> O
    TCP --> O
```

Tùy thư viện, không phải mọi lớp đều lộ ra **public configuration API**. Một client có thể tự xử lý H2 connection management/stream slots bên trong và không cho người dùng đặt `maxConnectionsPerRoute` trực tiếp.

### 12.1. Bảng đối chiếu

| Giới hạn | Phạm vi | Người cấu hình/công bố |
| --- | --- | --- |
| Application in-flight limit | Một service/task group | Developer (`Semaphore`/queue/executor) |
| Pool max total | Một HTTP client manager | Library/client config |
| Pool max per route | Một route theo client library | Library/client config |
| Pending acquire max | Hàng đợi của pool | Library/client config nếu hỗ trợ |
| H2 `SETTINGS_MAX_CONCURRENT_STREAMS` | Một H2 connection, peer direction | HTTP/2 peer |
| H2 `WINDOW_UPDATE` | Stream/connection DATA bytes | HTTP/2 receiver |
| H3 QUIC `MAX_STREAMS` | Một QUIC connection, bidi/uni | QUIC peer |
| H3 QUIC `MAX_DATA` | Một QUIC connection stream bytes | QUIC receiver |
| H3 QUIC `MAX_STREAM_DATA` | Một QUIC stream bytes | QUIC receiver |
| Server worker pool | Server execution capacity | Server runtime |
| DB connection pool | Database accesses | App/server config |
| Rate limit | Tenant/user/API key/time | Gateway/application policy |

**Không tăng `maxConnections` để giải quyết H3 QPACK blocked HEADERS hoặc thiếu DB index** nếu chưa có bằng chứng.

## 13. Các con số giả định: 10 connections có thể là đủ hoặc quá ít

Hãy so sánh ba trường hợp đều giả định **10 connections**:

| Protocol/client | Streams per connection | Số HTTP requests có thể đang thực hiện trên 10 connections (giả định) |
| --- | --- | --- |
| H1 không pipelining | Thường 1 request active | Khoảng 10 |
| H2, server cho 20 active streams/con | Tối đa đến 20/con trong điều kiện phù hợp | Có thể đến 200 |
| H3, QUIC stream credits/SDK cho 20 requests/con | Theo credit và client policy | Có thể đến 200 |

Bảng chỉ minh họa **khả năng theo cấu hình giả định**; không phải cấu hình mặc định, không nói các requests đều hoàn tất cùng lúc và không đo thông lượng thực. Còn CPU, DB, latency, server limits, network bandwidth và flow/congestion control.

### 13.1. Vì sao pool lớn không luôn làm nhanh?

Nếu backend chỉ có 16 DB connections và 8 worker slots, cho client phát 300 requests đồng thời có thể tạo **hàng đợi dài tại backend**, tăng p99 và timeout/retries. Vấn đề chỉ **chuyển từ client pool sang server pool**, không biến mất.

### 13.2. Kết nối song song và tác động tới load balancer

Một HTTP/1.1 client với 20 TCP connections có thể được L4 LB phân phối tới nhiều backends. Một HTTP/2 client chỉ dùng một TCP connection có thể dồn nhiều streams vào một backend theo connection-level load balancing, tùy kiến trúc. L7 proxy có thể route theo **từng request/stream** và phân phối khác.

Đừng suy rằng “bật H2” luôn tăng cân bằng tải giữa backends. Cần biết **LB ở L4 hay L7**, connection stickiness và routing policy.

## 14. Giới hạn theo thư viện không phải một hằng số chung

Một số thư viện cung cấp:

- `maxConnTotal` và `maxConnPerRoute` (ví dụ kiểu Apache HttpClient).
- `maxConnections`, `pendingAcquireMaxCount`, `pendingAcquireTimeout` (ví dụ một số reactive/network client stacks).
- HTTP/2 max concurrent streams và connection pool settings ở gateway/server.
- Global/per-host concurrency cap do wrapper/application tự đặt.

**Không có một “Java default HTTP pool size = 100” áp dụng cho mọi SDK/JDK/framework.** Số liệu thực tùy version/runtime/config và đôi khi là thuộc tính không công khai.

### 14.1. Chọn chính xác tầng API đang điều khiển

Ví dụ tăng `maxConnectionsPerRoute` trong một **HTTP/1.1 connection manager** không thay `SETTINGS_MAX_CONCURRENT_STREAMS` của server h2. Tăng client semaphore từ 20 lên 100 không tự tăng server accept queue/DB pool.

Cần đọc rõ **library/version** và protocol thực trước khi tinh chỉnh.


## 15. Java 17 `HttpClient`: tái sử dụng và quan sát phiên bản thực tế

`java.net.http.HttpClient` của **JDK 17** hỗ trợ HTTP/1.1 và HTTP/2, có khả năng quản lý connections, dùng lại kết nối khi phù hợp và gửi request đồng bộ/bất đồng bộ. Nó **không có `HttpClient.Version.HTTP_3` trong API chuẩn JDK 17**.

**Điểm quan trọng:** API `HttpClient.Builder` của Java 17 **không cung cấp các setter công khai kiểu `setMaxConnTotal(100)` hay `setMaxConnPerRoute(20)` giống Apache HttpClient connection manager**. Đừng dựng ra API JDK không tồn tại hoặc lấy một internal system property làm chuẩn public contract.

### 15.1. Tạo một client dùng chung, không tạo mới cho mỗi request

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class ReusedHttpClientDemo {
    private static final HttpClient CLIENT =
        HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static void main(String[] args)
            throws IOException, InterruptedException {
        for (int id : new int[]{41, 42, 43}) {
            HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(
                    "https://api.example.test/v1/products/" + id))
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .GET()
                .build();

            HttpResponse<String> res =
                CLIENT.send(req, HttpResponse.BodyHandlers.ofString());

            System.out.println(
                "id=" + id +
                " status=" + res.statusCode() +
                " actualVersion=" + res.version() +
                " bytesAsString=" + res.body().length());
        }
    }
}
```

**Diễn giải:**

- `CLIENT` là **một object được reuse** cho cả ba requests. Điều này tạo điều kiện reuse connections, **không cam kết** cả ba chắc chắn dùng cùng socket.
- `Version.HTTP_2` là **preferred version**; `res.version()` mới cho biết thực tế là HTTP/2 hay HTTP/1.1 trên chặng Java client.
- `BodyHandlers.ofString()` thu body vào memory, thích hợp **body nhỏ**; với reports lớn dùng streaming/file handler.
- `connectTimeout` không thay thế acquire timeout, response deadline hay total business deadline.
- Không log token, Authorization hay body chứa dữ liệu nhạy cảm.
- Host `api.example.test` là **minh họa**, cần thay bằng endpoint HTTPS thực được phép kiểm thử.

### 15.2. Vì sao không tạo HttpClient trong vòng lặp?

Mẫu có nguy cơ lãng phí:

```java
for (int id = 1; id <= 1000; id++) {
    HttpClient client = HttpClient.newHttpClient();
    // Gửi một request, rồi bỏ tham chiếu tới client.
}
```

Tạo nhiều client objects có thể tạo nhiều pools/connections/threads phụ trợ và làm mất lợi ích reuse. Tùy JVM/runtime, việc đóng/quản lý lifecycle khác nhau; **tận dụng một client lâu sống có cấu hình phù hợp**, thay vì tạo hàng nghìn clients chỉ để “tăng song song”.

### 15.3. `sendAsync` không chứng minh multiplexing

```java
var futureA = CLIENT.sendAsync(
    HttpRequest.newBuilder(
        URI.create("https://api.example.test/v1/products/41"))
        .GET().build(),
    HttpResponse.BodyHandlers.ofString());

var futureB = CLIENT.sendAsync(
    HttpRequest.newBuilder(
        URI.create("https://api.example.test/v1/products/42"))
        .GET().build(),
    HttpResponse.BodyHandlers.ofString());
```

Hai `CompletableFuture` biểu diễn **hai requests bất đồng bộ**, nhưng:

- Nếu actual HTTP/1.1, thư viện có thể dùng **hai TCP connections**.
- Nếu actual HTTP/2, có thể dùng **hai streams trên một connection**.
- Có thể có client-side queue, connection coalescing hoặc reconnect.
- Không có lý do suy rằng `futureA` và `futureB` chắc chắn dùng một socket.
- Khi dùng `ofString()`, body của mỗi response vẫn được tích lũy vào bộ nhớ trước khi future hoàn tất.

Muốn biết cơ chế thật, kiểm tra negotiated version, connection/stream IDs trong logs và pool metrics của implementation.

## 16. Giới hạn concurrency phía ứng dụng Java bằng bounded executor

Khi SDK không lộ cấu hình pool chi tiết, ứng dụng vẫn có thể giới hạn số HTTP calls đang được chạy và số tasks đang chờ. Ví dụ **JDK 17** bên dưới đặt:

- Tối đa **4 worker tasks** đang thực hiện client `send` đồng bộ.
- Tối đa **4 tasks còn chờ trong queue**.
- Tác vụ vượt capacity bị từ chối nhanh theo `AbortPolicy`.

Đây là **application request concurrency**, **không phải HTTP/2 SETTINGS** hoặc cấu hình pool nội bộ.

### 16.1. Một chương trình minh họa tự chứa

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class BoundedHttpCallsDemo {
    private static HttpRequest requestFor(int id) {
        return HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/" + id))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
            4, 4,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(4),
            new ThreadPoolExecutor.AbortPolicy()
        );

        List<Future<String>> results = new ArrayList<>();
        try {
            // 6 tasks là con số nhỏ để minh họa 4 active + <=4 queued.
            for (int id = 41; id <= 46; id++) {
                final int productId = id;

                results.add(executor.submit(() -> {
                    HttpResponse<String> res = client.send(
                        requestFor(productId),
                        HttpResponse.BodyHandlers.ofString());

                    return productId
                        + " status=" + res.statusCode()
                        + " version=" + res.version();
                }));
            }

            for (Future<String> result : results) {
                System.out.println(result.get());
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

### 16.2. Những điểm cần hiểu trước khi đưa vào production

1. `new ArrayBlockingQueue<>(4)` **giới hạn hàng đợi task**; `newFixedThreadPool` thông thường có queue chưa bị giới hạn bởi tham số capacity hữu hạn.
2. `4` workers **không có nghĩa** server cho phép đúng 4 H2 streams. Client thư viện/proxy/backend có budgets riêng.
3. Một worker đang `client.send` có thể bị chặn vì DNS/connect, TLS, server response hoặc pool queue; giới hạn thread được dùng để **chặn số tasks vào pipeline**, không chứng minh có 4 connections.
4. `AbortPolicy` từ chối khi đầy; production phải xử lý `RejectedExecutionException` và quyết định trả backpressure, queue khác hoặc response `503` nếu server API thích hợp.
5. Gọi `result.get()` theo **thứ tự submit** có thể in A trước B dù B hoàn tất sớm hơn; không suy thứ tự in là thứ tự response.
6. `BodyHandlers.ofString()` phù hợp với JSON nhỏ; body lớn cần streaming và memory limits.
7. Có thể dùng async/reactive APIs với **bounded in-flight count** thay vì một worker thread cho mỗi blocking request; phụ thuộc workload và library.
8. Ví dụ chưa triển khai full retry/cancellation/business deadline; không copy nguyên để xử lý payment production.

### 16.3. Semaphore cũng không phải pool limit

`Semaphore` có thể giới hạn số request tasks tại tầng ứng dụng:

```java
import java.util.concurrent.Semaphore;

Semaphore maxInFlight = new Semaphore(8);

// Worker xin permit trước khi bắt đầu HTTP call.
maxInFlight.acquire();
try {
    // Thực hiện và chờ response HOÀN CHỈNH.
} finally {
    maxInFlight.release();
}
```

Không thả permit ngay sau khi chỉ nhận **response HEADERS**, nếu body streaming vẫn đang sử dụng network/connection capacity và policy muốn giới hạn **toàn bộ transfer**. Một số hợp đồng giới hạn chỉ concurrent request admission chứ không toàn body: phải xác định rõ đang đếm gì.

Và nếu có 50.000 tasks cùng chờ `acquire()`, semaphore **một mình không giới hạn số waiters**; cần bounded queue/backpressure phía trước.

## 17. Apache HttpClient 5: minh họa cấu hình explicit pool

Với **Apache HttpClient 5 Classic** (thường dùng HTTP/1.1), có API công khai để cấu hình connection manager:

- `PoolingHttpClientConnectionManagerBuilder` để tạo pool manager.
- `setMaxConnTotal(...)` để giới hạn tổng connections.
- `setMaxConnPerRoute(...)` để giới hạn mỗi route.
- `RequestConfig.setConnectionRequestTimeout(...)` để giới hạn thời gian chờ lease.

### 17.1. Ví dụ cấu hình

```java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.http.io.entity.EntityUtils;
import org.apache.hc.core5.util.Timeout;

public final class ApacheClassicPoolDemo {
    public static void main(String[] args) throws Exception {
        PoolingHttpClientConnectionManager manager =
            PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(30)
                .setMaxConnPerRoute(8)
                .build();

        RequestConfig requestConfig = RequestConfig.custom()
            .setConnectionRequestTimeout(Timeout.ofSeconds(2))
            .setResponseTimeout(Timeout.ofSeconds(5))
            .build();

        try (CloseableHttpClient client = HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .build()) {

            HttpGet request = new HttpGet(
                "https://api.example.test/v1/products/42");

            int code = client.execute(request, response -> {
                try {
                    // Demo bỏ body: consume trước khi thoát handler
                    // để connection manager có cơ hội reuse phù hợp.
                    EntityUtils.consume(response.getEntity());
                    return response.getCode();
                } finally {
                    // execute với response handler quản lý lifecycle
                    // của response theo hợp đồng API.
                }
            });

            System.out.println("HTTP status=" + code);
        }
    }
}
```

**Lưu ý về phiên bản/thư viện:**

- Cần thêm dependency **Apache HttpComponents Client 5** đúng version API được sử dụng, ví dụ tọa độ Maven `org.apache.httpcomponents.client5:httpclient5`. Không có thư viện này trong standard JDK.
- Các API/overloads có thể thay đổi giữa minor versions; khi thực hành phải dùng dependency/version cụ thể và tham chiếu javadocs tương ứng.
- `CloseableHttpClient` **Classic** không tự là HTTP/2/H3 client; cấu hình `setMaxConnPerRoute` ở đây minh họa **connection pool truyền thống**.
- `ConnectionRequestTimeout` là **chờ lease từ manager**, khác TCP connect timeout. `ResponseTimeout` có ngữ nghĩa phụ thuộc API/implementation; đừng coi nó luôn là total deadline của streaming body.
- Tốt nhất dùng response-handler API để consume/close entity đúng contract; không đọc `status` rồi bỏ entity chưa tiêu thụ.
- Không dùng kết quả status `200` để suy “connection chắc chắn reusable”: server/transport có thể quyết định đóng.

### 17.2. Tại sao cần max total và per route?

```text
max total:      30
max per route:   8

Tại thời điểm X:
  Route product API: 8/8 leased
  Route auth API:    7/8 leased
  Route shipping:    4/8 leased
  Total leased:     19/30

Một request mới tới product API có thể phải chờ,
dù total 19 < 30.
```

Nếu chỉ nhìn tổng connections, người vận hành có thể bỏ sót **per-route saturation**.

### 17.3. Các metric pool không đồng nghĩa nhau

Ở nhiều classic connection managers:

- **Leased**: tài nguyên đã được mượn/đang sử dụng.
- **Available/idle**: connection đang giữ lại nhưng có thể cấp.
- **Pending**: tasks đang chờ cấp connection.
- **Max**: limit cấu hình tương ứng.

Với HTTP/2/3 clients, cần **thêm active streams/stream credits**, vì một connection có thể phục vụ nhiều requests cùng lúc.

## 18. Response body: nguồn “rò rỉ lease” rất thường gặp

Xét một H1 client pool tối đa 5 connections. Application gọi 5 requests streaming và **chỉ đọc headers** rồi bỏ quên bodies. Các connections có thể vẫn bị giữ hoặc phải đóng thay vì reusable.

```mermaid
sequenceDiagram
    participant A as Application
    participant P as HTTP Connection Pool
    participant O as API Origin

    A->>P: GET /v1/reports/1
    P->>O: Lease H1 connection A + send request
    O-->>P: 200 headers + body streaming
    P-->>A: Response stream (chưa đọc hết)
    Note over A: Quên close/consume body
    Note over P: Lease/connection resources chưa được giải phóng như mong đợi
    A->>P: GET /v1/products/42
    Note over P: Request sau có thể chờ pool slot
```

### 18.1. Ba tình trạng body

| Hành vi ứng dụng | Hệ quả khả dĩ |
| --- | --- |
| Đọc hết body theo framing | HTTP client có cơ sở tái sử dụng connection |
| Đóng/cancel response sớm đúng API | Giải phóng stream/lease; H1 connection có thể phải close |
| Không đọc, không đóng, giữ reference vô thời hạn | Connection/stream/memory có thể bị giữ, gây pending queue |

### 18.2. H2/H3 cũng bị ảnh hưởng

Ở HTTP/2 và HTTP/3, bỏ quên body có thể:

- Giữ request stream active.
- Không gia tăng flow-control credit đúng nhịp vì client không consume.
- Gây `MAX_CONCURRENT_STREAMS`/`MAX_STREAMS` pressure.
- Ảnh hưởng shared connection flow control.
- Chiếm buffer/stream metadata.
- Làm requests khác chờ dù số TCP/QUIC connections không tăng.

Vì vậy quy tắc **“đóng/consume response” áp dụng cho mọi HTTP versions**, nhưng cách library hủy/giải phóng khác nhau.

### 18.3. Dùng InputStream với Java 17

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class StreamingResponseDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .build();

        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/reports/7"))
            .timeout(Duration.ofSeconds(30))
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            req, HttpResponse.BodyHandlers.ofInputStream());

        System.out.println(response.version());
        System.out.println(response.statusCode());

        try (InputStream body = response.body()) {
            byte[] buf = new byte[8192];
            long bytes = 0;
            int read;

            while ((read = body.read(buf)) != -1) {
                bytes += read;
                // Ghi file/parse stream có giới hạn,
                // tránh lưu toàn bộ body lớn trong RAM.
            }

            System.out.println("body bytes=" + bytes);
        }
    }
}
```

- `BodyHandlers.ofInputStream()` cho phép tiêu thụ body theo luồng.
- `try-with-resources` giúp đóng body stream khi xong/lỗi.
- Tùy HTTP version/runtime, close trước EOF có thể làm connection không reusable hoặc reset stream; **không hứa chắc** socket vẫn được giữ trong pool.
- Mỗi `read(8192)` không tương ứng 1:1 với `WINDOW_UPDATE`/QUIC `MAX_DATA`; thư viện có buffering.
- Với body lớn cần max bytes, deadlines, checksum và cancellation.

## 19. Keep-alive, idle eviction và connection TTL

Giữ connection quá lâu có lợi cho reuse nhưng tăng nguy cơ stale socket/route.

### 19.1. Idle timeout

**Idle timeout** là khoảng thời gian connection không được sử dụng/không có hoạt động thích hợp rồi bị client/server/LB/NAT đóng theo policy. Các lớp có thể có thời hạn **khác nhau**.

```text
Client pool idle eviction:   60 s  (ví dụ)
Load balancer idle timeout:  30 s  (ví dụ)
Origin keep-alive timeout:   45 s  (ví dụ)

Sau 40 s nhàn rỗi:
  Client có thể vẫn giữ socket tưởng reusable,
  nhưng LB đã đóng trước đó.
```

Đây là các giá trị **giả định**, không phải defaults chung. Client/library có thể phát hiện connection đã bị đóng và tạo mới, hoặc lần đầu reuse có thể gặp error.

### 19.2. TTL khác idle timeout

- **Idle timeout** tính từ thời điểm connection không hoạt động theo policy.
- **Connection TTL (time-to-live)** giới hạn **tuổi tối đa** của connection, kể cả khi có hoạt động.
- **Max requests per connection**, nếu được server/proxy hỗ trợ, là một policy khác.
- **TLS session resumption ticket lifetime** không phải TTL HTTP connection.
- **Alt-Svc `ma`** không phải idle timeout của TCP/QUIC socket.

### 19.3. Stale-check không phải bảo đảm chống mọi race

Một connection idle có thể được kiểm tra trước khi reuse nhưng peer đóng ngay sau bước kiểm tra. **Không có một phép kiểm tra local nào bảo đảm peer sẽ giữ socket mở cho tới khi response hoàn tất**. Client vẫn cần phân loại lỗi và retry an toàn.

### 19.4. HTTP/2 GOAWAY, HTTP/3 GOAWAY

`GOAWAY` giúp server thông báo chuẩn bị **ngừng nhận request streams mới** theo quy tắc, thường để drain connection khi rollout/shutdown. Nó không phải HTTP `503` và không tự biến những streams đã có thành lỗi.

Connection manager có thể tạo connection mới khi thấy GOAWAY và chỉ để connection cũ hoàn thành requests được cho phép.

## 20. Load balancer, DNS và khả năng “dính” vào backend

Một HTTP client tái sử dụng connection lâu dài có thể có tương tác đặc biệt với cơ chế load balancing.

```mermaid
flowchart LR
    C["HTTP Client pool\n1 hoặc nhiều connections"] --> LB["L4 Load Balancer"]
    LB --> A["Backend A"]
    LB --> B["Backend B"]
    LB --> D["Backend C"]
```

### 20.1. L4 và L7 khác nhau

- **L4 LB** thường phân phối connection/flow theo transport; nhiều requests trong cùng một H2 connection có thể tới **một backend** nếu LB chỉ chọn theo connection.
- **L7 proxy/gateway** có thể terminate H2/H3 rồi route **từng request/stream** tới upstream pool, giúp phân phối theo route/content policy.
- Một CDN có thể giữ H3 connection từ browser nhưng dùng **nhiều H1/H2 upstream connections** tới origin.

Không dùng “H2 có một connection” để kết luận mọi requests đi tới cùng backend khi có L7 proxy; cũng không kết luận có load balancing tốt chỉ vì nhiều sockets.

### 20.2. DNS cache và connection reuse

DNS thay đổi A/AAAA records có thể **không có tác động ngay tới pooled connection đã mở**. Client vẫn có thể dùng connection tới IP cũ cho đến khi connection bị đóng/evict hoặc routing policy thay đổi.

TTL DNS và TTL connection là hai loại tuổi khác nhau. Trong rollout/blue-green/incident response, đôi khi cần drain/evict connections chứ không chỉ đổi DNS.

### 20.3. Connection coalescing

HTTP/2/3 có thể reuse connection cho **nhiều origins** nếu thỏa certificate/authority/endpoint requirements. Đây là cơ chế bổ sung mà HTTP client/stack tự thực hiện theo chuẩn; không đồng nghĩa “mọi tên miền cùng IP dùng chung pool”.

## 21. Long-lived responses: SSE, download và gRPC streaming

Một kết nối/stream sống lâu có thể làm capacity khác hẳn kiểu request JSON nhỏ.

### 21.1. Server-Sent Events

`GET /v1/events` với `Content-Type: text/event-stream` có thể giữ response stream mở hàng phút/giờ theo contract.

- Ở HTTP/1.1: một SSE response lâu dài thường chiếm một TCP connection của client pool.
- Ở HTTP/2: SSE có thể chiếm một stream slot lâu dài; các streams khác vẫn có thể dùng connection, trong giới hạn SETTINGS/flow control.
- Ở HTTP/3: SSE/streaming (nếu stack hỗ trợ) chiếm QUIC stream resources/credits phù hợp.
- Bên nhận không đọc events có thể gây flow-control stall.

### 21.2. Download lớn và request nhỏ

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Server

    C->>O: HTTP/2 stream 1 GET /download-2GB
    C->>O: HTTP/2 stream 3 GET /notifications/count
    O-->>C: Stream 3 200 + DATA nhỏ + END_STREAM
    O-->>C: Stream 1 DATA chunks tiếp diễn
```

H2 cho phép response nhỏ **vượt** download lớn ở tầng HTTP, nhưng streams vẫn chia sẻ TCP/congestion/flow-control windows. H3 tránh TCP cross-stream byte-order HOL, nhưng vẫn dùng connection congestion control và QUIC flow-control budgets.

### 21.3. Nên tách pool/clients cho long-lived workload?

Có thể cân nhắc **pool separation hoặc bulkhead** giữa traffic streaming lâu dài và các API latency-sensitive nếu đo được starvation. Nhưng đừng lập tức mở một client mới cho mọi request: nhiều pools phân mảnh capacity và tăng số connections.

Một thiết kế hợp lý có thể dùng:
- HTTP client riêng cho SSE/downloading với deadline/stream cap phù hợp.
- HTTP client chung cho JSON/API requests, bounded concurrency.
- Circuit breaker/admission control cho route bị chậm.
- Metrics riêng để thấy lượng long-lived active streams.

## 22. Các phép tính capacity đơn giản

### 22.1. Little's Law: requests đang ở hệ thống

Ở trạng thái ổn định với các giả định phù hợp:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số requests trung bình đang ở hệ thống (bao gồm chờ + xử lý).
- \(\lambda\): tốc độ hoàn tất/đến ổn định (requests/second).
- \(W\): thời gian trung bình một request ở hệ thống (seconds).

Giả sử:

\[
\lambda = 50\ \text{requests/s},\quad W=0.20\ \text{s}
\]

Khi đó:

\[
L = 50\times0.20 = 10\ \text{requests}
\]

Đây là **average outstanding requests**, không phải công thức cấu hình “pool bắt buộc = 10”.

### 22.2. Vì sao p99 có thể đột biến?

Nếu p50 request latency 100 ms nhưng p99 3 giây, bursts hoặc slow downstream có thể làm active slots bị giữ lâu, pending queue tăng, rồi các requests mới phải chờ. Với H1, mỗi long request có thể chiếm một connection; với H2/H3, nó chiếm stream capacity và chia sẻ connection resources.

Không được đặt giới hạn bằng **average latency** mà không xét variance/burstiness, tail latency, memory và rejection policy.

### 22.3. Bound thông lượng lý tưởng cho H1

Với \(N\) HTTP/1.1 connections, mỗi connection chỉ có **một active request** và latency trung bình \(W\) không đổi, một bound trực quan:

\[
\text{Throughput} \approx \frac{N}{W}
\]

Ví dụ \(N=10\), \(W=0.2\ \text{s}\) → khoảng 50 req/s trong mô hình lý tưởng. Đây **không phải guarantee thực tế**: think time, RTT, pool scheduling, CPU/DB/network, cache, retries và backend limits có thể khiến kết quả khác.

### 22.4. Một ví dụ queue

```text
Client admission target: 40 active requests
Origin stable capacity:  30 concurrent requests
Incoming burst:          120 requests

Nếu cho 120 cùng chạy:
  30 được backend xử lý,
  90 có thể dồn vào downstream queue, tốn buffers/timeouts.

Nếu giới hạn 40 và có bounded queue:
  pressure được nhìn thấy/giới hạn sớm,
  có chỗ cho fail-fast hoặc backpressure theo policy.
```

**Không có quy tắc rằng limit=40 luôn đúng.** Cần đo queue wait, throughput, p95/p99, error rate và capacity của service được gọi.

## 23. Cách chọn giới hạn pool an toàn

Một quy trình có kiểm soát:

1. **Chọn workload**: requests per second, payload sizes, upload/download, streaming, các origins.
2. **Đo latency** của downstream: p50/p95/p99, không chỉ average.
3. **Xác định HTTP version thực**: H1/H2/H3, HTTP/2 SETTINGS và QUIC stream credits.
4. **Kiểm tra backend capacity**: worker/DB pool/rate-limit/gateway.
5. **Đặt giới hạn khởi đầu vừa phải** cho per-route, total, pending queue, application in-flight.
6. **Tách acquire timeout khỏi response deadline** để biết client chờ ở đâu.
7. **Áp backpressure/cancellation** và bounded memory.
8. **Load-test có kiểm soát** với warm/cold connections, steady/burst traffic.
9. **Theo dõi throughput, p95/p99, pending, leased/idle, server errors và retry count**.
10. **Điều chỉnh dần** từng giới hạn theo bằng chứng, có kế hoạch rollback.

### 23.1. Pool quá nhỏ

Dấu hiệu:
- Per-route/total **leased ≈ max** trong thời gian dài.
- **Pending acquire** tăng.
- Handler origin có lúc nhàn, nhưng client requests chưa gửi.
- Acquire timeout/rejection tăng trước khi có HTTP response.
- p95/p99 tăng chủ yếu trước `request_sent`.

### 23.2. Pool quá lớn

Dấu hiệu:
- Origin worker/DB pool bị quá tải.
- CPU/memory/file descriptors tăng mạnh.
- Rất nhiều idle TCP/TLS/QUIC connections.
- Retry storm làm tình hình xấu hơn.
- Tổng throughput không tăng dù connections tăng; p99 và errors lại tăng.
- L4 LB/connection stickiness tạo lệch tải.

### 23.3. Pool phù hợp nhưng latency vẫn cao

Có thể do:
- DB query/lock chậm.
- HTTP/2 TCP packet loss/HOL.
- QUIC congestion/flow-control stalls.
- QPACK blocked header sections.
- Header/body quá lớn hoặc content compression sai.
- Cache MISS hoặc revalidation latency.
- Redirect chain hoặc authentication/token refresh.
- Connection establishment/certificate validation.

**Pool là một mắt xích; không phải mọi latency đều do pool.**


## 24. CDN, gateway và origin: mỗi hop có pool riêng

Trong thực tế, client không nhất thiết nói trực tiếp với origin. Một hệ thống có thể:

```mermaid
flowchart LR
    B["Browser\nH3 QUIC connections"] --> E["CDN Edge\nFrontend H3, upstream pool"]
    E -->|"H2/TLS TCP"| G["API Gateway\nH2 inbound, H1 upstream pool"]
    G -->|"H1/TCP TLS"| O["Java Origin\nWorker/DB pools"]
    O --> DB["Database"]
```

Ở từng chặng:

| Chặng | Tài nguyên có thể cạn | Ai thấy lỗi/chậm? |
| --- | --- | --- |
| Browser → CDN | QUIC stream credits, congestion, edge admission | Browser thấy pending/timeout |
| CDN → gateway | H2 connections, active streams, upstream acquire queue | CDN giữ frontend request và chờ |
| Gateway → origin | H1 per-route pool, idle/stale sockets | Gateway chờ acquire/reconnect |
| Origin → database | DB connection pool, locks, query queue | Handler xử lý chậm hoặc timeout |
| CDN cache | HIT/MISS/revalidation | Cache HIT có thể không cần upstream |

### 24.1. Một ví dụ pool upstream cạn

```mermaid
sequenceDiagram
    participant B as Browser H3
    participant E as CDN
    participant G as API Gateway
    participant O as Java Origin

    B->>E: H3 stream 0 GET /fast
    E->>G: H2 stream 1 GET /fast
    Note over G: Upstream H1 pool tới origin đã đạt max
    Note over O: Origin chưa nhận request /fast
    G->>G: Pending acquire 600 ms
    G->>O: H1 GET /fast khi có connection
    O-->>G: 200 sau 20 ms handler
    G-->>E: H2 :status=200 + DATA
    E-->>B: H3 :status=200 + DATA
```

Client nhìn thấy `h3`, nhưng nguồn chậm là **HTTP/1.1 upstream pool của gateway**. Tăng QUIC MAX_STREAMS ở browser **không trực tiếp giải quyết** việc gateway không có H1 connection tới origin.

### 24.2. Backpressure giữa các chặng

Một proxy L7 đọc body upstream và ghi xuống client có thể chịu:

- Upstream read nhanh hơn downstream write.
- Downstream client đọc body rất chậm.
- H2/QUIC flow-control windows không tăng đủ nhanh.
- Memory buffer accumulation nếu proxy không bounded.
- Request upload streaming mà upstream đang chờ connection slot.

Một proxy khỏe phải có **bounded buffering, streaming/backpressure và cancellation** theo thiết kế. Chuyển đổi h3↔h2↔h1 phải giữ HTTP framing semantics.

### 24.3. Route affinity và connection stickiness

Nếu một H2 upstream connection từ CDN gắn với một gateway instance, nhiều streams có thể cùng dồn lên instance đó. L7 load balancing theo request có thể giúp phân phối, nhưng không có bảo đảm nếu policy routing/sticky session bắt buộc.

Không kết luận một pool có tổng 20 connections là tự động phân đều 20 backends.

## 25. Cache và connection pool: ít request hơn khác connection nhiều hơn

HTTP cache ảnh hưởng số lần phải gọi upstream, từ đó giảm áp lực connection pool.

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN Cache
    participant O as Origin

    C->>E: GET /v1/products/42
    alt Fresh cache HIT
        E-->>C: 200 + body cached
        Note over O: Không cần acquire upstream pool cho request này
    else Cache MISS
        E->>O: Acquire upstream connection và GET /v1/products/42
        O-->>E: 200 + representation
        E-->>C: 200 + body
    end
```

### 25.1. Conditional GET và ETag

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product42-v7"
Accept-Language: vi

```

Nếu chưa thay đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "product42-v7"
Vary: Accept-Language

```

`304` **không có response body**. Cache có representation cũ hợp lệ có thể reuse, giảm bytes cần truyền và thời gian giữ connection/stream trong một số workload. Nhưng conditional GET **vẫn là một HTTP request** có thể cần upstream lease nếu cache không phục vụ tại chỗ.

### 25.2. Cache HIT không cấp thêm connection

Cache làm giảm upstream workload; nó **không thay** `maxConnTotal`, `SETTINGS_MAX_CONCURRENT_STREAMS`, `MAX_STREAMS`, TCP congestion window hay QUIC MAX_DATA. Không gọi HPACK/QPACK dynamic tables là response caches: chúng chỉ nén header fields.

### 25.3. Dữ liệu riêng cần cache policy đúng

- `Cache-Control: private` hạn chế shared cache tái sử dụng response riêng.
- `Cache-Control: no-store` chỉ thị không lưu theo HTTP caching semantics.
- `Cache-Control: no-cache` có thể cho phép lưu nhưng cần revalidation trước reuse.
- `Vary: Accept-Language` phân biệt cached variants khi representation thay đổi theo ngôn ngữ.
- Authenticated/private endpoints không nên bị cache công khai tùy tiện để “giảm connection pool load”.

## 26. Redirect có thể chuyển sang route và pool khác

Response có thể:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://files.example.test/reports/42
Content-Length: 0

```

Nếu HTTP client theo redirect:

1. Request đầu tới `api.example.test` dùng pool/route tương ứng.
2. Client nhận `308 Location` và xác định method/body semantics.
3. Một **request HTTP mới** tới `files.example.test` có thể cần route, DNS, connection/ALPN khác.
4. Có thể phát sinh acquire/connect/TLS queue ở đích mới.
5. Cần bảo vệ Authorization/cookie scope và redirect count/deadline.

**`307` và `308` giữ method/body** khi tự theo; `303` thường chuyển sang GET trừ HEAD; `301`/`302` có hành vi lịch sử với một số POST. Không được xem redirect chain là một request duy nhất khi tính total connection/resource consumption.

### 26.1. Vì sao redirect có thể gây timeout?

Một HTTP client có per-route=5 cho route A nhưng route B đã đầy. Request được redirect tới route B có thể chờ acquire mới mặc dù route A còn slots. Nếu chỉ nhìn log “GET đầu nhanh”, sẽ bỏ qua request thứ hai.

### 26.2. Alt-Svc khác HTTP redirect

`Alt-Svc: h3=":443"; ma=3600` quảng bá alternative service cho **cùng origin**; client có thể chọn QUIC/H3 connection theo policy. Nó không tự tạo response `3xx`, không đổi target URL và không bảo đảm request hiện tại dùng H3.

Pool H3 và H2 có thể cùng tồn tại trong giai đoạn thử/fallback; **đếm connection theo transport/version**, không gộp chúng thành một TCP pool.

## 27. Content negotiation và body size ảnh hưởng thời gian giữ lease

Hai requests cùng URL nhưng khác `Accept`/`Accept-Language` có thể nhận response kích thước rất khác nhau:

```text
Request A:
  GET /v1/reports/7
  Accept: application/pdf
  Accept-Language: vi

Request B:
  GET /v1/reports/7
  Accept: application/json
  Accept-Language: en
```

Nếu A trả PDF 200 MB, B trả JSON 2 KB:

- Ở HTTP/1.1 một connection đang trả PDF có thể bị giữ đến khi body hoàn chỉnh/đóng.
- Ở H2/H3 streams riêng, B có thể hoàn tất sớm hơn A nhưng vẫn chia sẻ connection flow/congestion budget.
- Một cache với `Vary` đúng có thể tránh network request cho representation đã lưu.
- `Content-Encoding: gzip`/`br` có thể giảm body bytes, gián tiếp giảm thời gian giữ tài nguyên.
- HPACK/QPACK nén **headers**, không phải application body.
- `Content-Type: application/pdf` là media type; không xác định connection-pool group.

**Đừng tăng pool chỉ vì response lớn** nếu thay bằng streaming, pagination, ranges hoặc nén phù hợp có thể giải quyết nhu cầu thực tế tốt hơn.

## 28. HTTP status không phải pool event

Một lỗi thường gặp là thấy request fail rồi gán một mã HTTP chung, dù request **chưa được gửi**.

| Hiện tượng | Có HTTP response thật? | Cách phân loại |
| --- | --- | --- |
| Acquire timeout trước gửi | **Không bắt buộc** | Client-side pool/resource error |
| DNS lookup failure | **Không** | Name resolution error |
| TCP connect refused/timeout | **Không** | Network/connect error |
| TLS certificate/ALPN failure | **Không** | TLS handshake error |
| H2 stream limit queue | **Chưa** cho request đang queue | Client/peer stream capacity |
| QUIC MAX_STREAMS blocked | **Chưa** cho stream chưa mở | Transport stream-initiation budget |
| HTTP `429 Too Many Requests` | **Có** | Rate-limit policy response |
| HTTP `503 Service Unavailable` | **Có** | Server/gateway tạm không phục vụ |
| HTTP `504 Gateway Timeout` | **Có** nếu gateway gửi | Upstream timeout response |
| HTTP `502 Bad Gateway` | **Có** nếu gateway gửi | Upstream failure response |
| HTTP `421 Misdirected Request` | **Có** | Authority/connection routing không phù hợp |
| H2 `RST_STREAM` | Không tự có | Stream reset/protocol signal |
| H3 QUIC `CONNECTION_CLOSE` | Không tự có | Transport connection close |
| HTTP `200` nhưng body bị cắt | Có status, **response không hoàn chỉnh** | Transfer failure |

### 28.1. Status 0 không phải HTTP status chuẩn

Một SDK dùng `status=0` để chỉ network failure là **quy ước ứng dụng**, không phải mã HTTP chuẩn. Đừng đưa vào thống kê server `5xx` mà không gắn nhãn riêng.

### 28.2. H2 GOAWAY và idle close

Một pooled H2 connection có thể nhận **`GOAWAY`** khi server drain, hoặc connection bị đóng do network/idle policy. Thư viện cần tránh cấp request mới trên connection không còn chấp nhận streams; đôi khi phải mở connection khác và phân loại request đã/ chưa xử lý đúng.

Đó là lifecycle/protocol issue, không mặc định HTTP `503`.

### 28.3. HTTP success cần body hoàn chỉnh

Một response có headers `:status=200` nhưng body chưa nhận đủ rồi stream bị reset **không phải transfer hoàn chỉnh**. Kiểm tra HTTP/2 END_STREAM hoặc H3 QUIC FIN, Content-Length nếu có, và application checksum/integrity. Không release/cancel rồi ghi nhận toàn bộ operation thành công chỉ dựa vào status.

## 29. Retry: phân biệt trước và sau khi request được gửi

### 29.1. Pool acquire timeout trước network send

```mermaid
sequenceDiagram
    participant A as Application
    participant P as HTTP Client Pool
    participant O as Origin

    A->>P: POST /v1/orders, chờ acquire
    Note over P: Không có slot; chưa gửi request
    P-->>A: Acquire timeout
    Note over O: Chưa nhận POST từ attempt này
```

Nếu **đã xác minh** request hoàn toàn chưa được gửi, có thể cân nhắc enqueue lại theo retry/admission policy. Nhưng phải tránh backlog vô hạn và đảm bảo timeout từ thư viện thật sự xảy ra **trước bước send**.

### 29.2. Response bị mất sau khi origin commit

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Committed
    Note over C,G: Pooled connection stale/reset hoặc network mất trước response
    O-->>G: HTTP 201 Created + Location
    Note over C: Không biết chắc order đã được tạo
```

Client không nhận `201` **không chứng minh** origin chưa commit. Retry `POST` mù quáng có thể tạo đơn trùng.

### 29.3. Method semantics

| Method | Semantics cơ bản | Cân nhắc retry |
| --- | --- | --- |
| `GET`/`HEAD` | Safe, idempotent | Thường có thể retry có giới hạn nếu endpoint đúng semantics |
| `PUT` | Idempotent theo intended effect | Xét `If-Match`/ETag và side effects |
| `DELETE` | Idempotent theo intended effect | Kết quả status lần sau có thể khác |
| `POST` | Không idempotent mặc định | Server-backed idempotency key/đối soát |
| `PATCH` | Không idempotent mặc định | Phụ thuộc patch format và business contract |

### 29.4. Idempotency-Key

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-req-001

{"productId":42,"quantity":1}
```

Một API có thể triển khai `Idempotency-Key` để nhận diện cùng operation khi retry. **Header tự nó không bảo đảm** xử lý đúng một lần: server cần gắn key với payload, lưu trạng thái/output và xử lý concurrent duplicates.

### 29.5. Retry amplification

Nếu client retry 3 lần, gateway retry 3 lần và service adapter retry 3 lần, workload có thể bị khuếch đại, tiếp tục làm đầy connection pools và tạo queue. Hãy chọn tầng retry chịu trách nhiệm, số attempts tối đa, backoff/jitter và **total deadline**.

**Tăng pool limit mà giữ retry storm có thể làm overload nghiêm trọng hơn.**

## 30. Observability: nhìn đồng thời queue, connection và stream

Một dashboard hữu ích không chỉ vẽ “number of connections” mà nên phân biệt:

| Nhóm metric | Nên quan sát | Tác dụng |
| --- | --- | --- |
| Client admission | active requests, queued tasks, rejected tasks | Bị chặn trước thư viện chưa? |
| Pool route/total | max, leased, available/idle, pending acquire | Pool có cạn không, cạn route nào? |
| Acquisition | p50/p95/p99 acquire latency, timeouts | Request chờ slot bao lâu? |
| Connect/TLS/QUIC | new connection count, handshake latency/errors | Tốn setup hay reuse? |
| Reuse/eviction | reuse hit, idle close, TTL expiry, stale failures | Kết nối sống lâu có hiệu quả? |
| HTTP version | actual H1/H2/H3 per hop | Có multiplexing thật không? |
| H2 streams | active streams, SETTINGS limit, queue wait | Thiếu stream slots? |
| H2 DATA | stream/connection flow windows | DATA bị chặn bởi flow control? |
| H3 QUIC | MAX_STREAMS/MAX_DATA/RTT/loss | Bị stream credits hay network? |
| Gateway | upstream pool wait, cache status, route | Ai tạo response, có tới origin không? |
| Origin | handler queue, DB pool wait, SQL duration | Backend xử lý chậm hay chưa nhận? |
| HTTP response | status, body complete, retries | Thành công thực hay partial? |
| Capacity | CPU, memory, file descriptors | Pool lớn có quá tốn tài nguyên? |

### 30.1. Một trace mẫu dễ hiểu

```text
Tất cả timestamps minh họa:

Client:
  t=0      task created
  t=10     app admission permit
  t=10     pool acquire started
  t=610    pool acquire succeeded
  t=615    HTTP GET HEADERS sent
  t=640    response headers received
  t=645    response body complete
  t=646    lease released

Gateway:
  t=617    request received
  t=625    upstream response ready
  t=640    response forwarded

Origin:
  t=620    handler started
  t=630    handler completed
```

Kết luận có căn cứ: request mất khoảng **600 ms trong pool acquire**, còn origin handler chỉ khoảng 10 ms. Nên tìm active/idle/pending per-route, body leaks và long-lived requests trước khi điều chỉnh controller.

### 30.2. Một trace cho stream limit

```text
H2 connection:
  Peer SETTINGS_MAX_CONCURRENT_STREAMS = 2

t=0      stream 1 GET /events active
t=1      stream 3 GET /download active
t=2      request /fast created
t=600    stream 3 ends
t=605    request /fast assigned stream 5
t=610    HEADERS sent
t=630    response complete
```

Không phải thiếu TCP socket mới. Client có thể đang chờ **stream capacity** trên một H2 connection, hoặc tự quyết định không tạo connection khác. Muốn kết luận đúng, cần log client connection manager.

### 30.3. Đừng nhầm từ ngữ dashboard

Một thư viện có thể ghi “active connections” nghĩa là leased sockets; thư viện khác đếm **active network channels** hoặc **active streams**. Hãy biết metric definition trước khi so sánh 2 libraries. Một pool H2 có 1 active connection nhưng 100 active request streams là bình thường nếu peer/config cho phép.

## 31. curl và DevTools: thực hành xác minh protocol và connection reuse

### 31.1. Kiểm tra build

```bash
curl --version
```

Không phải mọi build `curl` có HTTP2/HTTP3/QUIC. Kiểm tra features trước; lỗi unsupported của công cụ **không chứng minh** server thiếu H3.

### 31.2. Quan sát từng phiên bản

```bash
# Thay hostname minh họa bằng endpoint thật được phép kiểm thử.

curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Chỉ nếu curl có HTTP/3/QUIC support:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'
```

Dùng:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'http=%{http_version} status=%{http_code} dns=%{time_namelookup} connect=%{time_connect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --http2 \
  'https://api.example.test/v1/products/42'
```

Actual version **chỉ thuộc curl → endpoint của transfer**, không tự tiết lộ upstream gateway→origin.

### 31.3. Quan sát reuse với nhiều URLs

```bash
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42' \
  'https://api.example.test/v1/products/43'
```

Một lần gọi curl với nhiều URLs có thể reuse connection nếu còn hợp lệ; verbose output có thể chỉ ra reuse. Nhưng:

- Đây không phải bằng chứng HTTP/1.1 **pipelining**.
- Không thể suy bao nhiêu pending lease từ một lệnh curl đơn giản.
- Redirect sang host khác, `Connection: close` hoặc transport error có thể thay connection.
- Muốn kiểm chứng pool saturation cần một client/load harness có concurrency và metrics.

### 31.4. Gửi đồng thời nếu curl hỗ trợ

```bash
curl --parallel --parallel-max 4 --http2 \
  --output /dev/null 'https://api.example.test/v1/products/41' \
  --output /dev/null 'https://api.example.test/v1/products/42' \
  --output /dev/null 'https://api.example.test/v1/products/43'
```

Lệnh thực hiện concurrent transfers theo công cụ, **không bảo đảm** tất cả dùng cùng H2 TCP connection; xem verbose/trace và server logs để xác minh stream/connection mapping.

### 31.5. Browser DevTools

Network panel thường có:

- Protocol: `h2`, `h3`, `http/1.1`.
- Queued/Stalled: có thể là client scheduler, pool slots, request prioritization hoặc nguyên nhân khác.
- Connection/TLS timing: chi phí tạo connection khi có.
- TTFB và Content Download.
- Cache/Service Worker source.
- Request initiator/redirect chain.

**DevTools “Stalled” không tự chứng minh “pool đầy”**. Phải đối chiếu client metrics/logs và server trace.

## 32. Một bài lab Java có thể lặp lại

Bài lab dùng **Java 17 JDK HttpServer** local để tạo hai endpoint:

- `/slow`: xử lý giả lập 800 ms.
- `/fast`: xử lý giả lập 20 ms.

Nó giúp phân biệt **client application concurrency**, **server worker queue** và **connection reuse**. **Nó không phải H2/H3 server** và không chứng minh TCP loss/HOL.

### 32.1. Local HTTP/1.1 server

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

public final class PoolLabServer {
    private static void serve(HttpExchange ex, long delayMs)
            throws IOException {
        try {
            if (!"GET".equals(ex.getRequestMethod())) {
                ex.getResponseHeaders().set("Allow", "GET");
                ex.sendResponseHeaders(405, -1);
                return;
            }

            try {
                Thread.sleep(delayMs);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                ex.sendResponseHeaders(503, -1);
                return;
            }

            byte[] data = ("{\"delayMs\":" + delayMs + "}")
                .getBytes(StandardCharsets.UTF_8);

            ex.getResponseHeaders().set(
                "Content-Type", "application/json");
            ex.getResponseHeaders().set(
                "Cache-Control", "no-store");

            ex.sendResponseHeaders(200, data.length);
            try (OutputStream output = ex.getResponseBody()) {
                output.write(data);
            }
        } finally {
            ex.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);

        server.createContext("/slow", ex -> serve(ex, 800));
        server.createContext("/fast", ex -> serve(ex, 20));
        server.setExecutor(Executors.newFixedThreadPool(8));
        server.start();

        System.out.println("Lab: http://127.0.0.1:8080");
    }
}
```

Biên dịch/chạy trong **thư mục lab do người học tạo**, không phải thao tác worker thực hiện:

```bash
javac --add-modules jdk.httpserver PoolLabServer.java
java --add-modules jdk.httpserver PoolLabServer
```

### 32.2. Kiểm tra tuần tự từ curl

```bash
curl --verbose --http1.1 \
  'http://127.0.0.1:8080/slow' \
  'http://127.0.0.1:8080/fast'
```

Nếu curl xử lý URLs lần lượt và reuse TCP connection, request `/fast` có thể chỉ được gửi sau response `/slow`. Đây là **client sequential behavior**, không tự là pipelining HOL.

### 32.3. Thử concurrent requests

```bash
curl --parallel --parallel-max 2 --http1.1 \
  --output /dev/null 'http://127.0.0.1:8080/slow' \
  --output /dev/null 'http://127.0.0.1:8080/fast'
```

Client có thể dùng **hai H1 TCP connections**, và `/fast` có thể hoàn tất sớm hơn. Để kiểm tra pool thật, cần xác nhận số connections bằng logs/metrics. JDK local server không có `SETTINGS_MAX_CONCURRENT_STREAMS` của HTTP/2.

### 32.4. Gợi ý thử với Apache HC5 pool

Từ ví dụ `ApacheClassicPoolDemo`:

1. Đặt `maxConnPerRoute=1`, tạo nhiều tasks gọi `/slow` và `/fast` tới cùng route.
2. Quan sát số leased/pending và thời gian acquire.
3. Đặt `maxConnPerRoute=2`, đo lại request concurrency.
4. Cố ý đọc response body chậm; quan sát lease.
5. Gọi `close/consume` đúng, đo pending giảm.
6. Thay `ConnectionRequestTimeout` thấp hơn queue wait, quan sát client-side failures **không có HTTP response**.
7. Giữ server worker pool đủ rộng để không lẫn với backend queue.
8. Không dùng benchmark này làm mặc định production: có overhead/scheduling/lab bias.

## 33. Checklist xử lý sự cố từng bước

1. **Xác nhận client/library version** và API pool thực được sử dụng.
2. **Xem actual protocol**: H1, H2 hay H3 trên từng hop?
3. **Định nghĩa queue**: application queue, pool pending, stream queue, proxy upstream queue hay DB pool?
4. **Đọc max total/per-route** và giá trị active/leased/available/pending tương ứng.
5. **Kiểm tra body lifecycle**: streams có bị bỏ quên, chưa consume/close/cancel không?
6. **Xem long-lived requests**: SSE, download, streaming giữ slots bao lâu?
7. **Tách acquire/connect/TLS/response/total deadlines**.
8. **Kiểm tra connection reuse/idle close/TTL**: stale sockets, GOAWAY, reconnect rate.
9. **Xem H2 SETTINGS/QUIC stream credits** nếu dùng multiplexing.
10. **Xem TCP/QUIC flow/congestion** nếu response body chậm dù có slot.
11. **Kiểm tra proxy/LB**: frontend và upstream pools độc lập, L4/L7 routing.
12. **Kiểm tra cache**: HIT/MISS, `ETag`/`304`, `Vary`; request có tới origin không?
13. **Kiểm tra redirect**: request mới sang route/authority khác, credential scope.
14. **Tách HTTP status khỏi network error** và xác minh body complete.
15. **Đối soát POST/PATCH** nếu có thể đã commit trước lỗi response.
16. **Đo sau điều chỉnh**: throughput, p50/p95/p99, pending, errors, memory, server saturation.

### 33.1. Bảng triệu chứng → giả thuyết

| Triệu chứng | Giả thuyết cần kiểm tra | Không nên kết luận ngay |
| --- | --- | --- |
| Pending acquire cao, per-route leased=max | Pool route bị bão hòa | Server SQL chậm |
| Pending cao, total=max nhưng từng route chưa max | Global pool limit | Chỉ một route bị lỗi |
| Pool có idle sockets nhưng connect mới nhiều | Stale/TTL/route mismatch/validation | Keep-alive luôn bị vô hiệu |
| H1 body chưa close, pool hết slots | Resource lifecycle leak | Server trả `429` |
| H2 một socket, nhiều requests chạy | Stream multiplexing | Pool chỉ có concurrency=1 |
| H2 streams queue | SETTINGS limit/client policy | TCP connect timeout |
| H3 stream chưa mở | QUIC MAX_STREAMS/client policy | MAX_DATA nhất định cạn |
| H3 stream mở, data đứng | QUIC flow/congestion/QPACK/app | Pool max total chắc chắn sai |
| Gateway tạo `504` | Upstream timeout | Client connection acquire timeout |
| Browser h3, origin h1 | Per-hop version conversion | Một bên báo sai |
| Tăng pool mà p99 tăng | Downstream contention/overload | Luôn cần tăng thêm |
| POST response mất | Outcome nghiệp vụ không chắc | Được retry vô điều kiện |

## 34. Các hiểu lầm thường gặp

- **“Connection pool là HTTP session pool.”** Sai. Socket/QUIC connection không phải user session.
- **“Một connection chỉ chứa một HTTP request ở mọi version.”** Sai. H2/H3 có streams.
- **“Một H2 connection có 100 streams nghĩa là có 100 TCP sockets.”** Sai.
- **“Pool max total và per-route là cùng một giới hạn.”** Sai. Cả hai có thể chặn độc lập.
- **“Per-route luôn giống per-origin trong mọi thư viện.”** Sai. Route grouping theo library/proxy/tunnel.
- **“Per-route=10 nghĩa là 10 requests/giây.”** Sai. Đó là giới hạn connection count của manager.
- **“Pool=10 luôn có tối đa 10 requests đang chạy.”** Không đúng với H2/H3 multiplexing.
- **“Có idle connection thì client chắc chắn reuse.”** Sai. Route, TLS, idle state và policy quyết định.
- **“Tăng connectTimeout giúp giảm acquire queue.”** Sai. Hai giai đoạn khác nhau.
- **“Acquire timeout tạo HTTP 504 từ origin.”** Không. Có thể chưa có request mạng.
- **“Có HTTP `200` là lease đã release.”** Sai. Body có thể chưa được consume/closed.
- **“Close body sớm luôn giữ socket reusable.”** Sai. Có thể phải close H1 connection.
- **“HTTP/1.1 keep-alive là pipelining.”** Sai. Sequential reuse không phải pipeline.
- **“Java sendAsync(HTTP_1_1) chắc chắn pipelining.”** Sai. Có thể dùng nhiều TCP connections.
- **“HTTP/2 MAX_CONCURRENT_STREAMS là max TCP connections.”** Sai. Nó giới hạn streams.
- **“HTTP/2 WINDOW_UPDATE cấp thêm connection slots.”** Sai. Nó cấp DATA byte credit.
- **“HTTP/3 dùng H2 SETTINGS_MAX_CONCURRENT_STREAMS.”** Sai. QUIC dùng MAX_STREAMS và client policy.
- **“QUIC MAX_STREAMS chỉ là số active streams hiện tại.”** Sai. Là stream-initiation credits có thể tăng.
- **“H3 không có flow control vì chạy UDP.”** Sai. QUIC có MAX_DATA/MAX_STREAM_DATA.
- **“Mỗi HTTP/3 request là một UDP socket.”** Sai. Nhiều streams dùng chung QUIC connection.
- **“Một pooled connection sống mãi dù LB đổi DNS/timeout.”** Sai. TTL/idle/stale/routing ảnh hưởng.
- **“Tăng pool vô hạn luôn tăng throughput.”** Sai. Có thể quá tải backend.
- **“DB pool=8 nên phải đặt HTTP pool=8.”** Không có quy tắc 1:1; cần xét workload và cách dùng.
- **“HTTP version client nhìn thấy là version origin dùng.”** Sai khi có L7 proxy/CDN.
- **“Cache HIT có nghĩa origin nhận GET.”** Sai. Có thể bỏ upstream.
- **“Alt-Svc làm đổi URL như redirect 308.”** Sai. Alternative giữ target origin.
- **“Redirect sang host mới vẫn dùng chắc chắn cùng pool route.”** Sai.
- **“Content-Encoding gzip làm HPACK/QPACK nén body.”** Sai. Các cơ chế khác nhau.
- **“Stalled trong DevTools chắc chắn pool đã đầy.”** Chưa đủ bằng chứng.
- **“HTTP 429 là connection-pool frame.”** Sai. Đây là HTTP rate-limit status.
- **“TLS handshake fail luôn trả HTTP 500.”** Sai. Có thể chưa có HTTP response.
- **“HTTP `200` headers là tải body thành công.”** Sai. Có thể truncated.
- **“Pool acquire timeout nghĩa là POST chưa commit trong mọi trường hợp.”** Sai; phải biết timeout ở attempt/giai đoạn nào.
- **“Idempotency-Key tự bảo đảm exactly once nếu server không triển khai gì.”** Sai.
- **“Đặt retry tại mọi tầng làm hệ thống mạnh hơn.”** Sai. Retry amplification có thể làm pool/backend quá tải.

## 35. Tình huống tự kiểm tra

**Tình huống A.** Client H1 pool max per-route=5, có 5 GET đang streaming chưa hoàn tất và GET thứ sáu mới tới. Nó có thể phải chờ gì?

**Tình huống B.** HTTP/2 client có một TCP connection nhưng 10 requests active trên 10 streams. Có vi phạm ý nghĩa pool size=1 không?

**Tình huống C.** Pool max total=20, per-route=8. Route A đã có 8 connections, total mới 13. Vì sao request A tiếp theo vẫn có thể chờ?

**Tình huống D.** Pool max total=20, route A=6, B=7, C=7. Route D xin connection mới; per-route D còn capacity. Vì sao nó vẫn có thể chờ?

**Tình huống E.** Java 17 `HttpClient.Builder` có `setMaxConnPerRoute(8)` public API không?

**Tình huống F.** `HttpClient.Version.HTTP_2` được cấu hình nhưng `response.version()` in HTTP_1_1. Request thực tế dùng gì trên chặng Java?

**Tình huống G.** Một task chờ pool lease 900 ms rồi origin xử lý 20 ms. Nên tìm bottleneck ở đâu đầu tiên?

**Tình huống H.** `ConnectionRequestTimeout` hết hạn trước khi HTTP HEADERS gửi. Có bắt buộc origin trả HTTP `504` không?

**Tình huống I.** Client chỉ đọc status `200` của H1 response body 80 MB rồi bỏ quên body. Vì sao các requests sau có thể bị chậm?

**Tình huống J.** Đóng H1 response body trước EOF có chắc chắn socket vẫn reusable không?

**Tình huống K.** H2 server quảng bá `MAX_CONCURRENT_STREAMS=2`, hai streams đã active, client muốn mở request thứ ba. Tăng `WINDOW_UPDATE` có giải quyết thiếu stream slot không?

**Tình huống L.** H2 stream slot còn nhưng connection DATA window=0. Request có thể gửi response DATA ngay không?

**Tình huống M.** QUIC MAX_STREAMS bidi quota đã dùng hết, trong khi MAX_DATA còn nhiều. Tăng MAX_DATA có mở được stream mới không?

**Tình huống N.** H3 QUIC connection có streams 0/4/8. Có nghĩa là client đã dùng ba UDP sockets không?

**Tình huống O.** Browser h3 tới CDN, CDN h2 tới gateway, gateway h1 tới origin. Origin log HTTP/1.1 có phủ nhận browser h3 không?

**Tình huống P.** DNS A record của API đổi IP nhưng pooled TCP connection còn hoạt động. Client có lập tức chuyển sang IP mới không?

**Tình huống Q.** L4 load balancer phân phối theo connection; một H2 connection có rất nhiều streams. Có khả năng nhiều requests tập trung ở một backend không?

**Tình huống R.** `Connection: close` từ H1 peer sau response. Client có bắt buộc đưa socket cũ về idle reusable pool không?

**Tình huống S.** Server H2 gửi GOAWAY khi shutdown. Có phải mọi requests đang hoạt động đều nhận HTTP `503` không?

**Tình huống T.** HTTP `429` xuất hiện khi client tăng concurrency. Có thể kết luận pool max total bị vượt gây 429 tự động không?

**Tình huống U.** CDN cache HIT trả `200`. Có bắt buộc acquire upstream origin connection cho request đó không?

**Tình huống V.** Origin trả `304 Not Modified` cho conditional GET. `304` có body không, và nó làm giảm điều gì?

**Tình huống W.** Một redirect `308` dẫn sang hostname khác. Request mới có thể phải chờ pool route khác không?

**Tình huống X.** `GET /reports` trả 100 MB PDF, `GET /products` trả JSON 2 KB. Kích thước body tác động thế nào đến H1 lease và H2 streams?

**Tình huống Y.** Application có một semaphore 8 permits nhưng tạo 100.000 tasks chờ semaphore. Queue đã thật sự bounded chưa?

**Tình huống Z.** Origin DB pool chỉ có 8 connections, client tăng HTTP pool từ 20 lên 200. Có chắc p99 giảm không?

**Tình huống AA.** Client `POST /orders` đã gửi; origin commit nhưng response không tới. Retry ngay có rủi ro gì?

**Tình huống AB.** Apache HC5 configured max total=30/per-route=8. Metrics total leased=19, route A leased=8. Phải xem limit nào?

**Tình huống AC.** Browser DevTools ghi “Stalled” nhưng server log không có request. Có thể là queue ở client không? Cần metrics gì?

**Tình huống AD.** H2 connection đang chậm do TCP segment loss; tăng per-route connections liệu có chắc chắn giải quyết hết không?

**Tình huống AE.** Client thấy HTTP `200` headers rồi stream reset trước body complete. Có được ghi nhận download thành công không?

**Tình huống AF.** H3 client đã mở QUIC request stream nhưng field section QPACK chưa giải mã vì dynamic entry chưa đến. Đây là connection pool limit hay nguyên nhân khác?

### Gợi ý đáp án

1. **A:** Chờ connection lease/per-route capacity; long-lived streams đang giữ H1 connections.
2. **B:** Không. HTTP/2 multiplexes nhiều streams trên một TCP connection.
3. **C:** Route A đã đạt per-route limit dù total còn slots.
4. **D:** Global max total=20 đã đầy, dù route D còn per-route capacity.
5. **E:** Không. JDK 17 HttpClient public Builder không có setter đó; cần client khác/wrapper.
6. **F:** HTTP/1.1 trên chặng Java client.
7. **G:** Pool acquisition/route saturation, body leaks hoặc client queue.
8. **H:** Không. Có thể request chưa ra mạng, không có HTTP response từ origin.
9. **I:** Lease/body chưa hoàn tất nên connection có thể chưa reusable; pending queue tăng.
10. **J:** Không. Close sớm có thể làm socket phải đóng thay vì tái sử dụng.
11. **K:** Không. WINDOW_UPDATE tăng DATA credit; stream slot theo SETTINGS limit.
12. **L:** Không. DATA bị flow control chặn dù có stream slot.
13. **M:** Không. MAX_STREAMS mới cấp stream-initiation credits.
14. **N:** Không. Streams cùng dùng một QUIC connection/UDP path.
15. **O:** Không. HTTP version là per hop.
16. **P:** Không nhất thiết. Pooled connection tới IP cũ có thể tiếp tục tới khi bị đóng/evict.
17. **Q:** Có. L4 connection affinity có thể dồn nhiều H2 streams vào backend đó.
18. **R:** Không. Peer muốn đóng, không reuse socket ấy.
19. **S:** Không. GOAWAY là drain/lifecycle, không tự tạo `503` cho tất cả.
20. **T:** Không. `429` là HTTP rate-limit response, không phải pool frame.
21. **U:** Không. Cache HIT có thể bỏ upstream request.
22. **V:** `304` không có body; giảm representation bytes cần truyền lại khi revalidate.
23. **W:** Có. Redirect tạo request mới tới route/authority khác.
24. **X:** H1 lease có thể giữ tới cuối body; H2 có stream riêng nhưng chia sẻ flow/congestion resources.
25. **Y:** Chưa. Semaphore giới hạn permits, không giới hạn số tasks đang chờ; cần bounded queue.
26. **Z:** Không. Có thể chuyển bottleneck sang DB/worker pool và tăng p99.
27. **AA:** Có thể tạo order trùng; cần idempotency key/đối soát trạng thái.
28. **AB:** Per-route A=8 đã bão hòa dù total còn; xem pending/lease duration.
29. **AC:** Có. Xem application queue, client pool pending, stream/connection acquire timestamps.
30. **AD:** Không chắc. Có thể tăng chi phí mạng và resource; cần đo TCP loss, RTT, throughput, p99.
31. **AE:** Không. HTTP status không chứng minh body hoàn chỉnh; kiểm tra framing/length/integrity.
32. **AF:** QPACK dynamic-table dependency blocking; không tự là pool lease hoặc MAX_STREAMS limit.

---

**Ghi nhớ:** **Connection pool quản lý và tái sử dụng các kết nối; giới hạn song song của thư viện có thể nằm ở application tasks, per-route/total connections, pending acquire queues hoặc HTTP/2/3 stream credits**. Ở **HTTP/1.1**, client thông thường cần một connection cho một request đang hoạt động (không pipelining); ở **HTTP/2**, nhiều HTTP streams chia sẻ một TCP/TLS connection với `SETTINGS_MAX_CONCURRENT_STREAMS` và flow control; ở **HTTP/3**, nhiều QUIC streams chia sẻ một QUIC connection với `MAX_STREAMS`/`MAX_DATA`/`MAX_STREAM_DATA`. **Đừng lấy pool size làm request concurrency chung cho mọi giao thức.** Luôn đo **queued/acquire/connect/send/response/body complete/release** và kiểm tra actual protocol **từng hop**; đọc/đóng body đúng cách, giới hạn hàng đợi/retry, bảo vệ cache/redirect/auth semantics. **Acquire timeout trước khi gửi không có nghĩa server trả HTTP lỗi**, còn **mất response POST sau khi origin đã commit** đòi hỏi idempotency/đối soát trước khi retry.
