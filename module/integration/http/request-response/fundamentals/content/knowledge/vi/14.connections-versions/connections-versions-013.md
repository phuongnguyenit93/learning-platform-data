# Phân biệt HTTP keep-alive với TCP keepalive

Một dịch vụ Java gọi `GET /v1/products/42` mỗi phút. Lượt đầu thành công; lượt kế tiếp sau một khoảng không có request bỗng nhận lỗi `connection reset`. Nhóm phát triển thấy server hỗ trợ `Connection: keep-alive`, client bật **TCP keepalive**, và nghĩ kết nối “không thể chết”. Nhưng cả hai cơ chế đều **không bảo đảm** điều đó: một cơ chế cho phép **tái sử dụng HTTP connection**; cơ chế kia gửi **probe của TCP** nhằm phát hiện peer/path không còn phản hồi sau khi kết nối im lặng. Load balancer, NAT, server timeout và application state có thể còn những giới hạn riêng.

Ngược lại, một trình duyệt dùng HTTP/3 có thể giữ QUIC connection bằng **QUIC PING**; gọi đó là “TCP keepalive của HTTP/3” là không chính xác vì HTTP/3 **không chạy trên TCP**. Một client HTTP/2 có thể dùng cả **HTTP/2 PING** lẫn TCP keepalive trên cùng kết nối TCP/TLS, nhưng hai tín hiệu hoạt động ở **tầng khác nhau**, không thay cho nhau.

Bài này thuộc chương **Kết nối và phiên bản**, trong module **HTTP request–response fundamentals**. Ta sẽ đọc đúng URL, method, status code, header, body, TLS/ALPN, kết nối, cache, redirect và lỗi truyền tải; từ đó xử lý vấn đề “request đầu nhanh, request sau khi idle bị lỗi” mà không nhầm network liveness với HTTP semantics.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **HTTP keep-alive / persistent connection** trong HTTP/1.0 và HTTP/1.1.
2. Phân biệt `Connection: keep-alive`, `Connection: close` và header `Keep-Alive: timeout=...`; hiểu tính **hop-by-hop** của các field.
3. Hiểu vì sao **HTTP/1.1 mặc định persistent** khi thông điệp được phân định độ dài đúng và không có yêu cầu đóng kết nối.
4. Giải thích **TCP keepalive** qua `SO_KEEPALIVE`, khoảng idle trước probe, probe interval, số lần thử và điều kiện phát hiện đường TCP không còn hoạt động.
5. Phân biệt TCP keepalive với **TCP ACK thông thường**, **TCP retransmission**, **TCP receive window** và **TCP congestion control**.
6. Phân biệt **server idle timeout**, **client idle eviction**, **connection TTL**, **pool acquire timeout**, **read timeout**, **request deadline** và **user session timeout**.
7. Hiểu **HTTP/2 PING**, **HTTP/3/QUIC PING**, QUIC idle timeout và tại sao chúng khác TCP keepalive.
8. Giải thích vai trò của **reverse proxy, CDN, API gateway, LB, NAT, firewall** đối với kết nối nhàn rỗi.
9. Thực hành `curl`, Java 17 `HttpClient`, Java `Socket.setKeepAlive`, log connection reuse và packet-level observation.
10. Phân loại **close/FIN, reset/RST, blackhole, HTTP `408`/`421`/`502`/`503`/`504`**, tránh tự gán lỗi kết nối thành status do server tạo.
11. Tôn trọng **HTTP cache, redirect, content negotiation, authentication/session và idempotency** khi reconnect/retry.
12. Thiết kế cấu hình keep-alive có kiểm soát, tránh ping storm, connection leak, retry storm và request có side effect bị thực thi trùng.

## 2. Kết luận cốt lõi: hai chữ gần giống, hai câu hỏi khác nhau

| Cơ chế | Câu hỏi nó trả lời | Tầng | Tín hiệu ví dụ |
| --- | --- | --- | --- |
| **HTTP keep-alive** (persistence/reuse) | Sau một HTTP response, **connection có thể được dùng cho request tiếp không?** | HTTP/1.x connection semantics + HTTP client/server lifecycle | `Connection: close`; lịch sử `Connection: keep-alive` |
| **TCP keepalive** | Một TCP connection **không có dữ liệu ứng dụng** lâu rồi có còn peer/path phản hồi các probes không? | TCP/OS socket | `SO_KEEPALIVE`, TCP keepalive probes/ACK |
| **HTTP/2 PING** | Peer HTTP/2 trên connection này có phản hồi control frame không, RTT ra sao? | HTTP/2 frames | `PING` / `ACK` flag |
| **QUIC PING** | QUIC path/connection có cần packet ack-eliciting để duy trì liveness/idle state không? | QUIC transport (HTTP/3) | QUIC `PING` frame |
| **App heartbeat** | Một application-level subscription/session/consumer có còn tiến triển theo contract? | Application protocol | HTTP health request, SSE comment, WebSocket Ping/Pong |
| **Session expiration** | User còn được xác thực theo phiên/token policy không? | Authentication/application | Cookie/session store/token expiry |

**Không có cơ chế nào trong bảng tự bảo đảm những cơ chế còn lại đều hoạt động.** Ví dụ:

- HTTP persistent connection không có nghĩa TCP peer sẽ giữ socket mãi.
- TCP keepalive thành công không có nghĩa Spring controller/DB vẫn xử lý requests.
- HTTP/2 PING ACK không có nghĩa một HTTP request cụ thể sẽ nhận `200`.
- QUIC PING không làm refresh access token hết hạn.
- `Connection: keep-alive` không phải yêu cầu server giữ một user session.
- HTTP status `200` không chứng minh TCP connection còn mở sau response.

### 2.1. Bản đồ các tầng

```mermaid
flowchart TB
    A["Ứng dụng: login, session, business request"] --> B["HTTP request-response semantics"]
    B --> C["HTTP/1.1 persistence / HTTP/2 streams / HTTP/3 streams"]
    C --> D["HTTP/2 PING hoặc QUIC PING nếu phù hợp"]
    C --> T["TCP/TLS connection khi dùng H1/H2"]
    T --> K["TCP SO_KEEPALIVE: probe khi TCP idle"]
    C --> Q["QUIC/UDP connection khi dùng H3"]
    K --> N["Network: NAT / firewall / LB / router"]
    Q --> N
```

Sơ đồ khái niệm, không ngụ ý HTTP/2 PING đi qua QUIC hay HTTP/3 dùng TCP.

## 3. HTTP keep-alive: tái sử dụng một kết nối cho nhiều HTTP messages

Một HTTP request có method, target URI, headers và có thể có body; response có status, metadata và có thể có body. Ở HTTP/1.1, **persistent connection** cho phép nhiều cặp request–response được gửi trên **cùng TCP connection** theo thời gian mà không cần tạo lại TCP/TLS connection cho mỗi lượt.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    C->>S: TCP connect + TLS (nếu HTTPS)
    C->>S: GET /v1/products/42
    S-->>C: HTTP/1.1 200 + body hoàn chỉnh
    Note over C,S: Connection vẫn mở, có thể idle rồi reuse
    C->>S: GET /v1/products/43 trên cùng connection
    S-->>C: HTTP/1.1 200 + body hoàn chỉnh
    Note over C,S: Có thể tiếp tục reuse nếu peer/policy cho phép
```

Lợi ích chính là **tránh lặp lại setup connection/handshake** và giảm overhead. Nó không nhất thiết làm HTTP business handler nhanh hơn.

### 3.1. HTTP/1.0: không persistent mặc định

Ở HTTP/1.0, connection thường **đóng sau mỗi exchange** trừ khi client/server hỗ trợ và trao đổi cơ chế keep-alive mở rộng tương ứng.

Một ví dụ lịch sử:

```http
GET /v1/products/42 HTTP/1.0
Host: api.example.test
Connection: keep-alive

```

Server có thể hỗ trợ extension, nhưng **không được giả định mọi peer HTTP/1.0 đều hiểu giống nhau**.

### 3.2. HTTP/1.1: persistent là mặc định khi đủ điều kiện

Với HTTP/1.1, connections mặc định có thể persistent nếu:

- HTTP message framing hợp lệ, phía nhận biết **đâu là điểm kết thúc body**.
- Không có `Connection: close` yêu cầu đóng.
- Peer/client/server/proxy không kết thúc kết nối vì timeout, resource, lỗi hay policy.
- Connection còn khỏe và HTTP stack cho phép reuse.

**Không phải thêm `Connection: keep-alive` thì HTTP/1.1 mới có reuse.** Trong HTTP/1.1 nó thường dư thừa khi trao đổi message bình thường.

### 3.3. Connection: close là tín hiệu quan trọng

Ví dụ client có thể yêu cầu không giữ persistent connection:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: close

```

Response server có thể báo đóng sau response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9
Connection: close

{"id":42}
```

Sau khi response hoàn chỉnh, kết nối không còn là reusable connection cho exchange tiếp theo. **`Connection: close` không đồng nghĩa HTTP `500`**; request vẫn có thể trả `200 OK`.

### 3.4. “HTTP/1.1 mặc định persistent” không có nghĩa kết nối sống vô hạn

Server/proxy vẫn có thể đóng idle socket vì:

- Idle timeout.
- Connection max age/TTL, số request tối đa.
- Shutdown/rolling deployment.
- Capacity pressure/file descriptor limits.
- Load balancer/NAT/firewall state hết hạn.
- Lỗi TCP/TLS/HTTP protocol.

Vì thế **persistent** mô tả khả năng **reuse**, không phải một lời cam kết về tuổi thọ.

## 4. Hai header dễ bị nhầm: Connection và Keep-Alive

### 4.1. Connection: keep-alive

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: keep-alive

```

Tên token `keep-alive` gắn với cơ chế giữ connection; ở HTTP/1.1 nó thường không cần thiết để bật persistence. Không nên lạm dụng nó như một “lệnh cưỡng bức” server không bao giờ đóng socket.

### 4.2. Keep-Alive: timeout=5, max=100

Một server HTTP/1.x có thể gửi response dạng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9
Connection: keep-alive
Keep-Alive: timeout=5, max=100

{"id":42}
```

Ý định thường gặp:

- `timeout=5`: server gợi ý thời gian **idle** khoảng 5 giây mà nó có thể cho phép connection tồn tại.
- `max=100`: gợi ý số HTTP requests còn/được phục vụ theo implementation, **không phải HTTP status** hay byte limit.
- Đây là cơ chế header truyền thống/extension với hành vi hỗ trợ khác nhau giữa implementations. **Không phải lời hứa server sẽ giữ socket chính xác 5 giây hay phục vụ đúng 100 requests**.
- Client có thể áp chính sách **ngắn hơn**, và LB/NAT/firewall có thể kết thúc sớm hơn.

### 4.3. Header field và protocol option khác nhau

| Chuỗi | Ý nghĩa | Có làm gì? |
| --- | --- | --- |
| `Connection: keep-alive` | Connection option của HTTP/1.x | Biểu đạt persistence theo ngữ cảnh, thường thừa với H1.1 |
| `Keep-Alive: timeout=5` | Metadata/gợi ý HTTP/1.x (nếu được hỗ trợ) | Có thể ảnh hưởng reuse/idle policy; không buộc peer |
| `Connection: close` | Connection option HTTP/1.x | Báo connection sẽ không tiếp tục persistent |
| `SO_KEEPALIVE=true` | Socket option TCP | Bật TCP keepalive probes khi TCP idle theo OS settings |
| `HttpClient.Version.HTTP_2` | Java HTTP client preferred version | Không bật/tắt TCP keepalive |
| `Cache-Control: max-age=60` | HTTP cache freshness | Không đặt socket idle lifetime |
| `server.servlet.session.timeout` | Session timeout (tùy Spring config) | Không đồng nghĩa TCP connection timeout |

### 4.4. Connection và Keep-Alive là hop-by-hop

`Connection` là **hop-by-hop field**: khi qua proxy, nó điều khiển chặng kết nối **hiện tại**, không phải một cam kết xuyên mọi proxy.

```mermaid
flowchart LR
    B["Browser"] -->|"H1.1 connection A"| E["Edge proxy"]
    E -->|"H2 connection B"| G["Gateway"]
    G -->|"H1.1 connection C"| O["Origin"]
```

Nếu browser nói `Connection: close` ở kết nối A, điều đó **không bắt buộc gateway phải đóng kết nối C tới origin**. Reverse proxy có thể giữ/reuse upstream connection riêng theo policy.

Một proxy HTTP/1.x phải xử lý hop-by-hop fields đúng chuẩn, loại bỏ connection-specific fields khi forward, tránh giữ lại một danh sách `Connection` từ untrusted client gây sai nghĩa hay request smuggling.

### 4.5. HTTP/2 và HTTP/3 không dùng Connection header

Trong **HTTP/2** và **HTTP/3**, connection-specific header fields như `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding` và `Upgrade` **không được gửi theo kiểu HTTP/1.1** (với những ngoại lệ rất hạn chế như `TE: trailers` theo quy tắc).

- Không gắn `Connection: keep-alive` vào HTTP/2 HEADERS để “giữ stream”.
- Không gắn `Keep-Alive: timeout=30` vào HTTP/3 HEADERS để tăng QUIC idle timeout.
- Những fields bị cấm có thể khiến message bị coi là malformed/protocol error.
- Persistent connection của H2/H3 là đặc tính của transport/connection/streams; **không bật bằng HTTP/1.1 hop-by-hop header**.

## 5. HTTP message framing quyết định connection có reusable không

HTTP/1.1 chỉ có thể gửi request mới trên cùng connection nếu parser biết **response trước kết thúc ở đâu**.

### 5.1. Body có Content-Length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
```

Parser biết response có 9 octets body. Nếu server còn giữ connection, client có thể xử lý exchange tiếp theo mà không nhầm bytes.

### 5.2. Chunked transfer coding

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Content-Type: text/plain

5
hello
0

```

Đây là ví dụ đơn giản của chunked encoding (các dòng kết thúc bằng CRLF trên wire). Chunk `0` kết thúc chunked body, không phải dấu hiệu TCP socket phải đóng. HTTP/2/3 **không dùng `Transfer-Encoding: chunked`** để framing DATA.

### 5.3. Body được phân định bởi đóng kết nối

Ở một số response HTTP/1.x, việc đóng connection có thể là **cơ chế delimiting body** khi không có length/chunked phù hợp. Trong trường hợp này không thể đồng thời giữ connection persistent cho request tiếp theo: EOF của connection đã tham gia xác định điểm kết thúc.

### 5.4. Những trường hợp không có body

- Response cho `HEAD` không mang message body.
- `204 No Content`, `304 Not Modified` không mang response content theo HTTP semantics.
- Một số trường hợp `1xx` informational response có quy tắc framing riêng.
- HTTP CONNECT tunnel và protocol upgrade là tình huống đặc biệt, không áp dụng logic “đọc JSON body xong rồi reuse” một cách máy móc.

**Không dựa vào chỉ HTTP status `200` để xác nhận response body đã hoàn chỉnh**. Nếu body bị cắt do reset, client không được âm thầm coi exchange thành công.

## 6. Connection pool và HTTP keep-alive phối hợp ra sao?

Một HTTP client thường có **connection pool** quản lý connections đang active hoặc idle và quyết định reuse.

```mermaid
flowchart TD
    A["Application phát GET"] --> B["Client connection pool"]
    B --> C{"Có idle reusable connection?"}
    C -->|"Có"| D["Reuse connection, bỏ qua connect/TLS"]
    C -->|"Không"| E["Mở TCP/TLS connection mới nếu còn budget"]
    D --> F["Send HTTP request"]
    E --> F
    F --> G["Receive status/headers/body"]
    G --> H{"Message hoàn chỉnh và connection hợp lệ?"}
    H -->|"Có"| I["Return connection to pool / tiếp tục streams"]
    H -->|"Không"| J["Close/evict; xử lý lỗi/cancel"]
    I --> B
```

### 6.1. Một connection idle không tương đương một phiên đăng nhập

- Pool có thể giữ TCP/TLS connection sau response `401 Unauthorized`.
- Cookie session có thể hết hạn khi socket vẫn khỏe.
- Bearer token có thể hết hạn trong lúc connection được reuse.
- User có thể logout mà cùng connection vẫn phục vụ request khác.
- Connection ID/socket address không phải identity để quyết định authorization.

### 6.2. Đóng body và trả lease về pool

Một H1 client có `BodyHandlers.ofInputStream` hoặc streaming entity mà ứng dụng **không đọc hết và không đóng** có thể giữ lease/connection lâu:

```mermaid
sequenceDiagram
    participant A as Java App
    participant P as H1 Pool
    participant O as Origin

    A->>P: GET /reports/7
    P->>O: Send GET trên connection A
    O-->>P: 200 headers + body dài
    P-->>A: Response stream
    Note over A: Không đọc hết/không close body
    Note over P: Có thể chưa release lease
    A->>P: GET /products/42
    Note over P: Có thể phải chờ pool slot
```

Việc **consume body tới cuối** thường cho phép đánh giá reuse. **Close sớm** giải phóng tài nguyên nhưng có thể khiến H1 connection **không reusable** do body chưa được tiêu thụ. Cách xử lý cụ thể phụ thuộc thư viện, protocol và tình trạng stream.

Đừng tăng keep-alive timeout để chữa **body leak**.

### 6.3. Pool idle timeout khác HTTP persistence

Một client có thể cấu hình “evict idle connections sau 30 giây” dù server sẵn sàng giữ 120 giây. Đó là **client pool lifecycle policy**. TCP keepalive có thể đồng thời bật hoặc tắt; hai giới hạn không tự điều chỉnh theo nhau.

## 7. TCP keepalive: probe ở tầng TCP của hệ điều hành

TCP giữ trạng thái kết nối giữa hai endpoint, nhưng khi ứng dụng **không gửi dữ liệu**, một socket tưởng là established ở máy A có thể đã mất liên lạc do peer crash, mạng phân vùng, NAT reset hoặc firewall đóng state.

**TCP keepalive** là cơ chế tùy chọn: khi kết nối TCP **idle đủ lâu**, TCP stack có thể gửi **keepalive probes** để yêu cầu peer phản hồi ở tầng TCP. Nếu không có phản hồi theo quy tắc/số lần thử, stack có thể báo connection không còn sống và giải phóng tài nguyên.

### 7.1. SO_KEEPALIVE và tham số OS

`SO_KEEPALIVE` bật/tắt TCP keepalive cho **socket TCP**. Ba tham số thường gặp (tên/availability tùy OS):

| Tham số khái niệm | Linux sysctl thường gặp | Công dụng |
| --- | --- | --- |
| Idle before first probe | `net.ipv4.tcp_keepalive_time` | Đợi bao lâu sau khi TCP idle trước probe |
| Probe interval | `net.ipv4.tcp_keepalive_intvl` | Khoảng cách giữa probes tiếp theo khi chưa có phản hồi |
| Probe count | `net.ipv4.tcp_keepalive_probes` | Bao nhiêu lần probe thất bại trước khi coi peer không phản hồi |

Tên sysctl ở bảng dùng cho **Linux TCP**, không phải Java/Spring portable config. Hệ điều hành khác có APIs/defaults khác; client library cũng có thể cấu hình riêng cho từng socket hoặc không expose.

### 7.2. Một vòng probe minh họa

```mermaid
sequenceDiagram
    participant A as Client TCP stack
    participant N as Network
    participant B as Server TCP stack

    Note over A,B: Established connection, không có application bytes
    Note over A: TCP idle đủ thời gian đã cấu hình
    A->>N: TCP keepalive probe
    N->>B: Probe đến peer
    B-->>N: TCP ACK
    N-->>A: ACK đến client
    Note over A: Stack coi peer/path còn phản hồi ở tầng TCP
    Note over A,B: Không có HTTP GET hay HTTP 200 phát sinh
```

Cách biểu diễn gói keepalive trên TCP wire thuộc chi tiết stack/protocol; trong thực hành, probe thường là phân đoạn đặc biệt nhằm kích hoạt ACK. **Không coi nó là một HTTP request hoặc một JSON message**.

### 7.3. Probe thất bại có ý nghĩa gì?

```mermaid
sequenceDiagram
    participant A as Client TCP
    participant N as Network
    participant B as Server TCP

    Note over A,B: Kết nối đã im lặng
    A->>N: Keepalive probe 1
    Note over N: Path/peer không trả ACK
    A->>N: Keepalive probe 2 theo interval
    Note over N: Vẫn không có ACK
    A->>N: Probe tiếp theo theo policy
    Note over A: Hết probe budget
    Note over A: Stack có thể báo peer không còn phản hồi, đóng connection
```

Nó giúp **phát hiện một số kết nối half-open** mà không cần chờ request kế tiếp. Nhưng **không phải bảo đảm tuyệt đối**:

- Peer TCP stack trả ACK dù application process đã deadlock.
- NAT/LB có thể có idle timeout ngắn hơn thời gian đầu tiên gửi probe.
- Firewall/NAT có thể không tính keepalive packets như application traffic.
- Một số thiết bị mạng có chính sách rate-limit/drop khác nhau.
- Probe có thể phản hồi nhưng HTTP request sau vẫn thất bại do backend/tài nguyên/authentication.
- TCP keepalive failure có thể được báo trễ tùy OS defaults và lịch probe.

### 7.4. TCP keepalive có bật mặc định không?

Không có một “mặc định toàn cầu” cho mọi OS/JDK/library. Một số sockets mặc định tắt `SO_KEEPALIVE`, và nhiều OS có thời gian trước probe khá dài (đôi khi tính bằng giờ). Các runtime/framework có thể thay đổi defaults.

**Đừng viết cấu hình dựa vào giả định “hệ thống nào cũng ping mỗi 30 giây”.** Hãy xem chính socket option và OS parameters trên môi trường đang chạy.

## 8. TCP keepalive khác TCP ACK/retransmission/flow/congestion control

| Cơ chế TCP | Khi nào thường xảy ra? | Mục đích |
| --- | --- | --- |
| **TCP ACK bình thường** | Khi nhận TCP segments | Xác nhận tiến độ nhận bytes |
| **TCP retransmission** | Khi dữ liệu chưa được ACK phù hợp | Truyền lại bytes bị mất, bảo đảm ordered delivery |
| **TCP receive window** | Khi quảng bá năng lực nhận của peer | Receiver-driven flow control |
| **TCP congestion control** | Theo RTT/ACK/loss/path | Điều tiết lượng bytes gửi trên mạng |
| **TCP keepalive probe** | Sau khoảng **idle** nếu bật | Phát hiện peer/path không phản hồi khi không có data |
| **TCP FIN** | Một phía đóng chiều gửi đúng quy tắc | Graceful close ở transport |
| **TCP RST** | Kết nối bị reset/abort theo ngữ cảnh | Hủy connection, thường gây network error |

TCP retransmission có thể xảy ra **khi request đang truyền**, còn keepalive chủ yếu nhắm tới **kết nối idle**. Nếu app liên tục gửi body, TCP vẫn có ACK/retransmission mà không cần keepalive probe.

### 8.1. TCP keepalive không phải “gửi HTTP GET /health”

Một request:

```http
HEAD /health HTTP/1.1
Host: api.example.test

```

là **HTTP application request**: có thể đi qua cache, auth, routing, handler, DB và nhận HTTP `200`/`204`/`503`.

TCP keepalive probe **không được chuyển thành** method, path, headers hay HTTP status. Nó có thể nhận ACK từ TCP peer dù application HTTP layer không trả lời bất kỳ request nào.

### 8.2. TCP keepalive không phải HTTPS keep-alive cookie

- HTTPS là HTTP qua TLS trên transport thích hợp.
- TCP keepalive diễn ra ở TCP socket **bên dưới TLS** khi dùng HTTPS/TCP.
- TLS session resumption giảm một số chi phí handshake **cho connection mới**, không có nghĩa TCP socket cũ vẫn sống.
- HTTP cookie/session là state ứng dụng trong request headers; không phải TCP connection liveness.

## 9. So sánh bằng ba timeline

### 9.1. HTTP persistent nhưng TCP keepalive tắt

```text
t=0s     TCP/TLS connect
t=0.1s   HTTP/1.1 GET /a → 200 OK
t=0.2s   Client giữ socket idle để reuse
t=20s    Gateway/NAT xóa idle state
t=40s    Client gửi GET /b trên socket cũ
         Có thể nhận reset/timeout; thư viện phải reconnect/phân loại
```

HTTP/1.1 persistent **không bảo đảm** NAT giữ state đến t=40s.

### 9.2. TCP keepalive bật nhưng HTTP server đóng idle sớm

```text
TCP keepalive first probe: 120s (ví dụ)
HTTP server idle timeout: 30s (ví dụ)

t=0s   HTTP GET /a → 200
t=30s  Server chủ động đóng idle TCP connection
t=120s Không còn socket ấy để gửi keepalive probe
```

Một HTTP server **có quyền đóng connection trước khi TCP probe đầu tiên xảy ra**. Không có cách “bật TCP keepalive” để buộc server bỏ qua idle timeout của nó.

### 9.3. TCP probes nhận ACK nhưng application đang lỗi

```text
t=0s   TCP connection established
t=30s  TCP probe → ACK thành công
t=40s  Client gửi HTTP GET /a
t=70s  Client read timeout, không nhận response hoàn chỉnh

Khả năng:
  HTTP handler deadlock / DB pool cạn / upstream queue dài /
  application bị quá tải dù TCP peer còn sống.
```

TCP keepalive ACK chứng minh một dạng **transport reachability**, **không phải HTTP business readiness**.

## 10. Idle timeout và các thời gian dễ lẫn

| Cơ chế | Đồng hồ bắt đầu | Ai đặt/quan sát | Điều xảy ra khi hết hạn |
| --- | --- | --- | --- |
| **HTTP keep-alive idle timeout** | Sau exchange/hoạt động phù hợp khi connection idle | HTTP server/client/proxy | Có thể đóng/reap connection |
| **TCP keepalive idle-before-probe** | TCP không có traffic đủ lâu | OS/socket options | Bắt đầu gửi keepalive probes |
| **TCP probe interval/count** | Sau probe chưa được ACK | TCP stack | Retry rồi có thể báo dead peer |
| **Connection max age/TTL** | Từ lúc tạo connection | Pool/LB | Đóng/drain dù không nhất thiết idle |
| **Pool acquire timeout** | Task chờ lease/socket/stream slot | HTTP client manager | Fail mà có thể chưa gửi HTTP |
| **Connect timeout** | Thiết lập TCP/QUIC connection | Network/client | Không có connection đúng hạn |
| **TLS handshake timeout** | TLS/QUIC handshake | TLS/QUIC stack/client | Không hoàn tất negotiation/trust |
| **Response/read timeout** | Đợi headers/body/progress theo library | HTTP client | Có thể đã gửi request |
| **Overall deadline** | Từ lúc request bắt đầu theo app | Application/client | Hủy/fail request kể cả chờ queue |
| **User session timeout** | Theo phiên/auth policy | Server/session store/IdP | Có thể yêu cầu login/renew token |
| **HTTP cache freshness** | Theo cache metadata | Browser/CDN/cache | Revalidate/fetch khi stale |

### 10.1. Ví dụ nhiều timeout khác nhau

```text
Client pool idle eviction:      45s
Server H1 idle timeout:         60s
L7 load balancer idle timeout:  30s
TCP first keepalive probe:      120s
Application response deadline:  5s
Session timeout:                15min

Các giá trị chỉ để minh họa, không phải cấu hình khuyến nghị.
```

Nếu connection **idle 40s**, LB có thể đã đóng trước client eviction và rất lâu trước TCP probe. Khi client reuse có thể gặp stale connection. Khi user gửi request mới sau 16 phút, dù TCP mới kết nối bình thường, session có thể hết hạn và server trả `401`/redirect login theo policy.

**Không suy tất cả timeout đều phải đặt bằng nhau**; mục đích và phạm vi khác nhau.

## 11. Tầng mạng trung gian: NAT, firewall, load balancer, proxy

Một đường request thường có nhiều chặng:

```mermaid
flowchart LR
    C["HTTP Client"] -->|"TCP/TLS A"| E["CDN / edge"]
    E -->|"TCP/TLS hoặc QUIC B"| G["API Gateway"]
    G -->|"TCP/TLS C"| O["Origin"]
```

Nếu client đã bật TCP keepalive cho socket **A**, không có nghĩa gateway cũng bật TCP keepalive cho socket **C**. Khi reverse proxy terminate một connection và tạo upstream connection khác, **mọi timer/keepalive policy áp dụng theo hop**.

### 11.1. L4/L7 LB có idle policies riêng

- L4 load balancer có thể quản lý state theo TCP/UDP flows.
- L7 proxy quản lý HTTP idle connections, stream limits, health checks và upstream pools.
- NAT/firewall có connection tracking table và expiration policy.
- Server có keep-alive idle timeout và graceful shutdown/drain.
- Client có idle eviction, TTL, stale validation và retry policy.

Không có bảo đảm thiết bị trung gian sẽ luôn coi TCP keepalive probe là activity hợp lệ để gia hạn state; phải xác minh chính sách thiết bị.

### 11.2. TCP keepalive không “đánh thức” origin handler

Khi browser→CDN TCP probe được ACK bởi edge, origin có thể đang downtime; edge vẫn có TCP stack phản hồi. Tương tự, một health check riêng có thể nhận `200` từ endpoint đơn giản trong khi một route DB nặng vẫn thất bại.

Cần thiết kế **liveness vs readiness vs dependency health** và không đánh đồng kết quả.

### 11.3. HTTP headers ở frontend không áp nguyên xi lên upstream

Nếu frontend H1 có:

```http
Connection: keep-alive
Keep-Alive: timeout=30

```

gateway có thể chuyển thành HTTP/2 upstream, nơi các header kết nối này không hợp lệ. Nó không đơn giản “forward header để giữ upstream h2”. Upstream connection pooling và idle timers là cấu hình riêng của gateway.

## 12. HTTP/2: persistent + multiplexing + PING riêng

HTTP/2 chạy trên TCP/TLS trong HTTPS thông thường. Nó cho phép nhiều HTTP requests dưới dạng **streams** trên cùng connection, không cần HTTP/1.1 `Connection: keep-alive`.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: TCP/TLS connection đã chọn ALPN h2
    C->>S: Stream 1 HEADERS GET /v1/products/42
    C->>S: Stream 3 HEADERS GET /v1/products/43
    S-->>C: Stream 3 :status=200 + DATA + END_STREAM
    S-->>C: Stream 1 :status=200 + DATA + END_STREAM
    Note over C,S: Connection còn mở cho streams mới
```

### 12.1. HTTP/2 PING frame là gì?

HTTP/2 định nghĩa **PING frame** ở cấp **connection** (stream ID 0) với **8 octets opaque data** và cờ `ACK`. Khi nhận PING không có ACK flag, peer đáp PING có ACK với payload phù hợp theo quy tắc.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Peer A
    participant S as HTTP/2 Peer B

    Note over C,S: Không có HTTP request streams đang hoạt động
    C->>S: HTTP/2 PING opaque=8 octets, ACK=0
    S-->>C: HTTP/2 PING opaque=8 octets, ACK=1
    Note over C: Có thể đo RTT / xác nhận HTTP/2 peer phản hồi
```

PING này:

- Không phải một HTTP `GET /health`.
- Không mang `:method`, `:path` hoặc HTTP status code.
- Không tăng `SETTINGS_MAX_CONCURRENT_STREAMS` hay `WINDOW_UPDATE`.
- Không chứng minh một backend DB đang healthy.
- Có thể giúp phát hiện H2 peer không phản hồi theo timeout của client/runtime.
- Dùng quá dày có thể bị peer giới hạn hoặc coi là lạm dụng; không đặt interval cực nhỏ mà không đo.

### 12.2. HTTP/2 PING khác TCP keepalive trên cùng TCP socket

Một H2 connection có thể có **cả hai**:

| HTTP/2 PING | TCP keepalive |
| --- | --- |
| HTTP/2 control frame ở application protocol | TCP probe của OS |
| Chạy qua TLS/TCP byte stream và H2 decoder | Ở TCP stack, dưới TLS |
| Peer HTTP/2 implementation xử lý frame | Peer TCP stack trả ACK |
| Có thể dùng cho H2 RTT/liveness | Phát hiện TCP peer/path stale sau idle |
| Có thể giữ một số intermediary idle state nếu có traffic, tùy policy | Có thể không được intermediary tính là activity |
| Có chính sách PING riêng của library/server | Có OS/socket keepalive timers riêng |

**TCP ACK thành công không bằng H2 PING ACK thành công**. Nếu HTTP/2 event loop deadlock nhưng kernel vẫn phản hồi TCP probes, TCP keepalive có thể vẫn báo connection “sống”.

### 12.3. HTTP/2 SETTINGS và GOAWAY không phải keepalive

- `SETTINGS_MAX_CONCURRENT_STREAMS` giới hạn active streams, không quyết định idle socket lifetime.
- `WINDOW_UPDATE` cấp DATA flow-control credit, không làm heartbeat.
- `GOAWAY` thông báo drain/shutdown connection theo protocol, không phải request “ping”.
- `RST_STREAM` hủy stream, không nhất thiết đóng toàn H2 connection.
- HTTP/2 TCP connection có thể đóng do idle timeout hoặc shutdown dù PING từng phản hồi.

### 12.4. Không gửi Connection/Keep-Alive header trong H2

H2 cấm connection-specific fields như `Connection` và `Keep-Alive` (theo các quy tắc liên quan). Một proxy từ H1→H2 phải strip/translate đúng, không forward nguyên các fields này.

## 13. HTTP/3: không có TCP keepalive, có QUIC PING

HTTP/3 chạy trên **QUIC/UDP** với TLS 1.3 tích hợp. Nó **không có TCP connection**, nên `SO_KEEPALIVE` của TCP **không áp dụng** cho HTTP/3 connection.

QUIC có frame **`PING`** của transport. PING là **ack-eliciting** và có thể hỗ trợ:

- Xác minh path/protocol progress theo policy.
- Gây peer gửi ACK và hỗ trợ đo lường.
- Duy trì kết nối trước QUIC idle timeout khi cần và được triển khai đúng.
- Giữ một số NAT/firewall mappings nếu thiết bị tính là hoạt động (không bảo đảm).
- Các thuật toán như PTO/probe khi cần theo QUIC, khác “TCP keepalive”.

### 13.1. QUIC idle timeout

QUIC endpoints thương lượng/thiết lập **max_idle_timeout** qua transport parameters. Một connection có thể được đóng nếu **không có activity phù hợp** trong khoảng idle timeout hiệu lực.

```mermaid
sequenceDiagram
    participant C as H3 Client / QUIC
    participant N as Network
    participant S as H3 Server / QUIC

    Note over C,S: Connection đã thiết lập ALPN h3
    Note over C: Không có request active, gần idle timeout
    C->>N: QUIC packet chứa PING frame
    N->>S: PING tới server
    S-->>N: QUIC ACK theo quy tắc
    N-->>C: ACK tới client
    Note over C,S: QUIC transport tiếp tục nếu policy/timers cho phép
```

Không phải mọi H3 client bắt buộc gửi PING định kỳ. QUIC implementations còn có idle timeout, connection migration, congestion control, path validation và chính sách power/bandwidth riêng.

### 13.2. HTTP/3 có HTTP/2 PING frame không?

**Không.** HTTP/2 `PING` là HTTP/2 frame; HTTP/3 sử dụng **QUIC transport PING**, không copy HTTP/2 PING nguyên xi vào H3 frames.

### 13.3. QUIC PING không đảm bảo HTTP application readiness

QUIC peer ACK PING trong khi application request handler chậm, DB hết connections hoặc auth token hết hạn. Client vẫn có thể nhận `503`, `504`, `401` hoặc timeout khi gọi một endpoint cụ thể.

## 14. Bảng đối chiếu HTTP/1.1, HTTP/2 và HTTP/3

| Thuộc tính | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Transport HTTPS phổ biến | TCP + TLS | TCP + TLS | QUIC/UDP + TLS 1.3 |
| Nhiều requests trên một connection | Có, thường tái sử dụng tuần tự | Có, multiplex streams | Có, multiplex QUIC streams |
| Cần `Connection: keep-alive` để bật persistent? | Không, H1.1 persistent mặc định khi hợp lệ | Không; field bị cấm | Không; field bị cấm |
| `Connection: close` trong request | H1.x hop-by-hop close option | Không được dùng như H1.x | Không được dùng như H1.x |
| TCP `SO_KEEPALIVE` | Có thể áp trên TCP socket | Có thể áp trên TCP socket | **Không** áp vì QUIC không phải TCP |
| Protocol-level PING | Không có H2 PING frame | HTTP/2 PING / ACK | QUIC PING / ACK |
| Stream concurrency | Client connection/pipeline policy | `SETTINGS_MAX_CONCURRENT_STREAMS` | QUIC `MAX_STREAMS` + client policy |
| Flow control | TCP + app buffering | H2 DATA windows + TCP | QUIC per-stream/connection limits |
| Idle closure | Client/server/proxy/TCP timers | H2/pool/TCP timers, GOAWAY/drain | QUIC idle timeout/pool/drain |
| User session hết hạn? | Độc lập kết nối | Độc lập kết nối | Độc lập kết nối |
| Cache/redirect/status semantics | HTTP | HTTP | HTTP |

Một server có thể phục vụ browser H3 trên QUIC nhưng Java origin H1 sau reverse proxy. **Keepalive policy và transport liveness khác nhau theo từng chặng.**


## 15. Tại sao TCP keepalive không thắng được HTTP idle timeout?

Giả sử server HTTP/1.1 đặt thời gian chờ request tiếp theo **20 giây**, client bật TCP keepalive nhưng probe đầu tiên sau **60 giây**:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server

    C->>S: HTTP/1.1 GET /a
    S-->>C: HTTP/1.1 200 + body
    Note over C,S: Connection idle từ giây 0
    Note over S: Giây 20: HTTP idle timeout, chủ động đóng TCP
    S-->>C: TCP FIN (graceful close) khi transport thuận lợi
    Note over C: Giây 60: Không còn connection để TCP keepalive probe
```

Điểm cốt lõi:

- TCP keepalive có thể chỉ gửi probe **khi TCP socket idle đủ ngưỡng** và socket vẫn tồn tại.
- HTTP server có thể đóng sớm hơn dựa trên **HTTP connection management**.
- TCP keepalive **không ra lệnh** HTTP server kéo dài idle timeout.
- Khi server đóng bằng FIN và client nhận được, library nên nhận biết connection đã đóng và không reuse. Nếu FIN không đến hoặc bị bỏ lỡ, mới phát sinh nguy cơ stale/half-open.
- Cần so sánh **effective timeouts** của client, server, gateway và LB, chứ không chỉ một setting.

### 15.1. Client idle eviction là giải pháp thường hữu ích

Nếu LB xóa idle state sau 30 giây, client có thể **chủ động loại bỏ idle connection trước mốc đó** theo chính sách, chẳng hạn 20 giây trong một workload đo được. Khi request mới tới sau 40 giây, client tạo kết nối mới có kiểm soát thay vì thử một socket stale.

Đây **không phải công thức mặc định** cho mọi hệ thống: tạo mới liên tục tăng DNS/TLS/CPU/latency. Cần cân bằng reuse hit rate, connection setup cost, LB policy và tỷ lệ stale failures.

### 15.2. Kết nối “sống” không có nghĩa phải reuse

Ngay cả khi TCP probe ACK thành công, client/server có thể không muốn reuse vì:

- TLS policy/certificate/credential lifecycle.
- Connection TTL.
- Server drain/shutdown.
- Thay đổi route/backend/authority.
- HTTP/2 GOAWAY.
- Hệ thống đang giới hạn số requests trên một connection.
- Connection pool muốn phân phối tải khác.

TCP keepalive kiểm tra một **khía cạnh network liveness**, không thay chính sách của HTTP client manager.

## 16. Half-open, stale connection, FIN, RST và blackhole

“Connection chết” có nhiều hình thức khác nhau và thường bị gộp thành một lỗi chung.

### 16.1. FIN: đóng có trật tự

Nếu server gửi TCP FIN và client nhận được, TCP stack biết chiều gửi đã đóng. Với HTTP/1.1, server thường đóng persistent connection sau khi hoàn tất response hoặc idle deadline.

```text
Server:
  200 OK + body hoàn chỉnh
  TCP FIN

Client:
  Nhận response hoàn chỉnh.
  Quan sát EOF/connection closure.
  Request sau phải dùng connection khác phù hợp.
```

Đây có thể là **hành vi bình thường**, không phải application `500`.

### 16.2. RST: connection bị reset

Nếu TCP connection bị abort/reset, ứng dụng có thể gặp:

```text
java.net.SocketException: Connection reset
java.io.IOException: ...
```

Tên exception phụ thuộc OS/library và giai đoạn. TCP RST **không phải HTTP status code**. Đừng tự gán `RST = HTTP 502`. Một reverse proxy có thể **tạo** `502` dựa trên upstream failure, nhưng đó là **một HTTP response riêng**.

### 16.3. Blackhole / NAT state mất

Một firewall/NAT có thể hết hạn state và **drop** packets mà không gửi FIN/RST. Client vẫn thấy socket “established” cục bộ. Request mới có thể treo chờ TCP retransmission rồi timeout.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as NAT/Firewall
    participant O as Origin

    C->>N: TCP connection đã hoạt động
    N->>O: Forward TCP bytes
    O-->>C: HTTP 200 response trước đó
    Note over N: Idle state hết hạn, mapping bị xóa
    C->>N: Reuse socket và gửi GET /b
    Note over N: Packet bị drop / không còn đường mapping phù hợp
    Note over C: Chờ retransmission/timeout, có thể không có HTTP status
```

TCP keepalive probe **gửi đủ sớm và được thiết bị chấp nhận** đôi khi giúp giữ mapping; nhưng không phải mọi NAT/firewall coi probe là traffic để gia hạn state. Không hứa chắc chỉnh SO_KEEPALIVE sẽ xử lý blackhole.

### 16.4. Peer application chết nhưng kernel vẫn còn

Nếu HTTP worker bị deadlock trong khi kernel và socket vẫn phản hồi TCP ACK, keepalive ở tầng TCP **không phát hiện application deadlock**. Khi đó cần HTTP request timeout, health/readiness monitoring và cancellation.

### 16.5. Kết nối TCP đã đóng không đồng nghĩa user logout

User có thể còn cookie/session/token hợp lệ và request tiếp theo tạo socket mới bình thường. Ngược lại, token hết hạn không buộc TCP socket đóng. Hai lifecycle độc lập.

## 17. Lựa chọn timer: đo trước khi chỉnh

### 17.1. Đặt câu hỏi đúng

1. Tại thời điểm lỗi, request đã **được gửi** chưa?
2. Connection là **mới hay reuse**?
3. Server/proxy có **chủ động FIN/GOAWAY** không?
4. Có TCP RST, TLS alert, QUIC CONNECTION_CLOSE hoặc packet drop không?
5. Nếu socket idle, đã idle **bao nhiêu giây**?
6. OS có bật `SO_KEEPALIVE` thật trên đúng socket không?
7. Keepalive probe đầu tiên có xảy ra **trước** idle timeout của thiết bị trung gian không?
8. Probe có được ACK không? ACK do **peer TCP stack** nào gửi?
9. Lỗi có xảy ra chỉ trên một **network path/edge POP/LB** không?
10. Retry có thể làm trùng POST hay tăng tải không?

### 17.2. Số học cho TCP probe là minh họa, không SLA

Giả sử chính sách TCP keepalive (giả định):

```text
Idle trước probe đầu:      30 s
Khoảng giữa probes:        10 s
Số probes không ACK:       3

Đại ý:
  idle 30 s → probe 1
  không ACK → probe 2 sau interval
  không ACK → probe 3 sau interval
  sau hết ngưỡng/timers → stack có thể đóng connection
```

Không được suy một công thức cứng `30 + 10 × 3` **luôn chính xác** trên mọi OS. Các chi tiết retransmission, timers, socket state và implementation thay đổi thời điểm thực tế.

### 17.3. Giữ mapping bằng probes có đánh đổi

- Nhiều idle connections × nhiều probes = traffic định kỳ đáng kể.
- Mobile devices có thể tốn pin/radio wakeups.
- QUIC/HTTP2 PING quá dày làm tăng packets/CPU.
- Gateways có thể limit hoặc coi PING flood là không lành mạnh.
- Aggressive timeouts có thể tạo reconnect storms khi mạng chập chờn.
- Probes vẫn không thay application readiness checks hoặc request deadlines.

**Không đặt interval vài giây cho hàng triệu idle sockets nếu chưa có capacity model.**

## 18. Java 17: `Socket.setKeepAlive` là TCP option, không phải HTTP header

Với TCP `java.net.Socket`, Java cung cấp:

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;

public final class TcpKeepAliveSocketDemo {
    public static void main(String[] args) throws IOException {
        try (Socket socket = new Socket()) {
            socket.connect(
                new InetSocketAddress("127.0.0.1", 8080),
                2_000);

            socket.setKeepAlive(true);

            System.out.println(
                "TCP SO_KEEPALIVE=" + socket.getKeepAlive());
            System.out.println(
                "Remote=" + socket.getRemoteSocketAddress());
        }
    }
}
```

**Đoạn này không gửi một HTTP GET nào.** `setKeepAlive(true)` bật TCP keepalive theo OS/socket policy cho TCP socket đó; nó **không**:

- Thêm `Connection: keep-alive` vào HTTP headers.
- Đặt thời gian server giữ HTTP/1.1 connection.
- Tạo HTTPS/TLS handshake.
- Gửi HTTP/2 PING.
- Bật QUIC/HTTP/3.
- Refresh cookie/session hoặc access token.

Host và port loopback là **môi trường lab**, cần có listener phù hợp để `connect` thành công. Nếu không có server ở `127.0.0.1:8080`, lỗi connect refused là điều bình thường.

### 18.1. Extended TCP keepalive options trong Java 17

Một số môi trường JDK 17 hỗ trợ các socket options mở rộng trong `jdk.net.ExtendedSocketOptions`:

```java
import java.net.InetSocketAddress;
import java.net.Socket;
import jdk.net.ExtendedSocketOptions;

public final class TcpKeepAliveExtendedOptionsDemo {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket()) {
            socket.setKeepAlive(true);

            // Các options dưới đây phụ thuộc OS/JDK support.
            try {
                socket.setOption(
                    ExtendedSocketOptions.TCP_KEEPIDLE, 30);
                socket.setOption(
                    ExtendedSocketOptions.TCP_KEEPINTERVAL, 10);
                socket.setOption(
                    ExtendedSocketOptions.TCP_KEEPCOUNT, 3);
            } catch (UnsupportedOperationException |
                     IllegalArgumentException unsupported) {
                System.out.println(
                    "Platform does not support a requested keepalive option: "
                    + unsupported.getClass().getSimpleName());
            }

            socket.connect(
                new InetSocketAddress("127.0.0.1", 8080),
                2_000);

            System.out.println(
                "SO_KEEPALIVE=" + socket.getKeepAlive());
        }
    }
}
```

Ghi chú quan trọng:

- `jdk.net` là module JDK; trong môi trường modular/build cụ thể có thể cần khai báo module dependency tương ứng.
- `TCP_KEEPIDLE`, `TCP_KEEPINTERVAL` và `TCP_KEEPCOUNT` có availability/limits khác nhau giữa OS. **Không bảo đảm tất cả tồn tại/được OS áp dụng với giá trị bạn muốn**.
- Không lấy ví dụ `30/10/3` thành cấu hình production mặc định.
- `setKeepAlive` áp lên socket **đang dùng trong code**, không ảnh hưởng mọi connections của một Java HTTP library khác.
- Với một HTTP client quản lý sockets nội bộ, bạn không tự gọi `setKeepAlive` cho sockets của nó qua một `Socket` tạo riêng.

### 18.2. Trong JDK HttpClient có setKeepAlive trên Builder không?

`java.net.http.HttpClient.Builder` ở **Java 17** không có public setter phổ quát kiểu:

```java
// Không phải API public chuẩn của Java 17 HttpClient.Builder:
HttpClient.newBuilder().setTcpKeepAlive(true);
HttpClient.newBuilder().setHttpKeepAliveTimeout(30);
```

Đây là **minh họa lệnh không tồn tại**, không phải code để biên dịch. JDK HTTP stack có policy quản lý connections của nó; đừng suy từ `Socket#setKeepAlive` rằng `HttpClient.Builder` buộc phải có cùng API.

Khi cần cấu hình cụ thể TCP keepalive/HTTP idle pool, chọn client/library/container có **API chính thức** đáp ứng yêu cầu, kiểm tra version và thực nghiệm trên kết nối thật. Tránh dựa vào internal properties chưa được cam kết.

## 19. Java 17 HttpClient: reuse một client và quan sát response

`java.net.http.HttpClient` hỗ trợ HTTP/1.1 và HTTP/2 trên JDK 17. Tạo một instance dùng lại cho các HTTP calls giúp HTTP stack có cơ hội reuse connections.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpPersistenceClientDemo {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public static void main(String[] args)
            throws IOException, InterruptedException {

        for (int i = 0; i < 3; i++) {
            HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:8080/health"))
                .timeout(Duration.ofSeconds(4))
                .header("Accept", "application/json")
                .GET()
                .build();

            HttpResponse<String> response = CLIENT.send(
                request, HttpResponse.BodyHandlers.ofString());

            System.out.printf(
                "iteration=%d, version=%s, status=%d, body=%s%n",
                i, response.version(),
                response.statusCode(), response.body());

            // Ngắt nhỏ để so sánh reuse/idle khi lab.
            Thread.sleep(1_000);
        }
    }
}
```

**Đọc kết quả đúng:**

- Dùng **một `HttpClient`** cho ba requests làm reuse **có thể xảy ra**, nhưng **không cam kết** tất cả dùng đúng một TCP socket.
- `HTTP_1_1` ở builder là preference; `response.version()` cho biết actual HTTP version.
- `BodyHandlers.ofString()` tiêu thụ body phù hợp với response nhỏ nên thuận lợi cho release/reuse; với streaming body lớn cần đọc/close đúng.
- Một response `200` không có nghĩa connection chắc chắn còn mở sau khi body hoàn tất.
- Timeout của `HttpRequest` không phải “TCP keepalive idle time”.
- Trong lab, endpoint HTTP cleartext giúp quan sát dễ hơn; **không gửi credentials thật qua HTTP không TLS**.

### 19.1. Client tạo mới mỗi request gây mất reuse

Mẫu cần tránh:

```java
for (int i = 0; i < 1_000; i++) {
    HttpClient client = HttpClient.newHttpClient();
    // Gửi một request duy nhất rồi bỏ client.
}
```

Nhiều client instances có thể tạo nhiều pools/sockets, giảm reuse và tăng resource overhead. Trong một ứng dụng thường nên dùng **client lâu sống** có lifecycle phù hợp.

## 20. Server Java local lab: quan sát kết nối mới và keep-alive

JDK có `com.sun.net.httpserver.HttpServer` (module `jdk.httpserver`) để tạo một **HTTP/1.1 server lab** trên loopback. Nó không phải H2/H3 server.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public final class HttpKeepAliveLabServer {
    private static final AtomicInteger COUNTER = new AtomicInteger();

    private static void handle(HttpExchange exchange)
            throws IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            String responseText = "{\"ok\":true,\"n\":"
                + COUNTER.incrementAndGet() + "}";
            byte[] body = responseText.getBytes(
                StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                "Content-Type", "application/json");
            exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");

            System.out.printf(
                "remote=%s protocol=%s connectionField=%s%n",
                exchange.getRemoteAddress(),
                exchange.getProtocol(),
                exchange.getRequestHeaders()
                    .getFirst("Connection"));

            exchange.sendResponseHeaders(200, body.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);
        server.createContext("/health",
            HttpKeepAliveLabServer::handle);
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();

        System.out.println(
            "HTTP/1.1 lab server: http://127.0.0.1:8080/health");
    }
}
```

Biên dịch/chạy **trong thư mục lab do học viên chọn**, không thuộc công việc worker hiện tại:

```bash
javac --add-modules jdk.httpserver HttpKeepAliveLabServer.java
java --add-modules jdk.httpserver HttpKeepAliveLabServer
```

### 20.1. Kết quả cần quan sát

- Server in remote IP:port cho mỗi request.
- Nếu nhiều lượt liên tiếp có cùng remote ephemeral port và được server xử lý trên cùng listening endpoint, có thể là bằng chứng gợi ý TCP connection reuse trong một lab đơn giản.
- **Không coi remote port giống nhau là bằng chứng tuyệt đối** trong mọi môi trường NAT/proxy/port reuse. Có thể dùng packet capture hoặc connection IDs/logs ở hạ tầng để xác minh mạnh hơn.
- `exchange.getProtocol()` chỉ cho biết HTTP protocol inbound tới server lab; không cho biết client ngoài CDN đang H3.
- Thử `Connection: close` và so sánh việc server/client có mở connection mới.
- Lab này **không chạy HTTP/2 PING hoặc QUIC PING**, vì JDK HttpServer không phải H2/H3 server.

### 20.2. Đừng đồng nhất một connection với một handler thread

HTTP server có thể xử lý nhiều requests theo thời gian trên một connection, nhưng handler concurrency/worker pool là tài nguyên riêng. Một TCP keepalive ACK không cho biết worker thread còn rảnh để phục vụ request.

## 21. curl: phân biệt HTTP reuse và TCP keepalive bằng lệnh

### 21.1. Kiểm tra HTTP/1.1 reuse trong cùng một tiến trình curl

```bash
curl --verbose --http1.1 \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

Curl có thể reuse TCP connection giữa hai URLs nếu server và client cho phép. Xem verbose output về “connection reused”/“left intact” (cách in khác theo bản curl). **Không coi một lần chạy là chứng minh reusable trong mọi network path.**

### 21.2. Gợi ý server đóng connection ở HTTP layer

```bash
curl --verbose --http1.1 \
  -H 'Connection: close' \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

Đây là **HTTP/1.1 header**. Nó thay chính sách close/reuse cho exchange tương ứng; **không** phải TCP socket option `SO_KEEPALIVE`.

### 21.3. Tắt TCP keepalive probes, nhưng vẫn để HTTP reuse

```bash
curl --verbose --http1.1 --no-keepalive \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

`--no-keepalive` của curl **tắt TCP keepalive mechanism** cho socket mà curl quản lý, **không tương đương** với HTTP `Connection: close`. Curl vẫn có thể reuse HTTP/1.1 connection khi phù hợp.

**Đây là một phép thử quan trọng:** nếu tắt TCP keepalive mà vẫn thấy HTTP connection reuse, ta có bằng chứng trực quan rằng hai khái niệm độc lập.

### 21.4. Điều chỉnh thời gian TCP keepalive trong curl khi hỗ trợ

```bash
# Cấu hình TCP keepalive probe timing; không phải HTTP idle timeout.
curl --verbose --http1.1 --keepalive-time 30 \
  'https://api.example.test/v1/products/42'
```

`--keepalive-time 30` liên quan **thời gian chờ/nhịp TCP keepalive probes** theo khả năng curl/libcurl và OS; không bắt HTTP server giữ HTTP connection **30 giây**. Đặt thời gian ngắn hơn có thể không làm probe xuất hiện trong lệnh này nếu transfer hoàn tất và tiến trình curl đóng trước khi socket idle đủ lâu.

### 21.5. HTTP version cũng phải được kiểm tra

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version} total=%{time_total}\n' \
  --http2 'https://api.example.test/v1/products/42'
```

Lệnh ở đây in protocol mà curl **thực sự dùng** (qua HTTPS endpoint có thật). Nếu curl dùng h2, đừng gửi `Connection: keep-alive` vào H2 request để thử persistence.

### 21.6. Một cảnh báo nhỏ nhưng quan trọng về thời gian chạy thử

Nếu gửi hai URLs trong cùng một lệnh curl **ngay sát nhau**, socket có thể không bao giờ idle đủ lâu để TCP probe chạy. Test đó đo **HTTP connection reuse**, không phải hoạt động của TCP keepalive. Để kiểm tra probe cần giữ connection idle đủ lâu trong môi trường lab và quan sát packet/timer state.

### 21.7. Không làm lộ secrets khi verbose/trace

`curl --verbose`/`--trace` có thể hiện Authorization, cookies và request URLs chứa dữ liệu nhạy cảm. Chỉ chạy trên endpoints bạn có quyền kiểm thử và che thông tin trước khi chia sẻ logs.

## 22. Quan sát TCP keepalive ở OS/network

### 22.1. Kiểm tra Linux sysctl ở chế độ đọc

```bash
# Đọc giá trị; không thay cấu hình toàn máy trong lab này.
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
```

Đây là **OS-level defaults/settings** của Linux, không chứng minh một Java HTTP client cụ thể đã bật `SO_KEEPALIVE`. Cần xác minh socket option và thực hành packet/timer logs trên socket đó.

### 22.2. Xem TCP sockets/timers

```bash
# Linux: tham khảo TCP socket state/timers nếu công cụ hỗ trợ.
ss -tno
```

Output và quyền xem thông tin khác nhau theo OS/công cụ. Một socket `ESTAB` **không chứng minh** application request đang thành công; đó chỉ là trạng thái local TCP.

### 22.3. Quan sát packet-level probes

Trong lab có quyền capture, Wireshark hoặc công cụ tương đương có thể phân loại “TCP Keep-Alive” và “TCP Keep-Alive ACK”. Việc capture TCP/TLS traffic có thể thấy TCP header/ACK dù HTTP body bị TLS mã hóa.

Lưu ý:

- Đừng thu raw production traffic có dữ liệu người dùng nếu chưa được phép.
- TCP keepalive là **kỹ thuật theo TCP segment/ACK behavior**, không tìm một HTTP header `Keep-Alive` trong payload để chứng minh OS probe.
- Một số stack dùng hardware offload/timer khác, quan sát ở host và ở network tap có thể không hoàn toàn giống nhau.
- Nếu thấy không có probes, kiểm tra `SO_KEEPALIVE`, idle duration và OS defaults trước khi kết luận “TCP keepalive lỗi”.

## 23. Spring Boot/Tomcat: HTTP idle khác session timeout

Trong một ứng dụng Spring Boot sử dụng **embedded Tomcat** (theo version hỗ trợ), cấu hình concept có thể tách:

```yaml
server:
  tomcat:
    # Thời gian chờ HTTP request tiếp theo trên keep-alive connection.
    keep-alive-timeout: 20s
    # Giới hạn số HTTP requests trên một keep-alive connection.
    max-keep-alive-requests: 100
  servlet:
    session:
      # Thời gian không hoạt động của HTTP session, không phải socket idle.
      timeout: 30m
```

Cần kiểm tra **phiên bản Spring Boot/Tomcat và documentation** trước khi dùng các property này. Chúng không phải “standard HTTP headers” và không có nghĩa mọi server stack đều hỗ trợ tên y hệt. Các setting còn có thể ảnh hưởng khác nhau khi chạy sau reverse proxy, với HTTP/2 connector hoặc với custom container.

### 23.1. Đọc các tên đúng bản chất

- `server.tomcat.keep-alive-timeout`: chính sách timeout của **Tomcat connector HTTP connection** trong phạm vi triển khai được hỗ trợ.
- `server.tomcat.max-keep-alive-requests`: chính sách số requests trên keep-alive connection/connector theo thực thi.
- `server.servlet.session.timeout`: **application/session inactivity**, khác TCP socket.
- `spring.datasource.hikari.maximum-pool-size` nếu dùng HikariCP: **DB connection pool**, không phải HTTP keepalive.
- `HttpClient.connectTimeout`: **thời gian thiết lập connection**, không phải thời gian socket idle.

### 23.2. Vì sao đừng copy cấu hình nguyên xi?

Một hệ thống có thể:

- Chạy Netty/WebFlux thay vì Tomcat.
- Terminate HTTPS ở ingress nên Tomcat chỉ thấy H1.
- Có LB idle timeout ngắn hơn 20s.
- Có hàng nghìn idle connections nên timeout lớn quá tốn tài nguyên.
- Dùng một HTTP client library có lifecycle policy riêng cho outbound connections.

**Cấu hình phải đúng hạ tầng thực, không chỉ giống tên một bài hướng dẫn.**

## 24. Ranh giới TCP keepalive và HTTP application heartbeat

Trong một subscription/streaming API, đôi khi cần **application-level heartbeat** vì vấn đề không chỉ là TCP socket có ACK được hay không.

### 24.1. HEAD /health là HTTP request thật

```http
HEAD /health HTTP/1.1
Host: api.example.test

```

Server có thể trả:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Một health request:

- Cần network route và HTTP handler thực.
- Có thể đi qua auth, gateway và cache/routing policy.
- Có **HTTP status** như `200`/`204`/`503`.
- Có thể chạm origin hoặc chỉ edge tùy kiến trúc.
- Có thể đo application readiness ở mức được endpoint định nghĩa.
- Không tương đương TCP keepalive probe.

Nếu endpoint health chỉ trả `200` ở CDN cache, nó cũng **không chứng minh** origin DB đang khỏe.

### 24.2. SSE comment heartbeat

Với Server-Sent Events, server có thể gửi comment line để giữ stream/consumer progress:

```text
HTTP/1.1 response:
  Content-Type: text/event-stream

: heartbeat

event: notification
data: {"count":3}

```

Trên wire, SSE dùng các dòng/ký tự newline đúng format; ví dụ đơn giản chỉ minh họa payload. Comment `: heartbeat` không phải TCP keepalive; nó là **application bytes** trong một HTTP response streaming, có thể giúp phát hiện consumer/proxy idle theo policy.

### 24.3. WebSocket Ping/Pong

Nếu ứng dụng đã nâng cấp thành WebSocket (hoặc thiết lập qua cơ chế hỗ trợ), WebSocket protocol có **Ping/Pong control frames**. Đây không phải HTTP/2 PING hay QUIC PING, dù tên nghe giống nhau.

### 24.4. Heartbeat có side effect và chi phí

Gửi `GET /health` mỗi giây cho 100.000 devices có thể gây tải đáng kể. Cần rate/sampling/backoff, auth isolation và policy mục tiêu cụ thể. Có khi dùng **transport keepalive**, có khi dùng **application heartbeat**, có khi **không cần ping** vì request mới sẽ reconnect an toàn.

## 25. ALPN, Alt-Svc và khi nào TCP keepalive áp dụng

Một HTTPS origin có thể được truy cập qua:

```text
HTTP/1.1 over TLS/TCP:
  ALPN: http/1.1
  TCP keepalive: có thể dùng

HTTP/2 over TLS/TCP:
  ALPN: h2
  TCP keepalive: có thể dùng
  HTTP/2 PING: có thể dùng nếu stack hỗ trợ/chọn

HTTP/3 over QUIC/UDP:
  ALPN: h3 trong TLS 1.3 tích hợp QUIC
  TCP keepalive: không áp dụng
  QUIC PING: có thể dùng
```

`Alt-Svc: h3=":443"; ma=3600` có thể quảng bá alternative HTTP/3. Nó **không biến HTTP/2 TCP connection đang mở thành QUIC** và cũng không thay setting SO_KEEPALIVE của TCP socket cũ.

### 25.1. Phiên bản thực tế theo từng chặng

```mermaid
flowchart LR
    B["Browser"] -->|"h3 QUIC/UDP"| E["CDN Edge"]
    E -->|"h2 TLS/TCP"| G["Gateway"]
    G -->|"h1 TLS/TCP"| O["Java Origin"]
```

Kết quả:

- Browser→CDN **không có TCP keepalive** vì h3/QUIC.
- CDN→gateway **có thể có TCP keepalive** và H2 PING.
- Gateway→origin **có thể có TCP keepalive** và HTTP/1.1 persistence.
- Spring origin thấy `request.getProtocol() = HTTP/1.1` không phủ nhận browser dùng h3.

### 25.2. Không dùng X-Forwarded-Proto làm bằng chứng h3

`X-Forwarded-Proto: https` là metadata về scheme qua proxy (nếu trusted). Nó **không chứng minh** ALPN `h3`. Quan sát browser DevTools Protocol, curl `%{http_version}` và logs theo từng hop để biết actual version.

## 26. Cache/ETag/304 có liên quan gì đến keep-alive?

HTTP cache giúp tránh gửi requests hoặc tránh truyền lại toàn bộ body; nhưng **cache và giữ TCP/HTTP connection là hai lớp độc lập**.

### 26.1. Fresh cache HIT

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN Cache
    participant O as Origin

    C->>E: GET /v1/products/42
    Note over E: Fresh cache HIT
    E-->>C: HTTP 200 + cached body
    Note over O: Không có origin request lượt này
```

Nếu browser lấy dữ liệu từ **browser memory cache**, có thể **không có network request mới** và không có connection liveness nào cần kiểm tra tại thời điểm ấy.

### 26.2. Conditional GET

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"

```

Server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: public, max-age=60

```

`304` không mang response body; cache sử dụng representation đã lưu khi hợp lệ. Điều đó có thể giảm network bytes, nhưng không tự tăng TCP keepalive interval hay thay HTTP idle timer.

### 26.3. Keep-Alive timeout không phải Cache-Control max-age

| Field/cơ chế | Định nghĩa |
| --- | --- |
| `Keep-Alive: timeout=5` | Hint về HTTP/1.x connection idle persistence theo implementation |
| `Cache-Control: max-age=60` | HTTP response freshness |
| `ETag: "p42-v7"` | Validator cho representation |
| `If-None-Match` | Conditional request theo validator |
| `Vary: Accept-Language` | Variant cache key/selection semantics |
| `Alt-Svc: ma=3600` | Tuổi của alternative-service advertisement |
| TCP `SO_KEEPALIVE` | Socket-level keepalive probes |

Đừng dùng một giá trị max-age làm “5 phút giữ socket” hay gán TTL Alt-Svc cho session.

## 27. Redirect/content negotiation và tái sử dụng connection

### 27.1. Redirect có thể cần connection khác

```http
HTTP/1.1 308 Permanent Redirect
Location: https://files.example.test/download/42
Content-Length: 0

```

Nếu client theo `Location`:

1. Client xử lý response `308` và body theo framing.
2. Tạo **HTTP request mới** tới URL `files.example.test`.
3. Có thể cần DNS/TCP/TLS/ALPN connection mới hoặc một connection hợp lệ đã có trong pool.
4. TCP keepalive của connection cũ **không tự áp cho socket mới** nếu library không cấu hình.
5. Credential scope, cookies và Authorization phải được kiểm tra.
6. `307`/`308` giữ method/body nếu client tự theo redirect; `303` thường chuyển sang GET trừ HEAD.

Redirect là **HTTP semantics**, không phải “server gửi TCP keepalive”.

### 27.2. Content negotiation không phụ thuộc kết nối

Hai GET cùng URL có thể khác:

```text
GET /v1/reports/7
Accept: application/pdf
Accept-Language: vi

GET /v1/reports/7
Accept: application/json
Accept-Language: en
```

Response PDF 20 MB và JSON 2 KB có thời gian truyền/giữ stream khác nhau; HTTP persistent connection có thể reuse sau khi body hoàn tất. `Vary` và `Content-Type` xác định representation/caching, **không bật SO_KEEPALIVE**.

### 27.3. Connection reused không bảo đảm ủy quyền giữ nguyên

Mỗi request phải có authorization hợp lệ. Reuse TCP/TLS connection không thay cookie/token checks; reverse proxy có thể xử lý requests của nhiều principals trên một connection. Không lưu quyền truy cập người dùng đơn thuần theo socket ID.

## 28. HTTP errors và transport failures: bảng phân loại

| Hiện tượng | Có HTTP response status chuẩn? | Diễn giải |
| --- | --- | --- |
| HTTP `200` + body hoàn chỉnh | **Có** | Thành công của response |
| HTTP `204 No Content` | **Có** | Không có response content |
| HTTP `304 Not Modified` | **Có** | Revalidation; không body |
| HTTP `408 Request Timeout` | **Có** nếu server tạo | Server không nhận complete request kịp theo semantics |
| HTTP `421 Misdirected Request` | **Có** | Target authority/connection routing không phù hợp |
| HTTP `429 Too Many Requests` | **Có** | Rate limit policy |
| HTTP `502 Bad Gateway` | **Có** nếu gateway tạo | Upstream failure response |
| HTTP `503 Service Unavailable` | **Có** | Server/gateway tạm không phục vụ |
| HTTP `504 Gateway Timeout` | **Có** nếu gateway tạo | Gateway timeout chờ upstream |
| TCP keepalive probe failure | **Không tự có** | TCP liveness/transport error |
| TCP FIN | **Không tự có** | Graceful transport half-close |
| TCP RST | **Không tự có** | Reset/abort transport connection |
| TLS handshake/certificate failure | **Không tự có** | TLS error trước HTTP |
| HTTP/2 PING no ACK, connection timeout | **Không tự có** | H2 connection liveness failure |
| HTTP/2 `GOAWAY` | **Không tự có** | Protocol drain |
| QUIC PING/ACK failure | **Không tự có** | QUIC transport/path error |
| QUIC `CONNECTION_CLOSE` | **Không tự có** | QUIC connection closing |

### 28.1. Connection close không phải HTTP 408

Server có thể đóng HTTP idle connection **mà không gửi HTTP `408`**. `408` là HTTP status khi server thực sự quyết định tạo một response cho request bị timeout theo semantics. Không map TCP FIN sang `408` theo trực giác.

### 28.2. Gateway 502/504 chỉ là một cách phản ứng

Khi gateway gặp stale upstream connection hoặc timeout, nó có thể tạo `502`/`504` **nếu vẫn có thể gửi HTTP response hợp lệ cho downstream**. Nếu downstream connection cũng đã chết, client có thể chỉ có network exception.

### 28.3. Status 200 trước stream reset không đủ

Nếu server gửi `:status=200` trên H2/H3 rồi connection/stream reset trước khi body hoàn chỉnh, client phải xem transfer **không hoàn tất**, dù HTTP headers từng chứa `200`. Kiểm tra HTTP/2 END_STREAM, QUIC FIN, Content-Length nếu có và integrity checks theo hợp đồng.

### 28.4. “Status 0” thường là quy ước của client

Một SDK có thể biểu diễn network error bằng `status=0`, nhưng **HTTP không có status code 0**. Log phải tách transport failures khỏi HTTP status thật.

## 29. Retry sau stale connection: cẩn thận với POST

Một HTTP/1.1 client reuse socket idle và gửi `POST /v1/orders`. Response không về vì TCP reset/path failure. Có ít nhất hai khả năng:

1. Request chưa tới origin.
2. Origin đã nhận/commit và response thất lạc.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /v1/orders trên pooled connection
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: COMMIT OK
    Note over C,G: Network socket reset / response mất
    O-->>G: HTTP 201 Created + Location
    Note over C: Kết quả nghiệp vụ chưa chắc chắn dù không nhận 201
```

### 29.1. An toàn retry theo method/contract

| Method | HTTP semantics | Retry khi response mất |
| --- | --- | --- |
| `GET`/`HEAD` | Safe và idempotent | Thường có thể retry có budget nếu endpoint đúng semantics |
| `PUT` | Idempotent theo intended effect | Xét ETag/`If-Match` và side effects |
| `DELETE` | Idempotent theo intended effect | Status khác giữa attempts vẫn có thể hợp lệ |
| `POST` | Không idempotent mặc định | **Không retry mù quáng**; server-backed idempotency/đối soát |
| `PATCH` | Không idempotent mặc định | Phụ thuộc patch contract |
| Pool acquire timeout **được xác nhận xảy ra trước send** | Request chưa ra mạng ở attempt ấy | Có thể cân nhắc retry/requeue có giới hạn, không overload |

### 29.2. Idempotency-Key

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-req-001

{"productId":42,"quantity":1}
```

Field này có tác dụng **chỉ khi API/server thực sự hỗ trợ và triển khai** idempotency semantics: lưu outcome, ràng buộc payload/key/TTL và xử lý concurrent duplicates. TCP keepalive **không** biến POST thành idempotent.

### 29.3. Retry budget và reconnect storm

Khi LB idle timeout khiến 10.000 clients cùng gặp stale connections, retry ngay không backoff có thể tạo connection/handshake burst:

- Hạn chế số retry attempts.
- Exponential backoff + jitter.
- Đặt total deadline.
- Có admission control/bounded queues.
- Tránh nhiều tầng client/gateway/service cùng retry nhân bội.
- Với write operations, bảo đảm idempotency hoặc reconcile.
- Chỉ bật probing với số lượng và tần suất có thể vận hành.

**Giữ một kết nối sống bằng mọi giá** không quan trọng hơn **đảm bảo operation đúng và tài nguyên không bị quá tải**.


## 30. Chẩn đoán sự cố: request đầu thành công, request sau khi idle thất bại

Một tình huống thực tế thường bị gắn nhãn “keep-alive bug”:

```text
12:00:00  Client mở TCP/TLS tới api.example.test:443.
12:00:00  GET /v1/products/42 → HTTP 200.
12:00:01  Client đưa connection vào pool idle.
12:01:01  GET /v1/products/43 → connection reset/timeout.
12:01:01  Client tạo connection mới.
12:01:02  GET /v1/products/43 → HTTP 200.
```

Kết luận ban đầu **chỉ** là: lỗi tương quan với **reuse sau idle**. Chưa biết ai đóng connection, client biết trước hay không, TCP keepalive có bật hay không và request có tới origin hay không.

### 30.1. Bắt đầu từ timeline, không bắt đầu từ header

Thu thập:

1. Thời điểm kết nối được tạo, remote IP:port/route.
2. Connection đã từng gửi bao nhiêu requests và response body đã hoàn chỉnh chưa.
3. Thời điểm chuyển idle và tổng idle duration.
4. Client pool reuse decision: kết nối cũ hay tạo mới.
5. TCP FIN/RST/timeout, TLS alert hoặc QUIC close.
6. HTTP version thực của hop: H1/H2/H3.
7. Có proxy/LB/NAT trung gian và các idle timers của chúng không.
8. Request mới đã gửi HEADERS hay bị chặn trước send.
9. Origin/gateway có thấy request mới không.
10. Lỗi phát sinh trong handshake, send, first byte hay giữa body.
11. Server có nhận/quyết định đóng connection do idle policy không.
12. Method có side effects không; retry đã được triển khai an toàn chưa.

### 30.2. Tách ba kết quả khác nhau

| Quan sát | Giả thuyết ưu tiên | Việc kiểm tra |
| --- | --- | --- |
| Client nhận FIN trong idle | Peer chủ động đóng connection | HTTP idle timeout/TTL/graceful shutdown |
| Client chỉ thấy RST khi reuse | Stale connection, reset từ peer/intermediary | Packet captures, LB logs, socket state |
| Client chờ lâu rồi timeout | NAT/firewall blackhole, packet loss hoặc response timeout | TCP retransmission, route, connect/read timers |
| Client không gửi request vì pending queue | Connection pool exhausted | Leased/idle/pending metrics, body lifecycle |
| Client gặp `401`/`403` trên reused connection | Auth/session/authorization | Cookie/token policy, không phải TCP keepalive |
| Client nhận `503` với body hợp lệ | HTTP service unavailable | Gateway/origin capacity; không mặc định keepalive |
| Client thấy h3 và QUIC close | QUIC/HTTP3 lifecycle | QUIC max_idle_timeout, PING/path, không dùng SO_KEEPALIVE |
| HTTP/2 PING timeout | H2 peer/frame processing không đáp | Event loop, H2 PING policy, TCP state |
| HTTP/2 TCP ACK vẫn tới, request timeout | Transport phản hồi nhưng app chậm | Handler, DB, upstream pool/lock |

### 30.3. Đừng sửa mọi trường hợp bằng “keepalive timeout = 1 giờ”

Điều chỉnh một phía quá dài có thể:

- Tăng số idle sockets/FD/memory.
- Không thắng được LB/NAT timeout thấp hơn.
- Giữ connections tới backend cũ trong quá trình rolling deployment.
- Tăng nguy cơ stale reuse nếu không có validation.
- Khi mạng fail, giữ tài nguyên không hữu ích lâu hơn.
- Không sửa endpoint ứng dụng bị treo.

Ngược lại, đặt TTL/idle quá ngắn tạo TCP/TLS handshakes liên tục. **Tối ưu là một trade-off đo được**, không có giá trị đúng cho mọi mô hình.

## 31. Mô hình log/metrics hữu ích

Để phân biệt lỗi connection và request, cần tách **per-connection** và **per-request** telemetry.

### 31.1. Log một request qua pool

```text
timestamp:       2026-11-29T00:00:00Z       (minh họa)
trace_id:        11f0...                    (rút gọn)
method:          GET
url_path:        /v1/products/42
client_http:     HTTP/1.1
pool_route:      https://api.example.test:443
pool_reused:     true
connection_id:   conn-a1                   (ID nội bộ)
connection_age:  120s
idle_duration:   45s
acquire_wait:    2ms
connect_time:    0ms                       (reuse)
request_sent:    true
headers_received:false
transport_error:connection_reset
http_status:     null
retry_attempt:   1
```

Các field chỉ là **mẫu thiết kế telemetry**, không phải một định dạng standard của Java hay proxy. `http_status:null` biểu thị **không nhận status**, không phải HTTP status 0.

### 31.2. Log một request thành công qua reconnect

```text
timestamp:       2026-11-29T00:00:01Z
trace_id:        11f0...
method:          GET
pool_reused:     false
connection_id:   conn-a2
connect_time:    20ms
tls_time:        35ms
client_http:     HTTP/2
request_sent:    true
http_status:     200
response_complete:true
total_duration:  90ms
```

Kết quả cho thấy retry request **được thực hiện trên connection khác và thành công**. Nó **không chứng minh** request đầu chắc chắn chưa tới origin; với `GET` thường có thể retry theo semantics, nhưng với `POST` cần xác nhận transaction outcome.

### 31.3. Metrics nên có

| Nhóm | Chỉ số |
| --- | --- |
| HTTP client pool | total/max, leased, idle, pending acquire, acquire latency |
| Connection reuse | reuse rate, connection age, idle duration trước lỗi, create/close rate |
| Transport | TCP FIN/RST, retransmissions, established sockets, TLS failures |
| TCP keepalive | SO_KEEPALIVE state, OS timers, probes sent/ACK/failed khi có telemetry |
| HTTP/2 | active streams, SETTINGS limit, PING RTT/failure, GOAWAY |
| HTTP/3/QUIC | max idle timeout, PING/path events, connection close code, RTT/loss |
| Gateway/LB | frontend vs upstream idle timeouts, connection churn, 502/504 |
| Origin | handler latency, worker saturation, DB pool wait |
| HTTP semantics | status distribution, method, response complete, cache HIT/MISS |
| Reliability | retry attempts, backoff, duplicate/idempotency-key hits |
| Capacity | CPU, file descriptors, memory, opened/idle connections |

### 31.4. Đừng thu bí mật trong logs

Request paths có thể chứa IDs nhạy cảm; headers như `Authorization`, `Cookie` và query params có thể lộ tokens. Chỉ lưu metadata cần thiết, redaction đúng policy và hạn chế quyền truy cập telemetry.

### 31.5. Một socket phản hồi không cho biết origin route healthy

Nếu CDN trả H2 PING ACK cho browser, gateway→origin connection có thể đang lỗi. Nếu client TCP keepalive được edge ACK, origin DB có thể down. Metrics cần ghi **hop** mà tín hiệu đo phản ánh.

## 32. Phép thử đối chứng: tắt TCP keepalive, giữ HTTP reuse

Một cách kiểm tra cơ chế mà không cần thay system-wide settings:

### 32.1. Chạy server local H1

Dùng `HttpKeepAliveLabServer` ở mục 20.

### 32.2. Thử với curl mặc định

```bash
curl --verbose --http1.1 \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

Quan sát kết nối có được reuse hay không.

### 32.3. Tắt TCP keepalive

```bash
curl --verbose --http1.1 --no-keepalive \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

Dự kiến trong môi trường thuận lợi: **HTTP connection vẫn có thể được reuse**, vì `--no-keepalive` chỉ liên quan TCP probes, không tắt HTTP/1.1 persistence.

### 32.4. Tắt HTTP reuse cho exchange bằng close option

```bash
curl --verbose --http1.1 \
  -H 'Connection: close' \
  'http://127.0.0.1:8080/health' \
  'http://127.0.0.1:8080/health'
```

Dự kiến peer/client sẽ đóng connection sau response phù hợp, request tiếp dùng connection khác. Nếu kết quả khác, kiểm tra **actual request/response headers và library/proxy behavior** thay vì chỉ nhìn flag.

### 32.5. Kết luận lab

| Test | TCP keepalive | HTTP/1.1 persistence | Điều cần phân biệt |
| --- | --- | --- | --- |
| Curl mặc định | Tùy build/OS | Có thể reuse | Baseline |
| `--no-keepalive` | Probe TCP bị tắt theo curl | Vẫn có thể reuse | TCP liveness khác reuse |
| `Connection: close` | Không trực tiếp thay socket option | Không giữ persistent sau exchange | HTTP lifecycle khác TCP probe |

**Lab trên không chứng minh probe đã thực sự xuất hiện**. Muốn quan sát keepalive packets cần giữ socket idle đủ lâu, bật socket option trên đúng connection và capture trong môi trường có quyền.

## 33. Phép thử ngược: bật TCP keepalive nhưng HTTP server vẫn có thể đóng

Tạo hai idle durations trong một lab đủ kiểm soát:

1. HTTP server có **idle timeout ngắn** (ví dụ 10 giây).
2. Client bật TCP `SO_KEEPALIVE` với **first probe muộn** (ví dụ 60 giây).
3. Gửi GET đầu rồi idle 15 giây.
4. Quan sát server đóng bằng FIN/close theo chính sách, hoặc có reset tuỳ transport/OS.
5. Client gửi GET kế tiếp và xem có mở connection mới không.
6. Kết luận: TCP keepalive **không cưỡng ép** server giữ HTTP connection đến 60 giây.

Sau đó thử một thiết bị LB/NAT có idle cutoff ngắn hơn server và xem ai đóng trước. Không thay sysctl production để thực hành; dùng test environment.

## 34. Chọn chiến lược theo workload

### 34.1. API JSON ngắn, requests thường xuyên

Ví dụ service-to-service GET/POST liên tục:

- HTTP client instance/pool dùng chung.
- HTTP/1.1 persistent reuse hoặc HTTP/2 multiplexing.
- Idle eviction/TTL phù hợp LB/server.
- Request total deadline và timeout hợp lý.
- Không nhất thiết TCP keepalive rất dày, vì **traffic ứng dụng đã thường xuyên**.
- Retry GET an toàn có budget; POST cần idempotency.

### 34.2. APIs rất ít request, cách nhau hàng giờ

Có thể **đóng idle connections sớm** và mở lại khi có request; tốn handshake nhưng tránh hàng nghìn idle sockets/probes. Nếu gọi API mỗi 3 giờ, cấu hình TCP keepalive 15 giây cho một socket idle suốt 3 giờ đôi khi là chi phí không đáng.

### 34.3. Long-lived SSE/WebSocket/subscription

- Có streams/connections lâu dài theo contract.
- Cần quy định heartbeat/liveness **ở tầng ứng dụng** nếu muốn phát hiện subscriber mất hoặc bảo vệ proxy idle rules.
- TCP keepalive/HTTP2 PING/QUIC PING có thể bổ trợ nhưng không thay message-level progress.
- Có backpressure, max clients, cancellation, authentication refresh và buffer caps.
- Timeout “idle” phải phù hợp ý nghĩa streaming, không áp mù quáng như JSON GET.

### 34.4. Mobile/IoT trên mạng hay đổi

- QUIC/HTTP3 có cơ chế path/connection migration khi được hỗ trợ, khác TCP.
- Cellular NAT/firewall có timeout riêng, probes tiêu thụ năng lượng.
- Cân bằng app heartbeat, radio wakeups và nhu cầu realtime.
- Không ép giữ TCP socket vô hạn; reconnect/resume có token/idempotency có thể phù hợp hơn.

### 34.5. Hệ thống cần rolling deployments

- Đặt connection TTL/drain behavior để pool không giữ backend cũ vô hạn.
- HTTP/2 GOAWAY/H3 GOAWAY theo quy tắc giúp ngừng nhận streams mới.
- Client có retry/fallback budget nhưng không nhân bội tải.
- Dùng liveness/readiness health checks để LB route traffic, không dùng TCP keepalive ACK như readiness.
- Theo dõi connection churn sau deploy.

## 35. Anti-patterns và cách sửa

### 35.1. “Bật TCP keepalive là sẽ không bao giờ timeout”

**Sai:** OS probe không thắng server HTTP idle timeout, LB policy hay read deadline.

**Đúng:** Kiểm tra ai đóng, khi nào, trên hop nào; dùng idle eviction/reconnect và probes theo mục tiêu cụ thể.

### 35.2. “Thêm Keep-Alive header trong HTTP/2”

**Sai:** H2/H3 cấm connection-specific fields của H1.x; có thể làm malformed message.

**Đúng:** Dùng protocol stack và PING/idle policy của H2/H3, không gửi hop-by-hop H1 header.

### 35.3. “Dùng TCP keepalive để giữ đăng nhập”

**Sai:** Session expiration/token validity là tầng application/security.

**Đúng:** Thiết kế session refresh/auth flow an toàn, không buộc user identity vào socket.

### 35.4. “Ping mỗi giây cho tất cả kết nối”

**Sai:** Có thể gây load, battery/CPU cost, proxy abuse protections.

**Đúng:** Xác định yêu cầu phát hiện lỗi và thời hạn LB/NAT; chọn nhịp có cơ sở, jitter nếu cần.

### 35.5. “Gặp reset thì retry POST ngay”

**Sai:** Server có thể đã commit trước khi response mất.

**Đúng:** Idempotency key được server hỗ trợ, reconcile transaction, retry budget.

### 35.6. “Response có 200 thì connection chắc reusable”

**Sai:** Body có thể chưa hoàn chỉnh, server có thể trả `Connection: close` hoặc GOAWAY/drain.

**Đúng:** Consume/close body theo library contract, kiểm tra framing và connection state.

### 35.7. “TCP ESTABLISHED tức server app healthy”

**Sai:** Kernel vẫn ACK khi application deadlock.

**Đúng:** HTTP readiness checks, request deadlines, handler/upstream metrics.

### 35.8. “Chỉ cần chỉnh một hop là đủ”

**Sai:** Browser→CDN H3, CDN→gateway H2 và gateway→origin H1 là các connections/timers riêng.

**Đúng:** Vẽ topology, đo từng hop, điều chỉnh đúng owner.

## 36. Checklist chẩn đoán 16 bước

1. **Xác định HTTP version thực** trên chặng lỗi: H1, H2 hay H3.
2. **Xác định socket/connection/stream**: có bị reuse không?
3. **Thu thập timeline**: connection created, last activity, idle duration, request send, response end.
4. **Phân biệt request chưa gửi với request đã gửi**; đặc biệt khi cân nhắc retry.
5. **Kiểm tra HTTP/1.1 headers**: `Connection: close`, historical `Keep-Alive` hints, framing `Content-Length`/`chunked`.
6. **Kiểm tra body lifecycle**: response đã consume/close/cancel đúng chưa?
7. **Kiểm tra client pool**: idle/leased/pending, TTL, eviction, stale validation.
8. **Kiểm tra TCP socket option**: `SO_KEEPALIVE` bật thật trên socket ấy chưa?
9. **Kiểm tra OS keepalive timing**: idle, interval, count; có khác môi trường container/host không?
10. **Đối chiếu server/LB/NAT/firewall idle timeouts**: thiết bị nào có cutoff thấp nhất?
11. **Kiểm tra FIN/RST/blackhole** bằng logs/packet capture được phép.
12. **Nếu H2**: xem HTTP/2 PING ACK, GOAWAY, stream state và TCP loss/flow control.
13. **Nếu H3**: xem QUIC idle timeout, PING/path validation, congestion; không dùng TCP SO_KEEPALIVE.
14. **Tách HTTP status khỏi transport errors**; phân biệt `408`/`502`/`504` với TCP reset.
15. **Xác minh auth/cache/redirect/session**: không quy `401`/`304` hay redirect thành keepalive issue.
16. **Đo sau thay đổi**: reuse rate, reconnects/s, request p95/p99, error rate, probes/connection, CPU/FD, retries, duplicate operations.

### 36.1. Decision tree nhanh

```mermaid
flowchart TD
    A["Request sau idle lỗi"] --> B{"Có HTTP response status thật?"}
    B -->|"Có"| C["Phân loại HTTP semantics: 401/408/429/502/503/504..."]
    B -->|"Không"| D{"Request đã được gửi?"}
    D -->|"Chưa"| E["Pool/acquire/connect/TLS/QUIC diagnostics"]
    D -->|"Đã hoặc không chắc"| F{"Actual transport?"}
    F -->|"TCP H1/H2"| G["FIN/RST/retransmission, SO_KEEPALIVE, LB idle, H2 PING"]
    F -->|"QUIC H3"| H["QUIC idle, PING, path, CONNECTION_CLOSE, ALPN"]
    C --> I["Kiểm tra body completeness và outcome"]
    E --> I
    G --> I
    H --> I
    I --> J{"Method có side effects?"}
    J -->|"Có"| K["Idempotency/reconcile trước retry"]
    J -->|"Không"| L["Bounded retry theo request policy"]
```

Decision tree là khung điều tra, **không biến timeout không rõ nguyên nhân thành bằng chứng đã hoặc chưa commit**.

## 37. Những ngộ nhận phổ biến

- **“HTTP keep-alive và TCP keepalive là cùng một thứ.”** Sai: HTTP reuse vs TCP liveness probes.
- **“`Connection: keep-alive` bắt server giữ connection vô hạn.”** Sai.
- **“HTTP/1.1 cần gửi `Connection: keep-alive` mỗi request.”** Sai: persistent mặc định khi đủ điều kiện.
- **“HTTP/1.0 mặc định persistent như HTTP/1.1.”** Sai.
- **“`Keep-Alive: timeout=5` là thời gian kết thúc user session.”** Sai.
- **“`Keep-Alive: max=100` là giới hạn 100 requests/giây.”** Sai.
- **“`Connection: close` nghĩa là server trả lỗi 500.”** Sai.
- **“Client gửi `Connection: close` làm mọi upstream connections bị đóng.”** Sai: hop-by-hop.
- **“Có header Keep-Alive trong HTTP/2 là cách bật H2 persistence.”** Sai: không được gửi connection-specific fields.
- **“HTTP/3 dùng TCP keepalive.”** Sai: HTTP/3 chạy trên QUIC/UDP.
- **“HTTP/2 PING và TCP ACK là cùng một gói.”** Sai: H2 frame vs TCP segment-level ACK.
- **“QUIC PING là HTTP GET /health.”** Sai: QUIC transport frame.
- **“TCP keepalive gửi HTTP request body nhỏ.”** Sai.
- **“TCP keepalive thành công chứng minh DB healthy.”** Sai.
- **“TCP ACK từ edge chứng minh origin xử lý được request.”** Sai.
- **“Bật SO_KEEPALIVE đặt response timeout.”** Sai: khác timer.
- **“TCP retransmission là keepalive probe.”** Sai.
- **“Khi TCP idle chỉ cần probe một lần là luôn phát hiện mọi lỗi.”** Sai: OS interval/count/network policies.
- **“NAT chắc chắn kéo dài mapping khi thấy keepalive probe.”** Không bảo đảm.
- **“Idle timeout của client và server phải bằng nhau.”** Không có quy tắc đó.
- **“Kết nối reusable nghĩa là phải reuse.”** Sai: pool/server policy có thể đóng.
- **“TLS session resumption chính là HTTP persistent connection.”** Sai.
- **“Một socket phải gắn với một user session.”** Sai.
- **“TCP connection cũ đóng có nghĩa user logout.”** Sai.
- **“Cookie/token còn hợp lệ nghĩa là socket sẽ sống.”** Sai.
- **“`Cache-Control: max-age=60` giữ socket 60 giây.”** Sai.
- **“`Alt-Svc: ma=3600` là TCP keepalive interval.”** Sai.
- **“`304 Not Modified` có response body đầy đủ nhưng không cần keepalive.”** Sai: 304 không mang body.
- **“`Connection: close` trong H1 là giải pháp cho H2 GOAWAY.”** Sai: protocol-specific.
- **“Java Socket#setKeepAlive áp dụng cho HttpClient sockets khác.”** Sai.
- **“JDK 17 HttpClient.Builder có standard setTcpKeepAlive.”** Sai.
- **“`curl --no-keepalive` tắt HTTP/1.1 reuse.”** Sai: nó tắt TCP keepalive, không tương đương HTTP close.
- **“`curl -H 'Connection: close'` cấu hình OS TCP probes.”** Sai.
- **“TCP ESTAB trên Linux luôn chứng minh response sẽ tới.”** Sai.
- **“Browser h3 nên phải có TCP SO_KEEPALIVE.”** Sai.
- **“HTTP/2 PING ACK bảo đảm HTTP 200 từ business endpoint.”** Sai.
- **“`408` là tín hiệu bắt buộc của idle socket closure.”** Sai.
- **“`502` là tên khác của TCP reset.”** Sai: gateway có thể tự tạo HTTP response 502.
- **“HTTP `200` headers nghĩa là body đã nhận đủ.”** Sai.
- **“Retry POST sau stale socket luôn an toàn.”** Sai.
- **“Probes càng dày thì hệ thống càng tốt.”** Sai: overhead/battery/limits có thể tăng.

## 38. Bài tập tự kiểm tra

**Tình huống A.** Một HTTP/1.1 response không có `Connection: keep-alive` nhưng body framing hoàn chỉnh và không có `Connection: close`. Connection có thể được reuse không?

**Tình huống B.** HTTP/1.0 client không gửi keep-alive extension. Nó có được mặc định kỳ vọng connection persistent như H1.1 không?

**Tình huống C.** Response H1 có `Connection: close` nhưng status `200`. Đó là HTTP failure không?

**Tình huống D.** Server gửi `Keep-Alive: timeout=5, max=100`. Client có thể chắc chắn server giữ socket đúng 5 giây và cho 100 requests tiếp theo không?

**Tình huống E.** Browser→edge H1 với `Connection: close`, edge→origin là một pooled H2 connection. Edge bắt buộc đóng H2 upstream connection luôn không?

**Tình huống F.** Client gửi `Connection: keep-alive` trong HTTP/2 HEADERS. Đây có phải cách hợp lệ bật persistence không?

**Tình huống G.** TCP `SO_KEEPALIVE=true` có tự gửi `GET /health` và nhận status `200` không?

**Tình huống H.** Java `Socket.setKeepAlive(true)` có tự đặt `HttpClient.Builder` keepalive cho mọi outbound requests không?

**Tình huống I.** Linux có `tcp_keepalive_time` lớn nhưng LB idle cutoff rất ngắn. TCP probe có kịp ngăn stale socket không?

**Tình huống J.** TCP keepalive probe được ACK nhưng Spring handler kẹt chờ DB. Điều gì đã được chứng minh và điều gì chưa?

**Tình huống K.** Một H1 connection có response `Content-Length: 1000000` và ứng dụng chỉ đọc 50 bytes. Có thể mặc định trả connection về pool ngay không?

**Tình huống L.** H1 response có chunked body và chunk kết thúc `0`. Nó có phải dấu hiệu socket TCP phải đóng không?

**Tình huống M.** Client chủ động đóng một H1 response body trước EOF. Có bảo đảm socket vẫn reusable không?

**Tình huống N.** Client dùng HTTP/2 trên TLS/TCP. Có thể đồng thời có TCP keepalive và HTTP/2 PING không?

**Tình huống O.** H2 PING ACK phản hồi. Có chắc route `/v1/orders` sẽ trả HTTP `200` không?

**Tình huống P.** H2 connection nhận GOAWAY. Có nghĩa mọi active requests đều nhận HTTP `503` không?

**Tình huống Q.** HTTP/3 chạy trên QUIC/UDP. Có cần `SO_KEEPALIVE` TCP để duy trì connection này không?

**Tình huống R.** QUIC PING được ACK. Có nghĩa auth token còn hợp lệ không?

**Tình huống S.** H3 client chưa nhận request body vì flow control `MAX_STREAM_DATA` cạn. Đây có phải lỗi TCP keepalive không?

**Tình huống T.** Server chủ động FIN sau HTTP response hoàn chỉnh khi idle. Có thể là hành vi bình thường không?

**Tình huống U.** NAT xóa state và drop gói, client không thấy FIN/RST. Triệu chứng có thể khác thế nào với graceful close?

**Tình huống V.** Client phát GET trên socket stale và nhận TCP RST trước HTTP response. Có HTTP status code chuẩn nào bắt buộc đi cùng RST không?

**Tình huống W.** HTTP `408 Request Timeout` được server gửi. Có phải đó là TCP keepalive probe failure packet không?

**Tình huống X.** Gateway gửi `504 Gateway Timeout` vì upstream không phản hồi. Browser đã nhận HTTP status chưa?

**Tình huống Y.** `curl --no-keepalive --http1.1` gửi hai GET tuần tự trong cùng invocation. HTTP connection có còn khả năng reuse không?

**Tình huống Z.** `curl -H 'Connection: close' --http1.1` thay TCP keepalive OS timing hay HTTP connection lifecycle?

**Tình huống AA.** Một app gửi GET mỗi 100 ms. TCP keepalive probe sau 30s idle có cần phát đều trong lúc có HTTP data traffic không?

**Tình huống AB.** Client giữ 100.000 idle sockets và gửi PING mỗi giây. Nêu hai trade-offs.

**Tình huống AC.** Spring session timeout=30m, Tomcat keep-alive timeout=20s. Client rỗi 40s rồi gửi request với cookie còn hợp lệ. Kết quả kết nối/session có thể ra sao?

**Tình huống AD.** CDN cache HIT trả `GET /products/42`. Origin bắt buộc có TCP request mới không?

**Tình huống AE.** Server trả `304 Not Modified`. Response body có tồn tại không? Có liên quan TCP keepalive trực tiếp không?

**Tình huống AF.** Một HTTP `308 Location` redirect tới host khác. Connection TCP keepalive của origin cũ có tự áp cho socket đích mới không?

**Tình huống AG.** Browser dùng H3 đến edge, edge dùng H2 tới gateway, gateway H1 tới origin. Phải đo keepalive trên những hops nào?

**Tình huống AH.** `X-Forwarded-Proto: https` có chứng minh client dùng HTTP/3 không?

**Tình huống AI.** Client nhận `:status=200` trên H2 rồi stream reset trước END_STREAM. Có coi body hoàn chỉnh không?

**Tình huống AJ.** `POST /orders` đã commit nhưng response mất vì stale connection. Retry ngay mà không idempotency có nguy cơ gì?

**Tình huống AK.** Pool acquire timeout xảy ra trước khi gửi request. Có thể kết luận origin đã tạo response lỗi không?

**Tình huống AL.** Server có TCP ACK hoạt động nhưng application event loop deadlock. Health check liveness ở lớp nào có thể phát hiện tốt hơn?

**Tình huống AM.** Sau idle 35s, request mới thường thất bại khi LB có idle timeout 30s và TCP first probe 120s. Ba hướng xử lý nên kiểm tra?

**Tình huống AN.** Tại sao tăng `Cache-Control: max-age` không tự sửa stale pooled socket?

### Gợi ý đáp án

1. **A:** Có thể. HTTP/1.1 persistent mặc định khi message framing/peer policy hợp lệ; không cần header `Connection: keep-alive`.
2. **B:** Không. HTTP/1.0 thường không persistent mặc định; extension cần hai phía hỗ trợ.
3. **C:** Không. `200` cho biết HTTP success; `close` biểu đạt không giữ connection reusable.
4. **D:** Không. Giá trị là hints/implementation-specific, có thể bị timeout/capacity policy khác tác động.
5. **E:** Không. Hop-by-hop: edge quản lý upstream connection riêng.
6. **F:** Không. HTTP/2 cấm connection-specific field như H1.x.
7. **G:** Không. SO_KEEPALIVE tạo TCP probes/ACK, không có HTTP method/path/status.
8. **H:** Không. Nó chỉ áp dụng cho đối tượng Socket mà bạn cấu hình.
9. **I:** Thường không; first probe tới quá muộn so với cutoff. Cần kiểm tra config/path/OS thực tế.
10. **J:** TCP peer/path phản hồi; chưa chứng minh handler/DB và HTTP response healthy.
11. **K:** Không. Body chưa kết thúc; lease/socket có thể chưa reusable.
12. **L:** Không. Zero chunk kết thúc message body; connection có thể vẫn persistent.
13. **M:** Không. Library có thể phải đóng H1 connection thay vì reuse.
14. **N:** Có. Chúng hoạt động ở hai tầng, không thay nhau.
15. **O:** Không. PING ACK không bảo đảm business endpoint.
16. **P:** Không. GOAWAY phục vụ drain, không bắt buộc tạo `503` cho streams active.
17. **Q:** Không. H3/QUIC không dùng TCP; QUIC có PING/idle timeout riêng.
18. **R:** Không. QUIC ACK là transport liveness, không xác nhận token.
19. **S:** Không. Đó là QUIC flow control, khác TCP keepalive.
20. **T:** Có. Idle close có thể là policy đúng và không phải lỗi nghiệp vụ.
21. **U:** Client có thể thấy socket ESTAB cục bộ, request sau treo/retransmit rồi timeout thay vì nhận FIN ngay.
22. **V:** Không. TCP RST là transport event, không có HTTP status bắt buộc.
23. **W:** Không. 408 là HTTP response status, không phải TCP probe.
24. **X:** Có. Nếu gateway thật sự tạo và gửi response `504` cho browser, đó là HTTP status; khác raw network timeout.
25. **Y:** Có thể. `--no-keepalive` tắt TCP keepalive; HTTP persistence vẫn độc lập.
26. **Z:** Thay HTTP/1.1 close/reuse semantics, không cấu hình OS TCP probes.
27. **AA:** Không. Traffic ứng dụng hoạt động thì TCP không idle theo cơ chế keepalive.
28. **AB:** Packet/CPU/memory/battery cost, network/NAT/abuse limits và reconnect/failure storms.
29. **AC:** TCP connection có thể bị Tomcat đóng sau 20s idle; request mới dùng connection khác trong khi session vẫn có thể hợp lệ theo cookie/session policy.
30. **AD:** Không. Cache HIT có thể đáp ứng mà không gọi origin.
31. **AE:** `304` không mang body và liên quan HTTP cache revalidation; không chỉnh TCP keepalive.
32. **AF:** Không. Redirect tạo request tới authority mới; socket/connection policy của đích áp riêng.
33. **AG:** Browser-edge QUIC idle/PING; edge-gateway H2 PING/TCP; gateway-origin H1 persistence/TCP; đo từng hop.
34. **AH:** Không. `https` scheme không chứng minh ALPN `h3`.
35. **AI:** Không. Status 200 headers không đủ, body bị cắt trước stream completion.
36. **AJ:** Tạo order trùng; cần server-backed idempotency key hoặc đối soát.
37. **AK:** Không. Request có thể chưa ra mạng; không tự gán HTTP status.
38. **AL:** HTTP application readiness/response deadlines/handler metrics phù hợp hơn TCP ACK.
39. **AM:** Client idle eviction ngắn hơn LB; điều chỉnh timeouts/keepalive probes theo policy nếu phù hợp; xác minh LB/NAT/path và reconnect/retry an toàn.
40. **AN:** `Cache-Control` điều khiển representation freshness, không quản lý TCP socket state.

## 39. Tài liệu quy chuẩn nên biết

| Tài liệu | Khía cạnh cần đối chiếu |
| --- | --- |
| [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) | Persistent connections, message framing, connection-specific fields |
| [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) | Method, status, redirects, connection semantics và HTTP fields |
| [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) | Streams, PING, GOAWAY và prohibition connection-specific headers |
| [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) | HTTP/3 trên QUIC, request streams và header requirements |
| [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000) | QUIC PING, idle timeout, streams, connection close |
| [RFC 9293 — TCP](https://www.rfc-editor.org/rfc/rfc9293) | TCP transport behavior, keepalive và connection state |

Các RFC giải thích **giao thức**; giá trị timeout mặc định, connection pool behavior và socket option API vẫn phải được xác minh theo **JDK/library/server/OS version** đang sử dụng.

---

**Ghi nhớ:** **HTTP keep-alive** là khả năng **giữ và tái sử dụng HTTP connection** cho những request–response tiếp theo: HTTP/1.1 **persistent mặc định** nếu framing và policy cho phép, `Connection: close` báo không reuse, còn `Keep-Alive: timeout=...` chỉ là HTTP/1.x hint/extension theo implementation. **TCP keepalive** là **SO_KEEPALIVE probes của TCP stack khi socket idle**, dùng để phát hiện một số đường kết nối mất phản hồi; nó **không gửi HTTP request, không giữ user session, không buộc server/LB duy trì socket và không chứng minh business handler khỏe**. HTTP/2 trên TCP có **HTTP/2 PING riêng** và có thể đồng thời dùng TCP keepalive; HTTP/3 trên QUIC/UDP **không dùng TCP keepalive**, mà có **QUIC PING/idle timeout**. Khi request sau idle gặp lỗi, hãy xác định **protocol/hop, thời gian idle, ai đóng trước, FIN/RST/blackhole, connection reuse, body completion và request có tới origin chưa**. Không lấy TCP reset làm HTTP status; **không retry POST vô điều kiện** khi response có thể đã mất sau commit.
