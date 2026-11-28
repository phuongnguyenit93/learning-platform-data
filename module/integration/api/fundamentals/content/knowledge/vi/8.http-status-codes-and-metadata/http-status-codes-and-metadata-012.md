# Giữ nhất quán giữa status code, header và ý nghĩa trong body

Một HTTP response không chỉ gồm JSON. Khi hai hệ thống tích hợp qua API, **status code**, **response headers** và **response body** cùng tạo nên một hợp đồng có thể đọc và xử lý bằng máy. Nếu ba lớp này nói những điều mâu thuẫn, phía tiêu thụ phải tự đoán điều gì đã xảy ra; hệ quả có thể là retry sai, ghi dữ liệu trùng, bỏ qua lỗi hoặc cập nhật trạng thái nghiệp vụ không chính xác.

Ví dụ, response sau gây mơ hồ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "error": "ORDER_NOT_FOUND"
}
~~~

HTTP nói request thành công, trong khi body nói không tìm thấy đơn. Một thư viện kiểm tra status 2xx, gateway thống kê thành công và một client kiểm tra `success` có thể đưa ra **ba kết luận khác nhau**. Vấn đề không phải body chứa thêm trường `success`, mà là **định nghĩa kết quả ở tầng HTTP và ở tầng ứng dụng không thống nhất**.

Trong phần **Mã trạng thái HTTP và metadata của phản hồi**, bài này giúp bạn thiết kế một quy tắc chung: từ **request, phương thức HTTP và kết quả nghiệp vụ**, xác định đúng status, header cần có và body phù hợp. Các ví dụ dùng API đơn hàng, thanh toán và tác vụ xuất báo cáo, có xét đến bảo mật, hiệu năng, độ tin cậy và tương thích giữa các hệ thống.

## 1. Ba lớp của phản hồi phục vụ ba mục đích khác nhau

~~~mermaid
flowchart TD
    A["Kết quả xử lý request"] --> B["HTTP status code<br/>Nhóm kết quả giao tiếp"]
    A --> C["Response headers<br/>Metadata và chỉ dẫn xử lý"]
    A --> D["Response body<br/>Biểu diễn tài nguyên hoặc lỗi"]
    B --> E["Client diễn giải theo hợp đồng"]
    C --> E
    D --> E
~~~

| Lớp | Trả lời câu hỏi nào? | Ví dụ |
| --- | --- | --- |
| **Status code** | Request đã được xử lý thành công, được chấp nhận, cần hành động bổ sung hay gặp lỗi loại nào? | `200`, `201`, `202`, `404`, `409`, `503` |
| **Headers** | Định dạng dữ liệu, vị trí tài nguyên, phiên bản biểu diễn, cache, xác thực hoặc thời điểm thử lại? | `Content-Type`, `Location`, `ETag`, `Cache-Control`, `WWW-Authenticate`, `Retry-After` |
| **Body** | Tài nguyên trông như thế nào? Nếu lỗi thì mã lỗi nghiệp vụ, trường vi phạm và hướng xử lý là gì? | JSON đơn hàng, `application/problem+json` |

Ba lớp bổ sung cho nhau, không thay thế nhau. Với `201 Created`, header `Location` có thể cho client địa chỉ tài nguyên vừa tạo; body có thể chứa biểu diễn đơn hàng. Với `401 Unauthorized`, header `WWW-Authenticate` mang challenge xác thực; body có thể cung cấp lỗi dễ hiểu. Với `204 No Content`, **không có body để giải mã**.

### Từ góc nhìn một client tích hợp

Client nên xử lý theo một thứ tự rõ ràng:

1. Xác định có **nhận được HTTP response hoàn chỉnh** hay chỉ gặp timeout/reset ở tầng mạng.
2. Đọc **status code** để nhận biết nhánh thành công, chuyển hướng, lỗi client hoặc lỗi server.
3. Đọc **headers có ý nghĩa với status đó**, ví dụ `Location`, `ETag` hoặc `Retry-After`.
4. **Chỉ giải mã body khi response được phép và thực sự có body**, dựa trên `Content-Type` cùng schema đã công bố.
5. Diễn giải mã lỗi nghiệp vụ, trạng thái tài nguyên và quy tắc retry/đối soát.

Không được gọi `response.json()` vô điều kiện cho mọi kết quả, vì `204`, `304` và phản hồi cho `HEAD` không có response body để parse.

## 2. Bảng quy tắc nhất quán cho các trường hợp thường gặp

| Tình huống | Status | Header nổi bật | Body hợp lý |
| --- | --- | --- | --- |
| Đọc một đơn thành công | `200 OK` | `Content-Type: application/json`, có thể có `ETag` | Biểu diễn đơn |
| Đọc tập hợp không có phần tử | `200 OK` | `Content-Type: application/json` | Tập hợp với `data: []` |
| Tạo tài nguyên hoàn tất | `201 Created` | `Location` khi xác định được URI mới; `Content-Type` nếu có body | Biểu diễn tài nguyên mới hoặc metadata phù hợp |
| Chấp nhận tác vụ xử lý sau | `202 Accepted` | Có thể có `Location` chỉ tài nguyên theo dõi | ID và trạng thái như `queued` |
| Xử lý thành công, không trả body | `204 No Content` | Có thể có `ETag` khi phù hợp | **Không có body** |
| Yêu cầu xem metadata | `200 OK` cho `HEAD` | Header tương ứng như khi `GET`, theo quy tắc HEAD | **Không có body** |
| Biểu diễn cache vẫn hợp lệ | `304 Not Modified` | Các header liên quan đến cache/validator | **Không có body** |
| Request JSON sai cú pháp | `400 Bad Request` | `Content-Type: application/problem+json` | Mô tả lỗi |
| Thiếu hoặc sai thông tin xác thực | `401 Unauthorized` | **`WWW-Authenticate`** | Mô tả lỗi, không lộ bí mật |
| Không được phép dùng method | `405 Method Not Allowed` | **`Allow`** | Mô tả lỗi nếu muốn |
| Xung đột trạng thái nghiệp vụ | `409 Conflict` | `Content-Type: application/problem+json` | Mã lỗi ổn định, trạng thái xung đột |
| Điều kiện `If-Match` không đúng | `412 Precondition Failed` | Có thể có metadata hợp lệ cho việc đối soát | Mô tả điều kiện thất bại |
| Vượt hạn mức | `429 Too Many Requests` | `Retry-After` nếu biết khoảng chờ | Mã lỗi giới hạn |
| Upstream không trả kịp gateway | `504 Gateway Timeout` | Metadata truy vết nếu có | Lỗi gateway nếu còn tạo response được |

Các trường “nổi bật” không phải danh sách header bắt buộc cho mọi trường hợp. Phản hồi `201` không nhất thiết luôn có body; `202` không tự bảo đảm có một tài nguyên job; `ETag` và cache header phụ thuộc khả năng hỗ trợ của API. Hợp đồng phải nói rõ **trường hợp cụ thể của mình**.

### Nhất quán không đồng nghĩa phải trả cùng khuôn JSON cho mọi status

Một số đội thiết kế cố gắng ép mọi response vào:

~~~json
{
  "success": true,
  "data": {},
  "error": null
}
~~~

Cách bọc body có thể có ích ở các response có nội dung, nhưng không được dùng để vi phạm HTTP. Chẳng hạn:

- `204 No Content` không được trả thêm body `{"success":true}`.
- `304 Not Modified` không được trả body `{"unchanged":true}`.
- `HEAD` không trả body ngay cả khi `GET` tương ứng có JSON.
- Response lỗi nên có schema lỗi riêng, thay vì bắt client kiểm tra từng kiểu giá trị bên trong một `200`.

Hãy dùng **status để phân loại kết quả**, **header để điều khiển cách xử lý**, rồi **body để cung cấp thông tin chi tiết cần thiết**.

## 3. Nhóm 2xx: phân biệt hoàn tất, tạo mới và mới chấp nhận xử lý

### 3.1. `200 OK`: tác vụ HTTP thành công, có thể có biểu diễn

Khi đọc một đơn:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-8"
Cache-Control: private, no-store

{
  "id": "ord_517",
  "status": "confirmed",
  "customerId": "cus_104",
  "currency": "VND",
  "totalAmountMinor": 350000
}
~~~

Ba lớp nhất quán: status biểu thị đọc thành công; `Content-Type` xác nhận body là JSON; body là **biểu diễn đơn hàng**, không phải thông báo lỗi trá hình. `Cache-Control` trong ví dụ hạn chế cache vì dữ liệu riêng tư. `ETag` cung cấp validator cho phiên bản biểu diễn nếu API hỗ trợ cập nhật có điều kiện; việc trả ETag không tự cho phép cache chia sẻ.

Nếu `GET /v1/orders?status=confirmed` không có phần tử, response có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [],
  "page": {
    "limit": 20,
    "nextCursor": null
  }
}
~~~

**Tập hợp rỗng không đồng nghĩa URI tập hợp không tồn tại.** Một `200` cùng mảng rỗng thường diễn đạt đúng hơn `404`, trừ khi chính tài nguyên tập hợp/đường dẫn không tồn tại theo hợp đồng.

### 3.2. `201 Created`: đã tạo tài nguyên mới

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-RED-01", "quantity": 2}
  ]
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_517
Content-Type: application/json

{
  "id": "ord_517",
  "status": "draft",
  "links": {
    "self": "/v1/orders/ord_517"
  }
}
~~~

`201` khẳng định một hoặc nhiều tài nguyên đã được tạo do request. Header `Location`, khi được cung cấp, xác định tài nguyên chính đã tạo; URI có thể ở dạng tương đối hoặc tuyệt đối theo quy tắc HTTP và thiết kế API. Body minh họa tài nguyên mới.

Những lỗi hợp đồng thường gặp:

- Trả `201` khi thực tế chỉ mới đưa tác vụ vào hàng đợi, chưa tạo tài nguyên được tuyên bố.
- Trả `Location` dẫn tới hostname/đường dẫn backend nội bộ mà đối tác không truy cập được.
- Trả ID trong body khác ID ở `Location`.
- Trả `201` nhưng body tuyên bố `error: "CREATE_FAILED"`.

Nếu client cần truy cập lại tài nguyên, hãy cho một URI công khai, ổn định và nhất quán với danh tính trong body.

### 3.3. `202 Accepted`: đã nhận yêu cầu, chưa cam kết kết quả cuối

Một yêu cầu xuất báo cáo lớn thường không thể xử lý trong một HTTP request ngắn:

~~~http
POST /v1/export-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reportType": "orders",
  "month": "2026-11"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/export-jobs/job_901

{
  "id": "job_901",
  "status": "queued",
  "links": {
    "self": "/v1/export-jobs/job_901"
  }
}
~~~

`202` nghĩa là yêu cầu **được chấp nhận để xử lý**, không có bảo đảm việc xử lý sẽ thành công hoặc thậm chí hoàn tất. Body `status: queued` nhất quán với điều đó. Header `Location` trong ví dụ dẫn tới tài nguyên theo dõi trạng thái **theo quy ước của API**, không phải một yêu cầu bắt buộc của `202` trong mọi hệ thống.

Sau đó client kiểm tra:

~~~http
GET /v1/export-jobs/job_901 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "completed",
  "resultUrl": "/v1/export-jobs/job_901/result"
}
~~~

**Phân biệt hai lớp trạng thái:** `200 OK` xác nhận **lần đọc trạng thái job** thành công; `status: completed` cho biết **công việc nghiệp vụ** đã hoàn tất. Không có mâu thuẫn vì hai lớp trả lời hai câu hỏi khác nhau. Nếu job thất bại, `GET` vẫn có thể trả `200` với `status: failed` và mã lỗi tác vụ, vì lần đọc tài nguyên job đã thành công. Đừng dùng `500` cho mọi lần truy vấn một job đã thất bại từ trước.

### 3.4. `204 No Content`: thành công nhưng không có body

Ví dụ cập nhật ghi chú:

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-8"

{
  "deliveryNote": "Giao sau 17 giờ"
}
~~~

~~~http
HTTP/1.1 204 No Content
ETag: "order-9"
~~~

`204` cho biết request thành công và server không trả nội dung thông điệp. `ETag` có thể cho client biết validator mới theo hợp đồng. **Không gửi JSON body, không gửi `Content-Length` trong phản hồi `204`.**

Sai:

~~~http
HTTP/1.1 204 No Content
Content-Type: application/json

{"success": true}
~~~

Đây là một mâu thuẫn giao thức. Một số client sẽ bỏ body, một số parser hoặc proxy có thể xử lý bất thường; bản thân body không được phép xuất hiện.

### 3.5. `205 Reset Content` và `206 Partial Content`

Hai mã này ít được dùng trong API JSON thông thường nhưng giúp thấy rõ cách status chi phối body:

- **`205 Reset Content`**: yêu cầu user agent đặt lại góc nhìn nhập liệu; phản hồi không được chứa nội dung. Chỉ dùng khi thực sự có ngữ nghĩa này.
- **`206 Partial Content`**: phản hồi thành công cho một phần biểu diễn theo yêu cầu Range; cần các metadata về range và kiểu nội dung phù hợp, chẳng hạn `Content-Range` khi trả một range đơn.

Ví dụ tải một phần tệp:

~~~http
GET /v1/reports/report_12/download HTTP/1.1
Range: bytes=0-99
~~~

~~~http
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Content-Range: bytes 0-99/1000
Content-Length: 100

[100 byte đầu tiên của nội dung tệp]
~~~

`206` không nên được dùng để chỉ “trả 20 phần tử trên tổng 1.000 đơn” nếu API đang phân trang bằng query và JSON; thông thường response danh sách trang là `200 OK` với metadata phân trang. `206` dành cho cơ chế partial content theo HTTP Range.

## 4. `3xx` và `304`: status không phải lúc nào cũng có JSON body

### Chuyển hướng có `Location`

Một số API dùng redirect để chỉ nguồn dữ liệu hoặc kết quả của tác vụ:

~~~http
HTTP/1.1 303 See Other
Location: /v1/export-jobs/job_901/result
~~~

`303 See Other` hướng client xem tài nguyên khác bằng request truy xuất, thường là GET trong luồng sau POST. Trong khi đó, `307 Temporary Redirect` và `308 Permanent Redirect` giữ method khi client thực hiện redirect theo ngữ nghĩa giao thức. Hành vi tự động redirect phụ thuộc thư viện, chính sách bảo mật và việc gửi lại body.

Cần cân nhắc:

- Đừng chuyển tiếp token và body đến một host không tin cậy.
- Đừng dùng redirect thay thế cơ chế idempotency của tác vụ ghi.
- Nếu API yêu cầu client theo redirect, công bố mã status và `Location` thích hợp.
- Không để gateway tạo `Location` trỏ địa chỉ nội bộ không truy cập được.

### `304 Not Modified`: biểu diễn đã lưu vẫn dùng được

Client đã lưu một biểu diễn và validator `ETag: "order-8"` có thể gửi:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "order-8"
~~~

Nếu điều kiện được đáp ứng theo ngữ nghĩa conditional GET:

~~~http
HTTP/1.1 304 Not Modified
ETag: "order-8"
Cache-Control: private, max-age=30
~~~

`304` **không có response body**; nó cung cấp metadata giúp client/cache sử dụng biểu diễn đã lưu, không phải biểu diễn mới. Vì thế:

- Client **không** gọi JSON parser trên body của `304`.
- Client phải có biểu diễn đã lưu phù hợp mới tận dụng được `304`.
- `ETag` xác định validator của biểu diễn theo quy tắc của server, không phải ID nghiệp vụ độc lập.
- Cache header phải nhất quán với dữ liệu nhạy cảm và quyền; `private` không cho phép shared cache lưu response.
- `304` không tương đương `204`: một mã nói biểu diễn đã lưu còn hợp lệ, mã kia nói thao tác thành công không có nội dung.

Không tự suy rằng mọi `GET` phải cache được. Một API có thể hạn chế hoặc cấm lưu bằng `Cache-Control` phù hợp. Nếu server không công bố cơ chế conditional request, client không được giả định `If-None-Match` luôn được hỗ trợ như mong đợi.

### `HEAD` cũng không có body

`HEAD /v1/orders/ord_517` có thể nhận `200 OK` và các header mô tả biểu diễn tương ứng, nhưng **không có nội dung phản hồi**. `Content-Length` nếu được gửi trong HEAD mô tả độ dài nội dung mà GET tương ứng sẽ truyền trong điều kiện phù hợp, chứ không phải byte body của chính HEAD. Đừng dùng “body rỗng” làm bằng chứng tài nguyên không có dữ liệu.

## 5. Mã lỗi 4xx: status và metadata phải hướng client đến cách sửa

Mã 4xx thường cho biết lỗi có liên quan đến request hoặc điều kiện truy cập. Cần phân loại để client biết sửa dữ liệu, xác thực lại, kiểm tra quyền hay giải quyết xung đột.

| Tình huống | Status thường phù hợp | Metadata cần lưu ý | Client nên làm gì? |
| --- | --- | --- | --- |
| JSON sai cú pháp | `400 Bad Request` | `Content-Type: application/problem+json` nếu có body lỗi | Sửa request |
| Token thiếu/sai | `401 Unauthorized` | **`WWW-Authenticate`** theo cơ chế auth | Xác thực lại |
| Caller đã xác thực nhưng không có quyền | `403 Forbidden` | Chính sách không tiết lộ dữ liệu | Ngừng hoặc xin quyền |
| Không tìm thấy tài nguyên | `404 Not Found` | Body lỗi ổn định nếu công bố | Kiểm tra ID hoặc sự tồn tại |
| Method không cho phép | `405 Method Not Allowed` | **`Allow`** | Chọn method được hỗ trợ |
| Client không chấp nhận kiểu phản hồi mà server cung cấp | `406 Not Acceptable` | Nội dung thương lượng `Accept` | Đổi `Accept` hoặc chọn format được hỗ trợ |
| Request gửi định dạng body không được hỗ trợ | `415 Unsupported Media Type` | Liên quan `Content-Type` request | Sửa Content-Type hoặc format gửi |
| Xung đột trạng thái tài nguyên | `409 Conflict` | Mã lỗi nghiệp vụ | Đọc lại, giải quyết xung đột |
| Điều kiện `If-Match` thất bại | `412 Precondition Failed` | ETag/precondition theo hợp đồng | Lấy biểu diễn mới và xử lý cạnh tranh |
| Nội dung đúng cú pháp nhưng không thể xử lý theo quy tắc | `422 Unprocessable Content` | Danh sách lỗi trường nếu phù hợp | Sửa dữ liệu nghiệp vụ |
| Quá nhiều request | `429 Too Many Requests` | `Retry-After` nếu có | Giảm tốc, chờ hợp lý |

Một API có thể chọn `400` cho nhiều lỗi validation thay vì dùng `422`. Điều quan trọng là **định nghĩa được tiêu chí và thực hiện nhất quán**, chứ không phải khăng khăng một mã trong mọi tình huống.

### `401` và `WWW-Authenticate`

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTH_REQUIRED"
}
~~~

Response `401` phải mang ít nhất một `WWW-Authenticate` challenge áp dụng cho tài nguyên đích theo HTTP. Header này là **metadata điều khiển xác thực**, không thể thay thế bằng `{"loginRequired":true}` trong body.

Nếu caller có token hợp lệ nhưng không được xem đơn của tổ chức khác, `403` hoặc `404` che giấu tồn tại tài nguyên có thể phù hợp theo chính sách. Không trả `401` chỉ vì một kiểm tra phân quyền thất bại nếu xác thực vẫn hợp lệ.

### `405` và `Allow`

~~~http
PUT /v1/orders/ord_517 HTTP/1.1
Content-Type: application/json

{"status": "shipped"}
~~~

Nếu API không hỗ trợ PUT cho đơn hàng:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/method-not-allowed",
  "title": "Method not allowed",
  "status": 405,
  "code": "METHOD_NOT_ALLOWED"
}
~~~

`Allow` là header **bắt buộc** trong phản hồi `405`, liệt kê những method đang được hỗ trợ cho tài nguyên đích. Danh sách trong ví dụ chỉ đúng nếu các method đó thực sự được triển khai. Không được tuyên bố `Allow: DELETE` khi tài nguyên không thể xóa theo hợp đồng.

### `409` không giống `412`

Giả sử đơn chỉ có thể hủy khi ở trạng thái `draft`. Nếu caller yêu cầu hủy đơn đã giao, lỗi nghiệp vụ có thể là `409 Conflict`:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_CANNOT_BE_CANCELLED",
  "detail": "Đơn đã hoàn tất giao hàng và không thể hủy."
}
~~~

Một trường hợp khác: caller cập nhật với `If-Match: "order-8"` nhưng biểu diễn hiện tại đã có ETag mới. Khi precondition không thỏa, `412 Precondition Failed` là mã phù hợp:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/precondition-failed",
  "title": "Precondition failed",
  "status": 412,
  "code": "RESOURCE_VERSION_MISMATCH"
}
~~~

`409` diễn đạt xung đột tài nguyên/nghiệp vụ; `412` phản ánh **điều kiện HTTP đã gửi không thỏa mãn**. Đừng trả `200` với `{"error":"VERSION_MISMATCH"}` trong hai trường hợp trên.

### `415` khác `406`

- `415 Unsupported Media Type`: server không xử lý được **định dạng request body**, ví dụ client gửi XML tới endpoint chỉ nhận JSON.
- `406 Not Acceptable`: server không có biểu diễn phản hồi phù hợp với **`Accept` của client**, trong tình huống server chọn từ chối thay vì đáp ứng.

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/xml
Accept: application/json

<order>...</order>
~~~

Nếu endpoint chỉ chấp nhận JSON, server có thể trả `415` cùng lỗi có cấu trúc. Ngược lại, request hợp lệ nhưng đặt `Accept: application/xml` trong khi API chỉ có JSON có thể dẫn đến `406` theo chính sách content negotiation.

Hợp đồng phải làm rõ `Content-Type` là **kiểu body đang gửi**, còn `Accept` là **kiểu response client mong muốn**; không nhầm lẫn hai trường.

## 6. Mã lỗi 5xx và lỗi mạng: phải giữ ranh giới kết quả nghiệp vụ

Nhóm 5xx cho biết một phía server/gateway không thể thực hiện request như mong đợi. Nhưng không phải tất cả các lỗi đều cho phép kết luận thao tác nghiệp vụ chưa xảy ra.

| Tình huống | Mã thường gặp | Ý nghĩa quan trọng |
| --- | --- | --- |
| Ứng dụng gặp lỗi không mong đợi | `500 Internal Server Error` | Server không xử lý request thành công ở tầng giao tiếp |
| Gateway nhận phản hồi upstream không hợp lệ hoặc lỗi kết nối theo triển khai | `502 Bad Gateway` | Có vấn đề giao tiếp qua trung gian |
| Dịch vụ tạm không sẵn sàng/quá tải | `503 Service Unavailable` | Có thể hỗ trợ chờ và thử lại |
| Gateway không nhận phản hồi upstream kịp thời | `504 Gateway Timeout` | Upstream có thể vẫn thực thi |
| Client timeout/reset trước khi nhận HTTP response | **Không có HTTP status code** | Trạng thái giao tiếp/hiệu ứng ghi cần đối soát |

### `503` và `Retry-After`

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "SERVICE_OVERLOADED"
}
~~~

`Retry-After: 30` gợi ý chờ **30 giây** trước khi gửi request tiếp theo theo ngữ nghĩa header. Header này cũng có thể là một HTTP-date. Không phải mọi `503` hoặc `429` đều có `Retry-After`, và nó **không bảo đảm lần thử lại sẽ thành công**.

Client cần kết hợp `Retry-After` với giới hạn retry, backoff/jitter, deadline và độ an toàn nghiệp vụ. Với `POST` có tác dụng ghi, phải xét idempotency/đối soát trước khi gửi lại.

### `504` sau khi backend đã commit

~~~mermaid
sequenceDiagram
    participant C as Client bán hàng
    participant G as Gateway
    participant O as Orders API
    participant D as Database
    C->>G: POST /orders + Idempotency-Key
    G->>O: Chuyển request
    O->>D: Ghi đơn ord_517
    D-->>O: COMMIT thành công
    Note over G: Hết upstream timeout
    G-->>C: 504 Gateway Timeout
    O--xG: Phản hồi 201 đến quá muộn
    C->>G: GET đối soát hoặc retry cùng key
    G-->>C: Xác định kết quả của ý định tạo đơn
~~~

`504` do gateway trả về **không chứng minh Orders API chưa tạo đơn**. Nếu client gửi lại POST với một idempotency key khác, có thể tạo hai đơn. Hợp đồng tích hợp nên công bố cơ chế tra cứu theo request ID, idempotency key hoặc tài nguyên tác vụ.

### Đừng tạo lỗi JSON khi chưa nhận được HTTP response

Một lỗi DNS, TLS handshake, connection reset hoặc hết deadline phía client có thể xảy ra **trước khi bất kỳ status line nào được nhận**. Client không được mặc định `status = 500` hay cố đọc `response.body.code` khi không có response. Cần phân biệt lỗi transport với lỗi HTTP để xử lý retry và cảnh báo đúng.

## 7. Body lỗi có cấu trúc phải khớp status, không che nó đi

Một cách mô tả lỗi HTTP có cấu trúc là `application/problem+json`. Ví dụ validation thất bại:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req_72c

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Validation failed",
  "status": 422,
  "detail": "Một số trường không hợp lệ.",
  "instance": "/v1/orders",
  "code": "VALIDATION_ERROR",
  "requestId": "req_72c",
  "violations": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
~~~

Các thành phần chính:

| Thành phần | Ý nghĩa |
| --- | --- |
| `type` | URI định danh **loại vấn đề**, có thể dẫn đến tài liệu; trong ví dụ là địa chỉ minh họa |
| `title` | Tóm tắt ổn định, dễ hiểu của loại vấn đề |
| `status` | Mã HTTP để tham chiếu trong body; **phải phản ánh đúng mã phản hồi trên dây nếu có field này** |
| `detail` | Diễn giải trường hợp lỗi cụ thể, có thể thay đổi hoặc bản địa hóa |
| `instance` | Định danh lần xuất hiện của vấn đề; cách dùng theo hợp đồng |
| `code` | Trường mở rộng, mã ổn định để ứng dụng xử lý |
| `requestId` | Trường mở rộng phục vụ tra cứu log, nếu API cung cấp |
| `violations` | Trường mở rộng cho các lỗi theo trường, nếu cần |

`type`, `title`, `status`, `detail` và `instance` có ngữ nghĩa trong Problem Details; các trường như `code`, `requestId` và `violations` **không bắt buộc trong đặc tả chung** mà do API tự định nghĩa. Trong phản hồi lỗi thực tế, status HTTP trên dây là nguồn phân loại đầu tiên; field `status` trong body không được dùng để sửa một status HTTP sai.

### Không dùng `detail` làm mã lỗi

Hai thông báo dưới đây có thể mang cùng mã nghiệp vụ:

~~~json
{"code":"ORDER_STATE_CONFLICT","detail":"Đơn không còn ở trạng thái draft."}
~~~

~~~json
{"code":"ORDER_STATE_CONFLICT","detail":"The order is no longer in draft status."}
~~~

Nếu client phân nhánh bằng cách so khớp `detail`, việc dịch ngôn ngữ hoặc cải thiện câu chữ có thể phá tích hợp. Nên phân nhánh theo **HTTP status + `code` ổn định**, còn `detail` để hiển thị hoặc hỗ trợ xử lý sự cố.

### Body lỗi không được làm lộ dữ liệu nhạy cảm

Không trả stack trace, SQL statement, token, thông tin xác thực, dữ liệu của tenant khác hoặc chi tiết nội bộ không cần thiết. `requestId` giúp nhân viên vận hành tìm log an toàn mà không đưa chi tiết cơ sở dữ liệu ra ngoài. Với lỗi `404` dùng để che giấu sự tồn tại tài nguyên, tránh body tiết lộ tên chủ sở hữu hoặc thông tin tài nguyên.

## 8. Content-Type, Content-Encoding và Vary phải phản ánh đúng biểu diễn

**`Content-Type` nói về định dạng body được gửi**, không phải mọi loại dữ liệu mà server biết xử lý. Những ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ord_517","status":"confirmed"}
~~~

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Bad Request","status":400}
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"

[bytes PDF]
~~~

Nếu API trả một tài liệu PDF nhưng gắn `Content-Type: application/json`, client/SDK có thể parse sai, tải sai hoặc bị trình duyệt xử lý không đúng dự kiến. Nếu body đã được nén, `Content-Encoding` phải mô tả phép biến đổi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

[gzip-compressed JSON bytes]
~~~

`Content-Type` vẫn là kiểu media của dữ liệu sau giải nén; `Content-Encoding` mô tả dạng mã hóa nội dung dùng trong truyền biểu diễn. `Vary` cho shared cache biết những request header nào ảnh hưởng đến biểu diễn được chọn. API không được gửi header `Content-Encoding: gzip` nếu body thực tế không được nén gzip.

### Bản địa hóa và `Vary: Accept-Language`

Nếu response có nội dung thay đổi theo ngôn ngữ từ `Accept-Language`, server có thể công bố `Content-Language` và `Vary: Accept-Language` theo nhu cầu. Nếu shared cache không xét biến thể ngôn ngữ, người dùng có thể nhận bản mô tả bằng ngôn ngữ của người khác.

Với API JSON, việc bản địa hóa trường `detail` của lỗi có thể chấp nhận được, nhưng **mã lỗi và ý nghĩa trạng thái không được đổi theo ngôn ngữ**.

### Content-Length không phải số ký tự JSON

`Content-Length`, khi được sử dụng, đo **số byte của content trên wire theo framing áp dụng**, không phải số ký tự Unicode. Một JSON chứa chữ tiếng Việt có thể có số byte UTF-8 lớn hơn số ký tự. Nên để thư viện HTTP tạo header này; không tự tính bằng độ dài ký tự rồi ghi vào header.

Không gửi `Content-Length` trong `204 No Content`. Các trường hợp `HEAD` và `304` có quy tắc riêng về khả năng công bố độ dài **của biểu diễn tương ứng**, nên không dùng một quy tắc “mọi response không body đều `Content-Length: 0`”.

## 9. ETag, điều kiện HTTP và tính nhất quán khi cập nhật

`ETag` là một validator cho **biểu diễn được chọn**. Nó hữu ích khi client cần tránh ghi đè hoặc giảm tải khi đọc lại tài nguyên. Tuy nhiên, contract phải nhất quán giữa ETag, method, precondition và status.

### Quy trình cập nhật có điều kiện

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Orders API
    C->>A: GET /orders/ord_517
    A-->>C: 200 + ETag: "order-8" + JSON
    C->>A: PATCH + If-Match: "order-8"
    alt ETag còn phù hợp
        A-->>C: 204 No Content + ETag: "order-9"
    else ETag không còn phù hợp
        A-->>C: 412 Precondition Failed
    end
~~~

Ý nghĩa:

- `GET` trả một validator của biểu diễn hiện tại.
- `If-Match` yêu cầu server áp dụng request **chỉ nếu precondition thỏa** theo quy tắc giao thức.
- Nếu validator đã đổi và precondition không thỏa, `412` báo yêu cầu cập nhật bị chặn.
- Nếu cập nhật thành công, server có thể cung cấp `ETag` mới, gồm cả khi dùng `204` nếu đáp ứng các điều kiện HTTP.

Không dùng `304` thay `412` cho thao tác cập nhật. `304` thuộc ngữ nghĩa conditional retrieval khi client đã có biểu diễn cache phù hợp; `412` thuộc việc một precondition không thỏa. `If-Match` dùng **so sánh mạnh** theo HTTP, do đó weak ETag không thể được xử lý như strong validator cho điều kiện này.

### ETag không phải một loại ID tài nguyên

Một order có ID `ord_517` suốt vòng đời, nhưng ETag có thể thay khi biểu diễn thay đổi. Không dùng `ETag: "order-8"` làm ID vĩnh viễn của đơn và không mặc định mọi trường cập nhật đều khiến ETag đổi theo một quy tắc có thể đoán được.

### Đừng báo thành công khi cập nhật đã bị từ chối

Sai:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"updated":false,"reason":"VERSION_MISMATCH"}
~~~

Nếu API xác nhận yêu cầu sửa **không được áp dụng do `If-Match` thất bại**, `412` là lựa chọn rõ và có thể tương tác tốt hơn. Trường hợp xung đột nghiệp vụ không dùng `If-Match` có thể phù hợp `409`. Các client phụ thuộc vào status có thể xử lý đúng mà không cần suy đoán từ một trường boolean.

## 10. Cache-Control và tính riêng tư của response

Mã `200` không tự nói dữ liệu có thể được cache an toàn. Header cache phải phản ánh quyền và độ mới dữ liệu đã cam kết.

| Dữ liệu | Chính sách cân nhắc | Vì sao |
| --- | --- | --- |
| Danh mục sản phẩm công khai ít đổi | `Cache-Control: public, max-age=60` nếu phù hợp | CDN/shared cache có thể giảm tải |
| Đơn hàng chứa thông tin khách | `Cache-Control: private` hoặc `no-store` tùy yêu cầu | Tránh shared cache cung cấp dữ liệu chéo người dùng |
| Token, mã khôi phục, thông tin cực kỳ nhạy cảm | `Cache-Control: no-store` | Không lưu trong cache |
| Trạng thái thanh toán cần đối soát mới | Chính sách đọc tươi phù hợp và có thể `no-store` | Không trả trạng thái cũ làm thay đổi quyết định |
| Phản hồi không đổi có ETag | `304` đúng validator và các metadata cần thiết | Tái sử dụng biểu diễn đã có mà không trả body |

`private` và `no-store` có ý nghĩa khác nhau: `private` giới hạn cache chia sẻ, còn `no-store` cấm lưu theo các quy tắc caching. Không dùng `private` như một cơ chế xác thực; bên nhận vẫn phải kiểm tra token và phân quyền tài nguyên.

### Không bật cache chỉ để đạt latency thấp

Cache có thể làm API nhanh hơn nhưng gây sai nghiệp vụ nếu client cần nhìn thấy thay đổi ngay sau ghi. Phải xác định độ mới dữ liệu, invalidate khi cần, cache key có xét đầy đủ query/header ảnh hưởng nội dung, và các quy tắc phân tách người dùng/tenant. Khi có `Vary`, cache phải tôn trọng các header mà server xác định.

Một response từ cache vẫn có thể là `200 OK` dù backend không xử lý request đó trong lần gọi này. Khi phân tích sự cố, cần kết hợp log client, gateway/CDN và backend.

## 11. Retry-After, Location, Allow và WWW-Authenticate: header điều khiển hành động tiếp theo

Bốn header này cho thấy vì sao metadata không phải phần trang trí có thể bỏ qua:

| Header | Đi kèm tình huống | Chỉ dẫn thực tế |
| --- | --- | --- |
| `Location` | `201`, `3xx` và các trường hợp API khác theo hợp đồng | URI tài nguyên mới hoặc đích chuyển hướng |
| `Retry-After` | Thường gặp với `429`, `503`, có ngữ nghĩa riêng với redirect nhất định | Thời điểm/khoảng chờ gợi ý trước hành động tiếp |
| `Allow` | **Bắt buộc với `405`** | Tập method được hỗ trợ cho tài nguyên đích |
| `WWW-Authenticate` | **Bắt buộc với `401`** | Challenge xác thực cần thiết |

### Những mâu thuẫn cần tránh

- `201` + `Location: /orders/ord_517`, nhưng body có `id: "ord_518"`.
- `303 See Other` mà không cung cấp `Location` cần thiết để client biết đích chuyển hướng.
- `405` nhưng thiếu `Allow`, hoặc `Allow` liệt kê method không thực sự cho phép.
- `401` nhưng thiếu `WWW-Authenticate` và chỉ trả lỗi trong JSON.
- `429` + `Retry-After: 60` trong khi body lại yêu cầu retry ngay lập tức, không có quy tắc rõ ràng.
- `204` nhưng có `Content-Type: application/json` và body JSON.
- Response `200` có ETag mới, nhưng response `304` cho cùng validator dùng cache metadata mâu thuẫn.

Không phải mọi status bắt buộc phải mang tất cả các header. Hợp đồng cần xác định **header nào luôn có, header nào tùy chọn, client sẽ làm gì nếu vắng mặt**.

## 12. Ba luồng tích hợp từ request đến kết quả nhất quán

### Luồng A — Tạo đơn, nhận URI và đọc lại

~~~mermaid
sequenceDiagram
    participant C as Sales client
    participant O as Orders API
    C->>O: POST /orders
    O-->>C: 201 Created + Location: /orders/ord_517
    C->>O: GET /orders/ord_517
    O-->>C: 200 OK + JSON id=ord_517
~~~

Bất biến cần giữ:

1. `201` nói rõ việc tạo tài nguyên đã hoàn tất.
2. `Location`, ID trong body và tài nguyên trả từ `GET` cùng chỉ **một đơn hàng**.
3. Nếu gặp lỗi sau khi backend commit, client dùng idempotency key hoặc tham chiếu ngoài để đối soát, không tự tạo ý định mới.
4. Đọc tài nguyên tuân thủ phân quyền, không chỉ dựa vào việc biết URI.

### Luồng B — Tác vụ dài, phân biệt chấp nhận và kết quả cuối

~~~mermaid
sequenceDiagram
    participant C as Reporting client
    participant A as Export API
    C->>A: POST /export-jobs
    A-->>C: 202 Accepted + jobId
    loop Khi chưa đến trạng thái cuối
        C->>A: GET /export-jobs/job_901
        A-->>C: 200 OK + job.status=running
    end
    C->>A: GET /export-jobs/job_901
    A-->>C: 200 OK + job.status=completed
~~~

Bất biến:

- `202` không nói job đã hoàn tất.
- `200` cho lần đọc trạng thái job không đồng nghĩa job nghiệp vụ thành công.
- Body định nghĩa trạng thái `queued`, `running`, `completed`, `failed` và đường lấy kết quả theo hợp đồng.
- Client có giới hạn polling, timeout, retry và cách đối soát sau gián đoạn.

### Luồng C — Cạnh tranh cập nhật, cache validator và precondition

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant O as Orders API
    A->>O: GET order
    O-->>A: 200 + ETag "order-8"
    B->>O: PATCH order + If-Match "order-8"
    O-->>B: 204 + ETag "order-9"
    A->>O: PATCH order + If-Match "order-8"
    O-->>A: 412 Precondition Failed
    A->>O: GET để đọc lại
    O-->>A: 200 + ETag "order-9"
~~~

Bất biến:

- Request của A không được báo `200` thành công khi precondition đã thất bại.
- A phải quyết định cách giải quyết xung đột sau khi đọc phiên bản mới.
- `ETag` mới mô tả validator mới; không cần tự suy đoán cấu trúc chuỗi ETag.
- Lỗi nghiệp vụ riêng như đơn không còn cho sửa có thể dùng `409` và mã lỗi ứng dụng.

## 13. Mẫu phản hồi sai và cách sửa

| Mẫu sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| `200` + `{"success":false,"error":"NOT_FOUND"}` | HTTP báo thành công nhưng body báo thất bại | `404` với body lỗi |
| `201` + `{"status":"queued"}` khi chưa tạo tài nguyên nào | Nhầm chấp nhận với đã tạo | `202` + URI/status theo dõi nếu có |
| `204` + `{"message":"deleted"}` | `204` cấm response body | Bỏ body hoặc chọn status có body |
| `304` + JSON resource mới | `304` không mang body | Dùng `200` để gửi biểu diễn mới |
| `401` không có `WWW-Authenticate` | Thiếu metadata xác thực cần có | Bổ sung challenge thích hợp |
| `405` không có `Allow` | Vi phạm nghĩa vụ HTTP của mã `405` | Liệt kê method được hỗ trợ |
| `200` + `Content-Type: application/pdf` nhưng body là JSON | Metadata không khớp byte body | Gửi đúng Content-Type hoặc đúng format |
| `409` + body nói `"created":true` | Mâu thuẫn kết quả request | Mã lỗi và body cùng mô tả xung đột |
| `429` + body khuyên retry ngay, header bảo đợi | Client không biết ưu tiên cái gì | Một chính sách retry nhất quán |
| `503` + error code `INVALID_FIELD` | Nhầm lỗi tạm thời phía dịch vụ với lỗi request | Dùng 4xx cho lỗi client |
| `504` + body khẳng định `"orderNotCreated":true` khi không biết kết quả | Gateway không có đủ thông tin về commit | Nói kết quả chưa chắc chắn; cung cấp đối soát |
| `200` cho JSON chứa dữ liệu tenant khác, chỉ dùng `Cache-Control: private` | Header cache không thay thế phân quyền | Kiểm tra quyền theo tài nguyên, sửa cache key |

### Phản hồi “body đúng schema” nhưng status sai vẫn là lỗi

Giả sử body lỗi tuân thủ mọi trường trong Problem Details, nhưng server vẫn trả `HTTP/1.1 200 OK`. Client HTTP có thể coi yêu cầu thành công, metric lỗi bị đếm thiếu và retry policy không kích hoạt. **Chỉ kiểm tra JSON Schema là chưa đủ**: contract test phải kiểm tra status line và headers cùng body.

## 14. Viết kiểm tra hợp đồng cho cả ba lớp

Một bộ test tốt nên xác minh **bất biến giữa status, header và body**, không chỉ xem endpoint trả mã 2xx. Có thể mô hình hóa một hàm test ứng dụng:

~~~python
def assert_response_contract(response, expected_status):
    assert response.status_code == expected_status

    # Các status không được có response body.
    if response.status_code in (204, 205, 304):
        assert response.content == b""

    # Mã 405 phải nêu method đang được hỗ trợ.
    if response.status_code == 405:
        assert "Allow" in response.headers

    # Mã 401 phải có challenge phù hợp.
    if response.status_code == 401:
        assert "WWW-Authenticate" in response.headers

    # Nếu dùng Problem Details, status trong body phải khớp.
    content_type = response.headers.get("Content-Type", "").split(";")[0]
    if content_type == "application/problem+json":
        problem = response.json()
        if "status" in problem:
            assert problem["status"] == response.status_code
~~~

Đây là **mã giả Python theo giao diện response tương tự một số HTTP client**; cần điều chỉnh theo thư viện cụ thể. Test không bao quát mọi quy tắc HTTP (ví dụ HEAD, framing, redirect, header bắt buộc theo extension), nhưng cho thấy cách kiểm tra nhất quán đa lớp.

### Ma trận test gợi ý cho API đơn hàng

| Ca kiểm tra | Request | Status dự kiến | Header/body cần xác nhận |
| --- | --- | --- | --- |
| Đọc đơn hợp lệ | `GET /orders/ord_517` | `200` | JSON ID đúng, Content-Type đúng |
| Đọc tập hợp rỗng | `GET /orders?status=unknown` | `200` nếu bộ lọc hợp lệ | `data: []`, không báo lỗi “not found” |
| Tạo đơn | `POST /orders` | `201` | `Location`/ID/body cùng một tài nguyên |
| Tạo job lâu | `POST /export-jobs` | `202` | `jobId` và trạng thái chưa hoàn tất |
| Cập nhật không trả body | `PATCH /orders/ord_517` | `204` | Body rỗng; ETag nếu có |
| Conditional GET không đổi | `GET` + `If-None-Match` | `304` | Không có body, validator hợp lệ |
| Token thiếu | `GET /orders/ord_517` | `401` | `WWW-Authenticate` |
| Sai method | `PUT` vào endpoint không hỗ trợ | `405` | `Allow` đúng |
| Sai request media type | `POST` với XML không hỗ trợ | `415` | Mã lỗi định dạng |
| Cạnh tranh cập nhật | `PATCH` + ETag cũ | `412` | Body lỗi có mã precondition |
| Vượt giới hạn | Gửi quá quota | `429` | `Retry-After` nếu chính sách có cung cấp |
| Upstream timeout sau commit | `POST` vào hệ thống được tạo lỗi thử nghiệm | `504` hoặc timeout phía client | Không khẳng định tác vụ chưa xảy ra; đối soát an toàn |
| Tạo phản hồi lỗi | Request vi phạm nghiệp vụ | `4xx` phù hợp | Problem `status` khớp HTTP, `code` ổn định |

### Kiểm tra thay đổi qua gateway và proxy

Trong tích hợp thực tế, gateway có thể tự tạo `401`, `429`, `502`, `503` hoặc `504`. Backend có thể trả Problem Details chuẩn nhưng gateway trả HTML error page do mặc định. Cần kiểm tra **qua public API endpoint**, không chỉ test handler trực tiếp.

Các câu hỏi cần thử:

- Gateway có giữ đúng `Content-Type`, `Location`, `ETag` và các header quan trọng không?
- Response `201` có trỏ host/URI công khai thay vì host nội bộ không?
- `401` do gateway tạo có `WWW-Authenticate` hợp lệ không?
- `429` do rate limiter tạo có schema lỗi phù hợp hoặc có ngoại lệ được tài liệu hóa không?
- Khi kết nối đứt giữa body, client có phân biệt lỗi đọc dữ liệu với `200` thành công không?
- Cache có trả đúng `304`, `Vary` và bảo vệ dữ liệu theo tenant không?
- Khi API đang rolling deploy, các replica có cùng ngữ nghĩa status/header/body không?

Nếu gateway không thể cung cấp cùng schema JSON trong mọi tình huống, **hợp đồng phải nêu ngoại lệ một cách trung thực** và client cần có fallback xử lý khi gặp phản hồi lỗi không đúng định dạng mong đợi.

## 15. Phiên bản hóa và thay đổi hợp đồng không chỉ ở body

Nhiều đội xem thay đổi tương thích chỉ là “JSON có thêm trường hay không”. Nhưng thay đổi status hoặc header cũng có thể làm hỏng client.

Ví dụ:

- Đổi từ `201 Created` sang `200 OK` khi tạo tài nguyên có thể phá logic chờ `Location`.
- Đổi từ `202 Accepted` sang `200 OK` rồi giữ body `queued` có thể khiến client nghĩ nghiệp vụ đã hoàn tất nếu hợp đồng không nêu rõ.
- Bỏ `ETag` khỏi response làm hỏng flow dùng `If-Match`.
- Đổi `409` thành `200` với body lỗi làm sai phân nhánh retry.
- Đổi `Content-Type` từ `application/json` sang `text/plain` dù body vẫn trông như JSON khiến một số client từ chối parse.
- Bỏ `Retry-After` khi previously promised khiến client khó điều tiết.
- Thay `Location` sang URI mới hoặc host khác có thể làm hỏng tham chiếu đã lưu.
- Đổi chính sách `Cache-Control` có thể ảnh hưởng độ mới dữ liệu và việc lộ dữ liệu.

Một quy tắc có tính tương thích cần xét **phía tiêu thụ cũ**: client đã được phép dựa vào status/header nào, điều gì là tùy chọn, và đường di chuyển nếu quy tắc thay đổi. OpenAPI có thể ghi status, content type, headers và schema lỗi, nhưng các bảo đảm nghiệp vụ như “`202` không phải hoàn tất” vẫn cần tài liệu giải thích cùng kiểm thử.

### Trích đoạn OpenAPI để thể hiện ba lớp

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo đơn hàng
      responses:
        '201':
          description: Đã tạo đơn hàng
          headers:
            Location:
              description: URI của đơn hàng vừa tạo
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
        '400':
          description: Yêu cầu không hợp lệ
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type:
                    type: string
                  title:
                    type: string
                  status:
                    type: integer
~~~

Đây chỉ là **trích đoạn minh họa**, chưa bao gồm request body, security scheme, các status khác và schema lỗi đầy đủ. Điểm quan trọng là OpenAPI không chỉ mô tả JSON; nó cần công bố **mã phản hồi và header gắn với mã đó**.

## 16. Quy trình ra quyết định khi thiết kế một response

~~~mermaid
flowchart TD
    A["Kết quả một request"] --> B{"Có HTTP response hoàn chỉnh?"}
    B -->|"Không: timeout/reset"| X["Báo lỗi transport<br/>không bịa HTTP status"]
    B -->|"Có"| C{"Request được xử lý thành công?"}
    C -->|"Không"| D{"Lỗi caller/precondition?"}
    D -->|"Có"| E["4xx đúng loại + metadata cần thiết<br/>+ lỗi có cấu trúc nếu có body"]
    D -->|"Không"| F["5xx phù hợp / gateway status<br/>+ thông tin đối soát an toàn"]
    C -->|"Có"| G{"Tạo tài nguyên hoàn tất?"}
    G -->|"Có"| H["201 + Location nếu phù hợp<br/>+ body tài nguyên nếu gửi"]
    G -->|"Không"| I{"Chỉ mới chấp nhận xử lý sau?"}
    I -->|"Có"| J["202 + trạng thái / URI theo dõi"]
    I -->|"Không"| K{"Có cần trả biểu diễn?"}
    K -->|"Có"| L["200 + Content-Type + body đúng schema"]
    K -->|"Không"| M["204 + không có body"]
~~~

Đây là lưu đồ cho các tình huống phổ biến; HTTP còn có `3xx`, `206`, `304`, `205` và các mã khác với quy tắc riêng. Không dùng lưu đồ để áp đặt status cho mọi nghiệp vụ mà không xem phương thức, yêu cầu điều kiện và hợp đồng.

**Quy trình áp dụng thực tế:**

1. Xác định **ý nghĩa nghiệp vụ** và method của request.
2. Xác định trạng thái giao tiếp: thành công, được chấp nhận xử lý, redirect, lỗi request, lỗi server hoặc không có response.
3. Chọn **status cụ thể** theo HTTP semantics, không dựa vào thói quen luôn trả `200`.
4. Liệt kê **headers cần/được dùng** cho status đó: `Location`, `ETag`, `WWW-Authenticate`, `Allow`, `Retry-After`, `Content-Type`, `Cache-Control`...
5. Quy định **có body hay không**. Nếu có, chọn schema success/error tương ứng và giới hạn dữ liệu.
6. Xác định cơ chế **client xử lý tiếp**: đọc lại, poll job, sửa request, xác thực lại, retry có điều kiện hoặc đối soát.
7. Viết contract tests khẳng định **status–header–body không mâu thuẫn**.
8. Kiểm chứng qua API gateway, cache/proxy và nhiều phiên bản backend trước khi công bố.

## 17. Tự luyện: tìm lỗi nhất quán của phản hồi

**Tình huống A.** Client gọi `POST /v1/orders`, nhận:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"id":"ord_517","status":"completed"}
~~~

Có thể khẳng định đã tạo đơn thành công không?

**Gợi ý:** Không chỉ dựa vào mẫu này. `202` chỉ nói đã nhận để xử lý; `status: completed` có thể là trạng thái nghiệp vụ, nhưng nếu server thực sự đã tạo xong đơn và muốn cam kết hoàn tất ngay tại request, `201` thường rõ hơn. Cần kiểm tra ý nghĩa của `id`, tài nguyên theo dõi và contract để tránh “hoàn tất” mơ hồ.

**Tình huống B.** Client gửi `PATCH` thành công, nhận `204 No Content` và sau đó gặp lỗi JSON parse vì response không có body. Sai ở đâu?

**Gợi ý:** Client sai khi buộc parse JSON trong mọi response. Với `204`, body phải rỗng. API cũng không được gửi JSON vào `204` chỉ để làm hài lòng parser.

**Tình huống C.** `GET` với `If-None-Match` trả `304` nhưng server gửi body JSON mới. Có nên coi đây là một phiên bản tài nguyên mới?

**Gợi ý:** Không. `304` không có body; nếu cần trả biểu diễn mới, response phải theo mã cho phép body, thông thường `200`. Đây là lỗi hợp đồng cần sửa.

**Tình huống D.** `GET` dùng token đã hết hạn, server trả `401` kèm body `{"code":"TOKEN_EXPIRED"}` nhưng không có `WWW-Authenticate`. Response đã đủ chưa?

**Gợi ý:** Chưa. Theo HTTP, `401` cần challenge `WWW-Authenticate` phù hợp; mã lỗi body không thay thế header.

**Tình huống E.** `PATCH` với ETag cũ bị từ chối. Nên dùng `409` hay `412`?

**Gợi ý:** Nếu server từ chối vì `If-Match` không thỏa, `412 Precondition Failed` phù hợp. Nếu điều kiện HTTP không phải nguyên nhân mà tài nguyên đang xung đột trạng thái nghiệp vụ, `409 Conflict` có thể phù hợp.

**Tình huống F.** Gateway nhận POST tạo thanh toán, backend đã commit nhưng gateway trả `504`. Client nên tạo request mới với idempotency key mới?

**Gợi ý:** Không. Kết quả nghiệp vụ chưa chắc chắn. Dùng cùng key cho cùng ý định theo hợp đồng hoặc tra cứu kết quả trước khi tạo giao dịch mới.

**Tình huống G.** Đối tác gửi `Accept: application/json`, server trả `200 OK`, `Content-Type: text/html` và một trang HTML thông báo lỗi. Có nhất quán không?

**Gợi ý:** Không. Nội dung thực tế là thông báo lỗi nhưng status thành công; việc trả HTML thay JSON cũng trái kỳ vọng nếu contract công bố JSON. Cần status lỗi phù hợp, `Content-Type` đúng thực tế và cấu hình gateway/error handler thống nhất.

## 18. Checklist trước khi công bố hợp đồng status–header–body

- [ ] Mỗi tình huống nghiệp vụ có **mã HTTP đúng ý nghĩa**, không che lỗi bằng `200 + success=false`.
- [ ] Phân biệt `200`, `201`, `202` và `204` theo hoàn tất, tạo mới, chấp nhận xử lý và không có body.
- [ ] `204`, `205`, `304` và phản hồi `HEAD` không có body; `204` không kèm `Content-Length`.
- [ ] `201` cung cấp thông tin truy cập tài nguyên mới nhất quán; `Location` nếu có không trỏ hệ thống nội bộ.
- [ ] `202` có cách theo dõi hoặc diễn giải tiến trình rõ ràng, không tuyên bố hoàn tất ngoài ý muốn.
- [ ] `304` dùng đúng với conditional retrieval, validator và cache metadata hợp lệ.
- [ ] `401` có `WWW-Authenticate`; `405` có `Allow`; `429`/`503` dùng `Retry-After` theo chính sách đã công bố.
- [ ] `409` và `412` được phân biệt theo xung đột nghiệp vụ và thất bại precondition.
- [ ] `415` và `406` phản ánh đúng chiều **request Content-Type** và **response Accept**.
- [ ] Mọi body có `Content-Type` khớp định dạng byte thực, kể cả nén/metadata khi áp dụng.
- [ ] Body lỗi có schema có cấu trúc, `code` ổn định và `status` khớp HTTP status nếu trường này được gửi.
- [ ] Response lỗi không chứa dữ liệu bí mật, stack trace hoặc thông tin tài nguyên không được phép xem.
- [ ] Cache header tương thích với độ mới dữ liệu, phân quyền theo user/tenant và cơ chế ETag.
- [ ] Timeout/reset không bị gán giả thành `500` và thao tác ghi sau `504` có đường đối soát.
- [ ] Header `Location`, `ETag`, `Retry-After` và `Cache-Control` không mâu thuẫn với body.
- [ ] Đã viết test cho bộ ba **status–headers–body** qua public API, gateway/cache và các phiên bản backend.
- [ ] Việc thay đổi status, header hoặc schema đã được đánh giá theo khả năng tương thích của client cũ.

## Ghi nhớ

Một HTTP response có **ba tầng ý nghĩa cần đồng thuận**: **status code** phân loại kết quả giao tiếp, **headers** đưa ra metadata và chỉ dẫn xử lý, **body** mô tả tài nguyên hoặc lỗi nghiệp vụ. `201` không giống `202`; `204` và `304` không chứa body; `401` và `405` cần các header giao thức tương ứng; `409` khác `412`; và `504` không khẳng định hiệu ứng ghi chưa xảy ra.

API tích hợp đáng tin cậy không bắt client “đoán xem status hay JSON mới đúng”. Hãy xác định trước **bất biến giữa status, header và body**, thể hiện chúng trong tài liệu/OpenAPI và kiểm thử từ đầu ngoài qua gateway. Như vậy client có thể xử lý **thành công, lỗi, cache, retry, phân quyền và thay đổi phiên bản** theo một hợp đồng nhất quán.
