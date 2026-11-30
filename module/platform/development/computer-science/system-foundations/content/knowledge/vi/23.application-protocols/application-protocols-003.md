# HTTP: yêu cầu, phản hồi, phương thức, mã trạng thái và header

Khi trình duyệt tải một trang web hoặc ứng dụng gửi dữ liệu tới API, hai phía cần thống nhất cách biểu diễn yêu cầu và kết quả. **HTTP (Hypertext Transfer Protocol)** là giao thức tầng ứng dụng định nghĩa cách client gửi request và server trả response. HTTP quy định cấu trúc thông điệp, phương thức, mã trạng thái và các trường header để hai phía hiểu tài nguyên nào đang được yêu cầu, dữ liệu được biểu diễn ra sao và kết quả xử lý là gì.

HTTP được dùng cho trang web, API, tải tệp, dịch vụ phân tán và nhiều giao tiếp giữa các thành phần phần mềm. Giao thức có ngữ nghĩa request/response và về cơ bản là stateless: mỗi request được hiểu theo thông điệp của nó; nếu ứng dụng cần duy trì phiên người dùng, nó thường dùng cookie, token hoặc cơ chế trạng thái ở tầng ứng dụng.

Bài này thuộc chương **Giao thức ứng dụng** trong lộ trình nền tảng hệ thống máy tính. Người học sẽ đọc được một HTTP request/response, chọn method phù hợp, diễn giải status code, hiểu các header phổ biến và phân biệt cách HTTP/1.1, HTTP/2, HTTP/3 truyền thông điệp.

## 1. Client, server và vòng đời request/response

Trong mô hình cơ bản:

- **Client** khởi tạo request, ví dụ trình duyệt, ứng dụng di động hoặc một dịch vụ gọi API.
- **Server** nhận request, định tuyến tới tài nguyên hoặc logic xử lý rồi tạo response.
- **Resource** là tài nguyên được định danh bằng URI, thường gồm scheme, host, port và path.
- **HTTP message** là thông điệp request hoặc response được truyền giữa hai phía.

Một chu trình đơn giản:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server
    C->>S: HTTP request
    S->>S: Phân tích method, target, headers và body
    S->>S: Xác thực, xử lý logic và truy cập dữ liệu
    S-->>C: HTTP response
    C->>C: Đọc status, headers và body
~~~

HTTP định nghĩa cách trao đổi thông điệp. Nó không bắt buộc server phải dùng ngôn ngữ lập trình, cơ sở dữ liệu hay kiến trúc nội bộ cụ thể nào. Một server có thể trả nội dung tĩnh, gọi một dịch vụ khác hoặc thực hiện nhiều bước xử lý trước khi tạo response.

## 2. Cấu trúc một HTTP request

Trong HTTP/1.1, request thường có cấu trúc văn bản như sau:

~~~http
GET /products?id=42 HTTP/1.1
Host: shop.example.com
Accept: application/json
User-Agent: ExampleClient/1.0

~~~

Các thành phần:

1. **Request line:** gồm method, request-target và HTTP version, phân tách bằng dấu cách.
2. **Header fields:** cung cấp thông tin về request, nội dung mong muốn, xác thực, cache hoặc điều kiện xử lý.
3. **Dòng trống:** kết thúc phần header.
4. **Message body:** dữ liệu gửi kèm nếu request có nội dung.

Request line trong ví dụ có:

- Method: GET.
- Request-target: /products?id=42.
- Version: HTTP/1.1.

Header Host xác định tên host đích trong HTTP/1.1, đặc biệt quan trọng khi nhiều website dùng chung một địa chỉ IP. Query string id=42 là một phần của request-target và thường được ứng dụng dùng để chọn tài nguyên hoặc tham số.

Không phải request nào cũng có body. GET thường dùng để lấy dữ liệu và không có request content theo ngữ nghĩa thông thường. POST thường gửi dữ liệu cần server xử lý. Một số method khác cũng có thể mang body theo định nghĩa hoặc thỏa thuận ứng dụng.

## 3. Cấu trúc một HTTP response

HTTP/1.1 response có status line, header fields, dòng trống và body tùy trường hợp:

~~~http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 10:00:00 GMT
Content-Type: application/json; charset=utf-8
Content-Length: 27
Cache-Control: no-store

{"id":42,"name":"Keyboard"}
~~~

Các thành phần:

- **Status line:** gồm HTTP version, status code và reason phrase.
- **Response headers:** mô tả nội dung, cache, server, cookie hoặc thông tin điều khiển.
- **Dòng trống:** phân cách header và body.
- **Response body:** dữ liệu trả về, nếu response có nội dung.

Status code 200 cho biết request đã được xử lý thành công. Content-Type mô tả kiểu nội dung trong body; Content-Length cho biết số byte của message content trong HTTP/1.1 khi trường này được dùng. Cache-Control: no-store yêu cầu cache không lưu response theo chỉ thị này.

Reason phrase như OK giúp con người đọc log dễ hơn. Ứng dụng nên dựa vào status code và header được định nghĩa, không nên phân tích reason phrase để quyết định logic vì HTTP/2 và HTTP/3 không truyền reason phrase như HTTP/1.1.

## 4. Request-target và URI

Một request có thể dùng các dạng request-target khác nhau tùy loại giao dịch:

- **Origin-form:** path và query, ví dụ /items/42?view=full. Đây là dạng thường gặp khi client kết nối trực tiếp tới origin server.
- **Absolute-form:** URI đầy đủ, ví dụ http://example.com/items. Client thường dùng dạng này khi gửi request tới HTTP proxy.
- **Authority-form:** host và port, ví dụ example.com:443, dùng với CONNECT để yêu cầu tạo tunnel.
- **Asterisk-form:** dấu *, thường dùng với OPTIONS để hỏi khả năng của server ở phạm vi server.

Trong HTTP/1.1, Host là header bắt buộc đối với request thông thường. Với HTTP/2 và HTTP/3, thông tin tương ứng thường được biểu diễn bằng pseudo-header :authority; cấu trúc thông điệp không còn là dòng request văn bản như HTTP/1.1.

## 5. Các phương thức HTTP phổ biến

Method cho biết loại hành động client muốn thực hiện trên tài nguyên. Method không tự quyết định cách server triển khai bên trong; server cần tuân theo ngữ nghĩa chuẩn của method.

| Method | Mục đích thường gặp | Có thể có request body? | Tính chất ngữ nghĩa |
|---|---|---|---|
| GET | Lấy biểu diễn của tài nguyên | Không có ngữ nghĩa nội dung request được định nghĩa chung | Safe, idempotent |
| HEAD | Lấy header tương tự GET nhưng không trả response body | Không có ngữ nghĩa nội dung request được định nghĩa chung | Safe, idempotent |
| POST | Gửi dữ liệu để server xử lý hoặc tạo hành động | Có | Không mặc nhiên idempotent |
| PUT | Tạo hoặc thay thế trạng thái tài nguyên tại URI đích | Có | Idempotent |
| PATCH | Áp dụng thay đổi một phần lên tài nguyên | Có | Không mặc nhiên idempotent |
| DELETE | Xóa hoặc loại bỏ liên kết tới tài nguyên theo ngữ nghĩa server | Có thể, nhưng nội dung không có ngữ nghĩa chung | Idempotent |
| OPTIONS | Hỏi khả năng giao tiếp hoặc method được hỗ trợ | Thường không cần | Safe, idempotent |
| CONNECT | Thiết lập tunnel tới đích | Không dùng như body thông thường | Có ngữ nghĩa riêng |
| TRACE | Chẩn đoán đường đi của request qua trung gian | Không cần | Safe, idempotent; thường bị vô hiệu hóa vì lý do bảo mật |

### Safe và idempotent

Hai khái niệm này quan trọng khi thiết kế API và retry:

- **Safe method:** client không yêu cầu server thay đổi trạng thái tài nguyên. GET và HEAD là ví dụ. Server vẫn có thể ghi log hoặc cập nhật số liệu vận hành; điều đó không làm method mất tính safe theo ngữ nghĩa HTTP.
- **Idempotent method:** gửi cùng một request một hoặc nhiều lần có cùng hiệu ứng dự kiến trên trạng thái tài nguyên như gửi một lần. PUT và DELETE là các ví dụ chuẩn.

Idempotent không có nghĩa mọi response phải giống hệt nhau. Ví dụ, DELETE lần đầu có thể trả 204, lần sau trả 404, nhưng trạng thái cuối của tài nguyên vẫn là đã bị xóa.

POST thường không idempotent: gửi hai lần có thể tạo hai đơn hàng. PATCH cũng không mặc nhiên idempotent; tính chất phụ thuộc định dạng và thao tác patch. Client không nên tự động retry một request không idempotent sau khi mất kết nối nếu không có cơ chế bảo đảm như idempotency key ở tầng ứng dụng.

## 6. Ví dụ sử dụng method trong API

Giả sử API quản lý tài nguyên /users/42:

~~~http
GET /users/42 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Lấy thông tin người dùng.

~~~http
POST /users HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"name":"An","email":"an@example.com"}
~~~

Gửi dữ liệu để tạo người dùng mới; server có thể trả 201 Created cùng Location trỏ tới tài nguyên vừa tạo.

~~~http
PUT /users/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"name":"An Nguyen","email":"an@example.com"}
~~~

Thay thế biểu diễn tài nguyên tại URI /users/42 theo hợp đồng API.

~~~http
PATCH /users/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"name":"An Nguyen"}
~~~

Thay đổi một phần tài nguyên theo định dạng patch được API hỗ trợ. PATCH không có một định dạng body duy nhất cho mọi API; Content-Type phải xác định định dạng patch.

~~~http
DELETE /users/42 HTTP/1.1
Host: api.example.com
~~~

Yêu cầu xóa tài nguyên. Server có thể trả 204 No Content hoặc một response khác phù hợp với kết quả.

Ví dụ là thông điệp HTTP/1.1 tối giản. Trong ứng dụng thực tế, request có thể cần Authorization, cookie, CSRF token, header điều kiện hoặc các trường khác.

## 7. Nhóm mã trạng thái HTTP

Status code là số ba chữ số cho biết kết quả xử lý request. Chữ số đầu tiên xác định nhóm:

| Nhóm | Ý nghĩa | Cách hiểu |
|---|---|---|
| 1xx | Informational | Request đang được tiếp tục hoặc giao thức đang chuyển trạng thái |
| 2xx | Successful | Request đã được nhận, hiểu và xử lý thành công theo mã cụ thể |
| 3xx | Redirection | Client cần hoặc có thể thực hiện hành động tiếp theo để hoàn tất |
| 4xx | Client error | Request có vấn đề hoặc không được phép thực hiện trong ngữ cảnh hiện tại |
| 5xx | Server error | Server hoặc gateway không thể hoàn tất request hợp lệ |

Không nên chỉ nhìn chữ số đầu tiên mà bỏ qua mã cụ thể. 200, 201 và 204 đều thuộc 2xx nhưng có ý nghĩa khác nhau; 301, 302, 307 và 308 cũng khác nhau về tính lâu dài và việc giữ method khi redirect.

### Một số mã 1xx và 2xx thường gặp

| Mã | Tên | Ý nghĩa |
|---:|---|---|
| 100 | Continue | Client có thể tiếp tục gửi phần request còn lại |
| 101 | Switching Protocols | Server đồng ý chuyển giao thức theo cơ chế Upgrade |
| 200 | OK | Request thành công |
| 201 | Created | Một hoặc nhiều tài nguyên đã được tạo; thường kèm Location nếu phù hợp |
| 202 | Accepted | Request được chấp nhận để xử lý, nhưng xử lý có thể chưa hoàn tất |
| 204 | No Content | Thành công nhưng không có response content |
| 206 | Partial Content | Trả về một phần biểu diễn, thường do range request |

202 không có nghĩa công việc đã hoàn tất; client có thể cần kiểm tra trạng thái xử lý qua một tài nguyên hoặc cơ chế khác.

### Một số mã 3xx thường gặp

| Mã | Tên | Ý nghĩa |
|---:|---|---|
| 301 | Moved Permanently | Tài nguyên đã chuyển vĩnh viễn tới URI khác |
| 302 | Found | Tài nguyên tạm thời được phục vụ ở URI khác |
| 303 | See Other | Client nên truy cập URI khác bằng GET hoặc HEAD |
| 304 | Not Modified | Biểu diễn không thay đổi theo điều kiện cache; dùng lại bản cache |
| 307 | Temporary Redirect | Chuyển hướng tạm thời và giữ method/body |
| 308 | Permanent Redirect | Chuyển hướng vĩnh viễn và giữ method/body |

Điểm khác biệt quan trọng: 307 và 308 yêu cầu giữ method khi redirect; 301/302 có lịch sử triển khai cho phép một số client đổi POST thành GET. 303 chỉ dẫn client lấy tài nguyên đích bằng GET hoặc HEAD. 304 được dùng trong conditional request và không mang body response thông thường.

### Một số mã 4xx thường gặp

| Mã | Tên | Ý nghĩa |
|---:|---|---|
| 400 | Bad Request | Request sai cú pháp hoặc không hợp lệ |
| 401 | Unauthorized | Thiếu hoặc không có thông tin xác thực hợp lệ; thường kèm WWW-Authenticate |
| 403 | Forbidden | Server hiểu request nhưng từ chối thực hiện |
| 404 | Not Found | Không tìm thấy biểu diễn/tài nguyên phù hợp hoặc server không muốn tiết lộ sự tồn tại |
| 405 | Method Not Allowed | Method không được hỗ trợ cho tài nguyên; thường kèm Allow |
| 409 | Conflict | Request xung đột với trạng thái hiện tại của tài nguyên |
| 410 | Gone | Tài nguyên không còn tồn tại và trạng thái này có thể được xem là lâu dài |
| 412 | Precondition Failed | Điều kiện trong request header không được thỏa mãn |
| 413 | Content Too Large | Nội dung request lớn hơn giới hạn server chấp nhận |
| 415 | Unsupported Media Type | Kiểu nội dung request không được hỗ trợ |
| 422 | Unprocessable Content | Nội dung được hiểu nhưng không thể xử lý theo ngữ nghĩa |
| 429 | Too Many Requests | Client gửi quá nhiều request trong một khoảng thời gian |

401 và 403 không giống nhau: 401 liên quan xác thực (*authentication*), còn 403 là từ chối quyền hoặc chính sách truy cập (*authorization*). Trong thực tế, server có thể dùng 404 để không tiết lộ một tài nguyên tồn tại nhưng người gọi không được phép biết.

### Một số mã 5xx thường gặp

| Mã | Tên | Ý nghĩa |
|---:|---|---|
| 500 | Internal Server Error | Lỗi chung trong quá trình xử lý phía server |
| 501 | Not Implemented | Server không hỗ trợ chức năng cần thiết để đáp ứng request |
| 502 | Bad Gateway | Gateway/proxy nhận phản hồi không hợp lệ từ upstream |
| 503 | Service Unavailable | Server tạm thời không thể xử lý, ví dụ quá tải hoặc bảo trì |
| 504 | Gateway Timeout | Gateway/proxy không nhận được phản hồi upstream đúng hạn |

503 có thể đi cùng Retry-After để gợi ý thời điểm client thử lại. Retry vẫn phải có backoff, giới hạn số lần và xét tính idempotent của thao tác.

## 8. Header là gì?

**Header field** là trường metadata trong HTTP message. Mỗi trường có tên và giá trị; tên header không phân biệt chữ hoa/chữ thường. Nhiều header có thể xuất hiện trong một thông điệp. Một số trường cho phép nhiều giá trị, một số trường có quy tắc kết hợp riêng.

Trong HTTP/1.1, header thường được biểu diễn dưới dạng văn bản:

~~~http
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
Accept: application/json
~~~

Header giúp client và server trao đổi thông tin về nội dung, xác thực, cache, điều kiện, định tuyến và các tùy chọn giao thức mà không phải nhúng tất cả vào body.

### Header trong request

| Header | Mục đích |
|---|---|
| Host | Tên host đích trong HTTP/1.1 |
| User-Agent | Mô tả client hoặc phần mềm gửi request |
| Accept | Các kiểu media mà client có thể nhận |
| Accept-Language | Ngôn ngữ ưu tiên |
| Accept-Encoding | Các dạng mã hóa nội dung client hỗ trợ |
| Authorization | Thông tin xác thực theo scheme được chọn |
| Cookie | Gửi cookie đã được lưu cho origin phù hợp |
| Content-Type | Kiểu dữ liệu trong request body |
| Content-Length | Độ dài message content theo byte khi được dùng |
| If-None-Match | Điều kiện dựa trên ETag, thường phục vụ cache validation |
| If-Modified-Since | Điều kiện dựa trên thời điểm sửa đổi |
| Origin | Origin khởi tạo request, thường liên quan chính sách CORS của trình duyệt |

### Header trong response

| Header | Mục đích |
|---|---|
| Date | Thời điểm tạo response theo định dạng HTTP-date |
| Server | Thông tin phần mềm server; có thể được lược bỏ |
| Content-Type | Kiểu media của response body |
| Content-Length | Độ dài message content theo byte khi được dùng |
| Content-Encoding | Mã hóa nội dung, ví dụ gzip hoặc br |
| Cache-Control | Chỉ thị lưu cache và tái sử dụng |
| ETag | Validator định danh phiên bản biểu diễn |
| Last-Modified | Thời điểm sửa đổi gần nhất |
| Location | URI đích trong redirect hoặc vị trí tài nguyên mới tạo |
| Set-Cookie | Yêu cầu client lưu hoặc cập nhật cookie |
| Vary | Chỉ định request header nào ảnh hưởng tới biến thể response |
| Allow | Các method được hỗ trợ cho tài nguyên |
| WWW-Authenticate | Thử thách xác thực mà server yêu cầu |
| Retry-After | Gợi ý thời gian chờ trước khi thử lại |

Không phải header nào cũng bắt buộc. Một số header có ý nghĩa chỉ trong một ngữ cảnh cụ thể; ví dụ Location thường quan trọng với 3xx hoặc 201, còn Allow hữu ích với 405.

## 9. Content-Type, Content-Encoding và Content-Length

Ba header này thường bị nhầm:

- **Content-Type** mô tả kiểu media của nội dung, ví dụ application/json, text/html hoặc image/png.
- **Content-Encoding** mô tả phép mã hóa nội dung được áp dụng, ví dụ gzip hoặc br. Client cần giải mã trước khi diễn giải nội dung theo Content-Type.
- **Content-Length** biểu diễn độ dài message content theo byte trong các trường hợp giao thức sử dụng trường này.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 128

...128 byte dữ liệu đã nén...
~~~

Content-Length trong ví dụ là số byte của nội dung đã được mã hóa gzip, không phải độ dài JSON sau giải nén. Ví dụ này chỉ minh họa ý nghĩa trường; body thực tế phải là dữ liệu gzip hợp lệ.

Trong HTTP/1.1, độ dài message content có thể được xác định bằng Content-Length hoặc cơ chế framing như Transfer-Encoding: chunked. Theo quy tắc gửi thông điệp, sender không được gửi cả Content-Length và Transfer-Encoding trong cùng một message. Nếu một receiver nhận cả hai, việc diễn giải không nhất quán giữa proxy và server có thể tạo lỗ hổng request smuggling; hệ thống nên xử lý trường hợp này như thông điệp đáng ngờ theo chính sách giao thức và đóng kết nối khi cần. HTTP/2 và HTTP/3 dùng framing riêng, không dùng Transfer-Encoding: chunked.

## 10. Cache HTTP và conditional request

HTTP hỗ trợ cache để giảm độ trễ, tiết kiệm băng thông và giảm tải server. Cache có thể nằm trong trình duyệt, proxy hoặc CDN. Cache-Control điều khiển khả năng lưu và tái sử dụng response.

Một số chỉ thị thường gặp:

- **max-age=N:** response có thể được xem là fresh trong N giây kể từ thời điểm phù hợp theo quy tắc cache.
- **no-store:** cache không được lưu response.
- **no-cache:** cache có thể lưu nhưng phải xác thực lại trước khi tái sử dụng trong ngữ cảnh áp dụng.
- **public:** cho phép shared cache lưu response nếu các điều kiện khác được đáp ứng.
- **private:** response dành cho cache riêng của người dùng, không được shared cache lưu theo chỉ thị này.
- **must-revalidate:** khi response hết hạn, cache phải xác thực lại trước khi dùng tiếp.

ETag là validator. Client có thể gửi If-None-Match với ETag đã nhận:

~~~http
GET /catalog.json HTTP/1.1
Host: shop.example.com
If-None-Match: "catalog-v7"
~~~

Nếu biểu diễn chưa thay đổi, server có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"
Cache-Control: max-age=60
~~~

304 không gửi lại nội dung; client dùng bản cache đã có và cập nhật metadata cache theo response. Nếu nội dung thay đổi, server trả 200 cùng biểu diễn mới và validator mới.

Last-Modified cùng If-Modified-Since là một cơ chế xác thực cache khác dựa trên thời điểm sửa đổi. ETag thường hữu ích khi cần validator chính xác hơn thời gian sửa đổi theo độ phân giải của timestamp.

## 11. Cookie và trạng thái phiên

HTTP có mô hình request/response stateless, nhưng nhiều ứng dụng cần nhận diện người dùng qua nhiều request. Cookie là một cơ chế phổ biến để duy trì trạng thái ở tầng ứng dụng:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=abc123; Secure; HttpOnly; SameSite=Lax; Path=/
~~~

Client lưu cookie theo quy tắc của trình duyệt và có thể gửi lại trong request phù hợp:

~~~http
GET /account HTTP/1.1
Host: example.com
Cookie: session_id=abc123
~~~

Các thuộc tính quan trọng:

- **Secure:** trình duyệt chỉ gửi cookie qua kết nối an toàn theo quy tắc cookie.
- **HttpOnly:** JavaScript thông thường không đọc được cookie qua API document.cookie.
- **SameSite:** kiểm soát gửi cookie trong một số ngữ cảnh cross-site, góp phần giảm rủi ro CSRF.
- **Path và Domain:** giới hạn phạm vi URL/host mà cookie được gửi theo quy tắc.
- **Max-Age hoặc Expires:** xác định thời hạn cookie phía client.

Cookie chỉ là cơ chế mang dữ liệu trạng thái; server cần xác thực và quản lý session/token an toàn. Không nên đặt mật khẩu hoặc dữ liệu bí mật trực tiếp trong cookie không được bảo vệ.

## 12. HTTP/1.1, HTTP/2 và HTTP/3

HTTP giữ ngữ nghĩa request/response ở các phiên bản hiện đại, nhưng cách biểu diễn và truyền thông điệp khác nhau.

| Phiên bản | Cách truyền chính | Đặc điểm đáng chú ý |
|---|---|---|
| HTTP/1.1 | Thông điệp dạng văn bản trên kết nối TCP | Persistent connection; có thể dùng pipelining nhưng triển khai phổ biến thường tránh do hạn chế head-of-line ở mức HTTP |
| HTTP/2 | Framing nhị phân trên TCP | Multiplex nhiều stream trên một kết nối, nén header bằng HPACK |
| HTTP/3 | Framing HTTP trên QUIC, thường chạy trên UDP | Multiplex stream ở tầng QUIC, dùng QPACK cho header compression, tích hợp bảo mật TLS 1.3 |

### HTTP/1.1

HTTP/1.1 hỗ trợ kết nối bền (*persistent connection*), cho phép gửi nhiều request/response qua một kết nối TCP theo quy tắc framing. Header và request line được biểu diễn dạng văn bản. Với nhiều request đồng thời, client thường mở nhiều kết nối vì pipelining có thể gặp vấn đề thứ tự phản hồi và head-of-line blocking ở tầng HTTP.

### HTTP/2

HTTP/2 chia thông điệp thành các frame nhị phân và tổ chức chúng trên các stream. Nhiều stream có thể được multiplex trên cùng kết nối TCP. Điều này giảm nhu cầu mở nhiều kết nối và cho phép các request/response tiến triển xen kẽ.

HTTP/2 dùng HPACK để nén header. Tuy nhiên, vì nhiều stream vẫn chia sẻ một kết nối TCP, mất một gói TCP có thể làm các dữ liệu phía sau trên kết nối phải chờ truyền lại; đây là một dạng head-of-line blocking ở tầng truyền tải.

### HTTP/3

HTTP/3 chạy trên QUIC, một giao thức truyền tải dựa trên UDP có tích hợp cơ chế bảo mật TLS 1.3. QUIC cung cấp stream độc lập, nên mất dữ liệu trên một stream không nhất thiết chặn tiến triển dữ liệu của các stream khác. HTTP/3 dùng QPACK để nén header.

HTTP/3 không có nghĩa ứng dụng tự gửi dữ liệu UDP tùy ý. QUIC cung cấp kết nối, độ tin cậy, điều khiển tắc nghẽn và stream; HTTP/3 định nghĩa cách dùng các stream đó cho request/response.

~~~mermaid
flowchart TB
    APP["Ngữ nghĩa HTTP request / response"]
    H1["HTTP/1.1: text message"]
    H2["HTTP/2: binary frames, streams"]
    H3["HTTP/3: HTTP frames trên QUIC"]
    TCP["TCP"]
    QUIC["QUIC + TLS 1.3"]
    UDP["UDP"]
    APP --> H1 --> TCP
    APP --> H2 --> TCP
    APP --> H3 --> QUIC --> UDP
~~~

## 13. HTTPS và bảo mật truyền tải

**HTTPS** là HTTP được truyền qua một kênh bảo mật bằng TLS. TLS cung cấp mã hóa, toàn vẹn dữ liệu và xác thực server bằng chứng thư số theo cách triển khai thông thường. HTTPS không thay đổi ý nghĩa của GET, POST hay status code; nó bảo vệ dữ liệu trong quá trình truyền giữa các điểm kết thúc TLS.

Một số điểm cần nhớ:

- Client kiểm tra chứng thư server và tên miền phù hợp.
- Dữ liệu request/response được bảo vệ trên kết nối TLS.
- Header Authorization và cookie vẫn cần được thiết kế an toàn ở tầng ứng dụng.
- HTTPS không tự bảo vệ server khỏi SQL injection, XSS, lỗi phân quyền hoặc dữ liệu đầu vào không hợp lệ.
- TLS kết thúc tại reverse proxy/CDN thì dữ liệu có thể được chuyển tiếp ở chặng phía sau theo cấu hình riêng; cần bảo vệ cả các chặng nội bộ phù hợp.

HTTP/3 dùng QUIC, trong đó TLS 1.3 được tích hợp vào quá trình thiết lập kết nối QUIC. Người học không nên giả định HTTP/3 là HTTP/2 đặt trên UDP; framing, stream và quản lý kết nối khác nhau.

## 14. CORS và preflight trong trình duyệt

**CORS (Cross-Origin Resource Sharing)** là cơ chế mà trình duyệt dùng để kiểm soát việc JavaScript trên một origin truy cập tài nguyên ở origin khác. Origin được xác định bởi scheme, host và port.

Server có thể trả các header như:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PUT
Access-Control-Allow-Headers: Content-Type, Authorization
Access-Control-Allow-Credentials: true
~~~

Với một số request cross-origin không thuộc nhóm simple request, trình duyệt gửi **preflight request** bằng OPTIONS để hỏi server có cho phép method và header dự kiến hay không. Server trả các header Access-Control-Allow-* để thông báo chính sách.

CORS là chính sách được trình duyệt thực thi đối với việc đọc phản hồi cross-origin từ script. Nó không phải cơ chế xác thực người dùng và không ngăn mọi client ngoài trình duyệt gửi request tới server. API vẫn cần xác thực, phân quyền và bảo vệ chống CSRF khi phù hợp.

## 15. Thực hành gửi HTTP request bằng curl

curl là công cụ dòng lệnh hữu ích để gửi request và quan sát response.

### Gửi GET và xem header

~~~bash
curl -i https://httpbin.org/get
~~~

Tùy chọn -i hiển thị cả response headers và body. Kết quả phụ thuộc dịch vụ đích và kết nối mạng tại thời điểm chạy.

### Gửi POST JSON

~~~bash
curl -i https://httpbin.org/post \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"name":"An","active":true}'
~~~

--data gửi request body; Content-Type mô tả body là JSON. curl thường tự chọn POST khi dùng --data, nhưng viết method tường minh bằng -X không cần thiết trong ví dụ này.

### Gửi request có điều kiện

~~~bash
curl -i https://example.com/resource \
  -H 'If-None-Match: "version-7"'
~~~

Nếu server hỗ trợ validator và biểu diễn chưa thay đổi, có thể nhận 304 Not Modified.

### Xem riêng status code và thời gian

~~~bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} total=%{time_total}s\n' \
  https://example.com/
~~~

Kết quả giúp quan sát status và thời gian tổng của request. Đây là phép đo từ client, bao gồm các thành phần như phân giải tên, kết nối, TLS và thời gian server phản hồi tùy cách curl được cấu hình.

## 16. Cách đọc một request/response khi debug API

Khi API trả kết quả không như mong đợi, kiểm tra theo thứ tự:

1. **Method và URI:** client có gọi đúng endpoint và method không?
2. **Host/authority:** request có đến đúng virtual host hoặc dịch vụ đích không?
3. **Header xác thực:** Authorization, Cookie hoặc token có được gửi đúng không?
4. **Content-Type:** server có hiểu định dạng body không?
5. **Body:** JSON, form hoặc dữ liệu nhị phân có hợp lệ và đúng schema không?
6. **Status code:** lỗi thuộc nhóm client, server, redirect hay xử lý bất đồng bộ?
7. **Response headers:** xem Location, Allow, Retry-After, Cache-Control, ETag và Content-Type.
8. **Thời gian và trace:** tách thời gian DNS, connect, TLS, chờ server và tải body nếu công cụ hỗ trợ.

Ví dụ: nhận 405 Method Not Allowed thì kiểm tra Allow để biết method được hỗ trợ. Nhận 415 thì kiểm tra Content-Type của request. Nhận 401 thì kiểm tra cơ chế xác thực và WWW-Authenticate; nhận 403 thì xem chính sách phân quyền. Nhận 429 hoặc 503 thì xem Retry-After và áp dụng retry có backoff thay vì gửi dồn dập.

## 17. Những nhầm lẫn thường gặp

1. **Cho rằng HTTP chỉ dùng cho trang HTML.** HTTP còn được dùng rộng rãi cho JSON API, tải tệp, media và giao tiếp giữa dịch vụ.
2. **Cho rằng POST luôn tạo tài nguyên.** POST có ngữ nghĩa xử lý theo tài nguyên đích; kết quả cụ thể phụ thuộc hợp đồng API.
3. **Cho rằng PUT và PATCH giống nhau.** PUT thay thế trạng thái tài nguyên theo biểu diễn được gửi; PATCH áp dụng thay đổi một phần theo định dạng patch.
4. **Cho rằng idempotent nghĩa response giống nhau.** Nó nói về hiệu ứng dự kiến lên trạng thái, không yêu cầu mọi response giống hệt.
5. **Cho rằng 401 và 403 giống nhau.** 401 liên quan xác thực; 403 là từ chối thực hiện theo quyền hoặc chính sách.
6. **Cho rằng 404 luôn chứng minh tài nguyên không tồn tại.** Server có thể dùng 404 để không tiết lộ tài nguyên bị bảo vệ.
7. **Cho rằng Content-Type và Content-Encoding là một.** Một trường mô tả kiểu media, trường kia mô tả mã hóa nội dung.
8. **Cho rằng HTTP/2 và HTTP/3 chỉ khác cú pháp.** Chúng dùng framing, multiplexing và tầng truyền tải khác nhau.
9. **Cho rằng HTTPS tự bảo vệ logic ứng dụng.** TLS bảo vệ đường truyền nhưng không sửa lỗi xác thực, phân quyền hoặc xử lý đầu vào.
10. **Cho rằng CORS là cơ chế xác thực API.** CORS là chính sách trình duyệt cho truy cập cross-origin; server vẫn phải tự bảo vệ endpoint.

## 18. Ghi nhớ

HTTP dùng mô hình request/response. Request mang method, target, header và có thể có body; response mang status code, header và body tùy trường hợp. Method mô tả ngữ nghĩa hành động: GET lấy dữ liệu, POST gửi dữ liệu để xử lý, PUT thay thế, PATCH sửa một phần, DELETE loại bỏ tài nguyên. Safe và idempotent là hai thuộc tính khác nhau cần xét khi retry.

Status code cho biết kết quả theo nhóm 1xx đến 5xx; header mang metadata về nội dung, xác thực, cache và điều khiển. HTTP/1.1 dùng thông điệp văn bản trên TCP, HTTP/2 dùng frame nhị phân và multiplex stream trên TCP, còn HTTP/3 dùng QUIC trên UDP. HTTPS bổ sung bảo mật TLS cho quá trình truyền. Khi debug, hãy đọc method, URI, status, headers và body cùng nhau để tìm đúng tầng gây lỗi.
