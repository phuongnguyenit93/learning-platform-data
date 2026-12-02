# TLS termination và giao thức trên từng chặng phía sau

Bạn mở `https://api.example/v1/orders/42`. Trình duyệt cho biết kết nối sử dụng HTTPS. Liệu như vậy đã chứng minh **toàn bộ đường đi từ trình duyệt tới service xử lý đơn hàng đều được mã hóa TLS**? Chưa chắc. Có thể CDN hoặc reverse proxy đã kết thúc kết nối TLS từ trình duyệt, giải mã HTTP, rồi gọi backend trên một kết nối khác. Kết nối phía sau có thể dùng HTTP/1.1 cleartext, HTTP/2 qua TLS, hoặc một giao thức khác theo kiến trúc được thiết kế.

Hiểu **TLS termination** (điểm kết thúc TLS) là chìa khóa để không nhầm “HTTPS ở URL công khai” với “mọi hop đều an toàn”, không nhầm chứng thư của edge với danh tính upstream, và không nhầm phiên bản HTTP client sử dụng với phiên bản mà backend thực sự nhận. Một hệ thống có thể nhận HTTP/3 từ client nhưng gọi HTTP/1.1 ở phía sau, hoặc có mTLS giữa các service dù request đầu vào chỉ dùng HTTPS một chiều.

Bài thuộc chương **Trung gian HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Nó gắn kiến thức URL, method, status code, header, body, phiên bản giao thức và kết nối với hành trình thực tế của request–response, các quyết định cache/redirect/content negotiation và chẩn đoán lỗi truyền tải.

Sau bài học, bạn có thể:

- Vẽ ranh giới TLS và HTTP ở **từng hop**, phân biệt TLS passthrough, TLS termination và TLS re-encryption/bridging.
- Giải thích HTTPS, xác thực chứng thư, **SNI**, **ALPN**, HTTP `Host`/`:authority` và upstream identity — những thứ liên quan nhưng không đồng nghĩa.
- Đọc mô hình client HTTP/3 → edge HTTP/2 → backend HTTP/1.1 mà không giả định một phiên bản duy nhất cho toàn hành trình.
- Phân biệt **TLS một chiều**, **mutual TLS (mTLS)**, xác thực người dùng ở tầng ứng dụng và proxy-trusted identity.
- Hiểu vì sao gateway phải xử lý message framing, `Connection`, `Transfer-Encoding` và trailers khi đổi phiên bản HTTP.
- Giải thích các lỗi redirect vòng, cookie `Secure`, `Forwarded`/`X-Forwarded-Proto` giả mạo, certificate mismatch, `421`, `502`, `503` và `504`.
- Phân tích streaming, WebSocket, gRPC, HTTP/3 QUIC, drain/retry và nguy cơ replay của early data.
- Sử dụng Java 11 để mô phỏng cấu hình client và lựa chọn upstream **không phát sinh network I/O**.

## 1. Phân biệt HTTPS, TLS, HTTP và các chặng kết nối

Một URL HTTPS cung cấp **scheme** và **authority** để client biết tài nguyên cần truy cập:

~~~text
https://api.example/v1/orders/42
│       │           └── path tài nguyên
│       └── public authority
└── scheme HTTPS
~~~

Khi giao tiếp trực tiếp, client thường thiết lập một kết nối transport, thực hiện TLS với server, xác thực server theo tên đích rồi trao đổi HTTP bên trong kênh đã bảo vệ. Nhưng khi có intermediary, mỗi liên kết có thể là **một kết nối mới** với vai trò và chính sách bảo mật khác.

~~~mermaid
flowchart LR
    C["Browser"] -->|"TLS A: public HTTPS"| E["Edge / reverse proxy"]
    E -->|"Kết nối B: HTTP hoặc HTTPS"| G["Gateway"]
    G -->|"Kết nối C: HTTP hoặc HTTPS"| O["Origin service"]
~~~

Ba câu hỏi phải được trả lời **riêng**:

1. **Ai đang kết nối với ai?** Client ↔ edge, edge ↔ gateway, gateway ↔ service.
2. **TLS chấm dứt ở đâu?** Mỗi hop có TLS hay không; ai có quyền đọc HTTP content.
3. **Phiên bản HTTP trên từng hop là gì?** HTTP/1.1, HTTP/2, HTTP/3 hay một protocol khác.

Không thể suy câu trả lời cho câu 2 hoặc 3 chỉ bằng cách nhìn thấy chuỗi `https://` trong thanh địa chỉ.

### 1.1. End-to-end HTTP semantics không tự đồng nghĩa end-to-end TLS

HTTP giữ những khái niệm như `GET`, `POST`, `200 OK`, `Content-Type` hay `Cache-Control` qua nhiều phiên bản và nhiều intermediary. Nhưng TLS bảo vệ **một kết nối theo ranh giới phiên TLS**; nếu edge kết thúc TLS rồi tạo phiên mới, các byte HTTP đã được **giải mã tại edge**.

Ví dụ:

~~~text
HTTP request logic: GET /v1/orders/42

Client == TLS A ==> Gateway -- HTTP/1.1 --> Origin
                    (đọc được HTTP)
~~~

HTTP message vẫn có thể mang cùng method/target ngữ nghĩa, nhưng TLS A **không đi xuyên** gateway. Vì vậy câu “request có ngữ nghĩa end-to-end” không cấp cho nó tính bảo mật end-to-end về mặt mã hóa.

### 1.2. Phân biệt encryption in transit và bảo vệ dữ liệu tại điểm kết thúc

TLS giúp bảo vệ bí mật, tính toàn vẹn và xác thực của **kênh kết nối theo cấu hình đúng**. TLS không tự:

- Ngăn một proxy được tin cậy nhưng bị xâm nhập đọc request.
- Ngăn credentials xuất hiện trong access log.
- Ngăn backend cấp quyền sai cho user.
- Ngăn cache trả dữ liệu của tenant A cho tenant B.
- Bảo đảm body đã được mã hóa ở mức ứng dụng khi nằm trong RAM hay trên disk.

Đừng đánh giá bảo mật chỉ bằng biểu tượng ổ khóa trình duyệt; hãy đánh giá **toàn chuỗi hop và bên được phép giải mã**.

## 2. Ba mô hình phổ biến: passthrough, termination và re-encryption

### 2.1. TLS passthrough

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS được duy trì qua edge"| L["L4 / TLS passthrough"]
    L -->|"Chuyển tiếp byte TLS"| O["TLS endpoint backend"]
~~~

Trong **TLS passthrough**, thành phần trung gian chuyển tiếp lưu lượng TLS mà **không kết thúc phiên TLS của client**. Backend (hoặc một điểm kết thúc TLS ở phía sau) nhận handshake TLS và giải mã application data.

Hệ quả:

- Trung gian passthrough **không tự đọc được method, path, cookies hoặc HTTP body** đang được TLS mã hóa.
- Nó có thể cân bằng tải theo thông tin mạng/kết nối; trong một số kiến trúc có thể quan sát một phần metadata handshake như SNI khi không được bảo vệ, nhưng **không có HTTP path** để route ở L7.
- Chứng thư server mà client xác thực thường thuộc endpoint TLS **phía sau**, không phải một chứng thư được edge kết thúc.
- Nếu cần WAF xem HTTP content hoặc route theo `/v1/orders`, phải có điểm **giải mã HTTP được ủy quyền** ở đâu đó.

**Cẩn trọng với thuật ngữ:** “L4 load balancer” không tự bảo đảm passthrough trong mọi sản phẩm; một sản phẩm có thể có cả chế độ passthrough và TLS termination.

### 2.2. TLS termination tại edge

~~~mermaid
flowchart LR
    C["Client"] -->|"HTTPS / TLS A"| E["Reverse proxy: kết thúc TLS A"]
    E -->|"HTTP cleartext B"| O["Origin"]
~~~

Ở mô hình này:

1. Client xác thực chứng thư public của edge cho origin mà mình truy cập.
2. Edge hoàn thành TLS handshake và **giải mã request HTTP**.
3. Edge thực hiện route/auth/WAF/cache hoặc chuyển tiếp.
4. Edge gửi request upstream qua **kết nối B riêng**, ví dụ HTTP/1.1 không có TLS.

Ưu điểm: edge có thể triển khai route theo host/path, xử lý CORS, cache và các policy HTTP. Rủi ro: đoạn **edge → origin** không được mã hóa ở ví dụ, nên phải đánh giá network trust, dữ liệu nhạy cảm, quyền nghe lén và chính sách môi trường triển khai.

HTTP cleartext trong mạng nội bộ **không mặc định luôn sai trong mọi hạ tầng**, nhưng không thể nói “đã mã hóa toàn hành trình”. Hệ thống yêu cầu bảo vệ dữ liệu cao thường dùng TLS cho cả chặng upstream.

### 2.3. TLS termination rồi re-encryption (TLS bridging)

~~~mermaid
flowchart LR
    C["Client"] -->|"TLS A: client ↔ edge"| E["Edge: giải mã và xử lý HTTP"]
    E -->|"TLS B: edge ↔ origin"| O["Origin"]
~~~

Ở đây có **hai phiên TLS độc lập**:

- **TLS A:** client xác thực điểm kết thúc public (edge) theo URL.
- **TLS B:** edge đóng vai TLS client, xác thực origin/upstream theo danh tính được cấu hình.

Edge vẫn **đọc được HTTP** tại điểm giữa. Re-encryption giúp bảo vệ dữ liệu trên hop B nhưng **không tạo một phiên TLS xuyên suốt client → origin**.

| Mô hình | Ai đọc HTTP request ở edge? | Có TLS trên edge → backend? | Có route theo path tại edge? |
|---|---|---|---|
| Passthrough thuần | Không | TLS đi xuyên tới endpoint phía sau | Không, nếu không giải mã HTTP |
| Termination + HTTP upstream | Có | Không | Có |
| Termination + HTTPS upstream | Có | Có, phiên TLS mới | Có |
| Termination + mTLS upstream | Có | Có, hai phía upstream xác thực bằng chứng thư nếu cấu hình đúng | Có |

**Không đồng nhất “TLS bridging” với “TLS passthrough”.** Cả hai có thể có TLS ở phía sau, nhưng chỉ passthrough mới giữ nguyên kênh TLS client tới endpoint xa mà không giải mã tại trung gian.

## 3. TLS một chiều và mTLS: xác thực ai?

### 3.1. HTTPS/TLS một chiều thông thường

Trong kết nối HTTPS thông dụng, TLS client kiểm tra danh tính server:

~~~text
Browser -- TLS --> api.example
   kiểm tra server certificate và tên đích theo policy tin cậy
~~~

Server trình chứng thư phù hợp và hoàn thành handshake; client xác thực chuỗi chứng thư, thời hạn, danh tính hostname và các điều kiện của trust policy. **Điều này không chứng minh người dùng đã đăng nhập**: login/cookie/Bearer token thuộc tầng ứng dụng.

### 3.2. Mutual TLS giữa gateway và backend

~~~text
Gateway (TLS client) == mTLS ==> Backend (TLS server)
          kiểm tra server cert   kiểm tra client cert
~~~

Với **mTLS**, cả hai bên được cấu hình để xác thực danh tính TLS peer. Điều đó phù hợp để bảo vệ service-to-service connections và áp dụng chính sách ai được mở kết nối tới upstream.

Nhưng mTLS **không tự thay thế authorization của từng API call**. Một gateway có chứng thư hợp lệ vẫn phải kiểm tra xem request cho user A có được đọc đơn hàng của user B hay không.

### 3.3. mTLS của client tới edge không “tự đi tiếp” sau termination

Client có thể xác thực bằng chứng thư trước edge:

~~~text
Client == client certificate + TLS A ==> Edge
Edge   == mTLS B ==> Backend
~~~

Backend ở TLS B **chỉ trực tiếp nhìn thấy danh tính TLS của edge**, không nhận được handshake/chứng thư TLS A như một phần tự nhiên của phiên TLS B.

Nếu backend cần biết client đã được xác thực bằng chứng thư, phải có cơ chế **truyền assertion danh tính an toàn** qua trust boundary, chẳng hạn metadata được edge xác minh, có chữ ký hoặc được bảo vệ bởi kênh nội bộ theo hợp đồng. Không bao giờ tin một header như:

~~~http
X-Client-Cert-Verified: true
~~~

chỉ vì client bên ngoài tự gửi nó. Edge phải loại các field giả mạo và backend chỉ tin những assertion từ các upstream được ủy quyền.

### 3.4. TLS identity và API identity là hai tầng khác nhau

| Câu hỏi | Thành phần thường chịu trách nhiệm |
|---|---|
| “Tôi đang kết nối đúng `api.example` không?” | TLS certificate/hostname validation |
| “Gateway đang kết nối tới đúng `orders.internal` không?” | Upstream TLS validation / service identity |
| “Caller nào được phép dùng kết nối backend?” | mTLS/service policy, network authorization |
| “User này được xem order 42 không?” | Application authentication và authorization |
| “Có được lưu response này cho user khác không?” | HTTP caching policy và dữ liệu nhạy cảm |

Không bỏ tầng authorization vì đã dùng mTLS; cũng không tắt xác thực TLS chỉ vì có Bearer token.

## 4. Chứng thư, hostname và trust khi gọi upstream HTTPS

### 4.1. Xác thực đúng tên đích

Gateway kết nối:

~~~text
https://orders.internal:8443
~~~

Nó nên xác thực server certificate theo **danh tính upstream được cấp phép**, chẳng hạn DNS name hoặc service identity trong certificate/trust domain phù hợp. Kiểm tra chứng thư không chỉ là “chain ký bởi CA bất kỳ”: còn cần hostname/identity matching, thời hạn và những điều kiện của chính sách xác thực.

Nếu backend chỉ có certificate cho `orders.internal` nhưng gateway dùng tên khác, đừng “sửa lỗi” bằng cách **tắt hostname verification toàn cục**. Cần sửa upstream name, certificate SAN hoặc cấu hình trust/identity phù hợp.

### 4.2. Public certificate và upstream certificate không cần giống nhau

Ở hai phiên TLS độc lập:

~~~text
Client == TLS A: cert cho api.example ==> Gateway
Gateway == TLS B: cert cho orders.internal ==> Backend
~~~

Đây có thể là kiến trúc hoàn toàn hợp lý: client chỉ xác thực public origin `api.example`, còn gateway xác thực upstream `orders.internal`. **Không dùng hostname nội bộ để tạo public redirect `Location`**, và cũng không bắt backend luôn trình chứng thư public giống edge nếu upstream identity đã được thiết kế riêng.

### 4.3. Chứng thư hết hạn, CA không tin cậy và sai tên

| Lỗi | Hop thường xảy ra | Cách phân tích |
|---|---|---|
| Client thấy certificate name mismatch | Client ↔ public edge | URL, certificate SAN, SNI, virtual host |
| Client không tin CA public edge | Client ↔ edge | Trust store, chain, certificate deployment |
| Gateway báo không xác thực được upstream | Edge/gateway ↔ backend | Upstream certificate, CA trust, identity matching |
| Backend từ chối TLS client certificate | mTLS gateway ↔ backend | Client cert, policy, chain, thời hạn, quyền |
| Chứng thư vừa rotate nhưng một phần client lỗi | Tùy hop | Deployment rollout, session reuse, cấu hình trust |

**Đừng mô tả mọi trường hợp trên là “HTTP 502” một cách tuyệt đối.** Một gateway có thể chuyển lỗi upstream TLS thành `502`, `503` hoặc response theo cấu hình. Nếu TLS client–edge không thiết lập được, client có thể **không nhận được bất kỳ HTTP response/status code nào**.

### 4.4. Rotation và tránh single point of failure

Khi rotate certificate:

1. Đảm bảo các certificate/CA trust hợp lệ được phân phối tới đúng TLS peers.
2. Tránh triển khai certificate hết hạn hoặc không có SAN cho tên yêu cầu.
3. Kiểm thử handshake từ **hop thực sử dụng** certificate, không chỉ xem file ở một máy.
4. Quan sát lỗi xác thực theo hostname, service và connection pool.
5. Giới hạn quyền đọc private key và có cơ chế audit.

Certificate rotation thuộc **quản trị danh tính và khóa**, không phải bước thay `Content-Type` hay sửa route HTTP thông thường.

## 5. SNI, ALPN và HTTP authority: ba tín hiệu khác nhau

Ba loại thông tin này dễ được gộp thành một khái niệm “hostname/HTTP protocol” nhưng thuộc những tầng riêng:

| Tín hiệu | Tầng xuất hiện | Vai trò chính |
|---|---|---|
| **SNI** (Server Name Indication, khi dùng) | TLS handshake | Giúp endpoint TLS chọn identity/cấu hình phù hợp với tên được gợi ý |
| **ALPN** (Application-Layer Protocol Negotiation) | TLS handshake / TLS tích hợp trong QUIC | Thương lượng protocol ứng dụng như `h2` hoặc `http/1.1` theo khả năng hai bên |
| `Host` (HTTP/1.1) | HTTP request | Authority của tài nguyên/request target |
| `:authority` (HTTP/2/3) | HTTP field block | Authority trong request HTTP phiên bản mới |
| **Upstream address/service identity** | Cấu hình routing + kết nối gateway | Đích thực tế mà gateway kết nối và xác thực |

### 5.1. SNI không phải Host

Giả sử client tạo TLS handshake với SNI `api.example`. Sau TLS, HTTP request có authority phải được server kiểm tra theo quy tắc origin/virtual host. **Không suy mọi request trên cùng connection đều có authority giống SNI ban đầu.**

Đặc biệt với HTTP/2, một TLS connection có thể được sử dụng cho request tới những origin khác **khi các điều kiện coalescing và quyền phục vụ origin được đáp ứng**. Nếu server không chấp nhận một authority trên connection đó, response `421 Misdirected Request` có thể liên quan.

### 5.2. SNI không phải chứng cứ xác thực về user

SNI là thông tin hỗ trợ lựa chọn TLS context, **không phải credentials** và không có HTTP path. Nó có thể được nhìn thấy hoặc được bảo vệ khác nhau theo cơ chế TLS đang triển khai; không thiết kế authorization dựa trên một SNI string tùy ý.

### 5.3. ALPN quyết định protocol của một kết nối, không phải toàn hệ thống

Client và edge có thể thương lượng:

~~~text
TLS A: ALPN = h2
~~~

Trong khi gateway tạo upstream connection:

~~~text
TLS B: ALPN = http/1.1
~~~

Không có mâu thuẫn: **hai kết nối TLS độc lập**, mỗi kết nối có lựa chọn protocol riêng. Việc backend chỉ hỗ trợ HTTP/1.1 không bắt buộc browser hạ xuống HTTP/1.1 nếu gateway nhận được HTTP/2 và chuyển đổi đúng.

## 6. HTTP/1.1, HTTP/2 và HTTP/3 trên các hop

### 6.1. Những dạng đường đi hợp lệ

~~~text
Mô hình A
Client -- H1 over TLS --> Edge -- H1 cleartext --> Service

Mô hình B
Client -- H2 over TLS --> Edge -- H1 over TLS --> Service

Mô hình C
Client -- H3 over QUIC/TLS 1.3 --> Edge -- H2 over TLS --> Service

Mô hình D
Client -- H2 over TLS --> Gateway -- H2 over mTLS --> Service
~~~

Đây là các **ví dụ kiến trúc**, không phải tổ hợp bắt buộc. Một gateway có thể làm protocol conversion theo cấu hình và khả năng của từng hop.

### 6.2. So sánh lớp truyền tải

| Đặc điểm | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Cách biểu diễn HTTP message | Start-line và header lines dạng văn bản | Binary frames/streams, pseudo-headers | Field sections/frames qua QUIC streams |
| Protocol transport điển hình | TCP, thường có TLS khi dùng HTTPS | TCP + TLS khi dùng HTTPS (cũng có một số chế độ cleartext được đặc tả) | QUIC, tích hợp TLS 1.3 |
| Multiplex HTTP streams độc lập | Không như H2/H3 | Có | Có |
| Connection-specific `Connection` kiểu H1 | Được dùng theo quy tắc H1 | **Bị cấm** | **Bị cấm** |
| `Transfer-Encoding: chunked` | Có thể dùng để đóng khung H1 | **Không dùng / bị cấm** | **Không dùng / bị cấm** |
| `Content-Encoding: gzip` | Representation metadata hợp lệ | Vẫn hợp lệ | Vẫn hợp lệ |
| Đóng kết nối có kiểm soát | H1 connection management | Stream/`GOAWAY` và transport | QUIC stream/connection management, `GOAWAY` |

**HTTP/3 không phải “HTTP/2 qua TCP có thêm TLS 1.3”.** HTTP/3 sử dụng QUIC; TLS 1.3 được tích hợp vào handshake/security của QUIC. Khi công bố hỗ trợ H3, cần đường UDP/QUIC, chính sách firewall, routing và observability tương ứng.

### 6.3. HTTP/3 ở public edge không bắt buộc backend dùng HTTP/3

Một kiến trúc thực tế:

~~~mermaid
flowchart LR
    B["Browser"] -->|"UDP/QUIC + HTTP/3"| C["CDN edge"]
    C -->|"TCP/TLS + HTTP/2"| G["API gateway"]
    G -->|"TCP/TLS + HTTP/1.1"| O["Origin"]
~~~

Vẫn chỉ là **một request logic** tới public URL, nhưng giữa các hop có thể có ba protocol versions. Gateway sẽ:

1. Đọc HTTP semantics từ field block/stream đầu vào.
2. Chọn target/upstream.
3. Tạo HTTP message hợp lệ ở phiên bản đầu ra.
4. Chuyển request content và trailer đúng định dạng.
5. Nhận status, headers, content và tạo response hợp lệ cho hop trở lại.

Không có lý do để client quan sát trực tiếp được byte framing của upstream nếu gateway chuyển đổi hợp lệ; ngược lại một lỗi conversion có thể gây `502` hoặc stream error.

### 6.4. H3 được quảng bá thế nào?

Client có thể biết dịch vụ hỗ trợ HTTP/3 thông qua các cơ chế discovery/advertisement phù hợp, ví dụ `Alt-Svc` hoặc DNS HTTPS records khi được triển khai. Điều đó **không bảo đảm** mọi request sẽ dùng H3: khả năng client, mạng UDP, policy và trạng thái dịch vụ có thể khiến nó dùng H2/H1.

Ví dụ một response minh họa:

~~~http
HTTP/2 200
alt-svc: h3=":443"; ma=86400
content-type: application/json
~~~

Đây là **cách trình bày dễ đọc của HTTP/2 response**, không phải wire format H2. `Alt-Svc` là cơ chế công bố dịch vụ thay thế với quy tắc xác thực và sử dụng riêng; nó không tự đổi URL hiển thị hay cấp quyền bỏ qua kiểm tra TLS.

## 7. Message framing khi đổi giao thức: phải tái tạo, không chỉ copy header

### 7.1. HTTP/1.1 chunked

Một response H1 minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

~~~

Các dòng trong transcript trên đại diện cho wire syntax với CRLF đúng quy tắc H1. Sau khi dechunk, content thực là **5 byte ASCII `hello`**, không có hai dòng chunk-size `5` và `0`.

Nếu gateway chuyển response sang H2/H3, nó **không được** bỏ `Transfer-Encoding` nhưng để nguyên các marker chunk ở DATA frames. Gateway phải parse framing H1 và tạo content/frames cho protocol mới.

### 7.2. Content-Encoding không phải Transfer-Encoding

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

Ở đây:

- `Content-Type` nói media type của representation.
- `Content-Encoding: gzip` nói content bytes cần được giải nén để đọc JSON.
- `Transfer-Encoding: chunked` nói cách **đóng khung H1 trên hop này**.

Một gateway **dechunk** content H1 có thể vẫn giữ byte gzip; khi ấy `Content-Encoding` còn đúng. Nếu gateway thực sự giải nén/biến đổi representation, nó phải cập nhật field metadata, content length, validators và cache policy khi phù hợp.

### 7.3. `Content-Length`, stream length và mâu thuẫn nguy hiểm

~~~http
POST /orders HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100
~~~

Một sender HTTP/1.1 **không được gửi đồng thời** `Transfer-Encoding` và `Content-Length` trong cùng message. Sự bất đồng parser giữa gateway và backend về ranh giới request có thể gây **HTTP request smuggling**.

Một gateway cần:

1. Parse đầu vào theo RFC và từ chối framing malformed/mâu thuẫn khi cần.
2. Không forward cả hai cách diễn giải tới upstream.
3. Khi chuyển phiên bản, tạo framing/content hợp lệ, kiểm tra content-length nếu có.
4. Xử lý request/response có content bị giới hạn bởi method/status như `HEAD`, `204` hoặc `304` theo quy tắc riêng.
5. Giữ trailer metadata hợp lệ theo khả năng recipient; không biến trailer thành field điều khiển framing hay authentication trái chuẩn.

### 7.4. Connection-specific fields của HTTP/1.1

Request H1:

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: X-Hop-ID, close
X-Hop-ID: edge-7
Accept: application/json

~~~

Khi forward, proxy phải loại `Connection` nhận được và các field được nó nêu, ví dụ `X-Hop-ID`. `close` chỉ nói về kết nối hiện tại, **không yêu cầu hop mới đóng giống hệt**.

Trong HTTP/2 và HTTP/3, các field connection-specific kiểu H1 như `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding` và `Upgrade` **bị cấm**. `TE` có ngoại lệ giới hạn ở request với giá trị `trailers`. Không chuyển các field bị cấm sang H2/H3 để “giữ keep-alive”.

## 8. Public scheme HTTPS và thông tin forwarded tới backend

Với TLS termination ở edge:

~~~text
Browser --HTTPS--> Edge --HTTP--> Backend
~~~

Backend có thể thấy kết nối trực tiếp từ edge là **HTTP cleartext**, nhưng URL public mà browser gọi là HTTPS. Sự khác nhau này ảnh hưởng việc tạo redirect, absolute URL, cookie và chính sách HTTPS.

### 8.1. Một ví dụ request upstream có metadata

Client gửi:

~~~http
GET /account HTTP/1.1
Host: api.example
Cookie: sid=REDACTED

~~~

Edge có thể tạo request upstream:

~~~http
GET /account HTTP/1.1
Host: account.internal
Forwarded: for=192.0.2.10;proto=https;host=api.example
Cookie: sid=REDACTED

~~~

Đây là **mẫu hợp đồng proxy cụ thể**, không phải bộ header phải có trong mọi hệ thống. Trong ví dụ này, gateway chỉ chuyển cookie tới backend **được phép nhận session cookie ấy**; proxy có thể áp dụng chính sách khác cho từng dịch vụ. Thông tin `for=192.0.2.10` dùng địa chỉ dành cho tài liệu; giá trị `proto=https` nói về **scheme phía client do proxy khai báo**, không làm biến chặng upstream thành HTTPS.

### 8.2. `X-Forwarded-Proto` và `Forwarded` có thể bị giả mạo

Client ngoài Internet cũng có thể gửi:

~~~http
X-Forwarded-Proto: https
Forwarded: proto=https;host=admin.example
~~~

**Không được mặc nhiên tin** các dòng đó. Một thiết kế phù hợp:

1. Edge xác định public scheme/host từ kết nối và routing đã kiểm chứng.
2. Edge xóa/chuẩn hóa forwarded fields do nguồn không tin cậy gửi.
3. Edge tạo metadata mới theo hợp đồng cho upstream.
4. Backend chỉ tin metadata từ kết nối/gateway nằm trong trust boundary được cấu hình.
5. Với ứng dụng nhạy cảm, dùng **public base URL đã cấu hình** thay vì dựng URL từ giá trị client tự khai.

### 8.3. Tại sao có redirect loop HTTPS?

Một lỗi phổ biến:

~~~text
Browser GET https://api.example/login
  → Edge giải TLS, forward http://backend/login
  → Backend thấy scheme=http, trả 301 Location: https://api.example/login
  → Browser GET https://api.example/login lần nữa
  → Lặp lại
~~~

Ở đây backend **không hiểu public scheme**, nên liên tục redirect dù client đã dùng HTTPS. Cách khắc phục:

- Cấu hình public origin/proxy-awareness cho backend.
- Chỉ tin `Forwarded: proto=https` hoặc `X-Forwarded-Proto` từ edge đáng tin.
- Chọn **một nơi có trách nhiệm canonical HTTPS redirect** để tránh hai tầng cùng áp dụng sai.
- Kiểm tra toàn bộ `Location` chain và hop nào tạo status.

Không giải quyết bằng cách “tắt mọi HTTPS redirect” nếu yêu cầu sản phẩm là bắt buộc HTTPS.

## 9. Cookie Secure, HSTS, Origin và URL sinh ra sau TLS termination

### 9.1. Secure cookie

Một session cookie browser có thể được thiết lập:

~~~http
Set-Cookie: sid=REDACTED; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

`Secure` hướng dẫn user agent chỉ gửi cookie qua kênh phù hợp với yêu cầu bảo mật cookie, điển hình là HTTPS, theo quy tắc browser hiện hành. Việc backend nhận request qua HTTP sau edge **không có nghĩa browser đã dùng HTTP**.

Backend cần hiểu **scheme công khai đáng tin** để thiết lập cookie đúng. `HttpOnly` giảm khả năng JavaScript truy cập cookie, `SameSite` điều chỉnh một số tình huống cross-site; các thuộc tính ấy **không thay TLS** và không tự miễn CSRF.

### 9.2. Domain và Path cookie là của URL công khai

Nếu backend hostname là `orders.internal` nhưng browser đang ở `api.example`, response:

~~~http
Set-Cookie: sid=REDACTED; Domain=orders.internal; Secure
~~~

có thể bị user agent từ chối vì domain không phù hợp với origin công khai. Hãy thiết kế cookie scope theo public URL; đừng để tên host nội bộ rò qua `Set-Cookie` hoặc `Location`.

### 9.3. HSTS là tín hiệu cho browser, không mã hóa upstream

Một response HTTPS công khai có thể chứa:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

HSTS theo RFC 6797 cho user agent biết nên sử dụng HTTPS cho host và phạm vi được chỉ định trong thời hạn tương ứng khi chính sách được ghi nhận hợp lệ. Nó **không bảo đảm** gateway ↔ backend cũng dùng TLS; và không phải chính sách mà mọi HTTP client tự thực thi giống browser.

Khi bật `includeSubDomains`, cần bảo đảm các subdomain liên quan hỗ trợ HTTPS phù hợp; không bật tùy tiện nếu còn service legacy. HSTS là chính sách ở **ranh giới user agent và public origin**, không phải một cấu hình upstream TLS thay thế mTLS.

### 9.4. `Origin`, CORS và mixed content

Một browser gọi cross-origin:

~~~http
Origin: https://app.example
~~~

`Origin` mô tả origin của tác nhân khởi tạo request theo quy tắc browser, **không phải bằng chứng xác thực người dùng**. CORS kiểm soát quyền cho phép browser truy cập response cross-origin; server vẫn phải thực hiện authentication/authorization.

Ứng dụng web HTTPS gọi resource HTTP không được bảo vệ có thể gặp chính sách **mixed content** của browser. TLS termination ở edge không thay đổi yêu cầu rằng **public API URL** phải đáp ứng giao thức/scheme đúng cho trình duyệt.

## 10. HTTP authentication, proxy authentication và danh tính xuyên các hop

### 10.1. Authorization ở request API

~~~http
GET /orders/42 HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN

~~~

Bearer token có thể được edge chuyển tiếp tới backend hoặc edge xác thực và thay bằng assertion danh tính bảo vệ theo hợp đồng. **Không có quy tắc chung bắt buộc gateway phải forward nguyên token**, nhưng không được tự làm thay đổi authorization semantics mà không có mô hình được ủy quyền.

Đặc biệt:

- Không đưa token vào access log.
- Không gửi token sang upstream chưa được cấp phép.
- Không tin `X-Authenticated-User` do client tự tạo.
- Kiểm tra **audience, scope và quyền tài nguyên**, không chỉ chữ ký token.
- Không coi mTLS giữa edge/backend là quyền đại diện cho bất kỳ user nào.

### 10.2. Forward proxy có 407, origin có 401

Một hệ thống có thể đi:

~~~text
Client → Forward proxy doanh nghiệp → Public edge → Backend
~~~

Forward proxy có thể trả `407 Proxy Authentication Required` và dùng `Proxy-Authenticate`/`Proxy-Authorization`. API đích có thể trả `401 Unauthorized` với `WWW-Authenticate`.

Hai nhóm credentials không được nhầm:

| Ngữ cảnh | Status khi yêu cầu xác thực | Field liên quan |
|---|---|---|
| Proxy nhận hop hiện tại | `407` | `Proxy-Authenticate`, `Proxy-Authorization` |
| Origin/resource | `401` | `WWW-Authenticate`, `Authorization` |

Nếu forward proxy dùng `CONNECT` để tunnel HTTPS, `407` có thể xuất hiện **trước khi TLS tới public origin được thiết lập**. Khi đó client chưa nhận response của endpoint API.

### 10.3. CONNECT tunnel và TLS termination

Với forward proxy HTTP thông thường:

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

Sau một response thành công cho CONNECT và khi tunnel được thiết lập, client có thể tạo TLS trực tiếp tới endpoint TLS của `api.example` qua tunnel. **Forward proxy tunnel không tự kết thúc TLS đó**; nó chuyển byte. Nếu tổ chức dùng TLS inspection được ủy quyền, điểm kết thúc TLS và trust model khác, cần được xem xét riêng.

HTTP `CONNECT` chỉ là cơ chế thiết lập tunnel; đừng coi `200 Connection Established` của proxy là `200 OK` của `GET /orders/42` chạy sau đó.

## 11. Streaming, SSE, WebSocket và gRPC: tác động của TLS termination

### 11.1. HTTP streaming và Server-Sent Events (SSE)

Một server có thể trả response streaming:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked
~~~

Đây là **phần header minh họa của H1 response**, không phải toàn bộ wire transcript. Server có thể gửi các event theo thời gian. Nếu gateway **buffer toàn bộ response trước khi trả**, client sẽ không thấy event kịp thời, dù TLS và HTTP status đều thành công.

Khi phục vụ streaming cần đánh giá:

- Buffering và flush policy ở gateway.
- Idle timeout và total request deadline.
- Backpressure/flow control.
- Kiểu framing ở hop đầu ra (H1 chunked khác H2/H3 DATA frames).
- Cơ chế hủy stream khi client ngắt kết nối.

### 11.2. WebSocket trên HTTP/1.1

Một handshake WebSocket H1 có thể gồm:

~~~http
GET /chat HTTP/1.1
Host: chat.example
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

Nếu được chấp nhận theo chuẩn:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

Gateway kết thúc TLS có thể hỗ trợ **`wss://`** và tiếp tục WebSocket phía sau, nhưng phải xử lý handshake/tunnel hợp lệ. Không sao chép `Connection: Upgrade` vào HTTP/2/3 vì các field connection-specific H1 bị cấm ở những phiên bản đó.

### 11.3. WebSocket với HTTP/2/3

HTTP/2 có cơ chế **extended CONNECT** theo RFC 8441 khi được hỗ trợ; HTTP/3 có cơ chế tương ứng theo RFC 9220. Cách thiết lập **khác với handshake HTTP/1.1 `101 + Upgrade`**. Nếu gateway chuyển đổi giữa các phiên bản, nó phải hỗ trợ rõ extension và mapping tương ứng, không giả định mọi WebSocket upgrade đi qua mọi proxy.

### 11.4. gRPC và HTTP/2

gRPC thông thường sử dụng HTTP/2 cho nhiều mô hình streaming, binary framing của gRPC và trailers. Gateway nhận HTTP/3 công khai hoặc H1 từ một client khác không tự đảm bảo gọi gRPC upstream đúng nếu thiếu protocol support phù hợp.

Các lỗi thường gặp:

- Gateway không hỗ trợ h2 upstream nhưng service chỉ chấp nhận gRPC HTTP/2.
- Timeout/buffering cắt stream.
- Trailers bị bỏ, khiến client không nhận được gRPC status chính xác.
- HTTP status `200` ở tầng transport không chứng minh gRPC application call thành công nếu protocol còn có status/trailers riêng.

**Thông điệp:** TLS termination giúp edge đọc request, nhưng **không tự bảo đảm mọi protocol chạy trên HTTP sẽ được proxy đúng**.

## 12. Kết nối, pool, keep-alive và draining là theo từng hop

~~~text
Browser -- H2 connection A --> Gateway
Gateway -- H1 pooled connection B --> Service
~~~

Gateway có thể tái sử dụng B cho nhiều request, trong khi browser tái sử dụng A cho nhiều H2 streams. Hai pool và lifecycle không phụ thuộc một–một.

### 12.1. `Connection: close` không đi xuyên tới HTTP/2

Backend H1 trả:

~~~http
HTTP/1.1 200 OK
Connection: close
Content-Length: 2

OK
~~~

Gateway phải xử lý việc **đóng kết nối B** sau response theo quy tắc H1. Nó **không bắt buộc** đóng kết nối H2 A với browser, và không được tạo field `connection: close` trong H2 response.

### 12.2. GOAWAY và graceful draining

Khi edge/gateway hoặc backend chuẩn bị ngừng:

1. Dừng nhận request/stream mới theo cơ chế protocol.
2. Để in-flight work hoàn tất trong giới hạn thời gian.
3. Sử dụng tín hiệu phù hợp như `GOAWAY` cho H2/H3 khi cần.
4. Đóng các kết nối khi đã hoàn thành hoặc hết deadline.

Nếu gateway đóng upstream connection giữa chừng, client có thể nhận stream reset hoặc `502`/`504` tùy thời điểm và cách sản phẩm xử lý. Với `POST` gây tác dụng phụ, **không tự động gửi lại** nếu không có bảo đảm idempotency.

### 12.3. Early data (0-RTT) và khả năng replay

TLS 1.3 có cơ chế **early data (0-RTT)** trong những điều kiện nhất định. Với QUIC/HTTP/3, việc dùng 0-RTT cũng phải xét rủi ro **replay**: request có thể bị phát lại trong mô hình đe dọa phù hợp.

Một API thanh toán hoặc ghi dữ liệu không nên chỉ dựa trên TLS để bảo đảm request chỉ được thực thi một lần. Cần:

- Không cho phép xử lý early data cho thao tác không replay-safe theo chính sách phù hợp.
- Dùng idempotency contract và transaction deduplication khi cần.
- Hiểu `425 Too Early` (RFC 8470) là tín hiệu liên quan nguy cơ xử lý early data, **không** phải lời đảm bảo mọi POST có thể tự retry vô điều kiện.
- Kiểm soát retries ở client, proxy và backend, vì retry amplification cũng có thể đến từ các tầng khác 0-RTT.

**0-RTT không mặc định bật cho mọi request**, và không phải khái niệm chỉ xuất hiện ở HTTP/3; phải xét phiên TLS và cấu hình thực tế.

## 13. Những lỗi chỉ xuất hiện khi có nhiều TLS/protocol hops

### 13.1. TLS failure trước HTTP khác HTTP error response

| Tình huống | Client/gateway có thể thấy gì? | Chặng cần xem |
|---|---|---|
| Chứng thư public edge không khớp `api.example` | TLS validation failure, có thể **không có HTTP status** | Client ↔ edge |
| Gateway không tin chứng thư backend | Upstream handshake failure; client có thể thấy `502` tùy gateway | Gateway ↔ backend |
| Backend từ chối mTLS client cert | TLS handshake/authorization failure; có thể tạo upstream error ở gateway | Gateway ↔ backend |
| Edge nhận HTTP/3 nhưng UDP/QUIC bị chặn | Có thể fallback theo khả năng client hoặc timeout/kết nối thất bại | Client ↔ edge |
| Không hỗ trợ ALPN protocol mong đợi | Không thương lượng được protocol hoặc fallback hợp lệ | TLS/HTTP protocol negotiation |
| Sai `Host`/`:authority` hoặc connection coalescing | Có thể `421 Misdirected Request` | HTTP routing/origin validation |
| Gateway không có backend khả dụng | Có thể `503 Service Unavailable` | Route/upstream pool |
| Gateway nhận response upstream không hợp lệ | Có thể `502 Bad Gateway` | Upstream protocol/framing |
| Gateway chờ upstream quá deadline | Có thể `504 Gateway Timeout` | Upstream/timeout policy |

**Không cố gán một status code HTTP cho mọi lỗi TLS**. Một handshake TLS thất bại trước khi HTTP message bắt đầu không có HTTP response để mang status.

### 13.2. `421 Misdirected Request`

Nếu server nhận request trên một connection nhưng không thể/không muốn phục vụ authority ấy theo ngữ nghĩa HTTP, `421` là một status có thể gặp. Chẩn đoán cần xét:

- SNI/TLS certificate và quyền phục vụ origin.
- `Host`/`:authority` của request thật.
- HTTP/2 connection reuse/coalescing.
- Route và virtual host của gateway.

Đừng mặc định `421` nghĩa “DNS hỏng” hoặc tự sửa bằng cách vô hiệu hóa certificate validation.

### 13.3. 502, 503 và 504

~~~text
Gateway → upstream
  ├─ nhận response không hợp lệ                → thường 502
  ├─ không có instance sẵn sàng / quá tải      → thường 503
  └─ upstream không trả lời trong hạn          → thường 504
~~~

Đây là **mẫu phân loại thông dụng**, không phải ánh xạ tuyệt đối của mọi sản phẩm. Timeout có thể xảy ra ở connect, TLS handshake, request write hoặc response read; log cần ghi **phase của hop** và deadline để không nhầm nguyên nhân.

### 13.4. Redirect loop sau TLS offload

Triệu chứng:

~~~text
GET https://api.example/
  301 Location: https://api.example/
  301 Location: https://api.example/
  ...
~~~

Kiểm tra:

1. Backend nhìn public scheme là HTTPS hay HTTP?
2. `Forwarded`/`X-Forwarded-Proto` có được chuẩn hóa bởi edge?
3. Có hai tầng cùng redirect sang HTTPS hoặc canonical host không?
4. `Location` có được tạo từ public base URL hợp lệ?
5. Có cache giữ redirect cũ không, ví dụ `301`/`308`?

### 13.5. Streaming bị treo dù status `200`

Nếu edge buffer response lâu hoặc timeout stream, client có thể nhìn thấy header `200` nhưng không thấy event/body kịp thời. Đừng kết luận "upstream khỏe" chỉ từ status; đo time-to-first-byte, streaming flush, số byte theo thời gian và end-of-stream.

## 14. Cache, redirect và content negotiation khi edge kết thúc TLS

### 14.1. CDN nhận HTTPS có thể trả response từ cache

~~~mermaid
flowchart TD
    C["Client HTTPS GET"] --> E["TLS edge / CDN"]
    E --> K{"Có response cache hợp lệ?"}
    K -->|"Hit"| R["Trả trực tiếp qua TLS A"]
    K -->|"Miss / revalidate"| O["Kết nối upstream B"]
    O --> R
~~~

Ở cache hit, **không có upstream request B cho lần gọi ấy**. Điều đó hợp lệ khi cache tuân thủ HTTP Caching và các điều kiện freshness, `Vary`, authentication, status và validator.

### 14.2. `Vary` và lựa chọn biểu diễn

Client:

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
Cache-Control: public, max-age=120
~~~

Nếu CDN giữ một bản gzip cho tiếng Việt, nó không được tùy tiện dùng cho mọi request không chấp nhận gzip hoặc muốn một ngôn ngữ khác. TLS termination giúp CDN nhìn được request fields và áp dụng caching policy, nhưng không làm cho policy tự động đúng.

### 14.3. Response cá nhân

Request:

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: sid=REDACTED

~~~

Một shared cache phải tuân thủ các hạn chế đặc biệt với request chứa `Authorization` và các chỉ thị response. Với dữ liệu cá nhân nhạy cảm, API thường dùng:

~~~http
Cache-Control: private, no-store
~~~

`Vary: Cookie` **không thay authentication** và không bảo đảm mọi cơ chế cache an toàn cho dữ liệu riêng. Edge TLS có quyền đọc token không có nghĩa được phép lưu trữ hoặc ghi log token ấy.

### 14.4. HTTPS redirect và cache

Một edge có thể trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example/v2/orders
Cache-Control: max-age=600
Content-Length: 0

~~~

`308` là redirect vĩnh viễn theo ngữ nghĩa status; `Cache-Control` hướng dẫn freshness của response, **không** nói “đợi 600 giây rồi mới follow redirect”. Khi origin trả URL sai scheme/host do không hiểu TLS offload, redirect có thể bị cache và tồn tại ngay cả sau khi cấu hình đã sửa.

## 15. Debug thực tế: xác định TLS và HTTP trên từng hop

### 15.1. Vẽ một bảng hop trước khi đoán

| Hop | Nguồn → đích | Transport/TLS | HTTP version | Ai xác thực ai? |
|---|---|---|---|---|
| A | Browser → public edge | QUIC/TLS 1.3 | H3 | Browser xác thực public origin |
| B | Edge → gateway | TCP/TLS | H2 | Edge xác thực gateway, có thể mTLS |
| C | Gateway → service | TCP/TLS | H1 | Gateway xác thực service, có thể mTLS |

Đây là **kiến trúc ví dụ**, không phải thực trạng của bất kỳ website nào. Hãy thay các giá trị bằng dữ liệu cấu hình và log **của từng hop thực tế**.

### 15.2. Các câu hỏi quan sát

1. URL công khai có scheme, authority, method và path nào?
2. TLS kết thúc ở đâu? Có passthrough, termination, hay bridge?
3. Chứng thư nào được trình trên hop A/B/C? Tên được xác thực là gì?
4. Có mTLS trên hop nào? Peer identity nào được dùng để cấp quyền kết nối?
5. SNI/ALPN trên từng kết nối là gì, HTTP protocol thực tế là gì?
6. H2/H3 có bị hạ xuống H1 upstream không? Có buffering, framing conversion không?
7. Backend có được truyền public scheme/host **từ proxy được tin cậy** không?
8. `Location`, `Set-Cookie`, CORS, HSTS có phù hợp URL public không?
9. Status là từ origin, edge, gateway, cache hay WAF?
10. Có timeout/retry ở tầng nào, có request làm thay đổi trạng thái không?
11. Logs đã che `Authorization`, `Cookie`, proxy credentials và payload nhạy cảm chưa?
12. Có kiểm tra lại `Vary`/cache và chuyển đổi `Content-Encoding` đúng không?

### 15.3. Các lệnh tham khảo để quan sát giao thức

~~~bash
# Quan sát handshake, HTTP version/status/response headers theo khả năng curl.
curl -v https://api.example/

# Thử yêu cầu HTTP/2 khi curl có hỗ trợ; không bảo đảm mọi server chọn H2.
curl --http2 -v https://api.example/

# Chỉ dùng nếu bản curl được build với HTTP/3 support.
curl --http3 -v https://api.example/

# Quan sát certificate/TLS ALPN trên kết nối TCP/TLS kiểu H1/H2.
openssl s_client -connect api.example:443 \
  -servername api.example -alpn h2,http/1.1
~~~

Các domain trên là **minh họa**, lệnh không được thực thi trong bài. Công cụ trên chỉ quan sát **hop client → endpoint được kết nối**; nó không cho biết gateway → backend dùng phiên bản nào nếu không có log/telemetry/config ở phía hạ tầng. `openssl s_client` trong ví dụ dùng **TCP/TLS**, không kiểm tra handshake HTTP/3 chạy trên QUIC.

**Cẩn trọng:** Cờ `-k`/`--insecure` của curl bỏ kiểm tra xác thực TLS, chỉ nên dùng trong kiểm thử được kiểm soát khi thật cần thiết; không biến nó thành cách khắc phục certificate error ở production.

### 15.4. Triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra cụ thể |
|---|---|---|
| Browser báo certificate error trước khi tải trang | Public TLS certificate/hostname/trust | SAN, chain, SNI, hạn, TLS config |
| Client dùng HTTPS nhưng backend thấy HTTP | Edge TLS termination | Thiết kế đúng hay thiếu TLS upstream; trusted public scheme |
| API redirect vòng sang chính HTTPS URL | Backend hiểu sai scheme hoặc nhiều redirect policies | `Forwarded`/`X-Forwarded-Proto`, public base URL |
| Cookie không lưu được | Domain/Path/Secure/SameSite không phù hợp | Public host/scheme, `Set-Cookie` |
| Gateway trả `502` chỉ với một backend | Upstream certificate/ALPN/protocol mismatch | TLS B, certificate identity, port, H1/H2 |
| Client thấy `421` | HTTP authority và connection không phù hợp | `:authority`/`Host`, origin policy, H2 coalescing |
| HTTP/3 không kết nối nhưng H2 được | QUIC/UDP/network/client support | UDP path, H3 advertisement, edge support |
| SSE chậm dù backend gửi ngay | Gateway buffering/flush/timeout | TTFB và per-chunk timing từng hop |
| gRPC báo lỗi dù HTTP `200` | Trailers/gRPC status không tới client | H2 stream/trailers/protocol support |
| HTTP/2 malformed message | Field connection-specific H1 lọt vào H2 | `Connection`, `Transfer-Encoding`, gateway conversion |
| `504` sau POST, backend ghi đã xử lý | Timeout giữa các hop | Deadline và idempotency/reconciliation |
| Cache trả sai ngôn ngữ | `Vary` hoặc representation metadata sai | `Accept-Language`/`Accept-Encoding`/cache key |

## 16. Java 11+: mô phỏng cấu hình client và kế hoạch upstream, không gọi mạng

Ví dụ sau minh họa **hai thứ tách biệt**: client có thể *ưu tiên* HTTP/2 khi gọi URL công khai; và gateway có thể có **kế hoạch upstream HTTPS/H1** độc lập. Mọi đối tượng được tạo trong bộ nhớ; chương trình **không gọi `send()`**, không mở kết nối hay thực hiện TLS handshake.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;
import java.util.Map;
import java.util.Set;

public class TlsHopPolicyDemo {
    static final class UpstreamPlan {
        final URI target;
        final String protocol;
        final boolean requireMutualTls;

        UpstreamPlan(URI target, String protocol, boolean requireMutualTls) {
            this.target = target;
            this.protocol = protocol;
            this.requireMutualTls = requireMutualTls;
        }
    }

    static final Set<String> ALLOWED_PUBLIC_HOSTS =
        Set.of("api.example");

    static final Map<String, UpstreamPlan> ROUTES = Map.of(
        "/v1/orders",
        new UpstreamPlan(
            URI.create("https://orders.internal:8443"),
            "HTTP/1.1", true)
    );

    static boolean isSegmentPrefix(String path, String prefix) {
        return path.equals(prefix) || path.startsWith(prefix + "/");
    }

    static UpstreamPlan selectPlan(URI publicUri) {
        // Giả định URL đã được parse và validate bởi HTTP gateway.
        if (!"https".equalsIgnoreCase(publicUri.getScheme())
                || publicUri.getHost() == null
                || !ALLOWED_PUBLIC_HOSTS.contains(
                    publicUri.getHost().toLowerCase(
                        java.util.Locale.ROOT))) {
            throw new IllegalArgumentException("Unexpected public origin");
        }

        String path = publicUri.getRawPath();
        if (path == null || path.contains("%")) {
            // Demo từ chối encoded paths để tránh ambiguity ở mô hình nhỏ.
            throw new IllegalArgumentException("Unsupported raw path");
        }
        for (Map.Entry<String, UpstreamPlan> route : ROUTES.entrySet()) {
            if (isSegmentPrefix(path, route.getKey())) {
                return route.getValue();
            }
        }
        throw new IllegalArgumentException("No matching route");
    }

    public static void main(String[] args) {
        URI publicUri = URI.create(
            "https://api.example/v1/orders/42");

        // Chỉ tạo client; HTTP_2 là lựa chọn phiên bản mong muốn,
        // không chứng minh protocol thực được thương lượng.
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(4))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(publicUri)
            .header("Accept", "application/json")
            .GET()
            .build();

        UpstreamPlan plan = selectPlan(request.uri());
        System.out.println(request.uri());
        // https://api.example/v1/orders/42
        System.out.println(client.version());
        // HTTP_2 (mức cấu hình client, chưa có network)
        System.out.println(plan.target);
        // https://orders.internal:8443
        System.out.println(plan.protocol);
        // HTTP/1.1 (chính sách upstream minh họa)
        System.out.println(plan.requireMutualTls);
        // true (policy mong muốn, chưa có mTLS thật)
    }
}
~~~

### 16.1. Điều ví dụ cho thấy

- Public URL và upstream URI **khác nhau**; gateway là ranh giới định tuyến.
- HTTP version của client kết nối tới edge **không buộc** backend dùng cùng phiên bản.
- `https://orders.internal:8443` chỉ thể hiện mong muốn kết nối TLS upstream; nó **không chứng minh** server certificate hợp lệ.
- `requireMutualTls = true` là một **cờ policy của ví dụ**, không tự cài đặt SSLContext, client certificate hay trust store.
- `followRedirects(NEVER)` giúp ứng dụng giữ quyền xem xét `Location` trước khi thực hiện request tiếp.

### 16.2. Không sao chép thành gateway sản xuất

Code không:

1. Nhận raw HTTP connections, parse `Host`/`:authority` hay xử lý SNI/ALPN.
2. Kiểm tra certificate SAN, chain, mTLS peer identity, revocation policy hoặc TLS ciphers.
3. Đọc `Forwarded` từ trusted edge, thực hiện authentication/authorization.
4. Chọn healthy instance, rewrite path, tạo HTTP upstream request hoặc stream content.
5. Hỗ trợ HTTP/3 trong Java 11 standard `HttpClient`; Java 11 API ở ví dụ chỉ có cấu hình `HTTP_1_1`/`HTTP_2`.
6. Thực hiện cache, retries, timeouts theo hop, protocol bridging hoặc trailer conversion.

Việc từ chối mọi path có ký tự `%` trong code là **giới hạn cố ý của demo**; một gateway thật cần xử lý URI encoding theo chuẩn và một chính sách canonicalization đã kiểm thử. Việc kiểm tra raw path ở đây **không phải** mô hình security đầy đủ.

### 16.3. Một số tình huống test kiến trúc

| Public client hop | Gateway upstream hop | Điều cần kiểm chứng |
|---|---|---|
| H2 over TLS | H1 over cleartext | Có chấp nhận ranh giới bảo mật cleartext không? Framing conversion đúng không? |
| H2 over TLS | H1 over TLS | Upstream certificate/hostname được xác thực đúng? |
| H3 over QUIC | H2 over mTLS | UDP/QUIC public, upstream trust và HTTP conversion |
| H1 WebSocket Upgrade | H2 extended CONNECT | Gateway hỗ trợ cả hai cơ chế WebSocket không? |
| H2 gRPC stream | H2 gRPC backend | Trailers và streaming timeout được giữ đúng không? |
| Browser HTTPS → edge | Backend HTTP | Cookie Secure, public scheme, Location và HSTS có đúng không? |

## 17. Bài tập thực hành có lời giải

### Bài A — HTTPS ở browser có chứng minh HTTPS upstream?

Browser gọi `https://api.example/orders`, reverse proxy kết thúc TLS rồi forward HTTP/1.1 cleartext tới backend.

**Lời giải:** Không. Browser–proxy có TLS, proxy–backend **không có TLS** trong kiến trúc mô tả. Cần đánh giá ranh giới mạng và bảo vệ dữ liệu của hop sau.

### Bài B — Passthrough có route theo path không?

Một L4 device chỉ chuyển tiếp TLS encrypted bytes tới backend.

**Lời giải:** Không thể trực tiếp route theo `/v1/orders` khi chưa giải mã HTTP. Nó có thể sử dụng dữ liệu transport và một số metadata handshake khi sẵn có, nhưng path được bảo vệ bên trong TLS.

### Bài C — Hai phiên TLS có phải một kênh end-to-end?

~~~text
Client == TLS A ==> Edge == TLS B ==> Backend
~~~

**Lời giải:** Đây là **hai TLS sessions độc lập**. Edge giải mã HTTP ở giữa, dù cả hai hop đều được mã hóa trên đường truyền. Không gọi đó là một phiên TLS trực tiếp client–backend.

### Bài D — Client mTLS và backend identity

Client trình chứng thư cho edge, edge lại dùng mTLS của chính gateway tới backend.

**Hỏi:** Backend có tự nhìn thấy chứng thư TLS của client ban đầu không?

**Lời giải:** Không, backend nhìn thấy TLS peer của **hop sau**. Muốn chuyển identity của client ban đầu phải có assertion/metadata an toàn theo hợp đồng và trust boundary, không tin header client tự tạo.

### Bài E — SNI và Host

TLS connection có SNI `api.example`, một HTTP/2 request trên connection lại có `:authority: other.example`.

**Lời giải:** Không mặc định coi authority đó hợp lệ chỉ vì TLS thành công. Server cần xem quyền phục vụ origin, certificate và routing/coalescing policy; `421` có thể phù hợp nếu request bị misdirected.

### Bài F — ALPN trên hai hop

Client ↔ edge thương lượng `h2`, edge ↔ backend thương lượng `http/1.1`.

**Lời giải:** Hợp lệ trong kiến trúc gateway chuyển giao thức. Mỗi hop có **kết nối và ALPN riêng**; phải bảo toàn HTTP semantics và chuyển framing đúng.

### Bài G — HTTP/3 chạy trên TCP?

Một người nói “HTTP/3 là HTTP/2 đổi port TCP”.

**Lời giải:** Sai. HTTP/3 chạy qua **QUIC**, sử dụng TLS 1.3 tích hợp; không phải HTTP/2 framing qua TCP. Hạ tầng còn phải có hỗ trợ UDP/QUIC thích hợp.

### Bài H — H3 public nhưng backend H1

Client dùng HTTP/3 tới CDN, CDN dùng HTTP/1.1 qua TLS tới origin.

**Lời giải:** Có thể hợp lệ. CDN đọc HTTP semantics rồi tạo H1 request/response mới; origin không bắt buộc hỗ trợ H3. Phải kiểm tra forwarding, framing và TLS identity trên hop origin.

### Bài I — Certificate mismatch ở backend

Gateway kết nối `https://orders.internal:8443` nhưng upstream certificate chỉ hợp lệ cho `api.example`.

**Lời giải:** Không tắt hostname verification. Sửa danh tính upstream được dùng, certificate SAN hoặc cấu hình service identity/trust để xác thực đúng peer.

### Bài J — Backend redirect HTTPS vòng

Browser đã dùng HTTPS, nhưng backend sau TLS termination trả `301` sang chính URL HTTPS liên tục.

**Lời giải:** Backend có thể nhìn hop upstream HTTP và tưởng public request là HTTP. Kiểm tra public base URL, forwarded scheme do edge tin cậy tạo, và các rule redirect giữa tầng edge/backend.

### Bài K — Fake X-Forwarded-Proto

Client tự gửi `X-Forwarded-Proto: https` tới backend/gateway.

**Lời giải:** Đây không phải chứng cứ TLS public. Chỉ tin giá trị từ proxy đã xác thực và đã xóa/chuẩn hóa dữ liệu client gửi trước đó.

### Bài L — Secure cookie trên backend HTTP

Edge nhận HTTPS, backend qua HTTP tạo `Set-Cookie`.

**Hỏi:** Có thể đặt `Secure` cho cookie browser không?

**Lời giải:** Có, nếu cookie được gửi tới browser qua HTTPS và policy phù hợp. Backend cần biết **public scheme** đúng; hop nội bộ HTTP không tự quyết định có nên bỏ `Secure`.

### Bài M — HSTS có bảo vệ upstream không?

Response có `Strict-Transport-Security: max-age=31536000` nhưng gateway gọi origin bằng HTTP.

**Lời giải:** HSTS ảnh hưởng user agent đối với public host theo chuẩn; nó **không bật TLS** cho gateway ↔ origin. Cần cấu hình upstream TLS riêng.

### Bài N — Chunked sang H2

Gateway nhận H1 chunked chứa `hello`, bỏ `Transfer-Encoding` nhưng giữ các byte `5`, `0` vào H2 DATA frames.

**Lời giải:** Sai. Phải **dechunk** H1, gửi content thực qua H2 frames. Chunk markers không phải application content.

### Bài O — Connection: close ở upstream

Backend H1 trả `Connection: close`, client đang dùng H2 tới gateway.

**Lời giải:** Gateway đóng/không reuse **upstream H1 connection** theo quy tắc; không có nghĩa phải gắn `Connection: close` hoặc buộc đóng H2 client connection.

### Bài P — 502 vì TLS upstream

Gateway trả `502`, log chỉ ra lỗi xác thực chứng thư của backend.

**Lời giải:** Đây là lỗi **hop gateway ↔ backend**, không chứng minh public TLS client ↔ gateway sai. Kiểm tra upstream SAN/CA/identity, không tắt TLS verification.

### Bài Q — Browser báo lỗi TLS không thấy status

Client không tin certificate của public edge và không nhận status `4xx`/`5xx`.

**Lời giải:** Hợp lý: TLS handshake/validation thất bại **trước HTTP response**. HTTP status chỉ có nghĩa khi đã có HTTP message.

### Bài R — 504 sau POST

Gateway chờ upstream quá hạn và trả `504` sau khi đã forward `POST /payments`.

**Lời giải:** Không mặc định gửi lại POST. Backend có thể đã commit; cần idempotency key/transaction query, retry budget và kiểm soát tác dụng phụ.

### Bài S — gRPC qua gateway trả HTTP 200

Gateway thấy HTTP `200` nhưng gRPC client báo lỗi.

**Lời giải:** Phải kiểm tra gRPC status/trailers, stream reset, proxy support và timeout; HTTP status riêng không mô tả hết kết quả RPC.

### Bài T — SSE bị buffer

Backend gửi event mỗi giây, gateway chỉ trả sau 30 giây dù response đầu là `200`.

**Lời giải:** Có thể do response buffering/flush policy hoặc timeout; đo stream theo từng hop và dùng cấu hình phù hợp với SSE, không chỉ kiểm tra TLS hoặc status.

### Bài U — 0-RTT và thanh toán

Client/gateway muốn bật early data cho `POST /payments` để giảm độ trễ.

**Lời giải:** Phải xét nguy cơ replay và không xử lý thao tác không replay-safe theo chính sách early data. Dùng idempotency contract, hạn chế early data và hiểu `425 Too Early` khi phù hợp.

### Bài V — Cache response theo người dùng

TLS edge phục vụ `GET /account` với `Authorization`, nhưng shared cache dùng cùng bản cho mọi token.

**Lời giải:** Nguy hiểm. TLS không thay cache policy; cần áp dụng RFC 9111, xác thực principal và dùng `Cache-Control: private`/`no-store` phù hợp, không trộn dữ liệu cá nhân.

### Bài W — Alt-Svc bảo đảm H3?

Response H2 chứa `Alt-Svc: h3=":443"; ma=86400`.

**Lời giải:** Không bảo đảm client luôn dùng H3. Nó chỉ công bố khả năng dịch vụ thay thế theo quy tắc; client/network/policy/UDP availability có thể làm request sau vẫn dùng H2.

### Bài X — Proxy tunnel và TLS interception

Client dùng `CONNECT api.example:443` qua corporate forward proxy.

**Lời giải:** Với tunnel thông thường, proxy chuyển byte TLS và không tự đọc HTTP nội dung. Nếu có TLS inspection được ủy quyền, proxy kết thúc TLS và tạo phiên khác; trust boundary và chính sách riêng tư khác hẳn.

## 18. Checklist triển khai và tài liệu tham khảo

### 18.1. Checklist thiết kế

1. **Vẽ toàn bộ hop:** client, CDN, edge, gateway, mesh, origin.
2. **Đánh dấu TLS boundaries:** passthrough, termination, re-encryption; hop nào cleartext?
3. **Xác định peer identities:** public certificate/hostname, upstream server identity, mTLS client identity.
4. **Kiểm tra trust:** không disable certificate verification, không chấp nhận forwarded identity tự khai.
5. **Ghi phiên bản HTTP mỗi hop:** ALPN, H1/H2/H3, QUIC/UDP và protocol conversion.
6. **Kiểm tra message framing:** Content-Length, Transfer-Encoding, trailers và connection-specific fields.
7. **Thiết kế public scheme:** redirect, `Location`, `Set-Cookie`, HSTS, CORS và canonical URL.
8. **Bảo vệ credentials:** token/cookie/cert private keys không rơi vào logs hay upstream không được phép.
9. **Xử lý cache:** shared cache restrictions, `Vary`, content negotiation và validators.
10. **Hỗ trợ streaming:** buffering, idle timeout, WebSocket/gRPC và graceful draining.
11. **Kiểm soát retry:** idempotency, deadline, backoff, early-data/replay policy.
12. **Kiểm thử lỗi từng hop:** certificate mismatch, upstream TLS handshake, ALPN mismatch, 421/502/503/504 và timeout.

### 18.2. Khi debug, bắt đầu từ hop có lỗi chứ không từ tên công nghệ

~~~text
Public URL / resource identity
          ↓
Client transport + TLS handshake
          ↓
HTTP protocol A + request
          ↓
TLS termination / proxy policy
          ↓
Upstream transport + TLS handshake B
          ↓
HTTP protocol B + service processing
          ↓
Response framing + content + TLS return path
~~~

**Điểm cốt lõi:** HTTPS công khai xác thực và bảo vệ **kết nối tới điểm kết thúc TLS công khai**. Mọi kết nối phía sau là **một hop có cấu hình TLS, HTTP version, authority và trust boundary riêng**. Muốn bảo đảm request–response an toàn, cần kiểm tra từng hop, đồng thời giữ đúng ngữ nghĩa method, status, headers, body, cache, redirect và streaming khi chuyển giao thức.

### 18.3. Nguồn quy phạm và tài liệu nền

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): ngữ nghĩa HTTP, scheme, intermediaries, authentication, authority, status, message forwarding.
- [RFC 9110 — mục 3: Terminology and Core Concepts](https://www.rfc-editor.org/rfc/rfc9110.html#section-3): resource, representation, origin, intermediary và kết nối.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): framing, chunked, persistent connections, Content-Length và Transfer-Encoding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, ALPN, stream, origin validation, GOAWAY và giới hạn connection-specific fields.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP qua QUIC, field sections, streams, cơ chế H3.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC connections, streams, transport và quản lý kết nối.
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001.html): cách TLS 1.3 được tích hợp vào QUIC.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshake, session resumption và early data.
- [RFC 7301 — TLS ALPN Extension](https://www.rfc-editor.org/rfc/rfc7301.html): negotiation giao thức ứng dụng.
- [RFC 6066 — TLS Extensions](https://www.rfc-editor.org/rfc/rfc6066.html): Server Name Indication (SNI).
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): mô tả proxy client/proto/host và chuỗi forward.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797.html): chính sách HSTS của user agent.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): shared caches, Vary, Cache-Control và validator.
- [RFC 7838 — HTTP Alternative Services](https://www.rfc-editor.org/rfc/rfc7838.html): Alt-Svc và quảng bá dịch vụ thay thế.
- [RFC 8441 — WebSocket over HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html) và [RFC 9220 — WebSocket over HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): extended CONNECT.
- [RFC 8470 — Using Early Data in HTTP](https://www.rfc-editor.org/rfc/rfc8470.html): replay risk và `425 Too Early`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bảo vệ Bearer credentials khi đi qua các trung gian.
