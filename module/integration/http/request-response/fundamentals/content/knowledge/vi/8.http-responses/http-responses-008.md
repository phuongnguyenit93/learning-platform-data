# Thông báo lỗi có cấu trúc và thông tin chẩn đoán cho người gọi

Khi một HTTP request thất bại, client cần biết **đã xảy ra chuyện gì**, **có thể sửa hoặc thử lại hay không** và **cần cung cấp thông tin nào cho đội vận hành**. Một dòng `HTTP/1.1 422 Unprocessable Content` chỉ cho biết loại kết quả ở cấp HTTP; còn chuỗi `"Có lỗi xảy ra"` không đủ để chương trình xác định trường dữ liệu nào sai hay lỗi có thể khắc phục thế nào.

Một phản hồi lỗi hữu ích kết hợp ba lớp thông tin:

1. **HTTP status code** phản ánh ngữ nghĩa của request: `400`, `401`, `404`, `409`, `422`, `429`, `500`, `503`...
2. **Response headers** cung cấp thông tin giao thức như `Content-Type`, `WWW-Authenticate`, `Retry-After` và mã tương quan request khi hệ thống quy định.
3. **Response body có cấu trúc** diễn giải loại lỗi, một mã lỗi ổn định cho ứng dụng, chi tiết an toàn cho người dùng và dữ liệu chẩn đoán có thể dùng khi liên hệ hỗ trợ.

Ví dụ:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/problem+json

HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-8f31c2
Connection: close

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "Không tìm thấy đơn hàng có thể truy cập bằng mã đã cung cấp.",
  "instance": "/problems/occurrences/req-8f31c2",
  "code": "ORDER_NOT_FOUND",
  "requestId": "req-8f31c2"
}
```

Client nhận đúng mã HTTP `404`; có thể dùng `code` để hiển thị tình huống riêng, và cung cấp `requestId` khi báo sự cố. Client **không cần** biết bảng cơ sở dữ liệu nào đã được truy vấn, stack trace của server hoặc token xác thực của người gọi.

Bài này thuộc chương **Phản hồi HTTP** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trọng tâm là đọc thông điệp HTTP đúng ngữ nghĩa từ URL, method, status, headers và body, rồi áp dụng cho cache, redirect, content negotiation và các lỗi truyền tải trong giao tiếp client–server.

## 1. Vì sao thông báo lỗi cần có cấu trúc?

So sánh ba cách trả lỗi cùng một tình huống:

```text
A. HTTP/1.1 422 Unprocessable Content
   Body: Có lỗi xảy ra.

B. HTTP/1.1 200 OK
   Body: {"success":false,"message":"Invalid"}

C. HTTP/1.1 422 Unprocessable Content
   Content-Type: application/problem+json
   Body: {"type":".../validation-error",
          "title":"Validation failed",
          "status":422,
          "code":"INPUT_VALIDATION_FAILED",
          "errors":[{"pointer":"/quantity","code":"MUST_BE_POSITIVE"}]}
```

Phương án A có mã HTTP phù hợp, nhưng body quá mơ hồ để sửa request. Phương án B có nguy cơ khiến HTTP client, proxy, bộ giám sát và logic `response.ok` hiểu rằng request thành công dù thao tác đã bị từ chối. Phương án C giữ **ngữ nghĩa HTTP** và bổ sung **dữ liệu máy có thể đọc**, giúp client đưa người dùng tới đúng trường cần chỉnh.

Mỗi thành phần đảm nhiệm một việc:

| Thành phần | Dùng để làm gì? | Không nên dùng để làm gì? |
|---|---|---|
| HTTP status code | Phân loại kết quả request theo HTTP | Nhét mã nghiệp vụ dài như `ORDER_STOCK_CONFLICT` vào status line |
| `Content-Type` | Quy định cách diễn giải body lỗi | Đoán mặc định rằng mọi lỗi đều có JSON |
| `type` hoặc `code` | Phân loại lỗi ổn định theo contract | Phụ thuộc vào câu tiếng Việt/Anh thay đổi theo giao diện |
| `title`/`detail` | Giải thích dễ hiểu cho người đọc | Tiết lộ stack trace, đường dẫn nội bộ, SQL hoặc token |
| `instance`/`requestId` | Liên hệ một sự cố cụ thể với log/trace có quyền truy cập | Cho phép khách hàng đọc log nội bộ trực tiếp |
| `Retry-After` | Chỉ dẫn thời điểm/khoảng chờ khi có ý nghĩa | Tự động đảm bảo retry sẽ thành công |

### 1.1. Ba loại thất bại cần phân biệt

| Loại | Ví dụ | Có HTTP response đáng tin cậy không? |
|---|---|---|
| **Lỗi được biểu diễn bằng HTTP** | `404 Not Found`, `422 Unprocessable Content`, `503 Service Unavailable` | Có, nếu đã nhận và giải mã phản hồi |
| **Lỗi contract/body** | Nhận `200` nhưng JSON thiếu trường bắt buộc; nhận `500` với HTML trong khi client chờ Problem Details | Có thể có status, nhưng body không đúng kỳ vọng |
| **Lỗi truyền tải** | DNS thất bại, TLS handshake lỗi, timeout trước headers, stream ngắt khi nhận body | Có thể **không có** HTTP status hoặc nội dung chưa hoàn chỉnh |

Không tạo một object giả `{"status":500}` để biểu diễn mọi exception mạng rồi khẳng định server thật sự trả `500`. Client cần phân biệt **lỗi HTTP đã nhận** và **lỗi khi chưa nhận được response hoàn chỉnh**.

### 1.2. HTTP error khác kết quả nghiệp vụ không thuận lợi

`GET /v1/eligibility` trả `200 OK` với `{"eligible":false}` có thể là **truy vấn đánh giá thành công**, câu trả lời là “không đủ điều kiện”. Ngược lại, `POST /v1/orders` bị từ chối do xung đột trạng thái có thể phù hợp với `409 Conflict` và một body lỗi có cấu trúc.

Phải đọc **ý định của method, endpoint và API contract** trước khi quyết định dùng `2xx` hay `4xx`. Đừng chọn mã chỉ theo cảm giác “kết quả vui hay buồn”.

## 2. Problem Details: chuẩn biểu diễn lỗi HTTP

**Problem Details for HTTP APIs** được mô tả trong **RFC 9457**. Kiểu dữ liệu thông dụng nhất là `application/problem+json`. Đây là một định dạng chung để mô tả **vấn đề phát sinh khi xử lý HTTP request**, tránh việc mỗi API tự chế một cấu trúc lỗi hoàn toàn khác.

Một Problem Details JSON có thể có năm member chuẩn:

| Member | Kiểu | Ý nghĩa |
|---|---|---|
| `type` | URI reference (chuỗi) | Định danh **loại vấn đề**, dùng làm khóa diễn giải ngữ nghĩa lỗi |
| `title` | Chuỗi | Tóm tắt dễ đọc của **loại vấn đề**, thông thường không đổi giữa các lần xảy ra (trừ bản địa hóa) |
| `status` | Số | Mã HTTP do nơi tạo body gắn vào; **mang tính tư vấn** nếu phản hồi thực tế đã bị tầng trung gian đổi status |
| `detail` | Chuỗi | Giải thích cụ thể, phù hợp và an toàn về **lần xảy ra vấn đề này** |
| `instance` | URI reference (chuỗi) | Định danh **lần xuất hiện cụ thể** của vấn đề, nếu hệ thống cung cấp |

Các member này **không phải tất cả đều bắt buộc phải xuất hiện**. Khi `type` không được cung cấp, loại vấn đề mặc định là `about:blank`. Các member được API bổ sung ngoài tập chuẩn gọi là **extension members**, ví dụ `code`, `errors` hay `requestId`.

Ví dụ một lỗi xác thực đầu vào:

```json
{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "detail": "Có 2 trường không thỏa điều kiện của thao tác.",
  "instance": "/problems/occurrences/req-74a2",
  "code": "INPUT_VALIDATION_FAILED",
  "requestId": "req-74a2",
  "errors": [
    {"pointer": "/email", "code": "INVALID_EMAIL"},
    {"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
```

Trong đó `code`, `requestId` và `errors` là **quy ước do API định nghĩa**, không phải member chuẩn có sẵn trong mọi Problem Details. Client không nên giả định bất kỳ API nào dùng RFC 9457 cũng tự động trả đúng các extension này.

### 2.1. Type là định danh ổn định, không phải URL bắt buộc phải gọi

`type` nên đại diện cho **một loại lỗi có ngữ nghĩa ổn định**. Dạng URI HTTPS dẫn đến trang tài liệu cho con người là một lựa chọn hữu ích:

```text
https://api.example.test/problems/input-validation
https://api.example.test/problems/order-conflict
https://api.example.test/problems/rate-limit-exceeded
```

Client có thể so sánh giá trị URI đã được tài liệu hóa để phân loại lỗi. URI `type` **không tự yêu cầu client gửi request tới nó** mỗi khi xuất hiện lỗi. Nếu URI đó có trang tài liệu, trang cần mô tả điều kiện xảy ra, cách xử lý và tính ổn định của loại lỗi.

Đừng tạo một URI `type` mới cho từng request thất bại; việc đó biến loại lỗi thành định danh sự kiện và làm client khó phân nhánh.

### 2.2. About:blank và lỗi HTTP thông thường

Đôi khi một lỗi không cần một loại vấn đề riêng ngoài ý nghĩa mã HTTP:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Connection: close

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
```

`about:blank` cho biết vấn đề **không có ngữ nghĩa bổ sung ngoài HTTP status code**. Nó không đồng nghĩa URL không tồn tại và cũng không phải dấu hiệu trình duyệt đang mở trang trống.

Với `about:blank`, `title` nên thể hiện cụm mô tả được khuyến nghị của HTTP status tương ứng (có thể bản địa hóa), chẳng hạn `Not Found` cho `404`. Dù title viết bằng ngôn ngữ nào, logic máy nên dựa trên **status code và loại lỗi**, không parse câu chữ trong title.

### 2.3. Mã HTTP trong status line và member status trong JSON

Trong HTTP/1.1, mã quyết định ngữ nghĩa giao thức là `404` trong:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
```

Member `"status": 404` bên trong JSON chỉ là **bản mô tả của mã đó do server ghi vào**. Nếu chúng khác nhau do lỗi triển khai hoặc proxy thay đổi response:

```text
HTTP status thực nhận: 502 Bad Gateway
Body do upstream từng tạo: {"status": 500, ...}
```

Client phải dùng **status HTTP thực nhận** để xử lý ở cấp giao thức và coi khác biệt là dấu hiệu cần chẩn đoán. Không thay status HTTP bằng số trong body, cũng không yêu cầu mọi proxy luôn bảo tồn được body upstream.

Tương tự, `OK`, `Not Found` hoặc `Internal Server Error` trong *reason phrase* HTTP/1.1 không phải mã lỗi đáng tin cậy để nhánh logic. HTTP/2 và HTTP/3 truyền mã bằng `:status`, **không có reason phrase trên wire**.

## 3. Thiết kế mã lỗi ổn định và thông điệp cho người dùng

Một hệ thống thường phục vụ **hai đối tượng**:

- **Chương trình gọi API:** cần một mã ổn định và dữ liệu cấu trúc để quyết định hiển thị, yêu cầu sửa đầu vào, xác thực lại hoặc retry.
- **Con người:** cần một thông báo rõ ràng, an toàn, có thể bản địa hóa và không yêu cầu hiểu chi tiết hạ tầng.

Đặt mục tiêu cụ thể cho từng trường:

| Trường | Cách thiết kế tốt | Thiết kế dễ gây lỗi |
|---|---|---|
| `type` | `https://api.example.test/problems/order-conflict` | Một URI khác nhau cho mọi lần lỗi |
| `code` (extension) | `ORDER_STATE_CONFLICT`, giữ ổn định theo contract | `ERR_172536` thay đổi không có tài liệu |
| `title` | `Order cannot be updated` | Câu dài chứa stack trace và dữ liệu riêng |
| `detail` | `Đơn hàng đã được chốt, không thể thay đổi số lượng.` | `SQLException on db-prod-3:...` |
| `instance` | `/problems/occurrences/req-74a2`, opaque | URI chứa email, token hoặc mật khẩu |
| `requestId` | Mã tương quan đủ để bộ phận hỗ trợ tra cứu | ID người dùng/khóa API dùng làm mã tương quan |

**Đừng so sánh chuỗi `detail` hoặc `title` để đưa ra quyết định kỹ thuật.** Câu chữ có thể đổi do bản địa hóa `Content-Language: vi`, cải thiện trải nghiệm hoặc thay đổi sản phẩm. Việc phân loại nên dựa trên status, `type` và các extension đã công bố.

### 3.1. Thông điệp nghiệp vụ và thông điệp kỹ thuật

Một lỗi có thể có:

1. **Thông báo người dùng:** “Số lượng phải lớn hơn 0”.
2. **Mã để client xử lý:** `MUST_BE_POSITIVE`, gắn với trường `/quantity`.
3. **Thông tin chẩn đoán cho hỗ trợ:** `requestId=req-74a2`.
4. **Log nội bộ:** nguyên nhân kỹ thuật, thành phần upstream và stack trace, **không gửi công khai**.

Client có thể dùng `code` để dịch thông báo theo ngôn ngữ giao diện; nếu server gửi `detail` bằng tiếng Việt, có thể sử dụng thông báo đó **sau khi escape/render an toàn**, không xem nó là HTML đáng tin.

### 3.2. Khi nào dùng một danh sách lỗi?

Với request có nhiều trường cần kiểm tra, một extension `errors` dạng mảng giúp client hiển thị nhiều lỗi trong cùng phản hồi. Contract nên ghi rõ:

- `pointer` trỏ tới vị trí nào trong JSON request.
- `code` của từng phần tử có những giá trị nào.
- Có hay không `message` dễ đọc, và khả năng bản địa hóa.
- Có thể xuất hiện nhiều lỗi trên cùng một trường không.
- Điều gì xảy ra nếu client nhận một mã lỗi chưa biết.

**JSON Pointer** (ví dụ `/items/0/quantity`) dùng cú pháp của RFC 6901. Trong một token, ký tự `~` được escape thành `~0` và `/` thành `~1`. Không ghép chuỗi bất cẩn nếu tên trường do người dùng kiểm soát.

## 4. Ví dụ xác thực dữ liệu: 400 khác 422 ở đâu?

Client gửi request body là JSON **hợp lệ về cú pháp** nhưng không thỏa ràng buộc miền nghiệp vụ:

```http
POST /v1/reservations HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/problem+json
Content-Length: 32

{"email":"invalid","quantity":0}
```

Server có thể trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-74a2
Connection: close

{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "detail": "Một hoặc nhiều trường không đáp ứng quy tắc đặt chỗ.",
  "code": "INPUT_VALIDATION_FAILED",
  "requestId": "req-74a2",
  "errors": [
    {"pointer": "/email", "code": "INVALID_EMAIL"},
    {"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
```

Trong API minh họa này:

- JSON đúng cú pháp và server hiểu media type, nhưng các chỉ dẫn không thể xử lý hợp lệ theo quy tắc miền ⇒ `422` là một lựa chọn.
- Nếu body gửi là `{"email":` (JSON bị cắt, không parse được), thường phù hợp với `400 Bad Request`.
- Nếu client gửi `Content-Type: text/plain` tới endpoint chỉ chấp nhận JSON, `415 Unsupported Media Type` có thể phù hợp.
- Nếu client yêu cầu response `Accept` mà server không thể tạo representation phù hợp, `406 Not Acceptable` là tình huống khác.

Tùy contract, một API có thể chọn `400` cho một số lỗi validation; **không có quy tắc rằng mọi lỗi trường bắt buộc phải là `422`**. Điều quan trọng là tiêu chí phân loại được công bố, ổn định, phù hợp HTTP và không che lỗi ứng dụng dưới `200 OK`.

### 4.1. Đọc lỗi để sửa request

Client nên:

1. Dựa trên status `422` để biết request không thực hiện được như yêu cầu.
2. Kiểm tra `Content-Type: application/problem+json` rồi parse body JSON an toàn.
3. Tìm `code=INPUT_VALIDATION_FAILED` và danh sách `errors`.
4. Gắn `/email`, `/quantity` với các trường tương ứng trong form.
5. Hiển thị thông báo phù hợp; tránh gửi lại **cùng một request sai** lặp vô hạn.

Mảng `errors` trong ví dụ không nên phản chiếu toàn bộ giá trị nhạy cảm người dùng vừa nhập, nhất là mật khẩu, số thẻ và token.

## 5. Các HTTP status lỗi và thông tin nên đi kèm

Không phải mọi lỗi đều là lỗi validation. Khi thiết kế API, hãy bắt đầu từ **điều xảy ra với request**.

| HTTP status | Tình huống tiêu biểu | Header/body chẩn đoán hữu ích |
|---|---|---|
| `400 Bad Request` | JSON sai cú pháp hoặc request không thể được xử lý vì lỗi cú pháp | `code=MALFORMED_REQUEST`, thông báo an toàn |
| `401 Unauthorized` | Thiếu thông tin xác thực hợp lệ | Header **`WWW-Authenticate`** với challenge phù hợp |
| `403 Forbidden` | Đã hiểu request nhưng từ chối cho phép | Mã từ chối ở mức công khai, không lộ chính sách quyền nhạy cảm |
| `404 Not Found` | Không tìm thấy tài nguyên đích hoặc chủ động che giấu sự tồn tại | `code=RESOURCE_NOT_FOUND` nếu có thể tiết lộ |
| `405 Method Not Allowed` | Method không được hỗ trợ cho tài nguyên | Header **`Allow`** liệt kê các method đang được hỗ trợ |
| `409 Conflict` | Request xung đột với trạng thái hiện tại của tài nguyên | `code=ORDER_STATE_CONFLICT` và gợi ý người dùng làm mới trạng thái |
| `412 Precondition Failed` | Điều kiện HTTP như `If-Match` không đúng | Mã lỗi xung đột phiên bản/validator |
| `415 Unsupported Media Type` | Request content dùng định dạng không được hỗ trợ | Thông báo media type được phép theo contract |
| `422 Unprocessable Content` | Content đã hiểu nhưng chỉ dẫn không thể xử lý | Danh sách lỗi validation dạng cấu trúc |
| `429 Too Many Requests` | Vượt giới hạn tần suất | `Retry-After` nếu hệ thống có thể gợi ý thời điểm |
| `500 Internal Server Error` | Server không thể xử lý do lỗi nội bộ không dự kiến | Mã sự cố chung và request ID, không lộ stack trace |
| `502 Bad Gateway` | Proxy/gateway nhận phản hồi không hợp lệ từ upstream | Mã lỗi hạ tầng an toàn; ghi nguyên nhân trong log nội bộ |
| `503 Service Unavailable` | Dịch vụ quá tải hoặc tạm dừng | `Retry-After` khi thích hợp, request ID |
| `504 Gateway Timeout` | Gateway/proxy chờ upstream quá lâu | Request ID/trace; xử lý retry theo tính an toàn của method |

Một response `401` **phải** có `WWW-Authenticate` phù hợp để client biết thử thách xác thực. Với `403`, có thể người gọi đã xác thực nhưng không có quyền, hoặc hệ thống từ chối cung cấp thêm thông tin. `404` đôi khi được dùng để che sự tồn tại của tài nguyên; trong các hệ thống đa tenant, **không tiết lộ sự khác biệt nhạy cảm** giữa “không có” và “không có quyền”.

### 5.1. Conflict của nghiệp vụ và precondition của HTTP

Giả sử đơn hàng đã chuyển sang `SHIPPED` nên không cho phép sửa số lượng. Response có thể là:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Đơn hàng đã được giao cho đơn vị vận chuyển, không thể sửa số lượng.",
  "code": "ORDER_STATE_CONFLICT",
  "currentState": "SHIPPED"
}
```

Ngược lại, khi client chủ động gửi `If-Match: "product-v3"` để cập nhật đúng phiên bản tài nguyên nhưng validator không còn khớp, mã `412 Precondition Failed` mô tả trực tiếp **điều kiện HTTP không thỏa**. Không gộp mọi trường hợp “dữ liệu đã thay đổi” vào `409` rồi bỏ qua `If-Match`.

Nếu muốn **bắt buộc client gửi điều kiện trước khi cập nhật**, server có thể dùng `428 Precondition Required` theo quy tắc phù hợp. Cả hai trường hợp đều nên trả thông báo không làm lộ dữ liệu của tài nguyên mà client không được phép đọc.

### 5.2. Rate limit và Retry-After

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Đã vượt giới hạn request cho khoảng thời gian hiện tại."
}
```

`Retry-After: 30` gợi ý đợi **30 giây** trước khi gửi request tiếp theo. Header này có thể biểu diễn thời gian chờ bằng số giây (*delay-seconds*) hoặc bằng một ngày giờ HTTP hợp lệ. Đây là chỉ dẫn giúp điều tiết, **không phải bảo đảm retry sau 30 giây chắc chắn thành công**.

Không dùng mã `429` để biểu diễn “không đủ tiền” hoặc “mã giảm giá không hợp lệ”: các tình huống đó không phải vấn đề tần suất HTTP request.

### 5.3. Server lỗi và gateway lỗi

Giả sử API tạm quá tải:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 120
Cache-Control: no-store
X-Request-ID: req-6a8d
Connection: close

{
  "type": "https://api.example.test/problems/service-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "requestId": "req-6a8d"
}
```

Ở đây thông tin công khai đủ để client nhận biết tình huống và hỗ trợ người vận hành tra cứu. **Không** cần công bố tên database, DNS nội bộ, đường dẫn đến secrets, hostname cụ thể hoặc stack trace để “chẩn đoán tốt hơn”.

Một `502`/`504` có thể được tạo bởi reverse proxy, load balancer hoặc API gateway, **không phải application origin**. Vì thế không nên mặc định mọi response `5xx` đều có định dạng lỗi của ứng dụng. Client phải kiểm tra status thực nhận, `Content-Type` thực nhận và xử lý body không theo contract một cách an toàn.

## 6. Request ID, correlation ID và distributed tracing

Để hỗ trợ debug trên hệ thống nhiều dịch vụ, một thông báo lỗi nên cho phép ghép **response mà client nhìn thấy** với **log/tracing mà đội vận hành nắm giữ**.

Một mẫu phổ biến là:

```text
Client request
  └─ API Gateway (requestId=req-74a2)
       ├─ Order Service   (requestId=req-74a2)
       └─ Inventory API   (requestId=req-74a2)

Client response: 409 + requestId=req-74a2
Support tra cứu: requestId=req-74a2 trong hệ thống log được phân quyền
```

Header `X-Request-ID` được nhiều hệ thống dùng, nhưng **không phải header chuẩn bắt buộc cho mọi HTTP API**. Tên header, cách tạo, định dạng và việc phản chiếu vào body phải được thống nhất trong contract/hạ tầng.

### 6.1. Mã sự cố là dữ liệu hỗ trợ, không phải bí mật hay xác thực

Mã như `req-74a2` nên:

- Không chứa email, số điện thoại, token, mật khẩu hoặc dữ liệu định danh nhạy cảm.
- Không cấp quyền đọc log: chỉ **nhân viên/dịch vụ được phân quyền** mới có thể tra cứu.
- Đủ ổn định trong một lần request để giúp nối các log liên quan.
- Có kiểm tra ký tự/độ dài khi nhận từ phía client; gateway có thể tự tạo hoặc thay thế giá trị không tin cậy.
- Không được phản chiếu vào log/HTML một cách không kiểm soát, tránh log injection.

Trong hệ thống phân tán, **trace ID** và **span ID** là những khái niệm bổ sung. Chuẩn W3C Trace Context quy định các header như `traceparent` và `tracestate` để truyền ngữ cảnh trace giữa các dịch vụ. Chúng không tự thay thế `status`, `code`, `detail` hoặc mã hỗ trợ mà người dùng có thể gửi cho đội vận hành.

### 6.2. Một sự cố nhìn từ ba phía

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Order Service
    C->>G: POST /v1/orders
    G->>S: Forward request + correlation context
    S-->>G: 409 + ORDER_STATE_CONFLICT
    G-->>C: 409 + Problem Details + requestId
    Note over C: Hiển thị thông báo và lưu requestId
    Note over G,S: Log/trace nội bộ gắn cùng ngữ cảnh
```

Trong log server, có thể ghi các thông tin như route template, status HTTP, mã lỗi nội bộ, latency, loại lỗi upstream và request ID. **Không nên ghi nguyên body/token** chỉ vì “cần debug”, nhất là với thanh toán, sức khỏe, thông tin đăng nhập hoặc dữ liệu khách hàng.

### 6.3. Instance khác Request ID

`instance` trong Problem Details là **URI reference nhận diện một lần xảy ra vấn đề**. `requestId` là extension do API tạo, thường dễ dùng để tìm log. Chúng có thể liên quan nhưng **không bắt buộc giống nhau**. Ví dụ:

```json
{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Order conflict",
  "status": 409,
  "instance": "/problems/occurrences/evt-90217",
  "requestId": "req-74a2"
}
```

Một URI instance không nhất thiết phải có endpoint công khai để GET dữ liệu chẩn đoán. Ngay cả khi URI đó truy cập được, việc công bố log/chi tiết sự cố vẫn phải đi qua kiểm tra xác thực và phân quyền.

## 7. Không tiết lộ thông tin nhạy cảm qua lỗi

Body lỗi hướng ra bên ngoài là **giao diện công khai**. Nó phải hữu ích nhưng không trở thành kênh rò rỉ hệ thống.

Ví dụ **không nên trả**:

```json
{
  "error": "SQLException: password auth failed on db-prod-03",
  "sql": "SELECT * FROM accounts WHERE email='user@example.test'",
  "file": "/srv/app/src/main/java/Orders.java",
  "line": 184,
  "stackTrace": "...",
  "authorizationHeader": "Bearer secret-token-value"
}
```

Một response công khai an toàn hơn có thể là:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-6a8d
Connection: close

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Unable to complete request",
  "status": 500,
  "detail": "Dịch vụ chưa thể hoàn tất yêu cầu. Vui lòng thử lại sau.",
  "code": "INTERNAL_ERROR",
  "requestId": "req-6a8d"
}
```

Phía server lưu nguyên nhân kỹ thuật **trong hệ thống log/tracing được bảo vệ**, gắn với `req-6a8d`. Client vẫn có thông tin chẩn đoán đủ để liên hệ hỗ trợ, nhưng không được xem tên host, SQL hoặc stack trace.

Các nguyên tắc bảo mật khác:

- **Không phản chiếu nguyên input** vào `detail` nếu chứa token, mật khẩu, dữ liệu cá nhân hoặc nội dung không tin cậy.
- **Không để lỗi phân biệt sự tồn tại của tài khoản** ngoài ý muốn. Thông báo đăng nhập hoặc khôi phục mật khẩu cần tránh tiết lộ tài khoản nào đã đăng ký.
- **Không cho phép stack trace xuất hiện ở production** do bật debug mode hay handler mặc định.
- **Giới hạn kích thước lỗi** và số phần tử trong `errors`, tránh khiến client hoặc hệ thống log tiêu thụ quá nhiều tài nguyên.
- **Không nhúng HTML tùy ý** vào trường text rồi yêu cầu client render như mã HTML. Escape dữ liệu theo ngữ cảnh hiển thị.
- **Không ghi request/response body nhạy cảm vào console** của trình duyệt hay log có phạm vi truy cập rộng.

## 8. Content negotiation, cache và phản hồi không có body

### 8.1. Content-Type là hợp đồng của body lỗi

Khi client gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json, application/problem+json
Accept-Language: vi

```

Server có thể trả Problem Details và thông báo tiếng Việt:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Content-Language: vi
Cache-Control: no-store
Vary: Accept, Accept-Language
Connection: close

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Không tìm thấy đơn hàng",
  "status": 404,
  "detail": "Không tìm thấy đơn hàng theo thông tin yêu cầu.",
  "code": "ORDER_NOT_FOUND"
}
```

`Accept` diễn đạt khả năng/ưu tiên của client; `Content-Type` cho biết body server **thực sự gửi**. `Content-Language` có thể cho biết ngôn ngữ của thông điệp; `Vary` giúp cache biết các request headers có ảnh hưởng đến variant. **Không đổi `code` theo ngôn ngữ giao diện** chỉ vì `title`/`detail` đã dịch.

Client không được giả định mọi response lỗi đều là `application/problem+json`. Một WAF có thể trả HTML, một backend cũ có thể dùng `application/json` riêng, hoặc server có thể không có body. Cần kiểm tra media type và khả năng parse thất bại.

### 8.2. Lỗi có thể bị cache

Không phải mọi mã `4xx`/`5xx` đều tự động “không cache”. Một số response, như `404`, có thể được cache theo quy tắc HTTP nếu không có chỉ dẫn ngăn cản. Lỗi chứa thông tin người dùng hoặc dữ liệu nhạy cảm nên cân nhắc `Cache-Control: no-store`; lựa chọn cụ thể còn phụ thuộc contract và loại tài nguyên.

Nếu hệ thống phân phối nhiều ngôn ngữ/biến thể lỗi mà response có thể được cache, cần xét `Vary`, quyền truy cập và cache key. Mã lỗi/chi tiết của một người dùng không được vô tình phát lại cho người dùng khác.

### 8.3. HEAD, 204 và 304

Không phải response nào cũng có body để chứa Problem Details:

- Response của method **`HEAD` không có response content**, dù status là `404` hoặc `500`. Client cần dựa vào status và headers.
- **`204 No Content`** là response thành công không có content; không nên “nhét một object lỗi” sau 204.
- **`304 Not Modified`** xác nhận representation đã cache và không có body mới; nó không phải body lỗi “không tìm thấy”.
- Một số response `1xx` cũng không mang content HTTP cuối cùng.

Vì vậy client phải xem **request method và status code** trước khi quyết định có parse JSON hay không. Nếu đang xử lý `HEAD 404`, thiếu body là đúng giao thức, không phải lỗi response schema.

## 9. Retry: dùng status và header, không đoán từ câu chữ

Một error body có thể ghi “try again later”, nhưng **quyết định retry cần dựa trên ngữ nghĩa request, HTTP status, headers và rủi ro lặp thao tác**.

| Tình huống | Hướng xử lý phù hợp |
|---|---|
| `400` do JSON sai cú pháp | **Sửa request**; gửi lại y nguyên thường không giúp ích |
| `401` do xác thực thiếu/hết hạn | Xử lý theo `WWW-Authenticate` và cơ chế cấp lại thông tin xác thực |
| `403` | Không tự retry liên tục; xử lý từ chối quyền |
| `409` do trạng thái đã đổi | Đọc lại trạng thái, quyết định thao tác tiếp theo theo contract |
| `412` do `If-Match` không khớp | Làm mới validator/representation, tránh ghi đè dữ liệu |
| `422` do dữ liệu không hợp lệ | Yêu cầu sửa trường lỗi trước khi gửi lại |
| `429` | Áp dụng `Retry-After` khi có và giới hạn retry |
| `503` tạm thời | Có thể thử lại với backoff phù hợp nếu thao tác an toàn để retry |
| Timeout trước khi nhận response của `POST` | **Chưa biết** server đã thực hiện hay chưa; cần idempotency/deduplication hoặc tra cứu trạng thái |

`Retry-After` có thể là **số giây** hoặc **ngày giờ HTTP**:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Length: 0

```

Client nên áp dụng giới hạn tổng số lần thử, timeout, exponential backoff có jitter và cơ chế ngắt/circuit breaker khi phù hợp. Không retry vô hạn chỉ vì extension `"retryable": true` hoặc `detail` chứa chữ “tạm thời”; các trường như `retryable`, nếu có, phải được tài liệu hóa và không được thay thế chính sách an toàn.

**Chú ý thao tác có tác dụng phụ:** Nếu `POST /v1/payments` đã được server thực hiện nhưng phản hồi mất trên mạng, retry có thể tạo giao dịch hai lần. Khi API hỗ trợ, dùng **idempotency key** và quy trình tra cứu trạng thái để giảm rủi ro; chỉ coi một key có hiệu lực theo phạm vi/thời hạn được contract công bố.

## 10. Xử lý lỗi HTTP trong Java 11+

Ví dụ dùng `java.net.http.HttpClient` để tách bạch **status**, **Content-Type**, **Problem Details** và **ngoại lệ mạng**. Phần parse JSON sử dụng Jackson Databind (cần bổ sung dependency `com.fasterxml.jackson.core:jackson-databind` trong dự án).

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;

public class InspectHttpProblem {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json, application/problem+json")
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

            int status = response.statusCode();
            String type = response.headers()
                    .firstValue("Content-Type").orElse("")
                    .split(";", 2)[0].trim().toLowerCase(Locale.ROOT);
            String requestId = response.headers()
                    .firstValue("X-Request-ID").orElse("(không có)");

            System.out.println("HTTP status: " + status);
            System.out.println("Request ID: " + requestId);

            if (status >= 200 && status < 300) {
                System.out.println("HTTP thành công; xử lý body theo contract.");
                return;
            }
            if (status >= 300 && status < 400) {
                System.out.println("Response 3xx; xử lý cache/redirect theo mã.");
                return;
            }

            if ("application/problem+json".equals(type)) {
                ObjectMapper mapper = new ObjectMapper();
                JsonNode problem = mapper.readTree(response.body());
                if (problem == null || !problem.isObject()) {
                    throw new IllegalStateException("Problem Details không phải object");
                }

                String problemType = problem.path("type").asText("about:blank");
                String code = problem.path("code").asText("UNKNOWN_ERROR");
                String title = problem.path("title").asText("(không có title)");
                System.out.println("Problem type: " + problemType);
                System.out.println("Code: " + code);
                System.out.println("Title: " + title);

                JsonNode advisory = problem.get("status");
                if (advisory != null && advisory.isInt()
                        && advisory.intValue() != status) {
                    System.out.println("Cảnh báo: HTTP status khác body.status");
                }
                if (problem.has("errors") && problem.get("errors").isArray()) {
                    for (JsonNode error : problem.get("errors")) {
                        System.out.println("Field: "
                                + error.path("pointer").asText("(không rõ)")
                                + "; code: "
                                + error.path("code").asText("UNKNOWN"));
                    }
                }
            } else {
                System.out.println("Lỗi HTTP không có Problem Details JSON; "
                        + "không cố parse body như schema đã biết.");
            }
        } catch (IOException e) {
            // Có thể chưa nhận được response, hoặc lỗi xảy ra khi đọc body.
            System.err.println("Lỗi kết nối/truyền tải: " + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Tác vụ HTTP bị ngắt.");
        }
    }
}
```

Các điểm cần quan sát:

1. `HttpClient.send()` không tự ném ngoại lệ chỉ vì status là `404` hoặc `500`; ứng dụng **phải kiểm tra `statusCode()`**.
2. Thư viện đang đọc status/header/body của response **thực nhận**; giá trị `status` trong JSON chỉ để tham chiếu.
3. Với `3xx`, ví dụ tắt tự động redirect để thấy phản hồi gốc; `304` không được parse như body lỗi.
4. Nếu `Content-Type` không phù hợp, không coi body lỗi là Problem Details; ghi nhận tình huống chưa có schema xác định.
5. Ngoại lệ I/O/timeout có thể xảy ra **trước khi có HTTP status** hoặc khi body đang đọc dở; không chuyển chúng thành `500` tùy tiện.

Đây là ví dụ học thuật, chưa phải HTTP client production: cần giới hạn kích thước response, giới hạn các trường/độ sâu JSON, xử lý schema mở rộng, quản lý retry/timeout, xác thực và không ghi thông điệp nhạy cảm ra console. Nếu `Content-Type` có các media type `+json` khác, chỉ parse theo contract cụ thể; không giả định mọi JSON là Problem Details.

## 11. Quan sát với curl và chẩn đoán theo từng chặng

Các ví dụ dùng hostname `api.example.test` giả định. Hãy thay bằng endpoint do bạn kiểm soát:

```bash
# Nhận cả status line, headers và body lỗi khi truy vấn tài nguyên không có.
curl --http1.1 -i \
  -H 'Accept: application/problem+json' \
  https://api.example.test/v1/orders/not-found

# Gửi JSON không thỏa validation ở endpoint thử nghiệm.
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/problem+json' \
  --data '{"email":"invalid","quantity":0}' \
  https://api.example.test/v1/reservations

# Xem tình trạng headers/response giữa các kết nối, nhưng không theo redirect.
curl --http1.1 -v \
  https://api.example.test/v1/orders/not-found

# Kiểm tra mã HTTP cuối cùng do curl báo (có thể là mã của hop cuối
# nếu bạn tự bật -L để theo redirect).
curl --http1.1 -sS -o /dev/null -w '%{http_code}\n' \
  https://api.example.test/v1/orders/not-found
```

Lưu ý khi debug:

- `-i` hiển thị headers và body; `-v` cho phép quan sát nhiều chi tiết hơn, nhưng có thể chứa `Authorization`, `Cookie` hoặc dữ liệu nhạy cảm.
- Với `-L`, mã cuối cùng có thể thuộc request ở **URI sau redirect**, không phải response ban đầu.
- Một proxy/WAF/CDN có thể sinh response lỗi trước khi request đến ứng dụng; so sánh status, headers, request ID và log **đúng chặng**.
- Nếu dùng `-I`, curl gửi **HEAD**, response không có body dù status là `404`; không dùng HEAD để kiểm tra schema Problem Details.
- Một response lỗi có header đầy đủ nhưng body bị cắt giữa chừng vẫn phải được coi là **lỗi truyền tải/response chưa hoàn chỉnh**, không phải một Problem Details đáng tin cậy.

## 12. Thiết kế contract lỗi cho API

Khi công bố API, hãy mô tả rõ:

1. **Status codes theo từng endpoint và method.** Liệt kê những tình huống thực sự trả `400`, `401`, `403`, `404`, `409`, `412`, `422`, `429` và `5xx`.
2. **Media type của lỗi.** Ví dụ `application/problem+json`, cách fallback khi client không chấp nhận, và các status/method không có body.
3. **Problem type URI.** Loại lỗi, ý nghĩa, trường hợp phát sinh và hành động client có thể thực hiện.
4. **Extension members.** Kiểu dữ liệu, sự hiện diện tùy chọn hay bắt buộc, tập `code` ổn định, cấu trúc `errors`, quy tắc `requestId`.
5. **Ngôn ngữ.** Có hỗ trợ `Accept-Language` không; trường nào có thể được dịch; mã máy phải giữ nguyên.
6. **Headers có ngữ nghĩa.** `WWW-Authenticate`, `Allow`, `Retry-After`, `Cache-Control`, `Vary`, correlation headers theo từng status.
7. **Bảo mật và quyền riêng tư.** Không chứa stack trace/secret/PII; giới hạn mức chi tiết cho từng nhóm người gọi.
8. **Retry và tính idempotent.** Client làm gì khi chưa biết server đã thực hiện thao tác ghi hay chưa?
9. **Khả năng tương thích.** Client phải chịu được extension mới, mã lỗi chưa biết và response từ gateway không theo schema ứng dụng.

Một đoạn mô tả OpenAPI minh họa cho `422`:

```yaml
responses:
  '422':
    description: Request content không đáp ứng ràng buộc nghiệp vụ
    content:
      application/problem+json:
        schema:
          type: object
          properties:
            type:
              type: string
              format: uri-reference
            title:
              type: string
            status:
              type: integer
            detail:
              type: string
            code:
              type: string
            requestId:
              type: string
            errors:
              type: array
              items:
                type: object
                properties:
                  pointer:
                    type: string
                  code:
                    type: string
```

Đoạn YAML này chỉ mô tả **một phần** schema để minh họa; một API thực tế nên tái sử dụng schema Problem Details nhất quán cho các response lỗi, phân định trường bắt buộc và ví dụ theo endpoint.

### 12.1. Vì sao không dùng HTTP 200 cho mọi lỗi?

Nếu server trả `200 OK` với `{"error":"DATABASE_UNAVAILABLE"}`, nhiều thành phần có thể coi request thành công ở cấp HTTP:

- Client hoặc SDK kiểm tra `response.ok` thấy thành công.
- Monitoring theo mã HTTP không nhận biết sự cố.
- Proxy/caching có thể áp dụng xử lý dành cho response thành công.
- Các công cụ tracing/observability thống kê sai tỷ lệ HTTP failure.

Một API chuyên **đánh giá** có thể trả `200` với kết quả miền như `{"approved":false}` vì chính việc đánh giá thành công. Nhưng một thao tác **không được thực hiện do lỗi server** thì cần dùng HTTP status lỗi thích hợp, không giấu dưới `200`.

## 13. Bài tập tự kiểm tra

Đọc các tình huống và xác định status, dữ liệu chẩn đoán và hành động của client.

**A — Dữ liệu sai ràng buộc**

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Connection: close

{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "code": "INPUT_VALIDATION_FAILED",
  "errors": [{"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}]
}
```

**B — Phản hồi từ gateway**

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html; charset=utf-8
Connection: close

<html><body>Gateway error</body></html>
```

**C — Hết hạn xác thực**

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

**D — Yêu cầu bị giới hạn tần suất**

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 45
Content-Type: application/problem+json
Connection: close

{"type":"about:blank","title":"Too Many Requests","status":429}
```

**E — Thao tác thanh toán bị timeout**

```text
Client gửi POST /v1/payments.
Kết nối bị ngắt trước khi client nhận status line.
```

**Đáp án:**

1. **A:** HTTP request không được thực hiện theo yêu cầu (`422`); client có thể gắn `/quantity` với form và hiển thị lỗi tương ứng. `errors` là extension theo contract, không phải field bắt buộc của RFC 9457.
2. **B:** Đây là HTTP `502` thực nhận, nhưng body **HTML**, không phải Problem Details. Không parse nó như JSON; có thể báo lỗi gateway và ghi mã tương quan nếu có.
3. **C:** HTTP `401` với challenge `WWW-Authenticate`. Không có body cũng không làm status sai; client cần đi theo cơ chế xác thực, không suy ra lỗi do validation.
4. **D:** Header gợi ý đợi 45 giây. Việc retry còn phụ thuộc tính an toàn/idempotent của request, ngân sách retry và chính sách của client.
5. **E:** Chưa có HTTP status. Server có thể đã hoàn tất thanh toán hoặc chưa xử lý; dùng cơ chế idempotency và tra cứu trạng thái nếu API hỗ trợ, không tự kết luận `500` hoặc retry vô hạn.

## 14. Checklist cuối cùng khi đọc và tạo lỗi HTTP

1. **Phân loại kết quả:** nhận được HTTP response hay gặp exception mạng/stream lỗi?
2. **Giữ nguyên nghĩa HTTP status:** không dùng chữ trong reason phrase hoặc field `status` ở body để thay thế status thực nhận.
3. **Đọc method và URI:** cùng kết quả nghiệp vụ có thể là `200` khi đánh giá, nhưng là `409`/`422` khi một thao tác không thực hiện được.
4. **Kiểm tra Content-Type:** chỉ parse `application/problem+json` khi response thực sự có content loại đó và body hợp lệ.
5. **Dùng Problem Details đúng mục đích:** `type`, `title`, `status`, `detail`, `instance`, và các extension theo contract.
6. **Có mã lỗi máy đọc được:** `type`/`code` phải ổn định; không so chuỗi `detail` để đưa ra quyết định.
7. **Đưa thông tin hỗ trợ an toàn:** request ID/trace correlation hữu ích nhưng không cấp quyền đọc log và không chứa bí mật.
8. **Không tiết lộ nội bộ:** che stack trace, SQL, token, đường dẫn, thông tin người dùng và cấu hình hệ thống.
9. **Đọc các headers giao thức:** `WWW-Authenticate`, `Allow`, `Retry-After`, `Cache-Control` và `Vary` khi phù hợp.
10. **Cân nhắc retry:** timeout trước response không phải status `500`; thao tác ghi có thể đã được thực hiện.
11. **Chịu được proxy và thay đổi phiên bản:** HTTP/1.1 có status line, HTTP/2/3 có `:status`; gateway có thể trả body khác.
12. **Tài liệu hóa contract:** status, mã lỗi, field validation, chính sách bảo mật và cách client tiếp tục sau lỗi.

**Ghi nhớ:** phản hồi lỗi tốt không chỉ là một đoạn văn “something went wrong”. Nó kết hợp **mã HTTP đúng ngữ nghĩa**, **headers thích hợp**, **dữ liệu lỗi có cấu trúc** và **mã chẩn đoán an toàn**. Client dùng status và loại lỗi để quyết định hành động, dùng thông điệp để giải thích cho người dùng, dùng request ID để liên hệ hỗ trợ — nhưng không nhầm lỗi HTTP với lỗi truyền tải hoặc đánh đổi bảo mật lấy mức độ chi tiết.
