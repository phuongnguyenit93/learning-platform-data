# Chi phí DNS, kết nối, TLS và tác dụng của tái sử dụng kết nối

Hai yêu cầu HTTP tới cùng một API có body giống nhau nhưng có thể mất thời gian rất khác nhau. **Lần đầu**, client cần tìm địa chỉ máy chủ, thiết lập kết nối vận chuyển và xác thực kênh HTTPS trước khi gửi request. **Lần sau**, client có thể gửi trên kết nối đang mở, bỏ qua phần lớn những bước ấy. Trong một giao diện gọi nhiều API nhỏ, chỉ riêng việc tạo lại kết nối liên tục cũng có thể khiến tổng độ trễ lớn và tăng tải cho client, gateway và server.

Bài **“Chi phí DNS, kết nối, TLS và tác dụng của tái sử dụng kết nối”** thuộc chương **Hiệu năng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Ta sẽ lần theo hành trình URL → DNS → TCP hoặc QUIC → TLS → HTTP request/response, giải thích **cold connection**, **warm connection**, session resumption, connection pooling, HTTP/1.1 keep-alive, HTTP/2 multiplexing và HTTP/3; thực hành đo bằng `curl`, Java 17 và browser Performance API. Nội dung liên hệ với URL, method, status, header, body, redirect, cache, timeout và các lỗi truyền tải để đánh giá hiệu năng đúng ngữ nghĩa.

## 1. Một request HTTP không chỉ tốn thời gian xử lý nghiệp vụ

Đặt cùng một request logic:

```http
GET /catalog/items/SKU-42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Các pha có thể tham gia:

```mermaid
flowchart LR
    U["Client có URL"] --> D["DNS: tên → địa chỉ"]
    D --> C["Thiết lập transport: TCP hoặc QUIC"]
    C --> T["TLS: xác thực, khóa bảo mật"]
    T --> W["Gửi HTTP request"]
    W --> G["CDN / gateway / app / DB"]
    G --> R["Response status + headers"]
    R --> B["Đọc hết body"]
    B --> P["Giải mã / parse / validate"]
    P --> X["Dùng kết quả"]
```

Không phải mọi request đều chạy qua toàn bộ sơ đồ:

- DNS có thể đã được cache, hoặc endpoint dùng IP trực tiếp.
- Kết nối có thể **đang mở** và còn sử dụng được.
- TLS có thể được tái sử dụng qua **kênh đã thiết lập**, hoặc thiết lập mới nhưng được **session resumption**.
- Proxy có thể terminate TLS và mở connection khác tới origin.
- HTTP cache có thể trả response ngay mà không cần gọi origin.
- HTTP/3 dùng QUIC, trong đó TLS 1.3 được tích hợp vào handshake vận chuyển, **không có bước TCP handshake riêng**.
- Một lần điều hướng/redirect có thể tạo **nhiều** HTTP exchanges, thậm chí qua nhiều origins.

### Công thức dự toán cho một đường đi TCP + HTTPS

Để phân tích một exchange ban đầu dùng TCP, có thể hình dung:

\[
T_{\text{total}}
\approx T_{\text{pool}}
+ T_{\text{DNS}}
+ T_{\text{TCP}}
+ T_{\text{TLS}}
+ T_{\text{upload}}
+ T_{\text{upstream}}
+ T_{\text{download}}
+ T_{\text{parse}}
\]

Đây chỉ là **mô hình phân rã để học**, không phải đẳng thức tuyệt đối: một số pha có thể chồng lên nhau, chạy song song, dùng cache, có retries/redirects hoặc khác theo giao thức. Với QUIC/TLS trong HTTP/3 không nên cộng `T_TCP` và `T_TLS` như hai handshake tuần tự.

**Đo cùng một boundary.** `Server handler duration=12ms` không mâu thuẫn với `client total=230ms` nếu còn 218ms nằm ở DNS/kết nối/TLS/network/pool/body.

## 2. Cold connection, warm connection và cold application là ba khái niệm

| Thuật ngữ | Ý nghĩa | Có chắc phải làm lại DNS? |
|---|---|---|
| **Cold connection** | Không có kết nối transport/TLS có thể tái sử dụng cho exchange | Không: DNS có thể còn cache |
| **Warm connection** | Có kết nối đang mở, hợp lệ, được pool chọn để gửi request | Không: thường không cần DNS/connect/TLS handshake mới cho lần đó |
| **Warm DNS, cold socket** | Đã có địa chỉ IP nhưng phải mở socket/QUIC connection mới | Không |
| **TLS resumed connection** | Kết nối mới dùng thông tin phiên TLS cũ để rút ngắn xác lập phiên | Vẫn cần thiết lập một connection mới |
| **Cold application** | Backend mới khởi động/JIT/cache DB chưa ấm | Có thể độc lập với tình trạng network connection |
| **Cold CDN cache** | Cache miss và phải gọi origin | Có thể độc lập với client connection |

**TLS session resumption không phải connection reuse.** Resumption vẫn thiết lập kết nối TLS mới theo cơ chế giao thức; reuse là **gửi HTTP requests mới trên chính kết nối đã thiết lập** và còn phù hợp.

Một connection warm có thể đi kèm **cache miss** và backend rất chậm. Ngược lại, cold connection tới CDN gần người dùng có thể nhận response cache hit nhanh.

## 3. DNS: từ tên trong URL tới địa chỉ có thể kết nối

Một URL như `https://api.example.test/v1/orders` cung cấp:

- `https`: scheme và yêu cầu bảo mật;
- `api.example.test`: hostname;
- Port mặc định của HTTPS thường là 443 nếu URI không chỉ rõ;
- `/v1/orders`: path dùng để định tuyến HTTP, **không được gửi vào DNS**.

Client cần một hoặc nhiều địa chỉ IP phù hợp để kết nối. Luồng tổng quát:

```text
Application / browser
    |
    ├─ Application/host cache?
    ├─ OS stub resolver / local cache?
    └─ Recursive DNS resolver
           |
           ├─ Cached answer?
           └─ Nếu không: truy vấn theo DNS delegation
                    |
                    └─ A / AAAA / CNAME và record liên quan
    |
    └─ Client chọn địa chỉ để thử kết nối
```

DNS trả dữ liệu tên/địa chỉ; **nó không gửi HTTP request thay cho client**, và không biết chắc server có sẵn sàng xử lý `GET /v1/orders` hay không.

### Một số record liên quan

| Record | Vai trò thường gặp |
|---|---|
| `A` | IPv4 address |
| `AAAA` | IPv6 address |
| `CNAME` | Alias tới tên khác, có thể dẫn đến nhiều bước tra cứu |
| `HTTPS` / `SVCB` | Thông tin dịch vụ, endpoint/transport/ALPN hints khi client hỗ trợ; theo RFC 9460 |
| `TTL` của DNS record | Gợi ý thời gian caching theo cơ chế DNS |
| Negative response (ví dụ NXDOMAIN) | Có thể được cache theo negative caching rules; không phải HTTP 404 |

**DNS `NXDOMAIN` khác HTTP `404 Not Found`**. NXDOMAIN có thể khiến HTTP client không thiết lập được kết nối và **không nhận bất kỳ HTTP status nào**.

### Cùng hostname không bảo đảm cùng máy

Tên có thể có nhiều địa chỉ, load balancing, Anycast hoặc routing CDN. Một client ở Hà Nội và một client ở Singapore có thể được dẫn đến edge khác nhau. DNS answer có thể thay đổi theo thời gian, TTL, resolver hoặc địa chỉ nguồn của truy vấn.

Không suy rằng “DNS resolve nhanh” đồng nghĩa “TCP connect nhanh”: kết nối tới IP đã chọn còn phụ thuộc route, RTT, packet loss, firewall, server capacity và IPv4/IPv6 behavior.

## 4. Tại sao DNS nhanh ở lần hai nhưng chậm ở lần đầu?

DNS có **nhiều tầng cache**:

- Browser/application cache, tùy runtime;
- Cache của hệ điều hành, local stub hoặc resolver;
- Recursive resolver cache;
- CDN/service-discovery resolver, tùy kiến trúc;
- Negative cache cho tên không tồn tại theo policy.

Nếu answer còn hợp lệ theo cache policy, client/resolver có thể trả lời nhanh hơn so với một lookup phải truy vấn nhiều nameservers. Vì thế **DNS timing không cố định trên mọi request**.

### DNS TTL không đồng nghĩa socket lifetime

Một bản ghi A có TTL 60 giây **không có nghĩa** một TCP/TLS connection tới địa chỉ đó **bắt buộc đóng sau 60 giây**. DNS TTL áp vào caching câu trả lời tên; connection có vòng đời riêng do HTTP client, TCP/QUIC, server, proxy và LB quản lý.

Ngược lại, DNS record vẫn còn cache không có nghĩa socket còn mở. Client có thể phải tạo connection mới tới IP đã biết.

### TTL ngắn và biến động DNS

Một TTL thấp có thể tăng tần suất resolver refresh/miss, nhưng không có công thức đơn giản “TTL giảm 10 lần thì latency tăng 10 lần”. Application caches, prefetch, DNS stale answering, resolver policy, proxy, connection reuse và số lượng clients đều ảnh hưởng.

**Đừng tự kéo dài TTL vô hạn** để “tăng hiệu năng”: có thể giữ địa chỉ cũ sau failover, thay đổi hạ tầng hoặc service discovery. TTL phải tuân chiến lược vận hành, fault recovery và chính sách DNS.

### Đo DNS của localhost có ý nghĩa hạn chế

`http://127.0.0.1:8095` không yêu cầu DNS hostname lookup theo cách thông thường. `localhost` thường đi qua hosts/local resolver, cũng **không đại diện** lookup tới DNS public. Dùng localhost để quan sát **connection reuse** thì tốt, nhưng không được lấy `time_namelookup` tại đó làm “DNS latency Internet”.

## 5. DNS còn phải chọn đường IPv4/IPv6 và endpoint

Một hostname có thể có cả `A` lẫn `AAAA`. Client có thể áp dụng **Happy Eyeballs** hoặc chiến lược racing/connection fallback để tránh bị treo trên một address family hỏng.

Điều này có thể khiến kết quả timing khó tách thành một cột DNS rồi một cột TCP thuần:

- Lookup A/AAAA có thể đồng thời hoặc overlap;
- Client có thể thử nhiều địa chỉ;
- Một address chậm/blackholed làm kết nối bị trì hoãn;
- Proxy hoặc VPN có thể thay đổi resolver và đường đi;
- HTTP/3 discovery có thể liên quan Alt-Svc/HTTPS records;
- Hostname được resolve ở client hay proxy tùy loại proxy.

Nếu cùng URL thỉnh thoảng rất chậm, không vội kết luận backend DB bị chậm. Kiểm tra **DNS cache miss, address selection, IPv6 fallback, connect timeout và remote IP** trước.

### Kết nối tới hostname qua proxy

Khi dùng HTTP proxy hoặc HTTPS forward proxy, `curl`/browser có thể kết nối **tới proxy trước**, sau đó dùng CONNECT cho HTTPS. DNS của origin có thể do proxy thực hiện. Các timing markers lúc ấy phản ánh **đường đi có proxy**, không phải luôn đo trực tiếp origin.

Để so sánh công bằng, ghi rõ có **VPN, corporate proxy, service mesh hoặc CDN** hay không.

## 6. TCP handshake: chi phí kết nối mới với HTTP/1.1 và HTTP/2

Một TCP connection mới thường bắt đầu bằng **three-way handshake**:

```text
Client                               Server
   │──────────── SYN ─────────────────>│
   │<──────── SYN+ACK ─────────────────│
   │──────────── ACK ─────────────────>│
   │                                    │
   │      TCP connection established   │
```

Trong trường hợp bình thường, handshake này tốn xấp xỉ **một network round-trip time (RTT)** trước khi client có một connection TCP đã được thiết lập và sẵn sàng cho dữ liệu ứng dụng theo cơ chế thường gặp. Không phải mọi implementation/đường mạng đều có timing đúng bằng một RTT: packet loss, retransmission, SYN backlog, proxy, TCP Fast Open (nếu được hỗ trợ và an toàn) và scheduling có thể thay đổi.

### RTT khác bandwidth

**RTT** đo thời gian đi–về tín hiệu; **bandwidth** mô tả lượng dữ liệu có thể truyền mỗi đơn vị thời gian. Một HTTP request nhỏ có thể bị chi phối bởi RTT khi mở kết nối mới, dù đường truyền có bandwidth rất cao.

Ví dụ giả định:

```text
RTT client ↔ edge = 80 ms
TCP handshake ≈ 1 RTT = 80 ms
TLS 1.3 full handshake sau TCP ≈ 1 RTT = 80 ms
----------------------------------------------
Handshake setup ước lượng ≈ 160 ms
(Chưa tính DNS, HTTP request/response, xử lý server)
```

Với một body JSON 300 bytes, giảm size thêm 50 bytes có thể ít tác dụng hơn việc **tái sử dụng kết nối và tránh 160ms setup** trong ví dụ này.

## 7. TLS handshake: bảo mật có chi phí nhưng không phải mỗi request đều trả lại

HTTPS dùng TLS để xác thực endpoint và bảo vệ dữ liệu truyền. Trong mô hình truyền thống **TLS over TCP**, sau khi TCP được thiết lập, client và server thương lượng phiên TLS. Chi phí phụ thuộc TLS version, session resumption, cipher/key exchange, certificate chain validation và mạng.

### TLS 1.2 và TLS 1.3

| Trường hợp | Hình dung về latency handshake | Lưu ý |
|---|---|---|
| TLS 1.2 **full handshake** trên TCP | Thường khoảng **2 RTT** TLS thêm sau TCP trong dạng phổ biến | Không phải mọi trường hợp đều đúng do resumption, extensions, topology |
| TLS 1.3 **full handshake** trên TCP | Thường khoảng **1 RTT** TLS thêm sau TCP | Certificate verification và CPU vẫn tốn thời gian |
| TLS session resumption | Có thể giảm chi phí setup so với full handshake | **Vẫn tạo connection mới** nếu không reuse socket |
| TLS 1.3 **0-RTT early data** | Có thể gửi một số application data sớm khi nối lại phiên, nếu được hỗ trợ | Có **nguy cơ replay**, không được coi an toàn cho mọi HTTP method |
| HTTP/3 + QUIC/TLS 1.3 | Handshake transport và TLS tích hợp | **Không cộng thêm một TCP handshake** |

Các số RTT là cách hình dung protocol ở điều kiện bình thường, **không phải cam kết latency**. TLS handshake còn chịu scheduling, CPU, certificate trust, packet loss và middleboxes.

### Các bước của TLS 1.3 (rút gọn)

```text
Client                       HTTPS Server
  │──── ClientHello ────────────>│
  │<── ServerHello + encrypted   │
  │    extensions/certificate... │
  │──── Finished ────────────────>│
  │       Application Data        │
```

TLS 1.3 giảm round-trips so với nhiều kịch bản TLS 1.2 và sử dụng cơ chế bảo mật hiện đại. Điều này không có nghĩa **bỏ xác thực chứng chỉ** để tiết kiệm CPU. Chạy `curl -k` hoặc tắt certificate verification chỉ để đo “nhanh hơn” tạo một thử nghiệm sai về an toàn và không nên dùng trong production.

### Session resumption khác giữ kết nối sống

- **Reuse:** gửi GET kế tiếp trên connection TLS đã được thiết lập.
- **Resumption:** mở connection mới nhưng tận dụng trạng thái/PSK/ticket phù hợp từ phiên trước để rút ngắn phần thương lượng TLS.
- **0-RTT:** một tối ưu tùy chọn của resumption, có rủi ro replay với một số dữ liệu ứng dụng.

Với một connection đã mở, không cần full TLS handshake **cho từng HTTP request**. Vì vậy tối ưu **pooling/reuse** thường ảnh hưởng lớn khi ứng dụng gửi nhiều requests nhỏ tới cùng service.

## 8. HTTP/3: QUIC và TLS được tích hợp, không đi qua TCP

HTTP/3 sử dụng QUIC trên UDP với TLS 1.3 tích hợp. Đối với một connection mới, QUIC thực hiện transport/cryptographic handshake theo cách khác TCP+TLS:

```text
HTTP/1.1 hoặc HTTP/2 (trường hợp HTTPS/TCP thông thường):
  DNS → TCP handshake → TLS handshake → HTTP request

HTTP/3:
  DNS/service discovery → QUIC + TLS handshake tích hợp → HTTP/3 request
```

Trong đường đi phổ biến, QUIC có thể hoàn tất handshake 1-RTT cho connection mới; resumption có thể hỗ trợ 0-RTT theo điều kiện. Các chi phí như DNS, certificate validation, path validation, congestion control và network vẫn tồn tại.

### Không chỉ handshake

HTTP/3 có thể giảm một số dạng **head-of-line blocking ở transport giữa streams** so với HTTP/2 chạy trên một TCP connection, vì mất gói của một QUIC stream không nhất thiết chặn dữ liệu trên stream khác theo cùng cách TCP byte stream. Nhưng:

- Server CPU/DB vẫn có giới hạn;
- Connection/stream flow control vẫn có;
- QUIC có congestion control và packet loss recovery;
- UDP có thể bị chặn hoặc giảm chất lượng ở một số mạng;
- Client có thể fallback sang HTTP/2;
- Truy cập lần đầu có thể cần discovery/Alt-Svc, không tự “mặc định HTTP/3 nhanh hơn” trong mọi trường hợp.

### Connection migration và reuse

QUIC dùng connection IDs; một số trường hợp có thể duy trì connection khi network path thay đổi, khác với TCP connection truyền thống gắn với địa chỉ/port. Tuy nhiên **không đảm bảo mọi lần đổi Wi-Fi↔mobile đều giữ được connection**: policy client/server, path validation, NAT/firewall, connection lifetime và session state vẫn quyết định.

## 9. Đường truyền “cold” và “warm” trên cùng một origin

Xét hai request nhỏ, cùng scheme/host/port và một HTTP client có pool:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant R as DNS Resolver
    participant S as HTTPS Server
    Note over C: Request đầu tiên (cold)
    C->>R: Resolve api.example.test
    R-->>C: A/AAAA
    C->>S: TCP SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    C->>S: TLS ClientHello ...
    S-->>C: TLS handshake response ...
    C->>S: GET /a
    S-->>C: HTTP 200 body hoàn chỉnh
    Note over C: Connection còn hợp lệ trong pool
    Note over C: Request thứ hai (warm)
    C->>S: GET /b (reuse connection)
    S-->>C: HTTP 200 body hoàn chỉnh
```

**Request warm không phải lúc nào cũng nhanh hơn**. Ví dụ nếu server đang quá tải, proxy queue tăng, body lớn hoặc request thứ hai cache miss, nó có thể chậm hơn request cold. So sánh performance phải tách **setup cost** khỏi **application/response cost**.

### Công thức hình dung

Giả sử các pha không overlap và RTT gần ổn định trong một ví dụ:

\[
T_{\mathrm{cold}} \approx T_{\mathrm{DNS}} + T_{\mathrm{TCP}} +
T_{\mathrm{TLS}} + T_{\mathrm{HTTP}}
\]

\[
T_{\mathrm{warm}} \approx T_{\mathrm{HTTP}} +
T_{\mathrm{pool\ wait}}
\]

Hiệu quả reuse *có thể* gần bằng chi phí DNS/connect/TLS đã tránh, **trừ** pool wait và các khác biệt workload/RTT. Đây là mô hình intuition, không phải số đo universal. Với HTTP/3, thay `T_TCP + T_TLS` bằng chi phí QUIC/TLS integrated.

### Một bảng thời gian minh họa

| Pha | Cold HTTPS/TCP (ví dụ) | Warm connection (ví dụ) |
|---|---:|---:|
| DNS lookup | 15 ms | 0 ms thêm cho exchange nếu tái sử dụng |
| TCP connect | 80 ms | 0 ms handshake mới |
| TLS negotiation | 80 ms | 0 ms handshake mới |
| HTTP request + server + response | 100 ms | 100 ms |
| **Tổng theo mô hình đơn giản** | **275 ms** | **100 ms** |

Những con số trên **không phải đo thực tế**. Cùng server, certificate, network và workload vẫn có thể khác vì cache, scheduling, congestion control và keep-alive timeout.

## 10. HTTP/1.1 persistent connections: giữ TCP/TLS để gửi request khác

Trong HTTP/1.1, persistent connection thường là hành vi mặc định khi hai bên cho phép. Một response hoàn chỉnh theo HTTP framing giúp client biết phần của request hiện tại đã kết thúc để cân nhắc reuse socket.

Ví dụ hai exchanges nối tiếp trên cùng TCP connection:

```http
GET /items/SKU-42 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 16

{"sku":"SKU-42"}
```

**Lưu ý về ví dụ wire:** một HTTP connection nối tiếp requests/responses không phải một message duy nhất như code block này; khoảng trắng trong Markdown chỉ để minh họa hai messages. `Content-Length` trong ví dụ phải khớp chính xác byte UTF-8 thực tế nếu dùng trên wire.

Request kế tiếp trên connection còn mở:

```http
GET /items/SKU-43 HTTP/1.1
Host: api.example.test
Accept: application/json
```

### Để reuse được, client phải biết response đã kết thúc

Với HTTP/1.1, độ dài body có thể được xác định theo `Content-Length`, `Transfer-Encoding: chunked` hoặc các quy tắc framing khác. Nếu client **không đọc hết response body** hoặc không đóng/release response stream đúng cách, library có thể không đưa connection trở lại pool.

Đây là một nguyên nhân phổ biến khiến pool trông “không reuse” dù ứng dụng đã dùng cùng HTTP client instance.

### `Connection: close`

`Connection: close` trên HTTP/1.1 có thể báo connection sẽ không được giữ lại để gửi các exchanges tiếp theo:

```http
GET /items/SKU-42 HTTP/1.1
Host: api.example.test
Connection: close
```

**Đừng thêm `Connection: close` vào mọi request trong production** chỉ vì nghĩ “mỗi request sạch hơn”. Nó phá cơ hội reuse và tăng DNS/connect/TLS setup khi request kế tiếp cần connection mới. Đồng thời **Connection header là hop-by-hop**, không được dùng như chỉ dẫn tùy tiện trong HTTP/2/HTTP/3.

### Không nhầm HTTP keep-alive với TCP keepalive

**HTTP persistent connection** nói về việc **tái sử dụng cùng connection cho nhiều HTTP exchanges**; **TCP keepalive** là cơ chế transport probes có thể giúp phát hiện peer/đường đi đã chết sau thời gian nhàn rỗi. Bật TCP keepalive **không tự tạo HTTP pool**, và tắt TCP keepalive **không nhất thiết tắt HTTP keep-alive**.

## 11. HTTP/2 multiplexing: reuse mạnh hơn nhưng vẫn có giới hạn

HTTP/2 tổ chức nhiều HTTP streams trên một connection:

```text
Một TCP/TLS connection HTTP/2
  ├─ Stream 1: GET /items/42
  ├─ Stream 3: GET /items/43
  ├─ Stream 5: GET /inventory
  └─ Stream 7: GET /price
```

Trong HTTP/1.1 phổ biến, nhiều requests cùng lúc thường cần nhiều connections hoặc phải chờ. Trong HTTP/2, các streams có thể **đang hoạt động đồng thời** trên cùng TLS connection. Lợi ích:

- Tránh mở riêng nhiều sockets/TLS sessions cho những requests có thể multiplex;
- Giảm chi phí handshakes mới khi dùng connection còn sống;
- Có cơ chế HPACK header compression, giúp giảm một phần bytes của headers;
- Có flow control và stream prioritization theo phiên bản/triển khai;
- Có thể đẩy traffic nhiều APIs nhỏ qua ít connections hơn.

### Multiplex không biến capacity thành vô hạn

HTTP/2 có giới hạn như `SETTINGS_MAX_CONCURRENT_STREAMS`, flow-control windows và memory/socket resources. Một TCP connection duy nhất có thể chịu **transport-level head-of-line effects khi mất gói**, làm nhiều streams bị ảnh hưởng.

Ngoài ra, **một connection reused nhưng đang hết stream slots** có thể khiến request phải **đợi connection/stream pool**. Khi đó thời gian pool wait có thể lớn hơn thời gian mở connection mới; chiến lược tạo thêm connections hay queue phụ thuộc HTTP client và policy.

### Connection coalescing qua nhiều origins

Một số HTTP/2 clients có thể tái sử dụng connection cho nhiều origins khi thỏa **các điều kiện giao thức/bảo mật** (certificate, origin authority, địa chỉ/IP và chính sách client, tùy trường hợp). Không được tự suy rằng:

> “Cùng IP thì chắc chắn dùng chung TLS connection.”

Hai domains cùng IP có thể có SNI, certificate, authority, security policy, routing hoặc tenant khác nhau. Coalescing sai còn có thể dẫn tới `421 Misdirected Request`. Cần để **HTTP client thực thi kiểm tra authority/certificate** thay vì tự ghép tùy ý.

## 12. HTTP/3: nhiều streams trên một QUIC connection

HTTP/3 cũng multiplex requests trên một connection, nhưng ở tầng QUIC. Tái sử dụng connection có thể tiết kiệm:

- QUIC/TLS handshake mới;
- Address/path discovery và xác lập connection state theo policy;
- Một số chi phí certificate/session setup;
- Setup overhead trên nhiều requests nhỏ tới cùng endpoint.

Nhưng khi dùng HTTP/3:

- Connection và stream limits vẫn tồn tại;
- Server có thể gửi `GOAWAY` để drain traffic theo HTTP/3 semantics;
- QUIC idle timeout có thể làm connection đóng dù ứng dụng mong muốn giữ;
- NAT/firewall có thể làm đường UDP bị gián đoạn;
- Một phần request có thể fallback sang HTTP/2/TCP;
- Client có thể phải tạo connection mới khi alt service thay đổi, lỗi phiên hoặc chuyển origin.

**Không dùng số lượng TCP connections để đo tổng HTTP/3 concurrency**: HTTP/3 không chạy trên TCP. Đo **QUIC connections, streams, reuse/handshake counts** bằng telemetry phù hợp.

## 13. Connection pool: nơi quyết định có thể reuse hay phải connect mới

Một HTTP client hiện đại thường quản lý **pool** các connections đã mở. Khi ứng dụng gọi `GET`, client có thể:

1. Tìm connection/stream phù hợp với origin và chính sách bảo mật;
2. Dùng connection sẵn nếu còn sống/có capacity;
3. Đợi slot nếu pool đạt limit;
4. Mở connection mới nếu policy cho phép;
5. Phát request rồi thu response;
6. Trả connection/stream về trạng thái có thể tái sử dụng, nếu body framing và transport còn hợp lệ.

### Pool không chỉ là một biến `maxConnections`

| Thuộc tính/policy | Tác động có thể có |
|---|---|
| Max connections per origin | Giới hạn số sockets/QUIC connections tới endpoint |
| Max total connections | Ngăn client mở quá nhiều connections trên nhiều origins |
| Idle connection timeout | Đóng connection không được dùng sau một khoảng |
| Max connection lifetime | Drain connection quá cũ dù vẫn hoạt động |
| Max concurrent HTTP/2/3 streams | Giới hạn requests đang dùng một connection |
| Pool acquisition timeout | Caller đợi lấy connection/stream slot bao lâu |
| Connection validation/health | Phát hiện connection bị đóng hoặc không còn phù hợp |
| DNS/route changes | Có cần tạo connection mới tới endpoint khác không |
| TLS/SNI/ALPN policy | Connection nào đủ điều kiện cho host/protocol nào |
| Max pending requests | Giới hạn hàng chờ khi chưa có connection/stream slot |

Không có một bộ tham số chung được hỗ trợ y hệt trên mọi HTTP library. Ví dụ **Java 17 `java.net.http.HttpClient`** tự quản lý connections, nhưng không có cùng public pool configuration API như Apache HttpClient, OkHttp, Netty hoặc một gateway. Không giả định các cờ/TTL của thư viện A áp dụng được cho B.

### Tái sử dụng cùng một client instance

Một ứng dụng Java tạo mới `HttpClient.newHttpClient()` **trong từng request nghiệp vụ** có thể giảm cơ hội connection reuse, vì mỗi instance thường sở hữu connection-management state riêng. Một client được tạo ở phạm vi ứng dụng (theo cấu hình/auth/tenant phù hợp) thường thuận lợi cho pooling.

**Không có nghĩa sử dụng global singleton cho mọi trường hợp bất kể security scope.** Client contexts khác nhau có thể cần cookie store, proxy, certificates, auth hoặc isolation khác nhau.

### Pool wait là latency thực

Giả sử request thứ năm tới client có pool đã hết stream slot:

```text
t=0ms    request bắt đầu
t=110ms  mới lấy được connection/stream slot
t=112ms  gửi HTTP request
t=140ms  nhận headers
t=160ms  nhận đủ body
```

Server có thể log handler duration **20 ms**, trong khi client total **160 ms**. Phần 110 ms đầu không phải DNS/TLS mà là **chờ pool**. Nếu chỉ xem curl TTFB hoặc server metrics, cần bổ sung client pool-acquisition timing để phân biệt.

## 14. HTTP keep-alive, TCP keepalive và HTTP/2 PING không phải một thứ

Các tên dễ gây nhầm:

| Cơ chế | Tầng | Dùng để làm gì? |
|---|---|---|
| **HTTP persistent connection / keep-alive** | HTTP connection lifecycle | Gửi nhiều requests trên cùng underlying transport connection |
| **`Connection: keep-alive`** | Header lịch sử/hop-by-hop của HTTP/1.x | Có thể liên quan connection persistence ở HTTP/1.0 hoặc parameters một số stack; không cần gửi bừa trên HTTP/1.1 |
| **TCP keepalive** | TCP/OS | Probes khi idle để giúp phát hiện connection/peer chết theo cấu hình |
| **HTTP/2 PING** | HTTP/2 frame | Kiểm tra liveness/RTT của HTTP/2 connection, theo policy |
| **QUIC PING / idle timeout** | QUIC | Tín hiệu/lifecycle ở QUIC, không giống TCP probes |
| **Application heartbeat** | HTTP body/SSE/app protocol | Thông báo liveness hoặc tiến triển của ứng dụng |

**Không dùng `Connection: keep-alive` hay `Connection: close` trong HTTP/2/HTTP/3 như tùy chọn tối ưu chung**: đây là các connection-specific header fields không hợp lệ trong các protocol ấy theo semantics tương ứng, trừ ngoại lệ đặc thù không liên quan ở đây.

### `curl --no-keepalive` không tương đương `Connection: close`

Tên option `--no-keepalive` của curl liên quan **TCP keepalive probes**. Nó **không phải công tắc chung để tắt reuse HTTP connections**. Nếu muốn quan sát behavior không reuse với HTTP/1.1, có thể dùng một HTTP/1.1 response/request chứa `Connection: close` trong môi trường thử nghiệm được phép, hoặc tạo một client/process mới; nhưng vẫn phải hiểu chính sách của từng công cụ.

### Idle timeout do server/proxy quyết định

Client có thể muốn giữ connection 120 giây, nhưng gateway đóng idle connections sau 30 giây. Lần request sau ở giây 60 sẽ cần mở connection mới. **Giá trị timeout nhỏ nhất có hiệu lực dọc đường** thường chi phối lúc connection bị đóng, nhưng đóng do load balancer, NAT, deploy, error hay policy còn có thể đến sớm hơn.

Không nên cấu hình ping mỗi vài mili giây chỉ để tránh timeout: probes có chi phí trên mạng/battery/server và có thể trái với proxy policy. Cần tính **reuse benefit**, resource cost và khả năng xử lý stale connections.

## 15. Vì sao connection warm đôi khi không còn reuse được?

Một client có thể đã dùng cùng hostname và cùng HTTP client object nhưng vẫn mở connection mới. Một số lý do:

- Server/proxy gửi `Connection: close` ở HTTP/1.1 hoặc đóng socket sau response.
- Connection vượt **idle timeout** hoặc max lifetime.
- Connection bị reset, NAT mapping hết hạn, mạng thay đổi hoặc server restart.
- HTTP/2/3 nhận `GOAWAY` hoặc session drain/connection close.
- Connection bị lỗi TLS/QUIC hoặc không còn phù hợp route/authority/security.
- Response trước chưa được đọc/đóng đầy đủ khiến socket không thể reuse.
- Pool đã hết stream/concurrency slot và client chọn mở connection khác.
- Origin thực tế khác scheme/host/port, hoặc proxy configuration khác.
- Client application tạo mới HTTP client/connection pool.
- DNS/service discovery thay đổi; implementation cần dial địa chỉ mới.
- Browser/OS chủ động đóng idle connection để tiết kiệm tài nguyên.
- Load balancer route thay đổi hoặc connection failover.

### Cách phân tích theo nguyên nhân

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| `num_connects=1` trên hầu hết transfers | Reuse thấp: process/client mới, server closes, idle lifetime, route/proxy |
| `num_connects=0` nhưng total chậm | Network/app/body/queue chậm; không phải do setup mới |
| DNS time thấp, TLS time cao | DNS cache hit nhưng phải tạo TLS connection mới |
| Pool wait cao, connect thấp | Connection/stream slot cạn, queue ở client |
| Rất nhiều `TIME_WAIT` TCP sockets | Có thể connections đóng/mở thường xuyên; cần xem hệ điều hành, RPS, ports và policy |
| Sau deploy phát sinh connect spikes | Pool bị drain/restart, cache ấm lại |
| 502/504 từ proxy khi load tăng | Kiểm tra upstream connect/response time, backlog và retry |
| HTTP/2 `421 Misdirected Request` | Có thể coalescing/authority mismatch; tuân xử lý client/protocol |

Không chẩn đoán chỉ từ một metric. **Connection churn** có thể vừa làm tăng handshake CPU, vừa tạo nhiều ephemeral ports/TIME_WAIT, vừa tăng tail latency. Tuy nhiên giảm churn bằng cách giữ kết nối vô hạn cũng tạo **idle FD/memory cost** và vấn đề stale connection.

## 16. CDN, reverse proxy và TLS termination: có nhiều connection khác nhau

Hành trình phổ biến:

```text
Browser                 CDN                  Gateway                  Origin
   │   TLS/HTTP/3       │    TLS/HTTP/2      │       HTTP/1.1/TLS     │
   │<==================>│<==================>│<======================>│
   │    connection A    │    connection B    │      connection C      │
```

Các kết nối A, B, C có thể có:

- Protocol/ALPN khác nhau;
- TLS certificate/handshake khác nhau;
- DNS lookup khác nhau;
- Idle timeout/pool policy khác nhau;
- Địa chỉ IP/path khác nhau;
- Các bước reuse xảy ra độc lập.

**Browser tái sử dụng kết nối tới CDN không bảo đảm CDN tái sử dụng được connection tới origin.** Một edge có thể giữ kết nối với origin khác thời gian browser giữ với edge.

### Kết quả cache làm mờ chi phí setup origin

Nếu CDN cache hit:

```text
Browser (cold HTTPS handshake) → CDN (cache hit) → HTTP 200
                                                Origin KHÔNG bị gọi
```

Client vẫn có thể trả chi phí DNS/TCP/TLS tới CDN, nhưng origin throughput không tăng. Nếu cache miss, CDN có thể phải DNS/connect/TLS tới origin hoặc sử dụng upstream connection pool đã mở.

Khi phân tích, cần cả **edge access logs** và **origin logs**, cùng cache hit/miss. Không tự cộng timings ở hai cấp vào client total nếu chúng chồng nhau.

### Reverse proxy reuse upstream

Một proxy cấu hình upstream keepalive/pooling hợp lý có thể giảm handshake tới application servers. Nhưng vẫn cần **connection limits, idle timeout, upstream health và DNS/endpoint updates**. Ví dụ NGINX `keepalive` cho upstream là cấu hình pool per worker/nhóm theo semantics module/version, không phải số đồng thời request được phép vào backend trong mọi tình huống.

Không “tăng keepalive lên vô hạn” vì có thể giữ rất nhiều connections nhàn rỗi trên origin, ảnh hưởng tài nguyên và khả năng drain khi deploy.

## 17. Redirect, HSTS, Alt-Svc và DNS service records có thể thay đổi setup path

Một request tới `http://example.test` có thể được redirect sang `https://example.test`. Nếu browser đã biết **HSTS** hợp lệ, nó có thể nâng cấp URL lên HTTPS theo policy mà không cần một HTTP redirect qua mạng. Hai đường đi có chi phí khác nhau.

Một redirect qua origin khác:

```text
http://example.test/entry   → 301 https://www.example.test/entry
https://www.example.test/entry → 302 https://assets.example.test/final
https://assets.example.test/final → 200
```

Có thể phát sinh:

- DNS lookup cho hostname khác (có thể cache);
- Connection/TLS mới nếu không có connection phù hợp;
- Cert/SNI/ALPN negotiations;
- Thêm network RTT cho mỗi redirect;
- Cache hoặc HTTP/2/3 coalescing nếu thực sự được client cho phép.

### Alt-Svc và HTTP/3 discovery

`Alt-Svc` có thể thông báo lựa chọn service/protocol thay thế theo contract/standard; HTTPS/SVCB DNS records cũng có thể cung cấp hints về service binding và ALPN. Client **có thể** dùng thông tin này trong những lần kết nối sau; không mặc định server quảng bá Alt-Svc là lần đầu browser đã chuyển sang HTTP/3.

Khi so `HTTP/2` với `HTTP/3`, ghi **protocol thực được thương lượng**, không chỉ ý định server muốn dùng.

### HSTS, coalescing và bảo mật

Không chuyển credential sang URL khác origin do redirect tùy tiện. Truyền cookie, Authorization, SNI/certificate authority và HTTP origin có semantics riêng. Đừng cố “gộp mọi host vào một connection” bằng cách bỏ kiểm tra hostname/certificate để tiết kiệm handshake.

## 18. Thời gian DNS/connect/TLS trong `curl --write-out`

`curl` cung cấp các mốc thời gian để **quan sát mỗi HTTP transfer**. Ví dụ cú pháp dành cho một HTTPS staging URL được phép thử; thay hostname bằng dịch vụ bạn quản lý hoặc được phép kiểm tra:

```bash
curl --silent --show-error \
  --connect-timeout 3 \
  --max-time 10 \
  --output /dev/null \
  --write-out 'http=%{http_code} exit=%{exitcode} version=%{http_version} new_conn=%{num_connects}\ndns=%{time_namelookup}s tcp_connect=%{time_connect}s tls_done=%{time_appconnect}s pretransfer=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\nremote_ip=%{remote_ip} bytes=%{size_download} redirects=%{num_redirects}\n' \
  'https://staging.example.test/health'
```

**`staging.example.test` chỉ là hostname minh họa**, không có lời hứa endpoint này tồn tại. Bảo đảm có quyền đo trước khi thay bằng URL thật. Không dùng `-k`/`--insecure` để bỏ certificate validation.

### Các mốc thời gian là cumulative milestones

| Biến | Ý nghĩa cần biết |
|---|---|
| `time_namelookup` | Tới lúc name resolving hoàn tất theo curl |
| `time_connect` | Tới lúc TCP (hoặc connection tới proxy) được thiết lập theo curl |
| `time_appconnect` | Tới lúc TLS/SSH handshake hoàn tất; với plain HTTP thường bằng 0 |
| `time_pretransfer` | Tới khi transfer sẵn sàng bắt đầu |
| `time_starttransfer` | Tới lúc byte đầu của response tới nơi theo curl |
| `time_total` | Tổng elapsed của transfer |
| `num_connects` | Số connections mới được tạo trong transfer; `0` thường cho thấy có reuse nếu request đã dùng connection cũ |
| `http_version` | Version HTTP curl dùng cho transfer |
| `remote_ip` | Remote IP của connection được dùng |
| `size_download` | Body bytes download theo thống kê curl |
| `num_redirects` | Số redirects curl **đã theo**, không phải mọi 3xx response thấy qua logs |
| `exitcode` | Exit code của curl, không phải HTTP status |
| `http_code` | HTTP response status cuối nếu nhận được |

**Không cộng `time_namelookup + time_connect + time_appconnect + time_total`.** Các mốc là tổng thời gian từ đầu transfer; chúng đã bao chứa các pha trước trong trường hợp kết nối điển hình.

Nếu các pha có tính tuần tự trên **cold HTTPS/TCP**:

\[
T_{\mathrm{DNS}} \approx \mathrm{time\_namelookup}
\]

\[
T_{\mathrm{TCP\ increment}} \approx
\mathrm{time\_connect}-\mathrm{time\_namelookup}
\]

\[
T_{\mathrm{TLS\ increment}} \approx
\mathrm{time\_appconnect}-\mathrm{time\_connect}
\]

Các hiệu số là **xấp xỉ dưới điều kiện đo phù hợp**, không áp bừa cho reuse/proxy/QUIC/overlapping connection attempts. Giá trị `time_appconnect` có thể 0 khi không TLS hoặc đã reuse, không phải “TLS miễn phí” ở mọi giao thức.

### Phân tích TTFB vs body transfer

\[
T_{\text{after-first-byte}}\approx
\mathrm{time\_total}-\mathrm{time\_starttransfer}.
\]

Số này có thể chứa thời gian tải body sau byte đầu, flow control và network/backpressure; nó không trực tiếp bằng “server serialization latency”.

**Lưu ý phiên bản curl:** Một số biến `--write-out` được thêm ở các phiên bản khác nhau; nếu bản curl đang dùng không hỗ trợ `%{http_version}`/`%{exitcode}`/`%{num_connects}`, xem `curl --version` và manpage đang chạy. Đừng âm thầm điền số 0 cho field không tồn tại.

## 19. Muốn thử connection reuse trong curl, phải giữ cùng một tiến trình

Chạy hai lệnh shell **curl riêng biệt** thường tạo **hai tiến trình** không chia sẻ pool connection của libcurl. Vì thế:

```bash
curl 'http://127.0.0.1:8095/inspect'
curl 'http://127.0.0.1:8095/inspect'
```

**Không phải thí nghiệm hợp lệ để chứng minh same-process HTTP connection reuse**, dù OS có DNS cache và TLS resumption cơ chế khác.

Thay vào đó, dùng **một curl invocation với hai URLs**:

```bash
curl --http1.1 --silent --show-error \
  --output /dev/null \
  --write-out 'new_conn=%{num_connects} dns=%{time_namelookup}s connect=%{time_connect}s total=%{time_total}s\n' \
  'http://127.0.0.1:8095/inspect' \
  --output /dev/null \
  'http://127.0.0.1:8095/inspect'
```

Nếu server dùng HTTP/1.1 persistent connections và curl giữ socket phù hợp, thường:

```text
Transfer đầu: new_conn=1
Transfer sau: new_conn=0  (đã reuse)
```

Đó là **kỳ vọng có điều kiện**, không phải output đã được chạy/đo trong bài. Client có thể phải mở connection mới nếu server đóng, proxy can thiệp hoặc transport lỗi. `num_connects` nói về connection creation theo curl, không phải số requests do server xử lý.

### So với yêu cầu buộc đóng kết nối HTTP/1.1

Trong môi trường localhost hoặc staging cho phép, thử:

```bash
curl --http1.1 --silent --show-error \
  --header 'Connection: close' \
  --output /dev/null \
  --write-out 'new_conn=%{num_connects} total=%{time_total}s\n' \
  'http://127.0.0.1:8095/inspect' \
  --output /dev/null \
  'http://127.0.0.1:8095/inspect'
```

Client/server có thể phải dùng connection mới cho request thứ hai. Tuy nhiên **localhost RTT rất thấp**, nên chênh lệch total có thể khó quan sát. Không tạo tải lớn trên public API để “chứng minh” handshake cost.

**Không áp `Connection: close` vào HTTP/2/HTTP/3**. Bài thử bắt buộc `--http1.1` để rõ semantics.

### Giữ kết quả từng transfer

`--write-out` được thực hiện cho từng transfer; nếu in lên stdout hãy ghi rõ thứ tự URLs. Trong hệ thống có nhiều transfer/redirect, nên gắn identifier riêng hoặc format structured output phù hợp để tránh nhầm số đo.

## 20. Một bảng chẩn đoán từ timing của curl

Các trường hợp giả định sau giúp xác định nên điều tra đâu tiếp theo.

| Quan sát | Không nên kết luận vội | Hướng kiểm tra |
|---|---|---|
| DNS 120ms, connect 140ms, TLS 170ms | “App server mất 170ms” | Resolver/cache, A/AAAA, remote IP, DNS network |
| DNS 2ms, connect 200ms, TLS 270ms | “DNS là nút thắt” | Network RTT, TCP retransmit, IPv6/address fallback |
| DNS 1ms, connect 10ms, TLS 300ms | “Server xử lý JSON chậm” | TLS handshake/certificate/proxy/CPU |
| `num_connects=0`, TTFB 2s | “Handshake gây chậm” | Backend queue, DB, cache miss, upstream/TTFB |
| TTFB 50ms, total 3s | “Server trả đầy đủ trong 50ms” | Body size, bandwidth, backpressure, parse |
| Kết nối mới tăng sau deploy | “User traffic tăng đột biến” | Drain/restart/proxy pool reset/DNS changes |
| HTTP/2 stream reset | “Gateway chắc trả 504” | Stream error vs HTTP response status |
| TLS verification error | “Thời gian DNS quá dài” | Certificate trust/hostname/SNI, không tắt verification |
| `exit=28, http=000` | “Nhận HTTP 504” | Curl timeout local; chưa có status thực |
| 304 cache validator hợp lệ | “Body JSON bị mất” | Không có body mới là semantics của 304 |

Một HTTP trace đa tầng thường hữu ích hơn một lần curl nếu latency bị chia giữa edge, proxy và origin.

## 21. Java 17 HttpServer localhost: quan sát cùng remote TCP port

Bài thử này giúp quan sát **reused HTTP/1.1 connection** mà không cần Internet. Server Java tiêu chuẩn trong module `jdk.httpserver` chỉ bind `127.0.0.1:8095` và trả JSON chứa **remote TCP port** mà server nhìn thấy ở mỗi request.

Nếu nhiều requests nối tiếp được nhận trên **cùng một TCP connection**, thông thường server thấy cùng remote socket endpoint (`remote IP + remote port`). Nếu tạo kết nối mới từ cùng client host, remote port thường khác. **Remote port không phải connection ID bất biến toàn cầu**: OS có thể tái sử dụng ephemeral port về sau; một kết quả trùng port giữa các tiến trình không tự chứng minh socket reused. Trong demo ngắn, nhìn port cùng với curl `num_connects` và client instance sẽ hữu ích.

### Code `ReuseServerDemo.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicLong;

public final class ReuseServerDemo {
    private static final AtomicLong REQUEST_COUNT =
        new AtomicLong();

    static void send(HttpExchange x,
                     int status,
                     String type,
                     String body) throws IOException {
        byte[] data = body.getBytes(StandardCharsets.UTF_8);

        x.getResponseHeaders().set("Content-Type", type);
        x.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );
        x.sendResponseHeaders(status, data.length);

        try (var output = x.getResponseBody()) {
            output.write(data);
        }
    }

    static void handle(HttpExchange x)
            throws IOException {
        if (!"GET".equals(x.getRequestMethod())) {
            send(x, 405, "text/plain", "GET required");
            return;
        }

        if (!"/inspect".equals(
                x.getRequestURI().getPath())) {
            send(x, 404, "text/plain", "Not found");
            return;
        }

        long delayMs = 0;
        String query = x.getRequestURI().getRawQuery();

        try {
            if (query != null && !query.isBlank()) {
                if (!query.startsWith("delayMs=")) {
                    send(x, 400, "text/plain",
                        "Only delayMs is supported");
                    return;
                }
                delayMs = Long.parseLong(
                    query.substring("delayMs=".length())
                );
            }
        } catch (NumberFormatException e) {
            send(x, 400, "text/plain",
                "Invalid delayMs");
            return;
        }

        if (delayMs < 0 || delayMs > 1000) {
            send(x, 400, "text/plain",
                "delayMs out of range");
            return;
        }

        try {
            Thread.sleep(delayMs);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            send(x, 503, "text/plain",
                "Interrupted");
            return;
        }

        long id = REQUEST_COUNT.incrementAndGet();
        int remotePort = x.getRemoteAddress().getPort();
        String protocol = x.getProtocol();

        System.out.println(
            "id=" + id
            + " client=" + x.getRemoteAddress()
            + " protocol=" + protocol
        );

        String json = "{\"requestId\":" + id
            + ",\"remotePort\":" + remotePort
            + ",\"protocol\":\"" + protocol + "\"}";

        send(x, 200, "application/json", json);
    }

    public static void main(String[] args)
            throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8095), 0
        );

        server.createContext("/inspect", x -> {
            try {
                handle(x);
            } catch (IOException e) {
                System.err.println(
                    "Response delivery error: "
                    + e.getClass().getSimpleName()
                );
            } finally {
                x.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(4)
        );
        server.start();

        System.out.println(
            "Listening at http://127.0.0.1:8095/inspect"
        );
        // Dừng Ctrl+C khi xong.
    }
}
```

Chạy bằng JDK 17+ ở terminal A:

```bash
java --add-modules jdk.httpserver ReuseServerDemo.java
```

Chạy hai GET trong **cùng một curl process** ở terminal B:

```bash
curl --http1.1 --silent --show-error \
  --write-out '\nnew_connections=%{num_connects} total=%{time_total}s\n' \
  'http://127.0.0.1:8095/inspect' \
  'http://127.0.0.1:8095/inspect'
```

Vì curl có thể giữ HTTP/1.1 connection qua hai URLs, **thường** bạn sẽ thấy `num_connects=1` cho transfer đầu và `num_connects=0` cho transfer sau; hai JSON có thể cùng `remotePort`. Nhưng đó là **kỳ vọng**, không phải kết quả đã chạy sẵn: server/pool/OS/timing có thể khiến connection được mở lại.

### Với response body chưa tiêu thụ

Một HTTP client library nếu bỏ dở response body hoặc để resource stream chưa đóng đúng cách có thể không trả socket về pool. Demo dùng `Content-Length` đúng bằng byte UTF-8 và đóng stream sau khi ghi, tạo điều kiện thuận lợi cho client đọc trọn response và tái sử dụng. **Server đóng response body stream không có nghĩa đóng underlying TCP connection ngay** khi HTTP/1.1 persistence vẫn hợp lệ.

### Giới hạn demo

- Đây là **plain HTTP**, không thực hiện TLS/DNS public. Nó chỉ minh họa **TCP HTTP/1.1 connection reuse**.
- `remotePort` là quan sát phía server; không biến nó thành security identity.
- Một tiến trình và loopback có RTT rất nhỏ; chênh latency giữa cold/warm có thể nằm dưới nhiễu đo.
- Server dùng thread pool fixed với queue không giới hạn theo quota; không chạy benchmark tải lớn trên mã demo.
- Không có auth, TLS, reverse proxy, DNS failover hoặc HTTP/2/3; không triển khai production từ code này.

## 22. Java 17 HttpClient: dùng cùng client và đọc trọn response

Ví dụ kế tiếp minh họa **cơ hội reuse** khi Java ứng dụng giữ cùng một `java.net.http.HttpClient` qua nhiều requests.

### Code `ReuseClientDemo.java`

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class ReuseClientDemo {
    private static final URI ENDPOINT =
        URI.create("http://127.0.0.1:8095/inspect");

    private static HttpClient createClient() {
        return HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    }

    private static void makeCall(
            HttpClient client,
            String label) throws Exception {

        HttpRequest request = HttpRequest.newBuilder()
            .uri(ENDPOINT)
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        long startedNanos = System.nanoTime();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        double elapsedMs =
            (System.nanoTime() - startedNanos) / 1_000_000.0;

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Unexpected status: "
                + response.statusCode()
            );
        }

        System.out.printf(
            Locale.ROOT,
            "%s HTTP/%s elapsed=%.3fms body=%s%n",
            label,
            response.version() == HttpClient.Version.HTTP_1_1
                ? "1.1" : "2",
            elapsedMs,
            response.body()
        );
    }

    public static void main(String[] args)
            throws Exception {
        System.out.println(
            "Phase A: ONE reused HttpClient for 6 requests"
        );
        HttpClient reused = createClient();

        for (int i = 1; i <= 6; i++) {
            makeCall(reused, "reused-" + i);
        }

        System.out.println(
            "Phase B: 3 separately created clients"
        );

        for (int i = 1; i <= 3; i++) {
            HttpClient separate = createClient();
            makeCall(separate, "separate-" + i);
        }
    }
}
```

Chạy khi `ReuseServerDemo` còn hoạt động:

```bash
java ReuseClientDemo.java
```

### Đọc kết quả

Quan sát các giá trị `remotePort` do server trả:

- Trong **Phase A**, các requests cùng client instance, nối tiếp và được đọc trọn body. Nếu transport cho phép reuse, `remotePort` có thể **giữ nguyên** qua nhiều calls.
- Trong **Phase B**, mỗi `HttpClient` là instance mới có connection-management state riêng, nên thường **không chia sẻ pool** như Phase A; `remotePort` có thể đổi.
- Phần `elapsedMs` gồm overhead từ lúc gọi `send` tới khi `BodyHandlers.ofString()` hoàn tất đọc response theo API; không phải đo riêng DNS/TCP.
- Nếu không thấy port giữ nguyên, **không vội gọi thư viện lỗi**: server connection policy, JDK behavior, scheduling, HTTP version và network ảnh hưởng.

**Lưu ý cho JDK 17:** `HttpClient` không có cùng lifecycle API `close()` như một số phiên bản JDK mới hơn. Tạo thật nhiều clients mỗi giây trong production có thể lãng phí connection/resources. Demo tạo **chỉ ba** instances riêng để quan sát; ứng dụng thật nên quản lý client lifetime hợp lý.

### TLS/H2 ở môi trường khác

Demo dùng HTTP/1.1 loopback để dễ đọc port. Trong HTTPS thật:

- `response.version()` có thể là HTTP/2 hoặc HTTP/1.1 do ALPN/negotiation;
- TLS handshake/verify cert cần quan sát bằng công cụ/telemetry thích hợp;
- HTTP/2 có thể gửi nhiều requests đồng thời qua một connection, nên **remotePort giống nhau** không phải bằng chứng các requests chạy tuần tự;
- Với HTTP/3, Java 17 `java.net.http.HttpClient` tiêu chuẩn **không nên được coi là client hỗ trợ HTTP/3**; dùng client/library thực sự hỗ trợ nếu muốn đo QUIC.

## 23. Java: cách vô tình làm mất cơ hội reuse

Một anti-pattern phổ biến:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

static String getOneItem(String sku) throws Exception {
    // Tránh tạo client mới cho MỖI lần gọi trong hot path.
    HttpClient client = HttpClient.newHttpClient();

    HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
            "https://api.example.test/items/" + sku
        ))
        .GET()
        .build();

    return client.send(
        request,
        HttpResponse.BodyHandlers.ofString()
    ).body();
}
```

Đoạn này tạo client mới mỗi lần gọi và không có timeout request; vừa giảm cơ hội tận dụng pool cũ, vừa khó quản lý tài nguyên. `sku` còn phải được **encode như một path segment** nếu lấy từ input; không ghép URL raw từ dữ liệu tùy ý trong code thật.

### Pattern thích hợp hơn

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

final class CatalogApi {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

    String getKnownItem(String fixedSku) throws Exception {
        // Demo chỉ dùng SKU hardcoded/đã validate.
        URI uri = URI.create(
            "https://api.example.test/items/" + fixedSku
        );

        HttpRequest request = HttpRequest.newBuilder()
            .uri(uri)
            .timeout(Duration.ofSeconds(3))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> result = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        if (result.statusCode() != 200) {
            throw new IllegalStateException(
                "HTTP " + result.statusCode()
            );
        }

        return result.body();
    }
}
```

Ứng dụng tạo `CatalogApi` một lần theo lifecycle phù hợp. Việc dùng `BodyHandlers.ofString()` giúp đọc hết body của response nhỏ theo API; với body lớn phải xét **size limit/streaming** để không đọc vô hạn vào RAM. Không đánh đổi an toàn dữ liệu hoặc auth isolation để reuse connection bằng mọi giá.

### Streaming body và release resources

Nếu ứng dụng dùng `BodyHandlers.ofInputStream()`, phải **đọc/đóng stream đúng cách** sau khi dùng. Nếu bỏ response giữa chừng, library có thể phải hủy/đóng stream hoặc cả connection tùy HTTP version và implementation. Không giả định một `InputStream` chưa đóng có thể reuse socket an toàn.

Một client pool tốt cần **response lifecycle kỷ luật**, không chỉ một global instance.

## 24. Browser Performance API: xem DNS, connect và TLS ở cùng origin

Browser có **Resource Timing API** để quan sát các mốc:

| Trường `PerformanceResourceTiming` | Diễn giải |
|---|---|
| `startTime` | Mốc bắt đầu resource fetch theo timeline của trang |
| `domainLookupStart/End` | Pha DNS được trình duyệt báo cáo |
| `connectStart/End` | Pha connection setup |
| `secureConnectionStart` | Mốc bắt đầu TLS handshake nếu có dữ liệu |
| `requestStart` | Mốc bắt đầu gửi request |
| `responseStart` | Mốc response đầu tiên |
| `responseEnd` | Mốc response cuối theo Resource Timing |
| `duration` | Khoảng giữa startTime và responseEnd theo API |
| `transferSize` | Kích thước transfer theo browser/caching/CORS policy |

**Không phải mọi trường luôn chứa số đo độc lập và đầy đủ.** Khi dùng existing connection, một số pha DNS/connect/TLS có thể được báo **0-duration** hoặc bằng nhau; HTTPS cross-origin còn có **Timing-Allow-Origin** và privacy restrictions. Browser có thể giảm độ phân giải thời gian để hạn chế fingerprinting.

### Code chạy trên một trang cùng origin

Mở một trang thuộc **origin bạn kiểm soát** có endpoint GET nhỏ. Đo hai lần nối tiếp:

```javascript
async function measureTwice(path = "/small.json") {
  const url = new URL(path, location.href);

  if (url.origin !== location.origin) {
    throw new Error("Only same-origin measurement in demo");
  }

  const samples = [];

  for (let i = 0; i < 2; i++) {
    const started = performance.now();

    const response = await fetch(url.href, {
      method: "GET",
      cache: "no-store"
    });

    if (!response.ok) {
      throw new Error("HTTP " + response.status);
    }

    const bodyBytes =
      (await response.arrayBuffer()).byteLength;
    const finished = performance.now();

    const resources = performance
      .getEntriesByName(url.href, "resource")
      .filter(entry => entry.startTime >= started - 2);

    const entry = resources.at(-1) ?? null;

    samples.push({
      attempt: i + 1,
      elapsedFullBodyMs:
        Number((finished - started).toFixed(2)),
      bodyBytes,
      dnsMs: entry
        ? Number(
            (entry.domainLookupEnd -
             entry.domainLookupStart).toFixed(2)
          )
        : null,
      connectMs: entry
        ? Number(
            (entry.connectEnd -
             entry.connectStart).toFixed(2)
          )
        : null,
      responseWaitMs: entry
        ? Number(
            (entry.responseStart -
             entry.requestStart).toFixed(2)
          )
        : null,
      protocol: entry?.nextHopProtocol ?? null,
      transferSize: entry?.transferSize ?? null
    });
  }

  console.table(samples);
  return samples;
}

// Thay /small.json bằng endpoint cùng origin được phép đo.
await measureTwice("/small.json");
```

### Phân tích đúng

- `elapsedFullBodyMs` bao gồm cả `fetch()` và `arrayBuffer()`; dùng để đo body hoàn chỉnh theo app.
- `dnsMs≈0` hoặc `connectMs≈0` ở request thứ hai **có thể** cho thấy pha setup được bỏ qua do reuse, nhưng không tự chứng minh có một socket TCP cụ thể; cache, browser policy và Resource Timing semantics còn tham gia.
- `protocol` từ `nextHopProtocol` có thể cho biết `h2`, `h3`, `http/1.1` tùy runtime và negotiation.
- `connectMs` không nhất thiết tách TLS chi phí riêng; muốn ước lượng TLS phải kiểm tra `secureConnectionStart` và `connectEnd` trong trường hợp có connection mới và dữ liệu timing được phép truy cập.
- Dùng `cache:"no-store"` để tránh browser HTTP cache tái sử dụng representation trong ví dụ; **không bảo đảm** CDN/proxy/service worker không ảnh hưởng network.
- `performance.getEntriesByName` có thể trả nhiều entries của cùng URL; code lọc theo mốc gần đây, nhưng ứng dụng thực nên có instrumentation/observer riêng khi rất nhiều requests trùng URL.
- Với cross-origin, nhiều timing fields có thể bị giới hạn hoặc bị ẩn nếu server không cấp `Timing-Allow-Origin` đúng; **không** dùng việc tắt TLS/CORS để “mở timing”.

### Browser có thể preconnect/prefetch trước khi bạn đo

Ngay cả request đầu trong mã JavaScript cũng có thể **warm connection** do trang, browser prediction hoặc tài nguyên khác đã dùng cùng origin. Muốn đo cold path thật, phải kiểm soát cache, connection lifecycle, profile, network và preconnect policies; JavaScript trong trang **không có API đáng tin để cưỡng ép browser đóng mọi existing connections**.

## 25. Kiểm tra tốc độ cần phân biệt cold/warm, không gộp mù vào p95

Nếu 95% requests dùng kết nối warm và 5% phải mở connection cold, distribution của client latency có thể có **hai cụm**.

Ví dụ dữ liệu giả định:

```text
Warm requests:
  count=9500
  p50=30ms
  p95=55ms

Cold requests:
  count=500
  p50=180ms
  p95=350ms
```

Mọi requests gộp lại có percentile phụ thuộc phân phối và trọng số của từng nhóm. Không lấy mean của p95 warm và p95 cold để gọi là p95 tổng.

### Điều nên phân nhóm

- `connection_reused = true/false` (nếu client instrumentation có thể xác nhận);
- `protocol = http/1.1 / h2 / h3`;
- `remote region/IP/edge`, route, proxy;
- `DNS cache hit/miss` nếu có telemetry thật;
- `TLS full/resumed/0-RTT` khi TLS stack xuất được thông tin;
- Response size, cache hit/miss, compression;
- Success/error/timeout;
- Cold start của backend tách khỏi connection cold;
- Connection churn sau deploy hoặc idle period.

### Percentile và error rate

Nếu request cold thường timeout sau 300ms và bị loại khỏi histogram chỉ tính successful responses, “p95 latency” có thể trông tốt giả. Luôn đi kèm **failed attempts, local timeouts, certificate failures, DNS errors và HTTP status**.

**Không lấy latency từ một request localhost làm SLO Internet.** RTT giữa người dùng và edge, TLS termination, Wi-Fi/mobile và DNS network góp phần lớn mà localhost không có.

## 26. Thực nghiệm A/B: thay một biến và giữ response tương đương

Một thí nghiệm kết nối nên so sánh hai cấu hình trên cùng endpoint được phép:

**A — Reuse:** một HTTP client/pool, cùng origin, body được đọc hết, requests nối tiếp hoặc concurrency được kiểm soát.

**B — Không reuse:** ép tạo connection mới bằng một cơ chế phù hợp giao thức/chương trình thử, nhưng **không tắt xác thực TLS** hoặc đổi payload/server. Với HTTP/1.1 thử `Connection: close` trong localhost hoặc new client instances ít lần; với HTTP/2/3 việc buộc không reuse có semantics khác.

Ghi rõ:

- URL, DNS answer/remote IP, protocol thực;
- Certificate/TLS version, full vs resumed khi có telemetry;
- Connection reuse/new-connection count;
- TTFB và total/full-body latency;
- Response status, body length, cache state;
- Offered load, completed RPS, in-flight và errors;
- Number of samples, warm-up và thời gian giữa requests;
- CPU/memory/FD/ephemeral-port usage nếu so connection churn.

### Ví dụ chi phí setup trên N requests

Giả sử trên một đường TCP+TLS, mỗi cold connection mới có setup cost xấp xỉ 150ms, và mỗi HTTP request sau đó tốn 50ms.

**N=10 requests gửi nối tiếp, giữ một connection:**

\[
T_{\mathrm{reuse}} \approx 150 + 10\times50
=650\ \text{ms}.
\]

**N=10 requests gửi nối tiếp, mỗi request tạo connection mới:**

\[
T_{\mathrm{new}} \approx 10\times(150+50)
=2000\ \text{ms}.
\]

Mức chênh 1.350ms này là **bài toán giả định**. Ngoài đời có TLS resumption, DNS caches, RTT variable, HTTP/2 multiplex, queueing, HTTP client scheduling, congestion control, proxy và server compute. Với requests **song song**, không thể đơn giản lấy tổng nối tiếp 2.000ms làm latency user.

### Cân bằng lợi ích và tài nguyên

Một connection idle vẫn dùng memory, socket descriptors, TLS/QUIC state và proxy/LB entries. Tái sử dụng mang lợi ích khi requests kế tiếp tới **trước khi connection bị đóng và còn đủ capacity**; giữ hàng chục nghìn idle sockets suốt giờ mà không có traffic có thể không tối ưu.

## 27. Chẩn đoán theo lớp: DNS, TCP, TLS hay HTTP response?

Một quy trình điều tra khi client p95 tăng:

1. **Xác định client nhìn thấy gì:** local timeout, `502/503/504`, reset, cert failure hay HTTP `200` với body chậm?
2. **Tách cold/warm:** requests chậm có `new connection` không? Có đổi remote IP, HTTP version hoặc proxy?
3. **Kiểm tra DNS:** lookup time, cache miss, resolver, A/AAAA, TTL/failover và network.
4. **Kiểm tra TCP/QUIC connect:** RTT, loss, retransmission, IPv4/IPv6 fallback, NAT/LB.
5. **Kiểm tra TLS:** full/resumed, certificate verify/SNI/ALPN, handshake CPU và errors.
6. **Kiểm tra pool wait:** max connections/streams, pending requests, exhausted slots, response streams chưa đóng.
7. **Kiểm tra gateway/origin:** queue, cache, DB, thread pool, upstream connections.
8. **Kiểm tra response body:** Content-Length/chunked/framing, compression, download speed và parser.
9. **Tách retries/redirects:** một thao tác người dùng có thể phát nhiều HTTP exchanges.
10. **Đo sau thay đổi:** không điều chỉnh pool size/TTL/idle timeout chỉ bằng linh cảm.

### Một ví dụ giả định

```text
Trước deploy:
  new_connections/s = 80
  total_requests/s   = 3000
  p95_client          = 120ms

Sau deploy:
  new_connections/s = 2400
  total_requests/s   = 3000
  p95_client          = 410ms
  backend_handler_p95 = 45ms (không đổi)
```

Giả thuyết hợp lý: **connection churn** tăng vì client/pool/server/proxy lifecycle thay đổi; phần độ trễ mới chủ yếu nằm trước handler. Cần kiểm tra keep-alive, response completion, TLS handshake count, config drain, pool reuse và rollout. Không kết luận chắc nguyên nhân chỉ từ ba dòng metric.

### Ví dụ khác

```text
num_connects = 0 (reuse)
dns/connect/tls gần 0 cho transfer
TTFB         = 900ms
body read    = 20ms
```

Ở đây **setup kết nối không phải ứng viên chính**. Hãy nhìn gateway queue, DB pool, worker, lock hoặc upstream; không tốn công chỉnh TLS ciphers trước.

## 28. Bảo mật: không đổi xác thực lấy vài mili giây

Tối ưu DNS/connect/TLS cần tôn trọng **security boundary**:

- **TLS certificate validation:** phải kiểm tra chain/trust, hostname và policy. Không dùng `curl -k` hoặc disable certificate verification trong production để làm handshake “nhanh”.
- **SNI và ALPN:** SNI giúp server chọn certificate/endpoint theo hostname trong TLS handshake; ALPN giúp thương lượng giao thức ứng dụng như `h2` hoặc `http/1.1`. Tái sử dụng connection không được phá kiểm tra authority.
- **HTTP/2 connection coalescing:** chỉ khi client cho phép và thỏa đầy đủ điều kiện về security/origin/certificate/route. `421 Misdirected Request` có thể xuất hiện nếu server không thể phục vụ authority trên connection đó.
- **TLS session tickets/resumption:** giảm chi phí handshake, nhưng cần xét lifetime, key rotation, privacy/linkability và chính sách bảo mật.
- **DNS rebinding/SSRF:** backend không được kết nối tới IP nội bộ tùy ý chỉ vì user cung cấp hostname. Kiểm tra allowlist/redirect chain và chặn destinations không được phép; DNS answer có thể thay đổi giữa các lần lookup.
- **Proxy boundaries:** không gửi bearer token/cookie sang origin hoặc proxy không được tin cậy do redirect/Alt-Svc tưởng chừng “tối ưu”.
- **Isolation giữa tenants:** một connection pool chung phải tránh làm lẫn cookie/auth context, client certificates hoặc truy cập dữ liệu không có quyền.

### TLS 1.3 0-RTT và HTTP `425 Too Early`

0-RTT early data có thể làm request được gửi sớm trong một connection resumed ở môi trường hỗ trợ. Nhưng dữ liệu early data có thể chịu **replay risk**. Điều này đặc biệt nguy hiểm với request gây side effect.

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"orderId":"O-42","amountMinor":1999}
```

Không tự kích hoạt 0-RTT cho `POST /payments` để tiết kiệm một RTT khi chưa có **replay protection, idempotency và contract rõ ràng**. `425 Too Early` (RFC 8470) là một HTTP status liên quan việc server không muốn xử lý request có thể bị replay trong early data. Nó **không phải mã chung cho mọi TLS handshake chậm**.

### Các tối ưu an toàn hơn

Trước khi thử 0-RTT hoặc bỏ các kiểm tra bảo mật, ưu tiên:

1. **Reuse HTTPS connections** đang hợp lệ;
2. **Giảm số HTTP round-trips/redirects** không cần thiết;
3. **Dùng HTTP/2/3** khi tương thích và có đo lường;
4. **Cache nội dung đúng HTTP semantics**, không cache dữ liệu nhạy cảm sai scope;
5. **Bật session resumption có policy** của TLS stack mà không tắt certificate checks;
6. **Giảm body/serialization overhead** và quản lý connection pool hợp lý.

Lợi ích 20–100 ms không đáng đổi thành rủi ro lộ thông tin hoặc xử lý trùng giao dịch.

## 29. Phân biệt lỗi trước HTTP và HTTP status thực sự

Một request có thể thất bại **trước khi gửi hoặc nhận bất kỳ HTTP message nào**:

| Hiện tượng | Có HTTP status chắc chắn không? | Gợi ý phân loại |
|---|---|---|
| DNS `NXDOMAIN`/resolver timeout | Không | DNS resolution failure |
| TCP SYN timeout / connection refused | Không | Connect/transport failure |
| TLS certificate hostname mismatch | Không | TLS verification failure |
| TLS negotiation/ALPN failure | Không | TLS/protocol setup failure |
| QUIC connection timeout | Không | QUIC transport failure |
| Pool acquisition timeout | Không nhất thiết | Client pool wait failure |
| HTTP `421 Misdirected Request` | **Có**, nếu response tới client | Authority/coalescing/routing issue |
| HTTP `425 Too Early` | **Có** | Early data replay safety response |
| HTTP `429 Too Many Requests` | **Có** | Caller/route rate-limit |
| HTTP `502 Bad Gateway` | **Có** | Gateway nhận upstream response lỗi/không hợp lệ theo semantics |
| HTTP `503 Service Unavailable` | **Có** | Service tạm không sẵn sàng |
| HTTP `504 Gateway Timeout` | **Có** | Gateway chờ upstream đúng hạn thất bại |
| Client `curl exit 28` | Không tự có | Local curl timeout |
| `200 OK` rồi body bị cắt | Đã có status, chưa hoàn tất body | Incomplete response / stream reset |

**Không log `http_status=504` chỉ vì Java `HttpConnectTimeoutException` hoặc `curl exit=28`**. Nếu gateway thật sự phát response `504`, client có thể thấy 504; còn local exception chưa có response status nào.

### Connection reset giữa body không phải “response thành công”

Giả sử client nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 1024

{"items":[
```

rồi network reset sau 100 bytes. Status 200 có thể đã tới, nhưng body thiếu và JSON chưa hoàn chỉnh. Tái sử dụng connection lỗi có thể không còn hợp lệ. Client phải kiểm tra **framing, body completion và parser**, không đếm response này là successful operation chỉ vì status 200.

### Retry an toàn

- Với `GET`/`HEAD`, retry có giới hạn theo overall deadline có thể thích hợp khi lỗi connection xảy ra, nhưng vẫn cần backoff/jitter và tránh retry storm.
- Với `POST` có side effects, connect failure/timeout không luôn đủ để biết request đã tới server hay chưa. Cần idempotency key được server hỗ trợ và operation-status reconciliation.
- Nếu HTTP client tự retry một request trên stale pooled connection, cần biết thư viện có tự replay request body hay không và liệu điều đó hợp lệ theo API contract.
- Không mở 10 connections mới để “thử lại nhanh hơn” khi server đang quá tải.

## 30. Metrics và tracing để chứng minh hiệu quả reuse

Một hệ thống có observability tốt cần tách metrics theo **pha và vùng trách nhiệm**.

| Metric/field | Câu hỏi |
|---|---|
| `dns_lookup_duration_seconds` | Lookup/cache misses đang tốn bao lâu? |
| `connection_establishment_duration_seconds` | TCP/QUIC setup có chậm không? |
| `tls_handshake_duration_seconds` | TLS full/resumed chênh ra sao? |
| `new_connections_total` | Mỗi giây mở bao nhiêu connection? |
| `connection_reused_requests_total` | Bao nhiêu requests dùng connections đã mở? |
| `connection_pool_wait_duration_seconds` | Caller đang chờ slot bao lâu? |
| `connection_pool_active/idle` | Pool đã đầy hay giữ quá nhiều idle sockets? |
| `http2_active_streams` / `quic_active_streams` | Concurrency trên multiplexed connections |
| `tls_handshake_failures_total` | Cert/protocol errors có tăng không? |
| `dns_resolution_failures_total` | DNS có thành điểm lỗi không? |
| `client_request_duration_seconds` | Full client HTTP exchange latency |
| `server_handler_duration_seconds` | App handler latency khác setup/client pool wait |
| `response_body_bytes` | Body size có thay đổi không? |
| `http_response_status_counts` | 2xx/3xx/4xx/5xx và 421/425/502/504 |
| `transport_error_counts` | Timeout, reset, early close, incomplete body |
| `redirect_count` | Một thao tác đang có bao nhiêu HTTP exchanges? |
| `cache_hit_rate` | Tách edge/origin requests để phân tích |

**Tên metrics trong bảng là ví dụ**, không phải các metric names mặc định bắt buộc của OpenTelemetry hay Java HttpClient. Dùng conventions của hệ thống, với units rõ ràng và labels có cardinality hợp lý.

### Một record trace minh họa

```text
trace_id=tr-875
operation_id=read-catalog-42
http.method=GET
http.route=/catalog/items/{id}
http.version=h2
peer.region=ap-southeast
connection.reused=true
dns.elapsed_ms=0
connect.elapsed_ms=0
tls.elapsed_ms=0
pool.wait_ms=3
http.ttfb_ms=37
http.body_read_ms=12
client.full_body_ms=52
status=200
response.complete=true
```

Đây là **schema tự định nghĩa** để học. Các giá trị `0` nghĩa “không đo pha setup mới cho exchange này” trong mô hình, không phải định luật rằng mọi reused connection phải báo đúng 0 ở mọi runtime.

### Nhóm metrics để tránh kết luận sai

Nên so sánh **cold vs warm** trong cùng route/payload/region/protocol/status. Nếu request cold thường là người dùng mở ứng dụng mới và request warm thường là polling status nhỏ, chênh latency còn do **khác endpoint và body**, không riêng connection reuse.

Một metric `remote_ip` có thể hữu ích trong tracing/log có bảo vệ, nhưng đưa từng địa chỉ IP thô thành **label histogram** có thể tạo cardinality lớn. Dùng route templates, protocol, service/region và nhóm hợp lý.

### Handshake CPU của server cũng đáng đo

Nếu một backend nhận 10.000 connections mới/s, chi phí TLS handshake/key exchange, cert và connection state có thể trở thành bottleneck trước khi application business logic bão hòa. Connection reuse có thể giảm cả **client latency** lẫn **server CPU**; nhưng khi giữ pool quá lớn, memory/FD/idle resources lại tăng. Cần nhìn cả hai mặt.

## 31. Checklist tối ưu DNS, connection và TLS theo thứ tự ưu tiên

- [ ] Đã xác định **cold path hay warm path** cho request chậm?
- [ ] Đã đo **client full-body latency**, không chỉ TTFB/server handler?
- [ ] DNS lookup đang cần query mạng hay đáp từ cache? Có A/AAAA/IPv6 fallback?
- [ ] Kết nối HTTP đang tái sử dụng? Có `num_connects`/client pool telemetry?
- [ ] Các responses có được **đọc đủ/đóng stream** để trả connection về pool?
- [ ] Có tạo **HTTP client mới cho mỗi business request** không?
- [ ] HTTP/1.1 persistent connections có bị `Connection: close` hoặc proxy policy phá không?
- [ ] Với HTTP/2/3, có giới hạn **concurrent streams** và pool acquisition wait?
- [ ] Idle timeout/max lifetime của client, proxy, LB, backend có tương thích không?
- [ ] Có connection churn sau rolling deploy, DNS change hoặc TLS ticket rotation không?
- [ ] TLS version, certificate validation, SNI và ALPN có chính xác không?
- [ ] Session resumption có hoạt động theo TLS policy? Có đo thực, không chỉ dự đoán?
- [ ] Đã phân biệt **TCP keepalive** với **HTTP connection reuse**?
- [ ] Redirects có làm thêm lookup/connect/TLS tới origins khác?
- [ ] CDN cache hit/origin miss và TLS termination ở các hops được đo riêng?
- [ ] HTTP/3 thực sự được negotiated, hay client fallback HTTP/2?
- [ ] Retry có backoff, overall deadline và idempotency khi side effects?
- [ ] Có kiểm tra `421`/`425`/`502`/`504` và errors trước HTTP response?
- [ ] Khi tuning pool, đã đo **CPU, FD, memory, TLS handshakes/s và error rate**?
- [ ] Load test có được phép, có giới hạn concurrency/rate và không tắt TLS verification?
- [ ] So sánh cùng **payload, cache policy, region, protocol, samples và thời gian**?
- [ ] Không đưa IP/token/cookie/request ID thô thành high-cardinality metric labels?

### Quy trình điều chỉnh theo bằng chứng

1. Đo **baseline** cold/warm với sample count và các pha.
2. Xác định chi phí lớn nhất: DNS, connect, TLS, pool wait, TTFB, body hay parse.
3. Thay **một điều kiện** (client lifecycle, connection pool, idle timeout, redirect, compression...) trong staging được phép.
4. Đo lại **latency + successful throughput + error rate + resource use**.
5. Nếu kết quả chỉ cải thiện trên localhost hoặc tạo thêm resource leak/error, **không kết luận thành công production**.
6. Giữ khả năng rollback và kiểm tra sau deploy để phát hiện connection churn.

## 32. Những hiểu lầm phổ biến

| Nhận định sai | Vì sao sai | Cách hiểu đúng |
|---|---|---|
| “Mỗi HTTP request luôn làm DNS mới” | Có DNS cache và connection reuse | Chỉ phát sinh lookup tùy client/cache/route |
| “DNS TTL hết thì socket phải đóng” | DNS cache và TCP lifecycle độc lập | Socket có timeout/policy riêng |
| “Same hostname là same TCP connection” | Pool/capacity/idle/route ảnh hưởng | Đo connection reuse thật |
| “Same IP có thể tự gộp mọi origins” | TLS authority/certificate/origin/security | Coalescing có điều kiện nghiêm ngặt |
| “TLS handshake luôn 2 RTT” | TLS 1.2/1.3/resumption/QUIC khác nhau | Nêu version và mode |
| “Session resumption = reuse TCP socket” | Resumption vẫn có connection mới | Phân biệt resumed vs persistent |
| “HTTPS luôn trả chi phí TLS cho mọi GET” | Reused TLS connection không handshake lại từng request | Pooling rất quan trọng |
| “HTTP/3 chỉ là HTTP/2 trên TCP mới” | HTTP/3 chạy QUIC/UDP, TLS tích hợp | Đo QUIC handshake/streams |
| “HTTP/2 có 1 connection nên chỉ 1 request” | Có multiplexed streams | Giới hạn concurrency theo streams/policy |
| “HTTP/3 luôn nhanh hơn HTTP/2” | Route/UDP/fallback/server workload khác nhau | Benchmark theo môi trường |
| “TCP keepalive tắt là HTTP reuse tắt” | Hai cơ chế khác tầng | Kiểm tra đúng option |
| “`curl --no-keepalive` ép tạo TCP socket mới” | Tùy chọn TCP keepalive probes | Thử reuse trong cùng process và policy HTTP |
| “Hai lệnh curl shell phải share connection” | Hai tiến trình có pools riêng | Một curl invocation với nhiều URLs |
| “`num_connects=0` chứng minh DNS/TLS không có chi phí từ trước” | Reuse chỉ nói không tạo mới trong transfer | Chi phí setup đã xảy ra ở transfer trước |
| “TTFB thấp nghĩa tải file xong” | Body còn phải tải/parse | Đo full response |
| “`time_connect` cộng với `time_total`” | Curl timing milestones cumulative | Lấy hiệu số phù hợp |
| “DNS 0ms localhost là DNS Internet nhanh” | IP direct/hosts không đại diện | Đo DNS trên endpoint được phép |
| “Response body không đọc vẫn reuse chắc chắn” | Connection có thể bị giữ/bỏ | Đọc đủ và close streams đúng |
| “Tăng pool vô hạn là tối ưu” | Idle FD/memory, backend overload | Tune pool cùng concurrency và resource caps |
| “`200` rồi reset body vẫn thành công” | Message chưa hoàn chỉnh | Kiểm tra framing/body |
| “TLS cert lỗi nên dùng `-k` cho nhanh” | Bỏ bảo mật, sai mô hình | Giữ certificate verification |
| “0-RTT cho payment POST luôn an toàn” | Early data replay risk | Idempotency/replay protection và policy |
| “HTTP 504 xuất hiện từ mọi connect timeout” | 504 chỉ khi gateway trả response ấy | Tách local exception vs HTTP status |
| “Server handler nhanh nên DNS/TLS không có vấn đề” | Handler span không chứa client setup | Đo end-to-end và từng pha |

## 33. Bài tập tự kiểm tra

**Câu 1.** Request đầu mất 250ms, request sau 80ms trên cùng API. Có chắc 170ms chênh lệch do DNS/TCP/TLS không?

**Đáp án:** Không. Chênh lệch có thể do DNS/connect/TLS setup, nhưng cũng có cache, backend load, body size, scheduling và pool wait. Cần timing theo pha.

**Câu 2.** `https://api.example.test/items/42` cần dùng phần nào của URL cho DNS?

**Đáp án:** Hostname `api.example.test` (và thông tin service liên quan khi hỗ trợ). Path `/items/42` không phải DNS query.

**Câu 3.** DNS record TTL 60s có buộc TCP connection đóng ở giây thứ 60 không?

**Đáp án:** Không. TTL quản lý lifetime của cached DNS answer; connection có lifecycle/timeout riêng.

**Câu 4.** TCP three-way handshake trong điều kiện phổ biến tốn xấp xỉ mấy RTT trước khi kết nối được thiết lập?

**Đáp án:** Khoảng **một RTT**, nhưng packet loss, proxy, Fast Open và scheduling có thể làm timing khác.

**Câu 5.** TLS 1.3 full handshake trên TCP thường cần thêm bao nhiêu RTT của TLS sau TCP?

**Đáp án:** Thường khoảng **một RTT TLS** theo mô hình phổ biến, chưa tính DNS/TCP/application/network effects.

**Câu 6.** TLS session resumption có nghĩa request dùng lại đúng TCP socket đã mở trước đó không?

**Đáp án:** Không. Session resumption có thể giảm chi phí TLS của **connection mới**; socket reuse là cơ chế khác.

**Câu 7.** HTTP/3 có cần TCP SYN/SYN-ACK/ACK trước khi thiết lập QUIC không?

**Đáp án:** Không. HTTP/3 dùng QUIC trên UDP và TLS 1.3 tích hợp.

**Câu 8.** Tại sao không lấy `time_namelookup` khi gọi `127.0.0.1` để đánh giá DNS public?

**Đáp án:** IP trực tiếp không yêu cầu tên host được resolve theo cách DNS public; localhost/hosts cũng không đại diện.

**Câu 9.** HTTP/1.1 `Connection: close` có thể ảnh hưởng reuse thế nào?

**Đáp án:** Nó báo connection không được giữ cho requests tiếp theo theo semantics HTTP/1.1, khiến request mới có thể cần setup connection khác.

**Câu 10.** TCP keepalive có phải cơ chế tự động multiplex HTTP/2 requests không?

**Đáp án:** Không. TCP keepalive là probes của transport; HTTP/2 multiplex streams là cơ chế tầng HTTP.

**Câu 11.** HTTP/2 có thể có 20 streams đang hoạt động trên một TLS connection không?

**Đáp án:** Có nếu giới hạn protocol/client/server cho phép. Connection count không bằng stream count.

**Câu 12.** Hai origins có cùng IP có tự được dùng chung một HTTP/2 TLS connection không?

**Đáp án:** Không. Coalescing còn phụ thuộc authority, certificate, DNS/routing và chính sách client/server.

**Câu 13.** HTTP `421 Misdirected Request` có thể gợi ý điều gì khi connection coalescing?

**Đáp án:** Server không thể phục vụ authority trên connection đã dùng; cần tuân protocol và client routing logic.

**Câu 14.** Mở hai tiến trình curl riêng có thể dùng chung pool socket của curl mặc định không?

**Đáp án:** Thông thường không. Mỗi process có state riêng; muốn quan sát reuse trong curl, gửi hai URLs trong một invocation.

**Câu 15.** Curl `num_connects=0` trên transfer thứ hai thường có ý nghĩa gì?

**Đáp án:** Curl không phải tạo connection mới trong transfer đó, thường là connection reuse; vẫn cần xem context và transport policy.

**Câu 16.** `time_connect=0.100s`, `time_namelookup=0.030s` trong một cold TCP path tuần tự. Chi phí connect tăng thêm ước tính?

**Đáp án:** `0,100 - 0,030 = 0,070s = 70ms` theo mô hình đo hợp lệ.

**Câu 17.** `time_appconnect=0.180s` và `time_connect=0.100s` trong HTTPS/TCP full handshake. Chi phí TLS thêm ước tính?

**Đáp án:** Khoảng `80ms` theo hiệu số hai cumulative milestones trong trường hợp phù hợp.

**Câu 18.** `time_starttransfer=0.060s`, `time_total=2.000s`. Body/after-first-byte chiếm xấp xỉ bao lâu?

**Đáp án:** `1,940s`, chưa phân biệt server streaming, network flow control và các chi phí khác.

**Câu 19.** Dùng `--no-keepalive` ở curl có chắc tắt HTTP persistent connections không?

**Đáp án:** Không. Option này liên quan TCP keepalive probes, khác HTTP reuse.

**Câu 20.** Vì sao `BodyHandlers.ofInputStream()` cần đọc/đóng response stream?

**Đáp án:** Stream chưa được giải phóng có thể giữ connection/stream slot hoặc khiến library không reuse được tài nguyên đúng cách.

**Câu 21.** Một Java app tạo mới `HttpClient` cho mỗi request. Rủi ro hiệu năng?

**Đáp án:** Giảm cơ hội dùng pool/connection cũ, tăng connection churn và resource overhead; nên quản lý client lifecycle phù hợp.

**Câu 22.** Browser Resource Timing ghi `connectStart===connectEnd` cho một request. Có chắc mạng không có setup nào từ trước?

**Đáp án:** Không. Có thể request dùng existing connection hoặc timing không phơi bày pha đó; không có nghĩa connection từng được tạo miễn phí.

**Câu 23.** HTTP/3 QUIC connection có thể luôn sống qua mọi lần đổi mạng không?

**Đáp án:** Không. Connection migration có điều kiện, tùy path validation, NAT/firewall, client/server policy và state.

**Câu 24.** Một origin backend chỉ nhận 1.000 RPS trong khi CDN nhận 5.000 RPS. Điều này chứng minh backend có capacity 5.000 RPS không?

**Đáp án:** Không. CDN có thể cache hit và không gọi origin. Phải đo origin/edge riêng.

**Câu 25.** Tại sao không bật TLS 1.3 0-RTT không kiểm soát cho `POST /payments`?

**Đáp án:** Early data có replay risk, có thể gây side effects lặp. Cần replay/idempotency policy và contract chặt.

**Câu 26.** TLS certificate verification failure có phải response HTTP `502` không?

**Đáp án:** Không tự động. Nó có thể xảy ra trước HTTP response; `502` chỉ nếu gateway thực sự tạo/trả response ấy.

**Câu 27.** Pool có 10 idle connections nhưng client vẫn mất 500ms lấy slot cho origin khác. Điều gì cần xem?

**Đáp án:** Pool partition theo origin/proxy/TLS policy, stream availability, max per-origin, capacity và route; idle connections không chắc phù hợp với request mới.

**Câu 28.** Mỗi cold setup tốn giả định 150ms, mỗi request 50ms. Gửi **10 requests nối tiếp** trên một reused connection tốn khoảng bao lâu theo mô hình?

**Đáp án:** `150 + 10×50 = 650ms`, so với `10×(150+50)=2000ms` nếu mở connection mới mỗi request, trong mô hình đơn giản.

**Câu 29.** `num_connects=0` nhưng TTFB 2 giây. Có hợp lý tập trung chỉnh TLS cipher trước không?

**Đáp án:** Không dựa trên số này. Cần điều tra server queue, DB, proxy, app compute và cache miss trước; connection đã reused.

**Câu 30.** Vì sao phải đo cả p95/p99 và tỷ lệ lỗi khi tối ưu reuse?

**Đáp án:** Request cold chậm có thể timeout và biến mất khỏi histogram chỉ tính success, khiến percentiles đẹp giả. Cần xem hoàn tất/thất bại và phân nhóm cold/warm.

## Ghi nhớ

- **Cold HTTP request** có thể phải trả chi phí DNS, transport connection và TLS trước HTTP exchange; **warm request** có thể dùng connection đã mở và tránh handshake mới.
- **DNS caching, connection reuse và TLS session resumption là ba cơ chế khác nhau.** DNS TTL không phải socket timeout; resumed TLS vẫn có thể cần connection mới.
- **TCP handshake thường khoảng một RTT**, TLS 1.3 full handshake trên TCP thêm khoảng một RTT trong mô hình phổ biến; **HTTP/3 dùng QUIC/TLS tích hợp**, không có TCP handshake.
- HTTP/1.1 hỗ trợ persistent connections, HTTP/2/3 hỗ trợ multiplexed streams, nhưng mọi giao thức vẫn có **connection/stream/flow-control/resource limits**.
- **Tái sử dụng kết nối cần đúng pool lifecycle**, response body framing/cleanup, idle policy, authority/certificate/ALPN, và tránh connection churn sau deploy.
- **HTTP keep-alive không phải TCP keepalive**. `curl --no-keepalive` không phải cách tắt mọi HTTP connection reuse.
- Các số đo `curl time_namelookup, time_connect, time_appconnect, time_starttransfer, time_total` là **mốc cumulative**; dùng hiệu số đúng điều kiện, không cộng tất cả mốc.
- Đo cold/warm bằng **một client/process** khi cần xác minh reuse, nhưng localhost chỉ minh họa connection lifecycle, **không cho biết DNS/TLS latency Internet**.
- Với browser, **Resource Timing** có thể hiển thị pha DNS/connect/TLS; reuse, cache, Timing-Allow-Origin và privacy policy ảnh hưởng độ đầy đủ của dữ liệu.
- **Client reused connection không có nghĩa origin reused upstream connection** qua CDN/gateway. Phân tách từng hop và cache hit/miss.
- **TTFB không phải full-body latency**; status đã tới nhưng body reset/truncated là transfer không hoàn chỉnh.
- Không bỏ TLS verification, không bật 0-RTT cho thao tác side effect không an toàn, và không ép coalescing trái origin/certificate.
- Khi tối ưu, đánh giá **latency, new connections/s, successful throughput, handshake CPU, errors, FD/memory và resource headroom** cùng nhau.

### Tài liệu tham khảo

- [RFC 1034 — Domain Names: Concepts and Facilities](https://www.rfc-editor.org/rfc/rfc1034.html)
- [RFC 1035 — Domain Names: Implementation and Specification](https://www.rfc-editor.org/rfc/rfc1035.html)
- [RFC 2308 — Negative Caching of DNS Queries](https://www.rfc-editor.org/rfc/rfc2308.html)
- [RFC 8305 — Happy Eyeballs Version 2](https://www.rfc-editor.org/rfc/rfc8305.html)
- [RFC 9460 — SVCB and HTTPS DNS Resource Records](https://www.rfc-editor.org/rfc/rfc9460.html)
- [RFC 9110 — HTTP Semantics: methods, responses, 421, 425, 502–504](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: validators and cache behavior](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1: persistent connections and message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: streams, multiplexing and connection management](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3: QUIC-based HTTP semantics](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 5246 — TLS 1.2](https://www.rfc-editor.org/rfc/rfc5246.html)
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000.html)
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001.html)
- [RFC 8470 — Using Early Data in HTTP (425 Too Early)](https://www.rfc-editor.org/rfc/rfc8470.html)
- [RFC 7838 — HTTP Alternative Services (Alt-Svc)](https://www.rfc-editor.org/rfc/rfc7838.html)
- [RFC 6797 — HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797.html)
- [MDN — HTTP connection management](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Connection_management_in_HTTP_1.x)
- [MDN — Resource Timing API](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming)
- [MDN — Timing-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Timing-Allow-Origin)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [curl — Documentation for timing and connection statistics](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
