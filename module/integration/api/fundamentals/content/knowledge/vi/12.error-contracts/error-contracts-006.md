# Cung cấp ngữ cảnh xử lý lỗi mà không lộ thông tin nội bộ

## 1. Vì sao một lỗi API phải vừa hữu ích, vừa an toàn?

Một hệ thống đối tác gửi yêu cầu tạo đơn hàng:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: partner-a-order-42

{
  "externalOrderId": "P-42",
  "customerId": "cus_8",
  "quantity": 0
}
~~~

Giả sử hệ thống từ chối vì **quantity** phải lớn hơn hoặc bằng 1. Có hai kiểu response đều không tốt.

**Quá ít thông tin:**

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"Something went wrong"}
~~~

Bên gọi không biết JSON sai, quyền truy cập bị từ chối hay giá trị nào cần sửa. Họ có thể retry nguyên request hàng chục lần và làm tăng tải vô ích.

**Quá nhiều thông tin:**

~~~text
500 Internal Server Error
OrderService.java:214
SQL: SELECT * FROM customer_private WHERE tenant_id = 'tenant-b'
jdbc:postgresql://db-prod-internal:5432/orders
Database user: orders_admin
JWT claims: [...]
Exception: org.example.InternalValidationException
~~~

Response kiểu này có thể tiết lộ **tên máy, cấu trúc cơ sở dữ liệu, định danh tenant khác, đường dẫn code, thông tin xác thực và chi tiết triển khai**. Nó vừa không giúp client sửa quantity vừa tạo thêm rủi ro an ninh.

Một phản hồi phù hợp hơn:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req_8f42
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/validation",
  "title": "Dữ liệu đầu vào không hợp lệ",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "requestId": "req_8f42",
  "errors": [
    {
      "path": "/quantity",
      "code": "MIN_VALUE",
      "message": "quantity phải lớn hơn hoặc bằng 1."
    }
  ]
}
~~~

Ở đây, client biết **loại lỗi**, **trường cần sửa**, **quy tắc bị vi phạm** và **mã tra cứu sự cố**. Response không cần tiết lộ controller nào xử lý, bảng dữ liệu nào được truy vấn hoặc thông tin riêng tư của đối tượng khác.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được thiết kế như **hợp đồng giao tiếp giữa các hệ thống**, từ request-response, HTTP và dữ liệu đến lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng. Bài học thuộc chương **Thiết kế lỗi như một phần của hợp đồng** và tập trung vào quyết định:

> **Công bố đủ ngữ cảnh để bên gọi biết cách xử lý; giữ thông tin chẩn đoán nhạy cảm bên trong ranh giới vận hành được bảo vệ.**

**Sau bài học**, người học có thể xác định thông tin lỗi nào nên trả cho client, cách dùng HTTP status và mã lỗi ổn định, thiết kế Problem Details, phân quyền cho thông tin lỗi, liên kết response với log nội bộ, tránh rò rỉ qua gateway/stack trace, và kiểm thử an toàn cũng như tương thích của error contract.

## 2. Hai người đọc, hai nhu cầu thông tin khác nhau

Khi có lỗi, thường có hai đối tượng cần thông tin:

1. **Caller/SDK/người dùng ứng dụng:** cần quyết định **sửa request, đăng nhập lại, chờ, thử lại an toàn, tra cứu kết quả hay liên hệ hỗ trợ**.
2. **Đội vận hành/backend:** cần điều tra **thành phần lỗi, nguyên nhân gốc, stack trace, dependency, request path, truy vấn DB, trace, thời điểm và dữ liệu quan sát** trong môi trường có phân quyền.

Hai nhu cầu này không nên được giải quyết bằng cùng một nội dung response.

| Nội dung | Public error response | Internal log/trace có kiểm soát |
| --- | --- | --- |
| HTTP status | Có | Có |
| Mã lỗi ổn định | Có | Có |
| Hướng khắc phục ở mức hợp đồng | Có, nếu an toàn | Có |
| Đường dẫn tới field input lỗi | Có khi người gọi có quyền và trường không nhạy cảm | Có, theo chính sách |
| Correlation/request ID | Có | Có |
| Stack trace/exception class | **Không** | Có thể, quyền hạn và retention phù hợp |
| SQL query, DB table, hostname nội bộ | **Không** | Chỉ khi thực sự cần, đã giảm thiểu dữ liệu nhạy cảm |
| API key, token, session cookie, mật khẩu | **Không** | **Không log thô** |
| Dữ liệu của tenant/người dùng khác | **Không** | Chỉ những bộ phận được phép, theo nhu cầu tối thiểu |
| Downstream raw response/body | Thông thường **không** | Có thể lưu metadata an toàn; không mặc định lưu toàn bộ body |

**Nguyên tắc thiết kế:** Coi error response là **giao diện công khai có phiên bản**, còn log nội bộ là một **kênh chẩn đoán riêng**, chịu chính sách bảo mật và quyền truy cập khác.

### 2.1. Ngữ cảnh có ích không đồng nghĩa công bố nguyên nhân triển khai

Client cần biết **“khóa đơn đã được dùng cho một ý định khác”**, không cần biết **tên unique index trong PostgreSQL**. Client cần biết **“dịch vụ tạm không sẵn sàng, có thể tra cứu trạng thái thao tác”**, không cần hostname của cluster và đoạn exception của HTTP client nội bộ.

### 2.2. Thông tin an toàn còn phụ thuộc người gọi

Một người đã xác thực và được phép sửa một đơn có thể xem lỗi **trường quantity sai**. Một người không có quyền truy cập đơn không nhất thiết được biết đơn đó tồn tại, đang ở trạng thái nào hoặc có bao nhiêu hàng trong kho.

Do đó, quyết định **chi tiết lỗi nào được phép xuất hiện** phải dựa trên **thông tin xác thực, phạm vi tài nguyên, loại thao tác và chính sách tiết lộ dữ liệu**, chứ không chỉ mức độ nghiêm trọng của exception.

## 3. Từ lỗi kỹ thuật đến hợp đồng hành động

Một error contract tốt trả lời năm câu hỏi:

1. **Điều gì đã xảy ra ở mức công khai?** HTTP status và loại lỗi.
2. **Yêu cầu nào bị ảnh hưởng?** Request/operation identifier được phép hiển thị.
3. **Bên gọi phải làm gì?** Sửa trường, lấy lại quyền, đọc lại tài nguyên, giảm tốc, retry có kiểm soát hoặc đối soát.
4. **Có an toàn để retry không?** Phân biệt lỗi dữ liệu chắc chắn với outcome chưa xác định sau timeout.
5. **Nếu không tự khắc phục được thì tra cứu thế nào?** Mã tham chiếu hỗ trợ và tài liệu hướng dẫn.

Ví dụ bảng quyết định:

| Tình huống | Ngữ cảnh nên công bố | Hành động hợp lý |
| --- | --- | --- |
| JSON sai cú pháp | 400 + **MALFORMED_JSON**, mô tả ngắn | Sửa cú pháp |
| Content-Type không hỗ trợ | 415 + **UNSUPPORTED_MEDIA_TYPE**, định dạng hỗ trợ nếu an toàn | Đổi serializer/header |
| quantity ngoài miền | 422/400 + **VALIDATION_FAILED**, path + constraint | Sửa giá trị |
| Trùng externalOrderId của cùng tenant | 409 + mã xung đột phù hợp | Đối chiếu đơn đã có |
| If-Match cũ | 412 + **PRECONDITION_FAILED** | Đọc lại ETag trước khi cập nhật |
| Không đủ quyền | 403 hoặc 404 theo chính sách | Dùng tài khoản/quyền phù hợp, không dò tài nguyên |
| Vượt quota | 429; có thể có Retry-After | Giảm tần suất |
| Server tạm quá tải | 503 + mã lỗi chung an toàn | Retry giới hạn nếu thao tác an toàn |
| Downstream timeout sau lệnh ghi | Lỗi tạm thời hoặc trạng thái pending/unknown theo hợp đồng | Tra cứu operation, không tạo intent mới |
| Lỗi nội bộ bất ngờ | 500 + **INTERNAL_ERROR** + requestId | Gửi mã tham chiếu cho bộ phận hỗ trợ |

**Lưu ý:** Đây là các lựa chọn thiết kế thường phù hợp, không phải bảng status bắt buộc cho mọi API. Một API có thể dùng 400 thay vì 422 cho validation nếu công bố nhất quán. Không được khẳng định mọi lỗi 500/503/504 đều an toàn để retry một POST không idempotent.

## 4. Phân loại lỗi theo ranh giới, không theo tên exception

Một hệ thống có thể ném exception ở nhiều nơi:

~~~mermaid
flowchart TD
    C["Caller"] --> G["Gateway / xác thực / quota"]
    G --> P["Parse HTTP / JSON"]
    P --> V["Schema validation"]
    V --> D["Domain và authorization theo tài nguyên"]
    D --> DB["Database / transaction"]
    D --> X["Downstream service"]
    DB --> M["Error mapper công khai"]
    X --> M
    V --> M
    P --> M
    G --> M
    M --> R["HTTP status + problem type/code + requestId"]
    M --> L["Log/trace nội bộ có phân quyền"]
~~~

Tên exception như **DatabaseTimeoutException**, **SQLException** hoặc **NullPointerException** là chi tiết triển khai; **không nên biến chúng trực tiếp thành mã lỗi công khai**. Cùng một lỗi kỹ thuật có thể mang nghĩa hợp đồng khác nhau tùy thời điểm:

- DB unique violation ở **externalOrderId** có thể tương ứng **409 Conflict** nếu đây là xung đột nghiệp vụ đã hiểu.
- DB connection pool cạn có thể dẫn đến **503** hoặc **500** theo ngữ cảnh, không thể dịch thành 409.
- Downstream trả lỗi **INSUFFICIENT_STOCK** là kết quả nghiệp vụ xác định nếu đã xác thực và tin cậy.
- Downstream timeout khi ghi có thể khiến kết quả **chưa rõ**, không được tự đổi thành “không giữ hàng”.

### 4.1. Không dùng exception message thô làm detail

Mẫu không an toàn:

~~~javascript
// Mã minh họa KHÔNG NÊN dùng.
catch (error) {
  return jsonResponse(500, {
    error: error.message,
    stack: error.stack
  });
}
~~~

**error.message** có thể chứa query, đường dẫn nội bộ, thông tin người dùng hoặc header downstream. **error.stack** có thể tiết lộ tên class, thư viện, đường dẫn tệp, phiên bản triển khai và cấu trúc hạ tầng.

Mẫu thiết kế thích hợp hơn là ánh xạ **loại lỗi đã phân loại** sang **mã và nội dung công khai được cho phép**, ghi chi tiết vào kênh nội bộ an toàn.

### 4.2. Unknown error phải được xử lý theo mặc định an toàn

Đừng cố tạo một title duy nhất từ mọi exception class. Khi không có mapping rõ, dùng **500 Internal Server Error** và một mã chung ổn định như **INTERNAL_ERROR**, cung cấp requestId cho hỗ trợ. Không trả code **NULL_POINTER_EXCEPTION** hoặc message “connection to db-primary-02 refused” chỉ để client thấy “chi tiết”.

## 5. Problem Details theo RFC 9457

**RFC 9457 — Problem Details for HTTP APIs** cung cấp một định dạng có cấu trúc giúp mô tả lỗi trong HTTP response, thường dùng media type **application/problem+json**.

Một mẫu:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Dữ liệu đầu vào không hợp lệ",
  "status": 422,
  "detail": "Một hoặc nhiều trường không đáp ứng quy tắc.",
  "instance": "/problem-occurrences/req_8f42",
  "code": "VALIDATION_FAILED",
  "requestId": "req_8f42",
  "errors": [
    {
      "path": "/quantity",
      "code": "MIN_VALUE",
      "message": "Giá trị phải lớn hơn hoặc bằng 1."
    }
  ]
}
~~~

### 5.1. Các member tiêu chuẩn và ý nghĩa

| Member | Vai trò | Cẩn trọng khi công bố |
| --- | --- | --- |
| **type** | URI reference xác định loại vấn đề; mặc định là **about:blank** nếu không có | Không để URI chỉ tới host nội bộ; type nên có ngữ nghĩa ổn định |
| **title** | Mô tả ngắn, dễ đọc, về **loại vấn đề** | Không nhúng thông tin nhạy cảm từng occurrence vào title |
| **status** | Mã HTTP status của vấn đề, mang tính tư vấn trong body | Đảm bảo nhất quán với HTTP status thực; client nên ưu tiên status ở response |
| **detail** | Giải thích cụ thể hơn cho **lần lỗi này**, phục vụ con người | Không chèn stack trace, PII, SQL, tên host hay raw downstream message |
| **instance** | URI reference nhận diện **một lần xảy ra vấn đề** | Không buộc chứa URL log nội bộ, token, user ID nhạy cảm |

RFC 9457 cho phép **extension members** để bổ sung dữ liệu phù hợp miền ứng dụng. Ví dụ **code**, **requestId** và **errors** ở trên là phần mở rộng **do hợp đồng API tự quy định**, không phải tất cả đều bắt buộc của chuẩn.

Nếu dùng **type: about:blank**, loại vấn đề được hiểu theo semantics HTTP status; không cần tự tạo một URI tài liệu riêng cho mọi trường hợp nhỏ. Khi định nghĩa type riêng, nên giữ **URI ổn định**, giải thích ý nghĩa và cách xử lý phù hợp trong tài liệu có thể truy cập.

### 5.2. Không biến URL type/instance thành lối tắt rò rỉ

Tránh:

~~~text
type: http://internal-errors.service.cluster.local/java/NullPointerException
instance: /home/production/app/src/OrderController.java:227
~~~

Thay bằng một **public problem type** hoặc **about:blank**, có thể bỏ **instance** nếu không cần. Nếu có **instance** để tra cứu, nó không tự tạo quyền đọc log. Endpoint chi tiết sự cố, nếu tồn tại, vẫn phải được xác thực và phân quyền.

### 5.3. Human-readable không phải machine-readable

Client không nên viết:

~~~javascript
if (problem.detail.includes("không đủ tồn kho")) {
  // tự động thử lại...
}
~~~

Ngôn ngữ của **detail** có thể thay đổi khi biên tập hoặc dịch. Logic ứng dụng nên dựa vào **HTTP status + type/code có semantics được công bố**, và các trường bổ sung ổn định như **retryAfter** hoặc **operationId** khi cần.

### 5.4. Problem Details không tự buộc API làm đúng bảo mật

Một body tuân thủ định dạng Problem Details vẫn có thể rò rỉ dữ liệu nếu **detail** chứa SQL hay **errors[].rejectedValue** chứa mật khẩu. **Định dạng chuẩn là cấu trúc, còn quyết định công bố thông tin là trách nhiệm bảo mật của API**.

## 6. Thiết kế một bộ mã lỗi công khai ổn định

Một bộ mã lỗi cần có tính nhận diện và ngữ nghĩa ổn định để client hành động được.

| Mã lỗi ví dụ | Status thường dùng | Ý nghĩa công khai |
| --- | --- | --- |
| **MALFORMED_JSON** | 400 | Không thể đọc cú pháp JSON |
| **UNSUPPORTED_MEDIA_TYPE** | 415 | Request content không thuộc tập định dạng hỗ trợ |
| **VALIDATION_FAILED** | 422 hoặc 400 | Một hoặc nhiều trường input không hợp lệ |
| **RESOURCE_NOT_FOUND** | 404 | Không có tài nguyên có thể cung cấp cho caller theo hợp đồng |
| **ACCESS_DENIED** | 403 | Caller không được phép thực hiện thao tác |
| **EXTERNAL_ORDER_ID_CONFLICT** | 409 | Định danh ngoài đã gắn với một intent/tài nguyên khác |
| **PRECONDITION_FAILED** | 412 | Validator/điều kiện HTTP không thỏa |
| **RATE_LIMIT_EXCEEDED** | 429 | Giới hạn tốc độ/chi phí truy cập |
| **SERVICE_UNAVAILABLE** | 503 | Dịch vụ tạm không thể tiếp nhận/phục vụ |
| **INTERNAL_ERROR** | 500 | Lỗi nội bộ không công bố nguyên nhân triển khai |

### 6.1. Không đưa công nghệ triển khai vào mã công khai

Mã **ORDER_ALREADY_EXISTS** tốt hơn **POSTGRES_UNIQUE_VIOLATION_23505** cho nghiệp vụ trùng đơn. Nếu đổi từ PostgreSQL sang một kho lưu trữ khác, semantics nghiệp vụ không đổi và client không cần cập nhật.

### 6.2. Không cần một mã riêng cho từng dòng code

Nếu có hàng nghìn mã công khai nhưng không ai biết cách hành động khác nhau, client khó duy trì. Chỉ tạo **type/code riêng khi nó cung cấp ngữ nghĩa khác hoặc hành động khác**. Ngược lại, gộp mọi thứ thành **BAD_REQUEST** cũng làm mất khả năng xử lý.

Một quy ước có thể là:

- **Loại ổn định**: VALIDATION_FAILED, CONFLICT, RATE_LIMIT_EXCEEDED...
- **Lý do có cấu trúc**: errors[].code, path hoặc subtype nếu cần.
- **Thông điệp**: thân thiện, có thể địa phương hóa và không chứa thông tin nội bộ.

### 6.3. HTTP status không thay thế business code

**409 Conflict** có thể xuất hiện với cùng một thao tác vì **trùng externalOrderId**, **trạng thái đơn không cho sửa** hoặc **reservation đã bị consume**. Client cần **mã lỗi ổn định khác nhau** nếu cách xử lý từng tình huống khác nhau.

Tương tự, **500** không nên được tách thành hàng chục nguyên nhân công khai dựa trên SQL/stack; thông tin chẩn đoán chi tiết nằm trong log nội bộ có kiểm soát.

## 7. Lỗi validation: đưa ra đường sửa mà không echo dữ liệu nhạy cảm

Một validation response hữu ích có thể chỉ ra **trường**, **quy tắc** và đôi khi **giới hạn**:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "/items/0/quantity",
      "code": "MIN_VALUE",
      "message": "quantity phải lớn hơn hoặc bằng 1."
    },
    {
      "path": "/externalOrderId",
      "code": "REQUIRED",
      "message": "externalOrderId là trường bắt buộc."
    }
  ]
}
~~~

**errors[].path** ở ví dụ dùng cú pháp gần JSON Pointer để trỏ tới tên member **trong body request**, khác với URL endpoint. Tên property **errors**, **path**, **code** là **quy ước của API ví dụ**, không phải thành phần bắt buộc của RFC 9457.

### 7.1. Chỉ đưa rejectedValue khi đã đánh giá an toàn

Cấu trúc dễ gây lộ:

~~~json
{
  "errors": [
    {
      "path": "/password",
      "rejectedValue": "SuperSecretPassword",
      "message": "Mật khẩu quá yếu"
    }
  ]
}
~~~

**Không nên echo mật khẩu/token/PII** trong lỗi. Một phản hồi an toàn hơn:

~~~json
{
  "errors": [
    {
      "path": "/password",
      "code": "PASSWORD_POLICY_NOT_MET",
      "message": "Giá trị chưa đáp ứng chính sách đã công bố."
    }
  ]
}
~~~

Ngay cả một giá trị tưởng không nhạy cảm như **email**, **phoneNumber**, **externalOrderId** hoặc **sku** cũng có thể là thông tin cá nhân/kinh doanh theo bối cảnh. Mặc định **không cần lặp lại giá trị nhập sai** trong response lỗi; client đã có giá trị mà chính nó gửi.

### 7.2. Không để đường dẫn field tiết lộ cấu trúc bí mật

Một lỗi có **/internalRiskScore** hoặc **/tenantOther/paymentAccount** có thể không phù hợp nếu người gọi không được biết các thuộc tính này. Chỉ liệt kê các field **thuộc schema công khai và có thể được phép truy cập**.

### 7.3. Giới hạn số lỗi trả về

Với body có hàng nghìn phần tử, trả **toàn bộ hàng chục nghìn lỗi** có thể vừa tốn tài nguyên vừa gây nguy cơ lộ dữ liệu. Có thể công bố chính sách:

- Trả tối đa **N lỗi** theo thứ tự ổn định.
- Có trường extension **truncated: true** nếu đã cắt danh sách.
- Không đưa các giá trị thực của dữ liệu bị từ chối.
- Đặt giới hạn byte cho error response và thời gian validation.

Ví dụ:

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "truncated": true,
  "errors": [
    {"path": "/items/0/quantity", "code": "MIN_VALUE"}
  ]
}
~~~

**truncated** là extension theo hợp đồng. Con số N cần xác định theo tải, UX và giới hạn sản phẩm; không có một giới hạn bắt buộc chung.

## 8. Lỗi xác thực và phân quyền: không biến response thành công cụ dò dữ liệu

### 8.1. 401, 403 và 404 nói những điều khác nhau

| Trường hợp | Mã thường phù hợp | Điều được công bố |
| --- | --- | --- |
| Thiếu/sai thông tin xác thực | **401 Unauthorized** | Cần chứng thực hợp lệ; có thể kèm challenge |
| Caller đã xác thực nhưng không được phép | **403 Forbidden** | Quyền hiện tại không đủ, không giải thích dữ liệu bị che |
| Tài nguyên không tồn tại hoặc chủ động che sự tồn tại với caller không có quyền | **404 Not Found** | Không có biểu diễn tài nguyên có thể cung cấp theo chính sách |

Theo HTTP semantics, server có thể dùng **404** để che giấu sự tồn tại của tài nguyên mà caller không được phép biết. Đây là **lựa chọn chính sách**, không có nghĩa mọi 403 phải thay bằng 404.

### 8.2. Đừng tiết lộ “đúng ID nhưng sai tenant”

Giả sử người dùng A yêu cầu:

~~~http
GET /v1/orders/ord_private_b HTTP/1.1
Authorization: Bearer <user-a-token>
~~~

Thông điệp rủi ro:

~~~json
{
  "code": "ORDER_BELONGS_TO_ANOTHER_TENANT",
  "ownerTenant": "tenant-b",
  "ownerEmail": "owner-b@example.test"
}
~~~

Thông tin này giúp kẻ gọi xác nhận ID tồn tại, thuộc ai và có thể tiếp tục dò dữ liệu. Một hợp đồng bảo vệ sự tồn tại có thể phản hồi:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "code": "RESOURCE_NOT_FOUND",
  "requestId": "req_73ac"
}
~~~

**Không phân biệt tài nguyên không tồn tại với tài nguyên bị che** trong nội dung công khai khi chính sách yêu cầu điều đó. Nội bộ vẫn có thể ghi loại sự kiện để điều tra truy cập trái phép, theo quy tắc lưu log.

### 8.3. Không chỉ nội dung; cả sự khác biệt khác có thể tiết lộ

Việc trả cùng body chưa đủ nếu hệ thống:

- Trả 404 cho ID không tồn tại nhưng 403 cho ID tồn tại của tenant khác.
- Trả thời gian xử lý rất khác biệt có thể bị lạm dụng để suy đoán.
- Dùng **Content-Length**, **ETag**, **Location** hoặc header gợi ý sự tồn tại chỉ ở một nhánh.
- Trả error code hoặc thông điệp khác nhau cho email đã đăng ký và email chưa đăng ký ở một API mà chính sách yêu cầu chống enumeration.
- Trả lời captcha/quota/validation khác biệt có thể bị khai thác để dò user.

Không thể luôn loại bỏ mọi tín hiệu thời gian trong hệ thống phân tán, nhưng cần **đánh giá nguy cơ enumeration**, chuẩn hóa hành vi khi hợp lý và áp dụng rate limiting/monitoring.

### 8.4. 401 và WWW-Authenticate

Với endpoint dùng HTTP authentication, **401** được gắn với cơ chế challenge, thường qua **WWW-Authenticate**. Ví dụ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED"
}
~~~

Thông tin challenge có thể giúp client biết cơ chế chứng thực, nhưng không phải lý do để công bố **token raw, secret signing key, database user hay toàn bộ cấu hình xác thực**.

### 8.5. Thứ tự kiểm tra có thể ảnh hưởng tiết lộ

Nếu API trả lỗi validation chi tiết cho body một tài nguyên chưa xác thực, điều đó đôi khi làm lộ cấu trúc/schema hoặc sự tồn tại của tài nguyên. Cần thống nhất nguyên tắc **auth/authorization trước khi tiết lộ thông tin phụ thuộc tài nguyên**, trong khi gateway có thể vẫn kiểm tra body size, syntax/traffic nhằm tự bảo vệ.

Không có một thứ tự triển khai duy nhất cho mọi endpoint, nhưng **mức chi tiết public phải tuân theo quyền của caller**.

## 9. Lỗi 5xx: công bố khả năng khôi phục, không công bố stack trace

Một lỗi nội bộ có thể bắt nguồn từ DB, network, code, quota nội bộ hoặc cấu hình. Response công khai cần **ổn định và ít thông tin nhạy cảm**.

Ví dụ:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
X-Request-Id: req_bd77
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "requestId": "req_bd77",
  "detail": "Không thể hoàn tất yêu cầu. Vui lòng dùng mã tham chiếu khi liên hệ hỗ trợ."
}
~~~

Client có thể ghi lại **req_bd77** để hỗ trợ tìm log. Không nên biết:

- Exception class và stack frame.
- SQL statement, schema, tên bảng, mã lỗi driver đặc thù.
- URL dịch vụ nội bộ, IP riêng, tên pod/container hoặc topology cluster.
- Tên bucket/path hệ thống và secret environment variable.
- Request body đầy đủ hoặc access token.
- Cấu hình bảo mật, key signing, user/password của kết nối.
- Raw error message từ nhà cung cấp bên ngoài nếu không được kiểm duyệt.

### 9.1. Không phải mọi 5xx đều có thể retry giống nhau

| Tín hiệu | Nghĩa ở mức HTTP | Kết luận an toàn |
| --- | --- | --- |
| **500** | Lỗi nội bộ server | Chưa đủ bằng chứng có commit hay chưa |
| **502** | Gateway nhận response không hợp lệ từ upstream | Không chứng minh upstream chưa xử lý |
| **503** | Dịch vụ tạm không sẵn sàng | Có thể retry có kiểm soát nếu thao tác an toàn |
| **504** | Gateway chờ upstream quá hạn | Upstream có thể đã commit trước/sau timeout |

Với POST tạo đơn/thanh toán, **500/502/503/504 hoặc mất response không đủ để kết luận thao tác không xảy ra**. Public error contract có thể hướng dẫn client **tra cứu bằng operationId/business key hoặc retry cùng Idempotency-Key** khi server hỗ trợ.

### 9.2. Đừng nêu tên dependency nội bộ không cần thiết

Không an toàn:

~~~json
{
  "status": 503,
  "detail": "Redis cache redis-master.prod.svc.cluster.local:6379 is down"
}
~~~

Phù hợp hơn:

~~~json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "requestId": "req_a102"
}
~~~

Nếu caller cần phân biệt **khoảng chờ** hoặc **cơ chế kiểm tra operation**, hãy cung cấp các tín hiệu theo hợp đồng, không cung cấp tên component thật.

## 10. Downstream errors: giữ nguyên ngữ nghĩa nhưng không chuyển tiếp raw response

Giả sử Order API gọi Inventory Service. Inventory trả một body lỗi:

~~~text
HTTP/1.1 500 Internal Server Error
X-Internal-Service: inventory-pod-7
X-Debug-Query: SELECT ... FROM stock_for_tenant_b
{"exception":"InventoryDaoException","stack":"..."}
~~~

**Không được forward toàn bộ body/header lỗi này cho caller** chỉ vì “chuyển tiếp nguyên nhân gốc sẽ hữu ích”. Nó có thể lộ thông tin bên trong hoặc của hệ thống phụ thuộc.

### 10.1. Phân biệt lỗi nghiệp vụ được tin cậy và lỗi kỹ thuật

- Nếu Inventory trả kết quả nghiệp vụ được xác thực như **INSUFFICIENT_STOCK**, Order API có thể ánh xạ sang lỗi công khai phù hợp, chẳng hạn **409**, nếu đây là điều kiện đã xác nhận và được phép công bố.
- Nếu Inventory trả một lỗi 503 hoặc timeout, Order API có thể diễn đạt **tạm không thể xác nhận**, không gọi đó là “không đủ hàng”.
- Nếu Inventory trả 200 nhưng body không đúng hợp đồng, Order API phải xử lý như **lỗi tích hợp/downstream bất thường**, không chép raw body và không tin dữ liệu sai.
- Nếu response lỗi chứa field do downstream tự phát sinh không nằm trong allowlist, lớp ánh xạ cần loại bỏ chúng khỏi public response.

### 10.2. Mapping lỗi qua nhiều tầng

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant O as Order API
    participant I as Inventory
    C->>G: POST /orders
    G->>O: Request đã được xác thực
    O->>I: Reserve(SKU-42)
    I-->>O: Kết quả/lỗi với metadata nội bộ
    O->>O: Phân loại theo hợp đồng và quyền
    O->>O: Log nội bộ bằng trace/operation ID
    O-->>G: Public problem response an toàn
    G-->>C: Giữ status, code, request ID phù hợp
~~~

Gateway có thể tạo lỗi 502/503/504 trước khi API backend có khả năng trả Problem Details. Vì vậy, error contract cần quy định **client xử lý an toàn cả lỗi chuẩn hóa lẫn lỗi từ tầng trung gian**.

### 10.3. Không gắn cùng một public code cho mọi dependency failure

Cần xem lỗi có ý nghĩa để client hành động khác nhau không. Ví dụ **PAYMENT_DECLINED** (một kết quả nghiệp vụ có thể xác nhận) khác **PAYMENT_RESULT_UNKNOWN** (timeout sau khi gửi lệnh thanh toán). Nếu client retry một payment unknown như một payment mới, có thể ghi nợ trùng.

Tuy nhiên, không nhất thiết tiết lộ tên processor hoặc acquirer. Có thể công bố **PAYMENT_PENDING_RECONCILIATION** và một operation ID để tra cứu, trong khi chi tiết provider nằm ở log nội bộ.

## 11. Correlation ID: cầu nối giữa response công khai và điều tra nội bộ

Một error response nên có **mã tham chiếu đủ để hỗ trợ tra cứu**, mà không cần công bố chi tiết triển khai.

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
X-Request-Id: req_8f42

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "requestId": "req_8f42"
}
~~~

Log nội bộ có thể chứa:

~~~json
{
  "timestamp": "2026-11-27T09:12:00Z",
  "service": "order-api",
  "event": "downstream_timeout",
  "requestId": "req_8f42",
  "traceId": "b7e91f52d6a44c32b4a0cb3d57e096ad",
  "operationId": "op_42",
  "downstreamKind": "inventory",
  "durationMs": 1800,
  "outcome": "unknown"
}
~~~

Đội vận hành tìm **requestId**, rồi truy trace/operation tương ứng. Client **không cần được quyền truy cập toàn bộ log** chỉ vì biết mã tham chiếu.

### 11.1. Phân biệt các loại định danh

| Định danh | Mục đích | Đặc tính |
| --- | --- | --- |
| **requestId** | Phân biệt từng HTTP attempt | Có thể thay đổi qua mỗi lần retry |
| **traceId** | Liên kết span trong distributed trace | Không phải credential; không có nghĩa xác thực |
| **correlationId** | Liên hệ một luồng nghiệp vụ nhiều lời gọi | Quy ước ứng dụng, có thể kéo dài qua nhiều trace |
| **operationId** | Tra cứu trạng thái và kết quả một lệnh nghiệp vụ | Nên ổn định qua retry cùng intent |
| **Idempotency-Key** | Nhận diện cùng một intent để chống xử lý trùng | Phạm vi, TTL và concurrency theo hợp đồng |
| **business key** | Định danh đơn từ đối tác, tài khoản, phiếu giao dịch | Có phạm vi duy nhất và quyền truy cập riêng |

Không dùng **requestId mới của lần retry** thay thế **Idempotency-Key cũ**. Và không coi requestId/traceId là bí mật dùng để truy cập dữ liệu người khác.

### 11.2. ID công khai phải được kiểm soát

- Có thể sinh requestId ở gateway hoặc backend theo chính sách; tránh dùng chuỗi client tự chọn làm khóa truy vấn log duy nhất.
- Giới hạn độ dài, tập ký tự và độ tin cậy của correlation headers từ caller.
- Chống **log injection**, ví dụ giá trị có CR/LF hoặc ký tự điều khiển.
- Không nhúng tên user/tenant/email trực tiếp vào requestId nếu không cần.
- Không cho phép truy cập bảng log hoặc bản ghi operation chỉ bằng cách đoán ID.
- Không đưa trace URL nội bộ vào error response; thay bằng ID và quy trình hỗ trợ có kiểm soát.

### 11.3. Traceparent không làm mọi thành phần đáng tin cậy

Header **traceparent** có thể giúp truyền ngữ cảnh trace theo W3C Trace Context. Nhưng từ góc nhìn ranh giới tin cậy, header này do phía ngoài gửi **không tự có thẩm quyền**. Cần validate và áp chính sách lấy/khởi tạo trace, không dùng traceId để kiểm tra authorization.

## 12. Đưa ra hướng xử lý được phép, không ra lệnh mù quáng “retry”

Một lỗi có giá trị cho tích hợp khi client biết **hành động tiếp theo**.

### 12.1. Nhóm hành động thường dùng

| Nhóm | Dấu hiệu | Hành động |
| --- | --- | --- |
| **Sửa input** | 400/415/422 và mã validation | Sửa body/header/giá trị |
| **Sửa quyền** | 401/403 | Xác thực lại đúng quy trình hoặc yêu cầu quyền |
| **Đọc lại tài nguyên** | 409/412 | Kiểm tra trạng thái/ETag, giải quyết xung đột |
| **Giảm tốc** | 429, có thể có Retry-After | Backoff, phân phối tải |
| **Retry có điều kiện** | Một số lỗi tạm thời 503/502/504 | Chỉ khi thao tác an toàn/idempotent theo contract |
| **Đối soát kết quả** | Timeout sau lệnh ghi, unknown downstream | Dùng operationId/idempotency key để tra cứu |
| **Liên hệ hỗ trợ** | 500 bất ngờ và không có cách tự phục hồi | Cung cấp requestId/operationId, tránh gửi bí mật |

Một extension như **retryable: true** có thể hữu ích **nếu semantics rất rõ**. Nhưng dễ gây hiểu nhầm: **retryable không đồng nghĩa dùng key mới là an toàn**, và không phải mọi request ghi đều có kết quả chưa commit.

### 12.2. Không dùng retryable như sự thật tuyệt đối

Ví dụ response:

~~~json
{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "retryable": true
}
~~~

Nếu API dùng extension **retryable**, cần công bố:

- Retry phương thức nào, với **cùng payload/key** hay theo điều kiện gì?
- Giới hạn attempt, deadline và backoff?
- Khi timeout của lệnh ghi, caller phải **tra cứu** trước không?
- Có nên tôn trọng Retry-After?
- Trường hợp nào **không an toàn** dù HTTP status trông tạm thời?

Nếu chưa giải thích được, **không thêm cờ retryable một cách đơn giản hóa sai**. Có thể dùng **documented action code** hoặc trạng thái operation cụ thể để dẫn hướng.

### 12.3. Retry-After không tiết lộ công suất nội bộ

Với 429:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Too Many Requests",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

**Retry-After** có thể chứa số giây chờ hoặc HTTP-date, tùy cách server công bố. Nó không phải cam kết lần thử sau chắc chắn thành công. Client cần giới hạn retry và jitter; server không cần công bố tổng số máy, tên node đang nóng hoặc thuật toán nội bộ nhạy cảm chỉ để giải thích quota.

## 13. Trường hợp nguy hiểm nhất: outcome chưa biết sau timeout

Một POST tạo đơn có thể **đã commit**, nhưng response bị mất:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Order API
    participant DB as Database
    C->>A: POST /orders (Idempotency-Key K)
    A->>DB: Tạo đơn + lưu operation K
    DB-->>A: Commit thành công
    A--xC: Response 201 bị mất
    Note over C: Client thấy timeout
    C->>A: Tra cứu theo business key/operation K
    A-->>C: Order đã tồn tại
~~~

Từ phía client, **timeout không có nghĩa giao dịch chưa được xử lý**. Nếu error contract chỉ viết **"Please retry"** mà không nói về idempotency, nó có thể gây **tạo đơn/thanh toán hai lần**.

### 13.1. Khi kết quả chưa rõ, hãy cung cấp một đường khôi phục

Một thiết kế có thể cung cấp:

- **Idempotency-Key** ổn định cho cùng ý định và quy tắc replay kết quả.
- **operationId** có thể tra cứu trạng thái **pending/reconciling/succeeded/failed**.
- **externalOrderId** hoặc business key để client tìm tài nguyên đã tạo.
- Lỗi/tài liệu nói rõ **outcome không xác định** và **không được tạo key mới tùy ý**.
- Cơ chế đối soát khi downstream đã commit mà ứng dụng chưa nhận xác nhận.

Ví dụ state response của operation:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op_42",
  "state": "reconciling",
  "resourceId": null
}
~~~

GET operation trả HTTP 200 vì đã **đọc thành công trạng thái operation**, không có nghĩa lệnh nghiệp vụ đã succeeded. Cần định nghĩa đúng các trạng thái terminal, lỗi và quyền tra cứu.

### 13.2. Đừng giả mạo sự chắc chắn

Nếu server **không thể biết chắc** payment đã được xử lý vì timeout, không trả error code **PAYMENT_NOT_PROCESSED** nếu điều đó khiến caller tạo thanh toán mới. Một trạng thái **PAYMENT_RESULT_UNKNOWN** hoặc **RECONCILING** (khi thực sự có quy trình phục hồi) có thể chính xác hơn.

Ngược lại, khi kiểm tra input thất bại chắc chắn **trước mọi side effect**, hợp đồng có thể nói request chưa được chấp nhận và yêu cầu sửa input. Phải phân biệt **lỗi đã được xác định** với **thiếu quan sát về kết quả**.

### 13.3. 202 và job failure

Một API xử lý bất đồng bộ có thể trả **202 Accepted** khi đã chấp nhận công việc, rồi job sau đó **failed**. Đó không phải mâu thuẫn: 202 không hứa hoàn tất thành công.

Đừng trả **500** cho GET /jobs/{id} chỉ vì job có trạng thái failed, nếu endpoint GET đã đọc job thành công. Một kết quả hợp đồng có thể là **200 với state=failed và error code ổn định**. Điều này cho phép caller xử lý lỗi job mà không nhầm với lỗi đọc trạng thái.

## 14. Error logs và public response phải được tách kiến trúc

Sơ đồ xử lý khuyến nghị:

~~~mermaid
flowchart LR
    E["Lỗi kỹ thuật / domain"] --> M["Phân loại và ánh xạ có allowlist"]
    M --> P["Public response: status, type/code, requestId, safe detail"]
    E --> S["Structured internal telemetry"]
    S --> L["Log / trace có phân quyền, retention"]
    P -.-> R["Caller quyết định sửa, chờ, đối soát"]
    L -.-> O["On-call / support điều tra theo ID"]
~~~

Không để controller tùy tiện serialize exception gốc, không để middleware debug tự thêm stack trace trong môi trường production, và không để gateway copy raw response của downstream vào body công khai.

### 14.1. Structured logging thay cho nối chuỗi tùy ý

Một log có cấu trúc:

~~~json
{
  "timestamp": "2026-11-27T09:12:00Z",
  "level": "error",
  "service": "order-api",
  "event": "order_create_failed",
  "requestId": "req_8f42",
  "traceId": "b7e91f52d6a44c32b4a0cb3d57e096ad",
  "operationId": "op_42",
  "route": "POST /v1/orders",
  "publicErrorCode": "SERVICE_TEMPORARILY_UNAVAILABLE",
  "internalReasonCategory": "dependency_timeout",
  "durationMs": 1800
}
~~~

Với hệ thống thật, cần xét thêm **severity, thời điểm, đồng hồ đồng bộ, nơi phát log và trạng thái commit**. Không log **full URL** nếu query có token/PII; ưu tiên route template. Dữ liệu ví dụ là giả, không định nghĩa schema logging bắt buộc.

### 14.2. Chỉ log những gì cần để điều tra

Không phải cứ “log nội bộ” là được phép ghi tất cả. Stack trace có thể cần cho debug, nhưng giá trị input nhạy cảm, thông tin thanh toán, cookie, access token, khoá signing và password **không nên xuất hiện ở log thô**. Nhiều môi trường dùng **allowlist** cho trường log, thay vì chỉ tìm và thay chuỗi như **password=...** bằng regex.

### 14.3. Redaction phải sâu và đúng cấu trúc

Một payload lồng nhau:

~~~json
{
  "customer": {
    "email": "buyer@example.test",
    "accessToken": "sensitive-value"
  },
  "headers": {
    "authorization": "Bearer sensitive-value"
  }
}
~~~

Nếu chỉ redact **password** ở top-level, log vẫn lộ dữ liệu. Cần một giải pháp có chính sách cho **nested JSON, header case-insensitive, mảng, URL query, thông tin đăng nhập và nội dung downstream**. Tốt hơn là **không ghi raw body** nếu mục tiêu điều tra chỉ cần error code, field path, kích thước và request ID.

### 14.4. Hash không tự làm mọi dữ liệu an toàn

Hash email, số điện thoại hoặc API key bằng thuật toán thông thường có thể vẫn cho phép dò từ không gian giá trị nhỏ hoặc danh sách phổ biến. Nếu thật sự cần fingerprint để liên hệ các sự kiện, hãy đánh giá **HMAC có khóa được quản lý an toàn**, tính cần thiết và chính sách lưu/huỷ; không mặc định lưu hash là đã ẩn danh hoàn toàn.

## 15. Cách triển khai: từ exception nội bộ sang public problem có allowlist

Ví dụ pseudocode TypeScript đơn giản để minh họa hướng thiết kế:

~~~typescript
type PublicProblem = {
  type: string;
  title: string;
  status: number;
  code: string;
  requestId: string;
  errors?: Array<{ path: string; code: string; message?: string }>;
};

type DomainError =
  | { kind: "VALIDATION"; issues: Array<{ path: string; code: string }> }
  | { kind: "ORDER_CONFLICT" }
  | { kind: "ACCESS_DENIED" }
  | { kind: "RATE_LIMIT" }
  | { kind: "UNKNOWN" };

function toPublicProblem(
  error: DomainError,
  requestId: string
): PublicProblem {
  switch (error.kind) {
    case "VALIDATION":
      return {
        type: "https://api.example.test/problems/validation",
        title: "Dữ liệu không hợp lệ",
        status: 422,
        code: "VALIDATION_FAILED",
        requestId,
        errors: error.issues.map(issue => ({
          path: issue.path,
          code: issue.code
        }))
      };

    case "ORDER_CONFLICT":
      return {
        type: "https://api.example.test/problems/order-conflict",
        title: "Yêu cầu xung đột với trạng thái hiện tại",
        status: 409,
        code: "ORDER_CONFLICT",
        requestId
      };

    case "ACCESS_DENIED":
      return {
        type: "about:blank",
        title: "Forbidden",
        status: 403,
        code: "ACCESS_DENIED",
        requestId
      };

    case "RATE_LIMIT":
      return {
        type: "about:blank",
        title: "Too Many Requests",
        status: 429,
        code: "RATE_LIMIT_EXCEEDED",
        requestId
      };

    default:
      return {
        type: "about:blank",
        title: "Internal Server Error",
        status: 500,
        code: "INTERNAL_ERROR",
        requestId
      };
  }
}
~~~

**Đây là ví dụ mô hình hóa**, không phải middleware hoàn chỉnh. Một hệ thống thực phải lấy status từ cùng object khi ghi HTTP response, xử lý lỗi 401/404/413/415/412/502/503/504, dùng authorization policy để cân nhắc che tồn tại tài nguyên, ghi telemetry an toàn, và thực hiện error mapping nhất quán qua gateway/backend.

### 15.1. Phân loại trước khi ánh xạ

Đừng ánh xạ **mọi exception có message chứa "not found"** sang 404: lỗi nội bộ “config file not found” không có nghĩa tài nguyên khách hàng không tồn tại. Cần **typed errors hoặc mã nội bộ có semantics được kiểm soát**, sau đó ánh xạ có chủ đích.

### 15.2. Thận trọng với issues[].path

Nếu validator nhận path do client hoặc downstream cung cấp, cần kiểm tra để tránh đưa nội dung tùy ý vào public response, nhất là URL/HTML, chuỗi điều khiển hoặc đường dẫn tới field nội bộ. **Path nên được tạo từ schema công khai hoặc danh sách field được cho phép**, không echo bất kỳ giá trị không tin cậy nào.

### 15.3. Error boundary phải bảo đảm mọi nhánh có response an toàn

Một lỗi có thể xảy ra **ngay trong error mapper** hoặc khi serialize Problem Details. Cần có **fallback tối thiểu** để không lộ exception của chính error handler và vẫn trả HTTP status hợp lý trong khả năng có thể.

Nếu headers/body đã được gửi một phần thì không thể hứa sẽ thay thế bằng một JSON error hoàn chỉnh. Trong trường hợp streaming, phía client cần phát hiện response bị cắt và không tin một phần body là kết quả hợp lệ.

## 16. Bảo vệ ranh giới lỗi ở gateway, middleware và dịch vụ

Một API có nhiều điểm tạo lỗi:

~~~text
Client
   -> CDN / reverse proxy
   -> API gateway / authentication
   -> application server
   -> domain service
   -> database và downstream
~~~

Không phải mọi 4xx/5xx đều đi qua cùng một error mapper. Gateway có thể tự trả **413**, **429**, **502**, **503**, **504**; authentication middleware có thể trả **401** trước khi controller chạy.

### 16.1. Chọn một hợp đồng lỗi dùng chung nếu triển khai được

Nhóm nên thống nhất:

- **Các status** nào mỗi lớp có thể phát sinh.
- **Problem Details** có áp dụng ở gateway không; nếu không, client fallback thế nào.
- **Content-Type** của error body và cách xử lý response không có JSON.
- **Request ID** được tạo/truyền thế nào giữa gateway và backend.
- **Bảng mã lỗi** có cùng ngữ nghĩa ở các thành phần.
- **Header Retry-After, WWW-Authenticate** được chuyển tiếp đúng khi có.
- Chính sách **không forward raw headers/body** của dependency nội bộ.

### 16.2. Không tin mọi response đều là JSON

Một proxy có thể trả HTML lỗi mặc định:

~~~http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html

<html><body>Bad Gateway</body></html>
~~~

Client phải kiểm tra **HTTP status và Content-Type** trước khi parse body theo schema Problem Details. Nếu Content-Type khác hợp đồng, cần có đường xử lý **fallback transport/upstream error** thay vì crash vì JSON parser.

### 16.3. Header phản hồi có thể rò rỉ

Rà soát không chỉ body mà cả headers:

- **Server**, **X-Powered-By**, thông tin framework/version.
- **Via** hoặc header debug lộ hạ tầng theo cấu hình.
- **Location** có host/đường dẫn nội bộ hoặc token trong URL.
- **Set-Cookie** không được phép/không có thuộc tính bảo vệ phù hợp.
- **WWW-Authenticate** có thông tin realm/diagnostic quá chi tiết.
- **Retry-After** và các rate-limit headers có tiết lộ quota nội bộ nhạy cảm không.
- **Cache-Control** để tránh cache nhầm error cá nhân hóa.

Không phải header nào trong danh sách cũng luôn sai; cần xét semantics HTTP, nhu cầu client và nguy cơ thông tin. **Giữ header chuẩn cần thiết**, loại metadata debug không có lý do công khai.

## 17. Caching và quyền riêng tư của error responses

Error body có thể chứa requestId, field path, thông tin account hoặc ngữ cảnh quyền. Nếu cache dùng chung giữ và phân phối nhầm, dữ liệu của một caller có thể xuất hiện cho caller khác.

Ví dụ với error response chứa thông tin theo phiên:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "code": "ACCESS_DENIED"
}
~~~

**Cache-Control: no-store** là một lựa chọn phù hợp cho response lỗi có dữ liệu nhạy cảm hoặc cá nhân hóa; không nhất thiết mọi lỗi HTTP đều bắt buộc dùng no-store. **404**, chẳng hạn, có thể cache trong một số điều kiện HTTP; nếu API dùng 404 để che quyền tài nguyên, phải đánh giá cẩn thận cache key, Authorization, Vary và cơ chế cache của trung gian.

### 17.1. Không đặt token trong đường dẫn problem instance

Nếu instance chứa token hoặc email, nó có thể bị lưu trong cache/log/referrer. Nên dùng **ID opaque không có bí mật**, hoặc bỏ instance nếu không cần.

### 17.2. CORS và lỗi trên trình duyệt

Nếu API cho client trình duyệt, response lỗi cũng cần tuân theo **chính sách CORS** của dịch vụ. Nếu thiếu header CORS cần thiết, JavaScript có thể chỉ thấy lỗi truy cập/cross-origin thay vì Problem Details; nhưng **không được mở CORS cho mọi origin và credential chỉ để debug thuận tiện**.

## 18. Phiên bản hóa và tương thích của error contract

Các hệ thống tích hợp thường viết logic theo **status**, **code** và **path**. Vì vậy thay đổi lỗi cũng là thay đổi hợp đồng.

| Thay đổi | Nguy cơ |
| --- | --- |
| 400 validation → 422 | SDK/client chỉ kiểm tra 400 |
| **INVALID_INPUT** → **VALIDATION_FAILED** | Client không nhận mã mới |
| **errors[].field** → **errors[].path** | UI không hiển thị được lỗi theo trường |
| HTTP 403 → 404 vì chính sách bảo mật mới | Client hiển thị sai thông điệp/quy trình |
| 503 → 409 cho lỗi downstream chưa xác định | Client bỏ qua tra cứu/retry đúng |
| Bỏ **operationId** trong lỗi | Client không đối soát sau timeout |
| Chuyển từ JSON đơn giản sang Problem Details | Deserializer cũ có thể lỗi |
| Thêm một mã lỗi mới | Client switch không có fallback |
| Thay ý nghĩa **retryable** | Client có thể tạo trùng side effect |
| Localize **title/detail** | Client parse text sẽ hỏng |

### 18.1. Một lộ trình thay đổi hợp đồng lỗi

1. **Liệt kê** status/code/fields hiện có và client phụ thuộc chúng.
2. **Định nghĩa phiên bản mới** hoặc giai đoạn tương thích, nếu thay đổi có tính breaking.
3. **Bảo toàn mã ổn định** khi semantics không đổi; tránh đổi chỉ vì tên nội bộ thay đổi.
4. **Công bố cách xử lý mã chưa biết** và fallback an toàn.
5. **Cập nhật OpenAPI, SDK, tài liệu và ví dụ lỗi**.
6. **Thử tích hợp với client cũ**, nhất là nhánh retry và đối soát.
7. **Đo tỷ lệ lỗi theo mã và phiên bản**, tránh chứa ID người dùng trong metric labels.
8. **Không lộ thêm dữ liệu** chỉ vì tăng chi tiết lỗi cho phiên bản mới.

### 18.2. Fallback cho unknown code

Client nên có đường xử lý mặc định:

~~~text
HTTP 4xx + code chưa biết:
  Không tự retry vô hạn.
  Hiển thị lỗi an toàn và lưu mã hỗ trợ.
  Hỏi lại trạng thái nếu thao tác ghi có outcome chưa rõ.

HTTP 5xx + code chưa biết:
  Xem xét lỗi tạm thời, nhưng không suy luận chưa commit.
  Theo retry/idempotency policy hoặc đối soát.
~~~

Một mã lỗi mới không nên khiến client **bỏ qua lỗi** hay **coi là thành công**. Nếu status 202/200 đi kèm trạng thái job **failed**, client cần đọc state nghiệp vụ, không chỉ status.

## 19. OpenAPI 3.1: mô tả lỗi công khai có kiểm soát

Một đặc tả rút gọn cho **POST /v1/orders**:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo đơn hàng
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [externalOrderId, customerId, quantity]
              properties:
                externalOrderId:
                  type: string
                  minLength: 1
                customerId:
                  type: string
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 100
      responses:
        '201':
          description: Đơn hàng đã được tạo.
          headers:
            Location:
              description: URI của đơn mới tạo.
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
          description: Request không thể parse hoặc sai cú pháp.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
        '401':
          description: Thiếu hoặc sai thông tin chứng thực.
          headers:
            WWW-Authenticate:
              description: Challenge phù hợp với cơ chế chứng thực.
              schema:
                type: string
        '403':
          description: Caller không được phép.
        '404':
          description: Không có tài nguyên có thể cung cấp theo quyền caller.
        '409':
          description: Xung đột trạng thái tài nguyên/định danh.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
        '415':
          description: Request content có kiểu không được hỗ trợ.
        '422':
          description: Request content đúng cú pháp nhưng không hợp lệ để xử lý.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
        '429':
          description: Vượt hạn mức gọi.
          headers:
            Retry-After:
              description: Gợi ý thời gian chờ nếu có.
              schema:
                type: string
        '500':
          description: Lỗi nội bộ; không công bố chi tiết triển khai.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
        '503':
          description: Dịch vụ tạm không sẵn sàng.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/PublicProblem'
components:
  schemas:
    PublicProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          minimum: 400
          maximum: 599
        detail:
          type: string
          maxLength: 500
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        requestId:
          type: string
        operationId:
          type: string
        errors:
          type: array
          maxItems: 20
          items:
            type: object
            required: [path, code]
            properties:
              path:
                type: string
              code:
                type: string
              message:
                type: string
~~~

**Đây là một ví dụ chính sách**: RFC 9457 không bắt buộc mọi Problem Details phải có **code** hoặc mọi status phải thuộc **400–599**; schema ví dụ ràng buộc các trường đó cho **hợp đồng lỗi cụ thể của API này**. Nếu API cần biểu diễn những trường hợp khác, schema phải điều chỉnh.

### 19.1. OpenAPI diễn đạt gì, và chưa diễn đạt gì?

OpenAPI có thể mô tả **status, Content-Type, fields, kiểu dữ liệu, required, giới hạn và một phần ví dụ**.

Nhưng nó **không tự bảo đảm**:

- Không có stack trace/secret xuất hiện trong một giá trị string **detail**.
- Caller không thấy thông tin tenant khác qua message/timing.
- RequestId được tạo/tương quan đúng và truy cập log có phân quyền.
- Retry của POST có Idempotency-Key hoạt động chính xác dưới concurrency.
- Error mapper được dùng ở gateway và worker.
- Lỗi bất ngờ không rơi vào default HTML/debug page.
- Dữ liệu log được redact, lưu đúng retention và không bị truy cập trái phép.

Những yêu cầu này cần code review, thiết kế bảo mật, kiểm thử và vận hành.

## 20. Ma trận phân loại lỗi: hành động, public context và nội bộ

Bảng sau giúp lập một **error catalog** có thể áp dụng xuyên nhiều endpoint:

| Loại lỗi | Public status/code ví dụ | Ngữ cảnh được phép hiển thị | Ngữ cảnh giữ nội bộ |
| --- | --- | --- | --- |
| Body JSON hỏng | 400 / MALFORMED_JSON | Phải sửa JSON; requestId | Parser stack/byte dump nhạy cảm |
| Sai media type | 415 / UNSUPPORTED_MEDIA_TYPE | Media types được hỗ trợ nếu có thể công bố | Parser internals |
| Thiếu required field | 422 / VALIDATION_FAILED | Path + constraint | Raw request body |
| Sai format email | 422 / INVALID_FIELD | Field code/quy tắc | Email thực nếu không cần |
| Thiếu token | 401 / AUTHENTICATION_REQUIRED | Challenge phù hợp | Token raw, secret, auth stack |
| Không có quyền | 403/404 / ACCESS_DENIED hoặc RESOURCE_NOT_FOUND | Thông báo không tiết lộ tenant khác | ID owner, quyền nội bộ |
| Đơn đã tồn tại | 409 / EXTERNAL_ORDER_ID_CONFLICT | Phạm vi xung đột được phép công bố | Tên index, SQL |
| If-Match cũ | 412 / PRECONDITION_FAILED | Yêu cầu đọc lại validator | Lock/version internals |
| Tải quá mức | 429 / RATE_LIMIT_EXCEEDED | Retry-After nếu có | Topology, node quota internals |
| Thiếu tồn kho | 409 / INSUFFICIENT_STOCK | Không thể giữ số lượng yêu cầu | Tồn kho tenant khác |
| Kết quả payment chưa xác định | Status theo hợp đồng + PAYMENT_RESULT_UNKNOWN | operationId, đường tra cứu | Provider raw response |
| DB không sẵn sàng | 503/500 / SERVICE_UNAVAILABLE hoặc INTERNAL_ERROR | Ngữ cảnh tạm thời, requestId | Connection string, hostname |
| Exception không dự đoán | 500 / INTERNAL_ERROR | Mã chung và requestId | Stack trace theo policy |
| Gateway timeout | 504 / gateway error | Outcome có thể unknown | Upstream node/path/stack |

**Không xây bảng theo tên công nghệ** rồi để client phụ thuộc vendor DB hay queue. Hãy xác định **loại sự cố ở mức hành vi client cần biết**. Khi cần điều tra sâu, dùng correlation ID qua kênh nội bộ.

## 21. Kiểm thử rò rỉ thông tin và độ hữu ích của error contract

Một bài test chỉ khẳng định **status == 500** là chưa đủ. Cần kiểm tra **nội dung response**, headers, logs, quyền và khả năng khôi phục.

### 21.1. Ma trận 35 trường hợp

| # | Tình huống | Kỳ vọng kiểm chứng |
| --- | --- | --- |
| 1 | JSON sai cú pháp | 400 và mã public ổn định; không lộ parser stack |
| 2 | Content-Type không hỗ trợ | 415 với hướng sửa định dạng nếu an toàn |
| 3 | quantity = 0 | 422/400 theo contract; path + constraint, không echo body |
| 4 | Password không đạt chính sách | Lỗi có thể hành động; không chứa rejected password |
| 5 | Token sai | 401 với challenge phù hợp; không lộ token/key |
| 6 | Token hết hạn | Thông báo xử lý chứng thực phù hợp, không lộ private claims |
| 7 | Caller không có quyền với tài nguyên khác tenant | 403/404 theo policy; không lộ owner |
| 8 | ID không tồn tại và ID bị che | Nội dung/status không tạo tín hiệu enumeration trái policy |
| 9 | Thử hàng loạt ID | Rate limit/monitor; không tiết lộ khác biệt không cần thiết |
| 10 | SQL unique violation cho externalOrderId | 409/code nghiệp vụ; không lộ tên index/SQL |
| 11 | DB connection timeout | 500/503 an toàn; requestId có thể đối chiếu log |
| 12 | Null pointer/exception bất ngờ | 500 generic; không stack/file path/class |
| 13 | Raw downstream 500 chứa hostname nội bộ | Gateway/backend không forward raw metadata |
| 14 | Downstream 200 nhưng body không đúng schema | Response lỗi an toàn; không echo raw body |
| 15 | Downstream trả thiếu tồn kho đã xác thực | Code nghiệp vụ đúng nếu có quyền |
| 16 | Downstream timeout sau lệnh giữ hàng | Không báo chắc chắn chưa giữ; có đường đối soát |
| 17 | POST commit rồi response mất | Retry cùng intent không tạo tài nguyên trùng |
| 18 | Client retry với Idempotency-Key khác payload | Lỗi conflict rõ, không lộ payload cũ |
| 19 | GET job thất bại nghiệp vụ | HTTP đọc trạng thái thành công + state failed, nếu contract quy định |
| 20 | Gateway trả 502 HTML | Client fallback an toàn, không crash JSON parser |
| 21 | Reverse proxy tự tạo 504 | Có correlation ID nếu khả thi; body không chứa nội bộ |
| 22 | 429 Retry-After | Client tôn trọng retry budget; không bật retry storm |
| 23 | If-Match cũ | 412; không gửi thông tin version nhạy cảm ngoài policy |
| 24 | Cùng lỗi trên hai ngôn ngữ vi/en | code/type giữ ổn định, message có thể khác |
| 25 | Thêm code chưa biết | Client có fallback; không coi lỗi là thành công |
| 26 | Response có Content-Type problem+json | Body khớp schema public |
| 27 | Body Problem Details status khác HTTP status | Test phát hiện sai lệch |
| 28 | Error body chứa credential fake | Kiểm tra pipeline redact/allowlist chặn |
| 29 | Nested JSON có accessToken | Không log thô token trong cấu trúc lồng nhau |
| 30 | Authorization header viết chữ thường | Redaction xử lý case-insensitive |
| 31 | Correlation header có CRLF | Validation chống log/header injection |
| 32 | RequestId được nhập tùy ý từ caller | Không dùng làm quyền truy cập log; gán/trust đúng |
| 33 | Error response cache ở shared proxy | Không lộ body cá nhân hóa sang caller khác |
| 34 | Web client nhận lỗi CORS | Không mở credential CORS bừa bãi; có policy đúng |
| 35 | Lỗi streaming sau khi đã gửi response header | Client phát hiện body thiếu; server không cố chèn problem JSON sai framing |

### 21.2. Kiểm thử cả phản hồi và dấu vết nội bộ

Với test **DB timeout**, cần assert ít nhất:

1. **Client response:** public code/status/requestId đúng, không chứa thông tin DB.
2. **Server log:** có sự kiện lỗi được phân loại, trace/request ID dùng để đối chiếu.
3. **Log hygiene:** không chứa token, password, raw body nhạy cảm.
4. **Business outcome:** nếu request có tác dụng phụ, trạng thái **commit/unknown** được xác minh đúng.
5. **Recovery:** khi thử lại hoặc tra cứu, không tạo side effect trùng.

Với test **IDOR/enumeration**, phải thử nhiều tenant và nhiều giá trị ID, không chỉ một request bị 403.

### 21.3. Đừng coi regex cấm từ nhạy cảm là kiểm thử đủ

Một test tìm chuỗi **"password"** không phát hiện token nằm trong **Authorization: Bearer...** hoặc secret được đặt tên khác. Cần phối hợp **hợp đồng allowlist**, mẫu dữ liệu giả nhạy cảm, test theo cấu trúc, kiểm tra header/body và kiểm toán logging.

## 22. Quan sát chất lượng lỗi như một chỉ số vận hành

Ngoài tỷ lệ 4xx/5xx, có thể đo:

| Chỉ số | Mục đích |
| --- | --- |
| **errors_total** theo route/status/code | Biết vấn đề nổi bật nhưng tránh cardinality cao |
| **validation_failures_by_field** theo schema field được cho phép | Phát hiện SDK gửi sai contract |
| **unknown_outcome_operations** | Phát hiện lệnh ghi cần đối soát |
| **retry_attempts / replayed_idempotency_keys** | Quan sát retry amplification và an toàn trùng intent |
| **error_mapping_fallback_count** | Phát hiện exception chưa có mapping rõ |
| **error_schema_nonconformance_count** | Phát hiện gateway/backend trả body không đúng |
| **redaction_failures/security_alerts** | Kiểm tra bảo vệ telemetry |
| **age_of_reconciling_operations** | Phát hiện công việc bị kẹt |
| **support_cases_with_requestId** | Đánh giá khả năng tra cứu và xử lý hỗ trợ |

Tránh đưa **requestId**, **userId**, **email**, **operationId** nguyên văn vào metric labels vì làm nổ cardinality và có thể lộ dữ liệu. Các ID này phù hợp hơn với trace/log có kiểm soát.

**Một API ít trả 500 không đồng nghĩa error contract tốt.** Nếu mọi lỗi bị gom thành 400 hoặc 200 + “success:false”, dashboard có thể đẹp nhưng client không xử lý đúng. Cần đo cả **độ chính xác phân loại lỗi** và **khả năng phục hồi an toàn**.

## 23. Bài tập tình huống: vì sao khách hàng nhận được tên bảng nội bộ?

Một nhóm triển khai API tạo đơn. Khi client gửi externalOrderId trùng, database phát lỗi unique constraint. Handler đang dùng cơ chế chung:

~~~text
catch (e):
    log.error(e)
    return HTTP 500, {"error": e.message}
~~~

Một đối tác báo response:

~~~text
duplicate key value violates unique constraint
"orders_tenant_external_id_key"
DETAIL: Key (tenant_id, external_order_id)=(tenant-b, P-42)
already exists.
~~~

### 23.1. Những vấn đề nhìn thấy

- **HTTP 500** mô tả lỗi nội bộ, trong khi xung đột **externalOrderId** là lỗi nghiệp vụ có thể phân loại **409 Conflict** khi điều kiện được biết rõ.
- **e.message** chứa tên constraint và dữ liệu định danh tenant; response rò rỉ cấu trúc và dữ liệu.
- Client không có mã công khai ổn định để xử lý tình huống.
- Nếu caller timeout rồi retry, logic hiện tại có thể không phân biệt **cùng intent** với **intent khác**.
- Log nội bộ có thể chứa dữ liệu nhạy cảm nếu ghi toàn bộ exception không được kiểm soát.

### 23.2. Một cách thiết kế lại

1. Khai báo rõ **(tenantId, externalOrderId)** là khóa nghiệp vụ có tính duy nhất theo hợp đồng.
2. Bảo vệ uniqueness trong transaction/constraint phù hợp.
3. Khi unique violation thuộc đúng constraint nghiệp vụ đã biết, **ánh xạ sang lỗi domain** như **EXTERNAL_ORDER_ID_CONFLICT**; không serialize exception.
4. Nếu chính là **retry cùng Idempotency-Key và cùng intent**, trả lại kết quả hoặc trạng thái operation theo chính sách, không mặc định coi là lỗi intent khác.
5. Trả 409/Problem Details với mã công khai ổn định; chỉ cung cấp thông tin về tài nguyên đã tồn tại nếu caller có quyền xem.
6. Dùng **requestId** để nối public response với log đã được bảo vệ.
7. Test hai caller khác tenant và trường hợp hai POST song song cùng khóa để tránh làm lộ/nhầm dữ liệu.

Ví dụ response khi một caller được phép biết xung đột của chính họ:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req_3dd1

{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Yêu cầu xung đột với trạng thái hiện tại",
  "status": 409,
  "code": "EXTERNAL_ORDER_ID_CONFLICT",
  "requestId": "req_3dd1"
}
~~~

### 23.3. Câu hỏi tự đánh giá

1. Vì sao **e.message** không nên đưa trực tiếp vào public error response?
2. Lợi ích của **409 + error code** so với **500 + SQL message** là gì?
3. Khi nào việc nói “externalOrderId đã tồn tại” có thể làm lộ dữ liệu?
4. Nếu caller retry với cùng Idempotency-Key sau timeout, việc đó phải khác thế nào so với intent mới?
5. requestId có được xem là token xác thực để xem log không?
6. Một response 503 có thể hướng dẫn client retry mọi POST không?
7. Vì sao hai user có thể nhận cùng 404 dù một ID tồn tại nhưng không thuộc quyền user?
8. Problem Details giúp chuẩn hóa cấu trúc, nhưng tại sao vẫn cần kiểm soát từng trường?
9. Nếu gateway trả HTML 502, client cần fallback thế nào?
10. Ngoài response, đội QA phải kiểm tra gì ở log, trace và downstream?

**Gợi ý:** (1) Nó có thể chứa SQL/secret/PII. (2) Phân loại nguyên nhân và hành động ổn định, độc lập DB. (3) Khi xung đột thuộc tenant/tài nguyên caller không có quyền thấy. (4) Cùng intent phải được dedup/đối soát, không tạo mới. (5) Không. (6) Không, cần idempotency/operation policy. (7) Chính sách che tồn tại tài nguyên. (8) detail/extension có thể vẫn chứa dữ liệu nhạy cảm. (9) Dựa vào HTTP status và media type, không parse mặc định JSON. (10) Redaction, phân quyền, thời điểm commit và chống xử lý trùng.

## 24. Checklist review một error contract trước khi phát hành

1. **Người nhận:** caller cần thông tin gì để hành động; thông tin nào chỉ dành cho vận hành?
2. **Status:** 400/401/403/404/409/412/415/422/429/500/502/503/504 có semantics đúng không?
3. **Mã lỗi:** type/code có ổn định, độc lập công nghệ nội bộ và đủ phân loại hành động không?
4. **Problem Details:** Content-Type, type/title/status/detail/instance và extensions có nhất quán không?
5. **Validation:** field path và constraint có được công bố, không echo rejectedValue nhạy cảm?
6. **Authorization:** lỗi có tiết lộ tài nguyên/tenant khác hoặc cho phép user enumeration không?
7. **5xx:** exception/stack/SQL/hostname/token có bị chặn khỏi public body và headers không?
8. **Downstream:** có allowlist khi map lỗi, không forward raw provider response không?
9. **Outcome:** timeout sau lệnh ghi có bị gọi nhầm thành thất bại chắc chắn không?
10. **Retry:** Idempotency-Key, operationId, Retry-After và hướng dẫn backoff có rõ không?
11. **Correlation:** requestId/traceId có nối được log an toàn, không bị dùng làm credential không?
12. **Gateway:** các lỗi tự phát sinh ở proxy có tuân hợp đồng hoặc client có fallback không?
13. **Log:** chỉ ghi metadata cần thiết, redact nested secrets, có quyền và retention?
14. **Cache/CORS:** response cá nhân hóa không bị cache sang user khác, browser không bị cấu hình thiếu an toàn?
15. **Localization:** code/type ổn định, title/detail có thể dịch mà client không phụ thuộc câu chữ?
16. **OpenAPI/SDK:** đã khai báo response lỗi, status, schema, headers và ví dụ đúng chưa?
17. **Versioning:** đổi status/code/field có kế hoạch tương thích và contract tests không?
18. **Bảo vệ DoS:** giới hạn độ dài detail, số validation errors và response size?
19. **Metrics:** đo phân bố mã lỗi nhưng không đưa PII/requestId vào labels?
20. **Kiểm thử:** có test enumeration, stack trace, downstream raw error, timeout unknown, proxy HTML và lỗi của chính error handler không?

## 25. Ghi nhớ

- **Error response là một phần của hợp đồng API**, không phải nơi dump exception. Nó phải cho client biết **vấn đề ở mức công khai và hành động tiếp theo**.
- **Công bố tối thiểu nhưng đủ dùng**: status, mã lỗi ổn định, ngữ cảnh sửa request, request/operation ID và hướng dẫn khôi phục khi thích hợp.
- **Không công bố** stack trace, SQL, hostname nội bộ, credentials, dữ liệu tenant khác hoặc raw downstream response.
- **RFC 9457 Problem Details** giúp có cấu trúc thống nhất với **type, title, status, detail, instance** và extensions; chuẩn hóa format **không tự bảo đảm bảo mật của nội dung**.
- **Lỗi authorization cần xét quyền tiết lộ**: 403/404 và thông tin bổ sung phải ngăn enumeration theo chính sách.
- **Lỗi 5xx và timeout không tự chứng minh lệnh ghi chưa commit**. Đối soát bằng operationId/business key và retry cùng Idempotency-Key theo hợp đồng khi được hỗ trợ.
- **Public response và internal telemetry phải tách biệt**. Correlation ID giúp liên kết hai bên nhưng không phải chìa khóa truy cập log.
- **Kiểm thử lỗi gồm cả nội dung và metadata**, redaction, proxy, cache, security, tính đúng đắn dưới retry và khả năng tương thích của client cũ.

**Tài liệu chuẩn tham khảo:** [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0) và [W3C Trace Context](https://www.w3.org/TR/trace-context/).

Một hợp đồng lỗi tốt không buộc người gọi phải đoán, nhưng cũng không trao cho họ những thông tin vượt quyền. **Khả năng hành động của client và sự an toàn của dữ liệu phải được thiết kế đồng thời, ở mọi tầng trả lỗi của hệ thống tích hợp.**
