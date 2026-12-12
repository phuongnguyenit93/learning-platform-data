# Kiểm tra response header ở browser thực tế

## Mục tiêu

CORS (Cross-Origin Resource Sharing) là cơ chế mà trình duyệt dùng để quyết định một trang web có được phép đọc response từ một origin khác hay không. Cấu hình CORS thường được thực hiện ở ứng dụng, API gateway hoặc reverse proxy, nhưng kết quả cần được xác minh trong browser vì browser mới là thành phần thực thi Same-Origin Policy và CORS protocol.

Chỉ nhìn thấy một header trong cấu hình server hoặc một response từ lệnh gọi HTTP không chứng minh browser sẽ chấp nhận response. Browser còn xét origin thực tế, loại request, preflight, credentials, redirect, response cuối cùng và các quy tắc của Fetch/CORS.

Sau bài học này, bạn có thể:

- Xác định origin của trang gọi và kiểm tra header CORS trên response thực tế.
- Phân biệt preflight OPTIONS với request thực tế.
- Kiểm tra Allow-Origin, Allow-Credentials, Allow-Methods, Allow-Headers và Expose-Headers.
- Hiểu ảnh hưởng của credentials, wildcard, redirect và response lỗi.
- Dùng DevTools Network và Console để xác định chính xác bước CORS bị từ chối.
- Phân biệt CORS với authentication, authorization và CSRF protection.

## 1. CORS được browser thực thi

Origin được xác định bởi bộ ba scheme, host và port. Ví dụ, các địa chỉ sau là các origin khác nhau:

| URL | Khác biệt |
| --- | --- |
| https://app.example.com | Origin của ứng dụng |
| https://api.example.com | Host khác |
| http://app.example.com | Scheme khác |
| https://app.example.com:8443 | Port khác |

Same-Origin Policy mặc định hạn chế JavaScript ở một origin đọc dữ liệu từ origin khác. CORS cho phép server khai báo những origin nào được browser cho phép đọc response.

Ví dụ, trang tại https://app.example.com gọi API https://api.example.com. Browser gửi request với header Origin thể hiện origin của trang. API cần trả response header phù hợp để browser cho phép JavaScript đọc response.

~~~http
GET /profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Accept: application/json
~~~

Response có thể chứa:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Content-Type: application/json
~~~

Browser kiểm tra header trên response. Nếu không phù hợp, JavaScript không được phép đọc response và thường nhận lỗi CORS dạng network error. Điều đó không nhất thiết có nghĩa request chưa tới server: với request đơn giản, server có thể đã xử lý request trước khi browser chặn việc đọc response.

## 2. Xác định đúng request và response trong DevTools

Khi kiểm tra lỗi CORS, hãy dùng browser thực tế và mở Developer Tools:

1. Mở trang web từ đúng origin mà người dùng sẽ sử dụng, bao gồm scheme, hostname và port.
2. Mở tab Network trước khi thao tác để không bỏ lỡ request.
3. Bật Preserve log nếu luồng có redirect hoặc điều hướng.
4. Thực hiện đúng hành động gây lỗi trong ứng dụng.
5. Lọc theo endpoint API và xem request headers, response headers, status và initiator.
6. Kiểm tra Console để đọc thông báo CORS mà browser đưa ra.
7. Nếu có OPTIONS, kiểm tra response của OPTIONS trước rồi mới kiểm tra request thực tế.
8. Kiểm tra cả response cuối sau reverse proxy/CDN, không chỉ response từ origin server.

Trong Network, chọn request rồi xem:

- **General:** Request URL, Request Method, Status Code và redirect nếu có.
- **Request Headers:** Origin, Access-Control-Request-Method, Access-Control-Request-Headers, Cookie hoặc Authorization khi được gửi.
- **Response Headers:** Access-Control-Allow-Origin, Access-Control-Allow-Credentials, Access-Control-Allow-Methods, Access-Control-Allow-Headers, Access-Control-Expose-Headers và Vary.
- **Timing/Initiator:** thành phần nào khởi tạo request và request có bị redirect hoặc hủy hay không.

Tên tab và cách hiển thị có thể khác theo browser. Điều quan trọng là kiểm tra request và response mà browser thực sự nhận được. Header có thể bị gateway, CDN, WAF hoặc reverse proxy thêm, xóa hay ghi đè trên đường đi.

## 3. Kiểm tra Access-Control-Allow-Origin

Access-Control-Allow-Origin (ACAO) cho biết origin nào được phép đọc response. Với một origin cụ thể, giá trị cần khớp chính xác scheme, host và port của Origin request:

~~~http
Access-Control-Allow-Origin: https://app.example.com
~~~

Nếu endpoint công khai và không dùng credentials, server có thể trả:

~~~http
Access-Control-Allow-Origin: *
~~~

Các điểm cần kiểm tra:

- Giá trị phải khớp origin thực tế; không tự thêm hoặc bỏ port.
- Không trả nhiều origin bằng cách phân tách bằng dấu phẩy. ACAO chỉ chứa một origin hoặc wildcard.
- Nếu server hỗ trợ nhiều origin, server phải kiểm tra Origin với allowlist rồi trả lại đúng origin đã được chấp nhận.
- Không phản chiếu bất kỳ Origin nào do client gửi mà không kiểm tra.
- Không dùng chuỗi con hoặc phép so khớp suffix thiếu ranh giới hostname.

Ví dụ allowlist động:

~~~javascript
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function applyCors(req, res) {
  const origin = req.headers.origin;

  if (allowedOrigins.has(origin)) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Vary", "Origin");
  }
}
~~~

Đây là ví dụ minh họa. Trong ứng dụng thật, phải xử lý trường hợp không có Origin, preflight, credentials và response lỗi theo policy thống nhất. Không dùng điều kiện như endsWith("example.com") nếu nó có thể chấp nhận hostname giả mạo như attacker-example.com hoặc example.com.attacker.test.

Nếu response thay đổi ACAO theo Origin request, cần gửi Vary: Origin để shared cache phân biệt response theo request header đó. Nếu không, cache có thể phục vụ response mang ACAO của origin trước cho origin khác. Cấu hình cache key và CDN cũng cần được kiểm tra; chỉ thêm Vary mà CDN bỏ qua header này thì chưa đủ.

## 4. Kiểm tra request đơn giản và preflight

Không phải mọi cross-origin request đều có preflight. Browser có thể gửi một số request đơn giản trực tiếp; các request khác cần gửi OPTIONS trước để hỏi server xem method và request headers có được phép hay không.

Preflight thường xuất hiện khi request dùng method ngoài tập đơn giản, có header không safelisted hoặc Content-Type không thuộc các media type được CORS safelist. Ví dụ, request JSON với Content-Type application/json hoặc request có header Authorization thường cần preflight.

Ví dụ request preflight:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

Response có thể là:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

Browser kiểm tra rằng origin được phép, method PATCH được phép và các request header cần thiết được cho phép. Nếu preflight không đạt, browser không gửi request thực tế.

Đừng chỉ kiểm tra OPTIONS. Sau khi preflight thành công, browser gửi request thực tế và vẫn kiểm tra CORS response header của response đó. Cần bảo đảm response thực tế cũng có ACAO phù hợp và, nếu có credentials, có Allow-Credentials phù hợp.

## 5. Kiểm tra các header của preflight

| Header | Mục đích | Điều cần xác minh |
| --- | --- | --- |
| Access-Control-Allow-Origin | Cho phép origin | Khớp origin cụ thể hoặc wildcard theo policy |
| Access-Control-Allow-Methods | Cho phép method | Có method được yêu cầu; không chỉ dựa vào danh sách trong cấu hình khác |
| Access-Control-Allow-Headers | Cho phép request headers | Bao gồm các header không safelisted mà browser yêu cầu |
| Access-Control-Max-Age | Cache kết quả preflight | TTL phù hợp; browser có thể áp dụng giới hạn riêng |
| Vary | Phân biệt response theo request header | Có Origin; cân nhắc các header khác nếu response thực sự phụ thuộc chúng |

Access-Control-Request-Headers trong OPTIONS cho biết những header mà browser muốn gửi trong request thực tế. So sánh danh sách này với Access-Control-Allow-Headers trong response.

Header name không phân biệt chữ hoa/chữ thường theo HTTP. Tuy vậy, nên cấu hình tên header theo cách viết chuẩn để dễ đọc và tránh logic so sánh chuỗi tùy tiện trong middleware.

Không cần cho phép mọi method và mọi header chỉ để làm preflight thành công. Chỉ mở các method và header mà API thực sự hỗ trợ. Nếu dùng Authorization, Content-Type hoặc header tùy chỉnh, phải khai báo đúng và kiểm tra request thực tế.

## 6. Kiểm tra request có credentials

Credentials có thể bao gồm cookie, HTTP authentication hoặc client certificate tùy cơ chế và cấu hình Fetch. Với Fetch API, request cần đặt credentials mode phù hợp, thường là include khi gửi cookie cross-origin:

~~~javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});

const profile = await response.json();
~~~

Server phải trả ACAO là origin cụ thể, không phải wildcard, và:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
~~~

Giá trị hợp lệ của Access-Control-Allow-Credentials là true theo đúng cách viết chữ thường. Không thêm giá trị tùy ý như yes hoặc 1.

Khi request có credentials mode include, ACAO wildcard không được browser chấp nhận. Không cấu hình:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Nếu cần hỗ trợ credentials cho nhiều origin, kiểm tra Origin bằng allowlist rồi trả đúng một origin cụ thể. Không phản chiếu Origin tùy ý và không kết hợp phản chiếu đó với Allow-Credentials: true.

Cookie cross-site còn chịu các thuộc tính cookie như SameSite, Secure và quy tắc third-party cookie của browser. Vì vậy, dù CORS header đúng, cookie vẫn có thể không được gửi nếu cookie policy hoặc browser privacy policy không cho phép. Ngược lại, CORS không thay thế CSRF protection: một số request có thể được gửi dù JavaScript ở origin khác không đọc được response.

Preflight OPTIONS thường không mang credentials của request thực tế. Server không nên yêu cầu session cookie của người dùng để trả lời OPTIONS; hãy xử lý preflight theo route, origin, method và header được yêu cầu. Request thực tế vẫn phải xác thực và authorization bình thường.

## 7. Kiểm tra Access-Control-Expose-Headers

JavaScript chỉ đọc được một tập response header safelisted mặc định. Nếu ứng dụng cần đọc header tùy chỉnh như X-Request-Id, Content-Disposition hoặc X-RateLimit-Remaining, server cần khai báo Access-Control-Expose-Headers:

~~~http
Access-Control-Expose-Headers: X-Request-Id, Content-Disposition, X-RateLimit-Remaining
~~~

Ví dụ client:

~~~javascript
const response = await fetch("https://api.example.com/report");
const requestId = response.headers.get("X-Request-Id");
const disposition = response.headers.get("Content-Disposition");
~~~

Nếu header xuất hiện trong Network nhưng response.headers.get() trả null, hãy kiểm tra Expose-Headers. Header vẫn có thể được browser nhận nhưng không được expose cho JavaScript.

Với request có credentials, không dựa vào wildcard trong Expose-Headers để expose mọi header; hãy liệt kê rõ các header cần thiết. Chỉ expose header không nhạy cảm và có mục đích sử dụng cụ thể. Không expose Set-Cookie; browser không cho JavaScript đọc header này qua Fetch.

## 8. Kiểm tra response lỗi và redirect

### 8.1. Response lỗi

CORS header cần được áp dụng nhất quán cho response thành công và response lỗi nếu frontend cần đọc body/status lỗi. Các nhánh dễ bị bỏ sót gồm:

- 400 do validation.
- 401 khi chưa xác thực.
- 403 khi không có quyền.
- 404 khi không tìm thấy tài nguyên.
- 429 khi rate limit.
- 500 hoặc 503 khi service gặp lỗi.

Nếu chỉ response 200 có ACAO, frontend có thể đọc thành công request bình thường nhưng không đọc được body lỗi. Browser có thể chỉ hiển thị lỗi CORS chung thay vì cho JavaScript xem status và error code thực tế.

Đặt CORS middleware ở vị trí áp dụng cho cả response lỗi do framework, gateway và exception handler tạo ra. Không trả stack trace hoặc chi tiết nội bộ chỉ để frontend dễ debug.

### 8.2. Redirect

Redirect có thể tạo thêm một hoặc nhiều request tới URL khác. Browser áp dụng quy tắc CORS trên chuỗi request/response liên quan; redirect tới origin khác hoặc endpoint không có CORS header có thể khiến thao tác thất bại.

Trong Network, bật Preserve log và kiểm tra từng bước:

- Status 301, 302, 303, 307 hoặc 308.
- Header Location.
- Origin của từng URL trong chuỗi.
- Response header CORS tại endpoint trung gian và endpoint cuối.
- Request có bị chuyển sang scheme hoặc host khác không.

Không tự động cho phép redirect tới URL tùy ý từ input. Với API, ưu tiên endpoint ổn định và hạn chế redirect ngoài dự kiến. Nếu cần redirect cross-origin, kiểm thử bằng browser và đúng phương thức/authentication thực tế.

## 9. CORS không phải authentication, authorization hay CSRF protection

CORS điều khiển việc browser cho JavaScript ở origin khác đọc response. Nó không xác minh danh tính người dùng, không quyết định người dùng có quyền truy cập bản ghi và không bảo đảm request không thể được gửi.

| Cơ chế | Câu hỏi được giải quyết |
| --- | --- |
| Authentication | Người gọi là ai? |
| Authorization | Người gọi có quyền thực hiện hành động trên tài nguyên này không? |
| CORS | JavaScript từ origin nào được browser cho phép đọc response? |
| CSRF protection | Request thay đổi trạng thái có được khởi tạo hợp lệ trong ngữ cảnh người dùng không? |
| TLS | Kênh truyền có được bảo vệ và peer được xác minh không? |

Không dùng CORS allowlist thay cho kiểm tra quyền ở API. Một request cùng origin cũng phải qua authentication và authorization. Một request cross-origin bị browser chặn đọc response vẫn có thể đã tới server trong trường hợp không cần preflight; do đó endpoint dùng cookie cần CSRF protection phù hợp.

## 10. Ví dụ cấu hình CORS theo hai loại API

### 10.1. API công khai, không credentials

Nếu dữ liệu thực sự công khai và API không cần cookie hoặc HTTP credentials, policy có thể cho phép mọi origin:

~~~http
Access-Control-Allow-Origin: *
~~~

Không thêm Allow-Credentials: true. Authentication và quyền truy cập dữ liệu vẫn phải được xử lý riêng nếu endpoint có phần dữ liệu cần bảo vệ.

### 10.2. API riêng tư cho một tập frontend

Với API trả dữ liệu theo phiên:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-Id
Access-Control-Expose-Headers: X-Request-Id
Vary: Origin
~~~

Đây là ví dụ policy. Chỉ cho phép các method/header thực sự cần; xác thực session/token ở request thực tế; kiểm tra CSRF nếu dùng cookie; và bảo đảm CDN không cache response cá nhân hóa theo cache key sai.

Nếu frontend ở nhiều origin, dùng allowlist chính xác. Với origin không được phép, không trả ACAO. Không trả wildcard kết hợp credentials.

## 11. Ma trận kiểm thử trên browser

Kiểm thử từ trang web chạy trong browser thật, không chỉ từ Postman hoặc curl. Các công cụ HTTP có thể hiển thị response header nhưng không thực thi Same-Origin Policy/CORS như browser.

| Trường hợp | Điều cần quan sát | Kết quả mong đợi |
| --- | --- | --- |
| Origin được allowlist | Request Origin và ACAO | JavaScript đọc được response |
| Origin không được phép | ACAO vắng mặt hoặc không khớp | Browser chặn JavaScript đọc response |
| Origin khác scheme | http so với https | Không được coi là cùng origin |
| Origin khác port | 443 so với 8443 | Chỉ được phép nếu origin cụ thể nằm trong allowlist |
| Request đơn giản | Không có OPTIONS | Actual response vẫn có ACAO hợp lệ |
| Request cần preflight | OPTIONS trước request thực tế | Preflight cho phép đúng method/header |
| Header tùy chỉnh | Access-Control-Request-Headers | Allow-Headers bao gồm header cần thiết |
| Credentials include | Cookie policy và ACAO/ACAC | Origin cụ thể, ACAC true và cookie được browser cho phép gửi |
| Wildcard với credentials | ACAO là * và credentials include | Browser từ chối CORS response |
| Exposed header | response.headers.get() | Header tùy chỉnh đọc được khi được expose |
| Error response | 401/403/429/500 | Frontend đọc được lỗi nếu response có CORS header đúng |
| Redirect | Location và response từng bước | Chuỗi redirect tuân thủ CORS policy |
| CDN/cache | Header Age/Via và ACAO theo Origin | Cache không trả nhầm ACAO của origin khác |
| Cookie cross-site | SameSite/Secure và browser policy | Cookie chỉ gửi khi mọi điều kiện cookie được đáp ứng |

Khi kiểm thử nhiều origin, dùng các trang test có origin thật khác nhau. Không chỉ sửa thủ công request header Origin trong một HTTP client vì việc đó không mô phỏng chính sách bảo mật của browser.

## 12. Quy trình chẩn đoán lỗi CORS

Khi Console báo lỗi CORS, hãy xác định browser đang từ chối ở giai đoạn nào:

1. **Không thấy request:** kiểm tra code frontend, mixed content, DNS, TLS, extension hoặc CSP connect-src.
2. **Có OPTIONS nhưng không có actual request:** preflight không đạt; kiểm tra status và Allow-Origin/Methods/Headers.
3. **Có actual request nhưng JavaScript không đọc được:** kiểm tra ACAO và ACAC trên response thực tế, không chỉ trên OPTIONS.
4. **Response 200 nhưng header tùy chỉnh là null:** kiểm tra Access-Control-Expose-Headers.
5. **Chỉ lỗi khi gửi cookie:** kiểm tra credentials mode, ACAO cụ thể, ACAC true, cookie SameSite/Secure và browser privacy policy.
6. **Chỉ lỗi ở 401/403/500:** CORS middleware có thể không chạy trên error path.
7. **Chỉ lỗi qua CDN/gateway:** so sánh response header ở origin và response cuối browser nhận; kiểm tra cache key, Vary và rule ghi đè.
8. **Chỉ lỗi khi redirect:** kiểm tra từng Location và origin trong chuỗi.

Không kết luận rằng “CORS server đã bật” chỉ vì một header xuất hiện ở response khác. Cần đối chiếu đúng URL, method, Origin, credentials và request header của lần gọi bị lỗi.

## 13. Checklist triển khai

- Đã xác định chính xác frontend origins gồm scheme, host và port chưa?
- Allowlist có so khớp origin chính xác, không phản chiếu origin tùy ý không?
- Response có một ACAO hợp lệ, không phải danh sách nhiều origin phân tách bằng dấu phẩy không?
- Nếu ACAO thay đổi theo Origin, có Vary: Origin và cache policy phù hợp không?
- Preflight có trả đúng status cùng Allow-Methods và Allow-Headers không?
- OPTIONS có được xử lý mà không đòi cookie/session của request thực tế không?
- Request thực tế có ACAO phù hợp trên cả response thành công và lỗi không?
- Nếu dùng credentials, ACAO có là origin cụ thể và ACAC có đúng true không?
- Cookie có SameSite/Secure phù hợp và frontend đặt credentials mode đúng không?
- Expose-Headers chỉ liệt kê header cần thiết và không cố expose Set-Cookie không?
- Redirect có được giới hạn và kiểm tra theo browser thực tế không?
- Authentication, authorization và CSRF protection có độc lập với CORS không?
- Có test trên browser thật với origin được phép, origin bị từ chối, preflight, credentials, error response và CDN không?

Kiểm tra response header ở browser thực tế giúp xác nhận toàn bộ đường đi từ frontend, browser, gateway/CDN tới API. Đọc đúng OPTIONS và actual response, xác minh origin/credentials/exposed headers, rồi đối chiếu Network với Console giúp phân biệt lỗi CORS thực sự với lỗi authentication, cookie, redirect hoặc cấu hình hạ tầng.
