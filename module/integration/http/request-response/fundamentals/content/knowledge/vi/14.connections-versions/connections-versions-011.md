# ALPN, Alt-Svc và cách nhận biết phiên bản thực tế được dùng

Cùng một URL `https://api.example.test/v1/products/42`, trình duyệt có thể dùng **HTTP/1.1**, **HTTP/2** hoặc **HTTP/3** tùy khả năng của client, endpoint, transport và chính sách kết nối. Một lượt tải có thể hiện `h2` trong DevTools; lượt khác hiện `h3`; Java origin phía sau CDN lại log `HTTP/1.1`. Ba kết quả ấy **có thể đồng thời đúng** vì phiên bản HTTP được lựa chọn **trên từng chặng**, không được suy trực tiếp từ URL, port hoặc mã trạng thái.

Để trả lời “phiên bản thực tế là gì?”, cần phân biệt ba câu hỏi:

1. **ALPN (*Application-Layer Protocol Negotiation*)**: trong TLS handshake, các endpoint đã **chọn application protocol** nào cho connection, ví dụ `h2`, `http/1.1` hay `h3` trong ngữ cảnh QUIC?
2. **Alt-Svc (*Alternative Services*)**: origin có **quảng bá một dịch vụ thay thế** mà client *có thể* sử dụng cho request sau, ví dụ HTTP/3 qua UDP 443, không?
3. **Version actually used**: request cụ thể thực sự được truyền bằng protocol nào **trên hop đang đo**, sau thương lượng, fallback, cache, proxy và connection reuse?

**ALPN chọn giao thức trên một kết nối; Alt-Svc là thông tin khám phá một nơi kết nối khác; version thực tế phải được xác nhận bằng công cụ và logs.** Không có bất kỳ HTTP header thông thường nào biến một TCP connection đã mở thành QUIC.

Bài thuộc chương **Kết nối và phiên bản**, trong module **HTTP request–response fundamentals**. Ta sẽ kết nối khái niệm discovery/negotiation với URL, method, status code, header, body, cache, redirect, content negotiation và lỗi truyền tải để đọc đúng hành trình client–server.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích ALPN là **TLS extension**, khác HTTP request header và khác **SNI**.
2. Đọc ALPN identifiers `http/1.1`, `h2`, `h3`, phân biệt chúng với log `HTTP/1.1`/`HTTP/2`/`HTTP/3`.
3. So sánh `h2` qua **TLS/TCP** với `h3` qua **QUIC/TLS 1.3/UDP**.
4. Giải thích `h2c` cleartext và vì sao `Upgrade: h2c` không phải cách bật HTTP/3.
5. Phân tích `Alt-Svc: h3=":443"; ma=86400`, alternative hostname/port và `clear`.
6. Phân biệt **advertised**, **offered**, **selected**, **used**; không lấy một tín hiệu làm bằng chứng cho tín hiệu khác.
7. Phân biệt Alt-Svc với HTTP `3xx Location` redirect, DNS HTTPS/SVCB records và HTTP cache.
8. Hiểu yêu cầu bảo mật **authority/certificate validation** khi dùng alternative service.
9. Chẩn đoán sự khác nhau giữa client–CDN, CDN–gateway và gateway–origin.
10. Quan sát version bằng `curl`, `openssl s_client`, Java 17 `HttpClient`, DevTools và gateway logs.
11. Tách lỗi **TLS/ALPN/QUIC handshake** khỏi HTTP `421`, `502`, `504` và response body bị cắt.
12. Giữ đúng HTTP semantics, đặc biệt **cache, redirect, content negotiation và idempotency khi retry**.

## 2. HTTP semantics không đổi khi giao thức truyền thay đổi

Xét tài nguyên:

```text
URL:
https://api.example.test:8443/v1/products/42?locale=vi

Scheme:    https
Authority: api.example.test:8443
Path:      /v1/products/42
Query:     locale=vi
Method:    GET
```

Request dễ đọc ở HTTP/1.1:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test:8443
Accept: application/json
Accept-Language: vi

```

Thông tin request **tương đương về ngữ nghĩa**, dưới dạng đã giải mã ở HTTP/2/3:

```text
:method         GET
:scheme         https
:authority      api.example.test:8443
:path           /v1/products/42?locale=vi
accept          application/json
accept-language vi
```

Response tương đương:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "p42-v7"
Vary: Accept-Language

{"id":42}
```

Ở HTTP/2/3, status được biểu diễn qua `:status=200`, field section được HPACK/QPACK mã hóa và body đi qua DATA frames. Nhưng **method, target resource, status, representation và cache semantics không đổi**.

| Câu hỏi | Cách kiểm tra đúng |
| --- | --- |
| URL là HTTPS? | `https://` scheme |
| HTTP version trên chặng client? | Actual negotiated/observed version |
| Server đã trả thành công? | HTTP status và **body hoàn chỉnh** |
| Dữ liệu thuộc bản tiếng Việt? | `Accept-Language`, `Content-Language`, `Vary` |
| Body có bị nén? | `Content-Encoding`, không phải ALPN |
| Có thể tái sử dụng cache? | `Cache-Control`, `ETag`, `Vary` |
| Server quảng bá khả năng HTTP/3? | `Alt-Svc` hoặc discovery tương ứng |
| Request đã thật sự dùng HTTP/3? | QUIC/TLS ALPN `h3` và version thực của hop |

**Đừng nhìn `https://`, port 443 hoặc response body JSON để suy ra HTTP/3.**

## 3. Ba nhánh giao thức: h1, h2 và h3

```mermaid
flowchart TB
    A["Client có HTTPS URL"] --> B{"Transport/protocol được chọn"}
    B --> T["TCP connection"]
    T --> TL["TLS handshake, ALPN: h2 hoặc http/1.1"]
    TL --> H2["HTTP/2 binary frames trên TLS/TCP"]
    TL --> H1["HTTP/1.1 text message trên TLS/TCP"]
    B --> Q["QUIC connection qua UDP"]
    Q --> QT["TLS 1.3 tích hợp, ALPN h3"]
    QT --> H3["HTTP/3 HEADERS/DATA trên QUIC streams"]
```

- **HTTP/1.1 + HTTPS:** TCP + TLS, HTTP/1.x request/status lines.
- **HTTP/2 + HTTPS:** TCP + TLS, ALPN thường `h2`, binary frames và HPACK.
- **HTTP/3:** QUIC trên UDP, TLS 1.3 tích hợp, ALPN `h3`, HTTP/3 frames/QPACK.
- Hai transport **TCP và QUIC/UDP** không dùng chung một byte-stream connection.
- Một client có thể giữ nhiều connections và có policy fallback/coalescing khác nhau.

### 3.1. Cột phân biệt các tín hiệu

| Thông tin | Tầng | Ý nghĩa | Không chứng minh |
| --- | --- | --- | --- |
| `https` | URI | Origin dùng HTTPS | h2 hay h3 |
| DNS A/AAAA | DNS | Địa chỉ IP cho hostname | Actual HTTP version |
| TLS SNI | TLS | Tên server yêu cầu cho TLS context | Method/path/status |
| **ALPN** | TLS handshake | Giao thức ứng dụng được chọn | URL target hoặc endpoint upstream |
| **Alt-Svc** | HTTP response | Alternative service được quảng bá | Request hiện tại dùng alternative |
| `Host` / `:authority` | HTTP | Target authority | IP peer, user identity |
| QUIC version | QUIC transport | Phiên bản transport | ALPN hay HTTP status |
| `:status=200` | HTTP response | Thành công theo semantics | Body đã đến đủ hoặc h3 |
| Request/trace ID | Observability | Correlation | TLS session/stream ID |

## 4. ALPN: TLS extension thương lượng ứng dụng

**Application-Layer Protocol Negotiation**, chuẩn hóa ở **RFC 7301**, giúp hai endpoint có TLS xác định **giao thức ứng dụng** trước khi bắt đầu trao đổi dữ liệu ở application layer.

Một client có thể gửi danh sách ALPN protocols trong **TLS ClientHello**. Server chọn một protocol phù hợp. Trong trường hợp không có protocol phù hợp theo quy tắc/ngữ cảnh, handshake có thể thất bại (ví dụ TLS alert `no_application_protocol`).

### 4.1. Handshake TLS/TCP với HTTP/2

```mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant S as HTTPS Server

    C->>S: TCP connect
    C->>S: TLS ClientHello: SNI=api.example.test, ALPN=[h2,http/1.1]
    Note over S: Chọn protocol ứng dụng chung phù hợp
    S-->>C: TLS handshake: ALPN selected h2
    Note over C,S: Kiểm tra certificate + hoàn tất TLS
    C->>S: HTTP/2 connection preface/SETTINGS
    C->>S: Stream 1 HEADERS: GET /v1/products/42
    S-->>C: Stream 1 HEADERS :status=200 + DATA
```

Sơ đồ không nhằm cố định vị trí bytes TLS. **Trong TLS 1.3, lựa chọn ALPN được truyền qua EncryptedExtensions**, không nên tuyên bố nó luôn nằm trong ServerHello theo cách mô tả chung cho mọi TLS version.

### 4.2. Offered không bằng selected

```text
Client offers:
  h2
  http/1.1

Server selects:
  http/1.1

Actual application protocol on this TLS/TCP connection:
  HTTP/1.1
```

Một log “client offered h2” **không đủ** để kết luận server đã chọn HTTP/2. Phải xem **selected protocol** và request được giải mã như thế nào trên connection.

Không có yêu cầu chung server phải chọn token đầu tiên trong danh sách client đưa ra; lựa chọn phụ thuộc khả năng và policy.

### 4.3. Không có ALPN chung

Nếu không thể chọn application protocol phù hợp, TLS handshake có thể thất bại. **Không mặc định** rằng mọi trường hợp ALPN mismatch tự fallback về HTTP/1.1; việc fallback chỉ diễn ra nếu client/endpoint cho phép và thực hiện theo policy.

Nếu handshake fail **trước khi có HTTP response**, client có thể không nhận status `500` hay status nào cả. Đó là **TLS/network error**, không phải HTTP response do application tạo.

### 4.4. ALPN không phải HTTP header

Không làm:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
ALPN: h3

```

Regular header tên `ALPN` **không đổi** giao thức đã chọn trong TLS handshake. Cũng không thể thêm `?version=h3` vào URL và mong biến TCP thành QUIC.

### 4.5. ALPN selection gắn với connection

Một TLS/QUIC connection đã chọn application protocol. Khi có nhiều HTTP/2/3 request streams trên cùng connection, **không thương lượng ALPN lại cho từng stream**.

Nếu client mở connection khác hoặc fallback sang transport khác, connection mới có thể có **ALPN result khác**.

## 5. ALPN protocol identifiers thường gặp

| Identifier | Dùng trong bối cảnh | Ý nghĩa |
| --- | --- | --- |
| `http/1.1` | TLS/TCP | HTTP/1.1 |
| `h2` | TLS/TCP | HTTP/2 |
| `h3` | QUIC/TLS 1.3 | HTTP/3 |
| `h2c` | Tên thông dụng HTTP/2 cleartext | **Không phải** token thương lượng HTTP/2 qua TLS ALPN |
| `HTTP/2.0` (log) | Application/server log | Cách gọi version, không phải ALPN protocol ID |
| `HTTP/3` (log) | Application/server log | Cách gọi version, không phải ALPN protocol ID |

### 5.1. HTTP/1.1 khi không dùng ALPN

Trong một số ngữ cảnh tương thích qua TLS/TCP, HTTP/1.1 có thể được sử dụng ngay cả khi **không có negotiated ALPN**. Vì thế không nhìn thấy chuỗi `ALPN: http/1.1` trong một log không chứng minh kết nối không mã hóa TLS.

Ngược lại, với yêu cầu thực hiện HTTP/2 qua TLS, cần thương lượng giao thức phù hợp; không nên “đoán h2” nếu server không xác nhận.

### 5.2. h2c: HTTP/2 không TLS

Trong những môi trường hỗ trợ, HTTP/2 có thể chạy cleartext bằng `h2c` qua cơ chế **HTTP/1.1 Upgrade** hoặc **prior knowledge**, không thông qua TLS ALPN.

Cấu trúc yêu cầu Upgrade minh họa:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: Upgrade, HTTP2-Settings
Upgrade: h2c
HTTP2-Settings: <giá trị được mã hóa đúng đặc tả>

```

Placeholder của `HTTP2-Settings` không phải giá trị wire hợp lệ để gửi nguyên. HTTP/2 prior knowledge là cơ chế khác. **Không gửi `Upgrade: h2c` bên trong HTTPS với mục đích thay ALPN**, và **không dùng `Upgrade: h3` để nâng cấp sang QUIC**.

## 6. HTTP/3 dùng ALPN trong QUIC/TLS 1.3

HTTP/3 sử dụng **QUIC transport trên UDP** và **TLS 1.3 tích hợp**. TLS handshake messages được truyền qua **QUIC CRYPTO frames**, không phải TLS records chạy trên TCP như HTTPS/h2.

```mermaid
sequenceDiagram
    participant C as QUIC/HTTP3 Client
    participant S as QUIC/HTTP3 Server

    C->>S: QUIC Initial CRYPTO: ClientHello + ALPN h3
    S-->>C: QUIC Initial/Handshake CRYPTO: TLS handshake + chọn h3
    Note over C,S: Certificate validation, key schedule và handshake hoàn tất
    C->>S: QUIC STREAM: HTTP/3 control stream SETTINGS
    S-->>C: QUIC STREAM: HTTP/3 control stream SETTINGS
    C->>S: QUIC request stream: HEADERS GET /v1/products/42
    S-->>C: Cùng stream: :status=200 + DATA + FIN
```

Trình tự được giản lược, không thể hiện đầy đủ TLS flights, SETTINGS ordering, 0-RTT/1-RTT và QUIC packetization. Điều cốt lõi là: **ALPN `h3` được thương lượng trong TLS của QUIC connection**.

### 6.1. Một phép TLS/TCP probe không chứng minh HTTP/3

`openssl s_client -connect host:443 -alpn h2,http/1.1` thiết lập **TLS/TCP**, giúp xem negotiated h1/h2. Nó **không mở QUIC connection**.

Gửi token `h3` qua một TLS/TCP probe không khiến connection trở thành HTTP/3. Muốn xác nhận h3, cần **QUIC-capable client** và actual HTTP/3 transfer.

### 6.2. QUIC version khác ALPN

- QUIC version quyết định transport packet/protocol format.
- ALPN `h3` quyết định application protocol là HTTP/3.
- QUIC Version Negotiation không phải HTTP `300`.
- TLS certificate hợp lệ chứng minh identity phù hợp cho endpoint/origin, **không** chứng minh HTTP request sẽ thành công theo nghiệp vụ.

### 6.3. Handshake failure có thể chưa có HTTP status

Nếu UDP bị chặn, QUIC handshake fail, certificate sai hoặc ALPN không chọn được h3, lỗi có thể xảy ra **trước khi HTTP/3 HEADERS gửi tới server**. Không được tự nói server đã trả `404`/`500` nếu hoàn toàn không có HTTP response.

## 7. ALPN, SNI, authority và peer IP

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| SNI | `api.example.test` | Hostname phục vụ TLS virtual hosting/certificate |
| ALPN | `h2` hoặc `h3` | Protocol ứng dụng của connection |
| HTTP/1.1 Host | `Host: api.example.test` | HTTP target authority |
| HTTP/2/3 `:authority` | `api.example.test` | Target authority trong HTTP message |
| Socket/QUIC peer | IP edge và port | Endpoint mạng của hop hiện tại |
| `Forwarded` / `X-Forwarded-Proto` | `proto=https` | Metadata qua proxy nếu trusted |
| Tracing ID | `traceparent` | Correlation ứng dụng qua nhiều hop |

**SNI/ALPN thuộc handshake, Host/:authority thuộc request.** Một kết nối bảo mật có thể phục vụ nhiều origins qua connection coalescing nếu thỏa điều kiện certificate/authority/endpoint; không nhất thiết SNI và `:authority` trùng cho mọi request trên connection ấy.

### 7.1. Một connection h2/h3 có thể chứa nhiều authorities?

Có thể trong tình huống **connection coalescing** hợp lệ:

```text
Connection đã thương lượng h2/h3 và đủ điều kiện:
  Stream A: :authority = images.example.test
  Stream B: :authority = api.example.test

Yêu cầu:
  Certificate/origin authority checks,
  endpoint phù hợp, routing và client policy.
```

Không được dùng “hai hostname trỏ cùng IP” làm căn cứ duy nhất. Nếu endpoint không được cấu hình phục vụ origin của request trên connection đó, có thể trả HTTP **`421 Misdirected Request`**.

### 7.2. HTTPS scheme không đồng nghĩa h3

Một reverse proxy có thể chấp nhận browser h3 ở phía ngoài nhưng forward đến origin bằng HTTP/1.1. Trên hop nội bộ, `request.getScheme()`/`X-Forwarded-Proto` có thể ghi `https`, nhưng **không nói ALPN browser là gì**.

## 8. Alt-Svc: quảng bá alternative service

**Alternative Services (Alt-Svc)**, được mô tả trong **RFC 7838**, cho phép origin quảng bá **một alternative protocol/host/port** mà client có thể dùng để kết nối phục vụ tài nguyên **thuộc chính origin đó**.

`Alt-Svc` thường xuất hiện như **HTTP response field**. Nó không yêu cầu client chuyển ngay, không tự mở socket và không thay URL resource.

### 8.1. Ví dụ cơ bản

```text
Response được gửi bằng HTTP/2:
  :status      200
  alt-svc      h3=":443"; ma=86400
  content-type application/json

DATA:
  {"id":42}
```

Giải nghĩa:

- `h3`: alternative hỗ trợ HTTP/3.
- `":443"`: port 443, hostname của alternative **mặc định là hostname origin** trong cách viết rút gọn này.
- `ma=86400`: thời hạn hiệu lực tối đa của quảng bá, đơn vị **giây**, theo quy tắc và client policy.
- Response hiện tại **vẫn là HTTP/2**; Alt-Svc chỉ giúp client biết có thể thử h3 ở lần kết nối/request khác.
- Nếu network chặn UDP hoặc client không hỗ trợ HTTP/3, nó có thể tiếp tục dùng h2.

### 8.2. Host/port thay thế

```http
HTTP/1.1 200 OK
Alt-Svc: h3="quic-edge.example.test:8443"; ma=3600
Content-Type: application/json
Content-Length: 9

{"id":42}
```

`quic-edge.example.test:8443` là **điểm kết nối thay thế**. Nó **không tự biến target origin URL** `https://api.example.test/v1/products/42` thành một URL mới.

### 8.3. Các thuộc tính thường gặp

| Thành phần | Ví dụ | Chức năng |
| --- | --- | --- |
| Protocol token | `h3` | Alternative protocol |
| Authority rút gọn | `":443"` | Dùng hostname của origin, port 443 |
| Authority đầy đủ | `"quic-edge.example.test:8443"` | Alternative host/port |
| `ma` | `ma=3600` | Thời gian tối đa quảng bá có hiệu lực, đơn vị giây |
| `persist` | `persist=1` | Gợi ý liên quan lưu alternative qua thay đổi mạng theo quy tắc; không bắt buộc sử dụng |
| `clear` | `Alt-Svc: clear` | Yêu cầu xóa alternative services đã lưu thuộc phạm vi liên quan |

Có thể quảng bá nhiều alternatives:

```http
Alt-Svc: h3=":443"; ma=86400, h2="tls-edge.example.test:8443"; ma=3600
```

Không có nghĩa client bắt buộc thử tất cả cùng lúc; client có quyền quyết định theo policy, khả năng và độ tin cậy.

### 8.4. Đổi protocol không đổi target authority

```text
URL người dùng:
  https://api.example.test/v1/products/42

Alternative:
  h3="quic-edge.example.test:8443"

Đích kết nối mạng:
  quic-edge.example.test:8443 (QUIC/UDP)

HTTP/3 request logic:
  :method    GET
  :scheme    https
  :authority api.example.test
  :path      /v1/products/42
```

**`:authority` vẫn đại diện origin logic**, không phải tên alternative edge. Nếu tự rewrite sai, virtual host, cache key và authorization có thể thay đổi.

### 8.5. Alternative service phải có thẩm quyền với origin

Đối với HTTPS, client cần có assurance/certificate validation phù hợp để alternative endpoint **được phép phục vụ origin gốc**. Không bỏ hostname verification để ép HTTP/3. Một string `Alt-Svc` do nguồn không đáng tin cung cấp không phải giấy phép để chuyển secret sang server bất kỳ.

## 9. Alt-Svc là quảng bá, ALPN là thương lượng, actual mới là kết quả

```mermaid
flowchart TD
    A["Client gửi GET qua h2"] --> B["Response có Alt-Svc: h3=:443"]
    B --> C["Client lưu alternative nếu chấp nhận"]
    C --> D{"Client chọn thử h3 ở request sau?"}
    D -->|"Không"| H2["Giữ h2/h1 phù hợp"]
    D -->|"Có"| Q["QUIC UDP connect + TLS 1.3 + ALPN h3"]
    Q --> E{"QUIC/ALPN/certificate thành công?"}
    E -->|"Có"| H3["Actual h3 cho request mới"]
    E -->|"Không"| F["Fallback hoặc fail theo policy"]
    F --> H2
```

Muốn có request h3 thực sự cần nhiều bước: client hỗ trợ QUIC/H3, biết alternative, có UDP path, được cấp certificate/authority phù hợp và chọn protocol thành công.

### 9.1. Những thứ có thể khiến client giữ h2

- Chưa có Alt-Svc state hoặc state đã hết hạn.
- Browser/tool chưa hỗ trợ HTTP/3.
- UDP/443 bị chặn, packet loss/MTU/path problem.
- Certificate hoặc ALPN `h3` không hợp lệ.
- Client đang reuse một connection h2.
- Kết nối h3 đang thử song song nhưng h2 đáp ứng trước.
- Chính sách doanh nghiệp/privacy/network không cho dùng alternative.
- Resource từ cache/Service Worker, không có request mạng mới.
- Server quảng bá Alt-Svc stale/sai port.
- Endpoint phân phối theo POP, có nơi hỗ trợ, nơi chưa.

**“Alt-Svc được thấy” khác “h3 được dùng”.** Kết quả thực tế thuộc request/connection đã đo.

## 10. Alt-Svc khác HTTP redirect

```text
Alternative service:
  URL: https://api.example.test/v1/p
  Alt-Svc: h3=":443"; ma=3600
  URL target không đổi; có thể đổi transport/endpoint.

HTTP redirect:
  URL: https://api.example.test/v1/p
  HTTP 308 + Location: https://api.example.test/v2/p
  Client tạo một HTTP request mới tới Location.
```

| Tiêu chí | Alt-Svc | HTTP 3xx redirect |
| --- | --- | --- |
| Tín hiệu | `Alt-Svc` response field | `3xx` + `Location` |
| Thay origin URL? | Không tự thay URL origin | Có thể đổi path/authority/scheme |
| Chuyển giao thức? | Gợi ý alternative protocol | Không phải mục đích trực tiếp |
| Khi áp dụng? | Theo client cache/policy sau quảng bá | Client quyết định theo redirect semantics |
| Method/body | Không thay HTTP semantics | `307`/`308` giữ method/body khi theo; `303` thường sang GET |
| Credential scope | Giữ original origin, vẫn validate alternative | Phải xem origin mới và policy credential |
| Tuổi quảng bá | `ma` | Redirect caching theo HTTP rules |

**Alt-Svc không phải “301 để bật h3”**. Và QUIC Retry phục vụ address validation trong handshake, **không phải** redirect HTTP `307`.

## 11. Alt-Svc cache khác HTTP response cache

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"; ma=86400
Cache-Control: public, max-age=60
ETag: "p42-v7"
Content-Type: application/json
Content-Length: 9

{"id":42}
```

- `ma=86400` liên quan **trạng thái alternative service**.
- `max-age=60` trong `Cache-Control` liên quan **freshness của HTTP response representation**.
- `ETag` là validator cho representation, không phải ALPN/Alt-Svc version.
- `Vary` điều khiển lựa chọn cached variant theo request fields.
- Một browser cache HIT có thể **không gửi request network mới**, vậy không có “HTTP version mới” của lượt cache-only đó.

| Trạng thái | Lưu gì? | Cơ chế |
| --- | --- | --- |
| Alt-Svc state | Alternative protocol/host/port theo origin | `Alt-Svc` và `ma` |
| HTTP cache | Response body, headers, freshness/validators | `Cache-Control`, `ETag`, `Vary` |
| DNS cache | Host/address và DNS metadata | DNS TTL/resolver policy |
| TLS resumption state | Thông tin giúp handshake sau | TLS 1.3/session state |
| Connection pool | Connections đã thương lượng protocol | Client runtime/network |
| HPACK/QPACK table | Field entries để nén headers | HTTP/2/3 compression, không phải HTTP cache |

### 11.1. Alt-Svc: clear

```http
Alt-Svc: clear
```

Value `clear` cho phép loại bỏ stored alternative services trong scope tương ứng. Khi đang rollback h3, cần đảm bảo advertised state không tiếp tục chỉ client tới endpoint không còn phục vụ; việc client nhận/xử lý `clear` phụ thuộc có nhận được response hợp lệ và policy.

Không khẳng định mọi browser lập tức quên toàn bộ DNS, TLS session, HTTP response cache và connection pool chỉ vì có `Alt-Svc: clear`.

## 12. DNS HTTPS/SVCB records: một kênh discovery khác

**DNS HTTPS/SVCB records** (ví dụ theo RFC 9460) có thể quảng bá ALPN và hints về alternative endpoint mà không cần client đợi response HTTP đầu tiên, nếu resolver/client hỗ trợ.

Phân biệt:

- **DNS HTTPS/SVCB:** thông tin khám phá dịch vụ qua DNS.
- **Alt-Svc:** thông tin quảng bá alternative service trong HTTP response.
- **ALPN:** negotiated application protocol qua TLS handshake của connection thực.
- **Actual HTTP version:** quan sát từ request đã được xử lý trên kết nối đã chọn.

Một DNS hint về h3 **không chứng minh** UDP path, certificate/authority, ALPN hay HTTP/3 request thực sự thành công.

### 12.1. DNS record không phải HTTP response

DNS cung cấp metadata, không trả `HTTP/3 200 OK` hoặc JSON representation. Client phải tự kết nối và thực hiện HTTP request. Cũng không nên tự cho phép một DNS hint bỏ qua TLS hostname verification.

## 13. Tình huống điển hình: lượt đầu h2, lượt sau h3

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser
    participant E as HTTPS Edge

    C->>E: TCP connect
    C->>E: TLS ClientHello ALPN=[h2,http/1.1]
    E-->>C: ALPN selected h2
    C->>E: HTTP/2 GET /v1/products/42
    E-->>C: HTTP/2 200 + Alt-Svc h3=:443
    Note over C: Client ghi nhận alternative nếu chấp nhận
    C->>E: QUIC/UDP Initial + TLS1.3 ClientHello ALPN=h3
    E-->>C: QUIC/TLS h3 negotiated
    C->>E: HTTP/3 GET /v1/products/43
    E-->>C: HTTP/3 200 + DATA
```

Điều đúng:

1. Response đầu **được truyền qua HTTP/2**, dù có quảng bá h3.
2. Response sau **có thể** đi qua h3, nếu client chọn thử/QUIC thành công.
3. Browser không bắt buộc thực hiện đúng thứ tự này; có thể thử parallel/fallback/có Alt-Svc cache sẵn.
4. URL origin và HTTP semantics có thể giữ nguyên.
5. TLS ALPN không được “đổi tại chỗ” trên connection h2: h3 sử dụng connection QUIC **khác**.

## 14. Fallback: vì sao đã quảng bá h3 vẫn dùng h2

```mermaid
sequenceDiagram
    participant C as Browser
    participant N as Network
    participant E as Edge

    Note over C: Có Alt-Svc h3 cho origin
    C->>N: Thử QUIC/UDP 443 + ALPN h3
    Note over N: UDP bị chặn hoặc QUIC handshake không hoàn tất
    Note over C: Fallback theo policy
    C->>E: TCP/TLS ClientHello ALPN=[h2,http/1.1]
    E-->>C: ALPN selected h2
    C->>E: GET /v1/products/42 via HTTP/2
    E-->>C: HTTP/2 response :status=200
```

Lượt này **actual protocol là HTTP/2** ở client-edge, bất kể Alt-Svc từng nói HTTP/3 có thể dùng. Nếu client chạy chế độ **h3-only**, nó có thể fail thay vì fallback.

### 14.1. Lỗi UDP khác lỗi ứng dụng

- UDP bị firewall chặn: có thể không hoàn thành QUIC handshake.
- Certificate/ALPN không hợp lệ: có thể lỗi TLS/QUIC trước HTTP.
- HTTP `404`: đã có **HTTP response** từ application/proxy.
- HTTP `504`: gateway đã tạo response timeout khi chờ upstream.
- Browser dùng h2 do cache connection: không nhất thiết h3 endpoint đang lỗi.

Không quy mọi trường hợp “không thấy h3” thành backend Spring controller sai.

## 15. Version là theo hop: CDN h3, gateway h2, origin h1

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 trên QUIC/UDP, ALPN h3"| E["CDN Edge"]
    E -->|"HTTP/2 trên TLS/TCP, ALPN h2"| G["API Gateway"]
    G -->|"HTTP/1.1 trên TCP hoặc TLS/TCP"| O["Java Origin"]
```

Tất cả những điều sau **có thể cùng đúng**:

- DevTools của browser báo `h3`.
- CDN upstream log báo `HTTP/2`.
- Gateway upstream log báo `HTTP/1.1`.
- Java Servlet request log báo `HTTP/1.1`.
- Client nhận status `200` và JSON giống các phiên bản khác.

### 15.1. Proxy dịch biểu diễn, không copy bytes

| Hop frontend | Hop upstream | Proxy phải làm gì? |
| --- | --- | --- |
| h3/QPACK/QUIC | h2/HPACK/TCP | Decode/encode header fields và frame/stream |
| h2/HPACK/TCP | h1/TCP | `:method`/`:path`/`:authority` → request line/Host |
| h1/TCP | h2 hoặc h3 | Request line/Host → pseudo-headers, xử lý hop-by-hop fields |
| Response h1 | Response h2/h3 | Status line → `:status`, body → DATA framing |

`Connection: keep-alive` và `Transfer-Encoding: chunked` của HTTP/1.1 **không được gửi nguyên** như regular HTTP/2/3 fields. Alt-Svc và forwarded metadata cũng cần policy phù hợp; không nên để client định đoạt routing nội bộ qua một header chưa tin cậy.

### 15.2. Không dùng một trường “version” duy nhất cho cả request chain

Nên mô tả:

```text
client_to_edge:
  transport = QUIC/UDP
  selected_alpn = h3
  http_version = HTTP/3

edge_to_gateway:
  transport = TLS/TCP
  selected_alpn = h2
  http_version = HTTP/2

gateway_to_origin:
  transport = TCP/TLS
  http_version = HTTP/1.1
```

Nếu một **CDN cache HIT** và không gửi upstream, không có hop edge→gateway/origin cho request lượt ấy.


## 16. Connection reuse và coalescing làm phép đo khó hơn

TLS/QUIC ALPN được thương lượng khi **kết nối được thiết lập**. Một HTTP client có thể giữ connection hoạt động cho nhiều requests, và connection pool có thể tái sử dụng nó nếu origin/authority/security policy cho phép.

### 16.1. Không phải request nào cũng có TLS handshake mới

```text
Connection C1:
  t=0      TLS ClientHello ALPN h2,http/1.1
  t=100ms  Selected ALPN h2
  t=150ms  HTTP/2 stream 1 GET /a
  t=500ms  HTTP/2 stream 3 GET /b
  t=900ms  HTTP/2 stream 5 GET /c
```

Ba request `/a`, `/b`, `/c` dùng **một negotiated ALPN result** của connection C1. Việc không thấy ClientHello mới khi `/c` bắt đầu **không có nghĩa** HTTP/2 không được thương lượng.

### 16.2. Connection coalescing và request authority

HTTP/2 hoặc HTTP/3 có thể reuse một connection cho nhiều origins khi thỏa điều kiện của giao thức, server authority/certificate, DNS/endpoint và policy.

```text
Connection HTTP/2 đã chọn ALPN h2:

  Stream 1:
    :authority images.example.test
    :path      /v1/banner.png

  Stream 3:
    :authority api.example.test
    :path      /v1/products/42

Chỉ hợp lệ nếu coalescing checks tương ứng được đáp ứng.
```

Không mặc định hai hosts trùng IP là đủ. Nếu target authority không được phục vụ phù hợp trên connection hiện tại, HTTP response `421 Misdirected Request` có thể xảy ra.

### 16.3. QUIC migration không đàm phán ALPN lại trên từng stream

Khi một QUIC connection đã chọn ALPN `h3` và sau đó đổi network path (Wi-Fi → di động) bằng QUIC connection migration hợp lệ, **ALPN của connection không tự đổi**. Việc chuyển mạng có thể làm connection fail hoặc cần path validation, nhưng đó là vấn đề transport, không phải “h3 thành h2” trên cùng connection.

Nếu client fallback sang HTTP/2/TCP, nó sử dụng **kết nối khác** theo policy.

## 17. Browser DevTools: actual protocol cho từng request

Trong nhiều trình duyệt, Network panel có cột **Protocol** hoặc **Version** (tên/cách bật phụ thuộc browser/version). Các giá trị thường là:

- `h2` — HTTP/2 của hop browser → endpoint mạng.
- `h3` — HTTP/3 của hop browser → endpoint mạng.
- `http/1.1` — HTTP/1.1.
- Không có value rõ — có thể là Service Worker, cache, loại request không đi network hoặc hạn chế giao diện.

### 17.1. Quy trình quan sát

1. Mở DevTools → **Network** và bật cột Protocol/Version nếu chưa hiển thị.
2. Tạo request cụ thể tới API.
3. Đối chiếu **Request URL**, **Method**, **Status**, **Protocol**, **Remote Address** nếu có.
4. Kiểm tra **Response Headers** có `Alt-Svc` và `Location` hay không.
5. Kiểm tra **Size/Transferred** và nguồn dữ liệu từ **memory cache/disk cache/Service Worker**.
6. Kiểm tra Timing, waterfall và redirect chain.
7. Thực hiện lại trên connection/network/test state phù hợp; tách lần đầu và lần đã warm alternative.
8. Đối chiếu access logs của CDN/gateway khi cần biết upstream protocol.

### 17.2. Một log tưởng như mâu thuẫn

```text
DevTools request:
  URL:      https://api.example.test/v1/products/42
  Protocol: h2
  Status:   200

Response header:
  alt-svc: h3=":443"; ma=86400
```

**Giải thích đúng:** request đang xem là **h2**. Header Alt-Svc chỉ quảng bá rằng client có thể thử h3 ở một thời điểm phù hợp sau đó. Không kết luận browser “đáng lẽ phải ghi h3”.

### 17.3. Disable cache chưa chắc xóa Alt-Svc state

Browser có thể lưu riêng:

- DNS cache và DNS HTTPS/SVCB hints.
- TLS resumption state.
- HTTP connection pools.
- Alt-Svc/alternative services state.
- HTTP response cache.
- Service Worker state.

Nút **Disable cache** trong DevTools không nhất thiết xóa tất cả. Khi thiết kế test, phải biết state nào được reset hoặc dùng một profile/network lab có kiểm soát. Không suy cụ thể mọi trình duyệt đều quản lý các state giống nhau.

### 17.4. Cột Protocol không cho biết origin-hop

Nếu browser đi tới CDN, Protocol chỉ nói về hop **browser↔CDN**. Java origin phía sau có thể nhận HTTP/1.1. Nếu CDN cache HIT, origin có thể **không thấy request nào cả**.

## 18. curl: kiểm tra HTTP version thật, không chỉ version mong muốn

`curl` thuận tiện vì có thể thử h1/h2/h3, đọc verbose ALPN và in version của transfer. Tuy nhiên khả năng phụ thuộc **cách binary được build**.

### 18.1. Preflight curl

```bash
curl --version
```

Kiểm tra hỗ trợ **HTTP2** và **HTTP3/QUIC**. Một binary không có HTTP3 có thể báo lỗi khi truyền `--http3`; đó là **hạn chế công cụ**, không phải bằng chứng server không hỗ trợ.

### 18.2. Thử từng phiên bản

```bash
# api.example.test là hostname minh họa.
# Thay bằng endpoint HTTPS thật và được phép kiểm thử.

curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Chỉ khi curl build có HTTP3/QUIC:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'

# Yêu cầu h3-only, không fallback theo chế độ này:
curl --verbose --http3-only \
  'https://api.example.test/v1/products/42'
```

Diễn giải cẩn thận:

- `--http1.1` chọn HTTP/1.1 cho transfer tương ứng.
- `--http2` yêu cầu/ưu tiên HTTP/2 và có thể sử dụng HTTP/1.1 khi không thương lượng được h2 theo policy/điều kiện.
- `--http3` có thể thử HTTP/3 và fallback sang h2/h1 tùy build/implementation.
- `--http3-only` hữu ích để kiểm tra đường h3 thực; nếu UDP/QUIC không hoạt động nó có thể fail thay vì fallback.

**Luôn in/quan sát version thực tế.**

### 18.3. In status và version

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 \
  'https://api.example.test/v1/products/42'
```

Ví dụ output có thể là:

```text
status=200 version=2
```

Đây là **HTTP version cho transfer mà curl vừa thực hiện**, không phải mọi chặng qua CDN. Trên Windows, output sink có thể cần `NUL` thay cho `/dev/null` tùy môi trường.

### 18.4. Phân biệt offer với accept trong verbose

Verbose có thể hiển thị thông tin dạng:

```text
ALPN: curl offers h2,http/1.1
ALPN: server accepted h2
using HTTP/2
```

Đây là **dạng log minh họa**; từng phiên bản curl/TLS backend có cách trình bày khác nhau. Dòng “offers” là **danh sách client đề xuất**, còn “accepted” là **protocol server đã chọn**.

Đừng coi output “ALPN: curl offers h2” là kết quả thương lượng khi chưa thấy server selection/actual transfer.

### 18.5. Đọc Alt-Svc response

```bash
curl --include --http2 \
  'https://api.example.test/v1/products/42'
```

Nếu response có:

```text
alt-svc: h3=":443"; ma=86400
```

thì điều đã xác nhận là **edge quảng bá alternative**. Muốn chứng minh h3 đang được dùng, thử HTTP/3 bằng build có QUIC và quan sát `%{http_version}`/verbose.

### 18.6. Sử dụng Alt-Svc cache của curl

Curl có tùy chọn `--alt-svc` để xử lý alternative-service cache theo khả năng build:

```bash
# Chạy trong thư mục lab. Lệnh có thể tạo alt-svc-cache.txt.
curl --verbose --alt-svc alt-svc-cache.txt \
  'https://api.example.test/v1/products/42'

# Lượt sau có thể cân nhắc alternative đã lưu:
curl --verbose --alt-svc alt-svc-cache.txt \
  'https://api.example.test/v1/products/43'
```

Không khẳng định lượt sau **chắc chắn** là h3. Còn phụ thuộc validity của Alt-Svc, năng lực HTTP3/QUIC, certificate, network path, client policy và thời hạn `ma`.

### 18.7. Tách DNS/connect/TLS/TTFB/total

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'version=%{http_version} status=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --http2 \
  'https://api.example.test/v1/products/42'
```

Các mốc này cho biết góc nhìn client, **không đủ một mình** để quy nguyên nhân timeout cho ALPN, QPACK, origin DB hay TCP HOL.

### 18.8. Giữ logs an toàn

`curl --verbose`/`--trace` có thể làm lộ Authorization, cookies, token và URL query nhạy cảm. Không chia sẻ raw logs production trước khi che những trường này.

## 19. openssl s_client: chỉ kiểm tra ALPN trên TLS/TCP

Nếu endpoint có HTTPS/TCP, một OpenSSL build hỗ trợ `-alpn` có thể giúp xem server chọn `h2` hay `http/1.1`:

```bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -alpn h2,http/1.1
```

Output có thể chứa:

```text
ALPN protocol: h2
```

### 19.1. Kết luận nào hợp lệ?

**Hợp lệ:** TCP/TLS connection **do s_client vừa mở** đã thương lượng `h2`, nếu đúng output xác nhận.

**Không hợp lệ:**

- Kết luận server đã phục vụ một HTTP request `200` khi chỉ mới thực hiện handshake.
- Kết luận browser cũng chọn h2 trên một connection khác.
- Kết luận CDN→origin dùng h2.
- Kết luận HTTP/3/QUIC hoạt động. `s_client` thông thường dùng TCP/TLS, **không mở QUIC**.
- Coi certificate không được xác minh mà handshake vẫn thành công như bằng chứng trust đã đúng.

### 19.2. SNI và ALPN là hai tùy chọn khác nhau

- `-servername api.example.test`: chỉ định **SNI**.
- `-alpn h2,http/1.1`: quảng bá **application protocols**.

Không đưa `-alpn h3` trên một TLS/TCP probe rồi coi đó là phép test HTTP/3.

## 20. Java 17 HttpClient: preferred khác actual

JDK 17 `java.net.http.HttpClient` hỗ trợ HTTP/1.1 và HTTP/2. **Không có `HttpClient.Version.HTTP_3` trong API chuẩn JDK 17.**

### 20.1. Ví dụ dùng HttpClient

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class ActualHttpVersionDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42?locale=vi"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString());

        System.out.println("Preferred: HTTP_2");
        System.out.println("Actual: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type")
                .orElse("(absent)"));
        System.out.println("Alt-Svc: " +
            response.headers().firstValue("Alt-Svc")
                .orElse("(not advertised)"));
    }
}
```

### 20.2. Giải thích đúng

1. `Version.HTTP_2` là version mong muốn/ưu tiên, không đảm bảo server đã chọn h2.
2. `response.version()` phản ánh **actual HTTP version của transfer Java**.
3. `response.statusCode()` là **HTTP status**, không phải ALPN protocol identifier.
4. `Alt-Svc` là response field có thể quảng bá alternative; Java 17 standard HttpClient không tự biến thành H3 stack.
5. `Redirect.NEVER` giúp thấy response `3xx` ban đầu, không tự thực hiện request khác trên redirect chain.
6. `api.example.test` là hostname dành cho ví dụ, **không bảo đảm có server thực tế**; thay bằng URL được phép kiểm thử.
7. `BodyHandlers.ofString()` chỉ thích hợp cho body không quá lớn; response body có thể đã bị transfer error trước khi trả về kết quả.

### 20.3. Request-level preferred version

```java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/products/42"))
    .version(HttpClient.Version.HTTP_2)
    .GET()
    .build();
```

Vẫn phải xem `response.version()` để biết actual version. Không suy từ version đặt trong request builder.

### 20.4. Đừng giả làm ALPN qua custom header

```java
// Sai về mục tiêu: header ứng dụng không điều khiển TLS/QUIC ALPN.
HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/products/42"))
    .header("ALPN", "h3")
    .GET();
```

Đoạn code trên không bật HTTP/3, không thêm QUIC transport vào JDK 17 và không đổi handshake đã xảy ra.

### 20.5. Spring controller log chỉ protocol của inbound hop

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OriginProtocolDiagnostics {
    @GetMapping("/internal/diagnostics/protocol")
    Map<String, String> getProtocol(HttpServletRequest request) {
        return Map.of(
            "inboundProtocol", request.getProtocol(),
            "requestScheme", request.getScheme()
        );
    }
}
```

Chỉ bật endpoint debug có **kiểm soát truy cập**. Một Spring origin phía sau gateway chuyển h3→h1 có thể log `HTTP/1.1`, trong khi browser dùng h3 tới CDN. `getScheme()` hoặc `X-Forwarded-Proto` biểu thị scheme trong ngữ cảnh tương ứng, **không tự là ALPN audit**.

## 21. Logs theo chặng: cách báo cáo version đáng tin

Ví dụ nội dung structured logs khái niệm:

```text
edge_request:
  trace_id: 4a... (truncated)
  url_origin: https://api.example.test
  client_http_version: HTTP/3
  client_transport: QUIC/UDP
  client_selected_alpn: h3
  cache_status: MISS
  upstream_http_version: HTTP/2
  upstream_authority: gateway.internal.example.test

gateway_request:
  trace_id: 4a...
  inbound_http_version: HTTP/2
  inbound_selected_alpn: h2
  upstream_http_version: HTTP/1.1

origin_request:
  trace_id: 4a...
  inbound_http_version: HTTP/1.1
  route: GET /v1/products/{id}
  response_status: 200
```

Đây là **mô hình field names minh họa**, không phải config keys chuẩn của một gateway cụ thể.

### 21.1. Cần thêm gì khi gặp cache HIT?

Nếu edge cache HIT, có thể không có `gateway_request` và `origin_request` cho lượt đó. Không nên tự thêm các records h2/h1 trong phân tích chỉ vì kiến trúc có gateway/origin.

### 21.2. Forwarded headers phải qua ranh giới tin cậy

`Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host` có thể được sử dụng theo proxy configuration, nhưng client ngoài internet **có thể tự giả mạo header cùng tên**. Gateway phải loại bỏ/ghi đè/chuẩn hóa trước khi origin tin tưởng.

Đừng dùng `X-Forwarded-Proto=https` để kết luận client thật đã thương lượng `h3`. Scheme `https` không có nghĩa HTTP/3.

### 21.3. Trace ID khác connection ID và ALPN

- `traceparent`/request ID: correlation qua nhiều hops theo policy.
- TLS/QUIC connection ID: định danh kết nối từng hop.
- HTTP/2 stream ID / QUIC stream ID: định danh streams cục bộ.
- ALPN: protocol đã chọn trong connection handshake.

Nếu proxy đổi h3→h2→h1, không tồn tại một stream ID chung end-to-end. Cần trace correlation, không ghép logs theo stream ID giống nhau.

## 22. HTTP cache và 304: không phụ thuộc ALPN

HTTP cache có thể trả response theo `Cache-Control` hoặc revalidate bằng `ETag`/`If-None-Match` ở h1/h2/h3.

### 22.1. Conditional request

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"
Accept-Language: vi

```

Origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Vary: Accept-Language

```

`304` **không có response body**. Cache có bản lưu hợp lệ có thể dùng representation cũ thay vì tải lại. Trong h2/h3, status tương đương là `:status=304`.

### 22.2. CDN cache HIT có thể không có origin request

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as CDN Edge cache
    participant O as Origin

    B->>E: HTTP/3 GET /v1/products/42
    Note over E: Cache HIT, có body hợp lệ
    E-->>B: HTTP/3 :status=200 + DATA từ cache
    Note over O: Không có request lượt này
```

Client-edge actual version có thể là h3; origin không có protocol gì **cho lượt request không tồn tại**. Không gán origin h3 chỉ vì browser h3.

### 22.3. Vary và content negotiation

```text
Request A:
  accept: application/pdf
  accept-language: vi

Request B:
  accept: application/json
  accept-language: en
```

Nếu server trả representation khác theo fields này, HTTP cache cần `Vary` tương ứng. ALPN/Alt-Svc/HTTP version **không** quyết định nội dung tiếng Việt hay PDF thay cho `Accept`/`Accept-Language`.

### 22.4. Content-Encoding khác HPACK/QPACK

- `Content-Encoding: gzip`/`br`: nén **representation/body** khi được sử dụng.
- HPACK: nén **header field sections** của HTTP/2.
- QPACK: nén **header field sections** của HTTP/3.
- ALPN: chọn application protocol trong TLS handshake.
- Alt-Svc: quảng bá alternative service.
- HTTP cache: lưu representation theo caching semantics.

## 23. Redirect và thay đổi protocol giữa hai requests

Một HTTP response có thể trả:

```text
:status  308
location https://files.example.test/download/42
```

Nếu client theo redirect, nó tạo HTTP request mới tới URL đích:

```text
Request 1:
  URL https://api.example.test/v1/download/42
  Protocol HTTP/2 (TLS/TCP ALPN h2)
  Response 308 Location files.example.test

Request 2:
  URL https://files.example.test/download/42
  Protocol HTTP/3 (QUIC/TLS ALPN h3)
  Response 200 + file bytes
```

Không mâu thuẫn: hai requests/đích có thể chọn protocol khác nhau.

### 23.1. Quy tắc redirect cần nhớ

- `307`/`308`: khi tự theo redirect, client giữ method/body.
- `303`: thường chuyển thành GET trừ HEAD.
- `301`/`302`: nhiều clients có hành vi tương thích lịch sử với một số POST.
- Khi đổi authority: bảo vệ Authorization/cookie scope, TLS validation và origin policy.
- Redirect có thể tạo **request mới** và **connection mới**, do đó tạo **ALPN handshake mới** nếu chưa reuse kết nối phù hợp.

Alt-Svc thì **giữ target origin**, không phải lý do tự chuyển bearer token sang URL origin khác.

## 24. HTTP response status khác TLS/QUIC errors

| Quan sát | Có HTTP response status? | Ý nghĩa |
| --- | --- | --- |
| `200 OK` + body hoàn chỉnh | Có | HTTP success |
| `301`/`308` + `Location` | Có | HTTP redirect |
| `304 Not Modified` | Có | HTTP cache revalidation; không body |
| `400`/`404`/`415` | Có | HTTP error theo semantics |
| `421 Misdirected Request` | Có | Authority/endpoint không phục vụ request trên connection tương ứng |
| `425 Too Early` | Có | Early-data/replay protection HTTP |
| `429 Too Many Requests` | Có | Rate-limit policy |
| `502 Bad Gateway` | Có nếu gateway gửi | Lỗi upstream |
| `504 Gateway Timeout` | Có nếu gateway gửi | Gateway chờ upstream quá hạn |
| TLS `no_application_protocol` | Không bắt buộc | ALPN negotiation failure |
| TLS certificate verify failure | Không | Trust/handshake error |
| QUIC handshake/UDP timeout | Không | Transport error trước HTTP response |
| HTTP/2 `RST_STREAM` | Không bắt buộc | Hủy/lỗi H2 stream |
| QUIC `RESET_STREAM` | Không bắt buộc | Hủy/lỗi QUIC stream |
| QUIC `CONNECTION_CLOSE` | Không bắt buộc | Đóng connection |
| QPACK field section chưa decode | Chưa thể kết luận | Header decoder blocked |

### 24.1. “HTTP status 0” không phải status chuẩn

Một SDK có thể ghi `status=0` khi network error, nhưng HTTP không định nghĩa mã 0. Muốn biết server có trả HTTP response thật không, phải quan sát field section/status line của giao thức và kết thúc message.

### 24.2. 200 trong HEADERS không bảo đảm nhận đủ body

HTTP/2 response có `:status=200` nhưng bị `RST_STREAM` trước `END_STREAM`, hoặc HTTP/3 stream bị reset trước QUIC FIN, có thể là **transfer chưa hoàn chỉnh**.

Kiểm tra `Content-Length` nếu có, framing termination, expected bytes và checksum/integrity của ứng dụng. Không coi response thành công chỉ nhờ status header.

## 25. Retry và idempotency khi connection fallback

**QUIC handshake fail trước khi request được gửi** khác hẳn **POST đã tới origin nhưng response bị mất**.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN/Gateway
    participant O as Order Service
    participant D as Database

    C->>E: HTTP/3 POST /v1/orders
    E->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Commit thành công
    Note over C,E: QUIC path lỗi trước khi response về client
    O-->>E: HTTP 201 Created + Location
    Note over C: Không biết chắc side effect đã xảy ra
```

Client **không nhận `201`** không chứng minh order chưa được tạo. Nếu fallback sang HTTP/2 rồi gửi lại POST vô điều kiện, có nguy cơ tạo order trùng.

### 25.1. Retry theo HTTP semantics

| Method/trường hợp | Thuộc tính | Retry |
| --- | --- | --- |
| `GET`/`HEAD` | Safe/idempotent | Có thể retry có kiểm soát nếu endpoint đúng semantics |
| `PUT`/`DELETE` | Idempotent theo intended effect | Xét preconditions và side effects |
| `POST` | Không idempotent mặc định | Cần server-backed idempotency key hoặc đối soát |
| `PATCH` | Không idempotent mặc định | Theo contract |
| H3 handshake fail trước request | Chưa có application processing của attempt h3 | Có thể thử h2/h1 theo policy |
| Mất response POST sau khi gửi | Side effect có thể đã xảy ra | Không retry mù quáng |

### 25.2. Ví dụ Idempotency-Key

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-create-req-001

{"productId":42,"quantity":1}
```

`Idempotency-Key` là **regular HTTP field** theo hợp đồng API nếu server triển khai, **không liên quan trực tiếp ALPN hay Alt-Svc**. Server cần lưu/đối soát key và payload, trả kết quả phù hợp, không chỉ kiểm tra sự tồn tại của header.

### 25.3. 0-RTT và `425 Too Early`

HTTP/3/QUIC có thể dùng 0-RTT trong TLS 1.3 resumption với các điều kiện phù hợp. Early data có **replay risk**, nên những thao tác có side effects cần bảo vệ. `425 Too Early` là HTTP status liên quan xử lý early data, **không phải** tín hiệu “Alt-Svc hết hạn”.

## 26. Playbook: server đã quảng bá h3 nhưng browser vẫn h2

Đội vận hành thấy response có `Alt-Svc: h3=":443"`, nhưng cột Protocol là `h2`. Điều tra theo thứ tự:

### 26.1. Kiểm tra advertisement/discovery

1. Response thực tế có `Alt-Svc` không?
2. Origin, host, port và `ma` có hợp lệ không?
3. Có value `clear` hoặc entry đã hết hạn?
4. Endpoint quảng bá có thật sự mở UDP/QUIC/HTTP3?
5. DNS HTTPS/SVCB hints có không, và client có hỗ trợ không?
6. Resource có đang được phục vụ từ browser cache/Service Worker không?

### 26.2. Kiểm tra client

1. Browser/curl có hỗ trợ và bật h3 không?
2. Có connection h2 đang reuse không?
3. Client đã ghi nhận Alt-Svc hay cần một lượt request khác?
4. Client có policy enterprise/privacy cấm QUIC không?
5. Có network change/Alt-Svc cache policy ảnh hưởng không?
6. Client có thử h3 nhưng chọn fallback h2 không?

### 26.3. Kiểm tra network, TLS, QUIC

1. UDP tới endpoint/port có tới không?
2. QUIC Initial/Handshake thành công không?
3. TLS 1.3 certificate và origin authority được xác minh chưa?
4. ALPN trên **QUIC** có chọn `h3` không?
5. Có MTU/path validation/packet loss khiến handshake fail không?
6. H3-only client có hoạt động trên mạng lab khác không?

### 26.4. Kiểm tra actual path

1. DevTools thực sự thấy Protocol nào trên **request cụ thể**?
2. Curl `%{http_version}` báo gì?
3. Edge access log ghi inbound protocol/transport gì?
4. Edge→gateway→origin có protocol gì?
5. CDN HIT làm origin không nhận request không?
6. Có redirect sang origin khác không?
7. Có fallback attempts, connection resets hoặc errors không?

### 26.5. Kết luận chẩn đoán mẫu

```text
Bằng chứng:
  curl --http3-only: QUIC timeout trên mạng A
  curl --http2: 200 via HTTP/2
  Browser: Protocol h2
  Edge: Alt-Svc h3=:443 được quảng bá
  QUIC access log: không thấy handshake hoàn tất từ mạng A

Kết luận phù hợp:
  h3 được quảng bá nhưng chưa dùng thành công từ mạng A.
  Cần điều tra UDP/QUIC path và thử lại bằng mạng/endpoint lab.

Chưa có bằng chứng:
  Origin Java controller sai.
  ALPN h2 là lỗi.
  HTTP status 200 phải là h3.
```

## 27. Bảng chẩn đoán nhanh

| Triệu chứng | Cách hiểu đúng | Bằng chứng cần |
| --- | --- | --- |
| Protocol h2, Alt-Svc h3 | Actual h2, advertised h3 | DevTools + response |
| Client offers h2, server selects h1 | Actual h1 | Selected ALPN |
| `curl --http3` in version 2 | H3 attempt có thể fallback | Version + verbose |
| `curl --http3-only` unsupported | Binary thiếu HTTP3 | `curl --version` |
| H3-only timeout, h2 OK | QUIC/UDP/path/config issue | UDP/QUIC logs |
| OpenSSL s_client ALPN h2 | TLS/TCP peer đã chọn h2 | Không suy h3 |
| Browser h3, origin h1 | Per-hop translation | CDN/gateway logs |
| HTTP `421` | Authority/coalescing routing | `:authority` và connection context |
| HTTP `504` | Gateway upstream timeout | Proxy/origin timings |
| DNS hint h3, actual h2 | Discovery không bắt buộc usage | Handshake/fallback |
| `Alt-Svc: clear` | Alternative state bị xóa theo scope | Client stored state |
| HTTP `308` sang origin mới | Redirect chain | `Location`, credential policy |
| Cache HIT, không có origin log | Không có upstream call lượt này | Cache status |
| `200` rồi stream reset | Body có thể chưa hoàn chỉnh | END_STREAM/FIN/length |

## 28. Checklist triển khai đúng

1. Xác định **URL origin** và target authority rõ ràng.
2. Bật HTTP/1.1/2 trên HTTPS/TCP với ALPN phù hợp.
3. Bật HTTP/3/QUIC UDP listener với TLS 1.3, ALPN `h3`, certificate hợp lệ.
4. Chỉ quảng bá Alt-Svc cho protocol/host/port thực sự phục vụ được.
5. Chọn `ma` phù hợp rollout/canary/rollback; có cách phát `clear` nếu cần.
6. Test DNS HTTPS/SVCB nếu dùng, nhưng xác nhận actual handshake.
7. Test h2/h3 trên mạng có UDP bị lọc và fallback behavior.
8. Log version/ALPN/transport **per hop** và cache status.
9. Dùng request IDs/traceparent thay vì ghép stream IDs không cùng connection.
10. Giữ Host/:authority mapping và trusted forwarded-header boundaries.
11. Không chuyển credential sang origin khác trái policy khi redirect.
12. Không chia sẻ bearer tokens/cookies trong verbose/trace logs.
13. Kiểm tra cache `ETag`/`304`/`Vary` và representation integrity.
14. Có timeout/retry budget, tránh nhân bội retry giữa các layers.
15. Có idempotency cho POST/PATCH theo hợp đồng ứng dụng.
16. Đo protocol adoption, QUIC handshake success, fallback, p95/p99 và error rates.
17. Đảm bảo rollback/fallback hợp lý nếu h3 lỗi.
18. Không kết luận đã “bật h3 toàn hệ thống” chỉ từ một header Alt-Svc.

## 29. Thực hành điều tra có kiểm soát

Giả sử có endpoint lab mà bạn sở hữu với:

- TCP/443 hỗ trợ h1 và h2, TLS/ALPN phù hợp.
- UDP/443 hỗ trợ QUIC/HTTP3 và ALPN h3.
- Response health path quảng bá `Alt-Svc: h3=":443"; ma=300`.
- Logs per-hop và khả năng mô phỏng UDP blocked trong lab.

| Bài test | Cách thử | Kết quả cần xác minh |
| --- | --- | --- |
| 1 | `curl --http1.1` | Actual h1 |
| 2 | `curl --http2` | Actual h2 nếu peer chọn, hoặc fallback được ghi rõ |
| 3 | `curl --http3-only` | Actual h3 hoặc QUIC failure rõ ràng |
| 4 | `curl --alt-svc` hai lượt | Client có thể lưu/áp alternative theo policy |
| 5 | Chặn UDP trong mạng lab | H3-only fail, client hỗ trợ có thể fallback |
| 6 | Browser Network Protocol | Version mỗi request và cache source |
| 7 | Redirect khác origin | Có thể có ALPN khác ở request mới |
| 8 | CDN cache HIT | Không có origin request của lượt HIT |
| 9 | `Alt-Svc: clear` | Alternative state được xóa theo scope |
| 10 | Conditional GET nhận `304` | Cache semantics vẫn độc lập version |

Metrics nên ghi:

```text
trace_id
url_origin
request_method
client_to_edge_transport
client_to_edge_http_version
client_selected_alpn
edge_cache_status
edge_to_gateway_http_version
gateway_to_origin_http_version
http_status_if_any
response_body_complete
connection_reused_or_new
redirect_count
alt_svc_advertised
fallback_attempts
handshake_or_network_error_if_no_status
```

Không cần lưu token thật hoặc raw cookies để đo protocol.

## 30. Các ngộ nhận phổ biến

- **“HTTPS tự động là HTTP/2.”** Sai. Scheme không xác định HTTP version.
- **“Port 443 nghĩa là h3.”** Sai. TCP/443 khác UDP/443.
- **“ALPN là HTTP request header.”** Sai. ALPN là TLS extension.
- **“Client offered h2 nghĩa là server selected h2.”** Sai. Phải kiểm tra selected.
- **“Server bắt buộc chọn token ALPN đầu.”** Không phải quy tắc chung.
- **“ALPN h2 biến TCP thành QUIC.”** Sai. H2 và H3 dùng transport khác.
- **“TLS 1.3 ALPN luôn ở ServerHello.”** Không chính xác; TLS 1.3 dùng EncryptedExtensions cho lựa chọn ALPN.
- **“`h2c` là ALPN token thông thường của HTTP/2 qua HTTPS.”** Sai. H2 cleartext dùng cơ chế khác.
- **“`Upgrade: h3` đủ để tạo HTTP/3.”** Sai. H3 cần QUIC/TLS handshake.
- **“OpenSSL s_client qua TCP chứng minh HTTP/3.”** Sai. Nó không dùng QUIC.
- **“SNI và ALPN xác định HTTP resource path.”** Sai. HTTP target nằm trong Host/:authority/:path.
- **“`:authority` luôn bằng IP peer.”** Sai. Nó biểu diễn HTTP origin target.
- **“`Alt-Svc` nói request hiện tại đang h3.”** Sai. Alt-Svc chỉ quảng bá alternative.
- **“`ma=86400` là TTL của JSON body.”** Sai. Nó là tuổi của alternative advertisement.
- **“Có Alt-Svc thì client bắt buộc chuyển h3 lập tức.”** Sai. Client policy quyết định.
- **“Alternative hostname làm URL thay đổi.”** Sai. Target origin vẫn vậy.
- **“Alt-Svc giống HTTP 308 redirect.”** Sai. Redirect tạo request mới tới Location.
- **“Alternative endpoint không cần certificate cho origin gốc.”** Sai. Authority/trust vẫn cần được xác minh.
- **“DNS HTTPS/SVCB gợi ý h3 thì request bắt buộc dùng h3.”** Sai. Hints không phải actual usage.
- **“Một TLS connection chọn ALPN mới cho mỗi HTTP/2 stream.”** Sai. ALPN chọn cho connection.
- **“Connection coalescing luôn hợp lệ khi hai hosts trùng IP.”** Sai. Còn security/authority conditions.
- **“Browser h3 nghĩa là Java origin cũng h3.”** Sai. CDN có thể chuyển h3→h2→h1.
- **“`X-Forwarded-Proto: https` chứng minh HTTP/3.”** Sai. Scheme không phải HTTP version.
- **“`curl --http3` luôn ép h3 thành công.”** Sai. Có fallback/feature constraints.
- **“`curl --http3-only` fail chứng minh API hỏng.”** Sai. Có thể lỗi công cụ/UDP/h3 endpoint.
- **“Alt-Svc và DevTools h2 mâu thuẫn.”** Sai. Advertised khác actual.
- **“Response cache HIT nghĩa là origin nhận request.”** Sai. Có thể không có upstream hop.
- **“`421` luôn là ALPN failure.”** Sai. Nó liên quan target origin/connection routing.
- **“TLS/QUIC handshake fail có HTTP status 500.”** Không nhất thiết có HTTP response.
- **“`504` chứng minh UDP bị chặn.”** Sai. Gateway timeout có nhiều nguyên nhân.
- **“`200` trong headers nghĩa là nhận đủ body.”** Sai. Cần stream completion.
- **“0-RTT cho POST luôn an toàn vì đã có TLS.”** Sai. Cần chống replay/idempotency.
- **“Không nhận POST response chứng minh origin chưa commit.”** Sai. Cần đối soát.

## 31. Bài tập tự kiểm tra

**Tình huống A.** Một URL bắt đầu bằng `https://`. Có đủ bằng chứng request dùng h2/h3 không?

**Tình huống B.** Client offers `h2,http/1.1`, server selects `http/1.1`. Giao thức trên TLS/TCP connection là gì?

**Tình huống C.** Log chỉ có “ALPN offered h2”. Cần thông tin gì để xác nhận actual HTTP/2?

**Tình huống D.** Với TLS 1.3, có chính xác khi nói server luôn gửi lựa chọn ALPN trong ServerHello không?

**Tình huống E.** Chạy `openssl s_client -alpn h3` qua TCP. Có chứng minh QUIC/H3 đang hoạt động không?

**Tình huống F.** DevTools Protocol h2, response có `Alt-Svc: h3=":443"; ma=86400`. Request đó dùng protocol gì?

**Tình huống G.** Origin `api.example.test` quảng bá `Alt-Svc: h3=":443"`. Alternative hostname/port là gì?

**Tình huống H.** Origin quảng bá `h3="quic-edge.example.test:8443"`. Client có tự đổi URL thành quic-edge không?

**Tình huống I.** Client dùng alternative để tải `https://api.example.test/v1/p`. HTTP `:authority` logic cần là gì?

**Tình huống J.** `Alt-Svc: clear` có tác dụng gì với alternative state?

**Tình huống K.** `Cache-Control: max-age=60` và `Alt-Svc: ma=86400` có cùng chức năng không?

**Tình huống L.** DNS HTTPS record gợi ý h3, actual request h2. Có mâu thuẫn không?

**Tình huống M.** Client có Alt-Svc h3 nhưng UDP/443 bị chặn. Nếu cho fallback, có thể dùng gì?

**Tình huống N.** `curl --http3-only` báo binary không hỗ trợ. Có bằng chứng server không hỗ trợ h3 không?

**Tình huống O.** `curl --http3` in `version=2`. Actual protocol cho transfer là gì?

**Tình huống P.** Browser báo h3, Java origin log h1. Hãy nêu một tuyến proxy giải thích.

**Tình huống Q.** `X-Forwarded-Proto: https` có chứng minh browser dùng HTTP/3 không?

**Tình huống R.** Hai origins trỏ cùng IP nhưng certificate không hợp lệ cho origin thứ hai. Có nên coalesce mặc định không?

**Tình huống S.** Server trả `421` sau TLS ALPN h2 thành công. Vì sao vẫn xảy ra?

**Tình huống T.** HTTP `308 Location` chuyển sang files.example.test. Có phải Alt-Svc không? Request sau có thể cần ALPN mới không?

**Tình huống U.** CDN trả cache HIT qua h3 và origin không có log. Có origin HTTP/3 request nào cho lượt ấy không?

**Tình huống V.** Client nhận `:status=200` rồi QUIC stream reset giữa body. Response hoàn chỉnh không?

**Tình huống W.** POST tạo đơn đã commit nhưng response bị mất; client có nên retry sau fallback h3→h2 không kiểm soát không?

**Tình huống X.** Java 17 `HttpClient.Version.HTTP_2`, nhưng `response.version()` là HTTP_1_1. Actual version của transfer Java là gì?

**Tình huống Y.** ALPN mismatch làm TLS fail trước HTTP request. Bắt buộc có HTTP status chuẩn nào không?

**Tình huống Z.** QUIC connection đã chọn `h3` rồi chuyển mạng bằng migration. Mỗi stream có cần ALPN mới không?

**Tình huống AA.** Trình duyệt không dùng h3 dù server quảng bá Alt-Svc hợp lệ. Ba nhóm thông tin nên kiểm tra?

**Tình huống AB.** Conditional GET nhận `304`. Có body không, và việc ấy có thay Alt-Svc discovery không?

**Tình huống AC.** HTTP/3 response `Content-Encoding: br`. Cơ chế nào chọn HTTP3, nén headers và nén body?

**Tình huống AD.** Browser→CDN h3, CDN→gateway h2, gateway→origin h1. Nên báo cáo “HTTP version của request” thế nào?

### Gợi ý đáp án

1. **A:** Không. `https` là scheme; actual version do negotiation/connection quyết định.
2. **B:** HTTP/1.1 qua TLS/TCP.
3. **C:** Selected ALPN, actual transfer version và connection context.
4. **D:** Không. TLS 1.3 dùng EncryptedExtensions cho lựa chọn ALPN.
5. **E:** Không. TLS/TCP probe không mở QUIC/H3.
6. **F:** Actual `h2`; header chỉ quảng bá `h3`.
7. **G:** Host `api.example.test`, port `443`.
8. **H:** Không. Alternative endpoint khác URL target origin.
9. **I:** `api.example.test`.
10. **J:** Xóa stored alternatives theo phạm vi/semantics của `clear`.
11. **K:** Không. Một cái response freshness, một cái alternative advertisement lifetime.
12. **L:** Không. DNS hint không bảo đảm actual h3; còn network/ALPN/policy.
13. **M:** Có thể h2 hoặc h1 qua TLS/TCP theo hỗ trợ và policy.
14. **N:** Không. Đó là giới hạn binary curl.
15. **O:** HTTP/2 cho transfer đó.
16. **P:** Browser→CDN h3, CDN→gateway h2, gateway→origin h1.
17. **Q:** Không. `https` scheme không nói browser ALPN.
18. **R:** Không. Cần đủ certificate/origin authority và coalescing conditions.
19. **S:** ALPN chọn protocol, nhưng server không phục vụ `:authority` request trên connection ấy.
20. **T:** HTTP redirect. URL origin mới có thể cần connection/ALPN mới.
21. **U:** Không. CDN HIT có thể không gọi origin.
22. **V:** Không. Body chưa đủ dù status headers đã tới.
23. **W:** Không. POST có side effect; cần idempotency key/đối soát.
24. **X:** HTTP/1.1 ở chặng Java client.
25. **Y:** Không. Có thể chưa có HTTP response nào.
26. **Z:** Không. ALPN thuộc connection, không thuộc từng stream.
27. **AA:** Client capability/state; UDP/QUIC/TLS/ALPN; actual protocol/fallback per-hop logs.
28. **AB:** `304` không body; HTTP cache validation khác Alt-Svc discovery.
29. **AC:** ALPN `h3` chọn protocol; QPACK nén header fields; `br` nén body.
30. **AD:** Báo cáo per-hop h3/h2/h1, không gộp thành một version end-to-end.

---

**Ghi nhớ:** **ALPN** chọn application protocol trong **TLS handshake của connection**: `h2` hoặc `http/1.1` trên TLS/TCP, `h3` trên QUIC/TLS 1.3. **Alt-Svc** chỉ **quảng bá một alternative protocol/host/port** phục vụ cùng origin, với `ma` là thời gian hiệu lực quảng bá, không phải cache TTL của JSON; nó không tự chuyển request hiện tại và không phải HTTP `3xx` redirect. **Phiên bản thực tế** phải được xác nhận từ **selected ALPN/actual transfer, `curl %{http_version}`, Java `response.version()`, DevTools Protocol và logs từng hop**. Vì client có thể reuse/fallback/coalesce connections, lấy response từ cache hoặc đi qua CDN h3→gateway h2→origin h1, hãy luôn phân biệt **offered**, **selected**, **advertised** và **actually used**. Khi lỗi xảy ra, tách TLS/QUIC handshake failures khỏi HTTP status, xác minh response body hoàn chỉnh và **không retry POST tùy tiện** nếu không biết transaction đã commit chưa.
