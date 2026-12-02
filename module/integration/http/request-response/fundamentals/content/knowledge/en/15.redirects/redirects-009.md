# Chuyển hướng do máy chủ, gateway và chính sách bắt buộc HTTPS

Giả sử người dùng gõ địa chỉ **http://app.example.com/account** vào trình duyệt. Trang cuối cùng hiển thị ở **https://app.example.com/account**. Bạn nhìn thanh địa chỉ thấy biểu tượng kết nối an toàn, nhưng có ít nhất ba cách khác nhau để hành trình đó diễn ra:

~~~text
Trường hợp A — Web server trả HTTP redirect
Client  -- GET http://app.example.com/account --> Web server
Client <-- 308 Location: https://app.example.com/account
Client  == GET https://app.example.com/account => HTTPS server
Client <== 200 OK

Trường hợp B — Gateway/CDN trả HTTP redirect
Client  -- GET http://app.example.com/account --> Edge gateway
Client <-- 301 Location: https://app.example.com/account
Client  == GET https://app.example.com/account => Edge gateway
Gateway -- forward nội bộ --> Application
Client <== 200 OK

Trường hợp C — Browser đã biết HSTS
Browser nhận/gõ http://app.example.com/account
Browser áp chính sách HSTS trước request mạng
Browser == GET https://app.example.com/account => HTTPS server
Browser <== 200 OK
(Có thể không tồn tại HTTP 301/308 nào trên đường truyền)
~~~

Ba trường hợp cho **cùng URL đích nhìn thấy được**, nhưng **nguồn quyết định, số lượt HTTP, thời điểm áp dụng HTTPS và nơi sửa lỗi** rất khác nhau. Nếu backend trả redirect dựa trên việc nó nhìn thấy HTTP từ reverse proxy, trong khi browser đã truy cập HTTPS, một lỗi **redirect loop** có thể xuất hiện. Nếu HTTP→HTTPS được thực hiện sau khi client gửi POST chứa mật khẩu qua HTTP, việc chuyển sang HTTPS **không thể bảo vệ ngược request đầu tiên**.

Bài học **“Chuyển hướng do máy chủ, gateway và chính sách bắt buộc HTTPS”** thuộc chương **Chuyển hướng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Nội dung kết nối hành trình HTTP request-response từ **URL, method, status code, header, body, phiên bản giao thức và kết nối** tới các trường hợp **redirect, cache, content negotiation và lỗi truyền tải** nhằm giao tiếp client-server đúng ngữ nghĩa.

**Sau bài học, bạn có thể:**

- Phân biệt redirect do **application server, web server, gateway, reverse proxy, CDN** với việc browser tự nâng cấp URL do **HSTS**.
- Đọc đúng **301/302/303/307/308** và **Location**, kể cả tác động lên POST/PUT/PATCH cùng request body.
- Xác định **đúng tầng chịu trách nhiệm HTTPS enforcement**, tránh nhiều tầng áp các quy tắc mâu thuẫn.
- Hiểu **TLS termination**, **Forwarded/X-Forwarded-Proto** và ranh giới tin cậy của proxy metadata.
- Triển khai, kiểm thử và vận hành **HTTP→HTTPS redirect** cùng **Strict-Transport-Security** theo lộ trình an toàn.
- Nhận diện **cache lâu dài, canonical host/path, redirect loop, open redirect, host-header injection**, lỗi chứng chỉ và khác biệt giữa HTTP/1.1–HTTP/3.
- Phân tích thực tế bằng **curl, Java HttpClient, Spring MVC**, ví dụ cấu hình reverse proxy và các bảng sự cố.

## 1. HTTP redirect là gì và ai có thể tạo nó?

**HTTP redirect** là response có status thích hợp trong nhóm 3xx, thường kèm trường **Location** chứa URI reference mà client có thể dùng cho request mới. Ví dụ:

~~~http
GET /docs HTTP/1.1
Host: app.example.com
~~~

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.com/docs
Content-Length: 0
~~~

Client có thể tạo request tiếp theo:

~~~http
GET /docs HTTP/1.1
Host: app.example.com
~~~

**Request cuối có thể trông giống request đầu ở HTTP/1.1 request line**, nhưng kết nối đích đã chuyển từ **HTTP** sang **HTTPS/TLS**, theo scheme trong Location. Nếu request mới sử dụng HTTP/2 hoặc HTTP/3, representation trên wire khác nhưng method, target và status vẫn tuân cùng HTTP semantics.

### 1.1. Nguồn tạo redirect

| Nguồn | Ví dụ tác nhân | Vì sao phát redirect? |
|---|---|---|
| **Application server** | Spring MVC / framework web | URI nghiệp vụ đổi, POST/Redirect/GET, authentication flow |
| **Origin web server** | NGINX, Apache HTTP Server | Ép HTTPS, chuyển canonical host, canonical path |
| **Ingress / API gateway** | Kubernetes ingress, reverse proxy, API gateway | Chính sách tập trung cho scheme, hostname, bảo trì/migration |
| **CDN / edge** | CDN redirect rules, edge functions | Chuyển người dùng trước khi tới origin, tối ưu routing/chính sách |
| **Identity provider** | SSO/OIDC server | Đưa user về callback hoặc tới trang đăng nhập |
| **Browser HSTS processing** | Browser đã có HSTS state | Nâng cấp URL HTTP thành HTTPS **trước khi gửi HTTP request**; không nhất thiết có response 3xx từ mạng |

Không thể kết luận “backend Java đã trả 301” chỉ vì browser cho thấy URL cuối là HTTPS. Response có thể do CDN/gateway tạo ra hoặc browser đã áp dụng HSTS trước khi chạm origin.

### 1.2. Redirect khác rewrite và proxy forwarding

~~~text
Redirect (client-visible):
  Browser GET /old
      -> HTTP 301 Location: /new
  Browser GET /new
      -> HTTP 200

Internal rewrite (client có thể không biết):
  Browser GET /old
      -> Web server map nội bộ tới handler /new
      <- HTTP 200
  Browser không cần GET /new lần hai

Reverse proxy forwarding:
  Browser GET https://app.example.com/orders
      -> Gateway forward http://orders-service:8080/orders
      <- Gateway chuyển response từ service về browser
  Host nội bộ có thể không xuất hiện trong Location
~~~

**Rewrite/forward** có thể thay route hoặc upstream mà không tạo thêm browser request. **HTTP redirect** gửi quyết định sang client: client thấy **3xx + Location** và có thể mở **kết nối mới**.

### 1.3. HSTS upgrade không phải HTTP redirect response chuẩn từ origin

Khi browser biết chính sách HSTS cho hostname, URL gốc dùng HTTP có thể được nâng sang HTTPS ngay tại browser. Công cụ DevTools của một số browser đôi khi biểu diễn việc này như **307 Internal Redirect**. Dòng đó là một cách **trình bày sự kiện nội bộ**, không chứng minh server đã gửi response HTTP **307 Temporary Redirect** trên mạng.

Phân biệt:

~~~text
Server 307:
  Có HTTP request đến server tương ứng
  Có response 307 thật với Location trên mạng
  Có thể được quan sát ở origin/gateway logs

Browser HSTS internal upgrade:
  Browser đổi target URL trước khi tạo HTTP request mạng
  Có thể không có HTTP request tới cổng 80
  Không có nghĩa origin đã phát status 307
~~~

### 1.4. Response cuối không nói đủ nguồn chuyển hướng

~~~text
Final URL:    https://app.example.com/account
Final status: 200 OK
~~~

Thông tin trên **chưa đủ** để trả lời redirect do Spring, NGINX, CDN hay HSTS. Cần xem **từng hop, status, raw Location, network timing, cache và log của các tầng**.

## 2. Hành trình HTTP→HTTPS nhìn từ mạng

### 2.1. Lần đầu không có HSTS

Giả sử browser chưa có HSTS state/preload cho host và người dùng nhập **http://app.example.com/**:

~~~text
Browser                         Edge / Origin
   |                                  |
   | TCP tới cổng HTTP, ví dụ 80      |
   |--------------------------------->|
   | GET / HTTP/1.1                   |
   | Host: app.example.com            |
   |--------------------------------->|
   |                                  |
   | 308 Permanent Redirect           |
   | Location: https://app.example.com/|
   |<---------------------------------|
   |                                  |
   | DNS (nếu cần) + TCP/TLS / QUIC   |
   |=================================>|
   | GET / qua HTTPS                  |
   |=================================>|
   |                                  |
   | 200 OK                           |
   | Strict-Transport-Security: ...   |
   |<=================================|
~~~

**Điểm cần nhớ:** Response redirect trên HTTP không làm request ban đầu trở thành bí mật hoặc toàn vẹn. Nếu request đầu đã mang **Authorization, Cookie không có Secure, body chứa dữ liệu cá nhân**, những dữ liệu đó có thể đã đi qua một chặng không TLS.

### 2.2. Những lượt truy cập sau khi browser đã nhớ HSTS

~~~text
Browser URL đầu vào:
  http://app.example.com/
          |
          | HSTS policy đã có hiệu lực
          v
Browser nâng thành:
  https://app.example.com/
          |
          | Kết nối TLS/HTTPS trực tiếp
          v
HTTP 200 / redirect tiếp theo trên HTTPS
~~~

Không bắt buộc có request nào tới cổng HTTP trong lượt này. Tuy nhiên, browser có thể còn trải qua redirect **khác** ở tầng ứng dụng trên HTTPS, ví dụ **/old → /new**.

### 2.3. Đổi giao thức cũng đổi origin

Origin đối với URL HTTP(S) được xác định bởi **(scheme, hostname, effective port)**.

| URL A | URL B | Cùng origin? |
|---|---|---|
| http://app.example.com/a | https://app.example.com/a | **Không** |
| https://app.example.com/a | https://app.example.com:443/b | Có |
| https://app.example.com/a | https://app.example.com:8443/b | **Không** |
| https://app.example.com/a | https://www.example.com/a | **Không** |

Nâng HTTP→HTTPS không chỉ đổi chữ **http** thành **https**. Cookie **Secure**, CORS, mixed-content restrictions, authentication policies, certificate validation và connection pooling có thể cho kết quả khác.

### 2.4. Redirect HTTPS không đảm bảo response cuối là 200

~~~text
http://app.example.com/private
    -> 308 https://app.example.com/private
https://app.example.com/private
    -> 401 Unauthorized
~~~

Đây có thể là chuỗi hợp lệ: redirect đầu chuyển sang HTTPS, sau đó ứng dụng yêu cầu authentication. **Đừng sửa 401 bằng cách bỏ yêu cầu TLS hoặc tự sao chép credentials thiếu kiểm soát.**

## 3. Chọn HTTP status để ép HTTPS: 301, 302, 307 hay 308?

Một chính sách **HTTP→HTTPS** thường có ý định **thay URL lâu dài**, nhưng cần xem HTTP method của request. Trong các ứng dụng GET thông thường, 301 và 308 thường dẫn tới URL cuối giống nhau. Với **POST, PUT, PATCH** và nội dung request, sự khác biệt có thể quan trọng.

| Mã | Mô tả | Bảo toàn method khi theo? | Ý nghĩa lâu dài? | Khi nào cân nhắc |
|---|---|---|---|---|
| **301 Moved Permanently** | URI nguồn chuyển lâu dài | POST **có thể** đổi thành GET | Có | URL trang tài liệu chủ yếu GET |
| **302 Found** | Đích tạm thời | POST **có thể** đổi thành GET | Không | Chuyển tạm, không muốn công bố thay URI lâu dài |
| **303 See Other** | Xem tài nguyên khác lấy phản hồi gián tiếp | Chủ đích là retrieval GET/HEAD | Không phải “thay URI” đơn thuần | Sau POST đã xử lý, muốn GET kết quả |
| **307 Temporary Redirect** | URI tạm thời, giữ method | **Có** | Không | Chuyển request tạm thời, phải giữ POST/PUT/PATCH |
| **308 Permanent Redirect** | URI mới lâu dài, giữ method | **Có** | Có | Chuyển endpoint API lâu dài, giữ method |

### 3.1. 301 có thể làm POST chuyển sang GET

~~~http
POST /api/payments HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"amount":100000}
~~~

Server trả:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://api.example.com/api/payments
~~~

Theo quy tắc tương thích lịch sử, user agent **được phép** chuyển POST thành GET khi theo 301. Endpoint HTTPS chỉ hỗ trợ POST có thể trả **405 Method Not Allowed**:

~~~text
POST http://api.example.com/api/payments
   -> 301 Location HTTPS
GET https://api.example.com/api/payments
   -> 405 Allow: POST
~~~

**Không phải tất cả clients nhất thiết đổi POST thành GET**, nhưng điều đó đủ để 301 không phải lựa chọn rõ ràng nếu contract yêu cầu chuyển nguyên thao tác ghi.

### 3.2. 308 bảo đảm không đổi method, nhưng body có thể không replay

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.com/api/payments
~~~

Nếu client theo 308, nó **không được tự chuyển POST thành GET**. Tuy nhiên:

- Body có thể được tạo từ stream không rewind được.
- Client có thể từ chối follow nếu phải chuyển credentials/dữ liệu tới origin ngoài chính sách.
- Client có thể hết giới hạn redirects hoặc timeout.
- Không có bảo đảm endpoint cũ chưa thực hiện side effect.
- **Idempotency** của giao dịch vẫn phải được backend thiết kế riêng.

Vì vậy, **308 giải quyết lựa chọn method trong redirect**, không tự giải quyết mọi vấn đề upload/retry hoặc an toàn nghiệp vụ.

### 3.3. HTTP→HTTPS redirect sau khi POST tới HTTP là quá muộn để bảo vệ body đầu tiên

~~~text
Client POST http://example.com/login
   Body: username/password
            |
            | HTTP không được TLS bảo vệ
            v
Server trả 308 Location HTTPS
            |
            v
Client POST https://example.com/login
~~~

Request đầu đã mang thông tin nhạy cảm trên HTTP. **308 không thể mã hóa hoặc thu hồi những bytes đã gửi**. Thiết kế an toàn cần:

1. Form/API endpoint bắt đầu bằng **HTTPS URL**.
2. Cookie xác thực có **Secure** và các thuộc tính phù hợp.
3. Dùng HSTS cho browser sau khi HTTPS vận hành ổn định.
4. Không cung cấp luồng đặt mật khẩu/thanh toán hoạt động bình thường qua HTTP.
5. Có thể xử lý HTTP requests nhạy cảm theo chính sách từ chối/phòng ngừa phù hợp thay vì tin redirect là đủ.

### 3.4. Vì sao 303 không phải mã mặc định để ép HTTPS?

**303 See Other** thích hợp khi server đã xử lý một thao tác và muốn client **đọc một resource khác** bằng GET/HEAD; ví dụ Post/Redirect/Get.

Nếu server chưa xử lý một POST và chỉ muốn chuyển **chính POST** sang endpoint HTTPS, 303 không bảo toàn method. Với GET thông thường, có thể tới đúng trang đích, nhưng ngữ nghĩa “xem resource khác” không diễn đạt đầy đủ việc URI HTTP được thay bằng HTTPS.

### 3.5. 307 và 308 khác về tính lâu dài

~~~text
307: https://site.example.com/temp-processor
     Vị trí tạm thời; tiếp tục dùng URI ban đầu về sau.

308: https://site.example.com/new-canonical-uri
     Địa chỉ thay thế lâu dài; clients/caches có thể ghi nhớ.
~~~

Việc ép HTTPS lâu dài thường hướng tới **301 hoặc 308** tùy contract về method, nhưng trước khi dùng 308 rộng rãi cần kiểm thử client cũ, caching/rollback và policy của môi trường.

### 3.6. HEAD/GET và nội dung response

HEAD có ngữ nghĩa riêng: client yêu cầu headers mà không cần representation body. Các redirects vẫn phải được xử lý theo status và client policy. Không áp quy tắc POST→GET của 301/302 một cách vô điều kiện cho **mọi method**.

## 4. Chọn tầng chịu trách nhiệm HTTPS enforcement

Một kiến trúc nhiều lớp thường gồm:

~~~text
                      Internet
                         |
                         v
                    CDN / WAF
                         |
                         v
                  Load Balancer
                         |
                         v
                  Ingress / Gateway
                         |
                         v
                  Application Server
                         |
                         v
                       Data
~~~

Mỗi tầng **có thể** được cấu hình chuyển HTTP sang HTTPS, canonical hostname, hoặc redirect path. Nhưng **không có nghĩa càng nhiều tầng redirect càng tốt**.

### 4.1. Ưu tiên một nơi quyết định scheme public

Một nguyên tắc vận hành:

> Chọn **một tầng chính chịu trách nhiệm redirect HTTP→HTTPS từ public edge**, còn những tầng phía sau hiểu đúng public scheme và không tự lặp lại chính sách đó theo kết nối HTTP nội bộ.

Ví dụ:

~~~text
HTTP  :80 ---> Edge 308 HTTPS URL
HTTPS :443 ==> Edge TLS termination ==> Backend HTTP nội bộ
                                            |
                                            +-- 200 / 401 / nghiệp vụ
                                            +-- không 308 về cùng HTTPS URL
~~~

Điều này giúp tránh redirect loop và giảm số lần round trip.

### 4.2. Web server trực tiếp public

Khi NGINX/Apache là public entry point:

~~~text
Browser HTTP -> Web server :80 -> 301/308 Location HTTPS
Browser HTTPS -> Web server :443 -> nội dung hoặc proxy backend
~~~

Web server có thể làm nơi thống nhất canonical hostname, scheme và paths. Ứng dụng backend không cần phát HTTP→HTTPS redirect lần nữa nếu đã đặt sau TLS termination được kiểm soát.

### 4.3. CDN/WAF ở edge

~~~text
Browser HTTP -> CDN edge -> 308 HTTPS
Browser HTTPS -> CDN edge -> origin via HTTPS hoặc HTTP nội bộ được phép
~~~

Edge có thể chặn request HTTP trước khi gửi đến origin, nhưng **đường edge→origin** vẫn cần chính sách bảo mật riêng. Đừng nói “người dùng truy cập HTTPS nên toàn bộ mọi hop đều có TLS” nếu CDN đang kết nối HTTP tới origin.

Một policy dạng **Flexible TLS** (browser→edge HTTPS, edge→origin HTTP) có thể làm backend hiểu nhầm scheme, gây vòng lặp nếu backend ép HTTPS dựa trên kết nối nhận được. Các tên/chế độ cụ thể phụ thuộc nhà cung cấp, nhưng nguyên nhân là **thiếu thống nhất về public scheme và TLS termination**.

### 4.4. Ingress/Kubernetes/API gateway

Trong nền tảng triển khai hiện đại, ingress hoặc API gateway có thể:

- Redirect HTTP→HTTPS trước khi forward tới service.
- Quản lý TLS certificates/public hostnames.
- Xác định canonical path/prefix.
- Đưa metadata public scheme/host cho backend.
- Giới hạn redirects hoặc chính sách truy cập.

Tính năng và cấu hình phụ thuộc controller/vendor/version; **không có một annotation ingress chung chuẩn cho mọi ingress controller**. Cần đọc tài liệu chính xác của sản phẩm đang triển khai.

### 4.5. Redirect do application server

Một ứng dụng có thể tự trả:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.com/new
~~~

Đây là lựa chọn hợp lệ khi application **biết chắc public base URL** và chịu trách nhiệm chuyển hướng. Nhưng nếu nó chỉ biết **http://app-internal:8080**, không được lấy hostname/scheme nội bộ để tạo Location cho browser.

### 4.6. Chính sách redirect khác nhau theo endpoint

| Loại endpoint | Chính sách nên suy nghĩ |
|---|---|
| Trang tài liệu GET | Có thể 301/308 tới HTTPS canonical URL |
| Form đăng nhập | Hiển thị/gửi form qua HTTPS ngay từ đầu; cookie Secure/HSTS |
| API POST thanh toán | Không dựa vào redirect HTTP để bảo vệ payload; client phải dùng HTTPS |
| Upload stream lớn | Cấp HTTPS đích trước khi gửi, tránh redirect muộn và replay nhiều GB |
| Health check nội bộ | Phân biệt HTTP internal health và public browser policy |
| API gateway behind CDN | Xác định chính xác public scheme và TLS termination |
| OAuth/OIDC callback | HTTPS, redirect URI đã đăng ký và session/CSRF validation |

### 4.7. Không tạo nhiều redirects không cần thiết

Chain dài:

~~~text
http://www.example.com/docs
 -> 301 https://www.example.com/docs
 -> 301 https://example.com/docs
 -> 302 https://example.com/docs/
 -> 200
~~~

Nếu có thể công bố một URI canonical, edge có thể giảm hops:

~~~text
http://www.example.com/docs
 -> 308 https://example.com/docs/
 -> 200
~~~

Tuy nhiên, cần xác minh **request method, path/query preservation, fragments, cookies, cache**, và không tối ưu số hops bằng cách tạo Location sai.

## 5. Location: xác định URI đích đúng khi ép HTTPS

**Location là một URI reference** có thể là absolute URI hoặc relative reference. Client resolve Location theo **target URI của request đã nhận response**, không phải theo đường dẫn nội bộ của web server.

Giả sử request public ban đầu:

~~~text
http://shop.example.com:80/v1/orders/42?view=full
~~~

| Location | URI đích sau resolution | Đã chuyển sang HTTPS? |
|---|---|---|
| **https://shop.example.com/v1/orders/42?view=full** | Đúng URI đã ghi | Có |
| **/v1/orders/42** | http://shop.example.com/v1/orders/42 | **Không** |
| **//shop.example.com/v1/orders/42** | http://shop.example.com/v1/orders/42 | **Không**: kế thừa scheme HTTP |
| **https://shop.example.com:443/v1/orders/42** | HTTPS với port 443 | Có |
| **../43** | http://shop.example.com/v1/43 | **Không** |
| **?view=summary** | http://shop.example.com/v1/orders/42?view=summary | **Không** |
| **https://www.example.com/docs** | HTTPS host khác | Có; host cũng đổi |

### 5.1. Relative Location không tự đổi HTTP thành HTTPS

~~~http
HTTP/1.1 301 Moved Permanently
Location: /docs
~~~

Nếu request gốc dùng **http://example.com/old**, Location **/docs** resolve thành **http://example.com/docs**.

Để ép HTTPS từ một request HTTP, Location thường cần **absolute HTTPS URL** hoặc cơ chế được client hiểu là nâng cấp URL (ví dụ HSTS đã áp dụng **trước** khi gửi request).

Nếu request ban đầu **đã dùng HTTPS**, root-relative Location **/docs** thường giữ HTTPS và authority public: cách này hữu ích khi chuyển path mà không đổi origin.

### 5.2. Hai dấu slash đầu đổi authority nhưng vẫn kế thừa scheme

~~~http
Location: //www.example.com/docs
~~~

Với base **http://example.com/old**, URI đích vẫn dùng **http://www.example.com/docs**. Không dùng **//host/path** như giải pháp ép HTTPS khi base có thể là HTTP.

### 5.3. Khi canonical hostname cũng đổi

Một chính sách có thể yêu cầu mọi URL về **https://example.com** thay cho **http://www.example.com**:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://example.com/docs?lang=vi
~~~

Server hoặc gateway cần xây target bằng host **được cấu hình hợp lệ**, thay vì phản chiếu Host header từ input không tin cậy. Query có thể cần được giữ theo contract, nhưng không nên copy dữ liệu nhạy cảm vô điều kiện.

### 5.4. Query string và fragment

~~~text
Request public:
  http://example.com/search?q=java&page=2

Redirect đúng giữ query:
  Location: https://example.com/search?q=java&page=2
~~~

Nếu Location bỏ query, server/app có thể làm mất tham số người dùng cần. Nếu query chứa token, redirect sang host khác có thể làm lộ thông tin; cần **phân loại tham số và chính sách URL**.

Fragment như **#intro** không được gửi trong HTTP request target. Theo HTTP redirect semantics, nếu Location không có fragment, user agent xử lý nó như thể đã kế thừa fragment từ URI reference ban đầu, nếu có:

~~~text
http://example.com/docs#intro
 -> 308 Location: https://example.com/docs
 -> https://example.com/docs#intro
~~~

Nếu Location có fragment tường minh như **#new** hoặc **#** rỗng, không kế thừa fragment cũ. Khi chuyển host, đừng để dữ liệu bí mật trong fragment vì script tại trang đích có thể đọc nó.

### 5.5. Không dùng string replacement để đổi scheme

Một kỹ thuật thiếu an toàn:

~~~text
location = requestUrl.replace("http", "https")
~~~

có thể thay sai những chuỗi trong path/query, không xử lý port/canonical host chuẩn và dễ tạo URL không hợp lệ. Hãy dùng URL/URI parser hoặc public base URL được cấu hình, xây target theo từng component, rồi serialise/escape đúng chuẩn.

## 6. TLS termination, Forwarded headers và vòng lặp HTTPS

Đây là lỗi thường thấy nhất khi ứng dụng đứng sau proxy:

~~~text
Browser
   |
   | HTTPS https://app.example.com/account
   v
Load balancer (TLS termination)
   |
   | HTTP http://app-service:8080/account
   v
Backend
   |
   | Backend thấy connection scheme "http"
   | 308 Location: https://app.example.com/account
   v
Browser quay lại CÙNG public HTTPS URL
   |
   +----> lặp lại
~~~

Nguyên nhân không phải 308 sai cú pháp; **backend nhầm scheme của kết nối upstream với scheme public của user**.

### 6.1. Hai lớp scheme phải được nhận diện riêng

| Scheme | Ví dụ | Vai trò |
|---|---|---|
| **Public request scheme** | https://app.example.com/account | Scheme mà client dùng khi tiếp cận edge |
| **Upstream connection scheme** | http://app-service:8080/account | Scheme giữa proxy và backend |

Hai scheme có thể khác nhau khi TLS terminate tại load balancer. Backend không được kết luận cần redirect HTTPS chỉ vì request upstream là HTTP, nếu public request đã dùng HTTPS.

### 6.2. Forwarded theo RFC 7239

Gateway có thể truyền:

~~~http
Forwarded: for=192.0.2.42;proto=https;host=app.example.com
~~~

Các thông tin tương đương thường có trong những header phi chuẩn nhưng phổ biến:

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.com
X-Forwarded-Port: 443
X-Forwarded-Prefix: /v1
~~~

Chúng giúp ứng dụng tái dựng public scheme/host/path prefix khi có **một proxy đáng tin**.

### 6.3. Trust boundary của Forwarded headers

Các header này **có thể bị giả mạo** nếu một client bên ngoài gửi trực tiếp và gateway chuyển tiếp không kiểm soát:

~~~http
GET /login HTTP/1.1
Host: app.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
~~~

Nếu backend tin toàn bộ, nó có thể:

- Bỏ qua HTTPS enforcement khi request thực sự không an toàn.
- Tạo **Location: https://attacker.example/** hoặc link callback sai.
- Đặt cookie với thuộc tính không phù hợp.
- Ghi log sai scheme/host và che dấu root cause.

**Biện pháp:** Edge phải **xóa hoặc ghi đè** các proxy headers được gửi từ vùng không tin cậy, chỉ cho phép trusted hops, và backend chỉ đọc metadata của proxy được ủy quyền.

### 6.4. Đừng tin mọi Host

Không nên xây absolute redirect theo:

~~~text
Location = "https://" + incomingHostHeader + requestPath
~~~

nếu Host chưa được xác thực. Attacker có thể đưa Host tùy ý để gây **open redirect/host-header injection**. Dùng **allowlist public hostnames** hoặc một host canonical cố định.

### 6.5. Prefix rewrite có thể tạo Location sai

~~~text
Public URL:
  https://app.example.com/v1/checkout

Upstream URL:
  http://checkout-service:8080/checkout
~~~

Backend trả:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123
~~~

Client resolve thành **https://app.example.com/orders/123**, có thể sai vì thiếu **/v1**. Nếu public API chỉ có prefix /v1, cần Location **/v1/orders/123** hoặc URI public phù hợp.

### 6.6. Xác định tầng phát redirect để sửa đúng nơi

Một trace có thể cho thấy:

~~~text
GET http://app.example.com/old
   -> 301 https://www.app.example.com/old   [CDN]
GET https://www.app.example.com/old
   -> 308 https://app.example.com/old       [Gateway]
GET https://app.example.com/old
   -> 302 /new                              [Application]
GET https://app.example.com/new
   -> 200
~~~

Đừng tự kết luận mọi status đến từ backend. Hãy đối chiếu **request IDs, edge logs, gateway logs, app logs, response headers và route config** để xác định chủ thể của mỗi hop.

### 6.7. Internal HTTP có được phép không?

Việc dùng HTTP giữa gateway và backend là một **quyết định kiến trúc bảo mật**, không phải kết quả mặc định của HTTPS public. Tùy môi trường, có thể yêu cầu **TLS end-to-end**, mTLS trong service mesh hoặc encrypted private network.

**HTTPS public không tự chứng minh mọi hop nội bộ được mã hóa.** Ngược lại, một upstream HTTP được phép theo thiết kế không nên khiến backend redirect browser về HTTPS lặp mãi.

### 6.8. Phối hợp health checks và HTTPS enforcement

Một load balancer có thể gọi health check qua HTTP nội bộ. Nếu application trả 308 cho mọi request HTTP và health check đòi 200, hệ thống có thể bị đánh dấu unhealthy.

Giải pháp có thể là:

- Để HTTPS enforcement tại edge, không ở app health route nội bộ.
- Cấu hình health endpoint/port chuyên dụng theo chính sách.
- Nếu dùng HTTPS health check, cấu hình certificates và target phù hợp.

Không cần tắt toàn bộ HTTPS enforcement chỉ vì health check đang sai; hãy phân biệt **public user traffic** và **internal monitoring traffic**.

## 7. Strict-Transport-Security (HSTS): chính sách bắt buộc HTTPS từ phía browser

**HTTP Strict Transport Security (HSTS)** được mô tả trong RFC 6797. Một HTTPS site có thể gửi response header:

~~~http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
~~~

Khi browser hỗ trợ HSTS nhận được header hợp lệ qua **HTTPS an toàn**, nó lưu chính sách cho hostname và nâng cấp các lần truy cập HTTP tương ứng thành HTTPS trong thời gian hiệu lực.

### 7.1. Quy trình thiết lập HSTS

~~~text
Lần truy cập đầu qua HTTPS hợp lệ
   |
   v
HTTPS response:
  Strict-Transport-Security: max-age=31536000
   |
   v
Browser lưu HSTS policy cho host
   |
   v
Lần sau người dùng thử mở http://host/path
   |
   v
Browser đổi thành https://host/path trước network request
   |
   v
Thiết lập TLS và gửi request HTTPS
~~~

**HSTS không phải một server-side 301/308 response cho request HTTP ở lần sau.** Browser tự áp chính sách. Một số DevTools có thể hiển thị 307 Internal Redirect để biểu diễn sự nâng cấp này, nhưng không cần có 307 trên mạng.

### 7.2. max-age và thời gian hiệu lực

~~~http
Strict-Transport-Security: max-age=300
~~~

Yêu cầu ghi nhớ chính sách trong khoảng **300 giây** theo quy tắc áp dụng. Một response HTTPS hợp lệ sau đó có thể làm mới khoảng thời gian HSTS nếu gửi lại header.

~~~http
Strict-Transport-Security: max-age=31536000
~~~

Thời hạn này tương đương khoảng một năm theo số giây khai báo. **Không nên đặt max-age rất lớn ngay khi thử nghiệm một hệ thống còn lỗi HTTPS**.

### 7.3. includeSubDomains

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Nếu một browser lưu chính sách trên **example.com** với **includeSubDomains**, các tên miền con như **api.example.com**, **legacy.example.com**, **files.example.com** có thể bị yêu cầu HTTPS theo phạm vi chính sách.

**Rủi ro rollout:** Một subdomain cũ chỉ hoạt động qua HTTP hoặc có TLS certificate sai có thể trở nên không truy cập được theo browser policy. Trước khi dùng includeSubDomains phải kiểm kê subdomains và khắc phục dịch vụ tương ứng.

### 7.4. preload: giải quyết vấn đề lần truy cập đầu trong phạm vi hỗ trợ

Một số browser có **HSTS preload list** tích hợp để áp chính sách ngay cả trước khi user từng nhận HSTS header từ website.

~~~http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
~~~

Ví dụ trên minh họa cấu hình thường dùng để **đề nghị preload**, nhưng **chỉ thêm token preload vào header không tự ghi website vào preload list**. Cần đáp ứng yêu cầu và thực hiện quy trình submission do chương trình preload/browser vendor quy định; quyết định, thời gian phân phối và rollback phụ thuộc nền tảng.

**Preload không chỉ là một tính năng tối ưu tốc độ**: một khi chính sách được phân phối, việc thu hồi có thể mất thời gian và tác động tới mọi subdomains. Chỉ triển khai sau khi đã đảm bảo HTTPS toàn bộ phạm vi.

### 7.5. HSTS header trên HTTP bị bỏ qua

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://example.com/
Strict-Transport-Security: max-age=31536000
~~~

Nếu response trên thực sự nhận qua **HTTP không an toàn**, browser HSTS-conforming **không tin nó để cài chính sách HSTS**. Kẻ tấn công trên đường truyền HTTP có thể giả mạo header.

HSTS nên được gửi qua **HTTPS hợp lệ**, ví dụ trên trang HTTPS cuối hoặc các response HTTPS liên quan:

~~~http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
Content-Type: text/html; charset=utf-8
~~~

### 7.6. HSTS không bảo vệ hoàn toàn lần đầu nếu chưa preload

Không có HSTS state/preload, một user gõ HTTP có thể vẫn gửi request HTTP đầu tiên rồi mới nhận 301/308. Một attacker trên đường truyền không an toàn có thể can thiệp vào HTTP response trước khi HTTPS được sử dụng.

HSTS giúp giảm rủi ro **ở những lần truy cập sau khi state có hiệu lực**, hoặc ngay lần đầu trong phạm vi preload được hỗ trợ. Nó không thể vá một HTTPS configuration có certificate không hợp lệ hay server bị xâm nhập.

### 7.7. max-age=0 và thu hồi chính sách

~~~http
Strict-Transport-Security: max-age=0
~~~

Khi được nhận hợp lệ qua HTTPS, giá trị này yêu cầu browser xóa chính sách HSTS động cho hostname đó theo chuẩn. **Nó không bảo đảm xóa lập tức một entry đã được preload vào browser**, và chính sách HSTS của parent domain với includeSubDomains có thể vẫn áp dụng.

Đừng coi **max-age=0** là một nút “rollback tức thời mọi trình duyệt”.

### 7.8. HSTS xử lý port

Khi một URI dùng scheme HTTP:

~~~text
http://example.com/path
~~~

browser áp HSTS thường đổi thành:

~~~text
https://example.com/path
~~~

Với HTTP URL có **port 80 tường minh**, chính sách chuyển đổi sang **443** khi nâng cấp theo HSTS. Với **port không phải 80**, port có thể được giữ khi scheme đổi sang HTTPS theo quy tắc HSTS.

~~~text
http://example.com:8080/path
 -> https://example.com:8080/path
~~~

Vì vậy, một service ở cổng 8080 không hỗ trợ TLS có thể thất bại trong browser đã áp HSTS. Đừng giả định HSTS luôn ép mọi HTTPS URL về cổng 443.

### 7.9. HSTS và IP literal

HSTS được thiết kế cho **DNS hostnames**, không phải một giải pháp chung cho mọi IP literal. Không nên giả định **http://192.0.2.1** sẽ được browser nâng cấp theo cùng chính sách HSTS của **example.com** chỉ vì DNS của example.com trỏ tới IP đó.

### 7.10. Browser và backend HTTP client không giống nhau

Một browser có thể duy trì HSTS state/preload. Java **java.net.http.HttpClient** không tự nhiên dùng cùng kho HSTS đã lưu của browser; các HTTP client khác có thể có khả năng HSTS khác nhau hoặc cần bật/cấu hình riêng.

**Khi tích hợp server-to-server, luôn cấu hình HTTPS URI ngay từ đầu**, không dựa vào HSTS của browser để bảo vệ traffic.

### 7.11. Phân biệt 308 server và HSTS internal redirect

| Đặc điểm | Server 308 | Browser HSTS internal upgrade |
|---|---|---|
| Nguồn quyết định | Server/gateway/CDN phát HTTP response | Browser áp chính sách đã biết |
| Có Location từ server? | Thường có | Không cần server Location |
| Có request HTTP đến cổng 80? | Có thể có | Thường không, nếu upgrade trước network |
| Bảo toàn method? | 308 không cho đổi method khi theo | Browser nâng scheme theo HSTS trước khi tạo network request |
| Có thấy trong logs cổng 80? | Có thể | Có thể hoàn toàn không |
| Cách thay đổi | Sửa server redirect rule/cache | Sửa HSTS policy/rollout và browser state |

### 7.12. Lộ trình bật HSTS theo mức độ rủi ro

Một kế hoạch thực tế:

1. **Kiểm kê các host và subdomains**: DNS, HTTPS certificates, internal/external services, client compatibility.
2. **Triển khai HTTPS đúng** trên public endpoints, kiểm tra mọi đường dẫn và status cần phục vụ.
3. **Thiết lập redirect HTTP→HTTPS** ở edge và kiểm tra POST/canonical host/cache.
4. **Bật HSTS với max-age ngắn** trên một phạm vi đã ổn định (ví dụ vài phút) để quan sát.
5. **Tăng max-age từng giai đoạn** khi chắc chắn không cần HTTP ở phạm vi đó.
6. **Cân nhắc includeSubDomains** sau khi mọi subdomains liên quan hỗ trợ HTTPS.
7. **Cân nhắc preload** chỉ khi hiểu yêu cầu chương trình và chi phí rollback.
8. **Theo dõi lỗi TLS, client compatibility, HSTS header và redirect loops** sau rollout.

Không có một max-age duy nhất an toàn cho mọi tổ chức. Số ngày/giây phải được chọn từ thực trạng và chính sách vận hành.

## 8. DNS, TLS và HTTP/1.1–HTTP/3 sau redirect

Khi server trả Location từ HTTP sang HTTPS, client có thể phải thiết lập **một kết nối mới**, ngay cả khi host không đổi. Khi Location đổi host, còn phải giải quyết DNS và xác minh TLS identity cho tên miền mới.

### 8.1. Các bước sau một HTTP→HTTPS redirect

~~~text
GET http://app.example.com/data
    |
    | 308 Location: https://app.example.com/data
    v
Client chuẩn bị request mới:
  1. Kiểm tra URI/policy
  2. Resolve hostname nếu cần
  3. Chọn/thiết lập kết nối HTTPS
  4. TLS handshake + certificate validation
  5. Negotiation HTTP version (ALPN, khả năng endpoint)
  6. Gửi GET /data với authority đúng
  7. Nhận response tiếp theo
~~~

Với HTTP/3, QUIC/TLS và cơ chế discovery của HTTP/3 có đặc điểm khác HTTP/1.1 hay HTTP/2 qua TCP, nhưng HTTP method/status/Location vẫn thuộc **HTTP semantics chung**.

### 8.2. TLS certificate phải hợp lệ với host đích

~~~text
https://old.example.com/start
  -> 308 Location: https://new.example.net/home
~~~

Client cần kiểm tra chứng chỉ TLS của **new.example.net**. Chứng chỉ đúng cho **old.example.com** không tự xác thực hostname mới. Không dùng chế độ bỏ qua TLS certificate verification để “sửa redirect”.

### 8.3. Thay host không đồng nghĩa giữ connection

Một redirect cross-origin có thể mở TCP/TLS connection mới hoặc tận dụng kết nối theo quy tắc coalescing/connection pooling của protocol/client. **Không giả định mọi host khác buộc mở socket mới trong mọi HTTP/2/3 implementation**, nhưng mọi request vẫn phải được gắn với đúng origin/authority và kiểm tra bảo mật.

### 8.4. Request HTTP/1.1 và HTTP/2

Một GET qua HTTP/1.1:

~~~http
GET /docs HTTP/1.1
Host: app.example.com
~~~

Trong HTTP/2, request tương ứng được biểu diễn bằng pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: app.example.com
:path: /docs
~~~

Khi redirect đổi scheme hoặc host, client phải dùng **:scheme/:authority** phù hợp URI đích. Không cố copy Host cũ sang target khác.

### 8.5. Không phải lỗi kết nối nào cũng là lỗi redirect

| Triệu chứng | Tầng có thể lỗi |
|---|---|
| Browser không kết nối được cổng 443 | Network/firewall/service listener |
| DNS name không phân giải | DNS hoặc hostname sai trong Location |
| TLS hostname mismatch | Chứng chỉ của endpoint đích |
| HTTP 401 sau HTTPS | Authentication/Authorization |
| 308 lặp mãi | Server/gateway redirect rules, scheme detection |
| 200 nhưng nội dung sai | Routing, backend app hoặc cache/content negotiation |

Không sửa lỗi TLS bằng cách thay 308 thành 302; cũng không sửa 401 bằng cách đổi URL đích về HTTP.

## 9. Cache và redirect: 301/308 có thể tồn tại sau khi đã sửa server

HTTP caching ảnh hưởng mạnh đến chính sách **canonical HTTPS URL**. Một redirect lâu dài được cache/ghi nhớ có thể tiếp tục tác động đến client dù server mới đã cập nhật rule.

### 9.1. Cache 301/308

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.com/docs
Cache-Control: public, max-age=86400
~~~

Khi đủ điều kiện cache, response trên có freshness **86.400 giây**. Theo HTTP caching, 301/308 còn là những status có thể áp dụng **heuristic freshness** trong những điều kiện thích hợp.

Nếu server ban đầu phát sai Location sang hostname mới, việc sửa origin không bảo đảm client lập tức xóa cached redirect.

### 9.2. Temporary không có nghĩa không cache

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://region-b.example.com/upload
Cache-Control: private, max-age=30
~~~

307 hoặc 302 có thể cache khi có freshness rõ ràng và đáp ứng các điều kiện của HTTP caching. Nếu đích phụ thuộc health/region/user, cache TTL phải phù hợp; thường cần thận trọng với cache của request ghi hoặc redirect theo session.

### 9.3. Cache key, Vary và người dùng

Giả sử gateway chọn Location theo header:

~~~http
GET /docs HTTP/1.1
Host: example.com
Accept-Language: vi
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: https://example.com/vi/docs
Vary: Accept-Language
Cache-Control: private, max-age=60
~~~

**Vary** có thể ảnh hưởng việc chọn biến thể response từ cache. Nếu redirect phụ thuộc user/locale/cookie, cần cache policy và cache key phù hợp. Không để shared cache trả Location riêng cho một user khác.

### 9.4. Redirect response khác response cuối

~~~text
http://example.com/docs
   -> 308 https://example.com/docs   [response A]
https://example.com/docs
   -> 200 HTML                        [response B]
~~~

A và B có target URI, status, headers, cách cache khác nhau. **Response redirect được cache không có nghĩa HTML response cuối đã được cache**.

### 9.5. CDN cache khác browser cache

Một redirect có thể đến từ:

- Browser cache hoặc ghi nhớ permanent redirect.
- CDN/edge cache.
- Reverse proxy cache.
- Origin response trực tiếp.

Khi gỡ lỗi, nên so sánh các tầng bằng request IDs, response headers, cache status (nếu được cung cấp), log và endpoint origin trực tiếp **trong môi trường có quyền truy cập**. Đừng giả định source code ứng dụng hiện tại là nơi tạo ra mọi redirect quan sát được.

### 9.6. Rollback HTTPS/canonical host

Một redirect permanent sai có thể gây:

~~~text
Ngày 1: old.example.com -> 308 new.example.net
Ngày 2: origin đã xóa rule
Client: vẫn dùng cached 308 cũ
~~~

Hãy xác minh hostname/certificates và cân nhắc TTL trước migration lớn. **HSTS còn là một lớp khác với cache redirect** và có thể không thu hồi ngay nếu đã preload/includeSubDomains.

## 10. Authentication, cookies, CORS và bảo vệ request khi ép HTTPS

Một request mới sau redirect có thể cần credentials khác, đặc biệt khi **host, scheme hoặc port** thay đổi.

### 10.1. Cookie Secure và HTTP→HTTPS

~~~http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Cookie **Secure** có phạm vi gửi qua secure transport context theo chính sách cookie. Browser thường không gửi session cookie Secure trong một request HTTP thông thường; khi nâng lên HTTPS, cookie có thể được gửi nếu thỏa **Domain, Path, SameSite** và các điều kiện khác.

**Không có nghĩa mọi cookie sẽ tự theo mọi redirect.** Nếu Location đổi hostname, cookie host-only của host trước không thuộc host đích.

### 10.2. Authorization không được chuyển sang host khác tùy tiện

~~~http
GET /private HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
~~~

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example.net/private
~~~

Ngay cả khi 307 giữ method, **không được suy rằng Authorization của api.example.com được phép gửi đến other.example.net**. Một số HTTP clients loại bỏ credentials khi redirect cross-origin; trong code tự viết phải có policy tường minh.

Headers tùy biến như **X-API-Key** cũng có thể chứa secret và không nhất thiết được thư viện xử lý giống Authorization. Không copy toàn bộ headers một cách máy móc.

### 10.3. 401, 403 sau redirect HTTPS

~~~text
GET http://example.com/private
 -> 308 https://example.com/private
GET https://example.com/private
 -> 401 Unauthorized
~~~

Hành trình HTTPS đã đạt; nhưng user chưa xác thực với resource. 401/403 là vấn đề **authentication/authorization**, không phải lý do để bỏ TLS hoặc redirect vòng về URL HTTP.

### 10.4. CORS và Fetch ở browser

Một JavaScript **fetch()**:

~~~javascript
const response = await fetch("https://api.example.com/data", {
  credentials: "include",
  redirect: "follow"
});
console.log(response.url, response.redirected);
~~~

có thể chịu **CORS/Fetch redirect policy**, đặc biệt nếu Location đổi origin. Người dùng mở được URL đích trong thanh địa chỉ không có nghĩa script fetch từ origin khác được phép đọc response.

**Fetch không tự điều hướng tài liệu** chỉ vì nó đã theo HTTP redirect ở tầng mạng.

### 10.5. CSRF và HSTS giải quyết các vấn đề khác nhau

HSTS/HTTPS giảm rủi ro trên đường truyền. **CSRF** là vấn đề một browser bị lừa thực hiện thao tác với credentials theo ngữ cảnh; nó vẫn có thể xảy ra **trên HTTPS**.

Với POST thay đổi trạng thái, cần CSRF token/chính sách phù hợp khi dùng cookie-based sessions, authorization checks và thiết kế idempotency khi cần. Redirect 308 hoặc HSTS không tự chống CSRF.

### 10.6. Không lưu token trong Location

Không nên:

~~~http
HTTP/1.1 302 Found
Location: https://new.example.net/home?access_token=<secret>
~~~

URL có thể xuất hiện trong browser history, analytics và logs, hoặc bị lộ qua Referrer theo policy. **Percent-encoding không phải mã hóa bảo mật**.

Với OAuth/OIDC hoặc SSO, sử dụng protocol và thư viện phù hợp, redirect URI được đăng ký/kiểm tra và cơ chế token exchange an toàn; không “chuyển session” bằng cách nhét bearer token vào query.

## 11. Bảo mật redirect ở gateway: open redirect, SSRF và downgrade

### 11.1. Host-header injection khi tạo Location

Một gateway/web server có thể dựng redirect bằng:

~~~text
Location = "https://" + request.header("Host") + request.target
~~~

Nếu Host từ request đầu vào chưa được kiểm tra, kẻ tấn công có thể gửi:

~~~http
GET /login HTTP/1.1
Host: untrusted.example.net
~~~

và khiến ứng dụng tạo Location trỏ tới host không mong muốn. Tùy cấu hình virtual host, rule redirect còn có thể trở thành **open redirect** hoặc góp phần làm sai link đặt lại mật khẩu/callback.

**Biện pháp:** Dùng hostname canonical cố định hoặc allowlist/virtual host validation đáng tin; không phản chiếu Host tùy ý vào absolute Location.

### 11.2. URL có userinfo đánh lừa phép so chuỗi

~~~text
https://trusted.example@untrusted.example/path
~~~

Host thực là **untrusted.example**, còn **trusted.example** là userinfo. Tương tự:

~~~text
https://trusted.example.untrusted.example/path
//untrusted.example/path
~~~

không được coi là đường dẫn thuộc trusted.example chỉ vì prefix hoặc substring trông giống.

**Parse/resolve URI thành các component**, rồi kiểm tra scheme, hostname, effective port và path phù hợp chính sách.

### 11.3. SSRF khi backend tự follow redirect

~~~text
Backend fetch:
  https://public.example.net/feed
         |
         v
  302 Location: http://127.0.0.1:8080/admin
         |
         v
  HTTP client follow vào loopback
~~~

Nếu một service chỉ kiểm tra URL đầu mà tự theo mọi Location, nó có thể bị lợi dụng để truy cập mạng nội bộ (**Server-Side Request Forgery**).

Một chính sách an toàn cần:

- Validate target URI **ở mỗi hop**, không chỉ hop đầu.
- Kiểm tra scheme, hostname, port, userinfo và IP thực sự được kết nối (kể cả thay đổi DNS).
- Chặn loopback/private/link-local/metadata targets nếu không thuộc policy.
- Hạn chế redirects, thời gian, kích thước response và retries.
- Không tự copy Authorization/API keys/cookies hoặc POST body sang origin ngoài phạm vi.

### 11.4. 307/308 còn có thể mang theo POST body

~~~text
POST https://public.example.net/submit
 -> 307 Location: http://internal.example.local/admin
 -> POST cùng payload tới máy nội bộ, nếu client follow sai policy
~~~

Điều này có thể gây side effects chứ không chỉ đọc dữ liệu. Client phải kiểm tra **đích có được phép nhận nội dung và method đó hay không** trước khi replay.

### 11.5. Redirect loop giữa HTTP và HTTPS

~~~text
Edge:   http://example.com/a -> 308 https://example.com/a
Origin: https://example.com/a -> 302 http://example.com/a
~~~

Hai tầng có quy tắc ngược nhau. Hop cap giúp client dừng, nhưng cần sửa **root cause**. Nếu origin ở sau CDN và nhìn nhầm public scheme, không giải quyết bằng cách tăng số redirects.

### 11.6. HSTS và certificate outage

Nếu một host có HSTS hiệu lực nhưng TLS certificate hết hạn hoặc endpoint 443 không sẵn sàng, browser có thể từ chối truy cập thay vì cho người dùng bỏ qua cảnh báo theo cách thông thường. Vì vậy **HSTS tăng tính nghiêm ngặt của bảo mật**, đồng thời đòi hỏi vận hành chứng chỉ và HTTPS đáng tin.

Không dùng các mẹo vô hiệu hóa TLS verification như giải pháp cho website production.

### 11.7. Không để header HSTS từ nguồn không tin cậy chi phối mọi subdomain

Chính sách includeSubDomains ở parent hostname có phạm vi rộng. Một thay đổi không được kiểm soát có thể làm các dịch vụ con chỉ hỗ trợ HTTP ngừng hoạt động trong browser.

HSTS phải là một **chính sách hạ tầng được phê duyệt** với ownership rõ, không phải header được thêm ngẫu nhiên ở mỗi microservice.

## 12. NGINX: cấu hình HTTPS redirect tại public edge

Ví dụ dành cho website **app.example.com**, dùng NGINX làm entry point. Hai server blocks minh họa:

1. HTTP cổng 80 chuyển tới **HTTPS cùng hostname canonical**.
2. HTTPS cổng 443 có TLS certificate, trả HSTS và proxy request vào ứng dụng nội bộ.

~~~nginx
# HTTP entry point: chỉ dẫn tới public HTTPS URL.
server {
    listen 80;
    server_name app.example.com;

    # Giữ path và query string qua $request_uri.
    # Host đích cố định, không phản chiếu Host không tin cậy.
    return 308 https://app.example.com$request_uri;
}

# HTTPS public entry point.
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app.fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app.key;

    # Bắt đầu rollout bằng max-age phù hợp sau khi HTTPS ổn định.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://app-internal:8080;

        proxy_set_header Host app.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host app.example.com;
        proxy_set_header X-Forwarded-Port 443;
    }
}
~~~

**Ví dụ trên chưa đủ để triển khai production nguyên xi.** Cần có chứng chỉ thật, DNS, firewall, trusted networking giữa proxy/backend, TLS versions/ciphers chính sách, logging, proxy header sanitization, timeout, size limits và server blocks xử lý host không hợp lệ.

### 12.1. Vì sao không dùng $host tùy tiện làm Location?

Một cách ngắn:

~~~nginx
return 308 https://$host$request_uri;
~~~

có thể phù hợp khi virtual host validation đã chặt, nhưng **không nên dùng như mặc định an toàn cho mọi request Host**. Ví dụ dùng **app.example.com cố định** để diễn đạt host canonical đã được phê duyệt.

### 12.2. $request_uri có giữ query không?

Trong NGINX, **$request_uri** thường chứa original URI có query string. Ví dụ:

~~~text
GET http://app.example.com/orders/42?view=full
308 Location: https://app.example.com/orders/42?view=full
~~~

Nếu canonicalization thay path hoặc query theo contract, cần tạo Location chính xác thay vì luôn giữ mọi tham số vô điều kiện. Các token nhạy cảm trong URL vẫn có thể bị đưa qua logs/history.

### 12.3. HSTS phải đến từ kết nối HTTPS

Trong cấu hình trên, **Strict-Transport-Security** được thêm ở HTTPS block. Browser sẽ không tin chính sách chỉ xuất hiện trên một response HTTP không an toàn.

Giá trị max-age=300 được dùng **để minh họa rollout ngắn**, không phải một default tối ưu bắt buộc. Khi đã kiểm thử đầy đủ, tổ chức có thể tăng thời hạn và cân nhắc includeSubDomains/preload theo chính sách.

### 12.4. Tránh application redirect HTTPS lần nữa

Backend nhận:

~~~http
GET /account HTTP/1.1
Host: app.example.com
X-Forwarded-Proto: https
~~~

trên kết nối HTTP nội bộ do NGINX tạo. Nếu backend tự đánh giá chỉ từ socket scheme và lại trả 308 tới HTTPS public, browser có thể loop. Ứng dụng cần được cấu hình **trust metadata của NGINX đáng tin** hoặc tắt HTTPS redirect tại backend khi edge đã làm đúng.

### 12.5. Khi application cần redirect path

App có thể vẫn trả một redirect nghiệp vụ:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
~~~

để thực hiện POST/Redirect/GET. Đây **không mâu thuẫn** với việc NGINX ép HTTPS: URI tương đối được client resolve theo public HTTPS origin của request hiện tại.

### 12.6. Hostname www và non-www

Nếu yêu cầu cả **www.app.example.com** về **app.example.com**, cần có virtual host/TLS certificate phù hợp cho **cả hostname tiếp xúc với client**. Không mặc định client sẽ chấp nhận HTTPS handshake trên www nếu certificate chỉ đúng cho app.

Ví dụ path chuyển canonical:

~~~text
https://www.app.example.com/docs
 -> 308 https://app.example.com/docs
~~~

Tùy độ ưu tiên giảm hops, cần thiết kế HTTP/HTTPS, host canonical và HSTS nhất quán ở edge.

### 12.7. NGINX return khác internal rewrite

~~~nginx
return 308 https://app.example.com$request_uri;
~~~

phát một **HTTP response 308**. Trong khi một internal rewrite hoặc proxy_pass có thể xử lý request ở server mà **không yêu cầu client tạo HTTP request thứ hai**. Khi debug, cần xem thực tế có status/Location trên wire không.

## 13. Spring MVC: tạo redirect tường minh và tránh phụ thuộc scheme upstream

Trong Spring Boot/Spring MVC, controller có thể trả một **ResponseEntity** với status và Location chính xác. Nhưng đối với chính sách **ép HTTPS toàn website**, thường nên đặt trách nhiệm tại edge/gateway hoặc Spring Security với forward-header/trust configuration phù hợp, thay vì để mọi controller tự đoán scheme.

### 13.1. Controller ví dụ độc lập

~~~java
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RedirectPolicyDemoController {

    // Public host cố định; không lấy hostname từ input tùy ý.
    private static final URI HTTPS_DOCS =
        URI.create("https://app.example.com/docs");

    @GetMapping("/demo/redirect-https")
    public ResponseEntity<Void> forceHttps() {
        return ResponseEntity.status(HttpStatus.PERMANENT_REDIRECT)
            .location(HTTPS_DOCS)
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @GetMapping("/demo/docs-old")
    public ResponseEntity<Void> oldDocs() {
        return ResponseEntity.status(HttpStatus.MOVED_PERMANENTLY)
            .location(URI.create("/demo/docs-new"))
            .build();
    }

    @GetMapping("/demo/docs-new")
    public ResponseEntity<String> docs() {
        return ResponseEntity.ok("Document at new path");
    }

    @PostMapping("/demo/submit")
    public ResponseEntity<Void> submit() {
        // Demo PRG: không có xử lý nghiệp vụ thật.
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(URI.create("/demo/result"))
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @GetMapping("/demo/result")
    public ResponseEntity<String> result() {
        return ResponseEntity.ok("Submitted");
    }
}
~~~

**Lưu ý rõ phạm vi:** Đây là demo HTTP status/Location. Không có cơ sở dữ liệu, transaction, CSRF protection, authentication hay production HTTPS listener. **HTTPS_DOCS** là URI public giả định; truy cập thật phụ thuộc DNS, TLS certificate và server đích.

### 13.2. So sánh status từ controller

| Route demo | Status | Location | Điều người học quan sát |
|---|---|---|---|
| GET /demo/redirect-https | **308** | https://app.example.com/docs | HTTPS URI absolute, permanent, giữ method |
| GET /demo/docs-old | **301** | /demo/docs-new | Redirect tương đối, không đổi scheme hiện tại |
| GET /demo/docs-new | **200** | Không cần | Response cuối không phải redirect |
| POST /demo/submit | **303** | /demo/result | POST/Redirect/GET |
| GET /demo/result | **200** | Không cần | GET đọc kết quả |

Vì ví dụ **/demo/docs-old** dùng Location tương đối, nếu demo server chạy qua **http://localhost:8080**, client resolve thành **http://localhost:8080/demo/docs-new**. Nó **không tự ép HTTPS**.

### 13.3. Không mặc định mọi redirect: view đều phát 308

Trong Spring MVC, trả view name dạng:

~~~java
return "redirect:/docs";
~~~

có thể dùng redirect view với status mặc định theo framework/configuration, thường thấy là 302 trong nhiều trường hợp. Nếu hợp đồng yêu cầu **308** hoặc **303**, hãy đặt status tường minh và kiểm thử response thực, không dựa vào tên route **redirect:**.

### 13.4. Spring phía sau reverse proxy

Trong Spring Boot, có cơ chế xử lý forwarded headers; ví dụ cấu hình phổ biến có thể sử dụng chiến lược framework:

~~~properties
server.forward-headers-strategy=framework
~~~

**Không nên bật chỉ bằng một dòng này trên hệ thống nhận X-Forwarded-* trực tiếp từ Internet.** Cần bảo đảm edge loại bỏ/ghi đè headers từ client không tin cậy, xác định trusted proxies và kiểm thử với topology thật. Cơ chế/cấu hình cũng phụ thuộc phiên bản Boot/framework và môi trường server.

### 13.5. Đưa trách nhiệm HTTPS enforcement ra edge

Một kiến trúc rõ ràng:

~~~text
NGINX :80      -> 308 HTTPS
NGINX :443 TLS -> Spring HTTP internal

Spring:
  - đọc public scheme từ trusted proxy
  - không ép HTTPS lần nữa dựa riêng trên upstream socket
  - vẫn phát 303 cho PRG, 301 cho URI migration khi cần
~~~

Đây là cách phân tách trách nhiệm giúp tránh loop. Nếu ứng dụng được công bố trực tiếp và không có edge, vẫn có thể dùng cơ chế bảo mật/redirect do framework quản lý, nhưng phải cấu hình đúng public scheme và certificate.

### 13.6. Chỉ gửi HSTS khi public request thực sự an toàn

Một filter/backend có thể thêm Strict-Transport-Security khi nhận request công bố qua HTTPS. Nhưng khi TLS được terminate ở proxy, backend phải xác định **public scheme** từ nguồn tin cậy, không chỉ xem socket scheme hoặc một header do user gửi.

Thực tế thường đơn giản hơn khi **edge HTTPS listener** chịu trách nhiệm gửi HSTS, giúp kiểm soát cùng một chính sách cho mọi response cần thiết.

## 14. Dùng curl đọc từng hop HTTP→HTTPS

Các hostname **example.com** trong bài là **địa chỉ minh họa**, không phải một hệ thống demo đang chạy. Chỉ thực hiện kiểm thử chủ động trên hệ thống bạn quản lý hoặc có quyền thử.

### 14.1. Xem response HTTP đầu, không tự theo

~~~bash
curl -i -v 'http://app.example.com/docs'
~~~

Nếu edge được cấu hình theo ví dụ, response dự kiến có dạng:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.com/docs
~~~

**Đây là output minh họa, không phải trace đã được chạy.** Khi không dùng **-L**, curl thường cho thấy response đầu thay vì tự đi tới URL mới.

### 14.2. Theo redirect và giới hạn số hops

~~~bash
curl -L -v \
  --max-redirs 5 \
  --max-time 15 \
  --connect-timeout 5 \
  'http://app.example.com/docs'
~~~

Quan sát:

1. Status/Location của request HTTP.
2. URI sau redirect.
3. Kết nối TLS/host/certificate của request HTTPS.
4. Status/content type ở response cuối.
5. Có thêm redirect host/path nào hay không.

**-L** chỉ cho phép curl xử lý redirect theo policy của nó; nó không bảo đảm site tồn tại hoặc response cuối là 200.

### 14.3. Chặn scheme đích ngoài HTTPS

~~~bash
curl -L -v \
  --max-redirs 5 \
  --proto-redir '=https' \
  'http://app.example.com/docs'
~~~

**--proto-redir '=https'** giới hạn scheme được curl dùng khi theo redirect, nhằm tránh follow sang HTTP hoặc protocol không mong muốn trong chain. Tùy chọn này **không làm request HTTP ban đầu an toàn**; tốt hơn là gọi HTTPS ngay từ đầu nếu có thể.

### 14.4. Kiểm tra HEAD khác GET

~~~bash
curl -I 'http://app.example.com/docs'
~~~

**-I** thường gửi **HEAD**. Nó hữu ích để xem headers, nhưng không đại diện cho hành vi của **POST có body**. Đừng thử HEAD rồi kết luận 301/308 an toàn cho mọi upload hoặc thao tác ghi.

### 14.5. Quan sát số redirect và URL cuối

~~~bash
curl -L -sS \
  --max-redirs 5 \
  --max-time 15 \
  -o /dev/null \
  -w 'redirects=%{num_redirects} final=%{url_effective} status=%{http_code}\n' \
  'http://app.example.com/docs'
~~~

Nếu curl dừng vì lỗi DNS/TLS hoặc vượt redirects, cần xét **exit code** và thông báo lỗi. **HTTP status cuối nếu có không tự chứng minh giao dịch đã thành công**.

### 14.6. curl và HSTS không giống browser theo mặc định

Một browser đã có HSTS state có thể tự nâng HTTP URL trước khi gửi request mạng. Với curl, không nên giả định nó dùng cùng HSTS state/preload với browser.

Một số bản curl có hỗ trợ HSTS bằng cơ chế riêng và tùy chọn như **--hsts**; phải kiểm tra phiên bản/build và trạng thái đã lưu. **Để xem server thực sự trả 301/308 qua HTTP, đừng trộn nhầm một HSTS state của công cụ thử với response do server phát.**

### 14.7. Kiểm tra origin thực sự tạo redirect

Khi cần phân biệt CDN/gateway và origin trong môi trường được phép, có thể:

- Gửi request qua public hostname để xem edge behavior.
- Kiểm tra log và cache metadata ở từng lớp.
- Nếu có quyền, thử một đường truy cập origin nội bộ an toàn với đúng Host/SNI để đối chiếu, không công bố origin bypass ra Internet.
- Đối chiếu request IDs để biết response nào do edge tạo, response nào do backend.

Không tùy tiện dùng **-k/--insecure** hoặc tắt WAF/gateway chỉ để “đi thẳng tới server” nếu không có môi trường kiểm thử được ủy quyền.

### 14.8. PowerShell

~~~powershell
curl.exe -i -v 'http://app.example.com/docs'
~~~

Trong Windows PowerShell, gọi **curl.exe** nếu muốn dùng CLI curl thực sự; các ví dụ nhiều dòng với **\** là cú pháp kiểu Bash và cần được điều chỉnh cho terminal khác.

## 15. Java HttpClient: chính sách follow không thay thế HSTS của browser

Java **java.net.http.HttpClient** cho phép ứng dụng chọn có tự theo redirect không. Nó không đồng nghĩa sẽ chia sẻ HSTS preload/state của browser, và không được giả định mọi credentials an toàn chỉ vì dùng Redirect.NORMAL.

### 15.1. Ba redirect modes

| Cấu hình | Mô tả |
|---|---|
| **HttpClient.Redirect.NEVER** | Không tự theo redirects |
| **HttpClient.Redirect.NORMAL** | Theo redirects theo chính sách Java; **không theo HTTPS→HTTP** |
| **HttpClient.Redirect.ALWAYS** | Cho phép rộng hơn NORMAL, nhưng không bỏ các quy tắc TLS/protocol khác |

**ALWAYS không có nghĩa** “tự tắt xác thực chứng chỉ”, “copy Authorization qua mọi host”, hay “mọi body stream đều replay được”.

### 15.2. Đọc raw 308 và Location từ demo Spring

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectServerRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create(
                    "http://localhost:8080/demo/redirect-https"
                )
            )
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("From URI: " + response.uri());
        response.headers()
            .firstValue("Location")
            .ifPresent(raw -> {
                URI target = response.uri().resolve(raw);
                System.out.println("Raw Location: " + raw);
                System.out.println("Resolved target: " + target);
            });
    }
}
~~~

Nếu Spring demo chạy tại localhost:8080, code dự kiến nhận **308** và Location absolute. Vì đã đặt **Redirect.NEVER**, chương trình **không tự gửi GET tới app.example.com**, tránh phụ thuộc DNS/TLS của hostname minh họa.

### 15.3. Tự theo redirect với NORMAL

~~~java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://app.example.com/docs-old")
    )
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString()
);

System.out.println(response.statusCode());
System.out.println(response.uri());
response.previousResponse().ifPresent(previous -> {
    System.out.println(previous.statusCode());
    System.out.println(previous.uri());
});
~~~

Ví dụ giả định endpoint HTTPS hoạt động; code minh họa cách kiểm tra **response cuối** và **previousResponse()**. Nếu có lỗi TLS/DNS hoặc redirect loop, client có thể ném exception thay vì trả final response.

### 15.4. Cấu hình HTTPS ngay ở URI ban đầu

~~~java
URI endpoint = URI.create(
    "https://api.example.com/payments"
);
~~~

Với API chứa thông tin nhạy cảm, nên bắt đầu bằng HTTPS thay vì:

~~~java
URI endpoint = URI.create(
    "http://api.example.com/payments"
);
~~~

rồi hy vọng server sẽ redirect. **HTTP request đầu có thể đã gửi body và headers không mã hóa** trước khi Java client nhìn thấy response 301/308.

### 15.5. Nếu tự follow, phải xây request mới đúng

Một client có redirect handler thủ công nên:

1. Nhận response 301/302/303/307/308 và Location.
2. Parse + resolve target theo **URI request của hop hiện tại**.
3. Kiểm tra scheme, host, port, IP/network policy.
4. Chỉ follow HTTPS→HTTP khi có chính sách tường minh cho phép (thường không với dữ liệu nhạy cảm).
5. Giữ hoặc đổi HTTP method theo status; không đổi POST→GET tùy tiện với 307/308.
6. Xác minh request body có thể phát lại nếu cần.
7. Chọn lại Authorization/Cookie/API keys theo origin đích.
8. Giới hạn redirects và deadline.

### 15.6. Sử dụng URI parser cho Location

~~~java
URI current = URI.create(
    "http://app.example.com/old"
);
URI next = current.resolve(
    "https://app.example.com/new"
);
System.out.println(next);
~~~

**URI.resolve() chỉ tính URI.** Nó không tự xác minh đích an toàn, không kiểm tra TLS, không chuyển method và không follow response.

### 15.7. HSTS trên Java client

Nếu yêu cầu hệ thống là **“tất cả request chỉ dùng HTTPS”**, ứng dụng có thể thực thi policy rõ ràng:

~~~java
static void requireHttps(URI uri) {
    if (!"https".equalsIgnoreCase(uri.getScheme())) {
        throw new IllegalArgumentException(
            "HTTPS target required: " + uri
        );
    }
}
~~~

Điều này kiểm soát scheme ở mức ứng dụng, **không thay thế chứng chỉ, DNS, hostname allowlist, TLS config hoặc anti-SSRF**. Đối với manual redirects, cần gọi chính sách trên **mỗi target mới**, không chỉ URI đầu.

## 16. Browser DevTools: làm sao biết redirect đến từ đâu?

Khi kiểm thử trong browser, nên quan sát:

- **Request URL** của từng entry.
- **Status Code** và **Location** (nếu server trả response redirect).
- **Timing, Remote Address/connection** khi công cụ hiển thị.
- Các dấu hiệu **from disk cache/from memory cache** hoặc edge cache.
- HSTS-related entry nếu browser hiển thị **307 Internal Redirect**.
- **Set-Cookie/Cookie, Request Headers, Response Headers** theo quyền kiểm tra an toàn.
- **Initiator**: navigation, Fetch, script, framework hoặc service worker.

### 16.1. So sánh hai trace

**Trace do server 308:**

~~~text
Request:  http://app.example.com/docs
Response: HTTP 308
Location: https://app.example.com/docs

Request:  https://app.example.com/docs
Response: HTTP 200
~~~

**Trace HSTS internal upgrade:**

~~~text
Navigation input: http://app.example.com/docs
Browser HSTS policy: nâng lên HTTPS
Network request: https://app.example.com/docs
Network response: HTTP 200
~~~

Nếu DevTools ghi **307 Internal Redirect**, cần xem context; **không mặc định reverse proxy đã trả 307 trên mạng**.

### 16.2. Dùng browser profile/state khác khi cần kiểm chứng

Hai browser có thể có HSTS state/cookies/cache khác nhau, dẫn đến một browser gửi request cổng 80 còn browser khác không gửi. Không dùng một trace duy nhất để kết luận tất cả users sẽ cùng hành xử.

Tương tự, một request curl không có HSTS state/cookie như browser thường chưa tái hiện được chính xác login redirects.

### 16.3. Service worker và JavaScript navigation

Một service worker hoặc ứng dụng SPA có thể điều hướng hoặc trả response trong client context. Khi điều tra, cần tách **client-side navigation logic** khỏi **HTTP response 301/308 do server hoặc edge thực sự phát**.

### 16.4. CORS khi script gọi API HTTP

Một browser page HTTPS gọi **fetch("http://api.example.com/data")** có thể bị chặn bởi mixed-content/Fetch policy hoặc xử lý nâng cấp theo các chính sách áp dụng, trước khi app server kịp trả 301.

**Không mặc định rằng redirect HTTP→HTTPS chữa được mọi mixed-content error.** Trong script và API endpoint hãy dùng HTTPS URL đúng ngay từ đầu.

## 17. Bảng sự cố: symptom → nguyên nhân → hướng khắc phục

| Triệu chứng | Nghi vấn chính | Cách xác minh |
|---|---|---|
| Browser báo *too many redirects* | Nhiều tầng ép scheme/host trái nhau | Trace từng status + Location |
| Chỉ HTTPS bị loop | TLS termination và forwarded proto | So public scheme với upstream scheme |
| HTTP vào origin được 200, không 308 | Edge policy chưa áp hoặc route bypass | Kiểm tra port 80/virtual host/gateway rule |
| Browser tự vào HTTPS nhưng curl vẫn thấy 301 | Browser có HSTS state | So browser internal upgrade và wire response |
| 301 vẫn xảy ra sau khi sửa rule | Browser/CDN/proxy cache | Kiểm tra cache metadata, logs |
| POST thành GET sau ép HTTPS | 301/302 và client method conversion | Trace method ở hop sau |
| POST 308 không đi tiếp | Body stream không replayable hoặc policy | Kiểm tra client error và BodyPublisher |
| GET HTTPS trả 401 | Auth/cookie scope hoặc backend authorization | Kiểm tra 401, WWW-Authenticate, session |
| CORS error sau redirect | Fetch/CORS/mixed-content policy | Network trace/Origin/preflight |
| TLS certificate mismatch | Host/certificate của Location đích | TLS handshake/certificate SAN |
| 308 đến host nội bộ | Backend lấy upstream URI làm public | Xem Location và trusted proxy metadata |
| Location trỏ sai hostname | Host header injection/virtual host rule | Kiểm tra Host validation/public URL |
| www ↔ non-www loop | Canonical host policy mâu thuẫn | Đối chiếu CDN/edge/origin configs |
| /docs ↔ /docs/ loop | Slash canonicalization trái nhau | Trace raw/resolved Location |
| Health checks báo unhealthy | Backend trả 308 thay 200 | Kiểm tra health protocol/expected status |
| HSTS bật làm subdomain cũ lỗi | includeSubDomains trước khi kiểm kê | Kiểm tra HSTS policy và TLS subdomain |
| HTTPS service ở :8080 lỗi | HSTS nâng scheme nhưng giữ non-80 port | Kiểm tra port semantics và listener TLS |
| HTTP→HTTPS rồi lại HTTP | Một tầng tạo downgrade | Kiểm tra toàn bộ chain và scheme |
| Browser mở được nhưng Java không | HSTS/cookie/auth/client policy khác | So headers, state, TLS và redirect mode |
| API key xuất hiện ở host mới | Custom header bị copy | Trace được redaction và audit credential policy |

### 17.1. Phương pháp truy nguồn lỗi

1. **Xác định URL public** mà người dùng thực sự truy cập, gồm scheme, hostname, port, path, query.
2. **Ghi response đầu** không tự theo redirect khi có thể.
3. **Ghi mọi hop**: method, resolved URI, status, raw Location, headers cache/TLS liên quan.
4. **Đối chiếu với logs của CDN/gateway/origin** để tìm tầng phát response.
5. **Kiểm tra public-vs-upstream scheme** và trusted Forwarded metadata.
6. **Kiểm tra HSTS/browser cache** khi browser và curl có hành vi khác nhau.
7. **Kiểm tra credentials/method/body** nếu response ở đích là 401/403/405 hoặc upload thất bại.
8. **Sửa rule tại nguồn**, không chỉ tăng max redirects, tắt TLS verification hay bỏ cookie Secure.

### 17.2. Trace loop do CDN và backend

~~~text
Hop 1: GET http://app.example.com/account
       308 Location: https://app.example.com/account  [CDN]

Hop 2: GET https://app.example.com/account
       CDN -> HTTP backend
       308 Location: https://app.example.com/account  [Backend]

Hop 3: GET https://app.example.com/account
       CDN -> HTTP backend
       308 Location: https://app.example.com/account
       ...
~~~

**Root cause:** Backend nhìn HTTP upstream và tự redirect về **cùng public HTTPS URI**. Sửa bằng cấu hình trusted forwarded scheme hoặc chỉ để edge thực thi HTTPS enforcement.

### 17.3. Trace canonical host và scheme

~~~text
http://www.example.com/docs
 -> 301 https://www.example.com/docs
 -> 302 http://example.com/docs
 -> 308 https://example.com/docs
 -> 200
~~~

Chuỗi có ba redirects, trong đó một hop **downgrade HTTPS→HTTP** không cần thiết. Nếu mục tiêu chỉ là canonical URL, gateway có thể cấu hình chuyển trực tiếp tới **https://example.com/docs**, sau khi kiểm tra compatibility/cache/security.

## 18. Checklist kiến trúc và kiểm thử trước khi bật bắt buộc HTTPS

### 18.1. Phạm vi và ownership

| Câu hỏi | Quyết định cần có |
|---|---|
| Hostname public nào phải dùng HTTPS? | Danh sách FQDN đã kiểm kê và owner |
| Ai chịu trách nhiệm redirect? | CDN, LB, ingress, web server **hoặc** app |
| Public canonical host là gì? | www/non-www hoặc subdomain theo contract |
| TLS terminate ở đâu? | Edge, LB, gateway, app hoặc nhiều hop |
| Edge→origin có cần TLS/mTLS không? | Theo mô hình đe dọa và chính sách vận hành |
| Backend đọc public scheme bằng gì? | Trusted forwarded metadata / cấu hình base URL |
| Có app health check qua HTTP không? | Route/protocol/status check riêng |
| Có API client cũ dùng HTTP không? | Lộ trình migration, không kỳ vọng redirect bảo mật body |

### 18.2. Chọn status và Location

- Trang GET canonical thường dùng **301/308** nếu thay URI lâu dài.
- API cần giữ POST/PUT/PATCH khi theo redirect nên cân nhắc **307/308** tùy tính tạm/lâu dài.
- Sau POST đã xử lý và muốn GET kết quả, **303** phù hợp hơn.
- Location phải chứa **HTTPS scheme** nếu request gốc có thể là HTTP; relative Location **/path** tự giữ scheme HTTP.
- Không phản chiếu Host hoặc Forwarded-Host từ nguồn không tin cậy vào Location.
- Preserve path/query theo contract; không tự đưa tokens nhạy cảm vào URL.
- Giới hạn redirects và tránh canonicalization rule đối nghịch.

### 18.3. HTTPS/HSTS rollout

- Đảm bảo DNS, HTTPS listener và certificate đúng với tất cả public hostnames.
- Kiểm tra TLS handshake và hostname validation ở client.
- Đảm bảo HTTP→HTTPS redirect hoạt động tại **public edge**.
- Gửi **Strict-Transport-Security trên HTTPS hợp lệ**.
- Bắt đầu bằng max-age phù hợp giai đoạn thử, tăng dần sau kiểm chứng.
- Chỉ bật **includeSubDomains** khi subdomains liên quan đều đáp ứng HTTPS.
- Đánh giá kỹ **preload**, quy trình submission và thời gian rollback.
- Không dựa vào HSTS browser làm cơ chế bảo mật duy nhất cho backend clients.

### 18.4. Proxy và authentication

- Xóa/ghi đè Forwarded/X-Forwarded-* headers từ clients không tin cậy.
- Chỉ trust proxy hops nằm trong topology đã xác thực.
- Không chuyển Authorization/X-API-Key cross-origin vô điều kiện.
- Cookie auth cần **Secure/HttpOnly/SameSite/Domain/Path** phù hợp.
- Auth/CSRF/authorization kiểm tra ở endpoint cuối, không suy từ redirect.
- Không gửi request body nhạy cảm tới HTTP rồi hy vọng 308 sửa được.

### 18.5. Test cases cần có

| Test | Kỳ vọng |
|---|---|
| HTTP GET /docs | 301/308 Location HTTPS đúng host/path/query |
| HTTPS GET /docs | Không tự redirect về cùng HTTPS URL vô hạn |
| HTTP GET trên www và non-www | Chuyển về canonical host/scheme đúng |
| HTTPS certificate | Hợp lệ cho từng hostname có thể được client truy cập |
| POST API cần giữ method | Không bị chuyển GET do 301/302 sai contract |
| POST body lớn/stream | Không phụ thuộc khả năng replay ngoài contract |
| HSTS trước và sau khi lưu state | Phân biệt HTTP 308 server với internal upgrade |
| includeSubDomains | Mọi subdomain thuộc phạm vi hoạt động HTTPS |
| Gateway forwarded headers bị giả mạo | Không thay đổi public scheme/host policy |
| Browser vs curl vs Java | Khác biệt state/policy được lý giải |
| 301/308 cached response | Không sinh sai target hoặc loop khi rollback |
| Host injection | Không có Location đến host không được phép |
| Redirect cross-origin | Không rò credentials hoặc body |
| Health check | Trả status dự kiến và không bị HTTPS loop |
| POST/Redirect/GET | 303 dẫn tới GET result, không replay POST |

### 18.6. Đo lường sau triển khai

Các chỉ số nên theo dõi:

- Tỷ lệ request public trên HTTPS và HTTP (tách browser HSTS state nếu có thể).
- Số redirect hops trung bình/phân vị, tỷ lệ **3xx** theo nguồn phát.
- TLS handshake/certificate errors tại edge và origin.
- HTTP→HTTPS loop hoặc 3xx tới cùng public URL.
- Số **4xx/5xx** ở URI HTTPS đích và lỗi POST method conversion.
- Thời gian đến first useful response, băng thông phát lại request body.
- HSTS header coverage, max-age rollout, subdomain failures.
- Các hostnames/destinations bất thường trong Location.

Đừng ghi raw Authorization/Cookie, token query hay body chứa dữ liệu cá nhân vào telemetry. Dùng request IDs và URL redaction theo chính sách logging.

## 19. Bài tập thực hành có đáp án

Các bài tập dưới đây tập trung vào **nguồn tạo redirect, chọn status, HSTS, gateway, TLS và credentials**. Các tên miền trong ví dụ không phải host thật được cam kết phục vụ. Khi đề nói “client theo”, hiểu client có thể từ chối nếu policy hoặc body replay không cho phép.

### Bài 1 — Nguồn tạo redirect

Browser đến HTTPS dù origin web server không ghi nhận request HTTP cổng 80. Một giải thích hợp lý là gì?

**Đáp án:** Browser có thể đã có **HSTS state/preload** và nâng URL HTTP thành HTTPS trước khi gửi request mạng. Cũng cần xem các tầng edge/cache; không kết luận origin đã trả 308 chỉ từ URL cuối.

### Bài 2 — Status 307 Internal Redirect trong DevTools

DevTools hiển thị **307 Internal Redirect** liên quan HSTS. Có chắc gateway đã phát HTTP 307 trên mạng không?

**Đáp án:** **Không.** Đây có thể chỉ là cách DevTools biểu diễn internal HSTS upgrade của browser. Cần so request mạng/log edge để biết có response 307 thật không.

### Bài 3 — Redirect hay rewrite?

Một request GET **/old** được web server map nội bộ vào handler mới và trả 200, browser không gửi GET thứ hai. Đây có phải HTTP redirect trên mạng không?

**Đáp án:** **Không nhất thiết.** Đây có thể là internal rewrite/forward. HTTP redirect thực sự yêu cầu response 3xx + Location và client quyết định request tiếp theo.

### Bài 4 — Đếm requests

Client GET HTTP /docs, nhận 308 HTTPS /docs, rồi GET HTTPS và nhận 200. Có bao nhiêu HTTP requests và redirects đã theo?

**Đáp án:** **2 requests**, **1 redirect đã theo**. Nếu browser đã có HSTS và upgrade trước network, có thể chỉ có request HTTPS trên mạng.

### Bài 5 — 301 và POST

Một POST API gửi tới HTTP được 301 Location HTTPS. Có bảo đảm client POST lại ở HTTPS không?

**Đáp án:** **Không.** User agent có thể chuyển POST thành GET khi theo 301. Nếu cần giữ method, cân nhắc 308, nhưng tốt nhất gửi POST HTTPS ngay từ đầu để không lộ body qua HTTP.

### Bài 6 — 308 và request body

POST dùng one-shot stream nhận 308 HTTPS. Có chắc client tự gửi lại nguyên body không?

**Đáp án:** **Không.** 308 giữ method nếu theo, nhưng body có thể không replayable. Client có thể dừng thay vì gửi request sai.

### Bài 7 — 303 với PRG

POST checkout thành công, server muốn browser GET trang biên nhận. Dùng 303 hay 308?

**Đáp án:** **303 See Other** diễn đạt việc truy xuất resource kết quả. 308 giữ POST, không phù hợp với trang biên nhận chỉ hỗ trợ GET.

### Bài 8 — Relative Location có ép HTTPS không?

Base **http://example.com/old**, Location **/new**. URI đích dùng scheme gì?

**Đáp án:** **http://example.com/new**, vẫn là HTTP. Relative path không tự đổi scheme; cần absolute HTTPS URI hoặc browser HSTS áp dụng riêng.

### Bài 9 — Network-path reference

Base **http://example.com/old**, Location **//www.example.com/new**. URI đích có HTTPS không?

**Đáp án:** **Không.** URI đích là **http://www.example.com/new**, vì network-path reference kế thừa scheme của base.

### Bài 10 — Fragment khi ép HTTPS

User đang mở **http://example.com/docs#install**, server 308 Location **https://example.com/docs**. Fragment nào có thể ở URL cuối?

**Đáp án:** **#install** được kế thừa theo quy tắc HTTP 3xx khi Location không có fragment. Fragment không tự được gửi trong HTTP request target.

### Bài 11 — Browser có HSTS

Browser có HSTS policy cho example.com, user nhập **http://example.com/a**. Có phải lúc nào browser cũng phải nhận HTTP 301 từ port 80 rồi mới mở HTTPS?

**Đáp án:** **Không.** Browser có thể nâng URL trước network request, không gửi HTTP cổng 80.

### Bài 12 — HSTS header trên HTTP

Server gửi **Strict-Transport-Security: max-age=31536000** trong response qua HTTP không an toàn. Browser có nên tin để cài HSTS không?

**Đáp án:** **Không.** Chính sách HSTS phải được nhận qua HTTPS hợp lệ theo quy tắc. Header qua HTTP không đáng tin.

### Bài 13 — HSTS first-visit problem

Website chỉ dựa vào 301 HTTP→HTTPS và HSTS được gửi khi đến HTTPS lần đầu. Request HTTP đầu tiên đã được TLS bảo vệ chưa?

**Đáp án:** **Chưa.** Nếu browser chưa có HSTS state/preload, request HTTP đầu tiên vẫn đi không có TLS. Cần HTTPS URL ban đầu và cân nhắc preload khi đáp ứng các điều kiện vận hành.

### Bài 14 — includeSubDomains

Parent domain gửi HSTS **includeSubDomains**, nhưng **legacy.example.com** chỉ phục vụ HTTP. Rủi ro?

**Đáp án:** Browser áp HSTS có thể buộc dùng HTTPS cho legacy.example.com và gặp lỗi kết nối/chứng chỉ. Phải kiểm kê, nâng cấp các subdomains trước rollout.

### Bài 15 — preload chỉ bằng token

Server gửi header có token **preload**. Có chắc hostname lập tức có mặt trong mọi browser preload list không?

**Đáp án:** **Không.** Cần đáp ứng quy trình/yêu cầu preload và được phân phối qua browser; token một mình không tự đăng ký.

### Bài 16 — max-age=0

Một host thuộc HSTS preload list gửi **Strict-Transport-Security: max-age=0** qua HTTPS. Có bảo đảm browser xóa ngay mọi HSTS áp dụng không?

**Đáp án:** **Không.** Header có thể xóa HSTS state động cho host theo quy tắc, nhưng entry preload hoặc chính sách parent với includeSubDomains có thể vẫn áp dụng.

### Bài 17 — Port 8080 và HSTS

Browser có HSTS cho example.com; user mở **http://example.com:8080/test**. Có chắc browser đổi port sang 443 không?

**Đáp án:** **Không.** Với cổng HTTP không phải 80, HSTS upgrade có thể giữ port 8080 khi đổi scheme sang HTTPS. Endpoint :8080 cần hỗ trợ TLS nếu muốn tương thích.

### Bài 18 — TLS termination loop

Browser gửi HTTPS tới gateway, gateway forward HTTP nội bộ, backend luôn trả 308 về đúng public HTTPS URL. Root cause?

**Đáp án:** Backend nhầm **upstream HTTP scheme** với **public HTTPS scheme**. Cần xác định đúng trusted forwarded proto hoặc chỉ thực thi HTTPS redirect tại gateway.

### Bài 19 — X-Forwarded-Proto giả mạo

Backend tin bất kỳ **X-Forwarded-Proto** nào từ client để quyết định có redirect không. Rủi ro?

**Đáp án:** Client có thể giả mạo giá trị để bỏ qua/misroute HTTPS policy. Edge phải xóa/ghi đè headers không tin cậy và backend chỉ trust proxy đã phê duyệt.

### Bài 20 — Host header tạo Location

Gateway xây Location bằng **"https://" + Host + path** cho mọi request Host. Có an toàn mặc định không?

**Đáp án:** **Không.** Host chưa được validate có thể bị điều khiển, gây host-header injection/open redirect. Nên dùng canonical public hostname cấu hình sẵn hoặc allowlist hợp lệ.

### Bài 21 — Redirect tới upstream internal

Browser truy cập **https://app.example.com/v1/order**, backend trả **Location: http://app-service:8080/order**. Vấn đề?

**Đáp án:** Location chứa hostname nội bộ, có thể không phân giải từ Internet và còn downgrade HTTPS→HTTP. Cần tạo URI đích theo public scheme/host/path prefix.

### Bài 22 — TLS certificate ở host đích

Một 308 chuyển **https://old.example.com** tới **https://new.example.net**. Có thể dùng chứng chỉ đúng cho old.example.com để xác thực new.example.net không?

**Đáp án:** **Không.** TLS certificate được xác minh đối với hostname đích. Không bỏ certificate validation để theo redirect.

### Bài 23 — Cache 308

Origin đã xóa rule 308 nhưng một số browser vẫn tự đi tới hostname đích cũ. Có thể do đâu?

**Đáp án:** 308 permanent redirect có thể đã được cache hoặc ghi nhớ ở browser/CDN/proxy. Cần kiểm tra freshness, cache directives và các lớp caching, không chỉ code origin hiện tại.

### Bài 24 — Cache 307

307 có **Cache-Control: private, max-age=30**. Có đúng “temporary redirect không bao giờ cache được” không?

**Đáp án:** **Không.** 307 có thể được cache khi đủ điều kiện và có freshness rõ ràng. Temporary mô tả tính lâu dài URI, không tự cấm caching.

### Bài 25 — Cookie Secure

Browser có session cookie Secure của example.com. HTTP URL được nâng lên HTTPS. Có phải mọi cookie của các hostname khác cũng tự được gửi theo không?

**Đáp án:** **Không.** Cookie vẫn tuân Domain, Path, Secure, SameSite và các browser policies; HSTS không thay đổi phạm vi cookie sang domain khác.

### Bài 26 — CORS và HTTP redirect

Trang HTTPS gọi fetch tới HTTP API, trông chờ server 301 sang HTTPS. Fetch có chắc luôn được chạy theo rồi trả body thành công không?

**Đáp án:** **Không.** Browser có thể áp mixed-content/CORS/Fetch policies trước hoặc trong redirect. Gọi HTTPS API URL ngay từ đầu và kiểm tra CORS ở origin đích.

### Bài 27 — curl kiểm tra server 308

Muốn xem raw HTTP response đầu mà chưa follow Location, lệnh nào phù hợp?

**Đáp án:**

~~~bash
curl -i -v 'http://app.example.com/docs'
~~~

Chỉ thử hostname bạn có quyền kiểm tra. Nếu curl nhận response 308, nó có thể in Location mà chưa gửi GET mới vì không dùng **-L**.

### Bài 28 — curl -I

Vì sao dùng **curl -I** không đủ chứng minh redirect của POST/PUT đã bảo toàn method và body?

**Đáp án:** Vì **-I** thường tạo **HEAD request**. Phải thử đúng method/content, quan sát request tại URI đích và chính sách của client.

### Bài 29 — Java HttpClient và HSTS

Một ứng dụng Java tạo URI **http://api.example.com/payments** và dùng Redirect.NORMAL. Có nên dựa vào HSTS đã lưu trong Chrome để bảo vệ request Java không?

**Đáp án:** **Không.** Java HttpClient không mặc nhiên sử dụng browser HSTS state. Hãy dùng HTTPS URI ngay từ đầu và áp security policy tường minh.

### Bài 30 — Thiết kế đầy đủ cho gateway và backend

Hệ thống có:

~~~text
Browser -> HTTPS -> Gateway -> HTTP internal -> Spring
~~~

Yêu cầu: ép HTTPS public, không loop, đảm bảo POST API không lộ mật khẩu/thanh toán, bật HSTS an toàn và quản lý canonical URL. Hãy nêu thiết kế tối thiểu.

**Đáp án:** Dùng HTTPS public URLs ngay từ client; gateway/ngõ public quản lý TLS và HTTP→HTTPS redirect, chọn status hợp contract (301/308 khi permanent, tránh làm đổi POST nếu cần giữ method); cấu hình canonical hostname và Location public; chỉ trust Forwarded/X-Forwarded-* do gateway kiểm soát; Spring không tự redirect về cùng public HTTPS dựa trên upstream HTTP; kiểm thử TLS certificates, auth/cookie scope, body replay, cache và redirect loops. Phát HSTS qua HTTPS với max-age rollout có kiểm soát; chỉ thêm includeSubDomains/preload sau kiểm kê và kiểm chứng toàn bộ phạm vi. Với API POST nhạy cảm, **không bắt đầu bằng HTTP rồi trông chờ redirect bảo vệ nội dung**.

## 20. Tổng kết

~~~text
              Người dùng / HTTP client
                         |
                         v
             URL http://host/path ?
                         |
       +-----------------+------------------+
       |                                    |
 Browser đã có HSTS?                 Chưa có HSTS
       |                                    |
       v                                    v
 Nâng thành HTTPS                    Request HTTP tới edge
 TRƯỚC network                               |
       |                                      v
       |                           301/308 Location HTTPS
       |                                      |
       +-----------------+--------------------+
                         |
                         v
                 HTTPS public endpoint
                         |
                         v
                    TLS validation
                         |
                         v
                 Edge / Gateway / CDN
                         |
                Trusted Forwarded info
                         |
                         v
                  Application server
                  (thấy public HTTPS)
                         |
                 200 / 303 / 4xx / ...
                         |
                         v
                    Client xử lý
~~~

**Tám điểm cần nhớ:**

1. **Redirect do server/gateway là một HTTP response 3xx + Location**, còn **HSTS có thể nâng URL ngay trong browser** mà không cần response HTTP 3xx trên mạng.
2. **Chọn một tầng chủ đạo chịu trách nhiệm HTTPS enforcement**, thống nhất public scheme/host giữa CDN, gateway và backend để tránh loop.
3. **HTTP→HTTPS sau khi đã gửi request HTTP không bảo vệ ngược request đầu**. Client chứa dữ liệu nhạy cảm phải dùng HTTPS ngay từ đầu.
4. **301/302 có thể làm POST thành GET; 307/308 giữ method nếu client theo**, nhưng việc replay body có thể thất bại và không thay thế idempotency.
5. **Location phải đúng HTTPS URL public** nếu request ban đầu có thể là HTTP. Relative Location **/path** tự giữ scheme của base URI.
6. **Forwarded/X-Forwarded-* chỉ đáng tin ở ranh giới proxy đã kiểm soát**, không phản chiếu Host không tin cậy thành URL redirect.
7. **HSTS phải được gửi qua HTTPS hợp lệ**, tăng max-age có kiểm soát; includeSubDomains/preload chỉ dùng sau khi kiểm kê và chuẩn bị rollback.
8. **Cache, TLS certificates, credentials, CORS và HTTP method/body phải được kiểm tra ở từng hop**, không chỉ nhìn final URL hoặc status cuối.

Một chính sách **bắt buộc HTTPS** thành công không chỉ là chuyển thanh địa chỉ thành **https://**. Nó còn đòi hỏi **một đường truyền được bảo vệ đúng từ đầu, public URI nhất quán, một nguồn quyết định redirect rõ ràng, metadata proxy đáng tin và client xử lý request tiếp theo đúng ngữ nghĩa HTTP**.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 3xx redirects, Location, GET/POST/HEAD và 301/302/303/307/308.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cacheability, freshness, Cache-Control, Vary và cache key.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS policy, max-age, includeSubDomains, secure transport và scheme upgrade.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI reference resolution, authority, userinfo, query và fragment.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message syntax, Host, status line và framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): :scheme, :authority và pseudo-headers HTTP/2.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics qua QUIC.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): forwarded proto, host và proxy metadata.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookie scope, Domain, Path, Secure.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): browser redirects, mixed-content interaction, credentials và CORS.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing, scheme, host, origin.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security): thực hành HSTS và includeSubDomains.
- [MDN — HTTP redirects](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): redirect codes và behavior client.
- [HSTS Preload](https://hstspreload.org/): chương trình preload, tiêu chí và submission/rollback guidance.
- [NGINX — ngx_http_rewrite_module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html): return, rewrite, redirect status.
- [NGINX — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): add_header và always.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, proxy_set_header và reverse proxy.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): thiết lập status và Location tường minh.
- [Spring Boot — Forward Headers](https://docs.spring.io/spring-boot/reference/how-to/webserver.html): cơ chế cấu hình forwarded headers trong ứng dụng Spring Boot.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): Redirect.NEVER, NORMAL, ALWAYS.
- [Java SE 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parse/resolve URI.
- [curl manual](https://curl.se/docs/manpage.html): --location, --proto-redir, --max-redirs, --verbose, --hsts.









