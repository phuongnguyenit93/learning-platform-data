# Secure và giới hạn gửi cookie trên kết nối

Một cookie được dùng làm **session credential** có thể giúp server nhận diện người dùng qua nhiều HTTP request. Nếu credential bị gửi trên kết nối HTTP không được bảo vệ, người nghe lén trên đường truyền có thể thu thập nó và tìm cách sử dụng lại. Thuộc tính **`Secure` của `Set-Cookie`** yêu cầu user agent chỉ gửi cookie trên **kênh được coi là an toàn**, trong thực tế trình duyệt thông thường là **HTTPS**. Đây là một lớp phòng vệ quan trọng nhưng **không có nghĩa cookie tự được mã hóa khi lưu, không cấm JavaScript đọc cookie, không ngăn CSRF và không bảo đảm server đã xác thực người dùng**.

Ví dụ, khi browser gọi `https://app.example.com/login`, server có thể trả:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Sau đó, với request HTTPS đủ điều kiện:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-random-session-id

```

Nếu client chuyển sang `http://app.example.com/account` trên một kết nối HTTP không bảo mật thông thường, trình duyệt **không được gửi cookie có Secure** trong request ấy. Tuy nhiên, request HTTP vẫn có thể để lộ những dữ liệu **khác** hoặc bị thay đổi nội dung nếu ứng dụng không dùng HTTPS đúng cách. Và khi cookie được gửi qua HTTPS tới server/proxy hợp lệ, bên nhận vẫn thấy giá trị `Cookie` để xử lý — `Secure` không mã hóa nó thêm một lớp độc lập bên trong TLS.

Bài thuộc chương **Cookie và trạng thái** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Bài gắn cơ chế `Secure` với toàn bộ hành trình HTTP request–response: URL và scheme, method, status, header, body, các phiên bản HTTP và kết nối, redirect, cache, content negotiation và lỗi truyền tải; từ đó giúp thiết kế giao tiếp client–server đúng ngữ nghĩa và an toàn.

Sau bài học, bạn có thể:

1. Đọc `Set-Cookie` để nhận diện chính xác thuộc tính `Secure` và phân biệt nó với `Cookie` request header.
2. Giải thích lý do **HTTP không bảo mật không nên mang session cookie**, cùng ngoại lệ phát triển trên `localhost` phụ thuộc user agent.
3. Phân biệt `Secure` với **HTTPS/TLS, `HttpOnly`, `SameSite`, `Domain`, `Path`, `Max-Age`/`Expires`** và cookie prefix.
4. Phân tích hành vi cookie khi **chuyển từ HTTP sang HTTPS, redirect ngược HTTPS → HTTP, nhiều host/subdomain hoặc port**.
5. Hiểu vai trò **HSTS, TLS certificate validation, reverse proxy/TLS termination** và `X-Forwarded-Proto` trong ứng dụng.
6. Chẩn đoán cookie không được lưu/gửi, cookie có mặt nhưng server vẫn `401`/`403`, CORS/third-party blocking và lỗi gateway/transport.
7. Thực hành kiểm tra bằng request–response mẫu, browser DevTools, cURL và Java `HttpClient`/Jakarta Servlet.
8. Không coi một cookie có `Secure` là bằng chứng đăng nhập hợp lệ hoặc là biện pháp bảo vệ duy nhất.

## 1. Secure là thuộc tính của Set-Cookie ở response, không phải request header riêng

Cú pháp thông dụng:

```http
Set-Cookie: <name>=<value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Trong đó `Secure` là một **cookie attribute** có dạng *flag* (không cần `=true`). Server yêu cầu user agent lưu cookie với dấu hiệu chỉ gửi qua các kết nối mà user agent coi là an toàn.

Khi request đích phù hợp, browser gửi lại **chỉ cặp cookie name/value**:

```http
Cookie: __Host-sid=opaque-random-session-id
```

**Không gửi lại `Secure` trong Cookie request header.** Tương tự `Path`, `Domain`, `HttpOnly`, `SameSite`, `Max-Age` và `Expires` là metadata mà browser dùng để quyết định lưu/chọn cookie, không phải danh sách các cặp cần gửi lên server.

### 1.1. So sánh đúng hai chiều

| Thành phần | Xuất hiện ở | Tác dụng |
|---|---|---|
| `Set-Cookie: sid=...; Secure` | HTTP **response** | Server yêu cầu browser lưu cookie có Secure flag |
| `Cookie: sid=...` | HTTP **request** | Browser gửi name/value nếu các điều kiện cho phép |
| `Authorization: Bearer ...` | HTTP **request** | Truyền credential theo một cơ chế khác cookie |
| `Strict-Transport-Security` | HTTPS **response** | Chỉ dẫn HSTS cho user agent hỗ trợ, khác Secure |
| `Location: https://...` | HTTP response redirect | Xác định URI tiếp theo, không biến cookie thành Secure |
| TLS certificate | Tầng kết nối HTTPS | Giúp xác thực endpoint và bảo vệ dữ liệu trên đường truyền |

### 1.2. Secure là cờ hiện diện, không phải boolean JSON

Đúng và được khuyến nghị:

```http
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly
```

Không dùng biểu thức `Secure=false` với ý định tắt Secure: **về mặt cú pháp cookie, việc thuộc tính `Secure` hiện diện mới là điều đáng kể; giá trị gắn thêm không phải cách bật/tắt chuẩn**. Nếu thật sự bỏ cờ Secure thì không phát thuộc tính đó, nhưng **đừng bỏ Secure cho authentication cookies ở production**.

Không viết `Set-Cookie: sid=abc; HttpOnly` rồi giả định `HttpOnly` tự kéo cookie sang HTTPS. Hai cờ giải quyết hai rủi ro khác nhau.

### 1.3. Nhiều cookies — nhiều trường Set-Cookie

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; Secure; SameSite=Lax

```

Không gộp nhiều `Set-Cookie` bằng dấu phẩy: thuộc tính `Expires` của cookie cũng có thể chứa dấu phẩy. HTTP/2/HTTP/3 không làm thay đổi ràng buộc này.

## 2. Trường hợp cơ bản: HTTPS được xét gửi, HTTP không bảo mật bị chặn

Giả sử browser đã lưu cookie sau một response từ `https://app.example.com`:

```http
Set-Cookie: sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Xét các request sau, giả sử chưa hết hạn, host/path khớp, SameSite và policy cho phép:

| URL đích | Scheme/kênh | Secure cookie có thể đi theo? | Giải thích |
|---|---|---|---|
| `https://app.example.com/account` | HTTPS hợp lệ | **Có** | Kênh được user agent xem là an toàn |
| `https://app.example.com/cart` | HTTPS hợp lệ | **Có** | `Path=/` khớp |
| `https://app.example.com:8443/account` | HTTPS hợp lệ, port khác | **Có thể** | Cookie không tách theo port như origin |
| `http://app.example.com/account` | HTTP không bảo mật | **Không** | `Secure` chặn gửi ở kênh này |
| `https://api.example.com/account` | HTTPS, host khác | **Không** cho cookie host-only ví dụ | Host không khớp, dù kênh an toàn |
| `https://app.example.com.evil.invalid/account` | HTTPS, host khác | **Không** | Host khác hoàn toàn, không domain-match |
| `https://app.example.com/account` nhưng browser chặn theo policy | HTTPS | **Không thể bảo đảm** | Secure chỉ là một trong nhiều điều kiện |

**`Secure` là điều kiện cần về kênh, không phải điều kiện đủ để gửi cookie.** Browser còn áp dụng Domain/host-only, Path, tuổi cookie, SameSite, partition/third-party rules và credentials mode của một số API.

### 2.1. Ví dụ song song hai request HTTP/HTTPS

Một request HTTP chưa có cookie Secure:

```http
GET /account HTTP/1.1
Host: app.example.com
Accept: text/html

```

Request HTTPS sau đó, khi đủ điều kiện:

```http
GET /account HTTP/1.1
Host: app.example.com
Accept: text/html
Cookie: sid=opaque-id

```

Cả hai đều là những HTTP **request messages**; khác biệt là **URI scheme và kênh truyền**. Nếu request HTTPS có Cookie và server trả `401`, lỗi có thể nằm ở SID/session store, không phải vì Secure đã chặn cookie.

### 2.2. HTTP qua loopback/localhost là tình huống riêng

Một số browser coi `http://localhost` là ngoại lệ phát triển đối với một số quy tắc secure-context/cookie, nên **không thể dùng kết quả trên localhost để kết luận chắc chắn hành vi production**. Sự hỗ trợ khác nhau giữa browser, `localhost`, `127.0.0.1`, IPv6 loopback, tên host tùy biến và các phiên bản.

Khi thử hệ thống thật, dùng **hostname HTTPS có chứng chỉ hợp lệ**. Không thiết kế một chính sách đăng nhập phụ thuộc ngoại lệ loopback.

## 3. Vì sao Secure cần thiết: bảo vệ bearer credential khỏi đường truyền HTTP

Nhiều ứng dụng dùng cookie chứa **opaque session ID**:

```http
Set-Cookie: __Host-sid=random-opaque-string; Path=/; Secure; HttpOnly; SameSite=Lax
```

Backend có thể lưu:

```text
random-opaque-string -> {
    userId: "u42",
    authenticatedAt: ...,
    expiresAt: ...,
    revoked: false
}
```

Người nắm SID hợp lệ có thể tìm cách dùng lại nó nếu hệ thống coi SID là bearer credential. Trên HTTP không mã hóa, kẻ có vị trí quan sát/sửa lưu lượng có thể **đọc hoặc can thiệp** vào các dữ liệu đang truyền, bao gồm Cookie nếu client gửi.

`Secure` giúp giảm rủi ro bằng cách ngăn user agent tuân thủ gửi cookie đó qua kênh HTTP thông thường. Tuy nhiên, để bảo vệ toàn bộ thông điệp và endpoint cần **TLS/HTTPS được cấu hình đúng**.

### 3.1. Định nghĩa đúng ba lớp bảo vệ

| Lớp | Câu hỏi cần trả lời | Cơ chế chính |
|---|---|---|
| **Kênh vận chuyển** | Dữ liệu có bị đọc/sửa trên đường tới endpoint không? | HTTPS/TLS, certificate validation, cấu hình transport |
| **Lựa chọn cookie** | Browser có tự đính kèm SID vào request HTTP không an toàn không? | `Secure` trên cookie |
| **Xác thực/phân quyền** | SID có hợp lệ, chưa hết hạn và user có quyền không? | Server session/token validation + authorization |

**Không được suy `Secure` = TLS hoàn chỉnh**. Một header cookie không tạo ra mã hóa; TLS làm việc đó cho byte trên kết nối. `Secure` cũng không kiểm tra vai trò `admin` hoặc quyền đọc resource.

### 3.2. Secure không tự bảo vệ token đã bị đánh cắp

Nếu SID bị lộ qua log, database, extension, thiết bị mất kiểm soát hoặc server compromise, người giữ SID có thể thử gửi nó **qua HTTPS** và vượt qua điều kiện Secure ở phía browser. Cần token entropy, session expiry, revocation/rotation, monitoring và access control.

### 3.3. Cookie không phải danh tính không thể giả mạo

Một chương trình HTTP client có thể tự gửi:

```http
GET /admin HTTP/1.1
Host: app.example.com
Cookie: sid=made-up-value

```

`Secure` là thuộc tính do user agent dùng, **không phải chữ ký mật mã của cookie value**. Server phải kiểm tra SID bằng nguồn đáng tin; có `Cookie` không chứng minh user đã login.

## 4. HTTPS/TLS bảo vệ gì, Secure bảo vệ gì?

TLS chuẩn được cấu hình đúng giúp bảo vệ **tính bí mật và tính toàn vẹn** của dữ liệu trên đoạn kết nối được mã hóa, đồng thời xác thực server theo certificate validation. Cookie là một phần của HTTP headers, nên khi truyền trên HTTPS, header `Cookie` đi trong luồng dữ liệu được TLS bảo vệ.

`Secure` không:

- Tự cấp chứng chỉ TLS cho hostname.
- Tự sửa một certificate hết hạn, không hợp lệ hoặc không khớp tên miền.
- Tự nâng mọi `http://` URL thành `https://`.
- Bắt buộc mọi request của ứng dụng phải dùng HTTPS.
- Mã hóa cookie ở ổ đĩa/backup/browser storage.
- Ngăn server hoặc reverse proxy HTTPS nhận và đọc giá trị Cookie.
- Ngăn browser lưu một cookie không có `Secure` khác.
- Ngăn người dùng hoặc HTTP client cố ý tự gửi cùng một chuỗi SID qua kênh riêng.
- Thay session validation/authorization, CSRF protection hoặc kiểm soát logging.

### 4.1. “Bảo mật kết nối” khác “an toàn tất cả các hop”

Một hệ thống có thể có nhiều đoạn:

```mermaid
flowchart LR
    B["Browser"] -->|"HTTPS/TLS"| E["CDN / Load Balancer"]
    E -->|"HTTPS hoặc HTTP nội bộ"| A["Application Server"]
    A -->|"Internal transport"| D["Session Store / Database"]
```

`Secure` giúp browser chọn cookie cho kết nối đến **CDN/load balancer** theo HTTPS. Khi TLS kết thúc ở proxy, proxy **giải mã headers** và có thể chuyển chúng về application server qua HTTP nội bộ. Vì vậy:

- Không kết luận mọi hop đều đã mã hóa chỉ vì browser dùng HTTPS.
- Đánh giá trust boundary, service-to-service TLS/mTLS nếu cần, firewall, network segmentation và logging hygiene.
- Không log Cookie/Set-Cookie chứa SID ở proxy hoặc backend dưới dạng plaintext không được kiểm soát.

### 4.2. SNI, ALPN và URL scheme không tạo session tự động

TLS handshake có thể dùng SNI và ALPN để chọn hostname/protocol; HTTP/2 và HTTP/3 còn có đặc điểm connection multiplexing/coalescing nhất định. Nhưng **cookie selection dựa trên request URL/cookie policy, không dựa trên suy đoán “cùng một socket = cùng user”**.

## 5. Secure cookie vẫn cần Domain, Path và thời hạn đúng

Một cookie được đặt:

```http
Set-Cookie: sid=A; Path=/checkout; Max-Age=1800; Secure; HttpOnly; SameSite=Lax
```

từ `https://shop.example.com` là host-only, chỉ có thể được chọn cho host `shop.example.com` và request path khớp `/checkout` trong khoảng thời hạn yêu cầu, qua kết nối đủ an toàn.

| Request URL | Có thể gửi? | Điều kiện chặn nếu không |
|---|---|---|
| `https://shop.example.com/checkout` | Có thể | Các policy khác |
| `https://shop.example.com/checkout/step-2` | Có thể | Các policy khác |
| `https://shop.example.com/checkout2` | Không | Path-match không khớp |
| `https://shop.example.com/profile` | Không | Path không khớp |
| `https://api.example.com/checkout` | Không | Host-only khác host |
| `http://shop.example.com/checkout` | Không trong HTTP thông thường | Secure yêu cầu kênh an toàn |
| `https://shop.example.com/checkout` sau 31 phút không refresh | Thường không | Max-Age khoảng 30 phút |

**Không được chữa lỗi Path/Domain bằng cách bỏ `Secure`**. Mỗi attribute là một phép kiểm tra khác nhau; hãy chẩn đoán dựa trên request URL và cookie jar.

### 5.1. Domain cookie có Secure vẫn được chia tới nhiều HTTPS subdomains

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; Max-Age=2592000
```

Khi đặt từ host hợp lệ, cookie có thể tới `https://app.example.com` và `https://docs.example.com` nếu đáp ứng các điều kiện khác. Nhưng `Secure` **không giới hạn nó chỉ một host**. Với session ID, Domain rộng có thể khiến nhiều server nhận secret không cần thiết.

### 5.2. Secure không dùng port làm ranh giới

`https://app.example.com:443` và `https://app.example.com:8443` là hai **origin khác port**, nhưng cookie không tách theo port như origin. Cookie `Secure; Path=/` host-only có thể được browser chọn cho cả hai HTTPS ports, nếu các điều kiện khác thỏa. Không dùng port để cách ly ứng dụng có mức tin cậy khác nhau.

### 5.3. Expires/Max-Age độc lập với Secure

`Max-Age=3600` chỉ điều khiển thời hạn khoảng 1 giờ; `Expires` chỉ mốc tuyệt đối. Cookie có Secure vẫn có thể hết hạn hoặc bị browser xóa sớm. Cookie còn hạn vẫn không được gửi nếu scheme/kênh không an toàn.

## 6. Secure không phải HttpOnly, SameSite hay cookie prefix

| Thuộc tính/cơ chế | Vấn đề chính | Giới hạn |
|---|---|---|
| **`Secure`** | Chặn gửi cookie qua kênh không an toàn | Không ngăn JS đọc nếu thiếu HttpOnly |
| **`HttpOnly`** | Hạn chế JS đọc/sửa cookie qua document.cookie | Không ngăn XSS phát request được cấp quyền |
| **`SameSite=Lax/Strict`** | Hạn chế gửi trong các ngữ cảnh cross-site | Không thay CSRF protection |
| **`SameSite=None; Secure`** | Cho phép xem xét gửi trong cross-site contexts | Third-party cookie policy vẫn có thể chặn |
| **`Path`/`Domain`** | Giới hạn URL/host đủ điều kiện | Không thay authentication/authorization |
| **`Max-Age`/`Expires`** | Quyết định thời hạn lưu cookie | Không thay TTL/revocation phía server |
| **`__Secure-`** | Yêu cầu Secure và ngữ cảnh bảo mật ở UA hỗ trợ | Không bắt buộc host-only |
| **`__Host-`** | Yêu cầu Secure, Path=/ và không có Domain | Không tự xác thực user |
| **HSTS** | Chính sách user agent nâng cấp yêu cầu HTTP đến host đã học | Không kiểm tra quyền và không thay cookie flags |
| **HTTPS/TLS** | Mã hóa/xác thực kết nối | Không quyết định nghiệp vụ, cookie lifetime |

### 6.1. Secure + HttpOnly là bổ sung, không thay thế nhau

```http
Set-Cookie: sid=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
```

- `Secure`: browser không đưa SID lên HTTP không bảo mật thông thường.
- `HttpOnly`: script JS không đọc SID qua `document.cookie`.
- `SameSite`: browser giới hạn một số cross-site requests.
- Server: vẫn phải xác minh SID, kiểm tra expiry/revocation/authorization.

XSS chạy trên origin có thể vẫn phát request cùng origin có Cookie được browser đính kèm nếu đủ điều kiện; `HttpOnly` không làm XSS vô hại.

### 6.2. SameSite=None thường cần Secure

Nhiều browser hiện đại yêu cầu cookie với `SameSite=None` **có `Secure`** mới được chấp nhận:

```http
Set-Cookie: widget=opaque-id; Path=/; SameSite=None; Secure; HttpOnly
```

Nếu bỏ Secure:

```http
Set-Cookie: widget=opaque-id; Path=/; SameSite=None
```

cookie có thể bị từ chối. Nhưng **đặt SameSite=None; Secure vẫn không buộc browser gửi cookie trong mọi third-party iframe** do privacy restrictions và partitioning.

## 7. Cookie prefix __Secure- và __Host- kết hợp Secure

```http
Set-Cookie: __Secure-auth=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Trong các browser hỗ trợ prefix rules:

- **`__Secure-`** yêu cầu `Secure` và phải được đặt từ một ngữ cảnh bảo mật thích hợp. `Domain` hợp lệ vẫn có thể được sử dụng.
- **`__Host-`** yêu cầu `Secure`, `Path=/`, **không có `Domain`**, và nguồn đặt cookie đủ an toàn. Mục tiêu là ràng buộc cookie với host gốc và Path root.

Sai với `__Host-`:

```http
Set-Cookie: __Host-sid=x; Domain=example.com; Path=/; Secure
Set-Cookie: __Host-sid=x; Path=/admin; Secure
Set-Cookie: __Host-sid=x; Path=/; HttpOnly
```

### 7.1. Prefix không đồng nghĩa chữ ký mật mã

Tên `__Host-sid` không chứng minh cookie value chưa bị sửa, phiên chưa bị thu hồi hoặc user có quyền. Một client tự viết có thể gửi `Cookie: __Host-sid=whatever`. Server vẫn xác minh credential từ nguồn đáng tin.

### 7.2. Host-only và Domain là sự lựa chọn kiến trúc

Nếu không có `Domain`, cookie được lưu **host-only** với host phát cookie. `Domain=app.example.com` **không phải host-only**, dù trùng hostname hiện tại; nó có thể bao phủ subdomains của `app.example.com` theo domain-match. `Secure` chỉ giải quyết điều kiện kênh, **không thu hẹp Domain**.

## 8. Bảo vệ kết nối trước khi có HTTPS: redirect HTTP → HTTPS và HSTS

Một website có thể nhận request đầu tiên đến `http://app.example.com` và trả:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.com/

```

Browser sau đó có thể request HTTPS; khi đến đích, cookie Secure phù hợp **mới có thể được gửi**. Nhưng request HTTP ban đầu vẫn diễn ra trên kết nối không mã hóa, nên có nguy cơ bị quan sát/chỉnh sửa (và không được giả định redirect luôn được attacker cho đi đúng đích).

### 8.1. HSTS giúp giảm nguy cơ downgrade

Khi website đã phục vụ HTTPS hợp lệ, server có thể phát:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000; includeSubDomains

```

User agent hỗ trợ HSTS sẽ ghi nhớ chính sách và tự nâng cấp những request HTTP tương ứng sang HTTPS trong thời hạn đã được học. Cần nhớ:

1. HSTS header phải được nhận qua **kết nối HTTPS được xác thực phù hợp** để được tin cậy theo quy tắc.
2. HSTS không bảo vệ tuyệt đối **lần truy cập HTTP đầu tiên** trước khi browser học chính sách, trừ cơ chế preload hoặc trạng thái đã biết tương ứng.
3. `includeSubDomains` có thể ảnh hưởng mọi subdomain; chỉ dùng khi toàn bộ host liên quan đáp ứng được HTTPS và policy.
4. `max-age` trong `Strict-Transport-Security` **khác** `Max-Age` của cookie, cũng khác HTTP cache `Cache-Control: max-age`.
5. HSTS không thay `Secure` trên cookie; **dùng phối hợp** để bảo vệ đường truyền/điều kiện gửi.

### 8.2. HSTS preload không phải cài đặt tự động

Một host có thể được đưa vào danh sách preload của một số browser nếu đáp ứng chính sách của họ; không mặc định mọi HSTS host đều được preload. Không cấu hình `includeSubDomains`/`preload` nếu còn subdomains không phục vụ HTTPS hoặc có phụ thuộc HTTP cũ.

## 9. Redirect HTTPS → HTTP: Secure cookie không đi tiếp, nhưng dữ liệu khác vẫn rủi ro

Một HTTPS endpoint có thể phản hồi:

```http
HTTP/1.1 302 Found
Location: http://app.example.com/legacy

```

Nếu browser follow sang HTTP không bảo mật, **cookie có Secure không được gửi trong HTTP request đó**. Nhưng:

- URL path/query có thể lộ trên HTTP nếu chứa dữ liệu nhạy cảm.
- Một số request bodies/headers không phải Cookie có thể bị lộ tùy cách redirect.
- Nội dung HTTP có thể bị sửa, khiến user đi đến nơi không mong muốn.
- Cơ chế xác thực khác (ví dụ token được app tự gắn) có thể vẫn bị lộ nếu client thiết kế sai.
- Browser có thể chặn mixed content hoặc áp dụng HSTS/upgrade; hành vi cụ thể phụ thuộc client/context.

**Secure cookie không làm redirect downgrade thành an toàn**. Nên sử dụng HTTPS từ đầu đến cuối và tránh redirect từ HTTPS tới HTTP cho luồng có credential.

### 9.1. Method khi follow redirect vẫn quan trọng

| Status | Lưu ý ngữ nghĩa khi follow |
|---|---|
| `301`, `302` | Có quy tắc tương thích lịch sử cho POST ở một số client |
| `303 See Other` | Thường chuyển sang GET để xem kết quả sau POST |
| `307 Temporary Redirect` | Giữ method và body khi follow |
| `308 Permanent Redirect` | Giữ method và body; chuyển lâu dài |

Nếu một `POST` chứa password/body nhạy cảm nhận `307/308` tới một HTTP URL, client auto-follow thiếu kiểm tra có thể lộ body **dù cookie Secure bị chặn**. Hãy xác minh scheme/host đích trước khi tự động follow redirect với unsafe methods.

## 10. Cookie Secure không được gửi tới mọi HTTPS host

`Secure` không làm một cookie vượt qua **Domain** hoặc **Path**. Ví dụ response từ `https://auth.example.com` có:

```http
Set-Cookie: sid=idp-session; Path=/; Secure; HttpOnly; SameSite=Lax
```

Cookie không có Domain là host-only cho `auth.example.com`. Response cũng có thể redirect:

```http
HTTP/1.1 303 See Other
Location: https://app.example.com/account

```

Browser **không tự gửi** host-only cookie của auth tới app, dù cả hai đều HTTPS và same-site. Một flow SSO cần thiết lập session riêng ở app hoặc cơ chế chia sẻ có chủ đích theo trust model.

### 10.1. Domain cookie có Secure cũng có giới hạn

`Set-Cookie: lang=vi; Domain=example.com; Secure; Path=/` có thể được chọn cho các HTTPS subdomains phù hợp, nhưng không cho `notexample.com` và không cho host không liên quan.

### 10.2. Path không phải authorization

`Path=/admin` khiến browser thường không tự đính kèm cookie vào `/public`, nhưng một HTTP client tự viết vẫn có thể gửi chuỗi `Cookie` bất kỳ. Server phải xác minh user/role/ownership; không dựa trên Path hoặc Secure như một bằng chứng quyền.

## 11. Ngữ cảnh localhost và môi trường development/test

Trên localhost, browser có thể áp dụng một số ngoại lệ đối với Secure cookies, secure contexts hoặc chính sách mixed-content. Điều này giúp phát triển, nhưng dễ khiến test sai khi deploy.

| Tình huống | Khuyến nghị |
|---|---|
| `http://localhost:8080` trong lab | Ghi rõ browser/version và ngoại lệ, không áp dụng cho production |
| `http://127.0.0.1:8080` | Kiểm thử riêng, không suy tự động từ localhost |
| `http://app.test` trỏ tới 127.0.0.1 | Không coi mọi custom hostname là localhost exception |
| `https://app.local.test` với chứng chỉ tin cậy | Tốt hơn cho lab mô phỏng production HTTPS |
| Production `https://app.example.com` | TLS hợp lệ, Secure/HttpOnly/SameSite, session validation |
| Dùng cURL `-k` để bỏ kiểm tra chứng chỉ | **Không dùng làm tiêu chuẩn an toàn** cho production |

**Không giải quyết lỗi localhost bằng cách phát cookie session không Secure ra production.** Thay vào đó cấu hình HTTPS lab, reverse proxy phù hợp hoặc tách chính sách dev được kiểm soát.

### 11.1. Secure context và cookie rules không hoàn toàn cùng một API

Browser có khái niệm *potentially trustworthy origin* cho một số Web APIs; cookie Secure còn chịu quy tắc cookie riêng và các ngoại lệ thực tế của từng user agent. Đừng tuyên bố mọi origin được Web API coi là trustworthy sẽ có hành vi Set-Cookie Secure giống hệt. Kiểm thử trình duyệt và hostname đích.


## 12. Khi đặt Secure cookie: nguồn HTTPS và chính sách user agent

Trình duyệt hiện đại thường không cho một response đến từ một website **HTTP không an toàn** đặt cookie có `Secure` theo cách thông thường (ngoại lệ localhost có thể tồn tại). Ví dụ từ `http://app.example.com`:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-id; Secure; HttpOnly; Path=/

```

**Không nên kỳ vọng cookie này được lưu như một Secure cookie hợp lệ.** Một browser có thể báo trong DevTools rằng Set-Cookie bị block do nguồn không an toàn. Nếu một client phi trình duyệt chấp nhận, đó không chứng minh browser production cũng chấp nhận.

### 12.1. Tạo Secure cookie từ server trên HTTPS

Một phương án tốt:

```text
1. Browser gọi https://app.example.com/login.
2. Kết nối TLS tới endpoint được xác thực.
3. Server kiểm tra thông tin đăng nhập.
4. Server phát Set-Cookie: __Host-sid=...; Path=/; Secure; HttpOnly; SameSite=Lax.
5. Browser chấp nhận cookie (nếu không vi phạm chính sách khác).
6. Request HTTPS /account phù hợp được browser đính kèm Cookie.
7. Server kiểm tra SID và quyền của resource trước khi trả dữ liệu.
```

### 12.2. Secure không bảo đảm tính toàn vẹn tuyệt đối của cookie store

Trong lịch sử, cơ chế cookie có những giới hạn về tính toàn vẹn: một attacker có vị trí thao túng lưu lượng HTTP hoặc một subdomain ít tin cậy có thể tìm cách **chèn hoặc gây nhầm cookie tên giống nhau**. Browser hiện đại có thêm các biện pháp hạn chế origin không an toàn ghi đè Secure cookie, nhưng không được coi mọi phiên bản/client đều có cùng bảo vệ.

Giảm rủi ro bằng cách kết hợp:

- HTTPS mặc định và HSTS phù hợp để tránh downgrade.
- `Secure` và `HttpOnly` cho session cookies.
- Cookie host-only/`__Host-` nếu kiến trúc cho phép.
- Kiểm soát subdomain và tránh cookie domain rộng.
- Rotate SID sau login/privilege change, validate session ở server.
- Không dựa vào thứ tự duplicate-name cookies để nhận diện user.

**Một attribute `Secure` đơn lẻ không biến cookie thành dữ liệu có chữ ký hay miền bảo mật tuyệt đối.**

## 13. HTTPS kết thúc ở reverse proxy: ứng dụng phải phát Set-Cookie đúng

Mẫu kiến trúc phổ biến:

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as HTTPS Edge / Load Balancer
    participant A as Backend App
    B->>E: POST https://app.example.com/login qua TLS
    E->>A: Forward request, có thể bằng HTTP nội bộ
    Note over A: App cần biết external scheme là HTTPS một cách đáng tin
    A-->>E: 303 + Set-Cookie sid; Secure; HttpOnly
    E-->>B: 303 + Set-Cookie qua HTTPS
    B->>E: GET https://app.example.com/account + Cookie sid
    E->>A: Forward request có Cookie theo chính sách
    A-->>E: 200 nếu session hợp lệ và đủ quyền
    E-->>B: 200 + representation
```

Điểm dễ sai: backend nhận kết nối HTTP từ load balancer và suy `request.isSecure() == false`, rồi phát một session cookie **không có Secure**, dù user thực sự đang truy cập website qua HTTPS. Hệ quả là cookie có thể tiếp tục được gửi khi client truy cập HTTP URL đến host đó, nếu các thuộc tính khác cho phép.

### 13.1. Cấu hình cookie tại backend

Tùy framework, cần **cấu hình session cookie Secure chủ động** cho môi trường production hoặc đảm bảo xác định external scheme qua reverse proxy **đáng tin**.

Ví dụ luồng logic:

```text
Incoming browser request: https://app.example.com/login
        |
TLS terminates at trusted edge
        |
Internal request to app: http://backend:8080/login
        |
App returns:
    Set-Cookie: __Host-sid=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
        |
Edge forwards Set-Cookie unchanged over HTTPS
```

**Client vẫn nhận Set-Cookie trên response HTTPS**, mặc dù đường app–proxy có thể là HTTP nội bộ. Có cần bảo vệ hop nội bộ bằng TLS/mTLS hay không tùy trust boundary và yêu cầu hệ thống; không coi HTTP nội bộ là tự an toàn ở mọi môi trường.

### 13.2. X-Forwarded-Proto và header provenance

Một reverse proxy có thể chuyển thông tin external scheme qua:

```http
X-Forwarded-Proto: https
```

Nhưng đây là **header có thể bị client tự gửi nếu ứng dụng tin mù quáng dữ liệu đầu vào**. Chỉ dùng nó khi có chính sách tin cậy proxy rõ ràng: edge **xóa/ghi đè** giá trị từ client không đáng tin, backend chỉ nhận traffic từ proxy tin cậy, và framework được cấu hình proxy trust đúng.

Sai về tư duy:

```text
Nếu X-Forwarded-Proto == "https", bất kể request đến từ đâu:
    bỏ kiểm tra kết nối/tin cậy proxy
```

Đúng hơn là:

```text
Nếu kết nối đến từ edge được tin cậy và edge đã xác thực external TLS:
    dùng canonical forwarded scheme được edge đặt
    đồng thời luôn cấu hình cookie security policy ở server
```

### 13.3. Đừng “sửa” bằng cách bỏ Secure

Nếu cookie không được lưu trong production, nguyên nhân có thể là external URL HTTP, cấu hình edge, redirect sai scheme hoặc trình duyệt từ chối Set-Cookie. **Không nên bỏ Secure để che lỗi**. Tìm root cause và cấu hình HTTPS/proxy/session cookie nhất quán.

## 14. Jakarta Servlet: phát cookie Secure/HttpOnly

Ví dụ một helper **minh họa việc thiết lập thuộc tính**, không tự tạo giá trị SID hay thay thế session management production:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public final class SessionCookieWriter {
    private SessionCookieWriter() {}

    // sid phải được sinh/xác minh bởi session manager an toàn.
    public static void writeSessionCookie(
            HttpServletResponse response, String sid) {

        Cookie cookie = new Cookie("__Host-sid", sid);
        cookie.setPath("/");
        cookie.setSecure(true);    // Secure trong Set-Cookie
        cookie.setHttpOnly(true);  // HttpOnly trong Set-Cookie
        cookie.setAttribute("SameSite", "Lax"); // Jakarta Servlet 6.0+
        // Không setDomain để giữ host-only theo __Host-.
        response.addCookie(cookie);
    }

    public static void clearSessionCookie(
            HttpServletResponse response) {

        Cookie cookie = new Cookie("__Host-sid", "");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);
        cookie.setMaxAge(0); // Xóa tại browser, không revoke SID ở server.
        cookie.setAttribute("SameSite", "Lax");
        response.addCookie(cookie);
    }
}
```

Khi browser nhận response HTTPS phù hợp, mô tả tương đương:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 14.1. Session cookie do container quản lý

Nếu dùng `HttpSession`, servlet container thường tự quản lý cookie session như `JSESSIONID`. Không tự tạo cùng tên cookie một cách xung đột. Hãy cấu hình các thuộc tính session cookie ở container/framework:

- `Secure` luôn bật trên production HTTPS.
- `HttpOnly` cho session ID.
- `SameSite` theo yêu cầu luồng app/CSRF.
- `Path` và Domain/host-only theo kiến trúc.
- Idle/absolute timeout và invalidation phía backend.
- Rotate session ID khi chuyển anonymous → authenticated.

Khả năng cấu hình `SameSite`, prefix, cookie name và những API liên quan tùy phiên bản Servlet/container; cần kiểm tra tài liệu framework đang dùng.

### 14.2. Không lấy cookie Secure làm kết quả xác thực

Trong Servlet, `request.getCookies()` chỉ trả các name/value nhận được. App phải xác minh session hoặc kiểm tra context xác thực của framework; nó **không thể biết chắc browser đã gửi Cookie qua TLS chỉ bằng tên cookie**. Một HTTP client có thể tự tạo request headers.

## 15. Java 11+ HttpClient: nhận Set-Cookie và gửi Cookie

`java.net.http.HttpClient` có thể dùng `CookieManager` để lưu/chọn cookie. Ví dụ dưới đây minh họa HTTPS và không tự ghép Cookie request:

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class SecureCookieClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"user\":\"student\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResponse.statusCode());
        // Không log Cookie, Set-Cookie, SID hoặc password.

        if (loginResponse.statusCode() != 200
                && loginResponse.statusCode() != 204
                && loginResponse.statusCode() != 303) {
            return;
        }

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                account, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Account status: " + result.statusCode());
        if (result.statusCode() == 401) {
            System.out.println("Phiên thiếu/hết hạn/không hợp lệ.");
        } else if (result.statusCode() == 403) {
            System.out.println("Không đủ quyền đối với resource.");
        }
    }
}
```

**Phân tích:**

1. `.cookieHandler(jar)` đưa cookie store vào client; không gắn SID thủ công bằng `.header("Cookie", ...)`.
2. `https://` là scheme của request; Java HTTP client dùng TLS và certificate validation theo cấu hình phù hợp.
3. `Redirect.NEVER` giữ riêng response 303 để thấy Set-Cookie trước khi tạo GET mới.
4. `CookieManager` và `CookiePolicy` là cơ chế Java, **không hứa tái hiện đúng toàn bộ browser cookie rules hiện đại** (prefix, SameSite, partition, third-party blocking, localhost).
5. `401`/`403` không chứng minh cookie bị Secure chặn; xem request headers (đã redact) và session validation.
6. `IOException` có thể xảy ra trước HTTP response, khi đó không có status để đánh giá.

**Không thay trust manager của Java bằng “trust all certificates” chỉ để demo chạy được**. Một kết nối TLS không xác thực server đúng cách có thể làm mất mục tiêu bảo vệ credential.

### 15.1. Java HttpCookie secure flag

Trong thư viện Java có thể thao tác trên một cookie object:

```java
import java.net.HttpCookie;

public final class CookieFlagDemo {
    public static void main(String[] args) {
        HttpCookie cookie = new HttpCookie("theme", "dark");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);

        System.out.println(cookie.getSecure());   // true
        System.out.println(cookie.isHttpOnly());   // true
    }
}
```

Đây là biểu diễn của Java `HttpCookie`, **không phải bảo chứng cookie sẽ được browser lưu/gửi**. User agent/browser có thêm security và privacy policy; còn server phải kiểm tra quyền riêng.

## 16. Browser Fetch, CORS và Secure cookie giữa frontend–API

Giả sử SPA tại `https://app.example.com` gọi API `https://api.example.com`:

```javascript
const response = await fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include",
  headers: {
    Accept: "application/json"
  }
});

if (!response.ok) {
  throw new Error("API status: " + response.status);
}
const account = await response.json();
```

Để cookie host-only của API được gửi, cookie **phải do API host phát hoặc được đặt ở scope bao phủ API một cách hợp lệ**. `Secure` yêu cầu HTTPS, nhưng **HTTPS không biến cookie host-only của app thành cookie của API**.

Với credentialed cross-origin response, backend thường cần:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Không dùng `Access-Control-Allow-Origin: *`** để frontend script đọc credentialed response theo CORS thông thường. Việc CORS thành công không có nghĩa SID hợp lệ hoặc người dùng có quyền.

### 16.1. Credentials mode không vượt qua Secure

`credentials: "include"` chỉ là một phần điều kiện. Nếu request URL là `http://api.example.com` trên kết nối không bảo mật thông thường, cookie có Secure **không được gửi**, dù fetch dùng include. Nếu API chạy HTTPS nhưng Path/Domain không khớp, cookie cũng không được gửi.

### 16.2. Same-site vs same-origin

`https://app.example.com` và `https://api.example.com` khác origin nhưng có thể same-site. Điều đó **không** yêu cầu mọi cross-origin API cookie phải đặt `SameSite=None`: một cookie `SameSite=Lax` có thể được gửi trong same-site requests phù hợp. Tuy nhiên CORS vẫn cần giải quyết đối với browser Fetch cross-origin.

### 16.3. Preflight không xác thực user

Một browser có thể gửi `OPTIONS` CORS preflight trước một PATCH/POST dùng custom headers. Một response `204` cho preflight **không có nghĩa thao tác thực đã chạy hoặc cookie session còn hợp lệ**. Browser có preflight cache riêng với `Access-Control-Max-Age`; nó khác HTTP response cache và cookie lifetime.

### 16.4. Browser script không đọc được Set-Cookie

Trong Fetch API của browser, `Set-Cookie` là một **forbidden response-header name**. Do đó:

```javascript
const response = await fetch("/account", {
  credentials: "same-origin"
});
console.log(response.headers.get("Set-Cookie")); // null trong browser Fetch
```

**`null` không có nghĩa cookie không được lưu.** Dùng Network/Storage DevTools kiểm tra cookie blocked reasons. `HttpOnly` ngăn đọc session cookie qua `document.cookie` nhưng không ngăn browser tự gửi Cookie request phù hợp.

## 17. Client-side JavaScript và giới hạn của Secure

Trong trang HTTPS, frontend JavaScript có thể đặt một cookie preference không HttpOnly:

```javascript
// Chỉ là preference, không đặt secret session token ở đây.
document.cookie = "theme=dark; Path=/; Secure; SameSite=Lax";
```

Cookie này có Secure nhưng **nếu thiếu HttpOnly**, JavaScript trong document được phép có thể đọc giá trị đó qua `document.cookie` (theo scope/policy). Vì vậy **`Secure` không có nghĩa “JS không đọc được”**.

Cookie session nên được tạo từ server/framework với HttpOnly khi phù hợp. JavaScript `document.cookie` không thể đặt HttpOnly theo API web tiêu chuẩn.

### 17.1. XSS vẫn có thể thao tác qua HTTP requests

Ngay cả khi SID có Secure + HttpOnly, mã độc được chạy trong origin qua XSS có thể gọi các endpoint cùng origin; browser tự đính kèm cookie khi đủ điều kiện. Cần phòng XSS bằng escaping/templating, tránh injection, CSP phù hợp và authorization/CSRF controls.

### 17.2. Cookie Secure không cấm một server thấy giá trị

Một server tại HTTPS endpoint nhận request có:

```http
Cookie: __Host-sid=opaque-id
```

Server đọc được giá trị để tra session. Điều này là **chức năng chủ đích**. Bảo vệ log và mã nguồn server, không cố “ẩn SID khỏi backend” bằng Secure.

## 18. CSRF: Secure không có nghĩa thao tác được người dùng chấp thuận

Cookie `Secure` là **ambient credential** khi browser tự gửi trên các HTTPS requests phù hợp. Kẻ tấn công có thể tìm cách gây request từ trang khác mà không cần đọc giá trị SID; `Secure` không biết user có chủ ý thao tác hay không.

### 18.1. Bảo vệ unsafe requests

- Giữ GET/HEAD và các method được định nghĩa safe không thực hiện thao tác ghi do user yêu cầu.
- Dùng CSRF token hoặc biện pháp bảo vệ tương ứng cho cookie-based authentication.
- Cân nhắc SameSite, Origin/Referer checks và Fetch Metadata headers như các lớp bổ sung.
- Kiểm tra quyền với resource/tenant, không chỉ “có cookie”.
- Không coi CORS là thay thế CSRF: một trang ngoài có thể gây một số kiểu request mà không đọc được response.

### 18.2. Một endpoint GET nguy hiểm

```http
GET /orders/42/cancel HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Nếu request này thực sự hủy đơn, ứng dụng đã thiết kế **GET có side effect không phù hợp safe semantics**. Browser có thể gửi Lax cookie trên một số top-level cross-site navigations bằng safe method. `Secure` chỉ kiểm tra kênh, không ngăn kịch bản đó.

## 19. Cookie Secure và cache/logging ở các proxy HTTPS

Một reverse proxy hoặc CDN nhận request HTTPS có thể thấy Cookie sau khi giải mã TLS:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Nguy cơ nếu:

- Access logs ghi toàn bộ `Cookie`/`Set-Cookie` chứa SID thật.
- Observability/tracing thu headers nhạy cảm mà không redact.
- CDN shared cache response user A và trả cho user B do cache key/policy sai.
- Edge TLS termination đưa headers plaintext tới mạng không đủ tin cậy.

### 19.1. Response cá nhân cần cache policy riêng

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Linh"}
```

`private` ngăn shared cache lưu theo quy tắc; `no-store` yêu cầu cache không lưu request/response liên quan. `Secure` **không quyết định HTTP cacheability**; `Set-Cookie` xuất hiện cũng không tự làm mọi response uncacheable tuyệt đối.

### 19.2. Cookie header không tự chặn shared cache

Một `GET` có `Cookie` không bảo đảm mọi CDN bỏ qua cache. Cần xét Cache-Control, Vary, Authorization, status, cache key và hệ thống. Đừng coi “session cookie Secure” là biện pháp chống rò rỉ representation qua cache.

### 19.3. Mã hóa giữa proxy và origin

Nếu CDN/edge đi tới origin qua HTTP, `Secure` không tự bảo vệ hop đó. Với hệ thống có dữ liệu nhạy cảm, cần đánh giá origin HTTPS, mTLS nếu thích hợp, secrets in logs và quyền truy cập hệ thống edge.

## 20. Secure và content negotiation: nội dung không tự phụ thuộc kênh

Một preference cookie:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
```

Request HTTPS tới `docs.example.com` có thể mang:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept: text/html
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi

```

Server có thể dùng locale cookie để chọn tiếng Việt thay vì Accept-Language, **theo hợp đồng ứng dụng**. Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: private, max-age=60
Vary: Accept-Language, Cookie

<html><body>Hướng dẫn</body></html>
```

Nếu user truy cập HTTP thông thường và cookie có Secure, cookie không được gửi; server có thể chọn ngôn ngữ khác. Nhưng **đây không phải cách thiết kế content negotiation an toàn**: nên ép HTTPS cho cả website và cân nhắc URI ngôn ngữ riêng cho dữ liệu công khai/cacheable.

## 21. HTTP/1.1, HTTP/2, HTTP/3: Secure phụ thuộc kênh chứ không phải dòng chữ HTTP/x

HTTP semantics của `Set-Cookie`/`Cookie` giữ nguyên qua các phiên bản:

| Phiên bản | Kiểu truyền | Điều `Secure` cần |
|---|---|---|
| HTTP/1.1 | Request/response headers/body; có thể qua HTTP hoặc HTTPS | Cookie chỉ gửi trên kênh được UA coi an toàn |
| HTTP/2 | Pseudo-headers, HEADERS/DATA frames, multiplex streams | Thực tế browser dùng HTTPS cho web traffic; cookie policy vẫn áp dụng |
| HTTP/3 | HTTP streams trên QUIC, kết hợp bảo mật vận chuyển QUIC/TLS | Cookie policy vẫn áp dụng theo scheme/kênh |
| h2c / cleartext HTTP/2 ở một số môi trường | HTTP/2 không dùng TLS | **Không mặc định là kênh an toàn chỉ vì version 2** |

**HTTP version không thay thế HTTPS.** Một HTTP/2 plaintext connection không tự đủ điều kiện gửi Secure cookie chỉ nhờ dùng giao thức 2.

### 21.1. Pseudo-headers minh họa HTTP/2

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /account
cookie = __Host-sid=opaque-id
```

`:scheme` thuộc request URL; browser phải xét kết nối an toàn và cookie scope. Connection reuse/multiplexing không tự gộp user session.

### 21.2. HTTP/3 QUIC không đồng nghĩa giữ phiên login

QUIC connection ID được dùng cho vận chuyển, **không là session ID đăng nhập**. Browser đổi mạng/connection mà vẫn giữ cookie jar có thể tiếp tục gửi Cookie trên request HTTPS phù hợp; ngược lại một client không lưu cookie có thể gửi request mới mà không còn session app.

## 22. Lỗi mạng, status HTTP và cookie: ba nguyên nhân phải tách

Khi login hoặc GET /account thất bại, xem đủ HTTP outcome:

| Hiện tượng | Có HTTP response/status? | Diễn giải khả dĩ |
|---|---|---|
| `401 Unauthorized` | Có | Thiếu/sai/hết hiệu lực credential |
| `403 Forbidden` | Có | Không đủ quyền với resource |
| `400 Bad Request` | Có | Cú pháp/request contract sai |
| `431 Request Header Fields Too Large` | Có | Header quá lớn, có thể gồm nhiều cookies |
| `502 Bad Gateway` | Có | Gateway/upstream error |
| `504 Gateway Timeout` | Có | Gateway timeout; origin có thể đã xử lý |
| DNS failure | Không | Không phân giải host |
| TLS certificate failure | Thường không có HTTP response tin cậy | Kết nối bảo mật thất bại |
| TCP reset/QUIC transport error | Có thể không | Không được suy ra status code |
| CORS error trong JS | Có thể server đã trả response nhưng script không được đọc | Cần Network/Origin/credentials diagnostics |

**Cookie không được gửi** vì HTTP không bảo mật là một nguyên nhân, **session bị server từ chối** là nguyên nhân khác; **TLS handshake không thành** lại là lỗi tầng kết nối. Đừng sửa tất cả bằng cách tắt Secure.

### 22.1. Timeout của POST không có nghĩa transaction thất bại

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Gateway
    participant S as App Server
    participant D as Database
    C->>E: POST /orders (HTTPS + Cookie sid)
    E->>S: Forward request
    S->>D: Commit order O-101
    D-->>S: Thành công
    S--xE: Response timeout/mất
    E-->>C: 504 Gateway Timeout
    C->>E: Retry POST cùng Cookie sid
    E->>S: Forward lại
    S->>D: Có thể tạo order O-102
```

Cookie xác định caller, **không phải idempotency key**. Cần operation ID/Idempotency-Key theo hợp đồng, unique constraints hoặc endpoint đối soát trước khi retry một request có side effect. `Secure` không thể giải quyết lỗi trùng giao dịch.

## 23. Checklist đánh giá một hệ thống production

1. URL public đều dùng **HTTPS** với chứng chỉ tin cậy và hostnames chính xác?
2. Session/refresh/remember-me cookies đều có `Secure` và các thuộc tính cần thiết?
3. Backend sau reverse proxy có phát Set-Cookie Secure **ngay cả khi internal connection là HTTP**?
4. Proxy trust/`X-Forwarded-Proto` được cấu hình tránh spoofing?
5. HSTS có hợp lý với toàn bộ domain/subdomains, đã cân nhắc lần truy cập đầu và preload?
6. Redirect có bao giờ hạ cấp `https://` xuống `http://` ở login, callback, checkout, file download?
7. Cùng host nhưng port khác có thể nhận cookie; có trust boundary bị phá vỡ không?
8. Cookie có host-only/`__Host-` thay vì Domain quá rộng khi đó là SID nhạy cảm?
9. `HttpOnly` và `SameSite` phù hợp auth/CSRF model? Có CSRF protection cho unsafe requests?
10. Có server-side expiry, revocation, session rotation và authorization mỗi request?
11. Có giới hạn Cookie/Set-Cookie logging và masking trong CDN/APM?
12. Response cá nhân có cache policy, cache key và Vary phù hợp?
13. Frontend–API khác origin đã cấu hình cookie owner, credentials mode và CORS đúng?
14. Đã kiểm thử browser thực trên production hostname, không chỉ cURL/localhost?
15. Đã phân biệt HTTP status `401/403`, CORS error, TLS exception, cookie blocked reason?
16. Đã có quy trình rollback/certificate renewal để tránh phải tắt TLS/Secure khi sự cố?

**Mục tiêu bảo mật là giữ credential trên đường truyền an toàn và quản lý nó đúng suốt vòng đời**, không phải chỉ nhìn thấy chữ Secure trong một header rồi kết luận hệ thống đã hoàn tất.


## 24. Thực hành cURL: quan sát Set-Cookie, HTTPS và các redirect

Các host `app.example.com` ở phần này chỉ để minh họa **cú pháp**, không khẳng định endpoint đang tồn tại. Chỉ thử trên hệ thống lab được cấp quyền. Cookie jar có thể chứa SID, vì vậy **không gửi jar/log thô lên Git, ticket hoặc chat**.

### 24.1. Kiểm tra HTTPS và response headers

```bash
curl -i 'https://app.example.com/login'
```

`-i` in response headers và body (nếu có). Quan sát status, `Set-Cookie`, `Location`, `Cache-Control` và `Strict-Transport-Security`. Không phải mọi `GET /login` đều trả Set-Cookie.

Nếu muốn chỉ kiểm tra headers qua HEAD:

```bash
curl -I 'https://app.example.com/login'
```

`-I` gửi **HEAD** (không phải GET) và chỉ nhận headers. Server không bắt buộc phát cookie giống hệt ở GET/HEAD theo logic ứng dụng, mặc dù HEAD có ngữ nghĩa response tương ứng GET và không có response body. `-i` chỉ in response headers, **không đổi method**.

### 24.2. Lưu cookie jar từ response login

```bash
# Dữ liệu giả, chỉ dùng trong lab được phép.
curl -i \
  --cookie-jar secure-cookies-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"user":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` thường chọn POST; `--cookie-jar` ghi các cookie được cURL chấp nhận vào file khi request kết thúc. **Credential thật trên dòng lệnh có thể lộ qua shell history/process list**, cần nhập an toàn trong production.

### 24.3. Gửi lại cookie từ jar tới URL HTTPS

```bash
curl -i \
  --cookie secure-cookies-lab.txt \
  'https://app.example.com/account'
```

`--cookie` với đường dẫn file yêu cầu cURL đọc cookie jar rồi chọn cookies theo URL, expiry, Secure và các quy tắc mà **cURL** hỗ trợ.

Nếu server muốn gia hạn cookie trong response, cập nhật jar bằng cả hai options:

```bash
curl -i \
  --cookie secure-cookies-lab.txt \
  --cookie-jar secure-cookies-lab.txt \
  'https://app.example.com/account'
```

### 24.4. Quan sát redirect và chặn redirect xuống HTTP

Trong một lab, `--location` yêu cầu cURL follow redirects. Chỉ cho phép redirects tới HTTPS:

```bash
curl -i --location \
  --max-redirs 5 \
  --proto-redir '=https' \
  --cookie secure-cookies-lab.txt \
  'https://app.example.com/account'
```

Option `--proto-redir '=https'` hạn chế các scheme được phép ở đích redirect cho phiên bản cURL hỗ trợ; nó **không thay việc xác minh host/URI mong muốn trước các request nhạy cảm**. Khi dùng `--location` với POST/307/308, cần tránh tự gửi lại body hoặc credentials tới host ngoài tin cậy.

### 24.5. Không dùng -k hoặc --insecure để “sửa” TLS

Một lệnh như:

```bash
# KHÔNG dùng trong kiểm thử bảo mật production:
curl --insecure 'https://app.example.com/account'
```

bỏ qua một phần quan trọng của TLS certificate validation. Việc nó trả status `200` không chứng minh đường truyền được xác thực an toàn. Hãy sửa certificate/trust store/hostname hoặc môi trường lab, thay vì tắt xác minh.

### 24.6. Cẩn trọng với verbose logs

```bash
curl -v --max-time 10 \
  --cookie secure-cookies-lab.txt \
  'https://app.example.com/account'
```

`-v` có thể in `Cookie`, `Set-Cookie` và `Authorization`, làm lộ SID. Nếu cần chia sẻ lỗi, chỉ giữ status, hostname, method, timing, blocked reason và headers đã được **redact**.

### 24.7. cURL khác browser

cURL không có mô hình CORS của trình duyệt và không nhất thiết áp dụng SameSite, third-party blocking, partitioning, HSTS history/localhost exceptions giống các browser. **cURL gửi được một cookie không bảo đảm Chrome/Safari/Firefox sẽ gửi cookie trong iframe hoặc fetch cross-origin tương ứng**.

Trên Windows PowerShell 5.1, dùng `curl.exe` nếu `curl` là alias khác; dấu `\` nối dòng ở ví dụ là cú pháp shell Unix.

## 25. Browser DevTools: xác định cookie Secure bị chặn ở bước nào

Với trình duyệt hiện đại, có thể dùng **Network** cùng **Application/Storage → Cookies** (tên UI tùy browser).

### 25.1. Quy trình 10 bước

1. Mở **Network** trước khi truy cập login; bật chế độ giữ log qua redirects nếu cần.
2. Chọn response chứa `Set-Cookie`; ghi nhận **Request URL** bắt đầu `https://` hay `http://`, status code và `Location`.
3. Kiểm tra cookie có `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`/`Expires` không.
4. Kiểm tra browser **đã chấp nhận cookie vào storage chưa**, có cảnh báo bị chặn do nguồn không bảo mật, SameSite=None thiếu Secure, prefix sai, expiry hoặc privacy policy không.
5. Trong cookie storage, kiểm tra Secure flag, scope, thời hạn và domain/host-only nếu UI cho biết.
6. Chọn request kế tiếp; xem URL scheme/host/path/port và **Cookie request header** thực tế đã được gửi chưa.
7. Nếu cookie thiếu, phân biệt **HTTP scheme không an toàn** với **Domain/Path, expiry, SameSite, partition, credentials mode** hoặc user settings.
8. Nếu cookie có mặt mà server trả `401`, kiểm tra SID/session TTL/rotation/revocation; nếu `403`, kiểm tra authorization.
9. Nếu có HTTPS edge, kiểm tra app response có mất Secure do proxy scheme misconfiguration không; xem chỉ dẫn HSTS/redirect.
10. Chỉ lưu log đã ẩn SID, password và token; tránh đưa screenshot chứa cookie value thật vào hệ thống không được bảo vệ.

### 25.2. Nhìn thấy Set-Cookie trong Network chưa có nghĩa browser đã lưu

Một response HTTP có thể hiển thị `Set-Cookie: sid=...; Secure` trong Network, nhưng browser từ chối cookie vì nguồn không bảo mật hoặc policy khác. Phải kiểm tra **blocked reason** và jar thực tế.

### 25.3. JavaScript đọc headers không xác minh được Secure

Ví dụ:

```javascript
const r = await fetch("/account", { credentials: "same-origin" });
console.log(r.headers.get("Set-Cookie")); // null theo browser Fetch
```

Header `Set-Cookie` bị lọc khỏi response headers cho JS, ngay cả khi browser đã lưu cookie hợp lệ. `document.cookie` cũng **không hiển thị cookie HttpOnly**, dù browser có thể gửi nó trong request. Dùng DevTools thay vì gỡ HttpOnly chỉ để quan sát.

### 25.4. HSTS có thể làm test HTTP không thực sự gửi HTTP

Nếu browser đã ghi nhớ HSTS hoặc preload cho hostname, việc nhập `http://app.example.com` có thể được **nâng cấp trước khi tạo HTTP request không an toàn**. Nếu bạn kiểm tra “cookie có gửi qua HTTP không” mà Network cho thấy HTTPS, đó không phải phép thử HTTP không bảo mật.

Thử behavior này trên môi trường lab/tên host kiểm soát được, **dùng cookie giả**, không cố loại HSTS hoặc gửi credential thật trên HTTP để kiểm thử.

## 26. Ma trận kiểm thử Secure cookie trong môi trường lab

Giả sử một server lab ở `https://app.example.com` đặt:

```http
Set-Cookie: __Host-sid=synthetic-test-token; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=300
```

Chỉ dùng **token giả không có quyền** cho thử nghiệm truyền tải. Kiểm thử theo các biến:

| Test | URL/ngữ cảnh | Kỳ vọng | Nếu khác kỳ vọng, kiểm tra |
|---|---|---|---|
| T1 | `https://app.example.com/account` | Cookie có thể được chọn | Browser store, thời hạn, Path, SameSite |
| T2 | `http://app.example.com/account` thật sự qua HTTP | Cookie Secure không được gửi | HSTS upgrade/localhost/UA policy |
| T3 | `https://api.example.com/account` | Không gửi cookie host-only của app | Domain scope |
| T4 | `https://app.example.com:8443/account` | Có thể gửi dù port khác | HTTPS/cookie không tách theo port |
| T5 | `https://app.example.com/docs` với `Path=/account` | Không gửi | Path-match |
| T6 | HTTPS sau khi cookie hết `Max-Age` | Không còn cookie này | Expiry/cookie refresh |
| T7 | Cross-origin fetch HTTPS, credentials omitted | Thường không gửi credentials của origin khác | Fetch credentials mode |
| T8 | Cross-origin fetch HTTPS, credentials include | Có thể gửi nếu scope/policy hợp lệ | CORS/SameSite/third-party policy |
| T9 | Browser JS gọi `document.cookie` | Không thấy SID HttpOnly | Đây là bảo vệ đúng |
| T10 | HTTPS session có SID nhưng `401` | Cookie có thể đã gửi, server không chấp nhận | Session validation/expiry |
| T11 | Response từ HTTP ngoài localhost cố set Secure | Có thể bị browser từ chối | Blocked reason/secure context |
| T12 | Redirect HTTPS → HTTP, request đích thực sự HTTP | Không kèm Secure cookie; dữ liệu khác có thể rủi ro | Redirect chain và HSTS |

**Không thực hiện T2/T11/T12 bằng credential thật**. Một bài test cố ý dùng HTTP có thể rò rỉ thông tin khác ngoài cookie, nên chỉ làm trong môi trường độc lập, có quyền và dùng dữ liệu tổng hợp.

### 26.1. Tiêu chí pass không phải lúc nào cũng là 200

T1 có thể nhận `401` nếu SID giả hoặc server chưa tạo session; phép thử vẫn hữu ích nếu bạn chỉ xác minh **browser có chọn/gửi cookie hay không**. Đánh giá status và cookie selection **riêng biệt**. Tương tự T2 có thể nhận redirect hoặc bị HSTS nâng cấp; kiểm tra scheme **trên request thật** trước khi kết luận.

### 26.2. Không dùng HTTPS với chứng chỉ bỏ xác minh

Một URL hiển thị `https://` chưa đủ làm phép thử security nếu client bỏ qua certificate validation. Môi trường lab tốt cần hostname, certificate chain/trust phù hợp. Đừng mặc định `--insecure` hoặc custom trust-all SSL context là cách thiết lập test tốt.

## 27. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| Production login có cookie nhưng HTTP vẫn nhận SID | Server phát cookie không có Secure | Kiểm tra Set-Cookie thực, HTTPS policy và proxy config |
| Backend sau proxy phát Set-Cookie thiếu Secure | App nhìn internal scheme HTTP | Cấu hình Secure bắt buộc, trusted proxy scheme |
| Browser chặn Secure cookie trên HTTP host | Nguồn không đủ an toàn | Dùng HTTPS/certificate hợp lệ; không tắt Secure |
| Localhost chạy được nhưng staging hostname HTTP không | Browser có ngoại lệ localhost | Mô phỏng staging bằng HTTPS |
| Cookie Secure không gửi HTTP sau login HTTPS | **Đúng** theo Secure policy | Không “sửa” bằng bỏ Secure |
| Cookie không gửi tới API subdomain HTTPS | Host-only cookie thuộc app | Cho API phát host-only cookie hoặc BFF/SSO phù hợp |
| HTTPS port khác vẫn nhận cookie | Cookie không phân tách theo port | Không dùng port làm trust boundary |
| Cookie có Secure, JS vẫn đọc được | Cookie không có HttpOnly | Phát SID với HttpOnly từ server |
| Cookie HttpOnly không hiện trong document.cookie | HttpOnly đang hoạt động | Xem Network/Storage |
| `SameSite=None` bị từ chối | Thiếu Secure hoặc privacy policy | Sửa flags, test browser policies |
| Cookie Secure trong iframe cross-site không gửi | SameSite/third-party/partition restrictions | Kiểm tra context và chính sách browser |
| `__Host-sid` bị chặn | Thiếu Secure/Path=/, có Domain hoặc nguồn không phù hợp | Đáp ứng prefix constraints |
| HTTPS redirect tới HTTP, mất SID | Secure không gửi trên HTTP | Không downgrade, giữ HTTPS |
| Có HTTPS nhưng certificate lỗi | TLS trust/hostname/chain sai | Sửa certificate, không bypass verification |
| HTTPS qua edge nhưng hop nội bộ plaintext | TLS termination không bảo vệ mọi hop | Đánh giá nội bộ, TLS/mTLS/segmentation |
| SID lộ trong CDN/access log | Proxy thấy Cookie sau giải mã TLS | Redact headers, bảo vệ logs |
| User A thấy data user B | Shared cache key/policy sai | `private`/`no-store`, authorization/CDN config |
| Cookie có mặt nhưng `401` | SID sai/hết hạn/đã revoke | Kiểm tra session store, expiry, rotation |
| Cookie có mặt nhưng `403` | Identity thiếu quyền resource | Kiểm tra authorization/tenant |
| API JavaScript báo lỗi CORS | CORS/credentials policy | Xem Network và response headers, không bỏ Secure |
| `431 Request Header Fields Too Large` | Header Cookie quá lớn | Giảm số lượng/kích thước cookie |
| `502`/`504` sau POST | Proxy/upstream issue, commit có thể xảy ra | Đối soát operation, idempotency |
| HSTS không nâng cấp lần đầu | Browser chưa biết chính sách | Cân nhắc preload và HTTPS redirect threat model |
| Xóa SID cookie không hết | Xóa sai Path/Domain/prefix | Xóa đúng scope; revoke ở server |
| cURL thành công nhưng browser không nhận Secure | Browser policies/localhost/CORS khác | Test user agent thực |

### 27.1. Quy trình chẩn đoán 12 bước

1. Xác định **URL đích thực**: `http` hay `https`, hostname, port, path.
2. Kiểm tra TLS certificate validation nếu dùng HTTPS.
3. Đọc **response Set-Cookie** gốc, không suy từ source code hay config.
4. Có `Secure` trong response? Cookie có prefix yêu cầu gì?
5. Response đến browser qua HTTPS hay HTTP? Browser có chặn Set-Cookie không?
6. Kiểm tra cookie jar: scope, expiry, Secure, HttpOnly, SameSite, partition.
7. Kiểm tra request tiếp theo có `Cookie` không, và request đã bị HSTS nâng cấp chưa?
8. Nếu reverse proxy, xem external scheme, trusted forwarded headers và end-to-end hop.
9. Nếu cross-origin, xét credentials mode, CORS, same-site/third-party policies.
10. Nếu đã gửi Cookie, kiểm tra session/token validation, expiry, revoke, authorization.
11. Nếu data sai/stale, kiểm tra Cache-Control/Vary/CDN cache key và headers logging.
12. Nếu lỗi vận chuyển/timeout, phân loại transport failure, gateway status và operation result trước retry.

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Thuộc tính `Secure` đi trong `Set-Cookie` hay `Cookie`?

*Đáp án:* `Secure` là thuộc tính trong response `Set-Cookie`. Request `Cookie` chỉ mang name/value phù hợp.

**Câu 2.** Cookie `sid=abc; Secure` có tự được gửi trên HTTP không bảo mật thông thường không?

*Đáp án:* Không. Browser tuân thủ chỉ gửi qua kênh được xem an toàn, thường HTTPS; có thể có ngoại lệ localhost tùy user agent.

**Câu 3.** `Secure` có tự mã hóa cookie trên ổ đĩa không?

*Đáp án:* Không. TLS bảo vệ dữ liệu trên kết nối, còn lưu trữ cần cơ chế bảo mật khác.

**Câu 4.** Cookie có Secure nhưng không HttpOnly, frontend JS có thể đọc `document.cookie` trong phạm vi cho phép không?

*Đáp án:* Có thể. Secure chỉ giới hạn kênh gửi; HttpOnly mới hạn chế JS đọc cookie.

**Câu 5.** Cookie có HttpOnly nhưng không Secure có được coi an toàn để truyền trên HTTP production không?

*Đáp án:* Không. HttpOnly không ngăn browser gửi cookie qua HTTP; cần Secure và HTTPS.

**Câu 6.** `Secure=false` có phải cách chuẩn tắt Secure không?

*Đáp án:* Không. Secure là flag dựa trên sự hiện diện attribute; muốn bỏ flag là bỏ attribute, nhưng không làm vậy với session production.

**Câu 7.** Cookie host-only của `app.example.com` có Secure có tự gửi tới `api.example.com` HTTPS không?

*Đáp án:* Không. HTTPS không bỏ qua host-only scope.

**Câu 8.** Cookie Secure host-only `app.example.com` có thể gửi tới HTTPS port 8443 cùng host không?

*Đáp án:* Có thể, vì cookie không dùng port làm boundary như origin; vẫn phải khớp các policy khác.

**Câu 9.** `SameSite=None` có thường cần `Secure` không?

*Đáp án:* Có trong browser hiện đại; nhưng vẫn có thể bị third-party/privacy policies chặn.

**Câu 10.** `__Host-sid` hợp lệ có được dùng `Domain=example.com` không?

*Đáp án:* Không với browser hỗ trợ prefix. Phải có Secure, Path=/, không Domain và được đặt từ secure origin thích hợp.

**Câu 11.** `__Secure-auth` có yêu cầu host-only không?

*Đáp án:* Không. Nó yêu cầu Secure/nguồn bảo mật, không cấm Domain hợp lệ.

**Câu 12.** Redirect từ HTTP sang HTTPS có làm request HTTP ban đầu tự an toàn không?

*Đáp án:* Không. Request ban đầu có thể bị quan sát/sửa; HSTS đã được học hoặc preload có thể giúp nâng cấp trước request.

**Câu 13.** HSTS có thay thế việc đặt Secure trên session cookie không?

*Đáp án:* Không. Hai cơ chế bổ sung nhau; HSTS quản lý chính sách HTTPS còn Secure quản lý việc browser gửi cookie.

**Câu 14.** HSTS `max-age` và Set-Cookie `Max-Age` có cùng ý nghĩa không?

*Đáp án:* Không. Một cái quy định thời hạn chính sách HSTS, cái kia thời hạn cookie.

**Câu 15.** Vì sao app sau load balancer HTTPS có thể phát cookie thiếu Secure?

*Đáp án:* Backend nhận HTTP nội bộ và suy scheme không bảo mật. Cần cấu hình cookie Secure và trusted proxy scheme đúng.

**Câu 16.** Có nên tin `X-Forwarded-Proto: https` từ bất kỳ client nào không?

*Đáp án:* Không. Chỉ tin khi giá trị được proxy tin cậy thiết lập và backend không nhận header spoofed trực tiếp.

**Câu 17.** Browser gửi cookie Secure qua HTTPS tới CDN, CDN có thể thấy SID không?

*Đáp án:* Có, tại điểm kết thúc TLS; cần bảo vệ proxy logs, edge config và hop đến backend.

**Câu 18.** Nếu TLS certificate không hợp lệ, dùng cURL `--insecure` có chứng minh HTTPS credential an toàn không?

*Đáp án:* Không. Certificate validation là phần quan trọng của bảo mật endpoint.

**Câu 19.** Cookie Secure có ngăn XSS phát request có quyền không?

*Đáp án:* Không. XSS trên origin có thể tạo request; cần phòng XSS và authorization/CSRF riêng.

**Câu 20.** Cookie Secure có tự ngăn CSRF không?

*Đáp án:* Không. Secure chỉ hạn chế kênh; CSRF liên quan ý định request và ambient credentials.

**Câu 21.** Có Cookie SID trong GET nhưng server trả `401`, có chắc Secure lỗi không?

*Đáp án:* Không. Server có thể từ chối SID hết hạn, đã revoke hoặc không hợp lệ.

**Câu 22.** `403` khi cookie đã gửi cho biết gì?

*Đáp án:* Caller không được phép thao tác theo chính sách server; cần kiểm tra authorization.

**Câu 23.** `response.headers.get("Set-Cookie")` trả null trong browser Fetch có chứng minh browser chưa lưu cookie không?

*Đáp án:* Không. Set-Cookie bị lọc khỏi frontend JS; cần kiểm tra DevTools Network/Storage.

**Câu 24.** HTTP/2 plaintext có tự đủ “secure” cho cookie chỉ vì là HTTP/2 không?

*Đáp án:* Không. Phiên bản HTTP không thay bảo mật kênh; cần HTTPS/TLS theo user agent policy.

**Câu 25.** HTTP/3 dùng QUIC có làm Secure cookie gắn với một connection ID không?

*Đáp án:* Không. Cookie jar và chính sách URL/kênh quyết định cookie, không phải QUIC connection ID.

**Câu 26.** `Cache-Control: no-store` có phải thuộc tính cookie Secure không?

*Đáp án:* Không. Nó là HTTP caching directive; Secure là Set-Cookie attribute, hai lớp khác nhau.

**Câu 27.** Cookie Secure bị cURL gửi được trong lab, có đủ chứng minh browser production cũng gửi không?

*Đáp án:* Không. Browser có policy SameSite, HSTS, third-party/partitioning và localhost rules riêng.

**Câu 28.** POST qua HTTPS timeout sau khi server tạo đơn, retry cùng Secure cookie có bảo đảm không trùng đơn không?

*Đáp án:* Không. Cookie là context caller; cần đối soát operation/idempotency key theo API contract.

## 29. Ghi nhớ để áp dụng

**`Secure` trong `Set-Cookie` yêu cầu browser chỉ gửi cookie trên kênh được xem an toàn, thường HTTPS.** Nó là thuộc tính **chiều response**; request `Cookie` chỉ mang `name=value`, không mang `Secure` hoặc các thuộc tính khác. Cookie có Secure vẫn cần khớp Domain/host-only, Path, expiry, SameSite, partition/credentials mode và browser policy.

**`Secure` không bằng TLS, không bằng HttpOnly và không bằng authentication.** HTTPS/TLS bảo vệ kết nối; Secure hạn chế cookie không lọt vào request HTTP; HttpOnly hạn chế JavaScript đọc cookie; SameSite/CSRF controls hạn chế ngữ cảnh gửi hành động; server xác thực SID/token, expiry/revocation và quyền. Session có Secure vẫn có thể bị lộ nếu log/CDN/server xử lý sai.

**Đừng dùng HTTP redirect để “bù” cho thiếu HTTPS ở bước đầu.** Cần HTTPS mặc định, certificate validation, HSTS khi thích hợp, tránh downgrade và cấu hình reverse proxy để backend phát Secure cookie đúng. Browser có thể có ngoại lệ localhost; kiểm thử trên hostname/HTTPS production-like, không sửa lỗi bằng cách bỏ Secure.

Khi gặp lỗi, lần theo **request URL/scheme → TLS/redirect → response Set-Cookie → cookie jar/blocked reason → request Cookie → server session validation → status/body**, đồng thời xét CORS, cache, proxy và lỗi transport. HTTP/1.1, HTTP/2, HTTP/3 khác framing/connection, **không thay thế ngữ nghĩa Secure cookie hoặc quyền ứng dụng**.

### Tài liệu chuẩn và nguồn tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie scope, Secure attribute, lưu/chọn cookie và hạn chế bảo mật.
- [RFC 6265 — mục 4.1.2.5 The Secure Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-4.1.2.5): ngữ nghĩa Secure trên cookie.
- [RFC 6265 — mục 8.6 Weak Integrity](https://www.rfc-editor.org/rfc/rfc6265.html#section-8.6): giới hạn bảo vệ integrity của cơ chế cookie.
- [RFC 6797 — HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797.html): nâng cấp HTTPS theo chính sách user agent.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): method, status, redirect, URL và HTTPS.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, no-store, private và shared cache.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Secure, HttpOnly, SameSite, prefix, localhost behavior.
- [MDN — HTTP Strict Transport Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): HSTS, max-age, includeSubDomains và browser behavior.
- [MDN — Secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts): ngữ cảnh bảo mật và ngoại lệ môi trường phát triển.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS và forbidden response headers.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): bảo vệ SID, Secure/HttpOnly, timeout và revocation.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): cấu hình và xác thực TLS.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF protection cho cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) và [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): các phiên bản giao thức có cùng HTTP cookie semantics.
