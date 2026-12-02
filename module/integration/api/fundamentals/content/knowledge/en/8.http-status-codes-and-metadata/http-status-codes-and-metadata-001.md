# Ý nghĩa của các nhóm mã 1xx, 2xx, 3xx, 4xx và 5xx

## 1. Vì sao HTTP status code là một phần của hợp đồng API?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được nhìn nhận như **hợp đồng giao tiếp giữa các hệ thống**: bên gọi gửi request, bên cung cấp xử lý và trả response theo những quy tắc mà cả hai cùng hiểu. Bên cạnh dữ liệu trao đổi, phương thức HTTP, URL và headers, **HTTP status code** cho biết kết quả xử lý request ở cấp giao thức.

Mã trạng thái HTTP là một số có **ba chữ số**. Chữ số đầu tiên xác định **nhóm (class)**, giúp client quyết định nên tiếp tục, đọc kết quả, chuyển hướng, sửa request hay xử lý sự cố. Ví dụ:

- **200 OK**: server đã xử lý thành công request.
- **201 Created**: một tài nguyên mới đã được tạo.
- **404 Not Found**: server không tìm thấy tài nguyên được yêu cầu, hoặc không muốn tiết lộ sự tồn tại của nó.
- **503 Service Unavailable**: dịch vụ hiện chưa thể đáp ứng request, thường do tình trạng tạm thời.

Status code trả lời câu hỏi **“điều gì đã xảy ra với request HTTP?”**; response body cung cấp **dữ liệu hoặc chi tiết**, còn response headers cung cấp **metadata** như kiểu dữ liệu, vị trí tài nguyên, chính sách cache hoặc thời điểm nên thử lại. Không nên chỉ đọc body rồi bỏ qua status và headers.

### Bức tranh tổng thể

| Nhóm | Tên nhóm | Ý nghĩa chính | Hướng xử lý thường gặp ở client |
| --- | --- | --- | --- |
| **1xx** | Informational | Thông tin trung gian: request đang được xử lý hoặc cần chuyển giao thức | Tiếp tục quy trình; thường do HTTP stack xử lý |
| **2xx** | Successful | Request đã được tiếp nhận và xử lý thành công theo ý nghĩa của từng mã | Đọc kết quả; lưu thông tin tài nguyên hoặc theo dõi tác vụ nếu cần |
| **3xx** | Redirection | Cần một bước tiếp theo, chẳng hạn truy cập URL khác hoặc dùng bản cache | Đọc **Location** và các header liên quan; kiểm soát chuyển hướng |
| **4xx** | Client Error | Request không thể được đáp ứng do điều kiện từ phía bên gọi, quyền truy cập hoặc trạng thái tài nguyên | Sửa đầu vào, xác thực, thay đổi trạng thái, hoặc chờ theo giới hạn |
| **5xx** | Server Error | Server hoặc thành phần trung gian gặp lỗi khi thực hiện request | Ghi nhận sự cố; thử lại có kiểm soát khi phù hợp |

**Lưu ý:** Tên “client error” và “server error” mô tả ngữ nghĩa của phản hồi, không phải kết luận tuyệt đối ai có lỗi. Chẳng hạn, client nhận 404 vì gọi nhầm đường dẫn, nhưng cũng có thể vì tài nguyên vừa bị xóa; 502 có thể do một dịch vụ phụ trợ gặp sự cố.

## 2. Nhóm 1xx — Thông tin trung gian

Các mã **1xx** cho biết thông tin tạm thời trong khi trao đổi HTTP vẫn đang diễn ra. Chúng thường **không phải phản hồi cuối cùng** cho request; server có thể gửi tiếp một response kết thúc thuộc nhóm khác. Phần lớn thư viện HTTP xử lý 1xx bên trong nên lập trình viên API ít nhìn thấy trực tiếp.

| Mã | Ý nghĩa | Trường hợp áp dụng |
| --- | --- | --- |
| **100 Continue** | Server đồng ý để client tiếp tục gửi request body | Client dùng **Expect: 100-continue** trước khi gửi payload lớn |
| **101 Switching Protocols** | Server chấp nhận chuyển sang giao thức khác theo cơ chế nâng cấp thích hợp | Bắt tay nâng cấp kết nối, ví dụ WebSocket qua HTTP/1.1 |
| **103 Early Hints** | Gửi gợi ý sớm về tài nguyên có thể cần tải | Tối ưu việc tải nội dung web; ít gặp ở API JSON thuần |

Ví dụ, khi upload một tệp lớn, client có thể gửi headers trước:

~~~http
POST /uploads HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
Content-Length: 104857600
Expect: 100-continue
~~~

Nếu server đáp ứng **100 Continue**, client có thể bắt đầu gửi body. Server vẫn phải phát một phản hồi cuối cùng, ví dụ **201 Created** nếu tạo được tài nguyên hoặc một mã lỗi phù hợp. **100 không có nghĩa upload đã thành công.**

## 3. Nhóm 2xx — Request thành công, nhưng mức độ hoàn tất khác nhau

Nhóm **2xx** cho biết request đã đạt kết quả thành công theo ngữ nghĩa của status tương ứng. Điểm cần phân biệt là **“đã thành công” không luôn đồng nghĩa với “mọi công việc phía sau đã hoàn tất”**.

| Mã | Ý nghĩa | Thiết kế API điển hình |
| --- | --- | --- |
| **200 OK** | Thực hiện request thành công | GET lấy dữ liệu; PUT/PATCH trả lại tài nguyên cập nhật; POST trả kết quả |
| **201 Created** | Đã tạo một hoặc nhiều tài nguyên mới | POST tạo đơn hàng; thường kèm header **Location** |
| **202 Accepted** | Đã nhận request để xử lý, nhưng **chưa hoàn tất** | Xuất báo cáo, nhập dữ liệu hàng loạt, xử lý hàng đợi |
| **204 No Content** | Thành công và **không có response body** | DELETE thành công; cập nhật không cần trả nội dung |
| **206 Partial Content** | Trả một phần nội dung theo yêu cầu phạm vi | Download tệp với **Range** và **Content-Range** |

### 200, 201, 202 và 204 khác nhau thế nào?

**GET thành công — 200 OK:**

~~~http
GET /orders/742 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-742-v3"

{"id":"742","status":"paid","total":350000}
~~~

Client có thể đọc body theo **Content-Type**, dùng **ETag** để làm việc với cache hoặc cập nhật có điều kiện.

**Tạo tài nguyên — 201 Created:**

~~~http
HTTP/1.1 201 Created
Location: /orders/743
Content-Type: application/json

{"id":"743","status":"pending"}
~~~

**201** xác nhận tài nguyên đã được tạo. **Location** giúp client biết URI của tài nguyên mới. Khi thiết kế API, nên quy định rõ URI này và cấu trúc body trong hợp đồng.

**Tác vụ bất đồng bộ — 202 Accepted:**

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/import-91
Content-Type: application/json

{"jobId":"import-91","status":"queued"}
~~~

**202** chỉ xác nhận request đã được **chấp nhận để xử lý**; tác vụ có thể thành công hoặc thất bại về sau. API nên cung cấp cách truy vấn trạng thái tác vụ, ví dụ **GET /jobs/import-91**, thay vì để client coi 202 là kết quả nghiệp vụ cuối cùng.

**Xóa thành công — 204 No Content:**

~~~http
HTTP/1.1 204 No Content
~~~

Phản hồi **204 không được có message body**. Client không nên cố parse JSON từ response rỗng. Tương tự, phương thức **HEAD** chỉ trả phần headers của phản hồi tương ứng, không gửi response body.

## 4. Nhóm 3xx — Chuyển hướng và sử dụng bản lưu cache

Nhóm **3xx** cho biết client cần thực hiện thêm bước để hoàn thành việc truy xuất. Không phải mọi mã 3xx đều chuyển sang một địa chỉ khác: **304 Not Modified** đặc biệt liên quan đến cache.

| Mã | Ý nghĩa | Ghi chú quan trọng |
| --- | --- | --- |
| **301 Moved Permanently** | Tài nguyên đã chuyển lâu dài | Client có thể cập nhật URL; lịch sử xử lý method ở một số client có thể thay đổi POST thành GET |
| **302 Found** | Tài nguyên tạm ở URL khác | Không dùng khi yêu cầu bảo toàn chắc chắn method/body của request |
| **303 See Other** | Lấy kết quả ở URI khác bằng GET (hoặc HEAD) | Hữu ích sau POST để truy xuất trang/trạng thái kết quả |
| **304 Not Modified** | Biểu diễn đã lưu vẫn hợp lệ với request có điều kiện | Dùng bản cache; **không có response body** |
| **307 Temporary Redirect** | Chuyển hướng tạm thời, **giữ nguyên method và body** | Hữu ích khi chuyển nơi tiếp nhận PUT/POST tạm thời |
| **308 Permanent Redirect** | Chuyển hướng lâu dài, **giữ nguyên method và body** | Hữu ích khi thay đổi endpoint nhưng cần giữ ngữ nghĩa request |

Ví dụ đổi endpoint:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.com/v2/orders/742
~~~

Nếu client đang gửi **PUT**, mã **308** yêu cầu client giữ nguyên method khi gửi tới URL mới. Với **301/302**, nhiều client có hành vi lịch sử chuyển một số POST sang GET; vì vậy **307/308** là lựa chọn rõ ràng hơn khi phải bảo toàn method và body.

Ví dụ kiểm tra cache bằng ETag:

~~~http
GET /catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-v12"

HTTP/1.1 304 Not Modified
ETag: "catalog-v12"
Cache-Control: private, max-age=60
~~~

**304** có nghĩa client có thể dùng lại representation đã lưu hợp lệ theo cơ chế HTTP caching; server không gửi lại dữ liệu. Cách này giúp **giảm băng thông và thời gian truyền**. 304 chỉ phù hợp với **conditional GET/HEAD** theo điều kiện cache, không phải thông báo chung rằng bản ghi nghiệp vụ “không thay đổi”.

Với API tích hợp, client cần kiểm soát tự động chuyển hướng, đặc biệt khi **Location** trỏ sang host khác. Không tự ý chuyển **Authorization** hoặc thông tin nhạy cảm sang đích không được tin cậy. Việc thay đổi endpoint hoặc phiên bản API cũng nên được quản lý rõ ràng, không chỉ dựa vào redirect.

## 5. Nhóm 4xx — Request không đáp ứng được điều kiện của API

Các mã **4xx** nói rằng request hiện tại không thể được đáp ứng vì cú pháp, dữ liệu, xác thực, phân quyền, giới hạn hoặc trạng thái tài nguyên. Client thường phải **thay đổi điều gì đó** trước khi gửi lại; gửi lại y nguyên ngay lập tức phần lớn không giúp ích.

| Mã | Ý nghĩa | Trường hợp sử dụng |
| --- | --- | --- |
| **400 Bad Request** | Request lỗi cú pháp hoặc không hợp lệ ở cấp đầu vào | JSON sai cú pháp, thiếu tham số bắt buộc |
| **401 Unauthorized** | Request thiếu thông tin xác thực hợp lệ | Thiếu token, token không hợp lệ; thường kèm **WWW-Authenticate** |
| **403 Forbidden** | Server hiểu request nhưng từ chối cho phép | Tài khoản đã xác thực nhưng không đủ quyền |
| **404 Not Found** | Không tìm thấy tài nguyên hoặc không muốn tiết lộ sự tồn tại | GET tài nguyên không có; có thể dùng để che giấu tài nguyên bị hạn chế |
| **405 Method Not Allowed** | Method được hiểu nhưng không được hỗ trợ ở tài nguyên này | PUT vào endpoint chỉ cho GET; phải có header **Allow** |
| **408 Request Timeout** | Server không nhận đủ request từ client trong thời gian chờ | Client gửi request quá chậm hoặc kết nối bị gián đoạn |
| **409 Conflict** | Request xung đột với trạng thái hiện tại của tài nguyên | Tạo bản ghi trùng khóa nghiệp vụ; chuyển trạng thái không hợp lệ |
| **410 Gone** | Tài nguyên từng tồn tại và không còn được cung cấp | Endpoint/tài nguyên bị loại bỏ có chủ đích |
| **412 Precondition Failed** | Điều kiện trong request không được thỏa mãn | **If-Match** không khớp ETag khi cập nhật |
| **413 Content Too Large** | Request content vượt giới hạn server chấp nhận | Upload vượt kích thước tối đa |
| **415 Unsupported Media Type** | Định dạng nội dung request không được hỗ trợ | Gửi XML tới endpoint chỉ nhận JSON |
| **422 Unprocessable Content** | Cú pháp và kiểu nội dung hợp lệ nhưng nội dung không thể xử lý theo ngữ nghĩa | Số lượng âm, ngày kết thúc trước ngày bắt đầu |
| **429 Too Many Requests** | Bên gọi vượt giới hạn tần suất | API rate limiting; có thể kèm **Retry-After** |

### Phân biệt các mã dễ nhầm

**400 và 422:** Khi JSON lỗi cú pháp, **400** phù hợp. Khi JSON đọc được nhưng các trường mâu thuẫn quy tắc kiểm tra dữ liệu, **422** thường rõ nghĩa hơn. Các API có thể quy ước dùng 400 cho cả hai; điều quan trọng là nhất quán và mô tả được nguyên nhân trong hợp đồng.

**401 và 403:** **401** liên quan đến **xác thực**; dù tên tiếng Anh là “Unauthorized”, đây là tín hiệu client cần thông tin xác thực hợp lệ. **403** liên quan đến **từ chối quyền thực hiện**; đăng nhập lại chưa chắc giải quyết được. Khi trả 401, server cần cung cấp **WWW-Authenticate** theo cơ chế xác thực áp dụng.

**404 và 410:** **404** không xác nhận tài nguyên từng tồn tại hay sẽ tồn tại về sau. **410** nói rõ tài nguyên đã không còn khả dụng, thường khi server biết việc loại bỏ mang tính lâu dài.

**409 và 412:** **409** phù hợp xung đột trạng thái nghiệp vụ nói chung. **412** phù hợp khi một **điều kiện HTTP do client đặt ra** (ví dụ **If-Match**) thất bại. Dùng 412 cùng ETag giúp tránh ghi đè thay đổi của hệ thống khác.

**429 và 503:** **429** là giới hạn số lượng request áp dụng cho bên gọi; **503** là dịch vụ tạm thời chưa sẵn sàng. Cả hai có thể cung cấp **Retry-After**, nhưng cách vận hành và thông điệp khắc phục khác nhau.

### Ví dụ lỗi có cấu trúc

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-ID: req-8f13

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Order validation failed",
  "status": 422,
  "detail": "Quantity must be greater than zero.",
  "instance": "/orders/requests/req-8f13"
}
~~~

Đây là ví dụ theo cách biểu diễn lỗi **Problem Details for HTTP APIs** (RFC 9457). Trường **type** xác định loại lỗi, **title** mô tả ngắn, **detail** giải thích tình huống, **status** phản ánh mã phản hồi và **instance** nhận diện trường hợp lỗi cụ thể. **X-Request-ID** là một header theo quy ước triển khai, hữu ích để đối chiếu logs nhưng không phải header HTTP bắt buộc. Tránh đưa stack trace, token hoặc dữ liệu nhạy cảm vào lỗi trả cho client.

## 6. Nhóm 5xx — Server hoặc hệ thống phụ trợ không hoàn tất request

Các mã **5xx** cho biết server, gateway hoặc proxy gặp lỗi khi đáp ứng một request có thể hợp lệ. Trong hệ thống tích hợp, cần phân biệt lỗi ứng dụng với lỗi giao tiếp giữa các dịch vụ.

| Mã | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **500 Internal Server Error** | Server gặp tình huống bất ngờ chưa xử lý được | Lỗi logic, ngoại lệ không được xử lý |
| **501 Not Implemented** | Server không hỗ trợ chức năng cần để thực hiện request | Không hỗ trợ method hoặc chức năng HTTP được yêu cầu |
| **502 Bad Gateway** | Gateway/proxy nhận phản hồi không hợp lệ từ upstream | API gateway nhận response lỗi giao thức từ dịch vụ sau |
| **503 Service Unavailable** | Dịch vụ tạm thời không thể phục vụ | Bảo trì, quá tải, cạn tài nguyên; có thể kèm **Retry-After** |
| **504 Gateway Timeout** | Gateway/proxy không nhận được phản hồi upstream kịp hạn | Dịch vụ phụ trợ phản hồi quá chậm |

### Những phân biệt hữu ích khi vận hành

- **500** thường cho biết server đã gặp lỗi xử lý chung; cần tra logs/trace và sửa nguyên nhân.
- **502** cho biết thành phần đóng vai trò gateway/proxy nhận phản hồi upstream không hợp lệ; **504** cho biết gateway/proxy **chờ upstream quá lâu**.
- **503** gợi ý tình trạng tạm thời; **Retry-After** có thể chỉ thời gian chờ được đề xuất.
- **405** là method không được phép **ở tài nguyên được gọi**; **501** là server **không triển khai** chức năng cần thiết để đáp ứng request.
- **408** mô tả việc server không nhận đủ request từ phía client đúng hạn; **504** mô tả gateway/proxy chờ phản hồi từ upstream quá hạn.

Ví dụ:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Please retry later."
}
~~~

Trong ví dụ này, **Retry-After: 30** đề xuất chờ **30 giây** trước khi thử lại. Header này cũng có thể chứa một thời điểm HTTP-date. Client cần tuân thủ giới hạn thử lại, timeout và chính sách của API.

## 7. Ghép status code với response headers và body

Chỉ một con số không đủ làm hợp đồng giao tiếp rõ ràng. Status, headers và body phải **nhất quán**.

| Thành phần | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Status code** | Kết quả xử lý request thuộc loại nào? | **201**, **404**, **503** |
| **Content-Type** | Body dùng định dạng nào? | **application/json**, **application/problem+json** |
| **Location** | Tài nguyên mới hoặc đích chuyển hướng ở đâu? | **/orders/743**, URL của endpoint mới |
| **Cache-Control** | Response được cache như thế nào? | **private, max-age=60**, **no-store** |
| **ETag**, **Last-Modified** | Phiên bản/đặc điểm giúp kiểm tra điều kiện và cache | **ETag: "catalog-v12"** |
| **Vary** | Request header nào làm thay đổi representation để cache phân biệt? | **Vary: Accept-Language** |
| **WWW-Authenticate** | Client cần áp dụng cơ chế xác thực nào? | Bearer challenge trong response **401** |
| **Allow** | Method nào được cho phép trên tài nguyên? | **Allow: GET, HEAD** trong **405** |
| **Retry-After** | Khi nào nên thử lại nếu phù hợp? | **30** giây với **429/503** |
| **Request/correlation ID** | Đối chiếu một request qua logs và các hệ thống | **X-Request-ID** theo quy ước nội bộ |

Khi thiết kế API, cần tránh các mâu thuẫn phổ biến:

1. Trả **200 OK** nhưng body lại là **{"success": false, "error": "..."}** cho một lỗi request: client, monitoring và gateway sẽ dễ hiểu sai kết quả HTTP.
2. Trả **204 No Content** nhưng vẫn gửi JSON body: vi phạm ngữ nghĩa response rỗng.
3. Trả **201 Created** nhưng không nêu rõ cách client xác định tài nguyên đã tạo: khiến luồng tích hợp khó tiếp tục.
4. Trả **202 Accepted** nhưng không có cơ chế xem tiến trình hoặc kết quả cuối: client không biết tác vụ đã thành công hay thất bại.
5. Trả **429** hoặc **503** mà mọi client đều retry đồng loạt, vô hạn: có thể khiến hệ thống quá tải hơn.

**Body có thể vắng mặt** ngay cả khi request thành công. Với **HEAD**, **204** và **304**, client phải tuân thủ quy tắc không có response body. Ngược lại, với nhiều lỗi **4xx/5xx**, body có cấu trúc giúp lập trình viên và hệ thống tự động xác định nguyên nhân và cách xử lý.

## 8. Chọn status code theo từng tình huống tích hợp

Giả sử xây dựng API đơn hàng cho hệ thống bán hàng và kho. Cùng một endpoint có thể trả những mã khác nhau:

| Tình huống | Response phù hợp | Ý nghĩa với hệ thống gọi |
| --- | --- | --- |
| GET đơn hàng tồn tại | **200 OK** kèm dữ liệu | Hiển thị/xử lý đơn hàng |
| POST tạo đơn hàng hoàn tất | **201 Created** và **Location** | Lưu ID/URI đơn hàng |
| POST yêu cầu đồng bộ kho bất đồng bộ | **202 Accepted** và URI tác vụ | Theo dõi tiến trình |
| DELETE đơn hàng thành công, không trả dữ liệu | **204 No Content** | Không parse body |
| GET đơn hàng không có | **404 Not Found** | Kiểm tra ID hoặc luồng đã xóa |
| POST thiếu trường bắt buộc | **400 Bad Request** | Bổ sung đầu vào |
| POST dữ liệu hợp lệ về cú pháp nhưng số lượng âm | **422 Unprocessable Content** | Sửa dữ liệu nghiệp vụ |
| PUT yêu cầu ETag cũ với **If-Match** | **412 Precondition Failed** | Đọc lại phiên bản trước khi cập nhật |
| Gọi quá tần suất quy định | **429 Too Many Requests** | Giảm tốc, tuân thủ giới hạn |
| Gateway chờ dịch vụ kho quá lâu | **504 Gateway Timeout** | Xác minh kết quả trước khi thử lại nếu có side effect |

Một cách lựa chọn thực tế:

1. **Xác định request có hợp lệ và được phép không.** Nếu không, chọn **4xx** cụ thể theo nguyên nhân.
2. **Nếu request thành công, xác định mức độ hoàn tất.** Trả **201** khi đã tạo xong tài nguyên, **202** khi chỉ nhận xử lý, **204** khi không có body, **200** khi có kết quả thông thường.
3. **Nếu client cần truy cập nơi khác hoặc dùng cache**, cân nhắc **3xx** và cung cấp các metadata liên quan.
4. **Nếu server/gateway gặp sự cố**, chọn **5xx** phản ánh đúng loại lỗi, đồng thời ghi nhận và theo dõi nguyên nhân trong hệ thống vận hành.

## 9. Status code ảnh hưởng đến bảo mật, độ tin cậy và hiệu năng thế nào?

### Bảo mật

**401/403** giúp client phân biệt xác thực với phân quyền và thiết kế luồng truy cập đúng. Trong một số trường hợp, API được phép trả **404** để tránh tiết lộ tài nguyên thuộc người khác. Body lỗi không nên chứa thông tin nhạy cảm, tên bảng dữ liệu nội bộ hoặc stack trace. Khi dùng **3xx**, chỉ theo redirect đến đích đáng tin cậy và kiểm soát việc chuyển tiếp credentials.

### Độ tin cậy

Không phải mọi **5xx** đều an toàn để gửi lại request ngay. Với **GET** hoặc thao tác idempotent, có thể áp dụng retry giới hạn, **exponential backoff** và **jitter** khi gặp sự cố tạm thời. Với **POST tạo đơn hàng/thanh toán**, nếu timeout hoặc nhận **502/504**, server phía sau **có thể đã xử lý thành công** dù client không nhìn thấy kết quả; retry mù quáng có nguy cơ tạo giao dịch trùng.

API nên định nghĩa **idempotency key** cho thao tác tạo/giao dịch quan trọng nếu cần chống lặp, và client nên tra cứu trạng thái giao dịch trước khi retry. Cần đặt timeout phù hợp, số lần retry tối đa và cân nhắc **Retry-After** khi server cung cấp. **4xx** như **400/401/403/422** thường yêu cầu sửa request hoặc quyền truy cập, không tự retry vô hạn; **429** là ngoại lệ phổ biến vì có thể thử lại sau khi giảm tốc.

### Hiệu năng và khả năng quan sát

**ETag + 304** giúp tiết kiệm băng thông; **206** hữu ích cho tải từng phần; **202** giúp xử lý tác vụ lâu mà không giữ kết nối HTTP đồng bộ quá lâu. Nên thống kê tỷ lệ **2xx/4xx/5xx**, latency và các mã lỗi cụ thể theo endpoint. Một đợt tăng **429** thường gợi ý giới hạn lưu lượng; **502/504** có thể gợi ý lỗi hoặc độ trễ upstream; **500** cần điều tra phía server. Dùng correlation ID để lần theo một luồng tích hợp nhiều dịch vụ.

## 10. Checklist trước khi công bố hợp đồng API

- Mỗi operation có danh sách mã thành công và lỗi **cụ thể**, kèm tình huống phát sinh.
- **201** có cách nhận biết tài nguyên đã tạo; **202** có cách theo dõi kết quả cuối; **204** không có body.
- Mỗi lỗi **4xx/5xx** có mẫu response nhất quán, lý do đủ rõ để client xử lý và không rò rỉ dữ liệu nhạy cảm.
- Các headers đặc thù được mô tả: **Location**, **WWW-Authenticate**, **Allow**, **Retry-After**, **ETag**, **Cache-Control**.
- Client phân biệt lỗi cần sửa request với lỗi có thể retry; có giới hạn retry và cơ chế tránh thao tác trùng.
- Tài liệu, ví dụ và kiểm thử phản ánh đúng status thực tế, không gói mọi kết quả vào **200 OK**.

## 11. Tự kiểm tra hiểu biết

1. API nhận yêu cầu tạo báo cáo, đưa vào hàng đợi và trả ngay. Nên chọn **201**, **202** hay **204**? Vì sao?
2. Client có ETag của danh mục; server xác nhận nội dung chưa đổi. Status nào giúp tiết kiệm tải dữ liệu?
3. Token hết hạn và tài khoản không có quyền đọc tài nguyên khác nhau thế nào giữa **401** và **403**?
4. Một gateway chờ hệ thống kho quá thời hạn: **408**, **502** hay **504** phù hợp nhất?
5. Sau khi POST thanh toán bị timeout, vì sao không nên retry ngay nếu chưa có cơ chế chống trùng hoặc kiểm tra trạng thái?

**Gợi ý đáp án:** (1) **202** vì chưa hoàn tất; (2) **304** với conditional GET hợp lệ; (3) **401** là vấn đề xác thực, **403** là từ chối quyền; (4) **504**; (5) request đầu có thể đã tạo giao dịch dù phản hồi bị mất.

---

**Ghi nhớ:** Đọc mã HTTP theo **nhóm** để định hướng xử lý, rồi đọc **mã cụ thể** để hiểu chính xác kết quả. Một API tích hợp tốt phối hợp **status code + headers + body** thành hợp đồng rõ ràng, giúp client xử lý đúng, retry an toàn, quan sát được lỗi và tối ưu truyền dữ liệu.
