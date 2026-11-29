# HTTP/3 và QUIC: nhận diện đường truyền không dựa trên TCP

Khi một ứng dụng gọi `https://api.example.com/v1/orders`, ta thường hình dung hành trình **DNS → TCP → TLS → HTTP request → HTTP response**. Mô hình đó phù hợp với **HTTP/1.1 và HTTP/2 qua HTTPS/TCP**, nhưng **không phải mọi request HTTPS đều đi qua TCP**. Với **HTTP/3**, HTTP được truyền trên **QUIC**, một giao thức vận chuyển hoạt động trên **UDP**, có cơ chế thiết lập kết nối, bảo mật, truyền lại dữ liệu và điều khiển luồng riêng.

Bài này thuộc chương **Hành trình yêu cầu** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu là nhận diện đúng đường đi của request–response từ URL, hiểu khi nào dùng HTTP/3/QUIC thay vì HTTP/2/TCP, vì sao cùng URL có thể chọn đường truyền khác nhau, và phân tích cache, redirect, content negotiation hay lỗi truyền tải **đúng tầng**.

Sau bài học, bạn cần giải thích được:

- Vì sao `https` **không đồng nghĩa** với TCP/443, và HTTP/3 thường dùng **UDP/443**.
- QUIC thiết lập kết nối, tích hợp **TLS 1.3** và dùng **ALPN `h3`** để xác định HTTP/3 như thế nào.
- HTTP/3 xử lý nhiều request bằng **QUIC streams**, tránh một dạng head-of-line blocking của HTTP/2 trên TCP nhưng vẫn có giới hạn.
- Client biết khả năng HTTP/3 qua `Alt-Svc`, bản ghi DNS HTTPS/SVCB hoặc cấu hình ra sao, và xử lý khi UDP/QUIC không hoạt động.
- Cách đọc dấu vết từ `curl`, trình duyệt hoặc packet capture để phân biệt lỗi DNS, TCP, QUIC, TLS với HTTP status code.

## 1. HTTP/3 nằm ở đâu trong hành trình request–response?

Trước khi đi sâu vào QUIC, cần tách **ngữ nghĩa HTTP** khỏi **cơ chế vận chuyển thông điệp**:

| Thành phần | HTTP/1.1 qua HTTPS | HTTP/2 qua HTTPS | HTTP/3 |
| --- | --- | --- | --- |
| URL thường gặp | `https://...` | `https://...` | `https://...` |
| Giao thức vận chuyển | TCP | TCP | **QUIC chạy trên UDP** |
| Thiết lập transport mới | TCP three-way handshake | TCP three-way handshake | QUIC handshake |
| Bảo mật | TLS trên TCP | TLS trên TCP | **TLS 1.3 tích hợp trong QUIC** |
| ALPN khi dùng HTTPS | `http/1.1` | `h2` | `h3` |
| Đơn vị trao đổi tầng HTTP | HTTP/1.1 messages | Binary frames trên HTTP/2 streams | HTTP/3 frames trên QUIC streams |
| Nhiều request trên một kết nối | Thường tuần tự, có thể mở nhiều kết nối | Multiplex nhiều stream trên một TCP connection | Multiplex nhiều QUIC stream trên một QUIC connection |
| Mất gói transport | Byte đến sau có thể chờ TCP truyền lại | TCP head-of-line blocking có thể ảnh hưởng mọi HTTP/2 stream cùng kết nối | Mất dữ liệu của stream A không buộc stream B chờ vì thứ tự byte stream A; vẫn có giới hạn chung |

Các phiên bản **giữ nguyên ngữ nghĩa HTTP cốt lõi**. `GET` vẫn là GET; `POST`, `Content-Type`, `Accept`, `ETag`, `Cache-Control`, `Location` và các status `200`, `301`, `404`, `503` vẫn có ý nghĩa ở tầng HTTP. HTTP/3 thay đổi **cách mang và mã hóa thông điệp trên đường truyền**, không thay đổi ý nghĩa của method, status code hay header.

```mermaid
flowchart TD
    A["Ứng dụng gọi https://api.example.com/orders"] --> B["Tìm endpoint / chính sách giao thức"]
    B --> C{"HTTP/3 khả dụng và được thử?"}
    C -- "Có" --> D["UDP → QUIC handshake + TLS 1.3"]
    D --> E{"QUIC và ALPN h3 thành công?"}
    E -- "Có" --> F["HTTP/3 frames trên QUIC streams"]
    E -- "Không" --> G["Client có thể thử HTTP qua TCP"]
    C -- "Chưa / không hỗ trợ" --> G
    G --> H["TCP handshake → TLS handshake"]
    H --> I{"ALPN"}
    I -- "h2" --> J["HTTP/2 frames trên TCP/TLS"]
    I -- "http/1.1" --> K["HTTP/1.1 trên TCP/TLS"]
    F --> L["HTTP response"]
    J --> L
    K --> L
```

Sơ đồ mô tả client hỗ trợ nhiều giao thức và có chính sách fallback. **Không phải mọi client đều tự động thử HTTP/3 hoặc fallback**: nếu cấu hình “chỉ HTTP/3”, QUIC thất bại có thể khiến request thất bại. DNS, kết nối và lựa chọn giao thức có thể chạy song song hoặc dùng kết nối/thông tin cache sẵn có.

## 2. UDP thiếu gì và QUIC bổ sung những gì?

**UDP (User Datagram Protocol)** cung cấp datagram tới địa chỉ IP/cổng đích, nhưng bản thân UDP không có TCP three-way handshake, không đảm bảo datagram đến nơi, không truyền lại và không duy trì thứ tự byte như TCP. Nói “HTTP/3 chạy trên UDP” **không có nghĩa request/response là những datagram mất được thì mất**.

**QUIC** là một **transport protocol có kết nối** được xây dựng trên UDP. QUIC cung cấp các cơ chế HTTP/3 cần:

1. **Thiết lập và định danh kết nối:** QUIC dùng packet, connection ID, trạng thái transport và phiên bản giao thức để mở/duy trì kết nối qua UDP.
2. **Bảo mật tích hợp:** QUIC dùng **TLS 1.3** cho xác thực, trao đổi khóa và bảo vệ packet; không đặt một TLS record layer riêng “trên UDP” như TLS qua TCP.
3. **Truyền dữ liệu tin cậy trên stream:** dữ liệu trên QUIC stream có offset, được xác nhận và truyền lại khi cần; mỗi stream mang chuỗi byte có thứ tự riêng.
4. **Phát hiện mất packet:** QUIC dùng ACK, packet number, đo RTT, phát hiện mất gói và truyền lại frame/dữ liệu cần thiết trong **packet mới**.
5. **Flow control và congestion control:** điều tiết tốc độ gửi để tránh tràn bộ đệm phía nhận và hạn chế tắc nghẽn mạng, ở mức stream và connection khi phù hợp.
6. **Connection migration:** khi địa chỉ IP hoặc cổng UDP của endpoint thay đổi, connection ID và path validation có thể giúp tiếp tục kết nối trong điều kiện hỗ trợ.

```text
HTTP/3
 ├─ HEADERS / DATA / SETTINGS / frame điều khiển HTTP/3
 └─ QUIC streams (nhiều luồng độc lập)
      ├─ Bảo vệ packet, trao đổi khóa bằng TLS 1.3 tích hợp
      ├─ ACK, truyền lại dữ liệu, congestion/flow control
      ├─ Connection ID và path validation
      └─ QUIC packets
           └─ UDP datagrams
                └─ IP / mạng
```

**Nhận diện tầng:** UDP datagram là phương tiện vận chuyển bên dưới; QUIC quản lý stream, ACK, kết nối và bảo mật; HTTP/3 quản lý request, response, header, status và frame ứng dụng. Nếu một packet mất, QUIC có thể phục hồi dữ liệu stream mà không buộc ứng dụng gửi lại toàn bộ GET.

QUIC còn có cơ chế datagram không tin cậy dạng mở rộng trong một số ứng dụng, nhưng **request/response HTTP/3 thông thường chạy trên QUIC streams tin cậy**, không dùng UDP datagram thuần để chở toàn bộ body.

## 3. Điểm kết nối HTTP/3: URL, UDP port và connection ID

Xét URL:

```text
https://api.example.com/v1/orders?limit=10
```

Scheme `https`, hostname và cổng mặc định 443 chỉ ra **origin logic**. Nếu client chọn HTTP/3 trực tiếp, nó thường thử **QUIC trên UDP tới port 443** của endpoint xác định qua DNS/cấu hình/alternative service. **443 chỉ là số cổng**, không phải tên giao thức: server có thể lắng nghe **TCP/443** cho HTTP/1.1/HTTP/2 và **UDP/443** cho HTTP/3 cùng lúc.

| Khái niệm | Ví dụ minh họa | Vai trò |
| --- | --- | --- |
| URL origin | `https://api.example.com:443` | Đích HTTP client muốn truy cập và xác thực |
| IP đích | `203.0.113.20` | Địa chỉ mạng đang thử; có thể thay đổi theo DNS/CDN |
| UDP port đích | `443` hoặc alternative port | Cổng mà QUIC endpoint lắng nghe |
| ALPN | `h3` | Giao thức ứng dụng chạy trên QUIC |
| Connection ID | Chuỗi opaque do endpoint QUIC sử dụng | Nhận diện/định tuyến QUIC connection qua một số thay đổi IP:port |
| Hostname cần xác thực | `api.example.com` | Danh tính TLS của HTTPS origin, không phải IP tra được |

Các dải IP `203.0.113.0/24` và `2001:db8::/32` trong bài chỉ dành cho tài liệu.

**UDP port nguồn** do hệ điều hành/client chọn; nó có thể thay đổi theo mạng và lần kết nối. QUIC có thể dùng nhiều connection ID trong vòng đời connection. Connection ID **không phải URL, không thay thế hostname và cũng không tự chứng minh endpoint được tin cậy**.

## 4. QUIC handshake, TLS 1.3 và ALPN: không có TCP SYN

Với HTTPS trên TCP, thứ tự thường là **TCP handshake → TLS handshake → ALPN h2/http/1.1 → HTTP**. Với HTTP/3, client gửi **QUIC Initial packet qua UDP**, khởi động QUIC handshake tích hợp TLS 1.3. Không có TCP `SYN`, `SYN–ACK`, `ACK` để mở QUIC connection.

### 4.1. Trình tự khái niệm

```mermaid
sequenceDiagram
    participant C as Client (QUIC/UDP)
    participant S as Server (QUIC/UDP)
    Note over C,S: Client biết IP và UDP port của endpoint
    C->>S: UDP datagram: QUIC Initial + TLS ClientHello
    Note right of S: Xử lý QUIC/TLS, version, connection ID
    S-->>C: QUIC Initial + Handshake chứa TLS messages
    Note left of C: Kiểm tra certificate, hostname, ALPN h3
    C->>S: QUIC Handshake: TLS Finished
    Note over C,S: Khóa phiên và QUIC handshake hoàn tất
    C->>S: HTTP/3 control stream / SETTINGS và request
    S-->>C: HTTP/3 SETTINGS / response trên request stream
```

Sơ đồ rút gọn của **full handshake thông thường**, không bắt buộc có đúng từng packet/flight như mũi tên. QUIC có thể yêu cầu **Retry** để xác minh địa chỉ, hoặc TLS có thể dùng nhánh `HelloRetryRequest`. Số packet, cách gộp packet, thời điểm gửi application data còn phụ thuộc QUIC/TLS và triển khai.

Trong handshake:

- **QUIC transport** trao đổi các transport parameter, quản lý trạng thái connection, packet number spaces, flow control và những giới hạn liên quan.
- **TLS 1.3** chạy handshake với `ClientHello`, certificate, `CertificateVerify` và `Finished` phù hợp trường hợp. Các TLS handshake message được mang trong **QUIC CRYPTO frames**.
- **SNI** giúp chọn cấu hình/chứng chỉ cho hostname. Client kiểm tra chứng chỉ hợp lệ với hostname origin, gồm chuỗi tin cậy, SAN, thời hạn và chính sách xác thực.
- **ALPN** cho biết giao thức ứng dụng: với HTTP/3 là **`h3`**. `h2` dùng cho HTTP/2 qua TLS/TCP; không phải giao thức thay thế được bật ngay bên trong một QUIC connection HTTP/3.
- Sau khi có khóa và trạng thái cần thiết, hai bên trao đổi **HTTP/3 frames trên QUIC streams**.

QUIC dùng TLS 1.3 để thiết lập khóa, **không sử dụng TLS record protocol** như trên TCP. Vì vậy trace HTTP/3 không có giai đoạn “TCP connected” rồi “TLS records” của HTTP/2. Một số packet QUIC Initial có thể được giải mã từ thông tin công khai của phiên bản QUIC; điều đó **không có nghĩa HTTP request và body được gửi công khai**. IP, port, thời điểm, kích thước và một số metadata vẫn có thể quan sát.

### 4.2. HTTP/3 vẫn cần xác thực chứng chỉ HTTPS

Ví dụ:

```text
URL:                  https://api.example.com/orders
Địa chỉ endpoint:     203.0.113.20, UDP port 443
TLS SNI:              api.example.com (nếu được gửi)
Certificate SAN:      DNS:api.example.com
ALPN:                 h3
```

Client cần xác minh chứng chỉ và hostname theo chính sách HTTPS. Một CDN hoặc endpoint thay thế phục vụ origin vẫn phải có quyền phục vụ origin và danh tính phù hợp. **DNS trỏ đúng IP và QUIC handshake kết nối được chưa đủ để chấp nhận chứng chỉ sai hostname**.

QUIC/TLS có thể dùng **session resumption** và trong những điều kiện hỗ trợ có thể gửi **0-RTT early data**. 0-RTT giảm độ trễ nhưng có nguy cơ **replay**. Không tự gửi request thay đổi trạng thái quan trọng như tạo giao dịch thanh toán dưới dạng early data nếu chưa có chính sách phù hợp, bảo vệ chống replay và kiểm soát idempotency.

### 4.3. Chi phí RTT và giới hạn của lợi ích tốc độ

Full QUIC/TLS 1.3 handshake thông thường có thể sẵn sàng cho dữ liệu ứng dụng sau khoảng **một RTT** kể từ lúc bắt đầu handshake, trong khi HTTPS/TCP mới phải trải qua **TCP handshake** rồi **TLS handshake**. HTTP/3 nhờ vậy có thể giảm độ trễ thiết lập kết nối trên mạng có RTT cao.

Tuy nhiên, **HTTP/3 không luôn nhanh hơn HTTP/2**:

- Kết nối HTTP/2/TLS đang mở có thể gửi request ngay, còn QUIC connection mới phải handshake.
- Firewall, NAT hoặc proxy có thể hạn chế UDP khiến client mất thời gian thử QUIC rồi fallback.
- Congestion, mất packet, công suất server, độ lớn body, CDN cache và khoảng cách mạng đều ảnh hưởng thời gian.
- 0-RTT/resumption phụ thuộc trạng thái phiên, tính năng và chính sách, không áp dụng cho mọi request.

**Lợi ích giảm RTT không phải lý do bỏ xác thực chứng chỉ.** TLS 1.3 của HTTP/3 vẫn phải xác thực HTTPS origin.

## 5. Làm sao client biết một origin hỗ trợ HTTP/3?

Một trình duyệt có thể truy cập cùng URL HTTPS lần đầu bằng HTTP/2/TCP, rồi sử dụng HTTP/3/QUIC ở lần sau. **URL vẫn giữ nguyên**; thay đổi là endpoint hoặc transport client lựa chọn.

### 5.1. Alt-Svc: quảng bá alternative service

Một HTTP response từ origin có thể mang header:

```http
HTTP/2 200
alt-svc: h3=":443"; ma=86400
content-type: application/json

{"ok":true}
```

Đây là **mô phỏng cách công cụ hiển thị**: HTTP/2 không gửi status-line văn bản `HTTP/2 200` trên wire. Header `Alt-Svc` báo **HTTP/3 có thể sẵn ở port 443**; `ma=86400` là thời gian tối đa tính bằng giây để client ghi nhớ quảng bá theo quy tắc/cấu hình.

Khi endpoint phục vụ trên port khác:

```http
Alt-Svc: h3=":8443"; ma=3600
```

Client có thể thử QUIC đến **UDP port 8443**, nhưng **URL origin vẫn là `https://api.example.com`**. Alternative port **không nhất thiết thay đổi `:authority` của request**. Đây **không phải HTTP redirect**.

```mermaid
sequenceDiagram
    participant C as Client
    participant H as Origin HTTPS/TCP
    participant Q as HTTP/3 QUIC endpoint
    C->>H: Request đầu qua HTTP/2 trên TCP/TLS
    H-->>C: Response + Alt-Svc: h3=":443"
    Note left of C: Ghi nhớ theo chính sách và max-age
    C->>Q: Request sau qua QUIC/UDP, TLS 1.3, ALPN h3
    Q-->>C: HTTP/3 response
    Note over C,Q: URL và HTTPS origin không đổi
```

Lưu ý:

- Client có thể không hỗ trợ HTTP/3, không lưu Alt-Svc, dùng proxy hoặc bị chính sách tổ chức chặn UDP.
- Client có thể thử QUIC song song TCP, hoặc chỉ chọn QUIC ở lần truy cập sau; thời điểm phụ thuộc implementation.
- Alt-Svc cache có thể cũ; quảng bá không đảm bảo endpoint còn reachable.
- Endpoint alternative phải đáp ứng yêu cầu xác thực và có quyền phục vụ HTTPS origin.

**`Alt-Svc` khác `Location`:** Alt-Svc mô tả cách phục vụ **cùng origin** trên endpoint/protocol thay thế; `Location` trong `301`/`302`/`307`/`308` hướng tới **URL khác** và chịu quy tắc redirect HTTP. Hai cơ chế giải quyết những vấn đề khác nhau.

### 5.2. Bản ghi DNS HTTPS/SVCB và cấu hình client

Một số client có thể đọc bản ghi **HTTPS** thuộc họ **SVCB** để tìm thông tin endpoint, ALPN, tên thay thế hoặc gợi ý kết nối. Điều đó giúp khám phá khả năng HTTP/3 mà không bắt buộc phải nhận Alt-Svc từ một response trước. Tuy nhiên:

- Bản ghi DNS **không thay TLS certificate validation**.
- Không phải mọi resolver, hệ điều hành, trình duyệt và HTTP client đều sử dụng thông tin HTTPS/SVCB giống nhau.
- Ứng dụng cũng có thể được cấu hình chủ động dùng HTTP/3 hoặc nhớ khả năng của origin từ cache trước đó.

Vì vậy **cùng một URL** có thể chạy HTTP/1.1, HTTP/2 hoặc HTTP/3 tùy môi trường, chính sách giao thức, mạng, cache và connection pool. Không suy HTTP version chỉ từ scheme `https`.

## 6. Request và response được gửi trên QUIC streams thế nào?

HTTP/3 dùng **QUIC streams** để truyền HTTP frames. Request vẫn có những thành phần logic quen thuộc:

```text
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/orders?limit=10
accept: application/json
```

Đây là **biểu diễn ý nghĩa header**, không phải chuỗi văn bản được gửi nguyên vẹn qua UDP. Trong HTTP/3:

1. Hai đầu tạo những **unidirectional streams** cần thiết, trong đó có **control stream** và frame `SETTINGS`.
2. Một request thông thường được gửi trên **client-initiated bidirectional QUIC stream** riêng để nhận cả response trên stream đó.
3. Header block được nén bằng **QPACK**, nằm trong HTTP/3 `HEADERS` frame; body nếu có nằm trong các `DATA` frame.
4. Các pseudo-header gồm `:method`, `:scheme`, `:authority`, `:path`; response có pseudo-header `:status`.
5. Nội dung JSON, HTML, file binary và content negotiation không thay đổi ý nghĩa vì đổi transport.

```mermaid
sequenceDiagram
    participant C as HTTP/3 client
    participant S as HTTP/3 server
    Note over C,S: QUIC/TLS đã thiết lập, ALPN h3
    C->>S: Control stream: SETTINGS
    S-->>C: Control stream: SETTINGS
    C->>S: Stream A: HEADERS GET /orders
    C->>S: Stream B: HEADERS GET /products
    S-->>C: Stream B: HEADERS :status 200, DATA
    S-->>C: Stream A: HEADERS :status 200, DATA
    Note over C,S: Hai stream có thể hoàn thành khác thứ tự
```

**Không có request-line văn bản** `GET /orders HTTP/3` trên wire. Công cụ như `curl` có thể hiển thị `HTTP/3 200` để người dùng đọc. HTTP/3 cũng không dùng header `Connection: keep-alive` của HTTP/1.1; những trường hop-by-hop không được chuyển nguyên xi sang HTTP/3.

### 6.1. QPACK và tính độc lập của stream

HTTP/3 dùng **QPACK** để nén header thay cho **HPACK** của HTTP/2. QPACK được thiết kế để phù hợp với nhiều QUIC streams độc lập và giảm phụ thuộc gây chặn. Một header block có thể tham chiếu dynamic table; nếu thông tin cần giải mã chưa đến, **việc giải mã header của một stream vẫn có thể bị chặn**.

Vì vậy không nên diễn giải “HTTP/3 không còn head-of-line blocking” là “không bao giờ có stream nào bị chậm bởi tài nguyên hoặc trạng thái khác”. Lợi ích chính là QUIC **không buộc mọi byte của các stream cùng connection phải đi theo một thứ tự byte TCP duy nhất**.

### 6.2. Mất packet ảnh hưởng tới stream nào?

Giả sử hai request đang chạy trên hai QUIC streams:

```text
QUIC connection
  ├─ Stream A: GET /large-file
  │    ├─ DATA đoạn 1
  │    ├─ DATA đoạn 2 (packet bị mất)
  │    └─ DATA đoạn 3 → đợi đoạn 2 để đọc theo thứ tự ở stream A
  │
  └─ Stream B: GET /health
       └─ HEADERS + DATA → có thể hoàn thành độc lập
```

Trong HTTP/2/TCP, mất một TCP segment có thể giữ lại các byte phía sau, nên frame của stream khác cũng có thể chờ. Với QUIC, **mất dữ liệu trên A không tự tạo transport head-of-line blocking cho B**.

Nhưng các stream **vẫn chia sẻ** congestion window, băng thông và connection-level flow control. B có thể chậm vì đường truyền nghẽn, QPACK dependency, server scheduling hoặc packet của chính B bị mất. Không hứa HTTP/3 giải quyết mọi nguyên nhân latency.

## 7. Connection migration, NAT rebinding và connection ID

Với TCP, kết nối thường gắn với cặp endpoint IP/cổng. Nếu thiết bị chuyển từ Wi-Fi sang mạng di động và IP đổi, TCP connection đang mở thường không tiếp tục được chỉ bằng cách thay địa chỉ nguồn.

QUIC có cơ chế **connection ID** giúp endpoint nhận diện connection dù địa chỉ IP/cổng UDP thay đổi. **Path validation** giúp xác minh đường mạng mới và hạn chế rủi ro khuếch đại lưu lượng.

```text
Trước:
  Wi-Fi client  10.0.0.25:51515 --UDP/QUIC--> Edge 203.0.113.20:443

Sau khi thay mạng/NAT rebinding:
  LTE client   10.20.0.8:60991 --UDP/QUIC--> Edge 203.0.113.20:443

Nếu hai đầu hỗ trợ và đường mới được xác minh,
QUIC connection có thể tiếp tục với connection ID thích hợp.
```

Có những giới hạn cần hiểu:

- **Không phải mọi thay đổi mạng đều migration thành công**: chính sách endpoint, connection ID, path validation, NAT/firewall, idle timeout hoặc ngắt mạng quá lâu có thể buộc mở connection mới.
- QUIC có thể dùng **nhiều connection ID** trong vòng đời connection nhằm hỗ trợ vận hành và bảo vệ riêng tư.
- Migration không làm đổi HTTPS origin, hostname cần xác thực hoặc HTTP method/status.
- Migration **khác HTTP redirect**: redirect tạo request theo URL trong `Location`, có thể mở connection mới tới origin khác.

Khả năng migration đặc biệt hữu ích ở mạng di động, nhưng không đồng nghĩa “upload không bao giờ gián đoạn” trong mọi tình huống.

## 8. HTTP/3 thất bại thì request đi đâu?

Khi UDP bị firewall/NAT/proxy giới hạn hoặc endpoint QUIC không phản hồi, client có thể dùng **HTTP/2 hoặc HTTP/1.1 qua TCP/TLS** nếu chính sách cho phép và origin có hỗ trợ.

```mermaid
flowchart TD
    A["Client biết origin có thể hỗ trợ h3"] --> B["Thử UDP/QUIC tới endpoint"]
    B --> C{"QUIC + TLS + ALPN h3 thành công?"}
    C -- "Có" --> D["HTTP/3 request"]
    C -- "Không" --> E{"Client cho phép fallback?"}
    E -- "Có" --> F["Mở hoặc dùng TCP/TLS connection"]
    F --> G["ALPN h2 hoặc http/1.1"]
    G --> H["Gửi request qua HTTP/2 hoặc HTTP/1.1"]
    E -- "Không" --> I["Báo lỗi transport/protocol"]
    D --> J["Đọc HTTP response"]
    H --> J
```

**Fallback không biến QUIC thành TCP:** client chọn **một kết nối/giao thức khác**. Nhiều client có thể thử QUIC và TCP gần đồng thời, còn cấu hình **chỉ HTTP/3** có thể không fallback.

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Không phân giải được hostname | DNS/cache/VPN/proxy sai | Kiểm tra DNS trước khi kết luận QUIC lỗi |
| TCP/443 hoạt động, UDP/443 không | Firewall/NAT/proxy chặn UDP, QUIC endpoint chưa bật | Kiểm tra UDP, log QUIC; so `--http3-only` với `--http2` |
| UDP gửi đi nhưng QUIC handshake timeout | Endpoint không lắng nghe hoặc gói hai chiều bị chặn/mất | Quan sát QUIC Initial/response, routing, timeout |
| TLS/QUIC hostname/certificate mismatch | Chứng chỉ endpoint không hợp lệ cho origin | Kiểm tra SAN, trust store, hostname, Alt-Svc |
| ALPN không thống nhất `h3` | Client/server không có protocol chung trên QUIC | Kiểm tra tính năng client và cấu hình h3 |
| Lần đầu h2, lần sau h3 | Client vừa học `Alt-Svc` hoặc dùng cache/cấu hình | Quan sát Alt-Svc, HTTPS/SVCB và protocol thực tế |
| Nhận `HTTP/3 404` hoặc `HTTP/3 503` | **Đã có HTTP response** | Kiểm tra URL, route, ứng dụng, gateway/upstream |
| Browser vẫn h2 dù server quảng bá h3 | Proxy, firewall, client hoặc cache chưa phù hợp | Kiểm tra browser DevTools, policy và mạng |
| Request sau timeout khi connection idle | Idle timeout, NAT mapping, connection close | Kiểm tra lifetime, log QUIC, retry |

**UDP không có TCP connect handshake**, nên dùng riêng công cụ thử TCP port 443 không xác nhận HTTP/3. Ngược lại, nhìn thấy UDP datagram tới port 443 cũng **không chứng minh** QUIC/TLS/HTTP/3 đã thành công.

### 8.1. Phân biệt transport failure và HTTP response

- **DNS `NXDOMAIN`:** client chưa có địa chỉ phù hợp. Không có HTTP `404` chỉ vì DNS tên không tồn tại.
- **QUIC handshake timeout/TLS alert:** lỗi trước khi có HTTP response hợp lệ; không tự suy ra HTTP `500`.
- **HTTP `429`, `503` hoặc `504`:** tầng HTTP đã trả response, có thể do gateway/proxy tạo; xem `Retry-After`, upstream và chính sách retry.
- **HTTP `301`/`308`:** redirect ở tầng HTTP; HTTP version không đổi ý nghĩa `Location` hay quy tắc giữ method của status.
- **Mất packet UDP:** QUIC có thể phục hồi dữ liệu stream mà không cần retry cả request. Nếu connection bị đứt sau khi request được gửi, retry phải cân nhắc **idempotency** và khả năng server đã xử lý.

Không tự retry POST tạo thanh toán một cách mù quáng chỉ vì transport lỗi: server có thể đã nhận và xử lý request dù response chưa tới client. Cơ chế idempotency key hoặc kiểm tra trạng thái nghiệp vụ có thể cần thiết.

## 9. Hai đường HTTPS tới cùng một origin

Một HTTPS origin có thể phục vụ đồng thời:

```text
                       https://api.example.com/orders
                                    |
                    +---------------+--------------+
                    |                              |
                HTTP/2 (h2)                    HTTP/3 (h3)
                    |                              |
               HTTP/2 frames                  HTTP/3 frames
                    |                              |
                TLS records                 QUIC streams/frames
                    |                              |
                   TCP                         QUIC + TLS 1.3
                    |                              |
                    IP                             UDP
                                                   |
                                                   IP
```

Ở nhánh trái, TCP có chức năng thứ tự byte và truyền lại; TLS nằm trên TCP. Ở nhánh phải, QUIC dùng UDP và tích hợp TLS 1.3 để bảo vệ packet và cung cấp cơ chế vận chuyển tin cậy. **Cả hai vẫn là HTTPS** và cần chứng chỉ hợp lệ cho hostname.

| Câu hỏi chẩn đoán | HTTP/2/TCP | HTTP/3/QUIC |
| --- | --- | --- |
| Có tra DNS cho endpoint không? | Thường có khi mở kết nối mới | Cũng thường có, có thể có Alt-Svc/SVCB |
| Có TCP `SYN` không? | **Có** khi mở TCP connection mới | **Không** cho connection HTTP/3 |
| Có TLS không? | **Có**, TLS trên TCP | **Có**, TLS 1.3 tích hợp trong QUIC |
| ALPN thường là gì? | `h2` | `h3` |
| Port 443 thường dùng với gì? | TCP/443 | UDP/443 hoặc UDP alternative port |
| Có nhiều request một kết nối không? | Có, nhờ HTTP/2 streams | Có, nhờ QUIC streams |
| Mất gói làm các stream khác chờ vì thứ tự byte transport? | Có thể, do TCP head-of-line blocking | Không theo cùng cách TCP; vẫn còn congestion và giới hạn chung |
| Đổi IP client có giữ connection được không? | Thông thường không | **Có thể**, nếu migration/path validation thành công |

## 10. Thực hành quan sát HTTP/3, QUIC và fallback

Dùng endpoint HTTPS bạn được phép thử nghiệm. `example.com` là tên miền dùng cho tài liệu và **không bảo đảm hiện bật HTTP/3**. `--http3-only` thất bại trên endpoint không hỗ trợ `h3` **không chứng minh máy bạn hỏng QUIC**.

### 10.1. Kiểm tra curl

**Windows PowerShell:**

```powershell
# Kiểm tra phiên bản và tính năng build
curl.exe --version

# HTTPS/TCP: thử HTTP/2
curl.exe -v --http2 https://example.com/

# Thử HTTP/3, hành vi fallback tùy bản curl
curl.exe -v --http3 https://example.com/

# Chỉ HTTP/3: có thể thất bại nếu endpoint/mạng không hỗ trợ
curl.exe -v --http3-only https://example.com/

# Mốc thời gian và giao thức thực tế
curl.exe -sS -o NUL --http3 -w 'http=%{http_version} ip=%{remote_ip} port=%{remote_port} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' https://example.com/
```

**Linux/macOS:**

```bash
curl --version
curl -v --http2 https://example.com/
curl -v --http3 https://example.com/
curl -v --http3-only https://example.com/

curl -sS -o /dev/null --http3 \
  -w 'http=%{http_version} ip=%{remote_ip} port=%{remote_port} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  https://example.com/
```

Đọc theo thứ tự:

1. Xem `curl --version` có tính năng **HTTP3** hay không. Bản build thiếu HTTP3 có thể báo không hỗ trợ `--http3` hoặc `--http3-only`, không liên quan đến server.
2. `--http2` đề nghị dùng HTTP/2 theo khả năng client và server; phiên thực tế có thể khác. Đọc verbose output và `http_version`.
3. `--http3` có thể thử HTTP/3 và fallback sang TCP trong các bản curl hỗ trợ; `--http3-only` cố chỉ dùng HTTP/3. Xem log và tài liệu đúng phiên bản công cụ.
4. `remote_port` cho biết port nhưng **không đủ** xác định UDP hay TCP. Kết hợp `http_version`, verbose log và capture nếu cần.
5. `time_connect`, `time_appconnect`, `time_total` là những **mốc tích lũy** theo công cụ. Khi sử dụng HTTP/3, không diễn giải `time_connect` là thời gian TCP three-way handshake.
6. Proxy hoặc Alt-Svc cache của công cụ có thể ảnh hưởng lựa chọn giao thức; ghi rõ phiên bản curl, flags, mạng và endpoint.

Một số bản curl hỗ trợ tùy chọn lưu/đọc Alt-Svc để quan sát quảng bá qua nhiều lần gọi; việc này phụ thuộc tính năng của bản build, không cần thiết cho bước kiểm tra giao thức cơ bản.

### 10.2. Quan sát bằng trình duyệt

Trong DevTools của trình duyệt hỗ trợ, mở **Network**, bật cột **Protocol** (tên có thể khác theo trình duyệt), sau đó tải một HTTPS origin có bật HTTP/3. Quan sát:

- `h3` nghĩa là request đang dùng HTTP/3; `h2` nghĩa là request đó dùng HTTP/2.
- Response header `alt-svc` nếu có có thể công bố khả năng dùng h3 về sau, **không chứng minh request hiện tại dùng h3**.
- Redirect chain: mỗi hop có thể dùng protocol khác nhau và đi tới origin khác.
- Timing, connection reuse, response status: phân biệt handshake time với thời gian xử lý ứng dụng.
- VPN, proxy hoặc mạng công ty có thể ảnh hưởng lựa chọn giao thức.

Không đoán HTTP version từ biểu tượng ổ khóa hay scheme HTTPS; cả HTTP/1.1, HTTP/2 và HTTP/3 đều có thể bảo vệ dữ liệu bằng TLS.

### 10.3. Quan sát packet: TCP SYN hay QUIC Initial?

Khi có quyền capture trên máy kiểm thử, lọc theo endpoint, **TCP port 443** và **UDP port 443** (hoặc UDP alternative port) bằng Wireshark/tcpdump:

- HTTPS/TCP mới thường thấy `SYN → SYN-ACK → ACK`, rồi TLS handshake và dữ liệu mã hóa.
- HTTP/3 thường thấy **UDP datagrams chứa QUIC packets**, ví dụ QUIC Initial, thay vì TCP SYN của chính connection đó.
- HTTP/3 request headers và body được **mã hóa**, nên capture đơn thuần thường không thể đọc trực tiếp nếu không có khả năng giải mã hợp lệ.
- Không thấy QUIC packet có thể do connection đã mở trước khi bắt đầu capture, kết nối qua proxy, client đang dùng h2, hoặc capture sai giao diện mạng.

Để khẳng định phiên bản HTTP, kết hợp packet trace với log tầng ứng dụng/DevTools; chỉ một UDP packet đơn lẻ không chứng minh đã có request và response HTTP/3.

## 11. Case study: cùng URL, hai đường truyền

Browser gọi:

```text
GET https://api.example.com/catalog?lang=vi
```

**Lần 1:**

```text
DNS → IP CDN
TCP/443 connected
TLS 1.3, ALPN: h2
HTTP/2 response: 200 OK
Alt-Svc: h3=":443"; ma=3600
```

**Lần 2:**

```text
UDP/443 → QUIC Initial / Handshake
TLS 1.3 trong QUIC, ALPN: h3
HTTP/3 request: GET /catalog?lang=vi
HTTP/3 response: 304 Not Modified
```

Phân tích:

1. **URL có thay đổi không?** Không: origin, path và query của ứng dụng vẫn như cũ.
2. **Vì sao lần 2 không thấy TCP SYN?** Client dùng HTTP/3/QUIC qua UDP, không mở TCP cho connection HTTP/3.
3. **Ai quyết định ALPN `h3`?** Client đề nghị và endpoint/server lựa chọn giao thức chung qua TLS handshake trong QUIC.
4. **`304` có phải lỗi QUIC không?** Không. Đó là HTTP status cho yêu cầu có điều kiện khi cache validation phù hợp; xem `If-None-Match` hoặc `If-Modified-Since`. HTTP/3 không tự sinh ra `304`.
5. **Nếu UDP/443 bị chặn?** Browser có thể dùng HTTP/2/TCP hoặc HTTP/1.1/TCP nếu cho phép fallback.
6. **Nếu có HTTP `307` tới host khác?** Client áp ngữ nghĩa redirect, chọn origin mới và kết nối thích hợp; đây không phải connection migration.

## 12. Câu hỏi tự kiểm tra

### Câu 1. “HTTP/3 không dùng TCP nên dữ liệu không được truyền lại nếu mất gói?”

**Đáp án:** Sai. UDP không có độ tin cậy của TCP, nhưng **QUIC bổ sung ACK, phát hiện mất và truyền lại dữ liệu stream**. HTTP request/response thông thường vẫn chạy trên luồng tin cậy.

### Câu 2. “Server bật UDP/443 là browser chắc chắn dùng HTTP/3?”

**Đáp án:** Sai. Client cần hỗ trợ h3, thông tin khám phá/cấu hình, đường UDP/QUIC hoạt động, TLS 1.3 với chứng chỉ hợp lệ và **ALPN `h3`**. Browser có thể vẫn dùng h2.

### Câu 3. “Nhận `Alt-Svc: h3=":8443"` nghĩa là phải đổi URL sang `https://api.example.com:8443`?”

**Đáp án:** Sai. Alt-Svc quảng bá một **alternative service** tại port khác cho **cùng origin logic**; URL và request authority vẫn thuộc origin ban đầu.

### Câu 4. “Mất packet stream A thì stream B chắc chắn không bị chậm?”

**Đáp án:** Không hoàn toàn. QUIC tránh transport head-of-line blocking do thứ tự byte TCP giữa streams, nhưng vẫn có **chia sẻ congestion, băng thông, flow control**, cùng những phụ thuộc khác như QPACK.

### Câu 5. “QUIC handshake timeout nhưng HTTP/2 trả 200: API hỏng?”

**Đáp án:** Chưa có căn cứ kết luận API hỏng. Đường UDP/QUIC hoặc endpoint h3 có thể gặp vấn đề trong khi HTTP/2/TCP vẫn hoạt động; kiểm tra firewall, NAT, proxy, endpoint và kết quả `--http3-only`.

### Câu 6. “QUIC hỗ trợ connection migration, đổi Wi-Fi sang LTE luôn giữ nguyên phiên?”

**Đáp án:** Sai. Connection ID và path validation hỗ trợ **khả năng** di trú, không bảo đảm thành công qua mọi mạng hoặc sau mọi timeout.

### Câu 7. “HTTP/3 thay đổi ý nghĩa `GET`, `POST`, `ETag` và `503`?”

**Đáp án:** Không. **Ngữ nghĩa HTTP giữ nguyên**. Các quy tắc cache, redirect, idempotency và retry vẫn áp dụng theo HTTP.

## 13. Những điều cần nhớ

1. **HTTP/3 chạy trên QUIC/UDP**, không có TCP three-way handshake cho connection HTTP/3. HTTP/1.1 và HTTP/2 qua TCP có thể cùng tồn tại với h3 ở một origin.
2. **QUIC cung cấp độ tin cậy trên stream**, ACK, phục hồi mất packet, flow/congestion control và connection ID dù UDP bên dưới không cung cấp chúng.
3. **TLS 1.3 tích hợp trong QUIC** và vẫn yêu cầu xác thực chứng chỉ HTTPS. **ALPN `h3`** chỉ định HTTP/3; HTTP/2/TCP thường dùng `h2`.
4. **HTTP/3 multiplex nhiều QUIC streams**, tránh head-of-line blocking do thứ tự byte TCP giữa streams nhưng không xóa mọi nguyên nhân gây chậm.
5. **`Alt-Svc`, DNS HTTPS/SVCB và cấu hình client** giúp khám phá h3; quảng bá hỗ trợ không đảm bảo request hiện tại dùng HTTP/3.
6. **Khi QUIC thất bại, client có thể fallback sang HTTP/2 hoặc HTTP/1.1 qua TCP** nếu được phép. UDP packet thành công không đồng nghĩa HTTP response thành công.
7. **HTTP semantics không đổi**: method, status, headers, body, conditional request, cache và redirect giữ ý nghĩa khi đổi transport.

Khi đọc một HTTP request–response, hãy xác định **URL/origin → chọn endpoint → TCP hay UDP/QUIC → TLS/chứng chỉ → ALPN/HTTP version → HTTP request/response**. Nhận diện đúng đường truyền giúp bạn phân tích timeout, retry, handshake, cache và phản hồi HTTP chính xác.
