# Cookie, session và khác biệt giữa client trình duyệt với Java client

Một hệ thống tích hợp gọi API quản lý đơn hàng. Từ trình duyệt, người dùng đăng nhập một lần và có thể truy cập trang danh sách đơn hàng ở các request tiếp theo. Nhưng khi lập trình **JDK HttpClient** hoặc **Spring WebClient**, request thứ hai trả **401 Unauthorized** dù request đăng nhập trước đó thành công. Nhóm phát triển phát hiện máy chủ đã gửi **Set-Cookie: JSESSIONID=...**, nhưng Java client không tự lưu và phát lại cookie theo cách mà trình duyệt đang làm. Một lỗi khác nguy hiểm hơn: dùng chung một cookie store cho nhiều tenant và vô tình gửi session của tenant A khi xử lý yêu cầu của tenant B.

**Cookie** là một cơ chế lưu và gửi lại một số cặp tên/giá trị trong HTTP, còn **session** là trạng thái giao tiếp/đăng nhập mà ứng dụng hoặc máy chủ liên kết với một định danh. **Trình duyệt** có cookie jar, quy tắc domain/path/Secure/HttpOnly/SameSite, các chính sách privacy và các cơ chế liên quan như CORS/CSRF. **Java HTTP client** là một thành phần lập trình: cookie handling có thể **không bật mặc định**, hoặc phụ thuộc cookie manager, request factory, transport và cấu hình của từng ứng dụng. Không nên suy luận rằng một Java client sẽ hoạt động như Chrome/Firefox chỉ vì cả hai dùng HTTPS.

Bài học thuộc chương **Cookie và cache** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module hướng dẫn thiết kế HTTP client tin cậy cho tích hợp dịch vụ, từ URI, headers, methods/responses đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Trọng tâm bài là **Cookie, session và khác biệt giữa client trình duyệt với Java client**; phần cache được trình bày để phòng tránh rò dữ liệu cá nhân khi phản hồi phụ thuộc cookie/session.

Sau bài học, bạn có thể:

1. Phân biệt **Set-Cookie**, **Cookie**, **cookie jar**, **session ID**, **server-side session**, **access token** và **browser storage**.
2. Giải thích các thuộc tính **Domain, Path, Expires, Max-Age, Secure, HttpOnly, SameSite**, host-only cookie và cookie prefixes.
3. Hiểu điều gì trình duyệt tự động xử lý và điều gì Java HTTP clients **không cam kết tự xử lý**.
4. Chọn giữa **session cookie** và **OAuth Bearer token** theo API contract, không gửi nhầm credential.
5. Quản lý cookie bằng **JDK HttpClient/CookieManager**, **Spring RestClient/RestTemplate**, **WebClient** và **OkHttp**.
6. Phân biệt **CORS, SameSite, CSRF**, vì sao Java client không bị trình duyệt ép chính sách nhưng vẫn phải kiểm soát bảo mật.
7. Thiết kế **cookie isolation** theo origin, tenant, user/service identity, redirects và connection pool.
8. Hiểu các tác động tới **HTTP cache**, Cache-Control, Vary, Set-Cookie và dữ liệu cá nhân hóa.
9. Kiểm thử Set-Cookie/Cookie qua socket, expire/logout, cross-origin và **không rò session**.

> **Phiên bản tham chiếu:** Java 17+, Spring Framework 6.x, Reactor Netty và OkHttp 4.x (một số API đổi theo dòng 5.x). Chính sách cookie trình duyệt thay đổi theo trình duyệt, phiên bản và chế độ riêng tư; phần ví dụ tách **hành vi theo chuẩn** khỏi **chính sách từng implementation**. Cookie và session ID trong ví dụ là giá trị giả, không dùng được để đăng nhập hệ thống thật.

## 1. Cơ chế HTTP Cookie trong một vòng request/response

Cookie được đưa từ server tới client qua **Set-Cookie** và được client gửi lại trong **Cookie** ở những requests phù hợp. Thông thường server phát hành một định danh phiên không đoán được, rồi lưu trạng thái phiên phía server hoặc mã hóa trạng thái theo một thiết kế cụ thể.

~~~mermaid
sequenceDiagram
    participant U as Browser / Java client
    participant A as Web application
    participant S as Session store
    U->>A: POST /login với credential hợp lệ
    A->>S: Tạo session id ngẫu nhiên và trạng thái đăng nhập
    S-->>A: Session mới
    A-->>U: 200 và Set-Cookie: sid=...; Path=/; Secure; HttpOnly
    U->>U: Cookie jar lưu cookie theo policy
    U->>A: GET /orders với Cookie: sid=...
    A->>S: Tra session bằng sid và kiểm tra quyền
    S-->>A: User/session context
    A-->>U: 200 danh sách đơn hàng
~~~

**Set-Cookie** thuộc response; **Cookie** thuộc request. Không nên gửi chính header Set-Cookie như request header để mong server tái tạo phiên.

### 1.1. Ví dụ HTTP tối giản

Phản hồi đăng nhập:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: sid=example-random-id; Path=/; Secure; HttpOnly; SameSite=Lax

{"authenticated":true}
~~~

Request tiếp theo:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Accept: application/json
Cookie: sid=example-random-id
~~~

Cookie request **chỉ chứa cặp tên=giá trị** được chọn, không lặp lại các thuộc tính **Secure**, **HttpOnly**, **SameSite** hoặc **Path**. Các thuộc tính của Set-Cookie được **user agent/cookie store** dùng để quyết định **khi nào** gửi cookie.

### 1.2. Session ID không phải toàn bộ session

~~~text
Trên client:
  sid=example-random-id

Trên server (minh họa):
  sessionStore[sid] = {
    principal: user-123,
    tenant: tenant-A,
    expiresAt: ...,
    csrfContext: ...,
    permissionsSnapshot: ...
  }
~~~

Giá trị sid là **credential mang quyền truy cập phiên** trong thời gian phiên hợp lệ. Nó không nhất thiết chứa thông tin người dùng ở dạng có thể đọc được. Một số hệ thống dùng cookie chứa **signed/encrypted stateless session data** thay vì lưu mọi trạng thái ở server; khi đó cơ chế xác thực chữ ký, mã hóa, thu hồi và giới hạn kích thước khác đi. **Đừng mặc định mọi cookie session đều là JWT hoặc mọi session đều server-side.**

### 1.3. Cookie có thể không liên quan đăng nhập

Các cookie khác nhau có thể phục vụ:

| Loại | Ví dụ | Vai trò |
| --- | --- | --- |
| **Session authentication** | sid, JSESSIONID | Liên kết request với phiên đăng nhập. |
| **Preference** | locale=vi, theme=dark | Ngôn ngữ, giao diện, tùy chọn. |
| **CSRF-related token** | XSRF-TOKEN | Hỗ trợ bảo vệ thay đổi trạng thái theo cơ chế cụ thể. |
| **Routing/sticky session** | lb-route=zone-a | Gợi ý load balancer/ingress chọn backend. |
| **Analytics/attribution** | analytics-id | Theo dõi, phụ thuộc consent/privacy policy. |
| **Experiment flag** | exp=A | Giữ trải nghiệm thử nghiệm ổn định. |

Chỉ vì có Cookie header không có nghĩa request đã được xác thực. Server phải kiểm tra session, expiry, revoked state và quyền truy cập tài nguyên.

### 1.4. Một response có thể có nhiều Set-Cookie

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=s123; Path=/; Secure; HttpOnly
Set-Cookie: locale=vi; Path=/; Max-Age=86400
~~~

**Set-Cookie thường được gửi thành nhiều field lines riêng**. Không tùy tiện nối mọi Set-Cookie bằng dấu phẩy: thuộc tính **Expires** có thể chứa dấu phẩy, khiến parser ngây thơ tách sai. Dùng cookie parser/library hoặc API **headers().allValues("Set-Cookie")** khi cần xem nhiều field values, và để cookie store quản lý đúng RFC.

## 2. Cookie, session, Bearer token và connection là các khái niệm khác nhau

| Khái niệm | Lưu/truyền ở đâu? | Có tự đồng nghĩa với đăng nhập? |
| --- | --- | --- |
| **Cookie** | Set-Cookie từ server, Cookie trong request. | Không. Có thể chỉ là preference. |
| **Session** | Trạng thái logic tại server hoặc cơ chế session được ký/mã hóa. | Chỉ khi được xác minh và còn hạn. |
| **Session ID** | Thường trong cookie; cũng có hệ thống legacy đặt ở URL. | Là bearer-like secret, không tự chứng minh quyền nếu server không validate. |
| **OAuth access token** | Thường Authorization: Bearer trên resource API. | Token cấp quyền theo audience/scope; không giống cookie session. |
| **Refresh token** | Token provider dùng với authorization server. | Không gửi như Cookie hay API Bearer tùy tiện. |
| **HTTP connection** | TCP/TLS, có thể reuse hoặc HTTP/2 multiplexing. | **Không phải session đăng nhập.** |

Một HTTP connection có thể phục vụ nhiều requests và HTTP/2 streams; cookie thuộc **từng HTTP request** chứ không gắn vĩnh viễn vào TCP socket. Ngược lại, một session có thể tồn tại qua rất nhiều connections khác nhau. Đừng dựa trên việc **pool connection được reuse** để suy rằng đã lưu cookie hoặc session.

### 2.1. Cookie authentication và Authorization header

Hai kiểu hợp lệ theo contract:

~~~http
GET /account HTTP/1.1
Host: portal.example.com
Cookie: sid=example-session
~~~

~~~http
GET /v1/inventory HTTP/1.1
Host: api.example.com
Authorization: Bearer example-access-token
~~~

API có thể dùng một trong hai hoặc thiết kế hỗ trợ cả hai, nhưng **không được tự chuyển đổi** access token sang Cookie hoặc session ID sang Bearer header nếu API không định nghĩa. Một token hợp lệ không tự có audience/scope đúng cho mọi upstream.

### 2.2. Browser session không phải Java process session

Trình duyệt thường giữ cookie jar theo browser profile/partition chính sách; một ứng dụng Java backend có **scope của object CookieManager/CookieJar** do lập trình viên chọn. Nếu object đó là singleton dùng cho mọi tenants hoặc requests, cookie state sẽ trở thành shared mutable credential state.

Trong HTTP gateway multi-tenant, sai lầm nghiêm trọng là:

~~~text
Thread A tenant A: POST /login, store sid=A
Thread B tenant B: GET /orders, automatically use sid=A
~~~

Một **cookie jar chung** có thể làm rò session giữa users, ngay cả khi các threads khác nhau và cả hai đều gọi cùng API origin. Cần phân tách **session jar theo identity/tenant** hoặc tránh cookie auth trong dịch vụ dùng Bearer/explicit credentials.

### 2.3. Cookie auth có thể tồn tại cùng CSRF

Trình duyệt tự đính kèm cookie khi request phù hợp với cookie policy; điều này tạo cơ sở cho **Cross-Site Request Forgery (CSRF)** nếu server chấp nhận yêu cầu thay đổi trạng thái chỉ dựa trên ambient session cookie. **Java clients không bị browser SameSite/CORS tự động áp**, nhưng nếu gọi một endpoint yêu cầu CSRF token, client vẫn phải thực hiện contract thay vì tắt CSRF server-side bừa bãi.

## 3. Thuộc tính Set-Cookie và phạm vi cookie

Một Set-Cookie có thể có các thuộc tính:

~~~http
Set-Cookie: __Host-sid=example-opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
~~~

Giá trị cookie là dữ liệu do server tạo, còn các thuộc tính xác định nơi, thời gian và cách user agent có thể gửi cookie.

| Thuộc tính | Ý nghĩa chính | Điều dễ nhầm |
| --- | --- | --- |
| **Name=Value** | Cặp tên/giá trị của cookie. | Không nhất thiết là dữ liệu không nhạy cảm. |
| **Domain** | Phạm vi host/domain được chấp nhận. | Bỏ Domain tạo **host-only cookie**, không tự chia sẻ cho subdomains. |
| **Path** | Giới hạn paths mà cookie được chọn gửi theo quy tắc path-match. | **Không phải biên bảo mật** giữa ứng dụng cùng hostname. |
| **Secure** | Cookie chỉ được gửi trên secure transport theo user agent policy, thường HTTPS. | Không thay TLS certificate validation. |
| **HttpOnly** | Không cho scripts trên trang đọc qua API như document.cookie. | Không ngăn trình duyệt tự gửi cookie trong requests. |
| **Expires** | Mốc hết hạn tuyệt đối theo HTTP cookie semantics. | Đồng hồ/browser restoration có thể ảnh hưởng thực tế. |
| **Max-Age** | Thời hạn tính bằng giây; thường ưu tiên hơn Expires nếu cùng có. | Giá trị 0 hoặc âm thường xóa cookie. |
| **SameSite** | Hạn chế gửi cookie trong ngữ cảnh site khác. | **Không phải** origin allowlist tuyệt đối hay CSRF defense duy nhất. |
| **Partitioned** | Phân tách cookie theo top-level site trong cơ chế được hỗ trợ. | Không có nghĩa mọi Java CookieStore hỗ trợ CHIPS. |

### 3.1. Host-only khác Domain cookie

Server **api.example.com** trả:

~~~http
Set-Cookie: sid=host-only; Path=/; Secure; HttpOnly
~~~

Không có **Domain** → cookie có host-only scope theo cookie model: gửi tới **api.example.com**, không tự gửi cho **shop.api.example.com** hoặc **files.example.com**.

Nếu server trả:

~~~http
Set-Cookie: pref=vi; Domain=example.com; Path=/; Secure
~~~

Cookie có thể được gửi tới **example.com** và các subdomains khớp quy tắc Domain, nếu user agent chấp nhận. Dấu chấm đầu **Domain=.example.com** thường bị bỏ qua trong cookie semantics hiện đại; đừng dùng nó làm yếu tố security khác biệt.

Một server **api.example.com** không được đặt tùy ý **Domain=evil.example.net** hoặc public suffix như **com**; browser có quy tắc chặn, nhưng behavior của Java cookie implementations phải được **kiểm thử/giới hạn bằng policy riêng**. Đừng tin Set-Cookie Domain chỉ vì nó đến từ HTTPS server.

### 3.2. Path chỉ giới hạn việc gửi, không phân quyền

~~~http
Set-Cookie: admin-session=example; Path=/admin; Secure; HttpOnly
~~~

Path matching giúp chọn cookie cho requests như **/admin/users** nhưng không tự tạo một ranh giới bí mật vững chắc giữa các ứng dụng dùng cùng origin. Một script/resource ở path khác có thể tương tác theo các cơ chế web, và cookie có thể bị xử lý trong những trường hợp ngoài kỳ vọng. **Không dùng Path thay authorization hoặc tenant isolation.**

### 3.3. Max-Age, Expires và session cookie

~~~http
Set-Cookie: sid=A; Path=/; Secure; HttpOnly; Max-Age=1800
Set-Cookie: locale=vi; Path=/; Expires=Wed, 01 Jan 2031 00:00:00 GMT
~~~

- **Max-Age=1800** biểu thị 30 phút theo cookie semantics.
- **Expires** là HTTP date; dấu phẩy trong ngày tháng cho thấy vì sao không thể gộp Set-Cookie bằng cách split theo comma.
- Nếu không có Max-Age/Expires, cookie được xem là **session cookie** phía user agent. Browser session restore có thể duy trì nó qua quá trình đóng/mở theo cài đặt; đừng hứa “đóng browser chắc chắn hủy đăng nhập”.
- Cookie hết hạn ở client **không đồng nghĩa** server đã xóa server-side session trong bộ lưu trữ của nó.

### 3.4. Xóa cookie phải khớp Name + Domain + Path

Logout thường phát:

~~~http
Set-Cookie: sid=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

Để xóa đúng cookie, server cần dùng **Name, Domain và Path tương ứng** với cookie đã thiết lập. Nếu cookie ban đầu ở **Path=/app** nhưng logout dùng **Path=/**, user agent có thể coi chúng là hai cookies khác nhau và cookie cũ vẫn tồn tại.

**Logout bảo mật** cần cả phía server **invalidate/revoke session** nếu có server-side state, không chỉ yêu cầu browser xóa cookie. Một cookie đã bị copy ra khỏi browser vẫn có thể được kẻ khác replay cho tới khi server không còn chấp nhận nó.

### 3.5. Secure và HttpOnly bảo vệ những điều khác nhau

**Secure** hướng tới hạn chế gửi cookie qua kết nối không bảo mật. **HttpOnly** hạn chế scripts trong trình duyệt đọc cookie; nó **không ngăn** Java code, reverse proxy, server logs hoặc một kẻ có quyền đọc raw HTTP response nhìn thấy Set-Cookie. HttpOnly cũng **không ngăn CSRF**, vì browser vẫn có thể tự kèm cookie trong những requests phù hợp.

Một cookie session nhạy cảm nên kết hợp **HTTPS, Secure, HttpOnly, SameSite thích hợp, session rotation, expiry ngắn và authorization server-side** theo threat model.

### 3.6. Cookie prefixes làm giảm lỗi cấu hình

Các browser hỗ trợ cookie name prefixes có các yêu cầu điển hình:

- **__Secure-**: cần cookie **Secure** được thiết lập từ secure context theo quy tắc browser.
- **__Host-**: cần **Secure**, **Path=/** và **không có Domain**, giúp cookie gắn chặt với host origin thay vì chia sẻ sang subdomain.

~~~http
Set-Cookie: __Host-sid=opaque-test; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

Một Java CookieManager không nên được giả định tự triển khai mọi **prefix requirement** của trình duyệt. Nếu Java client phải dựa vào những đảm bảo này, kiểm tra implementation hoặc áp policy ở server và application.

## 4. SameSite, site, origin và chính sách trình duyệt

**Origin** là bộ **scheme + host + port**. **Site** trong SameSite là một khái niệm khác, thường liên quan tới scheme và registrable domain/eTLD+1 theo mô hình schemeful same-site hiện đại.

Ví dụ **https://shop.example.com** và **https://api.example.com** có thể là **same-site nhưng khác origin**. Hai địa chỉ đó vẫn thuộc origins khác nhau cho **CORS**, dù có thể same-site đối với SameSite cookie.

### 4.1. SameSite=Strict, Lax, None

| Giá trị | Hành vi định hướng của browser | Ghi chú |
| --- | --- | --- |
| **Strict** | Hạn chế mạnh cookie trong các ngữ cảnh cross-site. | Có thể ảnh hưởng điều hướng từ website ngoài tới ứng dụng. |
| **Lax** | Cho một số trường hợp navigation top-level phù hợp, đặc biệt safe methods, nhưng hạn chế nhiều cross-site subrequests. | Không phải tuyệt đối cấm mọi cross-site GET. |
| **None** | Cho phép cookie trong ngữ cảnh cross-site theo browser/privacy policies. | Browser hiện đại thường yêu cầu **Secure**. |
| **Không ghi SameSite** | Default thay đổi theo browser/phiên bản. | Nhiều browser áp Lax-by-default, nhưng không coi là điều kiện bất biến. |

SameSite còn phụ thuộc **redirect chain, top-level site, request method, browser policy và cookie partitioning**. Một Java HTTP client không có navigation context của browser nên không nên tự gắn nhãn “đang same-site” dựa trên một URL đơn lẻ.

### 4.2. SameSite là cơ chế giảm thiểu CSRF, không thay CSRF token

Nếu browser tự gửi session cookie cùng một POST thay đổi trạng thái, server có thể bị CSRF trừ khi có các rào chắn thích hợp. Tùy ứng dụng, kết hợp:

- **CSRF synchronizer token** hoặc cơ chế double-submit được thiết kế đúng.
- **SameSite=Lax/Strict** phù hợp.
- Kiểm tra **Origin/Referer** theo policy, đặc biệt với unsafe methods.
- Không cho thay đổi trạng thái bằng GET.
- Kiểm tra authentication/authorization và content type đúng contract.

Không có một thuộc tính cookie đơn lẻ đủ thay thế mọi biện pháp. Một ứng dụng API chỉ dùng Authorization Bearer **không tự động nhận cookie từ browser** có threat model CSRF khác với web app dựa trên ambient session cookie.

### 4.3. Browser privacy và third-party cookies

Trình duyệt có thể hạn chế cookie bên thứ ba, áp partitioning, tracking protection hoặc yêu cầu Storage Access API/consent. Những chính sách này thay đổi theo browser và cấu hình người dùng. **Không coi một workflow dựa vào third-party cookies là chắc chắn hoạt động trên mọi browser**, ngay cả khi cookie có SameSite=None; Secure.

**Java HTTP clients không tự kế thừa browser profile, privacy settings hoặc third-party-cookie blocking**. Nếu cần mô phỏng behavior browser, integration test bằng browser thật có thể cần thiết; unit tests Java cookie jar không đủ để xác nhận.

## 5. Trình duyệt và Java HTTP client khác nhau ở đâu?

### 5.1. So sánh theo từng trách nhiệm

| Khía cạnh | Trình duyệt web | Java HTTP client |
| --- | --- | --- |
| **Cookie jar** | Thường có sẵn trong browser profile và có partition/privacy policies. | Có thể **không có** nếu chưa cấu hình CookieManager/CookieJar hoặc tầng integration. |
| **Tự lưu Set-Cookie** | Theo domain/path/expiry/security policy và quyền lưu trữ. | Phụ thuộc cookie handler của HTTP implementation; không mặc nhiên. |
| **Tự gửi Cookie** | Browser chọn cookie phù hợp request và context. | Chỉ khi có store/handler hoặc lập trình viên set Cookie. |
| **SameSite** | Tính theo site, navigation, method và browser rules. | Không giả định tự tái hiện semantics browser. |
| **HttpOnly** | Chặn scripts như document.cookie đọc cookie. | Java code có thể truy cập CookieStore nếu được phép. |
| **CORS** | Browser áp cross-origin reading/credentials policy lên JavaScript. | JDK/RestClient/WebClient/OkHttp **không phải browser**, không có CORS enforcement mặc định. |
| **CSRF** | Browser tự gửi ambient session cookies; server cần chống CSRF cho các endpoints phù hợp. | Java client chủ động gửi cookie; nếu server yêu cầu CSRF token vẫn phải cung cấp. |
| **Redirects** | Browser xử lý navigation, cookies và credential policies của mình. | Redirect defaults tùy client/transport; phải kiểm soát per-hop. |
| **Cookie persistence** | Có thể tồn tại qua khởi động lại, theo profile/expiry/privacy. | Có thể chỉ lưu memory cho vòng đời Java object. |
| **Cache** | Có HTTP cache, partitioning và nhiều chính sách browser. | Caching không mặc định thống nhất; tùy thư viện/config. |
| **Multi-user isolation** | Browser profile hoặc container context mang ranh giới nhất định. | Ranh giới do application thiết kế: CookieManager, session key, client instance. |

**Kết luận trực tiếp:** Nếu dùng Java client gọi endpoint trả Set-Cookie rồi request thứ hai mất session, hãy kiểm tra **cookie store được cấu hình và tái sử dụng đúng identity**. Không cố sửa bằng cách nới CORS vì CORS không quản lý cookie jar của Java.

### 5.2. CORS không phải cơ chế bảo vệ HTTP server trước Java client

Trong trình duyệt, JavaScript từ **https://shop.example.com** gọi API **https://api.example.com** là một **cross-origin fetch**. Browser áp CORS, có thể cần cấu hình credentials mode và các headers **Access-Control-Allow-Origin**/**Access-Control-Allow-Credentials** thích hợp để JavaScript đọc response. Browser còn có preflight cho một số requests.

Một Java WebClient gọi cùng URL **không tự bị CORS chặn**. Nó có thể gửi request mà không cần Access-Control-Allow-Origin; server vẫn phải xác minh authentication và authorization, vì CORS không phải một hàng rào ngăn non-browser clients truy cập API.

### 5.3. Credentials mode trong browser

Ví dụ browser JavaScript:

~~~javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});

if (!response.ok) {
  throw new Error("Profile request failed");
}
const profile = await response.json();
~~~

**credentials: "include"** yêu cầu browser có thể gửi credentials theo cookie/credentials policies khi cross-origin; nó **không ghi đè SameSite, Secure, third-party cookie restrictions hoặc CORS server policy**. Nếu server trả CORS headers sai, request network có thể đã diễn ra nhưng JavaScript không được đọc response.

### 5.4. Java không tự có browser navigation context

Một **WebClient.get()** không biết top-level document nào đang mở, trang nào đã điều hướng, same-site context là gì hoặc user đã đồng ý third-party cookie hay chưa. Vì vậy, nếu port code browser fetch sang Java:

- Chọn explicit **cookie/session storage** thay vì mong giống browser.
- Chọn đúng **authentication flow**; OAuth browser login không đơn giản là POST username/password rồi lấy cookie.
- Kiểm tra redirects và domain/path để tránh lộ cookie.
- Test quyền và CSRF requirements tại server.
- Không lấy cookie từ browser profile của người dùng rồi nhúng vào Java backend.

### 5.5. Không dùng browser session cookie như API key dài hạn

Copy cookie **sid=...** từ DevTools sang chương trình Java có thể chạy thử nhưng là thiết kế nguy hiểm: cookie có thể hết hạn, bị rotate hoặc chứa quyền truy cập phiên của người dùng thật. Không lưu cookie sản xuất trong scripts/CI, source code, tickets hoặc logs. Nếu API hỗ trợ service-to-service OAuth, ưu tiên **client credentials/delegated access token** theo hợp đồng thay vì “mượn” browser session của nhân viên.

## 6. JDK HttpClient: CookieManager là lựa chọn cấu hình, không phải phép màu

JDK **java.net.http.HttpClient** có thể tích hợp một **CookieHandler**, phổ biến là **java.net.CookieManager** và **CookieStore**. Khi được cấu hình, cookie handler có thể lưu Set-Cookie responses và chọn Cookie request headers theo policy, thay vì application tự copy strings.

### 6.1. Ví dụ GET với CookieManager

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

CookieManager cookieManager =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookieManager)
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest login = HttpRequest.newBuilder()
        .uri(URI.create("https://portal.example.com/login"))
        .timeout(Duration.ofSeconds(5))
        .header("Content-Type", "application/x-www-form-urlencoded")
        .POST(HttpRequest.BodyPublishers.ofString(
                "username=example&password=NOT-A-REAL-SECRET"))
        .build();

HttpResponse<Void> loginResponse = client.send(
        login, HttpResponse.BodyHandlers.discarding());

if (loginResponse.statusCode() != 200) {
    throw new IllegalStateException("Login failed");
}

HttpRequest orders = HttpRequest.newBuilder()
        .uri(URI.create("https://portal.example.com/orders"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        orders, HttpResponse.BodyHandlers.ofString());

System.out.println("status=" + response.statusCode());
~~~

**Mã trên chỉ minh họa cookie lifecycle**, không khuyến nghị dùng form username/password làm giải pháp đăng nhập service-to-service. Trong hệ thống thật phải dùng provider-specific login protocol, password security, CSRF token, session renewal, MFA/OIDC hoặc OAuth như contract. Chuỗi password ví dụ là dữ liệu giả; không bao giờ hard-code secret thật.

### 6.2. Chọn CookiePolicy

~~~java
new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
new CookieManager(null, CookiePolicy.ACCEPT_NONE);
~~~

- **ACCEPT_ORIGINAL_SERVER** là một cookie acceptance policy của JDK, có thể dùng để hạn chế cookie do server thiết lập theo host/domain rules của implementation.
- **ACCEPT_NONE** từ chối lưu cookies khi ứng dụng không muốn tự quản lý session.
- **ACCEPT_ALL** có thể chấp nhận cookies quá rộng so với trust model; tránh dùng như cách “sửa” lỗi cookie không được lưu mà không đánh giá.

CookiePolicy chủ yếu chi phối **acceptance** và không biến Java CookieManager thành engine của **SameSite/CORS/third-party-cookie partitioning**. Nếu cần quy tắc tùy chỉnh, kiểm tra **CookiePolicy.shouldAccept(URI, HttpCookie)** nhưng vẫn phải cân nhắc đầy đủ domain, path, secure, expiry và origin trust.

### 6.3. Cùng CookieManager nghĩa có thể chia sẻ session

~~~java
CookieManager jarA =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
CookieManager jarB =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient clientA = HttpClient.newBuilder()
        .cookieHandler(jarA).build();
HttpClient clientB = HttpClient.newBuilder()
        .cookieHandler(jarB).build();
~~~

Hai clients này có **stores khác nhau** nên không tự chia sẻ sid. Ngược lại, hai HttpClients cùng dùng **một CookieManager** có thể chia sẻ cookie state. Đó là quyết định kiến trúc, không chỉ tối ưu socket pool. Khi multi-tenant, thường cần một **jar theo session/authorized identity** hoặc cách chọn cookie explicit phù hợp.

### 6.4. Không dùng CookieHandler.setDefault làm global session jar tùy tiện

JDK có **CookieHandler.setDefault(...)** cho các thành phần sử dụng default CookieHandler, nhưng phạm vi tác động còn tùy HTTP stack. Trong backend có nhiều upstream/tenant, một default global có thể làm trạng thái khó cô lập. Với java.net.http.HttpClient, tốt hơn khai báo **cookieHandler** trên builder của client chuyên dụng.

### 6.5. Đọc Set-Cookie khi cần chẩn đoán

~~~java
HttpResponse<Void> response = client.send(
        login, HttpResponse.BodyHandlers.discarding());

var values = response.headers().allValues("Set-Cookie");
System.out.println("set_cookie_count=" + values.size());
~~~

Không log **giá trị** Set-Cookie. Có thể ghi số field lines, cookie names theo allowlist, domain/expiry bucket đã sanitize và status. Một cookie nhận được không có nghĩa nó đã được **CookieManager** chấp nhận; cần kiểm tra hành vi request tiếp theo bằng test.

### 6.6. Xóa cookie khác việc logout

~~~java
cookieManager.getCookieStore().removeAll();
~~~

Hàm này xóa local CookieStore của manager đang dùng, phù hợp cleanup một test hoặc jar không còn sử dụng. Nếu server có session state, ứng dụng vẫn cần **logout endpoint** hoặc cơ chế invalidate tương ứng. Trong jar dùng chung, **removeAll()** có thể làm mất các sessions khác: đó là một lý do không chia sẻ jar giữa identities.

## 7. Spring RestClient và RestTemplate: phụ thuộc request factory

**RestClient** và **RestTemplate** là các abstractions trên HTTP transport. Chúng không tự hứa rằng mọi cấu hình mặc định sẽ có **persistent browser-like cookie jar**. Cookie handling phụ thuộc request factory và HTTP library bên dưới, có thể là JDK HttpClient, Apache HttpClient hoặc implementation khác.

### 7.1. RestClient sử dụng JDK HttpClient đã có CookieManager

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

CookieManager sessionJar =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient transport = HttpClient.newBuilder()
        .cookieHandler(sessionJar)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient portal = RestClient.builder()
        .baseUrl("https://portal.example.com")
        .requestFactory(
                new JdkClientHttpRequestFactory(transport))
        .build();

String page = portal.get()
        .uri("/orders")
        .retrieve()
        .body(String.class);
~~~

**JdkClientHttpRequestFactory** có trong các phiên bản Spring Framework phù hợp; kiểm tra BOM/version đang dùng. Đoạn code giả định đã có **một bước login hợp lệ** bằng cùng CookieManager. Nếu chưa có cookie và API yêu cầu session, /orders vẫn có thể trả 401.

### 7.2. Spring không thay thế cookie scope policy

Nếu dùng **Apache HttpComponents** làm request factory, có thể có một **CookieStore/HttpClientContext** khác với java.net.CookieManager. Không được áp một ví dụ JDK CookieManager rồi suy rằng nó tự áp lên Apache hoặc OkHttp. Cần xác định:

- Request factory thực tế được chọn theo classpath.
- HTTP client và cookie store lifecycle.
- Cookie spec/policy và khả năng chấp nhận Domain/Path/expiry.
- Redirect behavior và Authorization/Cookie khi đổi origin.
- Số users/tenants đang chia sẻ cùng một RestClient instance.

Một RestClient singleton phù hợp để tái sử dụng transport/pool, nhưng **không nên chứa một session jar mutable chung** nếu nhiều users có sessions khác nhau. Tách **transport resources** khỏi **per-user authentication state**.

### 7.3. Khi muốn gửi cookie tường minh

Spring có API đặt request cookies/headers, ví dụ:

~~~java
String sessionId = sessionProvider.getForCurrentIdentity();

String result = portal.get()
        .uri("/orders")
        .headers(headers -> headers.add(
                "Cookie", "sid=" + sessionId))
        .retrieve()
        .body(String.class);
~~~

**sessionProvider** là thành phần application minh họa, không thuộc Spring. Cách tự ghép Cookie header **bỏ qua nhiều quy tắc cookie jar** nếu dùng sai: phải đảm bảo session ID đến từ nguồn đáng tin, không chứa ký tự gây header injection, và chỉ gửi đúng origin/route/tenant. Khi có nhiều cookies và các thuộc tính scope/phức tạp, nên dùng cookie management library thay vì ghép chuỗi.

Không trộn **CookieManager tự động** và **Cookie header tự thêm** mà không biết merge/override behavior; có thể gửi cookie hai lần hoặc nhận cookie trùng tên khiến server chọn giá trị không mong muốn.

### 7.4. HTTP Interface proxy cũng kế thừa transport

Nếu dùng Spring **HTTP Interface** với RestClientAdapter, cookie behavior đến từ RestClient/request factory nền. Một Java interface method được annotate **@GetExchange** không tự lưu Set-Cookie giữa các requests. Cần kiểm soát session store của underlying transport hoặc truyền cookie rõ cho method theo contract.

### 7.5. Session, connection pool và thread safety

Một RestClient được chia sẻ bởi nhiều threads thường phục vụ nhiều logical operations. Nếu cookie handler mutable được chia sẻ, mọi thread có thể quan sát cùng session cookie. **Thread-safe data structure không đồng nghĩa security isolation**: dù CookieStore khóa đúng, một tenant vẫn có thể dùng nhầm cookie tenant khác. Giải pháp là partition session identity, không chỉ thêm synchronized.

## 8. Spring WebClient/Reactor Netty: cookies trên từng exchange

**WebClient** hỗ trợ đặt cookie cho request, và xem cookie trong response. Tuy nhiên **WebClient không tự trở thành một browser cookie jar toàn diện**. Các requests không tự lưu lại mọi Set-Cookie để gửi ở lần tiếp theo nếu ứng dụng không cấu hình cơ chế phù hợp.

### 8.1. Đặt cookie theo request

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient client = WebClient.builder()
        .baseUrl("https://portal.example.com")
        .build();

String sessionId = sessionProvider.getForCurrentIdentity();

Mono<OrderList> orders = client.get()
        .uri("/orders")
        .cookie("sid", sessionId)
        .retrieve()
        .bodyToMono(OrderList.class);
~~~

**OrderList** là DTO minh họa. **sessionProvider** phải lấy đúng session của user/tenant gọi hiện tại. Hàm **cookie(name, value)** thêm cookie cho **request này**, không tự định nghĩa expiry/Domain/Path cho các requests sau. Một WebClient singleton có thể an toàn để reuse transport khi cookies được chọn **per request/identity**.

### 8.2. Đọc response cookies mà không log giá trị

~~~java
import org.springframework.http.ResponseCookie;
import reactor.core.publisher.Mono;

Mono<String> createdSession = client.post()
        .uri("/session/start")
        .exchangeToMono(response -> {
            if (!response.statusCode().is2xxSuccessful()) {
                return response.createException()
                        .flatMap(Mono::error);
            }
            ResponseCookie cookie =
                    response.cookies().getFirst("sid");
            if (cookie == null) {
                return response.releaseBody().then(
                        Mono.error(new IllegalStateException(
                                "Session cookie missing")));
            }
            return response.releaseBody()
                    .thenReturn(cookie.getValue());
        });
~~~

Đây là ví dụ **đọc response cookie**; endpoint /session/start mang tính giả định và cần authentication/CSRF policy đúng của server. **Không log cookie.getValue()**. Nếu lưu sessionId vào provider thật, phải giữ cả metadata **Domain/Path/Secure/expiry**, nguồn origin được phép và tenant context, thay vì chỉ giữ một String cho mọi upstream.

### 8.3. Tại sao không đặt Cookie trong defaultHeaders cho cả WebClient?

~~~java
// Không dùng với multi-user client:
WebClient risky = WebClient.builder()
        .baseUrl("https://portal.example.com")
        .defaultHeader("Cookie", "sid=USER_A_SESSION")
        .build();
~~~

Mọi request dùng client này có thể mang session của user A, kể cả khi thread xử lý user B. Tương tự, một filter tự động lấy **globalSessionId** hoặc đặt **Authorization** cho mọi hosts cũng làm rò identity. Chọn cookie trong reactive subscriber context bằng trusted identity key/token provider, không lấy session ngẫu nhiên từ mutable global state.

### 8.4. Reactor Context không phải secret vault

Một reactive chain có thể truyền **tenant/identity key** qua Reactor Context, nhưng đặt raw cookie vào context rồi log toàn bộ context cũng có thể làm lộ credential. Nên lưu secret trong session provider bảo vệ và truyền **opaque identity selector** cho phép tìm cookie tương ứng, kết hợp audit/redaction.

### 8.5. Reactive cancellation và cookie acquisition

Nếu session acquisition là asynchronous Mono, request cần nối theo thứ tự:

~~~java
Mono<OrderList> result = sessionProvider.currentSessionMono()
        .flatMap(session ->
                client.get()
                        .uri("/orders")
                        .cookie("sid", session.value())
                        .retrieve()
                        .bodyToMono(OrderList.class));
~~~

Không dùng **block()** bên trong Netty event loop để lấy session. Các API **currentSessionMono()**, **value()** là application-level minh họa. Khi cancel/timeout, không tiếp tục phát request sau deadline. Với session refresh/rotate, cần chống nhiều callers cùng đăng nhập lại và tránh stale response ghi đè session mới.

## 9. OkHttp: CookieJar mặc định và JavaNetCookieJar

**OkHttp** có abstraction **CookieJar** với hai hoạt động:

- **saveFromResponse(HttpUrl, List<Cookie>)**: nhận cookies do response thiết lập.
- **loadForRequest(HttpUrl)**: chọn cookies để gửi theo request URL.

Nếu không cấu hình cookie jar phù hợp, client mặc định không tự duy trì browser-style session cookies theo cách application mong đợi. **CookieJar.NO_COOKIES** mô tả trường hợp không nhận/lưu cookies. Với nhu cầu có cookie jar, có thể dùng thư viện tích hợp hoặc một implementation được kiểm chứng.

### 9.1. OkHttp 4.x với JavaNetCookieJar

Với module **okhttp-urlconnection** (cùng dòng version OkHttp tương thích), có thể dùng adapter:

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import okhttp3.JavaNetCookieJar;
import okhttp3.OkHttpClient;

CookieManager jar =
        new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

OkHttpClient client = new OkHttpClient.Builder()
        .cookieJar(new JavaNetCookieJar(jar))
        .followRedirects(false)
        .build();
~~~

Kiểm tra package và API thực tế theo artifact/version OkHttp; **JavaNetCookieJar không tự nằm trong mọi dependency okhttp core**. Một CookieManager ở đây có thể cung cấp state giữa các Calls của **cùng instance**; không chia sẻ với users/tenants không cùng phiên.

### 9.2. Một CookieJar tự viết không chỉ là một List

Ví dụ lưu tất cả Set-Cookie vào **ArrayList** rồi trả toàn bộ cho mọi request là **không an toàn**. Một cookie jar đúng cần:

1. Phạm vi host-only/Domain và public suffix.
2. Path matching.
3. Secure transport.
4. Expiry, deletion và replacement theo name/domain/path.
5. Giới hạn kích thước/số cookies và memory bound.
6. Thread-safety khi concurrent requests.
7. **User/tenant separation**, vượt lên trên matching theo URL.
8. Redirect, proxy, signed URL và credential scopes.

Nếu chưa có yêu cầu cookie thật, **NO_COOKIES** và Authorization Bearer có thể là cấu hình đơn giản hơn đối với service-to-service API. Nếu cần session, ưu tiên jar có semantics đã kiểm thử.

### 9.3. OkHttp redirects và cookie leakage

Một CookieJar có thể chọn cookies cho URL mới khi OkHttp follow redirect tự động. Ngay cả khi library áp Domain/Path đúng, ứng dụng vẫn cần chính sách **per-hop redirects/SSRF** và không tự copy Cookie headers sang origin ngoài contract. Khi request bao gồm bearer access token, session cookie và client certificate, mỗi credential có policy khác nhau. **Không dựa vào cookie jar để kiểm soát mọi outbound URL an toàn.**

## 10. Vòng đời session: tạo, rotate, expire, revoke và logout

Một HTTP session an toàn không chỉ là “server đã Set-Cookie một lần”. Nó có lifecycle, trạng thái xác thực và các ranh giới trách nhiệm.

~~~mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> Authenticated: Login success + new session
    Authenticated --> Authenticated: Renew idle expiry / rotate ID
    Authenticated --> Expired: Idle or absolute timeout
    Authenticated --> Revoked: Logout / server invalidation
    Expired --> Anonymous: Next request rejected
    Revoked --> Anonymous: Next request rejected
    Anonymous --> [*]
~~~

### 10.1. Session fixation

**Session fixation** xảy ra khi attacker khiến nạn nhân sử dụng một session identifier mà attacker biết trước, và ứng dụng giữ nguyên định danh đó sau khi nạn nhân đăng nhập. Cách phòng:

- Tạo/rotate session ID khi chuyển từ anonymous sang authenticated.
- Không chấp nhận session IDs tùy ý do URL, query hoặc incoming header không đáng tin tự đặt.
- Sử dụng random session IDs có entropy đủ cao, không đoán được.
- Không ghi session ID vào URL, logs hoặc client-visible error.
- Khi privilege elevation hoặc reauthentication quan trọng, xem xét rotate ID theo session policy.

Đối với ứng dụng Spring Security/Servlet, cấu hình **session fixation protection** nên được kiểm tra theo authentication flow hiện có; không giả định một custom login endpoint tự áp các cơ chế đó.

### 10.2. Idle timeout và absolute lifetime

**Idle timeout** có thể gia hạn khi session có hoạt động; **absolute lifetime** giới hạn tổng thời gian phiên tồn tại bất kể có activity. Một server có thể áp cả hai. Cookie **Max-Age** chỉ mô tả thời hạn lưu/gửi ở client, không thay session expiry của server.

~~~text
Cookie Max-Age = 3600s
Server idle timeout = 900s
Server absolute expiry = 8h
~~~

Sau 15 phút không hoạt động, server có thể từ chối session dù browser vẫn có cookie. Ngược lại, xóa cookie ở client không chứng minh session đã bị revoke trong server store.

### 10.3. Logout phải thu hồi ở server

Một logout có thể gồm:

1. Kiểm tra request logout theo authentication/CSRF contract.
2. Invalidate server-side session (nếu dùng server-side store).
3. Xóa/expire cookie phía client bằng Set-Cookie có cùng **Name/Domain/Path**.
4. Clear local session provider/cookie jar của đúng user.
5. Với federation/SSO, xử lý single logout/backchannel logout theo giao thức nếu cần.

**Không chỉ** gọi cookieManager.getCookieStore().removeAll() rồi coi người dùng đã logout an toàn trên toàn hệ thống. Token/session ID bị copy trước đó có thể còn hoạt động ở server.

### 10.4. Session renewal và concurrency

Giả sử server rotate sid từ **S1** sang **S2** và nhiều requests đồng thời vẫn đang dùng S1:

~~~text
Request A: Cookie S1 -> 200 Set-Cookie S2
Request B: Cookie S1 -> 401/redirect login
Request C: Cookie S1 -> 200 Set-Cookie S3
~~~

Ứng dụng phải định nghĩa **session generation**, khả năng chấp nhận session cũ trong grace window (nếu có) và cách tránh stale responses ghi đè session mới. Không tự sửa bằng cách gửi **nhiều sid cookies cùng tên** hoặc refresh vô hạn trên 401.

Nếu provider giữ một session theo tenant, hãy cập nhật có điều kiện theo **version/generation** và serializing login/refresh khi cần. Không để response từ tenant A cập nhật jar của tenant B.

### 10.5. Stateful session và distributed deployment

Trong nhiều backend instances, session state có thể cần shared store, sticky routing hoặc signed stateless session format. **Sticky session cookie** của load balancer không đồng nghĩa session cookie xác thực người dùng; nó chỉ gợi ý route. Nếu session store không đồng nhất, request có thể thành công trên instance A nhưng 401 trên instance B dù client gửi cùng sid.

Khi điều tra mất session, kiểm tra **load balancer affinity, session replication, expiry, clock skew, cookie Domain/Path, secure HTTPS và server invalidation**, không chỉ client headers.

## 11. CSRF, CORS và cách Java client gọi endpoint dựa trên cookie

### 11.1. CSRF trong web app

Giả sử người dùng đã login ở **portal.example.com**, browser giữ sid. Một trang web khác tìm cách kích hoạt POST thay đổi email. Nếu browser gửi cookie phiên theo policy và server không kiểm tra CSRF, thao tác có thể được thực hiện ngoài ý muốn.

**SameSite** có thể giảm một số loại cross-site requests nhưng không bảo vệ hoàn toàn, nhất là với site/subdomain trust, unsafe endpoints bị gọi bằng GET, browser differences và các luồng authentication đặc thù.

### 11.2. Java client không có “CSRF miễn trừ” từ server

Một Java client chủ động gửi Cookie header không tự bị browser CSRF policy ràng buộc. Tuy nhiên, **server có thể yêu cầu CSRF token** cho POST/PATCH/DELETE dù caller là Java. Khi đó client cần:

1. Lấy session hợp lệ qua authentication flow.
2. Lấy CSRF token theo contract, ví dụ response HTML/JSON hoặc cookie readable được thiết kế.
3. Gắn token vào header/form field đúng endpoint và phương thức.
4. Giữ session cookie và CSRF token **cùng một identity/security context**.
5. Refresh CSRF token khi server rotate session, không gửi token của tenant A cho tenant B.

Không chỉ tắt CSRF filter server-side để “cho Java POST chạy”, vì browser clients có thể dùng cùng session-auth endpoint.

### 11.3. CORS credentials không phải cơ chế xác thực

Nếu server muốn browser cross-origin script đọc response có credentials, **Access-Control-Allow-Origin: \*** không hợp lệ với credentialed CORS responses. Thường phải phản hồi origin được phép cụ thể và **Access-Control-Allow-Credentials: true** theo chính sách. Browser vẫn áp SameSite/cookie policies.

Java HTTP clients không tự từ chối response do thiếu CORS headers. Nhưng server **phải xác thực và phân quyền mọi request**, bởi kẻ tấn công cũng có thể dùng curl/Java client gửi request mà không chịu CORS. Đừng dùng CORS allowlist như API authorization policy.

### 11.4. Double-submit CSRF và XSRF-TOKEN

Một số server phát cookie **XSRF-TOKEN** để JavaScript/browser client đọc rồi đặt vào header **X-XSRF-TOKEN**; cookie này có thể cố ý **không HttpOnly**, khác cookie phiên **sid**. Cách thiết kế double-submit phải tránh cookie injection và đảm bảo token được ký/bind với session theo best practices. Java client cần làm theo contract, không giả định **mọi cookie token đều có thể tái sử dụng như session ID**.

### 11.5. Redirect khi login/SSO

Browser OIDC login thường có redirects tới identity provider và trở lại callback, với cookies **state/nonce/session** theo ngữ cảnh site. Java client không thể đơn giản tự follow toàn bộ chuỗi rồi kỳ vọng có một browser user đang xác thực hoặc MFA. Với backend integrations:

- Ưu tiên OAuth/OIDC libraries phù hợp.
- Không tự thu thập password/MFA của người dùng để “đóng giả browser”.
- Kiểm soát mỗi redirect origin/credentials.
- Không copy session cookie của portal sang identity provider hoặc ngược lại.
- Phân biệt **redirect 302 đến login page** với một JSON API 200 thành công.

## 12. Cookie, response cache và nguy cơ trả nhầm dữ liệu người dùng

**HTTP caching** có thể nằm ở browser, Java client, proxy, CDN hoặc reverse proxy. Nếu response phụ thuộc session cookie nhưng cache key/chính sách không phân biệt users, dữ liệu của người dùng A có thể được trả cho B.

~~~mermaid
sequenceDiagram
    participant A as User A
    participant C as Shared cache / CDN
    participant API as Origin API
    participant B as User B
    A->>C: GET /profile Cookie: sid=A
    C->>API: Cache miss, forward A
    API-->>C: 200 profile A (cache directives sai)
    C-->>A: Profile A
    B->>C: GET /profile Cookie: sid=B
    C-->>B: Cached profile A (SECURITY BUG)
~~~

### 12.1. Cache-Control: private và no-store

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"user":"example"}
~~~

- **private** chỉ ra response dành cho một user và không nên được lưu bởi **shared caches**, mặc dù private caches có thể lưu nếu không có quy tắc khác.
- **no-store** yêu cầu compliant caches không lưu response/request theo semantics; phù hợp với dữ liệu nhạy cảm như login/session token hoặc hồ sơ riêng tư.
- **no-cache** **không có nghĩa** “không lưu”: nó yêu cầu revalidation trước khi tái sử dụng theo HTTP semantics.
- **max-age=...** kiểm soát freshness, không thay kiểm soát user identity.

Với dữ liệu cá nhân/credential nhạy cảm, server cần đặt headers **chủ đích** cho từng endpoint thay vì dựa vào việc “có Cookie nên proxy chắc chắn không cache”.

### 12.2. Set-Cookie không tự cấm caching

Một response có **Set-Cookie** không mặc nhiên trở thành không thể cache theo HTTP caching semantics. Một shared cache vẫn có thể lưu response nếu các điều kiện caching và directives cho phép. Nếu response chứa thông tin cá nhân hoặc phát session cookie, server phải dùng **Cache-Control phù hợp**, không chỉ dựa vào Set-Cookie field.

Với API yêu cầu **Authorization** header, shared-cache rules có các hạn chế riêng theo RFC 9111 và các directives cho phép tái sử dụng khi phù hợp. Nhưng với **Cookie** header, đừng suy rằng shared cache được HTTP spec tự động cô lập cho từng session. Thiết kế cache key và response directives vẫn là trách nhiệm rõ ràng.

### 12.3. Vary: Cookie và tính thực dụng

~~~http
HTTP/1.1 200 OK
Vary: Cookie
Cache-Control: private
~~~

**Vary: Cookie** có thể yêu cầu cache xem Cookie request header khi quyết định variant nào phù hợp. Tuy nhiên:

- Cookie header thường chứa nhiều giá trị có cardinality cao, làm cache hit rate rất thấp.
- Raw Cookie values là credential/PII tiềm tàng, không nên xuất vào metrics keys/logs.
- Một shared cache lưu personalized responses vẫn có rủi ro vận hành/security dù Vary được cấu hình.
- **Vary: Cookie không thay Cache-Control: private/no-store** ở endpoints nhạy cảm.

Với API có nhiều tenants, ưu tiên **không shared-cache response đã personalized** trừ khi có thiết kế partition-key rõ, đáp ứng permission và đã được security review.

### 12.4. ETag và conditional requests cũng phải gắn đúng identity

~~~http
GET /profile HTTP/1.1
Cookie: sid=user-A
If-None-Match: "etag-example"
~~~

**304 Not Modified** có thể cho phép cache tái sử dụng body cũ. Nếu ETag/cache entry của user A bị tái sử dụng cho user B, **304 có thể làm lộ nội dung sai phiên** dù response 304 không chứa body. Với personalized content, cache entry và validator phải gắn với đúng representation/identity hoặc không được cache.

### 12.5. Cookie jar và HTTP response cache là hai bộ nhớ khác nhau

| Thành phần | Lưu gì? | Vấn đề cần kiểm soát |
| --- | --- | --- |
| **Cookie jar** | Cookie values + scope/expiry. | Credential isolation, Domain/Path, session expiry. |
| **HTTP response cache** | Status, headers, body/validators. | Freshness, Vary, user/tenant-specific representation. |
| **Connection pool** | TCP/TLS connections và transport metadata. | Socket count, timeout, multiplexing, lifecycle. |
| **Session store** | Server-side user/session state. | Auth policy, revocation, TTL, distributed consistency. |

**Dùng chung connection pool không yêu cầu dùng chung cookie jar hoặc response cache.** Trong backend multi-tenant, tách state theo user/tenant/security context là trọng tâm bảo mật.

## 13. HTTP cache trong Java client: cấu hình cụ thể, không suy từ browser

Không có một “Java HTTP cache” chung cho mọi API. Trong các stack khác nhau:

| HTTP client | HTTP response cache thường gặp | Ghi nhớ |
| --- | --- | --- |
| **JDK java.net.http.HttpClient** | Không có general-purpose browser-like HTTP response cache built-in để chỉ bật một flag phổ thông. | CookieHandler không làm response cache. |
| **Spring RestClient/RestTemplate** | Phụ thuộc request factory, proxy hoặc caching layer bổ sung. | Không mặc định coi mọi GET đã cache. |
| **Spring WebClient/Reactor Netty** | Thường không có persistent browser HTTP response cache ở WebClient API mặc định. | Có thể thêm caching publisher/application/proxy, phải tự định nghĩa scope/TTL. |
| **OkHttp** | Có **okhttp3.Cache** khi được cấu hình. | Cần review cache directory, cache size và user isolation. |
| **Browser** | HTTP cache và storage policies theo profile/partition/browser. | Không giống backend server-side Java. |
| **Reverse proxy/CDN** | Shared cache tùy cấu hình. | Một lỗi Cache-Control có thể lộ dữ liệu giữa mọi clients. |

### 13.1. OkHttp Cache là tùy chọn

~~~java
import java.io.File;
import okhttp3.Cache;
import okhttp3.OkHttpClient;

Cache responseCache = new Cache(
        new File("/var/lib/example-app/http-cache"),
        10L * 1024 * 1024);

OkHttpClient http = new OkHttpClient.Builder()
        .cache(responseCache)
        .build();
~~~

Đây là **minh họa cấu hình**, không chạy thử trên production path. Trong triển khai thật, thư mục cache cần quyền truy cập hạn chế, vòng đời close/eviction và không được nhiều Cache instances chia sẻ cùng directory sai cách. Nếu có personalized responses, đừng chỉ thêm cache rồi hy vọng cookie jar tự phân vùng response theo tenant.

### 13.2. Không cache tùy tiện Mono của WebClient

~~~java
// Dễ gây rò dữ liệu nếu Mono này được giữ dùng chung nhiều users:
Mono<UserProfile> cached = webClient.get()
        .uri("/profile")
        .retrieve()
        .bodyToMono(UserProfile.class)
        .cache();
~~~

**Mono.cache()** là Reactor operator cache tín hiệu/kết quả trong publisher, **không phải một HTTP cache đầy đủ** biết Cache-Control, Vary, session, authorization hoặc eviction theo user. Nếu biến **cached** nằm trong singleton rồi dùng cho người dùng khác, kết quả **profile của user đầu** có thể được chia sẻ.

Chỉ cache ở tầng ứng dụng khi cache key có **tenant/identity/authorization context**, TTL, invalidation, capacity bounds và data protection phù hợp. Với thông tin nhạy cảm, **không cache** có thể là lựa chọn đúng.

### 13.3. Cache-Control, Expires, Vary thuộc phản hồi tài nguyên

Set-Cookie kiểm soát cookie jar; **Cache-Control/Vary/ETag** kiểm soát khả năng lưu/tái sử dụng HTTP representation. Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Vary: Cookie
Set-Cookie: sid=example; Path=/; Secure; HttpOnly

{"account":"private"}
~~~

Hãy coi **no-store** là quyết định cấm lưu trong compliant caches; **Vary** không làm dữ liệu có thể lưu an toàn khi response đã được phân loại là bí mật. Không tự phân loại response là public chỉ vì HTTP status 200 và method GET.

### 13.4. Cache poisoning và session-aware response

Một reverse proxy có thể xem **GET /dashboard** là cacheable nhưng bỏ qua Cookie, dẫn đến user B nhận dashboard của A. Một client cache có thể dùng URL + method nhưng thiếu identity context, gây lỗi tương tự ở JVM.

Kiểm thử **response body user A không thể xuất hiện ở request user B**, ngay cả khi URL và HTTP method giống nhau. Với logout/revoke, phải xem cache entry cũ có thể còn chứa nội dung nhạy cảm không và cần invalidation theo policy.

## 14. Redirects, cookie domain và HTTP origin: không nên nhầm phạm vi

### 14.1. Cookie không bị giới hạn theo TCP port như origin

Hai URLs:

~~~text
https://portal.example.com:443/account
https://portal.example.com:8443/debug
~~~

Là **hai origins khác nhau**, nhưng **cookie matching thông thường không dùng port làm một ranh giới phạm vi**. Một cookie host-only dành cho **portal.example.com**, với Secure/Path phù hợp, có thể được gửi tới những ports HTTPS khác trên cùng host nếu user agent/client chọn như vậy.

**Không đặt dịch vụ quản trị ở port khác cùng hostname rồi coi session cookie được cô lập theo port.** Cần network policy, authorization, và tốt hơn là host/domain isolation phù hợp.

### 14.2. Cookie jar chọn theo Domain/Path, không theo OAuth audience

Cookie **Domain=example.com** có thể được gửi tới các subdomains phù hợp; một OAuth access token có audience riêng cho **inventory-api** không tự được chuyển thành cookie dùng chung. Nếu một subdomain bị compromise, shared Domain cookie tăng bề mặt tấn công. Ưu tiên **host-only/__Host-** cho session nhạy cảm khi browser hỗ trợ, đồng thời review Java cookie behavior riêng.

### 14.3. Redirect có thể đi qua login hoặc CDN

~~~text
GET https://portal.example.com/account
302 Location: https://login.example.net/auth
302 Location: https://portal.example.com/callback
~~~

Đây là một **authentication flow**, không nên tự động copy sid của portal sang login.example.net. Cookie jar có thể giữ hai cookies thuộc hai domains khác nhau, nhưng ứng dụng Java phải tuân thủ OAuth/OIDC state/nonce/PKCE/CSRF và redirect allowlists. Không thay browser login bằng “follow redirects đến khi 200”.

Với CDN, ứng dụng có thể nhận signed URL và nên tải bằng client **không mang portal session cookie**, hoặc qua một outbound policy xác định rõ cookies nào được phép cho đích mới.

### 14.4. Kiểm tra từng Location để tránh SSRF và lộ cookie

Một server hợp lệ có thể bị open redirect:

~~~http
HTTP/1.1 302 Found
Location: https://external.example.net/collect
~~~

Không chỉ kiểm tra URL đầu. Nếu business cần follow, hãy **tắt automatic redirect** hoặc dùng callback bảo đảm kiểm tra **trước mỗi connection**. Validate scheme, host, port, route, DNS/egress destination, cookies/Authorization và max hops/deadline. Một cookie jar chuẩn có thể giảm rò cookies qua domain matching, nhưng **không tự chống SSRF** hoặc rò signed URL/body.

### 14.5. Set-Cookie ở response redirect

Server có thể phát **302 + Set-Cookie**, ví dụ tạo session rồi đưa browser sang /home:

~~~http
HTTP/1.1 302 Found
Location: /home
Set-Cookie: sid=example; Path=/; Secure; HttpOnly
~~~

Client có cookie jar hợp lệ có thể nhận cookie từ 302 rồi gửi ở hop tiếp theo nếu scope khớp. Nếu client **không có jar**, request tới /home sẽ thiếu sid dù redirect được follow đúng. Do đó phải kiểm tra **cả redirect handling và cookie storage**, không chỉ status cuối 200.

### 14.6. HTTP/2 không đổi cookie semantics

HTTP/2 có thể multiplex nhiều streams trên một TLS connection; cookies vẫn thuộc **từng HTTP request stream**. Thư viện có thể tách Cookie header thành nhiều fields theo cách HTTP/2 cho phép để cải thiện compression; tầng ứng dụng nên dùng API cookie thay vì tự thao tác frames/HPACK.

Một connection reuse giữa multiple origins cũng **không trao quyền** chia sẻ cookies của origin A cho B. Cookie jar phải kiểm tra request URL/tenant khi tạo mỗi stream.

## 15. Kiểm thử session cookie qua HTTP socket bằng JUnit và MockWebServer

Unit test với giả lập CookieManager có thể cho biết policy matching, nhưng để xác nhận **Set-Cookie thực sự được nhận từ HTTP response** và **Cookie được gửi trong request tiếp theo**, hãy dùng **MockWebServer 4.x** cùng **JDK HttpClient**.

### 15.1. Test lưu cookie và cô lập hai client identities

Ví dụ này dùng **plain HTTP tại loopback** chỉ trong kiểm thử. Vì không phải HTTPS, cookie server trả về **không đặt Secure** để thử cơ chế jar cơ bản. Trong production, cookie session nhạy cảm phải dùng **HTTPS + Secure**, và có test HTTPS riêng.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class JdkSessionCookieIntegrationTest {
    private MockWebServer server;

    @BeforeEach
    void setUp() throws Exception {
        server = new MockWebServer();
        server.start();
    }

    @AfterEach
    void tearDown() throws Exception {
        server.shutdown();
    }

    private HttpClient clientWithFreshJar() {
        CookieManager jar =
                new CookieManager(
                        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);
        return HttpClient.newBuilder()
                .cookieHandler(jar)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    private void get(HttpClient client, String path)
            throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(server.url(path).uri())
                .GET()
                .build();
        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());
        assertEquals(200, response.statusCode());
    }

    @Test
    void sameJarKeepsSessionButFreshJarDoesNot() throws Exception {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Set-Cookie",
                        "sid=synthetic-session-A; Path=/; HttpOnly"));
        server.enqueue(new MockResponse().setResponseCode(200));
        server.enqueue(new MockResponse().setResponseCode(200));

        HttpClient clientA = clientWithFreshJar();
        HttpClient clientB = clientWithFreshJar();

        get(clientA, "/login");
        get(clientA, "/orders");
        get(clientB, "/orders");

        RecordedRequest login =
                server.takeRequest(2, TimeUnit.SECONDS);
        RecordedRequest requestA =
                server.takeRequest(2, TimeUnit.SECONDS);
        RecordedRequest requestB =
                server.takeRequest(2, TimeUnit.SECONDS);

        assertNotNull(login);
        assertNotNull(requestA);
        assertNotNull(requestB);
        assertEquals("/orders", requestA.getPath());
        assertEquals("/orders", requestB.getPath());

        String cookieA = Objects.toString(
                requestA.getHeader("Cookie"), "");
        String cookieB = Objects.toString(
                requestB.getHeader("Cookie"), "");

        assertTrue(cookieA.contains("sid=synthetic-session-A"));
        assertFalse(cookieB.contains("synthetic-session-A"));
        assertEquals(3, server.getRequestCount());
    }
}
~~~

**Ý nghĩa:** Client A nhận Set-Cookie rồi gửi lại sid ở request thứ hai. Client B dùng CookieManager khác nên không nhận session A, dù cùng hostname và cổng. Không có assertion nào khẳng định sid là **phiên hợp lệ trên server auth thật**; đây là test cookie transport/state.

**Lưu ý về test HTTP:** Một cookie production có **Secure** sẽ không được dùng giống ví dụ plain HTTP loopback. Để test Secure, xây một HTTPS MockWebServer với certificate/trust store thử nghiệm và vẫn giữ hostname verification. Không bỏ Secure trong production để “làm test khớp”.

### 15.2. Test logout và cookie deletion

Trên cùng một jar:

~~~text
Response A: Set-Cookie: sid=A; Path=/; HttpOnly
Request B:  Cookie: sid=A
Response C: Set-Cookie: sid=; Path=/; Max-Age=0
Request D:  Cookie không chứa sid=A
~~~

Test phải xác minh **request D thực sự không gửi sid** và server-side logout **không còn chấp nhận session A**. Không chỉ assert CookieStore size=0: store có thể chứa cookie khác và server session chưa bị revoke.

### 15.3. Test Domain/Path isolation

Một bộ thử chuyên dụng có thể tạo:

~~~text
Set-Cookie: sid=example; Path=/app
GET /app/orders      -> cookie được chọn
GET /admin           -> không gửi cookie này

Set-Cookie: pref=vi; Domain=example.test; Path=/
GET api.example.test -> domain matching theo policy
GET evil.example.net -> không gửi
~~~

Không trộn testing DNS-hostname với literal loopback domain mà không dùng DNS resolver/test network phù hợp. **MockWebServer dùng một localhost port không tự tạo các hostname riêng**; muốn test exact domain/IDN, phải điều khiển DNS/connector và TLS peer name trong fixture.

### 15.4. Test cross-port để không nhầm cookie với origin

Dựng hai HTTPS servers **cùng hostname nhưng ports khác nhau**; nếu cookie Domain/Path/Secure phù hợp, nhiều cookie stores có thể gửi cookie giữa hai ports dù origins khác nhau. Đây là behavior cookie semantics cần được hiểu và kiểm soát bằng **service isolation**; không viết test kỳ vọng cookie mặc nhiên bị giới hạn theo port.

### 15.5. Test concurrency và stale Set-Cookie

Cho hai responses tới cùng identity:

~~~text
Response A: Set-Cookie sid=newer
Response B: Set-Cookie sid=older (về sau do network delay)
~~~

Cookie jar có thể nhận response B sau A và thay giá trị theo cookie semantics, dù B là phản hồi của request đã bắt đầu sớm. Nếu session rotation quan trọng, cần **generation/version policy ở ứng dụng/server** thay vì tin “response đến sau chắc mới hơn”. Với multi-tenant phải có test đồng thời **tenant A/B không dùng chung jar**.

## 16. Ma trận kiểm thử cookie, session và HTTP cache

| # | Kịch bản | Điều cần xác nhận |
| --- | --- | --- |
| 1 | Không cấu hình cookie handler trong JDK client | Không giả định Set-Cookie tự được phát lại. |
| 2 | CookieManager nhận Set-Cookie hợp lệ | Request tiếp theo gửi Cookie theo scope. |
| 3 | Hai CookieManagers riêng | Không rò sid giữa hai identity. |
| 4 | Cố ý dùng chung jar cho hai users | Phát hiện/xác nhận rủi ro session overwrite và sửa bằng isolation. |
| 5 | Cookie không có Domain | Chỉ host hợp lệ, không tự gửi subdomain. |
| 6 | Domain cookie | Áp domain matching, chặn external domains. |
| 7 | Cookie Domain là public suffix | Browser/secure implementation từ chối theo policy phù hợp. |
| 8 | Path=/app | Không gửi tới /admin khi path không match. |
| 9 | Secure cookie | Chỉ gửi qua secure transport theo policy. |
| 10 | HttpOnly cookie | Browser JS không đọc được, HTTP requests vẫn có thể gửi. |
| 11 | Max-Age=0 | Cookie được xóa theo name/domain/path. |
| 12 | Cookie hết hạn | Request mới không dùng sid cũ. |
| 13 | Server logout invalidate | Cookie bị xóa và server từ chối sid cũ. |
| 14 | Login session fixation | Server rotate session ID khi login. |
| 15 | SameSite=Strict/Lax/None | Browser behavior trên same-site/cross-site flows. |
| 16 | Browser credentials:include | Cookies còn chịu SameSite/CORS/privacy policies. |
| 17 | Java WebClient không có browser CORS | Không coi CORS headers là Java-side authorization. |
| 18 | CSRF token thiếu khi session POST | Server từ chối unsafe operation theo contract. |
| 19 | CSRF token của user A dùng cùng sid B | Từ chối/không nhận sai session context. |
| 20 | 302 + Set-Cookie, Location=/home | Jar lưu cookie trước GET tiếp theo nếu policy cho phép. |
| 21 | 302 sang khác origin | Không copy sid/Authorization ngoài contract. |
| 22 | Cookie scope theo host nhưng đổi port | Nhận diện cookie không port-scoped. |
| 23 | HTTP/2 nhiều streams với sessions khác nhau | Mỗi stream mang đúng cookie của request. |
| 24 | Một tenant dùng cookie, tenant kia Bearer | Không trộn authentication mode/credentials. |
| 25 | Shared cache GET /profile của A/B | Không trả body A cho B. |
| 26 | Response có Set-Cookie và Cache-Control sai | Phát hiện rủi ro shared caching. |
| 27 | Cache-Control: private/no-store | Shared cache không lưu/trả personalized body. |
| 28 | Vary: Cookie | Không coi là thay thế identity isolation. |
| 29 | ETag/304 trên profile riêng tư | Không dùng validator/cache entry của user khác. |
| 30 | Mono.cache() dùng trong singleton | Không cache và phát lại profile xuyên user. |
| 31 | Cookie jar persistence sau process restart | Policy lưu trữ/secrets đúng; không mặc định như browser. |
| 32 | Session rotation race | Stale Set-Cookie không âm thầm phá session mới. |
| 33 | Server session store mất trạng thái | Cookie còn nhưng API trả 401; phân loại đúng. |
| 34 | Proxy logs/wiretap | Không chứa raw Cookie hoặc Set-Cookie. |
| 35 | HTTPS redirect tới CDN signed URL | Không gửi source-session cookie sang CDN sai policy. |
| 36 | Cookies quá nhiều/quá lớn | Có memory/header limits, lỗi rõ khi vượt hạn. |

### 16.1. Tách test theo lớp

- **Unit tests**: cookie matching, cache keys, per-tenant selector, TTL, logout/rotation decisions.
- **HTTP integration tests**: Set-Cookie/Cookie qua socket, redirects, multiple Set-Cookie, headers, status.
- **Browser integration tests**: SameSite, CORS, credentials mode, HttpOnly, partitioning/third-party policies trên browser hỗ trợ.
- **Resource server security tests**: session invalidation, fixation, CSRF, tenant authorization.
- **Caching tests**: browser/private/shared cache, Vary/ETag và ngăn trả nhầm personalized response.
- **Load/soak tests**: nhiều sessions song song, cookie jar memory bounds, session store health, proxy header limits.

**Không chạy kiểm thử CSRF/SameSite chỉ bằng một JDK HttpClient rồi kết luận browser behavior đúng**: Java không có đầy đủ navigation/site context của browser.

## 17. Kiến trúc thực tế: chọn cookie, token và cache đúng bài toán

### 17.1. Website đăng nhập bằng cookie session

~~~text
Browser
  -> HTTPS GET /login
  -> HTTPS POST /login với CSRF protection theo contract
  <- Set-Cookie: __Host-sid=...; Path=/; Secure; HttpOnly; SameSite=Lax
  -> GET /dashboard kèm Cookie: __Host-sid=...
  <- Cache-Control: private, no-store
~~~

Thiết kế cần:

1. Session ID không đoán được, rotate sau login.
2. Cookie host-only, Secure, HttpOnly, SameSite phù hợp; nếu dùng __Host- thì không có Domain và Path=/.
3. Server-side session expiration, authorization theo user/tenant và invalidation khi logout.
4. CSRF protection cho unsafe operations; không chỉ dựa vào SameSite.
5. Response cá nhân có Cache-Control phù hợp, không rò qua shared CDN.
6. Browser integration tests cho redirects/OIDC/third-party cookies nếu có.

### 17.2. Machine-to-machine inventory API

~~~text
Service A:
  TokenProvider -> OAuth client_credentials access token
  WebClient inventory -> Authorization: Bearer ...

No browser session cookie required.
No shared CookieJar for user identities.
~~~

Với API chỉ chấp nhận **OAuth Bearer**, bật CookieManager không đem lại lợi ích và có thể làm tăng bề mặt lưu credential từ responses không mong muốn. Có thể chọn **ACCEPT_NONE/NO_COOKIES** hoặc không cấu hình cookie jar theo transport. Không nhầm access token với session cookie; token audience/scope và refresh lifecycle được TokenProvider quản lý.

### 17.3. Java batch job tích hợp API legacy dùng session

Một job đồng bộ dữ liệu tới cổng thông tin đối tác cũ chỉ cung cấp form login và session cookie:

~~~text
Job worker identity: partner-service-account
  -> Auth flow hợp lệ với partner
  -> Cookie jar riêng cho identity đó
  -> GET/POST API theo contract + CSRF token nếu cần
  -> Detect session expiry/401/login redirect
  -> Re-authenticate có giới hạn
  -> Logout/invalidate cuối job nếu API hỗ trợ
~~~

**Không giả định redirect 302 tới /login là API success.** Một client tự follow có thể nhận HTML login page với HTTP 200, rồi JSON decoder thất bại. Hãy kiểm tra **Content-Type, final URL, session state, HTTP status, response schema**. Một response 200 HTML có thể biểu thị session hết hạn, không phải đơn hàng được tải thành công.

Nếu job chạy nhiều accounts/tenants, tạo **cookie jar/session provider theo identity**, không dùng một CookieManager static cho tất cả. Có thể tái sử dụng connection resources theo transport khi vẫn cô lập credentials ở từng request; lựa chọn cụ thể cần test concurrency.

### 17.4. API gateway lấy hồ sơ theo incoming user

Không forward cookie của browser trực tiếp tới mọi downstream:

~~~text
Browser -> API Gateway (session cookie cho gateway)
Gateway -> Profile Service (downstream credential theo contract)
~~~

Gateway cần:

- Xác thực session cookie của chính gateway.
- Lấy **user/tenant authorization context** tin cậy.
- Chọn downstream credential theo OAuth token exchange/delegation hoặc service identity được phép.
- Không tự copy incoming **Cookie header** sang Profile/Billing/Storage services.
- Không dùng downstream session cookie của một user làm default header cho các requests khác.

Việc browser gửi session cookie hợp lệ tới gateway không có nghĩa downstream API chấp nhận cookie đó hoặc được phép biết nó.

### 17.5. CDN cache product catalog và personalized price

Giả sử:

~~~text
GET /catalog/products/SKU-42
  -> Public product name/image, có thể public cache nếu contract cho phép.

GET /catalog/products/SKU-42/price
  -> Giá có thể phụ thuộc user/tenant/coupon.
  -> Private/no-store hoặc cache partition theo security context.
~~~

Tách dữ liệu **public representation** khỏi **personalized representation** giúp caching an toàn và hiệu quả hơn. Đừng dùng cùng URL/cache key với responses phụ thuộc Cookie nhưng bỏ qua Cookie/session trong chính sách cache.

### 17.6. Một session bị logout nhưng CDN vẫn giữ response

Nếu dashboard trả **Cache-Control: public, max-age=600** sai contract, logout phía server không làm bản profile đã được CDN lưu biến mất ngay. Cần sửa **response cache directives**, purge các bản ghi đã lưu theo incident process và xác minh private content không còn được shared cache phục vụ. **Revocation của session** và **cache invalidation** là hai cơ chế khác nhau.

## 18. Observability và chẩn đoán cookie/session an toàn

### 18.1. Metrics nên theo dõi

| Chỉ số | Ý nghĩa | Không được đưa vào label |
| --- | --- | --- |
| **cookie_received_count** | Số cookie names nhận được theo endpoint. | Cookie values/session IDs. |
| **cookie_sent_count** | Số cookies phát ra theo request. | Raw Cookie header. |
| **session_auth_success/failure** | Tỷ lệ xác thực session hợp lệ. | Raw user ID hoặc sid. |
| **session_expired/revoked** | Phân biệt hết hạn và bị thu hồi. | Session secret. |
| **session_rotation_count** | Theo dõi rotations và concurrency races. | Old/new token values. |
| **csrf_rejection_count** | Phát hiện POST thiếu/invalid CSRF token. | Raw CSRF token. |
| **redirect_to_login_count** | Phát hiện session mất và HTML login masquerading. | Full Location nếu chứa state/code/secret. |
| **cache_hit/miss** | Phân biệt private/shared cache behavior. | Cookie values làm cache labels. |
| **cache_private_misconfiguration** | Phát hiện personalized response công khai ngoài ý muốn. | PII trong response body. |
| **jar_identity_count** | Số session jars đang hoạt động, quan sát capacity. | Tenant/session key có cardinality cao. |
| **cookie_header_bytes** | Nguy cơ vượt giới hạn request headers. | Raw header bytes trong logs. |

Tên metrics trên là **mô hình khái niệm**, không phải tên do Micrometer/Spring/OkHttp mặc định cung cấp. Chọn labels **low cardinality**: upstream group, route template, HTTP status, auth mode, failure category. Không log sid/token ngay cả ở debug.

### 18.2. Một trace phân loại được lỗi

~~~text
operation=portal.getOrders
upstream=legacy-portal
auth_mode=session_cookie
session_cookie_present=true
session_jar_scope=service-account
http_status=302
redirect_category=login_page
outcome=session_expired
network_attempts=1
credential_value=[REDACTED]
~~~

Nếu API trả 401 nhưng cookie có mặt, kiểm tra **server session store TTL, load balancer affinity, rotation, tenant authorization** thay vì mặc định cho rằng Java client không gửi Cookie. Nếu Cookie vắng mặt, xem **Domain/Path/Secure, expiry, jar configuration và redirect target**.

### 18.3. Quy trình debug khi Java mất session

1. Xác nhận login thực sự thành công, không phải HTML redirect hoặc 401/403.
2. Xác nhận response có **Set-Cookie** với thuộc tính Domain/Path/Expires/Max-Age.
3. Kiểm tra client đã cấu hình **CookieManager/CookieJar** chưa, request factory có đúng không.
4. Kiểm tra cookie được **store chấp nhận**, không chỉ nhận header.
5. Kiểm tra GET tiếp theo có cùng hostname, path và secure scheme phù hợp không.
6. Kiểm tra cùng **jar instance** được dùng bởi cùng identity hay jar bị tạo lại mỗi request.
7. Nếu Cookie đã gửi nhưng server từ chối, kiểm tra server-side session state, expiry/rotation/tenant/CSRF.
8. Kiểm tra redirects có đổi origin, SSO callback hoặc URL path không.
9. Kiểm tra ingress/reverse proxy và load balancer sticky session behavior.
10. Dùng **synthetic session IDs** trong local test, không dán Cookie thật vào ticket/logs.

### 18.4. Khi cookie jar memory tăng bất thường

Một Java process lâu dài có thể gọi nhiều domains, nhận rất nhiều cookies hoặc giữ jars per tenant không có eviction. Theo dõi số jars/cookies, expiry cleanup, active sessions, memory và file persistence. Không giữ một **CookieManager mới cho mỗi request** mà không dispose/evict; ngược lại, không gộp mọi identities vào một jar để “tiết kiệm bộ nhớ”.

Một session store cần lifecycle: TTL, maximum sessions/entries, quotas, lazy/eager eviction và secure storage. Với multi-instance deployment, không tự ghi sid vào plain logs hoặc persistent cache mà không có encryption/access controls.

## 19. Những nhầm lẫn và anti-pattern cần tránh

| Anti-pattern | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| **Cookie = session đăng nhập**. | Cookie có thể chỉ là preference; session cần server validation. | Phân biệt cookie names và auth state. |
| **Session ID = user profile**. | Identifier không chứa/không chứng minh mọi quyền. | Resource server kiểm tra session và authorization. |
| **JDK HttpClient tự có browser cookie jar**. | Request sau có thể thiếu Cookie. | Cấu hình CookieManager nếu API yêu cầu. |
| **WebClient tự lưu mọi Set-Cookie giữa subscriptions**. | Session không được gửi ở request tiếp theo. | Provider/cookie store cụ thể, test lifecycle. |
| **CookieManager static chung cho tất cả tenants**. | Session A có thể bị gửi ở operation B. | Isolate jar/credential theo identity. |
| **Thread-safe CookieStore nghĩa tenant-safe**. | Đồng bộ kỹ thuật không tách quyền truy cập. | Partition auth state theo tenant/principal. |
| **Tạo CookieManager mới mỗi request**. | Không giữ session; tốn tài nguyên. | Reuse có kiểm soát theo session identity. |
| **Cùng HTTP connection nghĩa cùng session**. | Pool không tự lưu Cookie, h2 multiplex nhiều requests. | Cookie selection theo request. |
| **Cookie chỉ theo host + port**. | Cookie không port-scoped; session có thể sang port khác. | Tách host và authorization; kiểm soát origins. |
| **Domain=.example.com chỉ gửi tới host gốc**. | Domain cookie có thể gửi tới subdomains. | Host-only cookie khi không cần chia sẻ. |
| **Path là ranh giới bảo mật mạnh**. | Same-host applications có thể tác động cookie ngoài giả định. | Auth policy và host isolation thực sự. |
| **HttpOnly nghĩa server không đọc được cookie**. | HttpOnly chỉ hạn chế scripts phía browser. | Hiểu client-side JS vs HTTP behavior. |
| **Secure và HTTPS đảm bảo session không thể bị đánh cắp**. | Logs/heap/proxy/replay vẫn có rủi ro. | Redaction, TTL, session rotation, TLS verification. |
| **SameSite=None nghĩa mọi browser đều gửi third-party cookie**. | Browser privacy/partitioning có thể chặn. | Browser tests và thiết kế login phù hợp. |
| **SameSite=Strict không cần CSRF token**. | Vẫn có các dạng tấn công/ngữ cảnh same-site. | Defense in depth và Origin/CSRF checks. |
| **CORS chặn Java client**. | CORS được browser enforce, không phải server authorization. | Xác thực/ủy quyền ở server. |
| **Java gọi POST bằng session cookie không cần CSRF token**. | Server có thể yêu cầu CSRF theo contract. | Thực hiện flow lấy token, không tắt filter bừa bãi. |
| **Copy browser sid sang backend source code**. | Lộ credential và phụ thuộc phiên người thật. | OAuth/service identity hoặc session provider bảo mật. |
| **Copy Cookie header qua mọi redirect**. | Lộ session sang origin khác. | Cookie jar theo URL + per-hop redirect policy. |
| **Bỏ Secure để chạy test HTTP**. | Cấu hình test có thể lọt production. | HTTPS test fixture khi assert Secure. |
| **Chia Set-Cookie theo dấu phẩy**. | Expires chứa dấu phẩy, parser sai. | Header APIs/parser phù hợp. |
| **Xóa CookieStore nghĩa server đã logout**. | Session vẫn có thể dùng nếu sid bị copy. | Revoke/invalidate server-side. |
| **Không rotate session ID sau login**. | Session fixation. | Regenerate identifier khi tăng trust level. |
| **S1 và S2 responses luôn đến theo thứ tự tạo**. | Session rotation race, stale overwrite. | Version/generation checks và concurrency policy. |
| **Có Set-Cookie thì response không thể được cache**. | Shared cache vẫn có thể lưu nếu directives cho phép. | Cache-Control private/no-store chủ đích. |
| **Vary: Cookie đủ để bảo vệ response riêng tư**. | Cache implementation, cardinality và partitioning có thể lỗi. | No-store/private và identity isolation. |
| **Mono.cache() tôn trọng HTTP Cache-Control**. | Reactor publisher cache không có HTTP semantics tự động. | Cache key/TTL/authorization do ứng dụng thiết kế. |
| **Cache key chỉ là GET URL** với personalized responses. | Trả response của user khác. | Không cache hoặc partition theo security context. |
| **301/308 redirect không ảnh hưởng cache/security**. | Permanent redirect có thể cache, đi thẳng sang origin mới. | Per-hop policy và cache invalidation. |
| **Chỉ assert HTTP 200 trong test**. | 200 có thể là HTML login page hoặc cache sai user. | Assert Cookie headers, content type, body và identity. |
| **Log nguyên Cookie/Set-Cookie để debug**. | Credential bị lộ vào SIEM/CI/APM. | Redact trước khi log; chỉ dùng synthetic cookies. |

### 19.1. Tránh biến HTTP client thành browser không cần thiết

Nếu API có **machine-to-machine token endpoint**, hãy dùng API contract đó thay vì mô phỏng mọi chi tiết login của trình duyệt: hidden HTML form, browser cookies, MFA, CSRF, JavaScript redirects, SameSite và third-party storage. Một chương trình tự động “đăng nhập như người dùng” thường khó bảo mật và dễ hỏng khi UI thay đổi.

Nếu legacy system bắt buộc cookie session, đóng gói trong **adapter có session lifecycle, cookie policy, timeout, redirect policy, metrics và test** riêng. Không để cookies tự phát tán trong HTTP client chung với hàng chục upstream.

### 19.2. Không thay cookie bằng Bearer một cách cơ học

~~~text
Session-cookie API expects:
  Cookie: sid=...

OAuth resource API expects:
  Authorization: Bearer access_token
~~~

Chúng đều có thể là **bearer-like credentials**, nhưng **protocol, expiry, scope, revocation và nơi gửi** không giống nhau. Không có quy tắc “lấy giá trị sid rồi gắn vào Bearer là xong”, hoặc “đặt OAuth access token trong cookie để trình duyệt tự bảo vệ”.

### 19.3. Cache public và private nên được tách thiết kế

Để CDN cache được dữ liệu public hiệu quả, tốt hơn tách các endpoints public khỏi endpoints trả dữ liệu dựa trên session, thay vì cố cache mọi response rồi thêm **Vary: Cookie**. Với business data đặc thù, có thể cache theo tenant/permission khi đã security review, nhưng không dùng một in-memory cache singleton không có identity key.

## 20. Checklist triển khai production

1. **Xác định authentication mode** của từng upstream: cookie session, OAuth Bearer, API key, mTLS hoặc kết hợp được contract hỗ trợ.
2. **Phân biệt cookie value với server-side session**, không suy từ HTTP 200 rằng người dùng đã đăng nhập.
3. **Kiểm tra Set-Cookie chính xác**, gồm Domain/Path/Secure/HttpOnly/SameSite/expiry và nhiều field lines.
4. **Dùng HTTPS/TLS validation** cho session credentials; không tắt hostname verification.
5. **Ưu tiên host-only cookie và __Host- prefix** cho browser session nhạy cảm khi phù hợp.
6. **Không coi SameSite là ranh giới origin hay CSRF protection duy nhất**; có Origin/CSRF checks khi cần.
7. **Không coi CORS là API authentication**; bảo vệ server trước cả non-browser clients.
8. **Không tự mượn browser session của người dùng** cho integration service nếu có OAuth/service account flow.
9. **Với JDK HttpClient, cấu hình CookieManager rõ ràng** hoặc chủ động không dùng cookie handler.
10. **Với Spring RestClient/RestTemplate, biết request factory thực tế** và nơi quản lý CookieStore.
11. **Với WebClient, truyền cookie theo từng request/session** hoặc tích hợp cookie provider được kiểm chứng.
12. **Với OkHttp, chọn CookieJar có semantics/lifecycle đúng**; không lưu mọi Set-Cookie vào List rồi gửi cho mọi host.
13. **Cô lập cookies theo principal, tenant và upstream security context**, không dùng singleton jar chung cho users khác nhau.
14. **Nhớ cookie không port-scoped**; khác HTTP origin về ranh giới scheme/host/port.
15. **Không tự copy Cookie/Authorization qua redirects**; validate từng Location, origin/route và destination.
16. **Giới hạn số redirect hops/attempts/deadline**, và close/release response body ở mỗi hop.
17. **Xử lý session expiry, fixation, rotation và revocation** ở cả client lẫn server.
18. **Logout phải invalidates server state**, không chỉ xóa CookieStore phía client.
19. **Nếu endpoint cần CSRF token, Java client cũng phải cung cấp đúng contract**; không gỡ server filter vì lý do tiện lợi.
20. **Không cache personalized responses trong shared cache** nếu thiếu policy và identity separation.
21. **Dùng Cache-Control: private/no-store theo độ nhạy**; không giả định Set-Cookie hoặc Vary: Cookie tự ngăn cache leak.
22. **Đặt ETag/304 và application cache keys theo đúng representation/identity**, hoặc tránh cache thông tin bí mật.
23. **Không coi Mono.cache() là HTTP response cache** hay cache per-user tự động.
24. **Định nghĩa body/header/cookie limits** để tránh memory growth và HTTP 431/request rejection.
25. **Redact Cookie, Set-Cookie, session IDs, signed URLs và CSRF tokens** trước logging/tracing/metrics.
26. **Viết unit tests** cho cookie selection, session state, expiry và policy theo identity.
27. **Viết integration tests qua socket** để thấy Set-Cookie được lưu và Cookie được gửi lại đúng.
28. **Viết browser tests** cho SameSite, HttpOnly, credentialed CORS và third-party restrictions.
29. **Viết caching tests** xác nhận response của user A không bao giờ được trả cho user B.
30. **Kiểm thử concurrent sessions, stale rotation, logout và reverse-proxy affinity** dưới tải và khi deploy rolling upgrade.

### Câu hỏi tự kiểm tra

1. Vì sao một Set-Cookie trong response không tự bảo đảm Java HttpClient sẽ gửi Cookie ở request sau?
2. Session ID khác server-side session object ở điểm nào?
3. HttpOnly ngăn điều gì và không ngăn điều gì?
4. Cookie host-only và cookie có Domain=example.com khác nhau thế nào?
5. Cookie Path có đủ làm ranh giới an toàn giữa hai ứng dụng cùng origin không?
6. Vì sao cookie không port-scoped trong khi HTTP origin phân biệt port?
7. Nếu browser không gửi cookie trong iframe cross-site, liệu Java WebClient có gặp cùng hành vi không?
8. Vì sao SameSite=None; Secure có thể vẫn không giải quyết được third-party cookie blocking?
9. CORS và CSRF khác nhau thế nào? Java HTTP client có bị CORS chặn như browser không?
10. Khi browser fetch có credentials:include, điều gì vẫn có thể ngăn Cookie được gửi?
11. Với JDK, nên gắn CookieManager bằng API nào và vì sao không dùng jar global cho nhiều tenants?
12. RestClient/RestTemplate có luôn tự quản lý cookie jar giống browser không?
13. WebClient.cookie(name, value) có tự lưu cookie cho mọi request sau này không?
14. Một OkHttp CookieJar cần kiểm tra những thuộc tính nào trước khi chọn cookie?
15. Nếu một login response là 302 + Set-Cookie, client phải làm gì trước request tới Location?
16. Vì sao GET /orders trả 200 nhưng body HTML login vẫn có thể là lỗi session?
17. Khi session ID bị rotate sau login, rủi ro session fixation và stale response race khác nhau thế nào?
18. Vì sao chỉ xóa local cookie không đủ bảo đảm logout?
19. Response có Set-Cookie có tự động không thể cache theo RFC 9111 không?
20. Cache-Control: no-cache khác no-store ra sao?
21. Tại sao Vary: Cookie có thể ảnh hưởng cache hit ratio và vẫn không thay privacy isolation?
22. Vì sao một 304 Not Modified cũng có thể dẫn tới lộ dữ liệu giữa users nếu cache key sai?
23. Nguy cơ gì khi dùng Mono.cache() trong singleton service trả user profile?
24. Kiểm thử nào chứng minh client A và B không sử dụng cùng sid dù cùng hostname?
25. Khi Java client bị mất session, cần kiểm tra client CookieStore hay server session store trước, và dựa vào bằng chứng nào?

**Kết luận:** **Cookie** là cơ chế lưu và gửi lại dữ liệu HTTP, còn **session** là một ngữ cảnh xác thực/trạng thái có vòng đời và quyền truy cập riêng. Trình duyệt thường tự quản lý cookie jar, SameSite, privacy và CORS/CSRF-related behavior; Java HTTP clients chỉ có những cơ chế mà ứng dụng/transport cấu hình, **không tự biến thành trình duyệt**. Một HTTP integration tin cậy phải giữ cookie đúng **host/domain/path/secure policy và đúng user/tenant**, tránh rò qua redirects/logs, quản lý expiry/logout, và phân tách **cookie jar, server session store, response cache, connection pool**. Với dữ liệu cá nhân hóa, **Cache-Control/identity isolation** quan trọng không kém cookie management.

### Tài liệu tham khảo

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265) — Set-Cookie, Cookie, Domain, Path, Secure, HttpOnly và expiration.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — requests/responses, headers, redirects và status.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — Cache-Control, private/no-store, Vary, validation và shared cache.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) — phân biệt Bearer access token và cookie auth.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies) — browser cookie basics và security attributes.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie) — cookie attributes, prefixes, SameSite và partitioning.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — browser CORS và credentialed requests.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — session IDs, attributes, rotation, expiry và logout.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html) — CSRF tokens, SameSite và Origin checks.
- [Java SE 21 — CookieManager](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieManager.html) — CookiePolicy và CookieStore handling.
- [Java SE 21 — CookieHandler](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/CookieHandler.html) — cookie request/response interface.
- [Java SE 21 — HttpCookie](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/HttpCookie.html) — cookie attributes và state representation.
- [Java SE 21 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html) — cookieHandler và redirect configuration.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, RestTemplate và request factory.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — request cookies, response cookies và reactive response handling.
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html) — CSRF protection trong servlet/session applications.
- [OkHttp — Recipes](https://square.github.io/okhttp/recipes/) — OkHttp client usage, CookieJar và lifecycle.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — kiểm thử Set-Cookie/Cookie bằng HTTP server loopback.
