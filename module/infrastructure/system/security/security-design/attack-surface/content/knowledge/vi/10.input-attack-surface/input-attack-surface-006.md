# Header input

Header input (đầu vào từ HTTP header) là các trường metadata được client, proxy, gateway hoặc thành phần trung gian gửi kèm request để mô tả nội dung, danh tính, khả năng xử lý, định tuyến và ngữ cảnh của một yêu cầu HTTP. Ví dụ gồm Authorization, Cookie, Host, Origin, Content-Type, Accept, User-Agent và các header do hệ thống tự định nghĩa.

Trong web attack surface, header là một bề mặt đầu vào quan trọng vì ứng dụng thường dùng chúng để xác thực, xác định tenant, chọn virtual host, áp dụng chính sách CORS, xử lý cache hoặc ghi log. Một header có thể được tạo bởi người dùng, được thêm bởi reverse proxy hoặc được chuyển tiếp qua nhiều lớp. Nếu hệ thống không xác định rõ nguồn nào đáng tin cậy, attacker có thể giả mạo metadata hoặc khai thác cách các thành phần diễn giải header không nhất quán.

Mọi giá trị header đến từ request cần được xem là dữ liệu không đáng tin cậy cho tới khi được xác minh theo một hợp đồng rõ ràng. Việc header có tên quen thuộc hoặc thường được gateway thêm vào không chứng minh rằng giá trị hiện tại đến từ gateway đáng tin cậy.

## 1. Cấu trúc và đặc điểm của HTTP header

HTTP request gồm request line hoặc pseudo-header tùy phiên bản giao thức, các header field và phần nội dung nếu có. Mỗi header field thường có tên và giá trị. Ví dụ:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer REDACTED_TOKEN
X-Request-ID: req-7f31
~~~

Các đặc điểm cần hiểu khi kiểm kê và bảo vệ header:

- Tên header không phân biệt chữ hoa và chữ thường theo ngữ nghĩa HTTP.
- Giá trị header có quy tắc cú pháp riêng; không phải mọi header đều có thể lặp hoặc gộp tùy ý.
- Một số header có thể xuất hiện nhiều lần; cách kết hợp giá trị phụ thuộc định nghĩa của từng header.
- Khoảng trắng, dấu phân cách và cách chuẩn hóa có thể được xử lý khác nhau giữa proxy, gateway và ứng dụng.
- HTTP/2 và HTTP/3 dùng định dạng header khác HTTP/1.1; tên header được truyền ở dạng chữ thường và có các pseudo-header riêng.
- Một số header hop-by-hop của HTTP/1.1 không được chuyển tiếp như header thông thường trong HTTP/2 hoặc HTTP/3.

Không nên tự viết parser HTTP nếu thư viện hoặc server framework đã được duy trì và tuân thủ chuẩn. Cần cập nhật các thành phần xử lý HTTP để giảm rủi ro từ lỗi parsing và khác biệt giữa các lớp.

## 2. Phân loại header theo mục đích

Có thể phân loại header theo chức năng để biết header nào ảnh hưởng đến bảo mật và cần kiểm soát ở đâu.

| Nhóm | Ví dụ | Tác động tới ứng dụng |
|---|---|---|
| Định tuyến và đích đến | Host, :authority | Chọn virtual host, ứng dụng hoặc upstream |
| Xác thực và phiên | Authorization, Cookie | Xác định credential và phiên người dùng |
| Nội dung request | Content-Type, Content-Length, Content-Encoding | Xác định cách đọc và giải mã body |
| Thương lượng nội dung | Accept, Accept-Language, Accept-Encoding | Chọn định dạng hoặc cách biểu diễn response |
| Nguồn và ngữ cảnh trình duyệt | Origin, Referer, Sec-Fetch-* | Hỗ trợ CORS, CSRF defense và chính sách trình duyệt |
| Chuyển tiếp qua proxy | Forwarded, X-Forwarded-For, X-Forwarded-Host, X-Forwarded-Proto | Truyền thông tin client và kết nối gốc |
| Cache | Cache-Control, If-None-Match, Vary | Ảnh hưởng cache key và khả năng tái sử dụng response |
| Quan sát và truy vết | User-Agent, traceparent, X-Request-ID | Ghi nhận client, request và trace |
| Header tùy chỉnh | X-Tenant-ID, X-User-Role, X-Internal-* | Có thể ảnh hưởng tenant, danh tính hoặc quyền nếu được tin cậy |

Tên header không tự quyết định mức độ tin cậy. Ví dụ, X-Tenant-ID có thể là metadata do gateway đáng tin cậy thêm vào, nhưng nếu ứng dụng chấp nhận cùng header trực tiếp từ Internet thì client có thể tự chọn tenant. Phải xác định nơi header được tạo, nơi được phép thay đổi và cách ứng dụng xác minh nó.

## 3. Lập inventory cho header input

Với mỗi endpoint hoặc nhóm endpoint, nên lập danh mục các header có ảnh hưởng đến logic ứng dụng. Không nhất thiết phải ghi mọi header tiêu chuẩn mà thư viện tự xử lý, nhưng phải ghi những header có tác động tới xác thực, định tuyến, quyền, dữ liệu, cache hoặc luồng nghiệp vụ.

Các trường nên ghi nhận:

- Endpoint, HTTP method và môi trường.
- Tên header và mục đích sử dụng.
- Header có bắt buộc hay tùy chọn.
- Kiểu giá trị, định dạng, độ dài tối đa và quy tắc lặp.
- Thành phần tạo header: client, browser, proxy, gateway hay backend.
- Thành phần được phép tin cậy header.
- Quy tắc xác thực, chuẩn hóa và xử lý giá trị không hợp lệ.
- Ảnh hưởng tới danh tính, tenant, routing, cache hoặc dữ liệu.
- Header có chứa credential hoặc thông tin nhạy cảm không.
- Owner của endpoint và nguồn tài liệu hoặc bằng chứng.

Nguồn dữ liệu có thể gồm OpenAPI contract, API gateway configuration, middleware, mã nguồn, reverse proxy config, WAF log và telemetry. Cần đối chiếu tài liệu với hành vi thực tế vì một endpoint có thể sử dụng header tùy chỉnh không được mô tả trong contract.

Không đưa giá trị Authorization, Cookie, token, session ID hoặc dữ liệu cá nhân nguyên bản vào inventory. Chỉ ghi kiểu dữ liệu, mục đích và cách bảo vệ.

## 4. Ranh giới tin cậy và nguồn tạo header

Một request có thể đi qua trình duyệt, CDN, WAF, load balancer, reverse proxy, API gateway và ứng dụng. Mỗi lớp có thể thêm, xóa, sửa hoặc chuyển tiếp header. Vì vậy, cần xác định rõ header nào do caller kiểm soát và header nào chỉ được tin cậy sau khi một thành phần trung gian xác thực hoặc ghi đè.

Một mô hình xử lý an toàn:

1. Ở biên Internet, loại bỏ hoặc ghi đè các header nội bộ mà client không được phép tự đặt.
2. Gateway xác minh request và tạo metadata nội bộ từ nguồn đã kiểm tra.
3. Gateway chuyển tiếp metadata theo một hợp đồng rõ ràng tới backend.
4. Backend chỉ tin cậy header nội bộ khi request thực sự đi qua đường kết nối đáng tin cậy.
5. Backend vẫn kiểm tra danh tính, quyền và dữ liệu theo chính sách của chính nó.

Không nên chỉ dựa vào tên header như X-Authenticated-User hoặc X-Internal-Role để tin rằng người gửi đã được xác thực. Nếu backend có thể truy cập trực tiếp từ mạng khác, attacker có thể gửi header giả mạo. Hãy giới hạn network path, xác thực service-to-service và xóa header do client cung cấp trước khi gateway thêm giá trị đáng tin cậy.

## 5. Authorization, Cookie và header chứa credential

Authorization thường mang access token hoặc thông tin xác thực khác. Cookie thường mang session identifier hoặc trạng thái đăng nhập. Đây là những header có độ nhạy cảm cao.

Các nguyên tắc bảo vệ:

- Chỉ chấp nhận cơ chế xác thực được endpoint công bố.
- Xác minh chữ ký hoặc trạng thái token, issuer, audience, thời hạn và scope theo loại token.
- Từ chối header Authorization mơ hồ hoặc xuất hiện nhiều lần nếu server và proxy có thể diễn giải khác nhau.
- Không dùng một header tùy chỉnh do client tự gửi để thay thế kiểm tra danh tính.
- Không ghi giá trị Authorization, Cookie, session ID hoặc token vào log.
- Dùng TLS trên toàn bộ đường truyền cần bảo vệ credential.
- Với session cookie, cấu hình Secure, HttpOnly và SameSite theo mô hình ứng dụng.
- Giới hạn phạm vi cookie bằng Domain và Path phù hợp; tránh chia sẻ cookie rộng hơn nhu cầu.
- Xóa session hoặc thu hồi token khi logout, reset credential hoặc phát hiện compromise.

Nếu một request có cả cookie session và Authorization bearer token, ứng dụng cần quy định rõ cơ chế nào được sử dụng và có từ chối trường hợp xung đột hay không. Tránh để các middleware khác nhau chọn credential khác nhau cho cùng một request.

## 6. Host, :authority và header định tuyến

Host trong HTTP/1.1 và pseudo-header :authority trong HTTP/2, HTTP/3 giúp xác định đích đến của request. Reverse proxy và ứng dụng có thể dùng giá trị này để chọn virtual host, tạo URL tuyệt đối, xây dựng liên kết hoặc xác định domain trong email.

Nếu hệ thống tin mọi giá trị Host do request cung cấp, có thể phát sinh host header injection. Hậu quả có thể gồm tạo liên kết sai domain, password reset link trỏ tới host không mong muốn, cache poisoning hoặc định tuyến request sai.

Các kiểm soát nên áp dụng:

- Dùng allowlist hostname hợp lệ cho từng ứng dụng và môi trường.
- Cấu hình default virtual host từ chối hostname không được nhận diện.
- Không tạo URL tuyệt đối nhạy cảm trực tiếp từ Host chưa xác minh.
- Dùng canonical base URL được cấu hình phía server cho email, redirect và callback.
- Kiểm tra tính nhất quán giữa Host, :authority và thông tin routing ở proxy.
- Không cho phép backend bị truy cập vòng qua gateway với host tùy ý.
- Theo dõi hostname không hợp lệ hoặc bất ngờ trong log.

Khi có nhiều domain hợp lệ, quản lý chúng như cấu hình có chủ sở hữu và quy trình thay đổi. Không dùng wildcard rộng nếu ứng dụng không cần nhận mọi subdomain.

## 7. Forwarded và X-Forwarded-* headers

Reverse proxy thường cần truyền thông tin về kết nối gốc, chẳng hạn IP client, scheme và host. Các header phổ biến gồm Forwarded, X-Forwarded-For, X-Forwarded-Host và X-Forwarded-Proto.

Các giá trị này có thể bị caller giả mạo nếu proxy không loại bỏ hoặc ghi đè dữ liệu đầu vào. Ví dụ, ứng dụng dùng X-Forwarded-For để quyết định quyền quản trị hoặc allowlist IP mà không kiểm tra proxy nguồn có thể tin nhầm địa chỉ do client tự cung cấp.

Thiết kế an toàn cần:

- Chỉ tin forwarded header từ các proxy hoặc load balancer đã xác định.
- Cấu hình danh sách trusted proxy hoặc trusted hop rõ ràng.
- Ở biên tin cậy, loại bỏ giá trị forwarded do Internet client gửi rồi tạo giá trị mới.
- Xác định quy tắc chọn địa chỉ client khi có nhiều proxy.
- Không dùng IP trong forwarded header làm yếu tố xác thực duy nhất.
- Kiểm tra scheme và host bằng cấu hình đáng tin cậy khi tạo redirect hoặc URL.
- Giới hạn backend chỉ nhận traffic từ proxy được phép khi kiến trúc yêu cầu.

Không thể xác định IP gốc đáng tin cậy chỉ bằng cách luôn lấy phần tử đầu tiên hoặc cuối cùng trong X-Forwarded-For. Quy tắc phụ thuộc topology proxy và cách mỗi hop thêm giá trị. Cần cấu hình theo đúng chuỗi proxy thực tế và kiểm thử đường đi từ Internet tới backend.

## 8. Origin, Referer và CORS

Origin cho biết scheme, host và port của nguồn phát sinh request trong các ngữ cảnh trình duyệt. Referer có thể chứa URL trang trước đó. Các header này hữu ích cho chính sách trình duyệt, CORS và một số biện pháp phòng chống CSRF, nhưng không phải bằng chứng xác thực danh tính.

CORS quyết định trình duyệt có cho JavaScript từ origin này đọc response của origin khác hay không. Nó không thay thế authentication hoặc authorization ở server.

Các nguyên tắc:

- Dùng allowlist origin cụ thể cho ứng dụng có credential.
- Không phản chiếu mọi Origin nhận được vào Access-Control-Allow-Origin.
- Không dùng wildcard origin cho response cần credential.
- Chỉ cho phép method và header cần thiết.
- Kiểm soát Access-Control-Allow-Credentials phù hợp với mô hình session.
- Xử lý Origin null theo chính sách rõ ràng, không mặc định tin cậy.
- Gửi Vary: Origin khi response thay đổi theo Origin và được cache.
- Kiểm tra CSRF bằng token hoặc cơ chế phù hợp; không chỉ dựa vào Referer.

Referer có thể bị lược bỏ bởi chính sách trình duyệt hoặc proxy, nên không nên là điều kiện duy nhất cho thao tác nhạy cảm. Origin cũng có thể vắng mặt ở một số loại client. Server cần một mô hình xác thực và CSRF defense phù hợp với từng endpoint.

## 9. Content-Type, Content-Encoding và giới hạn body

Content-Type cho biết kiểu dữ liệu của request body. Content-Encoding mô tả cách nội dung được mã hóa hoặc nén. Nếu server tin header mà không kiểm tra body thực tế, có thể xảy ra lỗi parser, xử lý sai định dạng hoặc tiêu thụ tài nguyên quá mức.

Cần:

- Chỉ chấp nhận media type được endpoint hỗ trợ.
- Kiểm tra nội dung thực tế phù hợp với parser được chọn.
- Từ chối content type không hợp lệ hoặc không được hỗ trợ.
- Giới hạn kích thước body trước và sau giải nén.
- Giới hạn tỷ lệ nén và thời gian xử lý.
- Chỉ cho phép content encoding cần thiết.
- Xử lý charset theo quy tắc rõ ràng.
- Không dùng Content-Type do client khai báo làm bằng chứng rằng dữ liệu an toàn.

Với upload file, Content-Type do client gửi có thể sai hoặc giả mạo. Cần kiểm tra định dạng bằng cơ chế phù hợp, giới hạn kích thước, quét nội dung theo chính sách và lưu file ngoài vùng thực thi. Không tin tên file hoặc MIME type đơn lẻ.

## 10. Content-Length, Transfer-Encoding và khác biệt parser

HTTP/1.1 sử dụng các quy tắc framing để xác định ranh giới request body. Nếu reverse proxy và backend diễn giải Content-Length hoặc Transfer-Encoding không nhất quán, có thể phát sinh HTTP request smuggling hoặc desynchronization.

Rủi ro thường đến từ khác biệt giữa parser ở các lớp, cách xử lý header trùng lặp, giá trị không hợp lệ hoặc việc chuyển đổi giữa HTTP/1.1 và HTTP/2.

Các biện pháp phòng thủ:

- Dùng proxy, gateway và server HTTP được duy trì, cập nhật bản vá.
- Cấu hình các lớp dùng quy tắc framing nhất quán.
- Từ chối request có Content-Length hoặc Transfer-Encoding mơ hồ, xung đột hay không hợp lệ theo chuẩn.
- Không chuyển tiếp nguyên trạng framing không đáng tin cậy sau khi proxy đã giải mã body.
- Chuẩn hóa request ở biên và tạo framing mới khi chuyển giao nếu kiến trúc yêu cầu.
- Tránh chuyển đổi giao thức qua các thành phần có cách xử lý khác nhau mà chưa kiểm thử.
- Giám sát lỗi parsing, request bị từ chối và kết nối backend bất thường.

Không nên tự xử lý framing bằng chuỗi hoặc parser viết riêng. Kiểm thử cần thực hiện trong môi trường được phép, với các request malformed được thiết kế để xác nhận proxy và backend từ chối nhất quán, không làm gián đoạn dịch vụ production.

## 11. Header injection và response splitting

Một số giá trị request header có thể được ứng dụng sử dụng để tạo response header, ví dụ redirect URL, tên file tải xuống, cookie hoặc metadata tùy chỉnh. Nếu dữ liệu không được kiểm tra và được ghép trực tiếp vào response header, ký tự điều khiển như CR hoặc LF có thể gây header injection hoặc response splitting trong các triển khai không an toàn.

Biện pháp:

- Dùng API response header của framework thay vì nối chuỗi HTTP thủ công.
- Từ chối ký tự CR, LF và ký tự điều khiển không hợp lệ trong giá trị header.
- Encode hoặc chuẩn hóa theo đúng ngữ cảnh khi tạo Location hoặc Content-Disposition.
- Chỉ cho phép scheme và hostname được phê duyệt trong redirect.
- Không phản chiếu nguyên văn header tùy ý từ request vào response.
- Cập nhật framework và reverse proxy có xử lý response header an toàn.
- Kiểm thử các giá trị biên trong môi trường kiểm thử.

Cần phân biệt request header injection với việc một header response bị cấu hình sai. Cả hai đều cần kiểm tra nguồn dữ liệu và điểm tạo header. Một giá trị đã qua validation ở tầng đầu vẫn có thể cần encode khi được dùng trong ngữ cảnh khác.

## 12. Header và cache poisoning

CDN, reverse proxy và browser cache có thể sử dụng URL cùng một số request header để xác định cache key. Nếu response phụ thuộc vào header nhưng header đó không được đưa vào cache key hoặc không được xử lý đúng, cache có thể trả nội dung không phù hợp cho request khác.

Cần rà soát:

- Header nào làm thay đổi nội dung response?
- Vary có liệt kê đúng header ảnh hưởng đến response không?
- Cache key có bao gồm đúng hostname, path, query và header cần thiết không?
- Response phụ thuộc vào Authorization hoặc Cookie có được cache an toàn không?
- Header do client kiểm soát có thể tác động tới nội dung được cache không?
- CDN và backend có cùng cách chuẩn hóa header không?
- Response chứa dữ liệu cá nhân hoặc tenant có dùng chính sách private/no-store phù hợp không?

Không cache response riêng tư bằng cache key chung. Với response phụ thuộc Origin, Accept-Language hoặc content negotiation, phải cấu hình Vary và cache key nhất quán. Header tùy chỉnh chỉ nên ảnh hưởng cache khi có lý do rõ ràng và được kiểm tra.

## 13. Header tùy chỉnh và metadata nội bộ

Ứng dụng thường dùng header riêng như X-Request-ID, X-Tenant-ID, X-Authenticated-User hoặc X-Feature-Flag. Những header này có thể hữu ích, nhưng cũng dễ trở thành đường giả mạo nếu hệ thống coi chúng là nguồn chân lý.

Phân loại header tùy chỉnh:

- **Client metadata:** thông tin do client gửi, chỉ dùng cho mục đích không nhạy cảm sau validation.
- **Correlation metadata:** request ID hoặc trace context để nối log; cần giới hạn độ dài và chuẩn hóa.
- **Gateway metadata:** thông tin được gateway tạo sau khi xác minh request.
- **Identity metadata:** user ID, tenant hoặc role do hệ thống tin cậy xác định.
- **Control metadata:** cờ tính năng hoặc tùy chọn vận hành có thể ảnh hưởng hành vi.

Với metadata nội bộ:

- Dùng namespace hoặc tên header có quy ước rõ ràng.
- Strip header cùng tên từ client trước khi gateway thêm giá trị tin cậy.
- Xác thực kênh gateway-to-backend và giới hạn đường truy cập.
- Không dùng header identity thay thế kiểm tra token hoặc session nếu backend có thể xác minh trực tiếp.
- Kiểm tra giá trị tenant và quyền truy cập ở backend.
- Không cho client tự chọn role, nhóm đặc quyền hoặc trạng thái xác thực.
- Không cho header tùy chỉnh điều khiển hành vi nhạy cảm nếu không có policy và audit.

## 14. Giới hạn kích thước, số lượng và độ phức tạp header

Header quá lớn hoặc quá nhiều có thể tiêu tốn bộ nhớ, CPU và tài nguyên kết nối. Cookie lớn, header lặp, trace baggage không giới hạn hoặc chuỗi forwarding dài có thể làm request vượt giới hạn của proxy hoặc server.

Nên cấu hình giới hạn nhất quán ở CDN, WAF, load balancer, proxy và application server:

- Tổng kích thước header tối đa.
- Kích thước tối đa của một header field.
- Số lượng header field.
- Giới hạn kích thước Cookie.
- Giới hạn độ dài User-Agent, Referer và custom header.
- Giới hạn số hop hoặc độ dài forwarded chain.
- Timeout đọc header và thời gian chờ request.
- Hành vi rõ ràng khi vượt giới hạn, thường là từ chối request.

Không nên đặt giới hạn khác nhau quá xa giữa các lớp. Nếu proxy chấp nhận request mà backend từ chối theo cách gây mất đồng bộ, có thể tạo lỗi vận hành hoặc điểm yếu parsing. Chọn giới hạn dựa trên nhu cầu thực tế, theo dõi mức sử dụng và thay đổi qua quy trình có kiểm soát.

## 15. Logging và giám sát header input

Header log có thể hỗ trợ điều tra nhưng cũng có thể làm lộ credential. Cần định nghĩa schema log và chính sách redaction thay vì ghi toàn bộ request header theo mặc định.

Có thể ghi:

- Tên header được phép theo dõi.
- Kết quả validation và loại lỗi.
- Kích thước tổng và số lượng header.
- Host đã chuẩn hóa và endpoint.
- Request ID hoặc trace ID đã được xác minh/chuẩn hóa.
- Dấu hiệu duplicate hoặc header không được hỗ trợ.
- Nguồn kết nối theo cách xác định từ trusted proxy.
- Kết quả CORS hoặc authentication ở mức metadata.

Không ghi nguyên văn Authorization, Cookie, Set-Cookie, token, session ID hoặc header chứa dữ liệu cá nhân. Với User-Agent và Referer, chỉ lưu khi có mục đích rõ ràng và retention phù hợp.

Các tín hiệu cần giám sát:

- Host hoặc :authority không nằm trong allowlist.
- Forwarded header xuất hiện từ nguồn không phải proxy tin cậy.
- Header identity nội bộ được gửi trực tiếp từ Internet.
- Authorization hoặc Cookie bị lặp hoặc có định dạng bất thường.
- Origin không được phép hoặc thay đổi đột ngột.
- Content-Length và Transfer-Encoding không nhất quán.
- Header vượt giới hạn hoặc có nhiều field trùng.
- Tỷ lệ request bị từ chối do parsing tăng bất thường.
- Header ảnh hưởng cache thay đổi đột ngột.

## 16. Kiểm thử bảo mật header input

Kiểm thử cần dựa trên hợp đồng endpoint và được thực hiện trong môi trường, tài sản và thời gian được phép.

Các nhóm kiểm tra:

1. **Header bắt buộc:** thiếu header, giá trị rỗng hoặc sai định dạng phải được xử lý rõ ràng.
2. **Header lặp:** kiểm tra duplicate Authorization, Host hoặc custom header đơn trị; server phải từ chối hoặc xử lý theo hợp đồng nhất quán.
3. **Case và whitespace:** xác nhận chuẩn hóa không làm thay đổi ý nghĩa hoặc bỏ qua kiểm tra.
4. **Host validation:** hostname không được phê duyệt phải bị từ chối hoặc định tuyến tới default handler an toàn.
5. **Forwarded trust:** giá trị do client gửi không được ghi đè thông tin do proxy tin cậy xác định.
6. **Authentication:** token thiếu, sai, hết hạn, sai issuer hoặc audience phải bị từ chối.
7. **CORS và CSRF:** origin ngoài allowlist không được nhận quyền đọc response có credential; thao tác thay đổi trạng thái có CSRF defense phù hợp.
8. **Content handling:** media type không hỗ trợ, body quá lớn hoặc encoding không hợp lệ phải bị từ chối an toàn.
9. **Parser consistency:** proxy và backend phải thống nhất framing và từ chối request mơ hồ.
10. **Response header safety:** dữ liệu đầu vào không thể tạo response header không hợp lệ hoặc redirect tới đích không được phép.
11. **Cache behavior:** header ảnh hưởng response phải được đưa vào cache policy phù hợp.
12. **Resource limits:** header quá lớn hoặc quá nhiều phải bị giới hạn nhất quán.

Mỗi test cần ghi endpoint, method, header liên quan, điều kiện trước, kết quả mong đợi, kết quả thực tế và bằng chứng. Tránh kiểm thử trực tiếp hệ thống ngoài phạm vi hoặc gửi request malformed có thể làm gián đoạn dịch vụ production.

## 17. Ví dụ rà soát request qua reverse proxy

Một API backend nằm sau reverse proxy. Proxy chuyển tiếp các request và thêm X-Forwarded-For, X-Forwarded-Proto cùng X-Authenticated-User. Backend dùng X-Authenticated-User để xác định người dùng và dùng X-Forwarded-Proto để tạo URL redirect.

Nếu proxy chỉ thêm các header mà không loại bỏ giá trị cùng tên do client gửi, request có thể chứa metadata giả mạo. Nếu backend có thể truy cập trực tiếp, caller có thể bỏ qua proxy và tự gửi X-Authenticated-User.

Cách gia cố:

- Proxy loại bỏ các header identity và forwarding do client cung cấp ở ranh giới Internet.
- Proxy xác minh request bằng cơ chế được thiết kế và tạo metadata nội bộ.
- Backend chỉ nhận kết nối từ proxy hoặc service mesh tin cậy.
- Kết nối proxy-to-backend được xác thực và bảo vệ bằng TLS phù hợp.
- Backend kiểm tra authorization theo user, tenant và đối tượng thay vì chỉ tin header identity.
- URL redirect dùng base URL đã cấu hình, không lấy trực tiếp từ header chưa xác minh.
- Audit log ghi nguồn tin cậy và kết quả xác minh, không ghi credential.
- Kiểm thử đường truy cập trực tiếp và đường đi qua proxy để bảo đảm cùng một chính sách được áp dụng.

## 18. Sai lầm thường gặp

- **Tin header theo tên:** header X-Internal-* vẫn có thể do client gửi.
- **Tin forwarded header từ mọi nguồn:** cho phép giả mạo IP, scheme hoặc host.
- **Dùng Host tùy ý để tạo URL:** dẫn tới host injection hoặc liên kết sai đích.
- **Coi Origin là danh tính:** CORS không thay thế authentication và authorization.
- **Ghi toàn bộ header vào log:** làm lộ token, cookie và dữ liệu cá nhân.
- **Không quy định header lặp:** proxy và backend có thể chọn giá trị khác nhau.
- **Không giới hạn kích thước:** tạo nguy cơ tiêu thụ tài nguyên hoặc lỗi parser.
- **Chỉ kiểm tra ở gateway:** backend có thể bị gọi trực tiếp hoặc nhận header qua đường khác.
- **Tin Content-Type do client khai báo:** bỏ qua việc kiểm tra nội dung thực tế.
- **Không kiểm tra cache key:** có thể trả response sai người dùng hoặc tenant.
- **Dùng parser HTTP tự viết:** tăng nguy cơ sai khác với proxy hoặc server chuẩn.
- **Không rà soát sau thay đổi proxy:** một thay đổi routing có thể làm đổi ranh giới tin cậy.

## 19. Checklist thực hành

Khi thiết kế hoặc rà soát header input, hãy kiểm tra:

- [ ] Các header ảnh hưởng tới auth, routing, tenant, cache và nghiệp vụ đã được kiểm kê chưa?
- [ ] Với mỗi header, đã xác định caller, proxy hay gateway là nguồn tạo chưa?
- [ ] Header nội bộ do client gửi có bị loại bỏ trước khi gateway thêm giá trị tin cậy không?
- [ ] Host và :authority có được kiểm tra bằng allowlist không?
- [ ] Forwarded và X-Forwarded-* chỉ được tin từ trusted proxy đã cấu hình không?
- [ ] Authorization, Cookie và credential có được xác minh và bảo vệ khỏi log không?
- [ ] Header trùng lặp, sai định dạng hoặc không được hỗ trợ có cách xử lý rõ ràng không?
- [ ] Origin/CORS và CSRF được kiểm soát theo đúng mô hình ứng dụng không?
- [ ] Content-Type, Content-Encoding, Content-Length và Transfer-Encoding được xử lý nhất quán không?
- [ ] Proxy và backend dùng parser được duy trì, cấu hình framing nhất quán không?
- [ ] Dữ liệu request không thể tạo response header hoặc redirect không an toàn không?
- [ ] Cache key và Vary phản ánh các header làm thay đổi response không?
- [ ] Có giới hạn kích thước, số lượng và thời gian đọc header ở mọi lớp không?
- [ ] Log có redaction cho token, cookie và dữ liệu nhạy cảm không?
- [ ] Có test cho duplicate, spoofing, host validation, forwarded trust và parser consistency không?
- [ ] Backend có bị truy cập vòng qua gateway hoặc proxy ngoài thiết kế không?
- [ ] Owner và tài liệu được cập nhật khi header contract hoặc topology proxy thay đổi không?

Header input là một phần quan trọng của web attack surface vì nó có thể ảnh hưởng tới danh tính, định tuyến, nội dung, cache và cách các lớp hạ tầng diễn giải request. Khi tổ chức xác định rõ nguồn tin cậy, chuẩn hóa và xác thực giá trị, đồng bộ cách parsing giữa proxy và backend, giới hạn tài nguyên và bảo vệ dữ liệu nhạy cảm trong log, các header có thể được sử dụng đúng mục đích mà không tạo ra đường giả mạo hoặc bypass kiểm soát.
