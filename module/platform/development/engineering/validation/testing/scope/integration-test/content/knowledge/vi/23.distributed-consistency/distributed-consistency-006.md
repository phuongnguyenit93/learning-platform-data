# Xử lý thành công một phần qua nhiều dịch vụ

## Mục tiêu học tập

Một khách hàng bấm **Đặt hàng**. Order Service ghi đơn thành công, Inventory Service đã giữ hàng, nhưng Payment Service trả timeout. Câu hỏi khó nhất không phải “request có lỗi không?” mà là: **tiền đã bị trừ hay chưa, hàng có nên được trả lại ngay không, trạng thái nào phải hiển thị và hệ thống sẽ tự phục hồi như thế nào?**

Đây là hiện tượng **thành công một phần (partial success)** trong hệ thống phân tán. Mỗi dịch vụ có transaction và độ sẵn sàng riêng; một bước đã commit không tự động bị rollback khi bước khác thất bại. HTTP status, message broker acknowledgement và trạng thái database còn mô tả những sự kiện khác nhau. Nếu kiểm thử tích hợp chỉ kiểm `201 Created` hoặc verify mock method, các tình huống nguy hiểm nhất vẫn chưa được chứng minh.

Bài học thuộc chương **Nhất quán phân tán** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Nội dung giúp bạn thiết kế kiểm thử tích hợp các tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài. Các ví dụ dùng **JUnit 5, Spring TestContext, Spring Boot, PostgreSQL Testcontainers, Kafka Testcontainers, WireMock, fixture, transaction và cô lập dữ liệu** để xây dựng bộ test ổn định trong CI.

Sau bài này, bạn có thể:

- Phân biệt **thành công hoàn toàn**, **thất bại hoàn toàn**, **thành công một phần** và **kết quả chưa biết** của một thao tác phân tán.
- Xác định các ranh giới commit/ack, những bước có thể bù trừ và những bước không thể đảo ngược.
- Thiết kế Saga bằng orchestration/choreography, state machine và các **bất biến nghiệp vụ** thay vì giả định có một transaction toàn cục.
- Kết hợp **transactional outbox, inbox/deduplication, idempotency key, retry, deadline, reconciliation và compensation**.
- Viết integration test đo được trạng thái cuối, tác dụng phụ và recovery path qua HTTP, PostgreSQL và broker thực.
- Chứng minh không có double charge, giữ hàng mồ côi, sự kiện thành công giả hoặc dữ liệu sai tenant sau retry/replay.

## 1. “Thành công một phần” chính xác nghĩa là gì?

Hãy chia nghiệp vụ đặt hàng thành ba bước:

1. `OrderService` tạo đơn ở PostgreSQL.
2. `InventoryService` giữ tồn kho cho đơn.
3. `PaymentService` thu tiền.

Giả sử mỗi dịch vụ sở hữu database riêng và các request đến service bên ngoài là HTTP, không tham gia transaction của Order Service.

| Trạng thái | Order DB | Inventory | Payment | Kết luận |
| --- | --- | --- | --- | --- |
| Hoàn tất | Đã ghi | Đã giữ hàng | Đã thu tiền | Có thể chuyển sang hoàn tất đơn |
| Thất bại sớm | Đơn đang xử lý hoặc bị hủy | Không giữ | Không thu | Có thể đánh dấu không thể tiếp tục |
| **Thành công một phần** | Đã ghi | **Đã giữ** | **Bị từ chối** | Phải giải phóng tồn kho hoặc xử lý theo chính sách |
| **Kết quả chưa biết** | Đã ghi | Đã giữ | **Timeout** | Chưa được kết luận thanh toán thất bại |
| Compensation một phần | Đơn hủy dở | Lệnh giải phóng tồn kho lỗi | Payment đã xác nhận thất bại | Cần retry/điều tra compensation |
| Trả tiền sau sự cố | Đơn cần hủy | Đã giữ | **Đã thu**, bước giao hàng thất bại | Cần hoàn tiền/void + giải phóng theo contract |

**Kết quả chưa biết khác kết quả thất bại.** Một timeout chỉ cho biết client không nhận được câu trả lời đáng tin cậy trong thời hạn, không chứng minh server bên kia chưa xử lý. Có thể provider đã trừ tiền và response bị mất.

Một integration test tốt phải giữ sự khác biệt này, thay vì ánh xạ mọi timeout thành `FAILED` rồi tự động gửi `refund` hoặc `release` không đúng thời điểm.

## 2. Sơ đồ một workflow phân tán

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as Order API / Orchestrator
    participant DB as Order PostgreSQL + Outbox
    participant K as Kafka
    participant I as Inventory Service
    participant P as Payment Service
    U->>O: POST /orders (Idempotency-Key)
    O->>DB: BEGIN, tạo saga + ReserveInventory command
    DB-->>O: COMMIT
    O-->>U: 202 Accepted, workflowId
    DB->>K: Outbox relay publish ReserveInventory
    K->>I: Deliver command
    I-->>K: InventoryReserved result
    K->>O: Consume result
    O->>DB: Update saga + ChargePayment command
    DB-->>O: COMMIT
    DB->>K: Outbox relay publish ChargePayment
    K->>P: Deliver command
    alt Payment thành công
        P-->>K: PaymentSucceeded
        K->>O: Consume result
        O->>DB: COMMIT COMPLETED
    else Payment bị từ chối xác định
        P-->>K: PaymentDeclined
        K->>O: Consume result
        O->>DB: COMMIT COMPENSATING + ReleaseInventory
    else Timeout / mất response
        O->>DB: Ghi PAYMENT_OUTCOME_UNKNOWN
        Note over O,P: Truy vấn trạng thái bằng operationId trước khi bù trừ
    end
~~~

Sơ đồ kết hợp message commands/events với một thao tác HTTP có thể timeout. Trong hệ thống thực tế hãy chọn giao thức từng cạnh: Kafka command + result, hoặc HTTP adapter có outbox job. **Điều cần test không thay đổi:** một câu trả lời đã nhận chưa đủ suy ra tất cả side effects và commit của các thành phần còn lại.

### Mỗi ranh giới có một cam kết riêng

| Ranh giới | “Thành công” chứng minh điều gì? | Chưa chứng minh |
| --- | --- | --- |
| HTTP client → Order API | API đã nhận/hoàn thành một phần hợp đồng request | Saga hoàn tất, tồn kho và tiền đã ổn định |
| Order DB commit | Order state và outbox cùng bền vững | Broker đã nhận command |
| Producer → Kafka ack | Broker nhận record theo cấu hình | Consumer đã xử lý business |
| Consumer → Inventory | Reservation được xác nhận | Payment sẽ thành công |
| HTTP call tới Payment trả timeout | Không có kết quả cuối đáng tin | Không được suy ra “chưa trừ tiền” |
| Compensation trả thành công | Một bước bù trừ đã hoàn tất theo contract | Mọi bước bù trừ khác đều hoàn tất |
| Consumer commit offset | Group ghi nhận tiến độ Kafka | Một external HTTP side effect được hoàn tác tự động |

**Không có một rollback Spring `@Transactional` duy nhất bao phủ tất cả ranh giới trên.**

## 3. Transaction cục bộ, distributed transaction và Saga

### 3.1. ACID chỉ có hiệu lực trong phạm vi tài nguyên được quản lý

Một `@Transactional` trên service Java thường quản lý database transaction gắn với transaction manager. Nó có thể đảm bảo hai lệnh SQL trong cùng database commit/rollback cùng nhau. Nó **không tự quản lý**:

- Transaction của Inventory Service ở database khác.
- Transaction của Payment provider.
- Message broker hoặc email được gửi ra ngoài.
- Object storage, HTTP response đã gửi hoặc consumer thread khác.
- Bản ghi mà một `REQUIRES_NEW` transaction đã commit.

Nếu request HTTP bên ngoài đã thực hiện side effect, ném exception ở service gọi nó **không khiến side effect bị rollback**.

### 3.2. 2PC/XA không phải lời giải mặc định

Two-phase commit/XA có thể phối hợp một số resource managers hỗ trợ giao dịch phân tán, nhưng tăng coupling, độ phức tạp, yêu cầu vận hành và có thể bị block trong failure. Phần lớn payment providers, HTTP API bên ngoài và nhiều SaaS không tham gia XA với database của bạn.

Saga là một lựa chọn thực tế: chuỗi các **local transactions** với hành động **forward recovery** hoặc **compensating actions** khi một bước thất bại. Saga không hứa mang lại isolation hay atomic rollback giống một ACID transaction toàn cục.

### 3.3. Compensation không phải rollback

Ví dụ:

- `reserveInventory(orderId)` → `releaseInventory(orderId)`.
- `authorizePayment(operationId)` → `voidAuthorization(operationId)`.
- `capturePayment(operationId)` → `refundPayment(operationId)`.

`refund` là **một giao dịch mới**, không xóa lịch sử charge; có thể có phí, độ trễ, trạng thái pending hoặc bị provider từ chối. Email đã gửi không thể “unsend”. Hàng đã giao không thể chỉ sửa một flag mà được coi là đảo ngược vật lý.

| Bước | Có thể bù trừ? | Điều cần lưu ý |
| --- | --- | --- |
| Giữ hàng trước khi xuất kho | Thường có | Release phải idempotent, có reservationId |
| Authorization thẻ | Có thể void | Hạn thời gian, chính sách provider |
| Capture/charge thanh toán | Thường refund, không rollback | Refund có workflow và kết quả riêng |
| Gửi email | Không thu hồi đáng tin | Có thể gửi thông báo đính chính |
| Giao hàng cho hãng vận chuyển | Hủy yêu cầu được nếu chưa pickup | Sau pickup cần return/reverse logistics |
| Ghi event vào Kafka | Không xóa record đã consume | Phát event bù trừ hoặc version mới |

Test phải theo **ngữ nghĩa thật của compensation**, không chỉ assert một method `cancel()` được gọi.

## 4. Hai kiểu tổ chức Saga: orchestration và choreography

### Orchestration: điều phối tập trung

Một **Saga Orchestrator** lưu state machine và quyết định lệnh kế tiếp:

~~~mermaid
flowchart TD
    S["OrderSaga Orchestrator"] -->|ReserveInventory| I["Inventory"]
    I -->|Reserved / Rejected| S
    S -->|ChargePayment| P["Payment"]
    P -->|Succeeded / Declined / Unknown| S
    S -->|ReleaseInventory khi cần| I
    S -->|Update state + outbox| D["Order DB"]
~~~

Ưu điểm: luồng quyết định dễ quan sát, kiểm transition và deadline tập trung; phù hợp với nghiệp vụ có nhiều nhánh compensation.

Nhược điểm: orchestrator có thể thành thành phần phức tạp, cần khả năng phục hồi, scale và tránh thành dependency đồng bộ cho mọi dịch vụ.

### Choreography: các dịch vụ phản ứng bằng event

~~~mermaid
flowchart LR
    O["OrderCreated"] --> I["Inventory Service"]
    I --> IR["InventoryReserved"]
    IR --> P["Payment Service"]
    P --> PS["PaymentSucceeded/Declined"]
    PS --> S["Order Service"]
    PS --> C["Inventory release handler khi cần"]
~~~

Ưu điểm: bớt điều phối tập trung, phù hợp event-driven decomposition.

Nhược điểm: luồng nghiệp vụ dễ khó tìm theo code, nhiều consumer cần thống nhất compensation/idempotency/version, nguy cơ **event loops** hoặc duplicate side effects.

**Kiểm thử tích hợp có khác nhau:** orchestrator test tập trung vào state transitions và command outbox; choreography test phải xác minh event routing, causal correlation và không có consumer nào tạo vòng lặp vô hạn. Dù chọn kiến trúc nào, cần **trạng thái bền vững và nguồn để truy vết** một workflow.

## 5. Định nghĩa bất biến nghiệp vụ trước khi thiết kế test

Một bộ integration test mạnh bắt đầu bằng **invariants**, không bắt đầu bằng các câu `verify(mock)`.

Ví dụ bất biến cho đặt hàng:

1. Một `Idempotency-Key` hợp lệ của cùng caller/tenant và cùng payload không tạo hai đơn.
2. Không được đánh dấu `COMPLETED` nếu Inventory chưa xác nhận giữ hàng **và** Payment chưa xác nhận thành công.
3. Không phát `OrderCompleted` success event trước khi quyết định nghiệp vụ được commit.
4. Khi Payment xác nhận từ chối, workflow phải đi đến `COMPENSATING` rồi `CANCELLED` sau khi Inventory release được xác nhận.
5. Timeout Payment không được lập tức phát `PaymentDeclined`; phải ghi `PAYMENT_OUTCOME_UNKNOWN` và reconciliation.
6. Duplicate `InventoryReserved`, `PaymentSucceeded` hoặc command retry không được tạo double charge hay double release.
7. Khi compensation fail, state phải còn `COMPENSATION_FAILED`/`COMPENSATING` có retry/alert, không biến thành `CANCELLED` giả.
8. Mỗi transition phải gắn `workflowId`, `tenantId` và `operationId` đúng, không ghi trạng thái của workflow khác.
9. Sau khi workflow terminal, duplicate/out-of-order events không được làm “quay ngược” trạng thái.
10. Với client, `202 Accepted` thể hiện **đã nhận yêu cầu**, không đồng nghĩa workflow hoàn tất.

### Phân biệt các loại status

| Loại status | Ví dụ | Phạm vi |
| --- | --- | --- |
| HTTP status | `202 Accepted`, `409 Conflict`, `503 Service Unavailable` | Một request/response |
| Local DB state | `RESERVE_PENDING`, `CHARGE_UNKNOWN` | Workflow/aggregate bền vững |
| Message status | Published, delivered, retried, DLT | Broker/consumer processing |
| Remote operation status | `AUTHORIZED`, `CAPTURED`, `DECLINED` | Tài nguyên ở service ngoài |
| Business outcome | `COMPLETED`, `CANCELLED`, `MANUAL_REVIEW` | Hợp đồng cuối cùng với người dùng |

Không biến “HTTP 200 từ một downstream call” thành “order đã hoàn tất” nếu còn bước khác, nhất là khi bản thân downstream mới trả `202` hoặc pending.

## 6. Thiết kế state machine tường minh

Một ví dụ tối giản có các state:

- `RESERVE_PENDING`: cần giữ hàng; chưa được kết luận thành công.
- `INVENTORY_RESERVED`: Inventory xác nhận giữ hàng.
- `CHARGE_PENDING`: đã phát lệnh thu tiền.
- `PAYMENT_OUTCOME_UNKNOWN`: không biết payment đã xử lý hay chưa.
- `COMPENSATING`: cần release inventory hoặc refund/void tùy bước đã làm.
- `COMPENSATION_FAILED`: bước bù trừ đang lỗi, cần retry/alert.
- `COMPLETED`: đã xác nhận tất cả điều kiện thành công.
- `CANCELLED`: đã xác nhận outcome thất bại và compensation hoàn tất.
- `MANUAL_REVIEW`: không thể tự xác định/khôi phục trong policy deadline.

~~~mermaid
stateDiagram-v2
    [*] --> RESERVE_PENDING
    RESERVE_PENDING --> INVENTORY_RESERVED: ReserveSucceeded
    RESERVE_PENDING --> CANCELLED: ReserveRejected
    INVENTORY_RESERVED --> CHARGE_PENDING: IssueCharge
    CHARGE_PENDING --> COMPLETED: ChargeSucceeded
    CHARGE_PENDING --> COMPENSATING: ChargeDeclined
    CHARGE_PENDING --> PAYMENT_OUTCOME_UNKNOWN: Timeout / no trusted outcome
    PAYMENT_OUTCOME_UNKNOWN --> COMPLETED: Reconciled succeeded
    PAYMENT_OUTCOME_UNKNOWN --> COMPENSATING: Reconciled declined / not charged
    PAYMENT_OUTCOME_UNKNOWN --> MANUAL_REVIEW: Cannot reconcile within policy
    COMPENSATING --> CANCELLED: Release/refund confirmed
    COMPENSATING --> COMPENSATION_FAILED: Compensation failed
    COMPENSATION_FAILED --> COMPENSATING: Retry scheduled
    COMPENSATION_FAILED --> MANUAL_REVIEW: Retry budget exhausted
    COMPLETED --> [*]
    CANCELLED --> [*]
    MANUAL_REVIEW --> [*]
~~~

Một chuyển trạng thái chỉ được chấp nhận nếu:

- Nguồn event và `workflowId` hợp lệ.
- State hiện tại cho phép transition.
- Event chưa xử lý trước đó hoặc trùng thì được bỏ qua an toàn.
- Cập nhật state và phát command/event tiếp theo nằm trong transaction đúng.
- Không vi phạm các bất biến business ở mục 5.

### Bảng transition quan trọng

| Current | Input | Next | Side effect tiếp theo |
| --- | --- | --- | --- |
| `RESERVE_PENDING` | `InventoryReserved` | `CHARGE_PENDING` | Outbox `ChargePayment` |
| `RESERVE_PENDING` | `InventoryRejected` | `CANCELLED` | Outbox `OrderCancelled` nếu quy định |
| `CHARGE_PENDING` | `PaymentSucceeded` | `COMPLETED` | Outbox `OrderCompleted` |
| `CHARGE_PENDING` | `PaymentDeclined` | `COMPENSATING` | Outbox `ReleaseInventory` |
| `CHARGE_PENDING` | Payment timeout | `PAYMENT_OUTCOME_UNKNOWN` | Schedule/query payment status |
| `PAYMENT_OUTCOME_UNKNOWN` | Remote xác nhận succeeded | `COMPLETED` | Không release inventory |
| `PAYMENT_OUTCOME_UNKNOWN` | Remote xác nhận declined/not charged | `COMPENSATING` | Release inventory |
| `COMPENSATING` | `InventoryReleased` và mọi bù trừ xong | `CANCELLED` | Không còn active reservation |
| `COMPENSATING` | Release HTTP 503/timeout | `COMPENSATION_FAILED` hoặc giữ pending | Retry cùng release operation ID |
| `COMPLETED` | Duplicate `PaymentSucceeded` | Không đổi | Không phát `OrderCompleted` thêm |

Khi có cả payment capture lẫn shipping, compensation cần **nhiều bước** và lưu tiến độ từng bước, không thể dùng một boolean `compensated`.

## 7. Phân loại lỗi: definite failure và unknown outcome

Một trong những sai lầm nguy hiểm nhất là nhầm “không nhận được response” với “downstream chưa làm gì”.

| Tình huống | Có biết kết quả remote? | Hành động an toàn |
| --- | --- | --- |
| Inventory trả `409 OUT_OF_STOCK` theo contract | Có, reservation bị từ chối | Cancel hoặc trả outcome từ chối |
| Payment trả lỗi nghiệp vụ `DECLINED` được định nghĩa rõ | Có, không charge | Bắt đầu release inventory |
| Payment trả `200 CAPTURED` với operationId hợp lệ | Có, đã thu | Chuyển bước tiếp theo |
| Payment trả timeout sau khi request được gửi | **Không** | Reconcile bằng operationId/idempotency key |
| Kết nối không lập được, chắc chắn chưa gửi request? | Có thể nhưng còn phụ thuộc client/retry/proxy | Theo policy, không suy đoán nếu thiếu bằng chứng |
| HTTP 503 từ reverse proxy sau khi remote xử lý | Có thể không chắc kết quả | Reconcile hoặc status inquiry |
| Payment trả `202 PROCESSING` | Chưa có outcome cuối | Chờ callback/status polling |
| Partner trả success body sai hoặc thiếu transaction ID | Outcome không đáng tin | Lưu unknown, truy vấn trạng thái |

**Quy tắc trọng yếu:** Nếu operation có khả năng đã thực hiện side effect, timeout/HTTP 5xx **không phải giấy phép để gửi một operation mới với key khác**. Gửi lại bằng cùng idempotency key khi provider cam kết hỗ trợ, hoặc dùng status lookup/reconciliation.

### Tại sao không release ngay khi payment timeout?

Giả sử provider đã charge thành công nhưng response timeout. Nếu service release inventory, khách bị trừ tiền nhưng không có hàng. Nếu lại charge bằng key khác, khách có thể bị trừ hai lần. State `PAYMENT_OUTCOME_UNKNOWN` ngăn hệ thống chọn compensation không thể đảo ngược quá sớm.

Nếu provider không hỗ trợ lookup hoặc idempotency, workflow có thể cần `MANUAL_REVIEW`; không được tự đánh dấu `CANCELLED` chỉ để UI “sạch”.

## 8. Idempotency key: chống duplicate command và retry từ client

Có nhiều loại ID, mỗi loại giải quyết một rủi ro khác nhau:

| Định danh | Ví dụ | Mục đích |
| --- | --- | --- |
| `requestId`/`Idempotency-Key` | `checkout-tenant-a-9f...` | Một yêu cầu business được client gửi/retry |
| `workflowId` | UUID | Một Saga instance bền vững |
| `orderId` | UUID | Aggregate/tài nguyên nghiệp vụ |
| `commandId` | UUID ổn định theo lệnh | Dedupe việc phát lệnh từ outbox |
| `operationId` | `charge-{workflowId}` | Stable key cho remote payment/reserve/refund |
| `eventId` | UUID | Dedupe một event được broker giao lại |
| `correlationId`/`traceId` | trace identifier | Truy vết, **không** thay unique business identity |

### Những bất biến về key

- Client retry cùng idempotency key **và cùng payload** → trả lại cùng `workflowId`/outcome, không tạo Saga mới.
- Cùng key nhưng payload khác → từ chối có kiểm soát (ví dụ `409 IdempotencyConflict`), không lặng lẽ tái sử dụng.
- Retry cùng command phải giữ **operationId** theo provider contract; không cấp mã giao dịch mới mỗi attempt.
- Một eventId chỉ dùng cho một nội dung sự kiện; nếu producer tái sử dụng eventId cho payload khác, phải phát hiện protocol corruption.
- Key cần được scope theo tenant/caller và loại thao tác, tránh collision/rò dữ liệu giữa tenant.
- Dedupe marker cần TTL/retention phù hợp: xóa quá sớm có thể cho phép duplicate sau long replay.

### Ví dụ request HTTP

~~~http
POST /api/orders HTTP/1.1
Authorization: Bearer <token>
Idempotency-Key: checkout-4c82fb
Content-Type: application/json

{
  "sku": "SKU-101",
  "quantity": 1,
  "amount": "149.90"
}
~~~

Response khởi tạo:

~~~http
HTTP/1.1 202 Accepted
Location: /api/order-workflows/84e0caa8-1c54-4a64-8ee1-40a30bdce816
Content-Type: application/json

{
  "workflowId": "84e0caa8-1c54-4a64-8ee1-40a30bdce816",
  "status": "RESERVE_PENDING"
}
~~~

**202 chỉ xác nhận hệ thống chấp nhận xử lý bất đồng bộ**, chưa cam kết cuối cùng giữ được hàng hay trừ được tiền. API có thể cung cấp `GET /api/order-workflows/{workflowId}` cho client polling hoặc dùng webhook/subscription theo hợp đồng.

## 9. Transactional outbox và inbox: nối hai thế giới commit

### 9.1. Vấn đề dual-write

Anti-pattern:

~~~java
@Transactional
public void createOrder(Command command) {
    orderRepository.save(new OrderEntity(...));
    kafkaTemplate.send("order-events", someEvent);
}
~~~

DB và Kafka không tự nằm trong cùng một transaction. Broker có thể nhận event trước khi DB commit rồi DB rollback; hoặc DB commit nhưng producer không gửi được sau crash.

**Transactional outbox** ghi order/state và message cần publish trong **cùng DB transaction**; relay publish sau commit.

~~~mermaid
flowchart LR
    A["Local @Transactional"] --> B["UPDATE saga state"]
    A --> C["INSERT outbox command"]
    B --> D["PostgreSQL COMMIT"]
    C --> D
    D --> E["Outbox relay"]
    E --> F["Kafka broker"]
    F --> G["Consumer/inbox"]
    G --> H["External service / DB"]
~~~

Relay có thể crash sau Kafka ack nhưng trước khi đánh dấu `published_at`; record sẽ bị phát lại. Outbox giảm mất message, **không tự bảo đảm exactly-once end-to-end**.

### 9.2. Inbox/deduplication ở consumer

Consumer ghi `processed_messages` marker và business transition trong cùng transaction. Nếu record Kafka bị giao lại do consumer crash trước offset commit, marker giúp không áp dụng transition hai lần.

| Crash window | Nếu có outbox/inbox đúng | Nếu không có |
| --- | --- | --- |
| DB commit order, producer chưa gửi | Outbox relay sẽ gửi sau | Mất event |
| Kafka ack xong, relay chưa mark published | Có thể phát lại cùng commandId | Duplicate command không được kiểm soát |
| Consumer DB commit, chưa commit Kafka offset | Redelivery thấy inbox marker | Lặp hiệu ứng |
| Consumer ghi marker trước business SQL nhưng DB lỗi | Cả marker và state rollback nếu cùng tx | Marker mồ côi gây mất xử lý |
| Compensation đã chạy nhưng response mất | Stable operationId + reconcile/retry an toàn | Double release/refund |

Inbox phải scope đúng `consumerName + eventId`, vì cùng event có thể cần nhiều consumer khác nhau xử lý độc lập.

## 10. Schema PostgreSQL cho Saga và outbox

Ví dụ migration PostgreSQL tối giản:

~~~sql
CREATE TABLE order_sagas (
    workflow_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    tenant_id VARCHAR(80) NOT NULL,
    principal_sub VARCHAR(120) NOT NULL,
    request_key VARCHAR(160) NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    status VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    inventory_reservation_id VARCHAR(120),
    payment_operation_id VARCHAR(120),
    last_error_code VARCHAR(80),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_saga_request
        UNIQUE (tenant_id, principal_sub, request_key)
);

CREATE TABLE saga_outbox (
    message_id UUID PRIMARY KEY,
    workflow_id UUID NOT NULL REFERENCES order_sagas(workflow_id),
    message_type VARCHAR(80) NOT NULL,
    aggregate_key VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at TIMESTAMPTZ,
    CONSTRAINT uq_saga_command_type
        UNIQUE (workflow_id, message_type)
);

CREATE INDEX idx_saga_outbox_pending
    ON saga_outbox(created_at, message_id)
    WHERE published_at IS NULL;

CREATE TABLE saga_inbox (
    consumer_name VARCHAR(80) NOT NULL,
    message_id UUID NOT NULL,
    workflow_id UUID NOT NULL,
    consumed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, message_id)
);

CREATE TABLE external_operations (
    operation_id VARCHAR(160) PRIMARY KEY,
    workflow_id UUID NOT NULL REFERENCES order_sagas(workflow_id),
    operation_type VARCHAR(40) NOT NULL,
    remote_reference VARCHAR(160),
    remote_status VARCHAR(40) NOT NULL,
    last_checked_at TIMESTAMPTZ
);
~~~

### Ý nghĩa thiết kế

- `uq_saga_request` giúp chặn race hai HTTP request cùng idempotency key; phải đối chiếu `payload_hash` và không mặc định lấy lại workflow cho payload khác.
- `version` dùng optimistic concurrency/compare-and-swap khi nhiều consumer cập nhật cùng Saga.
- `saga_outbox` chứa message cần phát, bảo đảm transaction local state + command atomic.
- Constraint `UNIQUE(workflow_id,message_type)` trong **ví dụ này** giả định mỗi command type chỉ được phát một lần cho mỗi workflow, còn các attempt retry là cùng command/message ID. Với Saga phức tạp cần nhiều lần cùng loại operation, thay bằng business step ID hoặc command sequence (`workflow_id, step_id, command_type`) để không loại nhầm command hợp lệ.
- `saga_inbox` giúp chặn duplicate event; marker phải được ghi cùng transition.
- `external_operations` giúp đối chiếu lệnh bên ngoài theo stable operation ID.

**Lưu ý kiểm thử:** Đọc schema vật lý sau migration bằng PostgreSQL Testcontainers; đừng để Hibernate `ddl-auto=update` tự chữa migration lỗi. Với một Saga production, cần index, retention, cleanup và partitioning phù hợp dữ liệu thực tế.

## 11. Event/command envelope có version

Dùng message envelope rõ ràng:

~~~json
{
  "messageId": "38e19616-4fee-4b43-b647-c09aab747983",
  "workflowId": "84e0caa8-1c54-4a64-8ee1-40a30bdce816",
  "orderId": "10ed6701-dda3-4996-b723-7e30a075fc2b",
  "tenantId": "tenant-a",
  "messageType": "payment.charge.requested",
  "schemaVersion": 1,
  "stepId": "charge-1",
  "operationId": "charge-84e0caa8",
  "occurredAt": "2026-06-01T08:30:00Z",
  "payload": {
    "amount": "149.90",
    "currency": "USD"
  }
}
~~~

### Kiểm tra hợp đồng message

- Mỗi message có `messageId`, `workflowId`, `tenantId` và `schemaVersion`.
- `operationId` ổn định qua retry/redrive, không tạo mới sau một timeout.
- Kafka key là `workflowId` hoặc `orderId` khi cần ordering theo aggregate.
- Message mới versioned; consumer reject/route version không hỗ trợ theo policy.
- Money dùng `BigDecimal`/chuỗi decimal rõ contract, không tự serialize qua `double` gây sai precision.
- Timestamp là instant được quy ước UTC, không dùng hệ thống clock để kết luận thứ tự giữa nhiều producer.
- Header correlation/tracing khác business identity và không được dùng làm quyền truy cập tenant.

Đừng serialize JPA entity trực tiếp thành event contract. Entity có thể có lazy association, trường nhạy cảm và mapping thay đổi theo migration.

## 12. Transition và outbox phải atomic, có guard chống race

Một service cập nhật Saga trên **một database** có thể dùng Spring `@Transactional` và SQL compare-and-swap:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class SagaTransitionStore {
    private final JdbcTemplate jdbc;

    SagaTransitionStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean markInventoryReservedAndQueueCharge(
            UUID workflowId, long expectedVersion,
            UUID resultMessageId,
            UUID chargeCommandId,
            String chargeCommandJson) {

        // Inbox marker + business transition trong cùng DB transaction.
        int fresh = jdbc.update("""
            INSERT INTO saga_inbox
                (consumer_name, message_id, workflow_id)
            VALUES (?, ?, ?)
            ON CONFLICT (consumer_name, message_id) DO NOTHING
            """, "order-saga", resultMessageId, workflowId);

        if (fresh == 0) {
            return false; // Redelivery cùng result event, đã xử lý.
        }

        int updated = jdbc.update("""
            UPDATE order_sagas
               SET status = 'CHARGE_PENDING',
                   version = version + 1,
                   updated_at = NOW()
             WHERE workflow_id = ?
               AND status = 'RESERVE_PENDING'
               AND version = ?
            """, workflowId, expectedVersion);

        if (updated != 1) {
            // Phải rollback inbox marker khi transition không hợp lệ.
            throw new IllegalStateException(
                "Concurrent or invalid Saga transition");
        }

        jdbc.update("""
            INSERT INTO saga_outbox
                (message_id, workflow_id, message_type,
                 aggregate_key, payload)
            VALUES (?, ?, 'payment.charge.requested', ?,
                    CAST(? AS jsonb))
            """,
            chargeCommandId, workflowId,
            workflowId.toString(), chargeCommandJson);

        return true;
    }
}
~~~

**Điều kiện giả định:** Phương thức được gọi qua Spring bean proxy với một transaction manager PostgreSQL; JSON đã được serialize/validate trước khi gọi; phiên bản `expectedVersion` đến từ state read hợp lệ. Đây là **minh họa một transition**, không phải toàn bộ state machine. Trong hệ thống thật, transition cần lưu reservationId/operationId và bảo vệ tenant, signature/source event, status dependency theo policy.

Điều quan trọng là marker, state change và outbox nằm **cùng transaction**. Nếu update không phù hợp vì event out-of-order hoặc concurrent worker, ném runtime exception sẽ rollback cả inbox insert; consumer retry/đọc state mới rồi quyết định stale event có thể bỏ qua an toàn. Đừng để inbox đánh dấu đã xử lý nhưng outbox command không được tạo.

### Tại sao không chỉ dùng `synchronized`?

`synchronized` trong Java không bảo vệ nhiều application instances/pods hoặc nhiều listener group. Database optimistic lock/unique constraint, transactional state transition và idempotency mới kiểm soát được concurrency xuyên process.

## 13. Điều phối compensation thành công một phần

Khi payment **xác nhận từ chối**, state chuyển sang `COMPENSATING` và outbox phát `inventory.release.requested`. Inventory nhận command với **reservationId/operationId ổn định**, trả `InventoryReleased` khi đã release thành công.

~~~mermaid
sequenceDiagram
    participant P as Payment result consumer
    participant D as Saga DB
    participant O as Outbox relay
    participant I as Inventory
    P->>D: Transaction: CHARGE_PENDING -> COMPENSATING + ReleaseInventory
    D-->>P: COMMIT
    O->>I: ReleaseInventory(operationId)
    alt Release thành công
        I-->>P: InventoryReleased
        P->>D: Transaction: COMPENSATING -> CANCELLED
    else Release bị timeout
        P->>D: Ghi COMPENSATION_FAILED / pending retry
        Note over I: Có thể đã release; phải lookup/retry cùng operation ID
    end
~~~

### Compensation phải idempotent

Giả sử Inventory đã release nhưng response bị mất; relay phát lại `ReleaseInventory`. Inventory cần trả outcome tương đương “đã release” khi nhận lại cùng operationId/reservationId, thay vì trừ/tăng số lượng tồn kho lần nữa. Nếu Inventory không bảo đảm idempotency, orchestrator phải có cơ chế status lookup/reconciliation/compensation an toàn; chỉ dedupe ở phía Order không bảo vệ hoàn toàn external side effect.

### Không chuyển `CANCELLED` quá sớm

Nếu payment bị từ chối nhưng release vẫn thất bại, Order phải giữ trạng thái `COMPENSATING` hoặc `COMPENSATION_FAILED`. Việc gửi một command release **không chứng minh đã giải phóng tồn kho**.

Khi charge đã thành công nhưng shipping thất bại, cần xét refund/void. Có thể phải thực hiện **refund và release** theo thứ tự và lưu trạng thái riêng từng bước. `CANCELLED` chỉ hợp lệ sau khi các điều kiện compensation cuối đều được xác nhận hoặc hợp đồng cho phép terminal state có exception được kiểm soát.
## 14. Chọn forward recovery hay compensation

Khi một bước thất bại, hai hướng xử lý phổ biến là:

- **Forward recovery:** tiếp tục hoàn thành mục tiêu ban đầu bằng retry hoặc reconciliation. Ví dụ Inventory đã giữ hàng, Payment API tạm `503`, system retry charge với cùng stable operation ID.
- **Backward recovery/compensation:** thực hiện thao tác bù trừ cho các bước đã thành công. Ví dụ Payment trả `DECLINED` chắc chắn, cần release reservation và đánh dấu order hủy.

Không có quyết định phổ quát “hễ lỗi là compensate”. Quyết định phụ thuộc khả năng xác nhận remote outcome và chi phí/rủi ro của side effect.

| Quan sát | Forward recovery | Compensation | Trạng thái trung gian |
| --- | --- | --- | --- |
| Inventory trả tạm `503` trước khi biết reserve outcome | Retry/lookup reservation bằng operationId | Chưa được release mù | `RESERVE_PENDING` hoặc `RESERVE_UNKNOWN` |
| Inventory xác nhận out of stock | Không | Không có reservation để release | `CANCELLED` |
| Inventory reserved, Payment trả `DECLINED` có contract rõ | Không retry charge vô ích | Release inventory | `COMPENSATING` |
| Inventory reserved, Payment read timeout | Lookup/retry với cùng idempotency key | **Chưa**, vì có thể đã charge | `PAYMENT_OUTCOME_UNKNOWN` |
| Payment captured, shipping allocation fail | Thử lại shipping nếu an toàn | Refund/void + release theo policy | `SHIP_RETRY_PENDING` hoặc `COMPENSATING` |
| Release inventory timeout | Lookup/retry release cùng operationId | Bù trừ vẫn chưa xác nhận | `COMPENSATION_FAILED`/pending |
| Refund được provider chấp nhận nhưng chưa settle | Theo dõi refund đến terminal | Không coi đã hoàn tiền tức thì | `REFUND_PENDING` |

### Chi phí và khả năng đảo ngược quyết định chính sách

Một số side effects có thể “lùi lại” ngay; một số chỉ có thể **tạo một hành động ngược**. Nếu compensation liên quan tài chính, inventory hoặc shipment, hãy định nghĩa chính xác thế nào là thành công cuối: provider đã nhận lệnh, transaction đã được quyết toán hay tiền đã về tài khoản? Trạng thái public không nên vượt quá điều thực tế đã được xác nhận.

Trong hệ thống giao hàng, có thể ưu tiên **forward recovery** khi payment đã captured và shipment chỉ lỗi tạm thời. Trong hệ thống bán vé có giới hạn thời gian, có thể phải refund sau deadline. Test phải xác minh policy của nghiệp vụ, không áp đặt một Saga pattern máy móc.

## 15. Vì sao try/catch không thể làm “transaction phân tán”

Anti-pattern thường gặp:

~~~java
@Transactional
public void placeOrder(CreateOrder request) {
    repository.save(new OrderEntity(...));

    inventory.reserve(request);   // External HTTP
    payment.charge(request);      // External HTTP

    // Nếu payment ném exception, ta tưởng rollback tất cả.
}
~~~

Giả sử Inventory đã commit reservation và Payment ném exception. Spring có thể rollback SQL của OrderService, nhưng reservation bên Inventory **vẫn tồn tại**. Nếu Payment đã charge trước khi timeout, tình hình còn tệ hơn vì local DB không có dấu vết workflow.

Thiết kế tách ranh giới:

1. HTTP handler validate input/idempotency, tạo `order_sagas` và outbox command trong một DB transaction ngắn.
2. Outbox relay publish command; worker gọi downstream ở **ngoài** transaction DB dài.
3. Worker persist **kết quả có bằng chứng** và outbox result/event hoặc callback đã xác thực.
4. Orchestrator cập nhật Saga bằng một DB transaction ngắn, có transition guard.
5. Nếu một bước thất bại, lưu kế hoạch retry/compensation để process có thể khôi phục sau crash.
6. Endpoint status đọc workflow state, không dựa vào thread request ban đầu vẫn chạy.

Một Saga “chỉ tồn tại trong RAM” hoặc `CompletableFuture` mà không ghi state bền vững sẽ khó khôi phục sau process restart. Không gắn tiến độ nghiệp vụ sống còn với một HTTP connection mà client có thể ngắt.

### Sơ đồ worker đúng ranh giới

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["DB tx: tạo saga + outbox"]
    B --> C["202 + workflowId"]
    B --> D["Outbox relay"]
    D --> E["Kafka command"]
    E --> F["Command worker"]
    F --> G["HTTP call external service (ngoài DB tx dài)"]
    G --> H["Ghi remote result / callback"]
    H --> I["DB tx: transition + next outbox"]
    I --> J["Query trạng thái cuối / event notification"]
~~~

Ở bước 7–9, một HTTP callback cũng phải xác thực nguồn, chống replay và map về đúng operationId/workflowId, nếu không client giả mạo có thể đẩy một workflow sang `COMPLETED`.

## 16. Adapter thanh toán: chỉ nhận kết quả chắc chắn

Một HTTP adapter nên phân biệt ít nhất ba outcome:

~~~java
enum ChargeDecision {
    SUCCEEDED, DECLINED, UNKNOWN
}

record ChargeRequest(
        String operationId,
        String amount,
        String currency
) {}

record ChargeResponse(
        String operationId,
        String state,
        String paymentReference
) {}

record ChargeOutcome(
        ChargeDecision decision,
        String paymentReference
) {}
~~~

Giả sử Payment Provider công bố:

- `POST /v1/charges` với header `Idempotency-Key` và body gồm `operationId`, amount, currency.
- `200` với `state=CAPTURED` và paymentReference là **đã thu thành công**.
- `409` + `code=PAYMENT_DECLINED` là từ chối **chắc chắn không charge** theo contract.
- `202` với `state=PENDING` là đã tiếp nhận nhưng chưa có outcome cuối.
- Timeout, HTTP `5xx`, body sai định dạng hoặc status không biết là **chưa xác định**; cần reconcile.

Cấu hình `RestClient` có timeout hữu hạn (Spring Framework 6.1+):

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class PaymentHttpConfiguration {

    @Bean("paymentRestClient")
    RestClient paymentRestClient(Environment env) {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(1000);
        factory.setReadTimeout(1500);

        return RestClient.builder()
                .baseUrl(env.getRequiredProperty(
                        "app.payments.base-url"))
                .requestFactory(factory)
                .build();
    }
}
~~~

Adapter minh họa:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

@Component
class PaymentGatewayClient {
    private final RestClient http;

    PaymentGatewayClient(
            @Qualifier("paymentRestClient") RestClient http) {
        this.http = http;
    }

    ChargeOutcome charge(UUID workflowId, BigDecimal amount) {
        String operationId = "charge-" + workflowId;

        try {
            ResponseEntity<ChargeResponse> response = http.post()
                .uri("/v1/charges")
                .header("Idempotency-Key", operationId)
                .contentType(MediaType.APPLICATION_JSON)
                .body(new ChargeRequest(
                    operationId, amount.toPlainString(), "USD"))
                .retrieve()
                .toEntity(ChargeResponse.class);

            ChargeResponse body = response.getBody();
            if (response.getStatusCode().value() == 200
                    && body != null
                    && operationId.equals(body.operationId())
                    && "CAPTURED".equals(body.state())
                    && body.paymentReference() != null
                    && !body.paymentReference().isBlank()) {
                return new ChargeOutcome(
                    ChargeDecision.SUCCEEDED,
                    body.paymentReference());
            }

            // Ví dụ: 202 PENDING và success body sai đều
            // không cho phép kết luận đã thu thành công.
            return new ChargeOutcome(ChargeDecision.UNKNOWN, null);

        } catch (RestClientResponseException ex) {
            if (ex.getStatusCode().value() == 409
                    && confirmedDecline(ex.getResponseBodyAsString(),
                                        operationId)) {
                return new ChargeOutcome(
                    ChargeDecision.DECLINED, null);
            }
            return new ChargeOutcome(ChargeDecision.UNKNOWN, null);

        } catch (ResourceAccessException ex) {
            // Read/connect timeout hoặc network failure:
            // không suy ra remote chưa xử lý request.
            return new ChargeOutcome(ChargeDecision.UNKNOWN, null);

        } catch (RestClientException ex) {
            // Ví dụ response 200 có JSON không đọc được.
            return new ChargeOutcome(ChargeDecision.UNKNOWN, null);
        }
    }

    private boolean confirmedDecline(
            String rawBody, String operationId) {
        // Pseudocode contract validator: parse JSON với size cap,
        // xác nhận status/code=PAYMENT_DECLINED và operationId khớp.
        // Không parse được hoặc thiếu bằng chứng -> false.
        return PaymentErrorContract.isDefinitiveDecline(
                rawBody, operationId);
    }
}
~~~

`PaymentErrorContract` là **helper giả định** phải được triển khai theo schema partner (kiểm JSON, giới hạn body, code và operationId), không phải class Spring có sẵn. Code minh họa chỉ mô tả nguyên tắc mapping; production cần giới hạn response bytes, logging/redaction, authorization và xử lý chính sách riêng cho 429/Retry-After.

Đặc biệt:

- `UNKNOWN` **không phải** `DECLINED`. Orchestrator phải lưu nó và chuyển tới reconciliation.
- Không tự retry với operationId **mới** khi timeout.
- Nếu provider không hỗ trợ idempotency, không tự retry charge chỉ để chuyển UNKNOWN thành success.
- Mọi kết quả được ghi vào DB bằng state transition có guard, không chỉ tồn tại trong biến Java rồi trả HTTP.

### Cách kiểm với WireMock

Stub response 409 definitive decline, timeout bằng fixed delay lớn hơn read timeout và HTTP 200 với operationId khác để bảo đảm adapter không kết luận success sai. Test nên verify header `Idempotency-Key` ổn định qua mọi lần gọi cùng workflow.

## 17. Reconciliation: phục hồi khi kết quả remote chưa biết

Sau timeout, cần một cơ chế kiểm tra payment status theo stable operation ID:

~~~http
GET /v1/charges/by-operation/charge-84e0caa8 HTTP/1.1
Authorization: Bearer <service-credential>
Accept: application/json
~~~

Provider có thể trả:

~~~json
{
  "operationId": "charge-84e0caa8",
  "state": "CAPTURED",
  "paymentReference": "pay_923a"
}
~~~

Hoặc `DECLINED`, `PENDING`, `NOT_FOUND` theo contract. **Không mặc định coi NOT_FOUND là “chắc chắn chưa charge”** nếu provider có eventual visibility hoặc replication delay. Cần hiểu cửa sổ nhất quán và chính sách tra cứu của provider.

### Reconciliation policy

| Kết quả lookup | Hành động | Trạng thái Saga |
| --- | --- | --- |
| `CAPTURED` + operationId khớp | Ghi paymentReference, hoàn tất hoặc tiếp tục bước sau | `COMPLETED`/bước tiếp |
| `DECLINED` được xác nhận | Phát compensation | `COMPENSATING` |
| `NOT_FOUND` ngay sau timeout | Chờ/retry lookup theo consistency window | `PAYMENT_OUTCOME_UNKNOWN` |
| `PENDING` | Poll/callback có deadline | `PAYMENT_OUTCOME_UNKNOWN` |
| Lookup `503`/timeout | Retry lookup có hạn mức | `PAYMENT_OUTCOME_UNKNOWN` |
| Hết deadline mà vẫn chưa xác định | Phát alert, cần xử lý thủ công | `MANUAL_REVIEW` |

Một số provider có webhook/callback. Webhook phải kiểm chữ ký, timestamp chống replay, tenant/operation mapping, và dedupe event ID. Callback có thể đến **trước** HTTP response hoặc trùng nhiều lần; state transition phải chống race và không cho phép một callback stale kéo trạng thái cuối về pending.

### Deadline không phải phép màu

Khi hết thời gian nghiệp vụ, workflow có thể cần đưa vào `MANUAL_REVIEW` và dừng thu tiền mới, nhưng không được tự tạo một tuyên bố chưa được xác nhận về số tiền đã charge. Test phải kiểm trạng thái, alert và bất biến, không chỉ việc method timeout trả về đúng lúc.

## 18. Kafka và consumer: offset không phải DB transaction

Sự kiện như `InventoryReserved` hoặc `PaymentSucceeded` có thể được giao lại sau broker rebalance hoặc consumer restart.

~~~mermaid
sequenceDiagram
    participant K as Kafka
    participant L as Result listener
    participant D as Saga PostgreSQL
    K->>L: PaymentSucceeded(eventId)
    L->>D: BEGIN, inbox insert, transition, outbox event
    D-->>L: COMMIT
    Note over L,K: Crash trước offset commit: record có thể replay
    L-->>K: Commit offset
    K->>L: Redelivery nếu offset chưa ghi
    L->>D: Inbox kiểm eventId cũ
    D-->>L: Duplicate, không tạo side effect thêm
~~~

### Mẫu Spring Kafka listener

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.JsonProcessingException;

@Component
class SagaResultListener {
    private final ObjectMapper json;
    private final SagaResultService results;

    SagaResultListener(
            ObjectMapper json, SagaResultService results) {
        this.json = json;
        this.results = results;
    }

    @KafkaListener(
        topics = "${app.saga.results-topic}",
        groupId = "${app.saga.group-id}"
    )
    void consume(String raw) {
        SagaResultEvent event;
        try {
            event = json.readValue(raw, SagaResultEvent.class);
        } catch (JsonProcessingException ex) {
            throw new InvalidSagaResultException(
                "Invalid Saga result event", ex);
        }

        results.apply(event); // Spring bean proxy + local DB tx.
    }
}
~~~

Trong ví dụ, `SagaResultEvent`, `SagaResultService`, `InvalidSagaResultException` là các type ứng dụng cần triển khai. `results.apply` phải thực hiện kiểm signature/producer identity, tenant, inbox dedupe, version/state guard và outbox trong transaction. Kafka container chỉ commit/ack theo chính sách khi listener xử lý thành công.

**Không** mặc định `enable-auto-commit=true` nếu yêu cầu là at-least-once với DB side effect. Với Spring Kafka, cấu hình ack mode/error handler/retry/DLT cần được kiểm theo version framework.

### Retry và dead-letter không được làm mất trạng thái nghiệp vụ

Một event out-of-order có thể là:

- Event hợp lệ đến sớm cần **đợi prerequisite** rồi xử lý.
- Event stale sau terminal state phải bỏ qua.
- Event invalid/security violation cần DLT/quarantine.

Không retry vô hạn tất cả `IllegalStateException`. Phải phân loại dựa trên state machine, event version và khả năng tự phục hồi. Khi đưa record vào DLT, Saga vẫn phải có trạng thái/alert để không bị kẹt âm thầm.

## 19. Phân biệt failure injection và fault simulation

Một integration test có thể tạo lỗi theo nhiều cách, nhưng phải nói rõ đã mô phỏng gì:

| Mục tiêu | Cách tạo lỗi | Độ tin cậy của bằng chứng |
| --- | --- | --- |
| Inventory trả business rejection | WireMock 409 với error code hợp đồng | Kiểm HTTP adapter → Saga compensation |
| Payment xác nhận declined | WireMock response có code & operationId khớp | Kiểm definite failure path |
| Payment read timeout | WireMock delay dài hơn client timeout | Kiểm UNKNOWN, không tự kết luận failure |
| Payment API connection refused | HTTP server controlled close socket/host test | Kiểm transport handling |
| Payment đã charge nhưng response mất | WireMock/stateful fake lưu operation + trả timeout | Kiểm reconciliation/idempotency behavior |
| Kafka không nhận message | Tạm dừng broker/producer lỗi trong test cô lập | Kiểm outbox pending + retry |
| Relay crash sau broker ack | Inject failure ngay trước `markPublished` | Kiểm duplicate publish và consumer dedupe |
| Consumer crash sau DB commit | Fault point trước ack/offset | Kiểm redelivery và inbox |
| Inventory release fail | WireMock 503/timeout | Kiểm `COMPENSATION_FAILED` và recovery |
| Hai callback cùng lúc | Concurrent Kafka publish/test executor | Kiểm CAS/version/unique constraints |
| Event tenant mismatch | Publish raw event sai tenant | Kiểm reject, không ghi sai workflow |
| Schema version chưa hỗ trợ | Event fixture version khác | Kiểm DLT/quarantine và không transition |
| Deadline elapsed | Clock injection hoặc scheduler trigger | Kiểm MANUAL_REVIEW, không infinite pending |

**Lưu ý:** WireMock trả HTTP 200 giả lập payment là bằng chứng về logic ứng dụng **khi provider tuân theo hợp đồng giả định**, không chứng minh payment provider thật có hành vi đó. Với payment-critical flows, thêm contract/sandbox integration và quan sát vận hành theo quy trình cho phép.

## 20. Thiết lập Spring TestContext với PostgreSQL, Kafka và WireMock

Một cấu hình test full context minh họa Spring Boot 3.x, Java 17+, PostgreSQL và Kafka Testcontainers. WireMock chạy HTTP server cổng ngẫu nhiên.

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderPartialSuccessIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static KafkaContainer kafka = new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));

    static final WireMockServer inventory =
            new WireMockServer(options().dynamicPort());
    static final WireMockServer payment =
            new WireMockServer(options().dynamicPort());

    static {
        inventory.start();
        payment.start();
    }

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
        registry.add("app.inventory.base-url",
                inventory::baseUrl);
        registry.add("app.payments.base-url",
                payment::baseUrl);
        registry.add("app.saga.commands-topic",
                () -> "saga.commands.it");
        registry.add("app.saga.results-topic",
                () -> "saga.results.it");
        registry.add("app.saga.group-id",
                () -> "order-saga-it");
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    @BeforeEach
    void clearPartnerStubs() {
        inventory.resetAll();
        payment.resetAll();
    }

    @AfterAll
    static void closePartners() {
        inventory.stop();
        payment.stop();
    }

    // Các test methods bên dưới sử dụng context này.
}
~~~

**Điều kiện chạy:** Phải có Spring Boot JPA/JDBC/test, Spring Kafka, PostgreSQL driver, Testcontainers PostgreSQL/Kafka/JUnit, WireMock 3.x, Awaitility và migration đúng cho các bảng. `@ServiceConnection` cho PostgreSQL cần Boot 3.1+; namespace `org.testcontainers.kafka.KafkaContainer` và image Apache Kafka native yêu cầu Testcontainers version tương thích. Không trộn API Testcontainers phiên bản cũ/mới không kiểm tra.

Đoạn này là **khung integration test**: project phải triển khai controllers, orchestration workers, producer/consumer/relay và các bean nghiệp vụ tương ứng. Các HTTP paths và payload ở ví dụ tiếp theo là **contract minh họa** đã được chọn cho bài, không khẳng định có sẵn trong một codebase cụ thể.

### Quản lý lifecycle và test parallel

- Nếu một ApplicationContext cache giữ HTTP client trỏ tới WireMock static, WireMock server phải tồn tại cùng lifecycle với context. Dừng server khi context vẫn có thể được tái dùng ở test class khác sẽ gây flaky.
- `resetAll()` trên WireMock dùng chung không an toàn khi nhiều test song song. Chạy class tuần tự hoặc mỗi test có server/namespace riêng.
- Kafka topic/group phải thuộc test environment, không dùng production group; observer consumer không dùng chung group với listener nghiệp vụ.
- Dữ liệu ID/operation key phải riêng từng test. Cleanup **sau khi async workflow yên ổn**, hoặc dùng DB/schema/container độc lập.
- Không chạy integration test trên DB hoặc broker dùng chung với production. Không lưu API key/secret thật trong test source.

## 21. Test 1: payment bị từ chối và inventory được release

Giả sử business contract:

- `POST /v1/reservations` với idempotency key trả `200` cùng `reservationId` khi đã giữ hàng.
- `POST /v1/charges` trả `409` + `PAYMENT_DECLINED` theo error contract.
- `POST /v1/reservations/{reservationId}/release` trả `200` hoặc `204` khi đã release.
- `POST /api/orders` trả `202` với `workflowId` và cung cấp GET status.

**Chuẩn bị stubs trước khi tạo workflow**, tránh worker chạy trước lúc mock đã sẵn sàng:

~~~java
inventory.stubFor(post(urlEqualTo("/v1/reservations"))
    .willReturn(okJson("""
        {"reservationId":"res-test-41","state":"RESERVED"}
        """)));

payment.stubFor(post(urlEqualTo("/v1/charges"))
    .willReturn(aResponse()
        .withStatus(409)
        .withHeader("Content-Type", "application/json")
        .withBody("""
            {
              "code":"PAYMENT_DECLINED",
              "operationId":"{{jsonPath request.body '$.operationId'}}"
            }
            """)
        .withTransformers("response-template")));

inventory.stubFor(post(
        urlEqualTo("/v1/reservations/res-test-41/release"))
    .willReturn(okJson("""
        {"reservationId":"res-test-41","state":"RELEASED"}
        """)));
~~~

Trong adapter từ mục 16, một phản hồi decline chỉ được coi definite khi `PaymentErrorContract` xác minh operationId khớp. Stub sử dụng WireMock 3 response templating để chèn operationId từ request vào body; cần bật extension `response-template` nếu cấu hình server không tự hỗ trợ transformer đó. Như vậy ví dụ kiểm đúng tổ hợp status + error code + operationId theo contract, không suy đoán từ riêng HTTP 409.

### Request và assert trạng thái cuối

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import java.time.Duration;
import java.util.UUID;
import org.springframework.http.MediaType;

@Test
void declinedPaymentEventuallyReleasesInventory()
        throws Exception {
    // Setup inventory/payment WireMock theo contract đã chọn
    // phải được thực hiện trước lệnh POST bên dưới.

    String requestKey = "checkout-" + UUID.randomUUID();

    var response = mvc.perform(post("/api/orders")
            .header("Idempotency-Key", requestKey)
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"sku":"SKU-101","quantity":1,"amount":"149.90"}
                """))
        .andExpect(status().isAccepted())
        .andReturn();

    UUID workflowId = UUID.fromString(
            json.readTree(
                response.getResponse().getContentAsString())
                .path("workflowId").asText());

    await().atMost(Duration.ofSeconds(25))
        .untilAsserted(() -> {
            String status = jdbc.queryForObject("""
                SELECT status FROM order_sagas
                WHERE workflow_id = ?
                """, String.class, workflowId);

            assertThat(status).isEqualTo("CANCELLED");
        });

    // Trạng thái cuối CANCELLED chỉ hợp lệ khi release
    // được hệ thống xác nhận, không chỉ khi đã gửi command.
    var releaseCalls = inventory.findAll(
        postRequestedFor(urlPathMatching(
            "/v1/reservations/.*/release")));
    assertThat(releaseCalls).isNotEmpty();

    Integer completedEvents = jdbc.queryForObject("""
        SELECT COUNT(*) FROM saga_outbox
        WHERE workflow_id = ?
          AND message_type = 'order.completed'
        """, Integer.class, workflowId);
    assertThat(completedEvents).isZero();
}
~~~

**Lưu ý với WireMock API:** Các version có thể cung cấp matcher `moreThanOrExactly(...)` cho verify; nếu bản dùng không có, dùng `findAll(postRequestedFor(...))` và AssertJ `isNotEmpty()`. Vì at-least-once delivery/retry có thể tạo hơn một HTTP attempt, **không bắt buộc exactly one request** trừ khi đó là điều business contract cần kiểm và triển khai có bảo đảm. Assert rằng mọi retry sử dụng cùng operationId/idempotency key và provider chỉ tạo **một side effect** mới có giá trị hơn.

### Negative assertions bắt buộc

- Không có `OrderCompleted` event.
- Không có state `COMPLETED`.
- Inventory reservation đã thực sự được release theo fake provider state/response, không chỉ có một HTTP request gửi ra.
- Không có payment capture thành công.
- Hai request retry cùng idempotency key không tạo hai Saga.
- Dữ liệu `tenantId`/operationId trong command đúng workflow ban đầu.

## 22. Test 2: payment timeout không được kết luận là thất bại

Tình huống: Payment Service **đã charge** nhưng phản hồi `200` bị delay vượt read timeout của client. Một fake provider có trạng thái bền vững theo operationId giúp mô phỏng điều này:

1. `POST /v1/charges` nhận key `charge-{workflowId}` và ghi `CAPTURED` vào fake provider state.
2. Response bị delay đủ lâu để HTTP client timeout.
3. Saga ghi `PAYMENT_OUTCOME_UNKNOWN`, **không release inventory**.
4. Reconciliation gọi `GET /v1/charges/by-operation/{operationId}`.
5. Provider trả `CAPTURED` đúng operationId và paymentReference.
6. Saga chuyển `COMPLETED`, không charge lần hai bằng key khác.

~~~mermaid
sequenceDiagram
    participant O as Saga
    participant P as Stateful fake payment
    participant D as PostgreSQL
    participant I as Inventory
    O->>P: POST /charges Idempotency-Key=K
    P->>P: Ghi CAPTURED(K)
    Note over P,O: Response chậm khiến client timeout
    O->>D: PAYMENT_OUTCOME_UNKNOWN
    O->>P: GET /charges/by-operation/K
    P-->>O: CAPTURED(K, paymentRef)
    O->>D: COMPLETED
    Note over I: Không được release reservation
~~~

### Tại sao chỉ dùng WireMock fixedDelay là chưa đủ?

`withFixedDelay(...)` giúp tạo timeout nhưng **không tự chứng minh provider đã charge**. Có thể dùng WireMock scenarios, stateful extension hoặc một fake server sở hữu map `operationId → ChargeState` để trả status lookup. Khi mục tiêu là kiểm reconciliation và tránh double charge, fake cần ghi nhận operation identity và trạng thái như provider thật; chỉ verify request count không đủ.

### Cách viết assertion

- Sau khi cố tình giữ reconciliation worker lại bằng test gate/latch, assert state `PAYMENT_OUTCOME_UNKNOWN`.
- Assert Inventory chưa nhận release command/call.
- Cho phép reconciliation chạy; đợi `COMPLETED` bằng Awaitility.
- Assert `paymentReference` của Saga khớp lookup từ provider.
- Assert provider có đúng **một charge side effect cho operationId**, dù có thể nhiều HTTP attempts.
- Assert không có `ReleaseInventory`/`RefundPayment` được phát.
- Gửi lại cùng `Idempotency-Key` từ client và bảo đảm workflowId không đổi.

Tránh một phép kiểm flaky đòi “đã nhìn thấy UNKNOWN” khi scheduler có thể reconcile gần như ngay lập tức. Dùng một điểm đồng bộ test-controlled ở **trước reconciliation** để quan sát intermediate state; không dùng `Thread.sleep` rồi hy vọng race xảy ra.

## 23. Test 3: compensation thất bại và khôi phục sau retry

Payment xác nhận `DECLINED`, nhưng Inventory release trả `503` lần đầu. Saga **không được** chuyển `CANCELLED` trước khi release thành công.

Thiết kế test:

1. Stub reserve thành công và payment definitive decline.
2. Stub release đầu tiên trả `503`, lần tiếp theo trả `200 RELEASED` bằng WireMock Scenarios hoặc một fake có bộ đếm.
3. Gửi `POST /api/orders`.
4. Đợi state `COMPENSATION_FAILED` hoặc `COMPENSATING` với lastErrorCode được lưu — tùy state policy đã công bố.
5. Assert chưa có terminal `CANCELLED` và không có OrderCompleted event.
6. Khi retry/recovery chạy, assert release dùng **cùng operationId**, rồi đợi `CANCELLED`.
7. Assert fake inventory chỉ chuyển reservation từ RESERVED sang RELEASED một lần.

Nếu mọi release attempt đều lỗi đến hết retry budget:

- Saga phải ở `COMPENSATION_FAILED` hoặc `MANUAL_REVIEW`, có alert/correlation ID.
- Không được xóa outbox pending/repair task chỉ vì worker đã hết attempts.
- Recovery thủ công/automatic backoff sau đó có thể tiếp tục từ state đã lưu.
- Test phải kiểm trạng thái còn khả năng vận hành, không chỉ response 503.

### Lỗi bù trừ cũng có unknown outcome

Inventory có thể release thành công nhưng response timeout. Retry release cần same operationId, hoặc status lookup. Không được tăng lại tồn kho nhiều lần. Đây là lý do command compensation cũng phải **idempotent**, không chỉ forward commands.

## 24. Test 4: retry, duplicate event và cạnh tranh chuyển trạng thái

Một consumer nhận `PaymentSucceeded` hai lần sau crash window DB commit → offset chưa commit.

Bằng chứng tối thiểu:

1. Publish event `PaymentSucceeded` cùng `messageId`, `workflowId` và payload **hai lần** vào Kafka thật.
2. Dùng test-only attempt probe/offset observation để xác nhận consumer đã thật sự quan sát **cả hai deliveries**.
3. Kiểm `saga_inbox` có đúng một marker cho `consumerName + messageId`.
4. Kiểm Saga chỉ tạo một `order.completed` outbox command/event cho cùng business step.
5. Kiểm transition từ `CHARGE_PENDING` sang `COMPLETED` xảy ra một lần.
6. Kiểm downstream không thu tiền thêm bởi duplicate result event.

**Bẫy false positive:** Nếu kiểm `COMPLETED` ngay sau lần publish đầu, test có thể pass trước khi record thứ hai được consume. Phải dùng probe/barrier/offset đáng tin cậy trước khi kết luận đã kiểm duplicate handling.

### Test concurrency với hai kết quả mâu thuẫn

Gửi gần đồng thời `PaymentSucceeded` và `PaymentDeclined` cho cùng operationId. Một system đúng không được phát **cả** `OrderCompleted` và `ReleaseInventory` như hai nhánh terminal độc lập.

Policy có thể là:

- Chỉ nhận kết quả từ nguồn đáng tin/đã reconcile.
- State + version CAS chỉ cho transition hợp lệ.
- Event mâu thuẫn không tự override terminal state; đưa vào investigation.
- Payment status lookup với provider làm nguồn xác minh trong trường hợp outcome mâu thuẫn.

Test cần assert kết quả cuối tuân thủ một policy có thứ tự rõ ràng, không giả định kết quả của hai thread tùy ý là ổn. Sử dụng concurrent executor và barrier test, database unique/CAS làm bằng chứng thực thay vì một `synchronized` local.

## 25. Test 5: outbox relay crash và event không bị mất

Hai injection points đặc biệt quan trọng:

### Trước khi Kafka ack

Relay lấy outbox pending rồi broker không sẵn sàng. Outbox **không được** đánh dấu `published_at` nếu chưa có broker acknowledgement theo cấu hình producer. Khi broker hồi phục, relay publish lại cùng `messageId` và đúng Kafka key.

### Sau Kafka ack, trước khi markPublished

Record đã tồn tại trên Kafka nhưng relay crash trước cập nhật `published_at`. Khi khởi động lại, relay có thể publish duplicate; consumer inbox/dedupe phải giữ một business effect.

~~~mermaid
flowchart TD
    A["Outbox pending"] --> B["Kafka send"]
    B --> C{"Broker ack?"}
    C -->|No| D["Giữ pending, retry"]
    C -->|Yes| E{"Crash trước published_at?"}
    E -->|Yes| F["Publish lại cùng messageId"]
    E -->|No| G["Đánh dấu published"]
    F --> H["Consumer inbox dedupe"]
    G --> H
    H --> I["Một hiệu ứng nghiệp vụ"]
~~~

Đây là cách phân biệt **message đã được broker nhận** với **outbox đã đánh dấu gửi**. Không dùng `kafkaTemplate.send(...)` trả future làm bằng chứng đã ack nếu chưa chờ/quan sát kết quả tương ứng.

### Test thiết kế fault gate

Có thể cắm một hook test-only giữa `send future completed` và `UPDATE saga_outbox`, chủ động throw một exception/process restart. Hook chỉ hoạt động cho `messageId` thuộc fixture của test, không phải global boolean làm hỏng các test khác.

Sau recovery, kiểm cả:

- Outbox row của Saga không bị mất.
- Broker observer thấy ít nhất một record đúng identity.
- Nếu có duplicate, subscriber chỉ tạo một state transition.
- Relay cuối cùng cập nhật published metadata theo policy.
- Kafka group/offset không bị tranh bởi observer group trùng với listener nghiệp vụ.

## 26. Test dữ liệu và transaction đúng ranh giới

Spring TestContext tạo test-managed transaction khi method có `@Transactional`. Trong luồng Saga bất đồng bộ, điều này thường làm test khó hiểu:

- HTTP request qua `RANDOM_PORT` xử lý ở server thread/transaction riêng; rollback của thread test không tự rollback nó.
- `MockMvc` synchronous có thể chạy trên thread test và tham gia transaction test nếu method test annotated `@Transactional`, làm thay đổi thời điểm commit của service/outbox.
- Kafka listener/container thread dùng transaction/connection riêng; nó **không nhìn thấy** row fixture chưa commit của test theo isolation bình thường.
- `entityManager.flush()` không bằng `commit()`.
- Một transaction TestContext rollback mặc định có thể khiến `@TransactionalEventListener(AFTER_COMMIT)` không chạy, tạo test xanh giả.

**Chiến lược trong bài:** không annotate `@Transactional` trên full Saga integration test cần quan sát commit của request/service. Seed fixture bằng transaction đã commit, trigger workflow, rồi quan sát DB từ connection/transaction mới sau khi async steps hoàn thành.

### Cleanup an toàn

Ví dụ nguyên tắc cleanup theo workflowId (trên database/schema **chỉ thuộc test**):

~~~sql
-- Sau khi xác nhận workers đã dừng/không còn message liên quan:
DELETE FROM saga_inbox
WHERE workflow_id = :workflowId;

DELETE FROM saga_outbox
WHERE workflow_id = :workflowId;

DELETE FROM external_operations
WHERE workflow_id = :workflowId;

DELETE FROM order_sagas
WHERE workflow_id = :workflowId;
~~~

Nếu database còn bảng order, refund, reservation mirror, audit hoặc DLT metadata khác, cleanup phải xử lý theo FK/contract đúng thứ tự. **Không dùng DELETE toàn bảng trên DB dùng chung**, và không cleanup trước khi consumer đang chạy có thể ghi lại dữ liệu; nếu không, test suite sẽ flaky do late messages.

Với Kafka, không thể “xóa một event vừa publish” theo kiểu rollback. Cô lập topic/group, dùng eventId/workflowId duy nhất, observer filter theo fixture và TTL/retention của môi trường test. Các message trễ từ fixture đã xóa cần được chặn bằng lifecycle/namespace hoặc topic/schema cô lập.

## 27. Thiết kế ma trận kiểm thử theo từng ranh giới

| Failure injection | Saga state ngay sau lỗi | Recovery/compensation | Kết luận cần kiểm |
| --- | --- | --- | --- |
| Đơn trùng `Idempotency-Key` cùng payload | Workflow cũ | Không tạo workflow mới | Một order/operation |
| Cùng key nhưng payload khác | Conflict | Không tạo workflow | Không trộn hai request |
| Inventory out of stock xác định | `CANCELLED` | Không charge | Không có payment side effect |
| Inventory timeout sau khi đã reserve | `RESERVE_PENDING`/unknown | Reconcile reservation | Không reserve thêm với key mới |
| Inventory reserved, Payment declined | `COMPENSATING` | Release inventory | Cuối cùng `CANCELLED` |
| Inventory reserved, Payment timeout | `PAYMENT_OUTCOME_UNKNOWN` | Lookup payment | Không release mù |
| Payment captured, response mất | `PAYMENT_OUTCOME_UNKNOWN` | Reconcile captured | `COMPLETED`, một charge effect |
| Payment captured, downstream shipping fail | `COMPENSATING` | Refund/void và release | Terminal sau khi bù trừ được xác nhận |
| Inventory release HTTP 503 | `COMPENSATION_FAILED` hoặc pending | Retry cùng release opId | Không `CANCELLED` giả |
| Refund pending | `REFUND_PENDING` | Poll/callback | Không báo hoàn tiền đã xong |
| Kafka broker tạm down sau DB commit | Outbox pending | Relay retry | Command cuối được publish |
| Relay crash sau ack | Outbox pending có thể publish lại | Inbox dedupe | Một hiệu ứng |
| Consumer DB commit trước offset | Event có thể redeliver | Inbox dedupe | Một transition |
| Callback duplicate | State giữ nguyên | No-op có audit | Không duplicate outbox |
| Callback out-of-order | Guard reject/defer | Lookup/prerequisite | Không chuyển terminal sai |
| Hai conflicting callbacks | State/cas bảo vệ | Reconcile/manual review | Không hai outcome cuối |
| Wrong tenant/workflow | Không đổi | Quarantine/security alert | Không ghi chéo tenant |
| Unsupported message schema | Không đổi | DLT theo policy | Không deserialize/ghi sai |
| Deadline hết mà outcome unknown | `MANUAL_REVIEW` | Operator/reconcile | Không tự kết luận failure |
| Retry compensation exhausted | `COMPENSATION_FAILED`/review | Alert + redrive | Không mất repair work |

Ma trận này có thể chia thành nhóm tests nhỏ theo ranh giới để thời gian CI hợp lý. Những invariant quan trọng phải có ít nhất một test end-to-end qua phụ thuộc thật hoặc fake HTTP có hợp đồng rõ, không chỉ unit mocks.

## 28. Observability, vận hành và an toàn

Một Saga mắc kẹt không thể được giải quyết nếu không biết workflow đã đi đến đâu. Nên có:

- `workflowId`, `orderId`, `operationId`, `messageId` và `tenantId` trong logs/traces với quyền truy cập phù hợp.
- Lịch sử transition: state trước, state sau, nguồn event và thời điểm commit.
- Metrics: số Saga ở `PAYMENT_OUTCOME_UNKNOWN`, `COMPENSATION_FAILED`, `MANUAL_REVIEW` và tuổi Saga.
- Outbox pending age, Kafka consumer lag, retry/DLT rate, compensation success rate và reconciliation attempts.
- Cảnh báo khi stuck state vượt SLA; có owner và runbook rõ ràng.
- Mã lỗi public ổn định, không đưa raw payment error/body/credential vào response.
- Quyền redrive/force-complete hạn chế; thao tác thủ công có audit và điều kiện kiểm chứng remote state.

### Không đưa dữ liệu nhạy cảm vào metric labels

Tránh sử dụng requestId/eventId/customer email/card number làm label độ phân giải cao. Các ID có thể nằm trong structured logs/traces có phân quyền và retention theo quy định, không trở thành label toàn cục gây nổ cardinality hoặc rò PII.

### Reconciliation job cũng cần idempotent

Một job quét `PAYMENT_OUTCOME_UNKNOWN` có thể chạy song song trên nhiều node. Cần lease/optimistic lock, stable operation key, bounded retries và lastCheckedAt để không spam provider hoặc tạo hai compensation commands. Test một lượt chạy song song không tạo duplicated charge/release.

## 29. Những anti-pattern thường khiến integration test xanh giả

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Mock `InventoryService` và `PaymentService` rồi assert call order | Không kiểm HTTP status, timeout, payload, idempotency | WireMock + real HTTP client và request verification |
| `@Transactional` trên full Saga test | Che commit/outbox/AFTER_COMMIT và thay đổi boundary | Không mở test tx, cleanup committed state |
| `Thread.sleep(2000)` rồi assert | Racy trên CI chậm, lãng phí trên máy nhanh | Awaitility/bounded polling theo trạng thái bền vững |
| Timeout được map thành `DECLINED` | Có thể compensation sai sau remote success | `UNKNOWN` + reconciliation |
| Refund được gọi là “rollback charge” | Refund là operation mới có thể fail | Theo dõi refund riêng, kiểm remote outcome |
| Retry charge với UUID mới | Nguy cơ double charge | Stable operation ID/idempotency key |
| Outbox markPublished trước broker ack | Crash có thể mất command | Mark sau ack và chấp nhận duplicate |
| Inbox marker commit trước state | Replay bị bỏ qua dù state chưa thay | Marker/state/outbox cùng transaction |
| Chỉ assert Kafka record tồn tại | Chưa biết consumer đã xử lý | Assert DB outcome và replay behavior |
| Chỉ assert terminal `CANCELLED` | Có thể release chưa xảy ra | Assert remote reservation status/compensation receipts |
| Chỉ có happy-path test | Không thấy partial-success bugs | Failure matrix và fault injection |
| Không có unique constraint idempotency | Concurrent client retries tạo nhiều Saga | DB unique key + payload hash check |
| Global test boolean gây lỗi | Phá test song song/late worker | Gate theo workflowId/eventId |
| Cleanup trước khi async worker ổn định | Late event tái tạo row sau cleanup | Wait terminal/quiescence hoặc isolate container/topic |
| Dùng same Kafka group cho test observer | Tranh partition với consumer chính | Group riêng cho observer |
| Cho phép state terminal quay lại pending | Callback stale gây dữ liệu không nhất quán | Transition guard/version/CAS |
| Tuyên bố exactly-once end-to-end | Broker EOS không bao gồm provider ngoài | Dedupe, stable op IDs và reconciliation |

## 30. Bài thực hành

**Bối cảnh:** Checkout Service thực hiện Saga tạo đơn với Inventory Service, Payment Service, Kafka và PostgreSQL. API nhận `POST /api/orders` và trả `202 Accepted` cùng workflowId; client hỏi trạng thái qua `GET /api/order-workflows/{id}`.

Hãy triển khai lần lượt:

1. Vẽ sơ đồ có từng commit/ack boundary của Order DB, outbox relay, Kafka, Inventory và Payment.
2. Định nghĩa state machine gồm `RESERVE_PENDING`, `CHARGE_PENDING`, `PAYMENT_OUTCOME_UNKNOWN`, `COMPENSATING`, `COMPENSATION_FAILED`, `COMPLETED`, `CANCELLED` và `MANUAL_REVIEW`.
3. Tạo migration PostgreSQL cho `order_sagas`, `saga_outbox`, `saga_inbox` và `external_operations`; có unique idempotency key và version CAS.
4. Viết API bắt buộc `Idempotency-Key`; test cùng key/same payload và same key/different payload.
5. Implement local DB transaction cập nhật state + outbox; không gọi Payment HTTP khi giữ database transaction dài.
6. Chạy PostgreSQL và Kafka bằng Testcontainers; dùng WireMock dynamic ports để mô phỏng inventory/payment.
7. Viết test happy path: reserve thành công, charge thành công, Saga thành `COMPLETED`, một business charge effect và OrderCompleted event.
8. Viết test payment definitive decline: phải release inventory trước khi `CANCELLED`, không có success event.
9. Viết test charge timeout **sau provider đã capture** bằng stateful fake: quan sát `PAYMENT_OUTCOME_UNKNOWN`, reconcile thành `COMPLETED`, không release, không double charge.
10. Viết test release timeout: compensation không tự thành công; dùng stable operationId rồi retry/reconcile.
11. Inject crash sau broker ack nhưng trước outbox markPublished; kiểm duplicate Kafka record không tạo duplicate transition.
12. Gửi hai callbacks cùng `messageId`, có barrier chứng minh consumer đã thấy cả hai; assert inbox dedupe.
13. Gửi conflicting/out-of-order results, kiểm CAS và không tạo hai terminal outcomes.
14. Thêm test `MANUAL_REVIEW` khi hết reconciliation deadline; alert/repair task vẫn có.
15. Dùng Awaitility/polling có deadline, fixture riêng theo workflowId, cleanup sau khi workers không còn xử lý fixture.
16. Chạy suite nhiều lần, không phụ thuộc thứ tự test, ID sequence hoặc trạng thái từ test khác.

**Tiêu chí hoàn thành:** Các test chứng minh **local DB commit, broker delivery, downstream outcome và compensation** bằng quan sát độc lập; unknown outcome không bị nhầm với failure; retry không tạo double charge; Saga cuối cùng ở trạng thái đúng hoặc có pending/manual-review state được quản lý; không có dữ liệu/side effect từ tenant khác.

## 31. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có phân biệt partial success với unknown outcome? | Timeout → UNKNOWN, không tự DECLINED |
| Có vẽ đầy đủ ranh giới commit/ack? | HTTP, local DB, broker, consumer, remote operations |
| Saga có trạng thái bền vững và version guard? | Postgres state machine, CAS và transition tests |
| Có định nghĩa invariant nghiệp vụ? | Không COMPLETED thiếu payment/inventory evidence |
| Có giải pháp dual-write? | Transactional outbox + relay retry |
| Consumer có chống duplicate? | Inbox marker cùng transaction với state |
| Có idempotency key cho client và downstream? | Stable keys, unique constraint và payload hash |
| Payment timeout có reconciliation? | Lookup by operation ID, stateful fake |
| Compensation có idempotent và confirm? | Release/refund outcome theo contract |
| Khi compensation fail, có trạng thái/alert? | COMPENSATION_FAILED hoặc MANUAL_REVIEW |
| Có kiểm hai conflicting/out-of-order callbacks? | CAS, source verification, no terminal regression |
| Kafka producer ack có được phân biệt với consumer success? | Broker observer và DB assertion |
| Có test relay crash sau broker ack? | Duplicate publish + dedupe |
| Có kiểm bản ghi commit ngoài test thread? | DB query sau request, không dựa vào rollback test |
| Có kiểm side effect bên ngoài thật ở test? | WireMock stateful/verify, đúng operationId |
| Có bounded polling và tránh sleep cố định? | Awaitility + deadline |
| Có hạn chế infinite retry/DLT loops? | Retry budget, classification, repair workflow |
| Có phù hợp nhiều tenant/quyền truy cập? | Tenant-scoped state/command và security tests |
| Có tương thích schema event version? | Old/new fixtures, unsupported version handling |
| Có cleanup và broker group cô lập? | UUID fixtures, own topics/groups, quiescence |
| Có biết giới hạn của Testcontainers/WireMock? | Contract/sandbox validation khi cần |
| Có observability cho stuck Saga? | Metrics/alerts/audit transitions |

**Ghi nhớ:** Khi nhiều dịch vụ cùng tham gia một nghiệp vụ, **thành công của một bước không phải thành công của toàn bộ workflow**. Muốn xử lý đúng thành công một phần, hãy lưu trạng thái Saga, giữ identity ổn định, xác minh outcome chưa biết, bù trừ theo ngữ nghĩa thực và kiểm từng ranh giới qua HTTP, database và broker. Một integration test tốt phải chứng minh **hệ thống không tạo kết quả nghiệp vụ sai khi có lỗi**, chứ không chỉ chứng minh một request đã trả về đúng status.


