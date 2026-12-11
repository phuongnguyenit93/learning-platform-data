# Phân biệt CORS trên trình duyệt với lời gọi Java phía máy chủ

## 1. Bối cảnh và mục tiêu học tập

Bài thuộc chương **Hợp đồng và dữ liệu** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng tới xây dựng HTTP client đáng tin cậy cho tích hợp dịch vụ: chọn URI, method, header và body; xử lý response; xác thực; timeout, retry và connection pooling; quan sát và kiểm thử lỗi mạng bất thường.

Một tình huống rất phổ biến:

- Frontend React chạy tại `https://app.example.com`.
- Partner API chạy tại `https://api.partner.example`.
- Java backend Order Service chạy trong môi trường máy chủ và dùng Spring `RestClient` hoặc `WebClient` gọi đúng API đó.
- Trên browser, `fetch` báo *blocked by CORS policy*; nhưng Java backend, `curl` hoặc Postman gọi được và trả HTTP 200.

Điều này **không mâu thuẫn**. CORS (*Cross-Origin Resource Sharing*) là một cơ chế mà **trình duyệt áp dụng** để quyết định script của một origin có được đọc response từ origin khác hay không. CORS không phải tính năng được kích hoạt trong TCP, TLS hay HTTP server để “cấm toàn Internet gọi API”, và Java HTTP client phía máy chủ không có chính sách cùng nguồn (*same-origin policy*) của browser.

Sau bài này, bạn có thể:

1. Phân biệt origin, same-origin, same-site và cross-origin request.
2. Đọc/giải thích các CORS headers và quá trình preflight `OPTIONS`.
3. Hiểu tại sao `fetch` trong browser bị chặn trong khi Java `HttpClient`, `RestClient` và `WebClient` vẫn gọi được.
4. Thiết kế CORS configuration đúng cho Spring MVC, Spring Security và Spring WebFlux.
5. Kết hợp CORS với credentials, cookies, OAuth Bearer tokens và CSRF mà không đánh đồng các cơ chế bảo mật.
6. Phân biệt lỗi HTTP 401/403/404/500, timeout/DNS/TLS và lỗi CORS hiển thị ở browser.
7. Chọn kiến trúc frontend → BFF/backend → Partner API phù hợp, không dùng proxy như một cách vô hiệu hóa bảo mật.
8. Kiểm thử bằng browser thật, `curl`, MockMvc/WebTestClient và integration server để chứng minh đúng scope origin/method/header.

**Phạm vi:** trình duyệt hiện đại theo Fetch/CORS model, Java 17+, Spring Framework 6.x và Spring Boot 3.x. Chi tiết mã Spring cần được điều chỉnh theo dependency đã khóa của dự án; CORS behavior còn bị ảnh hưởng bởi gateway/CDN/reverse proxy và chính sách cookie của browser. Ví dụ sử dụng domain minh họa, không phải hệ thống thật.

## 2. Origin là gì?

Một **origin** được xác định cơ bản bởi bộ ba:

```text
(scheme, hostname, effective port)
```

Ví dụ nếu trang hiện tại là `https://app.example.com:443`:

| URL được gọi | Same-origin? | Lý do |
|---|---|---|
| `https://app.example.com/api/orders` | Có | Cùng scheme, host, effective port |
| `https://app.example.com:443/api/orders` | Có | Port 443 là mặc định HTTPS |
| `https://app.example.com:8443/api/orders` | Không | Khác port |
| `http://app.example.com/api/orders` | Không | Khác scheme (và port mặc định) |
| `https://api.example.com/orders` | Không | Khác hostname |
| `https://partner.example.org/orders` | Không | Khác hostname/domain |
| `https://app.example.com/other/path` | Có | Path khác không tạo origin mới |

CORS không chỉ kiểm tra domain cấp cao. `app.example.com` và `api.example.com` là **hai origins khác nhau** dù có thể cùng registrable site. Đó là lý do cấu hình cookie `SameSite` và chính sách CORS không hoàn toàn tương đương.

### 2.1. Same-origin policy là ranh giới browser

Một script tại `https://app.example.com` không mặc định được đọc dữ liệu tùy ý từ `https://api.partner.example` qua `fetch`. Nếu được phép tự do làm vậy, một website độc hại có thể cố đọc nội dung từ các website khác mà người dùng đã đăng nhập.

CORS cho phép **resource server chủ động nói với browser** rằng response của nó có thể được chia sẻ với script đến từ những origins nào. Browser kiểm tra chính sách này và có thể cho phép JavaScript đọc response.

**Không phải mọi request cross-origin đều bị ngăn gửi.** Nhiều cross-origin requests như link navigation, form submission hoặc một số resource loads đã được browser hỗ trợ từ lâu, với những quy tắc khác. CORS chủ yếu quyết định **quyền truy cập cross-origin response qua các API chịu điều chỉnh bởi Fetch/CORS**; preflight còn có thể kiểm tra trước khi gửi một loại request nhất định.

### 2.2. Origin header không phải credentials

Một browser CORS request thường có header:

```http
Origin: https://app.example.com
```

Header này xác định origin của script/request theo browser. Nó **không chứng minh người dùng đã đăng nhập**, không xác thực access token và không đủ điều kiện cấp quyền đọc dữ liệu theo tenant.

Java, `curl` hoặc một client tự viết có thể tự thêm giá trị `Origin`. Server không được coi `Origin: https://trusted.example` là authentication. CORS chỉ là một lớp kiểm soát ở browser; resource server vẫn phải xác minh Authorization/cookie, scope, permission và tenant.

### 2.3. Browser console và Network tab cho biết hai chuyện khác nhau

Browser có thể ghi “blocked by CORS policy” dù phía server đã nhận request và hoàn thành xử lý. Lý do: **response bị JS chặn đọc**, không nhất thiết request chưa được gửi.

Riêng một preflight bị từ chối có thể ngăn browser gửi **actual request** sau đó. Khi debug, cần xem browser gửi `OPTIONS`, actual `POST/GET` hay cả hai, thay vì chỉ đọc dòng lỗi trên console.

## 3. Luồng CORS không cần preflight: request có thể được gửi nhưng response bị chặn đọc

Giả sử trang `https://app.example.com` chạy:

```javascript
const response = await fetch("https://api.partner.example/public/status");
const data = await response.json();
console.log(data);
```

Khi request có dạng đủ điều kiện là *CORS-safelisted request*, browser thường **không cần preflight**; nó gửi actual request với `Origin`, rồi kiểm tra response.

```mermaid
sequenceDiagram
    participant JS as Script tại app.example.com
    participant B as Browser CORS enforcement
    participant API as api.partner.example
    JS->>B: fetch GET /public/status
    B->>API: GET /public/status + Origin
    API-->>B: 200 OK, body JSON
    alt Response có ACAO cho phép app.example.com
        B-->>JS: Response được đọc
    else Response thiếu/không khớp ACAO
        B-->>JS: CORS failure (không đọc được body)
    end
```

Response cho phép:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin

{"status":"UP"}
```

Response không cho phép:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"status":"UP"}
```

Trong trường hợp thứ hai, server vẫn có thể đã trả HTTP 200 qua mạng, nhưng `fetch` phía JavaScript thường bị reject bằng lỗi mạng ở tầng Fetch/CORS (ví dụ `TypeError: Failed to fetch`), và code không được truy cập JSON body.

**Không suy “API đã trả 200 thì browser phải đọc được”.** HTTP thành công và CORS approval là hai điều kiện khác nhau.

### 3.1. “Simple request” là cách gọi dễ gây hiểu nhầm

Thuật ngữ thông dụng *simple request* gần với tập request tránh preflight khi chỉ dùng method/headers/content type nằm trong điều kiện safelist. Một số ví dụ thường gặp:

- Method `GET`, `HEAD` hoặc `POST`.
- Không có custom request headers không thuộc safelist.
- Với `POST`, Content-Type thuộc tập được safelist như `application/x-www-form-urlencoded`, `multipart/form-data` hoặc `text/plain` (còn có các điều kiện liên quan).
- Giá trị của safelisted headers cũng phải thỏa điều kiện do Fetch quy định.

**JSON POST với `Content-Type: application/json` thường dẫn tới preflight.** Header `Authorization` (Bearer token) và custom `X-Tenant-ID` cũng thường khiến browser yêu cầu preflight.

Một request không cần preflight **không có nghĩa được mặc định cho phép đọc response**. Browser vẫn kiểm tra `Access-Control-Allow-Origin` của actual response.

## 4. Preflight OPTIONS: browser hỏi trước khi gửi actual request

Một SPA muốn gọi:

```javascript
const response = await fetch("https://api.partner.example/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer example-access-token",
    "X-Request-Id": "req-123"
  },
  body: JSON.stringify({sku: "ABC", quantity: 1})
});
```

Ở đây `POST` tự thân không phải vấn đề, nhưng `application/json`, `Authorization` và `X-Request-Id` thường cần preflight. Browser gửi một request `OPTIONS` trước, thông báo method và các tên header dự kiến:

```http
OPTIONS /orders HTTP/1.1
Host: api.partner.example
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type,x-request-id
```

Server có thể trả:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-Id
Access-Control-Max-Age: 600
Vary: Origin
Vary: Access-Control-Request-Method
Vary: Access-Control-Request-Headers
```

Sau khi browser kiểm tra response preflight thỏa mãn yêu cầu, browser mới gửi actual POST. Nếu preflight bị từ chối hoặc không đủ headers, actual POST có thể **không được gửi**.

```mermaid
sequenceDiagram
    participant JS as JavaScript
    participant B as Browser
    participant API as Partner API
    JS->>B: fetch POST JSON + Authorization
    B->>API: OPTIONS + Origin + Access-Control-Request-*
    alt Preflight hợp lệ
        API-->>B: 204 + ACAO + ACAM + ACAH
        B->>API: POST + Authorization + JSON body
        API-->>B: HTTP response + CORS headers
        B-->>JS: Cho phép đọc response nếu actual response hợp lệ
    else Preflight không hợp lệ
        API-->>B: 401/403/404 hoặc thiếu CORS headers
        B-->>JS: CORS failure; không gửi actual POST
    end
```

### 4.1. Preflight không phải request nghiệp vụ

`OPTIONS` dùng để hỏi browser về CORS permission; nó không mang JSON body của actual POST và không phải một yêu cầu tạo order. Trong preflight thông thường, browser **không gửi cookies/authorization credentials** như actual request, nên nếu authentication filter buộc preflight phải có Bearer token thì request thường bị trả 401 trước khi CORS policy được đánh giá.

Cách đúng là đặt xử lý CORS **trước những security rules cần authenticated identity của actual request**. Chỉ cho phép preflight không làm actual POST được bỏ qua authentication. Actual endpoint vẫn phải kiểm tra token, scope và quyền tenant.

### 4.2. Preflight caching không phải data caching

`Access-Control-Max-Age` cho phép browser cache **kết quả kiểm tra preflight** trong giới hạn của user agent. Nó không phải TTL cho JSON response hoặc access token, không đảm bảo mọi browser sẽ cache đúng số giây đã khai báo; user agents có giới hạn riêng và cache key theo các chiều liên quan như origin, target, method, headers.

Một số request vẫn có preflight dù đã đặt `Max-Age` do browser cache miss, credential mode, request headers mới, URL khác, network partition, browser policy hoặc thời hạn hết. Tối ưu preflight là công việc sau khi correctness và security đã đúng.

### 4.3. Error response vẫn cần CORS headers

Nếu preflight hợp lệ và actual POST bị từ chối vì token hết hạn (401) hoặc thiếu quyền (403), browser **vẫn cần CORS headers của actual response** để JavaScript đọc status/body lỗi:

```http
HTTP/1.1 401 Unauthorized
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/problem+json

{"type":"about:blank","title":"Unauthorized","status":401}
```

Nếu gateway hoặc security filter chỉ gắn CORS headers cho response 2xx, frontend có thể thấy một lỗi CORS thay cho lỗi 401 thật. Khi debug, kiểm tra đường xử lý lỗi trên load balancer, reverse proxy, security filter, controller advice và CDN.

## 5. Các header CORS quan trọng

| Header | Xuất hiện trong | Vai trò |
|---|---|---|
| `Origin` | Browser request | Origin nơi request bắt đầu |
| `Access-Control-Request-Method` | Preflight request | Actual HTTP method dự kiến |
| `Access-Control-Request-Headers` | Preflight request | Tên các non-safelisted headers dự kiến |
| `Access-Control-Allow-Origin` | Preflight và actual response | Origin mà server cho phép script đọc response |
| `Access-Control-Allow-Methods` | Preflight response | Các methods được phép trong CORS preflight |
| `Access-Control-Allow-Headers` | Preflight response | Các request header names được phép |
| `Access-Control-Allow-Credentials` | Response khi dùng credentialed CORS | Browser có thể expose response khi credentials mode yêu cầu và các điều kiện khác thỏa |
| `Access-Control-Expose-Headers` | Actual response | Những response headers bổ sung JS được phép đọc |
| `Access-Control-Max-Age` | Preflight response | Cache permission preflight trong giới hạn browser |
| `Vary: Origin` | Response qua cache/proxy | Tránh cache trả CORS variant cho origin khác |

### 5.1. Allow-Origin wildcard và cụ thể

```http
Access-Control-Allow-Origin: *
```

Có thể thích hợp cho **public resources không sử dụng credentials** được phép truy cập cross-origin rộng rãi.

```http
Access-Control-Allow-Origin: https://app.example.com
```

Chỉ định origin được chấp nhận. Với credentials (cookie hoặc các credentials theo Fetch mode), browser không chấp nhận `Access-Control-Allow-Origin: *` để expose response. Khi dùng credentialed CORS, server cần phản hồi một origin cụ thể được allowlist và `Access-Control-Allow-Credentials: true` khi tương ứng.

**Không tạo `Access-Control-Allow-Origin` bằng cách echo bất kỳ `Origin` nào mà không validate.** “Reflect mọi origin” với credentials tạo khả năng website bất kỳ đọc dữ liệu phiên người dùng nếu cookie vẫn được gửi và browser policy cho phép.

### 5.2. Allow-Headers và Expose-Headers là hai hướng khác nhau

`Access-Control-Allow-Headers` nói **request headers** nào browser được phép gửi trong actual cross-origin request sau preflight.

`Access-Control-Expose-Headers` nói **response headers** nào JS được phép đọc ngoài các response headers được CORS-safelisted sẵn.

Ví dụ backend trả:

```http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: Location, X-Request-Id
Location: /orders/ord-123
X-Request-Id: req-123
```

Frontend có thể đọc:

```javascript
const response = await fetch(url, options);
const location = response.headers.get("Location");
const requestId = response.headers.get("X-Request-Id");
```

Nếu thiếu `Expose-Headers`, browser có thể vẫn cho phép đọc body và status, nhưng JS không đọc được các headers không thuộc safelist. Dùng `Expose-Headers` **không** thay thế `Allow-Headers`.

### 5.3. CORS header khác header security chung

CORS không thay thế:

- `Authorization` hoặc cookie session authentication.
- `Content-Security-Policy`, `X-Content-Type-Options` và các security headers khác.
- `Cross-Origin-Resource-Policy`, `Cross-Origin-Embedder-Policy` hoặc isolation headers có semantics khác.
- CSRF protection với request có cookie.
- Tenant authorization, quota, rate limit và SSRF defenses.

Thiết kế API cần tách riêng từng kiểm soát; không dùng tên “cross-origin security” để gom các cơ chế không tương đương.

## 6. Credentials, cookies, Authorization và CSRF

### 6.1. Fetch credentials mode ảnh hưởng gì?

Mặc định `fetch` dùng `credentials: "same-origin"`; browser thường không tự gửi cross-origin cookies với một `fetch` cross-origin nếu không chọn credential mode phù hợp.

Khi API dùng cookie session và frontend cần cross-origin cookies, mã có thể là:

```javascript
const response = await fetch(
  "https://api.example.com/account/profile",
  {
    method: "GET",
    credentials: "include"
  }
);
```

Khi đó để JS đọc response, CORS response phải thỏa các điều kiện phù hợp, thường có:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Cookie vẫn chịu chính sách cookie riêng.** `credentials:"include"` không ép browser gửi mọi cookie: `Domain`, `Path`, `Secure`, `SameSite`, partitioned/third-party cookie policies, tracking prevention và user settings có thể chặn. Một cross-origin request cùng site và một cross-site request khác nhau về cookie policy, dù cả hai có thể cần CORS.

### 6.2. Bearer token không biến CORS thành OAuth

Khi frontend chủ động thêm:

```http
Authorization: Bearer <access-token>
```

`Authorization` thường không phải CORS-safelisted request header, nên browser có thể preflight và `Access-Control-Allow-Headers` cần cho phép `Authorization`.

Tuy nhiên:

- CORS không xác minh token.
- CORS không bảo đảm access token có đúng issuer, audience hoặc scope.
- Server vẫn phải trả 401/403 theo token/permission policy.
- Không nhét refresh token hoặc client secret của confidential OAuth client vào frontend chỉ để tránh xây backend.
- Việc script có thể truy cập access token trong browser có threat model riêng về XSS/storage; đây không phải vấn đề có thể xử lý chỉ bằng CORS.

### 6.3. CORS không phải CSRF protection

**CSRF** xảy ra khi trình duyệt gửi credential như session cookie theo một request do một origin không tin cậy kích hoạt, và server vô tình chấp nhận thao tác do credential được tự động đính kèm.

Một request cross-origin thuộc loại không cần preflight có thể **đã được gửi và gây side effect** ngay cả khi response không có `Access-Control-Allow-Origin`, vì CORS chỉ chặn đọc response. Do đó:

- CORS không thay thế CSRF token/Origin-Referer checking/SameSite controls theo mô hình ứng dụng.
- Dùng `SameSite`, `Secure`, `HttpOnly` thích hợp cho cookie, nhưng vẫn cần đánh giá CSRF cho kiến trúc cụ thể.
- Với session-cookie POST/PUT/PATCH/DELETE, Spring Security CSRF policy phải được xem xét; không tắt CSRF chỉ vì đã cấu hình CORS.
- Khi dùng Bearer token chỉ được JavaScript tự gắn và không dựa vào browser-ambient credentials, CSRF risk model khác cookie session; vẫn phải phòng XSS, token leakage và business authorization.

### 6.4. Access-Control-Allow-Origin: null là rủi ro khi không hiểu origin

Một số context như sandboxed document hoặc `file:` có thể tạo origin được serialize thành `null`. Cấu hình cho phép `Origin: null` một cách rộng rãi có thể cho phép các context không tin cậy truy cập dữ liệu. Không coi chuỗi `null` là một origin “vô hại”.

## 7. Java phía máy chủ không bị browser CORS chặn

Giờ xét cùng một API `https://api.partner.example/orders`.

```mermaid
flowchart TD
    B[Browser tại app.example.com] -->|fetch cross-origin| F[Browser Fetch / CORS policy]
    F -->|Preflight hoặc actual HTTP| API[Partner API]
    API -->|ACAO / ACAC / headers| F
    F -->|Cho phép hoặc chặn script đọc response| B

    J[Java Order Service] -->|RestClient / WebClient / HttpClient| API
    API -->|HTTP response| J
```

Với Java phía máy chủ:

1. Java xây request đúng URL, method, headers và credentials.
2. HTTP client gửi request qua DNS/TCP/TLS (và connection pool/proxy nếu có).
3. Server trả response status, headers, body hoặc transport error.
4. Java xử lý status, body, timeout, error, retry theo code của ứng dụng.

**Không có một browser same-origin policy tự động ngăn Java đọc HTTP response chỉ vì host khác với origin của frontend.** Java HTTP client thường không tự gửi CORS preflight `OPTIONS` trước `GET/POST` và không tự yêu cầu `Access-Control-Allow-Origin` để đọc body.

Đây là **sự khác biệt chính** của bài.

### 7.1. Ví dụ cùng request trong browser và Java

Browser:

```javascript
const response = await fetch(
  "https://api.partner.example/orders/ord-42",
  {
    headers: {
      Authorization: "Bearer example-access-token"
    }
  }
);
const order = await response.json();
```

Request này có thể preflight vì `Authorization` và bị browser chặn nếu Partner API không cho origin `https://app.example.com`.

Java `RestClient`:

```java
import org.springframework.web.client.RestClient;

RestClient partnerClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .build();

OrderDto order = partnerClient.get()
        .uri("/orders/{id}", "ord-42")
        .headers(headers -> headers.setBearerAuth(
                tokenProvider.tokenFor("partner-orders-api")))
        .retrieve()
        .body(OrderDto.class);
```

Ở đây `OrderDto` và `tokenProvider` là abstractions do ứng dụng cung cấp. Java không kiểm tra CORS; nếu API trả 401/403 hoặc lỗi JSON, Spring vẫn xử lý theo HTTP/error policy. Phải cấu hình TLS trust, timeout, connection pool, token audience/scope và log redaction trước khi chạy production.

### 7.2. JDK HttpClient cũng tương tự

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient httpClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://api.partner.example/orders/ord-42"))
        .timeout(Duration.ofSeconds(8))
        .header("Authorization",
                "Bearer " + tokenProvider.tokenFor("partner-orders-api"))
        .GET()
        .build();

HttpResponse<String> response = httpClient.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "Partner HTTP status: " + response.statusCode());
}
```

Không có `Origin` bắt buộc hay `OPTIONS` tự động. Nếu bạn chủ động thêm `Origin` vào request Java, header đó chỉ là một HTTP header; Java **không tự biến thành browser và cũng không tự enforce CORS**.

### 7.3. WebClient/Feign/Apache HttpClient/OkHttp cũng không phải browser

Spring `WebClient`, Spring Cloud OpenFeign, Apache HttpClient và OkHttp phía máy chủ đều là HTTP clients. Chúng có những đặc điểm riêng về streaming, connection pooling, proxy, TLS, redirects và default error handling, nhưng **không mặc định tuân theo cùng cơ chế đọc response cross-origin của browser**.

Một API có thể trả `Access-Control-Allow-Origin` cho browser mà Java không cần dùng tới header đó. Ngược lại, API không có CORS header vẫn có thể là endpoint tích hợp máy chủ hợp lệ, nếu request Java được xác thực và ủy quyền đúng.

### 7.4. Curl/Postman thành công không chứng minh CORS đúng

`curl` và Postman có thể gửi request với `Origin` và in response headers, nhưng thông thường **không chặn đọc body theo browser CORS policy**.

Dùng `curl` để **kiểm tra cấu hình server có trả headers gì**, không dùng nó làm bài test cuối cùng khẳng định browser đã cho phép script đọc response. Browser thật mới thực thi Fetch/CORS constraints, credentials mode và cookie policies.

## 8. Kiến trúc frontend → backend → Partner API

Khi Partner API không hỗ trợ CORS cho frontend hoặc đòi credentials chỉ backend giữ được, một kiến trúc phổ biến là **Backend for Frontend (BFF)**:

```mermaid
sequenceDiagram
    participant UI as Browser / UI
    participant BFF as Java BFF tại app.example.com
    participant P as Partner API
    UI->>BFF: GET /api/orders/42 (same origin)
    BFF->>BFF: Xác thực user + tenant + policy
    BFF->>P: GET /orders/42 + service/authorized token
    P-->>BFF: 200 JSON
    BFF->>BFF: Validate schema, lọc field, audit
    BFF-->>UI: 200 JSON theo contract frontend
```

Frontend gọi **same-origin** route `https://app.example.com/api/orders/42` nếu BFF được reverse-proxy dưới cùng origin; khi đó browser không cần cross-origin CORS cho luồng frontend → BFF đó. BFF gọi Partner API bằng Java HTTP client và **không bị browser CORS hạn chế**.

Tuy nhiên BFF phải:

- Xác thực/authorize người dùng, tenant và action; không chỉ chuyển tiếp request.
- Giữ client secret và token service ở backend, dùng đúng audience/scope.
- Chỉ gọi target host theo allowlist; tránh biến BFF thành open proxy/SSRF endpoint.
- Không forward toàn bộ browser cookies, Authorization hoặc Origin đến Partner nếu không thuộc hợp đồng.
- Kiểm soát response size, timeouts, retry, error mapping và dữ liệu PII.
- Không xem Partner API 200 là đủ: phải validate JSON contract và business state.
- Có CSRF protection phù hợp nếu browser xác thực BFF bằng cookie session.
- Áp rate limit/quota và request tracing để tránh backend bị lạm dụng như proxy.

**BFF không được phép “bỏ qua bảo mật”.** Nó chỉ chuyển trách nhiệm cross-origin từ browser sang một giao diện same-origin có thể kiểm soát; backend vẫn phải bảo vệ credential, quyền truy cập và dữ liệu.

### 8.1. Nếu SPA và API cùng do nhóm quản lý thì sao?

Nếu SPA ở `https://app.example.com` và API ở `https://api.example.com`, có thể cấu hình CORS có kiểm soát tại API. Bạn **không bắt buộc** tạo BFF chỉ để giải quyết CORS.

Chọn mô hình dựa trên:

- Loại authentication: cookie session, user-delegated token hay confidential service credential.
- Nhu cầu che giấu client secret, chuẩn hóa các partner contracts.
- CSRF/XSS threat model.
- Latency, caching, quan sát, rate limit và governance.
- Quyền kiểm soát CORS của target API.
- Độ phức tạp vận hành BFF.

Nếu target API do bên thứ ba sở hữu và không cho phép browser origin của bạn, **không thể tự sửa CORS bằng JavaScript frontend**. Cần đối tác cho phép origin, hoặc thiết kế một backend integration được ủy quyền và bảo vệ đúng cách.


## 9. Cấu hình CORS với Spring MVC và Spring Security

Một REST API phục vụ browser frontend thường cần trả CORS headers theo **allowlist origin**, path, method và request header. Có thể cấu hình tại Spring MVC, Spring Security hoặc API gateway, nhưng cần xác định rõ **nơi cuối cùng sở hữu policy** để tránh hai tầng tạo headers mâu thuẫn.

### 9.1. Ví dụ Servlet API dùng Bearer JWT, frontend cụ thể

Đoạn cấu hình minh họa một API stateless, chỉ nhận Bearer JWT và không sử dụng browser session cookie để xác thực:

```java
package com.example.integration.cors;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration(proxyBeanMethods = false)
public class ApiCorsSecurityConfig {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        cors.setAllowedOrigins(List.of(
                "https://app.example.com",
                "https://admin.example.com"
        ));
        cors.setAllowedMethods(List.of(
                "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"
        ));
        cors.setAllowedHeaders(List.of(
                "Authorization", "Content-Type", "X-Request-Id"
        ));
        cors.setExposedHeaders(List.of(
                "Location", "X-Request-Id"
        ));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {

        return http
                .cors(Customizer.withDefaults())
                // CHỈ hợp lý nếu API hoàn toàn stateless,
                // xác thực bằng Bearer header, không dựa vào cookie.
                .csrf(AbstractHttpConfigurer::disable)
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET,
                                "/api/public/**").permitAll()
                        .requestMatchers("/api/**").authenticated()
                        .anyRequest().permitAll())
                .oauth2ResourceServer(resource -> resource
                        .jwt(Customizer.withDefaults()))
                .build();
    }
}
```

**Điều kiện bắt buộc để hiểu đúng ví dụ:**

- `https://app.example.com` và `https://admin.example.com` là origins **được tin cậy về quyền được đọc response theo browser policy**, không thay thế authentication.
- `cors` của Spring Security tích hợp xử lý preflight sớm trong filter chain thay vì buộc một `OPTIONS` thông thường có Bearer token.
- Chỉ tắt CSRF trong đoạn mã trên vì **giả định API hoàn toàn dùng Bearer token do client chủ động gắn**, không dùng cookie/session làm browser-ambient credential. Nếu API có session cookie, phải đánh giá/bật CSRF protection phù hợp; không copy `csrf(disable)` vào ứng dụng cookie-based một cách máy móc.
- JWT resource server còn cần cấu hình issuer/JWK/audience validation và các yêu cầu policy khác; đây không phải ví dụ OAuth hoàn chỉnh.
- Các methods trong allowlist phải khớp nhu cầu thực tế; không tự mở `DELETE` hoặc `PATCH` chỉ vì client có thể dùng chúng.
- `setAllowCredentials(true)` chỉ bật khi có nhu cầu credentialed cross-origin request, không phải bắt buộc cho mọi API. Nếu mọi request public không mang credential, cân nhắc không bật.
- Token service mà backend dùng gọi Partner API không phải secret dành cho browser.
- `/api/**` là scope policy; nếu error response trên route khác hoặc gateway route khác, cần kiểm tra nơi trả lỗi thực tế.

### 9.2. Vì sao không chỉ permitAll cho OPTIONS?

Một cách chữa lỗi nhanh thường gặp:

```java
// Chỉ permit OPTIONS không tạo CORS headers.
requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
```

Điều này có thể giúp preflight không bị 401 tại auth filter, nhưng **không tự thêm** `Access-Control-Allow-Origin`, `Allow-Methods` hay `Allow-Headers`. Preflight vẫn thất bại nếu CORS policy không tồn tại hoặc không đúng. Ngược lại, cho mọi OPTIONS đi qua một cách rộng rãi có thể bỏ qua policy ở route khác.

Dùng CORS processor/filter tích hợp đúng thứ tự. Một preflight hợp lệ thường được trả lời trước authentication của actual request; một preflight không hợp lệ không có nghĩa actual endpoint được truy cập.

### 9.3. CORS ở controller hay cấu hình tập trung?

Với controller nhỏ, Spring MVC hỗ trợ `@CrossOrigin`:

```java
@RestController
@RequestMapping("/api/catalog")
@CrossOrigin(origins = "https://app.example.com")
public class CatalogController {

    @GetMapping("/{id}")
    public CatalogItem get(@PathVariable String id) {
        return catalogService.getById(id);
    }
}
```

Ở đây `CatalogItem` và `catalogService` là abstractions của ứng dụng. `@CrossOrigin` có thể hợp cho một route hẹp, nhưng với nhiều services, clients, tenants và security filters, cấu hình tập trung thường dễ audit hơn.

**Không pha trộn nhiều cấu hình origin** tại controller, MVC global config, Security và gateway mà không biết cách chúng kết hợp. Cùng một route có thể nhận headers trùng nhau hoặc policy khác nhau ở preflight và actual response. Nếu ứng dụng dùng Spring Security, bảo đảm security chain nhìn thấy CORS configuration tương ứng.

### 9.4. Không dùng wildcard origin với credentials

Cấu hình dưới đây nguy hiểm/không phù hợp:

```java
// KHÔNG làm như vậy cho credentialed CORS.
cors.setAllowedOrigins(List.of("*"));
cors.setAllowCredentials(true);
```

Spring thường từ chối kết hợp wildcard `allowedOrigins = "*"` với `allowCredentials = true` vì browser không cho expose response credentialed với `Access-Control-Allow-Origin: *`.

Nếu cần nhiều origins theo pattern, Spring có `allowedOriginPatterns` cho một số trường hợp; nhưng **pattern rộng không biến origin thành đáng tin**. Ví dụ `https://*.example.com` có thể cho phép cả subdomain do người dùng/đối tác kiểm soát. Chỉ dùng patterns khi danh sách subdomains và quyền sở hữu được quản lý chặt, đã phân tích nguy cơ exfiltration và CSRF.

### 9.5. CORS không quyết định tenant authorization

Một origin có thể chứa nhiều user/tenant. `https://app.example.com` được phép đọc response không có nghĩa Alice được xem dữ liệu tenant B. Application vẫn phải kiểm tra:

- Token/session hợp lệ.
- Audience/scope/role đúng.
- User có membership trong tenant được yêu cầu.
- Resource thuộc tenant đó.
- Không có dữ liệu từ cache/token store của user/tenant khác.
- Error body không vô tình tiết lộ PII của tenant khác.

CORS ở đây là **browser delivery policy**, không phải domain authorization policy.

## 10. Cấu hình CORS trong Spring WebFlux

WebFlux dùng reactive server stack; không nên lấy `SecurityFilterChain` của Servlet áp nguyên cho một ứng dụng reactive. Spring Security reactive có `SecurityWebFilterChain` và `ServerHttpSecurity`.

Ví dụ reactive API dùng JWT, với CORS được tích hợp trong Spring Security:

```java
package com.example.integration.cors;

import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration(proxyBeanMethods = false)
public class ReactiveApiCorsConfig {

    @Bean
    CorsConfigurationSource corsSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of(
                "GET", "POST", "OPTIONS"));
        config.setAllowedHeaders(List.of(
                "Authorization", "Content-Type", "X-Request-Id"));
        config.setExposedHeaders(List.of("X-Request-Id"));
        config.setAllowCredentials(true);
        config.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }

    @Bean
    SecurityWebFilterChain apiSecurity(
            ServerHttpSecurity http,
            CorsConfigurationSource corsSource) {

        return http
                .cors(cors -> cors.configurationSource(corsSource))
                // Cũng chỉ đúng với API hoàn toàn Bearer/stateless.
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .authorizeExchange(auth -> auth
                        .pathMatchers("/api/**").authenticated()
                        .anyExchange().permitAll())
                .oauth2ResourceServer(resource -> resource
                        .jwt(Customizer.withDefaults()))
                .build();
    }
}
```

Những lưu ý về WebFlux:

- Dùng `CorsConfigurationSource` và `UrlBasedCorsConfigurationSource` ở package `org.springframework.web.cors.reactive`.
- Không dùng đồng thời `CorsWebFilter` riêng và Security CORS configuration trùng lặp cho cùng route trừ khi đã kiểm chứng cách hai filter tương tác.
- CORS processor kiểm tra preflight; security vẫn authorize **actual request**.
- Reactive security authentication có ngữ cảnh riêng theo Reactor subscription. Không lấy current user/tenant từ mutable singleton hoặc tự giả định `ThreadLocal` còn chính xác qua `publishOn`.
- Nếu API dùng cookie-based session trong WebFlux, cần giữ CSRF protection và cấu hình cookie/credentials phù hợp; đừng copy cấu hình stateless JWT mà không xét threat model.
- Khi reactive error handler trả 401/403/500, kiểm tra CORS headers không bị mất vì một layer khác tạo response ngoài pipeline bạn đã cấu hình.

### 10.1. WebClient là HTTP client, không phải WebFlux CORS enforcement

Tên `WebClient` dễ gây nhầm với “web/browser client”. `WebClient` là HTTP client API của Spring, có thể chạy **phía máy chủ**. Khi một Java backend gọi Partner API bằng `WebClient`, không có browser script-origin để áp CORS; WebClient không tự preflight và không đòi ACAO. CORS configuration ở `ServerHttpSecurity` áp dụng cho **HTTP requests đi vào WebFlux server từ browser**, không phải HTTP requests WebClient đi ra ngoài.

## 11. Reverse proxy, gateway và CDN: một response có thể đi qua nhiều lớp

Một chuỗi thực tế có thể là:

```mermaid
flowchart LR
    UI[Browser SPA] --> CDN[CDN / WAF]
    CDN --> GW[API Gateway]
    GW --> SPRING[Spring API]
    SPRING --> P[Partner API qua Java client]
```

CORS có thể được cấu hình tại gateway hoặc Spring server. Hệ thống cần một policy rõ cho toàn tuyến **browser → API**:

- Nếu gateway xử lý CORS preflight, nó phải cho đúng origin/method/header và có route mapping đúng.
- Actual response (2xx/4xx/5xx), dù do Spring, gateway hoặc CDN tạo, cần có CORS headers phù hợp khi cho phép origin.
- Không để gateway và app cùng phát ra hai `Access-Control-Allow-Origin` khác nhau hoặc comma-separated origins; browser cần một giá trị hợp lệ tương ứng.
- Nếu ACAO thay đổi theo `Origin`, cache/proxy cần xử lý `Vary: Origin` đúng, không đưa headers/responses của một origin sang origin khác.
- Nếu preflight response thay đổi theo requested method/headers, thiết kế cache/proxy phải phân biệt các biến thể theo contract.
- Tránh cache private data chứa Authorization/cookies qua các users/tenants; CORS không làm cho cache shared trở nên an toàn.
- Nếu gateway chặn OPTIONS bằng 401/404 hoặc redirect trước khi Spring được gọi, sửa Spring controller thôi chưa đủ.

### 11.1. Một Origin được phép không phải “mọi subdomain”

Một allowlist như `https://app.example.com` không cho phép `https://admin.example.com` nếu không thêm origin đó. Khác port cũng là origin khác. Nếu có staging tại `https://staging-app.example.com`, hãy thêm riêng trong cấu hình staging; không tự động cho production API trả credentialed data sang mọi staging origin.

**Không whitelist localhost cho production theo quán tính.** Development origin như `http://localhost:5173` có thể cần trong môi trường local, nhưng production nên có allowlist tách môi trường. Việc cho origin localhost truy cập dữ liệu production có thể tạo rủi ro tùy mô hình authentication và quyền truy cập.

### 11.2. Vary: Origin là yêu cầu cache correctness quan trọng

Nếu server phản hồi cho Origin A:

```http
Access-Control-Allow-Origin: https://app-a.example.com
Vary: Origin
```

nhưng proxy cache bỏ qua `Vary` và trả lại response đó cho Origin B, B sẽ gặp lỗi CORS hoặc có thể xảy ra sai phân phối nội dung theo các cache controls khác. Cấu hình `Vary` không thay thế kiểm soát dữ liệu private per-user: `Vary: Origin` chỉ phân biệt origin, **không** phân biệt mọi user trong origin đó. Response authenticated cần cache policy và partition key riêng.

## 12. Gỡ lỗi CORS theo đúng lớp gây lỗi

Khi frontend báo “CORS error”, đừng sửa server bằng cách thêm `Access-Control-Allow-Origin: *` ngay. Trước tiên xác định **request đã được gửi tới đâu và tầng nào trả response**.

### 12.1. Quy trình chẩn đoán trong browser DevTools

1. Mở tab Network, bật hiển thị cả requests thất bại, tìm actual request và `OPTIONS` nếu có.
2. Kiểm tra URL cuối cùng, scheme, host, port và origin của trang.
3. Nếu có `OPTIONS`, đọc `Origin`, `Access-Control-Request-Method` và `Access-Control-Request-Headers`.
4. Xem status và response headers của OPTIONS: ACAO, ACAM, ACAH; có 301/302 redirect, 401/403/404/5xx không?
5. Nếu preflight đạt và actual request được gửi, xem status actual response, ACAO, ACAC và response headers cần expose.
6. Kiểm tra `fetch(credentials)` và cookie attributes nếu dùng session; cookie có thể không được gửi dù CORS headers đúng.
7. Nếu phản hồi bị thiếu CORS headers chỉ ở 401/500, kiểm tra gateway/security/error-handling path.
8. Nếu request không hề ra khỏi browser, kiểm tra Content Security Policy `connect-src`, mixed content, URL lỗi, ad/content blockers hoặc browser network restrictions; không phải mọi lỗi `Failed to fetch` đều là CORS.
9. So sánh cùng request qua Java/curl để xác nhận API thực sự reachable và xem headers; nhớ rằng Java/curl không enforce browser CORS.
10. Test lại bằng browser thật và origin thực tế; không dừng ở việc OPTIONS trả 204 nếu actual response vẫn không có ACAO.

### 12.2. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Hành động |
|---|---|---|
| Browser POST JSON không xuất hiện, OPTIONS 401 | Security filter yêu cầu auth trước CORS | Cấu hình CORS trước auth/preflight handling |
| OPTIONS 404 | Gateway/route không xử lý preflight | Kiểm tra route, CorsFilter hoặc gateway |
| OPTIONS 200 nhưng thiếu Allow-Headers Authorization | Allowlist header không đủ | Bổ sung đúng header mà contract cho phép |
| GET 200 trong Network nhưng JS bị blocked | Actual response thiếu/sai ACAO | Sửa response CORS cho origin hợp lệ |
| Browser báo wildcard not allowed with credentials | ACAO = * và credentials mode include | Origin cụ thể + ACAC true, rà soát cookie security |
| Browser không thấy Location/X-Request-Id | Thiếu Expose-Headers | Thêm `Access-Control-Expose-Headers` |
| Login/session không hoạt động dù ACAO đúng | Cookie SameSite/Domain/Secure/third-party policy | Kiểm tra Set-Cookie, credentials mode và CSRF |
| GET bình thường, 401 bị báo như CORS | Error response thiếu ACAO | Sửa CORS trên security/gateway error response |
| Chỉ lỗi ở production | Khác origin/port/proxy/CDN cache | So sánh cấu hình môi trường và Vary |
| Java RestClient nhận 403 | Token/scope/ACL/server policy | Không “bật CORS trong Java”; sửa authn/authz |
| Java RestClient connect timeout | DNS/TLS/network/pool/timeout | Điều tra transport/dependency, không phải browser CORS |
| Postman thành công, browser thất bại | Postman không enforce CORS | Kiểm tra preflight/actual response trong browser |

### 12.3. Những “cách chữa” không đúng

- Đặt `mode: "no-cors"` vào `fetch` để đọc JSON: request thường trở thành *opaque response* với body/status/headers không truy cập theo cách mong muốn; đây **không phải** giải pháp đọc response cross-origin.
- Thêm `Access-Control-Allow-Origin` vào **request headers từ JavaScript**: browser kiểm tra **response header do server/gateway trả**, không phải giá trị client tự gửi.
- Tự đổi `Origin` qua JavaScript: browser quản lý header này; không phải cách hợp lệ để bypass.
- Tắt browser web security hoặc cài extension disable CORS: có thể làm môi trường cá nhân nhìn như chạy được nhưng không sửa contract production và gây nguy cơ bảo mật.
- Dùng một public CORS proxy không kiểm soát: có thể làm lộ token, cookie, dữ liệu cá nhân và tạo SSRF/caching rủi ro.
- Bật `*` và credentials cùng lúc: không hợp lệ đối với credentialed CORS theo browser.
- Gửi token OAuth confidential client vào SPA: thay sai kiến trúc authentication để né lỗi CORS.

## 13. Kiểm tra CORS response với curl: hữu ích nhưng chưa đủ

`curl` có thể mô phỏng HTTP preflight để xem server trả headers nào:

```bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization,content-type"
```

Cần kiểm tra response chứa các headers tương ứng với policy:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Allow-Credentials: true
```

Sau đó thử origin không được phép:

```bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://evil.example" \
  -H "Access-Control-Request-Method: POST"
```

Expected behavior phụ thuộc Spring/gateway: server có thể trả 403, hoặc response không chứa ACAO chấp thuận origin không hợp lệ. Điều cần assert là **không phản hồi chính sách cho phép JavaScript từ evil.example đọc response**.

Đối với `curl`, kể cả server không trả ACAO, curl vẫn có thể hiển thị body. Đó là vì curl không phải browser enforce same-origin policy. **Kết quả curl không kết thúc quy trình browser CORS test.**

### 13.1. Kiểm tra request thật sau preflight

Preflight pass chưa chứng minh actual response phù hợp. Hãy gửi một request có Origin (dùng token test giả/cấu hình test, không dùng token production trong command history):

```bash
curl -i "https://api.example.com/api/orders/42" \
  -H "Origin: https://app.example.com"
```

Nếu endpoint cần auth, có thể trả HTTP 401; vẫn cần xem response có ACAO hay không. Đây là bài test “browser có thể đọc status/error theo policy không”, không phải “API GET có thành công khi không có token không”.

## 14. Kiểm thử Spring MVC CORS và security filter

Test cần kiểm tra cả **preflight** và **actual response**. Với Spring Boot MVC app đã cấu hình Security và JWT resource server, `MockMvc` tích hợp filter chain có thể chứng minh preflight hợp lệ không bị 401.

```java
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiCorsContractTest {

    @Autowired MockMvc mvc;

    @Test
    void allowedPreflightIsHandledBeforeAuthentication()
            throws Exception {

        mvc.perform(options("/api/orders")
                        .header(HttpHeaders.ORIGIN,
                                "https://app.example.com")
                        .header(
                                HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                                "POST")
                        .header(
                                HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                                "authorization,content-type"))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                        "https://app.example.com"));
    }

    @Test
    void actualUnauthorizedResponseStillIncludesCorsHeaders()
            throws Exception {

        mvc.perform(get("/api/orders/42")
                        .header(HttpHeaders.ORIGIN,
                                "https://app.example.com"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string(
                        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                        "https://app.example.com"));
    }

    @Test
    void untrustedOriginIsNotApproved() throws Exception {

        mvc.perform(options("/api/orders")
                        .header(HttpHeaders.ORIGIN,
                                "https://evil.example")
                        .header(
                                HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                                "POST"))
                .andExpect(header().doesNotExist(
                        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }
}
```

**Điều kiện của test:** Ứng dụng phải có HTTP Security filter chain từ ví dụ, endpoint/route áp cùng CORS policy và không có custom error handler đảo ngược headers. Preflight thành công trong Spring MVC thường trả 200; một gateway có thể trả 204, nên đừng ràng buộc integration test ở gateway vào status 200 khi hợp đồng chỉ yêu cầu success và CORS headers đúng.

Với disallowed origin, Spring có thể trả 403; test trên không giả định status cụ thể, chỉ assert **không approve origin**. Trong production có thể bổ sung assert status theo policy đã công bố.

### 14.1. Kiểm thử WebFlux

Với WebFlux, dùng `WebTestClient` gắn với reactive application/security chain, gửi `OPTIONS` có các headers preflight tương tự và assert ACAO/ACAM/ACAH. Test thêm GET không token và response 401 có ACAO khi Origin thuộc allowlist.

```java
webTestClient.options()
        .uri("/api/orders")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers",
                "authorization,content-type")
        .exchange()
        .expectStatus().isOk()
        .expectHeader().valueEquals(
                "Access-Control-Allow-Origin",
                "https://app.example.com");
```

Mã nằm trong test class có `WebTestClient webTestClient` được inject/bind vào ứng dụng; test cần dùng security chain thực, không bypass các filters quan trọng.

### 14.2. CORS integration matrix

| Tình huống | Expected |
|---|---|
| GET same-origin | Không cần cross-origin CORS approval |
| Cross-origin GET từ allowlist | Có ACAO hợp lệ, JS đọc body được |
| Cross-origin GET từ origin lạ | Không có CORS approval |
| POST JSON + Authorization | Preflight hỏi POST/headers; request thật chỉ đi khi được approve |
| OPTIONS thiếu auth token | Preflight hợp lệ không bị chặn như một business request |
| POST thật không có token | HTTP 401, JS vẫn có thể đọc lỗi nếu ACAO đúng |
| User có token nhưng thiếu scope | HTTP 403/insufficient_scope; CORS không cấp quyền |
| Frontend gửi credentials include | Origin cụ thể + ACAC, cookie policy vẫn áp dụng |
| ACAO wildcard + credentials include | Browser từ chối expose response |
| Browser đọc Location header | Cần Expose-Headers khi header không thuộc safelist |
| Không có Vary Origin ở response dynamic ACAO | Kiểm tra CDN/proxy cache semantics |
| Cache preflight hết hạn | Browser có thể gửi OPTIONS lại |
| API redirect cross-host | Kiểm tra browser flow, Authorization forwarding và CORS từng đích |
| Spring app trả 500 qua error handler | CORS headers trên actual response nếu policy cho phép |
| Java RestClient gọi API không có ACAO | Vẫn xử lý HTTP response bình thường |
| Java RestClient token sai | Nhận 401/403; không phải lỗi CORS |
| Browser CSP chặn connect-src | Không sửa bằng ACAO ở server đích |
| Browser blocked mixed content | Không sửa bằng wildcard ACAO; dùng HTTPS |
| `Origin: null` | Không mặc định allow cho credentialed resources |
| Error response trước gateway | Proxy layer vẫn phải thực hiện policy nếu làm browser API entrypoint |

## 15. Kiểm thử tách bạch Java client và browser client

Một bài test đơn giản có thể chủ động trả HTTP 200 **không có CORS headers**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 13

{"value":123}
```

Kiểm thử hai phía:

**Java side:** local fake server không gửi ACAO. `RestClient.get().retrieve().body(String.class)` vẫn có thể trả `{"value":123}`. Nếu fake server trả 503 hoặc kết nối reset, Java báo lỗi HTTP/transport theo API client, không phải CORS.

**Browser side:** trang test chạy ở origin khác gọi endpoint này qua `fetch`. Browser có thể gửi actual GET rồi chặn JS đọc response vì không có ACAO. Khi thêm ACAO đúng origin, browser có thể đọc JSON. Nếu thêm custom header `Authorization`, phải cấu hình preflight theo contract.

Đây là phép kiểm chứng quan trọng để học viên không cố thêm CORS config vào **outbound Java client** khi lỗi thực sự nằm ở browser → API.

### 15.1. Test CORS không thay thế tests HTTP client

Sau khi browser được phép đọc response, tầng tích hợp vẫn cần test riêng:

- JSON field naming, missing/null và unknown fields.
- 401 token refresh, 403 permission và audience isolation.
- 429/503 backoff và Retry-After.
- Connect/response timeout, DNS/TLS failures.
- Connection pool acquire timeout, response body release và cancellation.
- Idempotency khi retry POST/PUT/PATCH.
- Cross-tenant token/cache separation.

`Access-Control-Allow-Origin` không đảm bảo các điều đó.

## 16. Những kịch bản dễ nhầm trong thực tế

### 16.1. Browser gọi trực tiếp Partner API với client secret

**Không nên** nhúng confidential OAuth client secret vào frontend để gọi Partner API rồi bật CORS. Bật CORS không bảo vệ secret đã gửi tới browser. Dùng BFF/service backend hoặc đúng public-client OAuth flow (ví dụ Authorization Code + PKCE) khi provider cho phép, theo threat model.

### 16.2. Java backend nhận Origin header nhưng vẫn gọi API

Server có thể nhận `Origin` từ một request user và sau đó gọi upstream bằng `RestClient`. **Không forward `Origin` vô điều kiện** tới upstream rồi nghĩ đã truyền authorization. Origin từ inbound request không thay thế `subject`, `tenant`, `scope` hoặc JWT claims được xác minh.

Nếu cần thêm tracing/correlation, forward `traceparent`/correlation ID theo policy và bảo vệ PII; không forward toàn bộ browser headers.

### 16.3. API chỉ cho app.example.com, Postman vẫn truy cập

Điều này bình thường: API có thể chỉ cho JS ở `app.example.com` đọc response qua browser CORS, nhưng Postman vẫn có thể gửi HTTP request và nhận response. Muốn giới hạn ai có thể gọi API, dùng authentication, authorization, firewall/mTLS, rate limiting và kiểm soát dữ liệu ở server. **Không dùng CORS như IP allowlist hoặc access-control list của backend.**

### 16.4. Request POST gây thay đổi dù browser báo CORS error

Nếu POST đủ điều kiện không preflight hoặc được gửi sau preflight thành công, API có thể thực hiện side effect rồi trả response thiếu ACAO. Frontend thấy lỗi và có thể retry, làm **tạo order hai lần**.

Vì vậy phải:

- Xác định actual POST đã đến server hay chưa.
- Dùng idempotency key/operation ID khi tạo resource hoặc thanh toán.
- Không retry POST chỉ vì browser báo `Failed to fetch`.
- Kiểm tra trạng thái operation qua API riêng khi outcome không rõ.
- Sửa CORS headers trên cả success lẫn error responses.

### 16.5. BFF đang cùng site nhưng khác origin

SPA ở `https://app.example.com` và BFF ở `https://bff.example.com` là **khác origin**. Dù cả hai có thể cùng site theo cookie rules, browser fetch vẫn cần CORS nếu script gọi trực tiếp BFF. Nếu muốn một endpoint same-origin, reverse proxy BFF dưới `https://app.example.com/api/**` hoặc cấu hình CORS cho BFF đúng allowlist.

### 16.6. WebSocket và SSE

Server-Sent Events qua `EventSource`/fetch streaming có những quy tắc CORS và credentials tương ứng; phải test đúng origin/headers và cả response stream. WebSocket handshake bảo mật dùng **Origin checking riêng** theo protocol/app stack; không được coi như một CORS preflight thông thường. Server WebSocket cần validate Origin và authentication/authorization phù hợp, không dựa vào việc Java WebSocket client có thể kết nối.

### 16.7. Private network requests và browser policy bổ sung

Trong một số trình duyệt/môi trường, một trang public origin gọi địa chỉ trong private/local network có thể chịu những kiểm tra bổ sung hoặc chính sách thay đổi theo phiên bản browser. Không coi `Access-Control-Allow-Origin` là đủ để cho phép truy cập mọi IP nội bộ từ browser. Kiểm tra browser version, secure context, request type và các cơ chế egress/network policy; **đừng tạo một open proxy** để lách hạn chế mạng.

## 17. Bài thực hành: tách CORS khỏi HTTP client và business authorization

**Bối cảnh:** Một ứng dụng đặt hàng có ba thành phần:

- SPA tại `https://shop.example.com`.
- Java Order API tại `https://api.example.com` dùng Spring Boot + JWT.
- Partner Inventory API tại `https://partner.example.net`, không công bố CORS cho SPA; chỉ nhận token service từ Order API.

SPA cần GET products, POST orders và đọc `Location`/`X-Request-Id` trong response. Partner API không cho browser gọi trực tiếp.

**Nhiệm vụ:**

1. Vẽ luồng browser → Order API → Partner API và ghi rõ origin của từng hop. Chỉ ra hop nào áp browser CORS.
2. Cấu hình allowlist cho `https://shop.example.com` tại Order API, chỉ cho methods/headers cần thiết, expose `Location` và `X-Request-Id`.
3. Thiết kế preflight `OPTIONS` không bị authentication chặn; actual POST vẫn phải verify JWT, scope và tenant.
4. Quyết định có cần `Access-Control-Allow-Credentials` hay không dựa trên fetch credentials/cookie model, không bật theo quán tính.
5. Nếu dùng cookie session, bổ sung CSRF protection đúng contract; nếu chỉ Bearer token do client chủ động gửi, ghi rõ vì sao threat model khác.
6. Cho SPA gọi Order API trực tiếp; Order API dùng `RestClient` hoặc `WebClient` gọi Partner API với service token đúng audience.
7. Chứng minh Partner API **không cần** `Access-Control-Allow-Origin` cho Java Order API; thay vào đó yêu cầu đúng TLS, auth, scope và timeout.
8. Dùng Network tab so sánh GET không custom header và POST JSON+Authorization; ghi lại OPTIONS/actual requests.
9. Sử dụng `curl` để kiểm tra preflight response, sau đó dùng browser thật để xác minh script đọc được response.
10. Test error path 401/403/500: CORS headers vẫn đúng, và không cho sai user/tenant đọc dữ liệu.
11. Cố thử một origin không được phép; browser không được đọc response, nhưng backend vẫn không được dựa vào CORS để cấp quyền.
12. Giả lập POST đã ghi order nhưng response thiếu ACAO; kiểm chứng UI không retry tạo order trùng nếu outcome không rõ.
13. Đo request latency và connection reuse Java→Partner; không tự phát sinh OPTIONS ở Java client.
14. Kiểm tra CORS policy ở reverse proxy/CDN, đặc biệt `Vary: Origin` và không duplicate ACAO.

**Tiêu chí đạt:** Browser chỉ được đọc response từ origins được duyệt; preflight hợp lệ không bị 401 trước CORS; actual API vẫn thực thi authentication/authorization/CSRF theo kiến trúc; Java HTTP client không phải bật CORS để gọi Partner; credential không bị đưa vào frontend; lỗi network, HTTP và CORS được phân loại riêng.

## 18. Sai lầm thường gặp

- **“CORS là tính năng của HTTP server chặn mọi client từ domain khác.”** Sai: browser áp chính sách đọc cross-origin response; non-browser clients không bị giới hạn tương tự.
- **“Java RestClient báo 403 vì chưa bật CORS.”** Thường 403 là security/business policy của server; Java không tự enforce CORS.
- **“CORS sai thì request chắc chắn chưa đến server.”** Sai nếu actual request đã được gửi rồi response bị JS chặn.
- **“OPTIONS là request nghiệp vụ, phải có Bearer token.”** Preflight thường không có auth credentials như actual request; CORS phải được xử lý trước cơ chế authentication cần token.
- **“Chỉ permitAll OPTIONS sẽ chữa CORS.”** Chưa đủ nếu response không có ACAO/ACAM/ACAH đúng.
- **“Access-Control-Allow-Headers là response headers JS được đọc.”** Sai; đó là request headers. Muốn expose response headers dùng Expose-Headers.
- **“Có ACAO trên preflight là actual response tự được đọc.”** Sai: actual response cũng phải thỏa CORS check.
- **“ACAO:* kết hợp ACAC:true là cho mọi credentials.”** Browser không chấp nhận wildcard origin cho credentialed response.
- **“Echo Origin từ request vào ACAO là an toàn.”** Phải kiểm tra allowlist, đặc biệt khi dùng credentials.
- **“Origin là bằng chứng user đăng nhập.”** Không phải credential và có thể giả mạo bởi non-browser clients.
- **“CORS thay thế JWT, ACL và tenant authorization.”** Không; API vẫn phải verify identity/permission/data ownership.
- **“CORS thay thế CSRF token.”** Không; cross-origin form/requests có thể gây side effect dù response bị chặn đọc.
- **“credentials:include bắt browser luôn gửi cookie.”** Cookie policy có thể chặn.
- **“Đặt mode:no-cors cho phép đọc JSON cross-origin.”** Thường trả opaque response, không đọc được body/status như mong muốn.
- **“Thêm ACAO vào request JavaScript sẽ sửa response.”** Browser cần response header do server/gateway phát.
- **“Postman/curl thành công là browser CORS đúng.”** Các client đó không enforce CORS như browser.
- **“Bật CORS ở WebClient để gọi API đối tác.”** WebClient phía máy chủ không cần browser CORS permission.
- **“SPA và BFF cùng site tức là cùng origin.”** Khác host/port/scheme vẫn là khác origin.
- **“Gateway đã trả OPTIONS 200 là xong.”** Phải kiểm tra actual response, errors, cache variants và credentials.
- **“CORS failure sau POST có nghĩa server chưa tạo order.”** Có thể đã có side effect; cần idempotency/reconciliation.
- **“CORS mở rộng ra tất cả subdomains không có rủi ro.”** Một subdomain không đáng tin có thể đọc dữ liệu nếu credentials và allowlist quá rộng.

## 19. Tổng kết và câu hỏi tự kiểm tra

**Ghi nhớ:** CORS thuộc **mô hình bảo mật phía trình duyệt**. Browser kiểm tra origin của script và response/preflight headers để quyết định có cho JavaScript đọc tài nguyên cross-origin hay không. Một preflight không hợp lệ có thể ngăn actual request; nhưng một actual request đã gửi vẫn có thể gây side effect dù browser chặn đọc response. CORS **không** thay thế JWT, cookie security, CSRF protection, tenant authorization hoặc network ACL.

JDK HttpClient, Spring RestClient, Spring WebClient, Feign và các HTTP clients phía máy chủ xử lý HTTP như thông thường, **không bị browser same-origin policy chặn**. Vì vậy lỗi Java 401/403/DNS/TLS/timeout không thể chữa chỉ bằng thêm CORS headers. Khi frontend cần gọi API đối tác không hỗ trợ CORS, có thể dùng BFF/backend được bảo vệ, hoặc làm việc với API provider để bật CORS cho origins được phép theo contract.

**Câu hỏi tự kiểm tra:**

1. Origin gồm những thành phần nào? Vì sao `https://app.example.com` và `https://api.example.com` khác origin dù cùng site?
2. Browser có thể gửi GET rồi chặn JavaScript đọc response 200 không? Vì sao?
3. Khi nào browser gửi preflight OPTIONS? Vì sao Authorization và Content-Type application/json thường khiến preflight xuất hiện?
4. Tại sao preflight bị 401 có thể ngăn actual POST? Bật permitAll OPTIONS có tự tạo ACAO/ACAH không?
5. `Access-Control-Allow-Headers` khác `Access-Control-Expose-Headers` thế nào?
6. Vì sao `Access-Control-Allow-Origin: *` không dùng được để expose credentialed response?
7. `credentials:include` có bảo đảm cookie được gửi không? Chính sách nào còn tác động?
8. Vì sao CORS không thay thế CSRF protection khi API dùng cookie session?
9. Một Java RestClient gọi được Partner API không có ACAO, nhưng browser fetch thất bại — điều gì giải thích hiện tượng này?
10. Browser báo CORS error sau khi POST tạo order. Có được retry POST vô điều kiện không?
11. Vì sao `curl` với Origin header không thể tự khẳng định browser sẽ đọc được response?
12. Nếu gateway trả 401/500 không có ACAO nhưng response 200 có ACAO, frontend sẽ thấy gì?
13. Trong kiến trúc SPA → BFF → Partner, hop nào chịu browser CORS và hop nào không?
14. Vì sao `Origin` không thể dùng làm authentication hoặc authorization của tenant?
15. Khi một CDN cache response có ACAO theo request Origin, `Vary: Origin` giải quyết vấn đề gì, và nó có đủ để bảo vệ private data của từng user không?
