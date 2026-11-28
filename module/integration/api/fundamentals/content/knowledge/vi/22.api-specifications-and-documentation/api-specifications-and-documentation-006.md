# Viết ví dụ thành công, lỗi, dữ liệu biên và tương tác nhiều bước

Một trang tài liệu API chỉ có tên endpoint, danh sách trường và response **200 OK** chưa đủ để một nhóm khác tích hợp an toàn. Khi viết client thực tế, người triển khai cần biết **phải gửi gì**, **điều gì được coi là thành công**, **lỗi nào cần sửa dữ liệu**, **lỗi nào có thể thử lại**, **giá trị null và trường vắng mặt có nghĩa gì**, cũng như **trạng thái nào xuất hiện sau nhiều lời gọi liên tiếp**.

Ví dụ, tài liệu **POST /v1/orders** chỉ ghi “Tạo đơn hàng” và response **201** sẽ chưa trả lời: sản phẩm hết hàng nhận lỗi nào, một lệnh gửi hai lần có tạo hai đơn không, ETag dùng khi sửa đơn ra sao, đơn **pending** có được xem là đã thanh toán không, hoặc client xử lý thế nào khi server commit nhưng kết nối bị mất.

Trong chương **Đặc tả và tài liệu phục vụ tích hợp** của module **INTEGRATION_API_FUNDAMENTALS**, API được xem như **hợp đồng giao tiếp giữa các hệ thống**. Bài này hướng dẫn viết bộ ví dụ vừa **đúng giao thức**, vừa **phản ánh ngữ nghĩa nghiệp vụ**, vừa đủ chi tiết để client, đội kiểm thử và nhóm vận hành dựa vào. Ta dùng một API quản lý đơn hàng giả định, sau đó mở rộng sang phân trang, cập nhật có điều kiện, tác vụ bất đồng bộ và webhook.

## 1. Ví dụ trong tài liệu là một phần của hợp đồng, không chỉ để minh họa giao diện

Một **API example** là tình huống cụ thể gồm đầu vào, phản hồi hoặc diễn tiến trạng thái dự kiến. Nó giúp trả lời những điều khó nhìn ra từ một schema đơn lẻ:

- **Cách gọi:** method, đường dẫn, query, header, media type, authentication và body.
- **Đầu vào hợp lệ:** trường bắt buộc, lựa chọn giá trị, đơn vị dữ liệu, giới hạn và giá trị mặc định.
- **Kết quả:** status HTTP, Location, ETag, metadata, lỗi có cấu trúc và tác dụng nghiệp vụ.
- **Ngoại lệ:** request nào bị từ chối, điều kiện nào gây lỗi và caller phải hành động gì.
- **Trình tự:** trong nhiều bước, khi nào lấy ID/ETag, khi nào chờ, khi nào được làm tiếp.
- **Khả năng phục hồi:** retry, idempotency, kết quả chưa rõ sau timeout, kiểm tra trạng thái và xử lý event lặp.

Một ví dụ tốt vừa **sao chép được về mặt kỹ thuật** sau khi thay placeholder, vừa **không khiến client suy ra cam kết không tồn tại**. Nếu tài liệu nói “HTTP 202 nghĩa báo cáo đã sẵn sàng”, trong khi thực tế worker còn chạy, vấn đề không chỉ là văn phong mà là **một sai lệch hợp đồng**.

### 1.1. Bốn nhóm ví dụ tối thiểu

| Nhóm ví dụ | Câu hỏi được trả lời | Minh họa |
| --- | --- | --- |
| **Thành công (happy path)** | Request hợp lệ đi tới kết quả nào? | Tạo đơn trả 201, GET trả đơn đã tạo |
| **Lỗi (error path)** | Điều kiện sai được phát hiện và caller xử lý thế nào? | Quantity âm trả 422; thiếu quyền trả 403 |
| **Dữ liệu biên (edge cases)** | Ranh giới giữa các giá trị gần giống nhau ra sao? | Field vắng mặt khác null; trang rỗng khác lỗi |
| **Tương tác nhiều bước (workflow)** | Các lời gọi liên quan với nhau như thế nào? | Tạo đơn → đọc ETag → xác nhận → theo dõi thanh toán |

Chỉ viết happy path có thể đủ để demo nhanh, nhưng không đủ để **lập trình xử lý lỗi và bảo toàn dữ liệu**. Ngược lại, liệt kê hàng chục mã lỗi mà không có một luồng thành công hoàn chỉnh cũng khiến người học không biết bắt đầu ở đâu.

### 1.2. Phân biệt example với schema và test

| Thành phần | Vai trò |
| --- | --- |
| **Schema** | Mô tả những hình dạng dữ liệu được chấp nhận, ràng buộc kiểu, required, enum, pattern và quan hệ có thể biểu diễn |
| **Example** | Cho một trường hợp cụ thể theo ngữ cảnh, gồm giá trị và kỳ vọng |
| **Specification/contract** | Tổng hợp đường đi, giao thức, schema, semantics, security, lỗi, limits và phiên bản |
| **Contract test** | Kiểm tra implementation hoặc client tuân theo những kỳ vọng có thể kiểm chứng |
| **Integration test** | Kiểm chứng các thành phần thực sự phối hợp, có thể bao gồm state, quyền, database và dependency |

Một example đúng JSON **chưa chứng minh endpoint hoạt động đúng**. Một schema hợp lệ cũng **không tự chứng minh** side effect như không tạo thanh toán trùng. Ví dụ là công cụ nối giữa ngôn ngữ mô tả, thiết kế hợp đồng và test.

## 2. Chuẩn bị một ngữ cảnh xuyên suốt trước khi viết ví dụ

Giả sử **Order API** phục vụ nhiều tổ chức. Mọi ví dụ sau là **hợp đồng giả định để học**, không phải endpoint của một nhà cung cấp thực:

| Mục | Quy ước minh họa |
| --- | --- |
| Base URL | **https://api.example.test** |
| Phiên bản giao diện | **v1** ở path |
| Định danh caller | Bearer access token từ hệ thống xác thực |
| Ranh giới tenant | Server xác định tenant theo danh tính/quyền đã xác minh, không tin một tenant ID tự khai |
| Đơn vị tiền | **amount_minor_units** là số nguyên theo đơn vị nhỏ nhất của đồng tiền; ví dụ VND = số đồng |
| Thời gian | Dùng RFC 3339 với timezone rõ, ví dụ **2026-11-27T08:00:00Z** |
| Tạo đơn | **POST /v1/orders** có Idempotency-Key |
| Đọc và sửa đơn | **GET/PATCH /v1/orders/{order_id}**; PATCH dùng If-Match |
| Liệt kê | **GET /v1/orders?status=...&limit=...&cursor=...** |
| Tạo export | **POST /v1/order-exports**, trả 202 và operation ID |
| Nhận webhook | **POST /v1/webhooks/payments**, xác minh chữ ký theo provider |

Mỗi ví dụ dùng ID giả như **ord_901**, **sku_101**, **op_501**, tenant **org_sun**; token, signature và URL không truy cập được. Các ID không mang nghĩa là bí mật hay bằng chứng quyền truy cập.

### 2.1. Mô hình dữ liệu tối thiểu

Một đơn hàng có thể được biểu diễn như sau:

~~~json
{
  "id": "ord_901",
  "status": "draft",
  "currency": "VND",
  "total_amount_minor_units": 500000,
  "items": [
    {
      "product_id": "sku_101",
      "quantity": 2,
      "unit_price_minor_units": 250000
    }
  ],
  "shipping_note": null,
  "created_at": "2026-11-27T08:00:00Z"
}
~~~

Các quyết định cần được nói rõ ở tài liệu thật:

- **status** là enum nào, có mở rộng trong tương lai không, các transition hợp lệ là gì?
- **quantity** là số nguyên dương trong phạm vi nào?
- **total_amount_minor_units** do server tính từ giá có thẩm quyền, không chỉ lấy từ body client.
- **shipping_note: null** nghĩa là chưa có ghi chú; **không được suy ra null giống mọi giá trị khác**.
- Một **order_id** duy nhất trong phạm vi nào, tồn tại bao lâu và có được tái sử dụng không?
- Response trường **items** rỗng có hợp lệ trong trạng thái draft hay không?

### 2.2. Gắn nhãn “hợp lệ”, “không hợp lệ” và “trạng thái trước”

Mỗi mẫu nên ghi đủ ba khía cạnh:

1. **Điều kiện trước (precondition):** ví dụ sản phẩm còn hàng, user có quyền tạo đơn, order đang draft.
2. **Hành động:** request cụ thể; với workflow dài, có thể nhiều request.
3. **Kỳ vọng:** status, body, header, trạng thái sau và side effect nào **không** được xảy ra.

Nếu một ví dụ lỗi không nói điều kiện trước, người học có thể không biết lỗi đến từ dữ liệu, quyền hay xung đột trạng thái. Nếu ví dụ chỉ ghi “400 Bad Request”, client không biết sửa field nào và có được retry không.

## 3. Viết happy path có thể thực hiện được

Một happy path tốt thường đi từ **request đầy đủ** tới **response đầy đủ**, sau đó giải thích **ý nghĩa trạng thái** và bước tiếp theo.

### 3.1. Ví dụ tạo đơn thành công: POST và 201 Created

**Giả định trước:** caller đã xác thực và có quyền tạo đơn trong tenant đang hoạt động; sản phẩm **sku_101** hợp lệ và còn đủ số lượng; API hỗ trợ idempotency theo key cho cùng ý định.

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: create-order-client42-001
Content-Type: application/json
Accept: application/json

{
  "currency": "VND",
  "items": [
    {
      "product_id": "sku_101",
      "quantity": 2
    }
  ],
  "shipping_note": "Giao tại quầy lễ tân"
}
~~~

Server tính đơn giá từ nguồn dữ liệu được phép và tạo đơn. Response minh họa:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_901
Content-Type: application/json
ETag: "order-ord_901-r1"
Cache-Control: no-store

{
  "id": "ord_901",
  "status": "draft",
  "currency": "VND",
  "total_amount_minor_units": 500000,
  "items": [
    {
      "product_id": "sku_101",
      "quantity": 2,
      "unit_price_minor_units": 250000
    }
  ],
  "shipping_note": "Giao tại quầy lễ tân",
  "created_at": "2026-11-27T08:00:00Z"
}
~~~

**Kết luận đúng:** tài nguyên order **ord_901** đã được tạo theo ngữ nghĩa của POST này và có thể truy cập tại Location khi caller còn quyền. **Kết luận không đúng:** order đã được thanh toán hoặc giao hàng. Trạng thái **draft** cho biết những bước tiếp theo vẫn chưa hoàn tất.

Giải thích trong tài liệu:

| Chi tiết | Ý nghĩa với caller |
| --- | --- |
| **201 Created** | Resource được tạo theo hợp đồng endpoint |
| **Location** | URI có thể sử dụng cho GET/đọc trạng thái |
| **ETag** | Validator do server phát hành để hỗ trợ request có điều kiện |
| **Idempotency-Key** | Client giữ nguyên khi retry cùng ý định; server không tạo đơn thứ hai theo chính sách đã công bố |
| **status: draft** | Chưa xác nhận/hoàn tất workflow |
| **total_amount_minor_units** | Số tiền được tính bởi hệ thống, theo đơn vị và currency đã nêu |

Tài liệu cần nêu **thời hạn idempotency record** và hành vi khi key trùng nhưng body khác. Không nên ngầm hứa “dùng mãi một key không bao giờ tạo trùng” nếu hệ thống chỉ giữ record trong một khoảng có hạn.

### 3.2. Ví dụ đọc lại tài nguyên: GET và 200 OK

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_901-r1"
Cache-Control: no-store

{
  "id": "ord_901",
  "status": "draft",
  "currency": "VND",
  "total_amount_minor_units": 500000,
  "items": [
    {
      "product_id": "sku_101",
      "quantity": 2,
      "unit_price_minor_units": 250000
    }
  ],
  "shipping_note": "Giao tại quầy lễ tân",
  "created_at": "2026-11-27T08:00:00Z"
}
~~~

Việc lặp lại một phần body trong hai response là **có chủ đích**: người học thấy rằng POST trả tài nguyên vừa tạo, còn GET cho phép tra cứu độc lập theo URI. Nếu hợp đồng của hệ thống chỉ trả **id** lúc tạo, phải viết ví dụ phù hợp với quyết định đó, không tự khẳng định 201 luôn phải có toàn bộ representation.

### 3.3. Vì sao không nên chỉ đưa một đoạn JSON rời?

Chỉ nhìn:

~~~json
{"id":"ord_901","status":"draft"}
~~~

client chưa biết đây là request hay response, đến từ endpoint nào, sau thao tác gì, token đặt ở đâu, status HTTP gì và có ETag hay Location không. Có thể dùng JSON ngắn khi minh họa **một trường riêng**, nhưng với **ví dụ tích hợp chính** nên có đủ HTTP request và response hoặc tương đương curl/SDK, kèm điều kiện tiên quyết và kết quả.

## 4. Viết error examples để caller biết nguyên nhân và hướng xử lý

Một bộ ví dụ lỗi không nên chỉ gồm **400** và **500**. Trong tích hợp, các lỗi khác nhau đòi hỏi hành động khác nhau: sửa input, xác thực lại, xin quyền, đọc trạng thái mới, chờ quota, hoặc điều tra kết quả chưa xác định. Mục tiêu là giúp client **ra quyết định an toàn**, không đơn thuần hiển thị một thông báo.

### 4.1. Dùng cấu trúc lỗi nhất quán

API ví dụ sử dụng **Problem Details** theo ý tưởng của RFC 9457, với media type **application/problem+json**. Các thuộc tính chuẩn thường gặp gồm **type**, **title**, **status**, **detail**, **instance**; các thuộc tính như **code**, **invalid_params** hoặc **request_id** là phần mở rộng theo hợp đồng riêng.

Ví dụ lỗi validation:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Request validation failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "detail": "Một hoặc nhiều giá trị không thỏa điều kiện tạo đơn.",
  "invalid_params": [
    {
      "name": "items[0].quantity",
      "reason": "MUST_BE_POSITIVE_INTEGER"
    }
  ],
  "request_id": "req_1001"
}
~~~

**422** phù hợp khi nội dung request đã được hiểu nhưng không thể xử lý chỉ dẫn có trong đó theo ngữ nghĩa đã định nghĩa. Một API khác có thể dùng **400** cho dữ liệu validation tùy thiết kế; điều quan trọng là **quy ước nhất quán**, định nghĩa lỗi cụ thể và cung cấp ví dụ cho từng nhóm caller cần xử lý.

**Không lấy URI type của ví dụ làm tài liệu thật**: các URL trong bài là placeholder thuộc domain minh họa; trong sản phẩm, chúng cần dẫn tới mô tả lỗi có thể tìm được theo cơ chế công bố.

### 4.2. Ma trận lỗi bắt buộc cho tình huống tạo và sửa đơn

| Điều kiện | HTTP status thường cân nhắc | Mã ứng dụng minh họa | Caller nên làm gì? |
| --- | --- | --- | --- |
| JSON sai cú pháp | **400 Bad Request** | MALFORMED_JSON | Sửa serialization trước khi gửi lại |
| Body đúng JSON nhưng quantity âm | **422 Unprocessable Content** | VALIDATION_FAILED | Sửa dữ liệu; không retry y nguyên |
| Thiếu hoặc hết hạn token | **401 Unauthorized** | AUTHENTICATION_REQUIRED | Xác thực/refresh token theo cơ chế hợp lệ |
| Token đúng nhưng thiếu quyền tạo đơn | **403 Forbidden** | PERMISSION_DENIED | Không retry với cùng quyền; xin quyền đúng |
| Tài nguyên không tồn tại trong phạm vi được phép | **404 Not Found** | ORDER_NOT_FOUND | Kiểm tra ID và quyền; không đoán ID khác |
| Đơn đang confirmed nhưng client muốn sửa theo luật cấm | **409 Conflict** | ORDER_STATE_CONFLICT | Đọc lại trạng thái và quyết định tiếp |
| If-Match đã cũ | **412 Precondition Failed** | PRECONDITION_FAILED | GET lại ETag và quyết định lại patch |
| Idempotency-Key cũ dùng cho payload khác | **409 Conflict** theo hợp đồng | IDEMPOTENCY_KEY_REUSED | Dùng key mới cho ý định mới, không ghi đè ý định cũ |
| Vượt rate limit | **429 Too Many Requests** | RATE_LIMITED | Tôn trọng Retry-After/backoff |
| Payload vượt giới hạn | **413 Content Too Large** | PAYLOAD_TOO_LARGE | Chia batch/giảm body, không retry nguyên dạng |
| Hệ thống tạm không sẵn sàng | **503 Service Unavailable** | SERVICE_UNAVAILABLE | Retry có giới hạn; với write phải bảo vệ idempotency |
| Gateway không nhận phản hồi upstream kịp | **504 Gateway Timeout** | Có thể không có mã JSON | Không suy ra chưa commit; tra cứu hoặc retry cùng key |

Đây không phải bảng ánh xạ bắt buộc cho mọi API. Các mã lỗi có ý nghĩa HTTP cụ thể; cần chọn theo thao tác thực tế, không chỉ theo tên lỗi nghiệp vụ. Với lỗi do gateway/proxy, **body có thể rỗng hoặc không ở định dạng JSON**, nên client cần có fallback.

### 4.3. Ví dụ lỗi JSON sai và lỗi nghiệp vụ

**Sai cú pháp JSON** là lỗi ở tầng parse:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"items":[{"product_id":"sku_101","quantity":2},]}
~~~

Body trên **cố ý không hợp lệ** do dấu phẩy cuối mảng; không đưa nó vào nhóm “valid request examples” của OpenAPI. Phản hồi minh họa:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/malformed-json",
  "title": "Malformed JSON",
  "status": 400,
  "code": "MALFORMED_JSON"
}
~~~

**Đúng JSON nhưng sai quy tắc nghiệp vụ:** quantity bằng 0:

~~~json
{
  "currency": "VND",
  "items": [
    {"product_id": "sku_101", "quantity": 0}
  ]
}
~~~

Nếu contract yêu cầu quantity nguyên dương, server có thể trả **422** với **invalid_params**. Tài liệu nên giải thích **giới hạn giá trị và kiểu**, không chỉ biểu diễn một trường hợp sai.

### 4.4. Ví dụ xác thực: 401 khác 403

Giả sử request thiếu access token:

~~~http
GET /v1/orders/ord_901 HTTP/1.1
Accept: application/json
~~~

Response theo cơ chế Bearer:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/authentication",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED"
}
~~~

**401** yêu cầu challenge **WWW-Authenticate** theo semantics HTTP authentication. Nếu token hợp lệ nhưng caller thiếu quyền xem order, **403** có thể phù hợp. Trong API nhiều tenant, server có thể trả **404** cho tài nguyên ngoài phạm vi quyền nhằm tránh tiết lộ sự tồn tại theo chính sách; tài liệu không nên vô tình liệt kê rằng một order của tenant khác chắc chắn tồn tại.

Ví dụ thiếu quyền:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/permission-denied",
  "title": "Forbidden",
  "status": 403,
  "code": "PERMISSION_DENIED",
  "detail": "Không có quyền thực hiện thao tác được yêu cầu."
}
~~~

Các ví dụ lỗi bảo mật **không được chứa bearer token thật, tên tài khoản của tenant khác, nội dung rule nội bộ hoặc stack trace**.

### 4.5. Ví dụ conflict và precondition có thể khôi phục

Giả sử order đã chuyển sang **confirmed**, nhưng caller muốn sửa shipping_note theo hợp đồng chỉ cho phép khi draft:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "detail": "Chỉ được sửa ghi chú khi đơn đang ở trạng thái draft.",
  "current_state": "confirmed"
}
~~~

Ngược lại, khi caller có **If-Match** của representation cũ nhưng một request khác đã cập nhật tài nguyên:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/precondition-failed",
  "title": "Precondition failed",
  "status": 412,
  "code": "STALE_ORDER_VERSION",
  "detail": "Đơn hàng đã thay đổi kể từ lúc bạn đọc."
}
~~~

**409** ở ví dụ đầu là xung đột với **trạng thái nghiệp vụ**; **412** ở ví dụ sau là HTTP precondition thất bại. Đừng dùng hai mã một cách tùy ý nếu tài liệu đã quy định rõ cơ chế If-Match. **If-Match** phải được so với representation hiện tại của **URI đích**, theo nguyên tắc ETag strong comparison.

### 4.6. Ví dụ 429 và 503: có thể chờ nhưng không chắc thành công

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED"
}
~~~

**Retry-After: 10** ở đây là **số giây** theo HTTP, không phải thời điểm hoàn tất chính xác. Một response **503** cũng có thể kèm Retry-After. Với mọi retry, client cần **deadline, số lần thử tối đa, backoff/jitter và bảo vệ lũy đẳng cho write**. Một request POST trả 503 có thể đã tác động tới hệ thống ngoài trước khi lỗi; không tự tạo đơn mới với Idempotency-Key mới.

### 4.7. Mỗi ví dụ lỗi nên có phần “tác dụng phụ”

Nếu request thiếu quyền bị từ chối tại bước authorization, tài liệu có thể ghi **không có order nào được tạo**. Nhưng với **504 sau timeout của payment provider**, không nên ghi “không có khoản thu” nếu server không thể chứng minh. Có thể công bố **trạng thái chưa xác định và cách đối soát**.

Một cấu trúc tiện dùng:

| Thuộc tính mô tả | Ví dụ |
| --- | --- |
| Điều kiện gây lỗi | Order không còn draft khi PATCH |
| HTTP status | 409 Conflict |
| Error code | ORDER_STATE_CONFLICT |
| Có side effect không? | Không sửa shipping_note trong request bị từ chối |
| Retry nguyên request có ích không? | Không, trừ khi trạng thái/thông số thay đổi |
| Hướng phục hồi | GET order hiện tại, quyết định lại thao tác |

Như vậy người đọc có thể triển khai error handling mà không phải đoán từ tiêu đề lỗi.

## 5. Viết edge-case examples: những giá trị giống nhau nhưng khác nghĩa

**Dữ liệu biên** không chỉ là số quá lớn hoặc chuỗi dài. Trong API, rất nhiều lỗi đến từ việc client hiểu sai **trường vắng mặt** so với **null**, **0** so với **không cung cấp**, **mảng rỗng** so với **lỗi**, hoặc **timestamp** không có timezone.

### 5.1. Phân biệt missing, null, empty string và giá trị có nghĩa

Giả sử request tạo đơn có trường tùy chọn **shipping_note**. Hợp đồng ví dụ có thể định nghĩa:

| Dạng đầu vào | Ví dụ JSON | Ý nghĩa theo hợp đồng minh họa |
| --- | --- | --- |
| **Trường vắng mặt** | **{}** | Không cung cấp ghi chú; server áp dụng mặc định **null** |
| **null** | **{"shipping_note":null}** | Không có ghi chú |
| **Chuỗi rỗng** | **{"shipping_note":""}** | Không hợp lệ vì ghi chú nếu có phải chứa nội dung |
| **Chuỗi khoảng trắng** | **{"shipping_note":"   "}** | Không hợp lệ nếu sau trim không còn nội dung |
| **Chuỗi hợp lệ** | **{"shipping_note":"Giao ở lễ tân"}** | Lưu ghi chú sau kiểm tra độ dài |
| **Sai kiểu** | **{"shipping_note":42}** | Lỗi validation, không ép ngầm sang string |

**Không có quy tắc HTTP/JSON bắt buộc mọi API phải coi missing bằng null.** Bảng trên là **quy ước cần công bố**. Một API khác có thể cấm null khi tạo resource hoặc hiểu empty string là xóa nội dung; cách nào cũng phải nhất quán với schema và example.

### 5.2. Missing và null đặc biệt quan trọng trong PATCH

Với **application/merge-patch+json** (JSON Merge Patch, RFC 7396), có các semantics đáng chú ý:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-ord_901-r1"

{
  "shipping_note": "Giao ở cửa sau"
}
~~~

Trường **shipping_note** được đưa tới giá trị mới; những trường khác **không được chỉ định** vẫn giữ nguyên theo cơ chế Merge Patch.

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-ord_901-r1"

{
  "shipping_note": null
}
~~~

Trong **JSON Merge Patch**, member có giá trị null mang ý nghĩa **loại bỏ member** khỏi target JSON document. Nếu domain model của API biểu diễn “không có ghi chú” bằng null, cần mô tả cách chuyển đổi giữa member bị loại bỏ và trạng thái lưu trữ. Điều này khác với một custom PATCH JSON body mà null có thể được định nghĩa theo ngữ nghĩa khác.

**Không tự coi PUT, JSON Merge Patch và JSON Patch giống nhau.** PUT có ngữ nghĩa thay thế trạng thái representation theo hợp đồng, JSON Merge Patch và JSON Patch (RFC 6902) có những cách biểu diễn thay đổi khác nhau. Phải viết ví dụ đúng với **Content-Type** thực sự được hỗ trợ.

### 5.3. Số 0, số âm, phần thập phân và giới hạn

Giả sử **quantity** phải là số nguyên từ 1 đến 999:

| Input | Hợp lệ? | Giải thích |
| --- | --- | --- |
| **1** | Có | Ranh giới thấp nhất |
| **999** | Có | Ranh giới cao nhất |
| **0** | Không | Ngoài miền dương |
| **-1** | Không | Quantity âm |
| **1.5** | Không | Không phải số nguyên |
| **"2"** | Không theo hợp đồng strict | Chuỗi không phải JSON number |
| **null** | Không | Trường bắt buộc, không chấp nhận null |
| **1000** | Không | Vượt giới hạn |
| Trường **quantity** vắng mặt | Không | Thiếu trường required |

Chọn ví dụ ở **ngay dưới/ngay trên ngưỡng** thay vì chỉ thử giá trị cực lớn: 0 và 1, 999 và 1000 chứng minh giới hạn chính xác. Với số tiền, nên dùng **integer minor units** hoặc representation decimal có quy ước rõ để tránh mất chính xác do floating point. **Không lấy JSON number theo mặc định làm bằng chứng tất cả ngôn ngữ biểu diễn số nguyên lớn một cách chính xác**.

### 5.4. Tiền tệ, giá trị decimal và đơn vị

Hai payload:

~~~json
{
  "amount_minor_units": 500000,
  "currency": "VND"
}
~~~

~~~json
{
  "amount_minor_units": 500000,
  "currency": "USD"
}
~~~

chứa cùng số nhưng **khác nghĩa tiền tệ**. Cách hiểu minor units phụ thuộc currency và hợp đồng cụ thể. Nếu API sử dụng **amount_minor_units**, tài liệu phải nêu đơn vị và việc rounding, nguồn tỷ giá (nếu có), ràng buộc currency và hệ thống nào có quyền tính số tiền.

Nếu API nhận amount để thu tiền, cần kiểm tra quyền, hạn mức, state và giá cuối bằng nguồn có thẩm quyền. Một ví dụ chỉ sửa currency mà không đổi nghĩa đơn vị là **ví dụ sai**, dù JSON hợp lệ.

### 5.5. Chuỗi Unicode, whitespace và độ dài

Các đầu vào sau có thể cho kết quả khác:

~~~json
{
  "shipping_note": "Giao cho chị Hạnh – tầng 12"
}
~~~

~~~json
{
  "shipping_note": " Giao cho chị Hạnh – tầng 12 "
}
~~~

Tài liệu cần công bố: **có trim không**, giới hạn tính theo byte, Unicode scalar/code point hay grapheme, có chuẩn hóa Unicode không, giá trị có được giữ nguyên khi GET lại không. Nếu giới hạn 200 ký tự nhưng implementation kiểm tra **200 byte UTF-8**, một chuỗi tiếng Việt có thể bị từ chối sớm hơn kỳ vọng. Không viết “maxLength 200 ký tự” một cách mơ hồ khi hệ thống tính khác.

Không nên loại bỏ hoặc làm hỏng dấu tiếng Việt, emoji và ký tự ngoài ASCII chỉ để giản lược ví dụ. Dùng dữ liệu Unicode trong bộ test giúp phát hiện lỗi encoding, serialization và độ dài.

### 5.6. Timestamp và timezone

Một thời điểm rõ ràng:

~~~json
{
  "created_at": "2026-11-27T08:00:00Z"
}
~~~

Khác với:

~~~json
{
  "created_at": "2026-11-27T08:00:00"
}
~~~

Chuỗi thứ hai không mang timezone/offset trong ví dụ này, nên có thể bị diễn giải khác giữa client. Nếu hợp đồng yêu cầu **RFC 3339 timestamp có offset**, cần công bố và đưa ví dụ với **Z** hoặc **+07:00** phù hợp. Nếu một field là **ngày địa phương** (ví dụ **2026-11-27** cho ngày giao hàng), không tự coi nó là một instant UTC.

Các trường hợp biên nên có:

- Timestamp có offset hợp lệ, ví dụ **2026-11-27T15:00:00+07:00**.
- Giá trị nằm sát ranh giới khoảng truy vấn; xác định **inclusive/exclusive** cho from và to.
- Request **from > to** phải lỗi hoặc được xử lý theo quy tắc minh bạch.
- Ngày không tồn tại, thời gian không đúng định dạng và cách xử lý độ chính xác phần giây.
- Tránh phụ thuộc timezone máy client hoặc server khi tính khoảng ngày nghiệp vụ.

### 5.7. Trường unknown và enum chưa nhận diện

Ví dụ service thêm trạng thái order mới **awaiting_manual_review**. Nếu contract status là enum đóng:

~~~text
draft | confirmed | cancelled
~~~

client có thể bị lỗi khi thấy giá trị mới. Nếu contract cho phép mở rộng enum, cần ví dụ phía gọi:

~~~text
switch status:
  draft: cho phép thao tác phù hợp
  confirmed: hiển thị đã xác nhận
  cancelled: hiển thị đã hủy
  otherwise: hiển thị "Đang xác minh trạng thái"
             và không tự kết luận đã thanh toán/giao hàng
~~~

Đây là **pseudocode**. Không nên map mọi trạng thái lạ thành **confirmed** hoặc **paid**. Với những trường hợp liên quan đến tiền/quyền, unknown state nên dẫn tới xử lý bảo thủ và quan sát được.

Tương tự, một response có field bổ sung:

~~~json
{
  "id": "ord_901",
  "status": "draft",
  "new_optional_field": "sample"
}
~~~

có thể tương thích nếu contract cho phép extension và client được thiết kế bỏ qua field không biết. Nhưng nếu client được cung cấp schema đóng với **additionalProperties: false**, cần đánh giá thay đổi theo policy version; không suy “thêm field luôn an toàn”.

## 6. Ví dụ phân trang và tập kết quả rỗng

Một endpoint liệt kê nên có ví dụ ít nhất cho **trang đầu**, **trang tiếp**, **trang cuối** và **không có bản ghi**. Một response rỗng **không nhất thiết là lỗi**.

### 6.1. Trang đầu có next_cursor

~~~http
GET /v1/orders?status=confirmed&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "data": [
    {"id": "ord_101", "status": "confirmed"},
    {"id": "ord_102", "status": "confirmed"}
  ],
  "meta": {
    "limit": 2,
    "next_cursor": "cursor-for-next-page",
    "has_more": true
  }
}
~~~

### 6.2. Trang tiếp theo và trang cuối

~~~http
GET /v1/orders?status=confirmed&limit=2&cursor=cursor-for-next-page HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {"id": "ord_103", "status": "confirmed"}
  ],
  "meta": {
    "limit": 2,
    "next_cursor": null,
    "has_more": false
  }
}
~~~

**next_cursor** trong bài là placeholder opaque; client không tự giải mã, tăng, ghép hoặc đổi cursor. **has_more: false** chỉ nói về việc còn trang theo quy tắc truy vấn hiện hành, không phải lúc nào cũng nói database sẽ không bao giờ có thêm đơn mới.

### 6.3. Không có kết quả không phải 404

~~~http
GET /v1/orders?status=cancelled&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [],
  "meta": {
    "limit": 2,
    "next_cursor": null,
    "has_more": false
  }
}
~~~

Trả **200 với mảng rỗng** thường phù hợp khi **collection endpoint tồn tại** nhưng bộ lọc không tìm thấy item. Khác với **GET /v1/orders/ord_unknown** có thể nhận 404 vì **resource theo ID** không tồn tại trong phạm vi có quyền.

### 6.4. Ranh giới phân trang và filter

| Trường hợp | Điều nên có trong tài liệu |
| --- | --- |
| **limit** vắng mặt | Giá trị mặc định và max |
| **limit=0** | Từ chối hay có ý nghĩa đặc biệt? |
| **limit vượt max** | 400 hay server clamp về max? |
| Cursor hết hạn | Lỗi nào, có được bắt đầu lại từ trang đầu không? |
| Thay filter/sort khi dùng cursor cũ | Bị từ chối hay cursor gắn filter cũ? |
| Bản ghi được thêm/xóa giữa hai trang | Quy tắc consistency, có thể lặp/bỏ sót không? |
| Tổng số bản ghi | Count exact, approximate hay không cung cấp? |
| Tenant/permission thay đổi | Cursor có còn dùng được không; có lọc lại quyền không? |

Không giả định **data.length nhỏ hơn limit** luôn đồng nghĩa hết dữ liệu nếu API dùng cơ chế pagination có thể trả trang ngắn; hãy dùng **has_more/next_cursor** theo hợp đồng. Ví dụ cần thể hiện chính sách thực tế để tránh client dừng quá sớm.

## 7. Ví dụ tương tác nhiều bước: tạo, đọc, sửa và xử lý xung đột

Một người dùng không chỉ gọi POST tạo order rồi dừng. Trong nhiều ứng dụng, họ cần đọc tài nguyên, cập nhật ghi chú, gửi lệnh xác nhận, có thể gặp người khác sửa cùng lúc và phải xử lý **ETag thay đổi**. Một workflow example giúp nối những endpoint này thành **một tiến trình có trạng thái và thứ tự hợp lệ**.

### 7.1. Sơ đồ chuỗi thao tác

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    C->>A: POST /v1/orders, Idempotency-Key K
    A-->>C: 201 Created, Location + ETag r1
    C->>A: GET /v1/orders/ord_901
    A-->>C: 200 OK, status draft, ETag r1
    C->>A: PATCH /v1/orders/ord_901, If-Match r1
    A-->>C: 200 OK, ETag r2
    C->>A: POST /v1/orders/ord_901/confirm
    A-->>C: 202 Accepted, operation op_201
    C->>A: GET /v1/operations/op_201
    A-->>C: 200 OK, status running
    C->>A: GET /v1/operations/op_201
    A-->>C: 200 OK, status succeeded
~~~

Sơ đồ là **một hợp đồng minh họa**: API có thể xác nhận đồng bộ hoặc bất đồng bộ tùy nghiệp vụ, và tên endpoint **/confirm** không phải cú pháp HTTP bắt buộc. Điều cần giữ là **mỗi mũi tên có phản hồi và ngữ nghĩa cụ thể**, không gộp “đã gửi lệnh xác nhận” với “đã xác nhận đơn”.

### 7.2. Bước 1: tạo đơn và lưu thông tin cần dùng ở bước sau

Sau POST tạo đơn thành công, client giữ:

~~~json
{
  "order_id": "ord_901",
  "order_uri": "/v1/orders/ord_901",
  "etag": "\"order-ord_901-r1\"",
  "status": "draft"
}
~~~

Đây là **dữ liệu trạng thái client minh họa**, không nhất thiết là body API. ETag trong JSON được escape dấu nháy vì giá trị HTTP ETag bao gồm dấu nháy; client nên giữ nguyên chuỗi validator do server gửi, không tự tạo hoặc tăng revision từ r1 lên r2.

### 7.3. Bước 2: sửa ghi chú bằng conditional request

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
If-Match: "order-ord_901-r1"
Content-Type: application/merge-patch+json

{
  "shipping_note": "Giao cho bộ phận kế toán"
}
~~~

~~~http
HTTP/1.1 200 OK
ETag: "order-ord_901-r2"
Content-Type: application/json

{
  "id": "ord_901",
  "status": "draft",
  "shipping_note": "Giao cho bộ phận kế toán"
}
~~~

**Kết luận:** PATCH đã cập nhật representation theo điều kiện If-Match của URI đích. Từ giờ client nên dùng **ETag mới** cho các thay đổi có điều kiện khác. Không giả định chỉ một field đổi nên ETag có thể giữ nguyên nếu server thực sự đã thay đổi representation.

### 7.4. Bước 3: một client khác cập nhật trước

Giả sử hai nhân viên đã đọc order cùng lúc ở revision r2. Nhân viên A sửa ghi chú trước, làm ETag trở thành r3. Nhân viên B vẫn dùng r2:

~~~http
PATCH /v1/orders/ord_901 HTTP/1.1
Authorization: Bearer <access-token>
If-Match: "order-ord_901-r2"
Content-Type: application/merge-patch+json

{
  "shipping_note": "Để ngoài cổng"
}
~~~

Server:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/precondition-failed",
  "title": "Precondition failed",
  "status": 412,
  "code": "STALE_ORDER_VERSION"
}
~~~

**Client không nên lấy r3 rồi gửi lại bản sửa cũ một cách mù quáng**, vì như vậy có thể xóa thay đổi hợp lệ của nhân viên A. Quy trình khôi phục:

1. GET lại tài nguyên trong phạm vi quyền.
2. Hiển thị/so sánh giá trị mới và ý định sửa của người dùng.
3. Nếu vẫn hợp lệ, gửi PATCH mới với **ETag hiện tại**.
4. Nếu trạng thái nghiệp vụ đã chuyển sang confirmed thì tuân thủ quy tắc không được sửa.

Ví dụ này minh họa **optimistic concurrency**, không phải API contract v1/v2. ETag là validator của một representation và không đồng nghĩa phiên bản release hay phiên bản database schema.

### 7.5. Bước 4: xác nhận đơn, nhưng hoàn tất sau

~~~http
POST /v1/orders/ord_901/confirm HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: confirm-order-ord901-001
Content-Type: application/json

{}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_201
Content-Type: application/json
Retry-After: 3

{
  "operation_id": "op_201",
  "kind": "order.confirm",
  "status": "queued",
  "order_id": "ord_901"
}
~~~

**202 nghĩa là thao tác xác nhận được chấp nhận để xử lý**, không tự chứng minh đơn đã confirmed. Nếu thao tác có thể phát sinh thanh toán hoặc giữ tồn kho, cần công bố idempotency và cách xử lý khi kết nối mất.

Khi polling:

~~~http
GET /v1/operations/op_201 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_201",
  "kind": "order.confirm",
  "status": "succeeded",
  "result": {
    "order_id": "ord_901",
    "order_status": "confirmed"
  }
}
~~~

Ở đây **HTTP 200** chỉ nói request tra cứu operation thành công, còn **status: succeeded** nói công việc xác nhận đạt điều kiện cuối mà contract đã định nghĩa. Nếu business operation thất bại, GET operation vẫn có thể trả **HTTP 200** với **status: failed** và **error** có cấu trúc.

### 7.6. Tài liệu phải nêu thứ tự hợp lệ và tác vụ được phép lặp

| Trạng thái hiện tại | Hành động | Kết quả kỳ vọng |
| --- | --- | --- |
| **draft** | PATCH shipping_note với ETag đúng | Thành công; trả ETag mới |
| **draft** | POST confirm lần đầu | Tạo hoặc nhận operation xác nhận |
| **queued/running** | Gửi lại POST confirm cùng Idempotency-Key | Trả cùng operation/trạng thái theo policy; không chạy trùng |
| **confirmed** | PATCH trường chỉ được sửa khi draft | 409 hoặc lỗi trạng thái được công bố |
| **confirmed** | POST confirm lần nữa với key khác | Hành vi riêng: lỗi conflict hoặc trả kết quả lũy đẳng nếu contract định nghĩa |
| **cancelled** | POST confirm | Từ chối nếu transition không được phép |

Không được tự hứa “POST confirm luôn idempotent” chỉ vì thao tác là xác nhận. Cần biết server xử lý **cùng intent, cùng key và cùng trạng thái** ra sao, trong trường hợp có side effect ở các hệ thống phụ trợ.

## 8. Ví dụ tác vụ bất đồng bộ: 202, operation status và kết quả cuối

Khi tạo một export mất nhiều phút, tài liệu chỉ có:

~~~text
POST /v1/order-exports -> 202
~~~

là chưa đủ. Client cần biết **khi nào nhận được ID, tìm trạng thái ở đâu, làm gì khi failed và tải dữ liệu trong thời gian nào**.

### 8.1. Bước 1: tạo export

~~~http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: export-orders-orgsun-20261127-01
Content-Type: application/json

{
  "from": "2026-11-01",
  "to": "2026-11-27",
  "format": "csv"
}
~~~

Ví dụ giả định **from** và **to** là ngày địa phương của tenant, **bao gồm cả hai ngày** theo quy tắc đã công bố. API thực tế cần quy định timezone, độ dài khoảng thời gian, quyền export và giới hạn số job đồng thời.

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_501
Retry-After: 5
Content-Type: application/json

{
  "operation_id": "op_501",
  "kind": "orders.export",
  "status": "queued",
  "submitted_at": "2026-11-27T08:05:00Z"
}
~~~

**Điểm xác nhận cần công bố:** ví dụ này giả định operation đã được ghi nhận bền vững trước khi trả 202. HTTP 202 tự nó không quy định lưu vào database nào; provider phải định nghĩa mức độ bảo đảm xử lý của hệ thống riêng.

### 8.2. Bước 2: operation đang xử lý

~~~http
GET /v1/operations/op_501 HTTP/1.1
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_501",
  "status": "running",
  "progress": {
    "phase": "collecting_data"
  },
  "updated_at": "2026-11-27T08:06:00Z"
}
~~~

**Không cần bịa phần trăm tiến độ** nếu hệ thống không đo được chính xác. Một field **phase** có thể hữu ích hơn con số 87% vô căn cứ.

### 8.3. Bước 3a: xuất thành công

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_501",
  "status": "succeeded",
  "completed_at": "2026-11-27T08:08:00Z",
  "result": {
    "file_id": "file_501",
    "download_url": "/v1/order-exports/file_501/download",
    "expires_at": "2026-12-04T08:08:00Z"
  }
}
~~~

Một **result download URL** phải được kiểm tra quyền theo tenant và actor. Thời hạn **expires_at** là ví dụ cho khả năng tải file; nếu URL có chữ ký riêng với thời hạn ngắn hơn file retention, cần mô tả cách xin URL mới. Tài liệu cũng nên nêu định dạng CSV, encoding, schema cột, kích thước tối đa và cách xử lý file rỗng.

### 8.4. Bước 3b: xuất thất bại sau khi đã 202

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operation_id": "op_501",
  "status": "failed",
  "completed_at": "2026-11-27T08:07:00Z",
  "error": {
    "code": "EXPORT_SOURCE_UNAVAILABLE",
    "message": "Không thể lấy dữ liệu nguồn để xuất báo cáo."
  }
}
~~~

**Đây là ví dụ quan trọng:** HTTP 200 của **GET operation** có thể chứa **nghiệp vụ failed**. Không nên viết hướng dẫn client “nếu GET trả 200 thì thông báo báo cáo đã xong”. Phải kiểm tra **operation.status**.

### 8.5. Bước 3c: mất kết nối và không biết trạng thái

Nếu POST đã commit operation nhưng response 202 bị mất trên mạng, client có thể **retry cùng Idempotency-Key và cùng input**, nếu đó là khả năng contract đã công bố. Không tạo job mới với key khác chỉ vì timeout.

Nếu GET operation timeout, client vẫn giữ **op_501** và chờ thử lại theo deadline/backoff. **Timeout của request GET không phải trạng thái failed của tác vụ export**. Phía gọi có thể báo “chưa xác định, tiếp tục kiểm tra sau” và lưu operation ID để phục hồi.

### 8.6. Tài liệu cần nêu cả vòng đời operation

| Câu hỏi | Điều tài liệu cần quyết định |
| --- | --- |
| 202 có nghĩa đã lưu bền ở đâu? | Điểm ACK/acceptance và khả năng phục hồi |
| Các status hợp lệ? | queued, running, succeeded, failed, cancelled và các trạng thái khác nếu có |
| Status nào là cuối? | Danh sách terminal state, quy tắc retry hoặc chuyển trạng thái |
| Có thể cancel không? | Hủy yêu cầu khác hủy hoàn tất; race khi job đã commit |
| Poll bao lâu một lần? | Khuyến nghị interval, giới hạn tần suất, Retry-After nếu được dùng theo contract |
| Operation ID tồn tại bao lâu? | Retention và lỗi khi hết hạn |
| Result file tồn tại bao lâu? | Download URL, quyền truy cập và thời hạn file riêng |
| Có cho phép retry cùng key? | TTL, cách so sánh payload, kết quả với key đã tồn tại |
| Job có thể thành công một phần? | Summary/result từng phần và trạng thái cuối phù hợp |

## 9. Ví dụ webhook: gửi sự kiện, xác nhận giao nhận và xử lý trùng

Webhook là một **chuỗi tương tác giữa hai hệ thống**, không chỉ là JSON event. Một bộ ví dụ cần thể hiện **bên nào gửi, bên nào nhận, chữ ký được xác minh thế nào, ACK có ý nghĩa gì và cùng sự kiện đến hai lần được xử lý ra sao**.

### 9.1. Vai trò và điều kiện trước

Trong ví dụ, **Payment Provider** phát event khi payment được xác nhận. **Merchant Receiver** là endpoint của bên bán nhận sự kiện.

Điều kiện trước:

- Merchant đã đăng ký endpoint webhook qua một luồng được ủy quyền.
- Hai bên đã thống nhất profile xác minh chữ ký; receiver giữ khóa/xác thực public key phù hợp trong kho an toàn.
- Một payment ID được ràng buộc với order và tenant có thẩm quyền.
- Receiver có nơi ghi **inbox/event ID bền vững** và worker xử lý nghiệp vụ.

### 9.2. Request event hợp lệ

~~~http
POST /v1/webhooks/payments HTTP/1.1
Host: merchant.example.test
Content-Type: application/json
X-Webhook-Timestamp: 1795766400
X-Webhook-Signature: <signature-placeholder>

{
  "id": "evt_901",
  "type": "payment.succeeded",
  "created_at": "2026-11-27T08:02:00Z",
  "data": {
    "payment_id": "pay_901",
    "order_id": "ord_901",
    "amount_minor_units": 500000,
    "currency": "VND"
  }
}
~~~

**Các header và body này chỉ mô phỏng một profile webhook**, không phải định dạng chung của mọi provider. Việc xác minh HMAC/chữ ký có thể bao gồm raw body, timestamp, method, path hoặc một chuỗi chuẩn hóa theo tài liệu riêng. Receiver không thể kiểm chứng **signature-placeholder**, và không được dùng giá trị placeholder như credential thật.

### 9.3. Receiver xác minh, lưu bền rồi trả ACK

~~~mermaid
sequenceDiagram
    participant P as Payment Provider
    participant R as Merchant Webhook Receiver
    participant I as Event Inbox
    participant W as Worker
    participant O as Order Database
    P->>R: POST evt_901 + signature
    R->>R: Kiểm tra chữ ký/raw body/timestamp
    R->>I: Claim event_id và lưu payload đã xác minh
    I-->>R: Commit bền vững thành công
    R-->>P: 204 No Content (ACK delivery)
    W->>I: Đọc evt_901 chưa xử lý
    W->>O: Kiểm tra payment, order, tenant và chuyển trạng thái
    O-->>W: Commit thành công
    W->>I: Đánh dấu processed và kết quả
~~~

Response gửi provider:

~~~http
HTTP/1.1 204 No Content
~~~

Theo hợp đồng ví dụ, **204 ACK** nghĩa receiver đã **xác minh và tiếp nhận event bền vững**, không phải đã gửi hóa đơn hoặc cập nhật mọi hệ thống xong. Nếu bộ lưu trữ inbox không khả dụng, không nên trả 204 rồi để event mất; xử lý phản hồi lỗi phải theo chính sách retry thực tế của provider.

### 9.4. Event trùng nhưng hợp lệ

Giả sử provider không nhận được 204 vì mạng lỗi nên gửi lại **evt_901**. Receiver xác minh signature của delivery mới và thấy event ID đã có trong inbox:

~~~text
Event ID đã lưu: evt_901
Delivery mới:    evt_901
Kết quả:         Không tạo side effect nghiệp vụ lần hai
Phản hồi:        ACK theo hợp đồng provider, thường 2xx nếu event hợp lệ đã nhận
~~~

Chính sách dedup cần gắn **provider identity + event ID** (và tenant/endpoint nếu cần). Không đánh dấu event ID vào inbox **trước khi xác minh nguồn**, vì bên tấn công có thể chiếm trước ID và làm mất event thật. Ngoài dedup event, cập nhật invoice/điểm thưởng phải có **bất biến và idempotency** để không tạo tác dụng phụ hai lần sau crash.

### 9.5. Event hợp lệ nhưng nghiệp vụ thất bại

Ví dụ event payment.succeeded có chữ ký đúng, nhưng order_id không tồn tại trong tenant mong đợi hoặc amount không khớp với giao dịch nội bộ. Receiver có thể **lưu sự kiện vào trạng thái cần điều tra**, không tự đánh dấu đơn là paid chỉ vì event có chữ ký đúng.

Tài liệu cần phân biệt:

| Kết quả | Ở tầng nào? | Hướng xử lý |
| --- | --- | --- |
| Chữ ký sai | Xác minh transport/proof | Từ chối delivery, không lưu như event đã xác thực |
| Chữ ký đúng, inbox lưu thành công | Tiếp nhận delivery | ACK theo contract; xử lý sau |
| Event trùng đã lưu | Dedup | Không lặp side effect; ACK theo contract provider |
| Event xác thực nhưng thiếu tài nguyên | Business reconciliation | Ghi nhận lỗi, đối soát hoặc DLQ theo chính sách |
| Event sai thứ tự với trạng thái mới | State transition | Không ghi đè trạng thái mới bằng trạng thái cũ |
| Worker crash trước khi mark processed | Recoverability | Retry an toàn với idempotency/transaction phù hợp |

**HTTP status trả về cho provider và business status của Shop A là hai loại kết quả khác nhau.** Tài liệu webhook tốt phải giúp cả hai phía hiểu sự khác biệt này.

## 10. Ví dụ timeout và retry: không suy ra chưa có tác dụng phụ

Một tình huống dễ bị bỏ sót khi chỉ thử happy path: server đã tạo tài nguyên nhưng **response mất trên mạng**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    participant D as Database
    C->>A: POST /orders, Idempotency-Key K
    A->>D: Tạo ord_901 + record K trong transaction
    D-->>A: COMMIT thành công
    Note over A,C: Response 201 không tới được client
    C--xA: Network timeout
    C->>A: POST lại, cùng K và cùng payload
    A->>D: Tra K, thấy ord_901 đã tạo
    A-->>C: Kết quả/URI của cùng ý định theo policy
~~~

Nếu client nghĩ “timeout nghĩa là thất bại” và gửi lại bằng **Idempotency-Key mới**, server có thể tạo **đơn hàng thứ hai**. Tài liệu cần có ví dụ riêng:

| Sự kiện | Client nên làm gì? |
| --- | --- |
| POST mất response, không biết đã commit chưa | Retry cùng key và cùng payload nếu API hỗ trợ, hoặc tra cứu theo client reference |
| Cùng key nhưng đổi quantity hoặc item | Không coi là retry cùng ý định; server từ chối theo policy |
| POST trả 409 key mismatch | Không cố sửa body để khớp một ý định khác một cách đoán mò |
| Operation đã running | Theo dõi operation ID; không tạo công việc mới |
| Payment Provider timeout sau side effect khả dĩ | Dùng provider idempotency/đối soát, không tự thu tiền lần nữa |

### 10.1. Ví dụ key trùng với payload khác

Lần đầu client đã tạo:

~~~json
{
  "currency": "VND",
  "items": [
    {"product_id": "sku_101", "quantity": 2}
  ]
}
~~~

Nếu cùng **Idempotency-Key** được gửi lại với quantity **3**, server có thể trả:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/idempotency-key-reused",
  "title": "Idempotency key reused",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED",
  "detail": "Khóa đã được dùng cho một ý định nghiệp vụ khác."
}
~~~

**409 là quy ước API ví dụ**, không có một HTTP status bắt buộc duy nhất cho mọi trường hợp idempotency. Hợp đồng phải nói trường nào được dùng để so sánh cùng payload, phạm vi key theo client/tenant/operation và thời hạn lưu record.

### 10.2. Tài liệu phải nêu “thời điểm không chắc chắn”

Không chỉ ghi “nếu timeout, retry”. Hãy mô tả:

1. **Lỗi trước khi server chấp nhận:** có thể chưa tạo gì, nhưng client không luôn chứng minh được điều này từ kết nối mạng.
2. **Lỗi sau commit nhưng trước response:** nghiệp vụ đã xảy ra; cần idempotency/tra cứu.
3. **Lỗi trong workflow nhiều service:** bước 1 có thể thành công, bước 2 chưa rõ; có thể cần trạng thái **payment_unknown**, **compensating** hoặc đối soát.
4. **Lỗi khi callback:** bên gửi có thể retry; receiver phải chống xử lý trùng.

Một tài liệu không mô tả những cửa sổ lỗi này dễ khiến client triển khai retry thành nguyên nhân gây mất tiền hoặc tạo dữ liệu trùng.

## 11. Viết ví dụ cho batch: all-or-nothing và partial success

Một request chứa nhiều phần tử có thể được xử lý như **một đơn vị nguyên tử** hoặc **các phần tử độc lập**. Tài liệu phải thể hiện lựa chọn này, vì **200 OK** của request batch không nhất thiết có nghĩa mọi item thành công.

### 11.1. Ví dụ batch all-or-nothing

~~~http
POST /v1/order-imports/validate-and-apply HTTP/1.1
Content-Type: application/json

{
  "items": [
    {"client_ref": "A", "product_id": "sku_101", "quantity": 2},
    {"client_ref": "B", "product_id": "sku_102", "quantity": -1}
  ]
}
~~~

Nếu contract là **all-or-nothing**, quantity âm của B khiến **không item nào được áp dụng**:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/batch-invalid",
  "title": "Batch cannot be applied",
  "status": 422,
  "code": "BATCH_VALIDATION_FAILED",
  "invalid_items": [
    {"client_ref": "B", "field": "quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
~~~

**Kỳ vọng phụ:** không có bản ghi A hay B được commit. Validation trước khi ghi chưa đủ bảo đảm atomicity nếu trạng thái có thể thay đổi giữa kiểm tra và commit; implementation cần ranh giới transaction hoặc cơ chế tương ứng.

### 11.2. Ví dụ batch thành công từng phần

Nếu các item độc lập và hợp đồng cho phép partial success:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {
      "client_ref": "A",
      "status": "created",
      "id": "imported_101"
    },
    {
      "client_ref": "B",
      "status": "rejected",
      "code": "MUST_BE_POSITIVE"
    }
  ],
  "summary": {
    "created": 1,
    "rejected": 1
  }
}
~~~

Ở đây **HTTP 200** nghĩa server đã xử lý request batch và trả báo cáo, còn client phải đọc **results** để biết từng item. Có thể thiết kế một status HTTP khác theo hợp đồng. **207 Multi-Status** xuất phát từ WebDAV và không phải yêu cầu bắt buộc cho mọi API batch.

### 11.3. Ví dụ retry sau partial success

Nếu client nhận summary rồi retry lại toàn bộ batch:

- Item A đã tạo có thể bị tạo trùng nếu không có **client_ref/idempotency** ổn định và chính sách dedup.
- Item B có thể được sửa quantity thành giá trị hợp lệ rồi gửi lại như **ý định mới**.
- Tài liệu phải định nghĩa quan hệ giữa **batch ID**, **item ID**, **client_ref**, **idempotency key** và kết quả đã lưu.

Với batch có phần tử phụ thuộc nhau (ví dụ cập nhật tổng tiền và thuế của cùng invoice), partial success có thể vi phạm invariant dù từng item độc lập về mặt kỹ thuật. **Ví dụ phải phản ánh đơn vị nghiệp vụ được phép xử lý riêng**, không chỉ minh họa một status đẹp.

## 12. Đưa ví dụ vào OpenAPI một cách có cấu trúc

Một đặc tả OpenAPI hữu ích không nên chỉ mô tả schema và response code. Nó có thể đặt ví dụ **trực tiếp vào từng vị trí request body, parameter hoặc response media type**. Điều này giúp trình đọc tài liệu, SDK generator và contract checker tìm đúng mẫu cho từng operation.

### 12.1. Phân biệt schema, example và examples trong OpenAPI

Trong OpenAPI 3.1, một Media Type Object có thể chứa **example** hoặc **examples** (không dùng đồng thời hai cách tại cùng một vị trí). Trường **examples** là map tên ví dụ → Example Object hoặc Reference Object. Đối với content theo schema, giá trị ví dụ cần **phù hợp với schema và ngữ nghĩa contract**.

Ví dụ chỉ mô tả hai đầu vào hợp lệ:

~~~yaml
content:
  application/json:
    schema:
      $ref: "#/components/schemas/OrderCreate"
    examples:
      withNote:
        summary: Đơn có ghi chú
        value:
          currency: VND
          items:
            - product_id: sku_101
              quantity: 2
          shipping_note: Giao ở quầy lễ tân
      withoutNote:
        summary: Không cung cấp ghi chú
        value:
          currency: VND
          items:
            - product_id: sku_101
              quantity: 1
~~~

Ví dụ **withoutNote** không có trường shipping_note, cho thấy **field optional có thể vắng mặt**. Nếu schema cho phép null, có thể thêm ví dụ thứ ba **shipping_note: null**. Nhưng **quantity: -1** không được đưa vào tập **ví dụ request hợp lệ** của operation nếu schema chỉ cho phép minimum 1; trường hợp invalid cần được trình bày ở phần lỗi hoặc bài test negative riêng.

### 12.2. Ví dụ đặc tả OpenAPI 3.1 tối thiểu nhưng có thể theo dõi

Đoạn dưới sử dụng **OpenAPI 3.1.0** cho một POST tạo đơn, có security scheme, hai ví dụ request hợp lệ, response tạo thành công và response lỗi. Các URL và tài nguyên là minh họa:

~~~yaml
openapi: 3.1.0
info:
  title: Example Order API
  version: 1.0.0
  description: API ví dụ phục vụ học thiết kế hợp đồng.
servers:
  - url: https://api.example.test
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Tạo đơn hàng ở trạng thái draft
      description: >
        Client giữ nguyên Idempotency-Key khi thử lại cùng ý định.
        201 chỉ xác nhận đã tạo order; không có nghĩa đã thanh toán.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: Khóa duy nhất cho một ý định tạo đơn của caller.
          schema:
            type: string
            minLength: 1
            maxLength: 120
          example: create-order-client42-001
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/OrderCreate"
            examples:
              standard:
                summary: Tạo đơn có ghi chú
                value:
                  currency: VND
                  items:
                    - product_id: sku_101
                      quantity: 2
                  shipping_note: Giao tại quầy lễ tân
              noNote:
                summary: Tạo đơn không có ghi chú
                value:
                  currency: VND
                  items:
                    - product_id: sku_101
                      quantity: 1
      responses:
        "201":
          description: Đơn đã được tạo ở trạng thái draft.
          headers:
            Location:
              description: URI tài nguyên đã tạo.
              schema:
                type: string
              example: /v1/orders/ord_901
            ETag:
              description: Validator của representation mới.
              schema:
                type: string
              example: '"order-ord_901-r1"'
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
              examples:
                created:
                  value:
                    id: ord_901
                    status: draft
                    currency: VND
                    total_amount_minor_units: 500000
                    items:
                      - product_id: sku_101
                        quantity: 2
                        unit_price_minor_units: 250000
                    shipping_note: Giao tại quầy lễ tân
                    created_at: "2026-11-27T08:00:00Z"
        "422":
          description: Request hợp cú pháp nhưng dữ liệu không hợp lệ.
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
              examples:
                invalidQuantity:
                  summary: Số lượng không hợp lệ
                  value:
                    type: https://api.example.test/problems/validation
                    title: Request validation failed
                    status: 422
                    code: VALIDATION_FAILED
                    invalid_params:
                      - name: "items[0].quantity"
                        reason: MUST_BE_POSITIVE_INTEGER
        "409":
          description: Idempotency-Key dùng lại cho ý định khác.
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
              examples:
                keyMismatch:
                  value:
                    type: https://api.example.test/problems/idempotency-key-reused
                    title: Idempotency key reused
                    status: 409
                    code: IDEMPOTENCY_KEY_REUSED
        "401":
          description: Thiếu hoặc không có thông tin xác thực phù hợp.
          headers:
            WWW-Authenticate:
              schema:
                type: string
              example: Bearer realm="orders"
        "429":
          description: Vượt giới hạn tần suất gửi yêu cầu.
          headers:
            Retry-After:
              schema:
                type: string
              example: "10"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderCreate:
      type: object
      additionalProperties: false
      required:
        - currency
        - items
      properties:
        currency:
          type: string
          enum: [VND]
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            type: object
            additionalProperties: false
            required: [product_id, quantity]
            properties:
              product_id:
                type: string
                minLength: 1
              quantity:
                type: integer
                minimum: 1
                maximum: 999
        shipping_note:
          type: [string, "null"]
          maxLength: 200
    Order:
      type: object
      required:
        - id
        - status
        - currency
        - total_amount_minor_units
        - items
        - shipping_note
        - created_at
      properties:
        id:
          type: string
        status:
          type: string
          enum: [draft, confirmed, cancelled]
        currency:
          type: string
        total_amount_minor_units:
          type: integer
          minimum: 0
        items:
          type: array
          items:
            type: object
            required: [product_id, quantity, unit_price_minor_units]
            properties:
              product_id:
                type: string
              quantity:
                type: integer
              unit_price_minor_units:
                type: integer
                minimum: 0
        shipping_note:
          type: [string, "null"]
        created_at:
          type: string
          format: date-time
    ApiProblem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        invalid_params:
          type: array
          items:
            type: object
            properties:
              name:
                type: string
              reason:
                type: string
~~~

**Điểm cần chú ý:** đặc tả trên mô tả một **phần** của API ví dụ. Các quy tắc nghiệp vụ như “không tạo trùng khi retry”, “tenant được ủy quyền” hoặc “giá do server tính” không thể được chứng minh đầy đủ chỉ bằng JSON Schema. Chúng cần **description, hành vi ứng dụng và contract/integration tests**. Trường **info.version: 1.0.0** là phiên bản tài liệu API theo quy ước quản trị, khác với phiên bản đặc tả **openapi: 3.1.0** và khác với bản build server.

### 12.3. OpenAPI 3.1 và giá trị null

Trong schema OpenAPI 3.1 dựa trên JSON Schema, có thể dùng:

~~~yaml
shipping_note:
  type: [string, "null"]
~~~

để mô tả trường chấp nhận string hoặc null. **required** là một vấn đề khác: một field có thể **optional nhưng không được null**, hoặc **required và cho phép null**. Đừng dùng một câu “optional/nullable” rồi bỏ qua hai chiều này trong ví dụ.

Một đặc tả OpenAPI 3.0 dùng kiểu nullable riêng theo cú pháp của phiên bản đó; **không sao chép ngẫu nhiên nullable: true giữa các phiên bản spec** mà không xác minh cách công cụ hỗ trợ.

### 12.4. Negative examples cần đi cùng schema nhưng không làm sai examples hợp lệ

Một request lỗi với quantity **-1** hữu ích để dạy validation, nhưng nếu gắn nó làm **requestBody.examples** của một operation có schema minimum: 1, công cụ lint có thể báo **ví dụ không khớp schema**. Các cách trình bày phù hợp:

- Đặt payload lỗi trong **phần mô tả ca kiểm thử âm** hoặc tài liệu hướng dẫn lỗi.
- Gắn response lỗi **422** với Example Object có body hợp schema lỗi.
- Dùng test fixture riêng cho **invalid inputs**, có nhãn expected_status.
- Nếu một contract thật sự cho phép field có giá trị đó nhưng quy tắc nghiệp vụ từ chối theo điều kiện runtime, mô tả rõ giới hạn mà schema không đủ biểu diễn.

Không nên **nới lỏng schema** chỉ để một negative example qua được validator. Schema cần thể hiện hợp đồng đúng, còn negative test phải có cơ chế xác nhận nó được từ chối.

### 12.5. Đừng chỉ dán toàn bộ cURL rồi bỏ qua cấu trúc đặc tả

Một trang tài liệu có cURL dễ copy nhưng không mô tả schema, error code và security requirement vẫn không đủ cho tool/SDK generator. Ngược lại, OpenAPI rất đầy đủ nhưng không có workflow nhiều bước cũng khó cho con người. Hai hình thức bổ sung cho nhau:

| Hình thức | Phù hợp với |
| --- | --- |
| **OpenAPI mô tả operation/parameter/schema/examples** | Sinh tài liệu, lint, SDK, schema-based contract testing |
| **Trang hướng dẫn dạng tutorial** | Giải thích vì sao và khi nào dùng, prerequisites, workflow |
| **HTTP/cURL examples** | Sao chép, chạy thử từng bước và xem header |
| **Sequence diagram** | Nắm thứ tự request, response và trạng thái |
| **Error decision table** | Viết client error handling |
| **Test fixtures và assertions** | Giữ tài liệu khớp implementation qua nhiều release |

## 13. Biến ví dụ thành hướng dẫn chạy thử có kiểm soát

Một nhóm tích hợp thường muốn thử từng request bằng terminal, Postman, Insomnia hoặc generated SDK. **Ví dụ thực thi** cần cung cấp thứ tự, biến môi trường và các bước kiểm tra, nhưng không được khuyến khích dán secret thật vào tài liệu hoặc tạo dữ liệu production chỉ để thử.

### 13.1. Chuẩn bị sandbox, credential và dữ liệu thử

Trước ví dụ cURL, tài liệu nên nói:

1. Dùng **sandbox/staging base URL** đã được xác nhận; không gửi request ghi tới production để học.
2. Sử dụng **credential thử nghiệm** có phạm vi quyền tối thiểu.
3. Có sẵn **sku_101** thuộc catalog thử nghiệm, giá 250.000 VND và tồn kho đủ.
4. Client có quyền **orders:create** trong tenant thử nghiệm, nếu contract dùng scope như vậy.
5. Có cách dọn dữ liệu thử hoặc reset sandbox để chạy lại bộ ví dụ.
6. Các token, ID hoặc chữ ký trong tài liệu là **placeholder**, không phải secret dùng được.

Ví dụ terminal theo cú pháp shell POSIX:

~~~bash
# Chỉ chạy với endpoint và token của môi trường thử nghiệm được cấp.
API_BASE="https://api.example.test"
ACCESS_TOKEN="<sandbox-access-token>"
IDEMPOTENCY_KEY="create-order-client42-001"

curl --request POST \
  --url "$API_BASE/v1/orders" \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header "Idempotency-Key: $IDEMPOTENCY_KEY" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --data '{
    "currency": "VND",
    "items": [
      {"product_id": "sku_101", "quantity": 2}
    ]
  }'
~~~

**Lệnh trên mang tính minh họa và sẽ không thành công với URL/token placeholder.** Trong hệ thống thật, nên cấp token qua credential store hoặc biến môi trường bảo vệ, tránh lưu token thật trong shell history, file repository, CI logs hoặc ảnh chụp màn hình. Không tự in header Authorization vào log công khai khi debug.

### 13.2. Kiểm tra response đúng cách

Một cách kiểm tra thủ công:

~~~bash
# In cả header và body để thấy HTTP status, Location và ETag.
# Không dùng -v với credential thật khi output bị ghi vào log chia sẻ.
curl --include \
  --url "$API_BASE/v1/orders/ord_901" \
  --header "Authorization: Bearer $ACCESS_TOKEN" \
  --header "Accept: application/json"
~~~

Ở đây caller phải kiểm tra **status** và **body**, không chỉ grep chuỗi **ord_901**. Với POST đã tạo, cần kiểm tra **Location**, **status: draft** và trường tiền đúng đơn vị. Với API nhiều tenant, cần thử tài khoản khác có quyền/không có quyền trong môi trường test.

### 13.3. Dùng environment variable cho ID sinh ra động

Khi chạy nhiều bước, không nên hardcode **ord_901** nếu server tạo ID mới mỗi lần. Test runner nên:

1. Thực hiện POST tạo đơn.
2. Đọc **Location** hoặc **id** thực tế từ response thành công.
3. Lưu **ETag** từ header.
4. Dùng ID đó để GET/PATCH ở những bước sau.
5. Khi PATCH thành công, lưu ETag mới để không vô tình gửi version cũ.
6. Dọn tài nguyên thử sau khi workflow kết thúc, nếu sandbox hỗ trợ.

Điều này làm workflow example **không phụ thuộc vào một order cố định**. Trong tài liệu đọc bằng mắt vẫn có thể dùng ID ổn định giả, miễn là ghi rõ đó là placeholder xuyên suốt các bước.

### 13.4. Đừng cho copy lệnh “nguy hiểm” mặc định

Một ví dụ xóa toàn bộ dữ liệu, phát tiền thật hoặc tắt xác thực để dễ chạy không phù hợp làm quickstart. Với endpoint có side effect mạnh:

- Dùng sandbox và số tiền/nguồn tiền thử nghiệm được provider hỗ trợ.
- Nêu điều kiện quyền và cách hoàn tác nếu có.
- Không đưa khóa API, private key, bearer token còn hiệu lực vào tài liệu.
- Không khuyến khích bỏ kiểm chứng TLS, kiểm chứng chữ ký webhook hoặc ranh giới tenant.
- Không tạo một retry loop vô hạn cho POST chỉ để “kiểm tra lỗi mạng”.

## 14. Kiểm thử example để tài liệu không lệch implementation

Một bộ ví dụ có thể đúng khi viết nhưng sai sau nhiều lần thay đổi schema. Ví dụ response từng có **total_amount** rồi đổi sang **total_amount_minor_units**, nhưng tài liệu cURL cũ vẫn dùng field cũ. Đây là **documentation drift**.

### 14.1. Quy trình kiểm tra nhiều lớp

| Lớp kiểm tra | Điều xác nhận |
| --- | --- |
| **Syntax** | JSON/YAML/HTTP snippets đúng cú pháp tương ứng, trừ negative fixture cố ý sai |
| **Schema** | Các example hợp lệ khớp JSON Schema/OpenAPI tương ứng |
| **Semantics** | Đơn vị, enum, null/missing, status, lỗi và quyền khớp hợp đồng |
| **Runtime contract** | Provider thực tế trả response phù hợp trong sandbox/test |
| **Workflow integration** | Những bước tạo → đọc → sửa → theo dõi hoàn tất thực sự nối được |
| **Security** | Không lộ dữ liệu tenant khác, không chứa secret thật, ví dụ 401/403 không rò quyền |
| **Failure behavior** | Timeout, retry, conflict và lỗi job sau 202 đúng hành vi đã công bố |
| **Compatibility** | Client cũ/v1 không bị phá bởi example hay schema của phiên bản mới |

Một validator JSON đơn lẻ **không chứng minh runtime semantics**. Ví dụ **status: succeeded** trong response vẫn là JSON hợp lệ ngay cả khi operation chưa thực sự hoàn thành. Phải có test kiểm tra **điều kiện nghiệp vụ** và nguồn trạng thái có thẩm quyền.

### 14.2. Bảng fixture có thể chuyển thành test

| ID | Input/điều kiện | Kỳ vọng giao thức | Kỳ vọng trạng thái/tác dụng phụ |
| --- | --- | --- | --- |
| **ORD-01** | POST hợp lệ, key K1 mới | 201 + Location + ETag | Tạo đúng một đơn draft |
| **ORD-02** | POST lặp K1 cùng payload | Kết quả tương ứng theo policy | Không tạo đơn thứ hai |
| **ORD-03** | POST K1 với quantity khác | 409 theo policy | Không sửa đơn của K1 |
| **ORD-04** | Quantity = 0 | 422 validation | Không tạo order |
| **ORD-05** | Quantity = 1 | 201 nếu đủ điều kiện | Đúng số lượng thấp nhất |
| **ORD-06** | Quantity = 999 | 201 nếu còn hàng và policy cho phép | Đúng số lượng cao nhất |
| **ORD-07** | Quantity = 1000 | 422 validation | Không tạo order |
| **ORD-08** | shipping_note vắng mặt | 201 nếu các trường còn lại hợp lệ | Mặc định null theo contract |
| **ORD-09** | shipping_note null | 201 nếu contract cho phép | Ghi nhận không có ghi chú |
| **ORD-10** | shipping_note = "" | 422 theo policy ví dụ | Không tạo order |
| **ORD-11** | GET ID tồn tại, caller có quyền | 200 + ETag | Đúng representation |
| **ORD-12** | GET ID không tồn tại | 404 | Không rò thông tin tenant khác |
| **ORD-13** | PATCH với If-Match hiện tại | 200 + ETag mới | Chỉ field được phép thay đổi |
| **ORD-14** | PATCH với If-Match cũ | 412 | Không ghi đè thay đổi mới |
| **ORD-15** | POST confirm đang draft | 202 + operation ID | Không vội coi là confirmed |
| **ORD-16** | GET operation đang running | 200 + status running | Không có điều kiện succeeded |
| **ORD-17** | GET operation hoàn tất | 200 + succeeded | Các điều kiện confirmed đã được xác minh |
| **ORD-18** | GET operation failed | 200 + failed/error | Không báo hoàn tất thành công |
| **ORD-19** | Trang danh sách không có dữ liệu | 200 + data [] | Không coi empty collection là 404 |
| **ORD-20** | Hai tenant gọi cùng URI | Kết quả có thể khác theo quyền | Không có rò dữ liệu |
| **ORD-21** | Webhook có chữ ký đúng, event mới | ACK theo provider contract | Inbox lưu bền rồi worker xử lý |
| **ORD-22** | Webhook trùng event ID | 2xx hoặc status theo contract | Không tạo side effect trùng |
| **ORD-23** | Webhook sai chữ ký | Từ chối | Không dùng event giả để ghi nghiệp vụ |
| **ORD-24** | Gateway timeout sau commit | Có thể không có response ở client | Retry cùng key không tạo order trùng |

Đây là các ca test **cho hợp đồng minh họa**. Một hệ thống khác có thể dùng mã khác có lý do đúng, nhưng phải giữ **cùng một quy tắc giữa tài liệu, code và test**.

### 14.3. Không trộn test negative với example hợp lệ

Một cách tổ chức fixture (mang tính khái niệm):

~~~text
examples/
  valid/
    order-create-with-note
    order-create-without-note
    order-created-response
  errors/
    order-invalid-quantity-response
    order-conflict-response
  tests/
    invalid-json-body
    quantity-zero
    stale-if-match
    wrong-tenant
    duplicate-webhook
~~~

**Đây chỉ là cách phân nhóm minh họa**, không phải yêu cầu tạo các file này trong bài học. Ví dụ **valid/** được kiểm chứng bằng schema; **tests/** có thể chứa input cố ý sai và assertion rằng server **từ chối**. Không nên khiến công cụ documentation generator vô tình hiển thị payload lỗi như payload nên gửi.

### 14.4. Khẳng định cả negative side effect

Một test chỉ nhìn thấy HTTP 422 rồi kết luận “đạt” có thể bỏ sót implementation đã ghi một nửa đơn hàng trước khi validate hoàn tất. Với thao tác nhiều bản ghi, kiểm tra thêm:

- Có order, payment hoặc inventory reservation nào được tạo trái ý định không?
- Có event/webhook hoặc email nào bị phát đi dù request thất bại không?
- Một retry có tạo thêm bản ghi không?
- Một conflict với If-Match cũ có thực sự không ghi đè giá trị mới không?
- Request của tenant khác có thể nhìn thấy tài nguyên hoặc metadata không?
- Với 202, operation có được lưu bền và tiếp tục sau worker restart không?

**HTTP status đúng nhưng tác dụng phụ sai vẫn là vi phạm hợp đồng**. Ví dụ cần giúp người kiểm thử biết điều gì phải quan sát ngoài body.

## 15. An toàn thông tin và quyền riêng tư trong dữ liệu ví dụ

Tài liệu API thường được sao chép sang wiki, repository, ticket, SDK mẫu hoặc trang công khai. Vì vậy dữ liệu dùng trong example phải an toàn ngay cả khi người đọc không biết nó là thật hay giả.

### 15.1. Không đưa dữ liệu nhạy cảm hoặc thông tin xác thực thật

Tránh:

- Access token, refresh token, session cookie, API key hoặc chữ ký webhook có thể sử dụng.
- Tên, số điện thoại, email, địa chỉ và hồ sơ thanh toán của người thật.
- URL nội bộ chưa được phép công bố hoặc request body chứa thông tin thương mại nhạy cảm.
- ID tenant thực tế có thể dẫn tới lộ thông tin khi đặt cạnh error sample.
- Stack trace, database connection string, khóa mã hóa hoặc infrastructure secrets.

Nên dùng ID giả nhất quán (**ord_901**, **org_sun**, **pay_901**), địa chỉ thử nghiệm, placeholder có nhãn và số tiền giả định. Trong mỗi ví dụ cần rõ **giá trị nào phải thay** khi chạy thử.

### 15.2. Không dùng placeholder gây hiểu nhầm là JSON hợp lệ

Ví dụ:

~~~json
{
  "order_id": "<your-order-id>",
  "amount_minor_units": 500000
}
~~~

Đây vẫn là JSON hợp lệ vì placeholder nằm trong chuỗi, nhưng **không nhất thiết là một order ID hợp lệ** theo schema. Nếu đưa vào tập example được validator kiểm tra với pattern ID thật, cần dùng **giá trị giả thỏa pattern** như **ord_901**. Các placeholder như **<access-token>** phù hợp trong HTTP header minh họa, nhưng không phải credential thực và không nên được kỳ vọng chạy thành công.

Đối với chữ ký HMAC/webhook, không tạo cảm giác rằng **signature-placeholder** có thể xác thực. Nếu cần test vector mật mã, phải có **test key riêng, dữ liệu ký, canonicalization và expected signature được tính chính xác**, chỉ sử dụng trong môi trường thử nghiệm.

### 15.3. Negative examples về quyền không được tiết lộ tài nguyên

Ví dụ caller thuộc **org_moon** yêu cầu order của **org_sun**. Không nên trả response lỗi mô tả:

~~~text
Order ord_901 của org_sun có tổng 500000 nhưng bạn không được đọc.
~~~

Thông báo đó vô tình tiết lộ ID và giá trị giao dịch. Tài liệu nên minh họa **403/404 theo chính sách**, không đưa dữ liệu bị bảo vệ vào detail. Error code và request ID phục vụ hỗ trợ là đủ cho nhiều trường hợp.

### 15.4. Dữ liệu thời gian và trạng thái trong ví dụ phải nhất quán

Nếu event **payment.succeeded** có thời gian **08:02**, một operation được tạo lúc **08:05** không nên được trình bày là nguyên nhân trực tiếp của event ấy nếu không có lời giải thích. Một workflow example cần cùng **order_id**, **payment_id**, **event_id**, **currency** và các mốc thời gian theo đúng thứ tự hoặc giải thích rõ chuyện event đến trễ/sai thứ tự.

Khi chỉnh sửa một ví dụ đơn lẻ, kiểm tra những ví dụ sau có tiếp tục tham chiếu đúng ID/ETag không. Một bộ ví dụ mâu thuẫn nhau có thể làm người tích hợp triển khai sai dù từng JSON riêng lẻ hợp lệ.

## 16. Những phản ví dụ thường gặp khi viết tài liệu API

Có những ví dụ nhìn ngắn và đẹp nhưng lại khiến người đọc hiểu sai hợp đồng. Hãy kiểm tra các lỗi sau trước khi xuất bản:

| Cách viết dễ gây lỗi | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| **“Trả 200 khi thành công”** | Không biết endpoint nào, body và điều kiện thành công | Nêu request, response, header, trạng thái trước/sau |
| **“Có lỗi sẽ trả 400”** | Trộn xác thực, validation, xung đột và quá tải | Có error taxonomy với status, code, recovery |
| Đưa **quantity: -1** vào requestBody.examples có minimum 1 | Ví dụ hợp lệ và schema mâu thuẫn | Đưa vào negative tests, gắn 422 response riêng |
| Dùng **null** và trường vắng mặt như từ đồng nghĩa | Có thể làm PATCH xóa dữ liệu sai | Mô tả từng trường hợp cho từng media type |
| Gọi **202** là “job đã thành công” | Nhầm đã nhận và đã hoàn tất | Cho operation ID, state machine, status lookup |
| Trả **204** nhưng minh họa kèm JSON body | 204 không có content body theo HTTP semantics | Bỏ body; mô tả trạng thái ở endpoint khác nếu cần |
| Cho **304** có response body như 200 | Sai cách sử dụng conditional response | Dùng validator/metadata phù hợp, không cung cấp representation body |
| Response 201 có **Location** nhưng GET URI đó không được tài liệu hóa | Client không biết bước tiếp theo | Liên kết tạo → đọc theo cùng ID và quyền |
| PATCH có **If-Match r1** rồi một lúc sau vẫn dùng r1 khi đã update | Tạo 412 không giải thích | Ghi nhận ETag mới và mô tả conflict recovery |
| Ví dụ tạo order giá 500000 nhưng items tính ra 600000 | Mâu thuẫn nghiệp vụ | Dùng dữ liệu nhất quán và kiểm tra tổng |
| Enum v1 ghi chỉ draft/confirmed nhưng example có paid | Drift giữa schema và example | Cập nhật enum/contract hoặc sửa example |
| Response lỗi có raw token/stack trace | Lộ bí mật và chi tiết nội bộ | Dùng request_id, code, thông điệp an toàn |
| Ví dụ 401 thiếu **WWW-Authenticate** cho challenge HTTP phù hợp | Không mô tả trọn cơ chế xác thực | Bổ sung header theo authentication scheme |
| Client retry POST bằng key mới sau timeout | Có thể tạo side effect trùng | Giữ cùng key cùng ý định và tra cứu trạng thái |
| Webhook ACK trước khi persist event | Có thể mất event sau crash | Xác minh và lưu bền trước ACK theo policy |
| Batch trả 200 nhưng không có kết quả từng item | Client nhầm tất cả thành công | Response từng item/summary hoặc cam kết all-or-nothing |
| Cắt bỏ **Authorization** để ví dụ ngắn hơn | Không chỉ rõ bảo mật và quyền | Có mẫu request đầy đủ và scope/permission cần thiết |
| Dùng **404** cho collection hợp lệ không có item | Client hiểu sai resource không tồn tại | Thường dùng 200 + data [] nếu contract định nghĩa |
| Chỉ test từ client có quyền admin | Bỏ sót lỗi caller thường và tenant isolation | Test actor/role/tenant đa dạng |

### 16.1. Đặc biệt tránh “ví dụ thành công giả”

Một response có **status: succeeded** nhưng còn ghi “đang xử lý thanh toán” trong một trường khác tạo ra mâu thuẫn. Nếu API trả:

~~~json
{
  "operation_id": "op_201",
  "status": "succeeded",
  "payment_status": "pending"
}
~~~

thì chỉ hợp lý nếu hợp đồng định nghĩa **operation succeeded** là hoàn thành một công việc **không bao gồm xác nhận thanh toán**, chẳng hạn đã tiếp nhận lệnh thanh toán. Nếu operation được định nghĩa là “thực hiện thanh toán xong”, ví dụ này sai. **Tên status phải có tiêu chí hoàn thành**, không phải nhãn chung do nhóm phát triển tự gắn.

### 16.2. Ví dụ lỗi không nên hứa kết quả vượt khả năng chứng minh

Một gateway trả 504 sau khi upstream timeout không thể tự xác nhận:

~~~text
No order was created. You can safely create a new one.
~~~

nếu upstream vẫn có thể đã commit. Hướng đúng là **không xác định kết quả chỉ từ HTTP timeout**, dùng idempotency/operation reference và đối soát. Đây là điểm quan trọng trong tài liệu cho đối tác tài chính và hệ thống xử lý đơn hàng.

## 17. Quy trình biên tập bộ ví dụ trước khi phát hành API

Thay vì mỗi người tự viết một đoạn JSON riêng, nhóm API nên duy trì một **thư viện ví dụ có danh mục, người chịu trách nhiệm và kết nối với đặc tả**.

### 17.1. Ma trận phủ ví dụ theo endpoint

| Endpoint | Happy path | Validation/auth error | Business conflict | Edge cases | Workflow/retry |
| --- | --- | --- | --- | --- | --- |
| **POST /v1/orders** | 201 tạo đơn | 400/401/403/422 | Idempotency conflict | Missing/null, min/max quantity, Unicode | Timeout rồi retry cùng key |
| **GET /v1/orders/{id}** | 200 đọc đơn | 401/403/404 | Không áp dụng nếu chỉ đọc | Optional field, null, ETag | Đọc lại sau POST |
| **PATCH /v1/orders/{id}** | 200 cập nhật | 400/401/403/422 | 409/412 | Missing/null trong merge patch | GET → PATCH → stale ETag → GET |
| **GET /v1/orders** | 200 danh sách | 400/401/403 | Cursor invalid nếu có | Data [], trang đầu/cuối, limit boundary | Theo next_cursor đến hết |
| **POST /v1/order-exports** | 202 queued | 400/401/403/429 | Key conflict, quota job | Khoảng ngày, file rỗng, kích thước | Create → poll → download hoặc failed |
| **GET /v1/operations/{id}** | 200 trạng thái | 401/403/404/410 | Operation không thuộc caller | queued/running/succeeded/failed | Retry polling có deadline |
| **POST webhook receiver** | 2xx ACK hợp lệ | Sai chữ ký/payload | Event ID trùng/sai thứ tự | Event chưa có order, amount sai | Verify → persist → ACK → process |

Không có nghĩa **mọi endpoint bắt buộc trả mọi status liệt kê**. Bảng là công cụ hỏi “những tình huống nào liên quan”, sau đó chọn và công bố **các response thật sự được hỗ trợ**. Ví dụ GET thuần đọc thường không cần ví dụ idempotency key, nhưng cần ví dụ về authorization, ETag và cache nếu endpoint sử dụng.

### 17.2. Mỗi example nên có metadata biên tập

Một biểu mẫu nội bộ cho một ví dụ:

| Trường | Ví dụ |
| --- | --- |
| **Example ID** | ORD-POST-VALID-001 |
| **Operation/contract version** | createOrder / API v1 |
| **Scenario** | Client được ủy quyền tạo đơn một sản phẩm |
| **Preconditions** | Tenant thử nghiệm, sku_101 còn hàng, key mới |
| **Request** | HTTP POST có Authorization, Idempotency-Key, JSON body |
| **Expected HTTP response** | 201, Location, ETag, body theo Order schema |
| **Expected side effects** | Một order draft, không có payment |
| **Retry behavior** | Cùng key + payload trả cùng ý định |
| **Security scope** | orders:create trong tenant đã xác thực |
| **Automation** | Fixture được validate và chạy trong sandbox |

Metadata giúp nhóm phát triển biết ví dụ nào cần sửa khi thay đổi field hoặc workflow. Không cần phơi hết metadata nội bộ trên tài liệu công khai; chỉ cần giữ những thông tin client phải dựa vào.

### 17.3. Quy trình review theo hai vai

**Reviewer phía cung cấp API** kiểm tra:

- Response example có đúng với implementation và trạng thái nghiệp vụ không?
- Có mô tả rõ giới hạn, quyền, sự cố và tiêu chí hoàn tất không?
- Schema, enum, media type, status và header có khớp ví dụ không?
- Có đường phục hồi trong timeout và retry không?
- Có rủi ro rò dữ liệu hoặc secret không?

**Reviewer đóng vai phía gọi** kiểm tra:

- Chỉ từ tài liệu này, có thể viết client không cần hỏi “sau 202 thì làm gì?” không?
- Khi 422, 409, 412, 429 hoặc 503, có biết nên sửa input, đọc lại hay chờ không?
- Có thể phân biệt **null, missing, empty** và ranh giới số không?
- Có thể chạy một workflow mà không hardcode ID hoặc lộ token không?
- Nếu client bỏ lỡ webhook hoặc gặp timeout, có đường tra cứu kết quả cuối không?

Hai góc nhìn này phát hiện lỗi khác nhau: đội cung cấp dễ quên những điều họ tưởng “ai cũng biết”, còn đội caller dễ dựa vào những giả định chưa từng được công bố.

### 17.4. Đưa example vào quy trình phát hành

Một pipeline quản lý đặc tả có thể thực hiện:

~~~mermaid
flowchart TD
    A[Thay đổi contract hoặc implementation] --> B[So sánh schema và các ví dụ]
    B --> C[Kiểm tra cú pháp, schema và media type]
    C --> D[Chạy positive và negative contract tests]
    D --> E[Chạy multi-step integration tests]
    E --> F[Review security, side effect và compatibility]
    F --> G[Publish docs đúng version với release]
    G --> H[Theo dõi lỗi client và documentation drift]
~~~

Nếu chỉ generate tài liệu từ OpenAPI mà không chạy test với implementation, một endpoint vẫn có thể trả field sai hoặc lỗi không đúng mã. Nếu chỉ chạy test happy path với implementation mới mà không đối chiếu tài liệu cho client cũ, có thể phá tương thích. **Example library phải tiến hóa cùng contract và code, không tách thành ảnh chụp tĩnh đã lỗi thời**.

## 18. Bài tập thực hành: viết bộ ví dụ cho yêu cầu hoàn tiền

Giả sử Order API bổ sung:

~~~text
POST /v1/refunds
GET  /v1/refunds/{refund_id}
GET  /v1/operations/{operation_id}
~~~

Yêu cầu nghiệp vụ giả định:

1. Caller phải có quyền **refunds:create** trong tenant của payment.
2. Request gồm **payment_id**, **amount_minor_units**, **currency** và Idempotency-Key.
3. Số tiền là số nguyên dương và không vượt số tiền còn được hoàn.
4. Server tiếp nhận request, xử lý thanh toán qua provider bất đồng bộ, và trả **202** với operation ID.
5. Sau khi provider xác nhận, refund chuyển sang **succeeded**; nếu bị từ chối, refund/operation chuyển sang **failed** theo contract.
6. Provider có thể gửi webhook trùng hoặc trễ; consumer phải chống trùng và đối soát.
7. Client có thể timeout sau khi server đã ghi operation.

### 18.1. Yêu cầu người học

Hãy viết ít nhất:

- **Một ví dụ thành công ban đầu:** POST có tất cả header/body, trả 202, Location và operation ID.
- **Một ví dụ thành công cuối:** GET operation hoặc GET refund trả succeeded, số tiền đúng.
- **Ba ví dụ lỗi:** thiếu quyền, amount vượt số tiền có thể hoàn và key trùng khác payload.
- **Bốn dữ liệu biên:** amount = 0, amount = 1, currency sai, trường payment_id vắng mặt.
- **Một luồng nhiều bước:** POST → timeout → retry cùng key → GET operation → webhook → succeeded.
- **Hai assertion về side effect:** retry không tạo refund trùng, event lặp không ghi refund hai lần.

### 18.2. Gợi ý một mẫu đầu vào

~~~http
POST /v1/refunds HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: refund-pay901-intent001
Content-Type: application/json

{
  "payment_id": "pay_901",
  "amount_minor_units": 100000,
  "currency": "VND"
}
~~~

Với mô hình bất đồng bộ, response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_refund_901
Content-Type: application/json

{
  "operation_id": "op_refund_901",
  "kind": "refund.create",
  "status": "queued",
  "payment_id": "pay_901"
}
~~~

Ở thời điểm này, **không được ghi “đã hoàn tiền thành công”**. Chỉ có thể nói yêu cầu hoàn tiền đã được tiếp nhận theo ranh giới của API. Kết quả cuối cần đến từ trạng thái operation/refund có thẩm quyền.

### 18.3. Gợi ý trường hợp lỗi nghiệp vụ

Giả sử payment chỉ còn **50.000 VND** có thể hoàn, nhưng caller yêu cầu **100.000 VND**:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/refund-limit-conflict",
  "title": "Refund exceeds remaining amount",
  "status": 409,
  "code": "REFUND_AMOUNT_EXCEEDS_REMAINING",
  "detail": "Số tiền yêu cầu vượt phần còn có thể hoàn."
}
~~~

Trong hợp đồng ví dụ, **409** thể hiện xung đột với trạng thái payment hiện tại; nếu hệ thống phân loại đây là lỗi validation, có thể chọn status khác với lý do rõ. Cần phân biệt **amount = 0** là input ngoài miền giá trị (422 theo policy) với **amount hợp lệ về kiểu nhưng vượt số tiền còn có thể hoàn** là xung đột trạng thái nghiệp vụ.

### 18.4. Hướng giải và tiêu chí chấm

Một bộ ví dụ đạt yêu cầu khi:

1. **Giữ đúng vai trò của 202:** request được nhận, nghiệp vụ chưa chắc đã hoàn tất.
2. **Sử dụng cùng Idempotency-Key** khi retry cùng ý định sau timeout, không tạo refund thứ hai.
3. **Phân biệt lỗi dữ liệu và trạng thái:** amount 0/thiếu field với amount vượt hạn mức.
4. **Không coi webhook 2xx là refund đã hoàn tất ở mọi hệ thống**; receiver xác minh, lưu bền và đối soát trạng thái.
5. **Không tạo side effect trùng** khi cùng event ID đến hai lần hoặc worker crash.
6. **Không làm lộ quyền/tiền của tenant khác** qua status, body lỗi hoặc operation lookup.
7. **Mọi JSON/HTTP example đúng cú pháp**, trừ input âm được đánh dấu là negative test.
8. **Một chuỗi ID xuyên suốt**: pay_901, op_refund_901, event và refund ID được liên kết đúng.

## 19. Tổng kết: ví dụ phải trả lời được cả “nếu thành công” và “nếu không”

Một bộ ví dụ API đủ hữu ích cần chứng minh:

- **Happy path:** request hợp lệ, response đầy đủ, trạng thái sau và URI/ID cần cho bước tiếp theo.
- **Error path:** status và mã lỗi có cấu trúc, điều kiện gây lỗi, hướng khôi phục và side effect không được phép.
- **Edge cases:** missing, null, empty, 0, min/max, enum mới, timestamp/Unicode, mảng rỗng, phân trang và tiền tệ.
- **Multi-step workflow:** các request liên kết với nhau bằng resource ID, ETag, Idempotency-Key, operation ID và sự kiện; phân biệt đã tiếp nhận với đã hoàn tất.
- **Tính tương thích:** schema và example phải khớp, API version được quản lý rõ, client cũ không bị phá âm thầm.
- **Bảo mật:** dữ liệu giả, token placeholder, kiểm tra tenant/quyền và không lộ thông tin nhạy cảm trong ví dụ lỗi.
- **Khả năng kiểm chứng:** bộ ví dụ được liên kết với contract tests và integration tests, bao gồm cả các trạng thái lỗi sau timeout, retry và crash.

**Nguyên tắc cốt lõi:** Một tài liệu API tốt không chỉ trả lời **“gửi gì để được 200/201?”** mà còn trả lời **“điều gì đã thực sự xảy ra, trường hợp biên được hiểu thế nào, khi có lỗi caller phải làm gì và bước tiếp theo dựa trên bằng chứng nào?”**. Viết rõ những ví dụ đó giúp các hệ thống tích hợp **đúng, an toàn và có khả năng phục hồi**, thay vì chỉ trao đổi được JSON ở điều kiện lý tưởng.
