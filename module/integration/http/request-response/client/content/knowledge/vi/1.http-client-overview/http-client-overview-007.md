# Kiến thức HTTP cần biết trước khi viết client

HTTP client là thành phần chủ động gửi yêu cầu đến một dịch vụ và diễn giải phản hồi. Trong ứng dụng tích hợp, client không chỉ cần “gọi được API”: nó phải giữ đúng ngữ nghĩa HTTP, truyền dữ liệu an toàn, phát hiện lỗi và ứng xử hợp lý khi mạng không ổn định. Đây là nền tảng trước khi học cách hiện thực bằng **JDK HttpClient**, **Spring RestClient** hoặc **Spring WebClient**.

Sau bài này, bạn có thể:

- Đọc một trao đổi HTTP và xác định URI, method, header, body, status cùng ý nghĩa của chúng.
- Chọn phương thức HTTP đúng theo thao tác nghiệp vụ và phân biệt **safe**, **idempotent**, **cacheable**.
- Hiểu cách xử lý redirect, xác thực, thương lượng nội dung, cache và các nhóm lỗi HTTP.
- Nhận biết ranh giới giữa lỗi giao thức và lỗi mạng để đặt timeout, retry và giới hạn tài nguyên phù hợp.

## 1. HTTP là giao thức trao đổi yêu cầu và phản hồi

Một lần gọi API thường có chuỗi xử lý:

~~~text
Ứng dụng gọi client
    |
    v
Phân giải DNS -> mở kết nối TCP -> bắt tay TLS (với HTTPS)
    |
    v
Gửi HTTP request -> server/proxy xử lý -> nhận HTTP response
    |
    v
Kiểm tra status + header -> đọc/giải mã body -> trả kết quả hoặc lỗi
~~~

HTTP định nghĩa **ngữ nghĩa** trao đổi giữa client và server; TCP, TLS và cơ chế truyền tải bên dưới quyết định cách các byte đi qua mạng. Một API có thể trả HTTP **404** rất nhanh dù kết nối hoàn toàn bình thường; ngược lại, kết nối có thể bị ngắt trước khi client nhận được bất kỳ HTTP status nào.

HTTP về bản chất là giao thức *stateless*: mỗi request phải cung cấp đủ ngữ cảnh cần thiết để server hiểu nó. Xác thực qua cookie hoặc bearer token, phiên đăng nhập, giỏ hàng hay workflow kéo dài được xây trên HTTP chứ không biến từng kết nối thành một “phiên nghiệp vụ” có trạng thái cố định.

### Ví dụ một trao đổi HTTP

Request minh họa khi client đọc thông tin sản phẩm:

~~~http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <access-token>
X-Request-ID: req-7f31
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
ETag: "product-42-v3"
Cache-Control: private, max-age=60

{"id":42,"name":"Bàn phím","price":790000}
~~~

Các đoạn trên tập trung vào phần thông tin ứng dụng, đã lược bỏ một số header và chi tiết đóng khung bản tin. Dữ liệu HTTP/1.1 thực tế được phân cách bằng CRLF; HTTP/2 và HTTP/3 mã hóa bản tin khác đi nhưng vẫn giữ nguyên các khái niệm **method**, **URI**, **status**, **header** và **body**.

| Thành phần | Request | Response |
| --- | --- | --- |
| Dòng khởi đầu | Method và đích đến, ví dụ GET /v1/products/42 | Status, ví dụ 200 OK |
| Header | Accept, Authorization, Content-Type… | Content-Type, Cache-Control, ETag… |
| Body | Có thể có JSON, form, file, stream… | Có thể có JSON, file, stream hoặc rỗng |
| Ý nghĩa | Client muốn server thực hiện điều gì | Server xử lý đến đâu và trả về thông tin gì |

**Lưu ý:** Một HTTP response với status 400 hoặc 500 vẫn là một phản hồi HTTP hợp lệ. Lỗi **DNS**, **TLS**, **connection reset** hay **read timeout** có thể khiến client không nhận được response nào.

## 2. URI: địa chỉ chính xác của tài nguyên

Ví dụ:

~~~text
https://api.example.com:443/v1/products/42?locale=vi&include=stock#detail
\___/   \_____________/ \_/ \____________/ \____________________/ \_____/
scheme       host      port      path              query         fragment
~~~

- **Scheme**: thường là https; http truyền dữ liệu không có lớp bảo vệ TLS.
- **Host**: tên miền hoặc địa chỉ máy chủ; client thường phải phân giải DNS để kết nối.
- **Port**: có thể bỏ qua khi dùng cổng mặc định 443 cho HTTPS hoặc 80 cho HTTP.
- **Path**: định danh endpoint/tài nguyên, ví dụ /v1/products/42.
- **Query**: tham số lọc, phân trang, ngôn ngữ…, ví dụ locale=vi.
- **Fragment**: phần sau dấu # dùng ở phía ứng dụng; **không được gửi trong HTTP request target**.

### Quy tắc ghép URI an toàn

Giả sử người dùng tìm sản phẩm có từ khóa **sạc USB-C & phụ kiện**. Dấu cách, dấu & và ký tự Unicode cần được mã hóa theo đúng vị trí:

~~~text
Giá trị logic:     sạc USB-C & phụ kiện
Query đã mã hóa:   q=s%E1%BA%A1c%20USB-C%20%26%20ph%E1%BB%A5%20ki%E1%BB%87n
~~~

Hãy sử dụng **URI builder** hoặc hàm mã hóa **theo từng thành phần** (path segment, query parameter). Không nối trực tiếp input không tin cậy vào URI; cũng không percent-encode toàn bộ URI đã ghép, vì có thể biến các ký tự phân cách /, ?, & thành dữ liệu. Cần phân biệt dấu + của biểu mẫu form-urlencoded với dấu cách trong ngữ cảnh URI thông thường.

Ba điểm thực tế:

1. **Path và query có thể mang ý nghĩa khác nhau.** /products/42 thường chỉ một sản phẩm; /products?category=keyboard thường lọc một tập hợp. Đừng giả định server bỏ qua thứ tự hoặc tham số query trùng lặp.
2. **Không đặt bí mật trong URL.** Token, mật khẩu hoặc thông tin cá nhân ở query có thể xuất hiện trong log, lịch sử, công cụ giám sát và các hệ thống trung gian.
3. **Kiểm soát địa chỉ đích.** Nếu client nhận URL từ dữ liệu không tin cậy, hãy kiểm tra scheme/host/port được phép và xử lý cả redirect, phân giải DNS; đây là điểm dễ dẫn tới SSRF (server-side request forgery).

## 3. Method: mỗi yêu cầu có một ngữ nghĩa

Phương thức HTTP diễn đạt **ý định** của request. Dùng đúng method giúp client quyết định khi nào có thể cache, retry hoặc gửi điều kiện cập nhật.

| Method | Công dụng điển hình | Safe? | Idempotent theo HTTP? |
| --- | --- | --- | --- |
| **GET** | Đọc biểu diễn của tài nguyên | Có | Có |
| **HEAD** | Đọc metadata như GET, không nhận response body | Có | Có |
| **POST** | Gửi dữ liệu để server xử lý, thường tạo thao tác mới | Không | Không mặc định |
| **PUT** | Tạo/thay thế trạng thái tài nguyên tại URI đã biết | Không | Có |
| **PATCH** | Sửa một phần trạng thái tài nguyên | Không | Không mặc định |
| **DELETE** | Yêu cầu xóa tài nguyên | Không | Có |
| **OPTIONS** | Hỏi về khả năng/giao tiếp được hỗ trợ | Có | Có |

**Safe** nghĩa là client không yêu cầu thay đổi trạng thái nghiệp vụ của server. Việc server vẫn ghi access log, số liệu thống kê… không làm GET mất ngữ nghĩa safe. **Idempotent** nghĩa là gửi cùng một yêu cầu **nhiều lần** có cùng hiệu ứng mong muốn lên trạng thái server như gửi **một lần**; response của các lần gửi không bắt buộc giống nhau.

Ví dụ:

- **GET /products/42** đọc thông tin và có thể retry nếu phù hợp với điều kiện lỗi.
- **PUT /profiles/42** với cùng một representation có thể được thực hiện lại mà không tạo hai profile; lưu ý vẫn có thể có side effect bổ sung như log hay timestamp.
- **DELETE /products/42** lần đầu có thể trả 204, lần sau có thể trả 404, nhưng tài nguyên vẫn ở trạng thái “đã bị xóa”.
- **POST /orders** có thể tạo **hai đơn** nếu client gửi lại sau khi đã gửi thành công nhưng mất response. Muốn retry cần cơ chế idempotency **được API phía server cam kết**, chẳng hạn header Idempotency-Key gắn với một đơn đặt hàng logic.
- **PATCH /accounts/42** với thao tác “tăng số dư thêm 100” thường không idempotent; PATCH “đặt ngôn ngữ thành vi” có thể được thiết kế idempotent. Không suy diễn an toàn chỉ dựa trên tên method.

**Cacheable** không đồng nghĩa safe hoặc idempotent. GET và HEAD thường là ứng viên cache; POST chỉ có thể được cache trong một số điều kiện rõ ràng theo HTTP. Quyết định cache còn phụ thuộc status, header, chính sách client/server và dữ liệu nhạy cảm.

## 4. Status code: đọc kết quả trước khi đọc body

Status là tín hiệu lớp HTTP về kết quả xử lý. Các nhóm chính:

| Nhóm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **1xx** | Thông tin trung gian | 100 Continue |
| **2xx** | Request đã được xử lý thành công theo ngữ nghĩa của status | 200, 201, 202, 204, 206 |
| **3xx** | Redirect hoặc trả kết quả có điều kiện/cache | 301, 302, 303, 304, 307, 308 |
| **4xx** | Request có vấn đề hoặc không thể đáp ứng ở phía client/ngữ cảnh | 400, 401, 403, 404, 409, 412, 422, 429 |
| **5xx** | Server hoặc thành phần upstream gặp lỗi khi đáp ứng | 500, 502, 503, 504 |

### Các status thường gặp khi tích hợp

| Status | Nghĩa thực hành | Hướng xử lý phía client |
| --- | --- | --- |
| **200 OK** | Thành công; có thể chứa representation | Đọc body theo Content-Type và schema mong đợi |
| **201 Created** | Đã tạo tài nguyên | Có thể đọc URI mới từ Location |
| **202 Accepted** | Đã nhận để xử lý, **chưa khẳng định hoàn tất** | Làm theo cơ chế theo dõi job/polling của API |
| **204 No Content** | Thành công, **không có response body** | Không cố parse JSON từ body rỗng |
| **206 Partial Content** | Trả một phần dữ liệu theo yêu cầu Range | Kiểm tra Content-Range khi tải tiếp file |
| **304 Not Modified** | Representation không thay đổi theo điều kiện cache | Dùng representation đã lưu; không parse như body JSON mới |
| **400 Bad Request** | Sai cú pháp/tham số request | Sửa request |
| **401 Unauthorized** | Thiếu hoặc không hợp lệ thông tin xác thực | Xử lý luồng xác thực/token theo hợp đồng API |
| **403 Forbidden** | Đã hiểu request nhưng từ chối quyền truy cập | Kiểm tra quyền; không retry vô điều kiện |
| **404 Not Found** | Không có representation/tài nguyên đích phù hợp | Xử lý như kết quả nghiệp vụ theo ngữ cảnh |
| **409 Conflict** | Xung đột trạng thái hiện tại | Tải lại trạng thái, giải quyết xung đột nếu phù hợp |
| **412 Precondition Failed** | Điều kiện như If-Match không còn đúng | Đọc lại tài nguyên trước khi cập nhật |
| **422 Unprocessable Content** | Dữ liệu hiểu được nhưng không xử lý được về mặt ngữ nghĩa | Hiển thị/xử lý lỗi validation |
| **429 Too Many Requests** | Bị giới hạn tốc độ | Giảm tần suất, xét Retry-After, retry có giới hạn |
| **500 Internal Server Error** | Lỗi nội bộ server | Ghi nhận lỗi; chỉ retry nếu thao tác an toàn |
| **502 Bad Gateway** | Gateway nhận phản hồi lỗi từ upstream | Có thể là lỗi tạm thời |
| **503 Service Unavailable** | Server tạm không sẵn sàng | Cân nhắc Retry-After và retry có kiểm soát |
| **504 Gateway Timeout** | Gateway chờ upstream quá lâu | Không đồng nhất với client-side read timeout |

**Không tự coi mọi 2xx đều phải có JSON**, hoặc mọi 4xx/5xx đều có body đúng schema. Một response lỗi có thể là **application/problem+json** (Problem Details), HTML từ proxy hoặc body rỗng. Client cần kiểm tra status và Content-Type trước khi parse; giữ thông tin status, mã lỗi API và request ID phục vụ chẩn đoán.

HTTP 401 và 403 không có nghĩa giống nhau: 401 liên quan xác thực, thường kèm WWW-Authenticate; 403 nói server từ chối đáp ứng. Một lỗi kết nối do TLS certificate hết hạn **không có HTTP status** dù nghiệp vụ không gọi được.

## 5. Header và body: hiểu chính xác dữ liệu hai bên trao đổi

**Header** là metadata của request/response. Tên header không phân biệt chữ hoa/thường; cùng một header có thể xuất hiện nhiều giá trị tùy định nghĩa của nó. Không tự ý gộp mọi header bằng dấu phẩy, đặc biệt với Set-Cookie.

| Header | Vai trò |
| --- | --- |
| **Host** | Máy chủ đích trong HTTP/1.1; HTTP/2 dùng thông tin authority tương ứng |
| **Accept** | Kiểu representation client muốn nhận, ví dụ application/json |
| **Content-Type** | Kiểu dữ liệu **đang nằm trong body**, ví dụ application/json |
| **Accept-Language** | Ngôn ngữ ưu tiên của response |
| **Accept-Encoding** | Cơ chế nén nội dung client chấp nhận, ví dụ gzip |
| **Content-Encoding** | Cách body đã được mã hóa/nén, cần giải mã trước khi diễn giải |
| **Authorization** | Thông tin xác thực của request |
| **WWW-Authenticate** | Thách thức/xác thực do server đưa ra, thường với 401 |
| **Location** | URI tài nguyên mới hoặc đích redirect |
| **ETag**, **If-None-Match**, **If-Match** | So sánh phiên bản representation và điều kiện cập nhật |
| **Cache-Control**, **Vary** | Chính sách cache và các request header chi phối representation |
| **Retry-After** | Gợi ý thời gian chờ khi server yêu cầu trì hoãn |
| **traceparent**, **X-Request-ID** | Dữ liệu truy vết/tương quan request (tùy hệ thống) |

Phân biệt hai header thường gây nhầm:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Accept: application/json
Content-Type: application/json; charset=utf-8
Authorization: Bearer <access-token>

{"sku":"KB-01","quantity":2}
~~~

- **Content-Type: application/json** mô tả JSON mà client **gửi lên**.
- **Accept: application/json** yêu cầu server ưu tiên **trả về** JSON.
- **Body** có thể là JSON, XML, multipart/form-data, application/x-www-form-urlencoded, binary hoặc luồng dữ liệu. Chỉ parse JSON khi status, body và Content-Type phù hợp hợp đồng API.
- Với JSON, UTF-8 là lựa chọn tương thích phổ biến; đừng giả định mọi nội dung kiểu text đều có cùng charset nếu API không xác nhận.

### Độ dài và truyền tải body

Trong HTTP/1.1, **Content-Length** thể hiện độ dài body theo byte; **Transfer-Encoding: chunked** cho phép chuyển nội dung theo từng khối khi chưa biết trước tổng độ dài. Không tự thiết lập xung đột Content-Length và Transfer-Encoding. HTTP/2 dùng các frame để chuyển payload và không sử dụng chunked kiểu HTTP/1.1; HTTP/3 cũng có cách đóng khung riêng.

Khi tải file hoặc streaming API, client cần tránh đọc toàn bộ dữ liệu lớn vào RAM. Đặt giới hạn kích thước, xử lý stream và giải nén thận trọng; body nén rất nhỏ vẫn có thể nở ra lớn sau giải nén. Khi gửi multipart, thư viện sẽ tạo boundary thích hợp; không đặt thủ công Content-Type thiếu boundary.

## 6. Redirect: thay đổi đích đến có thể thay đổi ý nghĩa request

Redirect cho biết client cần tìm resource hoặc tiếp tục thao tác ở URI khác qua header **Location**. Đừng bật theo redirect vô hạn mà chưa biết hành vi thư viện.

| Status | Ý nghĩa | Ảnh hưởng method khi client chuyển hướng |
| --- | --- | --- |
| **301 Moved Permanently** | URI chuyển lâu dài | Lịch sử tương thích khiến POST đôi khi bị đổi thành GET |
| **302 Found** | URI chuyển tạm thời | POST đôi khi bị đổi thành GET |
| **303 See Other** | Xem kết quả ở URI khác | Thường chuyển thành GET |
| **307 Temporary Redirect** | Redirect tạm thời | Giữ nguyên method và body |
| **308 Permanent Redirect** | Redirect lâu dài | Giữ nguyên method và body |

Ví dụ: **POST /payments** nhận **307** và Location trỏ sang host khác. Một client tự động gửi tiếp cùng body và Authorization có thể tạo rủi ro bảo mật hoặc lặp giao dịch nếu cấu hình sai. Cần giới hạn số lần redirect; kiểm tra scheme, host và chính sách forward credential; cân nhắc cấm chuyển sang HTTP không mã hóa. Với request không idempotent, chỉ theo redirect khi hợp đồng API cho phép.

**304 Not Modified** thuộc nhóm 3xx nhưng không phải chỉ thị chuyển request sang URL khác; đó là kết quả của cơ chế cache có điều kiện.

## 7. Cache và điều kiện cập nhật

Cache giúp giảm độ trễ, số request và tải lên server, nhưng có nguy cơ trả dữ liệu cũ hoặc làm lộ dữ liệu giữa người dùng nếu cấu hình sai.

### Đọc có điều kiện với ETag

~~~text
Lần 1:
GET /v1/products/42
<- 200 OK, ETag: "v3", body: {...}

Lần 2:
GET /v1/products/42
If-None-Match: "v3"
<- 304 Not Modified, không có representation mới
~~~

Client có thể dùng dữ liệu cache hợp lệ ở lần 2. Header **Cache-Control** (ví dụ max-age, no-cache, no-store, private) mô tả cách kiểm soát cache; **Vary** cho biết representation còn phụ thuộc các request header như Accept-Language. **no-cache** yêu cầu xác thực lại trước khi tái sử dụng cache; **no-store** yêu cầu không lưu response theo các cơ chế cache HTTP. Với dữ liệu cá nhân, cần tôn trọng phân vùng theo người dùng và chỉ thị cache từ server.

### Ghi có điều kiện để tránh mất cập nhật

~~~text
GET /v1/profiles/42
<- 200 OK, ETag: "rev-8"

PUT /v1/profiles/42
If-Match: "rev-8"
Content-Type: application/json

{"displayName":"An"}

<- 200/204 nếu thành công; 412 nếu phiên bản đã thay đổi
~~~

If-Match là điều kiện dựa trên phiên bản: client phải xử lý **412** bằng quy trình giải quyết xung đột phù hợp, thay vì lặp lại PUT vô điều kiện và ghi đè dữ liệu mới của người khác.

## 8. HTTPS, xác thực và bảo vệ dữ liệu

**HTTPS = HTTP qua TLS**. TLS giúp bảo mật dữ liệu khi truyền, xác thực máy chủ thông qua certificate và phát hiện sửa đổi dữ liệu trên đường truyền. Client sản xuất cần kiểm tra hostname và chuỗi tin cậy của chứng thư; không dùng chế độ “trust all certificates” để chữa lỗi TLS.

Một số hình thức xác thực phổ biến:

- **Bearer token**: gửi trong header Authorization; token bị lộ có thể được dùng như một quyền truy cập, nên phải bảo vệ cả trong log và telemetry.
- **Basic**: mã hóa Base64 thông tin tài khoản chứ không mã hóa bí mật; chỉ dùng qua TLS và khi phù hợp hợp đồng API.
- **Cookie/session**: HTTP client cần hiểu phạm vi cookie, SameSite/Secure/HttpOnly tùy ứng dụng; không tự chuyển cookie giữa các dịch vụ tùy tiện.
- **mTLS**: hai phía có thể xác thực bằng certificate khi tích hợp nội bộ hoặc đối tác yêu cầu.

Đừng đưa token vào query string hoặc log nguyên vẹn header Authorization, Set-Cookie và request/response body chứa dữ liệu nhạy cảm. Khi client được cấp URL động, phải bảo vệ trước SSRF và redirect đến địa chỉ mạng nội bộ không được phép. Khi làm việc với proxy, xác thực proxy (ví dụ 407 Proxy Authentication Required) là luồng riêng với xác thực server.

## 9. Kết nối và phiên bản HTTP ảnh hưởng hiệu năng

| Khía cạnh | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Nền truyền tải phổ biến | TCP, có thể kết hợp TLS | TCP + TLS trong triển khai web thông thường | QUIC trên UDP, tích hợp TLS |
| Cơ chế nhiều request | Có thể tái sử dụng kết nối; đồng thời thường cần nhiều kết nối | Multiplex nhiều stream trên một kết nối | Multiplex stream trong QUIC |
| Khuôn dạng | Dòng văn bản và body | Frame nhị phân | Frame trên QUIC |
| Ngữ nghĩa API | GET, POST, header, status… | Giữ nguyên | Giữ nguyên |

Tái sử dụng kết nối qua **connection pool** giảm chi phí DNS/TCP/TLS, nhưng mọi kết nối đều có thể hỏng khi server đóng idle connection, mạng đổi tuyến hoặc proxy ngắt phiên. Cần quản lý tài nguyên, không tạo một HTTP client mới cho mỗi request nếu thư viện hướng tới tái sử dụng lâu dài. Với response body dạng stream, tiêu thụ hoặc đóng stream đúng cách để giải phóng kết nối.

Không đánh đồng một kết nối TLS với một giao dịch nghiệp vụ. HTTP/2 và HTTP/3 cho phép nhiều request đồng thời; việc một request mất response không nói chắc server đã hay chưa thực hiện thao tác đó. Giới hạn song song phù hợp với SLA, giới hạn kết nối, rate limit và khả năng chịu tải của phía server.

## 10. Timeout: phải biết đang chờ ở giai đoạn nào

Một lời gọi có thể chậm tại nhiều giai đoạn:

~~~text
DNS lookup | TCP connect | TLS handshake | gửi request |
chờ headers | đọc body | parse response
                   \____________________/
                   có thể bị ngắt giữa chừng
~~~

Các thư viện có thể cung cấp những loại timeout khác nhau:

| Timeout / giới hạn | Bảo vệ điều gì? | Ví dụ tình huống |
| --- | --- | --- |
| **Connect timeout** | Thời gian thiết lập kết nối đến server | IP không phản hồi bắt tay TCP |
| **Read/response timeout** | Thời gian chờ dữ liệu/phản hồi theo định nghĩa thư viện | Server nhận request nhưng không trả header hoặc ngừng gửi body |
| **Request/overall deadline** | Ngân sách thời gian tối đa cho thao tác logic | Hệ thống gọi API không được vượt quá SLA |
| **Pool acquisition timeout** | Thời gian chờ có kết nối rảnh trong pool | Quá nhiều request đồng thời |

Tên và phạm vi thực tế **khác nhau giữa JDK HttpClient, RestClient và WebClient**. Chẳng hạn JDK HttpClient có **HttpClient.Builder.connectTimeout** và **HttpRequest.Builder.timeout**, nhưng không nên mặc định mọi giai đoạn và mọi BodyHandler đều được bảo vệ bởi cùng một loại timeout. Với WebClient, cấu hình timeout có thể thuộc HTTP connector/transport.

Một **deadline tổng** cần bao trùm số lần thử, thời gian chờ giữa các lần retry và thời gian xử lý cần thiết. Nếu API phía trên chỉ còn 1 giây cho toàn bộ tác vụ, không nên khởi động ba lần thử mỗi lần 5 giây. Cũng cần phân biệt:

- **HTTP 408/504**: đã nhận HTTP response mang status.
- **Socket timeout / request timeout**: lỗi phía client khi chờ; có thể không có status.
- **Connection refused / DNS failure / TLS error**: lỗi thiết lập hoặc bảo vệ kết nối, không nhất thiết do server ứng dụng xử lý.

## 11. Retry: chỉ có ích khi vừa an toàn vừa có giới hạn

Retry nghĩa là gửi lại yêu cầu sau lỗi tạm thời, nhưng một timeout không chứng minh server chưa thực hiện request. Đây là khác biệt đặc biệt nguy hiểm với POST tạo đơn, thanh toán hoặc gửi thông báo.

Quyết định retry nên kiểm tra **cả ba yếu tố**:

1. **Ngữ nghĩa thao tác**: có idempotent theo HTTP hay có idempotency key/cơ chế chống trùng do API bảo đảm không?
2. **Loại lỗi**: reset kết nối, timeout, 408, 429, 502, 503, 504 có thể là tạm thời; 400, 401, 403, 404, lỗi validation, TLS certificate không tin cậy thường cần sửa nguyên nhân trước.
3. **Ngân sách**: còn đủ deadline, số lượt thử và giới hạn tải không? Có thể replay body/stream an toàn không?

Một chính sách tham khảo cho thao tác **GET idempotent**:

~~~text
Lần thử đầu -> lỗi tạm thời
Chờ ngẫu nhiên trong khoảng 0..200 ms
Lần thử 2 -> lỗi tạm thời
Chờ ngẫu nhiên trong khoảng 0..400 ms
Lần thử 3 -> thành công hoặc trả lỗi
~~~

Đây là ví dụ **exponential backoff với jitter**, không phải thời gian cố định cho mọi dịch vụ. Cần giới hạn số lần thử, tổng deadline, số kết nối đồng thời; ưu tiên hợp đồng dịch vụ và **Retry-After** nếu có. Retry-After có thể là **số giây** hoặc **ngày giờ HTTP**. Không retry lập tức hàng loạt request cùng lúc vì dễ gây thêm áp lực lên dịch vụ đang lỗi.

Với POST /orders, hãy phân biệt:

- **Server trả 400**: sửa payload; retry nguyên request không giải quyết lỗi.
- **Server trả 503 trước khi xử lý, và API bảo đảm an toàn**: có thể retry theo hợp đồng.
- **Mất kết nối sau khi gửi body**: không biết đơn đã được tạo chưa. Cần idempotency key được server hỗ trợ hoặc API tra cứu trạng thái đơn bằng mã nghiệp vụ để hòa giải trước khi gửi lại.

**Không phải mọi lỗi 5xx đều nên được retry**, và retry không thay thế cho circuit breaker, rate limiting, bulkhead hay giám sát. Những cơ chế này là phần thiết kế độ tin cậy phía ứng dụng, dựa trên việc hiểu đúng trạng thái HTTP và lỗi vận chuyển.

## 12. Ví dụ JDK HttpClient: quan sát HTTP đúng thứ tự

Ví dụ Java dưới đây thực hiện một GET đơn giản, cấu hình connect timeout và request timeout, tắt tự động redirect để ứng dụng quyết định cách xử lý. URL là ví dụ minh họa; để chạy thật cần thay bằng endpoint có tồn tại.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ProductClientExample {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/products/42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
            );
            int status = response.statusCode();
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");

            if (status == 200 && contentType.startsWith("application/json")) {
                // Chỉ parse JSON sau khi kiểm tra status và Content-Type.
                System.out.println(response.body());
            } else if (status == 204) {
                System.out.println("Thành công, không có body.");
            } else {
                System.err.println("HTTP status: " + status);
            }
        } catch (HttpTimeoutException e) {
            System.err.println("Hết thời gian chờ: " + e.getMessage());
        } catch (IOException e) {
            System.err.println("Lỗi I/O khi gọi HTTP: " + e.getMessage());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Tác vụ đã bị ngắt.");
        }
    }
}
~~~

Ví dụ này cố tình **chưa tự động retry**: để retry đúng còn cần biết nghiệp vụ, hợp đồng API, deadline và chính sách giới hạn tải. Trong ứng dụng thực, dùng JSON parser với schema và validation rõ ràng; kiểm soát kích thước body; không in nguyên body hoặc exception chứa dữ liệu nhạy cảm lên log. Tùy thư viện, nên tái sử dụng client và đóng đúng tài nguyên response dạng stream.

Khi chuyển sang **Spring RestClient** hoặc **WebClient**, các nguyên tắc giữ nguyên: xác định method và URI, thiết lập header phù hợp, phân loại status so với lỗi kết nối, cấu hình timeout, chỉ retry khi an toàn và đo lường request. API cụ thể và cấu hình transport có thể khác nhau.

## 13. Quan sát và kiểm thử các tình huống mạng bất thường

Để biết client thực sự có đáng tin cậy hay không, nên đo ít nhất: **method**, **host/route đã chuẩn hóa**, **status**, **thời lượng**, **số lần retry**, **timeout**, **loại ngoại lệ** và **request/trace ID**. Tránh ghi access token, cookie, số thẻ hay toàn bộ URI chứa query nhạy cảm. Header traceparent theo chuẩn truy vết phân tán hoặc request ID do hệ thống quy định giúp nối log giữa nhiều dịch vụ.

Một bộ tình huống kiểm thử có ý nghĩa:

| Tình huống mô phỏng | Điều cần xác minh |
| --- | --- |
| 200 với JSON hợp lệ | Decode đúng charset và parse đúng schema |
| 204 hoặc 304 với body rỗng | Không cố parse JSON |
| 400/422 với body lỗi, hoặc 500 trả HTML | Không làm mất status; xử lý lỗi không phụ thuộc JSON thành công |
| 301/302/307/308 sang host khác | Redirect có giới hạn, method/body và Authorization được kiểm soát |
| 429 kèm Retry-After | Tôn trọng gợi ý chờ, không vượt deadline, không làm tăng tải bất thường |
| 503 hoặc reset kết nối giữa chừng | Chỉ retry thao tác phù hợp, với backoff và giới hạn |
| Server nhận POST rồi cắt kết nối trước response | Không tạo giao dịch trùng; có cơ chế hòa giải hoặc idempotency key |
| DNS lỗi, kết nối bị từ chối, TLS certificate sai | Phân biệt lỗi transport với HTTP status |
| Server gửi chậm hoặc body cực lớn | Timeout và giới hạn bộ nhớ hoạt động |
| Cache cũ / ETag thay đổi | 304 dùng bản lưu, 412 ngăn ghi đè thay đổi mới |

Có thể sử dụng mock HTTP server hoặc proxy mô phỏng lỗi mạng trong kiểm thử tích hợp. Không chỉ kiểm tra response 200: nhiều lỗi thực tế nằm ở giai đoạn **chưa có HTTP response** hoặc xảy ra **sau khi server đã nhận request**.

## 14. Checklist trước khi triển khai một HTTP client

1. **Hợp đồng endpoint:** URI nào, method nào, tham số nào, media type/schema nào, status nào có thể xuất hiện?
2. **An toàn đầu vào:** mã hóa path/query đúng thành phần; chỉ cho phép host/scheme mong đợi; bảo vệ khỏi SSRF và redirect không mong muốn.
3. **Xác thực và TLS:** có token/cookie/certificate không, vòng đời credential ra sao, log có được che dữ liệu nhạy cảm không?
4. **Xử lý response:** phân biệt 2xx, 3xx, 4xx, 5xx; kiểm tra body rỗng, Content-Type, charset, body lớn và lỗi parse.
5. **Tính nhất quán:** thao tác có idempotent không; cần ETag/If-Match hoặc idempotency key được server hỗ trợ không?
6. **Giới hạn tài nguyên:** kết nối tái sử dụng, mức song song, timeout từng giai đoạn, deadline tổng và cách đóng stream đã rõ chưa?
7. **Chính sách lỗi:** lỗi nào retry được, bao nhiêu lần, backoff/jitter thế nào, có đọc Retry-After và tôn trọng rate limit không?
8. **Quan sát/kiểm thử:** có request ID, metrics, log an toàn và test lỗi DNS/TLS/timeout/redirect/ngắt kết nối chưa?

### Tự kiểm tra

1. Client gửi POST tạo đơn rồi gặp read timeout. Có thể kết luận đơn chưa tạo và gửi lại ngay không? Vì sao?
2. Một GET nhận **304 Not Modified**. Client nên lấy nội dung JSON ở đâu?
3. Server trả **204 No Content** nhưng mã client luôn gọi JSON parser. Lỗi thiết kế nằm ở đâu?
4. Vì sao **PUT** được xem là idempotent dù hai lần PUT liên tiếp có thể trả status khác nhau?
5. Ứng dụng có deadline 2 giây; chính sách retry ba lần, mỗi lần request timeout 5 giây, có hợp lý không?

**Đáp án gợi ý:** (1) Không, vì server có thể đã nhận và xử lý; cần cơ chế chống trùng/hòa giải. (2) Từ representation đã cache hợp lệ. (3) Giả định mọi phản hồi thành công đều có body JSON. (4) Idempotency xét hiệu ứng mong muốn lên trạng thái, không buộc response giống nhau. (5) Không, chính sách cần nằm trong deadline tổng.

### Tài liệu chuẩn để tra cứu

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method, status, header, điều kiện request, redirect.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache, freshness, revalidation.
- [RFC 3986 — Uniform Resource Identifier](https://www.rfc-editor.org/rfc/rfc3986): thành phần URI và percent-encoding.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): định dạng thông báo lỗi có cấu trúc.

Nắm các nguyên tắc này trước khi chọn API thư viện sẽ giúp HTTP client tuân thủ hợp đồng dịch vụ, bảo vệ dữ liệu và xử lý nhất quán cả khi mạng hoạt động bình thường lẫn khi xảy ra sự cố.
