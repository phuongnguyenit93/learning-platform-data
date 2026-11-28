# Problem Details ở mức khái niệm về biểu diễn lỗi HTTP

Khi tích hợp hai hệ thống qua HTTP, việc một yêu cầu thất bại không nên buộc bên gọi phải đoán xem lỗi nằm ở đâu hoặc phải phân tích một thông điệp tiếng Việt để quyết định hành động tiếp theo. Một API có thể trả `400 Bad Request` cho dữ liệu sai, `409 Conflict` cho xung đột trạng thái, `429 Too Many Requests` cho vượt hạn mức và `503 Service Unavailable` khi tạm quá tải. **Status code** giúp phân loại lỗi ở mức HTTP, nhưng thường chưa đủ để mô tả tình huống nghiệp vụ cụ thể.

Ví dụ, cả hai yêu cầu sau đều có thể bị từ chối bằng `409 Conflict`:

- Mã đơn hàng do khách gửi đã tồn tại.
- Đơn hàng đã giao, không còn cho phép hủy.

Client cần biết **loại vấn đề** và đôi khi cần thêm **dữ liệu có cấu trúc** để hiển thị lỗi đúng trường hoặc đề nghị người dùng sửa. Nếu mỗi endpoint trả một JSON lỗi khác nhau như `{"error":"invalid"}`, `{"success":false}` hoặc `{"message":"Conflict"}`, hợp đồng khó dự đoán, SDK phải viết nhiều nhánh đặc biệt và những thay đổi ngôn ngữ thông báo có thể làm hỏng tích hợp.

**Problem Details** đưa ra một khuôn biểu diễn thống nhất cho thông tin lỗi HTTP. Đặc tả hiện hành được mô tả trong **RFC 9457**, kế thừa RFC 7807. Với JSON, media type tiêu biểu là `application/problem+json`. Ý tưởng quan trọng nhất: **Problem Details không thay thế HTTP status code** và cũng không tự quyết định chính sách retry, bảo mật hay logic nghiệp vụ. Nó cung cấp một ngôn ngữ chung để diễn đạt *đã xảy ra loại vấn đề gì* khi một request được xử lý.

Trong phần **Thiết kế lỗi như một phần của hợp đồng**, bài học tập trung vào mức khái niệm: hiểu năm thành viên cơ bản, cách dùng cùng status và header, cách mở rộng an toàn và cách áp dụng nhất quán cho API tích hợp.

## 1. Tại sao cần một biểu diễn lỗi có cấu trúc?

Xem một yêu cầu tạo đơn hàng:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-RED-01", "quantity": 0}
  ]
}
~~~

Số lượng bằng `0` không đáp ứng quy tắc đặt hàng. Một phản hồi thiếu cấu trúc có thể là:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: text/plain

Invalid request.
~~~

Từ phản hồi đó, client biết yêu cầu không hợp lệ nhưng không biết **trường nào** hoặc **quy tắc nào** bị vi phạm. Một hệ thống khác có thể trả `200 OK` rồi ghi `"success":false` trong body, khiến HTTP status và ý nghĩa nghiệp vụ mâu thuẫn.

Với Problem Details, API có thể trả:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req_72c

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "detail": "Có một trường trong yêu cầu cần được sửa.",
  "instance": "/problems/occurrences/occ_72c",
  "code": "VALIDATION_ERROR",
  "violations": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Số lượng phải lớn hơn 0."
    }
  ]
}
~~~

Trong ví dụ:

- `422` là **mã trạng thái HTTP**; API có thể chọn `400` nếu đó là quy ước validation nhất quán.
- `application/problem+json` cho biết body là **Problem Details bằng JSON**.
- `type` mô tả *loại vấn đề* có tính ổn định.
- `title` là tên ngắn, dễ hiểu.
- `status` lặp lại mã HTTP để tiện sử dụng trong một số ngữ cảnh.
- `detail` diễn giải lần xảy ra lỗi này.
- `instance` nhận diện **lần xảy ra vấn đề**.
- `code` và `violations` là các **trường mở rộng của API minh họa**, không phải các thành viên bắt buộc của Problem Details.

Đây là một **khuôn biểu diễn**, không phải mệnh lệnh rằng mọi API bắt buộc có đúng những tên mở rộng trên.

### Ba câu hỏi mà hợp đồng lỗi phải trả lời

1. **Request thất bại thuộc nhóm nào?** Dựa trên HTTP status.
2. **Đây là loại vấn đề gì và client có thể xử lý bằng máy ra sao?** Dựa trên `type` hoặc mã mở rộng ổn định theo hợp đồng.
3. **Chi tiết của lần lỗi hiện tại là gì?** Dựa trên `detail` và các thành viên mở rộng phù hợp.

Một cấu trúc tốt trả lời đủ ba câu hỏi mà không ép client phân tích câu văn hiển thị.

## 2. Phân biệt status code, media type và Problem Details body

Ba lớp HTTP vẫn giữ vai trò độc lập:

| Lớp | Ví dụ | Đóng góp |
| --- | --- | --- |
| Status line | `HTTP/1.1 409 Conflict` | Phân loại kết quả giao tiếp |
| Response header | `Content-Type: application/problem+json` | Thông báo body được biểu diễn theo định dạng nào |
| Response body | `{"type":"...","title":"..."}` | Diễn giải loại lỗi và dữ kiện bổ sung |

Một lỗi thiết kế phổ biến:

~~~http
HTTP/1.1 200 OK
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Không tìm thấy đơn hàng",
  "status": 404
}
~~~

Ở đây **HTTP status là 200**, nhưng body tự tuyên bố 404. Điều này làm gateway, client và hệ thống giám sát có thể hiểu khác nhau về kết quả. Khi API chủ động tạo Problem Details cho một lỗi `404`, cần gửi **HTTP status 404** tương ứng, không dùng thành viên `status` để sửa một status line sai.

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Không tìm thấy đơn hàng",
  "status": 404
}
~~~

**Lưu ý kỹ thuật:** `status` trong Problem Details là thành viên *tùy chọn* và có tính chất thông tin, không phải mã lỗi mới. Khi server tạo một HTTP response, nó phải giữ thành viên này, nếu có, nhất quán với status HTTP được phát ra theo hợp đồng. Nếu response đi qua trung gian hoặc Problem Details được lưu riêng khỏi HTTP message, client cũng cần hiểu nguồn và phạm vi tin cậy của thông tin. Đối với một response trực tiếp, nên phân nhánh theo **HTTP status thực nhận**, rồi dùng `type`/extension để xác định chi tiết.

### Vì sao `Content-Type` quan trọng?

`application/problem+json` là media type nhận diện biểu diễn Problem Details JSON. Một response JSON bình thường có thể dùng `application/json`, còn một body Problem Details nên dùng media type chuyên biệt đó khi được trả theo RFC 9457.

Không được mặc định rằng **mọi JSON có field `error` đều là Problem Details**, hay mọi response `4xx`/`5xx` đều nhất thiết có body Problem Details. Gateway, WAF hoặc hạ tầng có thể trả HTML hay không trả body trong trường hợp gián đoạn. Client cần xử lý cả phương án fallback này.

## 3. Năm thành viên cơ bản của Problem Details

RFC 9457 xác định năm tên thành viên cơ bản sau. Chúng đều có ý nghĩa chuẩn, nhưng **không phải cả năm đều bắt buộc xuất hiện** trong mọi problem object.

| Thành viên | Kiểu/ý nghĩa | Cách dùng đúng |
| --- | --- | --- |
| `type` | URI reference định danh **loại vấn đề** | Ổn định, có tài liệu mô tả nếu phù hợp |
| `title` | Chuỗi mô tả ngắn, dễ đọc của loại vấn đề | Nên nhất quán cho cùng một type, ngoại trừ trường hợp bản địa hóa |
| `status` | Mã trạng thái HTTP liên quan | Tùy chọn; phải phù hợp response HTTP mà server tạo |
| `detail` | Giải thích dễ đọc cho **lần xảy ra lỗi cụ thể** | Không dùng làm mã điều khiển logic |
| `instance` | URI reference định danh **lần xảy ra vấn đề** | Có thể dùng để đối chiếu sự cố, không đồng nhất với type |

### `type`: đây là loại vấn đề nào?

Ví dụ:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict"
}
~~~

`type` là **định danh của một loại vấn đề**, không phải tên của request cụ thể. Hàng nghìn request có thể cùng gặp type này. Khi client cần logic đặc thù cho “đơn hàng không còn hủy được”, nó có thể dựa trên **một type ổn định đã được công bố**.

### `title`: tóm tắt dành cho con người

~~~json
{
  "title": "Trạng thái đơn hàng không cho phép thao tác này"
}
~~~

`title` giúp con người hiểu nhanh loại vấn đề, nhưng nó có thể được dịch sang tiếng khác. **Không dùng so sánh chuỗi title để quyết định retry, đổi trạng thái hay gán quyền.**

### `status`: tham chiếu đến HTTP status

~~~json
{
  "status": 409
}
~~~

`status` không phải mã lỗi miền nghiệp vụ riêng. Nó biểu thị status HTTP gắn với lần xảy ra vấn đề. Không nên đặt `status: 409` trong body nếu HTTP thực tế server phát ra là `400` chỉ để client “tự hiểu”.

### `detail`: thông tin cụ thể về lần xảy ra lỗi

~~~json
{
  "detail": "Đơn ord_517 đã giao thành công nên không thể hủy."
}
~~~

`detail` có thể thay đổi giữa các lần xảy ra cùng một `type`. Nó thường dùng cho giao diện và hỗ trợ, không phải hợp đồng nhận dạng máy. Không để chuỗi này lộ dữ liệu mà caller không được phép biết.

### `instance`: lần xảy ra vấn đề nào?

~~~json
{
  "instance": "/problems/occurrences/occ_72c"
}
~~~

`instance` dùng để xác định **một sự cố cụ thể**, khác với `type` dùng chung cho một lớp lỗi. Nó là URI reference; việc có thể GET vào đó để xem dữ liệu hay không là quyết định của API, **không bắt buộc**. Nếu cung cấp tài nguyên chi tiết sự cố, phải bảo vệ bằng quyền truy cập phù hợp.

## 4. `type` và `instance` khác nhau như thế nào?

~~~mermaid
flowchart TD
    T["type: order-state-conflict<br/>Một loại vấn đề"] --> A["instance: occ_72c<br/>Đơn ord_517 không hủy được"]
    T --> B["instance: occ_91d<br/>Đơn ord_884 không hủy được"]
    T --> C["instance: occ_a20<br/>Đơn ord_605 không hủy được"]
~~~

Đây là hai câu hỏi khác nhau:

- **Type:** “Lỗi này thuộc định nghĩa nào? Có cách xử lý chung không?”
- **Instance:** “Lỗi này xảy ra ở request/trường hợp nào để tìm bằng chứng và hỗ trợ?”

Không tạo một `type` mới cho từng request như `/problems/order-ord_517-error-at-10-30`. Việc đó khiến client không thể phân nhóm lỗi và làm hợp đồng không ổn định.

Ngược lại, không dùng một `instance` cố định như `/problems/validation-error` cho mọi request chỉ vì muốn có một đường dẫn ngắn; nếu không có nhu cầu nhận diện từng lần lỗi, có thể **bỏ `instance`**.

### URI của type có cần truy cập được không?

RFC định nghĩa `type` là URI reference, **không bắt buộc mọi client phải truy cập hoặc dereference URI này**. Tuy nhiên, với API công khai, một URI ổn định có thể mở tài liệu diễn giải là lựa chọn hữu ích:

~~~text
https://api.example.com/problems/validation-error
https://api.example.com/problems/order-state-conflict
https://api.example.com/problems/rate-limit-exceeded
~~~

Nếu tài liệu ở URI đổi từ tiếng Việt sang tiếng Anh, thuật toán client vẫn nên nhận diện bằng **giá trị type đã công bố**, không phụ thuộc vào việc tải trang tài liệu hay parse HTML.

Khi dùng type URI tương đối, hệ thống cần xử lý quy tắc phân giải URI reference và bối cảnh base một cách nhất quán. Với API tích hợp nhiều ngôn ngữ và gateway, URI tuyệt đối ổn định thường dễ tránh nhập nhằng hơn.

### `about:blank` dùng khi nào?

Problem Details có type mặc định là `about:blank` khi không cung cấp một type cụ thể:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
~~~

`about:blank` cho biết không có định nghĩa vấn đề riêng vượt quá ý nghĩa của HTTP status. Với trường hợp chỉ cần thông báo một `404` chung, cách này có thể đủ.

**Không dùng `about:blank` để thay thế một mã lỗi nghiệp vụ có cấu trúc** nếu client cần phân biệt “đơn không tồn tại” với “đơn bị che giấu theo chính sách” hoặc những loại xung đột cụ thể. Khi cần một loại vấn đề có ý nghĩa máy riêng, công bố một `type` ổn định.

## 5. Tạo taxonomy loại vấn đề đủ ổn định cho client

Nhiều API mở rộng vô tội vạ số lượng mã lỗi. Ngược lại, một số API chỉ có `INVALID_REQUEST` cho mọi tình huống. Hai cực đoan này đều gây khó tích hợp.

Có thể phân chia theo các nhóm:

| Nhóm | `type` minh họa | Status thường phù hợp |
| --- | --- | --- |
| Validation | `/problems/validation-error` | `400` hoặc `422` theo chính sách |
| Danh tính/đầu vào không tồn tại | `/problems/order-not-found` | `404` |
| Xung đột trạng thái | `/problems/order-state-conflict` | `409` |
| Không đủ quyền | `/problems/access-denied` | `403` hoặc `404` che giấu |
| Điều kiện cập nhật không thỏa | `/problems/precondition-failed` | `412` |
| Vượt quota/rate limit | `/problems/rate-limit-exceeded` | `429` |
| Dịch vụ tạm không sẵn sàng | `/problems/service-unavailable` | `503` |

Các đường dẫn trên chỉ là hậu tố minh họa; khi phát hành thực tế, `type` có thể dùng URI đầy đủ như `https://api.example.com/problems/order-state-conflict`.

Một **problem type** nên được công bố với:

1. Ý nghĩa nghiệp vụ và điều kiện xuất hiện.
2. HTTP status dự kiến hoặc các status được phép nếu thật sự cần.
3. Thành viên mở rộng của type và ý nghĩa của từng trường.
4. Cách client nên xử lý: sửa input, kiểm tra quyền, đọc trạng thái, retry hay đối soát.
5. Quy tắc bảo mật và thông tin không được hiển thị.
6. Phiên bản và chính sách tương thích nếu type thay đổi.

**Không thay đổi âm thầm ý nghĩa của một type đã công bố.** Nếu một type từng có nghĩa “đơn đã được giao” nhưng sau đó chuyển thành “mọi lỗi thanh toán”, client cũ có thể hành động sai. Tên type cần đủ ổn định để làm một phần hợp đồng.

### Có cần thêm `code` ngoài `type` không?

Một API có thể mở rộng:

~~~json
{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_CANNOT_BE_CANCELLED"
}
~~~

`code` **không phải thành viên cơ bản của RFC 9457**. Nó có thể hữu ích nếu hệ thống cũ đã có mã lỗi ổn định hoặc cần một định danh ngắn cho SDK. Nhưng đừng tạo hai nguồn sự thật có thể mâu thuẫn:

~~~text
type = ".../order-state-conflict"
code = "AUTHENTICATION_REQUIRED"
~~~

Nếu có cả `type` và `code`, hãy công bố **quan hệ ánh xạ cố định** giữa chúng, hoặc giải thích rõ cái nào mang ngữ nghĩa nhóm và cái nào mang ngữ nghĩa phân loại chi tiết.

## 6. `title`, `detail` và việc hiển thị ngôn ngữ cho người dùng

Mô tả tiếng người có ích nhưng không ổn định như một mã lỗi.

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: vi
Vary: Accept-Language

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Không thể thay đổi trạng thái đơn",
  "status": 409,
  "detail": "Đơn ord_517 đã được giao, không thể hủy."
}
~~~

Cùng `type` có thể được trả bằng tiếng Anh:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Content-Language: en
Vary: Accept-Language

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Order ord_517 has already been delivered."
}
~~~

Việc dùng `Content-Language` và `Vary` trong ví dụ có ý nghĩa nếu response được chọn theo `Accept-Language` và có khả năng cache theo biến thể. API có thể không bản địa hóa body; đây là một **lựa chọn**, không phải yêu cầu chung của Problem Details.

**Quy tắc cho client:**

- Dùng `type` hoặc mã mở rộng ổn định để xử lý máy.
- Dùng `title` và `detail` để giúp con người hiểu, khi nội dung đáng tin và đã được escape phù hợp trên giao diện.
- Không phân tích `detail` bằng cách tìm từ khóa “không”, “hết hàng”, “timeout”, vì nội dung có thể thay đổi.
- Tránh đưa thông tin cá nhân, token, đường dẫn nội bộ hoặc SQL query vào thông điệp.
- Nếu cần thông báo thân thiện theo sản phẩm, client có thể map `type`/`code` sang bản dịch của chính ứng dụng.

### `detail` không phải định dạng máy

Sai:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "detail": "quantity=0; minimum=1; field=items[0].quantity"
}
~~~

Client buộc phải parse chuỗi dễ đọc thành trường dữ liệu. Nên đưa dữ liệu có cấu trúc vào extension, còn `detail` là diễn giải:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "detail": "Một số giá trị cần được sửa.",
  "violations": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE",
      "minimum": 1
    }
  ]
}
~~~

`violations`, `field`, `code` và `minimum` ở đây là **schema mở rộng do API quy định**.

## 7. Extension members: bổ sung dữ kiện mà không phá khuôn chung

Problem Details cho phép những **thành viên mở rộng** bên cạnh các thành viên cơ bản. Client nhận một problem object có thể gặp extension mà nó không biết; để tương thích, thông thường nên **bỏ qua extension chưa biết**, trừ khi hợp đồng riêng có ràng buộc khác.

Các extension thường có ích trong API tích hợp:

| Trường mở rộng minh họa | Ý nghĩa | Rủi ro cần kiểm soát |
| --- | --- | --- |
| `code` | Mã lỗi ứng dụng ngắn, ổn định | Tránh mâu thuẫn với `type` |
| `requestId` | ID để tra log và hỗ trợ | Không tiết lộ dữ liệu nội bộ |
| `violations` | Danh sách lỗi ở từng trường đầu vào | Không phản chiếu nguyên văn dữ liệu nguy hiểm |
| `resourceId` | ID tài nguyên liên quan | Chỉ trả khi caller được phép biết |
| `currentState` | Trạng thái hiện tại hỗ trợ giải quyết xung đột | Không trả dữ liệu vượt quyền |
| `documentationUrl` | Link tài liệu phụ nếu cần | Không tạo nguồn tài liệu mâu thuẫn với `type` |
| `retryable` | Gợi ý về khả năng retry theo hợp đồng | Không thay thế status, `Retry-After` và an toàn idempotency |

Không phải tất cả các trường trên đều nên dùng. Mỗi trường mới làm tăng nghĩa vụ hỗ trợ tương thích. Chỉ thêm khi **client có một quyết định cụ thể cần dữ liệu ấy**.

### Extension cho lỗi validation nhiều trường

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "code": "VALIDATION_ERROR",
  "violations": [
    {
      "field": "items[0].quantity",
      "code": "MIN_VALUE",
      "minimum": 1
    },
    {
      "field": "shippingAddress.postalCode",
      "code": "INVALID_FORMAT"
    }
  ]
}
~~~

Client có thể hiển thị lỗi dưới từng trường mà **không cần tìm chuỗi `postalCode` trong `detail`**. Tài liệu phải định nghĩa cú pháp `field`: dấu chấm và chỉ số mảng như ví dụ, JSON Pointer, hay một cấu trúc khác. Không được để các endpoint dùng lẫn những cú pháp không tương thích.

**Lưu ý:** RFC 9457 không yêu cầu một tên extension cụ thể cho danh sách validation errors. Nếu đối tác có contract đã công bố `invalid-params` hoặc `errors`, cần tuân thủ contract đó thay vì tự đổi thành `violations`.

### Không nhúng mọi thông tin debug vào extension

Không trả:

~~~json
{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal error",
  "status": 500,
  "sqlQuery": "SELECT ...",
  "stackTrace": "..."
}
~~~

Thông tin như query, stack trace, endpoint nội bộ, access token, session cookie hoặc mã định danh của tenant khác nên được ghi trong **hệ thống log bảo mật** nếu cần, không gửi vào response cho client.

## 8. Problem Details đi cùng các HTTP status và header khác nhau

**Problem Details là body lỗi, không thay thế những header mà HTTP yêu cầu hoặc khuyến nghị trong từng trường hợp.**

| HTTP status | Tình huống | Header cần chú ý | Body Problem Details phù hợp |
| --- | --- | --- | --- |
| `400 Bad Request` | Request sai cú pháp hoặc sai cấu trúc | `Content-Type` | Type validation/syntax phù hợp |
| `401 Unauthorized` | Chưa có xác thực hợp lệ | **`WWW-Authenticate` bắt buộc** | Không lộ thông tin xác thực |
| `403 Forbidden` | Đã nhận diện nhưng không đủ quyền | Cấu hình cache/bảo mật | Type access denied nếu công bố |
| `404 Not Found` | Không tồn tại hoặc che giấu tài nguyên | Chính sách cache/quyền | Type not found hoặc `about:blank` |
| `405 Method Not Allowed` | Method không được hỗ trợ | **`Allow` bắt buộc** | Type method not allowed |
| `409 Conflict` | Xung đột trạng thái nghiệp vụ | Metadata cần để đối soát | Type conflict |
| `412 Precondition Failed` | `If-Match`/điều kiện HTTP không thỏa | Validator/ETag theo hợp đồng | Type precondition failed |
| `415 Unsupported Media Type` | Request body có media type không hỗ trợ | Kiểu nội dung request | Type unsupported media |
| `422 Unprocessable Content` | Nội dung hợp cú pháp nhưng sai quy tắc | `Content-Type` | Type validation có chi tiết trường |
| `429 Too Many Requests` | Vượt rate limit | `Retry-After` nếu có | Type rate-limit |
| `500 Internal Server Error` | Lỗi server không mong đợi | Correlation ID nếu có | Type internal error với thông tin tối thiểu |
| `503 Service Unavailable` | Tạm không sẵn sàng | `Retry-After` khi biết | Type service unavailable |
| `504 Gateway Timeout` | Gateway chờ upstream quá hạn | Metadata truy vết nếu có | Lỗi gateway, không khẳng định giao dịch chưa commit |

Một API có thể dùng `400` thay `422` cho validation nếu quy tắc rõ và nhất quán. Không nên tranh luận chỉ dựa trên một mã mà bỏ qua khả năng client xử lý và thông điệp hợp đồng.

### `401` không chỉ là body `AUTH_REQUIRED`

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Cần xác thực",
  "status": 401
}
~~~

`WWW-Authenticate` là một phần ngữ nghĩa HTTP của `401`; body JSON không thay thế header này.

### `405` phải có `Allow`

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/method-not-allowed",
  "title": "Phương thức không được hỗ trợ",
  "status": 405
}
~~~

Danh sách `Allow` phải phản ánh method thực sự có tại tài nguyên đích, theo quy tắc giao thức. Không thêm method không tồn tại chỉ để “đầy đủ CRUD”.

### `429` và `Retry-After`

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/rate-limit-exceeded",
  "title": "Đã vượt giới hạn yêu cầu",
  "status": 429,
  "detail": "Vui lòng giảm tần suất gửi yêu cầu."
}
~~~

`Retry-After: 30` là chỉ dẫn đợi 30 giây trong cách biểu diễn này; nó cũng có thể dùng HTTP-date. **Header này không phải trường thành viên bắt buộc của Problem Details**, và không phải mọi 429 đều có nó. Client phải kết hợp với deadline, backoff/jitter, giới hạn số lần thử và an toàn nghiệp vụ.

## 9. Khi nào không nên cố trả Problem Details?

Không có nghĩa mỗi response đều phải mang body lỗi.

### Thành công: trả biểu diễn tài nguyên, không dùng “problem” giả

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_517
Content-Type: application/json

{
  "id": "ord_517",
  "status": "draft"
}
~~~

Đây là một response thành công, không cần bọc thành `application/problem+json`. Trên thực tế Problem Details là khuôn có thể dùng cùng nhiều status theo đặc tả, nhưng đối với API tài nguyên thông thường, **không nên lạm dụng nó để mô tả mọi kết quả thành công**.

### Response không có body

- `204 No Content` không có response body.
- `304 Not Modified` không có response body.
- `HEAD` không trả response body, dù `GET` tương ứng có thể trả nội dung.
- `205 Reset Content` cũng không có nội dung theo ngữ nghĩa của status.

Không cố gắn Problem Details JSON vào `204` hoặc `304` chỉ để “đồng nhất schema”.

### Lỗi mạng khi chưa có response HTTP

Những lỗi như DNS failure, TLS handshake failure, TCP connection reset hoặc client deadline exceeded có thể xảy ra **trước khi client nhận được HTTP status**.

~~~text
Client → proxy/gateway → backend
  |
  +-- timeout trước khi nhận response
      → không có HTTP status, không có Content-Type, không có Problem Details
~~~

Không tự gán lỗi mạng thành `HTTP 500` trong tầng HTTP client. Có thể tạo **một cấu trúc lỗi nội bộ của SDK** để biểu diễn lỗi transport, nhưng phải giữ rõ rằng đó **không phải response HTTP từ server**.

### Streaming và response đã bắt đầu

Nếu server đã gửi `200 OK` cùng headers và một phần body, rồi dependency bị lỗi, nó không thể luôn thay status thành `500` hoặc quay lại gửi một Problem Details hoàn chỉnh ở đầu response. Với SSE, WebSocket, gRPC streaming hoặc body lớn, cần cơ chế báo lỗi riêng của giao thức stream hoặc kết thúc luồng rõ ràng.

**Problem Details phù hợp nhất khi server còn khả năng tạo một HTTP response lỗi hoàn chỉnh.**

## 10. Phân biệt lỗi request HTTP và trạng thái thất bại của một job

Một lỗi thường gặp là dùng `500` cho mọi lần client tra cứu một tác vụ đã thất bại trước đó.

Luồng có thể là:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API
    C->>A: POST /v1/export-jobs
    A-->>C: 202 Accepted + jobId=job_901
    C->>A: GET /v1/export-jobs/job_901
    A-->>C: 200 OK + status=running
    Note over A: Công việc xuất báo cáo thất bại
    C->>A: GET /v1/export-jobs/job_901
    A-->>C: 200 OK + status=failed + thông tin nguyên nhân
~~~

Tại lần GET cuối:

- **HTTP 200:** đọc tài nguyên job thành công.
- **`job.status = failed`:** công việc nghiệp vụ có kết quả thất bại.

Đây **không phải mâu thuẫn** vì hai trạng thái nói về hai đối tượng khác nhau. API có thể nhúng một problem object vào biểu diễn job theo schema riêng, ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "job_901",
  "status": "failed",
  "failure": {
    "type": "https://api.example.com/problems/export-source-unavailable",
    "title": "Không lấy được dữ liệu nguồn",
    "status": 503
  }
}
~~~

Ở đây `failure` là **thuộc tính của tài nguyên job**, không phải trực tiếp một HTTP Problem Details response cho GET hiện tại. Nếu dùng field `status` trong object lồng, phải tài liệu hóa rõ nó tham chiếu đến **lỗi lúc thực thi công việc**. Có thể đơn giản hóa bằng `failureCode` và `failureMessage` theo nhu cầu; quan trọng nhất là không đánh tráo kết quả đọc job với kết quả thực thi job.

Ngược lại, nếu `GET /v1/export-jobs/job_901` thực sự thất bại vì backend không thể đọc dữ liệu, một `503` với Problem Details có thể là kết quả phù hợp.

## 11. Lỗi sau timeout: body không thể bảo đảm kết quả nghiệp vụ

Một request tạo đơn có thể được thực hiện thành công ở backend, nhưng gateway trả `504 Gateway Timeout` vì phản hồi tới quá muộn:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Orders API
    participant D as Database
    C->>G: POST /v1/orders + Idempotency-Key
    G->>O: Forward
    O->>D: Ghi đơn ord_517
    D-->>O: COMMIT thành công
    Note over G: Hết timeout chờ upstream
    G-->>C: 504 Gateway Timeout + Problem Details (nếu cấu hình)
    O--xG: 201 Created đến quá muộn
    C->>G: Tra cứu hoặc retry cùng key
    G-->>C: Kết quả theo hợp đồng đối soát
~~~

Phản hồi gateway có thể là:

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
X-Request-Id: req_8a1

{
  "type": "https://api.example.com/problems/upstream-timeout",
  "title": "Hết thời gian chờ dịch vụ phụ thuộc",
  "status": 504,
  "detail": "Không nhận được kết quả kịp thời. Trạng thái xử lý nghiệp vụ chưa được xác nhận.",
  "requestId": "req_8a1"
}
~~~

**Không được gắn vào body lời khẳng định `"orderCreated": false` nếu gateway không biết điều đó.** Problem Details giúp mô tả lỗi giao tiếp; nó không làm cho gateway tự biết giao dịch đã commit hay chưa.

Với thao tác ghi có thể tạo trùng, hợp đồng phải cung cấp cách đối soát:

- Idempotency key theo cùng ý định nghiệp vụ, cùng payload.
- URI tra cứu trạng thái theo request ID hoặc business reference, nếu hỗ trợ.
- Tài nguyên tác vụ bất đồng bộ có ID khi quy trình thường dài.
- Quy tắc retry có giới hạn và không gây bão tải.

Header `Idempotency-Key` trong ví dụ là **quy ước ứng dụng**, không tự có hiệu lực chỉ vì được gửi. Backend phải định nghĩa và thực thi phạm vi, TTL, xử lý key trùng/khác payload và lưu kết quả.

## 12. Quy trình xử lý Problem Details ở phía client

Một client bền vững không nên mặc định rằng mọi lỗi đều là JSON đúng schema. Nó có thể xử lý theo các nhánh:

~~~mermaid
flowchart TD
    A["Gửi HTTP request"] --> B{"Đã nhận HTTP response?"}
    B -->|"Không"| T["Lỗi transport/timeout<br/>Không bịa HTTP status"]
    B -->|"Có"| C{"Status 2xx/3xx/4xx/5xx?"}
    C -->|"2xx"| S["Xử lý success theo status<br/>201/202/204..."]
    C -->|"3xx"| R["Xử lý redirect/cache<br/>theo HTTP"]
    C -->|"4xx/5xx"| D{"Content-Type là<br/>application/problem+json?"}
    D -->|"Có"| E["Parse JSON, nhận type<br/>và extension hợp lệ"]
    D -->|"Không"| F["Fallback theo HTTP status<br/>và correlation ID nếu có"]
    E --> G["Phân loại hành động theo hợp đồng"]
    F --> G
    T --> G
~~~

Một quy trình thực tế:

1. Bắt exception mạng riêng: timeout, DNS, TLS, connection reset.
2. Nếu nhận response, phân loại bằng HTTP status; kiểm tra `Content-Type` và khả năng có body.
3. Với `application/problem+json`, parse JSON có kiểm soát kích thước và xử lý trường vắng mặt.
4. Dùng `type`/`code` theo contract để quyết định trường hợp nghiệp vụ đã biết.
5. Với type chưa biết, fallback theo nhóm/status, **không parse `title`/`detail` bằng biểu thức chuỗi**.
6. Tôn trọng các header quan trọng như `WWW-Authenticate`, `Allow`, `Retry-After`.
7. Chỉ retry khi **an toàn cho method và ý định nghiệp vụ**, còn đủ ngân sách và không trái chỉ dẫn server.
8. Ghi nhận `requestId`/trace ID để đối soát, nhưng tránh log token và dữ liệu cá nhân.

### Mã giả Python xử lý response

~~~python
def classify_response(response):
    status = response.status_code
    content_type = response.headers.get("Content-Type", "")
    media_type = content_type.split(";", 1)[0].strip().lower()

    if 200 <= status < 300:
        return {"kind": "success", "status": status}

    # Một ví dụ đơn giản chỉ tập trung vào lỗi có body.
    if media_type == "application/problem+json":
        try:
            problem = response.json()
            if isinstance(problem, dict):
                return {
                    "kind": "http_problem",
                    "status": status,
                    "type": problem.get("type", "about:blank"),
                    "code": problem.get("code"),
                    "detail": problem.get("detail"),
                    "retry_after": response.headers.get("Retry-After"),
                }
        except ValueError:
            pass

    return {
        "kind": "http_error",
        "status": status,
        "retry_after": response.headers.get("Retry-After"),
    }
~~~

Đây là **mã giả minh họa**: một SDK thực tế còn cần xử lý `3xx`, `304`, `HEAD`, giới hạn body, lỗi đọc giữa chừng, bảo vệ dữ liệu log và những yêu cầu đặc thù của HTTP client. Hàm được gọi **sau khi đã nhận response**; lỗi không có response được xử lý bên ngoài.

### Không suy đoán retry từ một extension

Nếu API trả `"retryable": true` như một extension, điều đó chỉ có thể là một **gợi ý**. Client vẫn phải xét:

- `POST` có idempotency key hoặc phương án đối soát chưa?
- Retry có thể tạo thêm đơn/nhân đôi thanh toán không?
- Có `Retry-After` hoặc quota cần tôn trọng không?
- Còn deadline và retry budget không?
- Có nhiều tầng cùng retry gây nhân số lần gọi không?

Không biến một boolean trong body thành lệnh “gửi lại ngay vô hạn”.

## 13. Tài liệu hóa Problem Details trong OpenAPI

Mô tả lỗi phải công bố **HTTP status, Content-Type, schema và problem types/extension**. Một trích đoạn OpenAPI 3.0.3:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0

components:
  schemas:
    Problem:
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
        instance:
          type: string
          format: uri-reference
        code:
          type: string

    ValidationProblem:
      allOf:
        - $ref: '#/components/schemas/Problem'
        - type: object
          properties:
            violations:
              type: array
              items:
                type: object
                required: [field, code]
                properties:
                  field:
                    type: string
                  code:
                    type: string

paths:
  /v1/orders:
    post:
      summary: Tạo đơn hàng
      responses:
        '201':
          description: Đã tạo đơn
          headers:
            Location:
              description: URI của đơn hàng được tạo
              schema:
                type: string
        '422':
          description: Dữ liệu đầu vào không hợp lệ
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ValidationProblem'
        '409':
          description: Xung đột nghiệp vụ
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
~~~

Đây là **trích đoạn học tập** chứ không phải một hợp đồng API hoàn chỉnh; chưa có request body, security scheme, toàn bộ status, ví dụ và các ràng buộc nghiệp vụ. Các thành viên chuẩn của Problem Details vốn có tính tùy chọn theo RFC, nhưng **API riêng có thể yêu cầu thêm trường nhất định** trong một problem type cụ thể. Cần công bố yêu cầu đó để SDK kiểm tra thống nhất.

### Công bố registry problem types

Một bảng tài liệu đơn giản:

| Type | HTTP status chính | Extension | Hành động mong đợi |
| --- | --- | --- | --- |
| `/problems/validation-error` | `422` | `violations` | Sửa từng trường |
| `/problems/order-state-conflict` | `409` | Có thể `currentState` khi được phép | Đọc lại trạng thái, đổi hành động |
| `/problems/rate-limit-exceeded` | `429` | Có thể `requestId` | Tôn trọng `Retry-After` và giới hạn tải |
| `/problems/upstream-timeout` | `504` | Có thể `requestId` | Đối soát trạng thái khi có ghi |
| `/problems/authentication-required` | `401` | Không bắt buộc | Xử lý challenge xác thực |

Các type URI thực tế nên có miền và đường dẫn đầy đủ, ví dụ `https://api.example.com/problems/validation-error`. Bảng chỉ dùng dạng rút gọn để dễ đọc.

## 14. Tương thích với API cũ và những hệ thống trung gian

Nhiều API đã có kiểu lỗi truyền thống:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{
  "errorCode": "INVALID_QUANTITY",
  "message": "Invalid quantity"
}
~~~

Chuyển sang Problem Details có thể cải thiện sự nhất quán, nhưng **đổi Content-Type và schema là thay đổi hợp đồng có thể phá client cũ**.

Một kế hoạch chuyển đổi thực tế:

1. Kiểm kê những kiểu response lỗi đã được đối tác sử dụng, gồm cả các lỗi do gateway tự tạo.
2. Xác định ánh xạ từ mã lỗi cũ sang `type` ổn định và các extension cần giữ.
3. Viết tài liệu/openAPI và contract tests trước khi đổi response công khai.
4. Nếu cần, hỗ trợ song song theo phiên bản API hoặc chiến lược thương lượng nội dung được công bố.
5. Giữ logic xử lý fallback của client cho lỗi HTML, text hoặc response thiếu body.
6. Đo tỉ lệ client cũ, thông báo deprecation và theo dõi lỗi parse sau triển khai.
7. Đồng bộ cả gateway, WAF, load balancer và backend về status/header/schema khi có thể.

### Gateway có thể không tuân theo body backend

Một gateway có thể chặn token thiếu và tự trả:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="gateway"
Content-Type: text/html

<html><body>Unauthorized</body></html>
~~~

Nếu contract công bố “mọi `401` đều là `application/problem+json`” nhưng gateway thực tế trả HTML, lời hứa đó **không đúng**. Cần sửa cấu hình gateway hoặc công bố ngoại lệ thành thật, kèm fallback trong SDK.

Tương tự, gateway có thể trả `429` hay `504` trước khi backend biết request. Đừng suy ra rằng một lỗi không có trong log backend nghĩa là client chưa từng gửi request; phải kiểm tra log của các tầng trung gian.

### Content negotiation

Client có thể gửi `Accept: application/problem+json` nếu muốn nhận định dạng này, nhưng server vẫn phải tuân theo cơ chế thương lượng nội dung và các kiểu biểu diễn được hỗ trợ. Trong nhiều API, client khai báo `Accept: application/json` cho response thành công và server trả `application/problem+json` khi lỗi theo hợp đồng; cần kiểm chứng khả năng chấp nhận media type với client cụ thể.

Không coi việc chỉ thêm một header `Accept` là đủ để backend/gateway tự động hiểu Problem Details. **Định dạng và status được quyết định bởi server theo contract đã công bố.**

## 15. Bảo mật, quyền truy cập và dữ liệu nhạy cảm trong lỗi

Problem Details có tính cấu trúc nên rất tiện để mô tả lỗi, nhưng cũng dễ bị lạm dụng để tiết lộ quá nhiều thông tin.

### Không công bố thông tin nội bộ không cần thiết

Tránh để `detail` hoặc extension chứa:

- SQL statement, stack trace, tên máy, port nội bộ và cấu hình hạ tầng.
- Access token, API key, cookie, header `Authorization` hoặc bí mật khác.
- Thông tin khách hàng/đơn hàng của tổ chức mà caller không có quyền.
- Danh sách tài khoản tồn tại nếu luồng đăng ký cần chống user enumeration.
- Đường dẫn file vật lý hoặc thông tin có thể dùng để thăm dò hệ thống.

Một lỗi server có thể trả tối thiểu:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
X-Request-Id: req_91d

{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Không thể hoàn tất yêu cầu",
  "status": 500,
  "requestId": "req_91d"
}
~~~

Bản ghi chi tiết hơn có thể nằm trong log nội bộ gắn cùng request ID. **Không trả stack trace ngoài public API chỉ để tiện debug.**

### `404` có thể được dùng để che giấu

Một API có thể dùng `404 Not Found` thay vì `403 Forbidden` để không tiết lộ một tài nguyên có tồn tại hay không đối với caller không có quyền. Khi đó, body cũng không được tự tiết lộ: “Đơn ord_517 thuộc tổ chức org_b, bạn không có quyền”.

Bảo mật phải nhất quán giữa **status, type, detail và extension**. Không thể che giấu bằng status `404` nhưng đưa tên khách hàng vào `detail`.

### Không biến nội dung phản hồi thành HTML không được escape

`title`, `detail` và những trường phản chiếu input có thể chứa ký tự do người dùng cung cấp. Khi hiển thị trên web, client phải escape theo ngữ cảnh đầu ra; không chèn raw HTML từ response vào DOM theo cách nguy hiểm.

### `instance` và request ID không phải token truy cập

Một URI `instance` hoặc `requestId` hỗ trợ điều tra sự cố, **không tự cấp quyền xem dữ liệu log**. Nếu có endpoint cung cấp thông tin về occurrence, nó cần xác thực/phân quyền và giới hạn thông tin. Nếu không muốn công khai URI như vậy, có thể bỏ `instance` và chỉ đưa một correlation ID an toàn trong extension.

## 16. Quan sát lỗi và phân loại retry trong vận hành

Một bộ dữ liệu chẩn đoán có thể kết hợp các lớp sau:

| Loại dữ liệu | Ví dụ | Vai trò |
| --- | --- | --- |
| HTTP status | `504` | Phân loại kết quả giao tiếp |
| Problem type | `upstream-timeout` | Phân loại vấn đề ổn định |
| Request ID | `req_8a1` | Tìm log ở gateway/backend |
| Trace ID | Một định danh truy vết phân tán | Liên kết nhiều span và dependency |
| Idempotency key | Khóa ý định tạo đơn theo hợp đồng | Đối soát và chống xử lý lặp |
| Business ID | `ord_517` | Tham chiếu tài nguyên nghiệp vụ |
| Attempt number | `1`, `2` | Phân biệt retry |
| Backend commit marker | Dấu vết ghi giao dịch nội bộ | Xác minh kết quả ghi |

Các ID này không có cùng ngữ nghĩa. Một retry có thể có **request ID mới** nhưng **cùng idempotency key**. Một trace có thể gồm nhiều lời gọi con; một business ID sống lâu hơn một request.

### Retry theo status và ngữ nghĩa

| Kết quả | Retry tự động? | Lý do |
| --- | --- | --- |
| `400`, `422` với lỗi trường | Thường không với cùng payload | Phải sửa dữ liệu |
| `401` | Không retry mù quáng | Thực hiện luồng xác thực phù hợp |
| `403` | Không retry vô hạn | Thiếu quyền |
| `404` | Theo ngữ nghĩa tài nguyên | Không mặc định đây là lỗi tạm thời |
| `409`, `412` | Đọc lại và giải quyết xung đột | Retry y nguyên có thể tiếp tục thất bại |
| `429` | Có thể sau khi giảm tốc, nếu an toàn | Xét `Retry-After` và hạn mức |
| `502`, `503`, `504` | Có thể trong giới hạn | Cần xét idempotency, deadline, backoff |
| Không có response do timeout/reset | Chưa rõ kết quả | Đối soát nếu có hiệu ứng ghi |

Problem Details có thể cung cấp thông tin chi tiết giúp quyết định hành động, nhưng **không làm một POST ghi trở nên an toàn để retry một cách tự động**.

## 17. Những sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `200 OK` + `{"success":false}` | Client/gateway coi lỗi là thành công | Trả status lỗi đúng và body phù hợp |
| Dùng `status` trong body để “ghi đè” HTTP status | Hai lớp phản hồi mâu thuẫn | Giữ HTTP status và `status` nhất quán |
| Trộn `type` với ID request cụ thể | Mỗi lỗi có type khác nhau | Type ổn định, occurrence dùng `instance` |
| Parse `detail` để xác định mã lỗi | Phá vỡ khi thay câu chữ/ngôn ngữ | Dùng `type` hoặc `code` ổn định |
| Mỗi endpoint đặt tên extension khác nhau | SDK phải có nhiều adapter | Thống nhất schema và registry |
| Trả stack trace trong `detail` | Rò dữ liệu nội bộ | Ghi log an toàn và correlation ID |
| `401` thiếu `WWW-Authenticate` | Thiếu ngữ nghĩa xác thực HTTP | Thêm challenge phù hợp |
| `405` thiếu `Allow` | Thiếu metadata bắt buộc | Liệt kê method được hỗ trợ |
| `429` có `Retry-After` nhưng body bảo retry ngay | Hướng dẫn mâu thuẫn | Một chính sách thống nhất |
| Tự tạo Problem Details cho `204`/`304` | Vi phạm quy tắc không có body | Không gửi body cho các status đó |
| Xem `504` là bằng chứng đơn chưa tạo | Tạo trùng khi retry | Idempotency/đối soát |
| Công bố mọi lỗi đều JSON nhưng gateway trả HTML | SDK parse thất bại | Chuẩn hóa gateway hoặc fallback |
| Ép tất cả lỗi vào `about:blank` | Client khó phân biệt lỗi nghiệp vụ | Có `type` riêng cho loại cần xử lý |
| Thay URI `type` tùy tiện | Client cũ không nhận ra lỗi | Quản lý phiên bản và registry |
| Tái dùng body `Problem Details` để báo job failed qua GET mà không tách ngữ nghĩa | Nhầm lỗi GET với lỗi công việc | Dùng trạng thái job và thuộc tính lỗi riêng |

## 18. Ma trận kiểm thử hợp đồng lỗi từ đầu đến cuối

Một bài kiểm thử tốt phải xác minh **status line, headers, body và hành vi xử lý lỗi của client**.

| Ca kiểm thử | Request | Kết quả cần kiểm tra |
| --- | --- | --- |
| Dữ liệu sai định dạng | Gửi JSON không hợp lệ | `400`, type syntax/validation theo hợp đồng |
| Dữ liệu hợp cú pháp nhưng quantity sai | `POST` với quantity `0` | `422` hoặc `400` theo chính sách, extension chỉ đúng trường |
| Thiếu token | Gọi tài nguyên bảo vệ | `401` và `WWW-Authenticate` |
| Không có quyền với đơn | Dùng token tenant khác | `403` hoặc `404` theo chính sách, không lộ dữ liệu |
| Không tìm thấy đơn | `GET` ID không tồn tại | `404`, body lỗi ổn định nếu có |
| Method bị cấm | `PUT` vào endpoint chỉ hỗ trợ `GET`/`PATCH` | `405` và `Allow` |
| Xung đột trạng thái | Hủy đơn đã giao | `409` + đúng problem type |
| Precondition thất bại | `PATCH` với ETag cũ | `412` và lỗi precondition |
| Vượt rate limit | Gửi vượt quota | `429`, `Retry-After` nếu công bố |
| Gateway upstream timeout | Cố ý làm upstream chậm | `504` hoặc client timeout, không khẳng định chưa commit |
| Lỗi body do gateway | Gateway trả HTML thay JSON | SDK fallback, không crash |
| `204`/`304`/`HEAD` | Request liên quan | Không parse body Problem Details |
| Localization | Đổi `Accept-Language` | `type` ổn định, `title`/`detail` có thể đổi |
| Unknown type | Server trả `type` mới | Client fallback an toàn theo status |
| Unknown extension | Server thêm field mới | Client không lỗi chỉ vì trường chưa biết |
| Không có `status` member | Body bỏ thành viên tùy chọn | Client vẫn xử lý theo HTTP status |
| Không có `instance` member | Body bỏ occurrence URI | Client vẫn xử lý hợp lệ |
| Đối soát sau timeout | Ghi thành công, response mất | Không tạo trùng theo quy tắc idempotency |

### Mã giả kiểm tra nhất quán

~~~python
def assert_problem_response(response, expected_status):
    assert response.status_code == expected_status

    content_type = response.headers.get("Content-Type", "")
    media_type = content_type.split(";", 1)[0].strip().lower()
    assert media_type == "application/problem+json"

    problem = response.json()
    assert isinstance(problem, dict)

    # Các thành viên cơ bản là tùy chọn; nếu có phải đúng kiểu/ngữ nghĩa.
    if "type" in problem:
        assert isinstance(problem["type"], str)
    if "title" in problem:
        assert isinstance(problem["title"], str)
    if "detail" in problem:
        assert isinstance(problem["detail"], str)
    if "status" in problem:
        assert problem["status"] == expected_status

    if expected_status == 401:
        assert "WWW-Authenticate" in response.headers
    if expected_status == 405:
        assert "Allow" in response.headers
~~~

Đây là **mã giả theo giao diện HTTP client Python**, không phải validator RFC hoàn chỉnh; API thực có thể bắt buộc `type` hoặc `code` theo contract riêng. Không dùng mã này cho `204`/`304` hoặc các trường hợp không có body.

### Kiểm thử có đi qua gateway và proxy

Chỉ kiểm tra handler trực tiếp sẽ bỏ sót nhiều vấn đề: gateway có thể tự tạo `401`/`429`/`504`, đổi `Content-Type`, bỏ header hoặc trả HTML mặc định. Vì vậy cần kiểm thử qua **public API endpoint**, nhất là với lỗi xác thực, rate limit, timeout và service unavailable.

## 19. Quy trình thiết kế một Problem Details contract

~~~mermaid
flowchart TD
    A["Một tình huống lỗi thực tế"] --> B["Xác định HTTP status phù hợp"]
    B --> C["Có type đặc thù cần client nhận diện?"]
    C -->|"Có"| D["Định nghĩa type URI ổn định"]
    C -->|"Không"| E["Có thể dùng about:blank"]
    D --> F["Định nghĩa title và detail"]
    E --> F
    F --> G["Cần extension có cấu trúc?"]
    G --> H["Quy định field, kiểu, bảo mật, version"]
    H --> I["Kiểm tra header HTTP bắt buộc"]
    I --> J["Tài liệu OpenAPI + examples + contract tests"]
~~~

Một quy trình thiết kế thực hành:

1. **Bắt đầu từ lỗi nghiệp vụ hoặc lỗi giao tiếp cụ thể**, không bắt đầu từ một mẫu JSON đẹp.
2. Chọn **HTTP status** phản ánh đúng nguyên nhân và trạng thái request; tách lỗi client, lỗi server và lỗi transport.
3. Quyết định **có cần problem type riêng không**; nếu không, `about:blank` có thể đủ.
4. Định nghĩa `type` như định danh ổn định; cung cấp trang tài liệu khi có ích.
5. Quy định `title` ngắn và `detail` theo từng occurrence, không dùng để máy phân nhánh.
6. Chỉ thêm extension nếu client thực sự cần dữ liệu có cấu trúc; đặt tên, kiểu và phạm vi rõ.
7. Đảm bảo `WWW-Authenticate`, `Allow`, `Retry-After` và các header theo HTTP không bị bỏ sót.
8. Thiết kế **an toàn thông tin**: hạn chế dữ liệu trong `detail`/extension và kiểm tra quyền với `instance`.
9. Gắn **correlation** và chiến lược quan sát, tránh biến log ID thành quyền truy cập.
10. Viết **OpenAPI/registry/test** cho HTTP status, header, media type và body.
11. Kiểm thử client gặp type mới, extension mới, response thiếu body hoặc HTML từ gateway.
12. Đánh giá khả năng tương thích trước khi đổi type, status hoặc schema đã công bố.

## 20. Tự luyện

**Tình huống 1.** Server trả `HTTP 200 OK`, body có `{"type":".../validation-error","status":422}`. Client nên làm gì và cần sửa gì?

**Gợi ý:** Đây là mâu thuẫn. Server cần trả HTTP status phù hợp, ví dụ `422` theo chính sách. Client không nên dùng body để hợp thức hóa `200` thành lỗi HTTP đã không được gửi.

**Tình huống 2.** `type` đang được tạo theo URL `/problems/order-ord_517-at-10-30` cho mỗi request. Vì sao khó tích hợp?

**Gợi ý:** Type phải nhận diện một **loại vấn đề** ổn định. ID lần xảy ra nên đi trong `instance` hoặc correlation extension; không khiến mỗi request tạo một type mới.

**Tình huống 3.** Một API trả `401` với body Problem Details đầy đủ nhưng thiếu `WWW-Authenticate`. Đã đúng chưa?

**Gợi ý:** Chưa. Problem Details không thay thế challenge xác thực mà HTTP yêu cầu cho `401`.

**Tình huống 4.** API gửi validation lỗi trong `detail` như chuỗi `"field=name; code=TOO_LONG"`, không có extension. Vấn đề gì?

**Gợi ý:** Client phải parse văn bản; thay ngôn ngữ sẽ phá logic. Nên thêm extension có cấu trúc theo một schema công bố.

**Tình huống 5.** Một GET đọc job trả `200` với `job.status=failed`. Có phải nên trả `500` và Problem Details?

**Gợi ý:** Không nếu lần đọc tài nguyên job thành công. Trạng thái thất bại của công việc là dữ liệu của job, khác với lỗi của GET hiện tại.

**Tình huống 6.** Gateway trả `504` cho POST tạo thanh toán; body nói `"paymentNotCreated":true` nhưng gateway không có thông tin commit. Có thể tin không?

**Gợi ý:** Không. `504` không chứng minh giao dịch chưa xảy ra. Cần cơ chế đối soát hoặc retry cùng idempotency key theo hợp đồng.

**Tình huống 7.** Server thêm extension `remediationUrl` vào problem type cũ; client cũ báo lỗi parse vì không biết field đó. Bên nào cần cải thiện?

**Gợi ý:** Client nên chịu được extension chưa biết. Đồng thời server phải duy trì tương thích, không làm thay đổi ý nghĩa của các field cũ.

**Tình huống 8.** Một error `404` dùng `about:blank`, không có `detail` và `instance`. Nó có còn hợp lệ về khái niệm Problem Details không?

**Gợi ý:** Có thể có. Những thành viên cơ bản là tùy chọn, và `about:blank` diễn đạt vấn đề chung theo status HTTP. API cụ thể có thể có yêu cầu chặt hơn trong contract của chính mình.

## 21. Checklist trước khi công bố

- [ ] Mỗi lỗi có **HTTP status** đúng ngữ nghĩa, không ẩn lỗi trong `200`.
- [ ] Khi dùng Problem Details JSON, `Content-Type` là `application/problem+json`.
- [ ] `type` xác định **loại lỗi ổn định**; `instance` nếu có xác định lần xảy ra lỗi.
- [ ] Không nhầm `type` với request ID, business ID hoặc thông điệp hiển thị.
- [ ] `title` ngắn, `detail` dành cho người đọc; client không parse text để phân nhánh.
- [ ] `status` nếu có khớp status HTTP do server tạo; không dùng để sửa một status line sai.
- [ ] `about:blank` chỉ dùng khi không cần type riêng theo hợp đồng.
- [ ] Extension `code`, `violations`, `requestId`... có ý nghĩa và schema rõ, không mâu thuẫn với type.
- [ ] Client chịu được thành viên tùy chọn vắng mặt và extension chưa biết.
- [ ] `401` có `WWW-Authenticate`; `405` có `Allow`.
- [ ] `429`/`503` và `Retry-After` được xử lý đúng nếu header được sử dụng.
- [ ] `204`, `304`, `HEAD` và lỗi không có HTTP response không bị ép parse JSON.
- [ ] Phân biệt lỗi khi đọc tài nguyên job với trạng thái công việc đã thất bại.
- [ ] Không trả stack trace, SQL, token hoặc dữ liệu tenant khác trong problem object.
- [ ] Có cách tra log bằng correlation ID mà không biến ID thành bí mật truy cập.
- [ ] Thao tác ghi sau `504`/timeout có quy trình đối soát và chống trùng.
- [ ] Type registry, OpenAPI, ví dụ response và contract tests được cập nhật đồng bộ.
- [ ] Kiểm thử cả gateway, WAF, proxy, rate limiter và backend trên đường vào công khai.
- [ ] Có kế hoạch tương thích khi chuyển từ JSON lỗi cũ sang Problem Details.
- [ ] Không tự động retry chỉ dựa vào một trường `retryable` mà bỏ qua method, deadline và idempotency.

## Ghi nhớ

**Problem Details là một khuôn biểu diễn lỗi HTTP, không phải phương thức thay thế HTTP status.** Với JSON, nó thường được truyền bằng `application/problem+json`. `type` nhận diện loại vấn đề; `title` tóm tắt dễ đọc; `status` tham chiếu status HTTP; `detail` mô tả lần lỗi cụ thể; `instance` nhận diện lần xảy ra. Các trường mở rộng như `code`, `violations` và `requestId` chỉ có ý nghĩa khi API công bố rõ hợp đồng của chúng.

Một API tích hợp đáng tin cậy cần giữ **status–headers–body nhất quán**, bảo vệ dữ liệu nhạy cảm, không nhầm lỗi HTTP với trạng thái nghiệp vụ của job, và không giả định mọi lỗi đều có body JSON. Khi type ổn định, client có fallback an toàn, gateway được kiểm thử và đường đối soát sau timeout được thiết kế, thông tin lỗi trở thành một phần hữu ích của hợp đồng giao tiếp giữa các hệ thống.
