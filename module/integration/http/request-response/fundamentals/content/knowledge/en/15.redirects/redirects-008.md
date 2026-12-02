# Chuyển sang host khác, đổi giao thức và xử lý thông tin xác thực

Giả sử một client đã đăng nhập và gửi:

~~~http
GET /account HTTP/1.1
Host: shop.example.com
Authorization: Bearer <shop-access-token>
Cookie: session=<shop-session>
~~~

Server phản hồi:

~~~http
HTTP/1.1 302 Found
Location: https://accounts.example.net/profile
Cache-Control: no-store
Content-Length: 0
~~~

Khi theo redirect, client có thể gửi yêu cầu mới đến **accounts.example.net**. Nhưng **có được mang theo Authorization và Cookie của shop.example.com không?** Nếu đường dẫn đích là HTTP thay vì HTTPS thì sao? Nếu đây là **307 Temporary Redirect** cho một POST có body chứa dữ liệu cá nhân, điều gì phải thay đổi?

Đây là những câu hỏi quan trọng nhất trong chủ đề **“Chuyển sang host khác, đổi giao thức và xử lý thông tin xác thực”**. Một redirect không đơn thuần là đổi path. Nó có thể thay đổi **scheme, hostname, port, origin, kết nối TLS, phạm vi cookie, quyền sử dụng credentials và khả năng gửi lại body**.

Bài học nằm trong chương **Chuyển hướng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**, kết nối toàn bộ hành trình HTTP request-response từ URL, method, status code, header, body đến phiên bản HTTP và kết nối; đồng thời thực hành phân tích redirect, cache, content negotiation và lỗi truyền tải để client-server giao tiếp đúng ngữ nghĩa.

**Sau bài học, bạn có thể:**

- Xác định chính xác **host**, **authority**, **origin** và phân biệt *same-origin*, *same-site*, *cross-origin*.
- Giải URI đích từ **Location**, phát hiện redirect đổi host, scheme hoặc port.
- Phân tích tác động của **HTTP → HTTPS** và **HTTPS → HTTP**, TLS, HSTS và các rủi ro downgrade.
- Xử lý **Authorization**, API keys, cookies, Basic/Bearer authentication và proxy authentication theo phạm vi tin cậy.
- Giải thích chính sách **Fetch redirect, credentials mode, CORS, SameSite** và cách chúng tương tác.
- Chọn đúng **301, 302, 303, 307, 308** khi redirect có thể giữ hoặc đổi HTTP method và request body.
- Phòng tránh **open redirect, SSRF, host-header injection và rò rỉ dữ liệu qua URL/Referer**.
- Gỡ lỗi bằng **curl, Java HttpClient, Spring MVC và reverse proxy**, theo dõi từng hop và lập checklist triển khai.

## 1. Redirect sang host khác là một HTTP request mới

~~~text
Client                                       Host A
  |                                             |
  | GET https://shop.example.com/account        |
  |-------------------------------------------->|
  |                                             |
  | 302 Location:                               |
  |     https://accounts.example.net/profile    |
  |<--------------------------------------------|
  |
  | Client:
  |   - Parse + resolve Location
  |   - Xem status/method/body policy
  |   - Kiểm tra scheme, host, port, credentials
  |   - Kiểm tra DNS/TLS và giới hạn redirects
  |
  | GET https://accounts.example.net/profile
  |--------------------------------------------> Host B
  |                                                |
  | 200 OK (hoặc 401/403/3xx/4xx/5xx)              |
  |<-----------------------------------------------|
~~~

Trong một redirect có follow:

1. **Response 302** hoàn tất request ở host A.
2. **Location** chỉ URI reference để client xác định target mới.
3. Client **quyết định có theo hay không** dựa trên status, cấu hình và chính sách an toàn.
4. Nếu theo, client tạo **request mới** với method, target, headers, credentials và body phù hợp.
5. Response từ host B được xử lý theo contract; **không bảo đảm thành công chỉ vì redirect đầu hợp lệ**.

### 1.1. Redirect khác với proxy forwarding

**HTTP redirect**: server trả 3xx + Location, **client** là phía tạo request tiếp theo.

**Reverse proxy forwarding**: proxy nhận request và chuyển nội bộ tới upstream mà **client thường không thấy response 3xx** cho thao tác chuyển tiếp đó.

~~~text
HTTP redirect:
  Browser -> public.example -> 302 -> Browser -> other.example

Reverse proxy:
  Browser -> public.example/gateway -> [internal forward] -> service
  Browser <- 200/4xx/5xx từ gateway
~~~

Sự khác biệt này quyết định nơi credential policy, DNS/TLS và body replay cần được thực thi.

### 1.2. Không phải client nào cũng tự follow

Một API client có thể đặt **redirect disabled**, vì vậy ứng dụng nhận nguyên response 301/302/307/308 cùng Location. Browser navigation và JavaScript fetch cũng có những chính sách khác nhau.

**Redirect không phải một mệnh lệnh vô điều kiện** để gửi dữ liệu tới bất kỳ URI nào trong Location.

## 2. Host, authority, origin và site: bốn khái niệm không đồng nhất

URI:

~~~text
https://user@example.com:8443/orders/42?view=full#receipt
|___|   |__| |_________| |__| |________| |_______| |_____|
scheme  user   host      port    path      query    fragment
        info
~~~

Trong URI HTTP(S):

- **Scheme** thường là **http** hoặc **https**.
- **Host** là tên miền hoặc literal IP address trong URI.
- **Port** là cổng đích; có thể được lược bỏ khi dùng mặc định của scheme.
- **Authority** có thể bao gồm userinfo, host và port; **userinfo không phải host**.
- **Origin** được xác định theo bộ **(scheme, host, effective port)** đối với các URL HTTP(S).
- **Site** theo web platform dựa vào cách phân nhóm schemeful site và registrable domain; **không đồng nghĩa origin**.

### 2.1. Host khác thì thường origin khác

| URL A | URL B | Cùng origin? | Giải thích |
|---|---|---|---|
| https://api.example.com/a | https://api.example.com/b | Có | Cùng scheme, host, port hiệu lực |
| https://api.example.com/a | https://api.example.com:443/b | Có | Cổng mặc định HTTPS là 443 |
| https://api.example.com/a | https://api.example.com:8443/b | Không | Port khác |
| https://api.example.com/a | http://api.example.com/b | Không | Scheme khác |
| https://api.example.com/a | https://auth.example.com/b | Không | Host khác |
| https://api.example.com/a | https://api.example.net/b | Không | Host khác |

**Cùng IP hoặc cùng load balancer không có nghĩa cùng origin.** DNS có thể trỏ nhiều tên miền tới cùng máy, nhưng cookie scope và nhiều quy tắc browser vẫn dựa trên URL.

### 2.2. Cross-origin không luôn là cross-site

Hai hostname như:

~~~text
https://shop.example.com
https://auth.example.com
~~~

là **hai origins khác nhau**, nhưng trong các trường hợp thông thường có thể thuộc **cùng schemeful site** vì cùng registrable domain và scheme.

Ngược lại:

~~~text
https://shop.example.com
https://shop.example.net
~~~

thường là **cross-site**. Sự khác nhau này rất quan trọng: **CORS** xem xét origin, trong khi cookie **SameSite** sử dụng khái niệm site.

### 2.3. Same-origin không đồng nghĩa cùng path quyền truy cập

~~~text
https://example.com/admin
https://example.com/public
~~~

Cùng origin nhưng endpoint vẫn cần kiểm tra authorization. **Origin là ranh giới bảo mật hữu ích, không phải giấy phép truy cập mọi resource của origin đó**.

### 2.4. Userinfo có thể đánh lừa phép so chuỗi

~~~text
https://trusted.example@attacker.example/path
~~~

Host thực là **attacker.example**; **trusted.example** là userinfo ở trước dấu **@**. Một đoạn code dùng **startsWith("https://trusted.example")** để kiểm tra redirect target có thể bị lừa.

**Luôn parse URI trước khi quyết định host**, không so chuỗi prefix để xác thực origin.

## 3. Field Location và giải URI đích khi đổi host

Theo HTTP Semantics, **Location** là một **URI reference**. Nó có thể tuyệt đối hoặc tương đối; client cần resolve theo **target URI của request đã nhận response redirect**.

Giả sử request gốc:

~~~text
https://shop.example.com/v1/orders/42?view=full
~~~

| Location | URI đích sau resolution | Scheme/host đổi? |
|---|---|---|
| **/v2/orders/42** | https://shop.example.com/v2/orders/42 | Không |
| **../43** | https://shop.example.com/v1/43 | Không |
| **?view=summary** | https://shop.example.com/v1/orders/42?view=summary | Không |
| **//orders.example.net/v2/42** | https://orders.example.net/v2/42 | Host đổi |
| **http://shop.example.com/v2/42** | http://shop.example.com/v2/42 | Scheme đổi |
| **https://shop.example.com:8443/v2/42** | https://shop.example.com:8443/v2/42 | Port đổi |
| **https://auth.example.net/login** | https://auth.example.net/login | Host đổi |

### 3.1. Hai dấu slash đầu không phải path nội bộ

~~~http
Location: //untrusted.example.net/receive
~~~

Với base HTTPS, URI được resolve thành:

~~~text
https://untrusted.example.net/receive
~~~

**//** mở đầu một **network-path reference** có authority khác, không phải đơn thuần path **/untrusted.example.net/receive**.

### 3.2. Dấu slash cuối thay đổi path resolution

~~~text
Base:     https://shop.example.com/orders
Location: next
Resolved: https://shop.example.com/next

Base:     https://shop.example.com/orders/
Location: next
Resolved: https://shop.example.com/orders/next
~~~

Không nối chuỗi base + Location một cách thủ công. Một path khác có thể dẫn đến endpoint có authorization khác hoặc xử lý method khác.

### 3.3. Query mới không tự merge với query cũ

~~~text
Base:     https://example.com/search?q=java&page=1
Location: ?page=2
Resolved: https://example.com/search?page=2
~~~

Tham số **q=java** không tự được giữ lại. Nếu query chứa token hoặc thông tin cá nhân, **không tự copy** nó sang host mới chỉ vì cần điều hướng.

### 3.4. Mỗi redirect hop có base riêng

~~~text
GET https://shop.example.com/old
  -> 301 Location: https://auth.example.net/v1/
GET https://auth.example.net/v1/
  -> 302 Location: login
GET https://auth.example.net/v1/login
~~~

Location **login** ở hop thứ hai phải được resolve theo **https://auth.example.net/v1/**, không theo shop.example.com ban đầu.

### 3.5. Fragment không đi vào HTTP request target

~~~text
URL điều hướng: https://example.com/docs#install
HTTP target:     /docs
~~~

Fragment được xử lý ở phía client. Trong response redirect 3xx, nếu Location **không chứa fragment**, user agent phải xử lý như thể fragment của URI reference dùng để tạo request target được kế thừa (nếu có).

~~~text
https://a.example/old#secret
  -> 302 Location: https://b.example/new
https://b.example/new#secret
~~~

**Cảnh báo bảo mật:** Fragment không được gửi tự động trong HTTP request, nhưng JavaScript ở **b.example** có thể đọc fragment sau navigation. Đừng coi fragment là nơi lưu dữ liệu bí mật an toàn khi có khả năng redirect sang origin khác.

Nếu Location là **https://b.example/new#** (fragment rỗng tường minh), fragment cũ không được kế thừa.

## 4. Đổi giao thức HTTP ↔ HTTPS: thay đổi bảo mật kết nối

Một redirect có thể đổi **http** sang **https** hoặc ngược lại. Đây không chỉ là thay chuỗi scheme: request mới có thể cần **kết nối khác, TLS handshake, chứng chỉ hợp lệ và chính sách credentials mới**.

### 4.1. HTTP → HTTPS: nâng cấp sang kết nối có TLS

~~~http
GET /login HTTP/1.1
Host: shop.example.com
~~~

Response:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://shop.example.com/login
~~~

Sau đó, nếu client theo, nó dùng HTTPS để thiết lập kết nối an toàn đến hostname được chỉ định và gửi request mới.

~~~text
Client --- HTTP request ---> Server/Proxy
Client <--- 308 HTTPS ------ Server/Proxy
Client === TLS handshake == HTTPS endpoint
Client === HTTPS request ==> HTTPS endpoint
~~~

**Ý nghĩa:** HTTP→HTTPS là một cách thông báo địa chỉ an toàn hơn. Tuy nhiên, **request HTTP ban đầu đã đi qua kênh không được TLS bảo vệ**. Redirect không mã hóa ngược dữ liệu đã gửi ở hop đầu.

### 4.2. Vì sao 301/308 HTTPS redirect cần xem method?

Một trang GET thông thường có thể dùng **301** hoặc **308** để công bố HTTPS URL lâu dài. Nhưng với POST:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"item":"BOOK-42"}
~~~

nếu server trả 301, user agent **có thể đổi POST thành GET** khi theo. Với **308**, client **không được đổi method nếu theo**, nhưng việc gửi lại body còn cần hỗ trợ replay.

**Không thiết kế API thanh toán bằng cách cho client gửi POST nhạy cảm qua HTTP rồi mới redirect sang HTTPS.** Cần cung cấp HTTPS URL ban đầu, dùng HSTS trong browser khi phù hợp và ngăn request không an toàn theo chính sách.

### 4.3. HTTPS → HTTP: downgrade

~~~http
HTTP/1.1 302 Found
Location: http://shop.example.com/orders/42
~~~

Nếu client theo, request tiếp theo có thể chuyển từ TLS sang HTTP không được TLS bảo vệ. Kể cả URI có hostname giống nhau, **origin đã thay đổi vì scheme khác**.

Rủi ro gồm:

- Nội dung request/response và headers có thể lộ qua đường truyền không mã hóa.
- Credentials có thể bị rò rỉ nếu client gửi trên HTTP.
- Nội dung nhận được có thể bị sửa trên đường truyền.
- Browser có thể chặn hoặc nâng cấp vì **HSTS, mixed-content policy hoặc quy tắc điều hướng**; hành vi không đồng nhất cho mọi loại request.
- Một số HTTP clients từ chối tự theo downgrade theo cấu hình.

**Không xem HTTPS→HTTP là một redirect vô hại vì status chỉ là 302 hoặc vì endpoint đích cùng hostname.**

### 4.4. TLS certificate kiểm tra ở host đích

~~~text
https://api.example.com/start
    -> 307 Location: https://uploads.example.net/receive
~~~

Kết nối HTTPS mới cần chứng chỉ hợp lệ đối với **uploads.example.net**, không phải chỉ **api.example.com**. Một lỗi chứng chỉ hoặc hostname mismatch ở hop mới có thể khiến redirect thất bại trước khi server nhận được HTTP request mới.

Không bỏ qua certificate verification chỉ để “theo redirect cho chạy”. Điều đó làm mất bảo vệ chống giả mạo máy chủ.

### 4.5. HSTS liên quan thế nào?

**HTTP Strict Transport Security (HSTS)** là cơ chế giúp browser biết nên dùng HTTPS cho hostname thuộc chính sách khi đủ điều kiện.

~~~http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Header HSTS có hiệu lực theo quy tắc khi được nhận qua **kết nối HTTPS hợp lệ**. Browser đã có HSTS state cho hostname có thể nâng cấp URL HTTP trước khi gửi request. Một hostname nằm trong danh sách preload cũng có thể được áp chính sách ngay lần đầu.

HSTS không đồng nghĩa 301 hoặc 308:

| Cơ chế | Chức năng |
|---|---|
| **301/308 HTTP→HTTPS** | Server thông báo URL mới trong một response HTTP |
| **HSTS** | Browser áp chính sách ưu tiên/bắt buộc HTTPS cho host phù hợp |
| **TLS** | Bảo vệ kết nối HTTPS và xác thực endpoint theo chứng chỉ |

HSTS không thay thế việc kiểm tra **Location trỏ đúng host**, policy cookies hoặc bảo mật của backend HTTP client. Một **server-to-server HTTP client** không nhất thiết có HSTS state như browser.

### 4.6. Không nhầm TLS termination với public scheme

~~~text
Browser --> HTTPS --> Load Balancer --> HTTP --> Backend
~~~

Backend nhìn thấy kết nối upstream HTTP **không tự có nghĩa người dùng đã truy cập URL public HTTP**. Nếu backend trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://shop.example.com/account
~~~

cho mọi HTTP request nội bộ, nó có thể gây redirect loop: browser đang dùng HTTPS rồi lại được bảo quay về **cùng public HTTPS URL**.

Cần cấu hình public scheme hoặc proxy metadata đáng tin, chẳng hạn **Forwarded: proto=https**, không tin bất kỳ giá trị **X-Forwarded-Proto** do client ngoài gửi tùy ý.

### 4.7. Một redirect không bảo đảm kênh cuối an toàn

Client có thể nhận:

~~~text
http://example.com/start
  -> 301 https://example.com/step
  -> 302 http://other.example.net/final
~~~

Hop thứ hai lại hạ cấp scheme. Phải kiểm tra **từng hop**, không chỉ nhìn Location đầu tiên trỏ HTTPS.

## 5. Authorization header: không phải hành lý được chuyển theo mọi redirect

Request gốc:

~~~http
GET /private HTTP/1.1
Host: api.example.com
Authorization: Bearer <api-access-token>
~~~

Nhận redirect:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example.net/private
~~~

**Không được tự động sao chép Authorization token của api.example.com sang other.example.net nếu không có chính sách cấp quyền rõ ràng.** Bearer token đặc biệt nhạy cảm vì bên nhận có thể dùng token theo phạm vi/quyền của nó.

### 5.1. HTTP authentication và protection space

Trong HTTP authentication, server có thể yêu cầu xác thực qua **401 Unauthorized** và **WWW-Authenticate**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="private"
~~~

Client gửi credentials phù hợp trong:

~~~http
Authorization: Basic <encoded-credentials>
~~~

**Basic** dùng Base64 để biểu diễn thông tin đăng nhập, **không phải mã hóa bảo mật**. Phải dùng HTTPS và chính sách xác thực phù hợp. HTTP authentication có khái niệm **protection space**; một realm trùng tên ở host khác **không tự có nghĩa có quyền tái sử dụng credentials**.

### 5.2. Bearer token có audience/scope riêng

OAuth hoặc các hệ thống token có thể ràng buộc token với audience, issuer, scopes, tenant hoặc API cụ thể. Token hợp lệ cho **api.example.com** không nhất thiết hợp lệ hoặc được phép gửi tới **uploads.example.net**.

Ngay cả khi hai host do cùng tổ chức quản lý, cần **hợp đồng tin cậy tường minh**. Không suy rằng chung hậu tố tên miền là được phép chuyển credentials.

### 5.3. Phân biệt Authorization và Proxy-Authorization

| Header | Đích sử dụng chủ yếu |
|---|---|
| **Authorization** | Thông tin xác thực với origin/resource server theo scheme xác thực |
| **Proxy-Authorization** | Thông tin xác thực với proxy yêu cầu authentication |
| **WWW-Authenticate** | Challenge của origin trong response 401 |
| **Proxy-Authenticate** | Challenge của proxy trong response 407 |

Redirect đổi host không cho phép chuyển một **Proxy-Authorization** sang origin như request credential. Các hop proxies và credentials có chính sách riêng.

### 5.4. Same-origin cũng không được copy headers tùy tiện

Giả sử:

~~~text
GET https://api.example.com/v1/private
  -> 308 Location: /v2/private
~~~

Request mới cùng origin, nhưng endpoint **/v2/private** có thể cần token/scope khác. Client nên dùng auth management theo contract; không suy từ “same-origin” rằng mọi header bí mật luôn đúng ở mọi path.

### 5.5. Header tự động và header tự gán có thể khác nhau

Một HTTP client có thể:

- Quản lý authentication qua **Authenticator**, cookie jar hoặc credential provider.
- Có caller tự đặt **Authorization** hoặc **X-API-Key** trong request headers.
- Tự follow theo mặc định hoặc được cấu hình manual.

Mỗi thư viện/phiên bản có quy tắc riêng về việc giữ hoặc xóa những field này khi redirect. **Không khẳng định chung rằng tất cả client luôn bỏ tất cả custom credentials khi đổi host.** Phải kiểm tra thực tế và, nếu cần, tắt auto-follow để đánh giá từng Location.

### 5.6. API key trong header tùy biến

~~~http
X-API-Key: <secret>
~~~

Header này không nhất thiết được một HTTP client nhận biết là credential có phạm vi giống Authorization. Nếu ứng dụng tự copy toàn bộ headers sang URI mới, API key có thể bị gửi tới host ngoài.

**Credential policy phải áp dụng cả các header nhạy cảm do ứng dụng tự định nghĩa**, không chỉ tên chuẩn Authorization.

### 5.7. Lỗi 401 ở host mới không nhất thiết do redirect sai

~~~text
GET https://api.example.com/private
  -> 302 https://auth.example.net/private
GET https://auth.example.net/private
  -> 401 Unauthorized
~~~

Đây có thể là kết quả hợp lý nếu host đích yêu cầu cơ chế xác thực khác và client không có credentials hợp lệ. Đừng “sửa” bằng cách ép gửi lại token cũ mà chưa có contract bảo mật.

## 6. Cookie khi redirect: Domain, Path, Secure, SameSite

Browser không đơn giản lấy nguyên field **Cookie** của request đầu và gắn vào request mới sau redirect. Nó chọn cookies của **URL đích** theo những quy tắc của cookie jar và chính sách trình duyệt.

### 6.1. Host-only cookie

Response tại **https://shop.example.com**:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Vì không có thuộc tính **Domain**, đây thường là **host-only cookie**, gắn với host đã phát nó (**shop.example.com**).

Nếu:

~~~text
https://shop.example.com/account
  -> 302 Location: https://accounts.example.net/profile
~~~

thì browser **không tự gửi session cookie host-only của shop.example.com** tới accounts.example.net.

### 6.2. Domain cookie có phạm vi rộng hơn, nhưng vẫn có giới hạn

~~~http
Set-Cookie: shared=opaque; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Một cookie với Domain hợp lệ ở **example.com** có thể được gửi tới các subdomains phù hợp như **shop.example.com** hoặc **auth.example.com**, chịu những điều kiện cookie policy khác.

Nó **không** mở rộng sang **example.net** chỉ vì tên công ty hoặc ứng dụng liên quan. Server cũng không thể tùy ý đặt cookie cho public suffix/host mà nó không được phép.

**Chia sẻ cookie giữa subdomains làm tăng phạm vi rủi ro.** Không nên dùng Domain quá rộng chỉ để né lỗi xác thực sau redirect; cần thiết kế session/SSO rõ ràng.

### 6.3. Path giới hạn nơi cookie được gửi

~~~http
Set-Cookie: flow=abc; Path=/checkout; Secure; HttpOnly
~~~

Cookie này không nhất thiết được gửi tới **/orders/123/receipt**, vì URL path mới không khớp phạm vi path. Nếu sau POST server redirect tới trang kết quả và trạng thái flow bị mất, hãy kiểm tra Path.

**Path không phải một cơ chế phân quyền bảo mật mạnh** giữa các handlers cùng origin. Dữ liệu nhạy cảm vẫn cần bảo vệ ở server.

### 6.4. Secure liên quan scheme

~~~http
Set-Cookie: session=opaque; Secure; HttpOnly; Path=/
~~~

Cookie **Secure** được giới hạn gửi qua kênh được coi là an toàn theo cookie policy; một redirect từ HTTPS sang HTTP có thể khiến session cookie không còn được gửi.

Không khắc phục bằng cách bỏ **Secure** trên cookie xác thực nếu hệ thống cần HTTPS. Hãy sửa URL/redirect và luồng xác thực.

### 6.5. SameSite dùng khái niệm site, không phải origin

Các giá trị thường gặp:

| Cookie attribute | Ý nghĩa khái quát |
|---|---|
| **SameSite=Strict** | Chỉ gửi trong những trường hợp same-site phù hợp |
| **SameSite=Lax** | Hạn chế nhiều tình huống cross-site, có ngoại lệ cho navigation phù hợp |
| **SameSite=None** | Cho phép các tình huống cross-site theo chính sách browser; thường yêu cầu Secure |

**SameSite không đơn giản là điều kiện “khác subdomain thì mất cookie”.** Ví dụ **https://shop.example.com** và **https://auth.example.com** có thể là cross-origin nhưng same-site. Ngược lại, khác scheme có thể làm thay đổi schemeful site.

Các browser cũng có chính sách third-party cookie, partitioning và chống tracking khác nhau. Không thể bảo đảm cookie được gửi chỉ bằng việc đọc một thuộc tính SameSite.

### 6.6. GET sau POST và SameSite

Một POST trong bối cảnh cross-site có thể không được gửi một số cookies. Sau response 303, GET navigation có thể chịu **những quy tắc cookie khác** theo method và loại navigation.

Do đó, có trường hợp:

~~~text
POST cross-site -> cookie A không được gửi
303 Location: /result
GET navigation -> cookie A có thể được gửi nếu điều kiện Lax hợp lệ
~~~

Đừng suy rằng credentials của mọi hop trong redirect chain là giống nhau. Cần kiểm tra **Cookie header thực tế ở từng request**, type navigation, method và browser policy.

### 6.7. Set-Cookie trên response redirect

Một response 302/303 có thể gửi:

~~~http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: session=new-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Browser có thể xử lý Set-Cookie trước khi tạo request tiếp theo, nếu cookie hợp lệ và không bị chính sách chặn. Vì thế **cùng URL xuất hiện sau redirect** không nhất thiết là loop nếu session mới làm response thay đổi.

### 6.8. Không gửi nguyên Cookie header khi tự follow

Một backend client tự code:

~~~text
GET hostA/private
  -> 302 hostB/private
  -> copy Cookie: hostA-session sang hostB
~~~

là nguy hiểm. Dùng cookie jar có phạm vi chính xác hoặc không chuyển cookie khi không được phép. Không tự xây một header Cookie bằng phép nối chuỗi rồi tái sử dụng cho mọi URI.

## 7. Browser Fetch, credentials mode và CORS khi đổi origin

Trong browser JavaScript, **fetch()** xử lý redirects dưới các quy tắc của Fetch Standard, chứ không chỉ theo bảng status HTTP.

### 7.1. Fetch có redirect mode

~~~javascript
const response = await fetch("/api/orders", {
  method: "GET",
  redirect: "follow",
  credentials: "same-origin"
});
~~~

Các chế độ redirect:

| Mode | Mục đích |
|---|---|
| **follow** | Fetch tự xử lý redirect nếu các điều kiện cho phép |
| **error** | Redirect làm fetch thất bại theo policy thay vì follow |
| **manual** | Không tự follow theo đường thông thường; browser có thể trả response kiểu opaqueredirect |

**redirect: "follow" không có nghĩa được phép truy cập mọi host**. CORS, credentials, body replay, scheme và chính sách browser vẫn áp dụng.

### 7.2. Credentials mode không cho phép clone credential của origin cũ

~~~javascript
await fetch("https://api.example.com/private", {
  credentials: "include",
  redirect: "follow"
});
~~~

**credentials: "include"** không có nghĩa “copy Cookie/Authorization từ api.example.com sang bất kỳ URI nào Location chỉ tới”.

- Browser vẫn chọn cookies của URL đích theo Domain, Path, Secure, SameSite và policy.
- Các credentials do Fetch quản lý vẫn có ranh giới origin và browser policy.
- Authorization do script tự đặt có thể bị xóa khi redirect cross-origin theo quy tắc Fetch.
- CORS của response đích phải cho phép frontend đọc dữ liệu khi request là cross-origin.

Không sử dụng credentials mode như một cách bỏ qua origin hoặc cookie scope.

### 7.3. Authorization có thể bị loại khi Fetch đổi origin

~~~javascript
await fetch("https://api.example.com/private", {
  headers: {
    Authorization: "Bearer <api-access-token>"
  },
  redirect: "follow"
});
~~~

Nếu server redirect sang **https://untrusted.example.net/private**, thuật toán Fetch có các bước loại bỏ những headers nhạy cảm thích hợp khi origin thay đổi, trong đó có **Authorization** theo quy tắc liên quan.

**Không biến phát biểu này thành bảo đảm cho mọi môi trường JavaScript**: Node HTTP clients, mobile SDK, proxy tự viết hoặc thư viện không dùng browser Fetch có behavior khác nhau. Hãy kiểm tra cụ thể.

### 7.4. CORS và redirect là hai lớp chính sách

~~~text
Frontend origin:
  https://app.example.com

fetch:
  https://api.example.net/data
      -> 302 Location: https://cdn.example.org/data
      -> response cuối
~~~

Một 302 hợp lệ không bảo đảm frontend được phép đọc response cuối. Browser có thể áp dụng **CORS checks, preflight và Fetch redirect restrictions**.

Ví dụ response cuối cần khai báo các CORS headers phù hợp nếu API cho phép origin của frontend truy cập:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Không dùng **Access-Control-Allow-Origin: *** cùng credentials theo cách không được Fetch/CORS cho phép. CORS cũng không thay thế authorization của backend.

### 7.5. Preflight khác với request sau redirect

Một POST JSON cross-origin có thể kích hoạt:

~~~text
OPTIONS https://api.example.net/upload    (preflight nếu cần)
POST    https://api.example.net/upload    (request ứng dụng)
307     Location: https://uploads.example.org/upload
POST    https://uploads.example.org/upload (nếu browser cho phép theo)
~~~

Đừng nhầm **OPTIONS** thành method đã bị đổi bởi redirect. Với **307/308**, request ứng dụng vẫn cần giữ method nếu follow, nhưng browser có thể chặn bởi CORS hoặc request body streaming.

### 7.6. Fetch không tự thay đổi địa chỉ trang

Nếu JavaScript dùng **fetch()** và nó theo 302 sang host khác, **thanh địa chỉ browser không tự thay đổi**. Fetch trả dữ liệu hoặc lỗi cho code, không tương đương browser navigation bằng link hay form.

~~~javascript
const response = await fetch("/api/start", {
  redirect: "follow"
});
console.log(response.url);
console.log(response.redirected);
~~~

**response.redirected** là dấu hiệu nhìn thấy sau khi redirect đã được xử lý; không nên dùng nó làm biện pháp ngăn lộ dữ liệu *trước* khi request tới một host ngoài được gửi.

### 7.7. Manual redirect không bảo đảm đọc được Location

~~~javascript
const response = await fetch("/api/start", {
  redirect: "manual"
});
~~~

Trong browser, manual redirect thường dẫn đến response kiểu **opaqueredirect**, nên JavaScript **không được mặc định đọc được Location**, status chính xác hoặc URL đích. Điều này khác với backend Java HttpClient bật **Redirect.NEVER**, nơi code có thể đọc response 3xx và Location.

### 7.8. Browser navigation không giống script fetch

Một link:

~~~html
<a href="https://shop.example.com/account">Tài khoản</a>
~~~

có thể dẫn tới điều hướng trang theo chuỗi 302/303. Một cross-origin navigation có chính sách khác với một **fetch()** mà script muốn đọc dữ liệu cross-origin.

Đừng giải thích mọi lỗi CORS của fetch bằng câu “trình duyệt mở được URL bằng thanh địa chỉ nên API chắc chắn gọi được”.

## 8. Method và request body khi đổi host

Redirect đổi hostname có thể đồng thời đổi **HTTP method**, tùy status. Nếu có body, điều này ảnh hưởng cả ý nghĩa nghiệp vụ và rủi ro gửi dữ liệu đến nơi khác.

| Mã | Ý nghĩa | POST khi client theo | Rủi ro khi target đổi host |
|---|---|---|---|
| **301 Moved Permanently** | URI mới lâu dài | User agent **có thể** chuyển POST → GET | Body có thể không được gửi; host mới nhận GET |
| **302 Found** | URI mới tạm thời | User agent **có thể** chuyển POST → GET | Tương tự 301 về POST, nhưng quan hệ URI tạm thời |
| **303 See Other** | Xem resource khác | Thường retrieval GET (hoặc HEAD phù hợp) | Không chuyển tiếp POST body để thực hiện cùng thao tác |
| **307 Temporary Redirect** | URI tạm thời, giữ method | **Giữ POST** nếu theo | Body có thể được gửi lại tới host mới nếu policy cho phép |
| **308 Permanent Redirect** | URI lâu dài, giữ method | **Giữ POST** nếu theo | Body có thể được gửi lại; cache/ghi nhớ redirect còn ảnh hưởng dài hạn |

### 8.1. POST qua 302 có thể thành GET

Request đầu:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"cartId":"C-42"}
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: https://receipts.example.net/orders/42
~~~

Một user agent theo hành vi lịch sử được phép tạo:

~~~http
GET /orders/42 HTTP/1.1
Host: receipts.example.net
~~~

Với trường hợp này:

- **POST đã được xử lý** ở host đầu theo cách server thực hiện.
- Request mới là **GET**, không còn body JSON của POST.
- **Host/authority** được thay bằng hostname của URI mới.
- Cookies/Authorization phải được chọn lại theo chính sách.

Một client khác có thể không theo hoặc xử lý theo policy riêng; **301/302 không bảo đảm POST phải thành GET hay phải giữ POST**.

### 8.2. PRG nên dùng 303 nếu mục tiêu là đọc kết quả

~~~text
POST https://shop.example.com/checkout
  -> 303 Location: https://receipts.example.net/orders/42
GET https://receipts.example.net/orders/42
  -> 200 OK hoặc response khác
~~~

**303 See Other** nói rõ user agent nên truy xuất một tài nguyên khác để có phản hồi gián tiếp. Không dùng 307 nếu muốn GET trang biên nhận, vì 307 giữ POST.

Với cross-origin PRG, phải thiết kế SSO/session hoặc quyền đọc biên nhận ở host mới. **Chỉ có 303 không chuyển session giữa các domains**.

### 8.3. POST qua 307/308: giữ method nhưng cần body replay

~~~http
POST /uploads HTTP/1.1
Host: api.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

Response:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://uploads.example.net/receive
~~~

Nếu client theo redirect, nó **không được tự đổi POST thành GET**. Nhưng:

1. Body **hello** phải có khả năng tái tạo để gửi request tương ứng.
2. **uploads.example.net** phải là đích được phép nhận nội dung.
3. Credentials cần được cấp hoặc chọn riêng cho host đích.
4. TLS certificate của host mới phải hợp lệ.
5. Endpoint đích phải chấp nhận POST và cùng media type/request contract.

**Status 307 không cho phép bỏ qua các yêu cầu bảo mật chỉ để giữ body.** Nếu URI đích không được phép hoặc body không replayable, client có thể từ chối theo.

### 8.4. Streaming upload và body chỉ đọc được một lần

~~~text
Client POST 2 GB -> api.example.com/upload
  -> nhận 307 https://uploads.example.net/upload
  -> cần gửi lại 2 GB
~~~

Một stream chỉ đọc một lần có thể đã bị tiêu thụ; client không thể tái tạo bytes. **Redirect hợp lệ không bảo đảm upload thành công.**

Giải pháp kiến trúc có thể là:

- Cấp upload URL/signed destination **trước khi** gửi body lớn.
- Sử dụng reverse proxy route nội bộ thay vì trả redirect muộn.
- Dùng resumable/multipart upload protocol.
- Trả redirect sớm nếu hệ thống/protocol/client hỗ trợ.
- Thiết kế BodyPublisher hoặc nguồn file có thể tái tạo hợp lệ.

### 8.5. Không tự copy toàn bộ request headers

Nếu URI mới khác host, cần xem:

| Thành phần | Cách xử lý |
|---|---|
| **Host / :authority** | Phải tương ứng URI đích |
| **Authorization / X-API-Key** | Chỉ gửi khi origin mới được cấp quyền |
| **Cookie** | Chọn theo cookie scope/policy của URL đích |
| **Content-Type / Content-Encoding** | Khớp content thực được gửi |
| **Content-Length** | Tính đúng số bytes của request mới |
| **Origin / Referer** | Theo quy tắc client/browser và policy liên quan |
| **Connection/Transfer-Encoding** | Theo phiên bản HTTP/framing, không copy máy móc |
| **If-Match** | Xét validator/ETag có nghĩa ở resource đích không |

Một HTTP client tự follow bằng cách **copy request cũ, sửa URL và giữ mọi header** có thể làm lộ token, gửi Host sai hoặc tạo thông điệp không nhất quán.

### 8.6. Redirect và retry đều có thể tạo request lặp

Đặc biệt với POST:

~~~text
POST hostA/payments -> 307 hostB/payments
POST hostB/payments -> timeout
Client retry POST hostB/payments
~~~

307 giữ method không có nghĩa hệ thống chỉ xử lý payment một lần. Cần **idempotency theo contract, request IDs, transaction semantics và retry policy**. Không coi việc theo redirect là đảm bảo *exactly-once*.

## 9. Cache, permanent redirect và nguy cơ “ghi nhớ host sai”

Một response redirect có thể được cache nếu đáp ứng điều kiện HTTP caching. Khi target đổi host, cached redirect có thể tiếp tục khiến client đến hostname mới ngay cả sau khi server đã sửa cấu hình.

### 9.1. 301/308 có ý nghĩa lâu dài

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api-v2.example.net/orders
Cache-Control: public, max-age=3600
~~~

Nếu điều kiện cache phù hợp, client/cache có thể lưu response. **max-age=3600** thể hiện freshness 3.600 giây, không phải vĩnh viễn.

HTTP caching còn cho phép heuristic freshness đối với 301/308 trong các điều kiện phù hợp. Vì vậy **thiếu max-age không chắc chắn đồng nghĩa “không cache”**.

Với redirect từ **POST** có thông tin xác thực, cần xét kỹ điều kiện cache theo method, Authorization và cache directives; **không suy rằng mọi POST 308 đều sẽ được public cache như GET**.

### 9.2. 302/307 tạm thời vẫn có thể cache

~~~http
HTTP/1.1 302 Found
Location: https://campaign.example.net/current
Cache-Control: private, max-age=60
~~~

Một 302 temporary vẫn có thể cache nếu được phép và freshness thích hợp. Ngược lại, redirect theo người dùng hoặc health của upstream thường cần cache policy thận trọng:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://region-b.example.net/upload
Cache-Control: no-store
~~~

**no-store** là một biện pháp kiểm soát cache, không phải bảo vệ chống SSRF hoặc credential leakage.

### 9.3. Cached redirect có thể ảnh hưởng rollback

~~~text
Ngày 1:
  old.example.com -> 301 https://new.example.net

Ngày 2:
  origin đã bỏ rule 301
  client/CDN vẫn dùng cached redirect cũ
~~~

Server sửa rule không bảo đảm mọi browser hoặc HTTP client lập tức quay lại URL cũ. Với một host mới có security policy khác, hậu quả còn có thể liên quan credentials và dữ liệu cá nhân.

Trước khi dùng **301/308 cross-host** cho API, hãy thử trên các client quan trọng, xem header cache và có kế hoạch migration/rollback.

### 9.4. Redirect response và response cuối là hai đối tượng

~~~text
GET https://old.example.com/a
  -> 301 https://new.example.net/a    [response A]
GET https://new.example.net/a
  -> 200 OK                            [response B]
~~~

Nếu A được cache thì không có nghĩa B cũng được cache. Response B có headers, cache key và chính sách authorization khác.

### 9.5. Vary, locale và session-dependent Location

Một server có thể chọn redirect theo **Accept-Language**, region, user hoặc cookie. Nếu response được cache, cần thiết kế **Vary/cache key** và **Cache-Control** để không trả location của người khác.

~~~http
HTTP/1.1 302 Found
Location: /vi/docs
Vary: Accept-Language
Cache-Control: private, max-age=60
~~~

**Vary không thay thế kiểm soát authorization**; với dữ liệu thực sự theo session, dùng chính sách cache phù hợp thay vì đưa response cá nhân vào shared cache ngoài dự kiến.

## 10. Reverse proxy, load balancer và Host/Forwarded headers

Nhiều ứng dụng không nhận request từ browser trực tiếp mà đứng sau một hoặc nhiều proxies:

~~~text
Browser
   |
   | HTTPS https://shop.example.com/checkout
   v
Load Balancer / Gateway
   |
   | HTTP http://checkout-service:8080/checkout
   v
Backend Application
~~~

Nếu backend lấy URI nội bộ để tạo Location:

~~~http
HTTP/1.1 302 Found
Location: http://checkout-service:8080/orders/123
~~~

thì browser bên ngoài có thể không phân giải hostname **checkout-service**, hoặc bị redirect sang kết nối HTTP không an toàn.

### 10.1. Tạo Location theo public URL contract

Nếu public URI là:

~~~text
https://shop.example.com/v1/checkout
~~~

và target public hợp lệ là:

~~~text
https://shop.example.com/v1/orders/123
~~~

backend/proxy nên trả:

~~~http
HTTP/1.1 303 See Other
Location: /v1/orders/123
~~~

hoặc:

~~~http
Location: https://shop.example.com/v1/orders/123
~~~

**Relative Location bắt đầu bằng /** sẽ dùng scheme và authority của URL request public khi client resolve. Tuy nhiên, path cần đúng prefix public; nếu route đích phải sang host khác, hãy dùng hostname được cấu hình và kiểm soát.

### 10.2. Forwarded và X-Forwarded-*

Reverse proxy có thể cung cấp metadata:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=shop.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.com
X-Forwarded-Prefix: /v1
~~~

Một framework có thể dùng các headers đó để dựng public URL. Nhưng chúng **chỉ đáng tin nếu proxy ở biên loại bỏ giá trị do client tự gắn và ghi đè đúng nguồn**.

Không bật cơ chế tin tất cả **X-Forwarded-Host** từ Internet mà không kiểm soát; attacker có thể đưa hostname tùy ý vào Location hoặc link nhạy cảm (**host-header injection**).

### 10.3. Hai tầng ép HTTPS có thể tạo redirect loop

~~~text
Browser HTTPS /account
   -> Gateway forward HTTP nội bộ
   -> Backend "thấy HTTP" và trả 308 HTTPS /account
   -> Browser HTTPS /account
   -> ...
~~~

Giải pháp không phải đổi 308 thành 302, mà là cấu hình public scheme đáng tin và xác định tầng nào chịu trách nhiệm redirect HTTPS.

### 10.4. Thay host ở proxy khác với redirect host ở client

~~~text
Browser -> https://api.example.com/orders
Gateway -> http://orders-service:8080/orders
~~~

Client vẫn chỉ thấy **api.example.com**, vì proxy forwarding giữ ranh giới API public. Điều này có thể phù hợp hơn trả **307 Location: http://orders-service:8080/orders** khiến client truy cập hostname nội bộ không tồn tại từ ngoài.

Với POST body lớn, proxy routing còn có thể tránh việc client phải phát lại toàn bộ body sau redirect.

### 10.5. Host/authority ở HTTP/2 và HTTP/3

HTTP/1.1 thường dùng:

~~~http
GET /account HTTP/1.1
Host: accounts.example.net
~~~

HTTP/2 thể hiện authority và target qua pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: accounts.example.net
:path: /account
~~~

HTTP/3 cũng duy trì cùng HTTP semantics. **Thay hostname ở Location phải dẫn đến authority mới tương ứng**, bất kể HTTP version hoặc kết nối được tái sử dụng thế nào.

### 10.6. Không tin Host header tùy ý khi xây absolute Location

Sai tư duy:

~~~text
Location = "https://" + request.getHeader("Host") + "/dashboard"
~~~

Nếu **Host** do nguồn không tin cậy điều khiển, Location có thể trỏ đến hostname không mong muốn.

Tốt hơn:

- Cấu hình **public base URL** được phê duyệt.
- Hoặc chỉ dùng metadata từ **trusted proxy** đã xác thực.
- Kiểm tra target hostname trong allowlist.
- Ưu tiên path-relative/root-relative Location khi cùng public origin và contract cho phép.

## 11. Open redirect, SSRF và rò rỉ thông tin qua chuỗi redirect

Một endpoint có thể cho phép redirect đúng ngữ nghĩa HTTP nhưng vẫn gây lỗ hổng bảo mật nếu Location được tạo từ input không được kiểm soát.

### 11.1. Open redirect qua tham số next

~~~text
https://shop.example.com/login?next=//untrusted.example.net/welcome
~~~

Nếu server trả:

~~~http
HTTP/1.1 302 Found
Location: //untrusted.example.net/welcome
~~~

client dùng HTTPS sẽ đến **https://untrusted.example.net/welcome**.

Attacker có thể lạm dụng domain đáng tin làm điểm bắt đầu để dẫn user tới trang lừa đảo. Nếu client có logic chuyển credentials, rủi ro còn lớn hơn.

**Phòng ngừa:** Parse/resolve target, chỉ cho phép origin/path hợp lệ, không lấy URL đích từ query parameter rồi phát Location trực tiếp.

### 11.2. Kiểm tra hostname phải dựa trên URI parser

Các chuỗi nguy hiểm khi so prefix:

~~~text
https://trusted.example@untrusted.example/path
https://trusted.example.untrusted.example/path
//untrusted.example/path
~~~

Không dùng:

~~~text
target.startsWith("https://trusted.example")
target.contains("trusted.example")
~~~

để quyết định origin hợp lệ. Parse URI, xử lý host/port/IDN/IPv6 đúng thư viện và áp policy trên các thành phần có ý nghĩa.

### 11.3. SSRF khi backend tự follow Location

Giả sử backend nhận URL từ người dùng và tải nội dung:

~~~text
GET https://public.example.net/feed
  -> 302 Location: http://127.0.0.1:8080/admin
  -> HTTP client tự GET loopback
~~~

Đây có thể là **Server-Side Request Forgery (SSRF)**. Kiểm tra URL đầu không đủ; attacker có thể chuyển sang host/IP nội bộ ở hop tiếp theo.

Một thiết kế chống SSRF cần:

1. Ràng buộc scheme, host, port theo use case.
2. Parse/resolve và kiểm tra **mỗi Location** trước khi follow.
3. Kiểm tra **địa chỉ IP thực tế được kết nối** (kể cả DNS thay đổi/rebinding) theo policy.
4. Chặn loopback, private, link-local, metadata services nếu không thuộc allowlist.
5. Giới hạn số hops, deadline, response body size.
6. Không tự gửi Authorization, cookies hoặc dữ liệu request nhạy cảm đến origin chưa được cho phép.

**Giới hạn redirects không thay thế chính sách SSRF**: chỉ một hop đến IP nội bộ cũng có thể gây hại.

### 11.4. 307/308 và SSRF có thể nguy hiểm hơn GET đơn giản

~~~text
POST https://public.example.net/submit
  -> 307 Location: http://internal-service.local/admin
  -> POST cùng body tới mạng nội bộ (nếu client sai policy)
~~~

Ở đây không chỉ là GET đọc nội dung: request có thể giữ **method và body**, gây side effects hoặc rò rỉ payload.

Một client an toàn nên từ chối target không hợp lệ **trước** khi tạo request mới, cho dù 307 yêu cầu giữ method nếu follow.

### 11.5. Dữ liệu nhạy cảm trong URL và Referer

~~~http
HTTP/1.1 302 Found
Location: https://other.example.net/result?token=<secret>
~~~

Các dữ liệu trong URL có thể xuất hiện trong browser history, server/proxy logs, analytics hoặc Referrer theo policy. **Percent-encoding không phải mã hóa bảo mật**.

Trong một số ngữ cảnh browser, **Referrer-Policy** giúp kiểm soát lượng thông tin về URL nguồn được gửi qua Referer tới request tiếp theo:

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

Không suy rằng header đó tự làm an toàn việc đưa access token vào Location. **Hạn chế dữ liệu nhạy cảm trong URL ngay từ thiết kế** và áp chính sách logging/referrer thích hợp.

### 11.6. Fragment kế thừa cũng có thể lộ cho script đích

Một URL:

~~~text
https://a.example/start#sensitive-state
~~~

được redirect:

~~~http
HTTP/1.1 302 Found
Location: https://b.example/next
~~~

có thể tạo URL client cuối **https://b.example/next#sensitive-state** theo fragment inheritance. Fragment **không được gửi ở HTTP target**, nhưng script tại **b.example** có thể đọc nó.

**Không dùng fragment như vùng cất giữ bí mật nếu chuỗi chuyển hướng có thể rời khỏi origin đáng tin**.

### 11.7. Giới hạn redirect loop và chi phí truyền tải

~~~text
https://a.example/old -> 301 https://b.example/new
https://b.example/new -> 302 https://a.example/old
~~~

Vòng lặp qua nhiều hosts gây thêm DNS/TLS/network traffic và có thể làm credentials/cookies hoạt động khác nhau ở mỗi hop. Cần **hop cap** và deadline tổng; không chỉ visited set dựa trên path.

## 12. Login, SSO và OAuth: redirect không tự truyền phiên đăng nhập

Ứng dụng web thường dùng redirect cross-host để đưa user đến một hệ thống danh tính:

~~~text
Browser
  |
  | GET https://shop.example.com/account
  v
shop.example.com
  |
  | 302 Location: https://identity.example.net/authorize?...
  v
identity.example.net
  |
  | User đăng nhập / xác thực
  |
  | 302 Location: https://shop.example.com/callback?...
  v
shop.example.com
  |
  | App xác thực kết quả callback, tạo session riêng
  v
GET /account
~~~

Đây là **sơ đồ khái niệm** về login/SSO; một hệ thống OAuth/OIDC thật có các tham số, mã kiểm tra và ràng buộc bảo mật quan trọng.

### 12.1. Redirect không mang session giữa domains

Một cookie session host-only của **identity.example.net** không tự trở thành cookie của **shop.example.com**. Hệ thống danh tính và ứng dụng cần một **protocol đăng nhập liên kết tin cậy**, chứ không phải chỉ Location trỏ qua lại.

Sau khi xử lý callback hợp lệ, **shop.example.com** có thể tạo cookie session riêng, theo chính sách **Secure, HttpOnly, SameSite** và quyền hạn ứng dụng.

### 12.2. state và PKCE bảo vệ luồng ủy quyền

Trong một luồng OAuth/OIDC dùng authorization code:

- **redirect_uri** phải được đăng ký/kiểm tra phù hợp theo yêu cầu protocol và server.
- **state** có thể giúp liên kết request–callback và chống CSRF/mix-up theo thiết kế.
- **PKCE** bảo vệ authorization code flow khỏi một số dạng đánh cắp mã khi được triển khai đúng.
- **Authorization code** không phải token truy cập API tự do có thể copy.
- Client phải xác thực phản hồi và thực hiện trao đổi token theo đúng contract.

**Không tự xây hệ thống OAuth bằng cách chỉ nối URL và 302 Location.** Sử dụng thư viện/identity platform đã được kiểm định và cấu hình đúng.

### 12.3. Sai lầm: dùng token trong Location như session xuyên host

Không nên thiết kế:

~~~http
HTTP/1.1 302 Found
Location: https://other.example.net/dashboard?access_token=<secret>
~~~

URL có thể được log, lưu history hoặc chuyển tiếp qua một số luồng referrer/telemetry. Một token xuất hiện trong query còn có thể bị thu thập bởi hệ thống bên ngoài.

Nếu protocol buộc một dạng tham số nhạy cảm trong callback, phải tuân đúng quy tắc thời hạn, one-time use, redirect URI binding, logging và trao đổi token của protocol; không phát minh kiểu chuyển bearer token trực tiếp.

### 12.4. next/returnUrl phải được giới hạn

Một login endpoint nhận:

~~~text
GET /login?next=https://untrusted.example.net/claim
~~~

Nếu nó phát Location nguyên giá trị sau login, đây có thể là **open redirect**.

Một hướng an toàn hơn là chỉ nhận **định danh đích logic** (ví dụ **profile**, **orders**, **home**) và map sang các URI đã định nghĩa, hoặc kiểm tra allowlist chặt chẽ. Tránh dùng URL tùy ý từ người dùng làm đích callback.

### 12.5. Login loop do cookies hoặc SameSite

~~~text
GET /account (chưa có session)
  -> 302 identity.example.net/login
GET identity.example.net/login
  -> 302 shop.example.com/account
GET shop.example.com/account (vẫn không có session)
  -> 302 identity.example.net/login
  -> ...
~~~

Cần kiểm tra Set-Cookie, Cookie ở mỗi hop, host/scheme/path/SameSite, callback handler, auth state và clock/timeouts. **Tăng max redirects không sửa được lỗi giao thức đăng nhập**.

### 12.6. Khi nào dùng 303 trong login?

Sau một **POST /login** được xử lý thành công, server có thể trả **303 See Other** để browser **GET /dashboard** hoặc URI kết quả. Dùng 307/308 nếu thật sự cần giữ POST và chuyển request đến endpoint khác; không dùng chúng cho mục tiêu POST/Redirect/Get đơn thuần.

### 12.7. 401/403 không phải lời mời tự redirect credentials

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
~~~

Response 401 nói rằng request cần xác thực phù hợp, **không tự đồng nghĩa client phải gửi token cũ tới một hostname mới**. Một redirect tới trang login của browser cũng không thay thế contract API 401/403 cho các clients không phải browser.

## 13. Java HttpClient: kiểm tra redirect trước khi đổi origin

Java **java.net.http.HttpClient** hỗ trợ các chế độ tự theo redirect, nhưng với các request có credentials nhạy cảm hoặc URL đầu vào không tin cậy, **đọc response đầu rồi kiểm tra Location** thường giúp kiểm soát chính sách rõ hơn.

### 13.1. Không tự follow: quan sát 302 và URI đích

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectExternalRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/go-profile")
            )
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());

        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI target = response.uri().resolve(location);
                System.out.println("Location: " + location);
                System.out.println("Resolved target: " + target);
                System.out.println("Target scheme: " +
                    target.getScheme());
                System.out.println("Target host: " +
                    target.getHost());
            });
    }
}
~~~

Đây là chương trình gọi **test server tại localhost** nếu bạn chạy nó; endpoint được minh họa bằng Spring ở phần tiếp theo. Với **Redirect.NEVER**, Java client **không tự gửi GET tới host khác** chỉ vì response có Location.

### 13.2. Các chế độ Java HttpClient

| Cấu hình | Hành vi khái quát |
|---|---|
| **Redirect.NEVER** | Không tự theo redirect |
| **Redirect.NORMAL** | Theo redirect theo policy Java, nhưng không theo HTTPS → HTTP |
| **Redirect.ALWAYS** | Cho phép một phạm vi redirect rộng hơn, vẫn chịu constraints khác |

Ví dụ:

~~~java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();
~~~

**ALWAYS không có nghĩa** “bỏ qua TLS certificate verification”, “gửi lại credentials qua mọi host” hay “phát lại mọi body stream bất kể khả năng”.

### 13.3. Một hàm kiểm tra host đích ở mức chính sách ứng dụng

~~~java
import java.net.URI;
import java.util.Set;

public final class RedirectDestinationPolicy {
    private static final Set<String> ALLOWED_HOSTS =
        Set.of("api.example.com", "accounts.example.net");

    public static boolean isAllowed(URI uri) {
        if (uri == null || uri.getHost() == null) {
            return false;
        }

        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            return false;
        }

        // Chỉ cho phép HTTPS default port (hoặc được ghi tường minh).
        int port = uri.getPort();
        if (port != -1 && port != 443) {
            return false;
        }

        if (uri.getRawUserInfo() != null) {
            return false;
        }

        return ALLOWED_HOSTS.contains(
            uri.getHost().toLowerCase(java.util.Locale.ROOT)
        );
    }

    public static void main(String[] args) {
        URI a = URI.create(
            "https://accounts.example.net/profile"
        );
        URI b = URI.create(
            "http://accounts.example.net/profile"
        );
        URI c = URI.create(
            "https://accounts.example.net:8443/profile"
        );

        System.out.println(isAllowed(a)); // true
        System.out.println(isAllowed(b)); // false
        System.out.println(isAllowed(c)); // false
    }
}
~~~

**Phạm vi:** Đây là ví dụ về kiểm tra **scheme/host/port/userinfo** dựa trên một allowlist tường minh, không phải một bộ chống SSRF hoàn chỉnh. Nếu target đến từ nguồn không tin cậy, còn cần kiểm tra DNS/IP kết nối, URI parser corner cases, redirect chains và network-level policy.

### 13.4. Chọn credentials theo đích, không copy headers

Sai:

~~~java
// Ý tưởng KHÔNG AN TOÀN:
// requestNext = requestOld.withUri(location);
// requestNext.headers = requestOld.headers; // copy mọi credentials
~~~

An toàn hơn về nguyên tắc:

~~~text
1. Nhận response 3xx của request hiện tại.
2. Parse + resolve Location trên URI hiện tại.
3. Xác thực target URI và quyền cho phép redirect.
4. Quyết định method/body theo status.
5. Xây request mới; chỉ gắn credentials hợp lệ cho origin đích.
6. Giới hạn số hops và deadline.
7. Nếu target khác origin, kiểm tra bổ sung thay vì mặc định forward.
~~~

### 13.5. previousResponse() khi auto-follow thành công

~~~java
HttpResponse<Void> response = client.send(
    request, HttpResponse.BodyHandlers.discarding()
);

System.out.println(response.uri());
response.previousResponse().ifPresent(previous -> {
    System.out.println(previous.statusCode());
    System.out.println(previous.uri());
});
~~~

**response.uri()** có thể là URI cuối sau redirect; **previousResponse()** cho phép xem response trước nếu client đã follow thành công. Nếu redirect bị từ chối do policy, timeout hoặc lỗi kết nối, không mặc định có một response cuối.

### 13.6. Không suy từ Java NORMAL rằng mọi token sẽ được xử lý như nhau

Một **Authenticator** của HTTP client, **Authorization** tự set, một header **X-API-Key** do ứng dụng tạo và cookies từ **CookieHandler** có thể có các cơ chế quản lý khác nhau.

Khi cần bảo đảm không rò rỉ secrets qua redirect cross-origin, **đừng chỉ nhìn tên Redirect.NORMAL**. Hãy kiểm thử client/version cụ thể, giới hạn auto-follow hoặc dùng wrapper kiểm tra target trước khi gửi request có credentials.

## 14. Spring MVC: tạo redirect cross-host có kiểm soát

Ví dụ dưới đây dùng **Spring Boot 3 / Spring MVC** và Java 17 trở lên. Mục tiêu là:

- Xem cách server tạo response **302/303/307** với Location.
- Không lấy hostname đích tùy ý từ client.
- Để Java HttpClient/curl đọc raw response đầu và đánh giá target trước khi follow.

### 14.1. Controller với đích cố định

~~~java
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CrossHostRedirectDemoController {

    // Đích cố định minh họa, không phải server đăng nhập đang hoạt động.
    private static final URI PROFILE = URI.create(
        "https://accounts.example.net/profile"
    );

    @GetMapping("/demo/go-profile")
    public ResponseEntity<Void> goProfile() {
        return ResponseEntity.status(HttpStatus.FOUND)
            .location(PROFILE)
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @PostMapping("/demo/submit")
    public ResponseEntity<Void> submit() {
        // Giả sử đã xử lý dữ liệu theo contract.
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(URI.create("/demo/result"))
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @GetMapping("/demo/result")
    public ResponseEntity<String> result() {
        return ResponseEntity.ok("Result page");
    }

    @PostMapping("/demo/upload-start")
    public ResponseEntity<Void> uploadStart() {
        // Minh họa 307 tới một URI khác, không phải upload thật.
        return ResponseEntity.status(HttpStatus.TEMPORARY_REDIRECT)
            .location(URI.create(
                "https://uploads.example.net/receive"
            ))
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

**Đây chỉ là demo về response**, không có xác thực, CSRF, database, transaction, idempotency, upload streaming hoặc hệ thống nhận request ở hostname ví dụ. Không dùng endpoint **/demo/upload-start** với dữ liệu thật: nếu một client tự follow 307 tới một host khác, request body có thể được gửi đến đích đó.

### 14.2. Vì sao hard-code đích hợp lệ có thể an toàn hơn nhận URL tùy ý?

Không an toàn:

~~~java
// Không nên phát Location trực tiếp từ input tùy ý:
// @GetMapping("/redirect")
// public ResponseEntity<Void> redirect(@RequestParam String next) {
//     return ResponseEntity.status(302)
//         .location(URI.create(next))
//         .build();
// }
~~~

Nếu **next=//untrusted.example.net/** hoặc **next=https://...@untrusted.example.net/**, có thể tạo open redirect.

Một cách an toàn hơn là **map khóa nghiệp vụ tới tập URI cố định**:

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class KnownDestinationsController {

    @GetMapping("/demo/go-by-key")
    public ResponseEntity<Void> go(
        @RequestParam("dest") String destination
    ) {
        URI target = switch (destination) {
            case "profile" -> URI.create(
                "https://accounts.example.net/profile"
            );
            case "docs" -> URI.create("/docs");
            default -> null;
        };

        if (target == null) {
            return ResponseEntity.badRequest().build();
        }

        return ResponseEntity.status(HttpStatus.FOUND)
            .location(target)
            .build();
    }
}
~~~

Client chỉ có thể chọn **profile** hoặc **docs**. Ứng dụng vẫn cần auth/authorization đúng nghiệp vụ và kiểm soát public URLs khi triển khai.

### 14.3. Không sử dụng Host từ request để tạo Location tuyệt đối

Ví dụ dễ gặp phía sau proxy:

~~~java
// Minh họa cách KHÔNG NÊN LÀM với Host không tin cậy:
// String host = request.getHeader("Host");
// URI target = URI.create("https://" + host + "/profile");
~~~

Hãy dùng **public base URL** được cấu hình tin cậy hoặc forwarded metadata được gateway kiểm soát. Nếu target cùng origin, URI path tuyệt đối như **/profile** có thể dễ quản lý hơn.

### 14.4. POST/Redirect/Get và host đích

Trong ví dụ **/demo/submit**, Spring trả **303** tới **/demo/result**. Browser theo PRG bằng GET, không phát lại POST body.

Nếu chuyển kết quả sang **accounts.example.net**, GET có thể yêu cầu cơ chế xác thực riêng. **303 không tự chuyển session cookie từ origin này sang origin kia**.

### 14.5. Không tự phát token vào Location

Không nên:

~~~http
HTTP/1.1 303 See Other
Location: https://accounts.example.net/profile?token=<secret>
~~~

Thay vào đó, xây luồng ủy quyền/đăng nhập phù hợp protocol, hoặc trả identifier của một tài nguyên chỉ người có quyền mới truy xuất được.

### 14.6. Khi cần giữ POST qua host mới

Một 307 sang origin khác giữ POST khi client theo. Nhưng **Spring chỉ tạo response 307**, không chứng minh:

- Client đã tự follow thành công.
- Body của POST có thể replay.
- API ở host mới hiểu request contract.
- Authorization/API keys được phép chuyển.
- TLS/DNS/CORS được cấu hình đúng.

Do đó kiểm thử cần diễn ra **end-to-end** với HTTP client thực tế.

## 15. curl: quan sát Location, scheme và credentials policy

**curl** hữu ích vì có thể tách **request đầu tiên** khỏi **redirect chain** và quan sát raw HTTP messages. Không chạy các ví dụ gửi credentials thật tới hostname ngoài quyền kiểm soát.

### 15.1. Chỉ quan sát response đầu từ server local

Nếu controller demo đang chạy ở **http://localhost:8080**:

~~~bash
curl -i -v 'http://localhost:8080/demo/go-profile'
~~~

Response dự kiến:

~~~http
HTTP/1.1 302 Found
Location: https://accounts.example.net/profile
Cache-Control: no-store
~~~

**Đây là output minh họa, không phải lệnh đã được chạy.** Khi chưa bật tự theo redirect, curl cho phép thấy raw Location mà không gửi GET tới accounts.example.net.

### 15.2. Theo redirects với ngân sách và scheme policy

Trên endpoint **thuộc môi trường bạn được phép kiểm thử**, có thể sử dụng:

~~~bash
curl -L -v \
  --max-redirs 5 \
  --max-time 15 \
  --proto-redir '=https' \
  'https://shop.example.com/old'
~~~

| Tùy chọn | Công dụng |
|---|---|
| **-L / --location** | Theo redirect theo chính sách curl |
| **-v / --verbose** | Hiển thị request/response và thông tin kết nối |
| **--max-redirs 5** | Giới hạn số redirects |
| **--max-time 15** | Giới hạn thời gian thực hiện transfer |
| **--proto-redir '=https'** | Chỉ cho phép chuyển sang HTTPS khi follow |

Host/path trong ví dụ là placeholders; không khẳng định chúng đang trả redirect. **Chỉ thử trên hệ thống có quyền truy cập** và không dùng payload/token thật nếu chưa đánh giá hostname đích.

### 15.3. So sánh với curl không dùng -L

~~~bash
curl -v 'https://shop.example.com/old'
~~~

Nếu server trả 301/302 và bạn chưa bật follow, curl trả response đầu cho ứng dụng/shell. Đây là cách kiểm tra **Location** trước khi cho client truy cập origin mới.

### 15.4. Không tự phát lại Authorization qua host khác

Một cách thử thiếu an toàn:

~~~bash
curl -L \
  -H 'Authorization: Bearer REAL_SECRET' \
  'https://api.example.com/private'
~~~

Không nên dùng trên redirect chain không tin cậy, vì bạn đang đặt secret vào request trong một thử nghiệm không kiểm soát. curl có các quy tắc giới hạn việc chuyển một số credentials khi redirect cross-host; **không được giả định mọi custom header bí mật cũng được xử lý an toàn giống nhau trên mọi phiên bản/cách gọi**.

**Không bật --location-trusted để “sửa” việc credentials bị chặn** khi chưa có quan hệ tin cậy tường minh; tùy chọn này mở rộng cách curl chuyển credentials qua redirects.

### 15.5. Kiểm tra lỗi HTTPS, không dùng -k làm bản sửa

Nếu curl báo chứng chỉ không hợp lệ tại host mới, cần sửa hostname, chứng chỉ/chain hoặc trust configuration.

**Không xem -k/--insecure là giải pháp production** vì nó vô hiệu hóa phần quan trọng của TLS certificate verification.

### 15.6. Đếm số redirects và URL cuối

~~~bash
curl -L -sS \
  --max-redirs 5 \
  --max-time 15 \
  -o /dev/null \
  -w 'redirects=%{num_redirects} url=%{url_effective} status=%{http_code}\n' \
  'https://shop.example.com/old'
~~~

Thống kê giúp thấy số redirects đã theo, effective URL và HTTP status tại điểm dừng. **Không xem HTTP status cuối là bằng chứng thành công khi curl exit code báo lỗi TLS, DNS, CORS (trong browser) hoặc vượt redirect limit**.

Kết quả verbose và URL có thể chứa secrets; hãy lọc trước khi chia sẻ log.

### 15.7. -I gửi HEAD, không thay thế thử POST

~~~bash
curl -I 'https://shop.example.com/old'
~~~

**-I** thường tạo HEAD request. Nếu endpoint POST nhận 301/302/307/308, hành vi method/body có thể khác; do đó không dùng một HEAD test để kết luận an toàn khi replay một POST.

### 15.8. PowerShell

Trên Windows, gọi **curl.exe** nếu cần đúng curl CLI:

~~~powershell
curl.exe -i -v 'http://localhost:8080/demo/go-profile'
~~~

Các ví dụ nhiều dòng dùng dấu **\** là cú pháp shell kiểu Bash; PowerShell có quy tắc xuống dòng riêng.

## 16. Chẩn đoán lỗi cross-host, scheme và authentication qua redirect

Khi client báo lỗi **401 sau redirect, CORS, TLS certificate mismatch, quá nhiều redirects, sai method hoặc upload thất bại**, không nên chỉ nhìn response cuối. Hãy quan sát cả chuỗi và xác định **hop nào thay origin**.

### 16.1. Bảng triệu chứng

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| 302 đến host mới rồi 401 | Credential scope/SSO/session của host mới |
| Session mất khi đổi hostname | Cookie Domain/Path/Secure/SameSite hoặc third-party policy |
| Fetch bị CORS dù mở URL trực tiếp được | Navigation khác script fetch; CORS/preflight/credentials |
| Host mới báo TLS error | Certificate/hostname/chain của target |
| HTTPS→HTTP bị client chặn | Downgrade/HSTS/mixed-content/HTTP client policy |
| POST bị đổi thành GET | Status 301/302/303 và redirect behavior của client |
| POST giữ method nhưng body không gửi lại được | 307/308 + stream one-shot |
| 401 xảy ra chỉ với Java/curl | Client auth/redirect policy khác browser |
| Token xuất hiện tại host lạ | Custom headers/cookies bị copy không đúng scope |
| 302 tới hostname nội bộ | Backend tạo Location theo upstream URL |
| Redirect loop HTTPS | Backend không nhận diện scheme public sau TLS termination |
| Redirect loop giữa host A và B | Canonical hostname rules, login hoặc regional routing |
| URI đích thiếu /v1 | Path rewrite/prefix ở gateway |
| 301 vẫn tồn tại sau deploy | Browser/CDN/proxy cache permanent redirect |
| URL đầu hợp lệ nhưng fetch sang IP private | SSRF qua Location hoặc DNS rebinding |
| Trang đích có token trong query | Thiết kế Location/log/referrer không an toàn |
| Status 201 bị auto-follow | Client xử lý sai Location, không kiểm tra status |
| Browser báo nhiều redirects nhưng curl không | Session/Cookie/User-Agent/Accept-Language/cache khác |

### 16.2. Trace 1 — Cookie mất do đổi host

~~~text
Hop 1:
  GET https://shop.example.com/account
  Cookie: session=<shop-session>
  Response: 302 Location: https://accounts.example.net/profile

Hop 2:
  GET https://accounts.example.net/profile
  Cookie: (không có cookie hợp lệ cho accounts.example.net)
  Response: 401 Unauthorized
~~~

**Chẩn đoán:** HTTP redirect hợp lệ, nhưng origin đích yêu cầu xác thực mà cookie của shop.example.com không đủ phạm vi. Cần thiết kế SSO/session/ủy quyền giữa hai host, không sao chép session cookie tùy tiện.

### 16.3. Trace 2 — Authorization không có ở request đích

~~~text
Hop 1:
  GET https://api.example.com/private
  Authorization: Bearer <api-token>
  307 Location: https://files.example.net/private

Hop 2:
  GET https://files.example.net/private
  Authorization: (không có token của api.example.com)
  401 Unauthorized
~~~

**Chẩn đoán:** Có thể là chính sách client bảo vệ credentials khi đổi origin. Nếu file service cần authentication, hãy cấp credentials theo contract của host file service. Không “khắc phục” bằng cách buộc gửi token gốc ra host khác.

### 16.4. Trace 3 — HTTPS downgrade không được follow

~~~text
GET https://api.example.com/old
  -> 301 Location: http://api.example.com/new
Client: redirect blocked or rejected
~~~

**Chẩn đoán:** Location đổi từ HTTPS sang HTTP. Với nhiều HTTP clients/browsers, đây có thể bị policy chặn. Sửa target thành HTTPS phù hợp nếu có thể; không bỏ TLS verification để che giấu lỗi.

### 16.5. Trace 4 — 307 upload qua host khác thất bại

~~~text
POST https://api.example.com/upload
  Body: one-shot stream
  -> 307 Location: https://uploads.example.net/upload

Client: cannot replay request body
~~~

**Chẩn đoán:** 307 giữ method nhưng body publisher không replayable. Hãy cấp upload destination sớm hoặc dùng nguồn body có thể tái tạo, không đổi POST thành GET.

### 16.6. Trace 5 — 302 gây GET/405

~~~text
POST https://api.example.com/v1/orders
  -> 302 Location: https://api-v2.example.net/v2/orders
GET https://api-v2.example.net/v2/orders
  -> 405 Method Not Allowed
     Allow: POST
~~~

**Chẩn đoán:** Client đã chọn POST→GET theo 302; target chỉ chấp nhận POST. Nếu migration muốn giữ POST, cân nhắc **307** (tạm) hoặc **308** (lâu dài), và kiểm tra body replay/security.

### 16.7. Trace 6 — CORS sau redirect

~~~text
Frontend: https://app.example.com
fetch GET https://api.example.net/data
  -> 302 https://other.example.org/data
fetch: blocked by CORS or redirect policy
~~~

**Chẩn đoán:** HTTP status 302 hợp lệ không đảm bảo Fetch cho phép script truy cập response cuối. Kiểm tra **Origin, OPTIONS preflight nếu có, Access-Control-Allow-Origin, credentials mode và policy của hop mới**.

### 16.8. Trace 7 — Đích public bị thay bằng hostname nội bộ

~~~text
Browser GET https://shop.example.com/checkout
Proxy upstream http://checkout-service:8080/checkout
Backend 303 Location: http://checkout-service:8080/receipt
~~~

**Chẩn đoán:** Backend tạo Location từ URI upstream nội bộ. Cần dùng public base URL hoặc trusted forwarded metadata, không dùng socket/Host header tùy tiện.

### 16.9. Trace 8 — Login loop vì state không được lưu

~~~text
GET shop.example.com/account
  -> 302 identity.example.net/login
GET identity.example.net/login
  -> 302 shop.example.com/account
GET shop.example.com/account
  -> 302 identity.example.net/login
~~~

**Chẩn đoán:** Client không có session/callback hợp lệ ở shop.example.com. Kiểm tra Set-Cookie/Cookie, state validation, redirect_uri và thời điểm tạo session. Giới hạn redirects bảo vệ browser nhưng không sửa được luồng xác thực.

### 16.10. Chẩn đoán theo tầng

| Nếu xảy ra lỗi tại... | Kiểm tra chính |
|---|---|
| **URL parsing** | Location raw, URI resolution, userinfo, percent-encoding |
| **DNS/connection** | Host đích, IP, port, network policy |
| **TLS handshake** | Certificate chain, hostname, trust store |
| **HTTP redirect** | Status, method/body, Location, hop count |
| **Authentication** | 401/407, Authorization, Cookie scope, SSO |
| **Authorization** | 403 hoặc chính sách đọc/ghi resource |
| **Browser Fetch** | CORS, preflight, credentials mode, redirect mode |
| **Caching** | 301/308 cũ, Cache-Control, Age, CDN/browser cache |
| **Gateway** | Public host/scheme/prefix, Forwarded metadata |
| **Business logic** | Idempotency, GET safe, body replay, outcome |

**Không nhầm 401, 403, lỗi DNS, lỗi TLS, lỗi CORS và lỗi redirect limit thành cùng một lỗi.** Chúng xuất hiện ở các tầng khác nhau và cần xử lý khác nhau.

## 17. Checklist thiết kế một redirect cross-host an toàn

### 17.1. Kiểm tra URI đích

- Parse và resolve **Location** bằng URI/URL library chuẩn.
- Xác định **scheme, hostname, effective port, path, query, fragment**.
- Kiểm tra origin đích thuộc allowlist hoặc chính sách rõ ràng.
- Chặn userinfo hoặc những URI forms không được thiết kế hỗ trợ.
- Không kiểm tra hostname bằng **startsWith** hay **contains**.
- Không gửi dữ liệu tới URL được tạo từ input không tin cậy khi chưa xác thực.

### 17.2. Kiểm tra kết nối và bảo mật truyền tải

- Ưu tiên HTTPS cho credentials và dữ liệu nhạy cảm.
- Kiểm tra TLS certificate của **host đích**, không chỉ host đầu.
- Không tự follow HTTPS→HTTP downgrade nếu security policy không cho phép.
- Xem HSTS/browser policies nhưng không dựa vào chúng cho mọi backend client.
- Kiểm tra DNS/IP đích ở **mỗi hop** nếu có nguy cơ SSRF.
- Giới hạn số redirects, thời gian, kích thước response và retries.

### 17.3. Kiểm tra credentials

- Không copy Authorization/API key sang origin mới vô điều kiện.
- Áp cookie scope **Domain, Path, Secure, SameSite**.
- Không nhầm same-site với same-origin.
- Dùng giao thức SSO/OAuth/OIDC phù hợp thay vì chia sẻ session bằng Location.
- Tách **Proxy-Authorization** khỏi **Authorization**.
- Không log hoặc gửi secrets qua query/fragment ngoài contract bảo mật.

### 17.4. Kiểm tra method và body

- Với 301/302, nhớ rằng client **có thể đổi POST thành GET**.
- Với 303, mục đích thường là **GET tài nguyên khác để xem kết quả**.
- Với 307/308, phải **giữ method nếu theo** và kiểm tra body có thể replay.
- Không chuyển POST/PUT/PATCH thành GET tùy tiện.
- Không giữ content-length/content-type cũ nếu request mới không có body.
- Dùng idempotency/transaction guards cho thao tác có side effects.

### 17.5. Kiểm tra môi trường và vận hành

- Trả Location theo **public scheme/host/path prefix**, không theo upstream nội bộ.
- Chỉ tin Forwarded/X-Forwarded-* từ proxies được cấu hình tin cậy.
- Kiểm tra CDN/browser cache và tác động của 301/308 tới rollback.
- Quan sát từng hop bằng curl hoặc HTTP client test, không chỉ response cuối.
- Kiểm tra nhiều client: browser navigation, Fetch, Java, mobile SDK, CLI.
- Có test riêng cho cross-origin, cross-site, HTTPS downgrade, TLS failure, cookie mất và redirect loop.

### 17.6. Một câu hỏi quyết định trước khi theo Location

~~~text
Response redirect có Location?
             |
             v
  Parse + resolve target hợp lệ?
           /        \
         Không       Có
         |            |
        Dừng          v
                  Scheme/host/port/IP
                   được phép không?
                    /         \
                  Không       Có
                   |           |
                  Dừng         v
                           TLS/security policy
                             phù hợp?
                             /      \
                           Không     Có
                             |        |
                            Dừng      v
                                Method/body replay
                                  có phù hợp?
                                  /       \
                                Không      Có
                                 |         |
                                Dừng       v
                                    Credentials hợp lệ
                                      cho origin mới?
                                       /       \
                                     Không     Có
                                       |       |
                                Không gửi     Follow
                                secret cũ     với request
                                              được xây lại
~~~

**Một client có thể theo redirect mà không có credentials**, nếu contract cho phép; câu hỏi cuối không phải yêu cầu luôn phải gửi credentials, mà là **chỉ gửi những credentials được phép cho đích mới**.

## 18. Bài tập thực hành có đáp án

Các bài tập sau tập trung vào **origin, scheme, authentication, body và security policy**. Các tên miền thuộc example.com/example.net là ví dụ minh họa; không cần thực sự kết nối tới các host để trả lời.

### Bài 1 — Cùng host, khác port

Client đang ở **https://api.example.com/orders** và nhận Location **https://api.example.com:8443/orders**. Có cùng origin không?

**Đáp án:** **Không.** Scheme và hostname giống nhau nhưng effective port khác (443 so với 8443). Phải áp chính sách cho origin mới, đặc biệt với credentials.

### Bài 2 — Cùng hostname, khác scheme

**https://shop.example.com/a** redirect tới **http://shop.example.com/b**. Có cùng origin không?

**Đáp án:** **Không.** Origin gồm scheme, host và effective port. HTTPS→HTTP còn là downgrade có nguy cơ làm mất bảo vệ TLS.

### Bài 3 — Cross-origin nhưng có thể same-site

So sánh **https://shop.example.com** và **https://auth.example.com**. Có cùng origin không? Có thể cùng site không?

**Đáp án:** **Khác origin** vì hostname khác. Trong mô hình schemeful site thông thường, chúng **có thể same-site** vì cùng scheme và registrable domain example.com. Cookie SameSite và CORS vì thế không dùng cùng một phép so.

### Bài 4 — Host thật sau @

URI **https://trusted.example@untrusted.example/path** có host thực là gì?

**Đáp án:** **untrusted.example**. **trusted.example** là userinfo. Không xác thực hostname qua prefix string.

### Bài 5 — Network-path reference

Client đang ở **https://shop.example.com/checkout** và nhận **Location: //accounts.example.net/login**. URL đích?

**Đáp án:** **https://accounts.example.net/login**. Nó kế thừa HTTPS nhưng đổi authority/hostname.

### Bài 6 — Relative Location

Base **https://shop.example.com/v1/orders/42**, Location **../43**. URI đích?

**Đáp án:** **https://shop.example.com/v1/43**. URI resolution merge path và loại dot segment; không nối chuỗi theo cảm giác.

### Bài 7 — Query-only Location

Base **https://example.com/search?q=java&page=1**, Location **?page=2**. Query cũ còn không?

**Đáp án:** Đích là **https://example.com/search?page=2**. Query mới thay query cũ; **q=java** không tự giữ lại.

### Bài 8 — HTTP→HTTPS có bảo vệ request đầu không?

Một client đã gửi POST chứa mật khẩu qua HTTP rồi nhận 301 trỏ HTTPS. Có thể nói toàn bộ flow từ đầu đã an toàn nhờ redirect không?

**Đáp án:** **Không.** Hop HTTP đầu không được TLS bảo vệ. Nên dùng HTTPS ngay từ đầu và HSTS khi phù hợp với browser.

### Bài 9 — HTTPS downgrade

GET HTTPS nhận **302 Location: http://...**. Có cần kiểm tra gì trước khi theo?

**Đáp án:** Có. Đây là **downgrade** sang HTTP, khác origin và có thể lộ dữ liệu. Client có thể từ chối hoặc áp chính sách HSTS/mixed-content; không được tự gửi credentials nhạy cảm sang kết nối không an toàn.

### Bài 10 — HSTS có thay thế redirect status không?

Server đã bật HSTS. Có thể kết luận mọi Java backend HTTP client tự nâng HTTP thành HTTPS giống browser không?

**Đáp án:** **Không.** HSTS là chính sách web platform/browser khi có state phù hợp; server-to-server HTTP clients không mặc định áp dụng cùng HSTS state. Cần cấu hình HTTPS và redirect policy ở client.

### Bài 11 — TLS certificate khi đổi host

HTTPS request tới **api.example.com** nhận 307 đến **uploads.example.net**. Chứng chỉ của api.example.com có đủ xác thực host mới không?

**Đáp án:** **Không.** Kết nối tới uploads.example.net cần TLS certificate/chain hợp lệ cho hostname đó. Không tắt certificate verification để theo redirect.

### Bài 12 — Authorization cross-origin

Request GET với Bearer token của **api.example.com** nhận 302 tới **other.example.net**. Có nên tự copy Authorization sang host mới không?

**Đáp án:** **Không.** Chỉ gửi credentials nếu có hợp đồng cấp quyền và chính sách origin rõ ràng. Tự copy có thể làm lộ bearer token.

### Bài 13 — Custom API key

Vì sao header **X-API-Key** cần được kiểm tra khi tự viết redirect handler, dù đã có logic xử lý Authorization?

**Đáp án:** Vì API key trong header tùy biến có thể không được HTTP client nhận biết như credentials chuẩn. Copy tất cả headers sang host mới vẫn làm lộ key.

### Bài 14 — Proxy-Authorization

Có đúng rằng **Proxy-Authorization** là token cần gửi tới origin mới sau redirect không?

**Đáp án:** **Không.** Proxy-Authorization phục vụ xác thực với proxy; origin Authorization là cơ chế khác. Phải phân biệt proxy-hop và origin authentication.

### Bài 15 — Cookie host-only

**shop.example.com** đặt cookie **session=...; Path=/; Secure; HttpOnly**, không có Domain. Sau redirect tới **accounts.example.net**, cookie có tự được gửi không?

**Đáp án:** **Không** theo phạm vi host-only thông thường. Nó thuộc shop.example.com, không tự chuyển sang accounts.example.net.

### Bài 16 — Domain cookie

Cookie được đặt hợp lệ với **Domain=example.com; Path=/; Secure**. Nó có thể được gửi tới **auth.example.com** không? Còn **auth.example.net**?

**Đáp án:** Có thể tới **auth.example.com** nếu các điều kiện cookie khác được đáp ứng; **không** tới auth.example.net chỉ vì tên giống nhau. Domain scope không vượt sang registrable domain khác.

### Bài 17 — Secure cookie và HTTP

Cookie có **Secure** được gắn với session đăng nhập. Location dẫn tới **http://shop.example.com/account**. Client có thể không gửi cookie vì sao?

**Đáp án:** Cookie Secure bị giới hạn theo secure transport context. Một redirect sang HTTP thông thường không đáp ứng chính sách đó; nên sửa URI đích dùng HTTPS, không gỡ Secure để tránh lỗi.

### Bài 18 — SameSite và CORS khác nhau

Hai URL có thể same-site nhưng cross-origin. Có chính xác khi nói **SameSite=Lax** quyết định toàn bộ quyền JavaScript fetch đọc response cross-origin không?

**Đáp án:** **Không.** SameSite liên quan cookie sending; CORS liên quan quyền truy cập response cross-origin của script. Hai lớp chính sách khác nhau và còn chịu các browser policies khác.

### Bài 19 — Set-Cookie trên response 303

Server trả **303 Location: /dashboard** cùng **Set-Cookie** hợp lệ. Client có thể dùng cookie mới ở GET tiếp theo không?

**Đáp án:** **Có thể**, nếu browser chấp nhận cookie và URI GET phù hợp các điều kiện Domain/Path/Secure/SameSite. Không mặc định cookie luôn được lưu và gửi.

### Bài 20 — Fetch credentials include

Một script dùng **credentials: "include"** và response 302 đổi origin. Có phải mọi cookie/Authorization của origin đầu đều được gửi nguyên sang origin mới không?

**Đáp án:** **Không.** Browser chọn cookies theo URL đích và chính sách; Fetch xử lý các authentication headers theo quy tắc cross-origin. Credentials mode không phải lệnh clone credentials.

### Bài 21 — CORS sau redirect

Browser mở trực tiếp **https://other.example.net/data** được, nhưng **fetch()** từ app.example.com qua một redirect tới đó bị lỗi CORS. Có mâu thuẫn không?

**Đáp án:** **Không.** Browser navigation khác script fetch. Fetch cần vượt qua redirect/CORS policy để JavaScript đọc response, kể cả khi URL đích truy cập được trong thanh địa chỉ.

### Bài 22 — Manual redirect trong Fetch

Trong browser, **fetch(..., {redirect:"manual"})** có bảo đảm script đọc được raw Location header không?

**Đáp án:** **Không.** Browser có thể trả response loại **opaqueredirect**, không cung cấp Location như một backend HTTP client được tắt auto-follow.

### Bài 23 — POST qua 302

Client POST một JSON tới host A, nhận 302 tới host B và client gửi GET. Việc POST đổi GET có nhất thiết vi phạm HTTP không?

**Đáp án:** **Không.** Với 301/302, user agent được phép chuyển POST thành GET để tương thích lịch sử. Nếu cần giữ POST, server nên dùng 307/308 theo tính lâu dài/tạm thời.

### Bài 24 — POST/Redirect/Get

Backend đã tạo đơn và muốn client xem trang biên nhận ở host khác bằng GET. 303 hay 307 nói rõ ý định hơn?

**Đáp án:** **303 See Other**. Nó chỉ tới resource để đọc kết quả. 307 sẽ giữ POST và có thể gửi lại body tới trang chỉ hỗ trợ GET.

### Bài 25 — 307 và body stream

POST upload một stream chỉ đọc được một lần nhận 307 Location tới host mới. Có chắc client theo redirect bằng cách gửi lại nguyên body không?

**Đáp án:** **Không.** 307 giữ method nếu follow, nhưng body có thể không replayable; client có thể dừng hoặc báo lỗi. Cần thiết kế nguồn dữ liệu/luồng upload phù hợp.

### Bài 26 — 308 và cache

308 trỏ sang một host khác lâu dài. Sau khi backend bỏ rule, một browser vẫn tiếp tục sang host mới. Nguyên nhân có thể là gì?

**Đáp án:** Permanent redirect có thể được browser/proxy/CDN cache hoặc ghi nhớ theo chính sách. Cần kiểm tra freshness, cache directives và migration rollback plan.

### Bài 27 — Public URL và upstream URL

Browser truy cập **https://shop.example.com/v1/checkout**, proxy chuyển **http://checkout-service:8080/checkout**, backend trả Location **http://checkout-service:8080/receipt**. Điều gì sai?

**Đáp án:** Backend lộ URI upstream nội bộ không phù hợp public contract, có thể không resolve được và hạ cấp từ HTTPS. Nên tạo Location từ public URL/prefix hoặc trusted proxy metadata.

### Bài 28 — Open redirect với //

Endpoint **/login?next=//untrusted.example.net/login** đưa nguyên next vào Location. Đây có chắc là path nội bộ không?

**Đáp án:** **Không.** Đây là network-path reference đổi hostname. Cần kiểm soát input/allowlist hoặc map từ đích logic tới URL an toàn.

### Bài 29 — SSRF một hop

Backend tự fetch một URL public, nhận 302 tới **http://127.0.0.1:8080/admin**. Chỉ đặt maxRedirects=5 có đủ chống SSRF không?

**Đáp án:** **Không.** Chỉ một hop tới IP loopback cũng có thể nguy hiểm. Cần kiểm tra Location, IP kết nối thực tế và policy ở **mỗi hop**, không chỉ URL đầu và số redirects.

### Bài 30 — Thiết kế API redirect cross-host

Một API upload tại **https://api.example.com/uploads** muốn tạm đưa POST body tới **https://uploads.example.net/receive**. Hãy đề xuất các bước tối thiểu để vừa đúng HTTP vừa tránh lộ dữ liệu.

**Đáp án:** Chỉ sử dụng **307 Temporary Redirect** khi thực sự cần giữ POST, cấu hình Location HTTPS thuộc allowlist, xác minh client hỗ trợ body replay, kiểm tra API đích nhận cùng media type/hợp đồng, **không tự gửi Authorization/API key của host đầu sang host mới**, cấp credentials riêng nếu cần, kiểm tra DNS/TLS/certificate, áp giới hạn redirects/timeouts và idempotency. Với upload lớn, cân nhắc cấp target trước khi gửi body hoặc dùng proxy forwarding nội bộ thay vì phát lại dữ liệu.

## 19. Tổng kết

~~~text
         Request đầu tiên
    scheme + host + port + path
    method + headers + body
               |
               v
       Response 301/302/303/
             307/308
          Location: ...
               |
               v
       Resolve URI reference
               |
               v
        Origin mới là gì?
               |
        +------+-------+
        |              |
     Same-origin    Cross-origin
        |              |
        |         Kiểm tra policy:
        |           scheme/host/port
        |           DNS/IP, TLS
        |           Authorization
        |           Cookie, CORS
        |           body replay
        |              |
        +------+-------+
               |
               v
     Còn ngân sách redirects?
               |
               v
      Xây REQUEST MỚI đúng:
       method / URI / body
       headers / credentials
               |
               v
       Response ở URI đích
       (không mặc định 200)
~~~

**Bảy nguyên tắc cần nhớ:**

1. **Một redirect sang host khác là một HTTP request mới**, có target, origin, kết nối và chính sách authentication riêng.
2. **Origin dựa trên scheme, host và effective port**; same-site không đồng nghĩa same-origin.
3. **HTTP→HTTPS không bảo vệ ngược hop HTTP đầu**, còn HTTPS→HTTP là downgrade cần được kiểm soát.
4. **Authorization, API keys và cookies không được copy vô điều kiện** sang host mới; dùng authentication/session/SSO có phạm vi tin cậy rõ ràng.
5. **301/302 có thể đổi POST→GET; 303 dùng xem kết quả; 307/308 giữ method nếu theo**, nhưng body replay còn phụ thuộc client.
6. **Location cần parse/resolve đúng và kiểm tra ở từng hop**, gồm userinfo, network-path, origin, DNS/IP, TLS, open redirect và SSRF.
7. **Cache, CORS, reverse proxy và HSTS có thể ảnh hưởng hành vi redirect**; phải kiểm tra cả chuỗi thay vì chỉ nhìn status đầu hoặc response cuối.

Một redirect đúng status nhưng sai origin hoặc credential policy vẫn có thể dẫn đến mất session, lỗi 401, CORS, gửi request body tới host không mong muốn hoặc rò rỉ token. Thiết kế đúng ngữ nghĩa HTTP nghĩa là **tách lựa chọn URI đích khỏi quyết định có được phép chuyển method, body và thông tin xác thực tới đó hay không**.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 3xx, Location, authentication, scheme và redirect semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, Vary, freshness và cache của redirect responses.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI components, authority, userinfo, reference resolution và fragment.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request/response syntax và Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): :scheme, :authority và HTTP/2 framing.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics qua QUIC.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS và chuyển hướng sang HTTPS.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): metadata qua reverse proxies.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): security considerations của bearer token.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization flow và redirect URI.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing và origin concepts trong web platform.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): redirect mode, credentials mode, CORS và method/body behavior.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookie Domain/Path/Secure nền tảng.
- [MDN — HTTP redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): so sánh redirect statuses và browser behavior.
- [MDN — SameSite cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie): Set-Cookie attributes và chính sách cookie của browser.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): Redirect.NEVER/NORMAL/ALWAYS.
- [Java SE 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): URI resolution trong Java.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): phát status 3xx và Location.
- [curl manual](https://curl.se/docs/manpage.html): --location, --proto-redir, --location-trusted, --verbose và giới hạn redirects.









