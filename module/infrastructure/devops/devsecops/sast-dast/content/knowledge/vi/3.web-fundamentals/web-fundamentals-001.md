# HTTP request/response, phương thức, mã trạng thái và tiêu đề liên quan đến bảo mật

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Đọc một trao đổi HTTP gồm request, response, phương thức, đường dẫn, query, header, body và mã trạng thái.
- Giải thích sự khác biệt giữa **phương thức an toàn (safe)**, **tính lặp lại không làm đổi hiệu ứng (idempotent)** và yêu cầu cần xác thực/phân quyền.
- Diễn giải các mã trạng thái thường gặp dưới góc nhìn kiểm thử bảo mật, không suy đoán mức độ an toàn chỉ từ con số trả về.
- Nhận biết vai trò và giới hạn của các header/cookie liên quan đến TLS, bảo vệ nội dung, cache, phiên đăng nhập, CORS và chính sách trình duyệt.
- Đọc request/response trong OWASP ZAP, liên hệ với vị trí cấu hình trong mã nguồn khi dùng Semgrep/CodeQL, đồng thời xác minh cảnh báo sai trước khi đưa kiểm tra vào CI/CD.

## 1. HTTP liên quan thế nào đến SAST và DAST?

HTTP (Hypertext Transfer Protocol) là giao thức trao đổi yêu cầu và phản hồi giữa client và server, thường được sử dụng cho web và API. Client có thể là trình duyệt, ứng dụng di động, dịch vụ khác hoặc công cụ kiểm thử. Một trao đổi gồm **request** do client gửi và **response** do server trả về; trên thực tế có thể đi qua reverse proxy, API gateway, CDN, bộ cân bằng tải hoặc WAF.

Trong module **DEVSECOPS_SAST_DAST**, HTTP là điểm nối giữa hai hướng tiếp cận:

- **SAST** như Semgrep và CodeQL kiểm tra đường xử lý ở mã nguồn: route, middleware xác thực, gán cookie, cấu hình response header, quyết định redirect, thao tác dữ liệu và xử lý đầu vào. SAST có thể nhận diện mẫu rủi ro trong mã nhưng chưa chắc biết cấu hình cuối cùng sau khi hệ thống được triển khai.
- **DAST** như OWASP ZAP gửi hoặc quan sát request HTTP(S) và ghi lại response thực tế, từ đó phát hiện dấu hiệu của lỗi trong ứng dụng đang chạy, ví dụ thiếu header bảo vệ hoặc endpoint trả về dữ liệu không đúng quyền. Kết quả bị giới hạn bởi môi trường, đường dẫn, phương thức và vai trò mà công cụ thực sự truy cập.

**Điểm cốt lõi:** Một phản hồi HTTP là **bằng chứng quan sát tại một thời điểm và bối cảnh cụ thể**. Nó không đại diện cho mọi route, người dùng, trình duyệt hay môi trường. Khi đối chiếu SAST/DAST, phải ghi rõ endpoint, phương thức, URL, phiên bản triển khai, trạng thái xác thực và cấu hình trung gian.

## 2. Cấu trúc request và response

### 2.1. Ví dụ request HTTP

Client đã đăng nhập gửi yêu cầu tạo đơn thử nghiệm đến môi trường staging:

~~~http
POST /api/orders?source=web HTTP/1.1
Host: shop-staging.example.test
Accept: application/json
Content-Type: application/json
Authorization: Bearer <REDACTED_TEST_TOKEN>
Origin: https://shop-staging.example.test
Content-Length: 36

{"productId":"SKU-123","quantity":1}
~~~

Phân tích thông điệp:

| Thành phần | Ví dụ | Ý nghĩa và điểm cần kiểm tra |
|---|---|---|
| Phương thức | POST | Hành động client yêu cầu server xử lý; không tự quyết định mức độ an toàn hay quyền truy cập |
| Đường dẫn | /api/orders | Resource/route đích; phải nằm trong phạm vi DAST được cho phép |
| Query string | source=web | Tham số nằm trong URL, có thể xuất hiện ở log, lịch sử hoặc các hệ thống trung gian |
| Phiên bản | HTTP/1.1 | Cách trình bày request trong ví dụ; HTTP/2 và HTTP/3 có định dạng truyền tải khác |
| Host | shop-staging.example.test | Chỉ định authority/virtual host trong HTTP/1.1; rất quan trọng khi kiểm tra phạm vi đích |
| Accept | application/json | Định dạng phản hồi client có thể chấp nhận |
| Content-Type | application/json | Định dạng body client gửi; server vẫn cần xác minh dữ liệu thay vì tin vào nhãn này |
| Authorization | Bearer ... | Dữ liệu chứng thực; chỉ dùng token thử nghiệm và phải che trong log, ảnh chụp và báo cáo |
| Origin | https://shop-staging.example.test | Nguồn tạo request, quan trọng đối với CORS/CSRF; không thể xem là chứng cứ xác thực |
| Body | JSON sản phẩm và số lượng | Dữ liệu cần validation, phân quyền, kiểm soát nghiệp vụ |

**Dòng trống** đánh dấu ranh giới giữa header và body. Body không bắt buộc có mặt trong mọi request. Header có tên **không phân biệt chữ hoa/chữ thường**; một số header cho phép nhiều giá trị nhưng không thể mặc định ghép mọi header bằng dấu phẩy (đặc biệt là Set-Cookie).

Trong trình duyệt, URL thường có dạng:

~~~text
https://shop-staging.example.test:443/api/orders?source=web#summary
scheme:   https
host:     shop-staging.example.test
port:     443
path:     /api/orders
query:    source=web
fragment: summary
~~~

Phần **fragment** sau dấu # được trình duyệt xử lý ở phía client và không nằm trong request-target HTTP thông thường gửi tới server. Scheme **https** cho biết HTTP truyền qua TLS; TLS bảo vệ đường truyền nhưng không thay thế xác thực, phân quyền, validation hay kiểm soát logic nghiệp vụ. Port 443 là cổng HTTPS mặc định, thường được lược khỏi URL.

**Lưu ý HTTP/2 và HTTP/3:** Hai phiên bản này không truyền một dòng request văn bản giống HTTP/1.1. Thông tin tương đương được biểu diễn bằng trường giả (pseudo-header) như **:method**, **:scheme**, **:authority**, **:path** và header thông thường. Proxy như ZAP có thể hiển thị bản HTTP dễ đọc đã được giải mã hoặc biểu diễn lại. Không nhầm cách hiển thị của công cụ với dữ liệu byte thật trên đường truyền.

### 2.2. Ví dụ response HTTP

Server xử lý thành công và trả về một resource mới:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json; charset=utf-8
Location: /api/orders/ORD-1001
Cache-Control: no-store
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Content-Length: 36

{"id":"ORD-1001","status":"pending"}
~~~

- **201 Created** cho biết request được xử lý thành công và tạo resource theo ngữ nghĩa HTTP; không chứng minh rằng kiểm tra quyền hoặc nghiệp vụ đều đúng.
- **Location** có thể chỉ tới resource được tạo. Đích redirect hoặc location do đầu vào người dùng ảnh hưởng vẫn phải được kiểm soát.
- **Cache-Control: no-store** hướng dẫn cache không lưu request/response tương ứng; phù hợp với dữ liệu nhạy cảm nhưng không tự giải quyết mọi đường rò rỉ.
- **X-Content-Type-Options: nosniff** yêu cầu trình duyệt tuân thủ loại nội dung ở các ngữ cảnh được hỗ trợ, giảm một số rủi ro MIME sniffing.
- **Body** chứa dữ liệu server trả về. Cần đối chiếu dữ liệu với vai trò hiện tại để phát hiện truy cập trái phép.

Ví dụ là bản rút gọn; server thực tế có thể gửi thêm Date hoặc các header khác. Content-Length trong hai ví dụ là **36 byte**, được tính theo body ASCII tương ứng; trong ứng dụng thực tế nên để HTTP library tự xác định framing và độ dài chính xác thay vì tự gán thủ công.

### 2.3. HTTP về cơ bản không giữ trạng thái phiên

Mỗi request chứa thông tin cần để xử lý, còn trạng thái đăng nhập thường được duy trì ở tầng ứng dụng bằng session cookie, bearer token hoặc cơ chế tương đương. Hai request đến cùng URL nhưng dùng hai cookie/tài khoản khác nhau có thể nhận response khác hẳn. Vì vậy, DAST phải ghi rõ **user role**, tình trạng session, thời điểm token hết hạn và đường đi xác thực; nếu mất phiên giữa chừng, scanner có thể chỉ thấy trang đăng nhập.

## 3. Các phương thức HTTP và ý nghĩa khi kiểm thử bảo mật

Hai khái niệm cần phân biệt:

- **Safe:** theo ngữ nghĩa giao thức, client không yêu cầu thay đổi trạng thái ứng dụng. GET, HEAD, OPTIONS và TRACE được định nghĩa là safe; server vẫn có thể ghi log, thống kê hoặc phát sinh tác động phụ ngoài ý định.
- **Idempotent:** gửi cùng một request nhiều lần về mặt **hiệu ứng dự kiến trên trạng thái server** tương đương gửi một lần. GET, HEAD, OPTIONS, TRACE, PUT và DELETE có ngữ nghĩa idempotent; phản hồi của từng lần không nhất thiết giống nhau.

| Phương thức | Mục đích điển hình | Safe? | Idempotent? | Cần lưu ý khi quét |
|---|---|---|---|---|
| GET | Đọc tài nguyên | Có | Có | Không thiết kế thay đổi trạng thái qua GET; token/query nhạy cảm có thể bị ghi log |
| HEAD | Như GET nhưng không trả body response | Có | Có | Header có thể khác do server/proxy; không suy từ HEAD rằng GET đã được kiểm thử đủ |
| POST | Gửi dữ liệu/xử lý hành động, thường tạo mới | Không | Không bảo đảm | Có thể tạo giao dịch, gửi thông báo, phát sinh phí; chỉ dùng dữ liệu thử và phạm vi được duyệt |
| PUT | Tạo/thay thế trạng thái resource tại URI xác định | Không | Có | Vẫn có thể thay đổi dữ liệu ở lần đầu; kiểm tra phân quyền theo resource |
| PATCH | Cập nhật một phần resource | Không | Không bảo đảm | Có thể được thiết kế idempotent với điều kiện phù hợp; không mặc định an toàn để lặp lại |
| DELETE | Xóa resource | Không | Có | Idempotent không có nghĩa không phá hủy; 204 rồi 404 ở lần sau vẫn có thể hợp lệ |
| OPTIONS | Hỏi về tùy chọn giao tiếp của đích | Có | Có | Hay dùng trong CORS preflight; không đồng nghĩa endpoint thực sự cho phép mọi phương thức |
| TRACE | Phản chiếu request theo mục đích chẩn đoán | Có theo đặc tả | Có | Thường được vô hiệu hóa trên server công khai do rủi ro làm lộ thông tin |
| CONNECT | Yêu cầu proxy thiết lập tunnel | Không | Không bảo đảm | Liên quan proxy; không phải route nghiệp vụ thông thường |

**Ngữ nghĩa giao thức không thay thế phân quyền.** Một GET có thể làm lộ dữ liệu nhạy cảm nếu backend thiếu kiểm tra chủ sở hữu; một DELETE có thể là thao tác hợp lệ khi người gọi được cấp quyền, nhưng vẫn cần ranh giới kiểm thử. Một API dùng POST với idempotency key có thể tránh tạo nhiều giao dịch khi client retry; điều đó không thay đổi định nghĩa mặc định của POST.

**Ví dụ kiểm tra quyền theo đối tượng:** GET /api/orders/ORD-1001 trả 200 cho chủ đơn là bình thường. Nếu tài khoản thử nghiệm khác cũng nhận toàn bộ đơn khi không có quyền, đó có thể là lỗi phân quyền theo đối tượng (BOLA/IDOR). Để kết luận cần xác minh quan hệ sở hữu và response thực tế, không chỉ nhìn thấy mã 200.

**Lưu ý khi chạy DAST:** Spider có thể theo liên kết GET, còn active scan có thể thử biến thể tham số, payload và phương thức khác. Phải biết route nào tạo dữ liệu hoặc kích hoạt webhook và có chính sách kiểm soát trước khi thực thi. Không coi quét thụ động là hoàn toàn không phát sinh request nếu giai đoạn khám phá vẫn chủ động crawl ứng dụng.

## 4. Mã trạng thái HTTP: đọc đúng ngữ cảnh

Mã trạng thái là một tín hiệu về kết quả xử lý request, không phải kết luận tự động về bảo mật. Các nhóm chính:

| Nhóm | Ý nghĩa chung | Ghi chú |
|---|---|---|
| 1xx | Phản hồi thông tin tạm thời | Ví dụ 100 Continue, 101 Switching Protocols |
| 2xx | Thành công theo giao thức | Bao gồm 200 OK, 201 Created, 202 Accepted, 204 No Content |
| 3xx | Điều hướng/cách dùng bản đã lưu | Bao gồm 301, 302, 303, 304, 307, 308 |
| 4xx | Request không được xử lý do điều kiện phía client hoặc chính sách server | Bao gồm 400, 401, 403, 404, 405, 409, 415, 422, 429 |
| 5xx | Lỗi phía server hoặc thành phần trung gian | Bao gồm 500, 502, 503, 504 |

### 4.1. Các mã thường gặp khi kiểm thử

| Mã | Ý nghĩa thường thấy | Câu hỏi bảo mật cần đặt |
|---|---|---|
| 200 OK | Request thành công | Response có đúng dữ liệu và quyền? Có phải trang đăng nhập HTML thay vì JSON mong đợi? |
| 201 Created | Đã tạo resource | Ai có quyền tạo? Có giới hạn chống tạo lặp/giao dịch thật không? |
| 202 Accepted | Đã nhận xử lý bất đồng bộ | Công việc nền đã chạy hay chưa? Có log/trạng thái riêng để đối chiếu không? |
| 204 No Content | Thành công, không trả body | Có thay đổi trạng thái ngoài dự kiến không? |
| 301/308 | Chuyển hướng lâu dài | Đích ở đúng host, scheme HTTPS và phạm vi quét? |
| 302/303/307 | Chuyển hướng tùy loại | Có bị đưa về login? 307/308 giữ nguyên phương thức và body khi chuyển hướng |
| 304 Not Modified | Dùng bản lưu sau request có điều kiện | Không có body response; cần xét cache và nguồn dữ liệu đầy đủ |
| 400 Bad Request | Request không hợp lệ | Validation có thống nhất và không lộ chi tiết nội bộ không? |
| 401 Unauthorized | Thiếu hoặc không hợp lệ thông tin xác thực | Token hết hạn, sai audience/scope hay chưa đăng nhập? Có WWW-Authenticate thích hợp? |
| 403 Forbidden | Server từ chối xử lý vì quyền/chính sách | Khác với 401; không mặc định kết luận cơ chế phân quyền đã đúng với mọi resource |
| 404 Not Found | Không tìm thấy hoặc server không muốn tiết lộ sự tồn tại | Cần đối chiếu endpoint đúng môi trường, role và phiên bản |
| 405 Method Not Allowed | Resource không hỗ trợ phương thức | Xem Allow; kiểm tra xem proxy và backend có hành vi nhất quán không |
| 409 Conflict | Xung đột trạng thái | Xem tính nhất quán và xử lý race condition nghiệp vụ |
| 412 Precondition Failed | Điều kiện yêu cầu If-Match/If-Unmodified-Since không thỏa | Có dùng điều kiện ghi để tránh ghi đè đồng thời không? |
| 415 Unsupported Media Type | Server không hỗ trợ media type của request | Kiểm tra Content-Type và cách parse body |
| 422 Unprocessable Content | Nội dung đúng cú pháp nhưng không xử lý được về ngữ nghĩa | Không suy ra mọi validation hoặc authorization đều đúng |
| 429 Too Many Requests | Bị giới hạn tần suất | Cần xem chính sách áp dụng theo người dùng/IP/token, Retry-After nếu có |
| 500 Internal Server Error | Lỗi xử lý nội bộ | Có stack trace, SQL, secret hoặc dữ liệu cá nhân bị phản hồi ra ngoài không? |
| 502/503/504 | Gateway lỗi, dịch vụ chưa sẵn sàng hoặc timeout | Phân biệt lỗi ứng dụng, proxy/WAF, tải do scanner; xem log và dấu vết thời gian |

**401 và 403:** Theo nghĩa thông thường, 401 là chưa có chứng thực hợp lệ, còn 403 là không được phép dù server hiểu request. Một hệ thống có thể chủ động dùng 404 thay vì 403 để che sự tồn tại của resource. Muốn kiểm thử phân quyền phải so sánh các vai trò và dữ liệu được trả về, không ép mọi hệ thống sử dụng một mã duy nhất.

**Redirect dễ gây sai lệch:** Một endpoint API yêu cầu đăng nhập có thể trả 302 Location: /login, sau đó trình duyệt hoặc proxy tự theo redirect và hiện 200 của trang login. Nếu scanner chỉ ghi mã 200 cuối cùng, người phân tích dễ nhầm đã truy cập API thành công. Cần xem **toàn bộ chuỗi request/response**, header Location, Content-Type và nội dung thực.

**Mã thành công không đồng nghĩa bảo mật:** 200 kèm dữ liệu của người khác có thể là lỗi; 403 ở một route không chứng minh mọi route có kiểm soát quyền; 500 khi gửi dữ liệu kiểm thử cần được xác minh vì có thể là lỗi ứng dụng hoặc lỗi môi trường.

## 5. Header quan trọng trong bảo mật web

Header là các trường siêu dữ liệu trong request/response. Cách ứng dụng, trình duyệt, proxy và cache xử lý mỗi header phụ thuộc ngữ cảnh. Không tồn tại một “bộ header chuẩn” áp dụng nguyên xi cho mọi API và trang web.

### 5.1. Phiên đăng nhập: Cookie, Set-Cookie và Authorization

Server có thể phát cookie phiên:

~~~http
Set-Cookie: __Host-session=<REDACTED>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

| Thuộc tính/chính sách | Tác dụng | Giới hạn cần nhớ |
|---|---|---|
| Secure | Trình duyệt chỉ gửi cookie qua kết nối được xem là an toàn (thông thường HTTPS) | Không bảo đảm server không có lỗi XSS/CSRF hoặc token không rò qua kênh khác |
| HttpOnly | JavaScript phía trang không đọc được cookie qua document.cookie | Trình duyệt vẫn có thể tự gửi cookie trong request; không ngăn script độc hại thực hiện hành động được phép nếu có XSS |
| SameSite=Strict/Lax/None | Điều khiển gửi cookie trong ngữ cảnh cùng site/chéo site | None bắt buộc kết hợp Secure trong trình duyệt hiện đại; SameSite không thay thế CSRF token và kiểm tra Origin khi cần |
| Path | Giới hạn path mà trình duyệt gửi cookie | Không phải ranh giới bảo mật chặt giữa các ứng dụng cùng origin |
| Domain | Quy định phạm vi host, có thể bao gồm subdomain | Đặt quá rộng có thể tăng bề mặt rủi ro |
| __Host- prefix | Trình duyệt hỗ trợ yêu cầu Secure, Path=/ và không có Domain | Giúp hạn chế một số kiểu ghi đè cookie; chỉ có tác dụng khi tên và thuộc tính thực sự đáp ứng quy tắc |
| Authorization: Bearer | Mang token trong request | Không để token thật trong log, báo cáo, URL, commit hoặc ví dụ tài liệu |

Nếu luồng dùng **cookie để xác thực**, hãy kiểm tra khả năng CSRF ở hành động thay đổi trạng thái. Nếu dùng **Authorization: Bearer**, cần xác minh chính sách token, thời hạn, đối tượng sử dụng và quyền; token bearer bị lộ có thể bị dùng bởi bên nắm giữ token. Cookie/session và token không tự tạo quyền truy cập: server phải kiểm tra quyền cho từng tài nguyên.

### 5.2. Bảo vệ truyền tải, nội dung và trình duyệt

| Header | Ví dụ minh họa | Mục đích / cách diễn giải |
|---|---|---|
| Strict-Transport-Security | max-age=31536000; includeSubDomains | Hướng dẫn trình duyệt đã nhận header qua HTTPS chỉ kết nối HTTPS trong thời hạn; cần cân nhắc mọi subdomain trước khi bật includeSubDomains |
| Content-Security-Policy | default-src 'self'; object-src 'none'; base-uri 'self' | Hạn chế nguồn tài nguyên mà trình duyệt được tải/thực thi; chính sách phải phù hợp ứng dụng, không mặc nhiên chặn mọi XSS |
| Content-Security-Policy (frame-ancestors) | frame-ancestors 'none' | Kiểm soát origin nào được nhúng trang vào frame; hỗ trợ giảm rủi ro clickjacking |
| X-Frame-Options | DENY hoặc SAMEORIGIN | Cơ chế bảo vệ frame truyền thống; dùng khi cần hỗ trợ client cũ, chú ý chính sách frame-ancestors hiện đại |
| X-Content-Type-Options | nosniff | Hạn chế MIME sniffing ở các ngữ cảnh được trình duyệt hỗ trợ; Content-Type vẫn cần đúng |
| Referrer-Policy | strict-origin-when-cross-origin | Giảm thông tin URL được gửi đi trong Referer; không đặt token vào URL để tránh rò rỉ từ đầu |
| Permissions-Policy | geolocation=(), camera=() | Giới hạn một số tính năng trình duyệt và quyền của tài liệu/iframe tùy chính sách |
| Cache-Control | no-store | Yêu cầu cache không lưu response; nên áp dụng cho nội dung nhạy cảm phù hợp |

**HSTS có điều kiện:** Header HSTS chỉ được trình duyệt xử lý khi nhận trên kết nối HTTPS hợp lệ. Cấu hình includeSubDomains hoặc preload thiếu chuẩn bị có thể làm ngắt truy cập các subdomain chưa hỗ trợ HTTPS. HSTS không mã hóa nội dung độc lập với TLS và không thay thế cấu hình TLS an toàn.

**CSP cần kiểm tra theo loại nội dung:** CSP đặc biệt hữu ích cho trang HTML có script, style, frame hoặc tài nguyên nhúng. Chính sách quá rộng như cho phép script từ mọi nguồn dễ làm giảm tác dụng; chính sách quá chặt có thể khiến ứng dụng lỗi. Phân biệt Content-Security-Policy (thực thi) với Content-Security-Policy-Report-Only (ghi nhận vi phạm mà không áp chính sách).

**Cache-Control:** no-store yêu cầu không lưu response trong cache HTTP; private chỉ giới hạn cache dùng chung nhưng vẫn có thể cho cache riêng lưu; no-cache cho phép lưu nhưng yêu cầu xác minh lại trước khi tái sử dụng. Với dữ liệu tài khoản, giao dịch hoặc token, hãy chọn chính sách theo mức nhạy cảm và kiểm tra cả CDN/reverse proxy. Không kết luận dữ liệu hoàn toàn không được lưu chỉ vì có no-store.

**Thiếu header có phải luôn là lỗ hổng?** Không. Ví dụ, thiếu CSP trên JSON API không tự chứng minh XSS; một header có thể được đặt tại gateway thay vì trong source code; response 404/CDN error có thể dùng chính sách khác với trang chính. Cần nêu **host, path, phương thức, loại response, môi trường và tác động thực tế** khi đánh giá mức độ rủi ro.

### 5.3. CORS, Origin, preflight và CSRF

CORS (Cross-Origin Resource Sharing) là cơ chế trình duyệt dùng để quyết định liệu script từ một origin có thể đọc response từ origin khác hay không. CORS **không phải cơ chế xác thực/phân quyền** và không ngăn mọi request cross-origin được gửi tới server.

Một preflight có thể trông như sau:

~~~http
OPTIONS /api/profile HTTP/1.1
Host: api-staging.example.test
Origin: https://app-staging.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type
~~~

Server có thể trả:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app-staging.example.test
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Khi cho phép request **có credentials** (cookie/HTTP authentication theo ngữ cảnh CORS), Access-Control-Allow-Origin không được là dấu *; browser yêu cầu origin được phép một cách cụ thể và Access-Control-Allow-Credentials: true khi cần. Nếu server phản chiếu tùy ý mọi Origin của caller và cho phép credentials, có thể tạo rủi ro đọc dữ liệu chéo origin, tùy cơ chế xác thực và bối cảnh. **Vary: Origin** giúp cache biết response phụ thuộc Origin; nó không thay thế kiểm tra allowlist.

**CSRF** là hành vi lợi dụng việc trình duyệt tự gửi chứng thực, ví dụ session cookie, để kích hoạt hành động trái ý muốn. CORS giới hạn khả năng đọc response của script, không mặc nhiên chặn việc gửi các form/request đơn giản. Phòng vệ thường gồm token CSRF phù hợp, SameSite, kiểm tra Origin/Referer ở endpoint nhạy cảm và tránh thay đổi trạng thái bằng phương thức safe.

### 5.4. Header liên quan cache, redirect, proxy và xác thực

| Header | Khi nào cần đọc | Nguy cơ hiểu sai |
|---|---|---|
| Location | Response 3xx hoặc 201 | Redirect có thể dẫn sang host ngoài phạm vi hoặc trang login; URL Location có thể do dữ liệu người dùng ảnh hưởng |
| WWW-Authenticate | Phản hồi 401 | Cho biết cơ chế challenge, không tự bảo đảm chính sách quyền |
| Allow | Response 405 hoặc OPTIONS | Phương thức khai báo chưa chắc phản ánh toàn bộ cách proxy/backend xử lý |
| Content-Type | Phân tích body, HTML/JSON/file | Sai media type có thể gây lỗi xử lý hoặc tạo điều kiện MIME sniffing |
| Content-Disposition | Tải file | Kiểm tra tên file, kiểu attachment/inline, nội dung phản hồi |
| Vary | Response bị ảnh hưởng bởi Origin, Accept-Encoding... | Thiếu phân tách cache thích hợp có thể tạo response sai đối tượng |
| Retry-After | 429, 503 hoặc một số redirect | Cung cấp gợi ý thời điểm retry; không thay thế chính sách giới hạn tốc độ |
| Forwarded / X-Forwarded-* | Hệ thống qua reverse proxy | Không tin dữ liệu do client tự gửi nếu proxy chưa lọc; sai trust boundary ảnh hưởng URL, host, IP, HTTPS |
| Host hoặc :authority | Virtual host, định tuyến | Host không tin cậy có thể ảnh hưởng tạo link, redirect hoặc cache nếu ứng dụng dùng không kiểm tra |
| Server / X-Powered-By | Tiết lộ công nghệ | Có thể làm lộ thông tin phiên bản; tự nó không chứng minh tồn tại lỗ hổng khai thác |

Trên hệ thống có nhiều proxy, response mà trình duyệt thấy có thể khác response từ backend: CDN thêm hoặc loại header, gateway chuyển HTTP thành HTTPS, WAF trả trang chặn. Vì vậy cần ghi nhận cả **điểm quan sát** (ZAP/trình duyệt/client) và **đường đi request** khi phân tích.

## 6. Theo dõi một luồng xác thực: từ request đến cảnh báo

Giả sử API /api/account sử dụng cookie phiên. Ta có ba tình huống:

~~~text
GET /api/account -- không có cookie
  -> 302 Location: /login (hoặc 401 cho API thuần)

GET /api/account -- cookie hợp lệ của user A
  -> 200 + dữ liệu tài khoản user A

GET /api/account -- cookie hợp lệ của user B
  -> 200 + dữ liệu tài khoản user B
~~~

DAST cần đối chiếu **body, quyền và session** chứ không chỉ đếm status. Nếu response thứ ba chứa dữ liệu user A khi user B không được phép xem, đây là dấu hiệu đáng kiểm tra của lỗi phân quyền. Ngược lại, cùng một phản hồi 302 khi ZAP mất cookie chỉ chứng minh scanner đã bị chuyển sang trang đăng nhập; không đủ cơ sở tuyên bố endpoint an toàn.

Các câu hỏi phải trả lời trước khi xác nhận một finding:

1. Request thực sự được gửi tới host/path nào, dùng phương thức, query, header và body gì?
2. Client có gửi cookie/token không, token còn hiệu lực không, đang là user/role nào?
3. Response là phản hồi của backend, WAF, reverse proxy hay trang đăng nhập?
4. Redirect có được theo tự động không; status ban đầu và status cuối cùng khác nhau thế nào?
5. Body có chứa dữ liệu nhạy cảm, thông tin debug hoặc nội dung HTML bất thường không?
6. Có thể tái hiện trên **môi trường được phép** và cùng phiên bản triển khai không?

Khi ghi bằng chứng, che Authorization, Cookie, Set-Cookie, thông tin cá nhân, token CSRF và dữ liệu thực. Lưu lại request/response rút gọn đủ tái hiện, thời gian, endpoint, phiên bản, vai trò và điều kiện kiểm thử.

## 7. Thực hành quan sát HTTP bằng công cụ

### 7.1. Kiểm tra thủ công bằng curl

Các lệnh sau chỉ minh họa trên hostname staging giả định; chỉ chạy với tài sản được phép kiểm tra:

~~~bash
# Xem status, header va body cua mot GET
curl --include --silent --show-error https://shop-staging.example.test/api/health

# Xem response cho HEAD; khong thay the kiem tra GET
curl --head --silent --show-error https://shop-staging.example.test/

# Mo phong preflight CORS
curl --include --silent --show-error \
  --request OPTIONS https://api-staging.example.test/api/profile \
  --header 'Origin: https://app-staging.example.test' \
  --header 'Access-Control-Request-Method: PATCH' \
  --header 'Access-Control-Request-Headers: authorization,content-type'
~~~

Không mặc định truyền thông tin xác thực vào lịch sử shell; nên dùng test credential được cấp an toàn. Tránh tùy chọn tự theo redirect nếu đang tìm hiểu status 301/302/307 hoặc đang xác nhận phạm vi, bởi redirect có thể chuyển request sang host ngoài danh sách cho phép.

### 7.2. Đọc request/response với OWASP ZAP

Quy trình điều tra một endpoint **được phép**:

1. Chọn môi trường staging, hostname, context và phương thức thuộc phạm vi; chuẩn bị session test. Kiểm tra cấu hình proxy và xử lý HTTPS của môi trường kiểm thử.
2. Gửi một request có kiểm soát từ trình duyệt hoặc công cụ API qua ZAP; quan sát trong History/Request/Response.
3. Kiểm tra request method, scheme, Host, path, query, Origin, Content-Type, Authorization/Cookie đã che và body.
4. Kiểm tra **status đầu tiên**, chuỗi redirect, Content-Type, Set-Cookie, Cache-Control, CSP, HSTS, CORS và nội dung body.
5. Đối chiếu kết quả với các route/middleware thực tế, quyền tài khoản và cấu hình proxy/CDN trước khi phân loại cảnh báo.
6. Chỉ khi điều kiện được phê duyệt mới chạy các bước quét chủ động; thiết lập allowlist, tốc độ và vùng cấm. Ghi lại những endpoint không được tiếp cận để không báo bao phủ giả.

**Ví dụ cảnh báo cần xác minh:** ZAP báo “thiếu HSTS” trên http://shop-staging.example.test. Hãy xem ứng dụng có chuyển hướng sang HTTPS không, response HTTPS cuối có HSTS không, header có được thêm bởi gateway không và môi trường staging có chính sách khác production không. Nếu scanner chỉ ghi lại response HTTP trước redirect, cách diễn giải finding có thể cần điều chỉnh theo tài sản và mức rủi ro thực tế; không nên tự động bỏ cảnh báo.

**Ví dụ cảnh báo có thể sai ngữ cảnh:** Một API trả 200 với Content-Type: text/html vì ZAP đã bị chuyển đến trang đăng nhập, thay vì application/json như thiết kế. Trước khi kết luận API làm rò dữ liệu hoặc trả sai loại nội dung, cần phục hồi session và kiểm tra request thật tới endpoint API. Tương tự, thiếu CSP trên response JSON thường không có cùng tác động với trang HTML chạy script.

## 8. Kết nối kết quả HTTP với SAST và CI/CD

### 8.1. SAST nên tìm gì trong mã?

Trong nhiều ứng dụng, cấu hình liên quan HTTP nằm ở nhiều lớp:

- **Controller/route:** HTTP method, đường dẫn, mã trạng thái, validate body và các kiểm tra phân quyền theo đối tượng.
- **Middleware:** cookie phiên, xác thực, CSRF, CORS, CSP, cache, redirect và chuẩn hóa dữ liệu.
- **API gateway/reverse proxy:** TLS termination, HSTS, header bảo mật, giới hạn tốc độ, route allowlist, Forwarded/X-Forwarded-*.
- **Mã phía frontend:** gửi request, xử lý redirect, nội dung được đưa vào DOM, cơ chế gửi token và xử lý lỗi.

SAST có thể tìm thấy một đường xử lý thiếu kiểm tra quyền hoặc cấu hình nguy hiểm mà DAST chưa khám phá. DAST lại nhìn thấy header sau khi qua gateway, kể cả khi mã backend không tự thêm header đó. **Không lấy một cảnh báo SAST ở source rồi khẳng định response production chắc chắn thiếu header**, cũng không lấy một response hợp lệ để chứng minh toàn bộ source đã an toàn.

Ví dụ pseudocode phân lớp kiểm tra (không phải thư viện hoàn chỉnh):

~~~text
POST /api/orders
  -> authentication: xac minh phien dang nhap
  -> authorization: xac minh quyen tao don
  -> CSRF: kiem tra neu dung session cookie voi browser
  -> validation: kiem tra productId, quantity va gioi han nghiep vu
  -> service: tao don trong moi truong duoc phep
  -> response: 201 + Location + Cache-Control phu hop
~~~

Semgrep có thể được cấu hình bằng rule để rà soát mẫu rủi ro trong code tương ứng; CodeQL có thể truy vấn luồng dữ liệu hoặc logic bảo mật trong ngôn ngữ/framework được hỗ trợ. Chất lượng finding phụ thuộc rule/query, đường phân tích và phạm vi source. Việc kiểm tra quyền nghiệp vụ phức tạp vẫn cần review và test hành vi.

### 8.2. Kiểm tra HTTP theo từng tầng pipeline

| Giai đoạn | Kiểm tra phù hợp | Bằng chứng mong đợi |
|---|---|---|
| Pull request | SAST mã route/middleware, rule về xử lý input, tạo URL/redirect, cấu hình cookie/CORS | Commit, file, rule/query, vị trí mã và kết quả |
| Build/deploy staging | Xác nhận cấu hình gateway, image/build đúng commit, TLS, host, biến môi trường | Artifact digest, revision triển khai, cấu hình đã áp dụng |
| Test API tự động | Gửi request cho các vai trò đã duyệt và so sánh status/body/header | Test case, expected/actual, account role, endpoint |
| DAST trên staging | Quét theo allowlist; kiểm tra response, redirect, cookie và headers | URL, method, response, finding và phiên bản môi trường |
| Triage trước release | Xác minh finding, đánh giá mức độ ảnh hưởng, loại bỏ cảnh báo sai có chứng cứ | Người xử lý, tái hiện, quyết định và lý do |

Đối với kiểm tra tự động, có thể đặt kỳ vọng cụ thể cho từng loại response:

- Với trang HTML có nội dung động: xem CSP và chính sách frame phù hợp, Content-Type đúng, không lộ thông tin debug.
- Với response nhạy cảm: kiểm tra Cache-Control theo chính sách, dữ liệu chỉ xuất hiện với đúng vai trò.
- Với session cookie: xác minh Secure, HttpOnly, SameSite và phạm vi Domain/Path phù hợp.
- Với API dùng CORS có credentials: chỉ cho phép origin đã duyệt; kiểm tra cả preflight và request thực tế.
- Với endpoint sau đăng nhập: xác nhận không bị redirect về login vì hết phiên trong lúc kiểm thử.

Không đánh dấu pipeline “đã kiểm tra HTTP bảo mật đầy đủ” chỉ vì một endpoint health trả 200 hoặc vì ZAP không xuất finding. Phải báo **mức bao phủ** theo host/path/method/role và nêu các chức năng bị bỏ qua hoặc không truy cập được.

### 8.3. Xử lý cảnh báo sai và kết quả không rõ

| Kết quả quan sát | Khả năng cần phân biệt | Cách kiểm chứng |
|---|---|---|
| Thiếu HSTS | Response HTTP trước redirect; HTTPS gateway chưa thêm; host chỉ dùng nội bộ | Thu response HTTPS thực, kiểm tra gateway và phạm vi chính sách |
| Thiếu CSP | Response JSON, trang HTML, trang lỗi CDN hoặc policy ở tầng khác | Xác định Content-Type, origin, loại tài nguyên và chính sách cuối cùng |
| CORS phản chiếu Origin | Cấu hình sai có thể cho phép đọc dữ liệu chéo origin; cũng có thể là endpoint công khai | Kiểm tra allowlist, credential mode, cookie/token, phản hồi với origin không được phép |
| Endpoint luôn 200 | Có thể là response thực; có thể là trang login hoặc thông báo lỗi trong body | So sánh Content-Type, response body, redirect chain và session |
| Phát hiện rò rỉ thông tin | Có thể là dữ liệu thật, mock data hoặc header nêu phiên bản | Xác định độ nhạy và khả năng khai thác với đúng quyền |
| 500 khi test payload | Lỗi lập trình, timeout hoặc WAF/backend bị giới hạn | Tái hiện với request tối thiểu, đối chiếu log và điều kiện tải |

**Quy tắc triage:** Một finding cần ghi (1) request/response đã che dữ liệu nhạy cảm, (2) môi trường, thời điểm, phiên bản, vai trò, (3) điều kiện tái hiện, (4) tác động bảo mật có căn cứ, (5) trạng thái xác nhận, false positive hoặc chưa đủ dữ kiện. Không xóa cảnh báo chỉ vì mức ưu tiên thấp hay công cụ có thể nhầm.

## 9. Bài thực hành: phân tích một phiên HTTP

Ứng dụng staging có trang hồ sơ và API cập nhật thông tin. Đã được phép kiểm tra bằng hai tài khoản thử nghiệm A và B. Hãy phân tích bốn quan sát sau:

**Tình huống A — Đăng nhập hết hạn**

~~~http
HTTP/1.1 302 Found
Location: /login
~~~

Một công cụ tự theo redirect và hiển thị 200 với body HTML của trang đăng nhập. **Câu hỏi:** có thể kết luận API hồ sơ đã trả 200 hợp lệ không? Cần bổ sung bằng chứng nào?

**Tình huống B — Cookie phiên**

~~~http
Set-Cookie: session=<REDACTED>; Path=/; SameSite=None
~~~

**Câu hỏi:** thuộc tính nào cần kiểm tra thêm khi cookie được dùng qua HTTPS? Việc thiếu HttpOnly có ý nghĩa thế nào, và vì sao chỉ dựa vào cookie không thể kết luận CSRF đã được phòng chống?

**Tình huống C — API tài khoản**

~~~http
GET /api/accounts/A/profile HTTP/1.1
Host: api-staging.example.test
Authorization: Bearer <TOKEN_OF_USER_B>
~~~

Response trả 200 kèm toàn bộ dữ liệu tài khoản A. **Câu hỏi:** đây có thể là lỗi gì? Cần xác minh điều kiện phân quyền nào trước khi mở finding?

**Tình huống D — CORS có credentials**

~~~http
Access-Control-Allow-Origin: https://untrusted.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Câu hỏi:** cần kiểm tra điều gì với request Origin không thuộc allowlist? Vì sao Vary: Origin không đủ để biến cấu hình này thành an toàn?

### Gợi ý đáp án và tiêu chí đạt

1. **A:** 200 của login không phải bằng chứng API trả đúng dữ liệu. Cần xem status gốc, Location, Content-Type/body, cookie và một request sau khi đăng nhập hợp lệ.
2. **B:** Kiểm tra Secure và HttpOnly, phạm vi Domain/Path và chính sách SameSite hợp với ứng dụng. SameSite=None với cookie trên trình duyệt hiện đại đòi hỏi Secure; HttpOnly giúp ngăn script đọc cookie nhưng không tự ngăn CSRF. CSRF còn phụ thuộc hành vi tự gửi cookie, token chống CSRF, Origin và thiết kế endpoint.
3. **C:** Có thể là BOLA/IDOR nếu B không có quyền xem tài khoản A. Cần xác minh mô hình quyền, nguồn dữ liệu A/B, phiên của B và khả năng tái hiện trên request đúng môi trường.
4. **D:** Nếu server phản chiếu một origin không được phép và cho phép credentials, cần kiểm tra khả năng script chéo origin đọc response nhạy cảm trong trình duyệt với cơ chế xác thực thực tế. Vary chỉ hỗ trợ xử lý cache, không kiểm tra quyền của origin.

**Hoàn thành bài thực hành** khi bạn giải thích được phương thức, status gốc, header liên quan, nội dung body, danh tính/role và giới hạn kết luận cho từng tình huống; đồng thời đề xuất được một phép kiểm thử DAST có phạm vi và một vị trí cần rà soát bằng SAST.

## 10. Checklist trước khi chốt một kết quả HTTP

- [ ] Ghi đúng môi trường, host, scheme, port, path, method và phiên bản triển khai.
- [ ] Kiểm tra query/body, Content-Type và trạng thái xác thực của request.
- [ ] Giữ lại status ban đầu, chuỗi redirect và response cuối; không suy từ một mã 200 hoặc 403.
- [ ] Phân tích những header bảo mật thực sự liên quan tới loại nội dung và mô hình xác thực.
- [ ] Xác định header do backend, proxy, CDN hay WAF thêm hoặc sửa khi cần.
- [ ] Kiểm tra phân quyền ở cấp đối tượng và hành vi nghiệp vụ, nhất là với phương thức thay đổi trạng thái.
- [ ] Che cookie, bearer token, thông tin cá nhân và dữ liệu nhạy cảm trong báo cáo.
- [ ] Đối chiếu finding DAST với mã nguồn/config đang chạy và đánh dấu khoảng trống phạm vi.
- [ ] Lưu bằng chứng tái hiện và căn cứ phân loại trước khi chấp nhận hoặc loại bỏ cảnh báo.

## Tổng kết

Đọc HTTP đúng nghĩa là đọc **toàn bộ bối cảnh trao đổi**: request gửi gì và dưới danh tính nào, server/proxy phản hồi ra sao, client theo redirect hay dùng cache thế nào, các header được trình duyệt áp dụng trong điều kiện nào. Các phương thức GET, POST, PUT, PATCH hay DELETE mô tả ngữ nghĩa hành động; mã 2xx, 3xx, 4xx, 5xx mô tả kết quả theo giao thức; cookie, CORS, CSP, HSTS và cache header đặt ra các ràng buộc riêng. Khi kết hợp dữ liệu thực từ ZAP với kiểm tra nguồn bằng Semgrep/CodeQL và bằng chứng trong CI/CD, nhóm DevSecOps có cơ sở xác minh lỗ hổng, đánh giá cảnh báo sai và nêu rõ phần nào của ứng dụng đã thực sự được kiểm thử.
