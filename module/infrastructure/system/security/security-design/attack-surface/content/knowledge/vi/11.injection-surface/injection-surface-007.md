# Header injection surface

HTTP header là một phần của giao thức dùng để truyền metadata về request và response: host đích, loại nội dung, xác thực, cache, cookie, chuyển tiếp, chính sách trình duyệt và nhiều thông tin vận hành khác. Khi dữ liệu không tin cậy được đưa vào header mà không được kiểm tra đúng cách, dữ liệu đó có thể làm thay đổi cấu trúc thông điệp, tạo thêm header, làm sai lệch định tuyến hoặc ảnh hưởng cách proxy, cache và trình duyệt xử lý response.

**Header injection surface** là tập hợp các điểm mà dữ liệu bên ngoài hoặc dữ liệu có mức tin cậy thấp có thể tác động tới HTTP request header, response header hoặc metadata header được dùng trong các giao thức và lớp trung gian. Rủi ro thường gặp gồm CRLF injection, HTTP response splitting, Host header poisoning, cache poisoning và sai lệch thông tin proxy. Một số vấn đề như HTTP request smuggling có liên quan tới cách phân tích header nhưng là lớp lỗi khác, cần được phân biệt khi đánh giá.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê header injection surface giúp xác định dữ liệu nào đi vào header, thành phần nào tạo hoặc chuyển tiếp header, nguồn nào được tin cậy và kiểm soát nào bảo đảm cấu trúc thông điệp không bị thay đổi ngoài ý muốn. Mục tiêu là giới hạn dữ liệu không tin cậy, chuẩn hóa hành vi giữa client, gateway, proxy và backend, đồng thời giảm nguy cơ giả mạo định tuyến, phản hồi hoặc nội dung được cache.

## 1. HTTP header và cấu trúc thông điệp

HTTP header là các trường metadata được truyền trong phần đầu của request hoặc response. Mỗi trường thường có tên và giá trị, ví dụ:

~~~~http
GET /api/v1/profile HTTP/1.1
Host: app.example.test
Accept: application/json
Authorization: Bearer <access-token>
~~~~

Response có thể chứa:

~~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-7f2a
~~~~

Trong HTTP/1.x, các dòng header được phân tách bằng CRLF (carriage return và line feed); một dòng trống kết thúc phần header và bắt đầu phần body. Nếu một ứng dụng nối trực tiếp dữ liệu do người dùng kiểm soát vào giá trị header, ký tự điều khiển không hợp lệ có thể làm thay đổi ranh giới dòng hoặc phần header/body.

HTTP/2 và HTTP/3 dùng cấu trúc header được mã hóa theo frame thay vì biểu diễn văn bản theo từng dòng như HTTP/1. Tuy vậy, ứng dụng và proxy vẫn có thể chuyển đổi giữa các phiên bản giao thức. Dữ liệu header vẫn phải tuân thủ quy tắc tên/giá trị và không được phép chứa các ký tự điều khiển trái quy định. Một lớp HTTP/2 phía trước không tự động loại bỏ rủi ro nếu request được chuyển tiếp hoặc chuyển đổi sang HTTP/1 ở backend.

## 2. Header injection là gì?

Header injection xảy ra khi dữ liệu không tin cậy được đưa vào tên hoặc giá trị header mà không có kiểm soát phù hợp, khiến dữ liệu có thể thay đổi cấu trúc hoặc ngữ nghĩa của thông điệp HTTP.

Ví dụ về nguồn dữ liệu có thể ảnh hưởng header:

- Query parameter hoặc path parameter được dùng để tạo redirect.
- Tên tệp do người dùng cung cấp được đưa vào Content-Disposition.
- Giá trị do client gửi được phản chiếu vào header tùy chỉnh.
- Host hoặc Forwarded header được dùng để tạo URL tuyệt đối.
- Dữ liệu profile được dùng làm tên cookie hoặc thuộc tính cookie.
- Giá trị từ webhook hoặc hệ thống đối tác được đưa vào response header.
- Metadata của tệp, báo cáo hoặc nội dung import được dùng trong header tải xuống.
- Request ID hoặc correlation ID được nhận từ client rồi ghi vào header hoặc log.

Header injection không chỉ xảy ra khi ứng dụng tự tạo response. Proxy, API gateway, middleware, framework, serverless adapter và hệ thống logging cũng có thể tạo hoặc sửa header dựa trên dữ liệu đầu vào.

### Header name và header value

Tên header thường phải tuân theo tập ký tự token được HTTP cho phép và không nên lấy trực tiếp từ dữ liệu người dùng. Tên header nên được xác định cố định trong mã hoặc cấu hình đáng tin cậy.

Giá trị header có thể chứa nhiều loại dữ liệu, nhưng không được tùy ý chèn ký tự phân tách dòng hoặc ký tự điều khiển. Mỗi header có quy tắc ngữ nghĩa riêng: giá trị Location là URI, Content-Length là số, Content-Type là media type, còn Set-Cookie có cú pháp và thuộc tính riêng. Một chuỗi hợp lệ cho header này có thể không hợp lệ hoặc nguy hiểm trong header khác.

## 3. CRLF injection và HTTP response splitting

CRLF injection là trường hợp dữ liệu không tin cậy đưa ký tự carriage return và line feed vào nơi ứng dụng đang xây dựng một dòng HTTP. Nếu thư viện hoặc server không từ chối dữ liệu đó, ký tự phân tách có thể kết thúc header hiện tại hoặc tạo ra một header khác.

HTTP response splitting là một hậu quả có thể xảy ra khi CRLF injection cho phép dữ liệu làm thay đổi ranh giới header và body của response. Trong một số kiến trúc, response bị tách có thể ảnh hưởng tới proxy hoặc cache, khiến nội dung ngoài dự kiến được xem như một response riêng.

Các điều kiện thường làm tăng rủi ro:

- Ứng dụng tự nối chuỗi để tạo raw HTTP response.
- Dữ liệu người dùng được đưa vào header mà không kiểm tra CR, LF hoặc ký tự điều khiển.
- Middleware cho phép đặt header từ giá trị tùy ý.
- Proxy và backend diễn giải response không nhất quán.
- Một response được cache hoặc tái sử dụng giữa nhiều người dùng.

Framework hiện đại thường từ chối CR/LF trong header value, nhưng không nên phụ thuộc vào hành vi mặc định mà không xác minh phiên bản, adapter và đường đi thực tế. Một lớp có thể từ chối dữ liệu trong khi lớp khác chuẩn hóa hoặc chuyển tiếp theo cách khác.

### Dấu hiệu cần rà soát

- Header response có giá trị chứa dữ liệu phản chiếu từ query hoặc path.
- Header tùy chỉnh có thể bị caller điều khiển.
- Một endpoint tạo response thủ công hoặc ghi trực tiếp ra socket.
- Tên tệp hoặc URL được đưa vào Location hoặc Content-Disposition.
- Gateway và backend ghi nhận header khác nhau cho cùng một request.
- Log cho thấy header bị tách dòng hoặc xuất hiện trường không được ứng dụng tạo.

Không nên kết luận có response splitting chỉ vì response chứa một giá trị lạ. Cần xác minh cấu trúc thông điệp tại điểm quan sát, cách proxy xử lý và tác động thực tế trong môi trường được phép.

## 4. Các nhóm header cần đưa vào inventory

Không phải mọi header đều có cùng mức rủi ro. Hãy phân loại theo chức năng và nguồn tạo giá trị.

| Nhóm header | Ví dụ | Rủi ro cần đánh giá |
|---|---|---|
| Định tuyến và host | Host, :authority | Host poisoning, tạo URL sai, định tuyến tới tenant hoặc virtual host khác |
| Proxy và chuyển tiếp | Forwarded, X-Forwarded-Host, X-Forwarded-Proto, X-Forwarded-For | Giả mạo IP, scheme, host hoặc nguồn client |
| Xác thực | Authorization, Proxy-Authorization | Lộ credential, chuyển tiếp sai phạm vi, log bí mật |
| Cookie và phiên | Cookie, Set-Cookie | Session fixation, cookie injection, sai thuộc tính hoặc domain |
| Nội dung | Content-Type, Content-Disposition, Content-Encoding | MIME confusion, file name injection, xử lý nội dung sai |
| Cache | Cache-Control, Vary, ETag, Age | Cache poisoning, cache leak, response dùng sai đối tượng |
| CORS | Origin, Access-Control-Allow-Origin, Access-Control-Allow-Credentials | Phản chiếu origin không tin cậy, mở quyền đọc cross-origin |
| Redirect và liên kết | Location, Link, Refresh | Open redirect, URI không an toàn, header splitting |
| Bảo mật trình duyệt | Content-Security-Policy, HSTS, X-Content-Type-Options | Policy bị ghi đè, thiếu hoặc cấu hình không nhất quán |
| Tracing và vận hành | X-Request-Id, traceparent, correlation ID | Log injection, giả mạo dấu vết hoặc làm sai liên kết sự kiện |

Inventory cần ghi header được tạo ở đâu, giá trị đến từ nguồn nào, có được chuẩn hóa không và thành phần nào được phép ghi đè.

## 5. Host header và rủi ro định tuyến

Host header trong HTTP/1.1 xác định host đích mà client muốn truy cập. Trong HTTP/2 và HTTP/3, thông tin tương ứng thường nằm trong pseudo-header :authority. Reverse proxy và ứng dụng có thể dùng thông tin này để chọn virtual host, tạo URL tuyệt đối, tạo link reset mật khẩu hoặc xây dựng redirect.

Nếu ứng dụng tin Host từ request mà không đối chiếu với danh sách host được phép, caller có thể khiến hệ thống tạo URL hoặc nội dung gắn với host không mong đợi.

### Tình huống cần xem xét

- Email reset mật khẩu được tạo từ Host header thay vì cấu hình domain chuẩn.
- Redirect sau đăng nhập sử dụng host do client gửi.
- Cache key không bao gồm host hoặc chuẩn hóa host sai.
- Virtual host mặc định phục vụ ứng dụng hoặc dữ liệu không dự kiến.
- Backend tin Host đã được proxy chuyển tiếp nhưng proxy cho phép client ghi đè.

### Kiểm soát

- Dùng danh sách hostname được phép theo ứng dụng và môi trường.
- Tạo URL tuyệt đối từ cấu hình canonical base URL đáng tin cậy.
- Xác minh Host/:authority tại edge và backend theo kiến trúc.
- Cấu hình default virtual host trả phản hồi an toàn.
- Đảm bảo cache key và routing policy có cùng cách chuẩn hóa host.
- Không dùng Host header làm bằng chứng danh tính hoặc quyền truy cập tenant.

## 6. Forwarded header và ranh giới tin cậy của proxy

Proxy và load balancer thường thêm header để truyền thông tin về request gốc, chẳng hạn địa chỉ client, scheme hoặc host. Các header phổ biến gồm Forwarded, X-Forwarded-For, X-Forwarded-Host và X-Forwarded-Proto.

Những giá trị này chỉ đáng tin khi được tạo hoặc làm sạch bởi proxy đã được xác định. Nếu ứng dụng nhận request trực tiếp từ Internet và tin header do client tự gửi, caller có thể giả mạo địa chỉ IP hoặc scheme để ảnh hưởng logging, rate limit, redirect, URL tạo ra hoặc quyết định bảo mật.

### Thiết kế trust boundary

1. Xác định proxy/load balancer nào được phép đặt forwarded header.
2. Tại edge tin cậy, loại bỏ hoặc ghi đè giá trị do client tự gửi theo chính sách.
3. Cấu hình backend chỉ tin header từ các proxy đã xác thực hoặc từ mạng nguồn được giới hạn.
4. Chặn đường truy cập trực tiếp tới backend nếu thiết kế yêu cầu mọi request phải qua proxy.
5. Xác định cách xử lý chuỗi nhiều proxy và số hop được tin cậy.
6. Không dùng forwarded header chưa xác minh làm yếu tố duy nhất để xác thực, phân quyền hoặc giới hạn truy cập.

Nếu có nhiều proxy, cần thống nhất cách nối và đọc danh sách địa chỉ. Việc chọn phần tử đầu tiên hoặc cuối cùng trong X-Forwarded-For phải dựa trên mô hình proxy thực tế, không dựa vào giả định chung.

## 7. Location, redirect và URL được tạo từ dữ liệu đầu vào

Location thường được dùng trong response redirect. Nếu ứng dụng tạo Location từ URL do người dùng cung cấp, có thể phát sinh open redirect; nếu giá trị còn chứa ký tự phân tách dòng hoặc không được kiểm tra, có thể phát sinh header injection.

Các trường hợp thường gặp:

- Redirect sau đăng nhập hoặc đăng xuất.
- Redirect sau khi xác nhận email hoặc đặt lại mật khẩu.
- Link quay lại trang trước đó.
- URL callback của OAuth/OIDC.
- URL tải xuống hoặc liên kết chia sẻ.

### Biện pháp

- Ưu tiên route nội bộ hoặc mã đích được ánh xạ phía server.
- Nếu cần URL ngoài, dùng allowlist origin/host và scheme.
- Phân tích URI bằng thư viện chuyên dụng thay vì kiểm tra chuỗi bằng regex đơn giản.
- Từ chối ký tự điều khiển và giá trị không hợp lệ.
- Kiểm tra redirect URI theo client đã đăng ký trong luồng OAuth/OIDC.
- Không ghép Host header hoặc forwarded header chưa xác minh vào URL.
- Tránh đưa token, code hoặc secret vào URL nếu giao thức không yêu cầu.

Một URL hợp lệ về cú pháp vẫn có thể không được phép làm đích redirect. Validation cú pháp và policy allowlist là hai bước khác nhau.

## 8. Set-Cookie và header liên quan phiên

Set-Cookie thiết lập cookie ở trình duyệt. Cookie có thể chứa session identifier hoặc trạng thái xác thực, vì vậy việc tạo giá trị và thuộc tính cần được kiểm soát chặt chẽ.

Các thuộc tính thường cần xem xét:

- Secure: chỉ gửi cookie qua HTTPS.
- HttpOnly: ngăn JavaScript thông thường đọc cookie.
- SameSite: kiểm soát việc gửi cookie trong một số ngữ cảnh cross-site.
- Path và Domain: xác định phạm vi cookie.
- Max-Age và Expires: xác định thời hạn.
- Prefix __Host- hoặc __Secure-: áp dụng thêm điều kiện cho một số cookie trong trình duyệt hỗ trợ.

Không nối trực tiếp dữ liệu người dùng vào tên cookie, giá trị cookie hoặc thuộc tính Domain/Path. Dùng API cookie của framework, tạo giá trị từ dữ liệu server kiểm soát và xác minh mọi thuộc tính trước khi gửi.

Không cho phép caller đặt cookie có domain rộng hơn mức cần thiết hoặc ghi đè cookie xác thực của ứng dụng. Cookie có cùng tên nhưng khác Path/Domain có thể tạo hành vi khó dự đoán giữa trình duyệt, proxy và backend.

## 9. Content-Disposition và tên tệp

Content-Disposition thường quyết định nội dung được hiển thị inline hay tải xuống dưới dạng attachment. Tham số filename hoặc filename* có thể chứa tên tệp do người dùng cung cấp.

Nếu giá trị không được mã hóa hoặc tạo bằng API chuyên dụng, ký tự đặc biệt hoặc ký tự điều khiển có thể làm hỏng header, tạo header khác hoặc gây sai lệch tên tệp hiển thị.

Kiểm soát:

- Dùng API framework để tạo Content-Disposition thay vì tự nối chuỗi.
- Chuẩn hóa tên tệp và loại bỏ ký tự điều khiển.
- Tách tên hiển thị khỏi storage key và đường dẫn filesystem.
- Mã hóa filename theo quy tắc HTTP phù hợp, gồm xử lý Unicode.
- Không đưa đường dẫn máy chủ hoặc tên thư mục nội bộ vào header.
- Dùng Content-Type đã xác minh và X-Content-Type-Options: nosniff khi phù hợp.
- Cân nhắc attachment cho tệp không tin cậy thay vì render inline.

Tên tệp hợp lệ về hiển thị không có nghĩa nó an toàn để sử dụng làm đường dẫn lưu trữ. Header và filesystem cần được bảo vệ bằng các cơ chế riêng.

## 10. CORS và Origin header

Origin header được trình duyệt gửi trong nhiều yêu cầu cross-origin. Ứng dụng có thể dùng Origin để quyết định CORS response header, nhưng không nên phản chiếu mọi giá trị Origin mà không kiểm tra.

Các lỗi thường gặp:

- Trả Access-Control-Allow-Origin bằng đúng giá trị Origin bất kỳ.
- Cho phép credentials với phạm vi origin quá rộng.
- Dùng regex hoặc suffix check không chính xác, khiến domain không tin cậy được chấp nhận.
- Tin Origin như cơ chế xác thực cho API.
- Xử lý preflight ở gateway khác với backend.

Biện pháp:

- Dùng allowlist origin chính xác, có phân biệt scheme, host và port.
- Chỉ bật Access-Control-Allow-Credentials khi thực sự cần.
- Giới hạn method và request header được phép.
- Xử lý Vary: Origin phù hợp khi response thay đổi theo Origin.
- Không dùng CORS thay cho authentication, authorization hoặc CSRF protection.
- Xác minh cấu hình tại edge và backend nhất quán.

Origin là dữ liệu request do client gửi; browser tuân theo quy tắc CORS, nhưng client không phải trình duyệt có thể tự tạo header. Do đó, CORS chủ yếu kiểm soát khả năng đọc response của JavaScript trong trình duyệt, không phải ranh giới tin cậy duy nhất cho API.

## 11. Cache header và cache poisoning

Cache có thể nằm ở CDN, reverse proxy, gateway hoặc trình duyệt. Nếu cache key không phản ánh đầy đủ các yếu tố ảnh hưởng response, một response được tạo theo header do caller kiểm soát có thể được phục vụ cho request khác.

Các header cần quan tâm gồm:

- Cache-Control
- Vary
- ETag
- Last-Modified
- Age
- Expires

Rủi ro tăng khi ứng dụng tạo nội dung theo Host, Forwarded, Origin hoặc header tùy chỉnh nhưng cache không đưa giá trị đó vào cache key hoặc không áp dụng Vary phù hợp.

Kiểm soát:

- Xác định header nào thực sự ảnh hưởng nội dung response.
- Cấu hình cache key và Vary theo hợp đồng của CDN/proxy.
- Không cache response chứa dữ liệu cá nhân hoặc dữ liệu xác thực nếu không có thiết kế rõ.
- Dùng Cache-Control: no-store cho response nhạy cảm khi phù hợp.
- Chuẩn hóa Host và forwarded header trước khi cache.
- Kiểm tra response cache được phục vụ đúng tenant, origin, ngôn ngữ và danh tính.
- Theo dõi thay đổi cache policy và cấu hình purge.

Không phải mọi khác biệt trong header đều là cache poisoning. Cần xác định cache có lưu response, key được tạo thế nào và response có bị dùng lại ngoài phạm vi ban đầu hay không.

## 12. Header injection và logging

Một số header như User-Agent, Referer, X-Request-Id hoặc X-Forwarded-For được ghi vào log. Nếu dữ liệu chứa ký tự xuống dòng hoặc ký tự điều khiển và hệ thống log không xử lý đúng, log có thể bị giả mạo dòng, làm sai lệch sự kiện hoặc gây khó điều tra.

Đây thường được gọi là log injection hoặc log forging; nó liên quan tới dữ liệu header nhưng sink là hệ thống logging chứ không phải parser HTTP response.

Biện pháp:

- Chuẩn hóa hoặc escape ký tự điều khiển trước khi ghi log.
- Dùng logger có cấu trúc và trường dữ liệu riêng thay vì nối chuỗi log thủ công.
- Giới hạn độ dài các header được ghi.
- Không ghi Authorization, Cookie, Set-Cookie hoặc token nguyên bản.
- Phân biệt giá trị do client cung cấp với giá trị do proxy tin cậy tạo.
- Gắn request ID nội bộ do server tạo hoặc xác minh định dạng của ID được chấp nhận.
- Bảo vệ log khỏi sửa/xóa và duy trì đồng bộ thời gian.

Không dùng một header do client tự khai báo làm bằng chứng duy nhất để liên kết sự kiện điều tra hoặc xác định danh tính.

## 13. Phân biệt header injection với HTTP request smuggling

Hai nhóm vấn đề có liên quan tới cách phân tích HTTP nhưng không đồng nhất:

| Vấn đề | Nguyên nhân cốt lõi | Tác động thường gặp |
|---|---|---|
| Header injection | Dữ liệu không tin cậy làm thay đổi tên/giá trị hoặc ranh giới header | Header giả, response splitting, redirect hoặc cookie sai |
| HTTP response splitting | CRLF injection làm thay đổi cấu trúc response | Response bị tách, có thể ảnh hưởng cache/proxy |
| HTTP request smuggling | Frontend và backend diễn giải ranh giới request/body không nhất quán | Request desynchronization, truy cập sai request hoặc cache |
| Host header poisoning | Ứng dụng tin host/authority không được xác minh | URL, redirect, cache hoặc routing sai |
| Log injection | Dữ liệu không tin cậy làm thay đổi cấu trúc log | Giả mạo sự kiện hoặc che khuất dấu vết |

Request smuggling thường liên quan tới cách các thành phần xử lý framing như Content-Length và Transfer-Encoding, hoặc khác biệt parser giữa HTTP/1 và HTTP/2. Rà soát header injection nên nhận diện các thành phần và ranh giới liên quan, nhưng cần đánh giá request smuggling bằng quy trình riêng và kiểm thử chuyên biệt được phê duyệt.

Không nên suy luận rằng đã có request smuggling chỉ vì thấy nhiều header cùng mô tả độ dài hoặc vì gateway và backend có cấu hình khác nhau. Cần xác minh cách parser xử lý thực tế trong môi trường phù hợp.

## 14. Chuẩn hóa và xác thực header

Kiểm soát đầu vào cần được đặt ở nơi dữ liệu được sử dụng, đồng thời áp dụng nhất quán ở các lớp có khả năng sửa hoặc chuyển tiếp header.

### Nguyên tắc

- Không cho người dùng tự chọn header name nếu chức năng không yêu cầu.
- Dùng allowlist header mà endpoint chấp nhận.
- Với header value lấy từ dữ liệu ngoài, từ chối CR, LF và ký tự điều khiển không được phép.
- Áp dụng validation theo ngữ nghĩa header: URI, số, media type, token, hostname hoặc cookie.
- Chuẩn hóa một lần theo quy tắc rõ ràng; tránh các lớp chuẩn hóa khác nhau.
- Không âm thầm xóa ký tự khiến hai giá trị khác nhau trở thành cùng một giá trị bảo mật quan trọng.
- Không phản chiếu nguyên văn header do client gửi vào response.
- Dùng API của framework/server để tạo header; không tự xây raw HTTP.
- Giới hạn độ dài và số lượng header để tránh cạn tài nguyên.

### Ví dụ kiểm tra giá trị header

~~~~text
function validateHeaderValue(value):
    if value is null:
        reject
    if value contains CR, LF, or forbidden control characters:
        reject
    if length(value) exceeds the field-specific limit:
        reject
    return value
~~~~

Đây là mô tả logic, không phải hàm validation dùng chung cho mọi header. Mỗi trường cần parser và quy tắc phù hợp với ngữ nghĩa của nó. Ví dụ, Host cần hostname hợp lệ trong allowlist; Location cần URI được phép; Content-Length cần số nguyên hợp lệ; Content-Disposition cần API tạo header xử lý filename đúng chuẩn.

### Ví dụ sử dụng API response an toàn

~~~~javascript
const requestId = validateRequestId(serverGeneratedRequestId);
res.setHeader("X-Request-Id", requestId);
~~~~

Trong ví dụ, tên header cố định và giá trị được tạo bởi server rồi kiểm tra định dạng trước khi sử dụng. Không thay serverGeneratedRequestId bằng chuỗi tùy ý từ query hoặc header client nếu chưa có quy trình xác minh.

## 15. Rà soát header injection surface trong hệ thống

Một lượt rà soát cần theo dõi dữ liệu từ nguồn đến sink, bao gồm các lớp trung gian.

### Nguồn dữ liệu

- Query, path, form, JSON body và multipart metadata.
- Header do client gửi như Host, Origin, User-Agent và X-Forwarded-*.
- Cookie và token claim.
- Tên tệp, metadata tài liệu và dữ liệu import.
- Webhook, message queue và dữ liệu đối tác.
- Cấu hình runtime, feature flag và biến môi trường.
- Metadata được lấy từ database hoặc dịch vụ khác.

### Sink tạo hoặc sửa header

- Framework response API và middleware.
- Redirect helper và URL builder.
- Cookie helper.
- File download handler.
- API gateway, reverse proxy và CDN.
- Authentication/SSO callback handler.
- CORS middleware.
- Logging và tracing pipeline.
- HTTP client tạo request đi tới dịch vụ khác.

### Quy trình rà soát

1. Lập danh sách endpoint tạo redirect, cookie, download, CORS và header tùy chỉnh.
2. Tìm các điểm nối chuỗi hoặc đặt header từ dữ liệu động.
3. Xác định nguồn gốc và mức tin cậy của từng giá trị.
4. Kiểm tra validation, canonicalization và giới hạn độ dài.
5. Đối chiếu header tại client, gateway, proxy và backend.
6. Kiểm tra Host và forwarded header có được tạo/ghi đè ở đúng trust boundary không.
7. Kiểm tra cache key, Vary và chính sách lưu response.
8. Kiểm tra log có escape dữ liệu và loại bỏ credential không.
9. Gắn phát hiện với owner, bằng chứng, mức tác động và tiêu chí khắc phục.

## 16. Kiểm thử có kiểm soát

Chỉ kiểm tra endpoint, môi trường, hostname và nguồn request đã được phê duyệt. Ưu tiên unit test, integration test và staging. Không thử chèn dữ liệu điều khiển vào hệ thống bên thứ ba hoặc production ngoài phạm vi.

### Các trường hợp xác minh an toàn

- Giá trị header hợp lệ được chấp nhận và giữ đúng ngữ nghĩa.
- Giá trị chứa CR, LF hoặc ký tự điều khiển bị từ chối ở lớp phù hợp.
- Header name luôn lấy từ danh sách cố định.
- Host không nằm trong allowlist không được dùng để tạo redirect hoặc absolute URL.
- Forwarded header do client tự gửi bị loại bỏ/ghi đè tại edge theo chính sách.
- Cookie có đúng Secure, HttpOnly, SameSite, Path và Domain.
- Filename được xử lý bằng API an toàn và không thể làm thay đổi header.
- CORS chỉ trả origin đã được cho phép.
- Response nhạy cảm không bị cache hoặc chia sẻ ngoài phạm vi.
- Log không bị tách dòng và không ghi credential.
- Gateway và backend quan sát cùng một tập header đã được chuẩn hóa.

### Unit test cho ký tự điều khiển

Có thể viết kiểm thử với chuỗi thử nghiệm vô hại có chứa ký tự điều khiển trong môi trường test để xác nhận validator từ chối trước khi gọi API đặt header. Không cần gửi payload tới hệ thống production để chứng minh quy tắc validation.

### Bằng chứng cần lưu

- Endpoint, method, hostname và môi trường.
- Header liên quan và điểm quan sát.
- Nguồn dữ liệu đầu vào và sink tạo header.
- Phiên bản framework, proxy hoặc gateway.
- Kết quả test, status code và log correlation ID.
- Policy hoặc cấu hình đã xác minh.
- Giới hạn kiểm thử và các thành phần chưa được kiểm tra.

Không lưu token, cookie hoặc dữ liệu cá nhân nguyên bản trong bằng chứng nếu không cần thiết. Có thể dùng giá trị giả lập và che thông tin nhạy cảm.

## 17. Biện pháp giảm thiểu theo từng lớp

| Lớp | Biện pháp |
|---|---|
| Ứng dụng | Dùng response API an toàn, header name cố định, validate theo ngữ nghĩa và từ chối ký tự điều khiển |
| Framework | Cập nhật phiên bản được hỗ trợ; hiểu hành vi header validation và không bypass bằng raw response |
| API gateway | Chuẩn hóa host/forwarded header, allowlist method/header, giới hạn kích thước và loại bỏ header không tin cậy |
| Reverse proxy | Xác định rõ trusted proxy chain, virtual host và hành vi chuyển đổi HTTP version |
| CDN/cache | Thiết kế cache key, Vary và policy cho response nhạy cảm |
| Identity/SSO | Allowlist redirect URI, kiểm tra state và không đưa token vào header/log không cần thiết |
| File download | Tạo Content-Disposition an toàn, xác minh filename và Content-Type |
| Logging | Structured logging, escape control characters và loại bỏ credential |
| Vận hành | Theo dõi thay đổi header policy, cảnh báo bất thường và kiểm thử sau release |

Không nên chỉ dựa vào WAF để sửa lỗi tạo header trong ứng dụng. WAF có thể chặn một số request, nhưng backend vẫn cần validation và tạo header an toàn vì có thể có đường truy cập khác hoặc lớp bảo vệ bị thay đổi.

## 18. Ưu tiên rủi ro

Đánh giá header injection dựa trên khả năng điều khiển, vị trí sink, khả năng tiếp cận và tác động.

| Tình huống | Nhận định rủi ro | Hướng ưu tiên |
|---|---|---|
| Query parameter được nối vào response header | Có thể làm thay đổi header nếu ký tự điều khiển không bị chặn | Kiểm tra sink, từ chối CR/LF và dùng API framework |
| Host header dùng để tạo link reset mật khẩu | Có thể tạo link tới host không tin cậy | Dùng canonical base URL và allowlist host |
| X-Forwarded-For do client điều khiển được dùng cho rate limit | Có thể giả mạo nguồn và vượt hoặc gây chặn nhầm | Chỉ tin proxy được xác định và chuẩn hóa ở edge |
| Filename đưa trực tiếp vào Content-Disposition | Có thể gây header malformed hoặc filename sai | Dùng API tạo header và mã hóa filename |
| Origin được phản chiếu vào CORS response | Có thể mở quyền đọc cross-origin ngoài dự kiến | Allowlist origin chính xác và kiểm tra credentials |
| Header ảnh hưởng response nhưng không có trong cache key | Có thể phục vụ response sai đối tượng | Điều chỉnh cache key/Vary hoặc tắt cache |
| Header client được ghi trực tiếp vào log | Có thể làm sai lệch log | Structured logging và escape control characters |
| Gateway và backend chuẩn hóa khác nhau | Có thể tạo hành vi không nhất quán | Đồng bộ parser, policy và kiểm thử đường đi thực tế |

Mức ưu tiên cao hơn khi header ảnh hưởng tới xác thực, định tuyến, dữ liệu nhạy cảm, redirect hoặc cache dùng chung. Cần ghi rõ khả năng khai thác và bằng chứng thay vì chỉ dựa vào tên header.

## 19. Quản lý thay đổi và inventory

Header policy có thể thay đổi khi nâng cấp framework, thêm proxy, đổi CDN, bật SSO, thêm download endpoint hoặc triển khai API mới. Những thay đổi này cần được đưa vào quy trình review.

Mỗi bản ghi header injection surface nên có:

| Trường | Nội dung |
|---|---|
| Surface ID | Mã định danh |
| Endpoint/service | Ứng dụng, host, path và môi trường |
| Header | Tên header và hướng request/response |
| Producer | Client, app, gateway, proxy hoặc identity provider |
| Source data | Dữ liệu có thể ảnh hưởng giá trị |
| Trust level | Nguồn tin cậy, nguồn cần xác minh hoặc không tin cậy |
| Sink/consumer | Framework, cache, proxy, browser, log hoặc backend |
| Validation | Parser, allowlist, canonicalization và control-character policy |
| Policy owner | Nhóm chịu trách nhiệm |
| Evidence | Cấu hình, test, log và timestamp |
| Status | Active, reviewed, exception hoặc remediated |

Các thay đổi cần kích hoạt rà soát:

- Thêm header tùy chỉnh hoặc phản chiếu giá trị client.
- Thay đổi Host, forwarded header hoặc proxy chain.
- Thêm redirect, callback hoặc download flow.
- Thay đổi CORS, cookie, cache hoặc security header.
- Nâng cấp framework, HTTP server, gateway hoặc CDN.
- Chuyển HTTP/2/HTTP/3 sang upstream HTTP/1.
- Thay đổi logging/tracing hoặc cách tạo request ID.

## 20. Ví dụ áp dụng: header trong luồng tải báo cáo

Một ứng dụng cho phép người dùng tải báo cáo PDF. Endpoint lấy tên báo cáo từ metadata và tạo Content-Disposition để trình duyệt hiển thị tên tệp. Hệ thống chạy sau CDN và reverse proxy; API cũng dùng X-Forwarded-Proto để tạo link tuyệt đối trong email thông báo.

Nhóm rà soát phát hiện ba vấn đề:

| Thành phần | Quan sát | Hành động |
|---|---|---|
| Download API | Tên tệp từ metadata được nối trực tiếp vào header | Dùng API Content-Disposition của framework, chuẩn hóa filename và từ chối ký tự điều khiển |
| Proxy chain | Backend tin X-Forwarded-Proto từ mọi nguồn | Chỉ tin proxy đã xác định, ghi đè header tại edge và chặn truy cập trực tiếp |
| Email link | Host lấy từ request để tạo absolute URL | Dùng canonical base URL cấu hình theo môi trường |

Nhóm bổ sung unit test cho filename có ký tự điều khiển, kiểm tra redirect/URL chỉ dùng host được phê duyệt và xác minh proxy đã ghi đè forwarded header. Kiểm thử được thực hiện trong staging với dữ liệu giả lập. Sau thay đổi, họ đối chiếu response tại CDN, proxy và backend; xác nhận header có cấu trúc hợp lệ, URL email dùng domain chuẩn và log không chứa credential.

Inventory ghi nhận producer, nguồn dữ liệu, header sink, trust boundary, owner và bằng chứng. Ví dụ cho thấy một header có thể bị ảnh hưởng ở nhiều lớp; chỉ sửa endpoint download mà bỏ qua proxy và URL builder sẽ để lại các điểm rủi ro khác.

## 21. Danh sách tự kiểm tra

Trước khi coi header injection surface đã được quản lý, hãy kiểm tra:

1. Đã xác định các endpoint và middleware tạo hoặc sửa request/response header chưa?
2. Header name có cố định hoặc nằm trong allowlist không?
3. Dữ liệu không tin cậy có thể đi vào header value ở đâu?
4. CR, LF và ký tự điều khiển có bị từ chối trước khi tạo header không?
5. Host/:authority có được xác minh với hostname được phép không?
6. Forwarded header chỉ được tin từ proxy đã xác định và được chuẩn hóa tại edge không?
7. Location và redirect URI có allowlist và validation theo URI không?
8. Cookie và Content-Disposition có được tạo bằng API phù hợp không?
9. CORS có allowlist origin chính xác và không được dùng thay authorization không?
10. Cache key/Vary có phản ánh header ảnh hưởng response không?
11. Logging có escape dữ liệu, giới hạn độ dài và loại bỏ credential không?
12. Gateway, proxy và backend có diễn giải header nhất quán không?
13. Đã phân biệt header injection, response splitting, request smuggling và log injection chưa?
14. Kiểm thử có phạm vi, môi trường và bằng chứng phù hợp không?
15. Thay đổi framework, proxy, CDN và header policy có được đưa vào inventory không?

Nếu chưa thể trả lời, hãy ghi rõ header, nguồn dữ liệu, sink, trust boundary và người chịu trách nhiệm xác minh. Một header injection inventory hữu ích phải cho biết dữ liệu nào có thể tác động tới cấu trúc hoặc ngữ nghĩa HTTP, thành phần nào tiêu thụ dữ liệu đó và kiểm soát nào ngăn một giá trị không tin cậy thay đổi hành vi của hệ thống.
