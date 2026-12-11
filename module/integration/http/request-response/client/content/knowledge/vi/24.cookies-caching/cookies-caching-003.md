# Phạm vi domain, path, secure và thời hạn cookie

## 1. Vì sao HTTP client cần hiểu phạm vi và vòng đời cookie?

Một dịch vụ tích hợp gọi hai API của đối tác: `https://auth.partner.example.invalid/login` để thiết lập phiên và `https://api.partner.example.invalid/orders` để lấy đơn hàng. API đăng nhập trả `Set-Cookie`; các lời gọi sau có thể yêu cầu `Cookie` chứa mã phiên.

Trong ví dụ đơn giản, lập trình viên đọc `Set-Cookie` từ response đầu rồi gắn nguyên chuỗi lên mọi request tiếp theo. Cách làm đó có thể sai ở nhiều tầng:

- Cookie thuộc **một host** nhưng bị gửi sang **host khác**, gây rò credential.
- Cookie có `Path=/account` nhưng bị gửi tới `/admin` hoặc một endpoint không liên quan.
- Cookie đánh dấu `Secure` bị gửi qua HTTP plaintext.
- Cookie đã hết hạn hoặc bị xóa nhưng HTTP client vẫn tiếp tục replay.
- Hai user/tenant dùng chung một cookie jar toàn JVM và vô tình sử dụng phiên của nhau.
- Interceptor nhầm response `Set-Cookie` với request `Cookie`, đưa cả `HttpOnly; Path=/` vào request.
- Caching hoặc retry giữ trạng thái phiên cũ dù server đã thay đổi token.

Cookie là cơ chế **HTTP state management**: server đưa hướng dẫn lưu cookie bằng `Set-Cookie`, user agent hoặc HTTP client chọn chấp nhận/lưu và gắn cặp `name=value` phù hợp vào `Cookie` ở những request sau. Phạm vi domain/path/secure/expiry quyết định **khi nào cookie đủ điều kiện được gửi**, nhưng không tự xác định toàn bộ quyền nghiệp vụ.

Bài học thuộc chương **Cookie và cache**, module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Theo phạm vi module, ta xây dựng HTTP client tin cậy để tích hợp dịch vụ: URI, header, method và response, xác thực, timeout, retry, pooling, quan sát và kiểm thử trường hợp mạng bất thường. Trọng tâm của bài là **phạm vi Domain, Path, Secure và thời hạn cookie**, với ví dụ JDK HttpClient, Spring RestClient/WebClient và Apache HttpClient 5. Phần cache được đưa vào để phân biệt rõ **cookie state** với **HTTP representation cache**, không biến bài thành một chương caching độc lập.

### Kết quả học tập

Sau khi học, bạn có thể:

1. Phân biệt `Set-Cookie` response header, `Cookie` request header, cookie jar và HTTP cache.
2. Giải thích host-only cookie, `Domain` cookie, subdomain matching, public suffix và rủi ro chia sẻ cookie giữa các origins.
3. Tính được `default-path` và đánh giá `path-match`, bao gồm các đường dẫn chỉ khác tiền tố.
4. Hiểu `Secure`, `HttpOnly`, `SameSite`, `__Host-`, `__Secure-`, `Partitioned` và giới hạn của các thuộc tính này.
5. Xử lý `Max-Age`, `Expires`, session cookies, expiry, deletion và trường hợp token đã bị server thu hồi trước thời hạn.
6. Cấu hình JDK `CookieManager` theo từng identity, Apache `CookieStore` và các API cookie tường minh của RestClient/WebClient.
7. Tránh cookie leakage qua redirect, proxy, default cookies, cross-tenant jar và unsafe logging.
8. Viết kiểm thử kiểm tra phạm vi, expiry, deletion, host/path matching và khác biệt giữa browser với Java HTTP client.

**Phiên bản định hướng:** Java 17; Spring Framework 6.2+ / Spring Boot 3.x; Apache HttpClient 5.x. `RestClient.cookie(...)` có từ Spring Framework 6.2; nếu dự án dùng 6.1, dùng API headers/transport tương thích. Cookie behavior thực tế phụ thuộc HTTP client backend, cookie policy và version; **đừng giả định Java tự tuân mọi mặc định mới của trình duyệt**.

**Nguồn chuẩn:** RFC 6265 (HTTP State Management Mechanism) vẫn là RFC nền tảng; `draft-ietf-httpbis-rfc6265bis` cập nhật những quy tắc hiện đại và còn là Internet-Draft ở thời điểm tài liệu được soạn. Đối với `SameSite`, cookie name prefixes và partitioning, kiểm thêm tài liệu browser hiện hành và implementation thực tế.

## 2. Vòng đời cookie trên một HTTP connection

```mermaid
sequenceDiagram
    participant App as Business client
    participant Jar as Cookie jar / policy
    participant AS as Auth API
    participant RS as Protected API
    App->>AS: POST /session/login (credentials)
    AS-->>App: 200 + Set-Cookie: SID=abc; Path=/; Secure; HttpOnly; Max-Age=900
    App->>Jar: Parse + validate + store cookie
    App->>Jar: Query cookies for next URI
    Jar-->>App: SID=abc if host/path/Secure/expiry allow
    App->>RS: GET /orders + Cookie: SID=abc
    RS-->>App: 200 JSON or 401
    Note over App,Jar: Expiry/logout may invalidate stored cookie
```

Sơ đồ chỉ minh họa **vòng đời logic**; `Set-Cookie` do server phát và cookie jar xử lý theo API HTTP client. Nếu hai APIs ở **khác host**, một cookie host-only được set từ `auth.partner.example.invalid` **không tự được gửi** sang `api.partner.example.invalid`. Để qua hai host, phải có hợp đồng chia sẻ Domain phù hợp, hoặc **đăng nhập/ủy quyền từng API bằng phương thức khác**; không tự mở rộng cookie scope.

### 2.1. Cookie không gắn với một TCP socket

Cookie nằm ở tầng HTTP **request/response**, không phải TLS session hoặc connection. Client có thể:

- Gửi cùng cookie trong nhiều requests trên một HTTP/1.1 keep-alive connection.
- Gửi cookie trên nhiều HTTP/2 streams của cùng connection.
- Dùng cookie khác nhau theo user trên cùng pool connection nếu request context/store được cô lập đúng.
- Không gửi cookie ngay cả khi đang reuse TLS connection cũ, nếu path/expiry/policy không khớp.

**Kết luận:** cookie jar là **state cấp client/identity**, connection pool là **tài nguyên mạng**. Chúng không thay thế nhau. Không dùng “một pool duy nhất” làm chứng cứ cookie đã được cách ly giữa user A và user B.

## 3. Cú pháp Set-Cookie so với Cookie

Response dùng `Set-Cookie`, mỗi cookie thường một header riêng:

```http
HTTP/1.1 200 OK
Set-Cookie: SID=abc123; Path=/api; Secure; HttpOnly; SameSite=Lax; Max-Age=900
Set-Cookie: LANG=vi; Path=/; Secure; Max-Age=2592000
Content-Type: application/json
```

Request sau dùng `Cookie` chỉ chứa cặp name/value, không gửi lại attributes:

```http
GET /api/orders HTTP/1.1
Host: api.partner.example.invalid
Cookie: SID=abc123; LANG=vi
Accept: application/json
```

| Header | Bên phát | Nội dung | Chức năng |
|---|---|---|---|
| `Set-Cookie` | HTTP server → client | `name=value` và attributes như Domain/Path/Secure/Max-Age | Đề nghị client tạo/sửa/xóa cookie |
| `Cookie` | HTTP client → server | Các cookie-pairs `name=value` có hiệu lực | Gửi lại state phù hợp với request |
| `Cache-Control` | Request hoặc response | Cache directives như `no-store`/`private` | Điều khiển cache representation; không phải cookie jar |

**Không** sao chép nguyên value của `Set-Cookie` sang request `Cookie`:

```text
SAI request:
Cookie: SID=abc123; Path=/api; Secure; HttpOnly; Max-Age=900

ĐÚNG request:
Cookie: SID=abc123
```

Phía nhận request có thể hiểu những token `Path`/`Max-Age` ở ví dụ sai thành **tên cookie khác**, gây lỗi hoặc làm lộ trạng thái bất ngờ.

### 3.1. Nhiều Set-Cookie không phải một danh sách phân cách dấu phẩy

Hai dòng `Set-Cookie` cần được giữ riêng. `Expires` có dấu phẩy trong HTTP-date, vì vậy **không** nối nhiều Set-Cookie bằng dấu phẩy rồi split theo `,`:

```http
Set-Cookie: A=one; Path=/; HttpOnly
Set-Cookie: B=two; Expires=Wed, 21 Oct 2015 07:28:00 GMT; Path=/
```

HTTP generic `getFirst(...)` có thể bỏ mất dòng thứ hai. Dùng `headers.allValues("Set-Cookie")` của JDK, `HttpHeaders.get(HttpHeaders.SET_COOKIE)` và API parser/response cookies phù hợp.

### 3.2. Thuộc tính không xuất hiện trong Cookie request

Cookie request thường không có `Domain`, `Path`, `Secure`, `Expires`. Những giá trị đó nằm **ở cookie jar**. Nếu chỉ nhìn `Cookie: SID=abc` trên server, bạn không biết cookie gốc được set ở Path nào hoặc host-only hay domain cookie; server phải coi Cookie header là **dữ liệu client kiểm soát**, luôn validate session/authorization ở backend.

### 3.3. Giá trị cookie là dữ liệu nhạy cảm

Cookie chứa session ID là **bearer credential**. Người cầm cookie có thể có quyền như session owner nếu server không có ràng buộc bổ sung. Không log raw `Cookie`/`Set-Cookie`, không để vào URL query, exception, metrics label, trace headers hoặc console debug.

## 4. Domain: host-only cookie và domain cookie

`Domain` trả lời câu hỏi **cookie có thể được gửi tới những hostname nào**.

Giả sử response đến từ:

```text
https://api.partner.example.invalid/session
```

### 4.1. Không có Domain: host-only

```http
Set-Cookie: SID=hostOnly; Path=/; Secure; HttpOnly
```

Client gắn cookie với **host chính xác** `api.partner.example.invalid`, không tự gửi sang `auth.partner.example.invalid`, `cdn.partner.example.invalid` hoặc `partner.example.invalid`. Host-only cookie thường là lựa chọn bảo mật tốt nếu chỉ một hostname cần session.

### 4.2. Có Domain: host và các subdomains

```http
Set-Cookie: SID=shared; Domain=partner.example.invalid; Path=/; Secure; HttpOnly
```

Nếu header này được nhận từ một host là `api.partner.example.invalid`, `Domain` là parent domain hợp lệ. Cookie có thể được gửi tới:

- `partner.example.invalid`.
- `api.partner.example.invalid`.
- `auth.partner.example.invalid`.
- `foo.bar.partner.example.invalid`.

Điều này **mở rộng bề mặt rủi ro**: mọi subdomain liên quan có thể nhận cookie ở những requests phù hợp, và một subdomain yếu có thể ảnh hưởng cookie scope nếu cookie name/attributes không được thiết kế tốt.

**Nếu API không cần chia sẻ qua subdomains, hãy bỏ `Domain`** thay vì dùng `Domain=partner.example.invalid` theo thói quen.

### 4.3. Domain=host hiện tại vẫn khác host-only

Cần phân biệt:

```http
Set-Cookie: A=1; Path=/
Set-Cookie: B=2; Domain=api.partner.example.invalid; Path=/
```

`A` host-only chỉ gắn với `api.partner.example.invalid`. `B` có Domain=host hiện tại, nên là **domain cookie** và theo mô hình RFC có thể khớp cả những subdomains của `api.partner.example.invalid`. Hai cookie không cùng security scope dù Domain string của B trùng hostname set.

### 4.4. Dấu chấm đầu Domain không còn là cờ bảo mật

`Domain=.partner.example.invalid` và `Domain=partner.example.invalid` có ý nghĩa tương đương ở modern browser behavior; leading dot bị bỏ qua. Đừng dựa vào dấu `.` đầu chuỗi để bật/tắt subdomain sharing.

### 4.5. Domain không thể trỏ sang một domain không liên quan

Nếu server `api.partner.example.invalid` gửi:

```http
Set-Cookie: SID=wrong; Domain=attacker.example.invalid; Path=/
```

Một user agent phù hợp phải **từ chối** vì domain không phải exact host hoặc parent domain hợp lệ. Tương tự, một hostname không được set cookie cho `com`, `co.uk` hoặc những **public suffixes** tương ứng trong browser policy. Đừng kỳ vọng một Java cookie library legacy có toàn bộ public suffix protections như browser mới; kiểm chính implementation.

### 4.6. Domain không có port

Cookie scope không chứa TCP port. Ví dụ `https://api.partner.example.invalid:443` và `https://api.partner.example.invalid:8443` có thể nhận **cùng cookie**, nếu hostname/path/Secure/expiry khớp. Vì vậy cookie **không tương đương web origin** (origin gồm scheme, host, port).

Một management API chạy port 8443 trên cùng host có thể nhận cookie vốn dành cho API port 443. Không dùng `Path` hoặc `Secure` để bù cho sự thiếu cách ly theo port: dùng hostname khác, auth token riêng, backend permissions và network controls.

## 5. Domain matching: những trường hợp minh họa

Cookie được set từ `https://api.partner.example.invalid/login`, giả sử `Path=/`, `Secure`, còn hạn và không xét SameSite:

| Set-Cookie Domain | Request hostname | Gửi cookie? | Vì sao |
|---|---|---|---|
| Không khai báo | `api.partner.example.invalid` | Có | Host-only exact match |
| Không khai báo | `auth.partner.example.invalid` | Không | Sibling subdomain |
| Không khai báo | `v2.api.partner.example.invalid` | Không | Host-only không bao phủ subdomain |
| `partner.example.invalid` | `api.partner.example.invalid` | Có | Domain suffix có label boundary |
| `partner.example.invalid` | `auth.partner.example.invalid` | Có | Cùng parent domain |
| `partner.example.invalid` | `partner.example.invalid` | Có | Exact domain match |
| `partner.example.invalid` | `notpartner.example.invalid` | Không | Không khớp label boundary |
| `api.partner.example.invalid` | `v2.api.partner.example.invalid` | Có | Domain cookie của host hiện tại bao phủ subdomain |
| `other.example.invalid` | Bất kỳ request | Không | Bị từ chối ngay khi set từ API host |
| `invalid`/public suffix theo deployment | Bất kỳ request | Không theo browser-style public-suffix policy | Không được thiết lập cho arbitrary suffix |

### 5.1. Suffix matching bắt buộc có ranh giới label

Chống mẫu:

```java
// Không dùng kiểu check này làm bộ lọc domain cookie:
if (candidateHost.endsWith("partner.example.invalid")) {
    // ... có thể nhận cả notpartner.example.invalid
}
```

Khi cần kiểm host/domain theo policy, phải kiểm **exact equality** hoặc phần suffix được ngăn bởi dấu chấm:

```java
static boolean domainMatches(
        String host, String domain) {
    return host.equals(domain)
        || host.endsWith("." + domain);
}
```

Method chỉ minh họa **so khớp suffix cho hostname ASCII canonical đã kiểm**, **không phải** cookie engine production: còn IDNA, leading dot, PSL, IP literals, host-only flag, parser và security policy. Đừng cấp quyền authentication chỉ dựa vào helper này.

### 5.2. Canonical hostname/IDN

Hostname Unicode, chữ hoa, trailing dot và các dấu chấm biến thể cần được chuẩn hóa nhất quán giữa URI parser, DNS resolver và cookie store. Trong browser, IDNA/punycode, PSL và site computation tương tác với cookie rules. Trong backend, **chủ động allowlist partner hostname đã canonicalize** thay vì tin arbitrary Set-Cookie Domain do server không tin cậy phát.

### 5.3. IP literal và localhost không phải domain chia sẻ tùy ý

Địa chỉ `127.0.0.1`, `[::1]` hay IP public literals không có cấu trúc DNS parent/subdomain như `api.example.com`. Không thiết kế `Domain` để chia sẻ cookie qua IP ranges. Trên production, dùng HTTPS DNS hostname có kiểm chứng; các ngoại lệ localhost của browser trong môi trường phát triển không được mặc nhiên áp cho server-side HTTP libraries.

## 6. Path: cookie được gửi cho đường dẫn nào?

`Path` quyết định phạm vi gửi theo **request path**, chứ không xác thực quyền truy cập vào resource.

Ví dụ:

```http
Set-Cookie: SESSION=abc; Path=/api/v1; Secure; HttpOnly
```

Theo quy tắc RFC, cookie này đủ điều kiện được gửi tới:

- `/api/v1` — exact match.
- `/api/v1/orders` — bắt đầu bằng cookie Path và ký tự kế tiếp là `/`.
- `/api/v1/orders/42` — cùng nhánh path.

Nó **không** khớp:

- `/api/v10` — `/api/v1` chỉ là tiền tố ký tự, sau đó là `0`.
- `/api/v1beta` — sau `/api/v1` là chữ `b`, không phải `/`.
- `/api/v2` hoặc `/` — không thuộc đường dẫn.

### 6.1. Path matching theo RFC

Cho cookie-path `C` và request-path `R`, điều kiện path-match khi:

1. `R` và `C` giống hệt; hoặc
2. `C` là tiền tố của `R` và ký tự cuối của `C` là `/`; hoặc
3. `C` là tiền tố của `R` và ký tự tiếp theo sau `C` trong `R` là `/`.

| Cookie `Path` | Request path | Khớp? |
|---|---|---|
| `/api` | `/api` | Có |
| `/api` | `/api/orders` | Có |
| `/api` | `/apis` | Không |
| `/api` | `/api-v2` | Không |
| `/api/` | `/api/orders` | Có |
| `/api/` | `/api` | Không |
| `/` | `/anything` | Có |
| `/orders` | `/orders/42` | Có |
| `/orders` | `/orders42` | Không |

### 6.2. Java helper để học path-match

```java
static boolean pathMatches(
        String cookiePath, String requestPath) {

    if (requestPath.equals(cookiePath)) {
        return true;
    }

    if (!requestPath.startsWith(cookiePath)) {
        return false;
    }

    if (cookiePath.endsWith("/")) {
        return true;
    }

    return requestPath.length() > cookiePath.length()
        && requestPath.charAt(cookiePath.length()) == '/';
}
```

Helper giả định cookie path hợp lệ đã được parser chuẩn hóa theo thuật toán cookie, request path ở dạng phù hợp. Nó **không** phải parser full RFC, không giải quyết percent-encoding, Unicode normalization hoặc path sau proxy rewrite. Dùng cookie library hoặc browser tests cho security-critical behavior.

### 6.3. Path không phải ranh giới bảo mật

Một cookie có `Path=/api/private` không ngăn JavaScript trên cùng host hoặc một ứng dụng khác tại path khác tạo HTTP request tới `/api/private`; browser có thể tự gửi cookie theo request đó. Một server trên cùng host còn có thể đặt cookie cùng tên với Path khác.

**Không** phân quyền tenant/user dựa vào cookie Path. Phân tách identity, backend authorization, host boundary, HttpOnly/SameSite/CSRF protection và server session checks.

## 7. Khi thiếu Path, default-path được chọn ra sao?

Không khai báo `Path` **không có nghĩa Path=/**. Theo thuật toán RFC 6265:

1. Nếu request path rỗng hoặc ký tự đầu không phải `/`, default là `/`.
2. Nếu request path có không quá một dấu `/`, default là `/`.
3. Nếu có nhiều dấu `/`, default là chuỗi từ đầu tới **trước dấu `/` cuối cùng**.

| URL nhận Set-Cookie | Default cookie Path |
|---|---|
| `https://api.partner.example.invalid` | `/` |
| `https://api.partner.example.invalid/login` | `/` |
| `https://api.partner.example.invalid/user/login` | `/user` |
| `https://api.partner.example.invalid/docs/Web/HTTP/index.html` | `/docs/Web/HTTP` |
| `https://api.partner.example.invalid/account/` | `/account` |
| `https://api.partner.example.invalid/a/b/c` | `/a/b` |

Ví dụ:

```http
POST /account/session HTTP/1.1
Host: api.partner.example.invalid

HTTP/1.1 200 OK
Set-Cookie: SID=abc; Secure; HttpOnly
```

Cookie này có default `Path=/account`, nên **không** tự gửi tới `GET /orders`. Nếu ý định là host-wide session, server nên set `Path=/` **tường minh**.

### 7.1. Path không hợp lệ cũng có thể dẫn tới default-path

Một `Path` không bắt đầu bằng `/` thường không được dùng như path hợp lệ và user agent áp default-path theo cookie parsing rules. Không dựa vào một giá trị `Path=account` thiếu slash để giới hạn session; kiểm actual parsed Cookie object/test.

### 7.2. Reverse proxy và context path

Nếu public URL là `/gateway/api/login` nhưng ứng dụng backend thấy `/api/login` sau rewrite, server phải xác định cookie Path **tương thích với URL mà client thực sự gọi**. Cookie jar so khớp **request URL ở phía client**, không so khớp đường dẫn nội bộ sau reverse proxy.

Một cookie set `Path=/api` có thể không xuất hiện trong request `/gateway/api/orders`, dẫn tới 401 lặp dù token/cookie còn hạn.

## 8. Secure: chỉ gửi cookie qua kênh được coi là an toàn

`Secure` là flag **hạn chế gửi cookie qua transport không an toàn**, thông thường chỉ HTTPS:

```http
Set-Cookie: SID=abc; Path=/; Secure; HttpOnly; Max-Age=900
```

| Request URL | Cookie `Secure`? | Có thể được gửi? |
|---|---|---|
| `https://api.partner.example.invalid/orders` | Có | Có nếu host/path/expiry khớp |
| `http://api.partner.example.invalid/orders` | Có | Không theo chính sách secure-cookie tiêu chuẩn |
| `https://api.partner.example.invalid/orders` | Không | Có thể, nhưng cookie nhạy cảm có nguy cơ bị lộ trên HTTP khác |
| `http://localhost/...` | Có | Một số browsers có ngoại lệ localhost; không áp mặc định cho Java clients |

**Secure không đồng nghĩa HttpOnly.** Một cookie Secure vẫn có thể truy cập qua `document.cookie` nếu không có HttpOnly và được script phép truy cập. Secure cũng không mã hóa cookie khi lưu ở disk/cache hoặc bảo vệ khỏi mã độc trong process.

### 8.1. HTTPS là điều kiện cần, không đủ

Client còn phải:

- Xác minh certificate trust path và **TLS hostname**.
- Không dùng trust-all hoặc `NoopHostnameVerifier`.
- Không follow redirect HTTPS → HTTP mang cookie/Authorization.
- Không dùng defaultCookie trên client có thể gọi arbitrary hosts.
- Hạn chế proxy TLS termination nếu trust boundary không được phê duyệt.
- Không log request Cookie/response Set-Cookie.
- Ngăn cookie của host A tới host B, kể cả đều HTTPS.

### 8.2. Secure cookie và hostname khác port

`Secure` dựa trên bảo mật kết nối, không cố định port `443`. Một HTTPS endpoint trên `:8443` vẫn có thể nhận cookie, vì port không thuộc cookie Domain/Path scope. Do đó dùng host riêng nếu cần tách admin/caller contexts.

### 8.3. Đừng copy cookie Secure sang HTTP request bằng tay

`RestClient.cookie("SID", value)` hoặc `WebClient.cookie("SID", value)` **gửi theo chỉ thị code**. Nếu adapter tự truyền cookie value từ store lên HTTP URI, nó có thể **bỏ qua Secure/path/expiry** bởi vì code đã quyết định gửi; API `.cookie` không đồng nghĩa một browser cookie policy engine.

Bắt buộc kiểm destination URL/scheme/host và cookie metadata trước khi gắn thủ công. Tốt nhất dùng cookie jar/policy đã được kiểm thử hoặc **không dùng cookie auth** nếu upstream có token/OAuth thay thế.

## 9. HttpOnly, SameSite và các prefix bảo mật

Ngoài bốn thuộc tính chính của bài, thường thấy:

| Thuộc tính | Vai trò | Điều nó **không** làm |
|---|---|---|
| `HttpOnly` | Ngăn JavaScript `document.cookie` đọc cookie trong browser | Không ngăn browser gửi cookie với `fetch`/XHR; Java server process vẫn có thể truy cập cookie data |
| `SameSite=Strict` | Giảm gửi cookie trong cross-site contexts | Không thay CSRF token/Origin checks khi cần |
| `SameSite=Lax` | Cho phép một số top-level navigations, hạn chế nhiều cross-site requests | Không phải bắt buộc mọi Java HTTP client sẽ thực thi |
| `SameSite=None; Secure` | Cho phép cross-site cookie theo browser rules (nếu được hỗ trợ/chính sách third-party permits) | Không vượt qua browser third-party cookie blocking |
| `__Secure-` prefix | Browser hỗ trợ đòi Secure và origin an toàn khi set | Không ép domain/path host-only |
| `__Host-` prefix | Browser hỗ trợ đòi Secure, **không Domain**, **Path=/** | Không thay auth/CSRF prevention |
| `__Http-` prefix | Browser hỗ trợ đòi Secure + HttpOnly | Không bảo vệ Java client tự viết bỏ qua prefix rules |
| `Partitioned` | Partitioned cookie storage ở browsers hỗ trợ (CHIPS), đòi Secure | Không phải một HTTP client server-side mặc nhiên hỗ trợ partition key |

### 9.1. SameSite là ngữ cảnh browser, không chỉ đích URL

Browser đánh giá request theo **site của top-level browsing context**, nguồn request, loại navigation/method và schemeful same-site computation. Một Java background worker không có top-level browsing context chuẩn như browser, nên `java.net.CookieManager` hoặc Apache CookieStore **không nhất thiết áp các chính sách SameSite mới**.

Không được kết luận “server-side RestClient không gửi cookie vì SameSite=Strict” khi bạn đang gọi trực tiếp `.cookie(...)`. Để kiểm tra CSRF, phải kiểm **browser thật hoặc browser automation** phù hợp policy, không chỉ JDK cookie jar.

### 9.2. Ví dụ __Host- cookie host-only

```http
Set-Cookie: __Host-SESSION=abc; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
```

`__Host-` yêu cầu **không có `Domain`**, `Path=/` và `Secure` với secure origin ở browsers hỗ trợ. Đây là lựa chọn phù hợp cho host-wide session không cần subdomains. Một cookie prefix đúng **không ngăn** server side lộ session nếu ứng dụng có XSS không được khắc phục, session fixation hoặc thiếu authorization.

### 9.3. Prefix không được thực thi chỉ bởi cái tên

Nếu backend Java tự set `__Host-SESSION` nhưng lại gắn `Domain=partner.example.invalid`, browser hỗ trợ sẽ từ chối cookie. Một custom Java jar hoặc đơn vị test không hiểu prefixes có thể lưu nó sai. **Không** xem “tên cookie có __Host-” là proof an toàn nếu chính client/parser không áp các ràng buộc ấy.

## 10. Max-Age, Expires và session cookie

`Max-Age` (số giây) và `Expires` (HTTP-date) quyết định **tuổi thọ cookie ở phía user agent**, không phải thời gian tối đa server buộc phải chấp nhận session ID.

### 10.1. Max-Age là thời lượng

```http
Set-Cookie: SID=abc; Path=/; Secure; HttpOnly; Max-Age=900
```

Cookie có `Max-Age=900` đủ điều kiện tồn tại tối đa khoảng **15 phút** từ thời điểm tiếp nhận theo chính sách client. Nó có thể bị xóa sớm hơn vì eviction, privacy policy hoặc store reset.

- `Max-Age=3600`: thời lượng tương đối 1 giờ.
- `Max-Age=0`: hết hạn ngay, thường dùng **xóa cookie**.
- `Max-Age=-1` hoặc một giá trị âm hợp lệ: xóa ngay theo cookie semantics.
- `Max-Age` không hợp lệ: parsing/precedence theo implementation/spec; **đừng tự chuyển thành vô hạn**.

### 10.2. Expires là thời điểm tuyệt đối

```http
Set-Cookie: SID=abc; Expires=Wed, 21 Oct 2015 07:28:00 GMT; Path=/
```

Ví dụ ngày năm 2015 đã qua, minh họa cookie **hết hạn**. HTTP-date cần đúng format/weekday; server clocks có thể lệch so với client. Một số browsers có logic điều chỉnh clock skew dựa trên `Date` response header, nhưng không phải mọi Java library làm giống vậy.

### 10.3. Nếu có cả hai: Max-Age ưu tiên

```http
Set-Cookie: SID=abc; Max-Age=900; Expires=Wed, 21 Oct 2015 07:28:00 GMT; Path=/; Secure
```

Theo quy tắc RFC 6265 và browser hiện đại, `Max-Age=900` **được ưu tiên**; `Expires` ở quá khứ không thắng khi `Max-Age` hợp lệ. Dùng Max-Age như nguồn chân lý về TTL ở server khi có thể, và thêm Expires chỉ để tương thích legacy clients.

### 10.4. Không có Max-Age và Expires: session cookie

```http
Set-Cookie: SID=abc; Path=/; Secure; HttpOnly
```

Đây là **session cookie**. Browser có thể xóa khi session kết thúc; nhưng nhiều browsers có tính năng session restore khiến session cookie tồn tại qua việc đóng/mở trình duyệt theo hành vi riêng. JDK/Apache in-memory cookie jar có thể mất state khi JVM/client bị hủy; persistent CookieStore tùy app quyết định.

Không xây chính sách bảo mật dựa vào việc “đóng tab sẽ xóa cookie” hoặc “restart JVM chắc chắn logout mọi users”. Server cần TTL/revocation/rotation của session ID độc lập.

### 10.5. Cookie bị evict trước thời hạn

RFC cho phép user agent loại cookie trước khi hết thời gian sống vì giới hạn số cookie, kích thước, memory pressure hoặc privacy. `Expires`/`Max-Age` chỉ nói **thời hạn tối đa user agent định giữ**, không bảo đảm cookie tồn tại đủ thời gian đó.

## 11. Xóa cookie đúng scope: name, Domain và Path

Để xóa một cookie ở phía browser, server thường gửi cùng tên và **Domain/Path tương ứng** với cookie đã lưu, cùng `Max-Age=0`:

```http
Set-Cookie: SID=; Path=/api; Secure; HttpOnly; Max-Age=0
```

Nếu cookie ban đầu được set với `Path=/api` nhưng logout trả `Path=/`, browser có thể xóa **một entry khác**. Request tới `/api/orders` vẫn có thể gửi SID cũ.

Ví dụ khi session cookie là host-only:

```http
Set-Cookie: __Host-SESSION=; Path=/; Secure; HttpOnly; Max-Age=0
```

Với domain cookie, xóa bằng domain scope theo policy tương ứng:

```http
Set-Cookie: SESSION=; Domain=partner.example.invalid; Path=/; Secure; Max-Age=0
```

Không đổi giá trị Domain/Path một cách tùy tiện giữa create và delete. Trong cookie stores mới, partition key và các constraints bổ sung cũng ảnh hưởng identity/expiry behavior. Ứng dụng cần **server-side invalidation** của session token khi logout/revocation; gửi expired cookie không đủ nếu token đã bị sao chép sang client khác.

### 11.1. Nhiều cookie cùng tên và Path khác

Ví dụ jar có:

```text
SID=one; Path=/
SID=two; Path=/api
```

Request `/api/orders` có thể gửi cả hai:

```http
Cookie: SID=two; SID=one
```

Thứ tự ưu tiên longer Path thường được khuyến nghị cho user agents, nhưng **server không nên phụ thuộc vào thứ tự** khi phân quyền. Các HTTP frameworks khi đưa Cookie header vào `Map<String,String>` có thể chỉ giữ một giá trị; tốt nhất tránh dùng cùng cookie name ở nhiều Paths khi identity/security semantics khác nhau.

### 11.2. Max-Age=0 không xóa server session theo phép màu

Nếu bạn chỉ gửi `Max-Age=0` mà không revoke session trên backend, một attacker có cookie đã bị sao chép vẫn có thể dùng nó tới khi server-side timeout. Logout an toàn gồm ít nhất **revoke/invalidate server session** và expire cookie đúng scope.

## 12. Kịch bản tổng hợp Domain × Path × Secure × Expiry

Server `api.partner.example.invalid` trả:

```http
Set-Cookie: SID=abc; Domain=partner.example.invalid; Path=/api; Secure; HttpOnly; Max-Age=600
```

Giả định cookie được chấp nhận, còn hạn và không có browser SameSite/partition restriction bổ sung:

| Request | Được gửi? | Giải thích |
|---|---|---|
| `https://api.partner.example.invalid/api/orders` | Có | Domain, Path, Secure, expiry đều khớp |
| `https://auth.partner.example.invalid/api/profile` | Có | Subdomain được Domain bao phủ |
| `https://partner.example.invalid/api` | Có | Exact domain + path |
| `https://api.partner.example.invalid/apis` | Không | `/api` không path-match `/apis` |
| `https://api.partner.example.invalid/account` | Không | Sai Path |
| `http://api.partner.example.invalid/api` | Không | `Secure` đòi kết nối được coi là an toàn |
| `https://other.example.invalid/api` | Không | Host ngoài Domain |
| `https://api.partner.example.invalid:8443/api` | Có thể | Port không thuộc cookie scope; HTTPS hợp lệ |
| Cùng request sau Max-Age đã hết | Không | Cookie expired, jar phải loại/không gửi |

Mô hình quyết định ở mức khái niệm:

\[
\operatorname{SendCookie}(c, r) =
\operatorname{DomainMatch}(c,r)
\land \operatorname{PathMatch}(c,r)
\land \operatorname{SecureTransport}(c,r)
\land \neg\operatorname{Expired}(c)
\land \operatorname{OtherPolicy}(c,r)
\]

`OtherPolicy` bao gồm HttpOnly context, SameSite/partitioning trong browsers, accept/eviction policies và ràng buộc đặc thù client. **Không** tự implement một cookie engine sản xuất chỉ từ công thức này: còn parser, public suffix, storage key, prefixed cookies, IDNA, duplicates, quotas và browser-specific behavior.

## 13. Không phải HTTP client Java nào cũng là browser cookie jar

Các HTTP libraries có thể cung cấp:

1. **Request cookie API**: code thêm `Cookie` cho đúng một request, ví dụ `.cookie("SID", value)`.
2. **Cookie parser**: đọc `Set-Cookie` thành các trường name, Domain, Path, Max-Age, Secure.
3. **Cookie store/jar**: lưu nhiều cookie cùng attributes và quyết định cookie nào gửi theo URL.
4. **Cookie accept/send policy**: chặn Domain sai, URL sai, expiry, Secure, redirects; có thể thêm PSL/SameSite tùy implementation.
5. **Session ownership**: cách tổ chức ứng dụng quyết định store thuộc machine client, user, tenant hoặc logical operation.

Một thư viện có `.cookie(...)` chưa chắc có **auto-persistence** hoặc **browser-compatible policy**. Ngược lại, nếu thư viện có cookie jar, dùng một jar singleton cho mọi users có thể làm lẫn session dù từng request code nhìn có vẻ độc lập.

| Khách HTTP | API/khả năng | Điểm phải kiểm tra |
|---|---|---|
| JDK `java.net.http.HttpClient` | `Builder.cookieHandler(CookieHandler)`; `java.net.CookieManager` | Chỉ có jar khi cấu hình, policy không nhất thiết giống browser hiện đại |
| Spring `RestClient` | `cookie`/`cookies` từ Framework 6.2, `defaultCookie` | Gắn cookie tường minh; automatic jar nếu có phụ thuộc backend transport |
| Spring `WebClient` | `cookie`/`cookies`, `defaultCookie`; response `cookies()` | Không tự coi mỗi WebClient là browser session store |
| Apache HttpClient 5 | `CookieStore`, `HttpClientContext`, cookie specs | Phải scope store theo identity, tránh default store share |
| OkHttp | `CookieJar`, `NO_COOKIES` | Jar do ứng dụng cung cấp; third-party jar có rules riêng |
| Browser | Cookie jar gắn với browser profile/site/partition | SameSite, PSL, prefixes, privacy policies |
| Service mesh/proxy | Có thể thêm/cache/forward headers theo config | Không tự là cookie policy engine của application |

### 13.1. Cookie jar phải có chủ sở hữu

Ví dụ một job luôn đăng nhập bằng **machine service account duy nhất**, có thể dùng một cookie jar dành riêng cho partner/service identity. Một multi-tenant gateway mà mỗi request đại diện một user khác nhau **không** được dùng cookie jar toàn process nếu login response chứa user-bound session.

**Không** nhầm connection pooling với cookie-session pooling. Reuse TCP/TLS connection là tối ưu mạng, còn share CookieStore giữa users là thay đổi credential boundary.

### 13.2. Tại sao không dùng defaultCookie toàn cục cho session user?

`RestClient.Builder.defaultCookie("SID", userSid)` hoặc `WebClient.Builder.defaultCookie("SID", userSid)` gắn SID cho **mọi request sử dụng client đó**. Một singleton bean có thể xử lý hàng nghìn users; default user SID sẽ biến thành credential leakage.

Dùng `defaultCookie` chỉ cho giá trị **không nhạy cảm và thực sự chung** trong một client có phạm vi hẹp, hoặc machine session có identity cố định và đích xác định. Thường an toàn hơn khi gắn cookie theo từng request, lấy value từ store đã được partition.

## 14. JDK HttpClient: CookieManager gắn vào một client instance

Java 17 cung cấp `java.net.CookieManager`, `CookiePolicy` và `CookieStore`. `java.net.http.HttpClient.Builder.cookieHandler` cho phép truyền handler vào chính HttpClient đó.

```java
CookieManager partnerCookies = new CookieManager(
    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient partnerHttp = HttpClient.newBuilder()
    .cookieHandler(partnerCookies)
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

URI loginUri = URI.create(
    "https://api.partner.example.invalid/session/login");

HttpRequest login = HttpRequest.newBuilder(loginUri)
    .header("Content-Type", "application/json")
    .timeout(Duration.ofSeconds(5))
    .POST(HttpRequest.BodyPublishers.ofString(
        loginJsonFromTrustedCredentialSource))
    .build();

HttpResponse<Void> loginResponse = partnerHttp.send(
    login, HttpResponse.BodyHandlers.discarding());

if (loginResponse.statusCode() != 200) {
    throw new IOException(
        "Partner login failed: " +
        loginResponse.statusCode());
}
```

`loginJsonFromTrustedCredentialSource` là request JSON đã dựng từ credential được bảo vệ; không hardcode secret, không log password/Set-Cookie. Khi server gửi cookie hợp lệ, `CookieManager` có thể nhận vào store. Lời gọi tiếp theo dùng **cùng HttpClient**:

```java
HttpRequest orders = HttpRequest.newBuilder(
        URI.create(
            "https://api.partner.example.invalid/api/orders"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> orderResponse =
    partnerHttp.send(
        orders, HttpResponse.BodyHandlers.ofString());
```

Không cần tự `.header("Cookie", ...)` khi cookie handler đã quản lý session. Nhưng cần test thật rằng cookie Path/Domain hợp lệ với `/api/orders`; cookie host-only từ `auth.partner.example.invalid` **sẽ không** được gửi sang `api.partner.example.invalid`.

### 14.1. CookiePolicy.ACCEPT_ORIGINAL_SERVER là gì?

Java `CookieManager` mặc định dùng `CookiePolicy.ACCEPT_ORIGINAL_SERVER`, nghĩa là nó áp acceptance policy ràng buộc cookie với original server theo semantics `java.net`. Các lựa chọn khác:

- `ACCEPT_NONE`: không nhận cookie.
- `ACCEPT_ALL`: chấp nhận quá rộng; không phù hợp cho untrusted destinations.
- Custom `CookiePolicy`: quyết định `shouldAccept(URI, HttpCookie)` theo policy riêng.

`CookieManager` và `HttpCookie` của JDK có bề dày hỗ trợ các RFC cũ, **không phải một trình duyệt mới đầy đủ**: đừng giả định nó thực thi tất cả public-suffix, SameSite, Partitioned, prefix và third-party cookie rules. Với security-sensitive hoặc attacker-controlled URLs, kết hợp **fixed-host/URL allowlist** và kiểm chính library.

### 14.2. Không dùng CookieHandler.setDefault cho ứng dụng nhiều identity

`CookieHandler.setDefault(...)` là cấu hình **system-wide** dành cho các URL protocol handlers tương ứng. Với `java.net.http.HttpClient`, hãy dùng `Builder.cookieHandler(...)` để gắn jar tường minh. Một global handler trong cùng JVM có thể ảnh hưởng HTTP stacks khác, làm khó kiểm toán credential boundary.

### 14.3. Hủy session và cleanup store

`CookieStore` có phương thức `remove`, `removeAll`, `getURIs`, `getCookies`. Chỉ gọi `removeAll` khi store thực sự thuộc **một session/identity**; nếu jar dùng chung nhiều tenants, xóa tất cả gây lỗi nhưng **không sửa được nguy cơ cross-tenant leakage**.

Khi logout, revoke session ở server, đồng thời dọn local cookie jar đúng scope. Với in-memory store, process restart thường mất state; persistence tự viết cần encryption, retention và cách cập nhật expiry/eviction.

### 14.4. CookieManager mặc định không thay việc kiểm response

`CookieHandler` quyết định có nhận/gửi cookie, không bảo đảm `200 OK` là login thành công. Endpoint có thể trả JSON `{"status":"mfa_required"}`, `202` hoặc 401/403; ứng dụng vẫn phải decode status/business response và thực hiện state machine đăng nhập an toàn.

## 15. Java HttpCookie: xem metadata chứ không in giá trị

`java.net.HttpCookie` có các API như:

```java
for (HttpCookie cookie :
        partnerCookies.getCookieStore().getCookies()) {

    // Chỉ minh họa introspection trong test.
    String name = cookie.getName();
    String domain = cookie.getDomain();
    String path = cookie.getPath();
    boolean secure = cookie.getSecure();
    boolean httpOnly = cookie.isHttpOnly();
    long maxAgeSeconds = cookie.getMaxAge();
    boolean expired = cookie.hasExpired();

    // Không log cookie.getValue(), kể cả trong debug.
}
```

**Không** xuất `partnerCookies.getCookieStore().getCookies()` ra JSON/log hay metrics. `HttpCookie.toString()` có thể chứa value và làm lộ session. Nếu cần production metrics, chỉ đếm cookie hợp lệ/hết hạn theo loại policy cho phép, không ghi raw names/domain tùy ý từ Internet như labels.

### 15.1. Max-Age từ HttpCookie không phải TTL nghiệp vụ còn lại

`getMaxAge()` là metadata cookie; không đồng nghĩa tổng TTL server session hoặc thời gian còn lại từ bây giờ theo mọi implementation. `hasExpired()` phụ thuộc thời điểm tạo/store; nếu bạn tự xây cache, hãy dùng clock abstraction có thể test và rõ start time/expiry instant.

Không tự cộng `getMaxAge()` sau mỗi request làm cookie sống mãi. `Max-Age` được tính từ lúc nhận cookie, **không gia hạn khi gửi cookie** trừ khi server phát một `Set-Cookie` mới hợp lệ.

## 16. Spring RestClient: gửi cookie có chủ đích

Từ Spring Framework **6.2**, `RestClient.RequestHeadersSpec` có:

- `cookie(String name, String value)`.
- `cookies(Consumer<MultiValueMap<String,String>>)`.

Ví dụ client cố định với partner API:

```java
RestClient partner = RestClient.builder()
    .baseUrl("https://api.partner.example.invalid")
    .build();

// sessionId là value lấy từ store của đúng tenant/user,
// đã được kiểm hạn, Domain/Path/Secure và server session.
OrderDto result = partner.get()
    .uri("/api/orders/{id}", orderId)
    .cookie("SID", sessionId)
    .retrieve()
    .body(OrderDto.class);
```

`OrderDto` và `orderId` là dữ liệu trong adapter nghiệp vụ; `sessionId` không được lấy từ global mutable variable. Code minh họa **gắn cookie theo request**, **không phải** parser/automatic jar. `.cookie(...)` không tự lưu `Set-Cookie`, không tự chặn user session đã hết hạn, và không kiểm có phải user A đang dùng SID của user B.

### 16.1. Spring 6.1 và khác biệt phiên bản

Nếu dự án dùng Spring Framework 6.1, `RestClient.cookie(...)` không có trong API 6.1. Có thể dùng `.header(HttpHeaders.COOKIE, safeCookieHeader)` từ adapter đã được kiểm chặt hoặc để backend request factory có cookie management đúng policy. Nhưng không copy snippet 6.2 vào 6.1 rồi “sửa” bằng global interceptor gửi cookie bừa.

### 16.2. Đọc nhiều Set-Cookie từ RestClient response

`RestClient` có thể đọc response headers:

```java
ResponseEntity<String> loginResponse = partner.post()
    .uri("/session/login")
    .body(loginRequestDto)
    .retrieve()
    .toEntity(String.class);

List<String> setCookieValues =
    loginResponse.getHeaders()
        .get(HttpHeaders.SET_COOKIE);

if (setCookieValues == null) {
    setCookieValues = List.of();
}

// Chuyển sang parser/cookie policy phù hợp.
// KHÔNG split bằng dấu phẩy.
// KHÔNG ghi các raw values vào log.
```

`loginRequestDto` là DTO đã được xây hợp lệ và chỉ gửi qua HTTPS. Nếu dự án chọn manual cookie workflow, phải có bộ parser/store hiểu Domain/Path/Secure/expiry và phân chia theo identity; không chỉ `setCookieValues.get(0).split(";")[0]` rồi lưu mãi.

### 16.3. RestClient backend mới quyết định auto cookie state

Một `RestClient` có thể chạy trên `JdkClientHttpRequestFactory`, `HttpComponentsClientHttpRequestFactory` hoặc transport khác. Cookie management tự động phụ thuộc cách **underlying client** được cấu hình.

- Với Apache HttpClient có `CookieStore`, auto cookies có thể hoạt động theo cookie spec/store của Apache.
- Với JDK HttpClient có `CookieHandler`, handler có thể quản lý cookies.
- Nếu request factory không có cookie jar/handler tương ứng, `RestClient` không tự biến thành browser session store.
- Thêm một request interceptor set Cookie thủ công có thể **chồng chéo** hoặc ghi đè cookie từ backend; tránh kết hợp hai cơ chế không kiểm soát.

Một service duy nhất có cả user A và B không được tạo một RestClient singleton với một cookie store gắn login của user A. Cần explicit per-identity context hoặc dedicated machine-session client.

## 17. Spring WebClient: cookie request và response cookies

`WebClient` hỗ trợ request API:

```java
Mono<OrderDto> order = partnerWebClient.get()
    .uri("/api/orders/{id}", orderId)
    .cookie("SID", sessionId)
    .retrieve()
    .bodyToMono(OrderDto.class);
```

`partnerWebClient` nên có base URL cố định và TLS/timeout/pool riêng cho partner. Đây là cookie **gắn theo request**. Nếu một WebClient singleton dùng cho nhiều tenants, giá trị `sessionId` phải được lấy từ **context của đúng caller** cho **mỗi subscription**.

### 17.1. Nhận cookies từ response trong WebClient

`ClientResponse.cookies()` cung cấp `MultiValueMap<String,ResponseCookie>`; response headers thô cũng có thể được lấy để kiểm các `Set-Cookie` fields:

```java
Mono<List<String>> rawSetCookie = partnerWebClient.post()
    .uri("/session/login")
    .bodyValue(loginRequestDto)
    .exchangeToMono(response -> {

        if (!response.statusCode().is2xxSuccessful()) {
            return response.createException()
                .flatMap(Mono::error);
        }

        List<String> headers = List.copyOf(
            response.headers().header(
                HttpHeaders.SET_COOKIE));

        return response.bodyToMono(Void.class)
            .thenReturn(headers);
    });
```

`exchangeToMono` cho xử lý status/headers trong callback và consume/release response body theo contract. Không lưu raw `Set-Cookie` values sang metrics hay dùng `cache()` trên Mono này chia sẻ token của user đầu tiên cho user khác.

Để xem cookie đã parse trong callback:

```java
ResponseCookie sid = response.cookies()
    .getFirst("SID");

if (sid != null) {
    Duration lifetime = sid.getMaxAge();
    String path = sid.getPath();
    boolean secure = sid.isSecure();
    // Kiểm scope/issuer/host theo policy trước khi lưu.
}
```

`ResponseCookie` là một biểu diễn cookie metadata của Spring; việc nhìn thấy nó trong `ClientResponse` **không có nghĩa WebClient đã lưu cookie để phát lại tự động**. Cần thiết kế jar/identity context hoặc gắn cookie tường minh.

### 17.2. Không dùng .defaultCookie cho user sessions

```java
// Chống mẫu nếu WebClient dùng cho nhiều users:
WebClient bad = WebClient.builder()
    .baseUrl("https://api.partner.example.invalid")
    .defaultCookie("SID", aliceSessionId)
    .build();
```

Mọi requests trên `bad` có thể mang Alice's SID. Với server-side SSRF/cross-origin redirect, nguy cơ còn tăng. Dùng client per trust boundary và per-request cookies được lấy theo caller, không dùng mutable globals hoặc ThreadLocal sai lifecycle của Reactor.

### 17.3. Reactivity, concurrency và cookie state

Một `Mono` gọi login rồi set vào một mutable `Map<String,String>` chung có thể tạo race:

- User A/B login gần đồng thời, ghi đè `SID`.
- Request của A chậm, đọc global store sau khi B vừa thay SID.
- Reactive `retryWhen` có thể gửi lại login request gây tạo thêm sessions.
- Một session expired ở store nhưng request trong pipeline vẫn giữ value cũ.

Thiết kế session state **partitioned theo identity**, có concurrency/race policy và token rollover/expiry. Với application reactive, tránh dùng blocking JDBC/HTTP cookie store trực tiếp trên Netty event-loop.

## 18. Apache HttpClient 5: CookieStore và HttpClientContext

Apache HttpClient 5 cung cấp `CookieStore`/`BasicCookieStore` cùng cookie spec. Có thể gắn một store mặc định cho client:

```java
BasicCookieStore serviceJar = new BasicCookieStore();

CloseableHttpClient apache = HttpClients.custom()
    .setDefaultCookieStore(serviceJar)
    .disableRedirectHandling()
    .build();
```

**Chỉ dùng cấu hình đó nếu `serviceJar` thực sự thuộc một machine identity duy nhất**. Không dùng shared default store này cho một multi-user gateway.

### 18.1. Per-session HttpClientContext

Apache cho phép gắn `CookieStore` vào `HttpClientContext` của từng execution:

```java
BasicCookieStore aliceJar = new BasicCookieStore();

HttpClientContext aliceContext =
    HttpClientContext.create();

aliceContext.setCookieStore(aliceJar);

HttpGet get = new HttpGet(
    "https://api.partner.example.invalid/api/orders");

String body = apache.execute(
    get, aliceContext, response -> {
        if (response.getCode() != 200) {
            throw new IOException(
                "Partner HTTP " + response.getCode());
        }
        return EntityUtils.toString(
            response.getEntity(),
            StandardCharsets.UTF_8);
    });
```

`apache` là shared, properly configured `CloseableHttpClient`; `aliceJar` được tạo/lưu theo session Alice, không phải local variable mới cho **mỗi** request. `HttpClientContext` có thể được tạo cho từng call rồi trỏ tới cùng store của đúng identity; không reuse mutable per-execution context đồng thời từ nhiều threads nếu implementation không bảo đảm.

**Cần quản lý lifecycle:** khi Alice logout, clear/revoke Alice's store, không ảnh hưởng Bob. Nếu có hàng triệu users, đừng tạo riêng một connection pool/HttpClient cho mỗi người; ưu tiên **shared transport + isolated per-identity cookie state**, với concurrency limits và eviction.

### 18.2. Cookie specs không giống nhau hoàn toàn

Apache 5 có `RFC6265` cookie specs (strict/lax variants), `CookieOrigin` và rules xử lý cookie store. Không giả định implementation nào cũng áp browser-style PSL, SameSite, partitioning hoặc prefix enforcement đầy đủ. Test theo version, đặc biệt với Domain/public suffix, secure, path, Max-Age/Expires và HTTP/2 redirects.

### 18.3. Disable cookie management khi API stateless

Nếu upstream dùng OAuth Bearer, mTLS hoặc API key và không cần cookies, có thể cấu hình Apache:

```java
CloseableHttpClient stateless = HttpClients.custom()
    .disableCookieManagement()
    .disableRedirectHandling()
    .build();
```

Chặn nhận/gửi cookie không cần thiết giúp tránh state rò giữa operations. Nhưng nếu partner dựa vào session cookie, disabling sẽ khiến đăng nhập có vẻ thành công nhưng requests sau không có SID; chọn chính sách theo hợp đồng.

## 19. OkHttp CookieJar: ứng dụng phải sở hữu jar

OkHttp có interface `CookieJar` với hai callbacks:

- `saveFromResponse(HttpUrl url, List<Cookie> cookies)`.
- `loadForRequest(HttpUrl url)` trả những cookies phù hợp.

Ví dụ nếu **không cần cookie**:

```java
OkHttpClient stateless = new OkHttpClient.Builder()
    .cookieJar(CookieJar.NO_COOKIES)
    .build();
```

Nếu cần session cookies, cung cấp jar do ứng dụng hoặc một thư viện jar được audit. Một jar production phải xử lý host-only/Domain/Path/Secure, expiry, replacement, quota, concurrency và user/tenant partitioning. Không cài:

```java
// Chống mẫu: trả mọi cookie cho mọi URL.
@Override
public List<Cookie> loadForRequest(HttpUrl url) {
    return allCookiesFromAllUsers;
}
```

`OkHttp Cookie` có parsing/matching của thư viện nhưng lưu/ghép các cookies vẫn do `CookieJar` quyết định; không trả cookie của user A cho request của B. Nếu chỉ có one-machine-session cố định, một jar per partner là khả thi; multi-tenant cần context isolation có test.

### 19.1. Browser CookieJar và OkHttp CookieJar không đồng nhất

OkHttp chạy trong JVM/Android có semantics khác browser: không có top-level web site context để tự áp mọi SameSite/CHIPS/privacy behaviors. Không dùng OkHttp unit test làm bằng chứng SameSite ngăn CSRF trong Chrome/Firefox/Safari. Với app Android/WebView, cookie synchronization là bài toán khác và phải xử lý qua API phù hợp, không giả định OkHttp và WebView dùng cùng store.

## 20. Phân tách user, tenant, environment và upstream

Một cookie store chứa thông tin nhạy cảm và có nhiều chiều phân vùng:

```text
Environment: production
  Upstream: partner-orders
    Identity: tenant-A / Alice
      Cookie: SID=...
    Identity: tenant-A / Bob
      Cookie: SID=...
    Identity: tenant-B / Admin
      Cookie: SID=...

Environment: staging
  Upstream: partner-orders-staging
    Identity: test-machine
      Cookie: SID=...
```

Không chỉ chia theo hostname vì nhiều users có thể đăng nhập vào **cùng hostname** và cùng cookie name `SID`. Nếu lưu chung trong một jar, cookie B có thể ghi đè cookie A hoặc được chọn sai bởi concurrent requests.

### 20.1. Một số kiến trúc hợp lý

| Mô hình | Cookie state | Dùng khi |
|---|---|---|
| Một machine partner session | Một jar riêng per partner credential | Service-to-service legacy session |
| Một user session proxy tới partner | Jar per authenticated user/tenant | User-delegated partner portal |
| High-scale SaaS | Cookie state encrypted/persisted theo identity key; attach per request | Nhiều users, không tạo client per user |
| Stateless API | Không cookie jar; bearer token mTLS/API key | Khi partner không yêu cầu cookies |
| Browser SPA trực tiếp tới partner | Browser cookie jar, CORS/SameSite/privacy | Browser networking, không mô phỏng bằng WebClient |

### 20.2. Identity key phải được xác thực

Không để client chọn `tenantId`/`userId` từ query chưa được authorize rồi lấy cookie store tương ứng. Dùng authenticated principal, tenant ownership và route-to-partner allowlist. Cookie value không được đưa vào global cache với key chỉ là `hostname`.

### 20.3. Session cache không đồng nghĩa connection pool

Giả sử partner chỉ cho 20 concurrent requests. Có thể có 100 users dùng **một shared Apache transport pool** với mỗi user một CookieStore/context. Pool dùng chung là khả thi khi không có transport-level credentials khác nhau; nhưng cookie session được chọn **trước request** và không leak state.

Nếu mTLS identity, proxy credentials, TLS context hoặc network trust khác nhau theo tenant, shared pool cũng có thể không phù hợp. Thiết kế scope cho **cookie state** và **transport identity** riêng, rồi kiểm chúng có thể chia sẻ không.

## 21. Redirects: tự động chuyển host có thể kéo theo cookies

Ví dụ:

```text
GET https://api.partner.example.invalid/login
  -> 302 Location: https://auth.partner.example.invalid/continue
  -> 302 Location: https://outside.example.invalid/callback
```

Với browser-style cookie jar:

- Host-only cookie từ `api.partner.example.invalid` không tự gửi sang sibling host `auth.partner.example.invalid`.
- Domain cookie cho `partner.example.invalid` có thể đủ điều kiện gửi sang `auth.partner.example.invalid`.
- Cookie không thuộc `outside.example.invalid` không được gửi sang origin đó theo policy đúng.
- `Secure` chỉ có ý nghĩa kết nối an toàn, **không** ngăn chia sẻ trên các subdomains HTTPS cùng Domain.

Khi app **gắn Cookie header thủ công** bằng `.header(HttpHeaders.COOKIE, value)` hoặc `.defaultCookie(...)`, behavior khi redirect có thể khác cookie jar và tùy transport. Không mặc định redirect policy sẽ gỡ mọi header nhạy cảm nếu destination thay đổi.

### 21.1. Chính sách an toàn với API tích hợp

1. Mặc định **tắt automatic redirects** cho workflow dùng session cookie, nếu partner không bắt buộc.
2. Nếu cần redirect, giới hạn allowed schemes/hosts/ports, kiểm DNS/IP tại connect boundary và giới hạn hop count.
3. Không forward Cookie/Authorization khi chuyển sang unrelated origin.
4. Với cross-origin redirect hợp lệ, phải quyết định cookie policy ở **URI mới**, không copy value của URI cũ.
5. Không chuyển HTTPS → HTTP khi có Secure cookie/credential.
6. Tạo tests cho redirects khi cookie host-only, Domain, Path, expired và manual header.

### 21.2. Proxy và reverse proxy

Một reverse proxy có thể rewrite hostname/path/`Set-Cookie Domain` hoặc `Path`. Đối với client cookie jar, origin URL là **URL client nhìn thấy**, không phải backend nội bộ.

Nếu gateway trả `Set-Cookie: SID=...; Domain=internal.svc.cluster.local` trong response tới `api.partner.example.invalid`, browser-style agent sẽ từ chối domain không khớp. Sửa cấu hình gateway/backend để phát Domain/Path tương ứng **external URL**; không bypass cookie policy ở client.

Proxy không tự được tin như một user session store. TLS termination/inspection có thể nhìn thấy `Cookie` và `Set-Cookie`; bảo đảm proxy thuộc approved trust boundary, redaction logs và TLS policy.

## 22. Cookie session hết hạn khác trạng thái đăng nhập ở server

Có ít nhất **ba bộ đếm thời gian** độc lập:

| Đồng hồ | Ai quản lý | Ý nghĩa |
|---|---|---|
| Cookie `Max-Age`/`Expires` | Client cookie store | Khi nào cookie còn đủ điều kiện gửi |
| Server session TTL/idle timeout | Partner server/session service | Khi nào SID còn được chấp nhận |
| Application operation deadline | HTTP client/business workflow | Thời gian tối đa của một logical call |

Một cookie còn `Max-Age=900` không bảo đảm server session sống 900 giây. Server có thể:

- Thu hồi SID khi logout hoặc phát hiện rủi ro.
- Áp idle timeout ngắn hơn.
- Rotate SID sau login/MFA/privilege change.
- Vô hiệu session do password reset, account disable hoặc policy.
- Từ chối session ở một region khác do store/session replication issue.

### 22.1. Phản ứng đúng khi 401/403

- 401 thường nghĩa authentication thất bại/thiếu credentials, nhưng partner có thể dùng 302 tới login.
- 403 thường là authorization failed; không phải cứ có cookie mới là đủ.
- Không tự retry POST/PATCH với side effects sau 401 nếu body không replayable/idempotent.
- Nếu server phát `Set-Cookie` mới trong response lỗi, chỉ accept theo domain/path/secure/expiry policy.
- Có giới hạn re-login/session refresh để tránh 401 storms và auth endpoint overload.

### 22.2. Session fixation và rotation

Sau login nâng quyền, server nên rotate session identifiers và xử lý old SID theo policy. Nếu HTTP client lưu nhiều SID với những Paths khác nhau, có thể gửi cả hai, gây session confusion. Dùng cookie names/path rõ, xóa old scope đúng, fail closed khi response chứa session trái mong đợi.

### 22.3. Không kéo dài cookie cục bộ tùy tiện

Nếu partner trả `SID=abc; Max-Age=300`, một app **không** nên sửa local CookieStore thành 24 giờ để tránh đăng nhập lại. Cookie lifetime là chỉ thị của server; extension tùy tiện có thể tạo auth failures, retention trái policy và security exposure.

## 23. Cookie và HTTP cache: hai loại state khác nhau

| Câu hỏi | Cookie jar | HTTP response cache |
|---|---|---|
| Dữ liệu lưu | Cookie-pairs + Domain/Path/Secure/expiry | Representation/headers, validation metadata |
| Khóa/điều kiện | Host/domain/path/secure, identity/partition | URI, method, Vary và cache semantics |
| Server điều khiển | `Set-Cookie` | `Cache-Control`, `Expires`, `ETag`, `Last-Modified` |
| Gửi lên server | `Cookie: SID=...` | `If-None-Match`/`If-Modified-Since` khi revalidation |
| Thời hạn | `Max-Age`/`Expires` của cookie | `max-age`, `s-maxage`, response `Expires` |
| Mục đích chính | Session/preferences/state | Giảm traffic/latency cho representations |
| Rủi ro | Credential leak/cross-tenant cookie | Cache cross-user, stale/poisoned response |

**Đừng nhầm:**

```http
Set-Cookie: SID=abc; Max-Age=900; Path=/; Secure; HttpOnly
Cache-Control: private, no-store
```

`Max-Age=900` áp lên **cookie**, còn `Cache-Control` áp lên **HTTP response representation**. Một cái không gia hạn cái kia.

### 23.1. Set-Cookie không tự ngăn cache

Theo **RFC 9111 section 7.3**, sự hiện diện của `Set-Cookie` **không tự động cấm HTTP caching**. Nếu response được cacheable theo tiêu chuẩn và cấu hình, một shared cache có thể lưu và reuse response gây lộ dữ liệu/ngữ cảnh sai.

Với login/session responses hoặc tài liệu cá nhân, server nên dùng:

```http
Cache-Control: private, no-store
```

`private` ngăn shared cache lưu, còn `no-store` yêu cầu cache không cố ý lưu representation. Cần cấu hình CDN/reverse proxy đúng, không chỉ trông chờ cookie jar của Java.

### 23.2. no-cache khác no-store

- `Cache-Control: no-store`: cache không được lưu theo directive.
- `Cache-Control: no-cache`: có thể lưu nhưng phải revalidate trước khi reuse (theo semantics).
- `Cache-Control: private`: chỉ private cache được lưu theo điều kiện, không shared cache.
- `Vary: Cookie`: mở rộng cache key theo Cookie header theo HTTP caching semantics, **không tự thay auth/tenant isolation** và có thể làm cache key/high cardinality rất lớn.

Với dữ liệu thật sự cá nhân, ưu tiên `private, no-store` nếu không có kế hoạch caching chuyên biệt được review. Không để reverse proxy cache response user A rồi trả cho user B chỉ vì cùng path.

### 23.3. Cookie expiry không xóa cached response

Một cache có thể giữ response theo Cache-Control ngay cả khi SID đã hết hạn, hoặc cache library không gắn state với cookie identity. Một client cache tự viết cần key và invalidation policy theo user/tenant/scope, hoặc không cache private content.

Không áp quy tắc “SID Max-Age 15 phút → HTTP cache sống 15 phút” nếu server không có contract cache rõ.

## 24. Cookie attributes không giải quyết CSRF, XSS và session theft một mình

`Secure` + `HttpOnly` + `SameSite` + `__Host-` là các thành phần quan trọng, nhưng không thay:

- Server authentication và authorization trên mỗi protected operation.
- CSRF defenses phù hợp (CSRF tokens, Origin/Referer policy khi cần).
- Chống XSS/HTML injection và clickjacking.
- Session ID entropy/rotation và server-side revocation.
- TLS hostname verification, HSTS trên browser origins phù hợp.
- Phát hiện session fixation/cross-tenant access.
- Cookie jar separation trong Java services.
- Audit/secret redaction trên logs/traces/exception.
- Response cache isolation và no-store.

`HttpOnly` làm browser JavaScript khó đọc cookie hơn, **không** ngăn attacker dùng XSS để thực hiện HTTP requests bằng browser trong context của nạn nhân. `SameSite` giúp hạn chế một số cross-site requests nhưng không phải toàn bộ CSRF; server vẫn cần thực hiện defense-in-depth.

### 24.1. Third-party cookie restrictions và Partitioned

Browsers hiện đại có privacy policies làm third-party cookies bị hạn chế/partitioned và có `Partitioned` CHIPS. Java HTTP client dùng trực tiếp `CookieManager` không có browser top-level site để suy đúng partition key. Không coi mô phỏng bằng WebClient là chứng cứ browser sẽ nhận/gửi cookie third-party.

Nếu ứng dụng tích hợp chạy server-to-server, không cần áp ngữ nghĩa third-party browser lên mọi cookie; nhưng nếu thiết kế authentication cho một **browser frontend**, phải test bằng browser thật để bao quát `SameSite`, CORS `credentials`, iframe và privacy settings.

### 24.2. CORS không tạo cookie scope

`Access-Control-Allow-Credentials` và browser fetch `credentials: "include"` ảnh hưởng browser có cho frontend truy cập/gửi credentials trong cross-origin scenarios hay không. Chúng **không sửa** Domain, Path, Secure, expiry của cookie, và không có ý nghĩa tương tự trong Java background HTTP client. Không “sửa” một Java cookie jar thiếu SID bằng cách thêm CORS response headers ngẫu nhiên.

## 25. Thiết kế adapter cookie-based partner API an toàn

Nếu một đối tác legacy **bắt buộc cookie session** trong khi ứng dụng Java có nhiều users/tenants, adapter nên có những thành phần tách biệt:

```mermaid
flowchart TD
    A["Business request + authenticated principal"] --> B["PartnerAdapter"]
    B --> C["Resolve approved partner origin"]
    B --> D["Resolve session context by tenant/user"]
    D --> E["Session store: cookie + metadata + expiry"]
    E --> F{"Valid unexpired session?"}
    F -->|"Không"| G["Controlled login / re-auth"]
    G --> H["Validate Set-Cookie attributes"]
    H --> E
    F -->|"Có"| I["Select cookies for exact URL"]
    E --> I
    I --> J["HTTP call with scoped cookie"]
    J --> K{"HTTP result"}
    K -->|"401 / invalid session"| L["Revoke local state + bounded re-auth"]
    K -->|"2xx"| M["Typed response + domain validation"]
    L --> E
    N["TLS / DNS / egress / redirect policy"] -. "Enforced at connect" .-> J
```

**Trọng tâm kiến trúc:** cho mỗi logical HTTP operation, identity được xác định bằng authenticated principal của caller, partner được chọn qua allowlist server-side, cookie đủ điều kiện gửi được chọn theo **URL đích và cookie scope**, rồi HTTP request được phát với deadlines/observability phù hợp.

### 25.1. Interface đơn giản ở lớp nghiệp vụ

```java
public interface PartnerOrdersGateway {
    OrderDto getOrder(
        AuthenticatedTenantPrincipal principal,
        String orderId);
}
```

Không expose `RestClient` hoặc `String sessionCookie` cho mọi service class dùng tùy ý; adapter chịu trách nhiệm host/path, session lookup, expiry, cookie value protection và redirects.

Một implementation khác có thể dùng JDK `CookieManager` cho **một partner machine identity**. Nếu nhiều users, adapter nên gắn per-user cookie stores/contexts mà không tạo một pool mới cho mỗi request.

### 25.2. Cookie state key và consistency

Thiết kế key khái niệm:

```text
(environment, partner_registration, tenant_id, authenticated_user_id)
    -> session context
       -> cookie jar entries (name/domain/path/secure/expiry)
       -> server session metadata
       -> last refresh time, version
```

Đây là **application identity partition**, khác với RFC cookie storage key bên trong jar. Không dùng chỉ `partnerHost` làm key nếu hai users đăng nhập khác nhau. Nếu server rotate SID, update atomic hoặc có version checks để request cũ không ghi đè SID mới.

### 25.3. Cache stampede của login

Nếu SID hết hạn và 200 requests đồng thời cùng gọi partner, chúng có thể cùng tạo 200 login sessions:

- Có thể gây auth endpoint rate limit/429.
- Session mới vô hiệu session cũ theo server policy.
- Concurrent updates vào jar gây race.
- Retry 401 mù làm nhiều requests nguy hiểm được replay.

Cần bounded single-flight hoặc per-identity synchronization quanh **session establishment**, không global lock cho toàn bộ tenants. Timeout/overall deadline của login là một phần business call budget. Không block event-loop bằng `synchronized` quanh network I/O trong một Reactive WebClient chain.

## 26. Đặt cookie từ server Spring cho hợp đồng rõ ràng

Bài học thiên về client, nhưng nhìn server tạo `Set-Cookie` giúp kiểm interoperability.

### 26.1. Spring ResponseCookie

```java
ResponseCookie sessionCookie = ResponseCookie
    .from("__Host-SESSION", issuedSessionId)
    .path("/")
    .secure(true)
    .httpOnly(true)
    .sameSite("Lax")
    .maxAge(Duration.ofMinutes(15))
    .build();

return ResponseEntity.ok()
    .header(
        HttpHeaders.SET_COOKIE,
        sessionCookie.toString())
    .cacheControl(CacheControl.noStore())
    .body(loginResult);
```

`issuedSessionId`/`loginResult` là dữ liệu do server đã xác thực/phát hành, không phải raw request input. Trong production, còn cần server session revocation, CSRF protection thích hợp, TLS proxy forwarded-header handling, cookie size limits, secure logging và tests.

Vì cookie có prefix `__Host-`, cần **Path=/**, **Secure** và **không có Domain**. `SameSite=Lax` là ngữ nghĩa browser; trong Java backend-to-backend cần quan sát partner policy thực tế.

### 26.2. Domain cookie khi thực sự cần subdomains

```java
ResponseCookie sharedSession = ResponseCookie
    .from("PARTNER_SESSION", issuedSessionId)
    .domain("partner.example.invalid")
    .path("/")
    .secure(true)
    .httpOnly(true)
    .sameSite("Lax")
    .maxAge(Duration.ofMinutes(10))
    .build();
```

Chỉ cho phép khi response đang tới từ host được phép đặt Domain đó (ví dụ `auth.partner.example.invalid`) và security team đã đồng ý chia sẻ session tới subdomains. Không dùng `__Host-` prefix nếu có Domain.

### 26.3. Logout đúng Path và Domain

```java
ResponseCookie expired = ResponseCookie
    .from("__Host-SESSION", "")
    .path("/")
    .secure(true)
    .httpOnly(true)
    .maxAge(Duration.ZERO)
    .build();
```

Khi đã revoke server session, gửi `Set-Cookie: __Host-SESSION=; Path=/; ...; Max-Age=0` để browser loại cookie. Nếu cookie cũ có Domain/Path khác, ví dụ logout ở `/login` nhưng SID cũ là `Path=/api`, phải gửi expiry với **scope tương ứng**; nếu không, cookie cũ vẫn có thể được gửi.

### 26.4. Reverse proxy HTTPS termination

Khi TLS terminate tại gateway, backend có thể thấy request HTTP nội bộ. Nếu backend quyết định cookie `Secure` theo `request.isSecure()` mà chưa cấu hình trusted forwarded headers/proxy boundary đúng, nó có thể bỏ Secure ngoài ý muốn. Production nên cấu hình HTTPS/proxy trust một cách tường minh và **luôn set Secure cho session cookies** được truy cập qua public HTTPS.

Không tin `X-Forwarded-Proto` từ Internet user chưa được gateway sanitize; chỉ cho phép forwarding metadata từ trusted reverse proxies.

## 27. Ma trận kiểm thử Domain và host-only

Dùng browser thật hoặc cookie engine cần kiểm để kiểm cả **cookie acceptance** và **cookie transmission**. Giả sử response `Set-Cookie` được phát từ `https://api.partner.example.invalid`.

| Input Set-Cookie | Request đích | Kết quả mong đợi theo browser-compatible RFC policy |
|---|---|---|
| `SID=1; Path=/; Secure` | `https://api.partner.example.invalid/a` | Có |
| `SID=1; Path=/; Secure` | `https://auth.partner.example.invalid/a` | Không: host-only |
| `SID=1; Domain=partner.example.invalid; Path=/; Secure` | `https://auth.partner.example.invalid/a` | Có |
| `SID=1; Domain=.partner.example.invalid; Path=/; Secure` | `https://auth.partner.example.invalid/a` | Có: leading dot ignored |
| `SID=1; Domain=api.partner.example.invalid; Path=/; Secure` | `https://v2.api.partner.example.invalid/a` | Có: domain cookie bao phủ child host |
| `SID=1; Domain=other.example.invalid; Path=/` | Bất kỳ | Không được accept |
| `SID=1; Domain=com; Path=/` | Bất kỳ | Từ chối theo PSL/policy |
| `SID=1; Domain=co.uk; Path=/` | Bất kỳ | Từ chối theo PSL/policy |
| `SID=1; Domain=partner.example.invalid; Path=/` | `https://notpartner.example.invalid/a` | Không |
| `SID=1; Path=/; Secure` | `https://api.partner.example.invalid:8443/a` | Có thể: cookie không cố định port |
| `SID=1; Path=/; Secure` | `http://api.partner.example.invalid/a` | Không: Secure |

**Ghi chú test:** hostname `example.invalid` dùng để giải thích, không phải live DNS. Với integration tests, sử dụng HTTPS test server và hostnames thuộc lab hoặc DNS resolver test của bạn. Không cần kiểm thử bằng request tới hệ thống thật ngoài quyền kiểm soát.

### 27.1. Browser test khác Java CookieManager test

Một browser hiện đại thường chặn public-suffix Domain và enforce cookie prefixes. `java.net.CookieManager` có thể có hành vi khác trên SameSite/PSL/prefix và domain normalization. **Đừng đánh dấu Java test pass là browser pass**; test hai execution environments nếu sản phẩm phục vụ cả hai.

### 27.2. Kiểm tra Set-Cookie response có nhiều dòng

Stub phát:

```http
Set-Cookie: SID=one; Path=/api; Secure; HttpOnly
Set-Cookie: THEME=dark; Path=/; Secure
```

Assert parser/response API thấy **hai cookies**, không phải một chuỗi gộp, và requests theo path chọn đúng. Thử thêm `Expires` có dấu phẩy để bắt lỗi `split(",")`.

## 28. Ma trận kiểm thử Path và default-path

| Request nhận Set-Cookie | Attribute | Request sau | Gửi? |
|---|---|---|---|
| `/account/login` | Không `Path` | `/account/profile` | Có; default `/account` |
| `/account/login` | Không `Path` | `/api/orders` | Không |
| `/account/login` | `Path=/` | `/api/orders` | Có |
| `/api/v1/login` | `Path=/api/v1` | `/api/v1/orders` | Có |
| `/api/v1/login` | `Path=/api/v1` | `/api/v10` | Không |
| `/api/v1/login` | `Path=/api/v1` | `/api/v1beta` | Không |
| `/api/v1/login` | `Path=/api/v1/` | `/api/v1/orders` | Có |
| `/api/v1/login` | `Path=/api/v1/` | `/api/v1` | Không |
| `/x` | `Path=not-absolute` | `/other` | Có thể theo default `/` khi parser áp RFC default-path |
| `/gateway/login` | `Path=/internal` | `/gateway/orders` | Không; proxy path mismatch |

### 28.1. Unit test helper của mục 6

```java
@Test
void cookiePathMatchNeedsSegmentBoundary() {
    assertTrue(pathMatches("/api", "/api"));
    assertTrue(pathMatches("/api", "/api/v1"));
    assertFalse(pathMatches("/api", "/apis"));
    assertFalse(pathMatches("/api", "/api-v1"));
    assertTrue(pathMatches("/", "/account"));
    assertTrue(pathMatches("/api/", "/api/v1"));
    assertFalse(pathMatches("/api/", "/api"));
}
```

Đây là test logic `pathMatches` của bài, **không thay integration test** trên CookieStore/HTTP client thật và reverse proxy. Khi dùng URL percent-encoding, URI normalization hoặc backslash, framework khác nhau có thể tạo request path khác; nên kiểm ở cùng parser/transport với production.

### 28.2. Test name collision theo Path

Ghi hai cookies `SID=root` (`Path=/`) và `SID=api` (`Path=/api`). Request `/api/orders` có thể chứa cả hai. Assert server test **không** chọn tùy tiện root SID làm authentication nếu API đã quy định SID phải duy nhất; tốt hơn sửa contract không đặt hai cookie sessions cùng tên.

## 29. Ma trận kiểm thử Secure, expiry và logout

| Kịch bản | Expectation |
|---|---|
| Cookie Secure qua HTTPS cùng host/path | Được gửi nếu chưa hết hạn |
| Cookie Secure qua HTTP | Không được jar chuẩn gửi (trừ browser localhost exceptions) |
| Cookie không Secure qua HTTP | Có thể được gửi → đánh dấu security risk với SID |
| Cookie có `Max-Age=0` | Được expire/delete đúng scope |
| Cookie có `Max-Age` dương và `Expires` quá khứ | `Max-Age` thắng |
| Cookie chỉ có `Expires` quá khứ | Không còn hợp lệ |
| Cookie không có Max-Age/Expires | Session cookie; lifecycle client-dependent |
| Cookie vừa được server re-set cùng name/domain/path | Update entry theo cookie jar semantics |
| Logout Path sai | Cookie cũ có thể còn và được gửi |
| Logout đúng scope nhưng server chưa revoke | Copy của SID có thể vẫn dùng được |
| HTTP response 401 dù cookie chưa hết hạn | Server session có thể revoked/expired |
| Clock skew client/server | Expires có thể chênh; Max-Age thường ít phụ thuộc absolute clock hơn |
| Browser session restore | Session cookie có thể được phục hồi |
| Java process restart với in-memory store | State thường mất; không phải server logout |
| Thay đổi TLS endpoint/proxy | Cookie policy vẫn phải dựa trên original request URI và trust boundary |

### 29.1. Test thời gian không phụ thuộc sleep dài

Khi xây **application session store riêng**, inject `Clock` và lưu `receivedAt`/`expiresAt`. Test `Max-Age=900` bằng clock giả dịch sang trước/sau expiry; tránh `Thread.sleep(900000)`. Với JDK `CookieManager` không dễ inject Clock vào internal store, có thể dùng `Max-Age=0` cho deletion test và dùng integration test có thời gian ngắn, deadline hữu hạn cho các behavior khác.

### 29.2. Session renewal không phải replay cookie cũ

Một server có thể trả `Set-Cookie` mới mỗi lần refresh, đổi SID. Nếu client cứ giữ value cũ trong `defaultCookie`, session mới không được dùng mặc dù response đã cấp token mới. Khi manual cookie workflow, update per-identity state atomically và apply expiry từ **Set-Cookie mới**.

## 30. HTTP integration test với MockWebServer hoặc WireMock

### 30.1. Kiểm JDK CookieManager tự nhận và gửi

Một stub HTTP server dành cho test có thể phát cookie **không Secure** để kiểm logic host/path mà không cần HTTPS cert:

```java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader(
            "Set-Cookie",
            "SID=test123; Path=/api; Max-Age=600"));

    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("{\"ok\":true}"));

    server.start();

    CookieManager jar = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

    HttpClient http = HttpClient.newBuilder()
        .cookieHandler(jar)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    URI base = URI.create(
        server.url("/").toString());

    URI loginUri = base.resolve("/login");
    URI apiUri = base.resolve("/api/orders");

    http.send(
        HttpRequest.newBuilder(loginUri).GET().build(),
        HttpResponse.BodyHandlers.discarding());

    http.send(
        HttpRequest.newBuilder(apiUri).GET().build(),
        HttpResponse.BodyHandlers.discarding());

    RecordedRequest first =
        server.takeRequest(5, TimeUnit.SECONDS);
    RecordedRequest second =
        server.takeRequest(5, TimeUnit.SECONDS);

    assertNotNull(first);
    assertNotNull(second);

    String cookieSent = second.getHeader("Cookie");
    assertNotNull(cookieSent);
    assertTrue(cookieSent.contains("SID=test123"));
}
```

Các lớp `MockWebServer`/`MockResponse`/`RecordedRequest` phụ thuộc phiên bản `mockwebserver` của OkHttp; MockWebServer 5 có packaging khác một số phiên bản 4. Đây là **mẫu integration test**, cần imports JUnit/Java, config fixture và test isolation.

Test dùng HTTP loopback **chỉ vì cookie không Secure**; không dùng nó chứng minh Secure được gửi qua HTTPS hoặc browser chính sách localhost. Khi cần test `Secure`, chạy HTTPS stub với test CA/certificate có SAN đúng, **không tắt hostname verification**.

### 30.2. Test Path không khớp

Thêm response `Set-Cookie: SID=test123; Path=/api`, sau đó gọi `/account`. Assert request không có `SID=test123` theo cookie policy của backend đã chọn. Đừng assert rằng mọi cookie engine trong Java tuyệt đối giống browser mới trên các extension; tích hợp kiểm chính behavior của library trong production.

### 30.3. Test Secure bằng hai scheme khác nhau

Đối với cookie `Secure`:

1. HTTPS test server cấp SID, handshake CA hợp lệ.
2. HTTPS request đúng host/path nhận SID.
3. HTTP request đến cùng logical host/path **không nhận SID** theo cookie jar được chọn.
4. Check redirect HTTPS → HTTP bị từ chối/cookie không được leak.
5. Test manual `RestClient.cookie(...)` có thể **vượt cookie policy** nếu adapter gửi thẳng; đây là lý do phải kiểm URL trong adapter.

### 30.4. Test per-user isolation

Tạo hai authenticated identities A và B dùng cùng partner origin:

1. Login A nhận `SID=a`, login B nhận `SID=b`.
2. Gửi requests xen kẽ A, B, A, B.
3. Assert A chỉ gửi a, B chỉ gửi b ở server stub.
4. B logout/expire; A session vẫn còn và không bị xóa.
5. Chạy song song nhiều requests bằng latch để bắt race.
6. Test 401 của A **không xóa session B**.
7. Test cả RestClient/WebClient adapter sử dụng shared transport nếu kiến trúc cho phép.

**Chỉ đọc Cookie header trong test server** để assert; đừng log real values ở production.

### 30.5. Test redirect và default cookies

Tạo hai HTTPS test hosts nằm dưới domains khác nhau với test DNS/certs. A trả 302 tới B. Với client có `defaultCookie`/manual Cookie, assert B **không nhận credential**; nếu backend vẫn forward, sửa cấu hình redirect/adapter và thêm network egress policy. Không dùng untrusted Internet domains làm test receiver.

## 31. Quan sát cookie mà không lộ session

Những metrics hữu ích (tên là **đề xuất** cho app, không phải mặc định của Java/Spring):

| Metric | Ý nghĩa |
|---|---|
| `partner.session.login.total{status}` | Tỷ lệ tạo session |
| `partner.session.reuse.total` | Requests reuse session hợp lệ |
| `partner.session.expired.total` | Cookie/session expired theo policy |
| `partner.session.renew.total` | Thay SID/re-auth |
| `partner.session.revoked.total` | 401/logout/revocation |
| `partner.cookie.policy.denied{reason}` | Domain/path/secure/expiry/prefix |
| `partner.cookie.scope.mismatch.total` | Host/path ngoài expected |
| `partner.session.cross_identity_blocked.total` | Chặn jar leak giữa users |
| `partner.login.concurrent` | Auth refresh stampede |
| `partner.api.401.total` | Authentication failures |
| `partner.api.403.total` | Authorization failures |
| `partner.http.redirect.denied.total` | Redirect ngoài trust boundary |
| `partner.response.cache_policy.errors` | Response nhạy cảm bị cache sai |

Đừng đưa raw cookie name/value, Domain do untrusted server cung cấp, user ID, tenant ID hoặc URL query thành metric labels cardinality không giới hạn. Có thể dùng enum `partner=orders`, `reason=expired`, `scheme=https`, `path_group=api` từ allowlist.

### 31.1. Logging/redaction

- Redact request `Cookie` và response `Set-Cookie` trên Apache wire logs, Reactor Netty logs, RestClient interceptors và proxy logs.
- Không ghi raw cookie values trong exceptions hay audit payload.
- Dùng correlation ID/tracing theo request, không dùng SID làm correlation key.
- Khi debug, log `cookieAccepted=true/false`, `reason=host_mismatch`, `age_seconds_bucket` và partner name đã allowlist.
- Xóa cookie dump khỏi bug reports, test screenshots và CI logs.
- Cookie storage persistence phải được mã hóa/giới hạn quyền nếu policy yêu cầu.

### 31.2. Không dùng một “lastCookie” biến toàn cục

Một `AtomicReference<String> lastSessionCookie` có thể tránh data race ở mức viết/đọc nhưng **vẫn sai security model** nếu nhiều identities dùng cùng value slot. Thread safety không đồng nghĩa authorization isolation.

## 32. Tình huống sự cố thường gặp

### 32.1. Login 200, API vẫn 401

**Hiện tượng:** `POST /account/login` thành công, nhưng `GET /api/orders` không mang SID.

**Nguyên nhân:** server không set `Path`; default path là `/account`, không khớp `/api`.

**Xử lý:** server set `Path=/` nếu thực sự host-wide; hoặc cho API path vào cùng scope; test URL thực qua gateway.

### 32.2. Cookie của user A xuất hiện trong request B

**Hiện tượng:** RestClient singleton dùng `defaultCookie("SID", aliceSid)`; tất cả callers có Alice's identity.

**Nguyên nhân:** session credential bị gắn ở client-bean scope thay vì request/user scope.

**Xử lý:** bỏ default session cookie, dùng per-request authenticated identity + isolated session store; test A/B concurrent.

### 32.3. Cookie host-only không gửi qua sibling subdomain

**Hiện tượng:** `auth.partner.example.invalid` phát cookie không có Domain, `api.partner.example.invalid` không nhận.

**Nguyên nhân:** host-only matching đúng thiết kế.

**Xử lý:** nếu đối tác thực sự cần share, cấu hình Domain parent phù hợp với security review; hoặc dùng token exchange/SSO theo hợp đồng. Không tự vượt cookie policy bằng copy Cookie header sang sibling.

### 32.4. Một cookie không bị xóa sau logout

**Hiện tượng:** API logout trả `Set-Cookie: SID=; Path=/; Max-Age=0`, nhưng request `/api/orders` vẫn có SID.

**Nguyên nhân:** SID cũ có `Path=/api`; logout xóa entry tại Path khác.

**Xử lý:** expire đúng name/Domain/Path, revoke server-side session và test cả browser/java client.

### 32.5. Cookie còn Max-Age nhưng server trả 401

**Hiện tượng:** SID còn hạn theo client nhưng partner từ chối.

**Nguyên nhân:** session revoked, idle timeout, server clock/state, password reset hoặc server không đồng bộ state.

**Xử lý:** xử lý 401 thành controlled re-auth/reconciliation; không tự kéo dài Max-Age hoặc retry nguy hiểm.

### 32.6. HTTPS chạy, HTTP staging không có SID

**Hiện tượng:** browser trả login success nhưng request qua HTTP trong test không gửi Secure cookie.

**Nguyên nhân:** `Secure` hoạt động đúng; không nên hạ security policy chỉ để test pass.

**Xử lý:** dùng HTTPS test/staging với test CA phù hợp, không disable Secure trên production sessions.

### 32.7. Set-Cookie có Expires bị parser cắt đôi

**Hiện tượng:** cookie B có Expires `Wed, 21 Oct...` nhưng code `split(",")` làm mất/biến dạng.

**Nguyên nhân:** gộp `Set-Cookie` thành một chuỗi generic comma-separated.

**Xử lý:** giữ từng header field, dùng parser cookie; test nhiều Set-Cookie.

### 32.8. Session bị cache ở CDN/proxy

**Hiện tượng:** user B nhận dữ liệu cá nhân user A dù cookie jar tách biệt.

**Nguyên nhân:** shared HTTP cache lưu response chứa nội dung cá nhân do thiếu `Cache-Control` hoặc cache key sai. `Set-Cookie` tự nó không ngăn cache.

**Xử lý:** `Cache-Control: private, no-store` cho sensitive responses, kiểm CDN/gateway policies và auth/tenant cache isolation.

### 32.9. Java test pass nhưng browser cross-site request không gửi cookie

**Hiện tượng:** OkHttp/HttpClient gửi SID nhưng browser không gửi cho iframe/fetch cross-site.

**Nguyên nhân:** browser `SameSite`, `Secure`, third-party cookie restrictions, CORS credentials hoặc partitioned state không được Java cookie jar mô phỏng.

**Xử lý:** browser test đúng top-level site, HTTPS, SameSite/CORS/credentials và privacy mode; không sửa host-only/domain bằng cách mở rộng scope bừa.

### 32.10. Prefix __Host- bị từ chối

**Hiện tượng:** browser bỏ cookie `__Host-SID` khi server gửi `Domain=example.com`.

**Nguyên nhân:** prefix yêu cầu no Domain, Path=/, Secure và HTTPS origin.

**Xử lý:** bỏ Domain, set Path=/ và Secure; nếu thực sự cần subdomain sharing, dùng tên cookie khác, scope chặt và security review.

## 33. Những hiểu lầm cần tránh

1. **“Cookie là cache HTTP.”** Sai: state jar và representation cache khác nhau.
2. **“Set-Cookie chứa giá trị phải gửi nguyên trong request Cookie.”** Sai: request chỉ có cookie-pairs.
3. **“Nhiều Set-Cookie có thể split theo dấu phẩy.”** Sai: Expires có dấu phẩy.
4. **“Không có Domain nghĩa là mọi subdomain cùng nhận.”** Sai: host-only.
5. **“Domain=api.example.com tương đương không có Domain.”** Sai: domain cookie có thể bao phủ subdomains.
6. **“Domain=.example.com khác Domain=example.com.”** Leading dot bị bỏ qua theo browser hiện đại.
7. **“Có thể set Domain bất kỳ.”** Sai: phải match host/parent hợp lệ, không public suffix theo browser policy.
8. **“Cookie bị khóa theo port.”** Sai: port không nằm trong cookie scope.
9. **“Path=/api sẽ khớp /apis.”** Sai: path segment boundary.
10. **“Bỏ Path nghĩa là Path=/.”** Sai: có default-path theo URL set.
11. **“Path chặn ứng dụng khác cùng host đọc/gọi API.”** Không phải security boundary.
12. **“Secure là mã hóa cookie khi lưu ở disk.”** Sai: hạn chế gửi qua kết nối không an toàn.
13. **“Secure tương đương HttpOnly.”** Sai: hai flags khác nhau.
14. **“HttpOnly ngăn mọi CSRF.”** Sai: browser vẫn gửi cookie trong requests hợp lệ.
15. **“SameSite ngăn CSRF trong mọi trường hợp.”** Sai: defense-in-depth, browser semantics.
16. **“Java HttpClient tự có browser jar mặc định.”** Không: cần cấu hình CookieHandler, behavior không nhất thiết như browser.
17. **“WebClient.cookie tự lưu Set-Cookie cho lần sau.”** Không: đây là request cookie API.
18. **“RestClient.defaultCookie an toàn cho session user trong singleton bean.”** Sai: cross-user leakage.
19. **“CookieStore dùng chung là an toàn vì thread-safe.”** Sai: thread safety không có identity isolation.
20. **“Connection pool riêng là đủ để tách user sessions.”** Không: cần cookie stores theo identity.
21. **“Max-Age bắt đầu lại sau mỗi request.”** Không: không tự gia hạn nếu server không set lại.
22. **“Expires thắng Max-Age khi cả hai có mặt.”** Không: Max-Age ưu tiên.
23. **“Session cookie chắc chắn mất khi đóng tab.”** Không: browser/session restore/lifecycle khác nhau.
24. **“Max-Age còn 15 phút nghĩa server chắc chắn chấp nhận SID.”** Không: server có thể revoke.
25. **“Max-Age=0 ở Path=/ xóa luôn SID tại Path=/api.”** Không: scope phải đúng.
26. **“Logout chỉ cần xóa cookie local.”** Không: cần server-side invalidation.
27. **“Set-Cookie làm response tự không cache được.”** Sai theo RFC 9111.
28. **“Cache-Control max-age là thời hạn SID.”** Sai: response cache TTL khác cookie TTL.
29. **“Vary: Cookie tự sửa mọi cross-user cache leak.”** Không: cần cache policy/identity isolation.
30. **“401 luôn nên retry POST với SID mới.”** Sai: idempotency và unknown outcome.
31. **“Cookie __Host- tên đúng là tự an toàn với mọi Java parser.”** Không: client phải enforce prefix rules.
32. **“SameSite trong JDK test chứng minh browser cookie behavior.”** Không: phải test browser thật.
33. **“Set-Cookie từ redirect origin không cần kiểm URL.”** Sai: mỗi hop có trust boundary riêng.
34. **“Có thể log SID để debug vì nó chỉ là mã ngẫu nhiên.”** Sai: SID thường là bearer credential.
35. **“Không dùng cookie nữa thì không cần tắt jar.”** Nếu backend tự lưu cookie không cần thiết, nên xem xét disable cookie management.

## 34. Checklist production

- [ ] Đã xác định cookie dùng cho user session, machine session hay không dùng cookie.
- [ ] Phân biệt `Set-Cookie` response và `Cookie` request; không copy attributes sang Cookie.
- [ ] Giữ từng `Set-Cookie` header riêng, không split theo dấu phẩy.
- [ ] Cookie jar policy đúng với Domain/Path/Secure/Max-Age/Expires và target transport.
- [ ] Host-only được ưu tiên khi không cần chia sẻ subdomains.
- [ ] Domain được thiết lập tối thiểu, không dùng public suffix hoặc parent quá rộng.
- [ ] Đã test hostname canonicalization, subdomain boundary, IDN và cross-origin behavior.
- [ ] Không coi port là isolation boundary của cookies.
- [ ] Path được set tường minh cho session quan trọng; default-path được test.
- [ ] Không xem Path là authorization boundary.
- [ ] Session cookies dùng `Secure`, `HttpOnly` và `SameSite` phù hợp.
- [ ] Nếu dùng `__Host-`, có `Path=/`, `Secure` và không `Domain`.
- [ ] Max-Age/Expires precedence và expired-cookie handling được kiểm.
- [ ] Cookie deletion dùng cùng name/Domain/Path và server-side session revocation.
- [ ] Server session TTL/idle timeout được tách khỏi browser cookie expiry.
- [ ] Có kế hoạch session rotation/refresh và controlled re-login sau 401.
- [ ] JDK HttpClient dùng `CookieManager` tường minh nếu cần, không dựa global handler.
- [ ] Apache CookieStore/HttpClientContext được partition theo user/tenant.
- [ ] RestClient/WebClient request cookie APIs không bị nhầm với automatic cookie jar.
- [ ] Không đặt user SID trong singleton `defaultCookie`.
- [ ] Nếu upstream stateless, cân nhắc disable cookie management để giảm rò state.
- [ ] Có allowlist URI/scheme/host/port, TLS verification, proxy/egress policy.
- [ ] Redirects disabled hoặc được kiểm từng hop, không leak Cookie qua origins.
- [ ] Không copy inbound Cookie của user vào outbound partner nếu thiếu trust contract.
- [ ] Cookie persistence có encryption/permissions/retention phù hợp.
- [ ] Không log Cookie/Set-Cookie, raw SID, credentials hoặc query tokens.
- [ ] Personalized responses có Cache-Control thích hợp (`private, no-store` khi cần).
- [ ] Không nhầm cookie Max-Age với HTTP Cache-Control max-age.
- [ ] Có tests host-only/Domain, Path/default-path, Secure, expiry và deletion.
- [ ] Có tests per-identity jar isolation, concurrent login/refresh và logout.
- [ ] Có tests proxy rewrite, redirect/cross-origin, port và TLS.
- [ ] Browser-specific SameSite/third-party/CHIPS behavior được test trong browser thật.
- [ ] Có metrics expiry/reuse/auth failures mà không tạo credential leak.
- [ ] Tình huống unknown outcome của POST được xử lý bằng idempotency/reconciliation.

## 35. Câu hỏi và bài tập tự kiểm tra

1. `Set-Cookie` và `Cookie` khác nhau về chiều truyền và cấu trúc header thế nào?
2. Vì sao không được ghép nhiều `Set-Cookie` bằng dấu phẩy?
3. Host-only cookie là gì? Khi nào được tạo?
4. `Domain=api.example.com` khác không khai báo Domain ở host `api.example.com` thế nào?
5. Tại sao leading dot trong `Domain=.example.com` không tạo scope riêng?
6. Public suffix là gì, vì sao `Domain=co.uk` phải bị từ chối trong browser policy?
7. Vì sao Domain matching cần ranh giới label, không chỉ `endsWith(domain)`?
8. Một cookie `Domain=example.com` có thể được gửi tới port 8443 không?
9. Path `/api` có match `/apis` hay `/api/v1`? Giải thích thuật toán.
10. Khi response ở `/account/login` không khai Path, default-path là gì?
11. Vì sao reverse proxy path rewrite có thể khiến cookie biến mất?
12. `Secure` bảo vệ điều gì? Có mã hóa cookie trên disk không?
13. `Secure` khác `HttpOnly` và `SameSite` như thế nào?
14. Cookie `__Host-SID` phải có những attributes gì?
15. Nếu cookie có `Max-Age=900` và `Expires` năm 2015, điều nào điều khiển expiry?
16. Tại sao cookie session có thể còn tồn tại sau browser restart?
17. Vì sao Max-Age không tự gia hạn mỗi khi request được gửi?
18. Logout cần dùng Domain/Path thế nào để xóa đúng cookie?
19. Vì sao xóa cookie ở client không đồng nghĩa server SID đã vô hiệu?
20. Tại sao hai cookies `SID` khác Paths có thể gây lỗi auth parser?
21. Khi nào dùng JDK `HttpClient.Builder.cookieHandler`?
22. `CookiePolicy.ACCEPT_ORIGINAL_SERVER` có bảo đảm SameSite/CHIPS/PSL đầy đủ không?
23. Vì sao `CookieHandler.setDefault` có thể không phù hợp multi-tenant app?
24. Khi dùng RestClient 6.2 `.cookie("SID", value)`, thuộc tính Domain/Path/expiry có tự được kiểm không?
25. WebClient `ClientResponse.cookies()` có tự tạo session jar cho lần gọi sau không?
26. Apache `HttpClientContext.setCookieStore` giúp cô lập session thế nào?
27. Tại sao thread-safe global CookieStore vẫn nguy hiểm cho nhiều users?
28. Một redirect qua host khác có thể làm lộ cookie trong trường hợp nào?
29. Cookie và HTTP cache khác nhau ở key, TTL và data stored ra sao?
30. Có `Set-Cookie` trên response thì shared cache có tự từ chối lưu không?
31. `Cache-Control: no-store` khác `no-cache` ra sao?
32. Với login trả 200 nhưng call `/api/orders` không có SID, bạn kiểm tra những gì?
33. Thiết kế test với hai users A/B và shared Apache pool nhưng stores riêng.
34. Thiết kế test `Set-Cookie: SID=...; Path=/api; Secure; Max-Age=600` qua HTTPS và HTTP.
35. Hãy mô tả một cookie-based partner adapter có host allowlist, per-identity store, session refresh, safe redirects và no-store cho sensitive responses.

## 36. Tài liệu tham khảo

- **RFC 6265 — HTTP State Management Mechanism:** Domain matching, host-only flag, default-path, path-match, Secure, Max-Age/Expires và user-agent storage model. https://www.rfc-editor.org/rfc/rfc6265
- **IETF HTTP Working Group — draft-ietf-httpbis-rfc6265bis:** cập nhật cookie processing, prefixes, SameSite, public suffix và browser-oriented behavior. Là Internet-Draft, cần kiểm trạng thái trước khi viện dẫn như RFC. https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/
- **MDN — Set-Cookie:** Domain, Path, Secure, HttpOnly, SameSite, Max-Age, Expires, prefixes và Partitioned. https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie
- **MDN — Secure cookie configuration:** nguyên tắc cookie scope và security attributes. https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Cookies
- **RFC 9111 — HTTP Caching:** Cookie vs response cache; `Set-Cookie` không tự ngăn caching, `private/no-store/no-cache`. https://www.rfc-editor.org/rfc/rfc9111
- **Java SE 17 — CookieManager:** cookie accept policy và CookieStore. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/CookieManager.html
- **Java SE 17 — HttpCookie:** domain, path, secure, httpOnly, maxAge/hasExpired. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/HttpCookie.html
- **Java SE 17 — CookiePolicy:** ACCEPT_ORIGINAL_SERVER, ACCEPT_NONE, ACCEPT_ALL. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/CookiePolicy.html
- **Java SE 17 — HttpClient.Builder:** `cookieHandler`, proxy, redirects, TLS và timeout. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Spring Framework 6.2 — RestClient.RequestHeadersSpec:** `cookie`/`cookies` methods introduced in 6.2. https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/client/RestClient.RequestHeadersSpec.html
- **Spring Framework — Rest Clients reference:** RestClient builder/defaultCookie và message handling. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient Builder:** `defaultCookie`, filters, connector và request configuration. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Spring Framework — WebClient request/response:** request cookie methods, response cookies, exchangeToMono. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Spring Framework 6.2 — ResponseCookie Javadoc:** cookie builder, Domain/Path/Secure/HttpOnly/SameSite/Max-Age. https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/http/ResponseCookie.html
- **Apache HttpClient 5.6 — CookieStore:** add/get/clear semantics. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/cookie/CookieStore.html
- **Apache HttpClient 5.6 — BasicCookieStore:** thread-safe store và cookie state. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/cookie/BasicCookieStore.html
- **Apache HttpClient 5.6 — HttpClientBuilder:** `setDefaultCookieStore` và `disableCookieManagement`. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html
- **Apache HttpClient 5.6 — CookieSpec:** parse/validate/match cookie for origin. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/cookie/CookieSpec.html
- **OkHttp — CookieJar:** `saveFromResponse`/`loadForRequest` và jar lifecycle. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-cookie-jar/
- **Public Suffix List:** danh sách suffix được browsers dùng cho Domain restrictions/site calculation. https://publicsuffix.org/
- **OWASP — Session Management Cheat Sheet:** secure session ID, lifetime, renewal, logout và cookie flags. https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- **OWASP — Cross-Site Request Forgery Prevention Cheat Sheet:** CSRF tokens, SameSite và Origin checks. https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html

**Ghi nhớ:** Một cookie chỉ nên được gửi khi **host/Domain khớp, Path khớp, Secure phù hợp, chưa hết hạn và các cookie policies khác cho phép**. Bỏ `Domain` thường tạo host-only cookie an toàn hơn; `Path` chỉ định nơi gửi chứ **không** là authorization boundary; `Max-Age` thắng `Expires` khi cả hai hợp lệ. Trong Java, **CookieManager/CookieStore phải thuộc đúng identity**, còn `RestClient.cookie`/`WebClient.cookie` chỉ gắn value vào request, không tự thực thi browser cookie policy. Đừng nhầm cookie expiry với server session TTL hoặc HTTP cache TTL; bảo vệ cả cookie jar, response caching, redirect và mạng đích bằng kiểm thử HTTP thực.
