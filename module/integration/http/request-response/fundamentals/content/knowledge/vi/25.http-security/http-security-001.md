# HTTPS bảo vệ đường truyền và ranh giới bảo vệ thực tế

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Giải thích **HTTPS là HTTP truyền qua kết nối được bảo vệ bởi TLS** và phân biệt rõ HTTP semantics với bảo mật ở tầng truyền tải.
2. Trình bày ba thuộc tính quan trọng khi dùng HTTPS đúng cách: **tính bí mật**, **tính toàn vẹn** và **xác thực danh tính server**.
3. Đọc hành trình URL → DNS → kết nối → TLS handshake → HTTP request/response để xác định **dữ liệu nào được mã hóa** và **metadata nào có thể vẫn lộ**.
4. Hiểu chứng chỉ X.509, chuỗi chứng chỉ, CA tin cậy, tên host trong SAN, kiểm tra hạn sử dụng và hậu quả của việc tắt certificate/hostname verification.
5. Giải thích ranh giới của TLS khi có **CDN, load balancer, API gateway, reverse proxy, service mesh, TLS termination và proxy trung gian**.
6. Phân biệt HTTPS với **đăng nhập, phân quyền, chống XSS, CSRF, injection, phishing và mã hóa dữ liệu lưu trữ**.
7. Sử dụng đúng HSTS, cookie `Secure`/`HttpOnly`/`SameSite`, redirect, mixed content và chính sách xử lý dữ liệu nhạy cảm trên URL.
8. Hiểu vì sao HTTP/2, HTTP/3, TLS 1.3, session resumption và 0-RTT **không loại bỏ** nhu cầu đánh giá replay/idempotency.
9. Thực hành Java `HttpClient` và các công cụ kiểm tra HTTPS mà **không tắt xác thực chứng chỉ**.
10. Xây một threat model và bộ kiểm thử chứng minh **mỗi chặng** trong kiến trúc có chính sách bảo vệ phù hợp.

Bài thuộc chương **Bảo mật HTTP** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module giúp hiểu hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối; từ đó phân tích cache, redirect, content negotiation và lỗi truyền tải đúng ngữ nghĩa. Trong phạm vi này, HTTPS cần được nhìn nhận chính xác: nó bảo vệ **kết nối truyền thông** giữa hai đầu TLS, không tự bảo đảm rằng mọi thành phần xử lý dữ liệu đều đáng tin hay mọi thao tác nghiệp vụ đều an toàn.

> **Nguyên tắc cốt lõi:** HTTPS là nền tảng thiết yếu cho giao tiếp HTTP an toàn, nhưng **“đã có ổ khóa HTTPS” không đồng nghĩa “mọi thứ đã an toàn”**. Hãy xác định **ai đang kết thúc TLS**, **dữ liệu ở dạng rõ tại đâu**, **bên nào được xác thực**, và **các lớp bảo vệ ngoài TLS còn thiếu gì**.

---

## 1. Bài toán: đọc được gì trên đường truyền HTTP thông thường?

Giả sử một ứng dụng gửi dữ liệu đăng nhập bằng HTTP không có TLS:

```http
POST /sessions HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"username":"learner@example.test","password":"example-password"}
```

Đây là ví dụ định dạng HTTP/1.1, **không dùng mật khẩu thật**. Nếu giao tiếp thực sự đi qua HTTP cleartext, một tác nhân có thể quan sát đường truyền ở vị trí thích hợp có thể đọc hoặc can thiệp vào:

- Method `POST` và đường dẫn `/sessions`.
- Header `Content-Type`, `Cookie` hay `Authorization` nếu có.
- Request body chứa username/password.
- Response status và body trả về.
- Nội dung được sửa giữa client và server nếu kẻ tấn công kiểm soát đường truyền.

Không phải mọi thiết bị trên Internet đều nhìn thấy mọi byte HTTP của bạn; khả năng quan sát phụ thuộc topology. Nhưng **HTTP cleartext không cung cấp cơ chế mã hóa và xác thực server ở tầng truyền tải**.

### Một cuộc tấn công có thể nhắm đến cả tính toàn vẹn

Không chỉ đọc thông tin, attacker có vị trí thích hợp có thể cố:

```text
Client gửi:
POST /transfer
{"to":"account-A","amount":1000}

Attacker sửa trên chặng HTTP cleartext:
{"to":"account-B","amount":1000}
```

Một server nhận được body bị sửa có thể không biết nội dung đó đã bị can thiệp **nếu không có cơ chế bảo vệ bổ sung**.

HTTPS/TLS được thiết kế để ngăn việc đọc và sửa lén **các byte HTTP được bảo vệ trên chặng TLS**. Nhưng cần hiểu ranh giới ấy.

## 2. HTTPS là gì?

**HTTPS** là cách dùng giao thức HTTP qua một kênh truyền được bảo vệ bằng **Transport Layer Security (TLS)**.

Một URL:

```text
https://api.example.test:443/lessons/42?lang=vi
```

có các thành phần:

| Thành phần | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Scheme | `https` | Yêu cầu giao tiếp HTTPS |
| Host | `api.example.test` | Danh tính đích cần xác thực theo host |
| Port | `443` | Port mặc định thường dùng của HTTPS |
| Path | `/lessons/42` | Định danh tài nguyên HTTP |
| Query | `lang=vi` | Tham số truy vấn HTTP |

Port 443 là **mặc định**, không phải điều kiện bắt buộc: `https://api.example.test:8443/...` vẫn là URL HTTPS nếu server triển khai TLS tại port đó.

### HTTPS không phải “một HTTP method đặc biệt”

`GET`, `POST`, `PUT`, `DELETE`, `PATCH`, `HEAD`, `OPTIONS`, status `200`/`404`/`503`, các header như `Content-Type`, `Accept`, `Cache-Control` và body đều giữ **ngữ nghĩa HTTP**.

HTTPS bổ sung bảo vệ đường truyền, không đổi ý nghĩa của method:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Đặt request này trên HTTPS **không tự làm `POST` trở nên lũy đẳng**. Nếu client gửi hai lần, server vẫn có thể tạo hai đơn nếu API không chống trùng.

## 3. Ba thuộc tính cốt lõi của TLS khi được cấu hình và xác thực đúng

| Thuộc tính | TLS hỗ trợ điều gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| **Confidentiality — bí mật** | Người ngoài không có khóa thích hợp khó đọc được HTTP payload đã mã hóa | Endpoint TLS vẫn đọc được; metadata mạng vẫn có thể lộ |
| **Integrity — toàn vẹn** | Phát hiện việc sửa đổi trái phép dữ liệu được bảo vệ trên kết nối | Không ngăn application hoặc endpoint hợp lệ tự sửa dữ liệu |
| **Peer authentication — xác thực đầu đối diện** | Thông thường client xác thực **server** qua chứng chỉ/tên host | Không tự xác thực **người dùng**; mTLS mới có thể xác thực client ở tầng TLS |

### Cụm từ “khi cấu hình đúng” rất quan trọng

Nếu ứng dụng:

- Tắt certificate verification.
- Chấp nhận mọi hostname.
- Tin nhầm một CA độc hại.
- Bị cài một root certificate không mong muốn.
- Kết nối qua một TLS-terminating proxy mà không biết.

thì điều kiện xác thực đầu đối diện có thể thay đổi đáng kể.

**Có mã hóa mà không xác thực đúng peer vẫn có thể bị man-in-the-middle:** client có thể lập một kênh TLS mã hóa an toàn ... với **kẻ giả mạo server**.

## 4. HTTPS bảo vệ kết nối, không phải mặc định end-to-end application data

Một sơ đồ tối giản:

```mermaid
flowchart LR
    C[Client] -- "HTTPS/TLS" --> S[Origin server]
```

Nếu client trực tiếp thiết lập TLS với origin server mong muốn, byte HTTP được bảo vệ giữa **hai TLS endpoints đó**.

Nhưng nhiều hệ thống thực có thêm proxy:

```mermaid
flowchart LR
    C[Client] -- "TLS A" --> E[CDN hoặc gateway]
    E -- "TLS B hoặc HTTP nội bộ" --> O[Origin]
    O --> D[(Database)]
```

Tại gateway, **TLS A đã kết thúc**. Gateway có thể đọc URL path, headers và body rõ để:

- Định tuyến request.
- Kiểm tra token.
- Áp rate limiting.
- Ghi log.
- Cache response.
- Biến đổi header.
- Chuyển request tới origin.

Nếu từ gateway tới origin là HTTP cleartext, **chặng đó không được TLS A bảo vệ**. Nếu dùng TLS B, đó là **một kết nối TLS mới**, với peer authentication và trust boundary riêng.

> **Không kết luận “Client thấy HTTPS nên dữ liệu luôn được mã hóa cho tới database”.** Cần mô tả **từng hop** và vị trí xử lý dạng rõ.

## 5. Hành trình một request HTTPS

Ví dụ:

```text
https://api.example.test/lessons/42?lang=vi
```

Một hành trình điển hình gồm:

1. Client parse URL thành scheme `https`, host, port, path và query.
2. Client xác định địa chỉ đích: thường qua DNS, nhưng có thể từ cache, hệ thống proxy hoặc cách phân giải khác.
3. Thiết lập kết nối phù hợp: TCP/TLS cho HTTPS thường gặp qua HTTP/1.1 hoặc HTTP/2, hoặc QUIC với TLS 1.3 cho HTTP/3.
4. Thực hiện TLS handshake: thương lượng tham số, xác thực peer theo chính sách và thiết lập khóa phiên.
5. Đàm phán giao thức ứng dụng qua ALPN nếu có, ví dụ `http/1.1`, `h2` hoặc `h3`.
6. Gửi HTTP request đã được bảo vệ trên kết nối.
7. Server/terminating proxy giải mã tại TLS endpoint, xử lý HTTP.
8. Response HTTP được bảo vệ khi truyền lại trên chặng TLS.
9. Client xác thực dữ liệu TLS, giải mã và xử lý response theo HTTP semantics.

```mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant R as DNS resolver
    participant S as TLS endpoint
    C->>R: Tra cứu api.example.test
    R-->>C: Địa chỉ đích
    C->>S: Thiết lập transport
    C->>S: TLS ClientHello và handshake
    S-->>C: Chứng chỉ/handshake theo protocol
    Note over C,S: Xác thực peer và thiết lập khóa phiên
    C->>S: HTTP GET đã được TLS bảo vệ
    S-->>C: HTTP 200 và JSON đã được TLS bảo vệ
```

### Không phải tất cả các bước đều giống nhau trên mọi phiên bản

- HTTP/1.1 và HTTP/2 thường sử dụng HTTPS trên TCP/TLS.
- HTTP/3 chạy trên QUIC và tích hợp TLS 1.3 theo cơ chế của QUIC; không phải đơn giản “TCP rồi TLS rồi HTTP/3”.
- Kết nối có thể được tái sử dụng, resumption có thể rút ngắn handshake, proxy có thể thay đổi số hop.

Sơ đồ chỉ mô tả **luồng khái niệm**, không phải một packet capture đầy đủ của TLS 1.3.

## 6. TLS handshake đạt điều gì?

TLS handshake cho hai đầu kết nối đạt thỏa thuận về:

- Phiên bản TLS và bộ thuật toán được hỗ trợ.
- Khóa phiên để bảo vệ dữ liệu.
- Xác thực server theo chứng chỉ và chính sách trust.
- Các tham số giao thức, có thể gồm ALPN.
- Một số cơ chế resumption/early data khi được hỗ trợ.

### Trọng tâm không phải “gửi khóa bí mật qua Internet”

Trong TLS hiện đại, hai đầu có thể thực hiện key exchange có tính chất bí mật chuyển tiếp, tạo shared secret/traffic secrets mà **không cần gửi khóa phiên rõ** qua mạng.

TLS 1.3 có thiết kế handshake khác TLS 1.2; không nên dùng sơ đồ “RSA mã hóa khóa phiên” lịch sử để giải thích tất cả HTTPS hiện đại.

### TLS record bảo vệ dữ liệu ứng dụng

Sau handshake, HTTP messages đi qua các cơ chế mã hóa có xác thực của TLS hoặc QUIC. Người quan sát ngoài không thể chỉ nhìn packet mà đọc trực tiếp:

```http
Authorization: Bearer ...
Cookie: session=...
Content-Type: application/json

{"secret":"..."}
```

Tuy nhiên, **độ dài, nhịp gửi và một số metadata tầng mạng** vẫn có thể lộ.

## 7. Chứng chỉ server và chuỗi tin cậy

Khi client kết nối:

```text
https://api.example.test
```

nó cần xác minh server đang trao đổi khóa TLS thực sự có quyền đại diện cho hostname đó theo **mô hình tin cậy của client**.

Một chuỗi chứng chỉ điển hình:

```text
Trust anchor / Root CA được client tin cậy
        |
        v
Intermediate CA
        |
        v
Leaf/server certificate cho api.example.test
```

Client kiểm tra những yếu tố như:

- Chuỗi chứng chỉ được xác minh tới trust anchor được phép.
- Chữ ký và thuật toán phù hợp với policy.
- Chứng chỉ server còn hiệu lực theo thời gian.
- Chứng chỉ có các mục đích/constraints thích hợp.
- Danh tính host yêu cầu khớp thông tin tên trong chứng chỉ.
- Các kiểm tra trạng thái thu hồi/chính sách nền tảng nếu được áp dụng.

**Không phải cứ server gửi “một chứng chỉ” là client phải tin.** Niềm tin xuất phát từ trust store và kiểm tra đúng chuỗi/host.

### CA tin cậy nằm ở đâu?

Tùy nền tảng, ứng dụng có thể dùng:

- Trust store của hệ điều hành.
- Trust store của runtime (ví dụ Java).
- Trust store riêng của ứng dụng/tổ chức.
- Certificate/CA riêng được cài đặt có kiểm soát.

Điều đó giải thích vì sao một endpoint có thể được browser tin nhưng một Java runtime cũ hoặc container cấu hình khác lại báo lỗi certificate path.

## 8. Hostname verification: đúng CA chưa đủ

Ví dụ client muốn:

```text
https://api.example.test
```

Nhưng server trả chứng chỉ chỉ có tên:

```text
www.other.example.test
```

Dù chứng chỉ được ký bởi một CA đáng tin, **hostname không khớp** mục tiêu client muốn kết nối. Client đúng phải từ chối theo chính sách xác thực host.

Trong thực tế hiện đại, danh sách tên host/IP hợp lệ được thể hiện qua extension **Subject Alternative Name (SAN)**. Không dựa vào một Common Name tùy ý làm bảo đảm tương thích với client hiện đại.

### Các lỗi thường gặp

| Tình huống | Ý nghĩa | Cách xử lý đúng |
| --- | --- | --- |
| Chứng chỉ hết hạn | Thời gian hiệu lực không đạt | Gia hạn/triển khai chứng chỉ hợp lệ |
| Hostname không khớp | Có thể kết nối nhầm host hoặc cấu hình sai | Sửa endpoint/SAN/routing |
| CA không tin cậy | Không có trust path được phép | Cấu hình trust store/CA hợp lệ |
| Thiếu intermediate | Server không gửi chain đủ cho client xây path | Sửa cấu hình chain |
| Server name khác do CDN/proxy | TLS endpoint không đúng identity kỳ vọng | Kiểm tra host, SNI và chứng chỉ |
| Đồng hồ client sai | Kiểm tra hiệu lực có thể thất bại | Sửa đồng hồ hệ thống |
| Trust store bị thay đổi | Mô hình trust bị thay đổi | Điều tra quản trị/security |

### Không “sửa nhanh” bằng cách tin tất cả

Một anti-pattern:

```java
// PSEUDOCODE NGUY HIỂM — KHÔNG SỬ DỤNG.
// trustAllCertificates();
// disableHostnameVerification();
// sendSensitiveRequest();
```

Việc tắt validation có thể khiến HTTPS mất khả năng phân biệt server thật với server giả mạo. Một kết nối vẫn hiển thị đang dùng TLS, nhưng **xác thực danh tính không còn được đảm bảo**.

Giải pháp đúng là cấp chứng chỉ phù hợp, cấu hình private CA được tin cậy, sửa DNS/host hoặc trust store theo quy trình an toàn.

## 9. TLS 1.2, TLS 1.3 và chính sách cấu hình

Trong hệ sinh thái hiện đại, TLS 1.3 thường là lựa chọn ưu tiên; TLS 1.2 được duy trì ở nhiều nơi khi cấu hình các bộ thuật toán an toàn phù hợp. Các phiên bản SSL/TLS cũ có lỗ hổng đã biết và không nên được dùng cho kết nối sản xuất hiện đại.

### Khái niệm cần nắm

- **TLS version:** phiên bản giao thức bảo mật.
- **Cipher suite:** lựa chọn thuật toán mã hóa và xác thực theo semantics của phiên bản.
- **Key exchange:** quá trình hình thành khóa cho kết nối.
- **Forward secrecy:** tính chất giúp giới hạn hậu quả nếu một khóa dài hạn bị lộ trong tương lai, tùy handshake.
- **Session resumption:** tận dụng trạng thái bảo mật trước để giảm chi phí kết nối mới.

**Không tự suy “TLS 1.3” nghĩa application không thể bị tấn công.** TLS bảo vệ kết nối; cấu hình authorization, input validation, code chạy trong server và dữ liệu được lưu vẫn là ranh giới khác.

### Không hardcode những cipher cũ vì “tương thích”

Trong sản phẩm thật nên sử dụng cấu hình TLS được nền tảng hỗ trợ, duy trì runtime/OS/proxy và kiểm tra yêu cầu chính sách bảo mật của tổ chức. Đừng sửa cấu hình chỉ để một client cũ kết nối bằng cách bật các giao thức lỗi thời mà không đánh giá rủi ro.

## 10. HTTPS bảo vệ những phần nào của HTTP message?

Đây là một request HTTP/1.1 **ở dạng đã được giải mã tại endpoint**:

```http
POST /profiles/42?mode=update HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
Cookie: session=<redacted>
Content-Type: application/json
Accept: application/json

{"displayName":"Minh"}
```

Khi request đi đúng qua TLS, **request line hoặc HTTP/2/3 pseudo-headers, HTTP headers và content body** đều là **dữ liệu ứng dụng được bảo vệ** trên kết nối.

| Dữ liệu | TLS trên một chặng HTTPS bảo vệ? | Lưu ý |
| --- | --- | --- |
| HTTP method (`POST`) | Có, trong HTTP message | Endpoint/proxy có thể đọc sau giải mã |
| HTTP path (`/profiles/42`) | Có | Vẫn có thể xuất hiện trong server logs |
| Query (`mode=update`) | Có | Có thể lộ qua lịch sử, log, Referer, analytics |
| `Authorization` | Có khi truyền trong TLS | Endpoint vẫn có thể log hoặc rò rỉ token |
| `Cookie` | Có khi truyền trong TLS | Cookie cần chính sách Secure/HttpOnly/SameSite phù hợp |
| `Content-Type`/`Accept` | Có | Proxy có thể đọc/sửa sau termination |
| Request body | Có | Server, CDN/gateway TLS endpoint thấy plaintext |
| Response status/headers/body | Có | Cache và endpoint hợp lệ có thể thấy |
| IP đích và port | **Không được TLS che hoàn toàn** | Cần để định tuyến packet |
| DNS lookup thường | **Không phải do HTTPS tự mã hóa** | Phụ thuộc DNS transport riêng |
| Tên miền trong TLS SNI | Có thể lộ nếu không có ECH | Không khẳng định luôn ẩn |
| Timing/kích thước traffic | Có thể quan sát phần nào | Traffic analysis vẫn có thể xảy ra |

**Từ “được bảo vệ” ở đây nghĩa dữ liệu nằm trong kênh TLS**, không có nghĩa không bao giờ tồn tại ở dạng rõ trong bộ nhớ, cache, telemetry hoặc storage.

## 11. URL path, query được mã hóa trên đường truyền — nhưng có thể lộ ở nơi khác

Một hiểu nhầm phổ biến:

> “HTTPS không mã hóa phần URL sau tên miền.”

Trên một HTTPS request thông thường, **path và query thuộc HTTP message được bảo vệ trong TLS**. Người quan sát ngoài chỉ nhìn packet TLS **không đọc trực tiếp** `/search?q=secret` chỉ từ HTTP payload.

Nhưng query vẫn là vị trí **không phù hợp cho bí mật**.

### Vì sao không đặt token/password trong query?

Ví dụ nên tránh:

```text
https://api.example.test/reset-password?token=SECRET-TOKEN
```

URL này có thể xuất hiện ở:

- Lịch sử trình duyệt.
- Log của reverse proxy, server, API gateway.
- Công cụ analytics/monitoring.
- Bookmark hoặc ảnh chụp màn hình.
- Một số ngữ cảnh Referer khi điều hướng theo referrer policy.
- Hệ thống support/debug ticket nếu người dùng sao chép URL.

### Thực hành tốt hơn

- Dùng credential trong cơ chế authentication phù hợp.
- Không đặt password/API key trong query.
- Dùng token đặt lại mật khẩu **ngắn hạn, single-use**, giảm phạm vi và tránh log.
- Áp `Referrer-Policy` phù hợp cho trang nhạy cảm.
- Redact query secrets và headers nhạy cảm trong logging.

**HTTPS không xóa một URL nhạy cảm khỏi tất cả hệ thống đã xử lý URL đó.**

## 12. IP, DNS và tên miền: metadata nào còn nhìn thấy?

Khi truy cập:

```text
https://video.example.test/watch/123
```

kẻ quan sát đường mạng có thể thấy:

- IP đích.
- Port và giao thức vận chuyển (TCP/UDP).
- Thời điểm, số packet, kích thước và lượng truyền.
- Một số thông tin handshake không được bảo vệ.
- DNS queries nếu client sử dụng DNS cleartext thông thường.
- Tên host trong SNI nếu không được bảo vệ bằng ECH.

### SNI là gì?

**Server Name Indication (SNI)** giúp client chỉ ra tên server muốn kết nối khi nhiều host dùng chung IP/TLS endpoint. Trong các triển khai TLS không có **Encrypted ClientHello (ECH)**, tên trong SNI thường có thể được quan sát.

### ECH không có nghĩa toàn bộ metadata đều biến mất

ECH được thiết kế để bảo vệ một phần ClientHello, đặc biệt tên server bên trong, khi client và hạ tầng hỗ trợ triển khai phù hợp. Nhưng:

- Không phải mọi client/server/network đều hỗ trợ ECH.
- IP đích, timing và kích thước traffic vẫn có thể quan sát.
- DNS có thể lộ nếu không dùng một transport DNS được bảo vệ.
- Proxy/endpoint cuối vẫn biết đích nó phục vụ.

### HTTPS không tự biến DNS thành DoH

DNS over HTTPS (DoH) hoặc DNS over TLS (DoT) là những cơ chế bảo vệ **truy vấn DNS**, khác với HTTPS dùng để tải trang/API. Một ứng dụng có thể truy cập HTTPS nhưng vẫn tra DNS theo cách truyền thống.

Đừng hứa người dùng “HTTPS ẩn toàn bộ trang bạn truy cập” nếu chưa đánh giá **DNS, SNI/ECH, IP và traffic analysis**.

## 13. Wi-Fi công cộng và man-in-the-middle

Ở mạng Wi-Fi không tin cậy, attacker có thể cố:

- Quan sát lưu lượng.
- Đổi hướng DNS.
- Tạo captive portal giả.
- Đẩy response HTTP giả trên kết nối cleartext.
- Dẫn client đến server giả mạo.

Với HTTPS được xác thực đúng, attacker **không thể đơn giản sửa HTTP body trong kênh TLS mà client không phát hiện**.

### Nhưng attacker vẫn có thể làm gián đoạn kết nối

TLS không ngăn:

- Chặn packet hoặc ngắt kết nối.
- Làm mạng chậm, tăng latency.
- Dùng DNS poisoning để dẫn tới IP sai; TLS hostname verification khi đó phải giúp client từ chối nếu chứng chỉ không hợp lệ.
- Lừa người dùng truy cập một tên miền **khác** có chứng chỉ hợp lệ của chính tên miền giả.

### So sánh ba tình huống

| Tình huống | TLS giúp gì? | Vẫn cần gì? |
| --- | --- | --- |
| Attacker đọc packet trên Wi-Fi | Bảo vệ nội dung HTTP khỏi đọc lén | Bảo vệ endpoint và metadata |
| DNS trỏ hostname thật sang server giả | Hostname/certificate validation giúp phát hiện server không có chứng chỉ hợp lệ | Không tắt validation; bảo vệ DNS |
| Link phishing dẫn tới `login-company.example.fake` | TLS chỉ chứng minh site có chứng chỉ cho tên miền giả đó | Kiểm tra domain, anti-phishing, user education |

**Ổ khóa HTTPS không chứng minh một website hợp pháp hoặc đáng tin.** Một trang lừa đảo cũng có thể có chứng chỉ TLS hợp lệ cho domain của kẻ lừa đảo.

## 14. TLS termination: “HTTPS ở trình duyệt” kết thúc ở đâu?

Kiến trúc phổ biến:

```mermaid
flowchart LR
    U[User Browser] -- "HTTPS, TLS #1" --> C[CDN]
    C -- "HTTPS, TLS #2" --> G[API Gateway]
    G -- "HTTP hoặc HTTPS #3" --> A[Application]
    A --> DB[(Database)]
```

Mỗi mũi tên là một **trust boundary** phải được đánh giá.

### Tại CDN

CDN có thể:

- Giải mã request và xác thực kết nối client.
- Đọc đường dẫn, headers và body.
- Trả response từ cache nếu policy cho phép.
- Áp WAF/rate limiting.
- Thiết lập kết nối mới tới origin.

### Tại gateway

Gateway có thể:

- Xác thực API key.
- Chuyển token tới service.
- Thêm request ID.
- Viết access log.
- Forward hoặc biến đổi request.

### Tại application

Ứng dụng có thể:

- Parse JSON.
- Đọc dữ liệu cá nhân.
- Gọi database.
- Ghi vào logs hoặc queue.

**TLS bảo vệ mỗi chặng chỉ khi chặng ấy dùng TLS**, nhưng không bảo vệ dữ liệu đã được một endpoint tin cậy giải mã. Khi xử lý dữ liệu nhạy cảm, cần cả **security review của các bên có quyền giải mã**.

## 15. “End-to-end encrypted” và “HTTPS” không đồng nghĩa

**Transport encryption** với HTTPS bảo vệ thông tin giữa hai TLS endpoints.

**End-to-end encryption (E2EE)** của ứng dụng thường nói đến nội dung được mã hóa theo cách **những server trung gian vận chuyển không có khóa để đọc nội dung**; khóa có thể chỉ do các đầu cuối ứng dụng nắm giữ.

| Mô hình | Ai có thể đọc dữ liệu? |
| --- | --- |
| HTTPS trực tiếp browser → origin | Browser và origin TLS endpoint, cùng các thành phần ứng dụng hợp lệ phía origin |
| HTTPS browser → CDN → origin | CDN TLS endpoint có thể đọc nội dung; origin có thể đọc nếu nhận nội dung dạng rõ |
| TLS giữa tất cả service | Mỗi service là TLS endpoint vẫn có thể đọc dữ liệu mà nó nhận |
| E2EE thực sự ở tầng ứng dụng | Chỉ những đầu cuối ứng dụng nắm khóa giải mã, theo thiết kế E2EE |

### Mã hóa lại trên các hop không tạo E2EE

```text
Browser --TLS--> Gateway --TLS--> Service
```

Gateway nhìn thấy plaintext giữa hai kết nối; đó là **hop-by-hop transport encryption**, không phải E2EE nội dung qua gateway.

Không mô tả một hệ thống là E2EE nếu backend phải đọc tất cả nội dung người dùng để xử lý mà không có cơ chế mã hóa cấp ứng dụng đặc biệt.

## 16. Reverse proxy và kết nối tới origin

Một deployment có thể được mô tả:

```text
Public Internet:
Client --HTTPS--> Reverse Proxy

Private network:
Reverse Proxy --HTTP--> Application
```

Cách này từng phổ biến vì TLS termination tập trung. Tuy nhiên:

- HTTP nội bộ có thể bị đọc/sửa nếu đối thủ có vị trí trong mạng/host/container.
- Private network không tự đồng nghĩa mọi participant đều đáng tin.
- Logging và service discovery có thể tạo thêm điểm rủi ro.
- Nếu quy định hoặc threat model yêu cầu mã hóa trên đường nội bộ, cần **TLS/mTLS cho hop đó**.

### Một lựa chọn bảo vệ từng hop

```text
Client --HTTPS--> Gateway --TLS/mTLS--> Application
```

Ở đây có **hai session TLS riêng**. Gateway vẫn giải mã request để chuyển tiếp, nhưng chặng gateway → app có bảo vệ truyền tải và có thể có xác thực peer.

### Khi nào cần TLS giữa service?

Xét:

- Mạng có multi-tenant, cross-zone hoặc cross-datacenter không?
- Có thành phần không tin cậy ở cùng network không?
- Dữ liệu nhạy cảm mức nào?
- Có yêu cầu compliance/zero trust không?
- Có service identity, certificate rotation và trust distribution đủ tốt không?
- Có service mesh cung cấp mTLS được quản lý đúng không?

Không áp một câu trả lời chung “HTTP nội bộ luôn an toàn” hoặc “TLS nội bộ là đủ cho mọi rủi ro”.

## 17. Proxy CONNECT và proxy giải mã TLS khác nhau

Khi client cần đi qua HTTP proxy để tới một HTTPS server, thường có hai kiểu hành vi khác biệt.

### Proxy tạo tunnel

```text
Client -- CONNECT tunnel qua proxy --> Origin TLS endpoint
          \_______________/
            Proxy chuyển byte
```

Trong mô hình tunnel thông thường, proxy chuyển tiếp TLS bytes; **TLS handshake và giải mã HTTP payload diễn ra giữa client và origin**, không phải ở proxy.

### Proxy TLS-interception

Một proxy được quản trị có thể kết thúc TLS từ client và tạo kết nối TLS riêng đến origin, nếu client tin chứng chỉ/CA của proxy:

```text
Client --TLS 1--> Inspection Proxy --TLS 2--> Origin
```

Khi đó proxy có thể đọc plaintext HTTP. Điều này có thể là chính sách hợp lệ ở môi trường được quản trị, nhưng nó **thay đổi ranh giới tin cậy và quyền riêng tư**.

### Kiểm tra thay vì đoán

- Server certificate mà client nhìn thấy do ai phát hành?
- Có root CA tổ chức được cài trên máy?
- Proxy đang tunnel hay terminate?
- Có yêu cầu mTLS/authorization để vào hệ thống không?
- Dữ liệu nào được log tại proxy?
- Client có dùng trust store phù hợp với chính sách không?

**Không phải mọi proxy đều đọc được HTTPS body**. Phải phân biệt tunnel và TLS interception.

## 18. mTLS: xác thực cả hai phía ở tầng TLS

HTTPS thông thường thường là:

```text
Client xác thực server bằng chứng chỉ.
Server xác thực user bằng token, cookie hoặc cơ chế application.
```

Với **mutual TLS (mTLS)**:

```text
Client xác thực server certificate.
Server yêu cầu và xác thực client certificate.
```

mTLS thường được dùng giữa:

- Service trong hệ thống nội bộ.
- Service mesh.
- Enterprise device với machine identity.
- API B2B có quản trị certificate.

### mTLS giúp gì?

- Xác thực danh tính **client workload/device** tại một hop TLS.
- Giảm phụ thuộc vào những connection không có xác thực peer.
- Có thể hỗ trợ chính sách authorization theo service identity.

### mTLS không tự giải quyết gì?

- Không thay thế authorization của user/business operation.
- Không ngăn một service đã bị xâm nhập dùng certificate hợp lệ của nó.
- Không tự chống XSS, SQL injection, CSRF.
- Không tự bảo đảm payload không bị một TLS endpoint hợp lệ sửa.
- Không tự bảo đảm key/certificate được quản lý, rotate và thu hồi đúng.

**mTLS là xác thực peer trong một ranh giới transport**, không phải bằng chứng mọi lời gọi từ peer đó đều được phép thực hiện mọi nghiệp vụ.

## 19. HTTPS khác authentication và authorization

Ba câu hỏi độc lập:

| Câu hỏi | Cơ chế điển hình |
| --- | --- |
| Kênh tới server có được bảo vệ/xác thực không? | HTTPS/TLS |
| Người dùng hoặc service gọi request là ai? | Session cookie, OAuth 2.0 token, OIDC, mTLS identity |
| Chủ thể đó được phép thao tác tài nguyên này không? | Authorization policy, ownership/tenant checks |

### Một ví dụ

```http
GET /users/42/private-record HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
```

Request đi qua HTTPS đúng cách, nhưng nếu API không kiểm tra quyền của token với user `42`, người dùng `A` có thể truy cập dữ liệu của user `B`.

**HTTPS không chặn Broken Object Level Authorization (BOLA/IDOR)** nếu ứng dụng chấp nhận một request không được phép.

### Không tin mỗi “đã kết nối HTTPS”

Một endpoint HTTPS công khai vẫn phải:

1. Xác thực khi tài nguyên yêu cầu.
2. Phân quyền theo tài nguyên/tenant.
3. Kiểm tra input/validation.
4. Giới hạn request/rate.
5. Không rò rỉ thông tin qua error body.
6. Ghi audit hợp lý khi xử lý nghiệp vụ nhạy cảm.

## 20. Header `Authorization` được mã hóa khi truyền, nhưng cần bảo vệ toàn vòng đời

Một request:

```http
GET /account HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted-token>
```

Qua HTTPS đúng cách, header được bảo vệ trên chặng TLS. Tuy nhiên token có thể lộ nếu:

- Log raw HTTP headers ở gateway hoặc app.
- Chép vào URL/query.
- Ghi vào crash dump.
- Lưu trong nơi client không an toàn.
- Bị JavaScript độc hại đọc nếu token được lưu ở nơi script truy cập.
- Truyền tới một host không đáng tin do redirect.
- Bị đánh cắp từ một endpoint đã bị xâm nhập.

### Một nguyên tắc triển khai

**Transport protection + secret handling + token scope + expiration + authorization** phải đi cùng nhau. TLS chỉ giải quyết nhóm rủi ro truyền thông trên hop đã được bảo vệ.

### Không gửi Bearer token qua HTTP

Nếu token được truyền cleartext, người nghe lén có vị trí thích hợp có thể chiếm quyền. API client nên **fail closed** đối với URL `http://` khi định gửi credentials và dữ liệu nhạy cảm.

## 21. Cookie: `Secure`, `HttpOnly` và `SameSite` giải quyết các rủi ro khác nhau

Một response có thể thiết lập session cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"signedIn":true}
```

| Thuộc tính | Mục đích chính | Không có nghĩa |
| --- | --- | --- |
| `Secure` | Browser chỉ gửi cookie qua secure transport theo quy tắc trình duyệt | Không bảo đảm mọi JavaScript trên trang vô hại |
| `HttpOnly` | Hạn chế JavaScript đọc cookie qua API như `document.cookie` | Không chặn script độc hại gửi request có cookie |
| `SameSite` | Điều chỉnh việc gửi cookie theo bối cảnh same-site/cross-site | Không thay thế toàn bộ CSRF defense |
| `Path`/`Domain` | Giới hạn phạm vi cookie | Không phải authorization theo user/resource |
| `Max-Age`/`Expires` | Điều khiển tuổi cookie | Không mã hóa cookie |

### HTTPS giúp cookie như thế nào?

Cookie trong `Cookie` header được bảo vệ **trên kết nối HTTPS**. Nhưng nếu một cookie không có `Secure`, browser có thể gửi nó trên các request HTTP phù hợp, làm lộ giá trị trên chặng cleartext.

### Cookie prefix hữu ích

Các prefix như `__Host-` hoặc `__Secure-` có quy tắc bổ sung trong browser hỗ trợ, giúp giảm cấu hình cookie sai. Ví dụ `__Host-` yêu cầu cookie được đặt qua secure origin, có `Secure`, `Path=/` và không có `Domain`.

**Đừng cho rằng prefix thay thế session management và CSRF protections.**

## 22. HSTS: trình duyệt ghi nhớ chính sách chỉ truy cập HTTPS

**HTTP Strict Transport Security (HSTS)** cho phép website, khi được truy cập qua HTTPS hợp lệ, thông báo browser **chỉ dùng HTTPS cho host theo phạm vi chính sách** trong thời hạn đã cho.

Ví dụ:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Type: text/html; charset=utf-8

<!doctype html>
<title>Trang an toàn</title>
```

Trong đó:

- `max-age=31536000`: khoảng thời gian tính bằng giây để áp chính sách.
- `includeSubDomains`: mở phạm vi cho các subdomain theo quy tắc HSTS.
- `preload`: token dùng trong hệ sinh thái HSTS preload; cần đáp ứng điều kiện chương trình preload và kiểm tra vận hành.

### HSTS giúp chống gì?

Khi browser đã ghi nhận HSTS hợp lệ, nó chủ động chuyển các yêu cầu HTTP tới host đó sang HTTPS, làm giảm rủi ro downgrade/SSL stripping ở các lần truy cập tương lai.

### Lỗ hổng của “lần đầu tiên”

Nếu một browser **chưa từng nhận HSTS** và người dùng bắt đầu với một URL HTTP, việc nhận redirect HTTP → HTTPS có thể bị attacker trên đường truyền can thiệp trước khi HTTPS bắt đầu.

**HSTS preload** có thể giảm rủi ro lần đầu với những domain đã được browser đưa vào danh sách preload, nhưng không có nghĩa mọi website bật header sẽ ngay lập tức được preload ở tất cả browser.

### Không bật `includeSubDomains` tùy tiện

Nếu một subdomain cũ **chưa hỗ trợ HTTPS**, chính sách bao trùm có thể khiến client không truy cập được nó. HSTS phải được triển khai có kế hoạch, kiểm tra toàn bộ subdomain và quy trình khôi phục.

## 23. HTTPS redirect: HTTP → HTTPS và rủi ro downgrade

Một server có thể trả redirect:

```http
HTTP/1.1 301 Moved Permanently
Location: https://api.example.test/lessons/42
```

Mục đích là hướng request từ HTTP sang HTTPS. Nhưng **response redirect đầu tiên vẫn có thể đi qua HTTP cleartext** nếu người dùng thực sự bắt đầu bằng HTTP và không có HSTS/preload.

### Không gửi secrets trên hop HTTP đầu tiên

Nếu client gửi:

```http
POST /login HTTP/1.1
Host: api.example.test
Authorization: Bearer SECRET

...
```

qua HTTP rồi chờ server redirect, **secret đã đi qua hop không bảo vệ**. Redirect sau đó không thể đảo ngược việc dữ liệu đã bị quan sát.

### Client nên chọn HTTPS ngay từ đầu

- Dùng URL `https://` trong code/config.
- Fail closed khi resource nhạy cảm có scheme khác `https`.
- Không gửi credentials/body nhạy cảm với ý định “server sẽ tự redirect”.
- Kiểm tra chính sách follow redirect, đặc biệt **HTTPS → HTTP**.
- Không tự chuyển token sang hostname khác chỉ vì server trả `Location`.

### `307` và `308` giữ method/body

Một `307 Temporary Redirect` hoặc `308 Permanent Redirect` yêu cầu client khi follow redirect giữ method và body. Nếu request là `POST` có body nhạy cảm, cần xét **đích redirect có cùng trust boundary** hay không và body có replayable không.

## 24. Mixed content: trang HTTPS nhúng tài nguyên HTTP

Ví dụ trang được tải qua:

```text
https://app.example.test/dashboard
```

nhưng HTML nhúng:

```html
<script src="http://cdn.example.test/widget.js"></script>
```

Script được tải qua HTTP cleartext có thể bị sửa trên đường truyền nếu browser cho phép. Đó là một dạng **mixed content**.

Trình duyệt hiện đại có những chính sách chặn/nâng cấp mixed content tùy loại tài nguyên và ngữ cảnh, nhưng **không nên dựa vào hành vi fallback** để thiết kế an toàn.

### Rủi ro theo loại tài nguyên

| Tài nguyên | Rủi ro |
| --- | --- |
| JavaScript từ HTTP | Nếu tải và thực thi, có thể chạy code bị sửa trong origin bảo mật |
| CSS từ HTTP | Có thể bị sửa giao diện/nội dung và một số hành vi liên quan |
| Ảnh/media từ HTTP | Có thể bị thay thế, rò rỉ ngữ cảnh và gây lỗi hiển thị |
| API XHR/fetch từ HTTPS page tới HTTP | Bị hạn chế bởi mixed content/security policy; không nên thiết kế như vậy |
| WebSocket `ws://` từ secure context | Không nên dùng nơi cần secure transport; dùng `wss://` theo policy |

### Giảm mixed content

- Dùng URL `https://` cho scripts, styles, images và API.
- Áp Content Security Policy (CSP) phù hợp.
- Kiểm tra các thư viện/CDN và URL được render động.
- Kiểm thử bằng browser developer tools và console security warnings.
- Không tắt browser security controls để “hết lỗi”.

## 25. CSP có thể hỗ trợ, nhưng không thay thế TLS

**Content Security Policy (CSP)** là cơ chế chính sách browser giúp kiểm soát những nguồn script, style, image và các loại nội dung khác được tải hoặc thực thi.

Ví dụ minh họa:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

CSP có thể giảm một số đường khai thác nội dung/chèn script nếu được thiết kế đúng. Nhưng:

- CSP **không mã hóa** kết nối.
- CSP **không xác thực TLS peer**.
- CSP **không tự loại bỏ XSS** nếu chính sách/các sink vẫn nguy hiểm.
- Một cấu hình quá rộng như `script-src * 'unsafe-inline'` có thể giảm lợi ích.
- Một ứng dụng có nhiều script động cần nonce/hash và chính sách được thử nghiệm phù hợp.

### Phân biệt chức năng

```text
TLS:         bảo vệ chặng truyền thông
CSP:         hạn chế nguồn nội dung và một số hình thức thực thi trên browser
Authorization: kiểm soát chủ thể được phép thao tác tài nguyên
Input validation/encoding: giảm các lỗi injection/XSS
```

Một hệ thống tốt dùng **defense in depth**, không kỳ vọng một header giải quyết mọi rủi ro.

## 26. HTTPS không chống XSS, CSRF hoặc SQL injection

### XSS

Một trang HTTPS có thể render dữ liệu người dùng không escape an toàn:

```html
<div id="comment">
  <!-- Dữ liệu người dùng được chèn không an toàn tại đây -->
</div>
```

Nếu ứng dụng có XSS, script chạy trong origin có thể thao tác DOM, gửi request với cookie theo chính sách browser hoặc đọc dữ liệu mà script được phép truy cập. HTTPS **không làm code độc hại biến mất**.

### CSRF

Nếu browser tự đính session cookie vào request thay đổi trạng thái, một site khác có thể cố kích hoạt request trong một số điều kiện. Biện pháp cần cân nhắc:

- CSRF token hoặc cơ chế ràng buộc request.
- `SameSite` cookie phù hợp.
- Kiểm tra `Origin`/`Referer` nơi thích hợp.
- Chỉ dùng safe methods cho hành động không có side effect.
- Kiểm tra authorization và user intent.

HTTPS bảo vệ kênh nhưng **không tự chứng minh người dùng thực sự muốn gửi một POST**.

### SQL injection

Input được mã hóa qua TLS vẫn có thể là input độc hại. Server phải dùng parameterized queries, validation và quyền database phù hợp.

### Phân biệt thông điệp

**“Data arrived securely” không đồng nghĩa “data is safe or authorized.”**

## 27. CORS và Same-Origin Policy không phải TLS

Browser có **same-origin policy** và **CORS** để kiểm soát tương tác giữa các origin trong ngữ cảnh browser.

Một origin được xác định bởi **scheme + host + port**. Ví dụ:

```text
https://app.example.test
https://api.example.test
http://app.example.test
```

là các origin khác nhau theo các thành phần tương ứng.

### CORS không thay thế authorization

Giả sử API trả:

```http
Access-Control-Allow-Origin: https://app.example.test
```

Điều này giúp browser quyết định script từ origin nào được đọc response trong ngữ cảnh CORS. Nó **không có nghĩa** chỉ client từ origin đó mới có thể gửi HTTP request ở mọi ngữ cảnh.

Một script ngoài browser hoặc công cụ HTTP có thể gửi request trực tiếp; server vẫn cần authentication và authorization.

### HTTPS không tự cấu hình CORS

Một API HTTPS hoàn toàn có thể cấu hình CORS sai. Và một CORS policy đúng không tự làm request HTTP cleartext trở nên bảo mật.

## 28. HTTPS không chặn phishing hoặc endpoint bị xâm nhập

Một trang phishing có thể dùng:

```text
https://login-example-secure.attacker.test
```

và có chứng chỉ hợp lệ cho **chính domain đó**. HTTPS chỉ xác thực kết nối tới domain mà client chọn, không xác minh rằng domain đó thuộc thương hiệu người dùng nghĩ tới.

### Endpoint bị xâm nhập

Nếu server thật bị compromise, attacker có thể:

- Đọc dữ liệu sau khi TLS được giải mã.
- Đọc khóa/tokens có trên server.
- Sửa response do chính server phát ra.
- Lấy dữ liệu database.
- Ghi nội dung độc hại vào application.

TLS không bảo vệ dữ liệu khỏi **chính TLS endpoint** khi endpoint bị tấn công.

### Endpoint client bị xâm nhập

Malware trên thiết bị có thể đọc dữ liệu **trước khi mã hóa** hoặc **sau khi giải mã**, ví dụ từ browser memory, clipboard hoặc file. HTTPS chỉ bảo vệ dữ liệu **trong lúc truyền giữa các endpoints**.

## 29. HTTPS không thay thế mã hóa khi lưu trữ và kiểm soát log

Dữ liệu có thể đi qua HTTPS rồi được ghi:

```text
Client --HTTPS--> API
                 |
                 +--> Access log
                 +--> Application log
                 +--> Database
                 +--> Message queue
                 +--> Object storage
                 +--> Analytics
```

Nếu một logger ghi raw `Authorization`, session cookie hoặc request body nhạy cảm, HTTPS không ngăn dữ liệu rò rỉ từ log.

### Các ranh giới bảo vệ tiếp theo

- Mã hóa dữ liệu lưu trữ theo threat model.
- Quản lý key và secret.
- Role-based/attribute-based access controls.
- Redaction/masking log và telemetry.
- Retention và xóa dữ liệu.
- Backup security.
- Audit các tác vụ truy cập nhạy cảm.
- Bảo vệ messages trong queue và event bus.
- Kiểm soát quyền của hệ thống analytics/support.

**End-to-end data protection là bài toán kiến trúc**, không chỉ cấu hình `https://`.

## 30. Cache và CDN: response HTTPS vẫn có thể được lưu

Một HTTP response qua HTTPS vẫn có thể được browser hoặc cache được ủy quyền lưu theo các quy tắc HTTP caching và chính sách riêng.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"accountBalance":"..."}
```

Trong ví dụ, `no-store` là chỉ dẫn không lưu response theo ngữ nghĩa caching; `private` nói về phạm vi cache. Tùy nhu cầu thực tế, không phải response nào cũng cần cả hai directive.

### Một số điểm cần phân biệt

- **HTTPS không có nghĩa “không thể cache”.**
- `Cache-Control` điều khiển behavior cache, không phải TLS cipher.
- CDN TLS endpoint có thể nhìn plaintext response và có thể cache nếu chính sách cho phép.
- Response cá nhân hóa/có credentials cần cache policy phù hợp.
- `Vary` có thể ảnh hưởng cache key khi response thay đổi theo request headers.
- Có thể có dữ liệu trong browser cache/service worker/storage sau khi response kết thúc.

Không mặc định một connection HTTPS giải quyết **rò rỉ dữ liệu qua cache key, shared cache hoặc log**.

## 31. Nội dung HTTP bị sửa sau TLS termination: ai chịu trách nhiệm?

Một gateway hợp lệ có thể:

- Thêm `X-Request-ID`.
- Sửa `Host`/forwarded headers khi định tuyến.
- Nén/giải nén representation.
- Thêm security headers.
- Trả response từ cache.
- Dịch status hoặc error body theo chính sách.

### Tính toàn vẹn TLS có giới hạn phạm vi

TLS bảo đảm một kênh truyền **không bị sửa trái phép bởi tác nhân ngoài** mà không được phát hiện. Nó **không bảo đảm** proxy hợp lệ không biến đổi HTTP message sau khi giải mã.

Nếu ứng dụng cần chứng minh **payload từ người tạo đến người tiêu thụ cuối không bị thay đổi qua các trung gian**, có thể cần chữ ký ở tầng message/application, canonicalization và quản lý key, ngoài TLS.

### Tránh phát biểu tuyệt đối

Sai:

```text
HTTPS bảo đảm dữ liệu luôn được giữ nguyên từ browser đến database.
```

Đúng hơn:

```text
HTTPS bảo vệ dữ liệu trong từng chặng TLS đã xác thực,
còn những endpoint/trung gian có quyền giải mã và xử lý
là các trust boundaries riêng cần quản trị.
```

## 32. Header `Forwarded` và `X-Forwarded-Proto`: rủi ro tin nhầm client

Khi TLS kết thúc ở reverse proxy, application có thể nhận kết nối nội bộ HTTP và cần biết request bên ngoài vốn là HTTPS.

Proxy có thể thêm:

```http
Forwarded: for=192.0.2.10;proto=https;host=api.example.test
X-Forwarded-Proto: https
```

`Forwarded` là header được chuẩn hóa; `X-Forwarded-Proto` là quy ước triển khai phổ biến.

### Rủi ro

Nếu application **tin mọi header `X-Forwarded-Proto` do client bên ngoài gửi**, attacker có thể tự đặt:

```http
X-Forwarded-Proto: https
```

trong một HTTP request không được TLS bảo vệ, khiến app nghĩ request đã qua HTTPS.

Điều này có thể ảnh hưởng:

- Logic redirect từ HTTP sang HTTPS.
- Cách xây absolute URL.
- Cookie `Secure` hoặc scheme-sensitive behavior.
- Kiểm tra security policy.
- Audit/logging của request origin.

### Thiết kế đúng

1. Chỉ tin forwarded headers từ **proxy được chỉ định và xác thực**.
2. Ở entry point, xóa/ghi đè các header forwarded do client không tin cậy đặt.
3. Cấu hình framework biết chính xác số hop/proxy tin cậy.
4. Không suy trust chỉ từ chuỗi `X-Forwarded-Proto: https`.
5. Kiểm tra behavior khi request bypass proxy hoặc đi qua đường nội bộ khác.

**Trusted proxy configuration** là vấn đề bảo mật quan trọng sau TLS termination.

## 33. Host, authority và SNI có thể không giống nhau

Trong request HTTP/1.1 có `Host`; HTTP/2/3 có pseudo-header `:authority`. TLS có SNI trong các tình huống cần thiết.

Đây là những thông tin **liên quan nhưng không luôn được xử lý như một chuỗi duy nhất**:

- URL host: đích client muốn truy cập.
- DNS answer: địa chỉ mạng để kết nối.
- TLS SNI: tên được dùng trong quá trình TLS phục vụ routing/certificate selection.
- HTTP authority/Host: tên host của HTTP request.
- Reverse proxy upstream target: host/service nội bộ.

### Vì sao cần nhất quán?

Sự khác nhau không được kiểm soát có thể dẫn tới:

- Kết nối nhầm origin.
- Kiểm tra certificate không tương ứng với URI mong muốn.
- Host-header injection.
- Cache poisoning hoặc định tuyến sai.
- Redirect hoặc URL generation sai host.
- Gửi credential tới đích không phù hợp.

Client nên dựa trên URI đúng và chính sách xác thực server, không tự bỏ qua hostname verification vì kết nối đến “đúng IP”.

### API dùng IP literal thì sao?

Một URL HTTPS dùng IP có thể hợp lệ, nhưng chứng chỉ phải khớp **IP address** theo cơ chế xác minh tên phù hợp, thường qua IP SAN. Chứng chỉ chỉ có DNS name không mặc nhiên hợp lệ cho request tới địa chỉ IP literal.

## 34. HSTS, certificate pinning và CA quản trị: đừng chọn giải pháp cảm tính

Ba công cụ có tác dụng khác nhau:

| Cơ chế | Vai trò | Rủi ro khi dùng sai |
| --- | --- | --- |
| **HSTS** | Browser chỉ dùng HTTPS cho host trong thời hạn chính sách | Có thể khóa truy cập subdomain chưa sẵn sàng |
| **Certificate/public-key pinning** | Ràng buộc peer vào certificate/key kỳ vọng theo thiết kế | Rotation/incident có thể làm ứng dụng mất kết nối; cần chiến lược backup/recovery |
| **Private CA/trust store** | Quy định nguồn chứng chỉ được tin cậy trong môi trường quản trị | CA bị lạm dụng hoặc trust phân phối sai có thể tạo MITM |

### Pinning không phải mặc định bắt buộc cho mọi app

Pinning có thể có ích trong một threat model quản trị chặt, nhưng cũng gây:

- Rủi ro outage khi đổi chứng chỉ/khóa.
- Khó rotation nếu không có backup pins.
- Khó vận hành khi CDN thay chứng chỉ.
- Lỗi tương thích khi có TLS interception hợp lệ theo chính sách tổ chức.

Với web browser, cơ chế pinning qua HPKP header trong lịch sử đã bị loại bỏ trên các browser lớn; không triển khai HPKP như một giải pháp mặc định hiện đại.

Quan trọng hơn: **đừng tắt chuẩn CA/hostname validation vì muốn tự viết một pinning đơn giản**.

## 35. 0-RTT, session resumption và replay risk

TLS 1.3 và QUIC hỗ trợ các cơ chế giúp giảm độ trễ tạo kết nối. **0-RTT early data** cho phép client trong một số trường hợp gửi application data sớm khi resuming một session trước.

### Vấn đề replay

Một số dữ liệu early data có thể bị **replay** ở mức protocol/triển khai nếu không được phòng vệ phù hợp. Vì vậy 0-RTT không mang đầy đủ các bảo đảm chống replay như nhiều người mong đợi từ handshake đã hoàn tất.

### HTTP method nào cần thận trọng?

- `GET` và `HEAD` đúng semantics thường an toàn hơn khi lặp.
- `POST` tạo payment, order hoặc message **không mặc định an toàn** để gửi trong early data.
- Một `GET` được server triển khai sai có side effect vẫn cần sửa semantics ứng dụng.
- `PUT`/`DELETE` idempotent theo HTTP nhưng cần xét khả năng phát lại body và điều kiện nghiệp vụ.

### `425 Too Early`

HTTP có status `425 Too Early` để server báo không muốn xử lý request có nguy cơ bị replay ở early data. Client có thể gửi lại request **sau khi handshake thích hợp**, không dùng early data, theo những điều kiện của giao thức.

```http
HTTP/1.1 425 Too Early
```

**Không biến `425` thành vòng retry vô hạn** và không tự coi nó như `503`. Phân loại riêng, tôn trọng trạng thái handshake, method và attempt budget.

### Kết nối với chủ đề lũy đẳng

Một TLS channel được mã hóa **không ngăn mọi hình thức replay ở tầng ứng dụng**. Với giao dịch quan trọng cần `Idempotency-Key`, deduplication, transaction reference và replay-aware design.

## 36. HTTP/1.1, HTTP/2 và HTTP/3 đều có thể dùng ngữ nghĩa HTTPS

| Giao thức | Cách truyền tải thường gặp khi dùng HTTPS | Lưu ý |
| --- | --- | --- |
| HTTP/1.1 | TCP + TLS | Dòng request/response theo HTTP/1.1 bên trong TLS |
| HTTP/2 (`h2`) | Thường TCP + TLS, đàm phán qua ALPN | Multiplexed streams/frames, HTTP semantics vẫn giữ |
| HTTP/3 (`h3`) | QUIC với TLS 1.3 tích hợp | UDP transport/QUIC, không phải TCP |
| HTTP/2 cleartext (`h2c`) | Có tồn tại trong một số môi trường | **Không phải HTTPS** chỉ vì HTTP version là 2 |

### Những hiểu nhầm cần tránh

- “HTTP/2 luôn bảo mật”: không phải mọi trường hợp HTTP/2 đều qua TLS.
- “HTTP/3 bỏ TLS”: sai; HTTP/3 sử dụng QUIC được bảo vệ bằng TLS 1.3.
- “Đổi HTTP/1.1 sang HTTP/2 tự sửa authorization”: sai.
- “HTTP/3 ẩn toàn bộ IP/metadata”: sai.
- “Một kết nối HTTPS đúng thì `POST` retry chắc không tạo trùng”: sai.

HTTP version chủ yếu thay đổi **framing, multiplexing và transport behavior**, không thay đổi nguyên tắc server authentication và authorization của ứng dụng.

## 37. Java `HttpClient`: gọi HTTPS mà giữ certificate validation

Ví dụ Java 11+ sau:

- Chỉ chấp nhận `https://`.
- Sử dụng trust store/TLS validation mặc định của Java runtime.
- Không tắt hostname verification.
- Không tự theo redirect để tránh bất ngờ gửi credential sang host khác.
- Đặt connect/request timeout có giới hạn.
- Kiểm tra status và không tự log response body chứa dữ liệu nhạy cảm.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SafeHttpsClient {
    static HttpResponse<String> fetchLesson(
            URI uri, String bearerToken)
            throws IOException, InterruptedException {

        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException(
                "Only HTTPS endpoints are allowed");
        }
        if (uri.getHost() == null) {
            throw new IllegalArgumentException(
                "URL must have a valid host");
        }
        if (uri.getRawUserInfo() != null) {
            throw new IllegalArgumentException(
                "Do not put credentials in URI userinfo");
        }

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_2)
            .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + bearerToken)
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();

        if (status >= 300 && status < 400) {
            // Chính sách redirect phải xét Location, scheme,
            // host, token và authorization trước khi follow.
            throw new IOException(
                "Redirect requires explicit security review: " + status);
        }

        return response;
    }

    public static void main(String[] args) throws Exception {
        // api.example.test là hostname minh họa;
        // cần thay bằng endpoint HTTPS thật của môi trường test.
        URI endpoint = URI.create(
            "https://api.example.test/lessons/42");

        String token = System.getenv("DEMO_API_TOKEN");
        if (token == null || token.isBlank()) {
            System.out.println(
                "Set DEMO_API_TOKEN for an authorized test endpoint");
            return;
        }

        HttpResponse<String> result = fetchLesson(endpoint, token);
        System.out.println("HTTP status: " + result.statusCode());

        // Không in response body/token nhạy cảm vào log.
    }
}
```

### Những điểm quan trọng

1. `HttpClient` dùng cơ chế TLS validation của JVM trừ khi được cấu hình khác. **Không có đoạn code trust-all certificate**.
2. `HttpClient.Version.HTTP_2` là **preferred version**, không bảo đảm server sẽ chọn HTTP/2; có thể fallback theo negotiation.
3. URI phải có `https` ngay từ đầu; không gửi credential qua HTTP rồi đợi redirect.
4. `Redirect.NEVER` khiến ứng dụng kiểm soát việc chuyển host/scheme. Nếu chọn follow redirect tự động, phải hiểu hành vi truyền tiếp `Authorization` và giới hạn đích theo client/SDK.
5. Timeout bảo vệ tài nguyên/thời gian chờ; nó **không xác nhận server chưa xử lý** khi request có side effect.
6. Đoạn mã không triển khai full auth lifecycle, schema validation, retry budget, pinning hoặc mTLS; cần theo API contract.

### Không dùng code trên để chứng minh endpoint thật an toàn

Mẫu này **không chạy kiểm tra thực tế trong bài học** và chỉ dùng hostname dành cho ví dụ. Việc xác nhận TLS/certificate còn phụ thuộc runtime, trust store và server cấu hình.

## 38. Java: cấu hình trust đúng cho private CA

Một môi trường nội bộ có thể dùng private CA. Khi Java không tin CA đó, lỗi certificate path có thể là **đúng theo security policy**, không phải bug phải bỏ qua.

### Hướng giải quyết an toàn

1. Xác nhận certificate/CA nguồn gốc từ bộ phận quản trị.
2. Xác định trust store JVM/container được phép cập nhật.
3. Import đúng trust anchor theo quy trình quản lý.
4. Không import tùy tiện một root certificate nhận qua email/link lạ.
5. Kiểm tra SAN, EKU, thời gian hiệu lực và chuỗi trust sau cập nhật.
6. Lập kế hoạch rotation/revocation và phạm vi sử dụng trust store.

### Ví dụ cấu hình JVM theo trust store được quản trị

```bash
java \
  -Djavax.net.ssl.trustStore=/secure/config/client-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar app.jar
```

Lệnh chỉ **minh họa khái niệm**. Password/trust store management cần cơ chế secret management phù hợp; không hardcode secret vào script, command line history hay repository.

### Vì sao không dùng `TrustManager` chấp nhận mọi chứng chỉ?

Làm vậy có thể giúp test “chạy qua” nhưng đánh mất server authentication, tạo thói quen khó gỡ khỏi production và che lỗi cấu hình.

**Khắc phục certificate path đúng cách là một phần của bảo mật, không phải phiền toái nên vô hiệu hóa.**

## 39. Thực hành `curl`: kiểm tra HTTPS

Các lệnh dùng `https://api.example.test` **làm placeholder**. Hãy thay bằng endpoint thử nghiệm được phép truy cập và có chứng chỉ hợp lệ. Không khẳng định hostname minh họa sẽ kết nối thành công.

### 39.1. Quan sát handshake và certificate verification

```bash
curl -v \
  --connect-timeout 3 \
  --max-time 8 \
  https://api.example.test/lessons/42
```

Với `-v`, curl thường hiển thị thông tin kết nối, version/ALPN/certificate và status tùy backend TLS/phiên bản. Nó không phải packet capture toàn bộ handshake.

### 39.2. Chỉ cho phép HTTPS cho URL và redirect

```bash
curl -v \
  --proto '=https' \
  --proto-redir '=https' \
  --location \
  --max-redirs 3 \
  https://api.example.test/lessons/42
```

- `--proto '=https'` chỉ cho phép scheme HTTPS trong tập protocol của request theo lựa chọn này.
- `--proto-redir '=https'` giới hạn protocol khi theo redirect.
- `--max-redirs 3` hạn chế số redirect.
- Nếu có token, vẫn cần kiểm tra **redirect tới host lạ** và chính sách chuyển tiếp credentials; chỉ giới hạn scheme chưa đủ.

### 39.3. Dùng private CA đã được xác minh

```bash
curl -v \
  --cacert /secure/config/approved-ca.pem \
  https://internal-api.example.test/health
```

Chỉ dùng CA file **được xác minh và quản trị**; không tải CA không rõ nguồn để “sửa lỗi SSL”.

### 39.4. Không dùng `-k` / `--insecure` như một cách sửa lỗi

```bash
# KHÔNG khuyến nghị:
# curl --insecure https://api.example.test
```

Tùy chọn bỏ kiểm tra certificate có thể làm kết nối dễ bị MITM. Trong bài học này, yêu cầu là **khắc phục lỗi trust/hostname**, không bypass.

### 39.5. Kiểm tra HSTS response

```bash
curl -I \
  https://app.example.test/
```

Quan sát có `Strict-Transport-Security` không và giá trị policy có đúng kế hoạch không. `curl -I` xem **headers**; nó không chứng minh browser đã lưu policy hoặc domain đã ở preload list.

### 39.6. Kiểm tra redirect từ HTTP

```bash
curl -I \
  http://app.example.test/
```

Trong môi trường test, có thể quan sát `301`/`308` và `Location: https://...`. **Không gửi token hoặc password qua lệnh HTTP này.** Một redirect đúng cũng không thay thế HSTS cho rủi ro lần đầu.

## 40. `openssl s_client`: đọc thông tin TLS ở mức thấp hơn

Một lệnh minh họa:

```bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_return_error
```

Lệnh có thể giúp xem:

- Certificate chain được server gửi.
- Tên server dùng khi gửi SNI.
- Negotiated protocol/cipher theo output.
- Các lỗi xác minh chứng chỉ nếu có.

### Giới hạn của `s_client`

- Lệnh không thay thế toàn bộ kiểm tra hostname/SAN của một HTTP client nếu chưa bật/cấu hình cơ chế verification tương ứng.
- Một phiên bản OpenSSL có options và defaults khác phiên bản khác.
- Output của tool **không tự chứng minh** ứng dụng Java/browser sẽ dùng cùng trust store hay kết nối đúng cùng proxy.
- Mở TLS handshake thành công không khẳng định HTTP authorization hoặc endpoint business logic an toàn.

Nếu cần kiểm tra hostname rõ bằng OpenSSL phù hợp, có thể dùng tùy chọn `-verify_hostname api.example.test` ở phiên bản hỗ trợ và xem kết quả verification.

Không nên kết luận certificate hợp lệ chỉ vì thấy dòng kiểu “CONNECTED”; phải kiểm tra **verification result** và chính sách client thật.

## 41. Bảo mật HTTPS qua load balancer: ví dụ triển khai

Một hệ thống giả định:

```text
Internet
   |
   | HTTPS
   v
Edge Load Balancer
   |
   | TLS nội bộ
   v
API Gateway
   |
   | mTLS
   v
Orders Service
   |
   | Kết nối DB được bảo vệ theo chính sách
   v
Database
```

### Security checklist theo hop

| Hop | Kiểm tra quan trọng |
| --- | --- |
| Client → Edge | DNS/host/certificate đúng, TLS policy, HSTS cho browser |
| Edge → Gateway | TLS và xác thực peer phù hợp, không gửi HTTP cleartext ngoài trust boundary |
| Gateway → Orders | mTLS/service identity, authorization, deadline, idempotency |
| Orders → DB | Connection encryption/trust, database auth, least privilege |
| Mọi TLS endpoint | Secrets, access logs, caching, memory, audit và retention |

### Một mô tả tưởng đúng nhưng thiếu

```text
"Mọi request dùng HTTPS nên hệ thống end-to-end secure."
```

Mô tả tốt hơn:

```text
"Client-to-edge, edge-to-gateway và gateway-to-service
được bảo vệ bởi các TLS connections độc lập;
mỗi endpoint được xác thực theo chính sách,
có access control, secret handling và logging controls riêng."
```

### Vì sao cần xác minh chứng chỉ phía upstream?

Một gateway dùng HTTPS khi gọi origin nhưng **không kiểm tra hostname/CA của origin** có thể kết nối nhầm một server giả. TLS chỉ có ích khi **peer đúng được xác thực**.

## 42. Mối liên hệ với timeout, retry, redirect và content negotiation

Bảo mật TLS không nằm riêng khỏi các chủ đề HTTP khác.

### Timeout và retry

Nếu một HTTPS request `POST` bị read timeout:

- TLS có thể đã chuyển body an toàn tới server.
- Server có thể đã xử lý và commit.
- Client không nhận được final response.
- Retry cần phân tích idempotency/business reference.

**TLS không xác nhận business transaction hoàn tất**; đó là trách nhiệm HTTP/API application contract.

### Redirect

Một endpoint HTTPS có thể trả `307`/`308` hoặc `301`/`302`/`303`. Client cần xem `Location`, method/body, trust boundary và credential propagation. Không tự biến HTTPS → HTTP thành luồng gửi bí mật cleartext.

### Content negotiation

Các header `Accept`, `Accept-Language`, `Accept-Encoding`, `Content-Type` vẫn có ngữ nghĩa bình thường, chỉ được truyền trong TLS. Một response `406` hoặc `415` không phải lỗi TLS.

### Cache

Response HTTPS vẫn chịu HTTP caching theo `Cache-Control`, `ETag`, `Vary` và các quy tắc tương ứng. TLS không tự làm `Cache-Control: private` hay `no-store`.

### HTTP status

Một response `401 Unauthorized` có thể được gửi qua TLS hợp lệ; điều đó chỉ cho thấy **authorization/authentication ở tầng ứng dụng chưa đạt**. Không suy HTTPS đã thất bại.

## 43. TLS certificate lỗi: phân loại trước khi retry

Một số lỗi liên quan certificate không biến mất chỉ nhờ đợi 200 ms:

| Lỗi | Có nên retry ngay nhiều lần? | Cách xử lý |
| --- | --- | --- |
| Hostname mismatch | Không | Sửa host/certificate |
| Untrusted CA | Không | Kiểm tra trust store/private CA |
| Certificate expired | Không | Gia hạn chứng chỉ |
| Missing intermediate | Không như một transient network error thông thường | Sửa chain |
| Unsupported TLS protocol/cipher | Không retry vô hạn | Cập nhật client/server policy |
| Clock sai | Không | Sửa đồng hồ |
| Network connect timeout | Có thể, có giới hạn | Phân loại lỗi mạng, deadline |
| Connection reset sau request | Có thể nhưng xét business idempotency | Không tự retry POST |
| TLS alert từ policy | Thường phải điều tra policy | Không tắt security checks để “hết lỗi” |

### Sai lầm nguy hiểm

```text
Catch SSLHandshakeException
    -> disable certificate verification
    -> retry immediately
```

Đây là **hạ cấp an toàn để che lỗi**, không phải retry resilience.

### Cách tiếp cận đúng

- Bảo vệ thông tin nhạy cảm bằng việc **fail closed** khi peer không xác thực được.
- Ghi mã lỗi và endpoint đã chuẩn hóa.
- Không log token/password.
- Khắc phục đúng cấu hình certificate/trust/hostname.
- Chỉ retry lỗi network thật sự có khả năng hồi phục, có budget/deadline.

## 44. Threat model mẫu: ứng dụng học tập gọi API

Giả sử người học dùng web app để xem bài, nộp bài và cập nhật thông tin cá nhân.

### Tài sản cần bảo vệ

- Session cookie và access token.
- Dữ liệu hồ sơ học viên.
- Nội dung bài nộp.
- Kết quả học tập, điểm số.
- Quyền chỉnh sửa bài nộp.
- Logs chứa định danh/ngữ cảnh người dùng.

### Đối thủ/vị trí rủi ro

- Người nghe lén mạng Wi-Fi.
- Proxy/CDN/gateway được triển khai sai.
- Client bị malware/XSS.
- User khác cố truy cập tài nguyên không thuộc quyền.
- Backend có bug injection hoặc authorization.
- Người có quyền đọc log quá rộng.
- Kẻ gửi link phishing.

### Các biện pháp tương ứng

| Threat | HTTPS giúp gì? | Còn cần gì? |
| --- | --- | --- |
| Nghe lén Wi-Fi | Mã hóa HTTP payload trong TLS | Cấu hình certificate validation |
| Sửa response khi truyền | TLS integrity chống can thiệp trái phép trên hop | CSP, endpoint integrity, secure deployment |
| Session cookie bị lộ qua HTTP | HTTPS và cookie Secure | HttpOnly/SameSite, session policy |
| User A đọc bài nộp của B | Không trực tiếp | Authentication + object-level authorization |
| XSS trên trang hồ sơ | Không trực tiếp | Output encoding, CSP và review code |
| SQL injection trong API | Không trực tiếp | Parameterized queries/input validation |
| CDN lưu nhầm dữ liệu cá nhân | TLS không ngăn | Cache-Control, cache-key isolation |
| Log chứa access token | TLS không ngăn | Redaction và access controls |
| Phishing trên tên miền giả | TLS không chứng minh thương hiệu | Domain verification/user protections |
| Payment/submit bị lặp sau timeout | TLS không chống lặp | Idempotency key, operation status |

**Threat model đúng bắt đầu bằng tài sản và ranh giới tin cậy**, sau đó chọn biện pháp phù hợp, không bắt đầu bằng việc bật một header rồi kết luận hệ thống an toàn.

## 45. Ma trận kiểm thử 40 tình huống

| Ca | Tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| T1 | `https://api.example.test` với chứng chỉ đúng | Kết nối xác thực server thành công |
| T2 | Chứng chỉ hết hạn | Client từ chối |
| T3 | Chứng chỉ SAN không khớp host | Client từ chối |
| T4 | CA không được tin cậy | Client từ chối |
| T5 | Chuỗi thiếu intermediate | Client báo vấn đề trust path khi không thể xây chain |
| T6 | Client dùng `http://` nhưng có bearer token | Chặn gửi token |
| T7 | HTTP → HTTPS redirect | Không gửi secret trên hop HTTP đầu |
| T8 | HTTPS → HTTP redirect | Không tự forward credential/body nhạy cảm |
| T9 | `307` redirect tới host mới | Xem lại method/body/credential policy |
| T10 | HTTP status `401` trên TLS hợp lệ | Phân biệt application auth với TLS |
| T11 | `POST` HTTPS bị read timeout | Không tự suy server chưa commit |
| T12 | API có Idempotency-Key | Key/payload ổn định và dedup đúng |
| T13 | TLS termination tại CDN | Đã nhận diện CDN có quyền giải mã |
| T14 | CDN → origin dùng HTTP | Threat model phản ánh chặng không TLS |
| T15 | CDN → origin dùng TLS | Xác minh origin certificate/host |
| T16 | Gateway → service dùng mTLS | Server và client workload được xác thực |
| T17 | Proxy CONNECT tunnel | Không kết luận proxy đọc body nếu chỉ tunnel |
| T18 | Proxy TLS-interception | Client trust chain cho phép; kiểm soát policy/log |
| T19 | Spoof `X-Forwarded-Proto` từ Internet | Edge strip/overwrite, app không tin header giả |
| T20 | Cookie thiếu `Secure` | Test rủi ro gửi qua HTTP phù hợp |
| T21 | Cookie có `HttpOnly` | JS không đọc cookie qua document.cookie |
| T22 | Cookie có `SameSite` | Kiểm tra hành vi cross-site, không suy chống CSRF hoàn toàn |
| T23 | HSTS được gửi qua HTTPS | Browser áp policy đúng sau khi nhận |
| T24 | Domain có `includeSubDomains` | Mọi subdomain liên quan đã sẵn sàng HTTPS |
| T25 | Browser chưa có HSTS lần đầu | Có đánh giá first-use downgrade không? |
| T26 | Trang HTTPS dùng script HTTP | Browser chặn/nâng cấp theo policy; không phụ thuộc insecure script |
| T27 | CSP cấu hình quá rộng | Kiểm tra policy còn giá trị chống script injection |
| T28 | Token trong query string | Không log/lưu/hiển thị bí mật ngoài kiểm soát |
| T29 | DNS cleartext | Không tuyên bố HTTPS đã mã hóa DNS |
| T30 | SNI không có ECH | Đánh giá metadata host có thể lộ |
| T31 | ECH enabled trong môi trường hỗ trợ | Không suy toàn bộ IP/timing đều ẩn |
| T32 | Response cá nhân hóa | Cache policy không làm lộ cross-user |
| T33 | API BOLA/IDOR qua HTTPS | Unauthorized user vẫn bị chặn |
| T34 | CSRF qua HTTPS | CSRF defense hoạt động |
| T35 | XSS trên trang HTTPS | Output handling và CSP đúng |
| T36 | HTTP/2 h2c | Không nhầm HTTP/2 cleartext với HTTPS |
| T37 | HTTP/3 trên QUIC | Có TLS 1.3 bảo vệ kênh |
| T38 | 0-RTT gửi thao tác không an toàn | Không tự phát early data gây replay nguy hiểm |
| T39 | `425 Too Early` | Retry theo quy tắc handshake, không lặp vô hạn |
| T40 | TLS handshake lỗi vì certificate | Không tự tắt verification để retry |

### Test tích hợp nên đo cả ranh giới sau khi giải mã

- Proxy access log có vô tình ghi `Authorization` không?
- Backend trust store có khác gateway/browser không?
- Header forwarded có thể bị client giả mạo không?
- Response caching có bị trộn giữa hai tài khoản không?
- Token có bị chuyển tiếp qua redirect sang host khác không?
- Có phân biệt TLS errors với HTTP `401`/`403` không?
- Có kết nối nội bộ nào vẫn cleartext trái policy không?
- Certificate rotation có làm downtime không?
- Client có còn tiếp tục sau khi certificate validation thất bại không?
- API có phát sinh duplicate effects khi HTTPS request timeout không?

Chỉ kiểm thử trên môi trường **được phép** và bằng credential/dữ liệu test; không cố MITM hệ thống của người khác.

## 46. Checklist vận hành HTTPS

### Client

- [ ] URL nhạy cảm luôn bắt đầu bằng `https://`.
- [ ] Không tắt CA/hostname validation.
- [ ] Trust store và TLS runtime được duy trì.
- [ ] Không gửi bearer token/password qua HTTP.
- [ ] Redirect được giới hạn scheme/host và xử lý credential cẩn trọng.
- [ ] TLS errors được phân loại riêng khỏi HTTP status.
- [ ] Có timeout/deadline và chính sách retry an toàn.
- [ ] Không log token, cookie hoặc body nhạy cảm.
- [ ] Đã cân nhắc TLS interception/managed proxy trong môi trường tổ chức.

### Edge/Gateway

- [ ] Certificate chain/SAN/expiry đúng.
- [ ] Chính sách TLS version và cipher phù hợp.
- [ ] HSTS được bật có kế hoạch khi phù hợp với browser.
- [ ] HTTP → HTTPS redirect nhưng không dựa redirect để bảo vệ secret đã gửi.
- [ ] TLS tới origin được xác thực nếu threat model yêu cầu.
- [ ] Forwarded headers từ client không tin cậy được strip/overwrite.
- [ ] Authentication/authorization/rate limiting được thực hiện đúng.
- [ ] Cache key và log không làm rò rỉ dữ liệu nhạy cảm.
- [ ] Certificate rotation và incident recovery được kiểm thử.

### Service/Application

- [ ] Mỗi endpoint kiểm tra quyền truy cập riêng.
- [ ] Input được validate, output được encode phù hợp.
- [ ] Cookie dùng Secure/HttpOnly/SameSite theo nhu cầu.
- [ ] CSRF/XSS/injection có kiểm soát ở tầng ứng dụng.
- [ ] Dữ liệu lưu trữ và secrets được bảo vệ theo chính sách.
- [ ] Mỗi chặng nội bộ có TLS/mTLS nếu cần.
- [ ] Không tin proxy headers trừ nguồn đáng tin cậy.
- [ ] Có idempotency/reconciliation cho thao tác ghi quan trọng.
- [ ] Audit/retention/backup phù hợp dữ liệu nhạy cảm.

## 47. Các hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “HTTPS mã hóa mọi thông tin mạng.” | IP, timing, kích thước, DNS/SNI tùy môi trường có thể lộ |
| “HTTPS không mã hóa URL path/query.” | Path/query thuộc HTTP message được TLS bảo vệ trên hop HTTPS |
| “Đã HTTPS thì query token an toàn.” | URL vẫn có thể lộ qua logs, history, Referer/analytics |
| “Ổ khóa xanh chứng minh website uy tín.” | Chỉ phản ánh kết nối/identity theo domain, không xác minh thương hiệu |
| “Có certificate là chắc server thật.” | Phải validate CA chain, hostname, thời gian và policy |
| “Tin mọi certificate vẫn là HTTPS an toàn.” | Mất server authentication, có nguy cơ MITM |
| “TLS 1.3 tự ngăn XSS/SQL injection.” | TLS bảo vệ transport, không sửa code ứng dụng |
| “HTTPS tự phân quyền user.” | Vẫn cần authentication/authorization |
| “HTTPS tự chống CSRF.” | Vẫn cần CSRF defenses và cookie policy |
| “Cookie trên HTTPS không cần Secure.” | Secure giúp ngăn gửi cookie qua HTTP |
| “HttpOnly ngăn mọi XSS.” | Chỉ hạn chế JS đọc cookie; XSS vẫn có thể gây hại |
| “SameSite thay thế mọi CSRF token.” | Phụ thuộc threat model và browser behavior |
| “HTTP → HTTPS redirect đủ an toàn cho login.” | Hop HTTP đầu vẫn có thể bị can thiệp |
| “HSTS hoạt động trước lần truy cập đầu ở mọi domain.” | Cần đã học HSTS hoặc preload |
| “includeSubDomains luôn không có rủi ro.” | Có thể làm hỏng subdomain chưa hỗ trợ HTTPS |
| “CDN nhận HTTPS nên origin chắc nhận HTTPS.” | Chặng CDN → origin là kết nối khác |
| “TLS từng hop nghĩa E2EE.” | Trung gian terminate TLS vẫn đọc plaintext |
| “Proxy luôn đọc được HTTPS payload.” | CONNECT tunnel khác TLS-interception |
| “mTLS thay thế quyền của user.” | Xác thực workload không đủ authorization nghiệp vụ |
| “TLS kết thúc rồi body vẫn được mã hóa trong application.” | Tại endpoint TLS, HTTP payload được giải mã |
| “HSTS mã hóa DNS.” | DNS là cơ chế riêng |
| “DoH làm IP đích biến mất.” | IP/traffic metadata vẫn có thể bị quan sát |
| “ECH luôn được dùng trong HTTPS.” | Tùy hỗ trợ/triển khai; không phổ quát |
| “HTTP/2 luôn dùng TLS.” | `h2c` cleartext có tồn tại |
| “HTTP/3 không cần TLS.” | QUIC tích hợp TLS 1.3 |
| “TLS 0-RTT không có replay risk.” | Early data có yêu cầu chống replay bổ sung |
| “425 nghĩa server tạm quá tải.” | `425 Too Early` liên quan nguy cơ replay early data |
| “HTTPS timeout chứng minh server chưa commit.” | Timeout chỉ là quan sát; outcome có thể chưa rõ |
| “Cache không hoạt động với HTTPS.” | Cache hợp lệ vẫn có thể lưu theo policy |
| “CSP thay thế TLS.” | CSP và TLS giải quyết rủi ro khác nhau |
| “CORS là authorization server-side.” | CORS kiểm soát browser access, không phải quyền dữ liệu |
| “X-Forwarded-Proto: https là bằng chứng TLS.” | Header có thể bị client giả nếu proxy không quản lý |
| “SSL error nên bỏ verify rồi retry.” | Phải sửa certificate/trust/host đúng cách |
| “Chứng chỉ hợp lệ nghĩa máy chủ không bị compromise.” | Endpoint vẫn có thể bị tấn công hoặc làm lộ dữ liệu |

## 48. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** HTTPS thêm những bảo đảm chính nào vào một kết nối HTTP?

**Câu 2.** Server có certificate được ký bởi một CA tin cậy nhưng hostname không khớp URL. Client nên làm gì?

**Câu 3.** Vì sao “HTTPS đang mã hóa” chưa đủ nếu application tắt hostname verification?

**Câu 4.** Với `https://api.example.test/search?q=secret`, path/query có được mã hóa trên chặng TLS không? Vì sao vẫn không nên đặt secret trong query?

**Câu 5.** Nêu bốn loại metadata có thể bị quan sát dù HTTP payload đã được bảo vệ.

**Câu 6.** HTTPS có tự mã hóa DNS queries không?

**Câu 7.** ECH được thiết kế giúp bảo vệ thông tin nào? Nó có ẩn IP và timing hoàn toàn không?

**Câu 8.** CDN terminate TLS rồi gửi HTTP cleartext tới origin. Chặng nào có và chưa có TLS?

**Câu 9.** Vì sao TLS từ browser đến CDN và TLS từ CDN đến origin không phải E2EE?

**Câu 10.** Phân biệt proxy CONNECT tunnel với proxy TLS-interception.

**Câu 11.** mTLS thường bổ sung xác thực gì so với HTTPS thông thường?

**Câu 12.** HTTPS có ngăn user A truy cập bản ghi riêng của user B nếu server thiếu authorization không?

**Câu 13.** `Secure`, `HttpOnly` và `SameSite` giải quyết ba nhóm rủi ro nào?

**Câu 14.** HSTS giúp gì và vì sao cần cân nhắc “first visit” và `includeSubDomains`?

**Câu 15.** Một HTTP → HTTPS redirect có xóa rủi ro nếu password đã đi qua hop HTTP không?

**Câu 16.** Mixed content nguy hiểm như thế nào khi một trang HTTPS nhúng script HTTP?

**Câu 17.** CSP có thay thế TLS hoặc output encoding chống XSS không?

**Câu 18.** Vì sao một trang phishing vẫn có thể có chứng chỉ HTTPS hợp lệ?

**Câu 19.** Server bị compromise có thể đọc request body HTTPS ở đâu?

**Câu 20.** Có thể cache response qua HTTPS không? Cần xem header nào?

**Câu 21.** Vì sao application không nên tin `X-Forwarded-Proto: https` từ mọi request client?

**Câu 22.** HTTP/2 cleartext và HTTP/3 trên QUIC khác nhau về việc TLS bảo vệ thế nào?

**Câu 23.** TLS 1.3 0-RTT có rủi ro gì? `425 Too Early` liên quan ra sao?

**Câu 24.** Một `POST` đi qua HTTPS bị read timeout. Có được suy server chưa thực hiện transaction không?

**Câu 25.** Khi Java báo lỗi certificate path, cách xử lý tốt hơn “trust all” là gì?

**Câu 26.** `curl --insecure` làm thay đổi điều gì trong mô hình xác thực?

**Câu 27.** Một gateway kết nối upstream bằng HTTPS nhưng không kiểm tra origin certificate. Rủi ro còn lại là gì?

**Câu 28.** Kể ít nhất năm vấn đề bảo mật ứng dụng mà HTTPS **không tự giải quyết**.

### Gợi ý trả lời

1. Tính bí mật, toàn vẹn và xác thực peer (thường là server) trên kết nối TLS khi validation đúng.
2. Từ chối kết nối, kiểm tra URI/SAN/routing và sửa cấu hình.
3. Attacker có thể giả mạo TLS endpoint; mã hóa không đủ nếu không biết đúng peer.
4. Có, trong HTTP message trên TLS; query còn có thể lộ qua logs, history, Referer/analytics.
5. Ví dụ IP, port, timing, kích thước traffic, DNS cleartext, SNI khi không có ECH.
6. Không; DNS transport có cơ chế riêng như DoH/DoT.
7. Bảo vệ một phần ClientHello, đặc biệt tên server bên trong; IP/timing vẫn có thể quan sát.
8. Browser → CDN có TLS, CDN → origin cleartext HTTP không có bảo vệ TLS của hop đó.
9. CDN là TLS endpoint giữa hai session và có thể giải mã HTTP payload.
10. Tunnel thường chuyển TLS bytes tới origin; interception kết thúc TLS ở proxy rồi tạo kết nối mới.
11. Server xác thực client certificate/workload identity ở TLS, ngoài client xác thực server.
12. Không; server phải kiểm tra authentication và authorization theo tài nguyên.
13. Secure hạn chế gửi qua insecure transport; HttpOnly hạn chế JS đọc cookie; SameSite điều chỉnh việc gửi cookie cross-site.
14. HSTS buộc browser dùng HTTPS sau khi đã ghi policy; first visit có thể chưa được bảo vệ, includeSubDomains cần tất cả subdomain sẵn sàng.
15. Không; dữ liệu đã gửi cleartext không thể “mã hóa hồi tố”.
16. Nếu được tải/thực thi, script có thể bị sửa trên đường không bảo vệ và gây hại trong trang.
17. Không; CSP là một lớp khác và không thay code an toàn.
18. Certificate xác thực quyền với **domain giả**, không xác minh đó là thương hiệu thật.
19. Sau khi TLS được giải mã tại server/CDN/gateway TLS endpoint hoặc trong application memory/log.
20. Có; xem `Cache-Control`, `Vary` và chính sách cache key/authorization.
21. Vì client có thể giả header; chỉ tin các giá trị do trusted proxy strip/overwrite cung cấp.
22. HTTP/2 có thể có cleartext `h2c`; HTTP/3 chạy trên QUIC với TLS 1.3 tích hợp.
23. Early data có rủi ro replay; `425` cho phép server từ chối request quá sớm rồi client thử lại sau handshake thích hợp.
24. Không; server có thể đã commit trước khi response bị mất.
25. Xác minh CA/chain/SAN/expiry, cập nhật trust store và chứng chỉ hợp lệ theo quy trình.
26. Bỏ kiểm tra chứng chỉ/peer cần thiết, làm tăng nguy cơ MITM; không phải cách sửa an toàn.
27. Có thể kết nối tới upstream giả mạo dù transport được mã hóa.
28. Ví dụ authorization, XSS, CSRF, SQL injection, phishing, insecure storage, logging secrets, cache isolation, session lifecycle.

## Ghi nhớ

- **HTTPS = HTTP được bảo vệ bằng TLS trên kết nối.** Method, status, header, body và semantics HTTP vẫn như cũ.
- **TLS bảo vệ tính bí mật, toàn vẹn và xác thực peer** trên chặng được thiết lập và xác minh đúng; tắt certificate/hostname validation làm mất ranh giới bảo vệ thiết yếu.
- **Path, query, headers và body đều được TLS bảo vệ trên chặng HTTPS**, nhưng IP, timing, DNS và SNI tùy cấu hình có thể lộ; query vẫn có thể xuất hiện trong logs/history/Referer.
- **CDN/gateway/reverse proxy có thể terminate TLS và đọc plaintext**. Mỗi chặng tới origin hoặc service nội bộ cần được đánh giá riêng; hop-by-hop TLS không mặc định là E2EE.
- **HTTPS không thay authentication, authorization, XSS/CSRF defenses, input validation, secure logging và mã hóa lưu trữ**.
- **HSTS, Secure/HttpOnly/SameSite cookies, CSP, redirect và mixed content** là các lớp bảo vệ bổ sung với mục tiêu khác nhau.
- **HTTP/2 và HTTP/3 không bỏ qua ngữ nghĩa HTTPS**; HTTP/3 dùng QUIC với TLS 1.3, còn 0-RTT có rủi ro replay cần thận trọng.
- **Timeout của HTTPS không chứng minh giao dịch chưa xử lý.** Với `POST` có tác dụng phụ vẫn cần idempotency/reconciliation.
- **Kiểm tra security theo toàn bộ đường đi và trust boundaries**, từ browser/client đến edge, gateway, service, database, cache, log và storage.

Khi thấy một URL `https://`, hãy đặt bốn câu hỏi: **“Tôi đang xác thực chính xác server nào? TLS kết thúc ở đâu? Dữ liệu rõ xuất hiện tại những nơi nào? Và những rủi ro ngoài kết nối còn cần biện pháp gì?”**. Trả lời đủ bốn câu hỏi đó mới hiểu được **HTTPS thực sự bảo vệ điều gì và giới hạn của nó ở đâu**.
