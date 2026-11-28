# REST endpoint

REST API thường được tổ chức quanh các tài nguyên như người dùng, đơn hàng, hóa đơn, hồ sơ hoặc thiết bị. Client truy cập tài nguyên thông qua các URI và sử dụng HTTP method để đọc hoặc thay đổi trạng thái. Mỗi tổ hợp host, path, method, phiên bản API và quyền truy cập tạo nên một bề mặt tương tác cần được kiểm kê.

**REST endpoint** là điểm cuối HTTP mà client sử dụng để tương tác với tài nguyên hoặc chức năng của một dịch vụ theo cách thiết kế REST. Endpoint thường được mô tả bằng hostname, path, method, tham số, schema request/response và cơ chế bảo mật. Một route có thể hỗ trợ nhiều method; mỗi method có hành vi, dữ liệu và yêu cầu quyền riêng.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, kiểm kê REST endpoint giúp xác định API nào đang được công bố, ai có thể gọi, tài nguyên và thuộc tính nào có thể truy cập, các dịch vụ nào được gọi tiếp và kiểm soát nào đang bảo vệ luồng đó. Mục tiêu là phát hiện điểm vào bị bỏ sót, quyền vượt quá nhu cầu, dữ liệu bị lộ và những đường kết nối có thể làm tăng tác động khi endpoint bị lạm dụng.

## 1. REST endpoint là gì?

REST (Representational State Transfer) là phong cách kiến trúc dùng các tài nguyên, representation và giao diện thống nhất để xây dựng hệ thống phân tán. Trong HTTP, tài nguyên thường được định danh bằng URI; client dùng method để thể hiện hành động và trao đổi representation, phổ biến là JSON.

Ví dụ:

~~~~http
GET /api/v1/orders/ord-1042 HTTP/1.1
Host: api.shop.example.test
Accept: application/json
Authorization: Bearer <access-token>
~~~~

Request trên truy cập tài nguyên đơn hàng có định danh ord-1042. Hostname xác định dịch vụ; path xác định tài nguyên; method GET thể hiện ý định đọc; header Accept cho biết loại representation client mong muốn; Authorization mang thông tin xác thực.

Một endpoint cần được hiểu trong ngữ cảnh đầy đủ:

- **Host/base URL:** nơi API được cung cấp, ví dụ hostname public, internal hoặc partner.
- **Path:** đường dẫn định danh tài nguyên hoặc collection.
- **Method:** hành động HTTP được hỗ trợ.
- **Version:** phiên bản API hoặc hợp đồng tương thích.
- **Parameters:** path, query, header và body parameters.
- **Request/response schema:** cấu trúc, kiểu dữ liệu, giới hạn và trường có thể xuất hiện.
- **Authentication:** cách xác định client hoặc người dùng.
- **Authorization:** tài nguyên, thao tác và thuộc tính mà danh tính được phép sử dụng.
- **Dependencies:** gateway, service, queue, database và nhà cung cấp được gọi trong quá trình xử lý.

Chỉ ghi một URL trong inventory là chưa đủ. Cùng một URI có thể có GET và DELETE với tác động khác nhau; cùng một method có thể trả dữ liệu khác nhau tùy danh tính, tenant hoặc trạng thái tài nguyên.

## 2. Tổ chức endpoint theo tài nguyên

Thiết kế REST thường dùng danh từ để đặt tên tài nguyên và biểu diễn quan hệ giữa chúng. Ví dụ:

| URI mẫu | Tài nguyên | Mục đích thường gặp |
|---|---|---|
| /api/v1/users | Collection người dùng | Liệt kê hoặc tạo người dùng theo quyền |
| /api/v1/users/{userId} | Một người dùng | Đọc, cập nhật hoặc xóa người dùng cụ thể |
| /api/v1/orders | Collection đơn hàng | Tìm kiếm, liệt kê hoặc tạo đơn |
| /api/v1/orders/{orderId} | Một đơn hàng | Đọc hoặc thay đổi đơn theo trạng thái |
| /api/v1/orders/{orderId}/items | Các dòng hàng của đơn | Truy cập thành phần thuộc đơn hàng |
| /api/v1/invoices/{invoiceId} | Hóa đơn | Đọc hóa đơn theo quyền và phạm vi dữ liệu |

Path parameter như {orderId} là định danh tài nguyên, không phải bằng chứng rằng caller có quyền truy cập tài nguyên đó. Server phải kiểm tra quyền trên đối tượng được yêu cầu sau khi xác thực danh tính.

### Collection và resource

Collection là tập hợp tài nguyên, thường được dùng để tìm kiếm hoặc tạo mới. Resource là một đối tượng cụ thể. Quyền trên collection không tự động đồng nghĩa với quyền trên mọi resource bên trong collection.

Ví dụ, người dùng có thể được phép GET /orders để xem các đơn của mình. Server cần áp dụng bộ lọc quyền ở phía máy chủ để kết quả chỉ chứa đơn thuộc tài khoản hoặc tenant được phép. Nếu client truyền userId hoặc tenantId tùy ý trong query, server không được tin giá trị đó như bằng chứng phân quyền.

### Sub-resource và hành động nghiệp vụ

Sub-resource biểu diễn quan hệ giữa tài nguyên, chẳng hạn /orders/{orderId}/items. Một số hành động nghiệp vụ không tự nhiên là thao tác CRUD thuần túy, như hoàn tiền, phê duyệt hoặc gửi lại hóa đơn. Có thể mô hình hóa chúng thành resource hoặc action endpoint rõ ràng, nhưng cần mô tả chính xác quyền, trạng thái và tác động.

Không nên tạo endpoint hành động chung có quyền quá rộng, chẳng hạn một route cho phép truyền tên thao tác tùy ý rồi thực thi trên tài nguyên. Mỗi thao tác quan trọng cần có hợp đồng, quyền và điều kiện nghiệp vụ được xác định.

## 3. Các thành phần của một REST endpoint

Một inventory hữu ích cần ghi lại nhiều hơn method và path:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Host và base path | Endpoint nằm trên hostname nào, thuộc môi trường nào? |
| Path và resource | Tài nguyên nào được định danh? |
| Method | Endpoint đọc, tạo, thay thế, cập nhật hay xóa? |
| Path parameter | ID nào được truyền trong URI và server xác minh quyền ra sao? |
| Query parameter | Có lọc, sắp xếp, phân trang hoặc mở rộng dữ liệu không? |
| Header | Có version, content type, correlation ID, conditional request hoặc thông tin xác thực nào? |
| Request body | Client có thể gửi trường nào, kích thước và định dạng ra sao? |
| Response | Trả về trường nào, status code nào và dữ liệu có nhạy cảm không? |
| Authentication | Client được nhận diện bằng session, token, mTLS hay cơ chế khác? |
| Authorization | Quyền được kiểm tra theo chức năng, đối tượng, tenant và thuộc tính thế nào? |
| Dependencies | Endpoint gọi service, queue, database hoặc nhà cung cấp nào? |
| Controls | Validation, rate limit, logging, gateway policy và giám sát nào đang áp dụng? |

### Path, query và header parameters

Path parameter thường chọn tài nguyên cụ thể, ví dụ /users/{userId}. Query parameter thường điều khiển cách tìm kiếm hoặc biểu diễn kết quả, ví dụ ?status=pending&page=2. Header có thể mang thông tin xác thực, content negotiation, caching hoặc tracing.

Mỗi tham số cần được kiểm tra kiểu dữ liệu, độ dài, giá trị cho phép, cách chuẩn hóa và tác động khi kết hợp. Đặc biệt, tham số chọn tenant, user, role hoặc trạng thái không được tin cậy chỉ vì client đã đăng nhập.

### Request body và response schema

Request body cần có schema rõ ràng: trường bắt buộc, kiểu dữ liệu, giới hạn kích thước, enum, định dạng và quan hệ giữa các trường. Response schema cũng cần được giới hạn để không vô tình trả thêm thuộc tính nội bộ như password hash, secret, token, cờ quản trị hoặc metadata không dành cho client.

Chỉ cho phép những trường mà chức năng cần nhận hoặc trả về. Không tự động bind toàn bộ JSON request vào object nội bộ nếu điều đó có thể cho phép client sửa trường nhạy cảm.

## 4. HTTP method và hành vi endpoint

REST API sử dụng HTTP method để thể hiện hành động. Một số method phổ biến:

| Method | Cách dùng thường gặp | Điểm cần kiểm soát |
|---|---|---|
| GET | Đọc resource hoặc collection | Quyền đọc, lọc theo tenant, dữ liệu trả về và cache |
| HEAD | Lấy metadata tương tự GET | Không tiết lộ metadata của resource ngoài quyền |
| POST | Tạo resource hoặc gửi yêu cầu xử lý | Xác thực, quyền tạo, validation, chống lặp và rate limit |
| PUT | Thay thế trạng thái resource | Quyền ghi, phạm vi thay thế và kiểm tra dữ liệu |
| PATCH | Cập nhật một phần resource | Quyền theo từng trường và loại patch được hỗ trợ |
| DELETE | Xóa hoặc yêu cầu xóa resource | Quyền xóa, trạng thái nghiệp vụ, phụ thuộc và audit |
| OPTIONS | Công bố tùy chọn giao tiếp hoặc xử lý CORS preflight | Cấu hình Allow/CORS và thông tin được tiết lộ |

Method là một phần của danh tính endpoint. GET /users/{id} và DELETE /users/{id} không phải cùng một quyền. Một API specification có thể khai báo method nhưng gateway hoặc backend thực tế có cấu hình khác; cần đối chiếu cả các lớp.

Không dùng GET hoặc HEAD để thực hiện thay đổi trạng thái nghiệp vụ. Các thao tác tạo, sửa hoặc xóa cần dùng method và cơ chế bảo vệ phù hợp. Với POST có thể được gửi lại sau timeout, hãy thiết kế idempotency cho giao dịch quan trọng.

## 5. Xác thực API

Authentication xác định client hoặc người dùng đang gọi API. Một số mô hình thường gặp:

- **Session/cookie:** thường dùng với ứng dụng web; cần quản lý phiên, cookie flags và bảo vệ CSRF.
- **Bearer token:** client gửi access token trong Authorization header; server kiểm tra chữ ký hoặc introspection, issuer, audience, thời hạn và scope.
- **API key:** nhận diện ứng dụng hoặc tích hợp; cần giới hạn quyền, bảo vệ khi lưu và xoay vòng. API key đơn lẻ không nên được xem như xác thực người dùng có đặc quyền.
- **Mutual TLS (mTLS):** hai phía xác thực chứng thư trong kết nối TLS, thường dùng giữa dịch vụ hoặc đối tác.
- **Workload identity:** danh tính được cấp cho workload để gọi dịch vụ khác, thường gắn với nền tảng và quyền ngắn hạn.

Không nên đặt token, API key hoặc secret trong URL query vì URL có thể xuất hiện trong log, browser history, analytics hoặc referrer. Ưu tiên header hoặc cơ chế được giao thức và nền tảng hỗ trợ.

### Kiểm tra token

Với JWT hoặc token tương tự, xác minh đầy đủ các thuộc tính cần thiết như chữ ký, issuer, audience, expiration, not-before và thuật toán được phép. Không tin các claim do client tự cung cấp nếu chúng không được xác thực bởi nguồn phát hành đáng tin cậy.

Token hợp lệ chỉ chứng minh một danh tính hoặc quyền hạn nhất định. Nó không tự động cấp quyền truy cập mọi object hoặc mọi thao tác. Authorization phải được thực thi riêng ở endpoint và trên tài nguyên cụ thể.

## 6. Phân quyền: chức năng, đối tượng và thuộc tính

Authorization quyết định danh tính đã xác thực được phép thực hiện hành động nào trên tài nguyên nào. Với REST API, cần kiểm tra ít nhất ba lớp:

### 6.1. Function-level authorization

Kiểm tra caller có quyền sử dụng chức năng hoặc thao tác hay không. Ví dụ, chỉ nhân viên hỗ trợ được phép xem màn hình quản trị; chỉ vai trò tài chính được phép tạo yêu cầu hoàn tiền.

Không dựa vào việc endpoint khó đoán, ẩn khỏi giao diện hoặc không có trong tài liệu công khai để bảo vệ chức năng. Server phải kiểm tra quyền ở mỗi request.

### 6.2. Object-level authorization

Kiểm tra caller có quyền trên đúng đối tượng được định danh hay không. Đây là điểm quan trọng với path như /orders/{orderId} hoặc /documents/{documentId}.

Nếu người dùng A thay ID trong request để truy cập đơn của người dùng B, server phải từ chối dù token của A hợp lệ. Lỗi thiếu kiểm tra này thường được gọi là Broken Object Level Authorization (BOLA), trước đây thường liên hệ với IDOR.

Không dựa vào ID khó đoán để thay thế kiểm soát quyền. UUID hoặc ID dài có thể giảm khả năng đoán, nhưng vẫn không chứng minh caller có quyền.

### 6.3. Property-level authorization

Kiểm tra caller được đọc hoặc sửa những thuộc tính nào của resource. Một người dùng có thể được phép cập nhật địa chỉ giao hàng nhưng không được sửa role, ownerId, balance, isAdmin hoặc paymentStatus.

Rủi ro có thể xảy ra khi:

- API trả toàn bộ object nội bộ thay vì response DTO được giới hạn.
- Server tự động bind mọi trường trong request body.
- Client có thể gửi thêm trường không xuất hiện trên giao diện.
- Một endpoint dùng cùng schema cho cả người dùng thường và quản trị.

Hãy định nghĩa allowlist trường đọc và ghi theo vai trò, chức năng và trạng thái tài nguyên. Kiểm tra quyền thuộc tính ở server trước khi lưu hoặc trả dữ liệu.

### Ma trận quyền mẫu

| Vai trò | Đọc đơn hàng | Tạo đơn | Sửa địa chỉ | Hoàn tiền |
|---|---|---|---|---|
| Khách hàng | Đơn của mình | Được phép theo nghiệp vụ | Đơn của mình khi còn trạng thái cho phép | Không |
| Hỗ trợ | Theo phạm vi ticket | Không hoặc theo quy trình riêng | Theo nhiệm vụ và phê duyệt | Không |
| Tài chính | Theo phạm vi nghiệp vụ | Không | Không | Theo hạn mức và phê duyệt |
| Service identity | Chỉ dữ liệu cần cho workload | Theo luồng được giao | Chỉ trường được cấp | Chỉ khi được thiết kế rõ |

Ma trận chỉ là ví dụ. Quyền thực tế phải phản ánh nghiệp vụ, phân tách nhiệm vụ và chính sách dữ liệu của tổ chức.

## 7. Kiểm tra dữ liệu đầu vào và đầu ra

REST endpoint thường nhận dữ liệu từ client hoặc hệ thống bên ngoài. Dữ liệu phải được xem là không đáng tin cậy cho tới khi được xác thực và kiểm tra.

### Đầu vào

- Kiểm tra schema, kiểu, độ dài, định dạng và tập giá trị cho phép.
- Giới hạn request body, số phần tử, độ sâu JSON và kích thước file.
- Chuẩn hóa dữ liệu trước khi so sánh hoặc sử dụng.
- Kiểm tra quan hệ giữa các trường và trạng thái nghiệp vụ.
- Dùng truy vấn tham số hóa khi truy cập cơ sở dữ liệu.
- Không ghép trực tiếp dữ liệu client vào câu lệnh, đường dẫn file hoặc truy vấn hệ thống.
- Xử lý an toàn URL do client cung cấp để tránh endpoint trở thành proxy tới đích không được phép.

### Đầu ra

- Chỉ trả các trường cần thiết cho caller.
- Áp dụng lọc theo tenant và quyền trước khi serialize response.
- Không trả secret, token, mật khẩu, hash xác thực hoặc cấu hình nội bộ.
- Dùng status code và error response nhất quán, không để lộ stack trace.
- Kiểm soát cache cho dữ liệu riêng tư và response có chứa thông tin nhạy cảm.
- Đảm bảo log không lưu request/response body nhạy cảm nếu không có nhu cầu và kiểm soát phù hợp.

### Content-Type và parser

Chỉ chấp nhận Content-Type cần thiết cho endpoint. Xác minh dữ liệu thực tế khớp định dạng khai báo; không chỉ dựa vào tên file hoặc header do client gửi. Cấu hình parser an toàn, giới hạn kích thước và tránh bật tính năng xử lý không cần thiết.

Với JSON, cần giới hạn độ sâu và số lượng phần tử. Với XML hoặc định dạng có tham chiếu ngoài, tắt tính năng không cần thiết có thể dẫn tới truy cập file hoặc tài nguyên mạng ngoài ý muốn. Với upload, cần kiểm tra loại file, nội dung, lưu trữ riêng và quy trình quét phù hợp.

## 8. Query, pagination, filtering và sorting

Các endpoint collection thường cho phép lọc, sắp xếp và phân trang. Đây là chức năng hữu ích nhưng có thể làm tăng khả năng truy cập dữ liệu và tải hệ thống.

Các điểm cần rà soát:

- Mặc định giới hạn page size và áp dụng maximum page size.
- Chỉ cho phép filter field và sort key nằm trong allowlist.
- Kiểm tra quyền trước khi áp dụng filter để tránh truy vấn dữ liệu của tenant khác.
- Không để client truyền trực tiếp tên cột hoặc biểu thức truy vấn vào database.
- Giới hạn độ phức tạp, số filter, số trường mở rộng và thời gian xử lý.
- Dùng cursor hoặc pagination ổn định cho collection lớn khi phù hợp.
- Tránh response vô tình tiết lộ tổng số bản ghi hoặc sự tồn tại của tài nguyên ngoài quyền.

Ví dụ, GET /api/v1/orders?tenantId=other-tenant không được phép trả dữ liệu tenant khác chỉ vì client truyền một tenant ID hợp lệ về mặt cú pháp. Phạm vi dữ liệu phải được xác định từ danh tính và quyền đã xác thực.

## 9. Versioning, lỗi và hợp đồng API

API versioning giúp quản lý thay đổi có tính tương thích. Phiên bản có thể được thể hiện trong path, header hoặc cơ chế khác. Inventory cần ghi rõ version và endpoint cũ còn hoạt động đến khi nào.

Khi thêm version:

- Xác định hành vi, schema, method và quyền có thay đổi không.
- Không mặc định rằng phiên bản mới kế thừa đầy đủ kiểm soát của phiên bản cũ.
- Theo dõi endpoint deprecated và client còn sử dụng.
- Có kế hoạch ngừng phiên bản, thông báo và kiểm tra phụ thuộc.
- Xác minh rằng route cũ không còn là đường vòng bỏ qua kiểm soát mới.

### Error handling

Response lỗi nên đủ hữu ích cho client nhưng không tiết lộ chi tiết nội bộ. Không trả stack trace, truy vấn SQL, đường dẫn hệ thống, token, secret hoặc cấu trúc hạ tầng. Dùng mã lỗi ổn định và correlation/request ID để đội vận hành tra cứu log phía server.

Một số status code thường gặp:

| Status | Ý nghĩa thường dùng | Điểm cần lưu ý |
|---|---|---|
| 200 OK | Request thành công | Response vẫn phải tuân theo quyền và schema |
| 201 Created | Tạo tài nguyên thành công | Location và representation không được lộ dữ liệu ngoài quyền |
| 202 Accepted | Đã nhận yêu cầu xử lý bất đồng bộ | Theo dõi trạng thái job và quyền đọc kết quả |
| 204 No Content | Thành công, không có response body | Không gửi body ngoài hợp đồng |
| 400 Bad Request | Request không hợp lệ | Không tiết lộ chi tiết parser hoặc nội bộ |
| 401 Unauthorized | Thiếu hoặc không hợp lệ thông tin xác thực | Phân biệt với lỗi phân quyền theo thiết kế |
| 403 Forbidden | Đã hiểu request nhưng không cho phép thao tác | Cân nhắc không tiết lộ sự tồn tại của tài nguyên |
| 404 Not Found | Không tìm thấy tài nguyên hoặc che giấu sự tồn tại | Cần nhất quán để tránh dò dữ liệu |
| 405 Method Not Allowed | Method không được hỗ trợ cho tài nguyên | Allow cần phản ánh chính sách thực tế |
| 409 Conflict | Xung đột trạng thái hoặc điều kiện | Không tiết lộ dữ liệu của đối tượng khác |
| 413 Content Too Large | Request body vượt giới hạn | Áp dụng giới hạn ở gateway và ứng dụng |
| 415 Unsupported Media Type | Content-Type không được hỗ trợ | Chỉ chấp nhận định dạng cần thiết |
| 429 Too Many Requests | Vượt giới hạn request | Có thể kèm Retry-After theo chính sách |
| 500 Internal Server Error | Lỗi xử lý phía server | Không đưa chi tiết stack trace ra client |

## 10. Rate limit, quota và idempotency

REST API có thể bị lạm dụng qua số lượng request lớn, request tốn tài nguyên hoặc thao tác lặp. Rate limit và quota cần được thiết kế theo rủi ro và loại endpoint.

- Giới hạn theo danh tính, tenant, API key hoặc nguồn phù hợp.
- Dùng mức giới hạn riêng cho đăng nhập, tìm kiếm, export, gửi OTP, tạo giao dịch và endpoint tốn tài nguyên.
- Kết hợp giới hạn tốc độ với quota theo thời gian, concurrency và kích thước request.
- Có cơ chế trả 429 và hướng dẫn retry phù hợp.
- Theo dõi mẫu lưu lượng bất thường và điều chỉnh giới hạn theo hành vi hợp lệ.
- Không chỉ dựa vào IP vì nhiều người dùng có thể dùng chung NAT hoặc attacker có thể thay đổi nguồn.

Với thao tác quan trọng qua POST, có thể dùng idempotency key. Server cần lưu quan hệ giữa key, caller, endpoint và kết quả xử lý trong một khoảng thời gian phù hợp. Cùng một key không được dùng để thực hiện một giao dịch khác hoặc truy cập kết quả của caller khác.

## 11. Liên kết endpoint với gateway, service và dữ liệu

REST endpoint thường nằm sau CDN, WAF, API gateway hoặc reverse proxy. Sau đó request có thể đi qua nhiều service, queue và kho dữ liệu. Để hiểu attack surface, cần vẽ đường đi từ caller tới tài nguyên và theo cả các kết nối đi ra.

Với mỗi endpoint, xác định:

1. Caller là người dùng, ứng dụng, đối tác hay workload?
2. Request đi qua DNS, CDN, WAF, gateway hoặc proxy nào?
3. Gateway có xác thực, giới hạn method, rate limit hoặc biến đổi header không?
4. Backend nào xử lý và trên host/workload nào?
5. Danh tính dịch vụ sử dụng có quyền gì?
6. Dữ liệu được đọc, ghi hoặc gửi tới dịch vụ nào?
7. Ranh giới tin cậy nào được vượt qua?
8. Log và trace nào cho phép nối request qua các thành phần?

~~~~mermaid
flowchart LR
    C["Client / đối tác"] --> W["CDN / WAF"]
    W --> G["API Gateway"]
    G --> R["REST endpoint"]
    R --> S["Application service"]
    S --> I["Service identity"]
    I --> D["Database"]
    I --> Q["Queue / worker"]
    Q --> O["Object storage"]
    classDef external fill:#fff4e5,stroke:#b7791f,color:#553300
    classDef internal fill:#eaf2ff,stroke:#4776b8,color:#16365c
    class C external
    class W,G,R,S,I,D,Q,O internal
~~~~

Sơ đồ chỉ minh họa một luồng phổ biến. Trong hệ thống thực tế, cần thay bằng thành phần và quan hệ đã xác minh. Không giả định rằng gateway là lớp duy nhất có thể tiếp cận backend; cần kiểm tra có đường nội bộ hoặc địa chỉ upstream cho phép bỏ qua policy hay không.

## 12. Xây dựng REST endpoint inventory

Một bản ghi endpoint có thể gồm các trường:

| Trường | Ví dụ nội dung |
|---|---|
| Endpoint ID | API-ORD-014 |
| Service | Order API |
| Environment | Production |
| Base URL/path | https://api.example.test/api/v1/orders/{orderId} |
| Method | GET |
| Resource/action | Đọc chi tiết đơn hàng |
| Exposure | Internet-facing qua API gateway |
| Authentication | Access token |
| Authorization | Chủ sở hữu đơn hoặc vai trò hỗ trợ có phạm vi |
| Input | Path parameter orderId |
| Output | Trường đơn hàng được phép đọc |
| Data classification | Dữ liệu giao dịch và thông tin khách hàng |
| Dependencies | Order service, database |
| Controls | Object-level authorization, schema validation, rate limit, audit |
| Owner | Nhóm Order Platform |
| Evidence | OpenAPI, gateway config, test record và timestamp |
| Lifecycle | Active, deprecated hoặc retired |

### Nguồn khám phá

- OpenAPI/Swagger và API catalog để lấy route, method, schema và security scheme.
- Source code/framework routing để phát hiện route được khai báo.
- API gateway, WAF, reverse proxy và service mesh để xem route và lưu lượng thực tế.
- Cloud inventory và cấu hình mạng để liên kết endpoint với load balancer, host và workload.
- IAM, SSO và secrets management để hiểu danh tính và quyền.
- Application log, trace và audit log để kiểm chứng hoạt động.
- Tài liệu tích hợp và cấu hình tenant để nhận diện API đối tác.

Đối chiếu endpoint được khai báo với endpoint runtime. Route có trong OpenAPI có thể chưa triển khai; route xuất hiện trong runtime có thể chưa được tài liệu hóa. Cả hai trường hợp đều cần trạng thái và owner rõ ràng.

## 13. Rà soát và kiểm thử REST endpoint có kiểm soát

Trước khi kiểm thử, xác định hostname, route, method, môi trường, nguồn kiểm tra, tài khoản và dữ liệu thử được phép. Với endpoint của nhà cung cấp, cần có phạm vi và ủy quyền phù hợp. Không mở rộng sang hệ thống hoặc tenant ngoài phạm vi.

Các bước thường dùng:

1. Đối chiếu route và method với API specification.
2. Kiểm tra authentication bằng tài khoản thử được cấp.
3. Kiểm tra function-level authorization theo vai trò.
4. Kiểm tra object-level authorization bằng các đối tượng thử thuộc phạm vi.
5. Kiểm tra property-level authorization cho trường nhạy cảm.
6. Kiểm tra schema validation, Content-Type, kích thước và lỗi.
7. Xác minh pagination, filter, sort và giới hạn tài nguyên.
8. Kiểm tra rate limit và idempotency trong môi trường phù hợp.
9. Đối chiếu log, trace và audit event để xác nhận request được xử lý đúng.
10. Ghi bằng chứng, giới hạn và trạng thái khắc phục.

Ví dụ request đọc tới endpoint thử nghiệm đã được cấp quyền:

~~~~bash
curl --request GET \
  --header "Accept: application/json" \
  --header "Authorization: Bearer <test-access-token>" \
  "https://api.test.example.test/api/v1/orders/ord-test-1042"
~~~~

Chỉ sử dụng hostname, token và mã tài nguyên thử đã được cấp cho môi trường kiểm thử. Không đưa token thật vào shell history, tài liệu hoặc log chia sẻ.

Với các thao tác làm thay đổi dữ liệu như POST, PUT, PATCH hoặc DELETE, dùng staging hoặc môi trường kiểm thử và dữ liệu giả lập. Không gửi request thay đổi tới production chỉ để xác nhận endpoint có phản hồi hay không.

## 14. Các lỗi REST API thường gặp và cách giảm rủi ro

| Tình huống | Rủi ro | Biện pháp |
|---|---|---|
| Thiếu object-level authorization | Người dùng truy cập dữ liệu của người khác | Kiểm tra quyền trên từng object ở server |
| Function-level authorization yếu | Người dùng thường gọi chức năng quản trị | Kiểm tra vai trò và quyền trên từng operation |
| Mass assignment | Client sửa trường nội bộ như role hoặc owner | Dùng DTO và allowlist trường ghi |
| Excessive data exposure | Response trả quá nhiều thuộc tính | Dùng response schema theo vai trò và mục đích |
| Token không kiểm tra audience/issuer/expiry | Token được chấp nhận sai ngữ cảnh | Xác minh đầy đủ claim và chữ ký |
| Filter/pagination không giới hạn | Lộ dữ liệu hoặc tiêu hao tài nguyên | Áp dụng quyền, allowlist và giới hạn kích thước |
| Rate limit không phù hợp | Brute force, scraping hoặc DoS logic | Giới hạn theo danh tính, tenant và mức độ tốn tài nguyên |
| Error response chi tiết | Lộ stack trace, query hoặc cấu hình | Dùng lỗi chung và correlation ID |
| API cũ còn hoạt động | Đường vòng bỏ qua kiểm soát mới | Theo dõi version, deprecation và tắt endpoint cũ |
| Gateway và backend khác policy | Có thể truy cập upstream hoặc method ngoài dự kiến | Đồng bộ policy và chặn đường truy cập trực tiếp |
| URL chứa token hoặc secret | Bí mật xuất hiện trong log và history | Dùng header hoặc cơ chế xác thực phù hợp |
| SSRF qua URL do client cung cấp | Server gọi tới tài nguyên nội bộ hoặc đích không mong muốn | Allowlist đích, kiểm soát DNS/redirect và giới hạn egress |

Không phải mọi bất thường đều là lỗ hổng đã xác nhận. Cần tái hiện trong phạm vi cho phép, xác định điều kiện, tác động, dữ liệu và bằng chứng trước khi phân loại.

## 15. Quản lý vòng đời và thay đổi API

REST endpoint cần được theo dõi từ lúc thiết kế tới khi ngừng sử dụng:

| Giai đoạn | Việc cần làm |
|---|---|
| Thiết kế | Xác định resource, method, schema, authentication, authorization và dữ liệu |
| Review | Đánh giá route mới, quyền, trường nhạy cảm, rate limit và dependency |
| Triển khai | Cập nhật API catalog, gateway route, owner và inventory |
| Vận hành | Theo dõi request, lỗi, quyền, lưu lượng và thay đổi cấu hình |
| Thay đổi | Đánh giá schema, method, version, quyền và tương thích client |
| Deprecation | Xác định client còn dùng, thông báo và thời hạn ngừng |
| Thu hồi | Tắt route, thu hồi credential và xác minh không còn đường truy cập |

Gắn cập nhật inventory với pull request, API design review, CI/CD và change management. Mọi thay đổi mở thêm method, trường dữ liệu, scope hoặc hostname cần được đánh giá trước khi đưa vào production.

Khi ngừng API, kiểm tra cả route ở gateway, backend, DNS, certificate, API key, OAuth client, webhook và tài liệu tích hợp. Chỉ đánh dấu retired khi đã xác minh endpoint không còn hoạt động và các quyền hoặc bí mật liên quan đã được thu hồi.

## 16. Ví dụ áp dụng: rà soát API đơn hàng

Một hệ thống thương mại điện tử có REST API cho khách hàng, hỗ trợ và bộ phận tài chính. Inventory cũ chỉ liệt kê /api/v1/orders và ghi “Order API”. Khi rà soát sâu, nhóm tách theo method và tài nguyên:

| Endpoint | Caller | Hành động | Kiểm soát cần xác minh |
|---|---|---|---|
| GET /api/v1/orders | Khách hàng | Liệt kê đơn | Lọc theo owner/tenant ở server, page size |
| POST /api/v1/orders | Khách hàng | Tạo đơn | Validation giá/sản phẩm, idempotency |
| GET /api/v1/orders/{id} | Khách hàng, hỗ trợ | Xem đơn | Object-level authorization |
| PATCH /api/v1/orders/{id} | Khách hàng | Sửa địa chỉ | Allowlist trường, trạng thái đơn |
| POST /api/v1/orders/{id}/refunds | Tài chính | Tạo yêu cầu hoàn tiền | Role, hạn mức, phê duyệt, audit |

Khi đối chiếu OpenAPI với backend, nhóm phát hiện response GET trả cả trường nội bộ riskScore và PATCH chấp nhận paymentStatus dù nghiệp vụ không cho khách hàng sửa trường này. Nhóm cũng xác nhận filter customerId có thể được truyền từ client nhưng chưa được ràng buộc với danh tính.

Nhóm cập nhật response DTO để bỏ trường nội bộ, giới hạn trường PATCH, áp dụng bộ lọc theo owner ở server và kiểm tra quyền theo từng đơn hàng. Kiểm thử được thực hiện trong staging bằng tài khoản và dữ liệu giả lập. Sau khi sửa, nhóm xác minh người dùng không thể đọc đơn khác, không thể thay đổi trạng thái thanh toán và response chỉ chứa dữ liệu được phép. Inventory ghi lại từng endpoint, quyền, owner, bằng chứng và ngày xác minh.

Ví dụ này cho thấy việc kiểm kê ở mức path là quá thô. Phân tích theo resource, method, object, property và caller mới giúp hiểu chính xác hành động mà API đang mở ra.

## 17. Danh sách tự kiểm tra

Trước khi kết thúc một lượt rà soát REST endpoint, hãy kiểm tra:

1. Inventory đã ghi host, path, method, version và môi trường cho từng endpoint chưa?
2. Resource, collection, sub-resource và hành động nghiệp vụ đã được mô tả rõ chưa?
3. Path, query, header, request body và response schema đã được giới hạn chưa?
4. Authentication kiểm tra đúng issuer, audience, thời hạn và nguồn danh tính chưa?
5. Function-level, object-level và property-level authorization được thực thi ở server chưa?
6. Dữ liệu trả về có giới hạn theo caller, tenant và mục đích không?
7. Pagination, filter, sorting, request size và rate limit có giới hạn không?
8. Gateway, proxy và backend có cùng hiểu route, method và policy không?
9. Endpoint có được liên kết với host, workload, danh tính, dữ liệu và dependency không?
10. API version cũ, endpoint thử nghiệm và route không dùng có trạng thái vòng đời rõ ràng không?
11. Kiểm thử có phạm vi, tài khoản, dữ liệu và bằng chứng phù hợp không?
12. Thay đổi API có owner, review, change record và cập nhật inventory không?

Nếu chưa thể trả lời, hãy ghi rõ endpoint, trường thông tin còn thiếu, nguồn cần xác minh và người chịu trách nhiệm. Một REST endpoint inventory hữu ích phải cho thấy ai có thể thực hiện hành động nào trên tài nguyên nào, dữ liệu đi đâu và những kiểm soát nào giới hạn tác động khi endpoint bị lạm dụng.
