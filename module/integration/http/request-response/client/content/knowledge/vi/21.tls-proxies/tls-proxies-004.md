# SNI, ALPN và thương lượng HTTP/2

Một ứng dụng Java gọi API đối tác qua HTTPS. Trên máy phát triển, request trả HTTP 200; khi đi qua proxy ở môi trường doanh nghiệp, client chỉ còn dùng HTTP/1.1. Đổi địa chỉ sang IP để “bỏ qua DNS” thì TLS báo sai chứng chỉ. Một môi trường khác mở được TLS nhưng trả lỗi **HTTP/2 protocol negotiation**. Những hiện tượng đó thường bị gom chung thành “SSL lỗi”, dù bản chất rất khác nhau.

**SNI (Server Name Indication)** giúp phía nhận TLS biết **tên máy chủ** client muốn kết nối để chọn cấu hình/chứng chỉ thích hợp. **ALPN (Application-Layer Protocol Negotiation)** giúp hai bên chọn **giao thức ứng dụng** trên kết nối TLS, chẳng hạn **h2** hoặc **http/1.1**. **HTTP/2** là giao thức HTTP có framing nhị phân, multiplexing các streams và flow control, chỉ được dùng khi cả client lẫn server/hop hỗ trợ và thỏa thuận phù hợp.

Bài học thuộc chương **TLS và proxy**, trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy từ URI, header, HTTP methods/responses đến authentication, timeout, retry và connection management; thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử mạng bất thường. Trọng tâm là **SNI, ALPN và thương lượng HTTP/2 khi gọi dịch vụ qua HTTPS và proxy**.

Sau bài học, bạn có thể:

1. Phân biệt **DNS hostname**, **SNI hostname**, **certificate SAN**, **HTTP Host / :authority** và địa chỉ IP socket.
2. Mô tả ClientHello, SNI, ALPN, handshake TLS và thời điểm HTTP/2 bắt đầu truyền dữ liệu.
3. Hiểu **h2**, **http/1.1**, **h2c** và vì sao một yêu cầu “ưu tiên HTTP/2” có thể fallback.
4. Cấu hình và kiểm tra giao thức thực tế bằng **JDK HttpClient**, **Spring WebClient/Reactor Netty**, **OkHttp**, cùng các công cụ CLI.
5. Phân tích **forward proxy dùng CONNECT**, reverse proxy, TLS interception, các chặng HTTP/2 → HTTP/1.1.
6. Chẩn đoán sai SNI, không có ALPN overlap, chứng chỉ không khớp, HTTP/2 stream resets và proxy misconfiguration.
7. Phối hợp TLS/HTTP/2 với pool, timeout, retry, xác thực Bearer và observability mà không tạo rủi ro lộ credential.
8. Thiết kế kiểm thử ALPN/TLS bằng server có chứng chỉ thử nghiệm, đo giao thức thực và thử các lỗi có chủ đích.

> **Môi trường ví dụ:** Java 17+, Spring Framework 6.x, Reactor Netty tương thích và OkHttp 4.x khi dùng các API test. Cú pháp/tùy chọn có thể khác theo phiên bản JDK, JSSE provider, Netty TLS provider, curl/OpenSSL và proxy. Dùng các domain có hậu tố example.com/example.test chỉ để minh họa. Mọi khóa/chứng chỉ/token trong test phải là dữ liệu thử nghiệm; **không tắt xác minh TLS trong production**.

## 1. SNI, ALPN và HTTP/2 nằm ở những tầng nào?

Một HTTPS request không bắt đầu bằng việc gửi GET. Thứ tự phổ biến:

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant DNS as DNS resolver
    participant S as TLS/HTTP server
    C->>DNS: Resolve api.example.com
    DNS-->>C: Địa chỉ IP
    C->>S: TCP connection tới IP:443
    C->>S: TLS ClientHello: SNI=api.example.com, ALPN=[h2,http/1.1]
    Note over C,S: TLS handshake, chứng chỉ và chọn giao thức
    S-->>C: TLS negotiation: ALPN=h2, certificate phù hợp
    C->>C: Validate certificate/hostname và handshake
    C->>S: HTTP/2 connection preface + SETTINGS
    S-->>C: HTTP/2 SETTINGS
    C->>S: HEADERS stream 1: GET /v1/items, :authority=api.example.com
    S-->>C: HEADERS/DATA stream 1: 200 và body
~~~

### 1.1. Tên gọi dễ nhầm

| Thành phần | Tầng | Nó trả lời câu hỏi gì? | Ví dụ |
| --- | --- | --- | --- |
| **DNS hostname** | DNS / URI | Tên cần tra cứu để tìm IP kết nối? | api.example.com |
| **Socket remote address** | TCP/IP | Client kết nối tới địa chỉ/port nào? | 203.0.113.20:443 |
| **TLS SNI** | TLS ClientHello | Client muốn server ảo mang tên nào? | api.example.com |
| **Certificate SAN** | X.509 + TLS validation | Chứng chỉ có hợp lệ với tên trong URI không? | DNS:api.example.com |
| **ALPN offer** | TLS handshake | Client hỗ trợ giao thức ứng dụng nào? | h2, http/1.1 |
| **ALPN selection** | TLS handshake | Hai phía chọn giao thức nào trên kết nối này? | h2 |
| **HTTP/1.1 Host** | HTTP/1.1 request | Request nhắm tới authority nào? | Host: api.example.com |
| **HTTP/2 :authority** | HTTP/2 HEADERS | Authority của request/stream? | :authority=api.example.com |

Các giá trị thường nhất quán nhưng **không đồng nhất**. DNS IP có thể trỏ tới load balancer phục vụ nhiều host; một TLS server có thể dùng chứng chỉ wildcard; một HTTP/2 connection có thể chứa nhiều streams. Thay **Host** header không tự thay đổi SNI đã gửi trước đó trong TLS handshake.

### 1.2. Phân biệt điều kiện trước và sau handshake

~~~text
Trước TLS:
  URI -> DNS -> TCP.

Trong TLS:
  ClientHello SNI và ALPN offer.
  Server lựa chọn cấu hình TLS/chứng chỉ + ALPN.
  Client xác minh chuỗi chứng chỉ và hostname.

Sau TLS:
  Nếu chọn h2: dùng HTTP/2 preface, SETTINGS, frames/streams.
  Nếu chọn http/1.1: dùng HTTP/1.1 request line, headers, body.
~~~

**SNI không phải HTTP Host**, **ALPN không xác thực người dùng** và **HTTP/2 không tự bảo đảm API trả 200**. Mỗi tầng có failure modes và log riêng.

## 2. SNI: giúp TLS server chọn đúng virtual host

Trên một IP và port 443, reverse proxy/load balancer có thể phục vụ nhiều domain:

~~~text
203.0.113.20:443
  api.example.com      -> certificate + HTTP route A
  billing.example.com  -> certificate + HTTP route B
  assets.example.com   -> certificate + HTTP route C
~~~

Trước khi nhận HTTP headers, TLS server đã phải chọn certificate. **SNI** là TLS extension cho phép client báo tên server đích ngay trong **ClientHello**. Server có thể dùng thông tin này để lựa chọn **TLS virtual host**, chứng chỉ và policy thích hợp.

### 2.1. Vì sao truy cập IP trực tiếp thường thất bại?

Giả sử:

~~~text
URL dùng đúng:
  https://api.example.com/v1/items
  DNS -> 203.0.113.20
  SNI -> api.example.com
  Certificate SAN -> DNS:api.example.com

URL đổi sang IP:
  https://203.0.113.20/v1/items
  TCP -> cùng 203.0.113.20
  SNI -> có thể không gửi DNS hostname
  Verify hostname -> so với IP 203.0.113.20
~~~

Nếu chứng chỉ không có **IP SAN** phù hợp, xác minh TLS sẽ thất bại. Ngay cả khi kết nối TCP tới cùng một IP, server cũng có thể chọn certificate mặc định do không nhận SNI hostname mong muốn.

**Không sửa bằng cách tắt hostname verification**. Để kiểm thử một IP cố định nhưng giữ hostname logic, hãy dùng DNS override **chỉ trong môi trường test** hoặc lệnh CLI hỗ trợ phân giải tùy chỉnh, vẫn giữ URL host và kiểm tra chứng chỉ bình thường.

### 2.2. SNI chọn server, không tự kiểm tra danh tính server

Một client có thể gửi **SNI=api.example.com**, nhưng server ác ý vẫn có thể trả chứng chỉ cho tên khác. Client phải xác minh:

1. Certificate chain có dẫn tới trust anchor được tin cậy?
2. Certificate còn hiệu lực và thỏa policy TLS?
3. Hostname trong URL có được chứng chỉ bao phủ theo SAN và thuật toán xác minh tương ứng?
4. Có yêu cầu mTLS/certificate pinning hoặc policy doanh nghiệp riêng hay không?

**SNI là thông tin định tuyến trong handshake**, không phải bằng chứng rằng server trả đúng chứng chỉ. Kiểm tra certificate/hostname là bước độc lập và bắt buộc.

### 2.3. SNI và tên IDN / địa chỉ IP

SNI **host_name** thường biểu diễn DNS hostname theo quy tắc TLS/SNI, không phải một địa chỉ IP thô. Với domain quốc tế hóa (IDN), việc chuẩn hóa tên/Punycode/IDNA theo stack cần nhất quán; tránh tự ghép Unicode hostname không chuẩn vào ClientHello.

Khi dùng URL với IP literal, nhiều JSSE/HTTP clients không gửi SNI DNS hostname; điều này có thể hợp lệ. Đừng assert “thiếu SNI chắc chắn là lỗi mạng” khi target là IP hoặc khi có cơ chế bảo vệ ClientHello khác được triển khai.

### 2.4. SNI có được mã hóa không?

Trong TLS thông thường, SNI ở **ClientHello** truyền thống có thể quan sát bởi các thiết bị trên đường truyền, kể cả khi nội dung HTTP sau handshake đã được mã hóa. TLS 1.3 không mặc nhiên che SNI. **Encrypted ClientHello (ECH)** là cơ chế bổ sung khi client/server/DNS hỗ trợ và triển khai phù hợp.

Không giả định rằng bật TLS 1.3 đồng nghĩa SNI đã được bảo mật khỏi tất cả trung gian, và cũng không giả định client Java/Netty/OkHttp của bạn tự hỗ trợ ECH chỉ vì JDK có TLS 1.3.

### 2.5. SNI khác HTTP Host và :authority

Một request có thể có:

~~~text
TLS SNI: api.example.com
HTTP/1.1 Host: billing.example.com
~~~

hoặc với HTTP/2:

~~~text
TLS SNI: api.example.com
HTTP/2 :authority: billing.example.com
~~~

Đây là tình huống cần **chính sách rõ ràng**. Reverse proxy có thể kiểm tra sự khớp hoặc trả **421 Misdirected Request** nếu request được gửi trên kết nối không phù hợp với authority. Không tạo sự lệch tên để “lách” routing/authorization; nếu cần domain fronting, hãy tuân thủ hợp đồng của provider và security policies, không tự coi khác SNI và authority là hợp lệ.

## 3. ALPN: chọn giao thức ứng dụng ngay trong TLS handshake

**ALPN** là TLS extension cho phép client và server thỏa thuận một giao thức ứng dụng được hỗ trợ chung, tránh phải đoán bytes ứng dụng sau khi TLS đã mở.

Ví dụ client đề xuất theo thứ tự ưu tiên:

~~~text
ClientHello:
  SNI = api.example.com
  ALPN = ["h2", "http/1.1"]

Server TLS stack:
  Supported = ["http/1.1", "h2"]
  Selects = "h2" (theo policy server)
~~~

Giá trị **h2** và **http/1.1** là **ALPN protocol identifiers**, không phải URL paths hoặc HTTP header values. Server chọn giao thức được cả hai phía hỗ trợ theo chính sách. **Thứ tự client đưa ra không bắt buộc server phải chọn phần tử đầu tiên.**

### 3.1. ALPN hoàn thành trước HTTP request

Sau handshake, hai phía đã biết giao thức sẽ dùng trên **TLS connection** đó:

- Nếu chọn **h2**, client gửi HTTP/2 connection preface/SETTINGS và frames nhị phân.
- Nếu chọn **http/1.1**, client gửi request line + HTTP/1.1 headers/body.
- Nếu không có lựa chọn chung, hành vi phụ thuộc server/transport: handshake có thể lỗi với thông báo ALPN, hoặc với cấu hình tương thích/ngầm định một bên có thể tiếp tục HTTP/1.1 khi không có ALPN.

Đừng suy rằng “TLS bắt tay thành công” đồng nghĩa HTTP/2 đã được chọn. Phải quan sát **negotiated application protocol** hoặc **response HTTP version**.

### 3.2. Ví dụ các tình huống chọn giao thức

| Client offer | Server hỗ trợ | Kết quả có thể có | Cần xác minh |
| --- | --- | --- | --- |
| h2, http/1.1 | h2, http/1.1 | **h2** khi server chọn h2. | Application protocol thực. |
| h2, http/1.1 | Chỉ http/1.1 | **http/1.1** nếu được chọn/fallback hợp lệ. | Hỗ trợ fallback ở client. |
| Chỉ h2 | Chỉ http/1.1 | Không có giao thức chung, kết nối/request có thể lỗi. | ALPN và client policy. |
| Chỉ http/1.1 | Có h2 | **http/1.1** khi cả hai cho phép. | Không đổ lỗi cho chứng chỉ. |
| Không có ALPN | HTTP/1.1 server truyền thống | Có thể dùng HTTP/1.1. | Client stack và host policy. |
| h2 được chọn | Server gửi HTTP/1.1 bytes | Protocol error sau TLS. | Proxy/server cấu hình mâu thuẫn. |

Một số server không chấp nhận TLS kết nối nếu ALPN không hợp lệ; một số client chỉ hỗ trợ h2 có thể fail thay vì fallback. Không khẳng định **mọi** HTTP/2 request tự fallback trong mọi môi trường.

### 3.3. ALPN là lựa chọn trên một TLS connection

Khi ALPN đã chọn **h2**, giao thức không tự chuyển thành HTTP/1.1 giữa chừng cho một request khác trên **cùng connection**. Muốn dùng giao thức khác, client cần một kết nối mới hoặc một cơ chế giao thức khác được thiết kế rõ.

Trong HTTP/2, nhiều requests được multiplex thành streams **trên cùng một connection đã thương lượng h2**. Thay URL path hoặc gửi header khác không chạy lại TLS ALPN.

### 3.4. h2, h2c và h3 không giống nhau

| Tên | Ý nghĩa | Cơ chế thỏa thuận điển hình |
| --- | --- | --- |
| **h2** | HTTP/2 qua TLS. | ALPN identifier **h2** trên TLS. |
| **http/1.1** | HTTP/1.1. | ALPN hoặc cơ chế HTTP/1.1 tương thích. |
| **h2c** | HTTP/2 qua kết nối cleartext, không TLS. | HTTP/1.1 Upgrade hoặc prior knowledge trong môi trường hỗ trợ. |
| **h3** | HTTP/3 qua QUIC, với TLS 1.3 tích hợp vào QUIC. | ALPN cho QUIC/TLS, **không phải h2 trên TLS/TCP**. |

**h2c không dùng TLS ALPN như h2.** Nếu server chỉ hỗ trợ HTTP/2 cleartext trong mạng nội bộ, JDK HttpClient/WebClient/OkHttp có cách hỗ trợ hoặc hạn chế khác nhau. Không chỉ thêm **h2c** vào danh sách ALPN TLS và cho rằng client sẽ dùng HTTP/2.

HTTP/3 dùng QUIC và khác về connection transport; đừng nhầm việc server trả **Alt-Svc: h3** là bằng chứng kết nối TLS/TCP hiện tại đã thương lượng HTTP/3.

## 4. HTTP/2 sau ALPN: lợi ích và những giới hạn quan trọng

HTTP/2 không thay HTTP semantics: **GET vẫn là GET, 404 vẫn là 404, Authorization vẫn bảo vệ tài nguyên**, nhưng cách trao đổi bytes khác HTTP/1.1.

### 4.1. Binary framing và multiplexing

HTTP/2 đặt nhiều streams trên một kết nối:

~~~mermaid
sequenceDiagram
    participant C as Client HTTP/2
    participant S as Server HTTP/2
    C->>S: HEADERS stream 1: GET /products/A
    C->>S: HEADERS stream 3: GET /products/B
    C->>S: HEADERS stream 5: GET /products/C
    S-->>C: DATA stream 3
    S-->>C: DATA stream 1
    S-->>C: DATA stream 5
    S-->>C: END_STREAM 3
    S-->>C: END_STREAM 5
    S-->>C: END_STREAM 1
~~~

Response streams có thể tiến triển xen kẽ. Điều này giúp giảm HTTP/1.1 application-level head-of-line blocking giữa nhiều requests trên connection, nhưng **không xóa TCP packet-loss head-of-line blocking** của cùng TCP connection.

### 4.2. HTTP/2 HEADERS, pseudo-headers và compression

Một HTTP/2 request logic:

~~~text
:method = GET
:scheme = https
:authority = api.example.com
:path = /v1/products/SKU-42
accept = application/json
authorization = Bearer example-test-token
~~~

Đây là biểu diễn **logic** cho dễ đọc, không phải raw bytes có thể gửi bằng telnet. HTTP/2 dùng HEADERS frames và nén headers bằng **HPACK** theo quy tắc giao thức.

Một số headers kết nối riêng trong HTTP/1.1 như **Connection**, **Keep-Alive**, **Upgrade** và **Transfer-Encoding** không được sử dụng trong HTTP/2 theo cùng cách; HTTP/2 có các giới hạn đặc biệt, ví dụ **TE** chỉ được chấp nhận với **trailers** trong ngữ cảnh phù hợp.

Không tự chèn các headers HTTP/1.1 transport cũ vào request HTTP/2. Thư viện HTTP/2 chuẩn sẽ xử lý pseudo-headers, framing và HPACK; ứng dụng nên tập trung URI, method, content, authentication và error mapping.

### 4.3. Stream concurrency và flow control

HTTP/2 có **SETTINGS_MAX_CONCURRENT_STREAMS**, flow control ở mức connection/stream và các cơ chế giới hạn khác. Vì vậy:

- Một TCP connection có thể phục vụ nhiều HTTP requests đang chạy.
- **Pool maxConnections=4 không đồng nghĩa tối đa 4 requests** khi dùng HTTP/2.
- Số streams có thể bị server giới hạn.
- Một response body lớn hoặc downstream subscriber không tiêu thụ có thể tạo áp lực flow-control/buffering.
- **flatMap(..., concurrency=8)** vẫn hữu ích để giới hạn **in-flight logical HTTP operations** trong một Reactor pipeline.

**HTTP/2 không loại bỏ nhu cầu bulkhead, rate limiter, timeout hay memory bounds**. Multiplex giúp sử dụng connection hiệu quả hơn, không làm upstream chịu tải vô hạn.

### 4.4. TLS requirements và cipher suites

HTTP/2 qua TLS có các yêu cầu về TLS phiên bản/cipher suites và các hạn chế nhằm đảm bảo bảo mật phù hợp. Khi TLS 1.2 dùng cipher suite bị HTTP/2 policy cấm, client/server có thể không sử dụng h2 dù TLS handshake vẫn hoạt động cho HTTP/1.1.

Trong production, ưu tiên cấu hình TLS hiện đại và được hỗ trợ bởi JDK/Netty/provider, thường gồm **TLS 1.3** khi có thể. Không bật lại TLS/cipher yếu hoặc tắt certificate validation chỉ để h2 được chọn. Nếu provider doanh nghiệp có TLS 1.2 cũ, hãy đánh giá policy và khả năng nâng cấp.

### 4.5. GOAWAY, RST_STREAM và retry safety

HTTP/2 có **GOAWAY** để báo ngừng nhận các streams mới trên connection và **RST_STREAM** để hủy một stream. Một stream bị reset không tự là HTTP status 500/503; nó có thể là lỗi giao thức/transport.

Khi retry:

1. Xác định request/stream có thể đã đến upstream chưa.
2. Với HTTP/2 GOAWAY, thông tin stream ID giúp client transport đánh giá khả năng replay an toàn theo giao thức.
3. Không retry POST có side effect chỉ vì một RST_STREAM hoặc connection reset.
4. Dùng idempotency keys và reconciliation khi kết quả chưa rõ.
5. Giới hạn attempts, backoff/jitter và overall deadline.

**Một HTTP request đã được phát qua HTTP/2 có thể đã được xử lý dù response stream mất.** TLS/ALPN thành công không đổi ngữ nghĩa này.

## 5. Chuỗi quyết định: có h2 hay phải dùng HTTP/1.1?

Một HTTP client muốn HTTP/2 phải đi qua nhiều điều kiện:

~~~mermaid
flowchart TD
    A["HTTP request tới HTTPS origin"] --> B["DNS và TCP/CONNECT thành công"]
    B --> C["TLS ClientHello: SNI và ALPN"]
    C --> D{"TLS handshake, cert/hostname hợp lệ?"}
    D -->|Không| E["TLS failure, không có HTTP response"]
    D -->|Có| F{"ALPN chọn gì?"}
    F -->|h2| G["HTTP/2 frames / streams"]
    F -->|http/1.1| H["HTTP/1.1 exchange"]
    F -->|Không có hợp lệ| I["Fallback theo policy hoặc lỗi protocol"]
    G --> J["Kiểm tra HTTP status + body"]
    H --> J
~~~

Không phải cứ TCP connect thành công là ALPN đã có lựa chọn; không phải ALPN chọn h2 là request lập tức thành công. Chứng chỉ có thể sai tên, HTTP/2 SETTINGS có thể không tương thích, proxy có thể gửi frame lỗi, resource server có thể trả HTTP 401/429/503.

### 5.1. Dấu hiệu chẩn đoán theo lớp

| Bằng chứng | Kết luận có thể đưa ra | Chưa thể kết luận |
| --- | --- | --- |
| DNS resolve ra IP | Có IP để thử TCP. | TLS certificate hợp lệ, SNI đúng hay ALPN h2. |
| TCP connect thành công | Socket đến peer đã mở. | TLS handshake hoàn tất. |
| TLS handshake thành công | Cipher/TLS peer đã thỏa thuận và validation hoàn tất theo policy. | HTTP/2 được chọn nếu chưa xem ALPN. |
| ALPN = http/1.1 | HTTP/1.1 trên TLS connection này. | Vì sao h2 không được chọn: client, server hay proxy. |
| ALPN = h2 | Có ý định trao đổi HTTP/2 trên TLS connection này. | SETTINGS/frames có hoàn tất hợp lệ hay API trả 200. |
| HTTP response version = HTTP_2 | HTTP client đã xử lý response qua HTTP/2 ở hop mà nó kết nối. | Backend phía sau reverse proxy cũng dùng HTTP/2. |
| Proxy access log nói h2 | Một hop cụ thể dùng h2 theo thông tin của proxy. | Toàn end-to-end qua tất cả hops là h2. |

### 5.2. Trường hợp client chỉ ưu tiên, không bắt buộc HTTP/2

Nhiều thư viện có cấu hình “prefer HTTP/2” chứ không phải “enforce h2”. Khi server không hỗ trợ h2 hoặc TLS negotiation chọn http/1.1, request vẫn có thể thành công trên HTTP/1.1. Trong trường hợp này, việc thấy response 200 **không chứng minh hệ thống đang dùng h2**.

Nếu một nghiệp vụ có yêu cầu bắt buộc HTTP/2, phải có **runtime assertion/monitoring về protocol thực tế**, không chỉ đặt option và tin rằng transport sẽ tuân theo. Tuy nhiên, ép h2 ở mọi nơi có thể làm các API cũ sau proxy mất tương thích; cần kiểm thử trước khi khóa policy.

### 5.3. Khi nâng cấp từ HTTP/1.1 sang HTTP/2

Một kế hoạch triển khai an toàn:

1. Xác định JDK/HTTP transport/SSL provider có hỗ trợ ALPN cho h2 không.
2. Kiểm tra reverse proxy/LB/ingress đã quảng bá và phục vụ h2 đúng cách chưa.
3. Bật cấu hình **HTTP/2 preferred** tại một nhóm nhỏ clients.
4. Log/metric **actual negotiated version**, không chỉ version được yêu cầu.
5. Theo dõi P95/P99, streams active, resets, GOAWAY, flow-control stalls và pool metrics.
6. Kiểm thử HTTP/1.1 fallback nếu contract cho phép.
7. Không thay business retry/idempotency policy chỉ vì đổi transport framing.

## 6. JDK HttpClient: ưu tiên HTTP/2 và xem phiên bản thực

**java.net.http.HttpClient** có thể ưu tiên HTTP/2 bằng **HttpClient.Version.HTTP_2**. Với HTTPS, JDK HTTP client thực hiện TLS và ALPN phù hợp theo stack hỗ trợ.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/items"))
        .timeout(Duration.ofSeconds(5))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

System.out.println("HTTP version: " + response.version());
System.out.println("HTTP status:  " + response.statusCode());
~~~

**Version.HTTP_2 là yêu cầu ưu tiên/phiên bản mong muốn, không phải bảo đảm tuyệt đối** rằng peer trả HTTP/2. Hãy nhìn **response.version()**: có thể là **HTTP_2** hoặc **HTTP_1_1** theo kết quả thực tế.

### 6.1. Per-request version và fallback

JDK cũng hỗ trợ gợi ý version trên một HttpRequest:

~~~java
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/items"))
        .version(HttpClient.Version.HTTP_2)
        .GET()
        .build();
~~~

Version yêu cầu theo request có thể ảnh hưởng lựa chọn protocol, nhưng tính khả dụng vẫn tùy server, connection reuse, TLS/ALPN và proxy. **Đừng dùng request.version() làm bằng chứng đã thương lượng HTTP/2**; dùng **HttpResponse.version()**.

### 6.2. Không cố override SSLParameters khi chưa cần

JDK HTTP client thường tự thiết lập các thông số TLS/SNI/ALPN phù hợp với hostname trong URI. Việc tùy ý cấu hình **SSLParameters.setApplicationProtocols** thông qua builder hoặc thay SSLContext có thể xung đột với cách HttpClient quản lý ALPN theo JDK version.

Trong ứng dụng production, trước tiên:

- Giữ **URI hostname chính xác**, không đổi thành IP literal để ép route.
- Dùng trust store/chứng chỉ phù hợp, **không trust-all**.
- Dùng API **HttpClient.Version.HTTP_2** và xem actual response.version().
- Chỉ tùy chỉnh SSLParameters khi có lý do và test xác nhận SNI, ALPN, hostname validation vẫn đúng.

### 6.3. SNI tự động dựa trên URI hostname

Ví dụ:

~~~text
Request URI:
  https://api.example.com/v1/items
Remote TCP IP:
  203.0.113.20
Expected TLS server name:
  api.example.com
Certificate SAN:
  DNS:api.example.com
~~~

Khi dùng DNS override trong test, giữ host **api.example.com** trong URI, chỉ thay kết quả resolve địa chỉ IP; như vậy TLS vẫn có cơ sở để gửi SNI và xác minh chứng chỉ theo hostname đúng.

Không tạo request tới **https://203.0.113.20** rồi tự đặt **Host: api.example.com** với hy vọng JSSE sẽ kiểm tra chứng chỉ dành cho hostname kia. SNI/hostname verification và HTTP authority là các lớp riêng.

### 6.4. Timeout trong TLS/ALPN test

**connectTimeout** của JDK chỉ bao phủ giai đoạn thiết lập connection theo contract của client, không được coi là một tổng deadline cho DNS, TLS, pool, HTTP body và mọi retry của ứng dụng. **HttpRequest.timeout** là giới hạn request theo semantics JDK. Khi test TLS handshake stall, dùng socket test riêng hoặc network injector và overall watchdog; phân biệt exception của TLS/certificate, connect timeout và HTTP timeout.

Nếu dùng **BodyHandlers.ofInputStream()**, response.version() có thể đã biết sau headers nhưng body chưa đọc xong. Đóng InputStream và có cơ chế body deadline riêng nếu streaming lớn.

### 6.5. HTTP/2 preference không cấp quyền HTTP

Một request có thể dùng h2 nhưng bị resource server trả **401** do Bearer token thiếu hoặc **403** vì scope. ALPN không thay thế OAuth authorization. Không đưa credential vào URL chỉ để chẩn đoán HTTP/2; log protocol, status, route template và trace ID, không log Authorization.

## 7. Spring WebClient + Reactor Netty: chọn HTTP/2 qua TLS

Khi WebClient dùng Reactor Netty, transport thực tế quyết định SNI/ALPN và HTTP protocol. Ví dụ một connector dành riêng cho API đối tác:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider =
        ConnectionProvider.builder("partner-api")
                .maxConnections(32)
                .pendingAcquireMaxCount(64)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .build();

HttpClient transport = HttpClient.create(provider)
        .protocol(HttpProtocol.H2, HttpProtocol.HTTP11)
        .secure()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
        .responseTimeout(Duration.ofSeconds(5));

WebClient client = WebClient.builder()
        .baseUrl("https://api.example.com")
        .clientConnector(
                new ReactorClientHttpConnector(transport))
        .build();
~~~

**HttpProtocol.H2** yêu cầu HTTP/2 qua TLS trong cấu hình thích hợp; **HTTP11** nằm trong danh sách cho trường hợp chọn HTTP/1.1 khi server không có h2, tùy Reactor Netty release/provider. **secure()** bật TLS. Để ALPN hoạt động, TLS provider (JDK/OpenSSL) và server đều phải hỗ trợ; một số phiên bản hoặc cấu hình native transport có yêu cầu riêng.

**Lưu ý vòng đời:** Provider được tạo ở đây phải được **dispose** khi ứng dụng shutdown, không tạo lại trên mỗi HTTP request. Trong Spring, nên để bean/application lifecycle quản lý pool. Không dispose một provider dùng chung khi request khác vẫn đang chạy.

### 7.1. H2-only khác H2 + HTTP/1.1 fallback

~~~java
// Chỉ chấp nhận HTTP/2 qua TLS trong cấu hình transport hỗ trợ:
HttpClient h2Only = HttpClient.create()
        .protocol(HttpProtocol.H2)
        .secure();

// Cho phép chọn giữa HTTP/2 và HTTP/1.1:
HttpClient compatible = HttpClient.create()
        .protocol(HttpProtocol.H2, HttpProtocol.HTTP11)
        .secure();
~~~

Nếu upstream chỉ hỗ trợ http/1.1, **h2Only có thể lỗi** vì không thỏa thuận h2, trong khi **compatible** có cơ hội tiếp tục qua HTTP/1.1. Chọn theo mục tiêu: **yêu cầu bắt buộc h2** hoặc **ưu tiên h2 có khả năng tương thích**.

Đừng dùng **HttpProtocol.H2C** để biểu diễn “HTTPS HTTP/2”: H2C là HTTP/2 cleartext và có cơ chế negotiation khác, không phải TLS ALPN h2.

### 7.2. Hostname, SNI và cấu hình SSL trên Netty

Với URL **https://api.example.com**, Reactor Netty/TLS provider thường nhận hostname của remote request để thiết lập SNI và kiểm tra chứng chỉ theo cấu hình. Nếu tự tạo **SslContext**, custom resolver, remote address hoặc connection factory, phải đảm bảo:

1. TLS peer host/hostname verification dùng đúng **URI hostname**.
2. SNI gửi tên server phù hợp nếu cần virtual hosting.
3. Trust manager xác minh chứng chỉ theo trust policy.
4. ALPN thực sự quảng bá h2/http1.1 như mong muốn.
5. Kết nối qua proxy vẫn có đúng tunnel/HTTPS origin.

Không cấu hình **InsecureTrustManagerFactory** để “sửa lỗi” SNI hoặc chứng chỉ mismatch trong production. Nếu custom TLS provider không hỗ trợ ALPN, cần cập nhật provider/JDK/native library, không bỏ xác minh danh tính.

### 7.3. Pool và multiplexing

HTTP/2 có thể đưa nhiều streams lên một connection. Nếu:

~~~text
flatMap(concurrency=64)
ConnectionProvider.maxConnections=8
HTTP protocol = h2
~~~

thì không thể suy rằng tối đa tám HTTP requests đồng thời. Cần quan sát **streams active**, connection count, pending acquisition, flow control và upstream quotas. Với HTTP/1.1, mỗi connection thường xử lý một in-flight request tại một thời điểm; HTTP/2 thay đổi quan hệ này.

### 7.4. Timeout và retry ở Reactor pipeline

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<String> result = client.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(4));
~~~

**Mono.timeout(4s)** là thời hạn cho publisher kể từ subscribe, không tự thay thế connect/pool/TLS/read timeouts và không chứng minh ALPN. Với retry:

~~~java
Mono<String> result = client.get()
        .uri("/v1/items")
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(4));
~~~

**retryPolicy** là Reactor Retry do ứng dụng xác định; timeout đặt sau retryWhen bao phủ attempts/backoff trong Mono. Với **POST**, không retry connection reset/GOAWAY/RST_STREAM chỉ vì chúng là network errors; cần idempotency contract và khả năng replay body.

### 7.5. Quan sát HTTP/2 trong WebClient

WebClient hướng tới abstraction của HTTP exchange, nên **WebClient.ClientResponse** không phải lúc nào cũng cung cấp phương thức tiện lợi trả HTTP negotiated protocol. Nếu cần assert chính xác ALPN/protocol:

- Dùng client transport có API protocol rõ, chẳng hạn JDK **response.version()** hoặc OkHttp **response.protocol()** trong test.
- Quan sát TLS ALPN qua JSSE/Netty instrumentation phù hợp.
- Dùng server hoặc reverse proxy ghi **actual request protocol**.
- Bật diagnostics có kiểm soát, **không dump Authorization hoặc body nhạy cảm**.

Đừng dựa vào việc đã gọi **.protocol(H2, HTTP11)** rồi ghi vào dashboard “HTTP/2 active” mà không đo thực tế.

## 8. OkHttp: protocol preference và negotiated response.protocol()

OkHttp hỗ trợ HTTP/2 và tự điều phối protocol qua TLS/ALPN khi nền tảng hỗ trợ. Có thể nêu rõ hai giao thức mong muốn:

~~~java
import java.io.IOException;
import java.util.List;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Protocol;
import okhttp3.Request;
import okhttp3.Response;

OkHttpClient client = new OkHttpClient.Builder()
        .protocols(List.of(Protocol.HTTP_2, Protocol.HTTP_1_1))
        .followRedirects(false)
        .connectTimeout(2, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS)
        .callTimeout(8, TimeUnit.SECONDS)
        .build();

Request request = new Request.Builder()
        .url("https://api.example.com/v1/items")
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    System.out.println("Negotiated protocol: " + response.protocol());
    System.out.println("HTTP status: " + response.code());
    if (response.body() != null) {
        String body = response.body().string();
        System.out.println("Body length: " + body.length());
    }
}
~~~

**Response.protocol()** phản ánh protocol của exchange theo OkHttp; **client.protocols()** chỉ là danh sách cấu hình. HTTP/2 response có thể là **Protocol.HTTP_2**; fallback có thể là **Protocol.HTTP_1_1**. Không giả định HTTP/2 chỉ vì request thành công.

**Trong production**, không in raw body nếu có PII. Đo body length trong ví dụ chỉ minh họa việc response được đọc/đóng; ứng dụng thật phải đặt giới hạn body size, decode schema và xóa thông tin nhạy cảm.

### 8.1. OkHttp connection reuse và host coalescing

HTTP/2 có thể cho phép tái sử dụng connection trong những điều kiện cụ thể, bao gồm certificates hợp lệ, DNS/IP, protocol và security constraints mà OkHttp kiểm tra. **Không cấu hình pooling/coalescing bằng cách tắt hostname verification**, vì làm vậy có thể mở đường gửi Authorization tới endpoint sai.

Khi một API nằm trên nhiều subdomains hoặc dùng CDN/load balancer, connection reuse có thể làm số lần TLS handshake thấp hơn số request. **Không mong đợi SNI xuất hiện lại cho mỗi HTTP/2 stream**; SNI chỉ thuộc handshake của TLS connection.

### 8.2. OkHttp EventListener để quan sát stages

OkHttp **EventListener** có callbacks như:

~~~text
dnsStart / dnsEnd
connectStart / secureConnectStart / secureConnectEnd / connectEnd
connectionAcquired / connectionReleased
requestHeadersStart / requestHeadersEnd
responseHeadersStart / responseHeadersEnd
responseBodyStart / responseBodyEnd
callEnd / callFailed
~~~

Nếu connection được reuse, callback DNS/connect/TLS có thể không xuất hiện trong **mỗi** call. Muốn đo TLS/ALPN handshake, tạo client/connection mới trong test có kiểm soát; không dựa vào một request đang reuse connection để assert đã gửi SNI mới.

### 8.3. Không ép HTTP/2 để vượt xác thực

HTTP/2 vẫn truyền các headers Authorization/Cookie theo semantics HTTP; đổi protocol không tạo token hay mở quyền. Với **Bearer token**, chỉ gửi đến đúng origin/audience, không vô tình forward khi redirect hoặc khi custom interceptor chuyển request sang host khác.

## 9. Dùng JSSE SSLSocket để xem SNI và ALPN ở mức handshake

Khi cần nghiên cứu riêng TLS, có thể dùng **SSLSocket** chạy một **handshake diagnostic** mà không gửi HTTP:

~~~java
import java.net.InetSocketAddress;
import java.util.List;
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;

String host = "api.example.com";
int port = 443;

try (SSLSocket socket = (SSLSocket)
        SSLSocketFactory.getDefault().createSocket()) {

    SSLParameters parameters = socket.getSSLParameters();
    parameters.setServerNames(List.of(new SNIHostName(host)));
    parameters.setApplicationProtocols(
            new String[] { "h2", "http/1.1" });
    parameters.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(parameters);

    socket.connect(new InetSocketAddress(host, port), 2_000);
    socket.setSoTimeout(5_000);
    socket.startHandshake();

    System.out.println("TLS protocol: "
            + socket.getSession().getProtocol());
    System.out.println("ALPN selected: "
            + socket.getApplicationProtocol());
}
~~~

**Đây chỉ là TLS probe, không phải HTTP/2 client.** Nếu socket báo ALPN **h2**, bạn **không thể** tiếp tục gửi chuỗi HTTP/1.1 như **GET / HTTP/1.1** trên socket đó; bạn phải triển khai HTTP/2 preface/framing/HPACK hoặc dùng thư viện HTTP client đúng chuẩn.

**EndpointIdentificationAlgorithm("HTTPS")** và default trust manager giúp handshake thực hiện hostname/certificate validation theo JSSE. Không xóa dòng xác minh hostname để khiến một test có certificate sai tên thành công. Nếu đang kết nối qua IP nhưng muốn test hostname khác, phải điều chỉnh cơ chế tạo socket/peer host và kiểm thử security semantics kỹ; không chỉ đổi SNI.

### 9.1. getApplicationProtocol() trả gì?

Tùy handshake và JSSE provider, **SSLSocket.getApplicationProtocol()** có thể trả chuỗi protocol đã chọn, chuỗi rỗng khi không có ALPN selection hoặc một trạng thái phù hợp với API lifecycle. Chỉ gọi **sau khi startHandshake() thành công** để diễn giải kết quả dễ dàng.

Nếu thấy **h2** nhưng một HTTP client khác dùng **http/1.1**, cần so sánh:

- Cùng hostname/IP/port/proxy hay không?
- Cùng TLS versions/cipher policy hay không?
- Cùng ALPN offer/order và SSL provider hay không?
- Cùng client certificate/trust store hay không?
- Có đang reuse connection đã thương lượng trước đó không?

### 9.2. Không lấy probe làm cấu hình production

Một TCP/TLS probe tạo socket thô không có **HTTP connection pool, retries, status handling, redirects, streaming response cleanup** hoặc các quan sát nghiệp vụ. Dùng probe để xác định lỗi TLS/ALPN, sau đó sửa cấu hình HTTP transport chính, không copy đoạn mã probe để tạo custom HTTP/2 client thủ công.

## 10. Forward proxy: HTTP CONNECT tạo đường hầm TLS

Khi ứng dụng ở mạng doanh nghiệp phải đi qua **forward proxy**, trình tự với HTTPS có thể là:

~~~mermaid
sequenceDiagram
    participant C as Java HTTP client
    participant P as Forward proxy
    participant O as api.example.com
    C->>P: TCP tới proxy
    C->>P: CONNECT api.example.com:443 HTTP/1.1
    P-->>C: 200 Connection Established
    Note over C,O: Tunnel TCP qua proxy
    C->>O: TLS ClientHello qua tunnel: SNI=api.example.com, ALPN=[h2,http/1.1]
    O-->>C: TLS handshake và ALPN=h2
    C->>O: HTTP/2 HEADERS/DATA qua tunnel
    O-->>C: HTTP/2 response qua tunnel
~~~

Trong mô hình **CONNECT tunnel không giải mã TLS**, proxy chỉ mở một đường hầm; TLS handshake và ALPN giữa client với **origin** diễn ra **bên trong tunnel**. HTTP CONNECT tới proxy dùng HTTP/1.1 **không có nghĩa kết nối HTTPS tới origin bị ép HTTP/1.1**.

### 10.1. Hai protocol khác nhau có thể cùng tồn tại

~~~text
Client -> Proxy:
  CONNECT api.example.com:443 HTTP/1.1

Trong tunnel Client -> Origin:
  TLS ALPN = h2
  HTTP/2 GET /v1/items
~~~

Nếu công cụ log “CONNECT HTTP/1.1”, đó là protocol điều khiển **proxy hop**, không chứng minh HTTP application protocol **bên trong tunnel**. Phải phân tích đúng lớp kết nối.

### 10.2. Proxy authentication khác origin authentication

~~~http
CONNECT api.example.com:443 HTTP/1.1
Host: api.example.com:443
Proxy-Authorization: Basic example-encoded-proxy-credential
~~~

**Proxy-Authorization** dành cho forward proxy; **Authorization: Bearer ...** dành cho resource API trong HTTPS tunnel. Không gửi access token của origin vào Proxy-Authorization, và không gửi credential của proxy trong Authorization request tới origin.

Proxy có thể yêu cầu **407 Proxy Authentication Required**, đây là phản hồi proxy, không phải **401** từ resource server. Nếu cấu hình proxy sai, đừng xoay vòng OAuth access token để “sửa lỗi 407”.

### 10.3. JDK HttpClient đi qua proxy

~~~java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("proxy.example.net", 3128)))
        .version(HttpClient.Version.HTTP_2)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/items"))
        .timeout(Duration.ofSeconds(6))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

System.out.println("Actual HTTP version: " + response.version());
~~~

Đoạn này minh họa lựa chọn proxy, **không thiết lập proxy credentials**. Nếu proxy yêu cầu authentication, cần cấu hình **Authenticator hoặc cơ chế proxy authentication** được thư viện hỗ trợ và bảo vệ secret tương ứng. Khi thông qua CONNECT, HTTP/2 có thể được chọn cho kết nối tới origin nếu proxy cho tunnel, origin hỗ trợ h2 và client/SSL provider thỏa thuận thành công.

ProxySelector, hệ điều hành và biến môi trường có thể quyết định proxy cho các scheme khác nhau; trong production hãy xác nhận một request thật đã qua proxy dự kiến. Không gán một proxy toàn JVM mà bỏ qua các host nội bộ, no-proxy policy hoặc yêu cầu SSRF protection.

### 10.4. CONNECT tunnel không phải reverse proxy

**Forward proxy** do client sử dụng để đi ra Internet; **reverse proxy** nằm trước hệ thống resource server để nhận requests từ clients. Hai vai trò có thể cùng xuất hiện:

~~~text
HTTP client -> Corporate forward proxy -> Public reverse proxy -> Backend API
                (CONNECT tunnel)           (TLS termination / LB)
~~~

Nếu reverse proxy kết thúc TLS, ALPN mà client nhìn thấy là lựa chọn giữa client và **reverse proxy**, không nhất thiết giao thức mà reverse proxy dùng khi gọi backend.

## 11. Reverse proxy, TLS termination và ALPN theo từng hop

Ví dụ một API gateway phục vụ HTTP/2 cho clients nhưng sử dụng HTTP/1.1 tới backend:

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS + ALPN h2"| R["Reverse proxy / ingress"]
    R -->|"HTTP/1.1 keep-alive"| B["Backend service"]
~~~

Trong kiến trúc đó:

- **Client thấy HTTP/2** trên kết nối đến reverse proxy.
- **Reverse proxy có thể log HTTP/2 downstream và HTTP/1.1 upstream**.
- Backend **không cần** hỗ trợ ALPN/h2 vẫn phục vụ được requests.
- Nhiều HTTP/2 streams từ client có thể chuyển thành nhiều HTTP/1.1 connections/requests tới backend.
- TLS có thể chỉ ở client → reverse proxy hoặc tiếp tục thêm TLS ở reverse proxy → backend.

Do đó, “client response.version() = HTTP_2” **không chứng minh** backend service nhận HTTP/2.

### 11.1. TLS re-encryption tạo một handshake mới

~~~text
Hop A: Client -> Reverse proxy
  SNI = api.example.com
  ALPN = h2
  Certificate = api.example.com

Hop B: Reverse proxy -> Backend
  SNI = backend.internal.example
  ALPN = http/1.1 hoặc h2 tùy policy
  Certificate = backend.internal.example
~~~

Mỗi TLS hop có **ClientHello/SNI/ALPN/certificate validation riêng**. Proxy có thể đổi SNI khi gọi upstream, nhưng phải xác minh certificate của backend theo chính sách. Nếu backend dùng một virtual host khác, thiếu upstream SNI có thể gây lỗi chứng chỉ hoặc route sai dù hop A khỏe.

### 11.2. Connection reuse là quyết định từng hop

Một HTTP/2 connection từ client tới ingress có thể tồn tại lâu với nhiều streams. Ingress có thể mở một **pool HTTP/1.1 connections** tới backend. Concurrency, connection count, pending acquire và timeout tại từng hop có thể rất khác.

Không cấu hình **maxConnections=8** ở client rồi kết luận backend chỉ có tối đa tám concurrent requests. Load balancer có thể fan out nhiều requests, cache, retry hoặc có nhiều clients khác; cần metrics ở cả ingress/backend.

### 11.3. HTTP/2 ingress và HTTP/1.1 upstream có thể đổi headers

HTTP/2 request có pseudo-headers **:method, :scheme, :authority, :path**. Reverse proxy phải chuyển chúng thành HTTP/1.1 request line và headers đúng semantics khi gọi backend. Lỗi mapping **:authority → Host**, redirect URLs, forwarded headers hoặc path rewriting có thể gây **400/421**, wrong-host routing và lỗi authentication.

**X-Forwarded-Host**, **Forwarded** hoặc **X-Forwarded-Proto** chỉ nên được backend tin cậy nếu đến từ proxy đáng tin đã sanitize dữ liệu. Một attacker không được tự set forwarded headers để vượt origin/tenant validation.

## 12. TLS interception: proxy trở thành TLS peer của client

Một số enterprise proxies hoặc security appliances không chỉ CONNECT tunnel mà còn **chặn và giải mã TLS**. Sơ đồ:

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS 1: SNI=api.example.com, ALPN lựa chọn với proxy"| P["Enterprise TLS interception proxy"]
    P -->|"TLS 2: SNI=api.example.com, ALPN lựa chọn với origin"| O["Origin API"]
~~~

Trong trường hợp này, proxy đóng vai **TLS server đối với client** và **TLS client đối với origin**. Thường phải có một **enterprise CA** được trust store chấp nhận cho chứng chỉ proxy trình bày tới client. Từ góc nhìn TLS, đây là hai kết nối khác nhau.

### 12.1. Vì sao chỉ HTTP/1.1 ở môi trường doanh nghiệp?

Có thể xảy ra:

~~~text
Client -> TLS inspection proxy:
  ALPN selects http/1.1

TLS inspection proxy -> Origin:
  ALPN selects h2
~~~

Hoặc ngược lại. Vì vậy, origin hỗ trợ h2 không bảo đảm client nhìn thấy h2 nếu interception proxy **chỉ quảng bá http/1.1** ở chặng client → proxy.

Khi điều tra:

1. So sánh negotiated protocol **không qua proxy** trong môi trường test được phép.
2. Xác minh enterprise proxy có thực sự TLS-terminate không.
3. Xem chứng chỉ peer mà client nhận: CA issuer có phải enterprise CA?
4. Ghi nhận ALPN của cả hai hops nếu có logs.
5. Kiểm tra proxy product/version và hỗ trợ HTTP/2 phía client/upstream.
6. Không tắt trust validation để ép qua thiết bị proxy chưa cấu hình đúng.

### 12.2. Chứng chỉ do proxy cấp: khi nào được tin?

Doanh nghiệp có thể cấp chính sách tin cậy cho enterprise CA tại các máy được quản lý. Nếu client thấy chứng chỉ do enterprise CA ký, nó có thể hợp lệ theo trust policy tổ chức **khi và chỉ khi**:

- CA được cấp quyền và cài đặt có kiểm soát.
- Hostname vẫn được xác minh.
- Proxy thực hiện security controls và logging hạn chế dữ liệu nhạy cảm.
- API hợp đồng cho phép TLS interception.

Với API tài chính, mTLS hoặc certificate pinning, interception có thể bị **cấm hoặc không tương thích**. Nếu ứng dụng dùng pinning, proxy cấp chứng chỉ khác có thể khiến kết nối bị từ chối đúng theo policy. Không bỏ pinning/hostname verification một cách tùy tiện.

### 12.3. Bearer token đi qua TLS interception

Khi proxy giải mã HTTPS, nó có thể thấy **Authorization: Bearer ...** nếu không có cơ chế bảo vệ bổ sung. Do đó cần:

- Phê duyệt theo data classification và vendor/enterprise policy.
- Redaction và hạn chế quyền đọc proxy logs.
- Bảo vệ proxy-to-origin TLS hop.
- Cân nhắc mTLS/DPoP sender constraint nếu threat model phù hợp.
- Không gửi token tới proxy hoặc host ngoài contract.

**Đổi HTTP/2 thành HTTP/1.1 không phải nguyên nhân tự thân làm lộ token**, nhưng TLS interception và logging ở proxy có thể tạo bề mặt lộ credential.

### 12.4. Transparent proxy, egress gateway và service mesh

Một service mesh hoặc egress gateway có thể intercept traffic bằng iptables/sidecar mà client không có cấu hình **ProxySelector**. Những môi trường này có thể làm TLS origination, mTLS nội bộ, HTTP/2 upstream hoặc HTTP/1.1 downgrade theo chính sách riêng.

Khi debug, xác định:

~~~text
Java HttpClient / WebClient
  -> Sidecar (nếu có)
  -> Egress gateway (nếu có)
  -> Forward proxy (nếu có)
  -> CDN/Ingress/Reverse proxy
  -> Backend API
~~~

Chỉ số “h2 enabled” tại sidecar không chứng minh Java client đã thương lượng h2 với cùng một TLS peer. **ALPN được thương lượng từng kết nối**, còn số lượng hops tùy topology thực tế.

## 13. HTTP/2 connection coalescing, SNI và :authority

Khi client gọi nhiều origins dùng chung cơ sở hạ tầng, một số HTTP/2 clients có thể **connection coalescing**: tái sử dụng một HTTP/2 connection cho nhiều origins nếu tất cả security/authority/protocol constraints được thỏa.

Ví dụ:

~~~text
TLS connection được mở ban đầu:
  SNI = api.example.com
  Certificate SAN = api.example.com, files.example.com
  ALPN = h2

HTTP/2 stream 1:
  :authority = api.example.com

HTTP/2 stream 3:
  :authority = files.example.com
  (chỉ nếu client/server cho phép coalescing)
~~~

**Không có SNI mới cho stream 3**, vì TLS handshake đã diễn ra từ lúc mở connection. Server có thể kiểm tra authority và quyết định có phục vụ trên connection đó không.

### 13.1. Điều kiện coalescing không chỉ là chung IP

Thư viện client thường xét:

- Kết nối đã dùng **h2** và còn hợp lệ.
- Certificate hợp lệ đối với origin thứ hai.
- DNS/IP hoặc route constraints tương thích theo client implementation.
- Proxy/TLS settings không xung đột.
- Security policy và việc client có cho phép coalescing hay không.

**Không tự áp dụng quy tắc “cùng IP thì reuse connection cho mọi domain”**. Nếu hai tenants hoặc APIs có policy khác, cần client/pool isolation. Việc coalescing đúng protocol vẫn phải đáp ứng authorization và data isolation.

### 13.2. HTTP 421 Misdirected Request

Server có thể trả **421 Misdirected Request** khi nhận request trên connection không phù hợp với authority đích. Điều này có thể xảy ra nếu coalescing/routing của client, reverse proxy hoặc TLS virtual host không tương thích.

Khi thấy 421:

1. Ghi **requested origin, SNI của connection, ALPN, certificate SAN, :authority/Host**.
2. Kiểm tra connection pooling/coalescing và DNS/CDN routing.
3. Xem proxy có route sai virtual host hoặc upstream SNI không.
4. Nếu thư viện retry 421 trên connection mới theo HTTP semantics, vẫn phải kiểm tra body replayability và không tạo vòng lặp.
5. Với thao tác có side effects, tránh retry tùy tiện nếu không xác định được request đã xử lý hay chưa.

421 là **HTTP response status thật** (khác TLS exception). Đừng chuyển nó thành “SSL handshake failed” vì thấy liên quan SNI.

### 13.3. Authorization vẫn phải cô lập theo origin

Giả sử một HTTP/2 connection được phép phục vụ hai origins, không có nghĩa access token của **api.example.com** được phép gửi đến **files.example.com**. Token audience/scope vẫn thuộc từng request. Application interceptors/filter phải chọn token theo request origin/registration, không theo connection đang reuse.

Nếu WebClient hoặc OkHttp dùng một pool chung cho nhiều hosts, kiểm tra **Authorization header của từng stream/request**, đặc biệt với redirects, coalescing hoặc absolute URI overrides. **TLS connection reuse không chuyển quyền OAuth giữa APIs**.

### 13.4. Khi cần pool tách biệt

Nên xem xét tách HTTP clients/providers theo:

- Upstream có credential và token audience khác nhau.
- Streaming downloads dài so với JSON lookups SLA ngắn.
- Tenant/operation yêu cầu strict isolation.
- Proxy route/trust store/client certificates khác nhau.
- Quy định về TLS certificate pinning hay mTLS.
- Khác nhau rõ về ALPN/protocol và timeout policies.

Tách pool không phải cách chữa mọi lỗi, nhưng giúp ranh giới trust và tài nguyên rõ ràng. Nếu một provider được chia sẻ giữa các origins có security policy khác, cần review kỹ thiết kế pooling/coalescing.

## 14. Công cụ quan sát SNI và ALPN: OpenSSL, curl và logs

Khi HTTP client nhận lỗi, đừng lập tức đổi TLS versions hoặc tắt kiểm tra chứng chỉ. Hãy xác minh **chính hostname, IP, proxy và TLS peer** mà client đang kết nối.

### 14.1. OpenSSL s_client: thử SNI và ALPN

Ví dụ chẩn đoán TLS tới origin:

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -alpn h2,http/1.1 \
  -verify_return_error
~~~

Tìm thông tin dạng:

~~~text
subject / issuer / certificate chain
TLS protocol (ví dụ TLSv1.3)
ALPN protocol: h2
Verify return code: 0 (ok)
~~~

Output cụ thể phụ thuộc OpenSSL version và máy chủ. Nếu **ALPN protocol: http/1.1**, chưa đủ để biết nguyên nhân server không chọn h2; cần xem TLS termination/proxy và cấu hình server.

**Không xem mỗi dòng Verify return code là đủ cho hostname verification**: tùy options/OpenSSL version, **s_client** mặc định có thể chỉ kiểm chứng certificate chain. Để kiểm tra hostname rõ ràng, dùng option:

~~~bash
openssl s_client \
  -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error \
  -alpn h2,http/1.1
~~~

Không dùng **-verify_hostname** với một host khác SNI rồi cho rằng handshake đã xác minh danh tính đích đúng. Khi cần test một IP cụ thể, giữ **-servername** và **-verify_hostname** theo domain thật, còn **-connect** dùng IP nếu môi trường yêu cầu; xác nhận cùng một server/route mà ứng dụng production dùng.

### 14.2. So sánh có và không có SNI

~~~bash
# Gửi SNI chính xác:
openssl s_client -connect api.example.com:443 \
  -servername api.example.com -alpn h2,http/1.1

# Không gửi SNI theo cấu hình công cụ:
openssl s_client -connect api.example.com:443 \
  -noservername -alpn h2,http/1.1
~~~

**-noservername** cần OpenSSL version có hỗ trợ; các version khác có thể dùng cơ chế khác. Nếu certificates/ALPN khác giữa hai phép thử, server có khả năng đang chọn virtual host theo SNI. Nhưng cần kiểm tra DNS load balancing, wildcard cert và proxy path để tránh kết luận quá nhanh.

**Lưu ý bảo mật:** câu lệnh **-noservername** là thí nghiệm chẩn đoán, không phải một phương án production. Không tắt SNI/hostname verification trên Java client chỉ để “cho giống test”.

### 14.3. curl: xem phiên bản HTTP ở mức client

~~~bash
curl --version
curl --verbose --http2 --max-time 10 https://api.example.com/v1/items
curl --verbose --http1.1 --max-time 10 https://api.example.com/v1/items
~~~

Tùy curl build, **--http2** cần libcurl có hỗ trợ HTTP/2/ALPN. Curl verbose logs thường cho thấy ALPN offer và selection, cùng HTTP version đang dùng. Để xem version ngắn gọn:

~~~bash
curl --silent --output /dev/null \
  --write-out 'http_version=%{http_version}\n' \
  --http2 https://api.example.com/v1/items
~~~

Ví dụ shell trên dùng **/dev/null** (Linux/macOS). Trên Windows, thay bằng cơ chế tương ứng của shell. Một HTTP/2 version được báo bởi curl là giao thức **client thấy**, không chứng minh backend sau ingress cũng là h2.

**Không bật verbose với Bearer token thật khi output có thể vào CI logs**. Curl có thể in request headers và thông tin nhạy cảm tùy version/options. Dùng endpoint test công khai hoặc token tổng hợp, redaction trước khi gửi output cho người khác.

### 14.4. curl --resolve: cố định IP nhưng giữ URL hostname

Khi nghi DNS/LB trả nhiều IP khác nhau:

~~~bash
curl --verbose --http2 --max-time 10 \
  --resolve api.example.com:443:203.0.113.20 \
  https://api.example.com/v1/items
~~~

**--resolve** cung cấp mapping host:port → IP cho curl, trong khi URL vẫn là **https://api.example.com**, giúp SNI và hostname verification tiếp tục dựa vào domain. **203.0.113.20** là IP tài liệu minh họa, không phải endpoint thật để kết nối.

Không thay URL thành https://203.0.113.20 rồi thêm HTTP Host header để suy rằng TLS peer name vẫn đúng. Nếu cần test IP một cách an toàn, cách giữ URL hostname và override resolution dễ diễn giải hơn.

### 14.5. Kiểm tra qua forward proxy

~~~bash
curl --verbose --http2 --max-time 10 \
  --proxy http://proxy.example.net:3128 \
  https://api.example.com/v1/items
~~~

Ở đây proxy URL là ví dụ. Curl có thể log:

~~~text
CONNECT api.example.com:443 HTTP/1.1
HTTP/1.1 200 Connection established
ALPN: server accepted h2
using HTTP/2
~~~

Hai dòng **CONNECT HTTP/1.1** và **using HTTP/2** không mâu thuẫn: chúng thuộc hai protocol/hops khác nhau. Nếu proxy TLS intercept, ALPN h2 có thể là giữa **client và proxy**, không phải origin trực tiếp. Hãy kiểm tra certificate issuer và topology.

### 14.6. Về --proxy-http2 và HTTPS proxy

Một số phiên bản curl hỗ trợ **HTTP/2 tới HTTPS proxy** khi cấu hình **--proxy-http2**, khác với **--http2** dành cho origin HTTP transfer. Hai ALPN negotiations thuộc hai kết nối khác nhau nếu proxy là HTTPS proxy:

~~~text
Client --TLS/ALPN--> HTTPS proxy
Client --TLS/ALPN trong CONNECT tunnel--> HTTPS origin
~~~

Không nhầm option bật HTTP/2 cho proxy hop với việc đã bật h2 ở origin hop. Hỗ trợ thực tế tùy build curl/proxy và kiểu CONNECT; không dùng --proxy-http2 nếu công cụ chưa hỗ trợ.

### 14.7. JSSE / Netty debug phải giới hạn môi trường

Một số cấu hình Java hỗ trợ diagnostics TLS handshake:

~~~text
-Djavax.net.debug=ssl:handshake
~~~

Đầu ra có thể rất nhiều, chứa certificate details, server names, protocol identifiers và các thông tin nhạy cảm trong một số chế độ. Chỉ bật trong môi trường test cô lập, giới hạn thời gian, redact trước khi chia sẻ, **không bật wiretap dump raw traffic/Authorization trên production** chỉ để xem ALPN.

## 15. Ma trận lỗi SNI, ALPN, HTTP/2 và proxy

| Hiện tượng | Tầng nên xem | Nguyên nhân có thể | Bằng chứng cần tìm |
| --- | --- | --- | --- |
| **unknown host / DNS error** | DNS | Resolver không ra IP, proxy DNS khác. | URI host, DNS logs, proxy resolution policy. |
| **connection refused** | TCP | Port không listen hoặc firewall chủ động từ chối. | Connect exception, địa chỉ/port thực. |
| **connect timeout** | TCP | Network drop SYN hoặc route không phản hồi. | TCP connect chưa hoàn tất. |
| **SSLHandshakeException / certificate_unknown** | TLS | Cert chain sai, trust store thiếu CA. | Certificate issuer, chain, trust policy. |
| **No subject alternative DNS name matching** | TLS identity | URI hostname không có trong SAN. | URL host, SAN, hostname verifier. |
| **SNI sai/chưa gửi và server chọn cert mặc định** | TLS virtual hosting | URL dùng IP hoặc custom TLS peer host sai. | ClientHello SNI, server certificate, vhost logs. |
| **no_application_protocol / ALPN failure** | TLS ALPN | Không có giao thức ứng dụng chung. | Client ALPN offer, server ALPN support. |
| **TLS thành công nhưng HTTP/1.1** | Protocol selection | Server/proxy không chọn h2, client chỉ offer h1. | Negotiated ALPN, actual HTTP version. |
| **TLS ALPN h2 nhưng response fail ngay** | HTTP/2 framing | Peer không gửi HTTP/2 preface/SETTINGS hợp lệ. | Protocol error, frame debug trên test server. |
| **421 Misdirected Request** | HTTP routing | Coalescing/authority không phù hợp virtual host. | SNI, :authority, cert SAN, reverse proxy route. |
| **407 Proxy Authentication Required** | Proxy auth | Proxy credentials sai/thiếu. | Response từ proxy trước tunnel. |
| **401 Unauthorized** | Resource authentication | Access token thiếu/sai/expired. | WWW-Authenticate Bearer challenge. |
| **403 Forbidden** | Resource authorization | Scope/quyền không đủ. | Access token audience/scope, auth policy. |
| **RST_STREAM / GOAWAY** | HTTP/2 stream/connection | Shutdown, overload, protocol error hoặc cancel. | HTTP/2 frame reason, stream IDs, server logs. |
| **429 Too Many Requests** | Upstream quota | Vượt rate limit. | Retry-After, attempted request rate. |
| **502/503/504** | HTTP gateway/upstream | Lỗi backend/overload/timeout downstream. | Proxy/backend logs, status source. |
| **Read timeout giữa body** | HTTP body/transport | Server stall, flow control hoặc proxy buffering. | Đã có headers? bytes đã nhận? per-hop timings. |
| **Pool acquire timeout** | Local client pool | Hết connection/stream capacity hoặc leak. | Active/idle/pending, request đã gửi chưa. |

**Không** chuyển tất cả thành “SSL error” hay “HTTP 503”. Một TLS exception thường xảy ra **trước khi có HTTP response status**, trong khi HTTP 421/429/503 là **HTTP responses thực sự**. Error taxonomy chính xác quyết định retry, breaker và cảnh báo.

### 15.1. Tại sao 421 và 502 xuất hiện sau khi bật HTTP/2?

Một số nguyên nhân điển hình:

1. Client coalescing requests tới virtual hosts mà reverse proxy không cho phép.
2. :authority được proxy map sang Host sai.
3. Ingress bật h2 trên TLS nhưng upstream pool/protocol không tương thích.
4. Server gửi HTTP/2 frames sai hoặc không có SETTINGS đúng trình tự.
5. Proxy cố forward connection-specific headers của HTTP/1.1.
6. Client/server có bug trong HTTP/2 stream lifecycle khi retry/redirect.

Không vội tắt xác minh TLS hoặc nâng giới hạn socket vô hạn. So sánh **HTTP/1.1 và HTTP/2 với cùng host/certificate/route** và ghi protocol/authority ở từng hop.

### 15.2. Vì sao HTTP/1.1 vẫn nhanh hơn h2 ở một số bài đo?

HTTP/2 giúp multiplex streams và tiết kiệm connections trong nhiều workload, nhưng kết quả phụ thuộc:

- Server implementation và giới hạn concurrent streams.
- Body size/flow control.
- TCP packet loss/latency.
- Proxy buffering và translation.
- Connection reuse và TLS session resumption.
- HPACK header compression, CPU và thread scheduling.
- Mức tải, retry rate và quá trình warm-up.

Không coi **h2 luôn nhanh hơn h1** là định luật. Benchmark với cùng loại request, p95/p99, successful throughput, CPU/heap, error rate và số connections. HTTP/2 có thể giảm chi phí nhiều kết nối, nhưng một TCP connection bị packet loss vẫn có thể ảnh hưởng nhiều streams đồng thời.

### 15.3. Một số cảnh báo TLS timeout

Nếu TCP đã kết nối nhưng peer không gửi handshake bytes, lỗi có thể là **TLS handshake timeout hoặc overall deadline** tùy HTTP library. Một server chậm gửi response headers **sau TLS handshake** không kiểm tra TLS timeout; đó là **HTTP response wait**.

Ngược lại, một certificate không hợp lệ thường gây lỗi xác minh **ngay khi handshake thực hiện**, không phải timeout. Test nên ghi phase evidence:

~~~text
dns_complete=true
tcp_connected=true
tls_handshake_started=true
tls_handshake_finished=false
http_request_sent=false
failure_kind=tls_handshake_timeout
~~~

Không gán **http_status=504** nếu chính client hết thời hạn trong handshake và không nhận được HTTP response.

## 16. Kiểm thử ALPN và hostname bằng MockWebServer + OkHttp

**MockWebServer** có thể hoạt động như một server HTTPS qua socket loopback để kiểm tra actual HTTP protocol và certificate validation. Với OkHttp 4.x, thư viện **okhttp-tls** cung cấp **HeldCertificate** và **HandshakeCertificates** để tạo chứng chỉ **chỉ dành cho test** và một client trust store giới hạn.

Mục tiêu test:

1. TLS server dùng certificate có SAN **api.example.test**.
2. Server và client cùng cho phép h2/http1.1.
3. DNS test ánh xạ **api.example.test** tới loopback, không sửa URI hostname.
4. Client xác minh TLS certificate bằng trust material **của test**, không trust-all.
5. Response thật qua HTTP/2 và **response.protocol()** xác nhận.
6. Response body/connection được đóng, server teardown.

### 16.1. JUnit 5 integration test: TLS + ALPN h2

Các dependencies cần có trong **test scope**: JUnit Jupiter, **okhttp**, **mockwebserver**, **okhttp-tls** với phiên bản tương thích (ví dụ cùng dòng 4.x). Không trộn API MockWebServer 4.x với package/cấu trúc 5.x mà không cập nhật imports.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.InetAddress;
import java.util.List;
import java.util.concurrent.TimeUnit;
import okhttp3.Dns;
import okhttp3.HttpUrl;
import okhttp3.OkHttpClient;
import okhttp3.Protocol;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.tls.HandshakeCertificates;
import okhttp3.tls.HeldCertificate;
import org.junit.jupiter.api.Test;

class Http2AlpnIntegrationTest {

    @Test
    void negotiatesHttp2ForTrustedHostname() throws Exception {
        HeldCertificate serverIdentity =
                new HeldCertificate.Builder()
                        .commonName("api.example.test")
                        .addSubjectAlternativeName("api.example.test")
                        .build();

        HandshakeCertificates serverTls =
                new HandshakeCertificates.Builder()
                        .heldCertificate(serverIdentity)
                        .build();

        HandshakeCertificates clientTls =
                new HandshakeCertificates.Builder()
                        .addTrustedCertificate(
                                serverIdentity.certificate())
                        .build();

        MockWebServer server = new MockWebServer();
        server.useHttps(serverTls.sslSocketFactory(), false);
        server.setProtocols(List.of(
                Protocol.HTTP_2, Protocol.HTTP_1_1));
        server.start();

        Dns testDns = hostname -> {
            if ("api.example.test".equals(hostname)) {
                return List.of(
                        InetAddress.getByName("127.0.0.1"));
            }
            return Dns.SYSTEM.lookup(hostname);
        };

        OkHttpClient client = new OkHttpClient.Builder()
                .dns(testDns)
                .sslSocketFactory(
                        clientTls.sslSocketFactory(),
                        clientTls.trustManager())
                .protocols(List.of(
                        Protocol.HTTP_2, Protocol.HTTP_1_1))
                .followRedirects(false)
                .connectTimeout(2, TimeUnit.SECONDS)
                .callTimeout(5, TimeUnit.SECONDS)
                .build();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("ok"));

            HttpUrl url = server.url("/v1/health")
                    .newBuilder()
                    .host("api.example.test")
                    .build();

            Request request = new Request.Builder()
                    .url(url)
                    .get()
                    .build();

            try (Response response =
                    client.newCall(request).execute()) {
                assertEquals(Protocol.HTTP_2,
                        response.protocol());
                assertEquals(200, response.code());
                assertNotNull(response.body());
                assertEquals("ok", response.body().string());
            }

            assertEquals(1, server.getRequestCount());
        } finally {
            client.connectionPool().evictAll();
            client.dispatcher().executorService().shutdown();
            server.shutdown();
        }
    }
}
~~~

**Giải thích từng ranh giới:**

- **HeldCertificate** chỉ dùng để sinh một cert giả cho bài kiểm thử.
- **HandshakeCertificates serverTls** chứa certificate/private key cho test server; **clientTls** chỉ trust certificate đã cho.
- **testDns** thay resolution của một hostname thử nghiệm; URL vẫn mang **api.example.test**, vì thế hostname verification được thử theo tên này.
- **server.setProtocols(...)** cho phép HTTP/2 ALPN trên server khi TLS provider hỗ trợ.
- **response.protocol()==HTTP_2** là bằng chứng HTTP/2 thật của exchange.
- **Không** có **hostnameVerifier((host, session) -> true)**, **trust-all** hoặc bỏ qua SSL certificate.

**Giới hạn bằng chứng:** Thành công của test chứng minh TLS/hostname validation và HTTP/2 negotiation có thể hoạt động với host/cert này. Nó **không tự chứng minh một SNI extension cụ thể đã được gửi trên dây**: nếu cần assert SNI bytes, dùng TLS server callback ghi requested server names, network capture trong test hoặc các phép thử s_client với server có virtual hosts riêng.

### 16.2. Test HTTP/1.1 fallback

Dùng cùng cấu hình certificate và test DNS, thay server protocol list **trước server.start()**:

~~~java
server.setProtocols(List.of(Protocol.HTTP_1_1));
~~~

Giữ client:

~~~java
clientBuilder.protocols(List.of(
        Protocol.HTTP_2,
        Protocol.HTTP_1_1));
~~~

**clientBuilder** là OkHttpClient.Builder trong biến thể test. Khi server chỉ phục vụ HTTP/1.1, response thực nên có **Protocol.HTTP_1_1** nếu fallback được hỗ trợ:

~~~java
assertEquals(Protocol.HTTP_1_1, response.protocol());
~~~

Phải tạo **server/client fixture mới** cho phép thử này thay vì thay đổi danh sách protocol của một server/connection đang chạy. Nếu client tái sử dụng connection h2 đã mở, test fallback có thể không đo handshake mới như mong đợi.

### 16.3. Negative test: certificate không khớp hostname

Một test khác tạo certificate chỉ có **api.example.test**, nhưng request tới **other.example.test** qua DNS override cùng loopback IP. Điều cần chứng minh:

- TCP connect vẫn có thể thành công.
- TLS handshake có thể nhận được certificate server.
- **Hostname verification phải từ chối**, kể cả khi server đã trả một certificate có chain được client trust.
- Không có HTTP response 200 được giao cho caller.

**Không tắt hostname verification để biến test thành công.** Assert exception/cause là lỗi SSL/peer identity phù hợp với phiên bản OkHttp/JSSE thực, không nhầm với HTTP 404.

### 16.4. Negative test: h2-only và server chỉ có http/1.1

Với một TLS client **chỉ quảng bá h2** (nếu client library cho phép cấu hình đó) và server **chỉ chấp nhận http/1.1**, cần xác minh negotiation thất bại hoặc không có kết quả h2. Một số OkHttp client builders yêu cầu luôn có **HTTP_1_1** trong protocol list tùy phiên bản; trường hợp h2-only nên được thực hiện bằng **Reactor Netty** hoặc TLS probe có hỗ trợ rõ, thay vì ép một cấu hình không hợp lệ vào OkHttp.

Kiểm tra exception/protocol reason, không chỉ đo request mất bao nhiêu mili giây.

### 16.5. Proxy có thể làm test khác kết quả

Fixture nói trên dùng DNS override của OkHttp và mock TLS server loopback **không qua corporate proxy** trong cấu hình mặc định. Nếu môi trường CI có proxy hệ thống, nên cấu hình proxy/no-proxy rõ ràng cho host test để tránh request đi nhầm proxy; đừng dựa vào DNS production. Khi muốn kiểm tra CONNECT/TLS inspection, dựng **proxy fixture riêng** với số lượng hops và trust policy được mô tả rõ.

## 17. Kiểm thử SNI và ALPN theo từng giai đoạn

Một suite có chất lượng không chỉ assert **response 200**. Nó cần các tình huống đối chứng để biết chính xác giai đoạn nào sai.

| # | Kịch bản | Cấu hình server/client | Kết quả cần xác nhận |
| --- | --- | --- | --- |
| 1 | SNI host đúng | URI host/cert SAN cùng tên. | TLS handshake + hostname validation thành công. |
| 2 | Không gửi SNI tới multi-vhost server | TLS test server có default cert khác. | Quan sát default cert/vhost; không tự kết luận HTTP lỗi. |
| 3 | SNI host sai | TLS virtual host không trùng. | Chứng chỉ/route khác, hostname validation đúng policy. |
| 4 | URI đổi sang IP literal | Cert chỉ chứa DNS SAN. | Hostname mismatch, không dùng trust-all để vượt qua. |
| 5 | DNS override giữ hostname | URL hostname giữ nguyên, IP loopback. | Cert/SNI theo host đúng và request thành công. |
| 6 | Client + server hỗ trợ h2 | ALPN chung h2. | Response version HTTP/2. |
| 7 | Server chỉ h1 | Client cho phép h2/h1. | Negotiated http/1.1/fallback hợp lệ. |
| 8 | Client h2-only, server h1-only | ALPN không giao nhau. | Fail theo policy, không gán HTTP 500 giả. |
| 9 | ALPN h2 nhưng server gửi h1 bytes | Test peer cố tình sai protocol. | HTTP/2 protocol error sau TLS. |
| 10 | TLS 1.2 cipher bị HTTP/2 policy cấm | Cấu hình TLS test có chủ đích. | Không chọn h2, hoặc handshake/protocol fail theo stack. |
| 11 | SSL chain không tin cậy | Test cert không nằm trong trust store. | Cert validation failure. |
| 12 | Certificate đã hết hạn | Test cert expired. | Certificate failure, không phải HTTP 401. |
| 13 | HTTP/2 server GOAWAY | Server phát GOAWAY. | Client xử lý stream lifecycle và retry safety. |
| 14 | HTTP/2 stream RST_STREAM | Server hủy một stream. | Lỗi per-stream; không coi luôn là 503. |
| 15 | Server giảm concurrent stream limit | SETTINGS giới hạn streams. | Pool/admission behavior và pending waits. |
| 16 | Reverse proxy h2 -> backend h1 | Tách frontend/backend configs. | Client h2, backend h1; cả hai hop được đo. |
| 17 | CONNECT tunnel không giải mã | Forward proxy cho TLS bytes đi qua. | Proxy CONNECT h1, origin ALPN h2 có thể cùng tồn tại. |
| 18 | TLS inspection proxy chọn h1 | Proxy cấp cert theo enterprise CA. | Client protocol h1 dù origin hỗ trợ h2. |
| 19 | Proxy thiếu authentication | Forward proxy trả 407. | Không nhầm với resource API 401. |
| 20 | Upstream TLS SNI sai ở reverse proxy | Proxy tái mã hóa TLS với backend. | Backend cert/route fail; client-front TLS vẫn khỏe. |
| 21 | h2 coalescing giữa hai virtual hosts | Cert SAN phù hợp nhưng server route khác. | 421 hoặc behavior theo policy, không lộ token. |
| 22 | Bearer token qua redirect sang host lạ | Client follow policy có kiểm tra. | Authorization không tới host ngoài allowlist. |
| 23 | 429/503 trên h2 | Server trả HTTP status thật. | Retry/status handler phân biệt với TLS error. |
| 24 | Body chậm/flow-control stall | Server giữ DATA stream. | Response/overall timeout, release stream. |
| 25 | Nhiều HTTP/2 streams cùng connection | Server multiplexing. | Đếm streams/in-flight riêng với sockets. |
| 26 | Application shutdown khi còn streams | Server/client đóng có kiểm soát. | GOAWAY/cleanup, không giữ pool leak. |

### 17.1. Loại test nào cho bằng chứng nào?

| Công cụ/test | Có thể xác nhận | Không nên tự suy diễn |
| --- | --- | --- |
| **JUnit MockWebServer HTTPS** | HTTP protocol thực, certificate trust, status/body, request count. | Mọi SNI wire bytes nếu không capture. |
| **JSSE SSLSocket** | TLS version, cipher, ALPN selection và handshake lỗi. | HTTP/2 SETTINGS/framing nếu không có thư viện HTTP. |
| **OpenSSL s_client** | TLS peer certificate, SNI/ALPN theo options, chain validation. | Business API success hoặc toàn bộ hops backend. |
| **curl --http2** | Protocol client sử dụng tới TLS peer; HTTP response. | Backend sau reverse proxy cũng dùng h2. |
| **Reverse proxy access log** | Protocol và route của hop do proxy ghi. | Mọi hop khác nếu không instrument. |
| **MockRestServiceServer in-memory** | Header/status handler và DTO mapping. | TCP, TLS, ALPN, HTTP/2 over socket. |
| **Network fault injection** | TCP/TLS stalls, packet loss, reset khi setup đúng. | Certificate/hostname validation nếu tắt kiểm tra. |
| **Load/soak test** | Throughput, latency, stream/connection saturation. | Deterministic correctness của mọi handshake edge case. |

### 17.2. Đồng bộ test không dựa vào sleep

Nếu test cần tạo nhiều streams đồng thời hoặc giữ TLS handshake dở dang, dùng **CountDownLatch**, **CompletableFuture** hoặc sự kiện từ server test thay vì Thread.sleep để đoán thứ tự. Giới hạn timeout cho cả test, đóng sockets/stream và giải phóng event loops/provider trong finally.

### 17.3. Làm sao chứng minh proxy thật sự chặn TLS?

Kiểm tra chứng chỉ peer của client, proxy policies, logs và nếu có quyền/được phép thì so sánh ALPN trực tiếp với origin tại test network cô lập. Đừng giả định proxy TLS-intercept chỉ vì có corporate proxy URL: một CONNECT tunnel bình thường không thấy HTTP payload bên trong TLS.

## 18. Observability và capacity planning khi sử dụng HTTP/2

Khi chuyển từ HTTP/1.1 sang HTTP/2, một số metrics tưởng chừng quen thuộc có thể đổi ý nghĩa:

- **Active connections** có thể giảm dù tổng số in-flight HTTP requests giữ nguyên hoặc tăng.
- **Streams per connection** trở thành tín hiệu quan trọng.
- **Pool pending acquire** vẫn có thể tồn tại dù số connection ít, tùy transport stream capacity.
- **TLS handshake count** có thể giảm nhờ connection reuse.
- **GOAWAY/RST_STREAM** cần được phân loại riêng với HTTP status.
- **Per-request response time** vẫn cần đo; không chỉ nhìn connection lifetime.

### 18.1. Một dashboard có thể gồm

| Metric / attribute | Mục đích |
| --- | --- |
| **http.client.requests** theo operation/route | Logical HTTP requests và response status. |
| **http.client.protocol** hoặc actual version | Phân biệt h2 và http/1.1 trên hop đo được. |
| **tls.handshake.duration** | Phát hiện TLS handshake tăng latency hoặc fail. |
| **tls.handshake.failure_kind** | Cert/SNI/ALPN/timeout được phân loại. |
| **tls.alpn.selected** | Đếm tỷ lệ h2/http/1.1 theo target/proxy. |
| **http2.active_streams** | Số streams đang chạy trên h2 connections. |
| **http2.stream_resets / goaway** | Dấu hiệu hủy, overload, shutdown hoặc protocol lỗi. |
| **connection.pool.active / idle / pending** | Tình trạng tài nguyên transport. |
| **connection.pool.acquire_latency** | Thời gian lấy connection/stream capacity. |
| **http.client.response.duration p95/p99** | Tail latency của operation. |
| **http.client.retry_attempts** | Khuếch đại lưu lượng sau lỗi protocol/transport. |
| **proxy.connect.duration / error** | Đo proxy CONNECT nếu có instrumentation. |
| **resource.response.status** | Phân biệt 421/401/429/503/504 thực từ upstream/proxy. |

Tên metrics trên là **nhãn khái niệm minh họa**, không phải cam kết Micrometer/Reactor Netty tự phát đúng những tên đó. Dùng observation conventions và metrics mà phiên bản thư viện thực sự cung cấp; bổ sung custom metrics khi cần.

### 18.2. Đo protocol theo hop

Một trace hữu ích trong topology có reverse proxy:

~~~text
operation: catalog.getItem
client_origin: api.example.com
client_tls_server_name: api.example.com
client_negotiated_protocol: h2
proxy_front_protocol: h2
proxy_upstream_protocol: http/1.1
backend_protocol: http/1.1
http_status: 200
total_latency: 185ms
~~~

**Không giả định** client có quyền biết **proxy_upstream_protocol** và **backend_protocol** chỉ từ HttpResponse.version(). Các trường đó cần proxy/backend instrumentation và correlation ID. Với HTTPS CONNECT tunnel không TLS intercept, forward proxy có thể chỉ biết CONNECT target, không thấy HTTP application protocol bên trong.

### 18.3. Cardinality và dữ liệu nhạy cảm

Không đưa full URL, query string có signed tokens, Authorization header, client secret, raw certificate private key hoặc JWT payload vào metric labels. Sử dụng:

~~~text
upstream = catalog
route = /v1/items/{id}
http_method = GET
protocol = h2
failure_kind = none
proxy_route = corporate-egress
~~~

Hostnames có thể là dữ liệu nhạy cảm nếu liên quan tenant hoặc hệ thống nội bộ; chọn labels theo security policy. Nếu lưu certificate details để điều tra, giới hạn quyền xem và thời hạn giữ dữ liệu. Không log TLS session secrets ngoài một phòng lab đã được phê duyệt.

### 18.4. Sizing bằng latency, throughput và stream capacity

Trong một hệ thống ổn định, **Little's Law** có thể hỗ trợ ước lượng:

\[
\text{in-flight requests} \approx
\text{successful request throughput/giây}
\times \text{mean response duration/giây}
\]

Giả sử client xử lý 200 requests/giây với thời gian response trung bình 100 ms, số in-flight trung bình khoảng **20**. Nhưng đó không phải số TCP connections cần thiết:

- Với HTTP/1.1, một connection thường chỉ mang một in-flight request tại một thời điểm.
- Với HTTP/2, một connection có thể mang nhiều streams (bị giới hạn bởi server SETTINGS và client policy).
- Tail latency, bursts, connection churn, retries và proxy pooling làm kết quả khác ước lượng trung bình.

**Không lấy phép tính 20 requests đồng thời để đặt maxConnections=20 trong mọi giao thức**. Đo thực tế request concurrency, h2 stream capacity và proxy/backend limits.

### 18.5. Những lợi ích và cái giá của một h2 connection rất lớn

Một số workloads hưởng lợi từ việc giữ ít TCP/TLS connections, vì giảm handshakes và overhead. Nhưng:

1. TCP packet loss trên một connection có thể ảnh hưởng các streams.
2. GOAWAY/connection failure có thể tác động nhiều requests cùng lúc.
3. Flow control của một hoặc nhiều streams có thể tạo pressure.
4. Nếu một proxy/ngateway giới hạn max concurrent streams thấp, requests phải chờ hoặc mở thêm connections.
5. Một token/certificate rotation có thể yêu cầu connection churn được quản lý.

Không cố ép toàn bộ traffic vào **một** HTTP/2 connection nếu upstream/transport không hỗ trợ tải đó. Tuning phải dựa trên benchmark và logs của hai phía.

### 18.6. Retry khi connection được reuse

Nếu một HTTP/2 connection lâu dài bị reset, nhiều streams có thể thất bại gần nhau, khiến retry đồng loạt làm upstream quá tải. Cần:

- Exponential backoff với jitter.
- Giới hạn max attempts và overall deadline.
- Retry chỉ với operations idempotent/replayable.
- Rate limiter/bulkhead theo upstream, kể cả cho retry attempts.
- Không coi local pool acquire timeout như HTTP 503.
- Theo dõi GOAWAY/RST_STREAM ở cấp transport thay vì chỉ aggregate 5xx.

## 19. Sai lầm phổ biến khi cấu hình SNI, ALPN và proxy

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Đổi HTTPS URL từ hostname sang IP để “sửa DNS”. | SNI và hostname verification có thể sai. | Giữ URL hostname; dùng DNS override an toàn khi test. |
| Chỉ sửa HTTP Host header để chọn TLS certificate. | TLS đã chọn certificate trước khi đọc HTTP headers. | Giữ SNI, URI host, SAN nhất quán. |
| Tắt hostname verification vì chứng chỉ sai tên. | Dễ bị kết nối tới TLS peer giả mạo. | Sửa cert SAN/URI/SNI/trust policy. |
| Dùng trust-all khi proxy có enterprise CA. | Mất kiểm soát server identity. | Cài CA đáng tin theo chính sách và giữ hostname verification. |
| Coi SNI là một cơ chế xác thực. | Server có thể phản hồi chứng chỉ không hợp lệ. | Luôn validate chain + hostname. |
| Nghĩ TLS 1.3 tự che SNI. | ClientHello metadata có thể vẫn bị quan sát. | Đánh giá ECH riêng nếu cần và được hỗ trợ. |
| Đặt HTTP_2 rồi tuyên bố đã dùng HTTP/2. | Server/proxy có thể chọn http/1.1. | Đo actual response.version/protocol. |
| Dùng h2c để bật HTTP/2 trên HTTPS. | Sai cơ chế protocol negotiation. | Dùng **h2** qua TLS ALPN. |
| Cho rằng curl --http2 bắt buộc h2. | Có thể fallback hoặc build không hỗ trợ. | Xem actual protocol/curl build. |
| Coi CONNECT HTTP/1.1 nghĩa origin dùng HTTP/1.1. | Nhầm proxy control hop với TLS tunnel. | Đo ALPN trong tunnel. |
| Coi reverse proxy dùng h2 nghĩa backend cũng dùng h2. | Bỏ sót HTTP/1.1 upstream bottleneck. | Instrument mỗi hop. |
| Tự follow redirect và copy Authorization. | Lộ Bearer token sang host khác. | Revalidate origin/host/audience; hạn chế redirects. |
| Dùng certificate SAN chung để cho phép mọi credential coalescing. | Lộ token sai audience/tenant. | Per-request token selection; pool isolation khi cần. |
| Coi HTTP/2 một connection = một request. | Sai sizing và nhận định pool saturation. | Đếm streams và in-flight operations. |
| Tăng maxConnections vô hạn để “chữa” stream stall. | Nhiều socket nhưng vẫn vượt quota, có thể gây 503. | Đo stream flow control và upstream capacity. |
| Thêm Connection: keep-alive vào mọi HTTP/2 request. | Header không hợp lệ/không cần trong h2. | Để transport chuẩn quản lý framing. |
| Dùng HTTP/1.1 text parser cho HTTP/2 bytes. | Protocol error hoặc dữ liệu không đọc được. | Dùng HTTP/2-aware client. |
| Retry mọi RST_STREAM như GET. | POST có thể đã commit, tạo side effect trùng. | Idempotency, retry budget và xác định kết quả chưa rõ. |
| Coi 421 là TLS handshake exception. | Chẩn đoán sai lớp. | 421 là HTTP response, kiểm tra coalescing/authority. |
| Coi HTTP 407 là OAuth 401. | Refresh token vô ích. | Phân biệt proxy authentication và resource authentication. |
| Bật wiretap/handshake verbose logs ở production với credential. | Lộ Authorization/cert details/PII. | Redaction, test-only diagnostics. |
| Test bằng localhost rồi kết luận SNI DNS hostname production đúng. | localhost/IP có behavior SNI đặc thù. | Test với DNS hostname giả và certificate SAN phù hợp. |
| Chạy test h2 với TLS trust-all. | Bỏ qua đúng lỗi cần phát hiện. | Test CA/cert trust có phạm vi hẹp. |
| Xem một response 200 là đủ chứng minh ALPN h2. | HTTP/1.1 cũng trả 200. | Assert actual negotiated protocol. |
| Cho rằng TLS handshake success thì HTTP/2 SETTINGS cũng thành công. | Framing/proxy misconfiguration xuất hiện sau TLS. | Kiểm tra SETTINGS, frames và stream lifecycle. |

### 19.1. Nhận diện lỗi theo ba câu hỏi

Khi HTTP/2 không hoạt động, hãy trả lời lần lượt:

1. **TCP/TLS peer có đúng không?** Xác minh URI host, DNS/IP, proxy, chứng chỉ, SNI và hostname verification.
2. **ALPN đã chọn giao thức gì?** Xác minh client offer, server policy và actual negotiated protocol trên hop client thấy.
3. **HTTP/2 exchange có đúng không?** Xác minh connection preface, SETTINGS, frames/streams, :authority, GOAWAY/RST_STREAM, status và body.

Đi theo thứ tự này giúp tránh việc “sửa” một HTTP/2 flow-control issue bằng cách tắt TLS validation hoặc đổi sai Bearer token.

### 19.2. Bài toán tình huống ngắn

**Tình huống A:** JDK HttpClient nhận 200 với **response.version()=HTTP_1_1**, nhưng tài liệu partner nói hỗ trợ HTTP/2. Hãy kiểm tra client có gửi ALPN h2, hostname/SNI đúng, TLS peer có phải ingress/proxy trung gian và ingress có cấu hình h2 ở downstream không. Một response 200 không đảm bảo h2.

**Tình huống B:** Connect bằng IP nhận lỗi hostname mismatch, nhưng URL domain hoạt động. Nhiều khả năng URI host/SNI và certificate SAN không còn phù hợp khi đổi sang IP. Giữ URL domain, dùng controlled DNS override nếu cần kiểm tra IP; không tắt verify.

**Tình huống C:** Curl qua forward proxy ghi **CONNECT HTTP/1.1** rồi **ALPN h2**. Không có mâu thuẫn: CONNECT điều khiển tunnel, ALPN diễn ra ở TLS trong tunnel hoặc ở TLS inspection peer tùy proxy.

**Tình huống D:** Sau khi bật HTTP/2, một API trả **421 Misdirected Request**. Kiểm tra :authority, TLS connection coalescing, SNI và vhost mapping của ingress. Không giả định 421 là connect timeout.

**Tình huống E:** Service mesh báo h2, nhưng ứng dụng Java dùng HTTP/1.1. Có thể mesh → backend là h2 trong khi Java → sidecar là h1; cần đo từng hop và security boundary.

## 20. Checklist triển khai production

1. **Giữ HTTPS URI hostname đúng** và không thay bằng IP chỉ để né DNS.
2. **Hiểu bốn tên khác nhau**: DNS host, SNI, certificate SAN và HTTP Host/:authority.
3. **Đảm bảo trust chain và hostname verification**, không trust-all hoặc disable verification.
4. **Bật TLS policy hiện đại** theo tiêu chuẩn tổ chức/JDK/partner; không hồi sinh cipher yếu để kích hoạt h2.
5. **Dùng ALPN h2 và http/1.1 có chủ đích** nếu muốn ưu tiên h2 và fallback; chỉ dùng h2-only khi bắt buộc và đã test.
6. **Không nhầm h2c với h2**; cleartext HTTP/2 không phải HTTPS HTTP/2.
7. **Đo actual negotiated HTTP protocol** qua response.version/response.protocol hoặc instrumentation.
8. **Phân biệt proxy CONNECT với origin HTTP**, không kết luận từ một dòng CONNECT HTTP/1.1.
9. **Vẽ topology TLS termination/re-encryption theo hop**, ghi riêng SNI/ALPN/cert nếu có nhiều hops.
10. **Không để proxy tự forward Authorization/Cookie sai origin**; giữ credential theo audience, scope và trust boundary.
11. **Kiểm tra TLS interception được tổ chức phê duyệt** và không phá mTLS/pinning/data policy.
12. **Không suy connection count là stream count**; HTTP/2 multiplexing cần in-flight/stream metrics.
13. **Cấu hình pool/pending acquisition timeout hữu hạn** và theo dõi active/idle/pending.
14. **Dùng flatMap concurrency/bulkhead/rate limiter theo upstream capacity**, không cho multiplex tạo lưu lượng vô hạn.
15. **Đặt connect/TLS/response/overall deadlines** phù hợp và phân loại lỗi theo phase.
16. **Retry an toàn với idempotency/replayability**, đặc biệt khi GOAWAY/RST_STREAM hoặc mất response của POST.
17. **Quan sát HTTP/2 framing/SETTINGS/proxy headers** khi nhận protocol errors, không sửa bằng tắt TLS.
18. **Có kiểm thử h2 thành công và h1 fallback**, với test HTTPS certificate và SAN đúng.
19. **Test SNI sai/thiếu**, cert không hợp lệ, ALPN không giao nhau và 421 bằng môi trường giả lập.
20. **Test proxy CONNECT/tunnel và TLS interception riêng**, không gom thành một tình huống.
21. **Giới hạn debug logs/wiretap** và redact Authorization, signed URLs, cookies và TLS diagnostics.
22. **Đảm bảo cleanup** SSL sockets, HttpResponse body, Reactor Netty providers, test proxy và certificate fixtures.
23. **Đo throughput/p99/stream resets/GOAWAY** sau khi chuyển sang h2, không chỉ tỷ lệ HTTP 200.
24. **Đánh giá coalescing/connection reuse** với origin/cert/tenant/credential separation.
25. **Có phương án vận hành fallback HTTP/1.1** nếu upstream/proxy h2 không ổn định và contract cho phép.

### Câu hỏi tự kiểm tra

1. SNI xuất hiện ở thời điểm nào của TLS handshake, và vì sao không thể thay nó chỉ bằng HTTP Host header?
2. ALPN chọn **h2** nghĩa là HTTPS request đã thành công chưa? Còn những bước nào?
3. Khi URL chuyển từ api.example.com sang 203.0.113.20, tại sao cùng IP nhưng cert validation có thể fail?
4. TLS 1.3 có mặc nhiên mã hóa SNI không? ECH có vai trò gì?
5. ALPN selection là thuộc từng request hay từng TLS connection?
6. h2 khác h2c và h3 ra sao về transport/negotiation?
7. Vì sao JDK **HttpClient.Version.HTTP_2** không thay thế được việc kiểm tra HttpResponse.version()?
8. Trong OkHttp, client.protocols() và Response.protocol() khác nhau thế nào?
9. Vì sao một CONNECT HTTP/1.1 qua forward proxy vẫn có thể dẫn tới HTTP/2 request ở origin?
10. Reverse proxy có thể phục vụ h2 cho client nhưng h1 cho backend không? Tại sao?
11. TLS interception thay đổi TLS peer/certificate và ALPN theo hop như thế nào?
12. HTTP/2 maxConnections=4 có bảo đảm chỉ bốn HTTP requests đồng thời không?
13. HTTP/2 coalescing có bắt buộc gửi lại SNI cho từng :authority mới không?
14. HTTP 421 khác TLS handshake failure như thế nào?
15. Bearer token của origin A có được tự động gửi cho origin B trên cùng một coalesced connection không?
16. Vì sao việc tắt trust manager trong test h2 có thể che một lỗi nghiêm trọng?
17. MockWebServer TLS test có thể chứng minh actual HTTP/2 protocol bằng API nào?
18. Muốn chứng minh ClientHello thật có chứa SNI nào, cần bằng chứng gì bổ sung ngoài response 200?
19. Vì sao HTTP/2 streams bị reset không được retry POST vô điều kiện?
20. Hai metrics nào cần thêm khi chuyển từ HTTP/1.1 sang HTTP/2 để tránh hiểu sai connection utilization?

**Kết luận:** **SNI** giúp TLS server xác định tên virtual host để chọn TLS configuration, **ALPN** chọn giao thức ứng dụng trên TLS connection, còn **HTTP/2** sử dụng streams, frames và flow control sau handshake. Khi có proxy, mỗi **TLS/HTTP hop** có thể dùng protocol khác nhau: CONNECT HTTP/1.1 không loại trừ h2 trong tunnel, và ingress h2 không bảo đảm backend cũng h2. Một HTTP client tin cậy phải **xác minh TLS identity, đo actual protocol, giữ credential đúng origin, hiểu multiplexing/pool, giới hạn tải và kiểm thử các failure modes theo đúng tầng**.

### Tài liệu tham khảo

- [RFC 6066 — TLS Extensions, Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066) — SNI extension và TLS virtual hosting.
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301) — ALPN offer/selection.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) — TLS handshake và cryptographic protections.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — HTTP/2 frames, streams, flow control, TLS requirements và ALPN h2.
- [RFC 7541 — HPACK: Header Compression for HTTP/2](https://www.rfc-editor.org/rfc/rfc7541) — HTTP/2 header compression.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — methods, authority, 421 Misdirected Request và retry implications.
- [RFC 2817 — Upgrading to TLS Within HTTP/1.1](https://www.rfc-editor.org/rfc/rfc2817) — lịch sử semantics CONNECT/Upgrade; đối chiếu HTTP Semantics hiện hành.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000) — transport của HTTP/3.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) — HTTP/3 và QUIC protocol mapping.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — HTTP/2 preference, proxy, TLS parameters.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html) — negotiated response.version().
- [Java SE 21 — SSLParameters](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLParameters.html) — SNI, ALPN, endpoint identification.
- [Java SE 21 — SSLSocket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLSocket.html) — TLS handshake và getApplicationProtocol().
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — WebClient và Reactor Netty connector.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — H2/H2C/HTTP11, TLS, pooling và proxy.
- [OkHttp — HTTPS](https://square.github.io/okhttp/features/https/) — TLS, certificates và hostname verification.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — HTTP/HTTPS test fixture.
- [OkHttp — TLS Testing](https://square.github.io/okhttp/features/https/#self-signed-server-certificates) — HandshakeCertificates/HeldCertificate cho test.
- [OpenSSL — s_client manual](https://docs.openssl.org/3.0/man1/openssl-s_client/) — SNI, ALPN và certificate diagnostics.
- [curl — HTTP/2](https://curl.se/docs/http2.html) — HTTP/2 support và command-line behavior.
