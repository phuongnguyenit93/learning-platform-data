# Credentials và wildcard origin không dùng cùng nhau

## Mục tiêu

Cross-Origin Resource Sharing (CORS) là cơ chế của trình duyệt cho phép một trang web đọc response từ origin khác theo chính sách do server đích công bố. Khi request cần gửi credentials, server phải xác định origin được phép một cách rõ ràng. Response không thể dùng Access-Control-Allow-Origin với giá trị wildcard (*) để cấp quyền đọc response cho một request có credentials mode là include.

Nếu server trả Access-Control-Allow-Origin: * cùng Access-Control-Allow-Credentials: true, trình duyệt không chia sẻ response cho JavaScript của trang gọi. Cấu hình này không trở thành hợp lệ chỉ vì server đã xác thực người dùng, vì CORS là một hợp đồng giữa browser và server về việc origin nào được phép đọc response. Khi cần credentials, server phải kiểm tra Origin với allowlist đáng tin cậy rồi trả về đúng origin đã được chấp thuận, đồng thời gửi Access-Control-Allow-Credentials: true.

Lỗi phổ biến là phản chiếu nguyên Origin từ request vào response, dùng wildcard cho mọi subdomain, cho phép Origin: null hoặc bật credentials toàn cục. Những cấu hình này có thể trao quyền đọc dữ liệu phiên đăng nhập cho website không được tin cậy. Ngoài ra, CORS không thay thế authentication, authorization hoặc CSRF protection: request đơn giản có thể được gửi tới server ngay cả khi browser không cho JavaScript đọc response.

Sau bài học, người học có thể:

1. Giải thích vì sao wildcard origin không dùng được với credentialed CORS request.
2. Phân biệt credentials mode của Fetch/XHR với việc client tự thêm một header.
3. Cấu hình origin allowlist chính xác theo scheme, host và port.
4. Trả Access-Control-Allow-Credentials và các CORS header theo đúng semantics.
5. Xử lý preflight, method, request header và response header được expose.
6. Dùng Vary: Origin khi response thay đổi theo Origin để tránh cache nhầm.
7. Phân biệt CORS với authentication, authorization và CSRF.
8. Kiểm thử browser behavior, cookie policy, cache và các trường hợp origin độc hại.

## 1. Origin và credentials trong CORS

### 1.1. Origin gồm những thành phần nào?

Origin là bộ ba scheme, host và port. Ví dụ:

| URL | Origin |
|---|---|
| https://app.example.com/page | https://app.example.com |
| https://app.example.com:8443/page | https://app.example.com:8443 |
| http://app.example.com/page | http://app.example.com |
| https://admin.example.com/page | https://admin.example.com |

Các URL trên không cùng origin nếu khác scheme, host hoặc port. Path, query và fragment không thuộc origin.

Không kiểm tra origin bằng cách so sánh một phần chuỗi. Ví dụ, kiểm tra chuỗi có chứa example.com có thể chấp nhận host giả như example.com.attacker.test hoặc attacker-example.com. Hãy parse origin bằng thư viện chuẩn và so sánh chính xác với các origin đã cấu hình.

### 1.2. Credentials là gì?

Trong Fetch, credentials mode điều khiển việc request có sử dụng credentials của browser hay không. Giá trị thường gặp:

- omit: không gửi credentials.
- same-origin: gửi credentials cho request cùng origin theo quy tắc Fetch.
- include: cho phép gửi credentials cả khi request cross-origin, tùy các chính sách cookie và browser khác.

Trong XMLHttpRequest, thuộc tính withCredentials điều khiển việc gửi credentials trong một số request cross-origin và việc xử lý cookie liên quan.

Credentials có thể bao gồm cookie, HTTP authentication state và TLS client certificate theo mô hình Fetch/browser. Một Authorization header do JavaScript tự đặt là một request header cần được xử lý theo CORS header policy; nó không nên bị nhầm với việc cookie tự động được gửi. Authorization thường làm phát sinh preflight và phải được nêu rõ trong Access-Control-Allow-Headers.

Ví dụ Fetch:

~~~javascript
const response = await fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include"
});
~~~

Ví dụ XMLHttpRequest:

~~~javascript
const xhr = new XMLHttpRequest();
xhr.open("GET", "https://api.example.com/account");
xhr.withCredentials = true;
xhr.send();
~~~

Chỉ bật credentials khi chức năng thực sự cần danh tính hoặc trạng thái phiên từ browser. Không bật mặc định cho mọi endpoint hoặc mọi origin.

### 1.3. CORS quyết định browser có chia sẻ response hay không

CORS là cơ chế browser áp dụng để quyết định JavaScript ở origin gọi có được đọc response cross-origin hay không. Nó không phải firewall chặn mọi request cross-origin.

Với một số request đơn giản, browser có thể gửi request tới server rồi mới kiểm tra response headers để quyết định có cho JavaScript đọc response hay không. Nếu CORS check thất bại, script không đọc được response, nhưng side effect phía server có thể đã xảy ra.

Với request cần preflight, browser gửi OPTIONS trước để hỏi server có cho phép method và request headers dự kiến hay không. Nếu preflight không đạt, browser không gửi actual request theo flow đó. Tuy nhiên, preflight không thay thế CSRF protection vì không phải mọi request đều cần preflight.

## 2. Vì sao credentials và wildcard origin không tương thích?

### 2.1. Wildcard không xác định một origin được tin cậy

Access-Control-Allow-Origin: * có nghĩa response có thể được chia sẻ cho bất kỳ origin nào theo quy tắc CORS không credentials. Nó không xác định một website cụ thể mà server đã tin cậy.

Khi request có credentials mode là include, browser cần một origin cụ thể được server cho phép. Wildcard không đáp ứng điều kiện đó. Vì vậy response sau không hợp lệ cho credentialed CORS:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"account":"current-user"}
~~~

Browser sẽ không cho JavaScript ở origin gọi đọc response này theo CORS. Việc thêm Access-Control-Allow-Credentials: true không làm wildcard trở thành hợp lệ.

### 2.2. Phản hồi đúng phải nêu origin cụ thể

Nếu ứng dụng cho phép https://app.example.com truy cập API bằng cookie phiên, response có thể là:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"account":"current-user"}
~~~

Origin phải là giá trị đã được kiểm tra với allowlist. Không sao chép bất kỳ Origin nào từ request chỉ vì header đó có mặt.

Access-Control-Allow-Credentials phải có giá trị true chính xác theo cú pháp CORS. Không dùng TRUE, True, 1 hoặc danh sách nhiều giá trị. Header này chỉ cho browser biết response được phép tham gia credentialed CORS; nó không xác thực user và không cấp quyền nghiệp vụ.

### 2.3. Wildcard chỉ phù hợp khi không dùng credentials

Nếu API công khai và không cần credentials, wildcard có thể phù hợp:

~~~http
Access-Control-Allow-Origin: *
Content-Type: application/json
~~~

Client tương ứng không được dùng credentials mode include cho request này. Nếu JavaScript đặt credentials: include, browser sẽ từ chối chia sẻ response khi Access-Control-Allow-Origin là wildcard.

Hãy phân loại endpoint theo nhu cầu:

| Loại API | Origin response | Credentials |
|---|---|---|
| Dữ liệu công khai, không có session | Có thể dùng * | Không dùng include |
| API cá nhân dùng cookie phiên | Origin cụ thể trong allowlist | Có thể bật true |
| API nội bộ cho một portal xác định | Origin cụ thể trong allowlist | Chỉ bật nếu cần |
| API không hỗ trợ browser cross-origin | Không gửi CORS grant | Không mở quyền CORS |

Không dùng wildcard chỉ để tránh phải quản lý allowlist cho API có dữ liệu theo user hoặc tenant.

## 3. Xây dựng origin allowlist chính xác

### 3.1. So sánh origin đã parse

Allowlist nên chứa các origin đầy đủ và chính xác, ví dụ:

~~~text
https://app.example.com
https://admin.example.com
https://portal.partner.example
~~~

Kiểm tra:

- Scheme phải đúng, thường là HTTPS trong production.
- Host phải khớp chính xác.
- Port phải khớp chính xác nếu không dùng port mặc định.
- Không cho phép userinfo trong origin.
- Không chấp nhận path, query hoặc fragment như một phần của origin.
- Không tự động hạ chữ hoa/thường hoặc chuẩn hóa ngoài quy tắc parser.
- Không chấp nhận suffix hoặc substring match.

Hostnames có quy tắc case-insensitive trong DNS, nhưng cần parse origin theo chuẩn trước khi so sánh canonical host. Không tự viết phép so sánh chuỗi tùy tiện.

### 3.2. Không phản chiếu Origin tùy ý

Mẫu nguy hiểm:

~~~javascript
response.setHeader("Access-Control-Allow-Origin", request.headers.origin);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Đây là lỗi nghiêm trọng vì mọi website có thể tự đặt Origin trong request từ browser context hợp lệ của nó; server phản chiếu giá trị mà không kiểm tra thì đã cấp quyền cho origin không tin cậy.

Mẫu đúng là kiểm tra allowlist trước:

~~~javascript
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

const origin = parseAndValidateOrigin(request.headers.origin);

if (origin && allowedOrigins.has(origin.serialized)) {
  response.setHeader("Access-Control-Allow-Origin", origin.serialized);
  response.setHeader("Access-Control-Allow-Credentials", "true");
  response.setHeader("Vary", "Origin");
}
~~~

Đây là pseudocode. parseAndValidateOrigin phải dùng URL/origin parser chuẩn, từ chối giá trị malformed và chỉ trả về serialization hợp lệ. Không chỉ trim hoặc kiểm tra bằng regex đơn giản.

Nếu Origin không có hoặc không nằm trong allowlist, không gửi CORS grant cho origin đó. Endpoint vẫn phải thực hiện authentication, authorization và CSRF policy như bình thường.

### 3.3. Không dùng wildcard subdomain theo kiểu suffix ngây thơ

Một số hệ thống muốn cho phép mọi subdomain của một domain. Kiểm tra kiểu endsWith("example.com") có thể chấp nhận hostname giả có phần cuối trùng chuỗi. Nếu thật sự cần subdomain policy, parse hostname và kiểm tra ranh giới label: host phải bằng domain gốc hoặc kết thúc bằng dấu chấm cộng domain gốc, đồng thời phải xác minh scheme và port.

Tuy vậy, wildcard subdomain có thể bao gồm subdomain do người dùng, tenant hoặc dịch vụ ít tin cậy kiểm soát. Hãy ưu tiên danh sách origin cụ thể. Nếu cho phép pattern, đánh giá quyền kiểm soát DNS, hosting, subdomain takeover và khả năng nội dung không tin cậy chạy tại các subdomain đó.

Không cấu hình CORS credentialed cho toàn bộ *.example.com chỉ vì các website dùng chung domain.

### 3.4. Xử lý Origin: null

Origin có thể là null trong một số context như tài liệu sandboxed, file URL hoặc opaque origin. Không tự động cho phép null để hỗ trợ một trường hợp hiếm.

Nếu có use case cần origin null, tách thành endpoint và flow riêng, đánh giá nguồn tạo opaque origin, dữ liệu có thể truy cập và biện pháp xác thực khác. Không cho phép null trên API có session hoặc dữ liệu nhạy cảm chỉ để làm cho một iframe hoạt động.

## 4. Cấu hình response headers

### 4.1. Bộ header cơ bản cho credentialed CORS

Một response credentialed CORS thường cần:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Nếu request dùng preflight, response OPTIONS còn có thể cần:

~~~http
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Content-Type, X-Request-ID, Authorization
Access-Control-Max-Age: 600
~~~

Chỉ liệt kê method và request header thực sự cần. Authorization phải được nêu rõ trong allow-header policy khi client gửi header này. Không dùng wildcard cho mọi method hoặc header như một cách mở quyền rộng; với credentialed request, wildcard trong một số CORS response header có semantics đặc biệt và có thể được hiểu như tên header literal thay vì grant toàn bộ.

### 4.2. Access-Control-Allow-Origin chỉ có một origin

Response không nên gửi danh sách origin phân tách bằng dấu phẩy:

~~~http
Access-Control-Allow-Origin: https://app.example.com, https://admin.example.com
~~~

Đây không phải cách khai báo nhiều origin hợp lệ. Với mỗi request, server kiểm tra Origin và trả về đúng một origin được chấp thuận. Nếu Origin không được phép, không trả grant tương ứng.

Không trả hai header Access-Control-Allow-Origin. Nhiều giá trị có thể làm browser từ chối response và thể hiện cấu hình gateway/backend không nhất quán.

### 4.3. Access-Control-Allow-Credentials

Header này phải có giá trị true chính xác nếu server cho phép browser chia sẻ response cho request có credentials mode include. Không gửi header này hoặc dùng giá trị khác nếu endpoint không cần credentialed CORS.

Không nhầm header này với việc server đã xác minh cookie. Authentication vẫn cần kiểm tra session hoặc token; authorization vẫn cần kiểm tra user có quyền truy cập resource.

### 4.4. Access-Control-Allow-Methods

Liệt kê method mà resource hỗ trợ và policy CORS cho phép từ origin đó. Không quảng bá DELETE hoặc PATCH nếu endpoint không hỗ trợ hoặc user của origin đó không được phép dùng.

CORS method policy không thay route method allowlist và authorization. Một request có method được CORS cho phép vẫn có thể bị endpoint trả 405 hoặc 403.

### 4.5. Access-Control-Allow-Headers

Liệt kê request header mà browser được phép gửi trong actual request sau preflight. Với credentialed request, nêu rõ các header cần dùng, chẳng hạn Content-Type, X-Request-ID hoặc Authorization.

Không phản chiếu nguyên Access-Control-Request-Headers từ request mà không kiểm tra. Parse danh sách header name, chuẩn hóa theo quy tắc HTTP và kiểm tra từng tên với allowlist. Không dùng header value do client cung cấp làm CORS policy.

### 4.6. Access-Control-Expose-Headers

Header này cho biết JavaScript có thể đọc những response header không thuộc danh sách safelisted. Nếu client cần đọc X-Request-ID hoặc Content-Disposition, hãy expose đúng các header cần thiết.

Với credentialed request, wildcard trong Access-Control-Expose-Headers không có nghĩa là expose mọi header; nó được xem như tên header literal theo semantics Fetch. Hãy liệt kê header cụ thể.

Không expose Set-Cookie để JavaScript đọc; browser không cho script truy cập Set-Cookie như một response header thông thường. Việc đặt hoặc cập nhật cookie được quản lý theo cookie rules của browser.

## 5. Preflight và credentialed request

### 5.1. Preflight là gì?

Browser gửi preflight OPTIONS khi request cross-origin không thuộc loại simple request, ví dụ dùng method như PUT/PATCH/DELETE hoặc request header không safelisted.

Ví dụ preflight request:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, x-request-id
~~~

Server có thể trả:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, X-Request-ID
Access-Control-Max-Age: 600
Vary: Origin
~~~

Preflight request thông thường không mang credentials của actual request. Tuy nhiên, nếu actual request dùng credentials mode include, response preflight vẫn phải thỏa các điều kiện CORS tương ứng, bao gồm origin cụ thể và Access-Control-Allow-Credentials: true.

### 5.2. Không yêu cầu session cookie trên preflight theo cách làm hỏng flow

Vì preflight thường không gửi cookie phiên của actual request, middleware authentication có thể vô tình trả 401 cho OPTIONS và làm browser không gửi actual request.

Thiết kế phù hợp:

- Xử lý OPTIONS theo CORS policy trước middleware yêu cầu session nếu cần.
- Chỉ trả preflight grant cho origin, method và header đã được allowlist.
- Không coi preflight là bằng chứng người dùng đã đăng nhập.
- Actual request vẫn phải authentication và authorization đầy đủ.
- Không thực hiện side effect nghiệp vụ trong OPTIONS.

Preflight chỉ hỏi browser có thể gửi request dự kiến hay không; nó không xác thực người dùng và không cấp quyền trên resource.

### 5.3. Actual request vẫn cần xác thực

Sau preflight thành công, browser gửi actual request theo credentials mode. Server phải xác minh session cookie hoặc credential theo cơ chế xác thực của API.

Ví dụ response actual request:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"updated":true}
~~~

Không dựa vào việc request đã qua preflight để bỏ authentication hoặc authorization. Client không phải browser cũng có thể tự gửi OPTIONS hoặc tự tạo header; CORS không phải ranh giới tin cậy phía server.

## 6. Cookie policy vẫn áp dụng

### 6.1. CORS không ghi đè SameSite

Ngay cả khi CORS được cấu hình đúng và Fetch dùng credentials: include, cookie vẫn chịu các quy tắc cookie của browser như SameSite, Secure, Domain, Path và third-party cookie restrictions.

Ví dụ, cookie SameSite=Lax hoặc Strict thường không được gửi trong một số cross-site subresource request. Cookie SameSite=None thường cần Secure. Cấu hình CORS không thể buộc browser gửi cookie mà cookie policy không cho phép.

### 6.2. Cross-origin không luôn là cross-site

Origin và site là hai khái niệm khác nhau. Hai subdomain có thể khác origin nhưng vẫn cùng site theo quy tắc schemeful site. Ngược lại, một origin khác domain thường là cross-site.

Vì vậy, cần kiểm tra cả CORS policy và cookie SameSite behavior. Không suy luận rằng cookie được gửi chỉ vì hai URL khác origin hoặc vì Access-Control-Allow-Credentials: true có mặt.

### 6.3. Third-party cookie restrictions

Browser và privacy setting có thể chặn hoặc partition third-party cookies. Credentialed CORS không bảo đảm cookie bên thứ ba sẽ luôn được gửi. Thiết kế sản phẩm nên hạn chế phụ thuộc vào cross-site cookie nếu có thể, hoặc dùng flow đăng nhập/ủy quyền phù hợp với chính sách browser hiện tại.

Không hướng dẫn người dùng tắt bảo vệ browser như một cách sửa CORS. Hãy kiểm tra cookie attributes, browser policy và kiến trúc đăng nhập.

## 7. CORS không thay thế CSRF protection

### 7.1. Request có thể được gửi dù response không đọc được

Một website độc hại có thể khiến browser gửi một số request tới API khác. Với simple request, server có thể nhận request và thực hiện side effect trước khi browser chặn JavaScript đọc response do CORS không đạt.

Nếu endpoint thay đổi trạng thái và dùng cookie tự động, cần CSRF protection. Ví dụ:

- CSRF token gắn với session.
- SameSite cookie phù hợp nhưng không dùng như lớp duy nhất cho mọi kiến trúc.
- Kiểm tra Origin hoặc Referer cho các thao tác phù hợp.
- Yêu cầu custom header và preflight trong một số API, kết hợp server validation.
- Không dùng GET cho side effect.
- Authorization theo user, resource và action.

### 7.2. CORS allowlist và CSRF policy phải nhất quán

Origin được CORS cho phép không tự động có quyền thực hiện mọi thao tác. Ngược lại, Origin không được CORS cho phép không có nghĩa request không thể tới server.

Thiết kế nên tách:

- CORS: origin nào được browser cho phép đọc response.
- Authentication: request thuộc user hoặc service nào.
- Authorization: principal có quyền với resource/action nào.
- CSRF: request có được khởi tạo hợp lệ trong browser context đã xác thực không.

Không dùng Access-Control-Allow-Origin như cơ chế authorization.

## 8. Cache và Vary: Origin

### 8.1. Response thay đổi theo Origin phải có Vary

Nếu server trả Access-Control-Allow-Origin khác nhau tùy Origin request, response representation phụ thuộc header Origin. Thêm:

~~~http
Vary: Origin
~~~

Điều này thông báo cho cache rằng response có thể khác nhau theo Origin. Nếu thiếu Vary, shared cache có thể phục vụ response chứa CORS header của origin này cho request từ origin khác, dẫn đến lỗi hoặc rò rỉ dữ liệu tùy cache key và cấu hình.

Vary không thay authorization hoặc cache-control. Với dữ liệu cá nhân, vẫn phải đặt cache policy phù hợp, thường là private hoặc no-store tùy trường hợp.

### 8.2. Không ghi đè Vary hiện có

Một response có thể đã có Vary: Accept-Encoding hoặc các field khác. Middleware CORS cần bổ sung Origin vào danh sách Vary theo cách không làm mất giá trị đã có, không tạo duplicate mâu thuẫn và không ghi Vary: * một cách vô tình.

Kiểm thử qua CDN, reverse proxy và application framework vì một lớp có thể gộp hoặc ghi đè header.

### 8.3. Preflight cache khác response cache

Access-Control-Max-Age điều khiển thời gian browser có thể cache kết quả preflight. Nó không phải Cache-Control của response API và không quyết định dữ liệu response được lưu bao lâu.

Đặt max-age phù hợp với khả năng thay đổi policy. Khi thu hồi origin hoặc method, cân nhắc rằng browser có thể giữ kết quả preflight đã cache trong thời gian cho phép. Actual request vẫn cần server authorization và route policy.

## 9. Các lỗi cấu hình thường gặp

### 9.1. Wildcard cùng credentials

Không gửi:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Thay bằng origin cụ thể đã xác minh, hoặc tắt credentials và dùng wildcard cho API công khai thực sự không cần credential.

### 9.2. Phản chiếu mọi Origin

Không lấy Origin request rồi trả lại mà không kiểm tra. Đây là allow-all dưới hình thức phản chiếu. Dùng allowlist đầy đủ, không dùng regex suffix thiếu ranh giới.

### 9.3. Allow origin theo substring hoặc regex lỏng

Không chấp nhận origin chỉ vì hostname chứa domain tin cậy. Parse origin và so sánh scheme, hostname, port theo contract. Với wildcard subdomain, xác minh ranh giới DNS label và quyền kiểm soát từng subdomain.

### 9.4. Cho phép Origin: null

Không thêm null vào allowlist rộng. Opaque origin có thể đến từ nhiều context không tương đương một website đáng tin. Nếu cần, tạo flow riêng có threat model và kiểm soát khác.

### 9.5. Nhiều Access-Control-Allow-Origin

Không trả nhiều origin trong một header hoặc nhiều header cùng tên. Chọn đúng một origin cho mỗi response theo request đã xác minh.

### 9.6. Dùng wildcard cho methods/headers/exposed headers khi có credentials

Trong credentialed CORS, một số wildcard không được diễn giải như quyền mở rộng như nhiều người nghĩ. Hãy liệt kê method, request header và response header cụ thể. Đặc biệt, Authorization cần được cho phép rõ ràng trong Access-Control-Allow-Headers khi được sử dụng.

### 9.7. Bật credentials toàn cục

Không bật Access-Control-Allow-Credentials cho toàn bộ API chỉ để một frontend sử dụng cookie. Chỉ bật cho endpoint và origin cần thiết. API public hoặc endpoint không cần session nên giữ policy không credentials.

### 9.8. Chỉ sửa ở frontend

Frontend không thể sửa CORS response headers do server đích quyết định. Không dùng proxy development hoặc browser extension làm giải pháp production. Cần cấu hình đúng ở API gateway, reverse proxy hoặc application response owner.

## 10. Ví dụ triển khai policy theo allowlist

### 10.1. Cấu hình theo endpoint

Giả sử API có hai nhóm:

| Nhóm | Origin được phép | Credentials |
|---|---|---|
| Public catalog | Mọi origin đọc dữ liệu công khai | Không |
| User profile | https://app.example.com | Có |
| Admin API | https://admin.example.com | Có, kèm quyền admin |
| Partner integration | Origin partner được đăng ký riêng | Chỉ khi hợp đồng yêu cầu |

Không dùng một policy toàn cục nếu các endpoint có mức nhạy cảm khác nhau.

### 10.2. Middleware pseudocode

~~~javascript
const credentialedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function applyCors(request, response, routePolicy) {
  const origin = parseAndValidateOrigin(request.headers.origin);

  if (!origin) {
    return;
  }

  if (routePolicy.publicWithoutCredentials) {
    response.setHeader("Access-Control-Allow-Origin", "*");
    return;
  }

  if (!routePolicy.credentialed || !credentialedOrigins.has(origin.serialized)) {
    return;
  }

  response.setHeader("Access-Control-Allow-Origin", origin.serialized);
  response.setHeader("Access-Control-Allow-Credentials", "true");
  appendVary(response, "Origin");
}
~~~

Pseudocode này chỉ minh họa nguyên tắc. Trong hệ thống thực tế, policy nên được cấu hình theo route, method và audience; preflight cần xử lý riêng; parseAndValidateOrigin phải dùng parser chuẩn; appendVary phải giữ các Vary field hiện có. Không chỉ dùng một set toàn cục nếu partner origin chỉ được phép với một API cụ thể.

### 10.3. Xử lý preflight

~~~javascript
function handlePreflight(request, response, policy) {
  const origin = parseAndValidateOrigin(request.headers.origin);
  const requestedMethod = parseMethod(
    request.headers["access-control-request-method"]
  );
  const requestedHeaders = parseHeaderNameList(
    request.headers["access-control-request-headers"] || ""
  );

  if (!origin || !policy.origins.has(origin.serialized)) {
    return response.sendStatus(403);
  }

  if (!policy.methods.has(requestedMethod)) {
    return response.sendStatus(403);
  }

  if (!requestedHeaders.every((name) => policy.headers.has(name))) {
    return response.sendStatus(403);
  }

  response.setHeader("Access-Control-Allow-Origin", origin.serialized);
  response.setHeader("Access-Control-Allow-Credentials", "true");
  response.setHeader("Access-Control-Allow-Methods", [...policy.methods].join(", "));
  response.setHeader("Access-Control-Allow-Headers", [...policy.headers].join(", "));
  response.setHeader("Access-Control-Max-Age", "600");
  appendVary(response, "Origin");
  return response.sendStatus(204);
}
~~~

Mã thực tế cần xử lý method/header parsing theo HTTP grammar, tránh trả grant cho policy không phù hợp và không phụ thuộc vào dữ liệu do client yêu cầu. Không coi OPTIONS thành công là authentication. Actual request phải đi qua middleware bảo vệ đầy đủ.

## 11. Kiểm thử và tiêu chí chấp nhận

### 11.1. Ma trận origin và credentials

| Request | Response CORS | Kết quả browser mong đợi |
|---|---|---|
| credentials omit, ACAO * | ACAO * | Có thể chia sẻ response nếu các điều kiện khác đạt |
| credentials include, ACAO * và ACAC true | Wildcard | Browser từ chối chia sẻ response |
| credentials include, origin cụ thể trong allowlist, ACAC true | Origin chính xác + true | Có thể chia sẻ response nếu cookie/policy khác cho phép |
| credentials include, origin ngoài allowlist | Không có grant phù hợp | JavaScript không đọc được response |
| credentials include, ACAO cụ thể nhưng thiếu ACAC true | Không đủ header | Browser từ chối chia sẻ response |
| credentials omit, origin cụ thể | Origin cụ thể | Có thể chia sẻ nếu policy cho phép |
| Origin: null | Không có grant trừ flow riêng | Bị từ chối theo mặc định |

### 11.2. Kiểm thử origin parser

- Origin hợp lệ với HTTPS và port mặc định.
- Origin khác scheme.
- Origin có port không mặc định.
- Host giả có suffix hoặc substring trùng domain tin cậy.
- Origin có userinfo hoặc path không hợp lệ.
- Origin malformed hoặc nhiều giá trị.
- Origin null.
- Origin không có trong allowlist.
- Subdomain bị kiểm soát bởi tenant hoặc user không tin cậy.
- IDN/punycode và hostname canonicalization theo parser chuẩn.

### 11.3. Kiểm thử preflight và actual request

- OPTIONS preflight không cần session cookie nhưng chỉ cấp grant theo policy.
- Actual request có credentials vẫn phải authentication.
- Method không được phép bị từ chối.
- Header không nằm allowlist bị từ chối.
- Authorization header cần được liệt kê rõ.
- Wildcard trong methods/headers/expose không bị hiểu nhầm là allow-all trong credentialed flow.
- CORS middleware không thực hiện side effect nghiệp vụ.
- Error response cũng có CORS behavior được xác định theo policy.

### 11.4. Kiểm thử cookie và CSRF

- Cookie SameSite, Secure, Domain và Path theo browser behavior.
- Third-party cookie restriction hoặc partitioning.
- Request đơn giản cross-site có thể tới server; CSRF protection vẫn hoạt động.
- Origin/Referer validation cho thao tác nhạy cảm theo policy.
- CSRF token không bị log hoặc expose qua response header ngoài nhu cầu.
- Session expired hoặc unauthorized trả lỗi đúng mà không rò rỉ dữ liệu.

### 11.5. Kiểm thử cache và infrastructure

- Response thay đổi theo Origin có Vary: Origin.
- Vary hiện có không bị ghi đè.
- CDN/shared cache không phục vụ CORS header sai origin.
- Credentialed response có Cache-Control phù hợp.
- Gateway và application không phát hai ACAO header.
- Reverse proxy không phản chiếu hoặc rewrite Origin ngoài policy.
- Preflight max-age và policy revocation được kiểm tra.
- Kiểm thử bằng browser thật, không chỉ curl hoặc unit test.

Curl có thể giúp xem header server trả về, nhưng không thực hiện đầy đủ browser CORS enforcement. Cần integration test bằng browser hoặc automation browser để xác nhận JavaScript thực sự đọc được hay bị chặn.

### 11.6. Tiêu chí chấp nhận

Có thể phát hành khi:

- Endpoint được phân loại rõ có cần credentials hay không.
- Credentialed response luôn trả một origin cụ thể đã xác minh, không dùng wildcard.
- Access-Control-Allow-Credentials chỉ có giá trị true chính xác khi cần.
- Origin allowlist so sánh scheme, host và port theo parser chuẩn.
- Không phản chiếu Origin tùy ý hoặc dùng substring match.
- Origin null bị từ chối trừ flow riêng đã được phê duyệt.
- Preflight method và request header được kiểm tra theo allowlist.
- Authentication, authorization và CSRF độc lập với CORS.
- Cookie policy được kiểm thử trên browser hỗ trợ.
- Vary: Origin và cache policy được cấu hình đúng.
- Có test browser thật cho cả origin được phép và bị từ chối.

## 12. Sai lầm thường gặp

- **Dùng Access-Control-Allow-Origin: * cùng credentials:** browser từ chối chia sẻ response cho credentialed request.
- **Phản chiếu Origin mà không kiểm tra:** mọi website có thể được cấp quyền đọc response.
- **Cho phép mọi subdomain:** có thể tin nhầm subdomain do bên ít tin cậy kiểm soát.
- **So sánh hostname bằng substring:** dễ chấp nhận domain giả.
- **Cho phép Origin: null:** có thể cấp quyền cho opaque origin ngoài dự kiến.
- **Trả nhiều origin trong một header:** không phải cú pháp grant nhiều origin hợp lệ.
- **Bật credentials toàn cục:** mở rộng quyền đọc dữ liệu phiên cho endpoint không cần.
- **Cho rằng ACAC true xác thực user:** header CORS không thay authentication.
- **Cho rằng preflight xác thực user:** preflight thường không mang credentials của actual request.
- **Cho rằng CORS chặn mọi request:** simple request có thể tới server dù response không đọc được.
- **Dùng CORS thay CSRF protection:** side effect vẫn có thể xảy ra.
- **Quên Vary: Origin:** cache có thể phục vụ header CORS không phù hợp.
- **Dùng wildcard cho header/method/expose khi có credentials:** semantics không phải lúc nào cũng là allow-all.
- **Nhầm origin với site:** cookie SameSite có quy tắc riêng.
- **Cho rằng credentials include buộc cookie luôn được gửi:** browser cookie policy và third-party restrictions vẫn áp dụng.
- **Chỉ test bằng curl:** không xác minh browser enforcement.
- **Sửa CORS ở frontend:** response headers phải được cấu hình ở server hoặc gateway.

## 13. Checklist review

Trước khi bật credentialed CORS, hãy xác nhận:

- [ ] Endpoint có nhu cầu dùng cookie hoặc credentials cross-origin được xác định rõ.
- [ ] Origin được parse theo chuẩn và so sánh chính xác scheme, host, port.
- [ ] Allowlist cụ thể theo route/audience; không phản chiếu Origin tùy ý.
- [ ] Credentialed response không dùng Access-Control-Allow-Origin: *.
- [ ] Access-Control-Allow-Credentials có giá trị true chính xác khi cần.
- [ ] Mỗi response chỉ có một Access-Control-Allow-Origin.
- [ ] Origin null bị từ chối theo mặc định.
- [ ] Wildcard subdomain được đánh giá về quyền kiểm soát DNS/hosting; ưu tiên origin cụ thể.
- [ ] Methods và request headers được allowlist; Authorization được nêu rõ khi cần.
- [ ] Exposed response headers được liệt kê cụ thể; không dựa vào wildcard khi có credentials.
- [ ] Preflight OPTIONS được xử lý mà không yêu cầu cookie session, nhưng chỉ cấp grant theo policy.
- [ ] Actual request vẫn authentication, authorization và CSRF validation.
- [ ] Cookie SameSite, Secure, Domain, Path và third-party restrictions được kiểm thử.
- [ ] Response thay đổi theo Origin có Vary: Origin.
- [ ] Cache-Control phù hợp với dữ liệu cá nhân và credentialed response.
- [ ] Gateway, proxy và application không tạo CORS header mâu thuẫn.
- [ ] Có browser integration test cho origin được phép, bị từ chối, credentials include và preflight.
- [ ] Log không ghi cookie, token hoặc credential trong quá trình debug CORS.

Credentialed CORS yêu cầu server chỉ rõ origin được tin cậy. Khi request dùng credentials mode include, không trả wildcard origin; hãy parse Origin, đối chiếu allowlist và trả đúng một origin cụ thể cùng Access-Control-Allow-Credentials: true. Kết hợp preflight policy, Vary: Origin, cookie rules và cache controls. Giữ authentication, authorization và CSRF thành các kiểm soát riêng, vì CORS chỉ quyết định browser có chia sẻ response cho JavaScript hay không chứ không bảo đảm request không được gửi hoặc side effect không xảy ra.
