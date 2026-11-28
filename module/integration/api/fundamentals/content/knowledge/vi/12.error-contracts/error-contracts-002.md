# Xây dựng cấu trúc lỗi nhất quán để con người và chương trình cùng sử dụng

## 1. Thông báo lỗi cũng là một phần của hợp đồng API

Khi hai hệ thống tích hợp qua API, trường hợp thành công thường được mô tả khá kỹ: endpoint, phương thức HTTP, dữ liệu đầu vào và dữ liệu trả về. Nhưng hợp đồng chỉ thực sự đủ dùng khi nó cũng quy định **cách biểu diễn trường hợp thất bại**. Cùng một lỗi mà mỗi endpoint trả về một kiểu sẽ khiến client phải viết nhiều nhánh xử lý, người dùng nhận thông báo khó hiểu và đội vận hành khó truy vết sự cố.

Giả sử hệ thống đối tác gọi `POST /v1/orders` để tạo đơn:

- Người dùng cần biết “Số lượng sản phẩm phải lớn hơn 0” để sửa biểu mẫu.
- Chương trình cần biết đây là lỗi dữ liệu có mã **INVALID_ORDER_INPUT**, không nên gửi lại cùng request.
- Nhân viên vận hành cần một **requestId** để tìm log mà không phải yêu cầu đối tác gửi token, thông tin khách hàng hoặc toàn bộ payload.
- Gateway và công cụ giám sát cần nhận đúng **HTTP 422**, thay vì HTTP 200 với `success: false` trong body.

Một **error contract** tốt phục vụ đồng thời các bên đó. Trọng tâm của bài học là thiết kế **một cấu trúc lỗi dùng chung**, có phần ổn định cho máy xử lý và phần dễ hiểu cho con người, trong bối cảnh API là hợp đồng giao tiếp giữa các hệ thống độc lập.

## 2. Hai lớp thông tin: dành cho máy và dành cho con người

| Nhu cầu | Dữ liệu nên dùng | Vì sao? |
| --- | --- | --- |
| Phân biệt thành công và thất bại ở tầng HTTP | **HTTP status** thực tế | Được client, gateway, proxy và hệ thống quan sát hiểu trực tiếp |
| Nhận diện loại lỗi trên nhiều endpoint | **type** và/hoặc **code** ổn định | Không phụ thuộc ngôn ngữ hay câu chữ thông báo |
| Quyết định có lấy lại token, sửa dữ liệu, tải lại trạng thái hoặc thử lại | **status**, **code**, các header HTTP và chính sách retry đã công bố | Cho hành vi có thể dự đoán khi tích hợp |
| Hiển thị thông báo dễ hiểu | **title**, **detail**, **errors[].message** | Có thể viết rõ, dịch ngôn ngữ và thay đổi câu chữ |
| Đánh dấu trường đầu vào bị lỗi | **errors[].pointer** | Client liên kết lỗi với đúng thành phần form hoặc JSON |
| Đối chiếu sự cố giữa client và server | **requestId**, có thể thêm **traceId** | Hỗ trợ tra cứu log và chuỗi gọi dịch vụ |

**Nguyên tắc cốt lõi:** chương trình không nên suy ra hành động từ chuỗi `detail` hoặc so khớp nội dung tiếng Việt. Thông điệp có thể được biên tập hoặc bản địa hóa; **mã lỗi và ngữ nghĩa đã công bố** mới là cơ sở để viết logic.

Một response lỗi thường cần trả về **HTTP 4xx** khi request hoặc điều kiện phía client không đáp ứng hợp đồng, **HTTP 5xx** khi phía dịch vụ không thể xử lý. Cấu trúc JSON bổ sung chi tiết; nó không thay thế ngữ nghĩa HTTP. Chẳng hạn, trả `200 OK` rồi đặt `"error": true` có thể khiến hệ thống giám sát hiểu nhầm thao tác đã thành công.

## 3. Lấy Problem Details làm cấu trúc nền tảng

**RFC 9457 – Problem Details for HTTP APIs** định nghĩa biểu diễn lỗi có media type **`application/problem+json`**. Thay vì tự thiết kế nhiều biến thể như `errorMessage`, `messageError` hay `reason`, API có thể lấy các trường chuẩn làm nền rồi bổ sung extension dành cho nhu cầu tích hợp.

### 3.1. Các trường chuẩn

| Thành viên | Kiểu | Ý nghĩa và quy ước nên dùng |
| --- | --- | --- |
| `type` | URI reference | Định danh loại lỗi; nên dùng URI ổn định, có trang giải thích cho đối tác. Nếu vắng mặt, loại mặc định là `about:blank`. |
| `title` | String | Tên ngắn của loại lỗi, phục vụ người đọc. Nên ổn định theo loại lỗi, ngoại trừ bản địa hóa. |
| `status` | Number | Mã HTTP liên quan; khi có, phải khớp mã trạng thái trong response thực tế. |
| `detail` | String | Giải thích tình huống cụ thể của lần lỗi này và, nếu phù hợp, cách người dùng khắc phục. |
| `instance` | URI reference | Định danh một lần xảy ra lỗi; không bắt buộc phải là URL có thể truy cập công khai. |

RFC 9457 không bắt buộc mọi response phải có đủ năm trường. Tuy nhiên, **một hệ thống API có thể tự đặt quy ước chặt hơn**: ví dụ yêu cầu `type`, `title`, `status` và `code` với mọi lỗi có body, nhằm giảm số trường hợp client phải xử lý.

Ví dụ cấu trúc nền:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req-7c91

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Đơn hàng đã được bàn giao vận chuyển và không thể hủy.",
  "instance": "/problem-occurrences/req-7c91",
  "code": "ORDER_CANNOT_BE_CANCELLED",
  "requestId": "req-7c91"
}
~~~

`https://api.example.com/problems/order-state-conflict` là **URI minh họa** cho một loại lỗi; trong triển khai thực tế, nhà cung cấp cần quản lý miền và duy trì tài liệu tương ứng. `X-Request-Id` là header quy ước của hệ thống, không phải header bắt buộc của RFC 9457.

### 3.2. Trường mở rộng có mục đích rõ ràng

Problem Details cho phép thêm các **extension member**. Bộ extension tối thiểu có thể là:

| Trường mở rộng | Kiểu ví dụ | Chức năng |
| --- | --- | --- |
| `code` | String | Mã ổn định cho client, ví dụ `ORDER_CANNOT_BE_CANCELLED` |
| `requestId` | String | Mã tìm sự cố trong log, sinh một lần cho request |
| `errors` | Array | Danh sách lỗi cụ thể ở từng trường dữ liệu |
| `retryable` *(tùy chọn)* | Boolean | Gợi ý thử lại do API định nghĩa; không bảo đảm retry an toàn với mọi thao tác |

Đây là **quy ước do đội API đặt ra**, không phải những thành viên chuẩn bắt buộc trong RFC 9457. Chỉ thêm trường khi client hoặc vận hành thật sự sử dụng nó. Nếu thêm `retryable`, phải tài liệu hóa rằng client vẫn phải xét **tính idempotent, giới hạn retry và trạng thái giao dịch**; `retryable: true` không có nghĩa gửi lại `POST` bao nhiêu lần cũng an toàn.

### 3.3. Một lỗi có thể có nhiều vị trí sai

Với lỗi kiểm tra dữ liệu, một `detail` chung là chưa đủ: client cần biết thuộc tính nào sai và sai vì điều kiện gì.

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-208f

{
  "type": "https://api.example.com/problems/invalid-order-input",
  "title": "Invalid order input",
  "status": 422,
  "detail": "Đơn hàng có 2 trường dữ liệu không hợp lệ.",
  "code": "INVALID_ORDER_INPUT",
  "requestId": "req-208f",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Số lượng phải lớn hơn 0."
    },
    {
      "pointer": "/deliveryDate",
      "code": "DATE_IN_PAST",
      "message": "Ngày giao hàng không được ở trong quá khứ."
    }
  ]
}
~~~

Ở đây, `errors` là **mảng do API định nghĩa**; `pointer` dùng cú pháp **JSON Pointer** theo RFC 6901 để chỉ vị trí trong JSON request. Ví dụ `/items/0/quantity` trỏ đến thuộc tính `quantity` của phần tử đầu tiên trong mảng `items`. Khi cần chỉ vào tên trường có ký tự đặc biệt, JSON Pointer dùng quy tắc escape: `~1` cho `/`, `~0` cho `~`.

Đội API nên quyết định một lần các quy tắc: đường dẫn chỉ tới body hay cả query/path, dùng `pointer` hay `field`, lỗi của toàn request được biểu diễn thế nào, có trả toàn bộ lỗi hay chỉ lỗi đầu tiên. Nếu áp dụng JSON Pointer cho body, nên dùng trường khác như `parameter` cho lỗi query, thay vì nhầm lẫn vị trí.

## 4. Thiết kế bộ mã lỗi ổn định

Một HTTP status có thể bao phủ nhiều nguyên nhân. Hai request cùng trả 409 nhưng một request do mã đơn hàng trùng, request khác do trạng thái đơn không cho phép hủy. Client cần **mã ứng dụng** để quyết định thông báo và hành vi đúng.

Một danh mục lỗi (error catalog) nên có ít nhất các cột:

| HTTP status | `code` | `type` (đoạn cuối) | Ý nghĩa ổn định | Hướng xử lý dự kiến |
| --- | --- | --- | --- | --- |
| 400 | `MALFORMED_JSON` | `malformed-request` | Body không phân tích được | Sửa cú pháp request |
| 401 | `AUTHENTICATION_REQUIRED` | `authentication-required` | Thiếu thông tin xác thực hợp lệ | Xác thực lại qua luồng phù hợp |
| 403 | `PERMISSION_DENIED` | `permission-denied` | Danh tính đã xác thực nhưng thiếu quyền | Kiểm tra quyền được cấp |
| 409 | `ORDER_CANNOT_BE_CANCELLED` | `order-state-conflict` | Trạng thái đơn không cho phép hủy | Tải lại đơn và chọn hành động khác |
| 422 | `INVALID_ORDER_INPUT` | `invalid-order-input` | Nội dung đúng cú pháp nhưng không thỏa quy tắc dữ liệu | Sửa trường trong `errors` |
| 429 | `RATE_LIMIT_EXCEEDED` | `rate-limit-exceeded` | Bên gọi vượt giới hạn tốc độ | Giảm tốc, theo `Retry-After` nếu có |
| 503 | `DEPENDENCY_UNAVAILABLE` | `dependency-unavailable` | Dịch vụ phụ thuộc tạm không sẵn sàng | Thử lại có kiểm soát nếu an toàn |
| 500 | `INTERNAL_ERROR` | `internal-error` | Máy chủ gặp lỗi không dự kiến | Ghi nhận `requestId`, báo vận hành |

Quy tắc quản lý bộ mã:

1. Đặt tên theo **nguyên nhân có ý nghĩa với client**, tránh các tên không thể hành động như `ERROR_01`, `FAILED`, `EXCEPTION`.
2. Giữ nguyên **ngữ nghĩa** của một mã khi sửa cách triển khai. Đừng tái sử dụng `INVALID_ORDER_INPUT` để báo lỗi kết nối cơ sở dữ liệu.
3. Nếu nhiều endpoint cùng gặp một loại lỗi thật sự giống nhau, dùng cùng `type/code`; nếu cách khắc phục khác biệt, tách mã đủ rõ.
4. Đăng ký mỗi mã trong tài liệu với status, tình huống xuất hiện, trường dữ liệu, khả năng retry và cách khắc phục.
5. Khi loại bỏ hoặc thay đổi ngữ nghĩa mã, đánh giá ảnh hưởng đến client và chính sách tương thích phiên bản của API.

Không cần tạo một mã mới cho **mỗi giá trị đầu vào sai**. Với lỗi validation, có thể dùng mã mức request `INVALID_ORDER_INPUT` và các mã trường như `MUST_BE_POSITIVE` trong `errors`; cách này dễ mở rộng hơn hàng trăm mã top-level.

## 5. Các quy tắc nhất quán ngoài JSON body

Hợp đồng lỗi còn bao gồm **status thực tế và header HTTP**. Một body đẹp vẫn không đủ nếu phần giao thức gửi sai.

| Tình huống | Quy tắc giao thức | Điểm client cần lưu ý |
| --- | --- | --- |
| Thiếu hoặc sai authentication | **401 Unauthorized**, với **WWW-Authenticate** khi dùng HTTP authentication challenge | Xin lại credential qua cơ chế hợp lệ; không lặp vô hạn token cũ |
| Đã xác thực nhưng thiếu quyền | **403 Forbidden**; có thể dùng 404 để ẩn sự tồn tại tài nguyên theo thiết kế bảo mật | Thay token không mặc nhiên tạo thêm quyền |
| Tài nguyên xung đột trạng thái | **409 Conflict** | Đọc lại trạng thái hoặc điều chỉnh quy trình nghiệp vụ |
| Điều kiện cập nhật không còn đúng | **412 Precondition Failed**, ví dụ khi `If-Match` không khớp ETag | Lấy phiên bản mới rồi giải quyết xung đột |
| Vượt giới hạn tốc độ | **429 Too Many Requests** | Tôn trọng header **Retry-After** nếu có và giảm tần suất |
| Dịch vụ tạm không sẵn sàng | **503 Service Unavailable** | Có thể dùng **Retry-After** để gợi ý thời điểm gọi lại |
| Gateway chờ upstream quá lâu | **504 Gateway Timeout** | Không thể mặc định rằng request upstream chưa thực thi |

Ví dụ phản hồi 503:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: req-91ab

{
  "type": "https://api.example.com/problems/dependency-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Dịch vụ kho tạm thời chưa phản hồi. Vui lòng thử lại sau.",
  "code": "DEPENDENCY_UNAVAILABLE",
  "requestId": "req-91ab",
  "retryable": true
}
~~~

`Retry-After: 30` gợi ý chờ 30 giây trước khi gọi lại. Client vẫn cần giới hạn số lần và tổng thời gian retry, áp dụng backoff kèm jitter. Đối với **POST tạo đơn, thanh toán hoặc giao dịch không idempotent**, mất kết nối có thể xảy ra **sau khi server đã ghi thành công**. Vì thế phải dùng cơ chế idempotency được API hỗ trợ hoặc truy vấn trạng thái trước khi gửi lại, tránh tạo giao dịch trùng.

**Content negotiation:** nếu API đã thống nhất JSON Problem Details cho lỗi có body, response nên gửi đúng **`Content-Type: application/problem+json`**; client cũng cần sẵn sàng xử lý trường hợp body không có hoặc gateway trả một định dạng khác do sự cố ngoài ứng dụng. Không nên xây ứng dụng dựa trên giả định mọi thất bại đều có JSON đúng schema.

## 6. Xây dựng trên server: một điểm ánh xạ lỗi

Nếu từng controller tự ghép JSON lỗi, rất dễ xảy ra khác biệt: nơi dùng `errorCode`, nơi dùng `code`, nơi trả 400 cho mọi lỗi, nơi để lộ exception message. Cách thông dụng là có **error mapper** hoặc **exception handler** dùng chung ở tầng HTTP, nhưng vẫn để tầng nghiệp vụ phát ra lỗi có ý nghĩa miền.

Một luồng triển khai minh họa:

~~~text
Request
  |
  v
HTTP / authentication / validation / business service
  |
  +-- Thành công ---------------------------> Response thành công
  |
  +-- Lỗi đã biết (Auth, Validation, Domain, Limit...)
  |       |
  |       v
  |    Tra error catalog --> HTTP status + type + code + thông điệp an toàn
  |                                                |
  +-- Lỗi không dự kiến ---------------------------+--> Error mapper chung
                                                       |
                                               Ghi log với requestId
                                                       |
                                               Problem Details + HTTP headers
~~~

Pseudocode mô tả ý tưởng:

~~~text
handleError(error, request):
    requestId = request.context.requestId
    definition = catalog.find(error.kind) ?? catalog.INTERNAL_ERROR

    problem = {
        type: definition.type,
        title: definition.title,
        status: definition.httpStatus,
        detail: safeHumanMessage(error, definition),
        code: definition.code,
        requestId: requestId
    }

    if error is ValidationError:
        problem.errors = toPublicFieldErrors(error.violations)

    headers = makeProtocolHeaders(definition, error)
    headers["Content-Type"] = "application/problem+json"
    headers["X-Request-Id"] = requestId

    logInternalError(requestId, error) // Chỉ log phía server, có kiểm soát dữ liệu
    return response(definition.httpStatus, headers, problem)
~~~

Điểm cần chú ý là **`safeHumanMessage` không trả nguyên `error.message` cho mọi exception**. Với lỗi nghiệp vụ đã được kiểm soát, có thể dùng câu chữ phù hợp người dùng. Với lỗi 500, nên dùng lời giải thích chung, còn stack trace, SQL, đường dẫn nội bộ, bí mật và thông tin cá nhân được xử lý an toàn trong hệ thống quan sát nội bộ.

Không cần giấu mọi thông tin: nếu request sai vì `quantity = 0`, client cần biết cách sửa. Phải cân bằng **khả năng khắc phục** với **giới hạn thông tin mà bên gọi có quyền biết**. Ví dụ, không nên trả “Hóa đơn của khách hàng B có tồn tại nhưng bạn không có quyền” nếu việc tài nguyên tồn tại đã là thông tin nhạy cảm.

## 7. Client tiêu thụ error contract ra sao?

Client nên kiểm tra **status thực của HTTP response** trước, tiếp đến kiểm tra **`type/code` mà nó biết**. Phần hiển thị có thể dùng `detail` và danh sách lỗi trường. Nếu gặp mã mới hoặc body hỏng, client cần có hành vi dự phòng thay vì crash.

~~~text
response = callApi(request)

if response.isSuccessful:
    processSuccess(response)
else:
    problem = parseProblemDetailsIfPossible(response)

    switch problem?.code:
        case "INVALID_ORDER_INPUT":
            showFieldErrors(problem.errors)
        case "AUTHENTICATION_REQUIRED":
            startApprovedAuthenticationFlow()
        case "ORDER_CANNOT_BE_CANCELLED":
            reloadOrderAndExplainState()
        case "DEPENDENCY_UNAVAILABLE":
            showTemporaryFailure()
            considerSafeRetry(response, request)
        default:
            showSafeGenericError(problem?.detail, response.status)

    recordClientDiagnostic(problem?.requestId, response.status)
~~~

Các lời gọi như `considerSafeRetry` là **quy trình minh họa**, không có nghĩa retry mọi request 503. Đặc biệt, client cần xét phương thức HTTP, khóa idempotency, tác dụng phụ của thao tác và chính sách máy chủ.

**Ví dụ hiển thị:** với `INVALID_ORDER_INPUT`, client gắn thông báo “Số lượng phải lớn hơn 0” vào ô số lượng, đồng thời hiển thị một thông điệp tổng quan. Với `DEPENDENCY_UNAVAILABLE`, client hiển thị “Dịch vụ tạm thời gián đoạn”, kèm hướng thử lại phù hợp, thay vì để lộ lỗi hạ tầng.

### Bản địa hóa thông điệp

Một API có thể dùng header `Accept-Language` hoặc cấu hình ngôn ngữ đã thỏa thuận để trả `title/detail/errors[].message` bằng tiếng Việt hay tiếng Anh. Tuy nhiên, **`code`, `type`, `status`, ý nghĩa của `pointer` không thay đổi theo ngôn ngữ**. Hệ thống có thể chọn chỉ trả thông điệp tiếng Anh và để client dịch bằng `code`; đó cũng là một hợp đồng hợp lệ nếu công bố rõ. Tránh để client phân nhánh theo `detail === "Đơn hàng không hợp lệ"`.

## 8. Mô tả bằng OpenAPI để giữ hợp đồng có thể kiểm tra

Để các nhóm phát triển độc lập dùng chung error contract, hãy định nghĩa schema tái sử dụng và gắn response vào từng operation trong tài liệu API. Ví dụ rút gọn theo OpenAPI 3.1:

~~~yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo đơn hàng
      responses:
        "201":
          description: Đơn hàng được tạo
        "422":
          $ref: "#/components/responses/InvalidOrderInput"
        "503":
          $ref: "#/components/responses/ServiceUnavailable"
components:
  schemas:
    FieldError:
      type: object
      required: [pointer, code, message]
      properties:
        pointer:
          type: string
          description: JSON Pointer trỏ vào request body
        code:
          type: string
          example: MUST_BE_POSITIVE
        message:
          type: string
    Problem:
      type: object
      description: Quy ước Problem Details có extension của API này
      required: [type, title, status, code, requestId]
      properties:
        type:
          type: string
          description: URI xác định loại lỗi
        title:
          type: string
        status:
          type: integer
          minimum: 400
          maximum: 599
        detail:
          type: string
        instance:
          type: string
        code:
          type: string
        requestId:
          type: string
        errors:
          type: array
          items:
            $ref: "#/components/schemas/FieldError"
  responses:
    InvalidOrderInput:
      description: Dữ liệu tạo đơn không hợp lệ
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    ServiceUnavailable:
      description: Dịch vụ tạm thời không sẵn sàng
      headers:
        Retry-After:
          description: Thời gian gợi ý chờ trước khi gọi lại, nếu có
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
~~~

Đây là **hợp đồng mẫu**, chưa khai báo đủ toàn bộ operation và response có thể phát sinh. Trong dự án thực tế, mỗi endpoint cần khai báo status phù hợp và ví dụ riêng, đồng thời có thể dùng schema chuyên biệt hoặc ràng buộc chặt hơn cho từng `code`. `required` ở schema này là **quy tắc của API minh họa**, không phải quy định bắt buộc từ RFC 9457.

## 9. Kiểm thử và quản lý thay đổi hợp đồng lỗi

Khi hai hệ thống được triển khai độc lập, một thay đổi nhỏ của response lỗi cũng có thể làm client đang hoạt động bị hỏng. Các kiểm thử hợp đồng nên bao gồm:

| Trường hợp kiểm thử | Điều cần xác nhận |
| --- | --- |
| Dữ liệu tạo đơn sai | HTTP status, `Content-Type`, `code`, `errors[].pointer` và `errors[].code` đúng như tài liệu |
| Thiếu token | Trả 401 và challenge HTTP thích hợp; không trả nhầm 403 |
| Thiếu quyền | Trả 403 hoặc 404 theo chính sách bảo mật nhất quán |
| Xung đột trạng thái | Trả 409 và mã nghiệp vụ ổn định; không bị biến thành 500 |
| Dịch vụ phụ thuộc gián đoạn | Trả mã 5xx phù hợp; thông điệp không chứa thông tin nội bộ |
| Mã lỗi mới, trường JSON mở rộng mới | Client cũ vẫn đọc các trường đã biết và có cách xử lý mặc định |
| Thay đổi ngôn ngữ phản hồi | Logic client vẫn hoạt động vì không phụ thuộc `detail` |
| Lỗi không dự kiến | Có `requestId`, log tra cứu được, không rò rỉ stack trace |

Các quy tắc để duy trì khả năng tương thích:

1. **Bổ sung trường không bắt buộc** thường ít rủi ro hơn xóa hoặc đổi tên trường mà client đang đọc; kiểm tra xem client cũ có chấp nhận trường lạ không.
2. **Không đổi ý nghĩa của mã lỗi đã công bố.** Đổi một mã từ lỗi cần sửa dữ liệu sang lỗi có thể thử lại có thể khiến client hành xử sai.
3. Khi cần thay đổi HTTP status hoặc cách phân loại lỗi của một trường hợp, đánh giá đây có phải **thay đổi phá vỡ hợp đồng** đối với các client hiện tại hay không.
4. Đảm bảo lỗi sinh ra từ API, framework, gateway và dịch vụ xác thực có cùng quy ước ở những nơi có thể kiểm soát; công bố hành vi dự phòng khi hạ tầng trả lỗi khác định dạng.
5. Theo dõi thống kê theo status và `code` để phát hiện lỗi do tích hợp sai schema, lỗi quyền, rate limit và gián đoạn phụ thuộc; không ghi log payload nhạy cảm một cách không kiểm soát.

## 10. Checklist thực hành

Trước khi công bố một endpoint, người thiết kế có thể rà soát:

- [ ] HTTP status thực tế phản ánh đúng kết quả, không bọc thất bại trong 200.
- [ ] Mọi lỗi có body dùng một media type và schema nhất quán, ví dụ `application/problem+json`.
- [ ] `type/code` có tên và ngữ nghĩa ổn định, được ghi vào danh mục lỗi.
- [ ] `title/detail` viết cho người đọc, không bị client dùng làm khóa phân nhánh.
- [ ] Lỗi dữ liệu có đường dẫn trường và mã vi phạm đủ rõ để client đánh dấu form.
- [ ] Có mã truy vết nhưng không lộ credential, stack trace, SQL hoặc dữ liệu của người khác.
- [ ] Header HTTP liên quan như `WWW-Authenticate` và `Retry-After` được trả khi thích hợp.
- [ ] Client có cách xử lý khi nhận mã chưa biết, body rỗng hoặc lỗi không đúng định dạng kỳ vọng.
- [ ] Tài liệu OpenAPI, ví dụ và kiểm thử hợp đồng cùng mô tả một cấu trúc lỗi.
- [ ] Chính sách retry của thao tác ghi xét đến idempotency và khả năng request đã xử lý xong.

## 11. Kết luận

Thiết kế lỗi như một phần của hợp đồng giao tiếp nghĩa là **máy có thể quyết định hành động bằng status và mã lỗi ổn định**, **người dùng hiểu và sửa được vấn đề qua thông điệp rõ ràng**, còn **nhân viên vận hành có thể truy vết bằng mã định danh an toàn**. Sử dụng Problem Details làm cấu trúc nền, thống nhất bộ mã lỗi, header HTTP, lỗi từng trường và quy tắc tương thích sẽ giúp API tích hợp dễ dùng, đáng tin cậy và dễ phát triển theo phiên bản.

**Tài liệu tham khảo:** RFC 9457 (Problem Details for HTTP APIs), RFC 9110 (HTTP Semantics), RFC 6901 (JSON Pointer), RFC 6585 (Additional HTTP Status Codes, gồm 429), OpenAPI Specification 3.1.
