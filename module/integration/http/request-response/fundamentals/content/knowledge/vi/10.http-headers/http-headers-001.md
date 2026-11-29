# Trường HTTP (header field): tên, giá trị và phạm vi sử dụng

Trong một cuộc trao đổi HTTP, URL chỉ ra tài nguyên, method cho biết hành động mà client muốn thực hiện, còn status code cho biết kết quả xử lý. **Các trường HTTP (HTTP header fields)** mang thông tin bổ sung để hai phía hiểu và xử lý thông điệp đúng ngữ nghĩa: client chấp nhận định dạng nào, phần nội dung đang gửi có kiểu gì, kết quả có được lưu trong cache hay không, cần xác thực như thế nào, hoặc phản hồi trỏ đến địa chỉ nào.

Bài này thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu là đọc và viết chính xác **tên trường, giá trị trường và phạm vi áp dụng của trường** trong toàn bộ hành trình request–response. Sau bài học, bạn có thể:

- Phân biệt dòng bắt đầu thông điệp, vùng header, phần nội dung (body/content) và trailer.
- Đọc cú pháp một trường; hiểu quy tắc đặt tên, khoảng trắng, sự khác nhau giữa tên và giá trị.
- Phân biệt trường dùng trong request, response, trường mô tả biểu diễn tài nguyên và trường chỉ có tác dụng trên một kết nối trung gian.
- Giải thích các trường hay gặp khi thương lượng nội dung, caching, điều hướng, xác thực và truyền tải.
- Nhận ra những lỗi thường gây sai hành vi hoặc rủi ro bảo mật khi xử lý header.

## 1. Header nằm ở đâu trong thông điệp HTTP?

Ví dụ trao đổi **HTTP/1.1** sau đây dùng nội dung ASCII để dễ kiểm tra kích thước:

~~~http
GET /health HTTP/1.1
Host: api.example
Accept: application/json
Accept-Language: vi

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Cache-Control: no-store

{"ok":true}
~~~

Ở đây có **hai thông điệp riêng biệt**, không phải một thông điệp liên tiếp: phần trên là request do client gửi, phần dưới là response do server trả về. Trong mỗi thông điệp HTTP/1.1:

1. **Start-line**: request line (`GET /health HTTP/1.1`) hoặc status line (`HTTP/1.1 200 OK`).
2. **Field section (vùng header)**: các dòng `Tên-Trường: giá-trị`, ví dụ `Accept: application/json`.
3. **Dòng trống**: đánh dấu kết thúc vùng header. Trên đường truyền HTTP/1.1, dòng được phân cách bằng CRLF (`\r\n`), vì vậy ranh giới thường được biểu diễn là `\r\n\r\n`.
4. **Content/body**, nếu thông điệp có nội dung. Với response trên, `{"ok":true}` dài 11 byte ASCII, phù hợp `Content-Length: 11`.

Tên gọi thường dùng là *HTTP header* hoặc *header field*. Nói chặt chẽ hơn, **header** là một vùng của thông điệp, còn **field** là một mục tên–giá trị trong vùng đó. Khi lập trình, tên “header” thường được dùng thay cho “header field”.

> **Phạm vi của ví dụ:** HTTP/2 và HTTP/3 vẫn có các *trường HTTP* về mặt ngữ nghĩa, nhưng chúng được truyền trong frame và được nén bằng cơ chế riêng của phiên bản giao thức. Không tìm chuỗi ký tự phân dòng CRLF giống hệt ví dụ HTTP/1.1 trong gói tin HTTP/2 hoặc HTTP/3.

## 2. Cấu trúc một trường: tên và giá trị

Một field trong biểu diễn HTTP/1.1 thường có dạng:

~~~text
field-name ":" OWS field-value OWS
~~~

Trong đó `OWS` là *optional whitespace* (khoảng trắng tùy chọn: SP hoặc HTAB). Ví dụ:

~~~http
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=120
ETag: "product-42-v7"
~~~

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Tên (field name)** | Định danh trường, quyết định cách diễn giải giá trị | `Content-Type`, `ETag` |
| **Dấu phân cách** | Một dấu hai chấm `:` sau tên | `Content-Type:` |
| **Giá trị (field value)** | Dữ liệu của trường theo cú pháp do **chính trường đó** định nghĩa | `application/json; charset=utf-8` |
| **Khoảng trắng tùy chọn** | Có thể xuất hiện sau dấu `:`; khi phân tích thường loại bỏ OWS ở hai đầu giá trị | `Host: api.example` |

### 2.1. Quy tắc đối với tên trường

- Tên trường không chứa dấu cách hoặc dấu hai chấm và phải thỏa cú pháp **token** theo HTTP. Tên sử dụng ký tự ASCII được cho phép trong token; chữ, số và dấu gạch ngang là những ký tự gặp nhiều nhất.
- **Tên không phân biệt chữ hoa–chữ thường**: `content-type`, `Content-Type` và `CONTENT-TYPE` là cùng một tên trường. Nên giữ một cách viết nhất quán khi hiển thị trong tài liệu hoặc log.
- Không đặt khoảng trắng trước dấu hai chấm: `Host : api.example` là cú pháp HTTP/1.1 không hợp lệ.
- Trong **HTTP/2 và HTTP/3**, tên trường được truyền bằng **chữ thường**. Tên ở dạng chữ hoa trong field block của hai giao thức này là lỗi giao thức.
- Các tên mở rộng do ứng dụng tự định nghĩa có thể tồn tại, nhưng chỉ có ý nghĩa nếu các bên đồng thuận về ngữ nghĩa của chúng. Việc đặt một tên trông “chuẩn” không làm trường đó tự trở thành trường tiêu chuẩn.

Ví dụ, `Content-Type` và `content-type` là một field name; `Content-Type` và `Content-Encoding` là hai field name khác nhau vì chúng truyền tải thông tin khác nhau.

### 2.2. Quy tắc đối với giá trị trường

**Không có một cú pháp giá trị dùng chung cho mọi trường.** Mỗi trường được định nghĩa riêng. Vì thế, đọc một giá trị phải bắt đầu từ *tên trường*:

| Trường | Ví dụ giá trị | Cách đọc đúng |
|---|---|---|
| `Content-Type` | `application/json; charset=utf-8` | Media type và tham số mô tả biểu diễn |
| `Accept` | `application/json, text/plain;q=0.5` | Những media type client chấp nhận; `q` thể hiện mức ưu tiên |
| `Cache-Control` | `private, max-age=120` | Tập chỉ thị cache, có thể có tham số |
| `ETag` | `"product-v7"` | Entity tag dùng làm validator, không phải số phiên bản HTTP |
| `Authorization` | `Bearer REDACTED_TOKEN` | Scheme xác thực và credentials; phải bảo vệ giá trị bí mật |
| `Date` | `Sun, 29 Nov 2026 09:00:00 GMT` | Thời điểm theo định dạng ngày HTTP |

Một số giá trị là danh sách phân tách bằng dấu phẩy, một số là chuỗi có cấu trúc, một số có cú pháp riêng và có trường cho phép giá trị rỗng. **Không mặc định** rằng giá trị phân biệt chữ hoa–thường theo cùng một quy tắc: chẳng hạn, loại media trong `Content-Type` được so sánh không phân biệt chữ hoa–thường, còn chuỗi token bí mật trong `Authorization` cần giữ nguyên chính xác.

Không tự chèn xuống dòng vào giá trị header. Cách gập dòng cũ (*obs-fold*) đã lỗi thời; với thông điệp mới, các trường cần được gửi đúng một dòng logic, và các giá trị do người dùng nhập phải được xử lý để tránh đưa ký tự CR/LF vào header.

### 2.3. Một tên trường xuất hiện nhiều lần

Header section có thể chứa nhiều dòng cùng tên, nhưng **cách ghép hoặc diễn giải phụ thuộc định nghĩa của từng trường**:

~~~http
Accept: application/json
Accept: text/plain
~~~

Với trường có cú pháp danh sách như `Accept`, bên nhận có thể xử lý tương đương danh sách `application/json, text/plain` khi việc kết hợp tuân thủ quy tắc của trường. Thứ tự giá trị đôi khi có ý nghĩa nên không được sắp xếp lại tùy tiện.

Ngược lại, **`Set-Cookie` là ngoại lệ quan trọng**: mỗi dòng thiết lập một cookie và không được gộp các dòng `Set-Cookie` bằng dấu phẩy như danh sách thông thường:

~~~http
Set-Cookie: session=abc; Secure; HttpOnly; Path=/
Set-Cookie: theme=dark; Path=/
~~~

Một ví dụ khác cần kiểm tra nghiêm ngặt là `Content-Length`. Nhiều giá trị độ dài xung đột có thể làm các bên hiểu ranh giới thông điệp khác nhau; đừng “lấy đại một giá trị”. Các thư viện/server cần áp dụng đúng quy tắc xác thực cú pháp và đóng khung thông điệp.

## 3. Phạm vi sử dụng: một field áp dụng cho cái gì?

“Phạm vi” cần được hiểu qua **ba câu hỏi độc lập**:

1. Trường xuất hiện trong **request**, **response**, hay có thể ở cả hai?
2. Trường mô tả **thông điệp**, **biểu diễn của tài nguyên**, hay quy tắc xử lý như cache/xác thực?
3. Trường dành cho **đích cuối** hay chỉ có tác dụng trên **một chặng kết nối**?

Không thể suy ra cả ba câu trả lời chỉ từ tên của trường.

### 3.1. Request, response và cả hai

| Nhóm | Trường thường gặp | Ý nghĩa điển hình |
|---|---|---|
| **Request** | `Host` (HTTP/1.1), `Accept`, `Accept-Language`, `Authorization`, `If-None-Match`, `User-Agent` | Chỉ đích, năng lực client, thông tin xác thực, điều kiện request |
| **Response** | `Location`, `Server`, `ETag`, `WWW-Authenticate`, `Vary`, `Set-Cookie` | Vị trí, metadata của response, validator, thử thách xác thực, điều kiện chọn biến thể, cookie |
| **Có thể ở cả hai** | `Content-Type`, `Content-Encoding`, `Content-Length`, `Cache-Control`, `Date` (tùy ngữ cảnh) | Mô tả content hoặc quy tắc áp dụng cho thông điệp tương ứng |

“Thường gặp” không có nghĩa là tất cả các trường đều bắt buộc. Ví dụ `User-Agent` là tùy chọn; `Host` là trường bắt buộc trong request HTTP/1.1 hợp lệ. Một số trường chỉ mang nghĩa khi có status, method hoặc tình huống phù hợp: `Location` thường xuất hiện với redirect hoặc `201 Created`; `WWW-Authenticate` đặc biệt quan trọng trong `401 Unauthorized`.

**Request header và response header không phải hai bộ cú pháp khác nhau.** Cùng tên `Content-Type` mô tả nội dung *client gửi đi* khi nằm trong request, và nội dung *server trả về* khi nằm trong response.

~~~http
POST /users HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Length: 13

{"name":"An"}
~~~

Trong request này, `Content-Type` mô tả JSON của request body; `Content-Length: 13` đúng với 13 byte ASCII trong `{"name":"An"}`. Nếu server trả HTML, `Content-Type` của **response** có thể là `text/html` — nó mô tả một thông điệp khác.

### 3.2. Metadata của biểu diễn khác với nội dung thực sự có trong body

Các trường như `Content-Type`, `Content-Language` và `Content-Encoding` cho biết đặc điểm của **biểu diễn (representation)** đã chọn. Không nên suy luận rằng cứ nhìn thấy các trường này là response chắc chắn có body.

Ví dụ response cho request `HEAD` có thể chứa các metadata tương tự response `GET` tương ứng, nhưng **không gửi response body**. Response `304 Not Modified` cũng không chứa message content, dù có thể mang `ETag`, `Cache-Control` và một số metadata hữu ích cho cache.

`Content-Length` thường cho biết độ dài content truyền trong thông điệp (đo bằng byte) khi có content, song có các quy tắc riêng cho `HEAD`, `304` và một số loại response. Không dùng riêng `Content-Length` để kết luận body phải tồn tại.

### 3.3. End-to-end và hop-by-hop

Trong đường đi `client → proxy/gateway → server`, không phải mọi trường đều phải đi xuyên suốt.

**Trường hướng đến đích cuối (end-to-end)** mang ngữ nghĩa mà phía đích hoặc các thành phần xử lý phù hợp cần nhìn thấy, ví dụ `Accept`, `Authorization`, `Content-Type` và `Cache-Control`. Trung gian có thể xử lý hoặc biến đổi theo quy định, nhưng không được mặc nhiên coi các trường đó chỉ có tác dụng tại kết nối gần nhất.

**Trường chỉ áp dụng cho một chặng (hop-by-hop)** điều khiển kết nối hiện tại. Trong HTTP/1.1, `Connection` thông báo những tên field dành riêng cho kết nối này; trung gian phải loại bỏ `Connection` và các field được nó liệt kê trước khi chuyển tiếp:

~~~http
GET /items HTTP/1.1
Host: shop.example
Connection: keep-alive, X-Hop-Debug
X-Hop-Debug: proxy-local-only
Accept: application/json
~~~

Proxy không được chuyển `Connection` hoặc `X-Hop-Debug` sang chặng kế tiếp như thể chúng là end-to-end. `Accept` vẫn mang yêu cầu thương lượng nội dung từ client. Những field liên quan tới quản lý kết nối/chuyển tiếp của HTTP/1.1 như `Connection`, `Keep-Alive`, `Transfer-Encoding`, `TE` hoặc `Upgrade` cần được xử lý theo quy tắc riêng của giao thức và trung gian.

Trong **HTTP/2 và HTTP/3**, các trường kết nối kiểu HTTP/1.1 như `Connection` và `Transfer-Encoding` bị cấm trong field block. Riêng `TE` có ngoại lệ hạn chế: trường này chỉ được xuất hiện trong **request** HTTP/2 hoặc HTTP/3 với giá trị `trailers`; không dùng các giá trị `TE` khác. Khi chuyển đổi giữa phiên bản giao thức, gateway phải tái tạo cách đóng khung theo phiên bản đích.

## 4. Header và trailer: cùng dạng field, khác thời điểm có mặt

Ngoài các header fields ở đầu thông điệp, HTTP còn hỗ trợ **trailer fields** xuất hiện **sau content** trong những cách truyền cho phép.

~~~text
Start-line
Header fields
<dòng trống>
Content
Trailer fields (nếu cơ chế truyền hỗ trợ)
~~~

Trong HTTP/1.1, trailer thường đi cùng cách đóng khung `Transfer-Encoding: chunked`; trong HTTP/2 có thể xuất hiện ở một trailing HEADERS frame. Trường `Trailer` có thể khai báo trước một số field dự kiến xuất hiện cuối thông điệp ở các tình huống thích hợp.

Trailer hữu ích cho dữ liệu chỉ tính được sau khi gửi content, chẳng hạn một giá trị kiểm tra toàn vẹn. Tuy nhiên, **không phải field nào cũng thích hợp trong trailer**: các trường cần biết ngay để định tuyến, xác định giới hạn nội dung, xác thực, điều khiển request hoặc quyết định cách xử lý không thể tùy tiện dời xuống cuối. Bên nhận cũng không nhất thiết sử dụng trailer nếu ứng dụng hoặc trung gian không hỗ trợ.

## 5. Các nhóm field quan trọng qua hành trình client–server

### 5.1. Đích request và định dạng client mong muốn

~~~http
GET /articles/7 HTTP/1.1
Host: content.example
Accept: application/json
Accept-Language: vi, en;q=0.7
Accept-Encoding: gzip, br
~~~

- `Host` xác định authority đích của request HTTP/1.1; đặc biệt cần thiết khi một server phục vụ nhiều tên miền.
- `Accept` mô tả các media type mà client ưu tiên nhận về. Nó **không** khai báo định dạng của request body.
- `Accept-Language` thể hiện ưu tiên ngôn ngữ; `q=0.7` là trọng số ưu tiên trong phạm vi từ 0 đến 1.
- `Accept-Encoding` liệt kê content coding như `gzip` hoặc `br` mà client chấp nhận cho response.

Server có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
~~~

Ở đây `Content-Type` nói về media type **đã chọn**, `Content-Language` là ngôn ngữ của biểu diễn, và `Content-Encoding: gzip` cho biết content được mã hóa bằng gzip. Đây là **ví dụ phần header** của response, chưa phải một thông điệp HTTP/1.1 hoàn chỉnh: để truyền content thực sự, server còn phải đóng khung chính xác và gửi các byte nén.

`Vary` báo cho cache rằng giá trị của những request field được liệt kê ảnh hưởng đến việc lựa chọn biểu diễn. Nếu bỏ qua `Vary: Accept-Language`, cache có thể trả bản tiếng Việt cho client vốn yêu cầu phiên bản ngôn ngữ khác.

**Phân biệt cần nhớ:** `Accept` là yêu cầu/ưu tiên của bên nhận; `Content-Type` là loại biểu diễn bên gửi đang cung cấp. `Accept-Encoding` nêu các kiểu mã hóa client chấp nhận; `Content-Encoding` mô tả content được mã hóa ra sao. Một phản hồi không phù hợp tất cả giá trị `Accept` có thể dẫn tới `406 Not Acceptable`, tùy cách server xử lý thương lượng nội dung.

### 5.2. Xác thực và phiên làm việc

~~~http
GET /profile HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: session=REDACTED
~~~

`Authorization` chứa credentials để xác thực request với server đích. `Cookie` mang các cookie phù hợp mà client gửi; `Set-Cookie` là trường response dùng để yêu cầu client lưu/cập nhật cookie theo chính sách và phạm vi áp dụng của cookie.

Nếu server cần thông tin xác thực, response có thể là:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="profile"
Content-Length: 0
~~~

`WWW-Authenticate` chỉ ra thử thách/cơ chế xác thực mà client có thể dùng. `401` khác `403 Forbidden`: một request đã có credentials vẫn có thể bị từ chối truy cập, và server không nhất thiết dùng `401` nếu vấn đề là quyền truy cập.

Giá trị của `Authorization`, `Cookie` và `Set-Cookie` có thể chứa bí mật hoặc thông tin phiên. Khi quan sát traffic/log, cần che các giá trị nhạy cảm; không đưa chúng vào ví dụ công khai.

### 5.3. Cache và request có điều kiện

Lần đầu client lấy tài nguyên:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=120
ETag: "article-7-v3"
Vary: Accept-Language
~~~

- `Cache-Control` là chỉ thị cách cache được phép lưu và tái sử dụng response. `max-age=120` biểu thị thời gian tươi tối đa 120 giây tính theo mô hình tuổi của cache, không phải lệnh “giữ TCP 120 giây”.
- `public` cho biết response có thể được lưu ở shared cache khi đáp ứng các điều kiện khác.
- `ETag` là validator của biểu diễn, hữu ích để xác nhận bản lưu còn phù hợp.
- `Vary` buộc cache xem xét các trường request tương ứng khi chọn response đã lưu.

Sau đó, client hoặc cache có thể xác thực lại:

~~~http
GET /articles/7 HTTP/1.1
Host: content.example
Accept-Language: vi
If-None-Match: "article-7-v3"

HTTP/1.1 304 Not Modified
ETag: "article-7-v3"
Cache-Control: public, max-age=120
Vary: Accept-Language
~~~

Nếu điều kiện `If-None-Match` được đánh giá là phù hợp theo ngữ nghĩa của method, server có thể trả `304 Not Modified`; response này **không chứa body**. Cache cập nhật metadata hợp lệ của bản lưu rồi có thể dùng lại nội dung đã lưu. Ví dụ ghép hai thông điệp để minh họa; chúng được truyền ở hai chiều khác nhau.

Đừng nhầm hai chỉ thị:

- `Cache-Control: no-cache` **không đồng nghĩa cấm lưu**. Cache có thể lưu nhưng phải xác thực thành công với origin theo quy tắc áp dụng trước khi tái sử dụng.
- `Cache-Control: no-store` yêu cầu cache không lưu thông điệp theo ngữ nghĩa của chỉ thị này.

### 5.4. Redirect, tạo tài nguyên và thử lại

~~~http
HTTP/1.1 302 Found
Location: /new-path
Content-Length: 0
~~~

Với response redirect, `Location` cung cấp đích để client xem xét truy cập tiếp. Giá trị có thể là tham chiếu URI tương đối hoặc tuyệt đối theo ngữ nghĩa response. `Location` cũng có thể xuất hiện trong `201 Created` để chỉ tài nguyên vừa tạo; vì vậy **không thể kết luận cứ thấy `Location` là redirect** mà cần đọc status.

`Retry-After` có thể đi cùng những tình huống như `503 Service Unavailable` hoặc `429 Too Many Requests` để gợi ý thời điểm nên gửi lại request; giá trị có thể là số giây trì hoãn hoặc ngày HTTP. Client vẫn phải cân nhắc giới hạn thử lại, tính idempotent của thao tác và chính sách ứng dụng.

### 5.5. Content framing khác với content coding

Trong HTTP/1.1, ranh giới thông điệp có thể được xác định bằng `Content-Length` hoặc cơ chế `Transfer-Encoding: chunked`, tùy trường hợp. Đây là chuyện **đóng khung/truyền tải thông điệp**.

Trong khi đó, `Content-Encoding: gzip` mô tả dạng mã hóa của **biểu diễn nội dung**. Nội dung nén vẫn có thể được đóng khung bằng `Content-Length` tính theo số byte đã mã hóa. Không đánh đồng `Transfer-Encoding` với `Content-Encoding` và không gửi `Transfer-Encoding: chunked` trong HTTP/2 hoặc HTTP/3.

## 6. Khi sang HTTP/2 và HTTP/3, điều gì thay đổi?

| Khía cạnh | HTTP/1.1 | HTTP/2 và HTTP/3 |
|---|---|---|
| Biểu diễn trên đường truyền | Các dòng text start-line/header; phân cách bởi CRLF | Field block trong frame, dùng cơ chế nén header của phiên bản tương ứng |
| Tên field | So sánh không phân biệt hoa–thường; thường hiển thị `Content-Type` | Truyền dạng chữ thường, ví dụ `content-type` |
| Đích/method/status | Request line và status line | Dùng các **pseudo-header** như `:method`, `:scheme`, `:authority`, `:path` và `:status` tùy hướng |
| Connection-specific fields | Có `Connection` và các quy tắc HTTP/1.1 liên quan | Cấm `Connection` và các trường chỉ dành cho kết nối HTTP/1.1 |
| Phân định content | Content length, chunked hoặc quy tắc đóng khung khác | Frame và trạng thái stream; không dùng chunked transfer coding |

Các tên bắt đầu bằng dấu hai chấm như `:method` và `:status` là **pseudo-header** của HTTP/2/HTTP/3, không phải tên trường HTTP thông thường được phép tự tạo. Chúng xuất hiện ở vị trí và theo thứ tự mà giao thức quy định, trước field thông thường. Với HTTP/1.1, đừng tự thêm dòng `:status: 200` vào header.

Ví dụ *minh họa logic field block* của một request HTTP/2; đây **không phải byte thô của gói tin**:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /health
accept: application/json
~~~

Các field HTTP vẫn giữ ý nghĩa chung xuyên suốt các phiên bản (chẳng hạn `accept` vẫn nói về thương lượng nội dung), nhưng **quy tắc đóng khung và các field chỉ dành cho kết nối khác nhau**. Khi debug HTTP/2/HTTP/3 qua developer tools hoặc thư viện, hãy đọc chúng ở mức field logic, không suy đoán từ định dạng dòng HTTP/1.1.

## 7. Quy trình đọc header khi debug thực tế

Giả sử một API trả sai ngôn ngữ, redirect bất ngờ hoặc được cache không đúng, có thể đi theo các bước sau:

1. **Xác định chiều và ngữ cảnh**: đây là request hay response? Method, target URI, status code là gì?
2. **Xác định ranh giới**: đâu là start-line hoặc pseudo-header, đâu là header fields, đâu là content, có trailer không?
3. **Đọc từng field theo định nghĩa riêng**: tên không phân biệt hoa–thường, nhưng giá trị phải được diễn giải theo trường. Không tự coi mọi dấu phẩy là cùng một kiểu danh sách.
4. **Phân biệt “mong muốn” và “thực tế”**: `Accept`, `Accept-Language`, `Accept-Encoding` nói về ưu tiên client; `Content-Type`, `Content-Language`, `Content-Encoding` mô tả biểu diễn đã chọn/gửi đi.
5. **Xem phạm vi áp dụng**: field có liên quan đến request/response này không? Có bị proxy xử lý vì chỉ dành cho một chặng không? Cache có phải xét `Vary` và chỉ thị cache không?
6. **Đối chiếu với body và hành vi client**: content length/coding có khớp không; redirect có `Location` không; `304` có đang được hiểu là “body rỗng” đúng cách không; credentials có được che khỏi log không?

Ví dụ phân tích nhanh:

~~~http
GET /guide HTTP/1.1
Host: docs.example
Accept: application/json
Accept-Language: vi

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Vary: Accept-Language
~~~

**Nhận xét:** request thể hiện mong muốn nhận JSON, response công bố HTML. Đây là dấu hiệu cần kiểm tra logic chọn biểu diễn của server hoặc route thực tế. Không thể kết luận chắc chắn server vi phạm giao thức chỉ từ hai field này vì cách xử lý thương lượng nội dung còn phụ thuộc logic server; muốn đánh giá response đã hoàn chỉnh cũng cần xem cách đóng khung/content thực tế.

## 8. Các lỗi thường gặp và cách sửa

| Lỗi | Hậu quả có thể gặp | Hướng xử lý |
|---|---|---|
| Nhầm `Accept` với `Content-Type` | Server nhận/đọc sai format body hoặc trả format client không mong đợi | Dùng `Content-Type` cho content đang gửi; `Accept` cho response mong muốn |
| So sánh tên theo chữ hoa–thường | Đọc sót `content-type` khi chỉ tìm `Content-Type` | Chuẩn hóa tên trong logic tra cứu |
| Tự ghép mọi header trùng tên bằng dấu phẩy | Làm sai `Set-Cookie` hoặc mất thứ tự có ý nghĩa | Dùng parser theo định nghĩa từng field |
| Tin tưởng `Content-Length` xung đột hoặc cùng tồn tại không hợp lệ với `Transfer-Encoding` | Hai tầng xử lý có thể hiểu ranh giới request khác nhau, gây lỗi hoặc request smuggling | Dùng parser HTTP tuân thủ chuẩn; từ chối thông điệp không hợp lệ |
| Chuyển tiếp `Connection` và trường được nó nêu | Rò rỉ thông tin chỉ dành cho một chặng hoặc hỏng giao tiếp qua proxy | Loại bỏ/rewrite đúng quy tắc tại proxy, đặc biệt khi đổi phiên bản |
| Nghĩ `no-cache` là không được lưu | Bỏ qua cơ chế xác thực cache hợp lệ | Phân biệt `no-cache` với `no-store` |
| Nghĩ có `Content-Type` thì chắc chắn có body | Xử lý sai `HEAD`, `204` hoặc `304` | Kết hợp ngữ nghĩa method/status với trường metadata |
| Ghi nguyên `Authorization`, `Cookie` hoặc `Set-Cookie` vào log | Lộ token và thông tin phiên | Redact/mask dữ liệu nhạy cảm |
| Chèn CR/LF từ input vào field value | Nguy cơ header injection/response splitting | Không nối trực tiếp input thô để dựng header; dùng API kiểm tra giá trị |
| Cho rằng mọi proxy đều đáng tin khi gửi `Forwarded` hay `X-Forwarded-*` | Giả mạo IP, scheme hoặc host khi ứng dụng tin request bên ngoài | Chỉ tin và chuẩn hóa các trường này sau ranh giới proxy tin cậy |

Không có **một** giới hạn kích thước header áp dụng chung cho mọi HTTP server/gateway. Hệ thống có thể đặt giới hạn về tổng kích thước và số lượng field; với request header quá lớn, server có thể trả `431 Request Header Fields Too Large`. Khi gặp lỗi này, kiểm tra cookie, token và các field sinh tự động trước khi chỉ tăng giới hạn cấu hình.

## 9. Bài tập tự kiểm tra

**Tình huống A.** Client gửi:

~~~http
GET /catalog HTTP/1.1
Host: api.example
Accept: application/json
Content-Type: application/xml
~~~

**Câu hỏi:** Có thể khẳng định request gửi XML body và response sẽ là JSON không?

**Giải thích:** Không. `Accept` nói về kiểu response client mong muốn chứ không bắt buộc server trả đúng kiểu đó. `Content-Type` khai báo kiểu của content ở request nếu có, nhưng với đoạn request này chưa có bằng chứng tồn tại body. Để biết body và response thực tế phải kiểm tra toàn bộ thông điệp.

**Tình huống B.** Proxy HTTP/1.1 nhận:

~~~http
Connection: X-Node-Local
X-Node-Local: active
Accept: application/json
~~~

**Câu hỏi:** Field nào phải bỏ trước khi forward sang chặng mới?

**Giải thích:** `Connection` và `X-Node-Local` do nó liệt kê phải bị loại bỏ. `Accept` là thông tin thương lượng nội dung hướng đến phía xử lý request; không xóa nó chỉ vì có proxy.

**Tình huống C.** Response:

~~~http
HTTP/1.1 304 Not Modified
ETag: "v9"
Cache-Control: max-age=60
~~~

**Câu hỏi:** Có cần đọc JSON body ngay sau header để “cập nhật dữ liệu” không?

**Giải thích:** Không. `304` không có response body. Nó cung cấp thông tin xác nhận và metadata để client/cache xử lý bản đã lưu theo đúng quy tắc HTTP caching.

**Tình huống D.** Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
~~~

**Câu hỏi:** `Content-Type` và `Content-Encoding` có mâu thuẫn không?

**Giải thích:** Không. `Content-Type` cho biết biểu diễn sau khi giải mã nội dung là JSON; `Content-Encoding` cho biết các byte content hiện tại đã dùng gzip. Để kiểm tra thông điệp hợp lệ còn cần thông tin đóng khung và dữ liệu truyền thực tế.

## 10. Ghi nhớ và nguồn chuẩn

Một field HTTP là **một cặp tên–giá trị có ngữ nghĩa được định nghĩa riêng**. Tên được so sánh không phân biệt hoa–thường; giá trị phải được giải nghĩa theo cú pháp của trường đó. Phạm vi sử dụng không chỉ là “request hay response”, mà còn phụ thuộc vào loại thông tin trường mô tả và việc nó áp dụng end-to-end hay chỉ một chặng kết nối. Vì vậy, luôn đọc header cùng **method, URL/target, status, body và phiên bản HTTP**.

Tài liệu quy phạm để đối chiếu khi triển khai:

- [RFC 9110 — HTTP Semantics, mục 5: Fields](https://www.rfc-editor.org/rfc/rfc9110.html#section-5): định nghĩa field names, field values, field lines, field sections và trailer fields.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): biểu diễn dòng thông điệp, phân định content và quy tắc đóng khung.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): field blocks, pseudo-header và hạn chế đối với connection-specific fields.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): biểu diễn field trên HTTP/3.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): chỉ thị cache, validator và tái sử dụng response.
- [IANA HTTP Field Name Registry](https://www.iana.org/assignments/http-fields/http-fields.xhtml): tra cứu tên field đã đăng ký và tham chiếu định nghĩa tương ứng.
