# Thiết kế quy trình nhiều bước với trạng thái trung gian có thể quan sát

## 1. Vì sao một API nhận yêu cầu thành công chưa có nghĩa nghiệp vụ đã hoàn tất?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được xem như **hợp đồng giao tiếp giữa các hệ thống**: request–response, dữ liệu, HTTP, lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng đều góp phần xác định điều mà client có thể tin cậy. Khi một nghiệp vụ cần nhiều hệ thống phối hợp, hợp đồng ấy còn phải mô tả **điều gì đang diễn ra trong thời gian chờ**.

Giả sử một khách hàng đặt đơn hàng gồm ba việc:

1. **Inventory Service** giữ hàng.
2. **Payment Service** xác nhận thanh toán.
3. **Fulfillment Service** tạo yêu cầu giao hàng.

Sau đó **Notification Service** gửi thông báo. Bốn dịch vụ không dùng chung một database transaction. Mỗi dịch vụ có timeout, retry, phiên bản dữ liệu và failure mode riêng.

~~~mermaid
flowchart LR
    C["Client"] --> A["Orders API"]
    A --> I["Inventory"]
    A --> P["Payment"]
    A --> F["Fulfillment"]
    A --> N["Notification"]
    A --> O["Operation store"]
    I --> O
    P --> O
    F --> O
~~~

Một API trả:

~~~http
HTTP/1.1 202 Accepted
~~~

chỉ nói rằng **yêu cầu đã được tiếp nhận theo semantics của API**; nó **không chứng minh** Inventory đã giữ hàng, Payment đã xác nhận tiền hoặc Fulfillment đã tạo lệnh giao. Nếu client không có cách hỏi tiếp, kết quả là trạng thái mơ hồ: người dùng bấm lại, hệ thống có thể thu tiền hai lần hoặc tạo đơn trùng.

Giải pháp không phải giữ kết nối HTTP mở vô thời hạn. Cần thiết kế **workflow có trạng thái trung gian được lưu bền vững, có thể quan sát và có ý nghĩa nghiệp vụ**.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt **business resource state**, **operation state**, **step state** và **attempt state**.
- Thiết kế **state machine**, transitions, invariants và terminal states cho một workflow nhiều bước.
- Trả `202 Accepted` với **operation resource** để client có thể polling, nhận webhook hoặc tra cứu lại.
- Chọn **orchestration/choreography** và hiểu giới hạn của distributed transactions/sagas.
- Xử lý **timeout không rõ kết quả, retry, idempotency, at-least-once delivery, outbox và compensation**.
- Quan sát **progress, last update, blocked reason, correlation ID, per-step outcomes** mà không lộ dữ liệu nhạy cảm.
- Kiểm thử thành công, thất bại một phần, hủy, race conditions, khởi động lại worker và các kết quả sau commit.

## 2. Xác định ranh giới nghiệp vụ trước khi vẽ các trạng thái

Trước khi đặt tên `processing` hay `completed`, phải hiểu người dùng thực sự muốn gì.

### 2.1. Ví dụ mục tiêu và điều kiện hoàn tất

Người dùng muốn **đơn hàng có thể giao**, không chỉ muốn API chấp nhận một JSON.

| Bước | Hệ thống chịu trách nhiệm | Điều kiện thành công |
| --- | --- | --- |
| Xác thực/đối chiếu đầu vào | Orders API | Caller được quyền, dữ liệu hợp lệ |
| Giữ hàng | Inventory | Có reservation reference còn hiệu lực |
| Xác nhận thanh toán | Payment | Có provider-confirmed authorization/capture theo chính sách |
| Tạo giao vận | Fulfillment | Có shipment request được chấp nhận |
| Thông báo | Notification | Thông báo được xếp gửi hoặc gửi theo hợp đồng |

Một nghiệp vụ có thể định nghĩa **đơn đã tạo** ngay sau reservation + payment, còn shipment và email tiếp tục chạy sau đó. Một nghiệp vụ khác yêu cầu shipment phải được tạo mới được coi thành công. **Không có một định nghĩa `completed` mặc định cho mọi workflow**.

### 2.2. Liệt kê điều kiện bắt buộc và điều kiện bổ trợ

Ví dụ policy:

~~~text
OrderCreation.required:
  inventoryReserved = true
  paymentAuthorized = true
  fulfillmentRequestAccepted = true

OrderCreation.bestEffort:
  notificationScheduled = true
~~~

Nếu email thất bại, operation tạo đơn **không nhất thiết** phải thành `failed`. Thông báo có thể là một workflow phụ với retries riêng.

### 2.3. Hợp đồng bước phải rõ nguồn sự thật

“Payment trả 200” không luôn có nghĩa “đã thu tiền”. API có thể chỉ nhận request thanh toán và trả operation riêng.

Cần phân biệt:

~~~text
Payment request accepted
Payment authorization pending
Payment authorization confirmed
Payment capture confirmed
Payment settlement reconciled
~~~

Nếu các bước có semantics khác nhau, trạng thái trung gian cần **giữ khác biệt quan trọng**. Không ép tất cả về boolean `paymentOk`.

## 3. Đồng bộ, bất đồng bộ và ngưỡng chuyển sang operation resource

### 3.1. Khi request–response đồng bộ vẫn phù hợp

Một operation chỉ gọi database cục bộ, hoàn tất dự đoán được trong ngân sách độ trễ, ít side effects và có failure semantics rõ có thể trả kết quả ngay:

~~~http
POST /v1/preferences HTTP/1.1
Content-Type: application/json

{"language":"vi"}

HTTP/1.1 200 OK
Content-Type: application/json

{"language":"vi"}
~~~

Không cần tạo `operationId` cho mọi update nhỏ.

### 3.2. Khi nên cân nhắc xử lý bất đồng bộ

- Công việc thường dài hơn HTTP/client timeout.
- Gọi nhiều hệ thống có latency và availability độc lập.
- Có bước chờ đối tác, người duyệt hoặc callback.
- Có retry/backoff kéo dài hoặc rate limit downstream.
- Kết quả có thể đến sau response HTTP ban đầu.
- Cần audit tiến độ hoặc khôi phục sau process restart.

### 3.3. `202 Accepted` cần hợp đồng tiếp diễn

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/order-operations/OP-81
Retry-After: 3

{
  "operationId":"OP-81",
  "state":"queued",
  "statusUrl":"/v1/order-operations/OP-81"
}
~~~

`Location` và `Retry-After` trong ví dụ là **lựa chọn thiết kế**, không phải mọi response 202 đều bắt buộc dùng y hệt. Nhưng nếu API hứa công việc tiếp tục, client cần biết **cách xem tiến độ và kết quả cuối**.

### 3.4. Không trả 201 khi chỉ mới xếp hàng

Nếu `POST /v1/orders` chỉ enqueue một command chưa tạo resource `Order`, trả `201 Created` với `Location: /orders/ORD-81` có thể gây hiểu nhầm. `202` với `Location` trỏ tới **operation resource** thường rõ hơn.

Nếu API thực sự đã **tạo một order resource ở trạng thái pending** trước khi enqueue, `201` có thể hợp lý với hợp đồng khác. Điều quan trọng là công bố **resource nào đã được tạo**, và trạng thái nào còn chưa hoàn tất.

## 4. Bốn lớp trạng thái phải được phân biệt

### 4.1. Business resource state

Đây là trạng thái của **đơn hàng**, ví dụ:

~~~text
order.status =
  draft | awaiting_payment | confirmed | fulfillment_pending |
  fulfilled | cancelled
~~~

Trạng thái này trả lời: “Đơn hàng đang ở giai đoạn nghiệp vụ nào?”

### 4.2. Operation state

Đây là trạng thái **một yêu cầu thực hiện workflow**, ví dụ:

~~~text
operation.state =
  queued | running | waiting_external |
  compensating | succeeded | failed | cancelled
~~~

Trạng thái này trả lời: “Yêu cầu đã gửi có còn đang chạy không, đã kết thúc chưa?”

### 4.3. Step state

Mỗi bước trong operation có thể có trạng thái riêng:

~~~text
step.inventory = succeeded
step.payment = waiting_external
step.fulfillment = not_started
~~~

Trạng thái bước trả lời: “Đã vượt qua chặng nào, vướng ở đâu?”

### 4.4. Attempt state

Một step có thể có nhiều network attempts:

~~~text
payment step:
  attempt 1: timeout_unknown
  attempt 2: reconciliation_pending
  final step state: waiting_external
~~~

**Attempt timeout không tự quyết định step thất bại** nếu provider có thể đã commit. Phải phân biệt tín hiệu kỹ thuật (timeout, 5xx) với kết quả nghiệp vụ (payment authorized/declined).

### 4.5. Bảng tóm tắt

| Lớp | Khóa định danh | Thời gian sống | Có nên là nguồn quyết định cuối? |
| --- | --- | --- | --- |
| Business resource | `orderId` | Theo vòng đời Order | Có, cho trạng thái Order |
| Operation | `operationId` | Theo retention workflow | Có, cho tiến độ/kết quả operation |
| Step | `operationId + stepName` | Trong operation | Có, cho checkpoint bước |
| Attempt | `stepId + attemptNumber` | Theo retry/audit policy | Không, cần reconcile |
| Trace span | `traceId + spanId` | Theo telemetry retention | **Không** cho business commit |

## 5. State machine của một workflow nhiều bước

### 5.1. Chọn các trạng thái có ý nghĩa

Một workflow tạo đơn có thể:

~~~mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running: Worker claims operation
    running --> waiting_external: Provider outcome pending
    waiting_external --> running: Callback or reconciliation
    running --> compensating: Irrecoverable step failure
    compensating --> failed: Compensation completed
    compensating --> requires_attention: Compensation incomplete
    running --> succeeded: Business invariants satisfied
    queued --> cancelled: Cancel before execution
    running --> cancelling: Cancel accepted
    cancelling --> cancelled: Cleanup confirmed
    cancelling --> requires_attention: Cleanup unresolved
    requires_attention --> compensating: Operator resumes cleanup
    succeeded --> [*]
    failed --> [*]
    cancelled --> [*]
~~~

Đây là **một state machine minh họa**, không phải hệ trạng thái bắt buộc. Trong mô hình này, `requires_attention` **chưa phải terminal** vì còn nghĩa vụ cleanup chưa xác minh; operator có thể cho phép workflow tiếp tục sang `compensating`. Nếu một thiết kế khác chọn kết thúc attempt ở trạng thái cần hỗ trợ, phải ghi rõ **recovery operation** và liên kết tra cứu, thay vì ngầm coi cleanup đã hoàn tất.

### 5.2. Terminal không đồng nghĩa mọi hậu quả đã biến mất

Một operation có thể kết thúc `failed` nhưng Inventory reservation vẫn tồn tại cho tới khi hết TTL; hoặc `cancelled` sau khi đã refund nhưng nhà cung cấp giao hàng chưa xác nhận hủy. Trạng thái terminal chỉ được gán khi **điều kiện terminal của hợp đồng đã thỏa**.

Nếu còn các tác vụ cleanup chưa chắc chắn, nên hiển thị:

~~~text
state = requires_attention
reason = COMPENSATION_PENDING
~~~

hoặc một trạng thái tương đương được tài liệu hóa, thay vì tuyên bố `cancelled` hoàn toàn khi không có bằng chứng.

### 5.3. Đặt quy tắc transition

Ví dụ:

| From | To | Điều kiện |
| --- | --- | --- |
| queued | running | Worker claim hợp lệ |
| running | waiting_external | Đã gửi yêu cầu, chưa xác minh outcome |
| waiting_external | running | Nhận callback hợp lệ hoặc reconciliation xác nhận |
| running | succeeded | Tất cả điều kiện thành công bắt buộc đã thỏa |
| running | compensating | Failure không thể retry an toàn, phải bù trừ |
| compensating | failed | Các cleanup bắt buộc đã xác nhận |
| compensating | requires_attention | Bù trừ không hoàn tất, cần can thiệp |
| queued | cancelled | Lệnh hủy được xác nhận trước side effect |

Một transition bất hợp lệ như `succeeded -> running` không nên xảy ra vì worker retry cũ chạy muộn. Có thể dùng version/CAS để ngăn.

## 6. Trạng thái tổng và trạng thái bước: không chỉ dùng phần trăm

### 6.1. Ví dụ operation snapshot

~~~json
{
  "operationId":"OP-81",
  "type":"order.create",
  "state":"waiting_external",
  "phase":"payment_confirmation",
  "createdAt":"2026-11-27T08:00:00Z",
  "updatedAt":"2026-11-27T08:00:32Z",
  "version":7,
  "steps":[
    {"name":"inventory_reservation","state":"succeeded","attempts":1},
    {"name":"payment_authorization","state":"waiting_external","attempts":2},
    {"name":"fulfillment_request","state":"not_started","attempts":0}
  ],
  "links":{
    "self":"/v1/order-operations/OP-81"
  }
}
~~~

Client biết Inventory đã qua, Payment còn chờ xác nhận, Fulfillment chưa chạy. Không nhất thiết phải cung cấp provider details hoặc internal stack traces.

### 6.2. Vì sao progress 67% có thể sai?

Nếu hoàn tất hai trong ba bước nhưng bước thứ ba chờ manual approval ba ngày, `progress:67` không giúp dự báo thời gian.

Không nên dùng:

~~~text
progress = completedSteps / totalSteps * 100
~~~

để hứa “sắp xong” khi các bước không đồng đều hoặc có nhánh retry.

### 6.3. Khi nào percent hữu ích?

Nếu công việc có **đơn vị đo lường ổn định** (ví dụ xử lý 800/1000 records) có thể trả:

~~~json
{
  "state":"running",
  "progress":{
    "unit":"records",
    "completed":800,
    "total":1000
  }
}
~~~

Nếu total có thể đổi, cần nói rõ. Không giả định 80% tiến độ tức còn 20% thời gian.

### 6.4. State rõ hơn percent khi phụ thuộc bên ngoài

Thay vì “72%”, có thể cung cấp:

~~~json
{
  "state":"waiting_external",
  "phase":"partner_approval",
  "messageCode":"WAITING_FOR_PARTNER_CONFIRMATION",
  "nextCheckAfterSeconds":30
}
~~~

Nên dùng **code ổn định** để client điều khiển logic, không parse văn bản message được bản địa hóa.

## 7. Đặt ranh giới dữ liệu công khai: internal state không phải API state

### 7.1. Không trả raw workflow engine internals

Một engine có thể có hàng chục trạng thái:

~~~text
activity scheduled
worker locked
lease renewing
outbox flush pending
provider poll timer fired
retry backoff slot claimed
~~~

Public API không nhất thiết cần phơi bày tất cả. Nếu người dùng thấy `lease_renewing`, họ khó biết có cần hành động gì.

### 7.2. Projection ba tầng

| Audience | Cần thấy | Không nên thấy |
| --- | --- | --- |
| End user | Operation state, action required, kết quả | Secrets, stack traces |
| Integration client | Machine-readable state, error code, retry guidance | Raw provider credentials |
| On-call/operator | Step attempts, correlation IDs, safe diagnostics | Unredacted PII không cần thiết |

### 7.3. Lựa chọn trạng thái công khai bền vững

Một enum compact có thể là:

~~~text
queued
running
waiting_external
requires_action
compensating
succeeded
failed
cancelled
~~~

Mỗi giá trị phải có **ý nghĩa và quy tắc**. Nếu thêm giá trị mới, client cũ có thể có closed enum và không parse được. Cần **compatibility policy** và safe handling cho unknown states.

### 7.4. Cần hướng dẫn hành động tiếp theo

Ví dụ:

~~~json
{
  "state":"requires_action",
  "action":{
    "type":"verify_identity",
    "href":"/v1/order-operations/OP-81/verification"
  }
}
~~~

Client phải biết liệu action link còn hợp lệ, có cần authentication và permissions gì, hạn xử lý ra sao. **Action URL không thay thế authorization**.

## 8. Các bất biến trạng thái: điều nào tuyệt đối không được sai?

State machine nên có **invariants** độc lập với các lần retry.

### 8.1. Bất biến tài chính

~~~text
For one order creation intent:
  at most one effective charge/capture under policy
~~~

Một trace có hai Payment attempts không nhất thiết sai; điều sai là **hai khoản thu thực** nếu hợp đồng chỉ cho phép một.

### 8.2. Bất biến tồn kho

~~~text
if order creation terminal failed:
  inventory reservation is released
  OR an explicit cleanup/reconciliation state is retained
~~~

Không tự nói đã release nếu request release timeout và chưa biết provider thực hiện hay chưa.

### 8.3. Bất biến hoàn tất

~~~text
operation.state == succeeded
  => inventory reservation confirmed
  AND payment required outcome confirmed
  AND fulfillment required outcome confirmed
~~~

Đây là contract giả định; một hệ thống khác có thể định nghĩa Order success sớm hơn. Nhưng một khi đã công bố điều kiện, **client và server phải dùng cùng nghĩa**.

### 8.4. Bất biến tenant và quyền

~~~text
All operation steps:
  use authorized tenant context from operation record
  never trust a mutable tenantId supplied by later callbacks
~~~

Mọi bước, kể cả worker/service account, phải được ràng buộc đúng tenant/resource. Workflow kéo dài không miễn trừ authorization.

### 8.5. Bất biến đơn điệu hợp lý

Một operation terminal không được trở lại running do event trễ. Tuy nhiên một số **step state** có thể chuyển từ `succeeded` sang `compensated` khi bù trừ, vì thế không áp quy tắc “mọi trạng thái chỉ tiến một chiều” lên toàn bộ mô hình một cách mù quáng.

## 9. Operation như một tài nguyên API độc lập

### 9.1. URI có định danh bền vững

Ví dụ:

~~~text
POST /v1/orders
GET  /v1/order-operations/{operationId}
POST /v1/order-operations/{operationId}/cancel
~~~

`operationId` định danh **yêu cầu workflow**, `orderId` định danh **đơn hàng**. Trước khi tạo xong đơn có thể chưa có `orderId`.

### 9.2. Khởi tạo operation

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <redacted>
Idempotency-Key: order-intent-81
Content-Type: application/json

{"customerId":"CUS-81","items":[{"sku":"BOOK-42","quantity":2}]}

HTTP/1.1 202 Accepted
Location: /v1/order-operations/OP-81
Content-Type: application/json
Retry-After: 3

{
  "operationId":"OP-81",
  "state":"queued",
  "links":{"self":"/v1/order-operations/OP-81"}
}
~~~

Ở đây server phải **lưu bền vững operation hoặc command intent** trước khi hứa đã accepted, theo reliability contract. Nếu chỉ đặt job vào RAM và trả 202 rồi process chết, client có thể mất khả năng theo dõi.

### 9.3. Truy vấn status

~~~http
GET /v1/order-operations/OP-81 HTTP/1.1
Authorization: Bearer <redacted>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
ETag: "op-81-v7"

{
  "operationId":"OP-81",
  "state":"waiting_external",
  "version":7,
  "phase":"payment_confirmation",
  "links":{"self":"/v1/order-operations/OP-81"}
}
~~~

Status resource cũng cần **authentication, tenant/object authorization và cache policy**. `ETag` không phải quyền truy cập.

### 9.4. Kết quả cuối

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId":"OP-81",
  "state":"succeeded",
  "result":{
    "resourceType":"order",
    "orderId":"ORD-81",
    "href":"/v1/orders/ORD-81"
  },
  "finishedAt":"2026-11-27T08:02:15Z"
}
~~~

Một operation đã thành công có thể trả **link tới business resource** thay vì sao chép toàn bộ thông tin đơn. Client phải kiểm tra quyền khi GET resource đích, không dùng URL như bearer capability vô hạn.

### 9.5. Failure state cần máy đọc được

~~~json
{
  "operationId":"OP-81",
  "state":"failed",
  "failure":{
    "code":"INVENTORY_UNAVAILABLE",
    "retryable":false,
    "summary":"The order could not be created."
  },
  "finishedAt":"2026-11-27T08:04:00Z"
}
~~~

`retryable:false` chỉ hợp lệ nếu server có khả năng xác định theo contract. Một lỗi “provider outcome unknown” không nên bị gắn nhãn final failed rồi khuyên tạo request thanh toán mới.

## 10. Polling status: client quan sát mà không gây thêm nghiệp vụ

### 10.1. GET status phải là một thao tác đọc

Client có thể polling:

~~~http
GET /v1/order-operations/OP-81 HTTP/1.1
Authorization: Bearer <redacted>
~~~

Mỗi GET phải **không kích hoạt lại bước thanh toán, giữ hàng hoặc tạo shipment**. Polling nhiều lần là hành vi bình thường; server không được dùng việc đọc status như tín hiệu tạo side effect.

### 10.2. Tần suất polling

Một thiết kế có thể đề nghị:

~~~http
HTTP/1.1 200 OK
Retry-After: 5
Content-Type: application/json

{"operationId":"OP-81","state":"running"}
~~~

`Retry-After` ở ví dụ này là **gợi ý vận hành của API** cho lần truy vấn kế tiếp; không phải mọi 200 polling response đều bắt buộc có header ấy. Nếu cung cấp `nextPollAfterSeconds` trong body, cần nhất quán với header và giải thích cách ưu tiên khi chúng khác nhau.

### 10.3. Client có backoff, jitter và deadline của chính mình

~~~text
pollDelay = max(serverHint, clientMinimum)
pollDelay = min(pollDelay, clientMaximum)
sleep(pollDelay + boundedJitter)

repeat until:
  state in terminalStates
  OR user closes the workflow
  OR client observation deadline reached
~~~

Đây là pseudocode. Dừng polling không đồng nghĩa server hủy operation; nếu cần hủy phải dùng **cancel command** rõ ràng.

### 10.4. Thử conditional GET với ETag

~~~http
GET /v1/order-operations/OP-81 HTTP/1.1
If-None-Match: "op-81-v7"

HTTP/1.1 304 Not Modified
ETag: "op-81-v7"
~~~

`304` không có response body; client dùng snapshot đã có nếu cache/revalidation policy cho phép. Nhưng operation status có thể nhạy cảm, nên phải **kiểm tra AuthZ trước khi trả 304**, không coi ETag là vé truy cập.

### 10.5. Đọc sau khi terminal

Operation đã terminal nên tiếp tục tra cứu được trong **thời hạn retention đã công bố**. Nếu status resource bị xóa sau retention, có thể trả `410 Gone` hoặc `404` tùy hợp đồng; client cần biết sẽ tìm business resource ở đâu nếu có.

### 10.6. Polling không được tạo thundering herd

Nếu một triệu clients polling mỗi giây, status endpoint có thể quá tải dù workflow thực tế chỉ thay state mỗi 30 giây. Cần:

- Hints hợp lý.
- Backoff + jitter.
- Rate limit/throttle phù hợp.
- Efficient read model/cache trong phạm vi quyền.
- Push notification khi hữu ích.

## 11. Webhook, SSE và polling: chọn cơ chế quan sát phù hợp

### 11.1. So sánh

| Cơ chế | Phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| **Polling** | Client đơn giản, firewalls chặt, status ít đổi | Tải truy vấn, backoff, retention |
| **Webhook** | Server-to-server, nhận sự kiện thay đổi | At-least-once, signature, retry, order |
| **SSE** | Giao diện web cần cập nhật đơn hướng server → client | Reconnect, event IDs, auth, proxy timeout |
| **WebSocket** | Giao tiếp hai chiều/real-time chuyên biệt | Connection management, backpressure |
| **Message broker** | Consumers nội bộ/đối tác theo hợp đồng | Ack, dedup, schema evolution |

Không có cơ chế nào thay thế việc có **durable operation state**. Push event có thể đến trễ, bị mất trong mạng hoặc ngoài thời gian client kết nối; client vẫn cần đường **GET status để đối soát**.

### 11.2. Webhook là thông báo trạng thái, không phải nguồn sự thật duy nhất

~~~json
{
  "eventId":"EVT-901",
  "eventType":"operation.status_changed",
  "operationId":"OP-81",
  "version":8,
  "state":"succeeded",
  "occurredAt":"2026-11-27T08:02:15Z"
}
~~~

Consumer nên dùng `eventId` để dedup theo policy, `version` để so thứ tự trên một operation, và khi cần gọi GET status để xác minh trạng thái mới nhất.

### 11.3. Thứ tự delivery có thể khác thứ tự thực

~~~text
Event v7: waiting_external (delivery delayed)
Event v8: succeeded (arrives first)
Event v7: waiting_external (arrives later)
~~~

Client không được quay UI từ `succeeded` về `waiting_external` chỉ vì event v7 đến muộn. Có thể dùng **monotonic operation version** và snapshot hiện hành.

### 11.4. SSE và reconnect

Với SSE, server có thể phát:

~~~text
id: 8
event: operation.updated
data: {"operationId":"OP-81","version":8,"state":"succeeded"}
~~~

Khi reconnect, `Last-Event-ID` chỉ hữu ích nếu server **thực sự hỗ trợ replay** theo contract và retention. Nếu không, client cần GET snapshot mới, không suy rằng mọi events đã được nhận.

### 11.5. Webhook security

Webhook payload/status của tenant nào chỉ được gửi tới subscription đã ủy quyền của tenant đó. Cần signature/authentication, replay protection theo contract, SSRF defenses khi nhận destination URL, retry handling và audit. **Sự kiện chứa operation ID không tự cấp quyền GET operation**.

## 12. Thiết kế contract của một operation snapshot

### 12.1. Những trường tối thiểu

~~~json
{
  "id":"OP-81",
  "type":"order.create",
  "state":"running",
  "version":5,
  "createdAt":"2026-11-27T08:00:00Z",
  "updatedAt":"2026-11-27T08:00:12Z",
  "links":{"self":"/v1/order-operations/OP-81"}
}
~~~

Các trường này đủ để client theo dõi **resource tồn tại, trạng thái hiện tại và có update hay không**.

### 12.2. Trường bổ sung khi có ích

| Field | Công dụng | Rủi ro cần kiểm soát |
| --- | --- | --- |
| `phase` | Bước có ý nghĩa cho người dùng | Không làm lộ workflow nội bộ |
| `steps[]` | Biết bước nào xong/chờ | Không lộ provider, secrets |
| `version` | Bỏ qua event/snapshot cũ | Phải tăng nhất quán |
| `nextPollAfterSeconds` | Giảm tải polling | Không hứa thời gian hoàn tất |
| `startedAt/finishedAt` | Timeline | Clock/semantics nhất quán |
| `result` | Link/ID tài nguyên đã tạo | Kiểm soát quyền resource đích |
| `failure.code` | Client xử lý lỗi có cấu trúc | Không lộ chi tiết nhạy cảm |
| `actionRequired` | Hướng người dùng tới bước cần làm | Action endpoint cần AuthZ |
| `correlationId` | Hỗ trợ điều tra | Không làm access token |

### 12.3. Không nên bắt client giải mã internal error

Sai:

~~~json
{
  "state":"failed",
  "error":"java.sql.SQLIntegrityConstraintViolationException at ..."
}
~~~

Tốt hơn:

~~~json
{
  "state":"failed",
  "failure":{
    "code":"ORDER_CREATION_CONFLICT",
    "message":"The order could not be created.",
    "retryPolicy":"create_new_intent_after_review"
  }
}
~~~

`retryPolicy` là **field tùy biến của API**, phải có enum/semantics được công bố nếu sử dụng. Không để client tự suy từ HTTP 5xx hoặc chuỗi lỗi tùy ý.

### 12.4. Snapshot và history là hai giao diện khác nhau

`GET /operations/{id}` thường trả **snapshot hiện hành**. Nếu cần audit từng transition có thể dùng:

~~~text
GET /v1/order-operations/{id}/history
~~~

Chỉ cung cấp history nếu hệ thống lưu bền vững và kiểm soát quyền/retention. Một snapshot hiện tại **không tự là audit trail đầy đủ**.

## 13. Chọn orchestration hay choreography cho workflow phân tán

### 13.1. Orchestration

Một **coordinator/orchestrator** điều khiển thứ tự bước:

~~~mermaid
flowchart TD
    O["Order Workflow Coordinator"] --> I["Reserve Inventory"]
    I --> P["Authorize Payment"]
    P --> F["Request Fulfillment"]
    F --> S["Mark Succeeded"]
    P -->|"failure/unknown"| R["Reconcile or Compensate"]
    I -->|"failure"| R
~~~

Ưu điểm:

- Dễ nhìn **state machine trung tâm**.
- Dễ expose operation status API.
- Quản lý retry/cancel/compensation ở một nơi.

Đổi lại:

- Coordinator phải có độ bền, HA và recovery.
- Có nguy cơ trở thành thành phần quá tập trung.
- Phải giữ workflow definitions và business responsibilities rõ.

### 13.2. Choreography

Các dịch vụ phản ứng với events:

~~~mermaid
flowchart LR
    A["OrderRequested"] --> I["Inventory Service"]
    I --> B["InventoryReserved"]
    B --> P["Payment Service"]
    P --> C["PaymentAuthorized"]
    C --> F["Fulfillment Service"]
    F --> D["FulfillmentAccepted"]
~~~

Ưu điểm:

- Producer/consumer ít bị gắn chặt với coordinator duy nhất.
- Phù hợp một số kiến trúc event-driven có ownership tách biệt.

Rủi ro:

- Khó thấy toàn bộ thứ tự/bất biến.
- Các dịch vụ có thể tạo **vòng sự kiện khó quản lý**.
- Khó dựng progress nếu không có read model tổng hợp.
- Compensation/recovery logic có thể bị phân tán.

### 13.3. Choreography vẫn cần status projection

Nếu muốn một API quan sát tiến độ, có thể xây **Workflow Status Projector**:

~~~text
InventoryReserved event
PaymentAuthorized event
FulfillmentAccepted event
            |
            v
Operation status projection
            |
            v
GET /v1/order-operations/OP-81
~~~

Projector phải xử lý duplicates, out-of-order events và retention. Trạng thái projection có thể trễ so với nguồn; cần ghi rõ **eventual consistency** và version.

### 13.4. Không có lựa chọn đúng tuyệt đối

| Tiêu chí | Orchestration | Choreography |
| --- | --- | --- |
| Thứ tự và retry phức tạp | Dễ tập trung policy | Phải thống nhất qua events |
| Trạng thái trung gian | Coordinator có thể ghi trực tiếp | Cần tổng hợp projection |
| Tính độc lập dịch vụ | Coordinator tạo dependency | Sự kiện tạo coupling về semantics |
| Debug workflow | Một nơi nhìn logic tổng | Cần tracing/event graph |
| Bù trừ | Điều phối tập trung | Phân tán qua compensating events |

Chọn dựa trên **ranh giới sở hữu, số bước, failure modes, latency và năng lực vận hành**, không chọn theo tên kiến trúc đang phổ biến.

## 14. Saga và giới hạn của distributed transactions

### 14.1. Vì sao không thể dùng một transaction SQL bao hết?

Inventory, Payment Provider và Fulfillment có thể:

- Nằm ở các công ty khác nhau.
- Không hỗ trợ distributed commit.
- Có cơ chế retry riêng.
- Chấp nhận request rồi trả outcome sau.

Không có một transaction ACID chung cho toàn bộ hệ thống.

### 14.2. Saga ở mức khái niệm

Một **saga** là chuỗi local transactions, với các hành động bù trừ phù hợp khi bước sau thất bại.

~~~text
T1: Reserve inventory   -> C1: Release reservation
T2: Authorize payment   -> C2: Void/refund under policy
T3: Create shipment     -> C3: Cancel shipment if permitted
~~~

**Compensation không phải rollback ACID.** Refund có thể mất phí, shipment có thể đã giao cho carrier, hoặc cancel không được chấp nhận.

### 14.3. Thứ tự compensation

Nếu T1 và T2 thành công nhưng T3 thất bại:

~~~text
T1 succeeded
T2 succeeded
T3 failed
    |
    v
C2 payment reversal/void
C1 release inventory
    |
    v
terminal failed only when required cleanup confirmed
~~~

Thứ tự cụ thể phụ thuộc luật nghiệp vụ; có thể cần giữ reservation cho tới khi refund xác nhận hoặc xử lý song song có kiểm soát. Không mặc định đảo thứ tự là luôn an toàn.

### 14.4. Compensation cũng có trạng thái

~~~json
{
  "state":"compensating",
  "phase":"payment_reversal",
  "steps":[
    {"name":"fulfillment_request","state":"failed"},
    {"name":"payment_authorization","state":"succeeded"},
    {"name":"payment_reversal","state":"waiting_external"},
    {"name":"inventory_release","state":"not_started"}
  ]
}
~~~

Nếu không expose `compensating`, client có thể tưởng workflow đã dừng khi thực tế hệ thống vẫn xử lý các hậu quả.

### 14.5. Bù trừ thất bại không được âm thầm ẩn

Ví dụ refund timeout sau khi provider có thể đã nhận lệnh. Trạng thái có thể là:

~~~text
state = requires_attention
reason = REVERSAL_OUTCOME_UNKNOWN
reconciliation_required = true
~~~

Đừng tạo refund mới với key khác cho tới khi xác định trạng thái giao dịch. Bù trừ trùng cũng có thể gây lỗi tài chính.

## 15. Bước nào phải được lưu bền vững để có thể khôi phục?

### 15.1. Operation record

Một record bền vững có thể lưu:

~~~text
operation_id
tenant_id (trusted)
actor/context reference
business_intent_hash
state
current_phase
version
created_at / updated_at
result_resource_id (when known)
failure_code (when terminal)
~~~

Trong operation store không nên lưu plaintext tokens/PII dư thừa chỉ để có status.

### 15.2. Step checkpoint

~~~text
step_name
state
attempt_count
provider_operation_reference
last_attempt_at
next_retry_at
last_error_category
transition_version
~~~

Nên giữ **provider operation reference** hoặc idempotency correlation cần thiết để reconcile; nếu mất reference, sau restart worker có thể không xác định được bước cũ đã commit hay chưa.

### 15.3. Crash trước và sau side effect

Hai tình huống:

~~~text
A. Worker ghi "about to call provider" rồi crash trước khi gọi
B. Worker gọi provider thành công rồi crash trước khi lưu response
~~~

Sau restart, local DB có thể giống nhau nhưng thực tế khác. Không thể giải quyết hoàn toàn chỉ bằng tăng counter attempts. Phải có **provider idempotency key, query/reconciliation hoặc giao thức trao đổi phù hợp**.

### 15.4. Lease và worker claim

Một coordinator có thể claim operation với:

~~~text
lease_owner = worker-1
lease_until = 08:03:00Z
version = 7
~~~

Khi worker chết, lease hết hạn và worker mới nhận lại. Nhưng **lease không tự chặn worker cũ** tiếp tục gửi side effect nếu nó tỉnh lại muộn. Cần fencing token/version checks ở những điểm thích hợp và idempotency ở downstream.

### 15.5. Operation status là dữ liệu bền vững, không phải memory progress bar

Nếu chỉ lưu:

~~~text
inMemoryMap[operationId] = "running"
~~~

thì restart làm status biến mất. Một API tuyên bố nhận xử lý lâu dài phải có **recovery strategy**, với message store/operation DB/queue bền vững theo mức bảo đảm đã công bố.

## 16. Transactional outbox và event publishing sau thay đổi trạng thái

### 16.1. Lỗi dual write phổ biến

~~~text
1. Save order in database          -> committed
2. Publish OrderCreated to broker  -> failed
~~~

Order tồn tại nhưng Fulfillment không bao giờ nhận event. Nếu đảo thứ tự, event có thể được phát nhưng database chưa commit.

### 16.2. Outbox pattern

Trong cùng local DB transaction:

~~~sql
BEGIN;

UPDATE order_operations
SET state = 'running', version = version + 1
WHERE id = :operation_id AND version = :expected_version;

INSERT INTO outbox_events (
  event_id, operation_id, event_type, payload
) VALUES (
  :event_id, :operation_id, 'OrderStepRequested', :payload
);

COMMIT;
~~~

Một outbox publisher sau đó đọc chưa gửi và publish lên broker.

### 16.3. Outbox không bảo đảm exactly-once consumer side effect

Publisher có thể:

~~~text
publish event
crash before marking outbox sent
restart and publish again
~~~

Do đó consumer phải xử lý **duplicate delivery** theo event/operation identity và nghiệp vụ. Outbox giúp tránh mất event giữa local DB commit và publish, không tự làm toàn hệ thống exactly-once.

### 16.4. Trạng thái khi event đã commit nhưng chưa deliver

Operation có thể ở:

~~~json
{
  "state":"running",
  "phase":"fulfillment_dispatch",
  "updatedAt":"2026-11-27T08:00:20Z"
}
~~~

Nếu broker chậm, cần metrics **outbox pending age** và queue backlog. Không tự tuyên bố downstream đã nhận event chỉ vì outbox row tồn tại.

## 17. At-least-once delivery và idempotent step handlers

### 17.1. Message broker thường không cho giả định “chỉ một lần”

Một message có thể đến hai lần do:

- Consumer xử lý xong nhưng ACK thất bại.
- Lease/visibility timeout hết trước khi xử lý xong.
- Broker redelivery.
- Producer retry.

Vì vậy:

~~~text
same event ID delivered twice
  -> business step must not apply forbidden duplicate effect
~~~

### 17.2. Inbox/dedup record

Một consumer có thể ghi:

~~~sql
BEGIN;

INSERT INTO processed_messages(consumer_name, event_id)
VALUES (:consumer, :event_id)
ON CONFLICT DO NOTHING;

-- Only the first accepted processing path performs local mutation.

COMMIT;
~~~

Đây là **pseudocode SQL minh họa**. Cần bảo đảm insert dedup và local side effect trong **cùng transaction phù hợp**, xử lý concurrent workers, lỗi transaction và retry. Không chỉ INSERT rồi luôn tiếp tục mutate như bình thường.

### 17.3. Downstream provider cũng cần idempotency

Nếu worker gọi Payment ngoài DB transaction, local dedup không thể bao trùm remote commit. Sử dụng **provider idempotency key / transaction reference** và khả năng query trạng thái, nếu provider hỗ trợ.

### 17.4. Mỗi bước có idempotency scope

Một cách chọn:

~~~text
Reserve inventory key = OP-81:inventory
Authorize payment key = OP-81:payment
Create fulfillment key= OP-81:fulfillment
~~~

Key cần scoped theo tenant/integration và operation theo provider contract. Không dùng cùng một key cho **hai logical actions khác nhau** hoặc tái sử dụng sau retention không hiểu hậu quả.

### 17.5. Exactly-once không nên được tuyên bố dễ dãi

Một hệ thống có thể đạt “effectively once” cho một business effect bằng dedup, idempotency và transactions có điều kiện, nhưng điều đó không có nghĩa **mạng không gửi trùng** hoặc mọi service tham gia cùng một atomic commit.

Hợp đồng nên mô tả **đảm bảo có thể kiểm chứng**, ví dụ “retry cùng key và cùng normalized intent trong retention window không tạo capture thứ hai”, thay vì khẩu hiệu “exactly-once” thiếu phạm vi.

## 18. Retry, timeout và unknown outcome tại từng bước

### 18.1. Phân loại lỗi trước khi retry

| Kết quả | Tình huống | Hướng xử lý |
| --- | --- | --- |
| Explicit validation reject | Input không hợp lệ | Không retry mù, sửa input |
| AuthZ denied | Thiếu quyền | Không retry như lỗi mạng |
| Provider unavailable trước khi gửi | Chưa thực hiện request | Retry theo budget/policy |
| Timeout sau khi gửi request | Outcome không rõ | Query/reconcile, giữ idempotency key |
| Provider confirmed decline | Thất bại nghiệp vụ | Chuyển failed hoặc compensation |
| HTTP 429 | Quá tải/throttle | Retry-After, budget, backoff |
| HTTP 5xx | Lỗi upstream, có thể sau commit | Không suy chắc chưa áp side effect |
| Permanent policy conflict | Điều kiện không thể tiếp tục | Fail/compensate theo contract |

### 18.2. Unknown outcome là trạng thái cần được thể hiện

~~~json
{
  "state":"waiting_external",
  "phase":"payment_reconciliation",
  "steps":[
    {
      "name":"payment_authorization",
      "state":"outcome_unknown",
      "attempts":1
    }
  ]
}
~~~

Nếu không có `outcome_unknown` hoặc trạng thái tương đương, worker có thể xem timeout là failed và tạo payment request mới, gây thu tiền trùng.

### 18.3. Retry budget và deadline

Một step có thể có policy:

~~~text
maxAttempts = 5
backoff = exponential + jitter
perAttemptTimeout = 3 seconds
overallDeadline = 2 minutes
onBudgetExhaustion = reconcile or require_attention
~~~

Các giá trị là ví dụ; không phải tiêu chuẩn cho Payment hoặc Inventory. Khi hết budget, **không nhất thiết chuyển ngay sang failed** nếu remote outcome chưa biết.

### 18.4. Circuit breaker không phải trạng thái nghiệp vụ

Nếu Payment circuit breaker mở, coordinator có thể ghi:

~~~text
payment step = retry_scheduled
operation = waiting_dependency
reasonCode = PAYMENT_DEPENDENCY_UNAVAILABLE
~~~

Circuit breaker giúp bảo vệ dependency; operation vẫn cần trạng thái có thể quan sát và thời hạn.

### 18.5. Tránh retry amplification

Nếu gateway, Orders coordinator, Payment SDK cùng retry 3 lần, số network attempts có thể tăng nhanh. Phải có retry ownership, deadline propagation và giới hạn toàn chuỗi, không để mỗi tầng tăng attempts vô kiểm soát.

## 19. Compensation là một workflow có thể thất bại, không phải nút Undo

### 19.1. Mỗi hành động bù trừ cần preconditions và kết quả

Ví dụ:

~~~text
Inventory.reserve(orderId) -> reservationId=RSV-81
Inventory.release(reservationId) -> release outcome
~~~

Nếu reservation đã hết hạn, `release` có thể là no-op hợp lệ. Nếu inventory đã được xuất kho, `release` có thể không còn là thao tác đúng. Cần mô tả **điều kiện và invariant sau bù trừ**, không chỉ tên API.

### 19.2. Không giả định compensation đảo ngược hoàn toàn

| Hành động gốc | Compensation có thể thực hiện | Giới hạn |
| --- | --- | --- |
| Giữ hàng | Release reservation | Hàng có thể đã được pick |
| Authorize payment | Void authorization | Provider có cửa sổ thời gian |
| Capture payment | Refund | Refund không đồng nghĩa undo capture |
| Đặt vận chuyển | Cancel shipment | Carrier có thể đã nhận hàng |
| Gửi email | Không có undo thực tế | Có thể gửi thông báo đính chính |

### 19.3. Công khai trạng thái đang khôi phục

~~~json
{
  "operationId":"OP-81",
  "state":"compensating",
  "phase":"reversing_payment",
  "updatedAt":"2026-11-27T08:03:30Z",
  "failure":{
    "code":"FULFILLMENT_REJECTED",
    "summary":"Shipment was not accepted."
  }
}
~~~

Khách hàng biết có vấn đề và hệ thống đang xử lý. Không cần hiện provider transaction reference, chi tiết nội bộ hay số tiền nếu caller không có quyền.

### 19.4. Compensation cần idempotency và reconciliation

Nếu refund request timeout, không tự gửi refund thứ hai với key khác. Cần provider-supported idempotency/reconciliation, transaction references và states cho outcome chưa biết.

### 19.5. Quy tắc terminal khi compensation thất bại

Một contract có thể quy định:

~~~text
failed = original intent not completed AND required compensations confirmed
requires_attention = cleanup/refund uncertain or manual handling required
~~~

Nếu chọn khác, phải định nghĩa rõ. **Không che còn nợ cleanup dưới nhãn `failed` chỉ để UI hết quay**.

## 20. Hủy quy trình là một command bất đồng bộ riêng

### 20.1. Cancel có thể không thể thực hiện ngay

Request:

~~~http
POST /v1/order-operations/OP-81/cancel HTTP/1.1
Authorization: Bearer <redacted>
Idempotency-Key: cancel-OP-81
Content-Type: application/json

{"reasonCode":"CUSTOMER_REQUEST"}
~~~

Response minh họa:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-operations/OP-81
Content-Type: application/json

{
  "operationId":"OP-81",
  "state":"cancelling"
}
~~~

Điều này có nghĩa lệnh hủy **đã được nhận**, không phải tất cả reservation/payment/shipment đã được bù trừ.

### 20.2. Cần định nghĩa khi nào cho cancel

| State hiện tại | Cancel command |
| --- | --- |
| queued | Có thể cancel ngay trước side effects |
| running | Có thể chuyển cancelling theo policy |
| waiting_external | Cần xác định remote outcome trước hoặc song song |
| compensating | Không mặc định tạo compensation thứ hai |
| succeeded | Thường yêu cầu workflow hậu mãi/return/refund riêng |
| failed/cancelled | Có thể trả current terminal state, không lặp side effects |

Đây là policy minh họa. Một hệ thống có thể hỗ trợ cancel sau succeeded bằng nghiệp vụ khác, nhưng **không dùng cùng command như thể chưa từng giao hàng**.

### 20.3. Cancel và complete có thể race

~~~text
T1: Fulfillment confirms accepted
T2: User requests cancel
T3: Coordinator receives events in opposite order
~~~

State machine phải xác định **winner/priority** theo version, transaction ordering và semantics. Một request cancel được accepted không nên tự đảm bảo shipment đã hủy khi provider vừa commit.

### 20.4. Nên có trạng thái "cancellation requested"

Nếu không thể rollback ngay, có thể:

~~~json
{
  "state":"cancelling",
  "cancelRequestedAt":"2026-11-27T08:01:55Z",
  "cancelOutcome":"pending"
}
~~~

Client không phải polling một endpoint riêng nếu operation resource đã đủ để thể hiện. Nếu có cancel operation riêng, phải document mối quan hệ giữa hai operations.

### 20.5. Quyền hủy và audit

Người có `orders:read` không tự có `orders:cancel`. Cancel command cần **authorization theo tenant, owner, role và resource state**. Audit nên lưu actor/action/time/policy decision với dữ liệu tối thiểu và chống lộ secret.

## 21. Concurrency: operation state phải có version và conditional transition

### 21.1. Hai workers cùng xử lý một operation

Worker A và B có thể cùng nhận event:

~~~text
A reads state=running, version=7
B reads state=running, version=7
A attempts payment
B attempts payment
~~~

Chỉ dùng status string trong memory không chặn duplicate side effects.

### 21.2. Compare-and-swap trên state version

Ví dụ:

~~~sql
UPDATE order_operations
SET state = 'waiting_external',
    phase = 'payment_confirmation',
    version = version + 1
WHERE operation_id = :operation_id
  AND version = :expected_version
  AND state = 'running';
~~~

Ứng dụng phải kiểm tra số dòng cập nhật. Nếu bằng 0, transition **không được áp dụng** vì version/state đã đổi, không được tiếp tục xử lý như thể đã claim thành công.

### 21.3. CAS trên DB không đủ nếu remote side effect đã gửi

Nếu A và B gửi Payment trước khi CAS, cả hai có thể tạo side effect dù chỉ một DB transition thành công. Do đó:

- Claim/fence trước khi gửi.
- Remote idempotency key theo **logical step**.
- Reconcile outcome sau timeout.
- Hạn chế concurrent dispatch.

### 21.4. Callback out-of-order

~~~text
Callback A: PaymentAuthorized(version 4)
Callback B: PaymentReversed(version 5)
Network delivers B before A
~~~

Không thể chỉ lấy “callback đến sau là mới nhất”. Dùng provider event sequence/version nếu có, các khóa business identity và reconciliation. Nếu provider không đảm bảo ordering, cần query authoritative provider state hoặc quy tắc hội tụ đã công bố.

### 21.5. ETag trên status resource

Nếu `GET /operations/OP-81` trả:

~~~http
ETag: "op-81-v7"
~~~

client có thể conditional GET, nhưng **không được** dùng ETag để tự gửi transition nghiệp vụ không được phép. Nếu API cho update trực tiếp operation resource (không thường được khuyến nghị cho workflow state), phải phân quyền và validate transition riêng.

## 22. Timeouts, deadlines và điểm chờ có thể quan sát

### 22.1. Deadline của HTTP khác deadline của workflow

~~~text
HTTP gateway timeout = 10 seconds
Payment provider timeout = 3 seconds per attempt
Order operation deadline = 15 minutes
Inventory reservation TTL = 20 minutes
~~~

Tất cả là **giả định minh họa**. Chúng khác nhau về mục đích. Khi HTTP timeout, workflow có thể vẫn còn chạy nếu contract cho phép.

### 22.2. Điểm chờ phải có lý do

Ví dụ:

~~~json
{
  "operationId":"OP-81",
  "state":"waiting_external",
  "phase":"inventory_partner",
  "wait":{
    "code":"PARTNER_CONFIRMATION_PENDING",
    "startedAt":"2026-11-27T08:00:20Z",
    "nextCheckAfterSeconds":30
  }
}
~~~

Không ghi exact provider credential, raw exception hay internal network addresses.

### 22.3. Chờ không có nghĩa worker cần giữ thread

Một long-running workflow nên có thể:

~~~text
persist state = waiting_external
schedule wakeup / await callback
release worker resources
resume later using durable operation ID
~~~

Không nhất thiết giữ HTTP request hoặc một thread bị block hàng giờ. Thiết kế này giúp chịu tải và phục hồi sau restart.

### 22.4. Timeouts có thể kích hoạt đối soát

Khi chờ Payment quá hạn:

~~~text
if provider outcome unknown:
  state = waiting_external/reconciling
  query provider by stable transaction reference
  do not create another payment intent with a new key
~~~

Nếu provider không có query API, có thể cần manual reconciliation với trạng thái **requires_attention**, không tự tuyên bố "failed".

### 22.5. Tránh deadline dài hơn reservation TTL một cách không chủ đích

Nếu Inventory reservation hết hạn sau 10 phút nhưng Payment có thể chờ 30 phút, workflow có thể nhận payment success khi hàng không còn được giữ. Cần **budget và compensation strategy** tương thích giữa các bước.

## 23. Dữ liệu nhất quán cuối và khả năng đọc qua nhiều hệ thống

### 23.1. Không hứa read-after-write mạnh nếu chưa có

Operation store nói:

~~~json
{"state":"succeeded","result":{"orderId":"ORD-81"}}
~~~

Nhưng search index/cached GET list có thể chưa thấy `ORD-81` ngay. Cần xác định:

- Order primary resource có được đọc ngay sau success không?
- Collection index có thể trễ bao lâu?
- Có consistency token/monotonic read guarantee không?
- Client nên ưu tiên `GET /orders/ORD-81` hay đợi search index?

### 23.2. Source-of-truth và read projection

~~~mermaid
flowchart LR
    E["Step events"] --> S["Durable operation store"]
    E --> R["Read projection/search index"]
    S --> A["GET operation status"]
    R --> B["GET orders collection"]
~~~

Hai read paths có thể có **độ mới dữ liệu khác nhau**. Nếu `GET operation` là authoritative state và list là eventually consistent, phải tài liệu hóa.

### 23.3. Dùng version để tránh lùi trạng thái

Một projection có thể nhận events:

~~~text
v9: succeeded
v8: waiting_external (arrives late)
~~~

Nếu projector ghi v8 đè v9, client thấy operation “quay ngược”. Dùng ordered sequence/version và idempotent update:

~~~sql
UPDATE operation_views
SET state = :new_state,
    version = :new_version
WHERE operation_id = :id
  AND version < :new_version;
~~~

Quy tắc này phù hợp khi event version thực sự **đơn điệu và so sánh được** cho một operation. Nếu hệ thống có nhiều producer độc lập dùng clocks khác, cần cơ chế ordering/hội tụ khác.

### 23.4. Không dùng updatedAt thay version nếu clock không đáng tin

Hai service có thể lệch giờ. `updatedAt` hữu ích cho UI và vận hành, nhưng không nhất thiết đủ để xác định event nào mới. **Logical version/sequence** thường chính xác hơn khi state được kiểm soát bởi một owner/coordinator.

### 23.5. Một operation có thể hoàn tất mà notification vẫn pending

Nếu Notification là best-effort:

~~~json
{
  "state":"succeeded",
  "result":{"orderId":"ORD-81"},
  "followUp":{
    "notificationState":"pending"
  }
}
~~~

Điều này đúng nếu hợp đồng định nghĩa notification **không thuộc điều kiện thành công bắt buộc**. Nếu không, nó phải nằm trong required steps. Tránh trộn các mục tiêu nghiệp vụ một cách mơ hồ.

## 24. Bảo mật, privacy và cô lập tenant của operation status

### 24.1. Operation ID không phải access token

Một client biết `OP-81` không có nghĩa được:

~~~http
GET /v1/order-operations/OP-81 HTTP/1.1
~~~

API phải xác minh principal và quyền theo **operation owner/tenant/resource**. ID khó đoán chỉ là biện pháp bổ trợ.

### 24.2. Worker dùng trusted tenant context

Operation record nên có tenant identifier được xác minh lúc tạo, và worker khi chạy lại:

~~~text
trusted operation tenant -> authorize local action/service call
~~~

Không lấy tenant từ webhook body hoặc client header không đáng tin để ghi sang tenant khác.

### 24.3. Step details có thể rò dữ liệu

Sai:

~~~json
{
  "phase":"payment",
  "providerToken":"secret",
  "failure":"card 4111... rejected by provider account ...",
  "internalHost":"payment-db.internal"
}
~~~

Status API chỉ nên công bố **code và thông tin phục vụ xử lý hợp lệ**. Debug data ở telemetry riêng, có redaction và quyền truy cập.

### 24.4. Authorization có thể thay đổi khi operation còn chạy

Giả sử user bị thu hồi quyền sau khi operation đã accepted:

- Có cho operation tiếp tục theo context ban đầu?
- Có ngừng các side effects chưa thực hiện?
- Có cho user đọc status nữa không?
- Có cho admin/owner mới tiếp quản không?

Không có câu trả lời chung; phải định nghĩa **revocation/delegation policy** và kiểm thử. Tránh biến token hết hạn thành lý do để **mất quyền quản trị hoặc cleanup operation**.

### 24.5. Status cache cũng cần tenant scope

Nếu `GET /operations/OP-81` là dữ liệu riêng tư, nên áp policy cache phù hợp (ví dụ `Cache-Control: no-store`). Redis/cache key phải scope theo trusted tenant và operation; **shared cache** không được trả status ACME cho BETA.

### 24.6. Webhook và callback authentication

Provider callback có thể cập nhật operation state, nên phải:

- Xác minh signature/mTLS/credential theo provider.
- Ánh xạ provider reference tới operation có thật.
- Chặn replay/tampering theo contract.
- Không tin `tenantId` tự khai trong payload.
- Xử lý duplicate/out-of-order callbacks an toàn.

Nếu một callback giả có thể chuyển operation sang `succeeded`, state machine dù đẹp vẫn sai.

## 25. Observability có hai tầng: customer-visible và operator-visible

### 25.1. Tầng công khai cho client

Client có thể cần:

~~~json
{
  "operationId":"OP-81",
  "state":"waiting_external",
  "phase":"payment_confirmation",
  "updatedAt":"2026-11-27T08:01:00Z",
  "version":9,
  "nextPollAfterSeconds":10
}
~~~

Tập trung vào **kết quả, tiến độ, hành động cần làm**, không lộ secrets hay nội bộ.

### 25.2. Tầng vận hành cho on-call

Operator dashboard có thể cần:

- Step name/state, attempt count, next retry.
- Queue age và outbox backlog.
- Provider error category, latency, rate limits.
- Correlation ID, trace ID, operation ID.
- Lịch sử transitions và lease owner.
- Compensation/reconciliation age.

Quyền xem dashboard cần riêng. **Không đưa toàn bộ dữ liệu operator vào JSON status công khai**.

### 25.3. Correlation ID không tự bảo đảm trạng thái chính xác

Trace/logs có thể thiếu do sampling/export. **Operation DB** và event history đáng tin mới quyết định trạng thái workflow. Correlation ID chỉ giúp nối yêu cầu qua services.

### 25.4. Structured log cho transitions

~~~json
{
  "timestamp":"2026-11-27T08:00:32Z",
  "level":"INFO",
  "service":"order-coordinator",
  "operation_id":"OP-81",
  "correlation_id":"corr-81",
  "trace_id":"4bf92f3577b34da6a3ce929d0e0e4736",
  "transition":"payment_authorization.waiting_external",
  "operation_version":7,
  "attempt":2,
  "reason_code":"PROVIDER_OUTCOME_PENDING"
}
~~~

Không log raw token/card/customer payload. Với multitenancy, log access phải có chính sách riêng, không tin tenant ID từ client-supplied baggage.

### 25.5. Metrics thiết yếu

| Metric/SLI | Trả lời |
| --- | --- |
| `workflow_started_total` | Có bao nhiêu yêu cầu hợp lệ được tiếp nhận? |
| `workflow_terminal_total{state}` | Tỷ lệ succeeded/failed/cancelled? |
| `workflow_duration_seconds` | End-to-end time từ accepted đến terminal? |
| `workflow_state_age_seconds` | Operation nào mắc kẹt lâu ở một trạng thái? |
| `workflow_step_attempts_total` | Có retry amplification? |
| `workflow_compensation_pending` | Có cleanup tồn đọng? |
| `outbox_oldest_event_age_seconds` | Event publishing đang trễ? |
| `queue_message_age_seconds` | Broker/consumer đang lag? |
| `reconciliation_backlog` | Bao nhiêu outcome chưa rõ? |

Tránh dùng `operationId`, `orderId`, `traceId` làm **metric labels cardinality cao**. Những ID này phù hợp logs/traces/exemplars hoặc queries có quyền.

## 26. Performance và capacity: workflow trạng thái nhiều không có nghĩa giữ tài nguyên lâu

### 26.1. Bước chờ nên release worker

Không cần một thread chạy 30 phút chỉ để đợi Payment callback. Persist wait state và schedule wakeup giúp giảm CPU/memory.

### 26.2. Status endpoint cần phục vụ được polling

Nên cân nhắc:

- Efficient indexed lookup theo operation ID + tenant.
- Bounded snapshot size; không trả toàn bộ attempt log mỗi lần.
- Pagination cho history.
- Conditional GET nếu cache policy cho phép.
- Request rate limit, retry hint, jitter.

### 26.3. Backpressure khi downstream chậm

Nếu Payment chậm:

~~~text
inbound order rate > payment throughput
       -> growing queue
       -> growing operation waiting time
~~~

API không nên tiếp nhận vô hạn nếu không thể đảm bảo xử lý trong giới hạn đã công bố. Có thể dùng admission control, `429`/`503` và `Retry-After`, hoặc quota theo tenant.

### 26.4. Thời gian nằm trong hàng đợi là một phần trải nghiệm

Không đo chỉ CPU time của worker:

~~~text
workflow total latency =
  queue delay + step execution + external waiting +
  retries/backoff + compensation (if any)
~~~

Nếu user chờ 10 phút nhưng services chỉ xử lý tích lũy 2 giây, nguyên nhân vẫn là latency end-to-end.

### 26.5. Giới hạn trạng thái tồn đọng và cleanup

Một hệ thống lâu dài cần:

- Retention policy cho operation terminal/history.
- Dead-letter/reconciliation queue rõ owner.
- Alert cho state age quá hạn.
- Khả năng retry/cancel/recover theo policy.
- Cleanup của reservation/payment references có kiểm soát.

Không xóa operation chưa terminal chỉ để giải phóng dung lượng mà không xử lý side effects.

## 27. Ví dụ OpenAPI 3.1: khởi tạo, theo dõi và hủy workflow

Đây là đặc tả minh họa cho **Orders API**. Trọng tâm là **operation status như một tài nguyên** và các trạng thái trung gian mà client hiểu được. Các quy tắc authorization, idempotency và transactional side effects vẫn phải được thực thi trong runtime.

### 27.1. Hợp đồng mẫu

~~~yaml
openapi: 3.1.0
info:
  title: Asynchronous Order Workflow API
  version: 1.0.0
  description: >
    API chấp nhận yêu cầu tạo đơn và cung cấp operation
    resource để xem trạng thái các bước xử lý liên hệ nhiều hệ thống.

servers:
  - url: https://api.example.com

security:
  - bearerAuth: []

paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Accept order creation workflow
      description: >
        Validates input, authorization and idempotency scope.
        On durable acceptance returns 202 with operation status URL.
        202 does not mean the Order resource is completed.
      parameters:
        - $ref: '#/components/parameters/IdempotencyKey'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
            examples:
              normalOrder:
                value:
                  customerId: CUS-81
                  items:
                    - sku: BOOK-42
                      quantity: 2
      responses:
        '202':
          description: Order creation operation durably accepted
          headers:
            Location:
              description: URI of the operation status resource
              schema:
                type: string
            Retry-After:
              description: Suggested delay before a status poll
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderOperation'
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/UnprocessableContent'
        '429':
          $ref: '#/components/responses/TooManyRequests'
        '503':
          $ref: '#/components/responses/Unavailable'

  /v1/order-operations/{operationId}:
    parameters:
      - $ref: '#/components/parameters/OperationId'

    get:
      operationId: getOrderOperation
      summary: Get current durable workflow state
      description: >
        Returns an authorized snapshot. The caller must have
        permission to view the operation within its tenant.
        The result may include intermediate states and failure codes.
      parameters:
        - name: If-None-Match
          in: header
          required: false
          description: Conditional read using an earlier operation ETag
          schema:
            type: string
      responses:
        '200':
          description: Current operation status
          headers:
            ETag:
              description: Validator of this status representation
              schema:
                type: string
            Retry-After:
              description: Suggested next poll delay when not terminal
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderOperation'
        '304':
          description: Not modified under conditional request; no body
          headers:
            ETag:
              description: Current representation validator
              schema:
                type: string
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'

  /v1/order-operations/{operationId}/cancel:
    parameters:
      - $ref: '#/components/parameters/OperationId'
    post:
      operationId: requestOrderOperationCancellation
      summary: Request cancellation
      description: >
        Accepting cancellation does not guarantee that all
        external side effects have already been reversed.
      parameters:
        - $ref: '#/components/parameters/IdempotencyKey'
      requestBody:
        required: false
        content:
          application/json:
            schema:
              type: object
              properties:
                reasonCode:
                  type: string
                  enum: [CUSTOMER_REQUEST, DUPLICATE_INTENT, OTHER]
      responses:
        '202':
          description: Cancellation requested; watch operation status
          headers:
            Location:
              description: URI of the operation status resource
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderOperation'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '409':
          $ref: '#/components/responses/Conflict'

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer

  parameters:
    OperationId:
      name: operationId
      in: path
      required: true
      description: Opaque operation identifier
      schema:
        type: string
        minLength: 1
      example: OP-81

    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      description: >
        Stable key for one logical intent in a scoped retention window.
        Reuse with incompatible normalized input is rejected.
      schema:
        type: string
        minLength: 8
        maxLength: 255
      example: order-create-intent-81

  schemas:
    OrderLine:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
      additionalProperties: false

    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
          minLength: 1
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderLine'
      additionalProperties: false

    OperationStep:
      type: object
      required: [name, state]
      properties:
        name:
          type: string
        state:
          type: string
          enum:
            - not_started
            - running
            - waiting_external
            - outcome_unknown
            - succeeded
            - failed
            - compensating
            - compensated
        attempts:
          type: integer
          minimum: 0

    OperationFailure:
      type: object
      required: [code]
      properties:
        code:
          type: string
        summary:
          type: string
        retryable:
          type: boolean

    OperationResult:
      type: object
      required: [resourceType, href]
      properties:
        resourceType:
          type: string
          enum: [order]
        orderId:
          type: string
        href:
          type: string

    OperationLinks:
      type: object
      required: [self]
      properties:
        self:
          type: string
        result:
          type: string
        cancel:
          type: string

    OrderOperation:
      type: object
      required: [operationId, type, state, version, createdAt, updatedAt, links]
      properties:
        operationId:
          type: string
        type:
          type: string
          enum: [order.create]
        state:
          type: string
          enum:
            - queued
            - running
            - waiting_external
            - requires_action
            - compensating
            - cancelling
            - requires_attention
            - succeeded
            - failed
            - cancelled
        phase:
          type: string
        version:
          type: integer
          minimum: 1
        createdAt:
          type: string
          format: date-time
        updatedAt:
          type: string
          format: date-time
        finishedAt:
          type: string
          format: date-time
        nextPollAfterSeconds:
          type: integer
          minimum: 1
        steps:
          type: array
          items:
            $ref: '#/components/schemas/OperationStep'
        failure:
          $ref: '#/components/schemas/OperationFailure'
        result:
          $ref: '#/components/schemas/OperationResult'
        links:
          $ref: '#/components/schemas/OperationLinks'

    Problem:
      type: object
      properties:
        type: {type: string}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
      additionalProperties: true

  responses:
    BadRequest:
      description: Malformed request or invalid parameters
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Unauthorized:
      description: Missing or invalid authentication
      headers:
        WWW-Authenticate:
          description: Authentication challenge
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Forbidden:
      description: Caller not authorized for the action or operation
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    NotFound:
      description: Operation not found or not visible
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Conflict:
      description: Conflicting state or incompatible idempotency replay
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    UnprocessableContent:
      description: Semantically invalid creation input
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    TooManyRequests:
      description: Admission limit or rate limit reached
      headers:
        Retry-After:
          description: Retry delay or HTTP-date when supplied
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
    Unavailable:
      description: Service temporarily unable to accept new work
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
~~~

### 27.2. Những gì đặc tả đã nói

| Operation | Thông tin công bố |
| --- | --- |
| POST orders | JSON input, `Idempotency-Key`, 202 + Location, lỗi 4xx/503 |
| GET operation | Snapshot hiện hành, ETag/304, authz và tenant |
| POST cancel | Lệnh yêu cầu hủy, 202 khi chấp nhận, 409 khi conflict |
| Operation schema | State, phase, steps, version, timestamps, result/failure |
| Security | Bearer authentication ở các operations |

### 27.3. Những gì đặc tả không tự đảm bảo

- Payment provider có thực hiện idempotency không.
- Workflow store có bền vững trước khi trả 202 không.
- Step transitions có atomic CAS không.
- Worker có làm sai tenant không.
- Trạng thái `requires_attention` có cơ chế hỗ trợ vận hành không.
- Webhook có bị trễ/trùng không.

Các điều này cần **thiết kế runtime, bảo đảm của downstream và kiểm thử hành vi**. Đừng cho rằng code generator hoặc OpenAPI validator đã kiểm chứng hệ thống phân tán.

### 27.4. Error contract khác terminal failure

Một `POST /orders` có thể trả `422` vì JSON nghiệp vụ chưa hợp lệ **trước khi tạo operation**. Nhưng nếu đã chấp nhận workflow rồi Payment decline, `GET operation` có thể trả **HTTP 200 với `state:"failed"`** vì status resource đã được đọc thành công.

Không bắt GET status trả HTTP 500 mỗi khi **business operation** thất bại. HTTP 200 trả snapshot hợp lệ và body `failed` là hai tầng ý nghĩa khác nhau.

### 27.5. Quản lý enum tương thích

Nếu thêm `waiting_partner_manual_review` vào trạng thái response, generated SDK cũ có thể gặp unknown enum. Có thể:

- Định nghĩa enum extensibility/unknown handling từ đầu.
- Dùng compatibility representation/version mới khi đổi nghĩa quan trọng.
- Test với SDK versions còn hỗ trợ.

Không tự đổi nghĩa `succeeded` từ “đã thanh toán và tạo shipment” sang “đã enqueue” trong cùng contract.

## 28. Case study: một đơn hàng bị timeout ở Payment nhưng vẫn có thể hoàn thành

### 28.1. Bối cảnh

Một shop B2B dùng Orders API. Business requirement:

1. Mỗi yêu cầu tạo đơn chỉ tạo **một order** nếu idempotency key không đổi.
2. Phải giữ hàng rồi xác nhận thanh toán trước khi yêu cầu giao vận.
3. Nếu fulfillment không thể tạo, phải xử lý **compensation có thể kiểm chứng**.
4. Client nhìn thấy trạng thái trung gian và biết khi nào nên kiểm tra lại.
5. Không tiết lộ Payment provider secrets cho client.

Request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Idempotency-Key: acme-order-create-81
X-Correlation-ID: corr-order-81
Content-Type: application/json

{
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-operations/OP-81
Retry-After: 3
X-Correlation-ID: corr-order-81
Content-Type: application/json

{
  "operationId":"OP-81",
  "type":"order.create",
  "state":"queued",
  "version":1,
  "createdAt":"2026-11-27T08:00:00Z",
  "updatedAt":"2026-11-27T08:00:00Z",
  "links":{"self":"/v1/order-operations/OP-81"}
}
~~~

### 28.2. Bước 1 — Inventory giữ hàng

Coordinator claim operation:

~~~text
OP-81 queued (v1)
   -> running/inventory_reservation (v2)
~~~

Inventory trả reservation ID:

~~~json
{
  "reservationId":"RSV-81",
  "state":"reserved",
  "expiresAt":"2026-11-27T08:20:00Z"
}
~~~

Coordinator persist step checkpoint:

~~~json
{
  "operationId":"OP-81",
  "state":"running",
  "phase":"payment_authorization",
  "version":3,
  "steps":[
    {"name":"inventory_reservation","state":"succeeded","attempts":1},
    {"name":"payment_authorization","state":"running","attempts":1},
    {"name":"fulfillment_request","state":"not_started","attempts":0}
  ]
}
~~~

### 28.3. Bước 2 — Payment timeout, outcome chưa biết

Payment Service đã gửi yêu cầu đến provider nhưng mất response:

~~~text
T+00s: Payment request sent with stable key OP-81:payment
T+03s: HTTP timeout observed
T+04s: Provider may have committed authorization
T+05s: Coordinator persists outcome_unknown
~~~

**Không làm**:

~~~text
payment request timed out
  -> send a new charge with another key
  -> mark order failed immediately
~~~

**Nên làm theo hợp đồng phù hợp**:

~~~json
{
  "operationId":"OP-81",
  "state":"waiting_external",
  "phase":"payment_reconciliation",
  "version":4,
  "steps":[
    {"name":"inventory_reservation","state":"succeeded","attempts":1},
    {"name":"payment_authorization","state":"outcome_unknown","attempts":1},
    {"name":"fulfillment_request","state":"not_started","attempts":0}
  ],
  "nextPollAfterSeconds":10
}
~~~

Client biết **không cần bấm mua lại**, mà tiếp tục poll operation.

### 28.4. Bước 3 — Reconciliation xác nhận thanh toán

Coordinator dùng provider reference/query API:

~~~text
Payment lookup by stable operation reference:
  provider_status = authorized
  authorization_id = PAY-AUTH-81
~~~

Ghi checkpoint:

~~~text
OP-81 v4 -> v5
payment_authorization = succeeded
phase = fulfillment_request
~~~

Provider reference nên được lưu ở backend với controls; không bắt client phải biết nó.

### 28.5. Bước 4 — Fulfillment accept

~~~json
{
  "shipmentRequestId":"SHP-81",
  "state":"accepted"
}
~~~

Coordinator chỉ set `succeeded` khi đã thỏa đúng **invariants**:

~~~json
{
  "operationId":"OP-81",
  "type":"order.create",
  "state":"succeeded",
  "phase":"completed",
  "version":7,
  "createdAt":"2026-11-27T08:00:00Z",
  "updatedAt":"2026-11-27T08:02:15Z",
  "finishedAt":"2026-11-27T08:02:15Z",
  "result":{
    "resourceType":"order",
    "orderId":"ORD-81",
    "href":"/v1/orders/ORD-81"
  },
  "steps":[
    {"name":"inventory_reservation","state":"succeeded","attempts":1},
    {"name":"payment_authorization","state":"succeeded","attempts":1},
    {"name":"fulfillment_request","state":"succeeded","attempts":1}
  ],
  "links":{
    "self":"/v1/order-operations/OP-81",
    "result":"/v1/orders/ORD-81"
  }
}
~~~

Không cần chờ Notification Service gửi email nếu đó là **best-effort** tách khỏi điều kiện hoàn tất.

### 28.6. Nếu Fulfillment từ chối

Nhánh thay thế:

~~~mermaid
sequenceDiagram
    participant O as Coordinator
    participant I as Inventory
    participant P as Payment
    participant F as Fulfillment
    O->>I: Reserve
    I-->>O: Reserved RSV-81
    O->>P: Authorize
    P-->>O: Authorized PAY-81
    O->>F: Create shipment
    F-->>O: Rejected
    Note over O: state=compensating
    O->>P: Void authorization
    P-->>O: Void confirmed
    O->>I: Release reservation
    I-->>O: Release confirmed
    Note over O: state=failed after required cleanup
~~~

Nếu void timeout và không biết kết quả, state phải giữ `compensating` hoặc `requires_attention` theo policy. **Không trả final failed với ngụ ý mọi side effects đã hoàn tác** nếu chưa xác minh.

### 28.7. Nếu client gửi POST lại

Client không nhận response 202 đầu tiên do mất kết nối. Nó retry:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <redacted>
Idempotency-Key: acme-order-create-81
Content-Type: application/json

{"customerId":"CUS-81","items":[{"sku":"BOOK-42","quantity":2}]}
~~~

Server theo **policy idempotency** trả cùng operation hoặc kết quả tương ứng đã lưu. Không tạo order/payment intent mới. Nếu cùng key nhưng body mang ý định khác, có thể từ chối với 409 theo contract.

### 28.8. Quan sát mà không lộ dữ liệu

Public status không hiển thị:

~~~text
payment provider access token
raw credit card
supplier internal API hostname
stack trace
exact fraud/risk policy details
~~~

Operator có thể truy vấn structured logs theo:

~~~text
correlation_id=corr-order-81
operation_id=OP-81
trace_id=<current trace>
event_id=<outbox event>
~~~

Traces có thể thiếu do sampling. **Operation store** vẫn xác định kết quả nghiệp vụ.

### 28.9. Phân biệt ba sự thật từ cùng một incident

| Nguồn | Quan sát | Diễn giải |
| --- | --- | --- |
| HTTP attempt đầu | Timeout/504 | Client không nhận response kịp |
| Trace span Payment | Timeout | Kết quả RPC không chắc chắn |
| Operation store cuối | Succeeded | Workflow hoàn tất theo nguồn sự thật |

Từ HTTP 504 không thể kết luận “khách chưa đặt hàng”. Vì thế status API và idempotency là phần bắt buộc của **hợp đồng độ tin cậy**.

## 29. Ma trận contract tests cho workflow nhiều bước

Test phải xác nhận **trạng thái, invariant, side effects và hành vi client**, không chỉ JSON khớp schema.

### 29.1. Cases khởi tạo và status API

| Case | Tác động | Kỳ vọng |
| --- | --- | --- |
| 1 | POST hợp lệ, worker chưa chạy | 202, operation tồn tại bền vững |
| 2 | POST body invalid | 400/422 theo contract, không tạo operation sai |
| 3 | Không token | 401 với challenge phù hợp |
| 4 | User không có quyền tạo | 403/404 theo policy, không side effect |
| 5 | Cùng key + cùng intent retry | Không tạo operation/order trùng |
| 6 | Cùng key + khác intent | 409 hoặc lỗi tương ứng đã công bố |
| 7 | GET operation queued | 200 với snapshot đúng |
| 8 | GET operation running | Có phase/updatedAt/version phù hợp |
| 9 | GET waiting_external | Không hiển thị final success/failure giả |
| 10 | GET operation succeeded | Result link đúng, Order có thể tra cứu theo contract |
| 11 | GET operation failed | Mã failure có cấu trúc, không lộ secret |
| 12 | GET operation terminal cũ | Phù hợp retention/404/410 policy |
| 13 | Conditional GET ETag khớp | 304 không body; vẫn AuthZ |
| 14 | Quá tải khi POST | Admission response đúng, không silently drop |

### 29.2. Cases state machine

| Case | Kỳ vọng |
| --- | --- |
| 15 | queued → running | Worker claim hợp lệ |
| 16 | running → waiting_external | Persist pending outcome trước khi giải phóng worker |
| 17 | waiting_external → running | Chỉ khi có callback/reconciliation hợp lệ |
| 18 | running → succeeded | Mọi required-step invariants đã đúng |
| 19 | failed provider step | Đúng compensation/retry branch |
| 20 | compensation chưa xác nhận | Không tự tuyên bố cleanup xong |
| 21 | succeeded nhận callback cũ | Không quay về running |
| 22 | Event v8 đến trước v7 | Projection không lùi state/version |
| 23 | Unknown/new step state | Fail-safe, không silently mark success |
| 24 | Operation with manual action | Client có action code/link được phép |
| 25 | Best-effort notification failed | Không phá order success nếu contract tách |

### 29.3. Cases retry, crash và duplicate

| Case | Kỳ vọng |
| --- | --- |
| 26 | Worker crash trước gửi provider | Resume an toàn |
| 27 | Worker crash sau provider commit trước checkpoint | Reconcile/dedup, không duplicate charge |
| 28 | Message redelivery | Local side effect không apply trái policy |
| 29 | Publisher crash sau publish | Consumer xử lý duplicate event |
| 30 | Payment HTTP timeout unknown | Không tạo charge mới bằng key mới |
| 31 | Reconciliation provider success | Step tiến tới succeeded |
| 32 | Reconciliation provider declined | Retry/compensate theo policy |
| 33 | Retry budget hết nhưng outcome chưa biết | Giữ state unresolved, không fake failed |
| 34 | Lease expires, 2 workers chạy | CAS/fencing + remote idempotency |
| 35 | Queue delay vượt SLO | State/metrics/alert thể hiện |

### 29.4. Cases cancellation và authorization

| Case | Kỳ vọng |
| --- | --- |
| 36 | Cancel queued | Ngăn side effects sau cancel nếu có thể |
| 37 | Cancel đang chạy | State cancelling, cleanup được theo dõi |
| 38 | Cancel race với success | Theo policy/consistency không mâu thuẫn |
| 39 | Cancel operation terminal | Không tạo side effect trùng |
| 40 | Caller khác tenant GET operation | Deny, không lộ trạng thái |
| 41 | Caller thiếu cancel permission | Deny, operation giữ nguyên |
| 42 | Webhook callback giả | Không làm state succeeded |
| 43 | Callback duplicate/out-of-order | Không phá version/invariants |
| 44 | Cached GET status xuyên user | Không lộ dữ liệu tenant khác |

### 29.5. Cases observability và delivery

| Case | Kỳ vọng |
| --- | --- |
| 45 | Transition sang waiting_external | Log/metric đủ điều tra |
| 46 | Compensation kéo dài | Pending age alert |
| 47 | Event v9 trước v8 | Webhook consumer giữ state mới nhất |
| 48 | Webhook không nhận được | GET status vẫn cho trạng thái đúng |
| 49 | Broker mất kết nối | Outbox giữ event và retry |
| 50 | Tracing backend down | Business API không phụ thuộc telemetry đồng bộ |
| 51 | Polling nhiều client | Rate limit/backoff/throttle đúng |
| 52 | Operation success nhưng search index lag | Client có đường read đúng/consistency được công bố |

### 29.6. Phải có positive controls

Nếu test chỉ kiểm tra "người không có quyền GET status bị 404", một server trả 404 cho **mọi caller** vẫn pass. Test phải chứng minh:

~~~text
owner + own operation -> 200
tenant manager + allowed operation -> 200
other tenant + operation -> 403/404 according to contract
anonymous + operation -> 401
~~~

### 29.7. Kiểm thử state đúng sau mỗi lỗi

Một case denial phải assert **không có side effect**:

~~~text
before:
  operation.version = 7
  paymentCaptureCount = 1
  outboxOrderCreatedCount = 1

unauthorized cancel request
  -> expected 403/404

after:
  operation.version = 7
  paymentCaptureCount = 1
  outboxOrderCreatedCount = 1
~~~

Khi một request hợp lệ trả 202, chỉ assert response 202 chưa đủ. Phải kiểm tra **durable operation record** và recovery path.

## 30. Kiểm thử fault injection và race conditions

### 30.1. Chèn lỗi ở mỗi ranh giới

Một chuỗi workflow có các điểm đứt:

~~~text
HTTP ingress
operation DB commit
outbox commit
broker publish
worker claim
provider HTTP request
provider response
step checkpoint commit
status projection
webhook delivery
~~~

Mỗi vị trí có failure mode riêng. Test nên kích hoạt **crash/timeout** trước và sau commit ở những ranh giới quan trọng.

### 30.2. Test sau commit nhưng trước response

Kịch bản:

~~~text
1. Payment provider confirms charge
2. Network drops provider response
3. Coordinator records outcome_unknown
4. Worker reconciles by provider reference
5. No second charge is created
6. Operation eventually reaches valid state
~~~

Đây là kiểm thử đặc biệt quan trọng cho financial operations; không chỉ thử network fail **trước** khi gửi request.

### 30.3. Test process restart

~~~text
1. POST returns 202 + OP-81
2. Worker starts inventory reservation
3. Kill worker process after reserve confirmed
4. Restart worker with same operation store
5. Recovery identifies reservation reference and continues safely
6. GET /operations/OP-81 stays available
~~~

Không mô phỏng bằng cách xóa toàn DB rồi gọi là recovery; test phải giữ **durable state** và cho process thực sự restart.

### 30.4. Test worker overlap

Hai workers nhận cùng message:

~~~text
Worker A claim v7 -> succeeds
Worker B claim v7 -> CAS fails
Worker A provider step -> may continue
Worker B must not dispatch duplicate side effect
~~~

Nếu side effect được gửi trước CAS, test sẽ phát hiện vấn đề. Nhưng **remote idempotency** vẫn cần cho trường hợp worker A crash sau dispatch.

### 30.5. Test cancel/complete concurrency

Cho hai luồng:

~~~text
Thread 1: FulfillmentAccepted callback
Thread 2: CancelOrder command
~~~

Chạy nhiều thứ tự arrival/commit, assert terminal state phù hợp policy và **không có trạng thái impossible** như `cancelled` trong khi shipment đã được giao không thể hủy mà không được ghi nhận.

### 30.6. Test callback sai thứ tự

~~~text
PaymentAuthorized(v5)
PaymentReversed(v6)
Replay PaymentAuthorized(v5)
~~~

Sau replay, state không được thành `payment_authorized` nếu nguồn đã xác nhận reversal theo sequence. Nếu provider không có version, test phải xác minh reconciliation logic lấy authoritative state.

### 30.7. Test retention

Sau thời hạn lưu operation:

- Client có bị 404 hay 410?
- `orderId` đã thành công còn tra cứu được không?
- Idempotency key retention khác operation retention thế nào?
- Có nguy cơ tạo side effect mới khi retry quá muộn?

Hợp đồng cần phân biệt các thời hạn; đừng xóa cả operation và idempotency records tùy tiện khiến retry cũ trở thành charge mới.

## 31. Playbook vận hành khi workflow bị kẹt ở trạng thái trung gian

### 31.1. Dấu hiệu và ngưỡng cảnh báo

Ví dụ:

~~~text
workflow_state_age_seconds{state="waiting_external"} p99 > 20 minutes
reconciliation_backlog increasing
payment_provider_timeouts increasing
outbox_oldest_event_age_seconds increasing
~~~

Không nên phát alarm dựa trên `state="waiting_external"` đơn thuần nếu chờ 15 phút là bình thường. Alert phải gắn với **expected duration và SLO của từng phase**.

### 31.2. Thứ tự chẩn đoán

1. Xác định `operationId`, tenant, phase, version, last update.
2. Xem lịch sử transitions và step checkpoints từ nguồn bền vững.
3. Tìm correlation ID/trace ID theo log; kiểm tra có spans thiếu do sampling không.
4. Phân biệt **đang chờ đúng quy trình** với **mắc kẹt vì worker/queue**.
5. Kiểm tra outbox backlog, broker lag, worker leases, DLQ.
6. Với provider timeout, **đối soát authoritative provider outcome** trước khi retry.
7. Kiểm tra reservation TTL, compensation deadlines và side effects còn tồn tại.
8. Chọn recovery action đã hỗ trợ và có authorization/audit.
9. Xác minh state sau recovery, không chỉ thấy command trả 200.
10. Tạo regression test và cập nhật runbook.

### 31.3. Các nhóm nguyên nhân thường gặp

| Dấu hiệu | Nguyên nhân có thể | Hành động an toàn |
| --- | --- | --- |
| queued quá lâu | Không có worker hoặc broker lag | Kiểm tra queue/leases; không enqueue trùng vô hạn |
| running nhưng version không đổi | Worker crash hoặc deadlock | Kiểm tra lease, restart an toàn |
| waiting_external quá lâu | Callback mất hoặc provider chậm | Query provider, reconcile |
| compensating quá lâu | Void/refund/release chưa xác nhận | Theo dõi compensation reference, escalation |
| requires_action lâu | Người dùng/đối tác chưa hoàn thành | Nhắc theo policy, deadline rõ |
| succeeded nhưng list chưa có order | Read projection/search index lag | Kiểm tra consistency contract |
| failed nhưng còn reservation | Compensation sai hoặc chưa xong | Không tuyên bố cleanup hoàn tất |

### 31.4. Manual retry cần là command được kiểm soát

Không nên cho support sửa database trực tiếp:

~~~sql
UPDATE order_operations
SET state='succeeded'
WHERE id='OP-81';
~~~

vì có thể bypass invariants và không thực hiện side effects cần thiết. Tốt hơn có **recovery operation** được phân quyền và audit:

~~~http
POST /internal/operations/OP-81/reconcile HTTP/1.1
Authorization: Bearer <authorized-operator-token>
~~~

Đây chỉ là endpoint nội bộ giả định; khi recovery, cần verify actor, permission, current state/version và references. Không thêm endpoint này vào public API nếu không có nhu cầu và cơ chế an toàn.

### 31.5. Không dùng trace status làm quyết định cuối

Traces có thể báo timeout/ERROR sau khi provider đã commit. **Operation store và authoritative provider state** quyết định workflow phải tiếp tục, bù trừ hay can thiệp.

### 31.6. SLO nên có nhiều chiều

Một API có thể đáp ứng p99 **thời gian HTTP nhận request** nhưng tệ ở p99 **thời gian hoàn tất workflow**. Theo dõi tối thiểu:

- Thời gian accepted → terminal.
- Tỷ lệ succeeded/failed/needs-attention.
- Số operations quá hạn ở từng phase.
- Tỷ lệ compensation thành công và thời gian cleanup.
- Thời gian đối soát unknown outcomes.
- Khả năng truy vấn status ngay cả khi worker/downstream lỗi.

## 32. Những sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Trả 202 nhưng không có status URL | Client không biết theo dõi | Operation resource + Location |
| Trả 201 khi chỉ mới enqueue | Client tưởng Order đã tạo | Phân biệt resource created vs accepted command |
| Chỉ có `processing` chung | Không biết chờ bước nào | Phase/step states có nghĩa |
| Dùng percent hoàn tất theo số bước | Hiểu sai ETA và trạng thái chờ | Phase, wait reason, real units |
| Xem HTTP timeout là business failed | Retry tạo side effect trùng | Outcome unknown + reconcile |
| Dùng trace ID làm operation ID | Trace sampling/retention làm mất trạng thái | Durable operation ID |
| Cùng retry key dùng cho nhiều hành động | Lẫn intended effects | Scope theo logical step |
| Tuyên bố exactly-once khi broker redeliver | Duplicate consumer side effects | Dedup + local transaction + remote idempotency |
| Ghi DB rồi publish event không có outbox | Lost event hoặc orphan side effect | Transactional outbox |
| Chỉ lưu state trong RAM | Mất progress khi crash | Durable operation/checkpoints |
| Worker lease nhưng không fence | Worker cũ vẫn ghi sau expiry | CAS/fencing + remote idempotency |
| Callback đến sau được coi mới hơn | State quay ngược | Version/reconciliation |
| Set `succeeded` trước khi required steps confirm | False success | Business invariants |
| Compensation được coi như rollback tự động | Refund/cancel không thể đảo hoàn toàn | Compensation states, reconcile |
| Mark failed khi cleanup còn unknown | Ẩn nghĩa vụ phục hồi | requires_attention/compensating |
| Cancel response 202 được coi hủy xong | Shipment/payment vẫn chạy | Cancelling state và status |
| Operation terminal quay lại running | Event trễ phá state | Versioned transition rules |
| Polling GET kích hoạt lại payment | Đọc status tạo side effect | Read-only status endpoint |
| Poll quá dày không jitter | Thundering herd | Retry hints, backoff, quota |
| Webhook thay thế hoàn toàn status GET | Mất sự kiện không thể đối soát | Durable GET snapshot |
| Event version v7 ghi đè v8 | UI lùi trạng thái | Monotonic version |
| Notification best-effort làm hỏng order success | Trộn hai mục tiêu | Tách workflow phụ |
| Chỉ đo worker CPU, bỏ queue dwell | Bỏ sót latency trải nghiệm | End-to-end metrics |
| Đổi enum state không xem SDK cũ | Client parse sai | Compatibility testing |
| Lộ raw provider error trong status | Lộ secrets/PII | Public error code và safe summary |
| Operation ID đoán khó được coi là AuthZ | Cross-tenant status disclosure | Tenant/resource permission |
| Background worker tin tenantId từ message body | Confused deputy | Trusted operation context |
| Xóa trạng thái trước retention/cleanup | Retry không nhận ra intent cũ | Retention policy gắn idempotency |
| Cố dùng distributed SQL transaction với provider ngoài | Giả định không thể đạt | Saga + local transactions |
| Không test crash sau remote commit | Lỗi trùng tài chính trong production | Fault injection hai phía commit |
| Manual SQL sửa thành succeeded | Bypass invariants/audit | Recovery command được kiểm soát |

## 33. Bài tập tình huống và gợi ý lời giải

### Bài 1 — 202 có nghĩa gì?

Client POST tạo đơn, server trả 202 và operation ID. Có thể hiện “Đơn hàng đã hoàn tất” không?

**Gợi ý:** Không. 202 chỉ nói server đã tiếp nhận; client cần theo dõi operation tới trạng thái thành công theo contract.

### Bài 2 — Trạng thái tổng và trạng thái bước

Operation `waiting_external`, Inventory `succeeded`, Payment `outcome_unknown`. Đây có mâu thuẫn không?

**Gợi ý:** Không. Operation chờ xác nhận Payment; step states giải thích vì sao.

### Bài 3 — Phần trăm tiến độ

Hai trong ba steps xong, step cuối chờ đối tác ba ngày. Có nên hiển thị 67% và hứa còn một phút?

**Gợi ý:** Không. Dùng phase/wait reason và chỉ hiển thị ETA nếu có cơ sở.

### Bài 4 — Terminal state

Fulfillment thất bại và refund chưa rõ kết quả. Có nên đặt `failed` cuối cùng và xóa operation?

**Gợi ý:** Không nếu contract yêu cầu cleanup xác nhận. Giữ `compensating`/`requires_attention` và reconciliation reference.

### Bài 5 — Saga compensation

Payment capture thành công, ship request bị từ chối. Refund có giống SQL rollback không?

**Gợi ý:** Không. Refund là giao dịch khác, có phí/timeout/rủi ro thất bại, cần trạng thái riêng.

### Bài 6 — Crash sau provider commit

Worker gửi Payment, provider thu tiền, worker crash trước khi ghi DB. Sau restart cần làm gì?

**Gợi ý:** Dùng stable provider reference/idempotency key để query/reconcile, không gửi payment intent mới mù quáng.

### Bài 7 — Crash trước khi publish event

Order DB commit nhưng message `OrderCreated` không được gửi. Pattern nào giúp giảm lost event?

**Gợi ý:** Transactional outbox: cùng local transaction ghi state và outbox record; publisher đọc lại.

### Bài 8 — Outbox redelivery

Publisher gửi event rồi crash trước khi mark sent; event có thể gửi lại. Consumer phải làm gì?

**Gợi ý:** Dedup/idempotent handler theo event ID và business invariants.

### Bài 9 — Retry sau timeout

Client POST retry với cùng body nhưng idempotency key mới. Rủi ro?

**Gợi ý:** Có thể tạo operation và side effect trùng; giữ cùng key cho cùng logical intent theo hợp đồng.

### Bài 10 — Polling có side effect

GET operation status vô tình đánh thức worker và gọi lại Payment. Đây có nên không?

**Gợi ý:** Không. GET status phải là truy vấn không tạo side effect nghiệp vụ.

### Bài 11 — Event đến sai thứ tự

Webhook `succeeded(v9)` đến trước `running(v8)`. Client nhận v8 sau đó nên làm gì?

**Gợi ý:** Bỏ snapshot cũ theo monotonic version; GET status nếu cần.

### Bài 12 — Operation vs Order

Một operation thất bại nhưng Order draft đã được tạo và còn phải cleanup. Có bắt buộc hai resource cùng một state không?

**Gợi ý:** Không. Business resource và operation có vòng đời khác nhau, nhưng invariants phải nhất quán.

### Bài 13 — Webhook bị mất

Client không nhận `operation.succeeded`. Có cách nào biết kết quả?

**Gợi ý:** GET durable operation status, không chỉ dựa vào push events.

### Bài 14 — Hủy giữa lúc chạy

Client POST cancel nhận 202, Payment reversal vẫn pending. Có thể hiển thị “đã hoàn tiền” không?

**Gợi ý:** Không. `cancelling`/`compensating` cho tới khi outcome được xác minh.

### Bài 15 — ETag

GET operation trả ETag v8. Client dùng `If-None-Match` để nhận 304. ETag có thay access token không?

**Gợi ý:** Không. Server vẫn AuthN/AuthZ trước khi conditional response.

### Bài 16 — Two workers

Worker A và B cùng thấy operation version 7. Làm thế nào ngăn cả hai dispatch cùng step?

**Gợi ý:** Claim/CAS/fencing và remote idempotency. DB CAS sau khi đã gửi provider là quá muộn.

### Bài 17 — Tenant isolation

Client ACME biết operation ID của BETA. Vì ID là UUID, có thể cho GET status không?

**Gợi ý:** Không. Authorization dựa tenant/resource relationship, không dựa độ khó đoán ID.

### Bài 18 — Compensating state cho người dùng

Vì sao công bố `compensating` có giá trị hơn `processing` chung?

**Gợi ý:** Giúp hiểu hệ thống đang xử lý hậu quả, không hứa hoàn tất, có thể chọn thông điệp/action phù hợp.

### Bài 19 — Choreography không coordinator

Hệ thống nhận InventoryReserved, PaymentAuthorized và FulfillmentAccepted ở các topics khác nhau. Làm sao cung cấp GET status nhất quán?

**Gợi ý:** Xây read projection từ events với dedup, ordering/version và consistency guarantees đã công bố.

### Bài 20 — 200 hay 500 khi đọc operation thất bại?

Operation đã terminal failed; GET status thực hiện thành công. Có bắt buộc trả HTTP 500 không?

**Gợi ý:** Không. 200 với snapshot `state:"failed"` là hợp lý; HTTP success của GET khác outcome nghiệp vụ.

### Bài 21 — Thời gian hoàn tất

Worker chỉ dùng 1 giây CPU nhưng job chờ queue 9 phút. Workflow latency nên tính bao nhiêu?

**Gợi ý:** End-to-end từ accepted tới terminal gồm queue, external waits, retries và CPU: gần 9 phút cộng xử lý.

### Bài 22 — Manual recovery

Support sửa trực tiếp DB state thành succeeded để thoát stuck queue. Có vấn đề gì?

**Gợi ý:** Bypass invariants, thiếu provider confirmation và audit. Dùng recovery/reconciliation command được phân quyền.

### Bài 23 — Callback giả

Một webhook provider tự khai `paymentStatus:"approved"` và `tenantId:"ACME"` nhưng không có signature validation. Có thể cập nhật operation không?

**Gợi ý:** Không. Cần xác thực callback, map provider transaction reference, kiểm tra tenant context từ dữ liệu đáng tin.

### Bài 24 — Thêm enum

Server phát thêm `requires_attention`. SDK cũ có enum đóng. Việc thêm này có luôn backward-compatible không?

**Gợi ý:** Không. Cần contract evolution, unknown handling hoặc version/capability.

### Bài 25 — Hạn lưu idempotency key

Operation record giữ 30 ngày nhưng idempotency record chỉ giữ 1 giờ. Client retry sau 2 giờ có thể gây gì?

**Gợi ý:** Nếu cùng logical intent được cho retry trong khoảng ấy, nguy cơ side effect trùng; phải công bố retention và có reconciliation/operation lookup.

### Bài 26 — Best-effort bước phụ

Email gửi thất bại nhưng các required steps đã thành công. Có nên chuyển Order operation sang failed?

**Gợi ý:** Không nếu email được định nghĩa best-effort; theo dõi email như workflow phụ và xử lý độc lập.

## 34. Checklist thiết kế workflow nhiều bước với trạng thái có thể quan sát

- [ ] Xác định **mục tiêu nghiệp vụ** và điều kiện hoàn tất trước khi đặt tên states.
- [ ] Phân loại các bước **required** và **best-effort**.
- [ ] Mỗi bước có owner system, preconditions, outputs và failure semantics.
- [ ] Chọn sync hay async theo latency, failure/retry và nhu cầu quan sát.
- [ ] Nếu trả 202, lưu durable operation/intent theo reliability contract.
- [ ] Cung cấp `Location`/status URL và operation ID khi cần theo dõi.
- [ ] Phân biệt **business resource state, operation state, step state, attempt state**.
- [ ] State enum có nghĩa rõ, cả terminal và nonterminal, với compatibility policy.
- [ ] Có state machine/transitions, guards và invariants được review.
- [ ] Không dùng một `processing` chung che mất các điểm chờ quan trọng.
- [ ] Không dùng percent/ETA không có cơ sở cho bước chờ bên ngoài.
- [ ] Status snapshot có `state`, `version`, timestamps và result/failure khi phù hợp.
- [ ] Có safe error codes, không công bố raw provider exceptions/secrets.
- [ ] GET status là operation đọc, **không kích hoạt lại side effects**.
- [ ] Polling có retry hints, backoff, jitter và limit hợp lý.
- [ ] SSE/webhook có reconnect/retry/dedup/ordering; GET status là đường đối soát.
- [ ] Event versions không để snapshot cũ ghi đè trạng thái mới.
- [ ] Chọn orchestration/choreography có owner rõ và khả năng dựng status.
- [ ] Saga compensation được thiết kế như một workflow, không giả định rollback ACID.
- [ ] Có state `compensating`/`requires_attention` khi cleanup không chắc chắn.
- [ ] Cancel là command có phân quyền; 202 cancel không hứa đã hoàn tác.
- [ ] Operation state/step checkpoints/attempt references được lưu bền vững.
- [ ] Worker claim, lease, CAS/fencing ngăn concurrent state corruption.
- [ ] Remote side effects có stable idempotency keys và reconciliation.
- [ ] Có transactional outbox hoặc cơ chế tương đương để nối local commit với publish.
- [ ] Consumer chịu được duplicate delivery và out-of-order events.
- [ ] Unknown provider outcome **không tự thành failed** và không tạo payment mới.
- [ ] Retry budget, per-step timeout và overall deadline có chính sách rõ.
- [ ] Reservation TTL/compensation deadlines phù hợp với workflow duration.
- [ ] Thực thi tenant/resource authorization cho start, status, cancel, callbacks.
- [ ] Background workers chỉ dùng trusted tenant/operation context.
- [ ] Status cache không lộ data giữa principals/tenants.
- [ ] Correlation/trace IDs dùng để điều tra, không thay operation store/audit.
- [ ] Metrics có accepted→terminal latency, state age, queue lag, retry và compensation.
- [ ] Tracing/logging không để lộ access tokens, PII và provider secrets.
- [ ] Có playbook cho stuck queued/waiting_external/compensating.
- [ ] Có recovery commands có quyền và audit, không sửa SQL state tùy ý.
- [ ] OpenAPI mô tả 202/200/304/401/403/404/409/422 và request/response body đúng.
- [ ] Test matrix gồm positive/negative, duplicate, crash, timeout-after-commit, cancel race.
- [ ] Test xác minh **side effects và authoritative state**, không chỉ HTTP status.
- [ ] Contract nêu retention operation/idempotency và consistency của read models.
- [ ] Client cũ được kiểm tra khi thêm/đổi enum state hoặc đổi nghĩa `succeeded`.

---

**Ghi nhớ:** Với workflow qua nhiều hệ thống, **HTTP 202 là điểm bắt đầu quan sát, không phải bằng chứng công việc đã hoàn tất**. Hãy mô hình hóa một **operation resource bền vững** có state machine, trạng thái từng bước, version, thời điểm cập nhật, lỗi có cấu trúc và liên kết tới business resource. Sử dụng orchestration hoặc choreography theo ranh giới sở hữu, nhưng phải xử lý **retry, duplicate delivery, timeout không rõ kết quả, compensation và cancellation** như những tình huống bình thường của hệ thống phân tán. Client cần biết **đã hoàn tất bước nào, đang chờ điều gì, khi nào xem tiếp và khi nào cần hành động**, trong khi operator cần logs/metrics/traces để phục hồi. **Chỉ gán trạng thái terminal khi các bất biến nghiệp vụ và những nghĩa vụ cleanup đã được xác minh theo hợp đồng**, không phải chỉ vì một HTTP request kết thúc.
