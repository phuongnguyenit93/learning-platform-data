# Thay đổi status code, mã lỗi, thứ tự và cách phân trang

## 1. Một thay đổi “rất nhỏ” có thể phá vỡ cả luồng tích hợp

Một API đơn hàng ban đầu có hợp đồng:

```http
GET /v1/orders?limit=2&page=1 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id": "ORD-1001", "createdAt": "2026-11-27T09:00:00Z"},
    {"id": "ORD-1002", "createdAt": "2026-11-27T08:30:00Z"}
  ],
  "page": 1,
  "limit": 2,
  "total": 125
}
```

Đối tác đã viết một job: tăng `page` từ 1 đến khi `items` rỗng, xử lý theo thứ tự thời gian giảm dần và retry khi HTTP `5xx`. Một lần nâng cấp API sau đó đồng thời thay:

- Trả `204 No Content` thay cho `200 {"items":[]}` ở trang rỗng.
- Đổi lỗi hết quota từ `429 RATE_LIMIT_EXCEEDED` thành `403 QUOTA_EXCEEDED`.
- Không bảo đảm thứ tự mặc định nữa; dựa vào thứ tự scan của database.
- Thay `page` bằng `cursor`, nhưng vẫn giữ URL cũ và chỉ bỏ qua tham số `page`.

Mọi thay đổi có thể có lý do triển khai: tiết kiệm bytes, thống nhất lỗi, tối ưu index hoặc dùng keyset pagination. Tuy nhiên, **consumer hiện hữu có thể vỡ**: SDK gọi `response.json()` trên body rỗng, retry không đúng, xử lý trùng/mất orders, hoặc lặp mãi trang đầu.

Trong chương **Tiến hóa hợp đồng, phiên bản và khả năng tương thích** của module `INTEGRATION_API_FUNDAMENTALS`, chúng ta học cách xác định những cam kết thực sự của một API và cách thay đổi **HTTP status code, mã lỗi ứng dụng, thứ tự kết quả và cách phân trang** mà không vô tình thay đổi ý định của client. Chủ đề gắn với request-response, hợp đồng dữ liệu, bảo mật, độ tin cậy, hiệu năng và tích hợp giữa các hệ thống.

**Thông điệp chính:** **Tính tương thích không chỉ là JSON còn parse được.** Nếu consumer thay đổi quyết định nghiệp vụ, hướng retry, điều kiện kết thúc hoặc thứ tự xử lý do thay đổi contract, đó có thể là **breaking change** dù tên endpoint và schema hầu như không đổi.

## 2. Tương thích có nhiều lớp, không chỉ “cũ có gọi được không?”

Hãy phân tách các lớp sau:

| Lớp | Câu hỏi | Ví dụ thay đổi |
| --- | --- | --- |
| **Wire/protocol** | HTTP status, headers, media type, body có còn tuân thủ giao thức? | `200` → `204`; thêm `Retry-After`. |
| **Syntactic/schema** | Client có parse và validate response được? | `items` array → `data` object; xóa `total`. |
| **Semantic** | Cùng một field/status còn cùng ý nghĩa? | `total` đổi từ chính xác sang ước lượng; `succeeded` đổi ý nghĩa. |
| **Behavioral** | Client có còn thực hiện cùng công việc đúng không? | Thứ tự kết quả đổi; page numbers bị bỏ qua. |
| **Operational** | Retry, cache, rate limits, timeout, SLA có còn hợp lý? | `429` đổi thành `503`; cursor hết hạn nhanh hơn. |
| **Security/privacy** | Caller có còn được đúng quyền và mức thông tin? | `404` đổi thành `403` làm lộ resource tồn tại. |
| **Temporal/concurrency** | Hành vi trong lúc dữ liệu thay đổi có còn như cũ? | Offset pages có thể bị dịch bởi insert; token snapshot hết hạn. |

Một thay đổi có thể **compatible ở một lớp nhưng breaking ở lớp khác**. Thêm `nextCursor` vào body thường không gây lỗi JSON cho client tolerant, nhưng nếu provider đồng thời thay **quy tắc kết thúc trang** từ `items.length < limit` sang `nextCursor == null` thì job cũ vẫn có thể bỏ dữ liệu.

### 2.1. “Consumer-driven” nghĩa là phải biết clients dùng điều gì

Không phải mọi chi tiết response đều là cam kết:

- Nếu tài liệu nói `items` **không có thứ tự mặc định**, một client vô tình dựa vào thứ tự DB là đang dựa vào behavior không được hứa.
- Nếu tài liệu đã cam kết `createdAt desc, id desc`, việc thay mặc định thành `id asc` là **thay contract**, dù JSON schema không đổi.
- Nếu contract nói `error.code` là machine-readable stable identifier, việc đổi mã thành tên mới là breaking với clients có switch theo mã.
- Nếu `detail` được ghi rõ chỉ dành cho người đọc và có thể được bản địa hóa, client parse tiếng Anh trong `detail` là integration fragile; tuy nhiên, provider vẫn nên đánh giá ảnh hưởng thực tế và công bố thay đổi.

Phân biệt **cam kết chính thức** và **phụ thuộc thực tế đã được quan sát**. Một hệ thống vận hành lâu có thể có “de facto contracts” dù tài liệu cũ thiếu sót; nên đo logs, SDK, contract tests và phối hợp đối tác trước khi dỡ bỏ.

## 3. Phân loại thay đổi: an toàn, có điều kiện, breaking

| Thay đổi | Đánh giá ban đầu | Vì sao / điều kiện |
| --- | --- | --- |
| Thêm field optional `nextCursor`, vẫn giữ `page` | Thường tương thích | Nếu client bỏ qua unknown fields, không đổi điều kiện kết thúc. |
| Thêm một error code mới cho tình huống **mới** | Có điều kiện | Client phải có fallback cho mã không biết. |
| Sửa chính tả `detail` | Thường tương thích về máy | Trừ clients đang parse text hoặc UI phụ thuộc chính xác. |
| Đổi `404` thành `403` | Có thể breaking | Ảnh hưởng security, retry, hướng xử lý. |
| Đổi `200` body rỗng thành `204` | Thường breaking | Client chờ JSON body, cache/status branches khác. |
| Đổi `200` tạo kết quả ngay thành `202` job async | Breaking | Client phải theo dõi operation thay vì dùng result trực tiếp. |
| Đổi mã `INSUFFICIENT_STOCK` thành `OUT_OF_STOCK` | Breaking nếu code được cam kết | Clients switch theo code cũ mất branch. |
| Đổi default sort | Thường breaking | Client đọc trang/merge theo thứ tự giả định. |
| Thêm sort tie-breaker duy nhất nhưng **giữ thứ tự đã cam kết** | Thường an toàn về ý nghĩa | Chỉ khi hợp đồng cũ không hứa thứ tự ties khác; phải test cursor. |
| Tăng max page size | Có điều kiện | Có thể tăng tải, thay numeric/cost limits của clients. |
| Giảm max page size hoặc đổi default limit | Có thể breaking | Client có thể thiếu dữ liệu hoặc tạo thêm requests. |
| Thay `page` bằng `cursor` và bỏ `page` | Breaking | Client không thể tiếp tục giao thức cũ. |
| Cho phép cursor mới **song song** với page cũ | Thường chuyển đổi an toàn hơn | Hai chế độ phải có semantics rõ, không trộn token. |
| Xóa `total`, đổi exact sang estimated | Thường breaking | UI, pagination loop và báo cáo cần semantics của count. |

Đừng biến bảng này thành luật máy móc “additive luôn an toàn”. Thêm field có thể phá SDK deserializer strict, tăng payload lớn, làm lộ dữ liệu hoặc tạo xung đột với tên field extensions của client. Hãy kiểm bằng **contract đã cam kết + consumer behavior + hệ thống thực tế**.

## 4. HTTP status code là một phần của hợp đồng hành vi

HTTP status không chỉ để hiển thị màu xanh/đỏ. Nó ảnh hưởng:

- **Parser**: có body JSON hay không, ví dụ `204` không có content.
- **Retry**: `429`/`503` có thể đợi và thử lại, `400` thường cần sửa input.
- **Cache**: một số statuses có thể cache trong điều kiện HTTP; `304` liên quan revalidation.
- **Redirects**: `301`/`302`/`307`/`308` khác nhau về semantics của method.
- **Monitor/SDK**: library có thể ném exception với non-2xx, hoặc nhánh riêng `404`/`409`/`412`.
- **Bảo mật**: `403` so với `404` có thể tiết lộ tồn tại resource.
- **Nghiệp vụ**: `202` là “đã chấp nhận xử lý”, không phải đã hoàn tất business effect.

### 4.1. Đừng chia status thành “2xx tốt, 4xx lỗi client, 5xx server” rồi dừng

Mô hình lớp mã giúp định hướng, nhưng **ngữ nghĩa cụ thể** mới quyết định hành vi đúng:

| Status | Ý nghĩa ví dụ | Phản ứng của consumer |
| --- | --- | --- |
| `200 OK` | Request thành công với representation. | Parse body theo `Content-Type`/schema. |
| `201 Created` | Resource được tạo. | Kiểm `Location`/resource ID và state cụ thể. |
| `202 Accepted` | Request được nhận để xử lý, chưa hoàn tất. | Theo dõi operation, không kết luận business success. |
| `204 No Content` | Thành công, không có response content. | Không gọi `response.json()` trên body trống. |
| `206 Partial Content` | HTTP range response hợp lệ. | Ghép bytes đúng `Content-Range`/validator. |
| `304 Not Modified` | Conditional request/cache validation. | Dùng cached representation đúng variant; không parse JSON body. |
| `400 Bad Request` | Request không parse/không hợp lệ theo contract. | Sửa request; không retry mù. |
| `401 Unauthorized` | Thiếu credential xác thực hợp lệ. | Thực hiện auth flow được phép, không tự lặp vô hạn. |
| `403 Forbidden` | Caller không được phép. | Không cố tăng quyền bằng thay ID/token vô cớ. |
| `404 Not Found` | Target không tồn tại hoặc không được tiết lộ theo policy. | Xem lại resource/reference; chú ý privacy. |
| `409 Conflict` | Xung đột trạng thái hiện tại/resource. | Lấy state mới, giải quyết xung đột nghiệp vụ. |
| `412 Precondition Failed` | HTTP precondition như `If-Match` không thỏa. | Re-fetch validator, xem thay đổi trước khi cập nhật. |
| `422 Unprocessable Content` | Content đúng syntax nhưng sai semantic theo API. | Sửa business fields. |
| `428 Precondition Required` | API yêu cầu precondition nhưng client thiếu. | Bổ sung conditional header theo contract. |
| `429 Too Many Requests` | Caller vượt rate/quota. | Delay theo `Retry-After` nếu có; retry budget. |
| `503 Service Unavailable` | Dịch vụ tạm không sẵn sàng/overload. | Backoff và idempotency, tránh retry storm. |
| `504 Gateway Timeout` | Gateway không nhận phản hồi upstream kịp thời. | Với POST, trạng thái commit có thể chưa rõ. |

Status chỉ là **tầng đầu**. Một `409` có thể do duplicate business reference, state conflict, idempotency key reuse hay operation đang xử lý. Client thường cần error code/Problem Details để phân biệt.

## 5. Thay đổi nhóm 2xx: `200`, `201`, `202` và `204`

### 5.1. `200` → `204` khi collection rỗng

Hợp đồng ban đầu:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[],"nextCursor":null}
```

Muốn tối ưu vài bytes, provider đổi thành:

```http
HTTP/1.1 204 No Content
```

Thay đổi này thường là **breaking** nếu client luôn parse `items`, dùng `nextCursor` để dừng hoặc SDK trả kiểu `Page<Order>`. `204` không chứa content và không thể “ngầm” mang JSON array rỗng. Một hệ thống có thể chọn `204` ngay từ đầu cho một operation không cần body, nhưng **thay đổi semantics sau khi consumers triển khai phải được quản trị**.

**Cách ít rủi ro:** Giữ `200 {"items":[], "nextCursor":null}` cho paged collection theo contract cũ; chỉ dùng `204` cho operation mới/phiên bản mới khi đã có consumer support và lý do rõ.

### 5.2. `200` đồng bộ → `202` bất đồng bộ

Ban đầu:

```http
POST /v1/report-exports HTTP/1.1
Content-Type: application/json

{"period":"2026-11"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"downloadUrl":"/v1/reports/R-42"}
```

Phiên bản tối ưu sau:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-42
Content-Type: application/json

{"operationId":"OP-42","status":"queued"}
```

Client cũ chờ `downloadUrl` để tải ngay sẽ lỗi. Đây không chỉ là thay response schema mà còn **thay cam kết hoàn tất**. Có thể hỗ trợ hai operation paths (`/reports:sync` và `/report-exports`) hoặc API versions để migrate, nhưng phải có giới hạn công suất phù hợp, không duy trì sync handler quá tải vô thời hạn.

### 5.3. `200`/`201` không nói mọi business workflow đã hoàn thành

`201 Created` xác nhận **một resource đã được tạo**, chẳng hạn job resource với `status:"queued"`. Nó không có nghĩa báo cáo đã hoàn tất. Nếu API đổi `202` thành `201` do thay mô hình task thành resource, hãy kiểm consumer hiểu **thành công của resource nào** và hậu điều kiện nào đã đạt.

### 5.4. `206` không phải status chuẩn cho một trang JSON thông thường

`206 Partial Content` gắn với HTTP range semantics (`Range`, `Content-Range`), không tự nhiên đồng nghĩa “đây là page 2 trong collection”. Một response:

```http
GET /v1/orders?limit=50&cursor=abc HTTP/1.1
```

thường trả `200` cùng page metadata/cursor. Đổi sang `206` chỉ vì “chưa trả hết tất cả orders” có thể phá clients, caches và range-aware intermediaries, đồng thời không triển khai semantics byte ranges. **Phân trang ở tầng ứng dụng khác với HTTP Partial Content**.

## 6. Thay đổi `404`, `403` và biểu diễn tập kết quả rỗng

Một collection query trả không có phần tử thường là một **kết quả hợp lệ**:

```http
GET /v1/orders?status=cancelled HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[],"nextCursor":null}
```

Nó khác với:

```http
GET /v1/orders/ORD-DOES-NOT-EXIST HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type":"https://api.shop.example/problems/order-not-found",
  "title":"Không tìm thấy đơn hàng",
  "status":404,
  "code":"ORDER_NOT_FOUND"
}
```

**Đổi `200 []` thành `404` khi query không có matches** làm consumer nhầm giữa “không có kết quả” và “endpoint/resource không tồn tại hoặc không được tiết lộ”. Điều đó có thể khiến UI thông báo lỗi, SDK bỏ response và retry/alert sai.

### 6.1. `403` ↔ `404` có ranh giới bảo mật

Provider có thể trả `404` thay cho một `403` cụ thể để **không tiết lộ resource tồn tại**, đặc biệt với ID thuộc tenant khác. Nhưng nếu trước đây `404` không tiết lộ, đổi sang `403` với body `"You cannot access order ORD-42"` có thể làm lộ trạng thái/resource của người khác. Hợp đồng cần định nghĩa error policy theo authorization context.

### 6.2. `410 Gone` và xóa dữ liệu có chủ đích

`410 Gone` có thể phù hợp khi server **biết** tài nguyên đã không còn và muốn công bố điều đó. Không mặc định mọi `404` trên dữ liệu bị xóa phải đổi thành `410`: lý do xóa, retention và bảo mật có thể khiến provider không muốn khẳng định sự tồn tại trước đây.

## 7. Thay đổi lỗi trạng thái: `400`, `422`, `409`, `412`, `428`

Một API từng trả `400 INVALID_UPDATE` cho mọi update sai. Sau đó tách thành:

| Trường hợp | Mã phù hợp thường cân nhắc | Tại sao |
| --- | --- | --- |
| JSON không parse được | `400` | Syntax lỗi. |
| `quantity` âm hoặc currency không hỗ trợ | `422` hoặc `400` theo contract | Semantic validation. |
| Đơn đã `delivered` mà muốn `cancel` | `409` | Business state conflict. |
| `If-Match` cũ | `412` | HTTP precondition thất bại. |
| API yêu cầu `If-Match` nhưng client không gửi | `428` | Thiếu precondition được yêu cầu. |
| Cùng idempotency key nhưng payload khác | `409` theo contract | Logical operation conflict, không phải retry hợp lệ. |

Việc tách mã có thể **hợp lý hơn về ngữ nghĩa**, nhưng nếu client cũ dựa trên status `400` để hiển thị validation errors và coi `409` là retryable, behavior có thể đổi sai. Cần giữ error code cũ tương thích khi có thể, hỗ trợ enum mới ở SDK, hoặc version hóa behavior.

### 7.1. Không coi `409` là “retry luôn”

`409 INSUFFICIENT_STOCK` không tự hết sau 100 ms. `409 OPERATION_IN_PROGRESS` có thể cần đợi/check operation. Cả hai cùng status nhưng client hành động khác nhau. Vì vậy **status + type/code + documented recovery** nên đồng bộ; chỉ đổi một trong ba mà không cập nhật phần còn lại là thiếu contract.

### 7.2. `412` không tự nói request đã từng thành công

Nếu `If-Match` không khớp, server thường không thực hiện update được bảo vệ bởi precondition. Nhưng client vẫn phải kiểm response thực tế, vì lỗi mạng trước response có thể tạo tình huống mơ hồ khác. Không tự thay ETag cũ bằng một chuỗi đoán để ép ghi đè.

### 7.3. Default validation semantics cũng là hợp đồng

Một hệ API đổi yêu cầu từ `200` cho payload thiếu field (server tự đặt default) sang `422` bắt buộc field là **thay đổi precondition**, không thể coi là “chỉ sửa status”. Việc nới/làm chặt validation phải được đánh giá riêng với thay đổi cách map status.

## 8. `429`, `503`, timeout và thay đổi hướng retry

Giả sử API ban đầu trả:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/problem+json

{
  "type":"https://api.shop.example/problems/rate-limit",
  "status":429,
  "code":"RATE_LIMIT_EXCEEDED"
}
```

Sau nâng cấp gateway, cùng tình huống thành `503 Service Unavailable`, không có `Retry-After`. Một middleware client chỉ retry `5xx` sẽ đột nhiên **tạo nhiều attempts hơn**, còn client vốn đợi theo quota hết hạn lại mất tín hiệu.

### 8.1. Khác nguồn lỗi

- **`429`:** caller vượt giới hạn được áp theo scope/quota; không có nghĩa service tổng thể bị hỏng.
- **`503`:** service tạm thời không thể đáp ứng vì tải/bảo trì, ngay cả khi caller còn quota.
- **`504` hoặc network timeout:** không chứng minh business operation đã thất bại hay chưa commit.

Đổi status phải xuất phát từ **nguyên nhân thực và semantics được công bố**, không chỉ vì muốn retry middleware đi theo nhánh khác.

### 8.2. Với POST có side effect

Nếu client mất response sau `POST /payments`, server có thể đã commit payment. Việc đổi error status hay thêm `retryable:true` vào body không tạo ra idempotency. Cần **operation ID**, cùng `Idempotency-Key` theo scope/TTL/payload, khả năng đối soát và retry budget. Một bản nâng cấp API chuyển 503 sang 429 không được làm client tự đổi key mỗi lần thử.

### 8.3. Retry-After là tín hiệu không phải reservation

`Retry-After` có thể là **delay-seconds** hoặc **HTTP-date** theo RFC 9110; không phải lời hứa chắc chắn sau mốc đó request sẽ thành công. Nếu đổi cách phát header, hãy cập nhật SDK, test parser, clock-skew behavior và backoff có jitter, không tạo thundering herd.

## 9. Error contract: từ thông báo tiếng người sang mã máy ổn định

Một lỗi có cấu trúc kiểu **Problem Details (RFC 9457)**:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-77aa

{
  "type": "https://api.shop.example/problems/order-state-conflict",
  "title": "Không thể thay đổi đơn hàng ở trạng thái hiện tại",
  "status": 409,
  "detail": "Đơn hàng không thể bị hủy sau khi giao.",
  "code": "ORDER_STATE_CONFLICT",
  "operation": "cancel_order"
}
```

Trong đó:

- `type` nhận diện loại lỗi, có thể là machine-readable discriminator nếu hợp đồng cam kết ổn định.
- `title` là mô tả ngắn cho người đọc; **không** nên dùng làm khóa logic.
- `status` phản chiếu HTTP status; nên nhất quán với status thật.
- `detail` diễn giải một occurrence cụ thể, có thể thay đổi/được địa phương hóa.
- `code` và `operation` là **extensions do API tự định nghĩa**, không phải members bắt buộc trong RFC 9457.
- `X-Request-ID` là convention chẩn đoán, không được dùng làm quyền truy cập.

### 9.1. Lý do không switch theo chuỗi thông điệp

```typescript
// Anti-pattern: phụ thuộc nội dung người đọc.
if (problem.detail === "Order is already delivered") {
  showCannotCancel();
}
```

Khi đổi ngôn ngữ hoặc biên tập câu văn, nhánh client ngừng hoạt động. Dùng `type` hoặc `code` đã cam kết, kết hợp HTTP status:

```typescript
if (response.status === 409 &&
    problem.code === "ORDER_STATE_CONFLICT") {
  showCannotCancel();
}
```

### 9.2. Không coi code là bí mật hoặc dữ liệu nội bộ

Mã lỗi phải **ổn định và có ý nghĩa công khai**, nhưng không nên chứa DB table name, WAF rule ID, access token, tenant khác hoặc logic chống abuse nhạy cảm. Có thể giữ chi tiết debug riêng trong logs/traces được phân quyền, dùng correlation ID đã lọc để đội hỗ trợ điều tra.

## 10. Khi thay đổi hoặc chia tách error codes

Một contract cũ có code `ORDER_INVALID`. Sau đó đội phát triển muốn tách:

```text
ORDER_NOT_CANCELLABLE
ORDER_ALREADY_SHIPPED
ORDER_VERSION_CONFLICT
ORDER_BLOCKED_BY_PAYMENT
```

Những codes mới có thể hữu ích cho client biết cách phục hồi, nhưng **không tự tương thích** nếu client cũ chỉ biết `ORDER_INVALID` và xử lý unknown codes thành lỗi chương trình.

### 10.1. Ba chiến lược chuyển đổi

| Chiến lược | Cách làm | Lợi ích | Rủi ro |
| --- | --- | --- | --- |
| **Giữ mã cũ, thêm field chi tiết optional** | `code:"ORDER_INVALID"`, `reason:"ALREADY_SHIPPED"` | Ít phá client switch theo `code`. | Client mới phải xét hai cấp; taxonomy có thể lộn xộn. |
| **Dùng type/code mới trên phiên bản API mới** | `/v2` hoặc media type/contract version riêng. | Ranh giới hành vi rõ, có thể tách semantics. | Cần duy trì hai contract, migration và telemetry. |
| **Chuyển đổi có giai đoạn** | Thêm support/fallback trong SDK, thông báo rồi mới thay code sau window. | Giảm rủi ro consumer; đo adoption. | Nếu clients không upgrade kịp, vẫn breaking khi cutover. |

Không có một chiến lược đúng cho mọi hệ thống; cần cân nhắc mức độ kiểm soát consumer, nhịp release, bảo mật và nhu cầu buộc nâng cấp.

### 10.2. Stable code có nghĩa ổn định về *nghĩa*

Giữ `ORDER_INVALID` nhưng đổi từ “không được hủy” sang “user chưa xác thực” không phải compatible chỉ vì string không đổi. Cùng một code phải gắn với một **nhóm điều kiện và hướng phục hồi đã công bố**. Nếu semantics thay thật, nên tạo code khác và deprecate code cũ có kế hoạch.

### 10.3. Không thay mọi exception bằng một mã chung

`INTERNAL_ERROR` cho tất cả trường hợp khiến client không thể phân biệt lỗi có thể sửa, conflict, quota và server failure. Ngược lại, bùng nổ hàng nghìn codes nội bộ không cần thiết cũng gây coupling. Thiết kế **taxonomy vừa đủ**: code ổn định ở boundary, category rõ, diagnostics chi tiết nằm bên trong.

## 11. Thứ tự collection là một phần của hợp đồng

Giả sử `GET /v1/orders` trước đây luôn trả **đơn mới nhất trước**, vì query hiện tại có `ORDER BY created_at DESC`. Sau khi thêm index mới, database chọn execution plan khác và kết quả ra theo `id ASC`. Nếu tài liệu không công bố sort, đây có thể là behavior ngoài hợp đồng, nhưng khách hàng vẫn có thể bị tác động thực tế.

### 11.1. Ba cách định nghĩa thứ tự

| Cách | Ví dụ | Khi nào thích hợp? |
| --- | --- | --- |
| **Không cam kết thứ tự** | `items` là một tập không có ordering guarantee. | Consumer chỉ xử lý từng ID độc lập; không dùng “phần tử đầu”. |
| **Thứ tự mặc định có cam kết** | `createdAt desc, id desc` khi thiếu `sort`. | UI, đồng bộ thời gian, phân trang cần tính ổn định. |
| **Thứ tự do consumer chọn** | `sort=createdAt:desc,id:desc`. | API hỗ trợ nhiều mục đích và có thể tối ưu truy vấn rõ. |

Nếu API thật sự không cam kết thứ tự, phải **nói rõ**; không dùng câu “sắp xếp tùy DB” như một bảo đảm cho pagination. Với một collection phân trang, provider cần chọn một quy tắc **tái lập được** để khách không gặp các trang chồng chéo bất thường ngay cả khi database không đổi.

### 11.2. Thêm trường vào query không tự giải quyết order

Một filter như `status=paid` chỉ giới hạn tập kết quả; nó **không tự định nghĩa thứ tự**. Một SQL query thiếu `ORDER BY` không có thứ tự được bảo đảm, ngay cả khi kết quả ở môi trường thử nghiệm thường “tình cờ” tăng theo primary key.

### 11.3. Đổi default sort là thay đổi semantics

API từng mặc định `createdAt DESC` rồi đổi thành `updatedAt DESC`. Đối tác đồng bộ theo “các đơn mới nhất” có thể bắt đầu thấy một đơn cũ vừa sửa xuất hiện lên đầu, khiến các đơn khác dịch trang. Nếu business intent muốn theo dõi thay đổi, có thể thiết kế **change feed** hoặc sort theo update version riêng, nhưng không nên thay lặng lẽ ý nghĩa của endpoint “orders by creation time”.

## 12. Stable sorting cần tie-breaker và khóa sắp xếp xác định

Một ordering chỉ dùng `createdAt DESC` có thể có nhiều records cùng timestamp:

| ID | createdAt |
| --- | --- |
| `ORD-105` | `2026-11-27T09:00:00Z` |
| `ORD-103` | `2026-11-27T09:00:00Z` |
| `ORD-104` | `2026-11-27T09:00:00Z` |

Database được phép trả ba rows có timestamp bằng nhau theo các thứ tự khác nhau giữa các queries nếu chỉ `ORDER BY created_at DESC`.

Hãy tạo **total order** bằng tie-breaker xác định, thường là khóa duy nhất:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :trusted_tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

Nếu sort key `createdAt` trùng, `id` quyết định vị trí. Tuy vậy:

- `id` phải có thứ tự so sánh **ổn định và xác định** trong storage/collation.
- Không mặc định ID dạng chuỗi `ORD-10` luôn lớn hơn `ORD-9` theo numeric order; lexical order có thể khác. Nếu cần numeric semantics, dùng sortable key hoặc column phù hợp.
- Nếu business key có thể thay đổi, không nên dùng nó làm tie-breaker của cursor đang lưu dài hạn.
- Tie-breaker bảo đảm **thứ tự xác định cho cùng tập dữ liệu**, không tự bảo đảm snapshot consistency khi dữ liệu liên tục insert/delete/update.

### 12.1. Thay đổi tie-breaker cũng có thể ảnh hưởng client

Nếu API từng công bố `createdAt desc, externalOrderId asc`, chuyển sang `createdAt desc, id desc` dù cùng timestamp có thể làm đổi thứ tự và nội dung page boundaries. Nên coi là thay đổi contract và quản lý cursor/compatibility. Nếu trước đây chỉ cam kết `createdAt desc` và **ties không có thứ tự cố định**, thêm tie-breaker thường là cải thiện an toàn, nhưng vẫn cần đo đối tác đang dựa vào behavior nào.

## 13. Contract của `sort`: cú pháp, khóa hợp lệ và hướng sắp xếp

Ví dụ endpoint:

```http
GET /v1/orders?sort=createdAt:desc,id:desc&limit=50 HTTP/1.1
Authorization: Bearer <access-token>
```

Tài liệu cần nêu:

| Quy tắc | Ví dụ được cam kết |
| --- | --- |
| **Tên tham số** | `sort` là chuỗi gồm danh sách field:direction ngăn bởi dấu phẩy. |
| **Fields cho phép** | `createdAt`, `updatedAt`, `totalMinor`; `id` có thể luôn là tie-breaker do server thêm. |
| **Directions** | `asc` hoặc `desc`, có/không phân biệt hoa thường theo contract. |
| **Default** | Khi thiếu `sort`: `createdAt:desc,id:desc`. |
| **Ưu tiên nhiều field** | So sánh field đầu trước, ties dùng field tiếp theo. |
| **Null ordering** | `NULLS LAST` cho cả hướng nếu server hỗ trợ và đã công bố. |
| **Data types** | Tiền là numeric, thời gian là instant, ID là opaque với ordering cụ thể. |
| **Invalid sort** | `400` hoặc `422` kèm `INVALID_SORT`; không âm thầm bỏ field. |
| **Cursor binding** | Cursor chỉ hợp lệ với cùng filter, sort, tenant và page-policy tương ứng. |

Đừng dùng trực tiếp `sort` từ request để nối vào SQL identifier tự do. Field và direction phải được **map từ allowlist** để phòng injection; phân quyền theo field cũng ảnh hưởng field được sắp xếp. Không cho user sort theo cột bí mật (ví dụ internal risk score) nếu kết quả có thể làm lộ giá trị qua thứ tự.

### 13.1. Sort theo giá trị tính toán

Thêm `sort=relevance`, `sort=distance` hoặc `sort=stockAvailable` có thể tốn CPU/DB và làm trang thay đổi nhanh. Hợp đồng cần nêu semantics, precision, nulls, secondary key, rate/cost limits và **khả năng hỗ trợ cursor**. Không hứa keyset pagination cho một sort không ổn định mà không có version/checkpoint phù hợp.

### 13.2. Locale, collation và case sensitivity

Một danh sách khách hàng sắp xếp theo `name` có thể đổi vị trí khi nâng cấp Unicode/ICU, cấu hình collation hoặc locale:

```text
name ASC theo collation tiếng Việt
name ASC theo binary code-point
name ASC theo case-insensitive collation
```

Các kết quả không luôn giống nhau. Nếu order theo tên là cam kết tương thích, hãy mô tả collation/locale/version khi cần, hoặc chỉ cam kết business order không phụ thuộc cấu hình hệ thống. **Đừng dùng normalized display name làm ID bất biến**; hai tên có thể trùng sau normalize.

## 14. Sort theo thời gian, null và độ chính xác

Với timestamp, cần phân biệt:

- `createdAt`: thời điểm tài nguyên được tạo theo server.
- `updatedAt`: thời điểm thay đổi cuối, có thể được cập nhật liên tục.
- `eventOccurredAt`: thời điểm sự kiện bên ngoài khai báo, có thể trễ/lệch giờ.
- `ingestedAt`: thời điểm service nhận sự kiện.

### 14.1. Sort theo time instant, không sort string tùy tiện

```text
2026-11-27T10:00:00+07:00
2026-11-27T03:00:00Z
```

Hai chuỗi biểu diễn **cùng một instant**. Nếu API sort theo timestamp, contract nên định nghĩa so sánh theo instant chuẩn hóa, không dùng lexical comparison của các chuỗi có offsets khác nhau. Nếu sort theo local wall time vì business requirement, phải định nghĩa timezone và ambiguity lúc DST.

### 14.2. Null ordering và field không có

Nếu `shippedAt` chưa có, đặt `NULLS FIRST` hay `NULLS LAST` có thể khiến một order chuyển từ trang cuối lên trang đầu khi được ship. Việc thay chính sách null ordering từ `nulls last` sang `nulls first` có thể làm thay đổi dữ liệu mỗi page, dù chỉ là đổi default. Nhất quán giữa SQL, cursor encoding và client behavior.

### 14.3. Precision

Nếu API từng dùng seconds rồi tăng precision lên milliseconds, nhiều orders trước đây có cùng timestamp nay có thứ tự khác. Đây có thể là thay đổi **chính đáng nhưng ảnh hưởng tie-breakers và cursor**, nhất là nếu client lưu checkpoint timestamp không có ID. Khi đổi precision/format, cần kế hoạch tương thích và test các records ở ranh giới thời gian.

## 15. Offset/page pagination: đơn giản nhưng có giới hạn

Một API có thể dùng:

```http
GET /v1/orders?page=3&limit=50&sort=createdAt:desc,id:desc HTTP/1.1
Authorization: Bearer <access-token>
```

Nếu `page` bắt đầu từ 1, offset của page 3 là:

```text
offset = (page - 1) × limit = (3 - 1) × 50 = 100
```

Ví dụ SQL:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :trusted_tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

### 15.1. Contract phải nêu rõ

- `page` bắt đầu **0 hay 1**; `offset` là record count, không phải page number.
- `limit` mặc định, tối thiểu/tối đa, điều gì xảy ra khi vượt max (reject hay clamp).
- Default sort và tie-breaker.
- Semantics của `total`: exact, approximate, hay snapshot count?
- Trang cuối, page rỗng, offset vượt dữ liệu, trang sau xóa dữ liệu.
- Filters, tenant scope, authorization và invalid parameters.
- Quy tắc nhất quán khi collection thay đổi giữa các requests.

### 15.2. Offset sâu có thể tốn chi phí

Với một số database/index plans, `OFFSET 1000000` buộc engine bỏ qua rất nhiều records trước khi trả page nhỏ. Mức tốn cụ thể phụ thuộc query planner, indexes, filters và storage. Không hứa latency ổn định cho page sâu nếu chưa benchmark.

### 15.3. Nguy cơ dữ liệu đổi giữa các trang

Client đọc page 1 theo newest-first:

```text
Page 1 (limit=3): [A, B, C]
Page 2 dự kiến:   [D, E, F]
```

Trước page 2, một order mới `X` được insert lên đầu:

```text
Danh sách mới: [X, A, B, C, D, E, F]
Page 2 offset=3: [C, D, E]    // C bị lặp
```

Nếu một phần tử ở đầu bị xóa, client có thể **bỏ sót** phần tử từng đứng ở đầu trang kế. Đây là **hệ quả của mutable collection + offset**, không phải bug SQL đơn thuần.

## 16. Cursor/keyset pagination: chuyển điểm tiếp tục từ số trang sang vị trí

Với sort `createdAt DESC, id DESC`, cursor có thể biểu diễn khóa của phần tử cuối đã trả:

```http
GET /v1/orders?limit=3&sort=createdAt:desc,id:desc HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ORD-108","createdAt":"2026-11-27T09:15:00Z"},
    {"id":"ORD-107","createdAt":"2026-11-27T09:10:00Z"},
    {"id":"ORD-106","createdAt":"2026-11-27T09:10:00Z"}
  ],
  "pageInfo": {
    "hasNextPage": true,
    "nextCursor": "opaque-cursor-example"
  }
}
```

Trang tiếp:

```http
GET /v1/orders?limit=3&sort=createdAt:desc,id:desc&cursor=opaque-cursor-example HTTP/1.1
Authorization: Bearer <access-token>
```

Cursor là một **continuation token**: server định nghĩa nơi bắt đầu, thuật toán tie-breaker, filter/scope và thời hạn hiệu lực. Consumer không nên tự sửa hoặc đoán token từ `id` nếu contract bảo nó opaque.

### 16.1. Keyset SQL minh họa

Nếu timestamp và ID cùng sort giảm dần:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND (
    created_at < :cursor_created_at
    OR (
      created_at = :cursor_created_at
      AND id < :cursor_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

Điều kiện này cần **cùng collation, kiểu timestamp, null policy và sort semantics** giữa phần tạo cursor và query kế tiếp. Đây là mẫu cho **một ordering cụ thể**, không thể copy nguyên khi sort theo `amount ASC` hoặc nhiều fields khác.

`:limit_plus_one` thường là `limit+1` để server biết còn phần tử sau page và trả đúng `hasNextPage`; không nên tiết lộ phần tử dư hoặc tính sai khi áp quyền/filter.

### 16.2. Cursor không phải phép thuật snapshot

Keyset có thể giảm rủi ro duplicate khi có record mới được insert phía trước cursor và thường hiệu quả hơn offset sâu trên index phù hợp. Nhưng **không tự bảo đảm mọi bản ghi được nhìn đúng một lần** nếu sort keys bị sửa, records bị xóa hay dữ liệu được tạo ở vị trí trước cursor.

Muốn quét tập dữ liệu bất biến theo một mốc, cần snapshot/as-of version, change feed hoặc một consistency protocol riêng.

## 17. Đổi từ page/offset sang cursor: breaking ở đâu?

| Khía cạnh | API cũ | API cursor | Điều phải giữ/chuyển |
| --- | --- | --- | --- |
| Request | `page=4&limit=50` | `cursor=...&limit=50` | Old clients phải có con đường tiếp tục. |
| Position | Số trang/offset. | Opaque token theo order/filter. | Không âm thầm bỏ `page`. |
| Sort | Có thể default theo createdAt. | Thường cần stable total order. | Định nghĩa tie-breaker và defaults. |
| Response | `items,page,total`. | `items,pageInfo.nextCursor`. | SDK cần đọc đúng schema và điều kiện kết thúc. |
| Deep navigation | Nhảy trực tiếp tới page 100 nếu hỗ trợ. | Thường đi tiếp tuần tự từ cursor. | UI “đi đến trang N” có thể cần thiết kế khác. |
| Consistency | Có thể bị dịch khi insert/delete. | Giảm một số dịch chuyển nhưng vẫn có biến động. | Tài liệu hóa snapshot guarantees. |
| Retention | Offset không cần token version. | Cursor có thể expire. | TTL, error code và recovery. |
| Count | Thường trả `total`. | Có thể không có total exact. | UI và consumer phải thay. |

### 17.1. Anti-pattern: nhận tham số cũ rồi lặng lẽ bỏ qua

```http
GET /v1/orders?page=20&limit=50 HTTP/1.1
```

Server mới bỏ qua `page` và luôn trả page 1. Client vòng lặp có thể nhận cùng 50 orders vô hạn, tạo xử lý trùng và tiêu quota. **Đừng đổi semantics tham số cũ mà không thông báo**; nếu không hỗ trợ, trả lỗi có cấu trúc hoặc duy trì handler v1 đúng như đã hứa.

### 17.2. Hai lựa chọn migrate

**Lựa chọn A — Hỗ trợ song song trên cùng phiên bản:**

```text
GET /v1/orders?page=3&limit=50        → page/offset legacy
GET /v1/orders?cursor=abc&limit=50     → keyset cursor
GET /v1/orders?page=3&cursor=abc       → 400 INVALID_PAGINATION_MODE
```

Yêu cầu semantics rõ khi thiếu cả hai, quy tắc sort và response schema cho mỗi mode. Không kết hợp im lặng `page` và `cursor` làm một vị trí không thể giải thích.

**Lựa chọn B — Phiên bản endpoint mới:**

```text
GET /v1/orders?page=3&limit=50        → giữ legacy contract
GET /v2/orders?cursor=abc&limit=50     → cursor-first contract
```

Rõ ràng hơn khi response và semantics thay mạnh, nhưng có chi phí duy trì, migration và policy khác nhau trong thời gian overlap.

### 17.3. Không thể tùy tiện “đổi offset thành cursor” trên client

Muốn nhảy tới page 100 theo cursor, client thường không thể suy cursor từ số 100 mà phải đi qua các pages, hoặc cần endpoint hỗ trợ “seek”/index riêng. Không bán migration như “chỉ thay tên query parameter”.

## 18. Cursor opaque: binding, expiry, encoding và bảo mật

Một continuation token có thể bao gồm **thông tin nội bộ**:

```json
{
  "sort": ["createdAt:desc", "id:desc"],
  "lastCreatedAt": "2026-11-27T09:10:00Z",
  "lastId": "ORD-106",
  "filterHash": "digest-of-canonical-filter",
  "tenantScope": "tenant-internal-key",
  "snapshot": "snapshot-or-watermark",
  "issuedAt": "2026-11-27T09:15:00Z",
  "expiresAt": "2026-11-27T10:15:00Z",
  "version": 2
}
```

**Đây là bản minh họa nội dung logic, không phải token nên trả nguyên văn.** Cursor public nên opaque, không chứa PII/secret khi decode. Base64 chỉ là **encoding**, không phải encryption hoặc xác thực. Nếu token chứa dữ liệu nhạy cảm, cần mã hóa thích hợp hoặc giữ state server-side; nếu client có thể sửa token, cần HMAC/signature hoặc validation có thẩm quyền tùy threat model.

### 18.1. Những gì cursor nên được ràng buộc

1. **Identity/tenant scope** từ authentication, không tin `tenantId` do caller tự khai.
2. **Resource/endpoint**: cursor của `/orders` không tự dùng được cho `/customers`.
3. **Filter/query semantics**: `status=paid` khác `status=cancelled`.
4. **Sort field/direction/collation**: cursor `createdAt desc` không dùng cho `amount asc`.
5. **Page-size policy** khi contract yêu cầu limit cố định (hoặc cho đổi có quy tắc).
6. **Snapshot/watermark**, nếu API cam kết snapshot.
7. **Version/TTL/key rotation** để provider có thể nâng thuật toán an toàn.

### 18.2. Sửa cursor không phải quyền mở rộng tập dữ liệu

Nếu token chứa `tenantId` ở dạng Base64 chưa ký, attacker có thể đổi sang tenant khác. Backend **luôn** phải ràng buộc query/authorization với principal tin cậy, không chỉ xác minh rằng token parse được. HMAC làm token khó giả mạo nhưng **không thay authorization**.

### 18.3. Cursor expired/invalid là lỗi có semantics

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type":"https://api.shop.example/problems/invalid-cursor",
  "title":"Cursor không hợp lệ",
  "status":400,
  "code":"INVALID_CURSOR"
}
```

Với token hết hạn, API có thể dùng một `code:"CURSOR_EXPIRED"` riêng và status theo contract (ví dụ `400` hoặc `410` nếu mô hình tài nguyên/expiry phù hợp). **Không có HTTP status bắt buộc chung cho mọi cursor hết hạn.** Quan trọng là client có hướng hồi phục: bắt đầu lại scan, lấy snapshot mới hoặc đối soát checkpoint mà không bỏ/multiplicate business effects.

### 18.4. Token có thể là dữ liệu nhạy cảm

Không log nguyên văn cursor nếu nó chứa thông tin định vị/filters/tenant state. URL query strings có thể lọt vào access logs, analytics, browser history và referrer. Cân nhắc TTL, encoding/mã hóa, redaction và `Referrer-Policy` phù hợp; đừng đưa access token vào cursor hoặc dùng cursor như credential thay auth.

## 19. Pagination dưới biến động dữ liệu: duplicate, missing và điểm kiểm chứng

Ba tình huống khác nhau:

### 19.1. Insert mới trước vị trí đã quét

Offset có thể lặp phần tử ở page trước. Keyset theo `createdAt desc,id desc` với cursor sau `C` thường **không lặp A/B/C** do record mới chen lên đầu, nhưng record mới `X` ở trước cursor **không nằm trong phần còn lại của đợt quét**. Nếu mục tiêu “mọi record tồn tại đến lúc kết thúc”, phải có cơ chế khác.

### 19.2. Update sort key của bản ghi chưa quét

Nếu sort theo `updatedAt desc`, một record ở page 5 có thể được cập nhật và nhảy lên đầu trước khi client tới page 5. Keyset cursor tiếp tục từ vị trí cũ có thể **bỏ qua** record đó trong đợt quét. Trong sync, nên dùng **change log/cursor theo sequence** hoặc snapshot/version thay vì giả định keyset trên mutable sort key sẽ đầy đủ.

### 19.3. Delete và visibility thay đổi

Một record bị xóa hoặc bị thu hồi quyền đọc giữa các pages có thể biến mất. Nếu quyền của caller bị thu hẹp, pagination tuyệt đối không được tiếp tục phát record ngoài quyền chỉ vì snapshot cũ từng bao gồm record đó; policy phải định nghĩa quyền tại mỗi request và consistency trade-off.

### 19.4. “Exactly once” cần scope rõ

Một cursor giúp đi tiếp, nhưng không tự cam kết exactly-once business processing. Client có thể timeout **sau khi xử lý page nhưng trước khi lưu checkpoint**, rồi retry và nhận lại page cũ. Consumer phải **dedup theo stable resource ID/event ID** và lưu checkpoint atomically với business effect hoặc có phương án đối soát.

## 20. Snapshot, watermark và change feed: chọn bảo đảm đúng bài toán

| Mô hình | Mục tiêu | Cam kết/giới hạn |
| --- | --- | --- |
| **Best-effort live pagination** | Duyệt dữ liệu đang thay đổi. | Có thể gặp chèn/xóa/trượt vị trí; công bố mức đảm bảo. |
| **Snapshot pagination** | Quét cùng một tập kết quả nhất quán tại mốc chọn. | Cần snapshot ID/retention hoặc storage hỗ trợ, thêm cost. |
| **Watermark + keyset** | Quét dữ liệu có upper bound thời gian/sequence. | Record đến muộn/chỉnh timestamp có thể cần reconciliation. |
| **Change feed / event cursor** | Đồng bộ thay đổi theo sequence/version. | Cần ordering, retention, replay và xử lý delete/tombstone. |
| **Export job** | Tạo artifact lớn, có manifest/digest/version. | Có độ trễ trước khi tải, storage và quyền truy cập riêng. |

### 20.1. Snapshot consistency có giá

Giữ một DB transaction snapshot sống rất lâu chỉ để client duyệt hàng triệu rows qua HTTP có thể gây chi phí MVCC, giữ locks/version history hoặc timeout. Một giải pháp khác là tạo **snapshot/export artifact** và cho client phân trang/tải trên tập ổn định; hoặc lưu snapshot token/state trong hệ thống có TTL. Hãy tính CPU/storage/retention thay vì hứa snapshot vô hạn.

### 20.2. Watermark là mốc có định nghĩa, không phải “bây giờ” tùy ý

`asOf=2026-11-27T09:00:00Z` có thể nghĩa dữ liệu tồn tại/hiệu lực lúc thời điểm đó, hoặc dữ liệu đã được ingest trước mốc đó. Với events đến muộn, hai nghĩa khác nhau. Contract cần xác định **clock/sequence authority**, timezone, tie-breaker và cách xử lý bản ghi có cùng timestamp.

### 20.3. Không dùng `total` như bằng chứng snapshot

Ngay cả response có `total:125`, pages tiếp theo vẫn có thể được tính trên tập dữ liệu thay đổi. `total` chỉ là count ở **một thời điểm/điều kiện cụ thể**, không chứng minh mọi page dùng cùng snapshot. Nếu count exact cho snapshot, cần snapshot identifier và quy tắc truy vấn nhất quán.

## 21. Page size, tổng số phần tử và điều kiện kết thúc

Một paged response tốt không chỉ trả `items`:

```json
{
  "items": [
    {"id":"ORD-17"},
    {"id":"ORD-16"}
  ],
  "pageInfo": {
    "limit": 2,
    "hasNextPage": true,
    "nextCursor": "cursor-2"
  },
  "total": {
    "value": 1245,
    "accuracy": "estimated"
  }
}
```

Ở đây `total` là object để phân biệt **ước lượng** với số chính xác. Đó là một **schema mới minh họa**; nếu API cũ trả `total:1245` dạng integer, đổi sang object là breaking và cần migration.

### 21.1. Dừng theo `nextCursor` hay `items.length`?

Không luôn đúng rằng `items.length < limit` nghĩa đã hết dữ liệu. Một server có thể trả ít phần tử hơn limit vì filtering sau authorization, adaptive page size hoặc quota, dù còn trang sau. Với cursor API, consumer nên **dựa vào `hasNextPage`/`nextCursor` theo contract**, không dựa vào độ dài array nếu chưa được cam kết.

### 21.2. Cursor cuối thường là null, nhưng phải quy định rõ

```json
{"items":[],"pageInfo":{"hasNextPage":false,"nextCursor":null}}
```

Nếu API trước đây **bỏ hẳn field** khi hết trang, đổi thành `null` có thể gây lỗi với strict deserializers hoặc client kiểm `"nextCursor" in response`. Có thể làm field optional/null theo OpenAPI với thiết kế tương thích, nhưng đừng mặc định hai cách giống nhau trong mọi SDK.

### 21.3. Giới hạn page size và default

Giảm max `limit` từ 500 xuống 100 có thể:

- Làm một client nhận `400` ở request cũ.
- Khi server clamp âm thầm, làm client tưởng đã nhận đủ 500 và kết thúc sớm.
- Tăng số round-trips/quota của job quét đầy đủ.

Nên công bố `min`/`max`/default, behavior khi vượt max, số lượng thực được áp trong response, và hướng nâng cấp. Một thay đổi resource protection cần cân bằng **fairness, compatibility và safety**; không giữ ngưỡng gây mất dịch vụ chỉ vì client từng dựa vào nó.

### 21.4. Count exact, estimated hay không có

`COUNT(*)` trên bảng lớn có filters/row-level auth có thể đắt hoặc lộ kích thước dữ liệu ngoài quyền. Cursor API có thể bỏ total hoặc trả estimated count với label đúng. **Không đổi `total:1000` từ exact sang estimated mà giữ nguyên lời hứa cũ**; UI phân trang đến “trang cuối” hoặc reconciliation có thể sai.

## 22. Trang rỗng, trang cuối, `206` và cách mô tả liên kết

Một API phân trang cần định nghĩa **kết quả của request GET hợp lệ** khác với **lỗi tại tầng transport hoặc business contract**.

### 22.1. Collection rỗng không đồng nghĩa tài nguyên không tồn tại

```http
GET /v2/orders?limit=3&status=shipped HTTP/1.1
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "pageInfo": {"hasNextPage":false,"nextCursor":null}
}
```

Một response `200` với collection rỗng là hợp lệ; `404` nên dành cho trường hợp target không tồn tại/không được tiết lộ theo policy. Đổi `200 []` sang `404` cho filter “không có match” dễ làm job coi đây là lỗi, thay vì kết thúc truy vấn.

### 22.2. Trang cuối không phải lỗi và không bắt buộc rỗng

```json
{
  "items": [{"id":"ORD-17"}],
  "pageInfo": {"hasNextPage":false,"nextCursor":null}
}
```

Ngay cả khi `limit=50` và trả 1 item, trang cuối là **một trang dữ liệu thành công**, không cần trả `204`, `206` hoặc `416`. Đừng phụ thuộc vào việc server sẽ phát trang rỗng kế tiếp để biết đã hết.

### 22.3. `206 Partial Content` khác page ở tầng ứng dụng

`206` dùng cho HTTP range requests trên selected representation, với semantics của `Range`/`Content-Range`. API cursor trả một page logic của một collection qua `GET /orders?cursor=...` thường vẫn `200`; **không đổi 200 thành 206 chỉ vì còn nhiều pages**.

### 22.4. Link header và body metadata

Nếu API muốn công bố next page qua HTTP link relations, có thể dùng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v2/orders?limit=50&cursor=opaque-next>; rel="next"

{"items":[{"id":"ORD-1"}],"pageInfo":{"hasNextPage":true,"nextCursor":"opaque-next"}}
```

**`Link` theo RFC 8288** mô tả quan hệ liên kết. Hợp đồng phải nêu `Link`, `pageInfo` hay cả hai là nguồn canonical; nếu trả cả hai, chúng phải **cùng trỏ đến một continuation**. Nếu link absolute, client cần kiểm trusted origin khi gửi credential, không tự forward token sang host lạ.

## 23. Cache, ETag và version của một trang dữ liệu

Pagination có tương tác phức tạp với caching:

- Page 1 thay đổi khi thêm record mới; ETag/cached body có thể khác.
- Page theo cursor có thể chứa snapshot/watermark và TTL.
- Filters, sort, tenant và authorization ảnh hưởng representation.
- Cache variants theo `Accept`/`Accept-Encoding` và các request headers được dùng để chọn representation.

### 23.1. Ví dụ cache công khai vs dữ liệu riêng

Một catalog public ổn định có thể cho cache:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "catalog-page-1-v18"
Cache-Control: public, max-age=120
```

Đơn hàng theo user/tenant thì cần policy riêng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "orders-tenant-page-v27"
Cache-Control: private, no-store
```

`private` không cho shared cache tái sử dụng response; `no-store` yêu cầu cache không lưu response. Với auth-sensitive dữ liệu, không nghĩ chỉ cần `Vary: Authorization` là đã có đầy đủ quyền truy cập. Cache layer vẫn phải được kiểm tra quyền và cấu hình không lẫn tenants.

### 23.2. ETag có gắn với snapshot/page representation

Một client gửi:

```http
GET /v2/orders?cursor=abc&limit=50 HTTP/1.1
Authorization: Bearer <access-token>
If-None-Match: "orders-page-abc-v27"
```

Nếu representation tương ứng chưa đổi và cache policy phù hợp, server có thể trả `304 Not Modified`; `304` không mang body JSON mới. Nhưng việc response rỗng vì `304` **khác** với một page `items:[]`. Client phải giữ đúng cached page variant, user scope và cursor. Không trả `304` cho tenant khác chỉ vì ETag string tình cờ trùng.

### 23.3. Vary không giải quyết mọi query variation

Query string (`filter`, `sort`, `cursor`) là một phần của target URI và thường tham gia cache key; `Vary` mô tả khác biệt do **request header fields**. Một gateway tự canonicalize query params không đúng có thể khiến `?sort=asc` và `?sort=desc` dùng chung cache entry — đây là lỗi nghiêm trọng. Cần kiểm cache key thực tế, percent encoding, repeated query parameters và security scope.

### 23.4. Cursor hết hạn có thể khiến cached page khó dùng tiếp

Một cached page vẫn còn fresh trong 5 phút nhưng `nextCursor` hết hạn sau 1 phút có thể làm consumer mắc kẹt khi chuyển trang. Nếu publish TTL của cursor, cần phối hợp policy caching hoặc hướng khởi động lại/đối soát. Không hứa “cache 1 giờ” cho chuỗi pages mà continuation token chỉ sống 30 giây nếu không có cách phục hồi.

## 24. API versioning: khi nào cần tách phiên bản?

Version là **công cụ tổ chức breaking changes**, không phải vật thay thế cho compatibility analysis. Những cơ chế thường gặp:

| Cách | Ví dụ | Lợi ích | Đánh đổi |
| --- | --- | --- | --- |
| **Path** | `/v1/orders` và `/v2/orders` | Dễ nhìn, dễ route/tài liệu hóa. | URLs mới, có nguy cơ nhân đôi tài nguyên endpoint. |
| **Media type parameter** | `Accept: application/vnd.shop.orders+json;version=2` | Có thể giữ path, biểu diễn version qua content negotiation. | SDK/proxy/cache cần thương lượng chính xác và `Vary`. |
| **Header contract version** | `Api-Version: 2026-11-27` theo quy ước provider. | Giữ URI; linh hoạt với date versions. | Header custom phải được client/gateway hiểu; logs/cache/SDK cần lưu version. |
| **Operation-specific endpoint** | `/orders/export-jobs` thay cho sync export. | Diễn đạt behavior mới có domain semantics khác. | Có thêm tài nguyên/operations và migration logic. |
| **Parallel opt-in feature** | `pagination=cursor` với `page` legacy vẫn hỗ trợ. | Chuyển đổi dần có telemetry. | Hệ thống phải duy trì hai modes một thời gian. |

**Không có cách versioning bắt buộc do HTTP hoặc REST áp đặt.** Một API có thể chọn path version cho các breaking changes lớn, vẫn cho phép additive changes trong phiên bản hiện tại. Cũng không nhất thiết tăng version chỉ vì thêm error code cho một lỗi mới vốn được hợp đồng cũ cho phép.

### 24.1. Điều gì nên đi cùng một ranh giới phiên bản?

Nếu đổi đồng thời:

1. `200` → `202` cho export.
2. `page`/`total` → `cursor`/`pageInfo`.
3. Error codes từ `ORDER_INVALID` sang nhóm mã chi tiết.
4. Default sort từ `createdAt desc` sang `updatedAt desc`.

thì đổi version có thể giúp consumer biết **tập contract hoàn chỉnh**. Nhưng bundle quá nhiều thay đổi cũng làm migration khó: hãy cân nhắc tách theo operations, hỗ trợ chuyển đổi từng phần và công bố behavior matrix.

### 24.2. Đừng dùng version để né việc sửa lỗi bảo mật

Nếu v1 vô tình lộ cross-tenant data, không nên duy trì lỗ hổng đến khi mọi client nâng cấp v2. Cần sửa security invariant và phối hợp khách hàng, kể cả khi hành vi phản hồi v1 bị thay đổi; gọi rõ đó là **security fix** và cung cấp hướng khắc phục.

### 24.3. Version phải xuất hiện ở nơi consumer có thể kiểm chứng

Nếu client gửi `Api-Version: 2` nhưng gateway xóa header, origin xử lý v1, rất khó debug. Hợp đồng nên có phản hồi/diagnostic version khi cần, contract tests qua đúng đường route và log version không chứa PII. Với cache/shared proxy, phải phân tách cache entries theo cách version được chọn.

## 25. Deprecation, Sunset và lịch chuyển đổi

Một breaking change có thể cần kế hoạch **công bố → chạy song song → cảnh báo → cắt chuyển → ngừng hỗ trợ**.

```mermaid
flowchart LR
    A["Công bố thay đổi và semantics"] --> B["Cho consumer thử v2 / cursor"]
    B --> C["SDK + contract tests + telemetry"]
    C --> D["Giai đoạn song song"]
    D --> E["Cảnh báo clients còn dùng legacy"]
    E --> F["Sunset theo lịch nếu được phép"]
    F --> G["Ngừng hỗ trợ có kiểm soát"]
```

### 25.1. Deprecation khác removal

- **Deprecated**: operation/field/mode cũ vẫn có thể hoạt động nhưng không nên tích hợp mới; có kế hoạch thay.
- **Sunset**: nhà cung cấp dự kiến không còn phục vụ tài nguyên/hành vi tại thời điểm đã công bố.
- **Removed**: contract cũ không còn; client phải chuyển.

RFC 9745 mô tả field HTTP `Deprecation` để truyền thông tin việc tài nguyên/ngữ cảnh bị deprecated; RFC 8594 mô tả `Sunset`. Việc đưa headers không tự giúp consumer tương thích: cần docs, SDK, notifications, deadline và hỗ trợ migration.

Ví dụ minh họa khi provider đã chọn mốc:

```http
HTTP/1.1 200 OK
Deprecation: @1796083200
Sunset: Fri, 31 Dec 2027 23:59:59 GMT
Link: <https://api.shop.example/docs/migrate-pagination-v2>; rel="deprecation"
```

`Deprecation` dùng cú pháp Structured Field Date (`@` + Unix seconds), còn `Sunset` sử dụng HTTP-date theo chuẩn tương ứng. **Các mốc chỉ là ví dụ**, phải kiểm tra đúng timestamp/timezone, tính hiệu lực và tài liệu chuẩn khi triển khai. `Link` trong ví dụ chỉ đưa URL tài liệu di chuyển; nếu server dùng quan hệ link tùy convention, cần công bố chính xác.

### 25.2. Kế hoạch migration phải định nghĩa hành động cụ thể

Một thông báo “v1 ngừng năm sau” chưa đủ. Nên có:

- Bảng điểm khác nhau về HTTP status/errors/sort/pagination.
- Endpoint/SDK mẫu cho v2, migration code và hướng thử.
- Tình huống cần đối soát dữ liệu khi checkpoint cũ không còn hợp lệ.
- Thời gian hỗ trợ v1 song song, contact và quy trình xin gia hạn.
- Metrics adoption, lưu lượng theo version/client và rollback triggers.
- Quy tắc khi vừa chạy v1 vừa v2 trên **cùng business resources**.

### 25.3. Không cắt chuyển chỉ dựa vào một mốc thời gian

Đến hạn Sunset nhưng 30% payment integrations trọng yếu chưa nâng cấp thì có thể phải trì hoãn có kiểm soát, làm adapter hoặc cung cấp cơ chế an toàn khác. Ngược lại, nếu phiên bản cũ gây mất bảo mật, không thể kéo dài vô điều kiện. Quyết định phải dựa trên rủi ro, khách hàng, khả năng hỗ trợ và chính sách công ty.

## 26. Một contract mới nhất quán: OpenAPI 3.1

Ví dụ sau mô tả **collection phiên bản cursor-first** với sort mặc định, `200` cho trang rỗng, error codes và cursor-invalid handling. Nó **không** mô tả v1 legacy; v1 nên có đặc tả riêng và kiểm thử riêng nếu vẫn hỗ trợ.

```yaml
openapi: 3.1.0
info:
  title: Orders API - cursor contract
  version: 2.0.0
servers:
  - url: https://api.shop.example/v2
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Order:
      type: object
      required: [id, createdAt, status]
      properties:
        id:
          type: string
          description: Opaque ID; không suy sorting từ định dạng ID.
        createdAt:
          type: string
          format: date-time
        status:
          type: string
          enum: [created, paid, shipped, cancelled]
    PageInfo:
      type: object
      required: [hasNextPage, nextCursor, limit]
      properties:
        hasNextPage:
          type: boolean
        nextCursor:
          type: [string, "null"]
          description: >
            Opaque cursor bound to caller, filter, sort and policy.
            Null khi không còn trang tiếp theo theo contract.
        limit:
          type: integer
          minimum: 1
          maximum: 100
    OrderPage:
      type: object
      required: [items, pageInfo]
      properties:
        items:
          type: array
          items:
            $ref: "#/components/schemas/Order"
        pageInfo:
          $ref: "#/components/schemas/PageInfo"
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
        code:
          type: string
          description: Stable application extension, not required by RFC 9457.
paths:
  /orders:
    get:
      summary: Liệt kê orders theo cursor
      description: >
        Default sorting: createdAt DESC, id DESC.
        Sorting is deterministic for a fixed authorized result set;
        this endpoint does not promise a frozen snapshot unless an
        explicit snapshot contract is used. Empty pages return
        200 with items: [] and nextCursor: null.
        Changing sort/filter requires a new cursor sequence.
      operationId: listOrders
      security:
        - bearerAuth: []
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 50
          description: Server validates instead of silently clamping.
        - name: sort
          in: query
          required: false
          schema:
            type: string
            enum:
              - createdAt:desc,id:desc
              - createdAt:asc,id:asc
            default: createdAt:desc,id:desc
          description: Secondary id provides a deterministic tie-breaker.
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [created, paid, shipped, cancelled]
        - name: cursor
          in: query
          required: false
          schema:
            type: string
          description: >
            Opaque continuation token. Do not modify or reuse
            across tenants, filters, sorts or endpoint versions.
      responses:
        "200":
          description: Một trang, bao gồm trang rỗng.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderPage"
        "400":
          description: Invalid sort, limit hoặc cursor.
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "401":
          description: Credential không hợp lệ hoặc vắng mặt.
        "403":
          description: Không đủ quyền để thực hiện query.
        "429":
          description: Rate quota exceeded.
          headers:
            Retry-After:
              schema:
                type: string
              description: Optional; delay-seconds hoặc HTTP-date.
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "503":
          description: Dịch vụ tạm không sẵn sàng.
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
```

### 26.1. OpenAPI không thể tự thực thi toàn bộ contract

Schema kiểm types/ranges/codes nhưng không tự bảo đảm:

- Query có `ORDER BY createdAt DESC, id DESC` thật.
- Cursor cryptographically signed hoặc bound với tenant/filter.
- Không leak cross-tenant rows/counts/cache.
- Limit đúng trong presence của authorization filters.
- Client không bị mất dữ liệu khi concurrently cập nhật theo snapshot promises.
- HTTP gateway luôn trả body Problem Details như application muốn.

Những điều đó cần **contract tests, integration tests, security tests và observability**.

### 26.2. Với v1 và v2 cùng chạy

Không chỉ đổi `info.version` từ `1.0.0` sang `2.0.0` trên một file rồi loại `page`. Cần lưu/duy trì hai contract artifacts hoặc một mô tả rõ cho từng version/mode, và bảo đảm routing/SDK generation không tráo schema giữa versions. Nếu API dùng version header, tài liệu phải nói giá trị, default/fallback, `Vary`/cache và cách xử lý version không hỗ trợ.

## 27. Client SDK phải phân nhánh theo trạng thái và hợp đồng, không đoán

Một helper TypeScript minh họa để đọc response an toàn:

```typescript
type Problem = {
  type?: string;
  title?: string;
  status?: number;
  code?: string;
  detail?: string;
};

async function readMaybeProblem(response: Response): Promise<Problem> {
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.includes("application/problem+json")) {
    return {};
  }
  try {
    return await response.json();
  } catch {
    return {};
  }
}

async function fetchOrderPage(url: string, token: string) {
  // Token chỉ được gửi tới HTTPS API origin đã tin cậy.
  const trustedOrigin = new URL("https://api.shop.example").origin;
  const target = new URL(url, trustedOrigin);
  if (target.protocol !== "https:" || target.origin !== trustedOrigin) {
    throw new Error("Untrusted orders URL");
  }
  const response = await fetch(target, {
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json"
    },
    redirect: "error"
  });

  if (response.status === 200) {
    const page = await response.json();
    if (!Array.isArray(page.items) ||
        typeof page.pageInfo?.hasNextPage !== "boolean") {
      throw new Error("Unexpected page schema");
    }
    return page;
  }

  if (response.status === 204) {
    // Contract v2 không hứa 204 cho collection.
    // Không cố response.json() trên body không tồn tại.
    throw new Error("Unexpected 204 in v2 listOrders");
  }

  const problem = await readMaybeProblem(response);
  if (response.status === 429 || response.status === 503) {
    // Production cần parse Retry-After, budget, jitter, deadline.
    throw new Error("Deferred: " + (problem.code ?? response.status));
  }
  if (response.status === 400 && problem.code === "CURSOR_EXPIRED") {
    throw new Error("Cursor expired; restart with reconciliation");
  }
  if (response.status === 400 && problem.code === "INVALID_SORT") {
    throw new Error("Fix sort parameter");
  }
  throw new Error("HTTP " + response.status);
}
```

**Đây là ví dụ đọc hợp đồng, chưa phải SDK production.** Nó thiếu request timeouts, error taxonomy đầy đủ, structured exceptions, retry scheduler và pagination loop. Tính tương thích cần được quyết định dựa trên **version đã gọi**, không phải “nếu body có field X thì tự suy là v2”.

### 27.1. Xử lý unknown error codes

SDK nên có:

- Nhánh đã biết theo `HTTP status + problem type/code`.
- Nhánh fallback giữ nguyên status, code unknown, request ID và diagnostics đã lọc.
- Hướng retry **cẩn trọng**: không tự retry non-idempotent POST vì một code chưa biết.
- Không văng exception parser vô nghĩa chỉ vì provider thêm một extension optional.

Không có nghĩa SDK phải chấp nhận mọi thay đổi tùy tiện; fallback tránh hỏng hoàn toàn và cho phép telemetry phát hiện contract drift.

### 27.2. Pagination consumer dùng continuation, không tự cộng cursor

```typescript
async function readAllOrders(
  firstUrl: string,
  token: string,
  buildNextUrl: (cursor: string) => string
) {
  const seen = new Set<string>();
  const items: Array<{ id: string }> = [];
  let url = firstUrl;
  const maxPages = 1000; // Bảo vệ runaway loop.

  for (let pageNumber = 0; pageNumber < maxPages; pageNumber++) {
    const page = await fetchOrderPage(url, token);
    for (const order of page.items) {
      if (!seen.has(order.id)) {
        seen.add(order.id);
        items.push(order);
      }
    }

    if (!page.pageInfo.hasNextPage) return items;
    const cursor = page.pageInfo.nextCursor;
    if (typeof cursor !== "string" || cursor.length === 0) {
      throw new Error("Invalid continuation contract");
    }
    url = buildNextUrl(cursor); // Giữ nguyên filter/sort/scope.
  }
  throw new Error("Exceeded safe pagination limit");
}
```

Ví dụ dùng memory chứa toàn bộ items để ngắn gọn; với dữ liệu rất lớn, consumer nên **stream records ra storage**, lưu checkpoint có thẩm quyền và dedup bền vững, không giữ triệu IDs trong RAM. Không tự tạo `buildNextUrl` bằng string concatenation thiếu URL encoding hoặc tin absolute link không kiểm origin.

### 27.3. Dedup theo ID chưa đủ để xử lý mọi update

Nếu một record thay đổi giữa hai pages, chỉ dedup theo ID có thể bỏ qua **phiên bản mới của cùng record**. Đồng bộ đúng thường cần `(id, version)` hoặc change sequence, watermark, event ID và nghiệp vụ “last write wins/merge” được định nghĩa. Đây là vấn đề riêng với việc đi qua một collection mà không bị lặp ID.

## 28. Chuỗi triển khai an toàn từ phiên bản cũ sang mới

Thay bốn loại contract cùng lúc nên đi qua một **migration plan có quan sát**:

1. **Bước 1 — Chụp hợp đồng v1.** Lưu examples/status/error codes, default sort, tie-breaker, page numbering, total semantics và các assumptions thực tế của consumers. Viết golden contract tests cho behavior hiện hành.
2. **Bước 2 — Định nghĩa v2 bằng tình huống.** Viết bảng “request → HTTP status/body/headers/client action” và data consistency guarantees. Làm rõ old/new status và mapping codes.
3. **Bước 3 — Cung cấp thử nghiệm sớm.** API preview/staging/sandbox với fixtures ổn định, dữ liệu lỗi và pagination mutation tests; SDK mới chạy song song.
4. **Bước 4 — Opt-in/parallel run.** Giữ v1 route/mode, bật v2 cho đối tác đã sẵn sàng. Không chuyển mặc định toàn bộ callers trong một đêm.
5. **Bước 5 — Đo adoption và regression.** Theo dõi 204 parse errors, 4xx/5xx retries, duplicate pages, cursor expiry, skipped records và helpdesk tickets theo client/version.
6. **Bước 6 — Thông báo deprecated/sunset.** Công bố tài liệu, mốc, fallback, rollback và support; xử lý exceptions cho clients chưa chuyển trước khi ngừng v1.
7. **Bước 7 — Cắt chuyển có kiểm soát.** Kiểm tra SLO, bảo mật, tính đầy đủ dữ liệu, checkpoint migration và đường rollback không làm nhân đôi side effects.

Không phải API nhỏ nào cũng cần full parallel environment, nhưng **không nên bỏ qua tính đúng dữ liệu khi có consumer thực**. Đặc biệt, đổi pagination một lần có thể khiến job đồng bộ ngừng ở trang đầu mà không xuất hiện HTTP error nào.

### 28.1. Chuyển checkpoint cũ sang cursor mới

Nếu client đang ở `page=103` của v1, không thể luôn suy một `nextCursor` tương đương khi dữ liệu đã thay đổi. Các phương án:

- Cho client hoàn tất đợt scan hiện tại bằng v1 rồi bắt đầu scan mới bằng v2.
- Cung cấp endpoint “seek after resource ID/time” nếu có thể đảm bảo semantics.
- Chụp snapshot và phát một cursor từ snapshot đã biết.
- Khởi động lại v2 với dedup + reconciliation thay vì giả rằng hai vị trí là giống nhau.

**Không được đổi checkpoint im lặng** nếu có nguy cơ mất giao dịch/sự kiện. Với financial sync, nên có business reference/sequence và đối soát số lượng/amounts sau migration.

### 28.2. Giảm rủi ro bằng adapter

Một adapter v1 có thể tiếp tục trả `page`/`total` cho khách hàng cũ và bên trong gọi v2, nhưng việc **mô phỏng random-access offset bằng cursor tuần tự** có thể rất đắt và không giữ snapshot. Không quảng bá adapter là tương đương nếu không đáp ứng guarantees cũ; có thể giới hạn offset sâu, cung cấp export thay thế hoặc giữ implementation legacy trong thời gian chuyển đổi.

## 29. Kiểm thử tương thích: thử hành vi, không chỉ so JSON Schema

Một contract test tốt phải trả lời **“cùng request, consumer còn quyết định đúng không?”** Chỉ snapshot response JSON chưa phát hiện được một lần đổi sort, một client retry trùng payment hay một cursor dùng sai filter.

### 29.1. Ma trận test HTTP status và mã lỗi

| Tình huống | Contract cũ / thay đổi | Kỳ vọng kiểm thử |
| --- | --- | --- |
| Collection rỗng | `200` + `items:[]` | V1 giữ body hợp lệ, không đổi thành `204` bất ngờ. |
| Update không cần response body | `204` được cam kết | Không trả JSON body trên `204`; SDK không parse body. |
| Tạo resource | `201` + `Location` | Định nghĩa resource đã được tạo và state nghiệp vụ. |
| Chuyển sync sang async | `200` → `202` trên v2 | V2 có operation ID/monitor và client theo dõi terminal outcome; v1 không bị đổi lặng lẽ. |
| Trang collection | `200` page logic | Không dùng `206` nhầm với HTTP byte range. |
| Không tìm thấy item | `404` | Không lẫn với `200 []` của collection không có kết quả. |
| Cross-tenant item | `403`/`404` theo security policy | Không tiết lộ existence/state/tenant ngoài quyền. |
| Invalid JSON | `400` | Client biết đây là request lỗi, không retry vô hạn. |
| Validation semantics | `400`/`422` theo contract | Mã lỗi, error schema và SDK branch thống nhất. |
| State conflict | `409` + code | Không retry mù; trả hướng sửa workflow. |
| ETag cũ | `412` | `If-Match` không thỏa, không commit update. |
| Thiếu precondition | `428` | Client biết cần gửi `If-Match`. |
| Hết quota | `429`/`Retry-After` | Client backoff, không chuyển sang lỗi auth `403` mà không có kế hoạch. |
| Overload | `503` | Client xử lý tạm thời theo policy, không coi là quota cá nhân. |
| Timeout POST | `504` hoặc mất response | Idempotency/operation lookup ngăn side effect trùng. |
| Problem Details | `type`, `title`, `status`, extensions | Code/type ổn định; text có thể dịch mà client không lỗi. |
| Error code unknown | Code mới | SDK có fallback an toàn, không coi lỗi mới là business success. |
| Gateway-generated errors | Reverse proxy trả `502/503/504` HTML/plaintext | SDK không giả định mọi lỗi là JSON Problem Details. |

### 29.2. Ma trận test sort và phân trang

| Trường hợp | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Default sort | Không truyền `sort` | Kết quả đúng default đã công bố, kể cả sau đổi index/DB plan. |
| Tie-breaker | Nhiều records cùng `createdAt` | Thứ tự xác định theo ID secondary key. |
| ASC/DESC | Sort khác hướng | Cursor query/keyset predicate tương ứng. |
| Invalid sort | `sort=privateRiskScore` | Từ chối hoặc xử lý theo allowlist, không SQL injection/leak. |
| Nulls | Nhiều `shippedAt=null` | Null ordering đúng hợp đồng. |
| Time offsets | Hai timestamp cùng instant khác timezone | Sort theo instant nếu contract quy định. |
| Page numbering | `page=0`/`page=1` | Đúng quy tắc 0-based/1-based, không lệch một trang. |
| Deep offset | `page=10000` | Hiệu năng, giới hạn và lỗi được công bố rõ. |
| Default limit | Không truyền `limit` | Áp đúng default, response metadata phản ánh đúng. |
| Max limit | `limit` vượt max | Reject hoặc clamp **đúng cách được công bố**, không âm thầm thiếu data. |
| Empty page | Không có results | `200` + `items:[]` + continuation terminal theo v2. |
| Last page non-empty | Chỉ một record còn lại | `hasNextPage:false` không cần gọi thêm trang rỗng. |
| Cursor continuation | Filter/sort giữ nguyên | Không mất/trùng records khi tập dữ liệu cố định. |
| Cursor vs filter | Thay `status=paid` khi dùng cursor cũ | Token bị từ chối hoặc explicit reset theo contract. |
| Cursor vs sort | Thay direction giữa chừng | Không dùng token sai thứ tự. |
| Cursor vs tenant | Token của A dùng ở B | Không rò data/counts, kiểm auth và token binding. |
| Cursor tampering | Sửa Base64 payload | Không tự tăng quyền hoặc lấy records ngoài scope. |
| Cursor expired | Qua TTL đã công bố | Lỗi có code ổn định và đường phục hồi rõ. |
| Insert before page | Insert record mới vào đầu | Quan sát rủi ro offset và behavior của keyset; không hứa snapshot sai. |
| Update sort key | Thay `updatedAt` của record chưa quét | Phát hiện missing nếu contract hứa snapshot; nếu live, test/document limit. |
| Delete during scan | Xóa record giữa pages | Phản ứng theo consistency policy và quyền truy cập. |
| Total count | Exact/estimated/none | Field/schema/accuracy đúng và không lộ count ngoài quyền. |
| Cache variant | Tenant/filter/sort/cursor/encoding khác | Không dùng nhầm cached page; đúng validators. |
| Link vs body | Có cả `Link rel=next` và `nextCursor` | Hai nguồn chỉ cùng continuation khi API hứa. |
| Legacy parameter | V1 gửi `page=8` | Không bị server mới bỏ qua để trả page 1. |

### 29.3. Golden tests cho version đã hứa

Một bộ fixtures v1 cố định:

```text
Order rows:
  A: createdAt=10:00, id=ORD-10
  B: createdAt=09:00, id=ORD-9
  C: createdAt=09:00, id=ORD-8
  D: createdAt=08:00, id=ORD-7

Contract v1:
  Default sort in this fixture: createdAt DESC, id DESC
  GET /v1/orders?page=1&limit=2
  → HTTP 200, items [A, B], page=1, limit=2, total=4

  GET /v1/orders?page=2&limit=2
  → HTTP 200, items [C, D], page=2, limit=2, total=4

  GET /v1/orders?page=3&limit=2
  → HTTP 200, items [], page=3, limit=2, total=4
```

Nếu v1 thật sự cam kết kết quả này, test phải tiếp tục pass trong giai đoạn song song. V2 có thể có contract khác với cursor; không nên sửa golden fixture v1 để “cho xanh” khi API đã vô tình đổi behavior.

### 29.4. Property-based và concurrency tests

Sinh nhiều records cùng timestamp, thay đổi insert/delete ở giữa hai trang, thử filter/sort combinations và kiểm properties:

```text
Trong một snapshot bất biến:
  mỗi record đã được cấp quyền xuất hiện đúng một lần khi đi hết pages;
  thứ tự ghép từ các pages tuân theo comparator đã cam kết;
  nextCursor cuối là null, hasNextPage=false;
  client không bị lặp cursor vô hạn.

Trong live pagination:
  không hứa các properties snapshot nếu contract không có;
  kiểm điều kiện bảo mật, bounded work và behavior đã công bố;
  đo duplicate/missing theo workload dự kiến.
```

Với đồng bộ quan trọng, cần **kiểm database/business state sau khi consumer chạy**, không chỉ đếm responses `200`.

## 30. Case study: đối tác mất đơn sau migration status và phân trang

### 30.1. Bối cảnh

Một nền tảng vận chuyển đồng bộ đơn đặt hàng với đối tác logistics. Hợp đồng v1:

```text
GET /v1/orders?page=N&limit=100
HTTP 200 + {"items":[...], "page":N, "total":T}
Default order: createdAt DESC
Empty page: HTTP 200 + items=[]
Error: HTTP 429 + code RATE_LIMIT_EXCEEDED + Retry-After
```

Đối tác có worker theo thuật toán:

```text
page = 1
while true:
  response = GET page
  if response.status != 200:
    retry_or_abort(response.status)
  data = parse_json(response.body)
  if data.items.length == 0:
    break
  process_each_order(data.items)
  page += 1
```

### 30.2. Nâng cấp thiếu tương thích

Đội API muốn tối ưu performance và thêm các hành vi:

1. Server trả `204` khi page không có records.
2. Error code đổi sang `QUOTA_EXHAUSTED` và HTTP `403` vì “gói đã hết”.
3. Default order đổi sang `updatedAt DESC` để “đơn thay đổi gần nhất” lên đầu.
4. Router mới bỏ qua `page`, chỉ còn `cursor`, nhưng không reject query legacy.

Điều gì xảy ra?

```text
GET page=1 → HTTP 200, orders [A, B, C, ...]
GET page=2 → HTTP 200, vẫn orders [A, B, C, ...] (page bị bỏ qua)
Client tiếp tục tăng page, xử lý trùng; tải API tăng.
Một đêm khác: page không có records → HTTP 204, parser body JSON lỗi.
Khi chạm quota: HTTP 403, client hiểu nhầm thiếu quyền,
không chờ theo Retry-After nữa.
Các order đã có từ trước nhưng vừa update bị xếp lên trước,
đẩy các records chưa xử lý ra các trang khác.
```

Nhìn vào server logs chỉ có nhiều HTTP `200`, nên lỗi dữ liệu có thể không được phát hiện ngay. Đây là bài học rằng **health của endpoint không đồng nghĩa đúng về hợp đồng của consumer**.

### 30.3. Phân tích rủi ro

| Thay đổi | Lỗi tích hợp | Mức độ nghiêm trọng |
| --- | --- | --- |
| `200 []` → `204` | JSON parse exception hoặc không nhận biết hết trang. | Cao nếu job cần quét đầy đủ. |
| `429` → `403` | Client dừng thay vì backoff; automation ngưng nhiều giờ. | Cao với tích hợp batch. |
| Default sort đổi | Duplicate, missing, cursor logic sai hoặc UI thứ tự khác. | Rất cao nếu không đối soát. |
| Bỏ qua `page` | Vòng lặp vô hạn, xử lý trùng, cạn quota. | Rất cao. |

### 30.4. Thiết kế migration an toàn hơn

**Provider:**

1. Đóng băng v1 contract đã công bố: `200` cho collection rỗng, `429` cho rate limit, `page` và sort mặc định đúng semantics.
2. Tạo v2 cursor-first với `items`, `pageInfo`, `nextCursor` và documented ordering `createdAt desc, id desc`.
3. Nếu muốn đồng bộ theo cập nhật, cung cấp **change feed** với sequence/checkpoint; không thay ý nghĩa mặc định của order creation list.
4. Công bố error taxonomy v2, status/error mapping, fallback và behavior của `Retry-After`.
5. Cấp sandbox/test fixtures, SDK mới và tài liệu chuyển checkpoint.
6. Theo dõi adoption, aborted loops, cursor expiry, số requests/page và client support.
7. Deprecate v1 có lịch phù hợp, không tự cắt khi các đối tác trọng yếu chưa sẵn sàng hoặc chưa có lối thoát an toàn.

**Consumer:**

1. Dùng đúng endpoint/version đã đăng ký, không trộn `v1` và `v2` continuation.
2. Nhận next page theo `nextCursor`/`hasNextPage` của v2, không tăng `page` nữa.
3. Có maxPages/deadline/retry budget để ngăn runaway loops.
4. Dùng stable ID + version/event ID và checkpoint/dedup ở storage khi đồng bộ.
5. Phân biệt `429/503` với `403/404`, đọc `problem.code` nhưng fallback an toàn.
6. Kiểm `total` exact/estimated và reconcile với hệ thống nguồn khi cần.
7. Không tự động retry POST/side effects không có idempotency nếu đổi status xảy ra ở workflow khác.

### 30.5. Chứng minh không mất đơn sau migration

Một acceptance test nên dùng dataset snapshot có các orders cùng createdAt, order vừa update, orders mới insert và một số bị hủy. Chạy hai consumers v1 và v2 trên dữ liệu tương đương trong môi trường được kiểm soát, so sánh **tập IDs và versions đã xử lý**, không chỉ so số pages, số requests hay tổng count.

Nếu mục tiêu là incremental sync, kiểm thêm **tombstones/deletes, late events và out-of-order updates**. Không nói “đã tương thích” chỉ vì cả hai SDK đều trả HTTP 200.

## 31. Bài tập vận dụng

**Bài 1 — Breaking change.** Vì sao đổi `200 {"items":[]}` thành `204` có thể breaking dù cả hai thuộc nhóm 2xx?

**Bài 2 — HTTP Partial Content.** Một endpoint trả trang 2 của collection bằng `206` vì chỉ trả 50 trong 1000 orders. Cách làm này có tự đúng HTTP range semantics không?

**Bài 3 — Accepted không phải completed.** API tạo báo cáo từng trả `200 + downloadUrl`, nay trả `202 + operationId`. Consumer cần thay những gì?

**Bài 4 — Privacy.** Trước đây GET order của tenant khác trả `404`, sau nâng cấp trả `403 ORDER_ALREADY_SHIPPED`. Rủi ro gì?

**Bài 5 — 400/422/409.** Request hủy order có JSON hợp lệ nhưng state đã `delivered`. Vì sao `409` có thể hợp lý hơn `400`/`422`?

**Bài 6 — Preconditions.** Client gửi `If-Match: "order-v5"`, server đang ở version 6. Nên chọn `412` hay `409` nếu lỗi do HTTP precondition?

**Bài 7 — Retry.** Gateway đổi `429 + Retry-After` thành `503` cho cùng quota theo caller. Tác động nào cần đánh giá?

**Bài 8 — Stable error code.** Provider đổi `ORDER_INVALID` thành `ORDER_ALREADY_SHIPPED`, SDK cũ chỉ switch `ORDER_INVALID`. Những cách chuyển đổi nào an toàn hơn?

**Bài 9 — Human-readable.** Client parse `detail==="Order cannot be cancelled"`. Provider dịch detail sang tiếng Việt. Lỗi nằm ở thiết kế nào?

**Bài 10 — SQL order.** Vì sao `SELECT ... LIMIT 50` không có `ORDER BY` có thể tạo kết quả pagination không ổn định?

**Bài 11 — Tie-breaker.** Nhiều orders có cùng `createdAt`. Nếu chỉ sort `createdAt DESC`, cursor tiếp theo có thể gặp lỗi gì?

**Bài 12 — Timestamp.** Hai chuỗi `10:00+07:00` và `03:00Z` cùng ngày có cùng instant không? Nếu sort theo instant, có nên so lexical strings?

**Bài 13 — Offset duplicate.** Page 1 trả `[A,B,C]`, trước page 2 insert `X` lên đầu. Page 2 với `offset=3` có thể trả gì?

**Bài 14 — Keyset.** Với sort `createdAt DESC, id DESC`, cursor cuối là `(T, ORD-10)`. Hãy nêu predicate khái quát cho trang sau.

**Bài 15 — Mutable sort.** Nếu sort theo `updatedAt DESC`, một record ở trang chưa quét được cập nhật và nhảy lên đầu, keyset có tự bảo đảm record đó vẫn được quét không?

**Bài 16 — Opaque cursor.** Vì sao Base64 không đủ bảo vệ cursor chứa tenant ID và checkpoint? Cần ràng buộc với những gì?

**Bài 17 — Cursor expired.** Client nhận `CURSOR_EXPIRED` ở giữa đợt sync. Có nên cứ retry cùng cursor 1000 lần không? Hướng phục hồi hợp lý?

**Bài 18 — Unknown code.** SDK nhận `HTTP 409` với `code:"NEW_CONFLICT"` chưa từng biết. Có nên mặc định retry POST không có idempotency?

**Bài 19 — Total count.** Provider giữ field `total` integer nhưng đổi từ exact sang estimated. UI/consumer có thể gặp vấn đề nào?

**Bài 20 — Stop condition.** Cursor API trả `items.length=20`, `limit=50`, `hasNextPage=true`. Client nên dừng theo items length không?

**Bài 21 — Migration.** Client đang ở `page=103` khi provider chuyển sang cursor. Vì sao không thể luôn tạo cursor tương đương chỉ bằng phép tính từ 103?

**Bài 22 — Parallel versions.** Provider giữ `/v1/orders` và thêm `/v2/orders`. Các trường hợp nào phải test để chứng minh v1 không bị thay behavior?

**Bài 23 — Cache.** CDN cache hai trang giống URL nhưng khác token/tenant hoặc sort do cấu hình normalize query sai. Rủi ro là gì?

**Bài 24 — Security migration.** Nếu v1 đang lộ dữ liệu cross-tenant, có nên giữ bug cho đến khi tất cả clients upgrade không?

<details>
<summary>Gợi ý đáp án</summary>

1. `204` không chứa body, client parse `items`/`nextCursor` sẽ thất bại; status semantics, caching và điểm kết thúc cũng khác.
2. Không. `206` gắn với HTTP range semantics, không tự định nghĩa page logic của query; dùng `200` với metadata thường phù hợp.
3. Lưu operation ID, theo dõi status tới terminal, lấy result sau khi thật sự hoàn thành, cập nhật errors/idempotency/timeouts và UI.
4. Có thể làm lộ resource tồn tại, thậm chí state của tenant khác. Cần object-level auth và policy `403`/`404` nhất quán.
5. Request hợp lệ về syntax/input nhưng xung đột với state hiện tại; `409` + error code rõ phản ánh conflict.
6. `412 Precondition Failed` khi `If-Match` không thỏa; `409` dùng cho conflict nghiệp vụ khác.
7. Client retry pattern, jitter/Retry-After, load amplification, HTTP status branching và nguồn lỗi quota so với overload bị thay.
8. Giữ mã cũ + reason optional, version hóa code mới hoặc chuẩn bị SDK/fallback, song song và thông báo migration trước cutover.
9. Client dùng text người đọc làm machine identifier. Nên dùng stable `type`/`code` và xử lý detail thay đổi/localization.
10. SQL không bảo đảm row order thiếu ORDER BY, plan/index có thể đổi, làm records lặp/bị bỏ giữa pages.
11. Các records timestamp bằng nhau có thể xuất hiện ở thứ tự không xác định, keyset predicate chỉ timestamp có thể bỏ sót ties. Thêm tie-breaker unique.
12. Cùng instant. Nên so timestamp đã chuẩn hóa theo instant/storage temporal type; lexical ISO strings với offsets khác có thể sắp xếp sai.
13. `[C,D,E]`: C bị lặp do insert mới dịch offset.
14. `createdAt < T OR (createdAt = T AND id < ORD-10)` theo comparator/order đã định nghĩa; luôn kết hợp auth/filter và đúng collation.
15. Không. Record có thể nhảy trước cursor; cần snapshot/change feed/reconciliation phù hợp.
16. Base64 chỉ encoding. Token cần integrity/tamper detection hoặc state server-side; bind tenant/identity, endpoint, filter, sort, policy, expiry/snapshot, không thay auth.
17. Không. Dừng retry mù, lấy checkpoint/snapshot mới hoặc bắt đầu scan lại và dedup/reconcile theo contract.
18. Không. Dùng fallback có kiểm soát và tra cứu operation/business state; retry POST không idempotent có thể nhân đôi side effect.
19. UI hiển thị số trang sai, stop/limit logic lệch, báo cáo reconciliation kết luận sai. Cần schema/accuracy semantics và migration.
20. Không. Nếu contract nói còn trang, dùng `hasNextPage`/`nextCursor`; số items nhỏ hơn limit không đồng nghĩa hết.
21. Position offset phụ thuộc tập dữ liệu/snapshot/sort và các inserts/deletes xảy ra; cursor cần khóa của record cuối hoặc snapshot có thẩm quyền.
22. Status/errors/empty page/default order/tie-breaker/page numbering/total semantics/rate-limit behavior, concurrency, auth, cache, SDK cũ.
23. Lộ dữ liệu cross-tenant, trả sai records hoặc cursor, cache poisoning. Cần tenant isolation và cache-key/query normalization đúng.
24. Không. Sửa security invariant kịp thời, hỗ trợ migration/notification và kiểm regression, không coi hành vi lộ dữ liệu là cam kết hợp lệ.

</details>

## 32. Checklist thay đổi status code, error code, sort và pagination

1. **Inventory:** liệt kê toàn bộ status, error types/codes, default sort, tie-breaker, page mode và count semantics v1?
2. **Thực tế consumer:** có biết client versions, SDK assumptions và de facto dependencies không?
3. **Wire semantics:** `200/201/202/204` đổi gì về body và thời điểm operation hoàn tất?
4. **Range:** có phân biệt `206/416` cho HTTP byte range với application pagination?
5. **Error taxonomy:** `400/422/409/412/428/429/503` có đúng nguyên nhân và hướng phục hồi?
6. **Problem Details:** `type`/`code` ổn định, `title`/`detail` không bị dùng làm machine ID?
7. **Unknown errors:** SDK có fallback an toàn, không tự retry non-idempotent side effects?
8. **Privacy:** `403`/`404` và metadata lỗi không tiết lộ resource/tenant ngoài quyền?
9. **Sort default:** có mô tả trường, direction, null/locale/collation và timestamp semantics?
10. **Total order:** có tie-breaker duy nhất/ổn định, không dựa vào query không ORDER BY?
11. **Offset:** page 0/1-based, limit default/max, deep-offset cost và mutable collection đã rõ?
12. **Cursor:** opaque token, bound với endpoint/tenant/filter/sort/page policy, TTL/version và integrity?
13. **Consistency:** live, snapshot, watermark/change feed hoặc export mode có hứa đúng mức bảo đảm?
14. **Result completeness:** có stop condition theo `nextCursor`/`hasNextPage`, không dựa sai vào page length?
15. **Total:** exact/estimated/omitted có được nói rõ và tương thích kiểu dữ liệu?
16. **Empty page:** trả `200 items:[]` theo contract, không tự đổi `204`/`404`?
17. **Caching:** `ETag`, `304`, cache keys, auth/tenant, `Vary` và cursor TTL có phối hợp?
18. **Versioning:** có ranh giới rõ cho breaking semantics và mô tả v1/v2 riêng?
19. **Migration:** chạy song song/opt-in, SDK docs, checkpoint migration và consumer adoption telemetry?
20. **Deprecation/Sunset:** mốc, thông báo, fallback/support, security exceptions và rollback plan?
21. **Testing:** golden v1/v2, concurrent insert/delete, tie-breakers, cursor tamper/expiry, errors và gateway variants?
22. **Observability:** phát hiện repeated pages, skipped records, retry storms, error code drift và cross-tenant issues?
23. **Business integrity:** đồng bộ tài chính/đơn hàng có dedup/checkpoint/reconciliation, không chỉ HTTP success?
24. **Review:** những thay đổi không được hứa chính thức nhưng clients đang phụ thuộc có được đánh giá và xử lý minh bạch?

## 33. Tài liệu tham khảo và kết luận

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status `200/201/202/204/206`, `400/403/404/409/412/422/503`, conditional requests, `ETag`, `Range`, `If-Match` và `Retry-After`.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): `428 Precondition Required` và `429 Too Many Requests`.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json`, `type`, `title`, `status`, `detail` và extension members.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache keys, `Cache-Control`, `Vary`, revalidation và `304`.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288): HTTP `Link` relations như `rel="next"` khi API lựa chọn công bố continuation links.
- [RFC 9745 — The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745): thông báo deprecation của tài nguyên/hành vi với `Deprecation`.
- [RFC 8594 — The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594): thông báo thời điểm Sunset dự kiến theo HTTP-date.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả parameter schemas, response statuses, error representation và API contracts.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): Broken Object Level Authorization, unrestricted resource consumption, API inventory và security risks khi thay đổi endpoints.
- [Martin Kleppmann — Designing Data-Intensive Applications](https://dataintensive.net/): tham khảo về ordering, concurrency, snapshots, data consistency và mô hình đồng bộ phân tán.

**Điểm ghi nhớ:** **Đổi HTTP status code** có thể đổi body parsing, retry, cache hoặc thời điểm hoàn tất nghiệp vụ. **Đổi error type/code** có thể phá nhánh xử lý trong SDK, dù response vẫn hợp lệ. **Đổi thứ tự mặc định hoặc tie-breaker** có thể làm collection xuất hiện khác đi; **đổi page/offset sang cursor** thay đổi cả mô hình tiếp tục, tính nhất quán, TTL và điều kiện kết thúc. Để tiến hóa hợp đồng API an toàn, hãy định nghĩa chính xác **điều consumer đang được bảo đảm**, giữ phiên bản cũ hoạt động đúng trong giai đoạn chuyển đổi, triển khai version/opt-in khi thật sự breaking, kiểm thử bằng dữ liệu biến động và đối soát kết quả nghiệp vụ chứ không chỉ dựa vào HTTP 2xx.
