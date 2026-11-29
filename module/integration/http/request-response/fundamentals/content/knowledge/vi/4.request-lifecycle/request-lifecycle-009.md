# Yêu cầu đi qua nhiều trung gian và ranh giới từng kết nối

Khi ứng dụng gọi `https://api.example.com/v1/orders`, ta thường nói ngắn gọn rằng **client gửi request đến server và nhận response**. Nhưng trong hệ thống thực tế, request có thể đi qua **forward proxy, CDN, WAF, load balancer, reverse proxy, API gateway** rồi mới đến ứng dụng. Mỗi thành phần có thể xác thực, phân tích, cache, chuyển tiếp, tạo lỗi hoặc kết thúc request ngay tại chỗ. Đặc biệt, **một chuỗi HTTP request–response ở tầng nghiệp vụ không đồng nghĩa một kết nối TCP hoặc QUIC chạy xuyên suốt từ client đến ứng dụng cuối**.

Bài học này thuộc chương **Hành trình yêu cầu** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Nội dung tập trung vào cách một HTTP request–response đi qua nhiều hop, mối quan hệ giữa URL, method, status code, headers, body, HTTP version và những **ranh giới kết nối**. Từ đó, bạn sẽ phân biệt chính xác cache, redirect, content negotiation, lỗi truyền tải và nguồn phát sinh HTTP response trong kiến trúc nhiều trung gian.

Sau bài này, bạn cần có thể:

- Vẽ một luồng **client → proxy/CDN/WAF/gateway → origin**, phân biệt **hop** với **connection** và **HTTP exchange**.
- Giải thích trường hợp **HTTPS/TLS kết thúc tại edge**, khi nào upstream được mã hóa lại và vì sao TLS client–edge không chứng minh TLS end-to-end đến application.
- Phân biệt **end-to-end fields** với **hop-by-hop fields**, xử lý `Connection`, `Host`, `:authority`, `Via` và các forwarded headers.
- Nhận diện **forward proxy, CONNECT tunnel, reverse proxy, load balancer, API gateway**, cache hit và redirect.
- Giải thích HTTP/3 ở client–edge nhưng HTTP/2 hoặc HTTP/1.1 ở edge–origin; framing và pooling có thể khác tại từng hop.
- Chẩn đoán nguồn của `407`, `421`, `502`, `503`, `504` và những lỗi **chưa hề có HTTP status**.
- Dùng log, request ID, distributed tracing và `curl` để xác định request dừng ở hop nào trước khi quyết định retry.

## 1. Cùng một URL có thể đi qua nhiều hop

Giả sử ứng dụng gọi:

```text
GET https://api.example.com/v1/catalog?lang=vi
Accept: application/json
```

Một kiến trúc phổ biến có thể gồm:

```mermaid
flowchart LR
    C["Client / browser"] -->|"Hop A: HTTPS, h3/QUIC"| E["CDN + WAF / edge"]
    E -->|"Hop B: HTTPS, h2/TCP"| G["API gateway / load balancer"]
    G -->|"Hop C: HTTP/1.1 hoặc h2"| S["Application server"]
    S --> DB[("Database")]
    E -. "Cache hit: response tại edge" .-> C
```

Trong sơ đồ:

1. **Client–edge** là một đường kết nối/transport với TLS và HTTP version được chọn cho hop đó.
2. **Edge–gateway** có thể là **một connection khác**, với IP, TCP/QUIC, TLS session và HTTP version riêng.
3. **Gateway–application** tiếp tục có connection khác, thậm chí không dùng TLS nếu chính sách nội bộ cho phép và môi trường bảo vệ phù hợp.
4. **Database query** không phải một hop HTTP bắt buộc; nó là công việc backend do handler/service thực hiện.
5. Khi **CDN cache hit**, edge có thể trả response mà **không tạo request mới tới gateway/app**.
6. Nếu WAF hoặc gateway từ chối request, HTTP status nhận được ở client có thể do **trung gian** tạo chứ không phải controller.

**Hop** trong bài này chỉ chặng truyền thông giữa hai thành phần liền kề. Một hop có thể có một **connection được giữ lâu và tái sử dụng cho nhiều requests**, hoặc có nhiều connections từ một pool. Một HTTP exchange ở client có thể kích hoạt các exchange khác nhau tại các hop upstream; quan hệ không nhất thiết 1:1 vì cache, retry, redirect nội bộ, request collapsing và fan-out.

### 1.1. Bốn khái niệm phải tách riêng

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Origin logic** | Bộ ba scheme–host–port xác định đích HTTP của URL. | `https://api.example.com:443` |
| **HTTP hop** | Chặng giao tiếp giữa các thành phần liên tiếp trong chuỗi. | Client → edge |
| **Transport connection** | TCP hoặc QUIC connection giữa các endpoint vận chuyển. | TCP/TLS từ gateway đến app |
| **HTTP exchange** | Một request và response gắn với ý nghĩa HTTP ở từng điểm xử lý. | `GET /v1/catalog`, response `200` |

Path `/v1/catalog` và query `lang=vi` không làm origin khác đi. Ngược lại, đổi scheme, hostname hoặc port có thể đổi origin và điều kiện lựa chọn connection. **IP đích trên wire có thể là IP proxy hoặc CDN edge**, không nhất thiết là IP của application server.

**Địa chỉ `203.0.113.10`, `203.0.113.20` và `198.51.100.10` trong những ví dụ dưới đây là dải IP dành cho tài liệu, không phải hệ thống thực.**

### 1.2. Không được suy “cứ có request là app nhận được”

Khi client thấy `HTTP 200`, có thể:

- CDN trả cached representation mà backend không nhận request lần này.
- API gateway xử lý một endpoint cục bộ như health check.
- Reverse proxy trả static file và không đi vào app.
- Application handler thật sự xử lý và tạo response.

Khi client thấy `403`, `429` hay `503`, response cũng có thể đến từ **WAF, rate limiter hoặc load balancer** trước app. Vì vậy muốn tìm nguyên nhân phải hỏi **hop nào thực sự nhận request và hop nào tạo response**.

## 2. Trung gian HTTP gồm những loại nào?

Các thành phần dưới đây thường xuất hiện cùng nhau, nhưng không nên dùng các tên như đồng nghĩa.

| Thành phần | Đặc trưng | Có thể đọc/chỉnh HTTP message? | Có thể trả response tại chỗ? |
| --- | --- | --- | --- |
| **Forward proxy** | Client chủ động cấu hình để ra Internet qua một đại diện. | Có với HTTP ở proxy; HTTPS qua CONNECT tunnel thường không thấy nội dung TLS nếu không can thiệp TLS. | Có, ví dụ proxy auth hoặc policy. |
| **Reverse proxy** | Đứng trước một hoặc nhiều origin; client thường coi là endpoint của dịch vụ. | Có khi proxy kết thúc HTTP/TLS tại hop. | Có, ví dụ cache, redirect, gateway error. |
| **CDN edge** | Phân phối nội dung gần người dùng, tối ưu cache/routing. | Thường có tại HTTP layer khi được cấu hình làm edge HTTPS endpoint. | Có, nhất là cache hit/error. |
| **WAF** | Kiểm tra lưu lượng theo rule bảo mật. | Có khi là thành phần xử lý request HTTP ở edge. | Có, thường trả block/challenge theo chính sách. |
| **Layer-4 load balancer** | Chuyển tiếp theo IP/port và transport, có thể là TCP/UDP proxy hoặc packet forwarder. | Không nhất thiết đọc HTTP headers/body. | Thường tạo lỗi/tín hiệu ở transport hơn là HTTP response. |
| **Layer-7 load balancer / API gateway** | Route theo host/path/method, auth, quota, rewrite, upstream pools. | Có. | Có. |
| **Service mesh sidecar / ingress** | Thêm lớp routing, mTLS, retry/telemetry giữa services. | Có thể xử lý HTTP nếu thiết lập tại L7, hoặc vận chuyển L4. | Có, tùy proxy/mesh. |
| **Origin application server** | Handler/controller và service nghiệp vụ. | Có. | Có. |

**Layer 4 vs Layer 7:** một L4 packet forwarder không tự có khả năng sửa `Host` hay cache HTTP response. Nhưng một L4 **TCP proxy** vẫn có thể tạo ranh giới connection riêng (client–LB và LB–server), dù nó không parse HTTP. Do đó **“load balancer” không đủ để kết luận TLS kết thúc hay kết nối có xuyên suốt**; cần biết chế độ cụ thể.

### 2.1. Forward proxy: đại diện do client chọn

Client trong mạng doanh nghiệp có thể cấu hình forward proxy:

```text
Client  ── TCP tới proxy.internal:3128 ──> Forward proxy ──> Internet / origin
```

Với **HTTP (không TLS)** qua proxy HTTP/1.1, request-target có thể là **absolute-form**:

```http
GET http://example.com/products?limit=5 HTTP/1.1
Host: example.com
Accept: application/json

```

Proxy dùng URL và policy để chọn origin và chuyển request. Đây khác với request trực tiếp đến origin thường dùng **origin-form** như `GET /products?limit=5 HTTP/1.1`. Client không thể giả định request line có định dạng giống nhau ở cả hai trường hợp.

Proxy có thể yêu cầu **proxy authentication** và trả `407 Proxy Authentication Required` với `Proxy-Authenticate`. Đây **khác** `401 Unauthorized` và `WWW-Authenticate` dùng cho authentication của tài nguyên HTTP theo ngữ nghĩa.

### 2.2. Reverse proxy: đại diện phía server

Với reverse proxy, client thường không cấu hình “sử dụng proxy”; nó gọi URL dịch vụ như bình thường:

```text
Client → https://api.example.com → Reverse proxy → app-node-2:8080
```

Proxy có thể định tuyến request theo `Host`/`:authority`, path, API version, cookie hoặc trạng thái upstream. App server thấy request đã được proxy chuyển tiếp, không nhất thiết thấy TCP peer là IP client thật.

Các hành động của reverse proxy có thể gồm:

- **TLS termination** và tùy chọn tạo TLS connection mới đến upstream.
- **Load balancing** và connection pooling tới app instances.
- **Path rewrite** (ví dụ bỏ `/api` prefix) khi cấu hình.
- **Caching**, response compression và cache revalidation.
- **Rate limiting**, authentication hoặc WAF policy.
- **Timeouts/retries** ở hop upstream theo điều kiện an toàn.
- **Response rewriting**, thêm các headers như cache/security/correlation metadata.

Khi proxy rewrite path hoặc headers, request mà controller nhìn thấy **có thể khác byte request client đã tạo**, dù ý định HTTP vẫn cần được bảo toàn theo hợp đồng dịch vụ.

### 2.3. CONNECT tunnel không giống reverse proxy giải mã HTTP

Với HTTPS qua HTTP/1.1 forward proxy, client thường gửi:

```http
CONNECT api.example.com:443 HTTP/1.1
Host: api.example.com:443

```

Khi proxy cho phép và hoàn tất tunnel, nó trả một **2xx response cho CONNECT** (thường `200 Connection Established`), sau đó chuyển byte hai chiều. **TLS handshake với HTTPS origin** diễn ra qua tunnel. Trong mô hình tunnel thuần, proxy không thấy nội dung HTTP được TLS mã hóa bên trong (nhưng vẫn có metadata mạng/CONNECT).

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant P as Forward proxy
    participant O as HTTPS origin
    C->>P: CONNECT api.example.com:443
    P->>O: Thiết lập kết nối tới origin
    P-->>C: 200 Connection Established
    Note over C,O: Kênh byte xuyên tunnel
    C->>O: TLS handshake qua tunnel
    O-->>C: TLS handshake, chứng chỉ
    C->>O: HTTP request bên trong TLS
    O-->>C: HTTP response bên trong TLS
```

**`200` cho CONNECT chỉ cho biết tunnel được thiết lập theo cơ chế proxy**, không phải `200 OK` của `GET /v1/orders` bên trong HTTPS. Nếu tổ chức dùng **TLS inspection / interception proxy**, thiết bị có thể kết thúc TLS client và tạo TLS upstream khác; khi ấy mô hình không còn là tunnel TLS xuyên proxy thuần, và phải xem chính sách trust/certificate được quản trị.

Với HTTP/2 và các cơ chế proxy mới, CONNECT có biểu diễn và multiplexing khác theo giao thức; không lấy status-line văn bản trên làm “raw bytes” của HTTP/2/3.
## 3. Mỗi hop có kết nối, TLS và HTTP version riêng

Một **reverse proxy xử lý HTTP ở tầng ứng dụng** thường nhận một HTTP exchange trên **downstream connection**, rồi tạo một exchange tương ứng trên **upstream connection** của nó. Hai connection này độc lập về lifecycle và không bắt buộc cùng transport hay HTTP version.

Ví dụ:

| Thuộc tính | Hop A: Client → CDN edge | Hop B: CDN → Gateway | Hop C: Gateway → App |
| --- | --- | --- | --- |
| Transport | **QUIC/UDP:443** | **TCP:443** | **TCP:8080** |
| HTTP version | **HTTP/3** (`h3`) | **HTTP/2** (`h2`) | **HTTP/1.1** |
| TLS | TLS 1.3 tích hợp trong QUIC | TLS trên TCP | Không TLS trong ví dụ nội bộ |
| Endpoint đích | Edge IP của CDN | Gateway upstream IP | App instance IP |
| Cơ chế message framing | HEADERS/DATA trên QUIC stream | HTTP/2 frames trên TCP | HTTP/1.1 request-line/headers/body |
| Reuse | QUIC connection/streams phía client | Pool h2 của CDN | Pool HTTP/1.1 của gateway |
| Ai giữ connection? | Client và CDN | CDN và gateway | Gateway và app |

**Cả ba hop vẫn có thể phục vụ cùng một HTTPS URL logic**, nhưng **không có một TCP connection từ client tới app** trong cấu hình đó. Trong mô hình này, client thậm chí không dùng TCP ở hop đầu. HTTP/3 qua QUIC **không thể được biến đổi nguyên vẹn ở mức frame thành HTTP/2 qua TCP**: proxy phải hiểu các thông điệp HTTP, rồi biểu diễn lại đúng framing của hop tiếp theo.

Sơ đồ sau phân biệt **HTTP exchange logic** với **transport connections**:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN edge
    participant G as API gateway
    participant A as App server
    Note over C,E: Connection A: QUIC/UDP + TLS 1.3, ALPN h3
    Note over E,G: Connection B: TCP/TLS, ALPN h2
    Note over G,A: Connection C: HTTP/1.1 over TCP
    C->>E: h3 HEADERS + DATA (GET /v1/catalog)
    E->>G: h2 HEADERS + DATA (upstream request)
    G->>A: HTTP/1.1 GET + headers
    A-->>G: HTTP/1.1 200 + JSON
    G-->>E: h2 :status 200 + DATA
    E-->>C: h3 :status 200 + DATA
    Note over C,A: Mỗi hop xác định ranh giới response riêng
```

**Lưu ý:** Một **L4 forwarder thực sự chuyển tiếp packet** có thể không phải điểm kết thúc HTTP hoặc TCP; không được lấy sơ đồ L7 trên gán cho mọi thiết bị mạng. Nếu muốn xác định ranh giới, hãy tìm chế độ packet forwarding, TCP proxy, TLS passthrough, TLS termination hoặc HTTP reverse proxy cụ thể.

### 3.1. TLS termination và TLS re-encryption

Khi client gửi `https://api.example.com` tới CDN:

1. **Client–edge:** client thiết lập TLS với edge và kiểm tra chứng chỉ được chấp nhận cho hostname `api.example.com`.
2. **Edge đọc HTTP:** trong vai trò TLS endpoint, edge có thể giải mã và áp các chính sách L7 như cache, WAF, routing.
3. **Edge–gateway:** có thể dùng một TLS connection **mới** với danh tính upstream, SNI, ALPN và trust policy riêng.
4. **Gateway–app:** có thể là plaintext HTTP trong một mạng được quản trị phù hợp, hoặc TLS/mTLS riêng.

Vì thế:

- **TLS giữa client và edge không đồng nghĩa TLS xuyên suốt tới app**. Đây là bảo mật theo từng hop trừ khi giao thức ứng dụng sử dụng thêm mã hóa end-to-end cho nội dung.
- **“Re-encryption” không có nghĩa cùng một TLS session được tiếp tục**. Edge giải mã thông điệp được phép, sau đó gửi qua TLS session mới ở upstream.
- Chứng chỉ `api.example.com` mà browser kiểm tra **khác** danh tính TLS của `gateway.internal` hay `app.internal` nếu upstream dùng tên và trust profile khác.
- **mTLS** có thể được áp riêng cho edge–gateway/gateway–app; app không nên coi một header client tự đặt là bằng chứng mTLS.

Một trung gian **TLS passthrough** có thể chuyển dữ liệu TLS mà không nhìn được HTTP content, trong khi TLS-terminating reverse proxy có thể đọc và tạo response HTTP. Hai chế độ có ảnh hưởng lớn tới WAF, cache, tracing và policy.

### 3.2. SNI, Host/:authority và địa chỉ IP không phải một thứ

Với một URL `https://api.example.com/v1/catalog`:

| Trường dữ liệu | Ví dụ | Sử dụng tại đâu? |
| --- | --- | --- |
| **DNS lookup / IP đích** | `203.0.113.10` | Chọn endpoint mạng cho connection. |
| **TLS SNI** | `api.example.com` | TLS endpoint chọn cấu hình/chứng chỉ phù hợp (khi được gửi). |
| **HTTP/1.1 `Host`** | `Host: api.example.com` | Chọn HTTP authority/virtual host ở hop HTTP/1.1. |
| **HTTP/2/3 `:authority`** | `:authority: api.example.com` | Biểu diễn authority trong request pseudo-headers. |
| **Request path** | `/v1/catalog` | Router ứng dụng hoặc reverse proxy quyết định endpoint. |

Một IP có thể phục vụ nhiều origins. Proxy có thể kết nối upstream qua một IP/private hostname nhưng cần chuyển HTTP authority đúng để ứng dụng route hợp lệ; cách làm **phụ thuộc cấu hình và hợp đồng**.

**Kiểm tra TLS hostname không được thay bằng việc “DNS đã trỏ đúng IP”.** SNI giúp chọn chứng chỉ, còn client kiểm tra danh tính theo HTTPS origin/đích kết nối đã được định nghĩa trong chính sách TLS. Nếu proxy thay `Host`/`:authority` hoặc origin đích sai, server có thể route nhầm tenant, trả `404`, `421 Misdirected Request` hoặc lỗi khác.

### 3.3. Một hop kết thúc response không có nghĩa mọi hop đóng connection

Giả sử edge trả xong response `200` trên stream HTTP/3. QUIC connection phía client–edge có thể vẫn mở để dùng cho các requests tiếp theo. Đồng thời:

- Edge–gateway TCP/TLS connection có thể vẫn mở trong upstream pool.
- Gateway–app HTTP/1.1 connection có thể được reuse khi đã đọc đủ response và policy cho phép.
- Gateway có thể đóng upstream connection do idle timeout, trong khi client–edge QUIC connection vẫn sống.
- Một upstream có thể trả `Connection: close` khiến gateway đóng **hop đó**, không bắt buộc client–edge đóng.

Mỗi hop có **pool, max connection age, idle timeout, flow control, keep-alive và lỗi** riêng. Tìm một HTTP status cuối ở client không cho biết các upstream sockets đã đóng hay vẫn được reuse.

### 3.4. Connection reuse và multiplexing không giữ nguyên qua từng hop

Một connection HTTP/3 từ client tới edge có thể chở **nhiều QUIC streams** đồng thời. Edge có thể gom hoặc phân tán chúng thành:

- Một số HTTP/2 streams trên một upstream TCP connection.
- Nhiều HTTP/1.1 connections đang phục vụ riêng từng request.
- Không có upstream request nào, nếu edge trả cache hit hoặc block.

Do đó **ba requests trên một HTTP/3 connection không nhất thiết là ba requests trên một HTTP/1.1 socket** phía backend. Khi đo connection count/active streams hoặc khi debug pool exhaustion, cần đo **từng hop**.

## 4. End-to-end semantics và hop-by-hop metadata

Nhiệm vụ của một HTTP intermediary là giữ ngữ nghĩa cần thiết của thông điệp, đồng thời xử lý những fields/thuộc tính chỉ áp dụng cho **kết nối hiện tại**. Sự khác biệt này đặc biệt quan trọng khi một request đi qua nhiều HTTP versions.

### 4.1. End-to-end nghĩa là gì?

Những thông tin như `:method`/method, request target, response status, `Content-Type`, `Accept`, `ETag`, `Cache-Control` và semantics của body thường vẫn cần được truyền/diễn giải xuyên các hop HTTP, **trừ khi proxy có quyền thay đổi theo hợp đồng hoặc chính sách**.

Tuy nhiên **end-to-end không có nghĩa tất cả byte header và framing bất biến**:

- Proxy HTTP/1.1 → HTTP/2 cần đổi **request-line/`Host`** thành pseudo-headers và binary frames.
- Proxy có thể áp content coding, cache, header policy hoặc rewrite theo cấu hình, khi đó phải điều chỉnh metadata tương ứng.
- Response status và body có thể được proxy **tạo mới** vì cache hit, redirect, auth hoặc upstream error.
- Những field như `Via` được intermediary thêm để phản ánh việc chuyển tiếp.

Cần phân biệt **ngữ nghĩa HTTP của exchange** và **biểu diễn bằng bytes/frames trên từng connection**.

### 4.2. Hop-by-hop fields trong HTTP/1.1

Một ví dụ HTTP/1.1 có thể chứa:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Accept: application/json
Connection: keep-alive, X-Hop-Token
X-Hop-Token: internal-value
```

Trong HTTP/1.1, `Connection` là một field **connection-specific** và có thể **liệt kê tên các fields được chỉ định chỉ áp dụng cho connection hiện tại**. Intermediary khi forward cần xử lý `Connection` và **loại những fields được nêu ra** cùng các connection-specific fields liên quan theo giao thức, thay vì chuyển chúng nguyên xi tới hop kế tiếp. `X-Hop-Token` trong ví dụ chỉ minh họa một field do client đặt; **không sử dụng như thông tin bảo mật đáng tin cậy**.

Những tên thường thấy mang ngữ nghĩa hop-local hoặc bị hạn chế:

| Trường | Ý nghĩa/điều cần nhớ |
| --- | --- |
| `Connection` | HTTP/1.1 connection control, liệt kê connection options; không đưa nguyên sang HTTP/2/3. |
| `Keep-Alive` | Thông tin persistence theo triển khai/HTTP/1.1; không được lẫn với TCP keepalive. |
| `Proxy-Connection` | Field không chuẩn hóa phổ biến ở một số proxy legacy; không dựa vào nó làm contract. |
| `Transfer-Encoding` | Framing transfer ở HTTP/1.1; intermediary có thể phải decode/re-frame, không chuyển nguyên chunk delimiters vào HTTP/2/3. |
| `Upgrade` | Nằm trong cơ chế nâng cấp giao thức HTTP/1.1 cụ thể; không thay bằng ALPN h2/h3 trên connection đang tồn tại. |
| `TE` | Khai báo về transfer codings/trailers theo quy tắc; có ngoại lệ hạn chế `TE: trailers` trong HTTP/2. |

**HTTP/2 và HTTP/3 không cho phép chuyển nguyên `Connection` và nhiều connection-specific fields của HTTP/1.1.** Chúng dùng cơ chế binary framing và stream termination riêng. Intermediary phải tuân thủ quy tắc chuyển đổi và ngăn các field lỗi tạo khác biệt parsing giữa hops.

### 4.3. Vì sao không chuyển nguyên `Transfer-Encoding: chunked` sang HTTP/2?

Một HTTP/1.1 server có thể truyền response theo chunked:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

5
hello
0

```

Khi một L7 proxy chuyển message sang HTTP/2:

1. Nó **parse** HTTP/1.1 chunked framing đúng quy tắc.
2. Nó chuyển **content bytes** vào các **HTTP/2 DATA frames**; có thể dùng HEADERS và trailing HEADERS nếu thích hợp.
3. Nó kết thúc stream bằng `END_STREAM` khi cần.
4. Nó **không gửi raw chunk size lines** như `5` và `0` thành nội dung ứng dụng, và không giữ `Transfer-Encoding: chunked` như một header HTTP/2.

Tương tự, chuyển từ HTTP/2/3 về HTTP/1.1 đòi hỏi proxy chọn framing HTTP/1.1 phù hợp (`Content-Length` hợp lệ, chunked hoặc cơ chế khác theo chuẩn), chứ không đơn giản serialize binary frames thành chuỗi tùy tiện.

### 4.4. `Content-Length` và sự nhất quán giữa hops

`Content-Length`, khi được dùng hợp lệ, đếm **byte content** được trao đổi, không phải kích thước TCP packet, không đếm TLS overhead và không tương đương số ký tự Unicode.

Intermediary có thể nén/giải nén, buffer/stream hoặc đổi framing. Khi body bytes bị biến đổi, `Content-Length` phải **được loại hoặc cập nhật đúng** theo representation sau biến đổi; không giữ độ dài cũ. Với HTTP/2/3, dù stream end đánh dấu kết thúc, `Content-Length` nếu hiện diện vẫn phải nhất quán với content thực.

Việc client và proxy không thống nhất cách đọc `Content-Length`/`Transfer-Encoding` là rủi ro lớn, có thể gây desynchronization hoặc HTTP request smuggling. Không cố “hỗ trợ càng nhiều định dạng lỗi càng tốt”; proxy và server cần parser nghiêm ngặt, giới hạn input và thống nhất ranh giới message.
## 5. Thông tin client và URL thật khi đi qua proxy

Một application server sau reverse proxy thường thấy **socket peer là proxy**, không phải địa chỉ IP người dùng cuối. Nó cũng có thể thấy scheme HTTP nội bộ mặc dù client ban đầu dùng HTTPS tới edge. Để truyền bối cảnh ban đầu, proxy có thể sử dụng các forwarded headers — nhưng **đây là dữ liệu cần kiểm soát nguồn tin cậy**, không phải bằng chứng bảo mật có sẵn.

### 5.1. `Forwarded` và nhóm `X-Forwarded-*`

Một HTTP request từ edge tới app có thể chứa:

```http
GET /v1/orders HTTP/1.1
Host: api.example.com
Forwarded: for=198.51.100.10;proto=https;host=api.example.com
X-Forwarded-For: 198.51.100.10, 203.0.113.20
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Request-ID: req-7a1

```

Giá trị trên chỉ là **ví dụ**, không phải một trace thật. Cần hiểu từng trường:

| Field | Ý định thường gặp | Điều phải kiểm tra |
| --- | --- | --- |
| `Forwarded` | Field chuẩn hóa mô tả `for`, `by`, `host`, `proto` qua proxy hops. | Chuỗi proxies đáng tin, cú pháp và giới hạn của field. |
| `X-Forwarded-For` | Danh sách địa chỉ ở các hop trước; các proxy có thể thêm địa chỉ mới. | Vị trí hop đáng tin, cách proxy thêm/ghi đè, spoofing. |
| `X-Forwarded-Proto` | Scheme mà client đã dùng ở hop đầu đáng tin. | Chỉ tin khi proxy tin cậy kiểm soát giá trị. |
| `X-Forwarded-Host` | Host/authority trước một lần rewrite bởi proxy. | Host validation để tránh poisoning hoặc redirect sai. |
| `X-Real-IP` | Field không chuẩn hóa thường dùng để truyền một địa chỉ client. | Chính sách và nguồn tin cậy của reverse proxy. |
| `X-Request-ID` | Correlation ID để tra log qua các hop. | Định dạng, độ dài, uniqueness, khả năng client tự đặt. |

**Không có quy tắc “phần tử đầu tiên của X-Forwarded-For luôn là IP client thật” đúng cho mọi hệ thống.** Client ác ý có thể gửi header `X-Forwarded-For` giả trước khi tới proxy. Nếu edge chỉ append mà backend tin phần đầu tiên một cách mù quáng, hệ thống có thể bị giả IP để vượt rate limit hoặc audit sai.

Cấu hình an toàn cần xác định:

1. **Những proxy nào là trusted** (IP/range, network identity hoặc cơ chế đáng tin tương đương).
2. **Proxy đầu tiên trong trust boundary** sẽ xóa/ghi đè các forwarded headers mà client không được phép cung cấp, hoặc chuẩn hóa theo chính sách.
3. Các proxy tiếp theo thêm thông tin bằng **quy ước nhất quán** và bảo toàn tính xác thực của chuỗi hop.
4. Backend chọn giá trị client IP/scheme/host **theo cấu hình trusted proxy hops**, không phải chỉ vì header tồn tại.
5. Giới hạn kích thước/định dạng để tránh header bloat và injection.

### 5.2. Vì sao ứng dụng tạo sai redirect sau proxy?

Giả sử browser gửi:

```text
https://shop.example.com/login
```

Edge kết thúc TLS, sau đó forward nội bộ:

```text
Edge → http://app.internal:8080/login
```

Nếu framework của app dựa vào **socket scheme nội bộ `http`** để tạo absolute redirect, nó có thể sinh:

```http
HTTP/1.1 302 Found
Location: http://shop.example.com/login
```

Đây có thể là redirect sai mong muốn vì client ban đầu dùng HTTPS. Một giải pháp là cấu hình framework nhận biết **trusted forwarded scheme/host** từ reverse proxy và tạo URL theo origin public đã được kiểm tra. **Không được sửa bằng cách tin vô điều kiện mọi `X-Forwarded-Proto` hoặc `X-Forwarded-Host` mà client gửi.**

Các lỗi cùng họ còn gồm:

- Cookie thiếu thuộc tính `Secure` vì app hiểu nhầm request là HTTP.
- Redirect sang hostname nội bộ như `app.internal` do chọn sai authority.
- Tạo link/hypermedia với port 8080 thay vì port public 443.
- Xác định client IP sai khi rate limiting, audit hoặc phát hiện gian lận.
- Phân tách tenant dựa trên host không được validate, gây truy cập dữ liệu chéo.

### 5.3. `Host` và `:authority` phải được xử lý nghiêm ngặt

HTTP/1.1 dùng `Host`; HTTP/2 và HTTP/3 dùng `:authority` và pseudo-headers cho request target. Khi gateway chuyển giao thức, nó phải giữ ngữ nghĩa đích đúng và không chuyển tiếp các trường mâu thuẫn một cách mù quáng.

Một app có nhiều tenants dựa trên hostname cần:

- Danh sách host/origin được phục vụ hoặc chính sách xác nhận authority tương đương.
- Phân tách tenant theo **danh tính đã xác thực và ràng buộc nghiệp vụ**, không chỉ dựa vào một chuỗi host tự khai.
- Phân biệt TLS SNI, HTTP authority, upstream Host rewrite và tên server nội bộ.
- Kiểm tra đầu vào path/URL được chuẩn hóa giữa edge và app.

Nếu một server nhận request cho authority không phù hợp với connection mà nó chấp nhận, `421 Misdirected Request` có thể liên quan. Status này **không phải** bằng chứng TCP/TLS hỏng; có thể là vấn đề routing, connection coalescing hoặc authority.

### 5.4. `Via` và các dấu vết trung gian

Các HTTP proxies có thể dùng `Via` để chỉ ra giao thức/đường chuyển tiếp, ví dụ biểu diễn minh họa:

```http
Via: 1.1 edge.example.net, 2 gateway.example.net
```

Field `Via` có ích khi kiểm tra hops và tránh vòng lặp forwarding, nhưng **không phải bằng chứng không thể giả mạo** và có thể bị kiểm soát/ẩn theo chính sách bảo mật. Một số hệ thống còn cung cấp header `Server-Timing`, `X-Request-ID` hoặc metadata riêng; không nên lấy một header không có chuẩn xác thực làm nguồn duy nhất để quyết định quyền truy cập.

**Không phải mọi proxy được nhìn thấy trong công cụ mạng đều buộc hiển thị đầy đủ danh tính nội bộ trong response.** Việc quan sát đường đi nên kết hợp access log, trace và cấu hình ở những hop mà bạn có quyền truy cập.

## 6. Cache và redirect có thể cắt ngắn hoặc mở rộng hành trình

Với nhiều trung gian, một lần gọi HTTP từ client không nhất thiết tương ứng một lần gọi origin. Cache và redirect tạo khác biệt về **số hop**, **số exchange** và **phần nào thực sự sinh response**.

### 6.1. Cache hit tại CDN: có response nhưng không có origin request

Giả sử client gọi:

```http
GET /v1/catalog?lang=vi HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Encoding: gzip
```

Edge có cached representation còn fresh và được phép phục vụ. Khi đó:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN edge cache
    participant O as Origin
    C->>E: GET /v1/catalog?lang=vi
    E->>E: Lookup cache key / freshness / Vary
    E-->>C: 200 OK + cached JSON
    Note over E,O: Không tạo origin request mới trong cache hit này
```

Các tiêu chí có thể ảnh hưởng cache key và việc phục vụ:

- URL (scheme/authority/path/query tùy cache policy).
- Request method; GET/HEAD là trường hợp phổ biến có semantics cache liên quan.
- Response `Cache-Control`, freshness, authorization-related rules và cache implementation.
- `Vary` để phân biệt representation theo headers như `Accept-Encoding`, `Accept-Language`.
- Cookie, authentication và chính sách CDN dành cho nội dung cá nhân.
- `ETag` và `Last-Modified` khi cần revalidation.

**Không tự cache response chứa dữ liệu cá nhân chỉ vì thấy `200 OK`.** `Cache-Control: private` hạn chế shared caching; `no-store` chỉ đạo không lưu theo ngữ nghĩa HTTP; các điều kiện của response có authorization hoặc những field liên quan có quy tắc riêng. Chính sách cache phải được kiểm tra theo chuẩn và hợp đồng bảo mật của API.

### 6.2. Revalidation: edge có thể tự gọi origin

Khi cached representation đã stale nhưng còn validator, edge có thể gửi conditional request upstream:

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN cache
    participant O as Origin
    C->>E: GET /v1/catalog
    E->>E: Cache stale, có ETag "v7"
    E->>O: GET /v1/catalog + If-None-Match: "v7"
    O-->>E: 304 Not Modified + metadata
    E->>E: Cập nhật metadata, dùng cached representation
    E-->>C: 200 OK + representation từ cache
```

Trong ví dụ này, **origin trả `304` cho CDN**, nhưng **client có thể nhận `200` với representation** từ cache. Vì vậy status ở client **không nhất thiết trùng status ở upstream hop**. Trong một trường hợp khác, client trực tiếp gửi conditional request và nhận `304` theo semantics áp dụng.

Một số headers liên quan cache/diagnostics:

| Header | Đọc như thế nào? |
| --- | --- |
| `Cache-Control` | Chính sách freshness, lưu trữ, revalidation và phạm vi cache. |
| `ETag` | Validator để kiểm tra representation có thay đổi không. |
| `Last-Modified` | Validator dựa trên thời điểm chỉnh sửa khi phù hợp. |
| `Vary` | Request headers ảnh hưởng lựa chọn cached representation. |
| `Age` | Thông tin tuổi ước tính của response qua cache theo quy tắc HTTP; không phải thời gian xử lý backend. |
| `Cache-Status` | Khi proxy/cache triển khai, có thể cung cấp metadata về hit/miss/forwarding; cú pháp/giá trị tùy các cache thành phần. |
| `Via` | Dấu vết chuyển tiếp ở HTTP proxies, không phải chỉ báo cache hit tự thân. |

Đừng xem `X-Cache: HIT` hay header riêng của nhà cung cấp là chuẩn chung bắt buộc; dùng nó khi có tài liệu hệ thống cụ thể.

### 6.3. Redirect tới URL khác không phải route nội bộ

Một edge có thể trả:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://www.example.com/v1/catalog
Content-Length: 0
```

Client quyết định có theo redirect và phát request **mới** tới URL trong `Location`. Nếu origin đổi từ `api.example.com` sang `www.example.com`, có thể phải mở connection mới và xác thực hostname mới. Ngay cả khi CDN phục vụ cả hai hostname trên cùng IP, **không tự kết luận connection reuse hoặc coalescing luôn hợp lệ**.

**Internal rewrite/route:** proxy đổi đường upstream hoặc path trước khi forward **trong cùng chuỗi xử lý**; client không nhận một status redirect chỉ vì proxy chọn app khác.

**HTTP redirect:** client **nhận `3xx + Location`** và có thể tạo exchange mới. Quy tắc giữ/chuyển method phụ thuộc status:

- `307`/`308` giữ method/body theo ngữ nghĩa redirect.
- `303` thường khiến client dùng GET trong trường hợp liên quan.
- `301`/`302` có lịch sử chuyển POST thành GET ở một số client; không coi mọi redirect là tương đương.

Khi redirect sang origin khác, không forward `Authorization`/Cookie hoặc dữ liệu nhạy cảm sang đích mới một cách mù quáng.

### 6.4. Content negotiation có thể diễn ra tại edge hoặc origin

Client gửi `Accept: application/json` và `Accept-Encoding: gzip, br`. Proxy hoặc origin có thể chọn representation/coding phù hợp. Nếu edge nén response thay origin, phải cập nhật `Content-Encoding`, byte length/framing, cache variants và metadata có liên quan. HTTP/2/HTTP/3 **HPACK/QPACK nén headers** không giống content coding như gzip/br.

Nếu origin trả `406 Not Acceptable` vì không có representation đáp ứng `Accept`, đó là **HTTP response** chứ không phải bằng chứng network path hỏng. Tương tự, `415 Unsupported Media Type` liên quan nội dung request không được chấp nhận; proxy có thể kiểm tra và trả lỗi sớm nếu policy yêu cầu.
## 7. Request body và response body đi qua từng ranh giới

Intermediary L7 có thể đọc request **sớm từ headers**, quyết định có forward không, rồi gửi body theo một trong hai mô hình:

- **Buffering:** proxy đọc một phần hoặc toàn bộ body trước khi chuyển tiếp; giúp kiểm tra kích thước/chính sách, điều tiết upstream, nhưng tăng bộ nhớ/disk và latency.
- **Streaming:** proxy forward dữ liệu khi nhận; giúp giảm độ trễ và bộ nhớ với payload lớn, nhưng phải quản lý backpressure, hủy giữa chừng và lỗi upstream.

Hai mô hình không loại trừ nhau: proxy có thể buffer một lượng giới hạn rồi streaming, hoặc buffer requests nhưng stream responses.

### 7.1. Body không giữ nguyên ranh giới packet/chunk qua các hop

Giả sử client upload JSON trên HTTP/3:

```text
Client → Edge:
  QUIC stream #8: HEADERS, DATA, DATA, FIN

Edge → Gateway:
  HTTP/2 stream #13: HEADERS, DATA, END_STREAM

Gateway → App:
  HTTP/1.1 POST /v1/orders + Content-Length: N + N body bytes
```

Request vẫn có method/path/content semantics tương ứng, nhưng **`DATA` frames, stream IDs, QUIC packet numbers, TCP segments và ranh giới chunk không giữ nguyên**. Proxy có thể thay cách chia nhỏ khi truyền; app không được suy “một lần đọc = một message/chunk client gửi”.

Trong một hop HTTP/1.1, `Transfer-Encoding: chunked` giúp đánh dấu body khi độ dài chưa biết; trong HTTP/2/3, framing được quyết định bởi frames và stream end. Nếu proxy giải nén hoặc biến đổi content vì một chức năng được cho phép, nó phải xử lý lại `Content-Encoding` và `Content-Length`/stream termination tương ứng.

### 7.2. Backpressure có thể đi ngược qua các hop

Giả sử app đang ghi file lên ổ đĩa chậm:

1. App đọc request body chậm.
2. Flow control/socket buffering của gateway–app làm gateway khó đẩy dữ liệu tiếp.
3. Gateway giảm tốc đọc từ edge; edge có thể phải giữ buffer hoặc giảm tốc nhận từ client.
4. Cuối cùng client có thể bị chặn khi upload dù network từ client tới edge không có packet loss.

```mermaid
flowchart LR
    C["Client upload"] -->|"gửi nhanh"| E["Edge proxy"]
    E -->|"backpressure"| G["Gateway"]
    G -->|"app đọc chậm"| A["Application"]
    A --> D[("Disk / database")]
    A -. "áp lực tài nguyên" .-> G
    G -. "giảm tốc / buffer" .-> E
    E -. "giảm tốc gửi" .-> C
```

Đó là lý do phân tích **upload timeout** cần xem tốc độ đọc downstream, kích thước buffers, flow control, disk/DB và cấu hình proxy; không thể quy tất cả cho TCP connection đầu tiên.

### 7.3. Response có thể bị cắt sau khi client đã thấy status

Ví dụ:

```text
App → Gateway: 200 OK, Content-Length: 100000, gửi 40000 byte
App → Gateway: upstream connection reset
Gateway → Edge: đã forward headers 200 + 40000 byte
Edge → Client: nhận 200 nhưng body chỉ 40000/100000 byte
```

Nếu gateway đã chuyển **final response headers** cho client/edge, nó **không phải lúc nào cũng còn khả năng đổi status thành `502`** hợp lệ. Nó có thể phải đóng/reset downstream stream. Do đó:

- **`200 OK` không chứng minh đã nhận đủ body.**
- Lỗi thực tế có thể là **truncated response** hoặc stream reset, không phải HTTP status mới.
- Client phải đọc tới end marker phù hợp (`Content-Length`, chunked termination, `END_STREAM`, QUIC FIN) và kiểm tra độ dài nếu có.
- Chẩn đoán cần biết hop nào đã nhận/gửi bao nhiêu byte, upstream reset ở đâu.

Với streaming response như SSE, việc một response tồn tại lâu chưa hoàn tất là bình thường; phân biệt **luồng được thiết kế mở** với **response download hữu hạn bị cắt**.

### 7.4. `Expect: 100-continue` qua intermediaries

Một HTTP/1.1 client upload body lớn có thể gửi `Expect: 100-continue` và đợi `100 Continue` trước khi truyền body. Một proxy/gateway cũng có thể tham gia xử lý trạng thái 1xx tùy vai trò và quy tắc:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy / gateway
    participant O as Origin
    C->>P: POST headers + Expect: 100-continue
    P->>O: Forward headers nếu policy cho phép
    O-->>P: 100 Continue (có thể)
    P-->>C: 100 Continue theo cách xử lý phù hợp
    C->>P: Request body
    P->>O: Forward body
    O-->>P: 201 Created (final response)
    P-->>C: 201 Created
```

Đây là **một nhánh minh họa**, không phải mọi proxy đều forward `100` nguyên vẹn hoặc chỉ gửi `100` sau khi origin gửi. Một thành phần có thể từ chối sớm bằng `401`/`413` hoặc một final response khác. **`100` không phải kết quả nghiệp vụ**; client vẫn cần final response.

### 7.5. Trailers, informational responses và stream completion

HTTP/1.1 chunked có thể mang trailer fields sau chunk cuối; HTTP/2/3 dùng trailing HEADERS trong stream khi phù hợp. Intermediary có thể không hỗ trợ mọi trailer, hoặc có policy lọc các fields; **đừng thiết kế một quy trình an toàn dựa trên trailer chưa được toàn bộ chuỗi proxies hỗ trợ**.

`103 Early Hints` có thể đến trước final response, ví dụ edge hoặc origin muốn client preload tài nguyên liên quan. Khi client nhận `103`, nó **chưa hoàn tất HTTP exchange**. Tương tự, `100` không phải final response.

## 8. Lỗi ở hop nào: phân biệt status HTTP với lỗi kết nối

Một chuỗi nhiều trung gian tạo nhiều điểm có thể lỗi. Phải hỏi **lỗi xảy ra trước khi có HTTP response, hay một intermediary đã tạo final response?**

| Quan sát ở client | Tầng/hop cần điều tra | Không được kết luận vội |
| --- | --- | --- |
| DNS không tìm được `api.example.com` | Resolver, DNS cache, endpoint selection | Origin đã trả `404` |
| TLS handshake/certificate error với edge | Client–edge TLS/hostname/trust | App controller đã chạy |
| QUIC timeout nhưng HTTP/2 fallback hoạt động | Client–edge UDP/QUIC, firewall, network policy | Toàn bộ API đã hỏng |
| `407 Proxy Authentication Required` | Forward proxy và proxy credentials | Origin yêu cầu `401` |
| `400 Bad Request` khi gửi headers không hợp lệ | Parser của edge/gateway/app | Business service đã xử lý |
| `413 Content Too Large` | Request size limit tại edge/proxy/app | Body đã được app nhận đủ |
| `421 Misdirected Request` | Authority/routing/coalescing trên connection | URL luôn là 404 |
| `429 Too Many Requests` | Rate limit tại CDN/gateway/app | Bất kỳ request nào cũng nên retry ngay |
| `502 Bad Gateway` | Proxy/gateway có lỗi hoặc response upstream không hợp lệ | App nhất thiết tự trả `502` |
| `503 Service Unavailable` | Edge/gateway/origin overload, maintenance, không có healthy backend | Chắc chắn do code controller |
| `504 Gateway Timeout` | Một gateway chờ upstream vượt giới hạn | Client timeout không có HTTP response cũng là 504 |
| `200` rồi stream reset/body thiếu | Upstream/downstream truyền body hoặc framing | File/response đã hoàn chỉnh |
| `304 Not Modified` | Cache validation | HTTP transport thất bại |

**`502`, `503` và `504` có ngữ nghĩa khác nhau:**

- **`502 Bad Gateway`:** gateway/proxy nhận được một phản hồi không hợp lệ hoặc gặp vấn đề khi đóng vai gateway đối với upstream theo ngữ nghĩa HTTP.
- **`503 Service Unavailable`:** dịch vụ tạm thời không thể xử lý (quá tải/bảo trì hoặc lý do tương đương); có thể được một lớp proxy tạo khi không có upstream khả dụng.
- **`504 Gateway Timeout`:** gateway/proxy không nhận được phản hồi kịp thời từ upstream khi cần thiết.

Các triển khai có thể có cách ánh xạ lỗi upstream khác nhau; một upstream TCP reset có thể thành `502` nếu proxy chưa gửi headers, hoặc thành **downstream reset** nếu headers đã được forward. **Status ở client không chứng minh status ở origin giống hệt.**

### 8.1. Một timeout có thể xảy ra ở nhiều vị trí

```text
Client timeout:            10 giây
Edge → Gateway timeout:     8 giây
Gateway → App timeout:      5 giây
App → DB timeout:           3 giây
```

Các số liệu chỉ minh họa. Khi app–DB quá hạn, app có thể trả lỗi HTTP hoặc hủy request; gateway có thể tự timeout trước hoặc sau app; edge có thể trả `502`/`504`/`503` theo cấu hình; client cũng có thể dừng chờ **trước khi nhận bất kỳ response** nào.

Đừng suy mọi timeout là HTTP `504`. Nếu client-side deadline hết trước khi có response, **không có status HTTP do server tạo để đọc**. Khi proxy chủ động tạo `504`, đó mới là một HTTP response hợp lệ theo status.

### 8.2. Retry tại nhiều hop có thể làm tăng tải ngoài dự kiến

Giả sử:

- Client thử lại một GET tối đa **2 lần** sau lần gọi đầu.
- Edge được phép thử lại request upstream tối đa **2 lần** sau lần đầu.
- Gateway cũng thử upstream tối đa **2 lần** sau lần đầu.

Trong trường hợp xấu nhất của ví dụ này, một ý định GET ở client có thể tạo **3 × 3 × 3 = 27 nỗ lực upstream** nếu mỗi lớp thực hiện đầy đủ số lần thử của mình. Đây là một minh họa về **retry amplification** — không phải công thức cố định cho mọi hệ thống.

Chính sách production nên giới hạn **retry budget tổng, deadline, exponential backoff với jitter, số hop retry, loại lỗi và method**; không đơn giản bật retry ở mọi layer.

Với **POST/ PATCH thay đổi trạng thái**, rủi ro nghiêm trọng hơn:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant A as Application
    C->>G: POST /payments (Idempotency-Key: pay-42)
    G->>A: Forward POST
    A->>A: Có thể đã commit giao dịch
    A--xG: Mất response / upstream reset
    Note over G,C: Gateway không biết chắc request đã được xử lý
    G->>A: Retry chỉ nếu hợp đồng API cho phép
    A-->>G: Kết quả từ idempotency store nếu được hỗ trợ
    G-->>C: Response
```

**Thêm `Idempotency-Key` ở một hop không tự tạo “exactly once”.** Server cần triển khai kho khóa/cơ chế atomic, phạm vi/TTL, xử lý concurrent duplicate và định nghĩa khi request body khác nhau nhưng dùng cùng key. Một proxy cũng cần bảo đảm chính sách retry không trái hợp đồng API. Khi không có idempotency, có thể phải trả lỗi cho caller và cung cấp cách truy vấn trạng thái.

### 8.3. Một số mã không chuẩn của proxy

Một số reverse proxies ghi một mã **`499`** trong **access log nội bộ** để biểu thị client đóng connection trước khi server/proxy hoàn thành. Đây **không phải HTTP status chuẩn phổ quát** và cũng không nhất thiết được gửi tới client. Không dùng mã log riêng của nhà cung cấp như một quy tắc HTTP chung.

Tương tự, một số platform ghi status từ **upstream** và status gửi **downstream** ở hai trường log khác nhau. Luôn xem ngữ cảnh và tên trường trước khi kết luận server nào đã phát response.
## 9. Ranh giới tin cậy: dữ liệu nào đi qua proxy có thể sử dụng?

Mọi HTTP request đều có thể chứa dữ liệu do **client tự gửi**, do **intermediary đáng tin** thêm vào, hoặc do một hop khác tạo ra. Không nên xem một header có mặt trong application là bằng chứng rằng giá trị đó đã được xác thực.

### 9.1. Thiết lập trusted proxy boundary

Một mô hình điển hình:

```text
Internet client (untrusted)
  → Trusted ingress / edge (TLS endpoint, lọc headers không đáng tin)
  → Trusted gateway (bổ sung forwarding context theo chính sách)
  → Application (chỉ tin chuỗi proxies được cấu hình)
```

Quy tắc thực hành:

1. Xác định những proxy có thể tin cậy bằng địa chỉ/identity, route và cơ chế kiểm soát kết nối.
2. Tại **trust boundary đầu tiên**, xóa hoặc ghi đè các forwarded headers không đáng tin do client tự cung cấp.
3. Các hops sau phải tuân cùng chính sách append/overwrite, giới hạn độ dài và cú pháp.
4. Backend chỉ dùng `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto` và `X-Forwarded-Host` nếu đã xác minh đúng nguồn tin cậy.
5. Nếu edge xác thực người dùng và truyền identity cho app, cần xác thực **chính hop edge–app** và bảo vệ tính toàn vẹn của assertion; không chấp nhận một header `X-User-ID` tự khai từ Internet.

Không có quy tắc “địa chỉ đầu tiên trong `X-Forwarded-For` chắc chắn là client IP” phù hợp mọi kiến trúc. Cấu hình sai có thể khiến rate limit, audit và phân quyền bị ảnh hưởng bởi IP giả.

### 9.2. Bất nhất parsing giữa proxy và app

Các nhóm vấn đề cần phòng ngừa khi request đi qua nhiều HTTP parsers:

- **Message framing:** từ chối `Content-Length`/`Transfer-Encoding` mâu thuẫn, field duplicate bất thường hoặc cấu trúc bị parser của hai hop hiểu khác nhau.
- **Path normalization:** thống nhất percent-decoding, dấu gạch chéo, dot segments, Unicode và case sensitivity giữa edge, router và app.
- **Authority/hostname:** chỉ chấp nhận host/origin được phục vụ; không xây link hoặc chọn tenant từ chuỗi host chưa validate.
- **Content transformation:** nén/giải nén phải làm đồng bộ `Content-Encoding`, `Content-Length`, cache validators và giới hạn nội dung.
- **Protocol translation:** HTTP/1.1 hop-by-hop fields không được mang sang HTTP/2/3 như end-to-end fields; HTTP/2/3 frames bất hợp lệ không được diễn dịch lỏng lẻo thành request khác.
- **Resource limits:** giới hạn header size, body size, read timeout, JSON depth và số requests/streams hợp lý.

Sự khác biệt về framing có thể dẫn tới **request desynchronization/request smuggling**; đây là lý do cần parser nghiêm ngặt và cấu hình thống nhất, không phải lý do cố xử lý mọi message bất hợp lệ.

### 9.3. TLS và bí mật qua nhiều hops

TLS bảo vệ dữ liệu **trong phạm vi connection TLS đó**. Khi edge kết thúc HTTPS rồi forward HTTP plaintext tới backend, bảo mật trên client–edge không tự chứng minh dữ liệu được mã hóa trên edge–backend.

Cần xác định rõ:

- Hop nào dùng **TLS hoặc mTLS**, danh tính máy chủ/client, trust store và hostname validation.
- Thành phần nào có thể **đọc HTTP headers và body**.
- Proxy có log `Authorization`, `Cookie`, token, thông tin cá nhân hoặc payment data không.
- Credentials có được forward đúng nguồn nhận không, đặc biệt khi redirect hay route sang service khác.
- Khi certificate/key rotation, connection cũ có được draining theo policy cần thiết không.

`Content-Encoding: gzip` là **nén**, không phải mã hóa bảo mật. Nếu cần bí mật **ngay cả trước những intermediaries có quyền đọc HTTP**, phải cân nhắc thêm bảo vệ dữ liệu ở tầng ứng dụng.

### 9.4. CORS, WAF, auth và proxy auth khác nhau

**CORS** kiểm soát khi nào browser cho JavaScript đọc response cross-origin, không thay thế authentication/authorization trên server. **WAF** có thể chặn request tại edge; `403` từ WAF không chứng minh controller đã chạy. `407` liên quan quyền dùng forward proxy, khác `401` ở HTTP resource. Một gateway kiểm tra token hợp lệ không tự đảm bảo user có quyền với **đơn hàng cụ thể**; service vẫn cần authorization ở phạm vi nghiệp vụ.

## 10. Tracing và log: xác định hop nào tạo response

Một hệ thống nhiều trung gian nên có khả năng theo dõi một request logic qua **nhiều downstream/upstream exchanges**, kể cả cache hit, retry, redirect và timeout.

### 10.1. Những trường quan sát hữu ích

| Field hoặc nhóm metric | Đo điều gì? |
| --- | --- |
| Request ID, trace ID, span ID | Ghép events thuộc một lời gọi hoặc những downstream attempts liên quan |
| Method, route template, scheme, authority | Định vị API mà không cần log raw PII trong URL/query |
| Downstream protocol/ALPN | Client đến edge bằng `h3`, `h2` hay HTTP/1.1 |
| Upstream protocol/route | Edge gọi gateway/app bằng giao thức nào và instance nào |
| Downstream status | Status thực trả cho hop gọi |
| Upstream status | Status nhận từ hop kế tiếp khi có |
| Cache status | HIT, MISS, revalidation hoặc policy tương ứng |
| Connection lifecycle | New/reused, pool wait, stream ID khi có, FIN/RST/GOAWAY |
| Latency | Connect, upstream acquisition, headers/TTFB, body completion |
| Byte counts | Bao nhiêu body bytes đã đọc/gửi và có truncated stream không |
| Retry attempts | Có thử lại upstream không, số lần và lý do |

Đây là ý nghĩa cần ghi nhận, **không phải bộ tên field chuẩn bắt buộc** cho mọi gateway.

Ví dụ: edge dùng cached representation nhưng phải revalidate với origin:

```text
edge downstream_status=200 cache=REVALIDATED
origin upstream_status=304 etag="catalog-v7"
```

**`200` ở client và `304` ở origin không mâu thuẫn**: edge dùng cached content sau revalidation rồi trả full representation cho client.

### 10.2. `traceparent` không phải bằng chứng authentication

Các services có thể truyền `traceparent`/`tracestate` để nối spans, nhưng trace IDs từ client là **input không tin cậy**. Hãy kiểm tra format/size, quyết định trust boundary và có thể tạo trace context mới khi cần. `baggage` không nên chứa secrets hoặc thông tin người dùng không phù hợp với chính sách.

Correlation ID hỗ trợ debug, nhưng **không thay thế identity của user, certificate hoặc API authorization**. Một retry, cache revalidation hoặc fan-out có thể tạo nhiều spans; không kỳ vọng mỗi request người dùng tương ứng chính xác một upstream request.

### 10.3. Hai timeline minh họa

**Cache HIT:**

```text
Client  t=0ms    GET /v1/catalog
Edge    t=10ms   ingress h3
Edge    t=11ms   cache=HIT
Edge    t=23ms   response 200 + cached body
Client  t=27ms   body complete
Gateway          không có exchange mới
App              không có request mới
```

**Cache MISS, các connection độc lập:**

```text
Edge      ingress=h3, downstream_connection=QUIC-1
Edge      cache=MISS, upstream_protocol=h2
Gateway   ingress=h2, upstream_protocol=http/1.1
App       route=GET /v1/catalog, return status=200
Gateway   upstream_status=200, downstream_status=200
Edge      upstream_status=200, downstream_status=200
Client    status=200, body complete
```

Các dấu thời gian có thể dùng clock/baseline khác nhau. Khi so latency giữa hops cần log/trace được tương quan và phân biệt mốc **tích lũy** với thời lượng **từng chặng**, tránh cộng các thời gian bị chồng lấp.

### 10.4. Khi client nhận `504`, tìm nguyên nhân theo thứ tự

1. Client ghi **response status/headers**, URL cuối, request ID và thời gian chờ.
2. Edge có thấy request không? Nó **tự tạo `504`** hay nhận upstream response?
3. Gateway chọn upstream nào, có connect/read timeout, pool wait hoặc reset không?
4. App có parse và route request không; service có gọi DB/payment gateway chậm không?
5. Nếu request có thay đổi trạng thái, app đã commit chưa, dù client đã timeout?
6. Response đã gửi tới đâu; có downstream reset sau khi headers được forward không?

Đừng suy `504` chắc chắn có trong log của origin. Một gateway có thể tạo `504` mà app chỉ nhìn thấy request đang chạy hoặc không nhìn thấy gì.
## 11. Thực hành với curl: nhìn ra proxy, redirect và các hop

Dùng `curl` để quan sát request headers, response headers, HTTP version và dấu vết proxy. Các ví dụ dùng `example.com` làm tên miền tài liệu; HTTP version, chính sách cache và headers thực tế có thể thay đổi tùy thời điểm, mạng và server. **Không nên kết luận đường đi bên trong CDN chỉ từ một kết quả curl**.

### 11.1. Quan sát request–response trực tiếp

**Linux/macOS:**

```bash
# Verbose: kết nối, TLS/ALPN, request và response headers
curl -v https://example.com/

# Xem final status, protocol, remote endpoint và mốc thời gian
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} remote_ip=%{remote_ip} remote_port=%{remote_port} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -v https://example.com/

curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} remote_ip=%{remote_ip} remote_port=%{remote_port} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' https://example.com/
```

Đọc output theo thứ tự:

1. Xem có **proxy environment/config** được dùng không; khi có proxy, `remote_ip` có thể là IP proxy.
2. Đọc thông tin **DNS/connect**, TLS handshake và ALPN. `HTTP/2` hoặc `HTTP/3` trong output dễ đọc không phải raw status-line trên wire.
3. Xác định **final response status** và các headers như `Via`, `Age`, `Cache-Control`, `Location`, `Cache-Status` nếu chúng có.
4. Xem **body đã truyền hoàn tất chưa**; `curl` có thể hiển thị HTTP status nhưng exit code khác 0 khi network/stream lỗi.
5. `time_connect`, `time_starttransfer` và `time_total` là **mốc tích lũy** theo định nghĩa curl, không phải ba số liệu độc lập để cộng lại.

**Không suy HTTPS luôn dùng TCP**: HTTP/3, nếu client và endpoint hỗ trợ, dùng QUIC/UDP. Nếu muốn quan sát HTTP/3 cần bản build curl có HTTP3 và server hỗ trợ; dùng `curl --version` và verbose log để xác minh.

### 11.2. Thử forward proxy khi có một proxy lab

Các ví dụ sau giả định bạn **đã vận hành một HTTP forward proxy hợp lệ tại `127.0.0.1:3128`**. Nếu không có proxy local, kết nối thất bại là kết quả đúng; không suy domain public gặp vấn đề.

```bash
# HTTPS qua HTTP forward proxy; curl thường dùng CONNECT tunnel
curl -v --proxy http://127.0.0.1:3128 https://example.com/

# HTTP request đi qua proxy; so sánh request-target trong verbose log
curl -v --proxy http://127.0.0.1:3128 http://example.com/
```

Khi thử HTTPS qua HTTP/1.1 forward proxy thuần:

- Client trước tiên kết nối tới **proxy**.
- Client gửi `CONNECT example.com:443`.
- Proxy có thể trả `200 Connection Established` nếu mở được tunnel.
- Sau đó client trao đổi TLS và gửi GET **bên trong tunnel**.
- HTTP status `200` của CONNECT **khác** HTTP status của GET.

Khi proxy yêu cầu xác thực, có thể gặp `407 Proxy Authentication Required`. **Không đưa proxy password, bearer token hoặc cookie vào command line/log có thể bị người khác đọc**. Chỉ thử proxy/endpoint mà bạn được phép truy cập.

Để so sánh trực tiếp và có proxy, kiểm tra cấu hình `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` hoặc policy của môi trường. Khi được phép bỏ qua proxy, curl có tùy chọn `--noproxy` để lựa chọn bypass theo hostname; đừng dùng bypass nhằm vượt kiểm soát an ninh của tổ chức.

### 11.3. Phân biệt redirect và một lần proxy forwarding

```bash
# Quan sát response đầu, không tự theo redirect
curl -v https://example.com/

# Tự theo redirect theo chính sách curl, quan sát các hop HTTP mới
curl -v -L --max-redirs 5 https://example.com/

# In URL cuối và số redirect
curl -sS -L --max-redirs 5 -o /dev/null \
  -w 'status=%{http_code} final_url=%{url_effective} redirects=%{num_redirects}\n' \
  https://example.com/
```

**`-L` cho phép curl follow redirects**; không nên tự động dùng trên request thay đổi trạng thái nếu chưa hiểu method/body và chính sách `301`/`302`/`303`/`307`/`308`. Nếu có redirect sang origin khác, hãy kiểm tra credentials và cookie policies của client để tránh chuyển bí mật sai đích.

Khi proxy **rewrite path nội bộ** hoặc chuyển request tới app khác mà không gửi `3xx + Location`, curl **không thấy một HTTP redirect mới**, dù chuỗi hop nội bộ đã thay đổi.

### 11.4. Quan sát cache và conditional requests

Khi endpoint được phép kiểm thử và công bố ETag, có thể thử:

```bash
# Xem cache metadata/ETag; response có thể khác theo môi trường
curl -i https://example.com/

# Ví dụ gửi conditional request với ETag giả định
curl -i -H 'If-None-Match: "catalog-v7"' https://example.com/
```

ETag trong ví dụ **chỉ minh họa**; không kỳ vọng `example.com` trả `304`. Để lab đúng, sử dụng ETag **thực tế mà server trả về**, với endpoint có policy cho phép revalidation. Nếu có cache/CDN, đừng chỉ đọc `Age` hoặc một header `X-Cache` để kết luận origin đã được gọi; đối chiếu cache log và origin trace.

### 11.5. Lưu ý khi dùng verbose hoặc packet capture

- `curl -v` có thể tiết lộ `Authorization`, `Cookie`, query có PII, proxy credentials và endpoint nội bộ; **ẩn dữ liệu nhạy cảm trước khi chia sẻ**.
- Với HTTPS qua một CONNECT tunnel không bị TLS interception, proxy nhìn thấy CONNECT endpoint nhưng không tự đọc được nội dung HTTPS đã mã hóa.
- Với HTTP/2/3, curl hiển thị nội dung HTTP dễ đọc; raw frames/QUIC packets **không phải** những dòng status/header text như HTTP/1.1.
- Capture ở máy client có thể chỉ thấy connection **client–edge**; để hiểu hop edge–gateway, cần telemetry/capture ở edge hoặc upstream tương ứng và quyền truy cập hợp pháp.
- **Không thấy một request ở origin** có thể vì cache hit, WAF block, lỗi trước hop đó, sampling/mất log hoặc route khác; cần thêm bằng chứng.
## 12. Thực hành Java HttpClient: proxy và redirect không phải một việc

Java 11+ có `java.net.http.HttpClient` với HTTP/1.1 và HTTP/2. Ví dụ sau ghi **status, HTTP version, URI cuối, Via, Age** và lịch sử redirects mà client theo. Nó không tự cho biết CDN đã dùng transport nào ở các hop nội bộ.

### 12.1. Dùng một HttpClient và theo redirect có kiểm soát

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class MultiHopHttpClientDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .version(HttpClient.Version.HTTP_2)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/"))
                .timeout(Duration.ofSeconds(15))
                .header("Accept", "text/html")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Final URI: " + response.uri());
        System.out.println("HTTP version: " + response.version());
        System.out.println("Final status: " + response.statusCode());
        System.out.println("Via: " +
                response.headers().firstValue("Via").orElse("(none)"));
        System.out.println("Age: " +
                response.headers().firstValue("Age").orElse("(none)"));

        HttpResponse<?> previous =
                response.previousResponse().orElse(null);
        while (previous != null) {
            System.out.println("Redirect hop: "
                    + previous.statusCode() + " " + previous.uri());
            previous = previous.previousResponse().orElse(null);
        }
    }
}
```

**Diễn giải:**

- `followRedirects(NORMAL)` chọn chính sách Java HttpClient để theo một số redirects; redirect là **HTTP exchange mới**, không phải một hop proxy nội bộ.
- `response.uri()` là URI liên quan response cuối; `previousResponse()` có thể giúp xem các response trước trong chuỗi redirect.
- `version(HTTP_2)` là ưu tiên HTTP/2, không bảo đảm server sử dụng h2; xem `response.version()`.
- `Via` và `Age` có thể không tồn tại; **vắng mặt không chứng minh không có proxy/cache**.
- `BodyHandlers.ofString()` đọc hết body trong trường hợp thành công và phù hợp body nhỏ; file lớn nên dùng file/streaming handler.
- Java HttpClient trong ví dụ không phải công cụ nhìn xuyên qua TLS-terminating CDN để biết edge–gateway dùng h2 hay h1. Muốn thấy hop đó cần logs hoặc trace từ edge/gateway.

### 12.2. Cấu hình một forward proxy để thử nghiệm

**Chỉ khi bạn đang vận hành HTTP forward proxy tại `127.0.0.1:3128`** và được phép dùng nó, đoạn snippet sau tạo client đi qua proxy:

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;

HttpClient viaProxy = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("127.0.0.1", 3128)))
        .version(HttpClient.Version.HTTP_2)
        .build();
```

Đây là **snippet** được đặt trong một phạm vi Java hợp lệ, không phải class độc lập. Nó không khởi chạy proxy và không cung cấp credentials. Khi gọi HTTPS URL qua HTTP proxy, client thường cần một **CONNECT tunnel**; nếu proxy không có thật hoặc từ chối, việc kết nối sẽ thất bại.

**Không tự tắt TLS certificate verification chỉ để thử proxy**. Với môi trường có proxy bắt buộc, dùng chính sách/`ProxySelector` do hệ thống quản trị cung cấp và không bypass kiểm soát truy cập.

### 12.3. Lỗi proxy có thể là HTTP response hoặc exception

Khi forward proxy trả `407` hoặc gateway trả `503`, Java HTTP client có thể có `HttpResponse` chứa status. Ngược lại, không phân giải được proxy, kết nối bị từ chối, CONNECT không thành công hoặc TLS error có thể tạo exception; **không được tự gán mọi exception thành HTTP `500`**.

## 13. Case study: cùng một URL, các kết quả khác nhau tại các hop

Xét kiến trúc giả định:

```text
Client
  └─ HTTPS/h3 → CDN edge + WAF
       └─ HTTPS/h2 → API gateway
            └─ HTTP/1.1 → Order service
                 └─ Database
```

### 13.1. Case A — Cache hit tại edge

Giả sử `GET /v1/catalog` là tài nguyên công khai, được cấu hình cache phù hợp. Client gọi:

```text
Client: GET /v1/catalog, h3
CDN edge: cache HIT, response 200 + cached JSON
Gateway: không có exchange mới
Application: không có request mới tương ứng
```

**Kết luận:** Client nhận `200` dù app không thấy request mới là điều có thể đúng. Không suy một endpoint chứa dữ liệu khách hàng được phép shared-cache; cache policy phải xét `Cache-Control`, `Vary`, authentication và phạm vi bảo mật.

### 13.2. Case B — Cache miss; edge đổi giao thức

Edge không có cached response, nên forward:

```mermaid
sequenceDiagram
    participant C as Client h3
    participant E as CDN edge
    participant G as Gateway h2
    participant A as App HTTP/1.1
    C->>E: GET /v1/catalog
    E->>E: Cache MISS
    E->>G: h2 HEADERS: GET /v1/catalog
    G->>A: HTTP/1.1 GET /v1/catalog
    A-->>G: HTTP/1.1 200 + JSON
    G-->>E: h2 :status 200 + DATA
    E-->>C: h3 :status 200 + DATA
    Note over C,A: Không tồn tại một TCP socket từ client tới app
```

**Kết luận:** Client quan sát `h3` không nghĩa app hỗ trợ h3; gateway có thể dùng h1. Ba exchanges trên một connection QUIC client–edge không đồng nghĩa chúng sử dụng cùng upstream TCP socket tại gateway–app.

### 13.3. Case C — POST đã commit nhưng gateway timeout

```text
Client → Edge:       POST /v1/orders, request ID=req-42
Edge → Gateway:      Forward POST
Gateway → App:       Forward POST
App → Database:      COMMIT order #43
Gateway:             Đợi app response quá hạn
Gateway → Edge:      504 Gateway Timeout
Edge → Client:       504 Gateway Timeout
```

**Kết luận:**

1. `504` do gateway tạo không chứng minh app đã rollback hoặc tự tạo cùng status.
2. POST có thể đã hoàn thành thay đổi trạng thái trước khi client nhận `504`.
3. Retry cần idempotency contract hoặc truy vấn trạng thái nghiệp vụ, không chỉ dựa vào lỗi transport.
4. Phải tra request ID/trace qua gateway và app để tìm mốc commit.
5. Nếu headers `200` đã được forward rồi mới xảy ra lỗi, downstream có thể chỉ nhận **truncated response/reset** thay vì `504` mới.

### 13.4. Case D — App tạo redirect sang HTTP do trusted proxy sai

Client gọi `https://shop.example.com/login`. Edge kết thúc TLS rồi gọi app bằng HTTP nội bộ. App suy scheme public từ kết nối nội bộ và trả:

```http
HTTP/1.1 302 Found
Location: http://shop.example.com/login
Content-Length: 0
```

**Kết luận:** Đây có thể là lỗi cấu hình public origin/trusted forwarded scheme. Cần cấu hình proxy và framework để dùng **thông tin từ trust boundary được kiểm soát**, không tin vô điều kiện `X-Forwarded-Proto` do client bất kỳ tự cung cấp.
## 14. Câu hỏi tự kiểm tra

### Câu 1. “Client gọi HTTPS nên chắc chắn TCP/TLS connection kéo dài đến application server.”

**Đáp án:** Sai. HTTP/3 có thể dùng **QUIC/UDP** tại client–edge; reverse proxy có thể kết thúc TLS và dùng **một connection khác** đến gateway/app. Trong mô hình nhiều hop L7, mỗi hop có TLS, transport và HTTP version riêng. TLS client–edge không tự chứng minh TLS end-to-end đến app.

### Câu 2. “Client thấy `HTTP/3 200` nghĩa là database và application đều hiểu HTTP/3.”

**Đáp án:** Sai. Client chỉ quan sát HTTP version trên hop mà client trực tiếp trao đổi. Edge có thể nói HTTP/3 với client, HTTP/2 với gateway và HTTP/1.1 với app. Database không phải một HTTP hop bắt buộc.

### Câu 3. “Proxy gửi `200 Connection Established` cho CONNECT, vậy GET bên trong HTTPS đã thành công.”

**Đáp án:** Sai. `200` của CONNECT chỉ nói **tunnel được thiết lập**; sau đó còn TLS handshake và HTTP request–response qua tunnel. GET có thể trả `404`, `503` hoặc lỗi khác, hoặc TLS có thể thất bại.

### Câu 4. “Backend thấy `X-Forwarded-For: 1.2.3.4`, vậy chắc chắn client thật dùng IP đó.”

**Đáp án:** Sai. Header có thể bị client giả. Chỉ diễn giải forwarded headers theo **trusted proxy configuration**; ingress cần xóa/ghi đè hoặc chuẩn hóa dữ liệu từ vùng không đáng tin.

### Câu 5. “CDN trả `200` trong khi origin trả `304` là lỗi gateway.”

**Đáp án:** Không nhất thiết. CDN có thể revalidate bằng `If-None-Match`, nhận `304 Not Modified` rồi gửi cached representation đầy đủ cho client với `200 OK`. Cần xem cache key, validators và log từng hop.

### Câu 6. “Gateway timeout là HTTP `504` do application đã tạo.”

**Đáp án:** Sai. `504 Gateway Timeout` thường do **một thành phần gateway/proxy** tạo khi upstream không phản hồi đúng hạn. Application có thể vẫn đang xử lý hoặc đã commit. Ngược lại, client timeout trước khi có response có thể **không có HTTP status** nào.

### Câu 7. “Có thể forward nguyên `Transfer-Encoding: chunked` từ HTTP/1.1 sang HTTP/2.”

**Đáp án:** Sai. Proxy L7 phải parse chunked framing, lấy content bytes rồi tạo HTTP/2 `DATA` frames và stream termination phù hợp. `Transfer-Encoding: chunked` không được gửi như header HTTP/2 thông thường.

### Câu 8. “Proxy `Connection: close` đồng nghĩa mọi kết nối trong chuỗi client–edge–app phải đóng.”

**Đáp án:** Sai. `Connection: close` trong HTTP/1.1 áp dụng cho **kết nối/hop tương ứng**, không bắt buộc đóng mọi downstream/upstream connections khác. HTTP/2/3 dùng cơ chế GOAWAY, stream reset hoặc connection close riêng.

### Câu 9. “`307 Temporary Redirect` và internal path rewrite là một việc.”

**Đáp án:** Sai. HTTP redirect trả `3xx + Location` để **client có thể gửi request mới**. Internal rewrite thay đổi cách proxy route request **mà không bắt buộc client nhận một redirect response**. Quy tắc method/body khi follow redirect phụ thuộc mã status.

### Câu 10. “Client nhận `200 OK` thì response chắc chắn đầy đủ.”

**Đáp án:** Sai. Có thể đã nhận headers nhưng body bị ngắt giữa chừng. Client cần đọc tới **message/stream end hợp lệ**, kiểm tra Content-Length khi có và xử lý transport errors. Nếu headers đã forward, gateway không phải lúc nào cũng đổi status được sau khi body lỗi.

### Câu 11. “POST bị reset ở gateway nghĩa là server chắc chắn chưa xử lý gì, nên retry tùy ý.”

**Đáp án:** Sai. App có thể đã commit nhưng response không quay về được. Với POST/PATCH, retry cần **idempotency contract được server hỗ trợ**, transaction ID hoặc endpoint truy vấn trạng thái; bật retry ở nhiều tầng còn có thể gây **retry amplification**.

### Câu 12. “Chỉ nhìn thấy một `Via` header là đủ chứng minh toàn bộ chuỗi hop và danh tính mọi proxy.”

**Đáp án:** Sai. `Via` hỗ trợ đọc đường đi HTTP nhưng không phải bằng chứng bảo mật tuyệt đối hoặc bản kê đầy đủ mọi thiết bị L4/L7. Cần kết hợp log/tracing từ những thành phần được phép quan sát.

## 15. Checklist đọc request–response nhiều trung gian

Khi một API có lỗi hoặc chậm, hãy phân tích theo thứ tự:

1. **URL/origin:** scheme, host, port, method, path/query của request đầu; có redirect hoặc rewrite nào không?
2. **Client network path:** DNS, proxy đã cấu hình, TLS tunnel, HTTP version, remote IP có phải proxy/CDN không?
3. **Các hop L4/L7:** thành phần nào là TCP proxy, TLS passthrough, TLS termination, HTTP reverse proxy hoặc CDN cache?
4. **Ranh giới connection:** mỗi hop có TCP hay QUIC, TLS/mTLS, ALPN, connection reuse/idle timeout/GOAWAY riêng không?
5. **Authority và trust:** `Host`/`:authority`, SNI, `Forwarded`/`X-Forwarded-*` có được xác thực theo nguồn proxy đáng tin không?
6. **Request framing:** header/body đã được parse đúng? `Content-Length`/`Transfer-Encoding` có bất nhất? HTTP/2/3 được chuyển đổi an toàn không?
7. **Cache và policy:** cache HIT/MISS/revalidation, WAF block, authentication, rate limit hoặc redirect có cắt ngắn/đổi hành trình không?
8. **Origin reachability:** gateway đã forward chưa? Upstream instance nào nhận được, handler/service/DB có thực thi không?
9. **Nguồn status:** downstream status khác upstream status không? `407`, `421`, `502`, `503`, `504` do ai tạo?
10. **Response completion:** client đã nhận đủ body hay chỉ thấy headers? Có reset, Content-Length mismatch hoặc stream bị hủy không?
11. **Retries:** những hop nào retry, method nào, deadline/backoff/idempotency có hợp lệ và thống nhất không?
12. **Dấu vết:** request ID/trace ID, connection/protocol, byte counts, thời gian từng hop và log đã ẩn dữ liệu nhạy cảm chưa?

Đừng sửa timeout, retry hay cache policy chỉ dựa trên một HTTP status từ client. Thường cần biết **status được tạo ở đâu**, upstream request đã tới đâu và **connection nào thực sự bị lỗi**.

## 16. Những điều cần nhớ

1. **Một URL không đồng nghĩa một kết nối xuyên suốt.** Client có thể nói HTTP/3 với CDN, CDN nói HTTP/2 với gateway và gateway nói HTTP/1.1 với app.
2. **Forward proxy và reverse proxy khác vai trò.** HTTPS qua CONNECT tunnel thuần khác TLS-terminating proxy có quyền đọc HTTP content.
3. **TLS bảo vệ theo phạm vi từng connection.** TLS termination và re-encryption tạo các ranh giới bảo mật độc lập; SNI, IP và HTTP authority không thay thế nhau.
4. **Hop-by-hop fields không được chuyển tiếp như end-to-end fields.** `Connection`, `Transfer-Encoding`, chunked framing và h2/h3 binary framing đòi hỏi chuyển đổi đúng quy tắc.
5. **Forwarded headers chỉ đáng tin theo trust boundary.** Một `X-Forwarded-For`, `X-Forwarded-Proto` hoặc `X-Forwarded-Host` tự nó không xác thực client IP, scheme hoặc hostname.
6. **Cache, WAF, gateway và redirect thay đổi hành trình request.** CDN cache hit có thể không gọi origin; `304` từ upstream có thể dẫn tới `200` xuống client; redirect tạo request mới.
7. **Response và connection lifetime khác nhau trên từng hop.** Client nhận status chưa chắc đã đọc hết body; upstream reset sau headers có thể tạo truncated response thay vì status lỗi mới.
8. **HTTP status và transport failure cần phân biệt.** `407` thuộc proxy auth, `421` có thể liên quan authority, `502`/`503`/`504` thường có vai trò gateway, còn TLS/QUIC/connect errors có thể chưa có HTTP response.
9. **Retry xuyên nhiều trung gian phải có ngân sách và idempotency.** Một POST timeout không chứng minh backend chưa commit.
10. **Đọc trace theo từng hop** — protocol, connection, upstream/downstream status, cache, bytes và request ID — mới xác định được nơi cần sửa.

Khi đã phân biệt **HTTP exchange logic**, **các intermediary**, **trust boundary** và **từng TCP/QUIC connection độc lập**, bạn sẽ giải thích đúng vì sao client nhận một response khác origin, vì sao cùng URL có thể qua nhiều HTTP versions, và cách chẩn đoán cache, redirect, content negotiation hoặc lỗi truyền tải mà không đánh đồng chúng với một kết nối client–server duy nhất.
