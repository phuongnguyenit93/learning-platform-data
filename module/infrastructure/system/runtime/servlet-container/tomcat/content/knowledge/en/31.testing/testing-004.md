# Kiểm thử HTTP header, mã hóa, cookie và redirect

Một ứng dụng Java triển khai lên **Apache Tomcat** có thể trả HTTP 200, vượt unit test, nhưng vẫn gặp lỗi khi dùng thật: tiếng Việt thành ký tự `�`, phiên đăng nhập mất sau HTTPS redirect, cookie thiếu `Secure`, trình duyệt chặn CORS, cache lưu nhầm dữ liệu cá nhân hoặc POST vô tình chạy lại sau redirect. Các lỗi này thường nằm ở **giao ước HTTP giữa client, proxy, Connector, Servlet và browser**, chứ không chỉ ở business method.

Bài học thuộc chương **Kiểm thử** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, tập trung kiểm tra đường đi HTTP end-to-end khi Tomcat phục vụ Java Servlet/Jakarta web application: request và response headers, charset/byte encoding, content compression, cookie và session security, redirect semantics, proxy/TLS effects và các kiểm thử tự động có thể lặp lại. Các ví dụ dùng **Tomcat 11.x / Jakarta Servlet 6.1 / Java 17+**; giả định lab có WAR `shop.war` và base URL `http://127.0.0.1:8080/shop`, trừ khi ghi chú khác.

**Nguyên tắc xuyên suốt:** đừng chỉ kiểm tra “có header” hoặc “status là 200”. Phải kiểm tra **giá trị, điều kiện xuất hiện, sự vắng mặt khi cần, trạng thái client nhận được, chuỗi redirect và hành vi của trình duyệt** tại đúng tầng HTTP.

## 1. Kiểm thử tại những ranh giới nào?

### 1.1. Sơ đồ đường đi của request

~~~mermaid
flowchart LR
    B[Browser / API client] --> E[CDN / Ingress / Reverse Proxy]
    E --> C[Tomcat HTTP Connector]
    C --> F[Valves + Filters]
    F --> S[Servlet / JSP / Application]
    S --> A[(Session / DB / Other services)]
    S --> F
    F --> C
    C --> E
    E --> B
~~~

Đường này giải thích vì sao một header do Servlet đặt có thể bị proxy sửa/xóa, vì sao scheme `https` bên ngoài thành `http` trên backend, hoặc vì sao `Set-Cookie` đúng khi gọi Tomcat trực tiếp nhưng khác khi qua CDN.

### 1.2. Ba cấp kiểm thử

| Cấp | Gọi ở đâu? | Tìm lỗi gì? |
|---|---|---|
| Unit/Servlet API | Filter/Servlet xử lý giả lập | Logic đặt header, chọn status, URL |
| Integration qua socket HTTP | Tomcat đang chạy, client HTTP thật | Connector, parser, encoding, cookies, redirect |
| End-to-end qua proxy/TLS/browser | Domain và topology giống production | TLS termination, CORS, SameSite, cookie store, cache, redirects |

Một `MockHttpServletResponse` giúp xác nhận code gọi `setHeader` nhưng **không chứng minh byte thực trên socket** hoặc proxy/CDN giữ nguyên header. Với vấn đề encoding/cookie/redirect, cần ít nhất một bộ test HTTP thật.

### 1.3. Lập hợp đồng HTTP kiểm thử trước

Ví dụ hợp đồng cho ứng dụng `/shop`:

- `GET /api/products` trả JSON, `Content-Type: application/json`, bytes UTF-8.
- `POST /api/orders` hợp lệ trả 201 (API) hoặc 303 tới trang kết quả (form UI), theo thiết kế.
- `POST /login` trả session cookie chỉ qua HTTPS; cookie có `Secure`, `HttpOnly` và chính sách `SameSite`.
- `GET /account` không được cache công khai và không trả nội dung khi thiếu phiên.
- Redirect sau đăng nhập luôn tới đường dẫn nội bộ đã cho phép, không chuyển sang domain tùy ý.
- HTTP→HTTPS redirect xảy ra ở đúng edge/Connector theo topology, không lặp vô hạn.
- Browser CORS preflight chỉ cấp quyền cho origin được phép; không wildcard kèm credentials.

**Các tiêu chí trên là ví dụ hợp đồng**, không phải mặc định mọi Tomcat app đều phải dùng cùng một response code hoặc cookie name.

### 1.4. Mỗi test phải biết nó quan sát cái gì

~~~text
run_id: http-contract-2026-11
environment: staging
tomcat_version: 11.x
jdk_version: 21
war_build: shop-build-42
base_direct_url: http://127.0.0.1:8080/shop
base_public_url: https://shop.example.test/shop
client: curl / Java HttpClient / browser
protocol: HTTP/1.1 or HTTP/2
proxy_tls_termination: enabled
expected_contract_version: v3
~~~

Khi lỗi chỉ xuất hiện ở production, những thông tin này giúp loại trừ biến nhiễu như cache, redirect rewriting, browser behavior và khác biệt bản Tomcat.

## 2. Các quy tắc nền tảng của HTTP headers

### 2.1. Request và response có vai trò khác nhau

Ví dụ request:

~~~http
GET /shop/api/products?q=caf%C3%A9 HTTP/1.1
Host: shop.example.test
Accept: application/json
Accept-Language: vi-VN,vi;q=0.9
Accept-Encoding: gzip
Cookie: JSESSIONID=example-session-id

~~~

Ví dụ response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept-Encoding

{"query":"café","items":[]}
~~~

Đây là các message minh họa, không có nghĩa mọi response đều có `Vary` hoặc `Content-Length` như nhau. HTTP/2 dùng cơ chế framing và pseudo-headers; công cụ có thể **hiển thị** HTTP/2 headers khác biểu diễn HTTP/1.1 trên wire.

### 2.2. Tên header không phân biệt hoa/thường

`Content-Type`, `content-type` và `CONTENT-TYPE` là cùng một field name theo semantics HTTP. Test không nên fail chỉ vì proxy trả field name chữ thường.

Trong Jakarta Servlet:

~~~java
String contentType = request.getHeader("content-type");
~~~

Với response client, dùng lookup case-insensitive theo API HTTP library, không tự tìm chuỗi `"Content-Type:"` bằng so khớp chữ hoa/thường trên raw log.

### 2.3. Header đơn trị và đa trị

Các response có thể chứa nhiều field lines cùng tên:

~~~http
Set-Cookie: JSESSIONID=abc; Path=/shop; HttpOnly; Secure
Set-Cookie: theme=dark; Path=/shop; SameSite=Lax
~~~

**Không nối nhiều `Set-Cookie` thành một string phân tách dấu phẩy rồi parse bằng `split(",")`.** Dấu phẩy có thể xuất hiện trong các giá trị hợp lệ khác (ví dụ `Expires`), và `Set-Cookie` có xử lý đặc biệt. Dùng HTTP client API lấy **danh sách** header values, hoặc bộ parser cookie phù hợp.

Trong Servlet, `response.addHeader(name, value)` thêm giá trị; `response.setHeader(name, value)` thay giá trị hiện có theo API contract. Test phải phát hiện tình huống Filter ghi đè header app đặt trước đó.

### 2.4. Không phụ thuộc thứ tự header

Headers không có thứ tự giao ước cố định. Proxy có thể thay thứ tự, tách/gộp một số fields hợp lệ, hoặc tự thêm `Date` và `Via`. Test nên xác nhận semantic values thay vì so sánh từng dòng raw theo vị trí.

Ngoại lệ quan trọng: các field như `Set-Cookie` cần giữ riêng các giá trị, và một số list-valued fields có semantics riêng; không gộp tất cả theo một quy tắc tự viết.

### 2.5. Header thuộc hop và header thuộc end-to-end

`Connection`, `Keep-Alive`, `Transfer-Encoding` và các hop-by-hop headers khác có thể bị proxy xử lý/loại bỏ. Nếu thử qua HTTP/2, chúng còn có hạn chế riêng.

Không assert `Connection: keep-alive` phải có trong mọi response; với HTTP/2, điều đó có thể sai về giao thức. Kiểm thử theo protocol version thực tế, không áp cùng mẫu text HTTP/1.1 cho mọi đường truyền.

### 2.6. Quy tắc không gửi dữ liệu nhạy cảm trong header test

Không dùng token production hoặc `JSESSIONID` thật làm test fixture. Dùng tài khoản staging riêng, redact `Authorization`, `Cookie`, `Set-Cookie` trong report/log và không commit file cookie jar chứa session vào repository.

## 3. Kiểm thử response headers bằng curl

### 3.1. Xem status và tất cả response headers

~~~bash
curl --silent --show-error \
  --dump-header - \
  --output /dev/null \
  http://127.0.0.1:8080/shop/api/products
~~~

`--dump-header -` in headers ra stdout và `--output /dev/null` bỏ body. Lệnh phù hợp shell Unix; Windows PowerShell nên xác nhận đang gọi executable `curl.exe`, không dựa vào alias khác. Đọc cả final response nếu proxy trả nhiều tầng status như `100 Continue`.

### 3.2. Gửi request headers có kiểm soát

~~~bash
curl --silent --show-error \
  --header "Accept: application/json" \
  --header "Accept-Language: vi-VN" \
  --dump-header - \
  --output /dev/null \
  http://127.0.0.1:8080/shop/api/products
~~~

Kiểm tra server có trả `Content-Type` đúng contract và xử lý locale nếu endpoint hỗ trợ localization. Gửi `Accept-Language: vi-VN` **không bảo đảm** application tự dịch nội dung sang tiếng Việt nếu app không có logic tương ứng.

### 3.3. Kiểm tra raw request/response khi cần

~~~bash
curl --verbose \
  --output /dev/null \
  http://127.0.0.1:8080/shop/api/products
~~~

`--verbose` hữu ích khi debug protocol, TLS, redirect và headers nhưng có thể lộ credentials/cookies. Chỉ chạy với test secrets, không chia sẻ log raw ra kênh công khai. Dùng `--trace` càng phải thận trọng vì có thể log body.

### 3.4. Không nhầm HEAD và GET

~~~bash
curl --head \
  http://127.0.0.1:8080/shop/api/products
~~~

`--head` gửi HEAD request. Một Servlet có thể xử lý HEAD khác GET (hoặc Tomcat/Servlet API sinh HEAD qua `doGet` theo cơ chế framework). Vì thế **không dùng HEAD làm kết luận đầy đủ cho GET**. Khi muốn thấy headers của GET, dùng `--dump-header - --output /dev/null` mà không đổi method.

### 3.5. Assert bằng công cụ, không nhìn bằng mắt

Một kiểm thử nên kiểm tra:

- Status đúng với scenario.
- `Content-Type` có MIME đúng và charset đúng khi contract yêu cầu.
- Không có header xung đột/nhạy cảm.
- `Cache-Control` đúng cho endpoint public/private.
- `Set-Cookie` có đúng số dòng/thuộc tính.
- `Location` đúng trong redirect.
- Security headers chỉ xuất hiện trong điều kiện phù hợp (ví dụ HSTS qua HTTPS).

Tránh test kiểu “file chứa chuỗi `200`” vì có thể khớp body/header khác.

## 4. Content-Type, Accept, caching và negotiation

### 4.1. MIME type khác charset

~~~http
Content-Type: text/html; charset=UTF-8
Content-Type: application/json
Content-Type: application/octet-stream
~~~

`Content-Type` mô tả **kiểu biểu diễn** của body. `charset`, khi áp dụng, mô tả cách decode các ký tự từ bytes. `Accept` mô tả các kiểu mà client muốn nhận; server có thể trả `406 Not Acceptable` theo content negotiation implementation, hoặc có lựa chọn khác phù hợp contract.

JSON trao đổi qua HTTP theo chuẩn hiện hành sử dụng UTF-8 trong tình huống thông dụng; tham số `charset` cho `application/json` không có ý nghĩa chuẩn hóa giống MIME text. Hãy **kiểm tra bytes JSON hợp lệ và decoded string**, không chỉ bắt buộc literal `charset=UTF-8` trong mọi JSON response.

### 4.2. Content-Language

~~~http
Content-Language: vi
~~~

Field này mô tả ngôn ngữ của representation, **không phải byte encoding**. `Content-Language: vi` không có nghĩa server trả UTF-8, và `Accept-Language: vi-VN` không phải thuộc tính URL decoding.

### 4.3. Cache-Control và dữ liệu cá nhân

Với trang có thông tin tài khoản/session:

~~~http
Cache-Control: no-store
~~~

`no-store` là policy phù hợp khi không muốn caches lưu representation. Các response công khai có thể dùng `public, max-age=...` cùng `ETag`/`Last-Modified`, nhưng phải xác minh content thực sự public và không phụ thuộc Cookie/Authorization.

Test nên chứng minh:

- Nội dung cá nhân không bị cache chung và trả cho user khác.
- `304 Not Modified` chỉ xuất hiện khi conditional request/validator phù hợp.
- `Vary` bao gồm negotiation dimensions cần thiết nếu shared caches sử dụng chúng.
- Response có `Set-Cookie` không bị shared-cache lưu theo cách gây lộ phiên.

Không tự cho rằng mọi HTTP 200 đều cacheable hoặc mọi response có Cookie sẽ được cache an toàn.

### 4.4. Kiểm thử ETag và conditional GET

~~~bash
curl -i \
  -H 'If-None-Match: "example-revision-7"' \
  http://127.0.0.1:8080/shop/api/products
~~~

Đây là ETag giả định; endpoint phải hỗ trợ và trả ETag thích hợp. Nếu validator khớp, server có thể trả `304` mà không gửi representation body. Kiểm tra cache policy của cả 200 và 304 theo cùng contract.

### 4.5. Range và Content-Length

Với endpoint download:

- `Content-Length` khi có phải phù hợp số bytes của representation được truyền theo quy tắc HTTP; không so trực tiếp với số ký tự Java.
- `Content-Range`/`206 Partial Content` phải hợp lệ cho byte ranges được hỗ trợ.
- `Transfer-Encoding: chunked` ở HTTP/1.1 hoặc HTTP/2 framing có thể khiến response không có `Content-Length`.
- Compression hoặc proxy buffering có thể làm representation length thay đổi.

Không hard-code bắt buộc `Content-Length` cho mọi động response.

## 5. Security headers: kiểm thử đúng điều kiện

### 5.1. Bộ headers thường gặp

| Header | Mục đích | Test quan trọng |
|---|---|---|
| `Strict-Transport-Security` | HSTS: yêu cầu browser dùng HTTPS cho host | Chỉ phục vụ trên HTTPS; max-age và scope đúng |
| `X-Content-Type-Options: nosniff` | Hạn chế MIME sniffing | Có ở response cần chính sách này |
| `Content-Security-Policy` | Kiểm soát nguồn script/style/frame và tài nguyên khác | Policy không quá rộng; không phá UI hợp lệ |
| `X-Frame-Options` | Chống clickjacking theo chính sách legacy | `DENY`/`SAMEORIGIN` hoặc policy thay bằng CSP |
| `Referrer-Policy` | Kiểm soát thông tin Referrer | Giá trị đúng và browser behavior |
| `Permissions-Policy` | Điều khiển một số browser capabilities | Cú pháp và scope thích hợp |
| `Cache-Control` | Tránh lưu response nhạy cảm | `no-store`/private logic |
| `Access-Control-Allow-*` | CORS | Chỉ origin/method/headers được phép; preflight đúng |

Không có một header checklist cố định đúng cho mọi application/API. Ví dụ CSP cho HTML khác JSON API, HSTS phải tính cả subdomains và HTTPS topology.

### 5.2. Tomcat HttpHeaderSecurityFilter

Tomcat 11 có `org.apache.catalina.filters.HttpHeaderSecurityFilter` để thêm HSTS, anti-clickjacking header và `nosniff`. Ví dụ cấu hình webapp:

~~~xml
<filter>
    <filter-name>securityHeaders</filter-name>
    <filter-class>org.apache.catalina.filters.HttpHeaderSecurityFilter</filter-class>
    <async-supported>true</async-supported>
    <init-param>
        <param-name>hstsMaxAgeSeconds</param-name>
        <param-value>31536000</param-value>
    </init-param>
    <init-param>
        <param-name>antiClickJackingOption</param-name>
        <param-value>SAMEORIGIN</param-value>
    </init-param>
</filter>
<filter-mapping>
    <filter-name>securityHeaders</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
~~~

Đây là **trích đoạn `web.xml`**, không phải một file đầy đủ. Filter chỉ đặt HSTS khi request được nhận diện là **secure**. Nếu TLS terminate tại reverse proxy nhưng Tomcat không tin đúng scheme từ proxy, `HSTS` có thể thiếu dù public site là HTTPS; cần kiểm tra cả proxy và `RemoteIpValve`.

### 5.3. HSTS và thử nghiệm an toàn

Ví dụ:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Đây là chính sách mạnh. Trước khi bật trên domain thật, kiểm tra **mọi subdomain liên quan** đã hỗ trợ HTTPS ổn định. Không thêm `preload` hoặc `includeSubDomains` vào production chỉ để vượt một test, vì browser có thể ghi nhớ chính sách và gây gián đoạn lâu dài.

Trong CI có thể assert header trên HTTPS staging và assert HSTS **không được thêm bởi filter** trên HTTP request không được đánh dấu secure, trừ khi edge tự thêm theo policy khác.

### 5.4. CORS và preflight

Ví dụ browser SPA từ `https://ui.example.test` gọi API ở `https://api.example.test`:

~~~http
OPTIONS /shop/api/orders HTTP/1.1
Origin: https://ui.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-request-id
~~~

Response hợp lệ theo contract có thể chứa:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://ui.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: content-type,x-request-id
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Đây là response minh họa của **CORS implementation**, không phải mặc định Tomcat. Nếu cho phép credentials, **không** dùng `Access-Control-Allow-Origin: *`; browser sẽ chặn vì policy CORS. `Vary: Origin` giúp caches phân biệt response khi origin cho phép thay đổi.

### 5.5. Test CORS bằng curl chưa đủ

~~~bash
curl -i -X OPTIONS \
  -H 'Origin: https://ui.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type' \
  https://api.example.test/shop/api/orders
~~~

`curl` có thể đọc response dù browser sẽ chặn CORS. Vì vậy cần thêm browser test (Playwright/Selenium hoặc công cụ phù hợp) để xác minh **browser enforcement** và cookie credentials mode.

### 5.6. Test các trường hợp CORS không được phép

- Origin không nằm trong allowlist.
- Request method không được phép.
- Header không được phép.
- Preflight với credentials và origin không hợp lệ.
- Redirect giữa preflight hoặc giữa các origins.
- Cache dùng response của Origin A cho Origin B.

Không cần trả cùng status 403 cho mọi trường hợp; API CORS có thể phản hồi không có allow headers, khiến browser chặn. Chốt expected behavior theo policy.

## 6. Đọc và ghi tiếng Việt: charset của response

### 6.1. Ký tự Java và bytes qua HTTP khác nhau

Một Java `String` là chuỗi ký tự, còn HTTP truyền bytes. Nếu server encode thành UTF-8 nhưng client decode bằng ISO-8859-1, chữ `Đặng, cà phê, tiếng Việt` có thể hiện thành ký tự méo.

Kiểm thử phải so sánh **decoded Unicode string** và/hoặc bytes UTF-8 thật, không chỉ xem tên file/Content-Type.

### 6.2. Cấu hình response trước khi lấy writer

Ví dụ Servlet:

~~~java
@Override
protected void doGet(HttpServletRequest req,
                     HttpServletResponse resp)
        throws IOException {
    resp.setContentType("text/plain; charset=UTF-8");
    resp.getWriter().write("Xin chào, cà phê sữa đá!");
}
~~~

`setContentType` và `setCharacterEncoding` cần được đặt **trước `getWriter()` hoặc khi response chưa commit**. Sau khi đã lấy writer, thay character encoding có thể không còn tác dụng. Trên Jakarta Servlet 6.1, nếu không chọn charset, writer default thường theo chuẩn là ISO-8859-1 trong điều kiện chưa được cấu hình khác.

### 6.3. Không trộn Writer và OutputStream

~~~java
resp.getWriter();       // Dành cho text với charset
resp.getOutputStream(); // Dành cho bytes
~~~

Trong cùng response, thường không được dùng cả hai trừ khi response reset hợp lệ. Nếu phục vụ file nhị phân, dùng output stream và `application/octet-stream` hoặc MIME chính xác, không biến bytes thành String rồi ghi lại bằng writer.

### 6.4. web.xml đặt default encoding

Với Servlet webapp phù hợp:

~~~xml
<request-character-encoding>UTF-8</request-character-encoding>
<response-character-encoding>UTF-8</response-character-encoding>
~~~

Đây là **trích đoạn cấu hình trong `web-app`**, không phải file `web.xml` hoàn chỉnh. Default có ích nhưng vẫn cần kiểm thử các Servlet/filters đặt charset riêng và những body không phải text.

### 6.5. Kiểm thử bằng curl

~~~bash
curl --silent --show-error \
  --dump-header /tmp/shop-headers.txt \
  --output /tmp/shop-body.txt \
  http://127.0.0.1:8080/shop/api/message
~~~

Xem headers, decoded body theo UTF-8 và byte sequence thực. Ở Unix, có thể dùng `xxd` hoặc hex viewer tương đương; đừng dùng một terminal font thiếu glyph làm bằng chứng dữ liệu mã hóa sai.

Một assertion tốt so response body với nguyên chuỗi `"Xin chào, cà phê sữa đá!"` theo UTF-8, gồm dấu thanh, không chỉ so substring ASCII `"Xin chao"`.
## 7. Mã hóa request body, form và query string

### 7.1. Phân biệt ba con đường dữ liệu

| Thành phần | Ví dụ | Nơi quyết định cách decode |
|---|---|---|
| URI path | `/shop/products/caf%C3%A9` | Tomcat Connector URI decoding / routing |
| Query string | `?q=caf%C3%A9` | `URIEncoding` / Connector query parameter handling |
| Request body form | `q=caf%C3%A9` với `application/x-www-form-urlencoded` | `Content-Type;charset` hoặc request character encoding |
| Request body JSON | `{"q":"café"}` | JSON parser/application theo UTF-8 |
| Multipart | File + form fields | Multipart parser và từng part content type |

**Đừng dùng một setting để giả định mọi nguồn đã được giải mã giống nhau.** Tomcat 11 HTTP Connector có `URIEncoding` mặc định UTF-8 và `useBodyEncodingForURI` mặc định `false`: encoding của body không mặc định quyết định query decoding.

### 7.2. Đặt request character encoding đúng thời điểm

Ví dụ:

~~~java
@Override
protected void doPost(HttpServletRequest req,
                      HttpServletResponse resp)
        throws IOException {
    req.setCharacterEncoding("UTF-8");
    String name = req.getParameter("name");

    resp.setContentType("text/plain; charset=UTF-8");
    resp.getWriter().write(name == null ? "" : name);
}
~~~

Với form body, `setCharacterEncoding` cần thực thi **trước** `getParameter`/`getReader` nếu muốn ảnh hưởng việc parse request body theo Servlet semantics. Nếu một filter hoặc auth middleware đã đọc parameters trước, thay encoding sau đó có thể không cứu được nội dung bị decode sai.

Có thể đặt `SetCharacterEncodingFilter` trong Tomcat hoặc default request encoding trong webapp, nhưng vẫn phải test filter ordering và API behavior trên request thật.

### 7.3. Gửi form UTF-8 bằng curl

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded; charset=UTF-8' \
  --data-urlencode 'name=Trần Nhật Minh' \
  http://127.0.0.1:8080/shop/api/form-echo
~~~

Endpoint `/api/form-echo` là ví dụ giả định. `--data-urlencode` giúp mã hóa ký tự cần thiết cho form; so output với input Unicode nguyên vẹn.

Test thêm các chuỗi:

- `"Tiếng Việt có dấu: Đỗ Thị Ánh"`.
- `"A+B & C=D"`: dấu `+` trong form có semantics dấu cách nếu không encode.
- `"100% đúng"`: ký tự `%` cần percent-encoding.
- `"日本語/한국어/🙂"`: ký tự ngoài ASCII và surrogate pairs.
- String rỗng, ký tự kết hợp (combining marks) và ký tự xuống dòng trong body khi contract cho phép.

### 7.4. Query string có dấu

~~~bash
curl --get \
  --data-urlencode 'q=cà phê sữa đá' \
  --dump-header - \
  http://127.0.0.1:8080/shop/api/search
~~~

`curl --get --data-urlencode` đưa cặp parameter vào query string. So `request.getParameter("q")` với chuỗi mong đợi. Nếu mismatch, kiểm tra `URIEncoding` và double encoding từ upstream chứ không vội đổi `Content-Type` của GET.

### 7.5. Dấu cộng và %20 không đồng nhất trong mọi ngữ cảnh

Trong `application/x-www-form-urlencoded`, `+` thường biểu thị dấu cách và dấu cộng literal cần encode `%2B`. Trong URI path, dấu `+` không đương nhiên là space.

Một lỗi phổ biến là áp dụng form URL decoding lên **toàn bộ đường dẫn**, làm sai resource key. Test tách query/form/path, đặc biệt khi key chứa `+`, `%2F` hoặc ký tự percent-encoded.

### 7.6. Request JSON không phải form parameters

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  --data-binary '{"name":"Hà Nội","note":"cà phê"}' \
  http://127.0.0.1:8080/shop/api/json-echo
~~~

Với JSON, ứng dụng nên parse body bằng JSON library, không kỳ vọng `request.getParameter("name")` tự đọc nội dung JSON. Dữ liệu JSON trên wire cần được xử lý theo UTF-8; nếu chương trình tự đọc `InputStream` rồi tạo `new String(bytes)` không chỉ rõ charset, kết quả có thể phụ thuộc default JVM/logic.

### 7.7. Kiểm tra lỗi input encoding

Không chỉ test “happy path”; cân nhắc:

- Byte sequences UTF-8 không hợp lệ.
- Percent encoding không hợp lệ trong URI.
- Trộn UTF-8 với legacy encoding không đúng contract.
- Query double percent-encoded dẫn đến decode hai lần.
- Request body khai charset không được hỗ trợ.
- JSON/HTML bị encode hai lần ở view layer.
- Emoji/Unicode vượt quy tắc ứng dụng (ví dụ DB collation/length).

Status kỳ vọng có thể là 400 hoặc 415 tùy validation/application policy. Kiểm tra Tomcat và proxy phản hồi **an toàn, nhất quán**, không lộ stack trace, không trả 500 tùy tiện cho input do client sai.

## 8. URI, path và reverse proxy có thể thay cách decode

### 8.1. Vì sao path là trường hợp đặc biệt?

~~~http
GET /shop/api/items/caf%C3%A9 HTTP/1.1
Host: shop.example.test
~~~

Tomcat phải parse URI, chọn Context, chọn Servlet mapping rồi framework có thể decode thêm path variable. Một ứng dụng có thể làm sai vì tự `URLDecoder.decode` lần nữa trên giá trị đã decode.

Test cả URL đi **trực tiếp Tomcat** và qua proxy, vì upstream có thể normalize path khác.

### 8.2. Encoded slash, backslash và path traversal

Các chuỗi như `%2F` hoặc `%5C` có thể bị Connector/proxy ứng xử khác nhau theo security policy và phiên bản. Một số configuration cho phép xử lý encoded solidus theo tùy chọn; không bật hỗ trợ thư giãn chỉ vì một bài test cũ kỳ vọng URL chứa slash được chấp nhận.

Kiểm tra:

- Path chuẩn có ký tự UTF-8 hợp lệ.
- Dấu chấm/`..` được normalize đúng và không vượt context.
- Encoded separator không làm đi tới resource ngoài dự kiến.
- Direct Tomcat và proxy không mâu thuẫn về decode/normalize.
- Invalid escape hoặc control chars được từ chối an toàn.

Chỉ chạy negative tests trên staging/lab và tránh log payload mang dữ liệu nhạy cảm.

### 8.3. URIEncoding không phải request body encoding

Một Connector trong `server.xml` có thể dùng:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           URIEncoding="UTF-8"
           useBodyEncodingForURI="false" />
~~~

Đây là **trích đoạn Connector**, không phải full `server.xml`. `URIEncoding=UTF-8` là giá trị mặc định của Tomcat 11; đặt tường minh để mô tả contract. `useBodyEncodingForURI=false` tách query decoding khỏi body encoding. Hãy kiểm thử sau thay config theo quy trình restart/rollout được hỗ trợ.

### 8.4. Host, scheme và port sau TLS termination

Với public URL:

~~~text
https://shop.example.test/shop/login
      |
      | TLS termination
      v
http://tomcat-internal:8080/shop/login
~~~

Ứng dụng có thể dựa vào `request.isSecure()`, `getScheme()`, `getServerName()`, `getServerPort()` để tạo redirects và cookie `Secure`. Nếu Tomcat nhận scheme `http` từ proxy nhưng host không cấu hình trusted proxy handling, redirect có thể quay về `http://...:8080`.

Test cả:

- Public HTTPS base URL.
- Backend direct HTTP URL trong lab.
- Redirect location sau login.
- Cookie `Secure`/`SameSite`.
- HSTS và security filters.
- Client IP trong access logs nếu chính sách yêu cầu.

### 8.5. RemoteIpValve: chỉ tin proxy đã xác định

Tomcat `RemoteIpValve` xử lý `X-Forwarded-For`/`X-Forwarded-Proto` từ proxy trong phạm vi trust configuration.

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       internalProxies="10.10.0.0/16" />
~~~

`10.10.0.0/16` chỉ là CIDR ví dụ; phải thay bằng network proxy thật, không mặc định mọi private IP đều tin cậy. Proxy đầu vào phải loại bỏ các forwarded headers do client tự chèn trước khi ghi giá trị được chứng thực.

**Không kiểm thử chống header spoofing bằng cách nhắm hệ thống của người khác.** Trong staging, giả lập client gửi `X-Forwarded-Proto: https` trực tiếp vào backend và xác minh rằng nó **không được tin** nếu client không thuộc trusted proxy set.

## 9. Content-Encoding không phải character encoding

### 9.1. Phân biệt hai trục

~~~http
Content-Type: text/plain; charset=UTF-8
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

- `charset=UTF-8`: biến **ký tự** thành bytes để biểu diễn text.
- `Content-Encoding: gzip`: nén **representation bytes** để truyền/lưu.
- `Accept-Encoding`: client thông báo các content codings có thể giải nén.
- `Transfer-Encoding`: encoding chuyển giao ở tầng message framing HTTP/1.1, không phải gzip content coding giống trên.

Một response có thể vừa là UTF-8, vừa gzip. Chỉ kiểm tra `Content-Type` sẽ không phát hiện lỗi double compression hoặc thiếu `Vary`.

### 9.2. Connector compression Tomcat

Tomcat HTTP Connector có tùy chọn `compression`; mặc định của Tomcat 11 HTTP Connector là `off`. Để thử nén trong staging:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           compression="on"
           compressionMinSize="2048"
           compressibleMimeType="text/plain,text/html,application/json" />
~~~

Đây là snippet; file cấu hình thật phải chứa các phần Server/Service/Engine đầy đủ. Khi gzip được bật, response ngắn, MIME không nằm trong list, client không chấp nhận gzip, response đã được compress trước hoặc Servlet dùng sendfile có thể cho kết quả khác nhau.

### 9.3. Kiểm tra response đã nén bằng curl

~~~bash
curl --silent --show-error \
  --header 'Accept-Encoding: gzip' \
  --raw \
  --dump-header /tmp/gzip-headers.txt \
  --output /tmp/gzip-body.bin \
  http://127.0.0.1:8080/shop/api/large-text
~~~

`--raw` tránh việc curl tự giải nén theo đường đi này; lưu dữ liệu binary vào file thay vì in terminal. Chỉ assert `Content-Encoding: gzip` khi payload, MIME và response size **đáp ứng cấu hình nén**.

### 9.4. Kiểm tra client giải nén đúng

~~~bash
curl --silent --show-error \
  --compressed \
  --output /tmp/decompressed.txt \
  http://127.0.0.1:8080/shop/api/large-text
~~~

`--compressed` thông báo content encodings curl hỗ trợ và tự giải nén khi server nén. So **nội dung sau giải nén** với expected text, không chỉ so `Content-Length` của dữ liệu nén với độ dài UTF-8.

### 9.5. Các test quan trọng với compression

- `Accept-Encoding: gzip` và response đủ lớn → gzip khi policy cho phép.
- Không gửi `Accept-Encoding` → không giả định gzip.
- Text nhỏ dưới threshold → có thể không gzip.
- Response 204/304 không có representation body như response 200 thông thường.
- Proxy có thể nén ở edge dù Tomcat không nén.
- `Vary: Accept-Encoding` phù hợp với caching.
- Không double compress nếu app/framework đã đặt `Content-Encoding`.
- Với nội dung chứa secret và attacker-controlled data phản hồi trong cùng compressed context, cân nhắc rủi ro side-channel (BREACH-like) và không bật nén mù.

## 10. Cookie: hiểu Set-Cookie và Cookie request

### 10.1. Set-Cookie ở response, Cookie ở request

Server thiết lập:

~~~http
Set-Cookie: JSESSIONID=example-123; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

Client có thể gửi lại sau đó:

~~~http
Cookie: JSESSIONID=example-123
~~~

**Request Cookie header thường chỉ chứa cặp name=value**, không gửi lại `Secure`, `HttpOnly`, `SameSite`, `Path`. Những thuộc tính đó là hướng dẫn **lưu và gửi cookie** của user agent, không phải chuỗi client phải echo.

Vì vậy test “request Cookie có chữ Secure” là sai loại assertion. Hãy đọc các `Set-Cookie` lines và kiểm tra cookie store/browser behavior.

### 10.2. Các thuộc tính cần test

| Thuộc tính | Ý nghĩa | Kiểm thử |
|---|---|---|
| `Secure` | Cookie chỉ gửi trên kênh bảo mật theo browser policy | Không gửi qua HTTP không bảo mật |
| `HttpOnly` | Không đọc được qua `document.cookie` | Browser script không thấy cookie |
| `SameSite=Strict` | Hạn chế cross-site rất chặt | Cross-site navigation/POST bị ảnh hưởng như policy |
| `SameSite=Lax` | Cho phép một số top-level cross-site navigations an toàn | Cross-site subresource/unsafe request khác top-level GET |
| `SameSite=None` | Cho phép dùng trong cross-site contexts | Kết hợp `Secure` để browser chấp nhận |
| `Path` | Giới hạn đường dẫn cookie gửi tới | Đúng context path hoặc root theo yêu cầu |
| `Domain` | Giới hạn host/domain scope | Không phát tán qua sibling subdomain trái policy |
| `Max-Age` | Thời gian sống tính theo giây | Expiry, logout, session lifecycle |
| `Expires` | Thời điểm hết hạn theo wall clock | Test đồng hồ/expiry và ưu tiên Max-Age khi cùng có |
| `Partitioned` | Phân vùng cookie theo top-level site trong browser hỗ trợ | Tương thích CHIPS và `Secure` |
| `__Host-` / `__Secure-` prefix | Browser áp đặt ràng buộc tên cookie | Đúng Secure/Path/no Domain đối với `__Host-` |

`HttpOnly` **không ngăn cookie được gửi cùng HTTP requests** và không thay thế CSRF protection. `SameSite` là một lớp phòng vệ, không bảo đảm chống mọi CSRF nếu ứng dụng có flows ngoại lệ hoặc lỗ hổng khác.

### 10.3. Scope theo host và path

Cookie:

~~~http
Set-Cookie: theme=dark; Path=/shop; SameSite=Lax
~~~

được gửi tới đường dẫn `/shop` và phạm vi path phù hợp của nó, nhưng thường **không** tới `/admin`. Với `Domain` không đặt, cookie thường host-only, hạn chế chia sẻ subdomain không cần thiết.

Test session cookie sau khi WAR đổi context từ `/shop` sang `/`. Nhiều lỗi “login xong mất phiên” do browser lưu cookie với `Path` của deployment cũ hoặc có nhiều cookie cùng tên ở paths khác nhau.

### 10.4. Cookie name có prefix

Ví dụ cookie nhạy cảm nên cân nhắc:

~~~http
Set-Cookie: __Host-session=opaque; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

Cookie tên `__Host-...` cần Secure, Path=/ và không có Domain theo ràng buộc prefix trong browser hỗ trợ. Điều đó khiến cookie scope **root của host**, không phải context riêng `/shop`. Nếu muốn nhiều ứng dụng cùng hostname nhưng session cookies khác nhau, cần thiết kế tên/scope, không tự dùng prefix mà bỏ qua tác động.

### 10.5. Không mặc định trình duyệt chấp nhận mọi Set-Cookie

Browser có thể bỏ cookie vì:

- `SameSite=None` mà thiếu `Secure`.
- Cookie prefix bị vi phạm.
- Domain không khớp host/public suffix.
- Cookie vượt kích thước/quota hoặc thuộc tính không hợp lệ.
- Cookie third-party bị chặn theo browser policy.
- Redirect hoặc response đi qua domain khác.
- Clock/time mismatch hoặc `Max-Age=0`.

Vì vậy test phải có **hai lớp**: header đúng và browser thực sự **store/replay** cookie theo điều kiện cần.

## 11. Tạo cookie trong Jakarta Servlet và Tomcat

### 11.1. Ví dụ cookie ứng dụng

Jakarta Servlet 6.1 hỗ trợ `Cookie.setAttribute(...)` cho các thuộc tính như `SameSite`:

~~~java
import jakarta.servlet.http.Cookie;

Cookie cookie = new Cookie("theme", "dark");
cookie.setPath("/shop");
cookie.setHttpOnly(true);
cookie.setSecure(true);
cookie.setMaxAge(3600);
cookie.setAttribute("SameSite", "Lax");

response.addCookie(cookie);
~~~

Khi dùng trực tiếp HTTP lab `http://127.0.0.1`, browser có quy tắc special-case tùy vendor với localhost; **không lấy hành vi đó thay thế test HTTPS thật**. Cookie `Secure` cần được kiểm thử qua HTTPS staging domain.

Đối với cookie giá trị Unicode/JSON, dùng cách encode phù hợp với cookie syntax (ví dụ base64url hoặc format do app định nghĩa); đừng nhét object JSON raw có dấu/phân tách đặc biệt vào cookie rồi mong mọi browser xử lý giống nhau.

### 11.2. Session cookie JSESSIONID không giống cookie tùy chọn

`JSESSIONID` thường được container/session manager phát khi cần theo dõi phiên. Cấu hình session cookie có thể qua `web.xml`:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

Đây là trích đoạn, không phải full `web.xml`. Tham số `secure=true` trong app chạy HTTP lab có thể khiến trình duyệt không gửi session cookie, nên test đúng topology HTTPS; không tắt Secure trên production để “sửa” browser test.

### 11.3. CookieProcessor ở Tomcat 11

Trong Context configuration, Tomcat 11 sử dụng mặc định `org.apache.tomcat.util.http.Rfc6265CookieProcessor`. Có thể cấu hình SameSite mặc định:

~~~xml
<Context>
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
~~~

Đây là **Context XML minh họa**, cần đặt đúng nơi quản lý Context. `sameSiteCookies` hỗ trợ `unset` (mặc định), `none`, `lax`, `strict`. Mặc định `unset` nghĩa Tomcat không tự thêm SameSite cho mọi cookie qua processor, không có nghĩa browser không áp default policy của chính nó.

`partitioned` có thể được cấu hình ở CookieProcessor theo tài liệu Tomcat, nhưng không nên bật rộng mà chưa kiểm thử browser support và yêu cầu third-party use cases.

### 11.4. Không đặt cookie session ở nhiều tầng một cách mâu thuẫn

Nếu Tomcat SessionCookieConfig, framework authentication, response filter và reverse proxy cùng đặt `Set-Cookie` với tên `JSESSIONID` nhưng `Path/Domain` khác, browser có thể lưu nhiều cookie cùng tên. Lúc đó Servlet nhận giá trị nào còn phụ thuộc request ordering và parsing policy, dẫn tới session fixation/mất phiên hoặc logout không hết.

Kiểm tra **tất cả Set-Cookie headers** ở login/refresh/logout và route; truy xuất cookie jar để xem có trùng tên với khác scope không.

### 11.5. Tạo session chỉ khi cần

Một endpoint stateless gọi `request.getSession()` có thể tạo phiên và phát `JSESSIONID` không mong muốn. Với API không cần phiên, dùng `getSession(false)` và test rằng request không tự tạo cookie/session state.

Khi logout, invalidation ở server và expiration cookie ở client phải cùng scope: đúng `Path`, `Domain` và tên. Set `Max-Age=0` cho một cookie khác Path có thể **không xóa** cookie cũ.

## 12. Cookie jar bằng curl: kiểm tra lưu và gửi lại

### 12.1. Lưu session cookie

~~~bash
curl --silent --show-error \
  --cookie-jar /tmp/shop-cookies.txt \
  --dump-header /tmp/login-headers.txt \
  --output /dev/null \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'username=demo-user' \
  --data-urlencode 'password=lab-only' \
  https://shop.example.test/shop/login
~~~

Đây là tài khoản/domain staging giả định. Cookie jar file chứa session token, cần permissions hạn chế và dọn sau lab. Không copy credential thật vào lệnh shell vì history/process list/log có thể lưu nó.

### 12.2. Gửi lại cookie và kiểm tra phiên

~~~bash
curl --silent --show-error \
  --cookie /tmp/shop-cookies.txt \
  --cookie-jar /tmp/shop-cookies.txt \
  --dump-header - \
  https://shop.example.test/shop/account
~~~

Cùng jar giúp lưu cookie mới (nếu có). Xác minh response là dữ liệu đúng của demo user, không được nhận session của user khác hoặc redirect về login ngoài dự kiến.

### 12.3. Kiểm tra HTTPS và HTTP riêng biệt

- Qua HTTPS, session `Secure` cookie được browser gửi khi đúng host/path/scope.
- Qua HTTP công khai, browser **không được** gửi cookie Secure theo standard behavior.
- Khi đi qua proxy TLS termination, Tomcat phải nhận scheme/secure info đúng để tạo redirects/security headers như contract.

`curl` không tái hiện hoàn toàn SameSite, third-party cookie blocking hay browser cookie prefix enforcement. Đừng dùng curl một mình để khẳng định chính sách browser đã an toàn.

### 12.4. Xác minh logout

1. Login và lưu cookie.
2. Truy cập protected endpoint thành công.
3. Gửi logout theo đúng method + CSRF policy.
4. Quan sát response `Set-Cookie` expire cookie phù hợp (nếu có).
5. Gửi lại jar cũ để kiểm tra session server đã invalidated.
6. Truy cập protected endpoint phải fail auth hoặc redirect login.
7. Kiểm tra remember-me/refresh cookies riêng nếu ứng dụng có.

Không chỉ assert `Set-Cookie: JSESSIONID=; Max-Age=0` mà bỏ qua khả năng server vẫn chấp nhận session token cũ.

## 13. SameSite, CORS và CSRF: ba lớp khác nhau

### 13.1. SameSite quyết định cookie được gửi ở browser context nào

`SameSite=Strict` hạn chế nhiều cross-site navigations; `Lax` có thể cho cookie trong một số top-level navigations dùng safe methods; `None` cho phép cross-site trong điều kiện browser hỗ trợ và cookie có `Secure`.

**Cross-origin không đồng nghĩa cross-site.** Hai subdomains có thể là cross-origin nhưng same-site theo schemeful site calculation. Cần thử đúng host/scheme của frontend/backend, không chỉ đổi port của localhost.

### 13.2. CORS quyết định JS ở origin khác có thể đọc response không

CORS là cơ chế browser kiểm soát cross-origin access; không bảo vệ API khỏi direct clients như curl. Một request không được phép đọc response vẫn có thể đã được gửi trong các trường hợp simple requests, nên CORS **không thay thế CSRF defense**.

### 13.3. CSRF cần kiểm tra ở endpoint thay đổi trạng thái

Với Cookie-based authentication:

- POST/PUT/PATCH/DELETE phải có CSRF strategy phù hợp (token, Origin/Referer validation hoặc giải pháp framework).
- SameSite là một lớp bổ sung, không phải biện pháp duy nhất cho mọi threat model.
- CORS allow credentials phải giới hạn origin rõ ràng.
- Không dùng GET để thay đổi trạng thái vì top-level navigation với Lax cookie có thể gửi phiên.

### 13.4. Test matrix theo ngữ cảnh browser

| Trường hợp | Điều muốn xác minh |
|---|---|
| Same-origin HTTPS | Cookie được lưu/gửi như mong đợi |
| Cross-origin cùng site | Cookie/CORS behavior theo credentials mode |
| Cross-site top-level GET | Lax/Strict policy |
| Cross-site POST từ form | Cookie/CSRF policy có chặn thao tác trái phép |
| Cross-site XHR/fetch | CORS + SameSite + third-party policy |
| Redirect qua domain khác | Không phát tán session cookie |
| HTTP downgrade | Secure cookie không gửi qua HTTP |
| Logout rồi back/refresh | Server không chấp nhận phiên cũ |

Chạy các trường hợp browser-based với hai test origins thực và HTTPS hợp lệ, không suy từ `curl -H Origin`.
## 14. Redirect: status, Location và HTTP method

### 14.1. Một redirect là một HTTP response riêng

~~~http
HTTP/1.1 302 Found
Location: /shop/login
Cache-Control: no-store
~~~

Client nhận một response có status `3xx` rồi **tạo request mới** tới `Location`. Nếu HTTP client tự follow, test có thể chỉ thấy response cuối cùng `200` và bỏ qua hop chuyển hướng không an toàn hoặc sai method.

**Kiểm thử redirect nên bắt đầu bằng client tắt auto-follow** để assert status, `Location`, cookies và cache policy của từng hop.

### 14.2. Bảng redirect codes

| Status | Ý nghĩa | Sau POST | Dùng khi |
|---|---|---|---|
| `301 Moved Permanently` | Đích mới vĩnh viễn | Một số client đổi POST thành GET | Canonical URL migration |
| `302 Found` | Đích mới tạm thời | Browser/client thường đổi POST thành GET | Web redirect truyền thống |
| `303 See Other` | Đọc tài nguyên khác | Client dùng GET (trừ HEAD nuance) | Post/Redirect/Get |
| `307 Temporary Redirect` | Chuyển tạm giữ method | Phải giữ method/body | Chuyển endpoint API tạm thời |
| `308 Permanent Redirect` | Chuyển vĩnh viễn giữ method | Phải giữ method/body | API migration bảo toàn method |

`301`/`302` có hành vi lịch sử khiến POST đổi thành GET; không dùng chúng nếu nghiệp vụ đòi chắc chắn replay POST. `307`/`308` giữ method, nhưng phải đánh giá rủi ro gửi lại body, transaction và idempotency.

### 14.3. Mẫu Post/Redirect/Get

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat Servlet
    B->>T: POST /shop/orders
    T-->>B: 303 See Other, Location /shop/orders/42
    B->>T: GET /shop/orders/42
    T-->>B: 200 confirmation page
~~~

PRG ngăn refresh trang kết quả vô tình gửi lại POST theo hành vi thường gặp, nhưng không thay thế idempotency key, unique constraint hoặc transaction cho các hành động quan trọng như thanh toán.

### 14.4. sendRedirect của Jakarta Servlet 6.1

~~~java
@Override
protected void doPost(HttpServletRequest req,
                      HttpServletResponse resp)
        throws IOException {
    String orderId = createOrderAndReturnSafeId(req);
    String target = req.getContextPath() + "/orders/" + orderId;

    resp.sendRedirect(target, HttpServletResponse.SC_SEE_OTHER);
}
~~~

`createOrderAndReturnSafeId` là helper minh họa; `orderId` phải là ID do ứng dụng tạo và hợp lệ cho URL path segment. Overload `sendRedirect(String, int)` cho phép chỉ định 303 trên Servlet 6.1; `sendRedirect(String)` mặc định trả `302 Found`.

`sendRedirect` commit response; không gọi sau khi response đã committed. Tùy `Location` tương đối và Connector config, Tomcat có thể chuyển thành absolute URL. Vì vậy test phải so **URL đích sau resolve**, không dựa vào format raw duy nhất.

### 14.5. Relative URL, context path, absolute URL

~~~text
Public request:
  https://shop.example.test/shop/cart

Redirect:
  Location: /shop/checkout

Resolved target:
  https://shop.example.test/shop/checkout
~~~

Khi deploy `ROOT.war` thay cho `shop.war`, context path đổi. Code hard-code `/shop` có thể trả redirect 404. Nếu reverse proxy nhận HTTPS mà Tomcat thấy HTTP và xây absolute `Location`, URL có thể bị downgrade hoặc chứa backend port 8080. Kiểm tra `request.getScheme()`/`isSecure()` và trusted proxy settings.

### 14.6. 201 + Location không phải 3xx

~~~http
HTTP/1.1 201 Created
Location: /shop/api/orders/42
Content-Type: application/json

{"id":"42"}
~~~

`201 Created` dùng `Location` để chỉ resource mới nhưng client **không tự redirect** như status 3xx. Bài test tạo resource qua JSON API không nên ép response thành 303 chỉ vì có Location.

## 15. Kiểm thử redirect bằng curl

### 15.1. Không follow để xem hop đầu

~~~bash
curl --silent --show-error \
  --dump-header - \
  --output /dev/null \
  http://127.0.0.1:8080/shop/old-route
~~~

Assert status `301/302/303/307/308` đúng contract và `Location` hợp lệ. Khi test auth redirects, không in raw `Set-Cookie`/token vào log CI công khai.

### 15.2. Follow có giới hạn

~~~bash
curl --location --max-redirs 5 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} redirects=%{num_redirects} final=%{url_effective}\n' \
  http://127.0.0.1:8080/shop/old-route
~~~

Final `200` chưa đủ: kiểm tra số hops, cuối cùng đến đúng scheme/hostname/path, không redirect loop và không nhảy tới domain trái allowlist.

### 15.3. POST và chuyện ép -X

~~~bash
curl --silent --show-error \
  --dump-header - \
  --output /dev/null \
  --data 'order=demo' \
  http://127.0.0.1:8080/shop/forms/order
~~~

`--data` mặc định dùng POST. **Không dùng `-X POST -L` rồi coi method sau redirect là hành vi mặc định của browser** vì ép method bằng CLI có thể làm kết quả khác. Kiểm thử method preservation bằng client có thể quan sát **request thứ hai**, không chỉ final status.

### 15.4. Negative cases

- Redirect loop A→B→A hoặc vượt `max-redirs`.
- `Location` thiếu/bị lỗi/không được URI parser chấp nhận.
- Redirect HTTP→HTTPS rồi lại HTTPS→HTTP.
- Redirect về hostname hoặc port nội bộ.
- POST→302 khi policy bắt buộc 303 hoặc 307.
- Query/fragment bị bỏ, nhân đôi hoặc encode lại sai.
- Redirect qua external domain kèm token/cookie.
- Cookie mới bị đặt ở sai host/path trong chuỗi login.
- Redirect về 404 vì context path thay đổi.

## 16. Chống open redirect và credential leakage

### 16.1. Open redirect

Một login endpoint nhận:

~~~text
/login?next=/shop/account
~~~

nên cho phép target nội bộ hợp lệ, không tin `next` tùy ý để gửi `Location: https://untrusted.example/...`. Nếu code cho phép external redirect không kiểm soát, domain uy tín có thể bị lợi dụng làm bước trung gian cho phishing và token leakage.

### 16.2. Thiết kế xác minh target

- Chỉ cho phép local paths phù hợp, normalize URI trước khi quyết định.
- Reject network-path reference `//...` dù chuỗi bắt đầu với `/`.
- Reject scheme lạ, userinfo, external hosts nếu không có allowlist rõ.
- Tránh chèn access token/PII vào query khi redirect.
- So khớp host theo parsed URI, không `startsWith("https://example.test")` vì hostname gần giống có thể đánh lừa kiểm tra.
- Khi cần redirect tới external origin hợp lệ, dùng allowlist chính xác (scheme/host/port) và ghi audit.
- Đảm bảo URL do proxy cung cấp không bị client spoof qua forwarded headers.

### 16.3. Test chống downgrade và rò credential

Kiểm tra:

- HTTPS login không redirect về HTTP.
- `Secure` cookie không được gửi qua HTTP.
- `Authorization` không được gửi sang external host trái policy.
- `Location` không chứa session ID hoặc token.
- `Referrer-Policy` phù hợp dữ liệu nhạy cảm.
- Redirect target có thể được browser xử lý an toàn khi URL có percent-encoding và Unicode.

Không dùng tùy chọn như `curl --location-trusted` trên redirects không tin cậy: nó có thể mở rộng phạm vi gửi credentials ngoài ý định.

## 17. Servlet demo để kiểm thử HTTP contract

### 17.1. Các routes

Một webapp lab dùng `@WebServlet` phục vụ:

- `GET /probe/text`: trả text UTF-8.
- `GET /probe/header`: trả một header được đặt bởi app.
- `GET /probe/cookie`: phát cookie thử.
- `GET /probe/redirect`: trả 303.
- `POST /probe/form`: đọc form UTF-8.
- `GET /probe/query`: phản hồi query parameter.

Không deploy những endpoints dạng echo/debug này trực tiếp ở production; dùng test account và không đưa secret/header auth vào response.

### 17.2. Jakarta Servlet 6.1 sample

~~~java
package com.example.testing;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@WebServlet(urlPatterns = {
    "/probe/text", "/probe/header", "/probe/cookie",
    "/probe/redirect", "/probe/form", "/probe/query"
})
public final class HttpContractProbeServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        String path = req.getServletPath();

        switch (path) {
            case "/probe/text" -> {
                resp.setContentType("text/plain; charset=UTF-8");
                resp.setHeader("Cache-Control", "no-store");
                resp.getWriter().write("Xin chào, cà phê sữa đá!");
            }
            case "/probe/header" -> {
                resp.setHeader("X-Contract-Version", "v1");
                resp.setContentType("application/json");
                resp.getOutputStream().write(
                    "{\"ok\":true}".getBytes(StandardCharsets.UTF_8));
            }
            case "/probe/cookie" -> {
                Cookie c = new Cookie("test_session", "opaque-lab-only");
                c.setPath(req.getContextPath().isEmpty()
                    ? "/" : req.getContextPath());
                c.setHttpOnly(true);
                c.setSecure(req.isSecure());
                c.setAttribute("SameSite", "Lax");
                resp.addCookie(c);
                resp.setStatus(HttpServletResponse.SC_NO_CONTENT);
            }
            case "/probe/redirect" -> resp.sendRedirect(
                req.getContextPath() + "/probe/text",
                HttpServletResponse.SC_SEE_OTHER);
            case "/probe/query" -> {
                resp.setContentType("text/plain; charset=UTF-8");
                String q = req.getParameter("q");
                resp.getWriter().write(q == null ? "" : q);
            }
            default -> resp.sendError(
                HttpServletResponse.SC_NOT_FOUND);
        }
    }

    @Override
    protected void doPost(HttpServletRequest req,
                          HttpServletResponse resp) throws IOException {
        if (!"/probe/form".equals(req.getServletPath())) {
            resp.sendError(HttpServletResponse.SC_METHOD_NOT_ALLOWED);
            return;
        }

        req.setCharacterEncoding("UTF-8");
        String name = req.getParameter("name");
        resp.setContentType("text/plain; charset=UTF-8");
        resp.getWriter().write(name == null ? "" : name);
    }
}
~~~

Mẫu dùng Java 17+ (switch arrow syntax) và Jakarta Servlet 6.1. Cần deploy dưới Context có annotation scanning phù hợp; khi `shop.war` là context `/shop`, URL thật có prefix `/shop`.

**Lưu ý an toàn:** `c.setSecure(req.isSecure())` trong probe chỉ để quan sát sự khác biệt khi gọi trực tiếp HTTP và qua HTTPS/proxy. Với auth cookie/session production, **Secure phải theo chính sách bảo mật**, không tự hạ xuống false chỉ vì proxy scheme bị cấu hình sai.

### 17.3. Smoke tests

~~~bash
curl -i http://127.0.0.1:8080/shop/probe/text
curl -i http://127.0.0.1:8080/shop/probe/header
curl -i http://127.0.0.1:8080/shop/probe/cookie
curl -i http://127.0.0.1:8080/shop/probe/redirect

curl --get --data-urlencode 'q=cà phê' \
  http://127.0.0.1:8080/shop/probe/query

curl -i --data-urlencode 'name=Nguyễn Minh' \
  http://127.0.0.1:8080/shop/probe/form
~~~

`/probe/text` không tự tạo session cookie; không assert `JSESSIONID` có trên mọi response. Cookie probe trả `204` nên không yêu cầu body. Với HTTPS staging, test Secure flag và browser acceptance tách riêng.

## 18. Test HTTP thật bằng Java HttpClient và JUnit

### 18.1. Client không tự follow

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

`Redirect.NEVER` giúp assert status và `Location` ban đầu. Đây là HTTP socket test; khác với `MockHttpServletResponse` chỉ ghi nhận lệnh gọi trong bộ nhớ.

### 18.2. Ví dụ JUnit 5 test class

~~~java
package com.example.testing;

import org.junit.jupiter.api.Test;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Locale;

import static org.junit.jupiter.api.Assertions.*;

class TomcatHttpContractIT {

    private static final String BASE =
        System.getProperty("test.baseUrl",
            "http://127.0.0.1:8080/shop");

    private final HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();

    private HttpResponse<byte[]> get(String path) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(
            URI.create(BASE + path))
            .timeout(Duration.ofSeconds(5))
            .GET().build();
        return client.send(request,
            HttpResponse.BodyHandlers.ofByteArray());
    }

    @Test
    void utf8Response() throws Exception {
        HttpResponse<byte[]> r = get("/probe/text");
        assertEquals(200, r.statusCode());
        String ct = r.headers().firstValue("content-type")
            .orElse("").toLowerCase(Locale.ROOT);
        assertTrue(ct.contains("charset=utf-8"));
        assertEquals("Xin chào, cà phê sữa đá!",
            new String(r.body(), StandardCharsets.UTF_8));
    }

    @Test
    void redirectPointsInsideContext() throws Exception {
        HttpResponse<byte[]> r = get("/probe/redirect");
        assertEquals(303, r.statusCode());
        String location = r.headers()
            .firstValue("Location").orElseThrow();

        URI resolved = URI.create(BASE + "/probe/redirect")
            .resolve(location);
        URI expectedBase = URI.create(BASE + "/");

        assertEquals(expectedBase.getScheme(), resolved.getScheme());
        assertEquals(expectedBase.getHost(), resolved.getHost());
        assertEquals(expectedBase.getPort(), resolved.getPort());
        assertEquals("/shop/probe/text", resolved.getPath());
    }

    @Test
    void cookieHasExpectedAttributes() throws Exception {
        HttpResponse<byte[]> r = get("/probe/cookie");
        assertEquals(204, r.statusCode());
        List<String> headers =
            r.headers().allValues("Set-Cookie");
        assertTrue(headers.stream().anyMatch(h ->
            h.startsWith("test_session=")
            && h.contains("HttpOnly")
            && h.contains("SameSite=Lax")));
    }
}
~~~

**Điều kiện chạy:** Tomcat/WAR demo đã khởi động từ test fixture hoặc CI setup; file này không tự khởi tạo container. Các assertions trên `Set-Cookie` đơn giản để học; suite production nên dùng cookie parser xử lý case-insensitive attributes, quoted values và nhiều Set-Cookie lines.

### 18.3. Test POST form UTF-8 với Java client

~~~java
String body = "name=Tr%E1%BA%A7n%20Nh%E1%BA%ADt%20Minh";

HttpRequest req = HttpRequest.newBuilder(
    URI.create(BASE + "/probe/form"))
    .header("Content-Type",
        "application/x-www-form-urlencoded; charset=UTF-8")
    .POST(HttpRequest.BodyPublishers.ofString(body))
    .timeout(Duration.ofSeconds(5))
    .build();

HttpResponse<String> r = client.send(
    req,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

assertEquals(200, r.statusCode());
assertEquals("Trần Nhật Minh", r.body());
~~~

Dữ liệu form ở đây đã được percent-encoded. Với input động, dùng encoder dành cho form field chứ không áp dụng `URLEncoder` mù lên toàn bộ URI path.

### 18.4. Phạm vi Java HttpClient và browser khác nhau

- Java HttpClient không có browser DOM để áp CSP.
- `CookieManager` Java không tái hiện toàn bộ `SameSite`/third-party cookie rules của Chrome/Firefox.
- HTTP client tự động follow redirects nếu cấu hình cho phép; cần tắt khi kiểm thử từng hop.
- Browser có cache, HSTS, service workers và cookie policies có thể ảnh hưởng test.
- Khi dùng HTTPS self-signed trong staging, cấp CA test vào trust store; **không disable TLS verification** để test “dễ qua”.
## 19. Browser E2E cho cookie, CORS và security headers

### 19.1. HTTP client chưa phải browser

`curl` và Java HttpClient xác minh byte/status/header tốt, nhưng không tự áp toàn bộ SameSite, cookie prefix, CORS, CSP, HSTS và third-party cookie policies như Chrome/Firefox/WebKit. Vì vậy cần một test suite browser trên staging HTTPS, dùng hai origins khác nhau khi kiểm tra cross-site.

### 19.2. Playwright-style test skeleton

~~~javascript
test("session cookie security", async ({ page, context }) => {
  await page.goto("https://shop.example.test/shop/login");
  await loginAsTestUser(page);  // Helper của test project.

  const cookies = await context.cookies();
  const session = cookies.find(c => c.name === "JSESSIONID");
  expect(session).toBeDefined();
  expect(session.secure).toBe(true);
  expect(session.httpOnly).toBe(true);
  expect(session.sameSite).toBe("Lax");

  const visible = await page.evaluate(
    () => document.cookie.includes("JSESSIONID="));
  expect(visible).toBe(false);
});
~~~

Giá trị `Lax` là contract lab minh họa; nếu ứng dụng chọn `Strict` hoặc cookie name khác, test phải theo policy thật. Test dùng browser context sạch và không log giá trị session ID.

### 19.3. Các scenario browser quan trọng

1. Login HTTPS cùng origin và dùng lại phiên.
2. Cross-origin, same-site fetch với `credentials: include`.
3. Cross-site top-level GET/POST và SameSite behavior.
4. Cross-site preflight được phép và bị từ chối.
5. Thay hostname/subdomain để kiểm tra Domain/Path.
6. JavaScript không thấy HttpOnly cookie.
7. HTTP downgrade không mang Secure cookie.
8. Sau logout, cookie cũ không đăng nhập được.
9. CSP/`X-Frame-Options` ngăn nguồn hoặc frame không được phép.
10. Không có redirect loop/HSTS downgrade.

CORS chỉ điều khiển khả năng JavaScript đọc response theo browser policy; **không thay thế CSRF protection** của các POST/PUT/PATCH/DELETE dùng cookie-based auth.

## 20. Test matrix tối thiểu

| ID | Scenario | Assertion |
|---|---|---|
| H01 | GET JSON | MIME/status/bytes UTF-8 đúng |
| H02 | Header name đổi chữ hoa/thường | Lookup vẫn đúng |
| H03 | Nhiều Set-Cookie | Giữ nguyên các field values riêng |
| H04 | Private account response | Cache-Control không cho shared cache lộ dữ liệu |
| H05 | ETag conditional | 304/validators đúng |
| H06 | HTTPS page | HSTS, nosniff, CSP theo policy |
| H07 | CORS allow origin | Preflight/methods/headers/credentials hợp lệ |
| H08 | CORS deny origin | Không cấp quyền đọc response trái policy |
| E01 | UTF-8 text tiếng Việt | Exact Unicode sau decode |
| E02 | Form UTF-8 | Giá trị `getParameter` đúng |
| E03 | Query UTF-8 | URIEncoding decode đúng |
| E04 | Plus và percent | Không nhầm `+`, `%2B`, `%20` |
| E05 | JSON UTF-8 | Không double decode |
| E06 | Malformed encoding | 4xx/error policy, không leak trace |
| E07 | Gzip eligible response | Content-Encoding/Vary/body đúng |
| E08 | Payload nhỏ | Không bắt buộc gzip |
| C01 | Login HTTPS | Secure/HttpOnly/SameSite |
| C02 | Cookie scope | Domain/Path đúng |
| C03 | HTTP | Secure cookie không gửi |
| C04 | document.cookie | HttpOnly bị ẩn |
| C05 | Cross-site request | SameSite/CSRF policy đúng |
| C06 | Logout | Server invalidates token/session |
| C07 | Stateless endpoint | Không tạo session vô ý |
| R01 | GET redirect | Đúng 3xx và Location |
| R02 | POST PRG | 303 rồi GET |
| R03 | POST 307/308 | Bảo toàn method/body |
| R04 | HTTP→HTTPS | Không sai scheme/host/port |
| R05 | Untrusted next | Chống open redirect |
| R06 | Redirect loop | Client có max hops và timeout |
| P01 | Direct vs proxy | HSTS/cookie/Location nhất quán theo contract |
| P02 | Forged forwarded headers | Không tin client ngoài proxy trust set |
| P03 | Browser vs curl | SameSite/CORS được browser thực thi |
| P04 | Two users via CDN | Không trộn cache private responses |

Tách positive và negative cases theo từng endpoint; không bắt một JSON API stateless phải phát cookie, cũng không khẳng định HTTP response luôn có `Content-Length`.

## 21. Chạy cùng test trên những topology khác nhau

### 21.1. Gọi trực tiếp Tomcat

~~~text
HTTP client -> Tomcat Connector :8080 -> Servlet
~~~

Phù hợp kiểm tra HTTP parser, URIEncoding, filter chain, response charset, status và cookies được phát. Đường này không chứng minh HTTPS public behavior khi production có TLS termination ở proxy.

### 21.2. Gọi qua reverse proxy/TLS

~~~text
Browser HTTPS :443 -> Trusted Ingress/Proxy -> Tomcat HTTP :8080
~~~

Kiểm tra `request.isSecure` theo scheme được xác minh, `Location` không lộ backend host/port, HSTS/Secure cookie đúng, không có redirect loop, CORS cache đúng và forwarded headers giả mạo từ untrusted client không điều khiển secure state.

### 21.3. CDN và nhiều replicas

Nếu CDN trả cached body mà request không tới Tomcat, log Tomcat có thể không thấy lỗi. Dùng hai test accounts có cookies khác nhau để phát hiện cross-user cache leak. Với nhiều Tomcat instances, test session affinity/external store, cookie path/domain và login/logout xuyên rolling deployment.

## 22. CI/CD: biến các tình huống thành hợp đồng tự động

### 22.1. Pipeline tham khảo

~~~mermaid
flowchart LR
    A[Unit tests: header/redirect logic] --> B[Tomcat HTTP integration]
    B --> C[Proxy/TLS integration]
    C --> D[Browser E2E: cookies/CORS]
    D --> E{Contract pass?}
    E -->|Yes| F[Allow release candidate]
    E -->|No| G[Block and investigate]
~~~

Một suite HTTP thực cần Tomcat instance đã được dựng bằng fixture/container hoặc staging test environment; không thể chỉ mock ServletRequest rồi kết luận encoding thực đã đúng.

### 22.2. Tính lặp lại và bảo vệ test data

- Pin WAR build, Tomcat/JDK versions và test client/browser versions.
- Test accounts, cookie jar và browser context cô lập theo run.
- Có connect/request timeouts và redirect hop limits.
- HTTPS sử dụng test CA hợp lệ; không disable TLS verification.
- Có cả direct Connector lẫn proxy path.
- Không log Cookie/Set-Cookie/Authorization values hoặc tokens trong query.
- Không retry non-idempotent POST mà không có idempotency/retry design.
- Dọn test account/session sau run theo retention policy.

### 22.3. Báo cáo mẫu

~~~text
run_id=http-contract-testing-004
war_build=shop-abc123
tomcat=11.x jdk=21
topology=staging-https-proxy
clients=curl,JavaHttpClient,Chromium
passed=31 failed=1 skipped=1
failed_case=R04
expected_scheme=https
observed_scheme=http
sensitive_header_values=REDACTED
~~~

Số liệu chỉ minh họa. Report cần ghi test case/expected result/time và correlation ID đã bảo vệ để nhóm có thể tái hiện lỗi mà không phát tán credentials.

## 23. Troubleshooting theo triệu chứng

| Dấu hiệu | Giả thuyết | Xác minh |
|---|---|---|
| Tiếng Việt thành `�` | Charset hoặc writer sai | Raw bytes, Content-Type |
| Form sai dấu nhưng query đúng | Body encoding khác URIEncoding | `setCharacterEncoding` trước `getParameter` |
| Query sai nhưng form đúng | Proxy/Connector decode | URIEncoding, request target |
| Dấu `+` thành space | Form decoding | `%2B` vs literal plus |
| JSON mojibake | Parser, database hoặc frontend decode | UTF-8 bytes end-to-end |
| Gzip không có | Threshold/MIME/Accept-Encoding | Connector compression |
| Gzip không giải được | Double compression hoặc bytes lỗi | `--raw` và `--compressed` |
| HSTS thiếu trên HTTPS | Proxy scheme không được tin đúng | RemoteIpValve, edge headers |
| Browser CORS fail, curl 200 | Origin, credentials, preflight | Browser DevTools |
| Cookie bị browser bỏ | SameSite/Domain/Path/Secure/prefix | Cookie rejection reason |
| Login không giữ phiên | Cookie scope hoặc sticky session | Browser storage + backend |
| Logout vẫn vào được | Session chưa invalidated | Dùng lại token cũ |
| Hai JSESSIONID | Path/Domain trùng tên | Cookie jar và Set-Cookie lines |
| Redirect thành HTTP | Proxy scheme/port sai | Từng Location |
| POST gửi lại | 307/308 hoặc retry | Method/body/idempotency |
| Loop redirect | Rewrite proxy/Tomcat xung đột | Hop trace |
| External Location | Open redirect hoặc Host spoof | Redirect target validation |
| JUnit mock pass nhưng production sai | Proxy/CDN sửa response | HTTP direct và edge |
| 304 trả dữ liệu của user khác | Cache key/Vary không hợp lệ | Hai user sessions |
| Java client pass, browser fail | SameSite/CORS/CSP | Browser E2E suite |

### 23.1. Runbook chẩn đoán

1. Ghi URL/method/status cùng headers đã redact.
2. Phân biệt đường direct, proxy/CDN và browser.
3. Với encoding, so raw body bytes và actual charset.
4. Với cookie, kiểm tra Set-Cookie, store, send-back và server invalidation.
5. Với redirect, tắt auto-follow; ghi từng status/Location/method.
6. Với CORS, xem OPTIONS preflight, Origin và credentials mode.
7. Xác minh version Tomcat/JDK/WAR/proxy và config mới thay.
8. Sửa đúng tầng gây lỗi, viết regression case.
9. Chạy lại cả positive/negative/browser tests.
10. Không xem final 200 là bằng chứng đủ cho một redirect chain.

## 24. Bài thực hành

### 24.1. Lab A: headers và UTF-8

Triển khai Servlet probe ở Tomcat staging, gửi GET text tiếng Việt, query có dấu, form POST, JSON và ký tự `+`/`%`/emoji. So response bytes/headers qua curl và Java HttpClient, sau đó dùng gzip eligible response và so kết quả giải nén.

**Đạt:** phát hiện được cả lỗi body charset và query/body decode bị nhầm.

### 24.2. Lab B: cookies/session

Login HTTPS bằng test account; xem Set-Cookie attributes, browser acceptance và request Cookie; kiểm tra cross-site behavior và HttpOnly, logout rồi dùng lại cookie cũ để xác minh server-side invalidation.

**Đạt:** phân biệt response cookie attributes với browser replay, không lộ token.

### 24.3. Lab C: redirects/proxy

Tạo endpoints trả 302, 303, 307 trong lab; test từng hop, POST method behavior, PRG, HTTP→HTTPS no loop, open redirect bị chặn và forwarded scheme chỉ tin proxy đã cấu hình.

**Đạt:** phân biệt 303 với 307/308 và kiểm tra đúng Location origin.

### 24.4. Lab D: CI browser

Chạy JUnit HttpClient với `Redirect.NEVER` và browser suite cho SameSite/CORS/HSTS. Dùng test CA, timeouts, account/context isolation, redaction; tạo một regression giả lập để CI block release.

**Đạt:** report có run ID, artifacts tái hiện được và không chứa session secrets.

## 25. Checklist production

1. Header lookup case-insensitive; multi-value Set-Cookie không gộp sai.
2. MIME, charset và raw bytes được test theo route.
3. Query/form/JSON/path có tests độc lập về encoding.
4. Invalid bytes/percent escapes được từ chối có kiểm soát.
5. Compression/Vary/decompression được xác minh trên eligible response.
6. Private Cache-Control/ETag không lộ dữ liệu sang user khác.
7. HSTS/nosniff/CSP/frame policy đúng HTTPS topology.
8. CORS origin/method/credentials/preflight được browser kiểm tra.
9. Session cookies có Secure/HttpOnly/SameSite/Path/Domain đúng.
10. Cookie scope và invalidation được test sau logout.
11. CSRF được bảo vệ độc lập với CORS/SameSite.
12. 301/302/303/307/308 theo đúng method semantics.
13. Location không chứa backend URL hoặc HTTPS downgrade.
14. Redirect target chống open redirect và forged forwarded headers.
15. Có max redirects, timeouts và từng-hop assertions.
16. Đã test cả Tomcat direct và public proxy path.
17. Java HttpClient/JUnit xác minh qua socket thật.
18. Browser E2E xác minh SameSite/CORS/CSP.
19. CI có positive/negative tests, account/session cleanup.
20. Logs/test reports redact credentials, cookie/session IDs.
21. Build/Tomcat/JDK/browser versions được ghi rõ.
22. Có tiêu chí chặn rollout và rollback khi HTTP contract regression.

## 26. Tổng kết

Kiểm thử HTTP trên Apache Tomcat là kiểm tra **status, headers, body bytes và hành vi client** dọc từ Connector tới Servlet, proxy và browser. Với tiếng Việt, phân biệt body charset, query URIEncoding, form decoding và gzip content-encoding; không dựa riêng vào `Content-Type` để xác nhận dữ liệu đã đúng.

Với session, kiểm tra `Set-Cookie` lẫn việc browser lưu/gửi cookie, `Secure`/`HttpOnly`/`SameSite`, scope và hiệu lực logout. Với redirect, xem từng hop và method: **303 dùng cho PRG, 307/308 giữ method/body**, và mọi `Location` phải được kiểm tra origin/trust/HTTPS scheme.

Bộ kiểm thử bền vững kết hợp **curl, Java HttpClient/JUnit, browser E2E và proxy/TLS staging**, có negative cases, timeouts và report redaction. Nó bắt được lỗi khó như mojibake, mất phiên, CORS, redirect loop và cache leak trước khi triển khai production.

## Tài liệu tham khảo

- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): URIEncoding, compression và header parsing.
- [Apache Tomcat 11 — Cookie Processor](https://tomcat.apache.org/tomcat-11.0-doc/config/cookie-processor.html): Rfc6265CookieProcessor và SameSite.
- [Apache Tomcat 11 — Container Provided Filters](https://tomcat.apache.org/tomcat-11.0-doc/config/filter.html): security/CORS filters.
- [Apache Tomcat 11 — Valve Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): RemoteIpValve và AccessLogValve.
- [Jakarta Servlet Specification 6.1](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): HTTP headers, encoding và redirects.
- [Jakarta ServletResponse API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletResponse.html): character encoding và response writer.
- [Jakarta HttpServletResponse API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletResponse.html): sendRedirect.
- [Jakarta Cookie API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/Cookie.html): cookie attributes.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status, methods, redirects.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching và validators.
- [RFC 6265 — Cookies](https://www.rfc-editor.org/rfc/rfc6265): Set-Cookie/Cookie rules.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): browser CORS và redirect semantics.
- [MDN — HTTP Redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): redirect method differences.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): browser cookie policies.
- [curl — HTTP Cookies](https://everything.curl.dev/http/cookies/): cookie jar and testing.
- [Java 21 HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client/redirect policy.
