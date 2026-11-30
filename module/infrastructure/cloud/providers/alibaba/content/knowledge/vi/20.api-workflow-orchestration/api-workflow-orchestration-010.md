# Lựa chọn synchronous call, message queue và workflow trên Alibaba Cloud

## 1. Bài toán: một request đặt hàng có ba cách tổ chức xử lý

Nền tảng thương mại điện tử viết bằng Spring Boot trên Alibaba Cloud nhận lệnh `POST /orders`. Để hoàn tất đơn hàng, hệ thống có thể phải kiểm tra tồn kho, xác nhận thanh toán, tạo vận đơn, gửi email và cập nhật báo cáo. Một số bước cần trả kết quả ngay trước khi người mua rời trang checkout; số khác có thể chạy sau vài giây hoặc vài phút; một số kéo dài hàng giờ vì chờ đối tác hay phê duyệt.

Có ba mô hình thường được cân nhắc:

1. **Synchronous call:** service A gọi trực tiếp service B qua HTTP/gRPC và **đợi phản hồi** trước khi xử lý tiếp.
2. **Message queue / event-driven:** producer gửi message tới broker; consumers xử lý **bất đồng bộ**, thường có retry và backlog riêng.
3. **Workflow orchestration:** một bộ điều phối **giữ trạng thái tiến trình**, gọi nhiều tác vụ theo thứ tự, rẽ nhánh, chờ, retry và chạy bước xử lý bù khi cần.

Ba mô hình **không loại trừ nhau**: API có thể thực hiện validation đồng bộ, ghi RDS + outbox trong transaction, publish event qua ApsaraMQ for RocketMQ, rồi khởi động workflow CloudFlow cho phần cần điều phối nhiều bước. Chọn đúng là thiết kế **ranh giới chờ, chủ sở hữu trạng thái, bảo đảm giao việc và recovery**, không chỉ thay `RestTemplate` bằng `send()`.

Trong chương **API và điều phối ứng dụng** của module **CLOUD_PROVIDERS_ALIBABA**, bài học sử dụng Cloud-native API Gateway/API Gateway, ALB, ECS/ACK, Function Compute (FC), ApsaraMQ for RocketMQ, Simple Message Queue (SMQ/MNS), EventBridge, CloudFlow (Serverless Workflow), RDS/PolarDB, RAM và CloudMonitor làm ví dụ. Trọng tâm là quyết định kiến trúc **an toàn, mở rộng được, quan sát được và kiểm soát chi phí** chứ không chỉ dựng một đoạn code demo.

### 1.1. Mục tiêu học tập

Sau bài này, học viên có thể:

1. Phân biệt **synchronous request-response**, **asynchronous messaging** và **stateful workflow orchestration** về tính bền, coupling, latency và failure semantics.
2. Xây ma trận quyết định bằng **user-perceived latency, độ dài tác vụ, số dependency, yêu cầu coordination, RPO/RTO và throughput**.
3. Áp dụng timeout budget, cancellation, deadline propagation, retry có backoff, circuit breaker, bulkhead và idempotency cho synchronous calls.
4. Thiết kế **HTTP 202 Accepted + operation/status endpoint** cho công việc dài, thay vì giữ HTTP request chờ vài phút.
5. Chọn **RocketMQ, SMQ hoặc EventBridge** cho command/event, queue worker và fan-out; hiểu consumer group, FIFO, retry/DLQ.
6. Dùng **transactional outbox/inbox** để tránh mất event ở ranh giới DB–broker và duplicate side effects.
7. Biết vai trò **CloudFlow state machine**, FDL, Task/Choice/Parallel/Map/Wait, Retry/Catch và callback integrations.
8. Thiết kế **Saga** có compensation và xác định bước không thể hoàn tác như thanh toán đã capture hoặc email đã gửi.
9. Kết hợp API, queue và workflow thành hệ thống end-to-end với tracing, metrics, security, billing và runbook.
10. Hoàn thành lab có fault injection: payment timeout, worker crash, poison message, workflow failure và replay an toàn.

**Luận điểm:** *Sync tối ưu cho quyết định phải biết ngay; queue tối ưu cho tách tải và giao việc; workflow tối ưu cho một quy trình nhiều bước cần nhớ mình đang ở đâu và phải làm gì khi có lỗi.* Không có mô hình nào tự tạo exactly-once business effects.

## 2. Khái niệm nền tảng: chờ ai, giữ trạng thái ở đâu và lỗi xuất hiện thế nào?

| Trục | Synchronous call | Message queue | Stateful workflow |
| --- | --- | --- | --- |
| Ai chủ động? | Caller gọi callee và chờ | Producer publish, consumers chủ động/xuống broker nhận | Orchestrator điều khiển bước tiếp theo |
| Giao thức phổ biến | HTTP/HTTPS, gRPC | RocketMQ, SMQ, Kafka, AMQP | CloudFlow FDL, service APIs, callback |
| Caller nhận gì? | Kết quả hoặc timeout/error ngay trong request | Broker acceptance/queued receipt, **không phải business result** | Execution ID/status, có thể chờ trong flow chứ không chờ HTTP |
| Trạng thái giữa các bước | Caller stack hoặc DB ứng dụng | Broker offset/ACK, app DB và inbox/outbox | State machine execution history + DB nghiệp vụ |
| Xử lý offline/restart | Caller thường phải retry/new request | Broker giữ backlog tới retention, consumer resume | Workflow tracking/checkpoint theo mode |
| Độ kết dính runtime | Cao; callee chậm ảnh hưởng caller | Thấp hơn về thời gian; vẫn có contract coupling | Trung bình; flow coupling biết tên tác vụ và nhánh |
| Phân nhánh nhiều bước | Viết trong service code | Distributed choreography qua events | Choice, Parallel, Map, Wait, Retry/Catch |
| Lỗi khó nhất | Timeout, partial result, cascading failure | Duplicate, backlog, poison, expiry | Partial completion, compensation, stale callbacks |
| Quan sát | Request traces, p95/p99 | Topic/group lag, DLQ, end-to-end event age | Execution/state metrics, task history, business progress |
| Không bảo đảm | Caller timeout không chứng minh callee chưa commit | Broker ACK không chứng minh consumer xử lý xong | Flow Succeeded không chứng minh external side effect hoàn toàn đúng |

### 2.1. Một lời gọi đồng bộ vẫn có thể xử lý việc bất đồng bộ

`POST /jobs` có thể **đồng bộ** xác thực, ghi job vào RDS, trả `202` trong 50 ms nhưng việc thực thi job là **async** phía sau. Ngược lại, CloudFlow có một `Task` gọi HTTP bằng `RequestComplete` và **chờ đồng bộ giữa các state**, mặc dù toàn workflow có execution ID và tiếp tục lâu dài. Vì vậy không phân loại chỉ từ việc transport là HTTP hay có Function Compute.

### 2.2. Event, command và workflow step khác nhau

- **Event:** việc đã xảy ra, ví dụ `OrderPaid`; nhiều domain có thể nghe độc lập, không có một handler duy nhất được chỉ định.
- **Command:** yêu cầu hành động, ví dụ `ReserveInventory`; có owner/đầu ra nghiệp vụ rõ ràng, phải biết success/failure.
- **Workflow Task:** một bước trong process, ví dụ `ReserveInventory` rồi `CapturePayment`; orchestrator quyết định thứ tự, trạng thái và bước bù.

Một event `OrderPaid` **không** được dùng để khiến năm nhóm cùng charge payment; một command `CapturePayment` **không** nên fan-out cho năm payment workers thuộc năm consumer groups khác nhau.

### 2.3. Một request có thể có nhiều định nghĩa “thành công”

```text
HTTP 200: API đã hoàn thành hoạt động được mô tả ở endpoint.
HTTP 202: yêu cầu đã được chấp nhận để xử lý sau; chưa hoàn thành.
Broker SendReceipt: broker đã nhận message theo contract.
Consumer ACK: consumer báo đã xử lý message theo protocol.
CloudFlow Succeeded: flow đã đến trạng thái thành công.
Business Completed: RDS/PolarDB/payment ledger/warehouse đã đối soát đúng.
```

**Không thay thế business correctness bằng status của tầng giao tiếp.** Trong thanh toán, `200 OK` của một proxy có thể là `ACCEPTED` của gateway, chưa phải đã capture tiền; hệ thống cần hợp đồng trạng thái rõ.

## 3. Ma trận lựa chọn theo nhu cầu nghiệp vụ

| Yêu cầu | Ưu tiên | Lý do | Điều cần bổ sung |
| --- | --- | --- | --- |
| Đọc giá/stock hiện tại để hiển thị trong 100–300 ms | **Sync** | Người dùng cần phản hồi ngay, read-only | Cache, timeout, fallback và consistency |
| Kiểm tra quyền và validate input | **Sync** | Phải chặn request sai trước khi chấp nhận | RBAC, rate limit, validation |
| Gửi email sau khi đã tạo order | **Queue** | Không nên kéo dài checkout vì SMTP chậm | Retry, DLQ, idempotency |
| Resize file OSS có thể mất 1–5 phút | **Queue + 202** | Job dài, nhiều workers, một kết quả | Status endpoint, OSS claim-check, visibility/retry |
| Fan-out `OrderPaid` cho analytics/notification/loyalty | **Topic + consumer groups** | Mỗi domain nhận event độc lập | Event contract, per-group lag và replay |
| Reserve inventory → payment → shipment, có bước bù | **Workflow/Saga** | Nhiều bước có phụ thuộc và phải nhớ tiến độ | Compensation và stateful execution |
| Chờ người quản lý phê duyệt 2 ngày | **Workflow callback** | Không thể giữ HTTP hay consumer thread đợi 2 ngày | Token, timeout, auth và stale callback |
| Thực hiện 1.000 tác vụ trên mảng files với kiểm soát song song | **Workflow Map hoặc queue workers** | Cần fan-out/aggregate completion | Concurrency cap, rate limits và cost |
| Đẩy thay đổi RDS cho hệ phân tích T+1 | **Queue/CDC + DataWorks/MaxCompute** | Throughput/backfill và lịch batch | Durable source, watermark, data quality |
| Tích hợp nhiều dịch vụ qua event filtering mà không có quy trình stateful | **EventBridge** | Routing theo pattern, không phải saga engine | Retry/DLQ trên target, quota |
| API checkout cần xác nhận payment ngay nhưng email xử lý sau | **Hybrid** | Bước critical sync, non-critical async | DB outbox, event notification after commit |
| Quy trình có nhiều bước nhưng chỉ mất vài ms và không cần checkpoint | **Sync trong một service** | Ít thành phần và latency overhead | Không over-engineer bằng state machine |

### 3.1. Năm câu hỏi quyết định trước khi chọn sản phẩm

1. **Người dùng thật sự phải biết điều gì trước khi request kết thúc?** Chỉ `accepted`, hay phải biết `paid`, `reserved`, `shipped`?
2. **Tác vụ có thể lâu hơn HTTP deadline/gateway timeout không?** Nếu có, chọn async contract.
3. **Nếu caller/consumer chết giữa chừng, ai còn nhớ bước đang chạy và resume?** Nếu không có owner, cần DB job ledger hoặc workflow.
4. **Có nhiều bên cùng quan tâm một sự kiện hay một quy trình có thứ tự bắt buộc?** Fan-out phù hợp pub/sub; chuỗi trạng thái có nhiều nhánh/compensation phù hợp orchestration.
5. **Khi retry, điều gì có thể xảy ra hai lần?** Tiền bị charge, stock giảm, email gửi lại hoặc báo cáo cộng gấp đôi phải có idempotency/compensation.

### 3.2. Cây quyết định thực hành

```mermaid
flowchart TD
    S["Nghiệp vụ mới"] --> NEED{"Client phải biết kết quả ngay?"}
    NEED -->|Có| FAST{"Có thể hoàn tất trong deadline an toàn?"}
    FAST -->|Có| SYNC["Sync HTTP/gRPC + timeout/circuit breaker"]
    FAST -->|Không| API["202 + operation status / callback"]
    NEED -->|Không| MULTI{"Có chuỗi nhiều bước, chờ, nhánh, compensation?"}
    API --> MULTI
    MULTI -->|Có| FLOW["CloudFlow stateful workflow / Saga"]
    MULTI -->|Không| FAN{"Nhiều consumer domains cần event độc lập?"}
    FAN -->|Có| EVENT["RocketMQ topic + groups / EventBridge routing"]
    FAN -->|Không| Q["SMQ queue / RocketMQ worker group"]
    FLOW --> TASKS["Tasks có thể gọi FC, HTTP hoặc queue + callback"]
```

Cây trên là hướng dẫn kiến trúc, không phải định nghĩa tuyệt đối. **Workflow có thể chứa bước đồng bộ và gửi message**, còn **queue consumer có thể khởi chạy workflow**. Nên tránh dùng workflow cho mỗi phép cộng/truy vấn nhỏ nếu chi phí transition và vận hành vượt lợi ích.

## 4. Synchronous call: dùng khi nào và thiết kế thế nào?

Đường đi điển hình:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway / ALB
    participant O as Orders API (ACK/ECS)
    participant I as Inventory API
    participant D as RDS/PolarDB
    C->>G: POST /orders/preview
    G->>O: Forward request
    O->>I: GET stock + deadline
    I->>D: Read stock
    D-->>I: available
    I-->>O: 200 + snapshot
    O-->>G: 200 preview result
    G-->>C: 200
```

**Phù hợp:** validate, read model, tính quote nhỏ, truy vấn authorization cần kết quả ngay, hoặc một transaction nằm trong cùng database/service boundary. Nếu có 5 synchronous dependencies nối tiếp, tổng độ trễ và xác suất failure thường tăng; càng phải giới hạn fan-out và propagation.

### 4.1. End-to-end deadline chứ không chỉ HTTP client timeout

Giả sử sản phẩm yêu cầu **p99 API dưới 800 ms**. Một ví dụ chia budget:

```text
End-to-end budget:                 800 ms
API Gateway, TLS, routing:        100 ms
Orders app validation/business:   100 ms
Inventory RPC + network:         200 ms
RDS read/write:                  200 ms
Serialization, margin:           200 ms
Total:                            800 ms
```

Con số **chỉ minh họa**, không phải thời gian thực của Alibaba Cloud. Dùng metrics để thiết kế. Nếu inventory RPC timeout là 1 giây trong khi API total deadline 800 ms, caller đã hết thời gian trước khi RPC kết thúc. Propagate **deadline absolute** qua các hop, trừ thời gian đã tiêu trước khi gọi downstream; không đặt mỗi hop có timeout 30 giây.

### 4.2. Chính sách lỗi cần có

- **Timeout:** connection timeout và read/response timeout rõ; không treo vô hạn.
- **Retry:** chỉ tự retry khi operation idempotent/được bảo vệ bằng key; bounded attempts, exponential backoff + jitter.
- **Circuit breaker:** mở mạch khi callee lỗi dồn dập, tránh synchronous cascading failures.
- **Bulkhead:** tách connection pools/thread pools cho inventory, payment, analytics; một lỗi không chiếm mọi threads.
- **Rate limiting:** API Gateway/ALB + service/app quota theo caller/tenant và backend capacity.
- **Fallback:** chỉ với kết quả có thể chấp nhận stale; **không** tự chấp nhận payment/stock theo cached data vô thời hạn.
- **Tracing:** `traceId`, `requestId`, `idempotencyKey` theo một contract xuyên các services.

### 4.3. Retry nguy hiểm khi caller đã timeout

```text
Orders -> Payment.capture(idempotencyKey=order-1001)
Payment service đã COMMIT capture, nhưng HTTP response bị mất.
Orders nhận timeout và retry capture...
```

Nếu retry không có **provider idempotency key**, có nguy cơ capture hai lần. Nếu có key ổn định, payment service phải trả lại kết quả của request trước hoặc cho phép query transaction status để xác định outcome. HTTP timeout là **không biết kết quả**, không đồng nghĩa action thất bại.

### 4.4. Cloud-native API Gateway và ALB không phải workflow engine

Theo tài liệu Cloud-native API Gateway **23/06/2026**, mỗi route có thể đặt **timeout policy**; backend không trả trước hạn thì gateway trả **HTTP 504 Gateway Timeout**. Các **Traditional API Gateway** cũng có connection/write/read timeout riêng. **Không mặc định tăng gateway timeout lên hàng phút/giờ để xử lý job dài**: điều đó tiêu tài nguyên connection, giảm khả năng scale và không khôi phục state nếu client/ngateway disconnect.

Đặt `retry` ở gateway và ở client một cách độc lập có thể nhân attempts (`3 × 3 = 9` request) lên một endpoint có side effect. Review tổng retry budget, hỗ trợ idempotency và mức độ cần retry trên từng hop.

## 5. API bất đồng bộ: HTTP 202 + operation resource thay vì giữ kết nối

Khi việc xử lý mất lâu hơn deadline an toàn, HTTP API nên trả lại **receipt/resource ID** để client theo dõi. Một contract minh họa:

```http
POST /v1/jobs
Idempotency-Key: user-123-job-456
Content-Type: application/json

{"jobType":"resize-image","objectKey":"uploads/demo/original.jpg"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-9ce4
Retry-After: 3
Content-Type: application/json

{"operationId":"op-9ce4","status":"ACCEPTED"}
```

Client có thể gọi:

```http
GET /v1/operations/op-9ce4
```

```json
{
  "operationId": "op-9ce4",
  "status": "RUNNING",
  "createdAt": "2026-11-29T02:00:00Z",
  "updatedAt": "2026-11-29T02:00:03Z",
  "progress": 40,
  "resultUrl": null,
  "errorCode": null
}
```

Trạng thái nên có **ACCEPTED → RUNNING → SUCCEEDED/FAILED/CANCELLED** theo nguồn chân lý đã chọn (RDS job ledger hoặc workflow execution). Chỉ trả **202 sau khi yêu cầu đã được lưu bền vững hoặc giao vào broker được xác nhận** theo contract; không trả 202 rồi chỉ gửi message từ biến memory dễ mất khi Pod chết.

### 5.1. Những chi tiết API thường bị bỏ sót

| Vấn đề | Gợi ý |
| --- | --- |
| Idempotency của POST | Dùng `Idempotency-Key` và unique key trong DB; cùng key + payload khác phải trả conflict |
| Không có hàng đợi/tài nguyên | Trả `429` hoặc `503` với retry guidance, không nhận vô hạn |
| Status của một user | Kiểm tra ownership/tenant; không cho caller đoán ID rồi đọc job người khác |
| Polling dồn dập | Backoff/poll interval, `Retry-After`, webhook callback nếu phù hợp |
| Status stale | Công bố `updatedAt`, `lastProgressAt`, SLA |
| Kết quả lớn | Lưu file OSS và trả signed access theo quyền, không nhét payload lớn vào response |
| Cancel | `POST /operations/{id}/cancel` chỉ là **yêu cầu hủy có điều kiện**, không bảo đảm action downstream chưa chạy |
| Retention operation resource | TTL/status history phải dài hơn client polling/reconciliation window |
| Trả kết quả | Khi SUCCEEDED, có thể trả result link; khi FAILED, mã lỗi ổn định và khả năng retry |

### 5.2. Hai phương án triển khai 202

```text
Option A — Queue-backed:
POST -> RDS jobs + outbox (one DB transaction) -> HTTP 202
  -> Outbox Dispatcher -> RocketMQ/SMQ -> Worker -> RDS job state -> GET

Option B — Workflow-backed:
POST -> validate authorization/idempotency
  -> durable request ledger / CloudFlow StartExecution
  -> return operationId (mapping to ExecutionName) + HTTP 202
  -> CloudFlow tasks and callbacks -> RDS read model -> GET
```

Với Option B cần xử lý khoảng thất bại giữa **RDS commit** và **StartExecution**, hoặc giữa start thành công và cập nhật mapping, bằng durable dispatch/idempotent execution name/reconciliation. `StartExecution` chỉ xác nhận **đã bắt đầu hoặc đã tồn tại một execution cùng tên**, không xác nhận workflow thành công.

### 5.3. Vì sao HTTP 202 không có nghĩa dữ liệu sẽ chắc chắn hoàn thành?

HTTP 202 chỉ xác nhận yêu cầu đã được nhận để xử lý. Nếu queue message hết retention, workflow thất bại ở bước payment hoặc dữ liệu input sai, trạng thái cuối có thể là `FAILED`. Thiết kế **timeout/SLA**, completion notification và owner runbook; không quảng cáo “202 = guaranteed success”.

## 6. Message queue: dùng để tách tải và tách thời điểm producer–consumer

```mermaid
flowchart LR
    O["Orders service"] -->|"Publish OrderPaid"| T["RocketMQ topic orders_events_v1"]
    T --> C1["cg_email group"]
    T --> C2["cg_loyalty group"]
    T --> C3["cg_analytics group"]
    C1 --> EMAIL["Email provider"]
    C2 --> POINTS["RDS loyalty ledger"]
    C3 --> DW["OSS / MaxCompute"]
```

Một message sau khi broker chấp nhận có thể chờ tới khi consumer available, trong phạm vi **retention và resource quotas**. Một nhóm email chậm không buộc checkout request phải chờ nó; analytics có consumer group riêng, tiếp nhận cùng event theo tiến độ độc lập. Broker là **buffer và delivery layer**, không phải nguồn sự thật thay thế order/payment ledger trong RDS.

### 6.1. Chọn sản phẩm Alibaba Cloud cho messaging

| Dịch vụ | Cách dùng chính | Delivery/ordering | Lưu ý |
| --- | --- | --- | --- |
| **ApsaraMQ for RocketMQ 5.x** | Microservice events/commands, consumer groups, FIFO, delay, transaction messages | NORMAL/FIFO/DELAY/TRANSACTION topic types | Topic phải chọn đúng type; group retry/DLQ, retention, SDK mode |
| **Simple Message Queue (SMQ, formerly MNS)** | Work queue đơn giản với competing workers; topic→queue/HTTP subscriptions | Visibility timeout + DeleteMessage; FIFO khi hỗ trợ | SMQ queue không phải Kafka log offset |
| **ApsaraMQ for Kafka** | Event log/streaming và nhiều consumers replay theo offsets | Thứ tự trong partition; group commit offsets | Partition sizing, log retention, rebalances |
| **EventBridge** | Event bus/rule filtering/routing tới target như FC, RocketMQ, SMQ/HTTP | Retry/DLQ của event-delivery stage | Routing **không** đồng nghĩa durable Saga state |
| **CloudFlow** | Điều phối Task/Choice/Wait/Parallel/callback | Execution/state transitions | Không phải broker log với consumer groups |

Nếu bài toán chỉ cần queue để resize ảnh rồi xóa task sau khi làm xong, **SMQ queue** có thể đủ. Nếu cần `OrderPaid` cho nhiều domain với nhóm tiến độ độc lập và FIFO theo aggregate, cân nhắc **RocketMQ**. Nếu cần Kafka consumers phân tích log, replay theo partition offsets lâu dài, cân nhắc **ApsaraMQ for Kafka**. Nếu cần route cloud event theo nguồn/loại tới nhiều targets mà không giữ trạng thái trình tự business, cân nhắc **EventBridge**. Nếu cần nhớ từng bước của nhiều dịch vụ, chọn **CloudFlow** hoặc một orchestrator chuyên dụng.

### 6.2. Topic và queue không cùng nghĩa giữa sản phẩm

- RocketMQ topic chứa message queues nội bộ và consumers trong **cùng group** chia tải; nhiều groups tiêu thụ độc lập.
- SMQ queue là resource cụ thể với `ReceiveMessage`, `ReceiptHandle`, `DeleteMessage`; muốn fan-out tạo **SMQ topic + subscriptions đến nhiều queues**.
- Kafka topic gồm **partitions**; mỗi consumer group giữ offsets riêng theo partition, consumers trong group không thể chạy song song vô hạn nếu partitions giới hạn.
- EventBridge rule nhận event pattern, chuyển tới các targets; event bus không có mô hình group offset giống Kafka.

**Không gom tất cả consumer nghiệp vụ vào một RocketMQ group.** Nếu email, inventory và analytics dùng chung group, chúng có thể **chia** messages thay vì mỗi bên nhận đủ. Muốn fan-out, mỗi service/domain có group riêng.

### 6.3. Queue giúp gì và không giúp gì?

**Giúp:** đệm burst, decouple thời điểm, scale consumers, retry, chuyển lỗi tới DLQ, fan-out events. **Không tự giúp:** điều phối thứ tự business qua mười bước, biết bước nào đã bù, chờ human approval nhiều ngày, khôi phục event hết retention, bảo đảm mỗi business side effect đúng một lần hay tính chính xác của nghiệp vụ.

### 6.4. Thay vì 10 HTTP calls nối tiếp

```text
Synchronous chain:
    API -> Orders -> Inventory -> Payment -> Invoice -> Email -> Analytics
    mọi chặng đều nằm trong cùng caller deadline

Hybrid:
    API -> Orders DB transaction -> immediate response
       -> outbox event -> topic
          -> email group
          -> analytics group
          -> inventory group (nếu business cho phép eventual)
```

**Cảnh báo:** nếu checkout chỉ được xác nhận khi stock đã giữ và payment đã xác nhận, không thể chuyển hai bước này thành fire-and-forget rồi trả `ORDER_CONFIRMED`. Cần contract `PENDING` hoặc điều phối để trạng thái cuối chỉ công bố khi các điều kiện đúng.

## 7. Message reliability: outbox, inbox, retries và DLQ

### 7.1. Dual-write gap

Đoạn code có vẻ hợp lý nhưng dễ mất event:

```text
BEGIN DB
  UPDATE orders SET status='PAID'
COMMIT DB
publish OrderPaid to RocketMQ
```

Nếu Pod crash sau DB commit nhưng trước publish, order đã `PAID` mà event không tồn tại. Nếu publish trước commit DB, consumer có thể nhận `OrderPaid` cho giao dịch bị rollback. Không có transaction chung tự động giữa MySQL/RDS và broker chỉ nhờ code Java `@Transactional`.

### 7.2. Transactional outbox

```mermaid
flowchart LR
    API["Orders API"] --> TX["RDS single transaction"]
    TX --> O["orders updated"]
    TX --> OB["outbox row saved"]
    OB --> RELAY["Dispatcher / CDC"]
    RELAY --> MQ["ApsaraMQ RocketMQ/SMQ"]
    MQ --> WORK["Worker"]
    WORK --> INBOX["Unique inbox + business transaction"]
```

Trong **một transaction của cùng database**, cập nhật order và ghi **outbox event**. Một dispatcher chỉ publish sau commit, retry nếu broker unavailable. Nếu dispatcher crash **sau broker ACK nhưng trước đánh dấu SENT**, event có thể publish lại; **consumer phải deduplicate** bằng application event ID ổn định.

```sql
-- MySQL schema ví dụ, chỉ thực thi trên RDS/PolarDB lab.
CREATE TABLE outbox_events (
  event_id VARCHAR(80) NOT NULL PRIMARY KEY,
  aggregate_id VARCHAR(80) NOT NULL,
  aggregate_version BIGINT NOT NULL,
  event_type VARCHAR(60) NOT NULL,
  schema_version INT NOT NULL,
  payload_json JSON NOT NULL,
  publish_status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
  created_at DATETIME(6) NOT NULL,
  published_at DATETIME(6) NULL,
  KEY idx_publish_status_created (publish_status, created_at)
) ENGINE=InnoDB;

CREATE TABLE processed_events (
  consumer_name VARCHAR(100) NOT NULL,
  event_id VARCHAR(80) NOT NULL,
  result_status VARCHAR(32) NOT NULL,
  processed_at DATETIME(6) NOT NULL,
  PRIMARY KEY (consumer_name, event_id)
) ENGINE=InnoDB;
```

Không coi `outbox_events` là một queue bền vô hạn: cần cleanup/retention, retry policy, control concurrent dispatchers, poison-event quarantine và reconciliation. Khi dùng CDC trên outbox, cần quản lý schema/offset/replication delay. **Không đánh dấu outbox SENT trước khi broker acceptance thực sự được xác nhận**.

### 7.3. Durable inbox và ACK sau commit

```text
Consumer nhận eventId=evt-order-1001-v3
   -> Validate schema and payload
   -> DB BEGIN
       INSERT processed_events(group,eventId,...) with UNIQUE PK
       UPDATE business ledger exactly once
      DB COMMIT
   -> ACK broker

Nếu redeliver:
   -> UNIQUE conflict / already processed
   -> không cộng điểm/giảm stock lần hai
   -> ACK với kết quả đã được xác minh
```

**Không dùng `SELECT EXISTS` rồi `UPDATE` bên ngoài transaction**: hai workers có thể cùng nhìn thấy chưa có và cùng ghi side effect. Dùng unique key + transaction/conditional writes. Với email/payment gateway bên ngoài DB, inbox cần tích hợp **provider idempotency key** hoặc reconcile outcome; local transaction không bao phủ external HTTP call.

### 7.4. Retry không phải exactly-once

| Trường hợp | Cách xử lý |
| --- | --- |
| Broker không nhận message vì network | Dispatcher retry cùng event ID, không tạo event ID mới |
| Broker nhận nhưng producer timeout | Outcome không rõ; có thể đã publish, consumer dedup |
| Worker commit DB nhưng ACK mất | Broker redeliver, inbox suppress duplicate |
| Worker gọi payment API timeout | Query theo idempotency key / reconcile trước retry |
| Schema invalid/permanent error | Quarantine/DLQ, alert, không retry không giới hạn |
| Database tạm unavailable | Bounded retry với backoff/jitter, giới hạn concurrency |
| Broker retention hết trước khi consumer resume | Backfill từ outbox/event journal/OSS, không reset offset để tạo lại bytes đã xóa |

Theo tài liệu RocketMQ 5.x, NORMAL messages có vòng đời Ready → Inflight → Acked → Deleted theo retention, còn retry chuyển qua WaitingRetry/DLQ/Discard tùy policy. Các messages **đã ACK không lập tức biến mất khỏi broker**; thời gian giữ vẫn có hạn. Không suy ra chúng sẽ có thể replay bất kỳ lúc nào.

### 7.5. Dead-letter queue và trách nhiệm vận hành

DLQ dành cho messages thất bại sau hết retries. Bật retain policy, tạo destination được hỗ trợ, đặt permissions, cảnh báo và owner. **Không** tự động đưa DLQ quay lại original topic vô hạn: lỗi schema tồn tại sẽ gây loop và tăng phí. Re-drive phải có rate limit, canary, kiểm tra business ledger và audit người duyệt.

## 8. Message group, ordering và backpressure

### 8.1. Bảo đảm thứ tự đúng ranh giới

RocketMQ 5.x có **NORMAL**, **FIFO**, **DELAY**, **TRANSACTION** message types; topic cần khớp loại message. FIFO dùng **MessageGroup** để giữ thứ tự broker giao đối với cùng aggregate key. Với order transitions:

```text
MessageGroup="order:1001": Created -> Paid -> Shipped
MessageGroup="order:1002": Created -> Cancelled

Đúng: mỗi order có thứ tự riêng.
Sai: MessageGroup="all-orders" làm mọi đơn hàng xếp một hàng.
```

Nếu hai producers gửi event của cùng order **sai business order**, FIFO không sửa được; cần `aggregateVersion`/state machine và nguồn event authoritative. **FIFO không bảo đảm consumer xử lý exactly-once**, có thể redelivery sau failure.

### 8.2. Concurrency có giới hạn thực

```text
Actual useful throughput <= min(
  producer and broker quotas,
  queue/partition/message-group parallelism,
  consumer CPU/memory/inflight,
  downstream database/payment-provider limit
)
```

Tăng ACK worker từ 5 lên 50 Pods không giúp nếu RDS chỉ xử lý 500 writes/s hoặc tất cả messages thuộc một FIFO group. Autoscaling theo backlog count/oldest age và max HPA replicas phải có **downstream backpressure** để không làm sập DB.

### 8.3. Backlog drain estimate

Ví dụ:

```text
Producer rate          = 1,200 messages/s
Current consumer rate  =   900 messages/s
Net backlog growth     =   300 messages/s
After 30 minutes       =   540,000 messages accumulated

After scale, consumer  = 1,800 messages/s
Net drain rate         =   600 messages/s
Estimated drain time   =   900 seconds = 15 minutes
```

Đây là ước lượng **khi rate ổn định**, không bao gồm poison retries, hot groups, cooldown, network và storage. Nếu message retention còn ít hơn repair + drain window, phải xử lý nguy cơ expiry bằng outbox/archive hoặc thay retention **trong giới hạn được phép** trước khi dữ liệu bị xóa.

### 8.4. Khi nào queue lại làm hệ thống khó hơn?

Nếu nghiệp vụ yêu cầu ngay lập tức kiểm tra stock trước khi trả giá, thêm broker sẽ làm dữ liệu **eventually consistent**, cần status/read model, tăng bề mặt lỗi và khó khẳng định kết quả ngay. Nếu chỉ có một HTTP call rất ngắn và không cần buffer, thêm topic/group/DLQ có thể là over-engineering. Luôn tính cả **operational complexity**, không chỉ decoupling benefit.

## 9. Workflow orchestration: tại sao message chain không đủ?

Xét quy trình `ReserveInventory → AuthorizePayment → ArrangeShipment → NotifyUser`. Nếu mỗi service tự consume event và phát event tiếp theo, logic “đang ở bước nào”, “lỗi nào cần hoàn tiền”, “đơn nào chờ callback của kho” bị phân tán trong nhiều service; khi vận hành phải ghép trace across topics mới hiểu trạng thái toàn đơn.

**CloudFlow** là dịch vụ workflow serverless có state machines để **điều phối các tác vụ phân tán** qua Function Compute, cloud APIs, HTTP, VM/container (thông qua tích hợp phù hợp); nó quản lý execution order, state transitions, checkpoint và retry/catch. Việc sử dụng workflow có ý nghĩa khi business process có **long-running state, branching, wait hoặc compensation** rõ ràng.

### 9.1. Orchestrator biết và không biết điều gì?

**Biết:** một Task đã được gọi, trả kết quả nào, cần chuyển state nào; retries, state input/output, execution status theo workflow definition. **Không tự biết:** payment đã settle ngoài ngân hàng, inventory trong RDS có bị ghi trùng, HTTP response timeout có nghĩa service chưa xử lý hay không, compensation nên làm business gì. Những điều này phải được **tasks và business ledger** xác thực.

### 9.2. Flow states trong CloudFlow

| State | Công dụng | Ví dụ |
| --- | --- | --- |
| **Task** | Gọi FC, HTTP hoặc Alibaba Cloud API | Reserve inventory, issue invoice |
| **Pass** | Chuyển/biến đổi input, bước thử | Chuẩn hóa metadata/placeholder |
| **Choice** | Rẽ nhánh theo điều kiện | `amount > 5,000,000` thì manual review |
| **Parallel** | Chạy nhánh độc lập song song | Generate invoice và update analytics |
| **Map** | Lặp tác vụ trên tập phần tử | Resize 200 image objects |
| **Wait** | Tạm dừng trong khoảng hỗ trợ | Chờ trước khi check lại một tình trạng |
| **Succeed** | Kết thúc nhánh/flow thành công | Completed |
| **Fail** | Kết thúc lỗi với mã đã định nghĩa | Validation rejected |

Các FDL states có tên duy nhất, chuyển qua `Next` hoặc kết thúc với `End: true`; không đặt cả hai. **Pass không thực hiện HTTP business side effects**; nếu muốn cập nhật DB phải dùng Task gọi service có quyền.

### 9.3. Standard và Express khác nhau

Theo tài liệu CloudFlow 2026, **Standard mode** lưu chi tiết trạng thái từng bước, phù hợp complex/long-running jobs; **Express mode** nhắm tới low-latency/high-throughput đơn giản hơn và không lưu từng step-status giống Standard. Hỗ trợ tính năng có thể khác giữa modes; `StartExecution` OpenAPI được tài liệu **26/10/2026** mô tả chỉ hỗ trợ **Standard execution mode** tại thời điểm đó. Khi triển khai phải kiểm tra edition/Region/API thật.

### 9.4. Chọn workflow hay viết state machine trong RDS?

Với một quy trình 2 bước ngắn, không retry/chờ lâu, code Spring Boot + RDS state table có thể dễ hơn. Với 10 steps, human approval, timers, branch, callbacks và audit execution, CloudFlow tránh việc tự duy trì scheduler/checkpoint/partial-failure state machine. Tuy nhiên workflow vẫn cần **deployment/versioning, permission, cost, idempotency và business transition rules**.

## 10. Orchestration không phải transaction toàn cục: giới thiệu Saga

Mỗi microservice có database hoặc external system riêng, nên không có một ACID transaction mặc định bao phủ Orders DB, Inventory DB, Payment gateway và Shipping API. **Saga** biến một business process thành chuỗi local transactions `T1, T2, ...` và các thao tác bù `C1, C2, ...` khi thất bại.

```mermaid
flowchart TD
    START["Create order PENDING"] --> RES["T1: Reserve stock"]
    RES --> AUTH["T2: Authorize payment"]
    AUTH --> SHIP["T3: Book shipment"]
    SHIP --> DONE["Mark order CONFIRMED"]
    RES -->|Failure| REJ["Order REJECTED"]
    AUTH -->|Failure| RELEASE["C1: Release stock"]
    RELEASE --> REJ
    SHIP -->|Failure| VOID["C2: Void payment authorization"]
    VOID --> RELEASE
```

### 10.1. Compensation là transaction nghiệp vụ mới, không phải rollback MySQL toàn cục

**ReserveStock** có thể được bù bằng **ReleaseReservation** nếu reservation còn ở trạng thái cho phép hủy. **AuthorizePayment** có thể được bù bằng **VoidAuthorization** trước capture; nếu đã capture, có thể cần **Refund** và phí/độ trễ bên ngoài. **Email đã gửi** hầu như không thể “unsend”; có thể gửi correction email chứ không hoàn tác vật lý.

| Bước | Local commit | Compensation phù hợp | Giới hạn |
| --- | --- | --- | --- |
| Reserve inventory | Reservation ID và TTL | Release reservation | Không release sau khi đã fulfill mà không kiểm business state |
| Authorize payment | Authorization ID | Void authorization | Nếu gateway timeout, query status trước |
| Capture payment | Capture ID | Refund/adjustment | Không đồng nghĩa rollback; có thể mất phí |
| Book shipment | Shipping booking ID | Cancel booking | Có thể không cancel sau pickup |
| Send email | Provider send result | Correction email | Không thu hồi email đã nhận |
| Update analytics | Projection/version | Rebuild/overwrite derived state | Không sửa authoritative payment ledger tùy tiện |

### 10.2. Quy tắc Saga tốt

1. **Mỗi local step phải idempotent** theo `orderId/stepName/attempt business key`, trả lại committed result nếu được gọi lặp.
2. **Compensation cũng idempotent**, có trạng thái `REQUESTED/RUNNING/SUCCEEDED/FAILED`, có owner nếu thất bại lâu dài.
3. **Chỉ bù bước đã commit thành công**; nếu outcome mơ hồ, query source trước khi chạy bù.
4. **Retry transient errors** có deadline; business rejection không nên retry vô hạn.
5. **Không song song những bước có causal dependency**; Parallel chỉ cho tác vụ độc lập và có kết quả có thể hợp nhất.
6. **Final user-visible state** chỉ chuyển `CONFIRMED` khi mọi điều kiện bắt buộc đạt, hoặc công bố `PENDING`/manual review.

### 10.3. Hợp đồng trạng thái order

```text
PENDING
  -> INVENTORY_RESERVED
  -> PAYMENT_AUTHORIZED
  -> SHIPPING_BOOKED
  -> CONFIRMED

Failure:
  -> COMPENSATING
  -> CANCELLED / REJECTED

Exceptions:
  -> MANUAL_REVIEW (khi không rõ payment outcome hoặc compensation fail)
```

Không cho CloudFlow chỉ dựa vào tên state mà tự động UPDATE status mọi bảng. Các chuyển trạng thái phải được RDS/PolarDB **conditional update/unique constraint** bảo vệ, ví dụ `UPDATE orders SET status='CONFIRMED' WHERE order_id=? AND status='SHIPPING_BOOKED'`. Ghi audit mỗi bước, transaction IDs và payment/provider references.

## 11. CloudFlow: thiết kế state machine bằng Flow Definition Language (FDL)

**CloudFlow** sử dụng **Flow Definition Language** để mô tả state machine. Tài liệu 2026 dùng `Type: StateMachine`, `SpecVersion: v1`, `Name`, `StartAt` và danh sách `States`. Đây là DSL điều phối, **không phải Kubernetes YAML hoặc một message body**.

### 11.1. Flow đơn giản: Choice và Wait đúng cú pháp

```yaml
# FDL minh họa chạy trên CloudFlow Studio/Standard lab.
# Input ví dụ: {"requiresReview": true}
Type: StateMachine
Name: OrderDecisionDemo
SpecVersion: v1
StartAt: Decision
States:
  - Type: Choice
    Name: Decision
    Branches:
      - Condition: $Input.requiresReview == true
        Next: ReviewDelay
    Default: Approved

  - Type: Wait
    Name: ReviewDelay
    Seconds: 3
    Next: MarkReviewRequested

  - Type: Pass
    Name: MarkReviewRequested
    OutputConstructor:
      status: REVIEW_REQUESTED
    End: true

  - Type: Pass
    Name: Approved
    OutputConstructor:
      status: APPROVED
    End: true
```

Ví dụ này minh họa **rẽ nhánh**, **tạm dừng 3 giây**, và **kết thúc**; **không thật sự yêu cầu người duyệt**. Muốn chờ người duyệt, dùng `TaskMode: WaitForCustomCallback` và task token/callback có xác thực (mục 12), không hiểu `Wait 3 seconds` là “đã có approval”.

### 11.2. Task gọi Function Compute với Retry và Catch

```yaml
# FDL minh họa, phải thay ARN/function code/permissions thật.
Type: StateMachine
Name: InventoryTaskDemo
SpecVersion: v1
StartAt: ReserveInventory
States:
  - Type: Task
    Name: ReserveInventory
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/reserve-inventory/LATEST
      invocationType: Sync
      body:
        orderId: "lab-order-1001"
        requestId: "lab-reserve-1001"
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.InternalServerError
        Description: retry temporary FC errors
        MaxAttempts: 3
        IntervalSeconds: 2
        BackoffRate: 2.0
        MaxBackoffSeconds: 20
    Catch:
      - Errors:
          - FnF.ALL
        Description: route persistent failures
        OutputConstructor:
          status: RESERVATION_FAILED
        Next: ReservationFailed
    Next: ReservationSucceeded

  - Type: Pass
    Name: ReservationSucceeded
    OutputConstructor:
      status: RESERVED
    End: true

  - Type: Pass
    Name: ReservationFailed
    End: true
```

**Đây là mẫu FDL cần cấu hình FC thực**, không khẳng định đã chạy trong account nào. `Retry` dùng cho lỗi transient từ FC; `Catch` chạy **sau** khi retry hết và chuyển state khác. `ReservationFailed` trong ví dụ đang `Pass` để **trình diễn nhánh**, không đồng nghĩa workflow sẽ báo technical failure hay business đã compensating. Production cần `Fail`/status ledger hoặc bước xử lý bù được thiết kế rõ.

### 11.3. Tài liệu Retry/Catch cần đọc theo lỗi thực

Theo CloudFlow **Error handling 11/03/2026**:

- `Retry` có `Errors`, `Description`, `MaxAttempts`, `IntervalSeconds`, có thể có `BackoffRate` và `MaxBackoffSeconds`.
- `Catch` có `Errors`, `Description`, `Next` và optional `OutputConstructor`.
- Mỗi state có thể có nhiều rules; **rule đầu tiên phù hợp** được chọn; đặt lỗi cụ thể trước `FnF.ALL`.
- `Retry`/ `Catch` được hỗ trợ ở `Task`, `Parallel`, `Map` theo phạm vi.
- `FnF.TaskTimeout` khác `FnF.Timeout` toàn execution; không retry một `PaymentRejected` business error chỉ vì wildcard.

**Không retry mọi loại lỗi như nhau.** Ví dụ `InvalidCard`, `OUT_OF_STOCK` thường là business failure, cần chuyển trạng thái hoặc bù chứ không gửi request lặp 100 lần.

### 11.4. Giới hạn Wait state quan trọng

Theo **CloudFlow Wait 11/03/2026**, `Wait` theo số giây có giới hạn **1–300 giây (Standard)** và **1–20 giây (Express)** trong các mode được mô tả. Vì vậy **không đặt `Seconds: 172800` để chờ người duyệt 2 ngày**. Với approval dài, ưu tiên **Task callback + task token**, hoặc thiết kế scheduled execution/human approval có status DB phù hợp. Mỗi integration có timeout và execution lifetime riêng; phải kiểm tra quotas/limits thực tế.

### 11.5. ExecutionName và idempotency khi StartExecution

CloudFlow **StartExecution OpenAPI cập nhật 26/10/2026** quy định execution name phải unique trong cùng flow: nếu một execution cùng tên đang chạy, API trả lại execution hiện hành; nếu execution đã kết thúc, gọi với tên cũ trả `ExecutionAlreadyExists`. Do đó có thể dùng **tên execution được chuẩn hóa từ operationId** để giúp dedup start, nhưng **không dùng tên này làm unique business transaction guarantee**.

```text
operationId:  op-order-1001-20261129
FlowName:     OrderSagaLab
ExecutionName: op-order-1001-20261129
Input:       {"orderId":"1001","operationId":"op-order-1001-20261129"}
```

Nếu `StartExecution` timeout, **query DescribeExecution trước khi tạo ID mới**; nếu execution đã hoàn thành với tên đó, xử lý `ExecutionAlreadyExists` bằng cách đọc kết quả/ledger, không tự đặt tên khác để chạy lại payment. Với provider retry ở nhiều tầng, vẫn cần step-level idempotency.

## 12. CloudFlow TaskMode: sync, system callback và custom callback

CloudFlow hỗ trợ ba **service integration modes** theo tài liệu **11/03/2026**, nhưng **không phải mọi dịch vụ/API đều hỗ trợ cả ba**.

| `TaskMode` | Cách hoàn thành state | Dùng cho | Rủi ro cần kiểm |
| --- | --- | --- | --- |
| **RequestComplete** | Workflow chờ API response | Gọi FC/HTTP xử lý ngắn | Timeout, ambiguous side effect, retry |
| **WaitForSystemCallback** | Gửi async job; integrated service báo hoàn thành | Dịch vụ Alibaba hỗ trợ callback hệ thống | Underlying job có thể tiếp tục dù flow stop |
| **WaitForCustomCallback** | Workflow giữ task token; bên ngoài gọi `ReportTaskSucceeded`/`ReportTaskFailed` | Human approval, external worker, công việc dài | Token security, duplicate/stale callback, expiry |

### 12.1. HTTP integration không thay thế job queue

Ví dụ CloudFlow gọi HTTP:

```yaml
Type: StateMachine
Name: HttpWorkflowDemo
SpecVersion: v1
StartAt: CallService
States:
  - Type: Task
    Name: CallService
    Action: HTTP:Request
    TaskMode: RequestComplete
    Parameters:
      url: https://api.example.invalid/lab/validate
      method: Get
    End: true
```

Đây là URL placeholder **không thể chạy nguyên trạng**. Với service trong VPC, cần network accessibility/integration mechanism phù hợp (không mặc định CloudFlow truy cập mọi private Pod IP). Nếu HTTP call trả `202` ngay, `RequestComplete` chỉ xác nhận **HTTP response**, không tự chờ background job kết thúc. Muốn chờ job hoàn tất, dùng callback mode hoặc tích hợp hỗ trợ.

### 12.2. Custom callback với task token

```mermaid
sequenceDiagram
    participant F as CloudFlow
    participant Q as SMQ/RocketMQ
    participant W as External worker
    participant DB as Orders DB
    F->>Q: Publish task + one-time callback token
    Note over F: WaitForCustomCallback
    Q-->>W: Deliver task message
    W->>DB: Idempotent business transaction
    DB-->>W: Committed
    W->>F: ReportTaskSucceeded(token,result)
    F-->>F: Advance to next state
```

FDL minh họa **FC trung gian** nhận task token trong input và điều phối external worker:

```yaml
Type: StateMachine
Name: CallbackDemo
SpecVersion: v1
StartAt: DispatchTask
States:
  - Type: Task
    Name: DispatchTask
    Action: FC:InvokeFunction
    TaskMode: WaitForCustomCallback
    Parameters:
      resourceArn: acs:fc:{regionId}:{accountId}:functions/dispatch-task/LATEST
      invocationType: Async
      body:
        operationId.$: $Input.operationId
        taskToken.$: $Context.Current.TaskToken
    End: true
```

Function `dispatch-task` phải triển khai thật: publish message + bảo vệ token và gọi callback **sau** khi worker hoàn thành business effect. **Task token là credential có khả năng thay đổi trạng thái workflow**, không đặt nguyên token trong logs, event buses công khai hay URL mà không bảo mật. Handle **duplicate callback**, callback trễ sau timeout/cancel và retry nếu callback API timeout.

### 12.3. Workflow stop có hủy được external job không?

Không nên giả định. Tài liệu **Service integration modes** nêu ở `WaitForSystemCallback`, khi workflow bị stop, CloudFlow có thể thử **best-effort cancellation** nhưng job underlying vẫn có thể tiếp tục nếu thiếu quyền hoặc dịch vụ không phản hồi. Tương tự, khi custom callback task đã giao cho một ACK worker, CloudFlow stop không tự rollback database mà worker đã commit.

**Thiết kế:** `cancelRequested`, `cancellationToken/fencingVersion`, step idempotency, final reconciliation và manual stop/delete của external tasks theo policy. Thay workflow status thành `STOPPED` **không** tương đương `payment refunded`.

## 13. Orchestration và choreography: đặt quyền quyết định ở đâu?

### 13.1. Choreography bằng sự kiện

```mermaid
flowchart LR
    O["Orders emits OrderCreated"] --> T["RocketMQ topic"]
    T --> INV["Inventory consumes -> emits StockReserved"]
    INV --> T2["New domain event"]
    T2 --> PAY["Payment consumes -> emits PaymentAuthorized"]
    PAY --> T3["New domain event"]
    T3 --> SHIP["Shipping consumes"]
```

Mỗi dịch vụ tự nghe và phát sự kiện kế tiếp; không có trung tâm điều khiển duy nhất. **Điểm mạnh:** loose coupling, team autonomy, dễ thêm listener độc lập như analytics. **Rủi ro:** business process phân tán, khó biết tình trạng toàn cục, compensation rải rác, versioning/topic mesh phức tạp khi process nhiều nhánh và retry.

### 13.2. Orchestration có bộ điều phối

```mermaid
flowchart TD
    F["CloudFlow OrderSaga execution"] --> I["ReserveInventory Task"]
    I --> P["AuthorizePayment Task"]
    P --> S["BookShipment Task"]
    S --> D["OrderConfirmed"]
    P -->|"Failure"| CI["ReleaseInventory compensation"]
    S -->|"Failure"| CP["Void/Refund Payment compensation"]
    CP --> CI
```

Orchestrator là nơi mô tả **state transitions**, nơi quan sát tiến độ và routing theo lỗi. Các services chỉ thực hiện các business commands có hợp đồng rõ. **Điểm mạnh:** kiểm soát/recovery tốt cho long-running business transactions. **Rủi ro:** orchestrator biết nhiều domain, cấu hình flow có thể trở thành điểm coupling; cần versioning, SLO, permission và test tương thích API.

### 13.3. Hai cách có thể phối hợp

Không cần chọn một trong hai cho toàn hệ thống. Một kiến trúc Orders hợp lý:

- **CloudFlow** điều phối các bước **critical** của OrderSaga (reserve, authorize, ship, compensate).
- Sau khi `OrderConfirmed` đã được ghi vào RDS, **outbox + RocketMQ topic** phát `OrderConfirmed` cho email, loyalty và analytics.
- **EventBridge** có thể route OSS/FC infrastructure events tới target mong muốn mà không tham gia quyết định order có được confirm hay không.

Như vậy workflow không cần chờ email và analytics; nếu email lỗi, order vẫn hoàn tất với notification retry/DLQ riêng. Ngược lại, `payment authorization` không bị ẩn trong một fire-and-forget event listener khó đoán.

### 13.4. Khi nào choreography đủ?

Nếu mỗi consumer thật sự độc lập, sự kiện không định nghĩa một transaction nhiều bước, và failure của listener không ảnh hưởng trạng thái gốc, pub/sub là đủ. Ví dụ `CatalogPriceUpdated` kích hoạt search indexing và cache invalidation; mỗi downstream có thể retry độc lập. Đưa tất cả vào CloudFlow có thể tốn step transitions và làm tăng coupling không cần thiết.

## 14. Hybrid reference architecture: API, outbox, queue và CloudFlow

```mermaid
flowchart TB
    USER["Web/mobile client"] --> APIG["Cloud-native API Gateway / ALB"]
    APIG --> ORD["Orders Spring Boot on ACK"]
    ORD --> DB[("RDS/PolarDB: orders + operations + outbox")]
    ORD -->|"StartExecution via durable dispatcher"| FLOW["CloudFlow: OrderSaga"]
    FLOW --> RES["FC/HTTP: ReserveStock"]
    FLOW --> PAY["FC/HTTP: AuthorizePayment"]
    FLOW --> SHIP["FC/Queue callback: BookShipment"]
    RES --> INVDB[("Inventory DB")]
    PAY --> GATE["Payment provider"]
    SHIP --> SHIPAPI["Shipment provider"]
    FLOW -->|"Completion callback/read model update"| DB
    DB --> RELAY["Outbox dispatcher"]
    RELAY --> MQ["ApsaraMQ RocketMQ topic"]
    MQ --> EMAIL["cg_email worker"]
    MQ --> LOYAL["cg_loyalty worker"]
    MQ --> ANA["cg_analytics worker"]
    USER -->|"GET /operations/{id}"| APIG
```

### 14.1. Các ranh giới transaction

**Ranh giới A — HTTP request:** xác thực, validate và tạo order `PENDING`, ghi operation/outbox hoặc job dispatch intent trong RDS. Nếu không lưu được, trả lỗi; không trả `202` giả.

**Ranh giới B — Workflow start:** `StartExecution` có `ExecutionName` ổn định; nếu call timeout, query execution và reconcile với DB operation ledger. Workflow state không thay RDS uniqueness constraints.

**Ranh giới C — Business Task:** mỗi FC/HTTP/ACK worker có unique `stepExecutionId`/business idempotency key, commit trạng thái thực, sau đó mới trả success/callback.

**Ranh giới D — Publish domain event:** sau khi order hoàn tất, write outbox và publish; mỗi consumer group có own inbox, retry, lag và DLQ.

**Ranh giới E — Client read model:** `GET /operations/{id}` đọc trạng thái có nguồn xác thực; tránh phản hồi `SUCCEEDED` chỉ vì CloudFlow có một Pass terminal state trong khi payment DB chưa commit.

### 14.2. Eventual consistency có giới hạn công bố

Client có thể thấy `PENDING` trong 5–30 giây, rồi `CONFIRMED` hoặc `REJECTED`. Khi callback đến sau deadline, phải dùng `aggregateVersion`/conditional update để không đảo `CANCELLED → CONFIRMED` vô tình. Nếu cần strong consistency cho “người dùng vừa trả tiền”, có thể dùng read-your-writes từ authoritative payment ledger hoặc query workflow state đã mapping, nhưng phải chấp nhận ranh giới network/timeout.

### 14.3. Những nơi cần giới hạn scope của CloudFlow

- Không để workflow lưu **full thẻ thanh toán, secret, PII nhạy cảm** trong state input/output hoặc execution history.
- Truyền `orderId`, `operationId`, `payloadObjectKey` và minimal metadata; business data truy cập từ service có RBAC.
- Với payload lớn, lưu OSS và truyền pointer + version/checksum.
- Không dùng CloudFlow làm event broker cho mọi user notification; fan-out qua topic khi các consumers độc lập.
- Không giao mỗi image thumbnail một workflow nhiều nhánh nếu một queue worker có thể xử lý trực tiếp; chọn theo complexity thực tế.

## 15. Tiêu chuẩn một API-to-workflow contract có thể vận hành

```json
{
  "operationId": "op-order-1001-20261129",
  "operationType": "CREATE_ORDER",
  "schemaVersion": 1,
  "idempotencyKey": "checkout-1001-v1",
  "aggregateId": "1001",
  "requestedAt": "2026-11-29T02:00:00Z",
  "deadlineAt": "2026-11-29T02:10:00Z",
  "correlationId": "corr-1001",
  "payloadRef": "oss://private-bucket/lab/orders/1001.json"
}
```

Đây là **application contract**, không phải schema bắt buộc của `StartExecution`. Đầu vào API phải được validate về owner, tenant, payload size/type; OSS URI ở đây chỉ là placeholder, không có quyền truy cập tự động. Trong Production dùng RAM/STS/Signed URL hợp lệ theo tài nguyên thật, không truyền signed URL lâu hạn vào execution history.

### 15.1. Bảng state dành cho frontend và operator

| Status | Người dùng hiểu gì? | Điều kiện |
| --- | --- | --- |
| `ACCEPTED` | Hệ thống đã lưu bền yêu cầu | RDS job ledger/dispatch durable |
| `RUNNING` | Quy trình đang thực hiện | Có execution mapping và heartbeat/progress |
| `WAITING_APPROVAL` | Đang chờ người duyệt/tác vụ ngoài | Có deadline và owner, task token bảo mật |
| `COMPENSATING` | Đang xử lý bù sau lỗi | Biết các steps đã commit và kết quả compensation |
| `SUCCEEDED` | Business conditions đã xác minh | Payment/stock/shipping state/ledger đúng |
| `FAILED` | Không hoàn tất được | Có errorCode và retriable flag |
| `CANCELLED` | Yêu cầu bị hủy theo trạng thái hợp lệ | Side effects đã bù hoặc ghi pending compensation |
| `MANUAL_REVIEW` | Kết quả mơ hồ/cần con người quyết định | Không tự đánh dấu success hoặc refund |

**Không nên xóa lịch sử `COMPENSATING` chỉ vì đã về `CANCELLED`**. Audit state transitions, actor, timestamps và referenced payment/reservation IDs cần còn theo retention policy.

### 15.2. Mapping operation với execution

```text
operations table:
  operation_id unique
  idempotency_key unique within (tenant, operation_type)
  request_hash
  business_aggregate_id
  flow_name
  execution_name
  status
  version
  created_at, updated_at, deadline_at

workflow_events / task_log:
  operation_id, step_name, attempt, outcome
  downstream_reference, error_code, committed_at
```

Khi client retry `POST /orders` vì HTTP response bị mất, cùng idempotency key + request hash phải trả về operation đã tồn tại, **không tạo đơn hàng/flow mới**. Nếu key trùng nhưng payload khác, trả `409 Conflict` hoặc mã nghiệp vụ tương đương; không im lặng gắn hai yêu cầu khác nhau vào một operation.

## 16. Đi sâu vào năm tình huống: chọn một mô hình hoặc phối hợp

### 16.1. Tra cứu tồn kho trước khi hiển thị giá

**Đề bài:** frontend cần biết `availableQuantity` và `sellablePrice` trong khoảng vài trăm ms.

**Phương án:** gọi **sync HTTP/gRPC** tới inventory/price read model qua private network, timeout/deadline, cache TTL ngắn nếu đáp ứng consistency contract. Có thể dùng RDS/PolarDB read model hoặc Redis cache, nhưng quyết định mua hàng cuối cùng phải kiểm authoritative stock khi confirm order.

**Không nên:** publish `CheckStock` vào queue và đợi consumer callback trong một HTTP request nếu không có lý do rõ ràng; tăng latency và complexity so với một read đơn giản.

### 16.2. Resize ảnh sản phẩm từ OSS

**Đề bài:** một file ảnh có thể được xử lý từ 2 giây đến 2 phút, độ trễ không cần xuất hiện trong `POST /images`.

**Phương án:** API ghi job + outbox, trả `202`, worker SMQ/RocketMQ xử lý và ghi kết quả lên OSS, update RDS job status. Dùng `objectKey/versionId/checksum`, không đưa ảnh raw lớn vào message.

**Quan sát:** queue oldest age, worker success/fail, DLQ count, operation completion p95/p99 và OSS object existence. Nếu worker crash sau upload OSS trước ACK, retry phải phát hiện output đã có qua idempotency key/object version để không tạo hàng nghìn bản sao.

### 16.3. Thanh toán đơn hàng nhiều bước

**Đề bài:** cần reserve stock, authorize/capture payment và book shipment; có thể timeout hoặc bước bù.

**Phương án:** **CloudFlow Standard/Saga** cho process dài, các tasks gọi FC/HTTP hoặc ACK worker qua callback; API trả `202 + operationId` nếu không thể kết thúc trong request deadline. Payment/stock có authoritative ledger và idempotency keys.

**Không nên:** một chain `ReserveStockEvent → PaymentEvent → ShippingEvent` không có process owner/correlated state rồi mặc định cuối cùng sẽ nhất quán.

### 16.4. Xác nhận đơn thành công rồi thông báo

**Đề bài:** order đã `CONFIRMED` trong RDS; email, SMS, loyalty và analytics không nên chặn response.

**Phương án:** RDS outbox phát domain event `OrderConfirmed` lên **RocketMQ topic NORMAL**, bốn consumer groups độc lập nhận. Một group email lỗi chỉ làm notification trễ, không rollback đơn. Nếu loyalty points là điều kiện bắt buộc trước khi xác nhận order, nó phải là task critical trong Saga, không được âm thầm chuyển thành eventual optional step.

### 16.5. Phê duyệt hoàn tiền cao tiền

**Đề bài:** yêu cầu refund lớn cần 2 người duyệt, có thể chờ 2 ngày, phải audit approvals và giới hạn thời gian.

**Phương án:** **CloudFlow Standard + WaitForCustomCallback** hoặc thiết kế approval workflow riêng có durable state. Khi duyệt, worker/backend gọi `ReportTaskSucceeded` với token hợp lệ; khi từ chối/timeout, gọi failed/catch route theo policy. `Wait` state 300 giây **không** tự giải quyết chờ nhiều ngày. Dùng `approvalId`, deadline, reviewer ownership, signature, one-time token và business audit.

### 16.6. Bảng quyết định sau cùng

| Bài toán | Sync | Queue | CloudFlow |
| --- | --- | --- | --- |
| Read/validate nhanh | <text>Nên</text> | Ít lợi ích | Overkill |
| Background single task | API nhận/202 | **Nên** | Có thể nếu nhiều steps |
| Independent pub/sub | API tạo event | **Nên** | Không cần điều phối từng listener |
| Chờ human approval | Không giữ socket | Notification có thể dùng queue | **Nên** |
| Multi-step Saga với compensation | Cần handle idempotent task | Delivery từng bước/callback | **Nên** |
| High-volume stream analytics | Query/API có giới hạn | Kafka/RocketMQ/event pipeline | Chỉ cho jobs cần coordination |
| Long-running export 3h | `202` status | Worker queue/FC job | **Có thể** khi cần state/checkpoints |

## 17. Timeout, retry và cancellation: ngân sách lỗi xuyên cả ba mô hình

### 17.1. Timeout ngân sách nhiều tầng

```text
Client navigation timeout
  >= gateway overall route deadline
  >= app request deadline
  >= internal RPC deadline

Workflow execution timeout
  >= sum/critical path of states + queue/callback waits + recovery margin

Queue visibility/invisible duration
  > expected worker processing time per attempt (or extend periodically)

External payment provider timeout
  bounds only an attempt, not its eventual business outcome
```

Dấu `>=` là quan hệ thiết kế có thể hợp lý cho nested deadlines, không bắt buộc tất cả phải dùng cùng giá trị. Tránh `HTTP 504` tại gateway trong khi backend vẫn xử lý và commit: client retry có thể tạo **duplicate request** nếu API không idempotent.

### 17.2. Retry amplification khi lồng tầng

Giả sử API Gateway retry 3 lần, Orders API tự retry 3 lần, CloudFlow Task retry 3 lần và RocketMQ worker retry 3 lần. Trong trường hợp xấu, **tổng attempts tiềm năng có thể nhân lên tới 81** nếu mọi tầng cùng retry một side effect. Tầng này không nhất thiết dùng chung operation nên số attempts thật tùy kiến trúc; đây là ví dụ rủi ro **layered retries**.

**Giải pháp:** xác định **một retry owner cho mỗi boundary**, đưa `idempotencyKey` xuyên các attempts, giới hạn total deadline/attempts, dùng jitter và kiểm tra non-retryable errors. Khi gateway đã timeout/đã return `202`, không để client retry tạo workflow execution mới.

### 17.3. Lỗi có nên retry?

| Mã lỗi/thành công | Chính sách |
| --- | --- |
| `HTTP 429` | Exponential backoff + respect Retry-After, bounded attempts |
| `HTTP 502/503` transient | Retry nếu operation idempotent hoặc có key |
| `HTTP 504` payment capture | **Unknown outcome**: query/reconcile trước retry |
| `HTTP 400` schema validation | Permanent: reject/quarantine, không retry |
| `409 Conflict` stale order version | Business conflict: reload state/reconcile |
| `OUT_OF_STOCK` | Business reject/compensation, không retry vô hạn |
| `FC.ResourceThrottled` | Retry bounded trong CloudFlow; giảm concurrency |
| Callback đến sau flow timeout/cancel | Từ chối hoặc reconcile theo execution+step version; không revive flow mù quáng |
| Message processing failure | Broker retry/DLQ, not necessarily workflow retry simultaneously |

### 17.4. Cancellation là yêu cầu, không là rollback

Client hủy `operationId` khi shipment service đang chạy có thể gặp ba trạng thái:

1. Shipment chưa bắt đầu → stop task theo khả năng.
2. Shipment đã book nhưng chưa trả response → query shipment ID rồi cancel booking có điều kiện.
3. Shipment đã pickup → không thể hủy; phải manual review/return flow.

Vì thế operation state `CANCEL_REQUESTED` khác `CANCELLED`. CloudFlow `StopExecution` không hứa external HTTP/FC/ACK tasks đều bị hủy hay payment đã refund; cần **compensation/status reconciliation** độc lập.

### 17.5. Stop versus compensation theo thứ tự

```mermaid
sequenceDiagram
    participant U as User
    participant A as Orders API
    participant F as CloudFlow
    participant P as Payment provider
    participant D as RDS Ledger
    U->>A: Cancel operation
    A->>D: Mark CANCEL_REQUESTED with version check
    A->>F: Request stop or route to compensation
    F->>P: Query transaction outcome
    P-->>F: Already captured
    F->>P: Refund by idempotency key
    F->>D: Record refund reconciliation and final status
    D-->>A: CANCELLED or MANUAL_REVIEW
    A-->>U: Final state via GET operation
```

Sơ đồ là **business recovery design**, không phải CloudFlow tự động gọi API refund khi `StopExecution`. Nếu stop execution khiến branch compensation không chạy, operator phải khởi động một recovery flow riêng có ledger/approval. Đừng ngắt workflow trước khi đã có kế hoạch bù các side effects.

## 18. Dữ liệu, schema và versioning giữa API, event và workflow

### 18.1. Ba contract cần quản lý độc lập

| Contract | Ví dụ | Rủi ro version |
| --- | --- | --- |
| **HTTP API** | `POST /orders`, `GET /operations/{id}` | Client còn gửi field cũ/không hiểu status mới |
| **Message event** | `OrderConfirmed`, `schemaVersion=2` | Consumer cũ không parse payload v2 |
| **Workflow FDL/input** | `OrderSaga-v3`, `reservationId`, `paymentRef` | Execution đang chạy theo flow cũ khi deploy flow mới |

Tạo **contract tests** giữa producer/consumer, API compatibility tests, FDL version management và migration plan. Không ngẫu nhiên đổi tên Topic/ConsumerGroup để update JSON field optional, vì đổi group có thể thay starting offset/progress.

### 18.2. Luôn mang correlation metadata

```json
{
  "eventId": "evt-order-1001-confirmed-v3",
  "schemaVersion": 3,
  "eventType": "OrderConfirmed",
  "occurredAt": "2026-11-29T02:00:10Z",
  "aggregateId": "1001",
  "aggregateVersion": 8,
  "operationId": "op-order-1001-20261129",
  "workflowExecutionName": "op-order-1001-20261129",
  "correlationId": "corr-checkout-1001",
  "data": {"status":"CONFIRMED","currency":"VND","amount":"150000.00"}
}
```

Đây là application event envelope, **không phải schema broker tự bắt buộc**. `eventId` ổn định khi publish/replay; broker MessageId có thể thay khi producer retry; `aggregateVersion` giúp phát hiện out-of-order state. `amount` nên là decimal/string theo contract, không dùng floating point double cho tiền.

### 18.3. Input/Output của CloudFlow không phải nơi lưu bí mật

Trong execution history có thể có state input/output, logs, trace. Chỉ truyền reference IDs, **không** mang AccessKey, OAuth token, full customer PII, raw bank account/card details. Nếu cần dữ liệu lớn/nhạy cảm, lưu trong RDS/OSS private với RAM/STS/KMS policies và truyền ID để task tự truy xuất dưới least privilege.

### 18.4. Workflow version và in-flight executions

Khi deploy flow v3 trong lúc 1.000 executions v2 đang chạy, không giả định tất cả sẽ dùng logic mới; phải kiểm tra CloudFlow qualifier/version/alias semantics và policy thực tế. Với phá vỡ schema, **dual-read compatibility** hoặc giữ FC function alias v2 trong thời gian lưu execution; không xóa function version mà các task cũ vẫn cần.

### 18.5. Mô hình dữ liệu state ledger

```sql
-- MySQL ví dụ, lab-only; constraint thật cần DBA review.
CREATE TABLE operations (
  operation_id VARCHAR(80) NOT NULL PRIMARY KEY,
  tenant_id VARCHAR(80) NOT NULL,
  idempotency_key VARCHAR(120) NOT NULL,
  request_sha256 CHAR(64) NOT NULL,
  business_id VARCHAR(80) NOT NULL,
  status VARCHAR(24) NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  execution_name VARCHAR(128) NULL,
  created_at DATETIME(6) NOT NULL,
  updated_at DATETIME(6) NOT NULL,
  UNIQUE KEY uq_tenant_idempotency (tenant_id, idempotency_key)
) ENGINE=InnoDB;

-- Thực thi trong transaction và kiểm tra affectedRows=1:
UPDATE operations
SET status='RUNNING', version=version+1, updated_at=NOW(6)
WHERE operation_id='op-order-1001-20261129'
  AND status='ACCEPTED'
  AND version=1;
```

**Không** xóa/ghi đè `operations`/outbox/inbox đang có trong Production bằng schema lab; mọi DDL thực phải theo migration/backup/test. Khi retry cạnh tranh, conditional version update giúp phát hiện race; **không thay payment ledger**.

## 19. Quan sát và SLO: ba dashboard độc lập, một business trace

### 19.1. API layer

| Metric | Ý nghĩa | Khi bất thường |
| --- | --- | --- |
| HTTP p50/p95/p99 | Latency user thấy | Tách gateway/backend/DB spans |
| 4xx/5xx/504 | Validation, server errors, timeouts | Kiểm timeout budgets, dependencies |
| 429 throttling | Backpressure tại gateway | Rate limiting và capacity |
| Circuit breaker open rate | Downstream lỗi hệ thống | Kiểm trạng thái service và fallback |
| Idempotency conflicts | Client gửi trùng/khác payload | Kiểm client retry/unique keys |
| Operation accepted vs completed | API có trả 202 nhưng pipeline chết không? | Theo dõi age của job chưa xong |

### 19.2. Queue layer

| Metric | Ý nghĩa | Khi bất thường |
| --- | --- | --- |
| Producer send errors | Outbox relay gửi lỗi | Network, topic, auth, quota |
| Outbox pending age | DB commit xong nhưng chưa publish | Relay lỗi/thiếu capacity |
| Topic publish TPS and size | Burst vs broker capacity | Throttling và billable units |
| Consumer group lag count/age | Backlog chờ xử lý | Consumer offline, slow handler, hot FIFO group |
| Processing success/duplicate suppressed | Business effect được commit đúng? | Inbox/checkpoint bugs |
| Retry/DLQ ingress | Lỗi transient/permanent | Triage schema/permission/downstream |
| Retention headroom | Còn bao lâu trước event expiry? | Backfill/scale và emergency preservation |

### 19.3. CloudFlow layer

CloudFlow 2026 có các metrics **ExecutionsStarted, ExecutionsSucceeded, ExecutionsFailed, ExecutionsTimedOut, StateTransitions, ExecutionExecTimeMs** trong CloudMonitor. Xem **execution history và state duration** để xác định bước stuck ở callback, FC error hay retry loop; chi phí transition có thể tăng theo workflow complexity.

Một workflow có thể đang `Running` nhưng chờ approval hợp lệ; không báo lỗi chỉ vì thời lượng dài. Cần thêm **business-specific wait deadline**. Ngược lại flow `Succeeded` có thể là terminal Pass của nhánh `ReservationFailed` trong ví dụ FDL; phải dựa vào **status ledger/business gates**, không chỉ metric engine success.

### 19.4. End-to-end timeline cho Orders

```text
clientRequestedAt
  -> apiAcceptedAt
  -> operationPersistedAt
  -> workflowStartedAt
  -> reserveStockCommittedAt
  -> paymentAuthorizedAt
  -> shippingBookedAt
  -> orderConfirmedAt
  -> domainEventBrokerAcceptedAt
  -> emailConsumedAt / analyticsAppliedAt
```

Từ đó có **checkout decision latency**, **order confirmation SLA**, **outbox publish lag**, **notification freshness** và **analytics freshness** riêng. Một API p99 = 100 ms không chứng minh đặt hàng thành công nhanh nếu `OrderConfirmed` mất 20 phút.

### 19.5. Correlation và tracing an toàn

Ghi `operationId`, `orderId` đã che thông tin nhạy cảm, `workflowExecutionName`, `stepName`, `eventId`, group ID, broker message ID, retry attempt, error code và destination reference. Không log full payment/card/customer data. Dùng CloudMonitor, SLS/ARMS/OpenTelemetry theo stack có sẵn; kiểm tra log retention và phí.

## 20. Bảo mật: identity, network và quyền thay đổi trạng thái

### 20.1. Ranh giới quyền

| Principal | Chỉ được | Không nên |
| --- | --- | --- |
| Browser/mobile client | Gọi APIG/ALB public API với JWT/session | Giữ RocketMQ broker secret hoặc gọi CloudFlow admin API |
| Orders API RAM role | Tạo/chẩn đoán operation, start flow theo quyền hẹp | Tạo/xóa mọi flow hoặc đọc payment secrets |
| CloudFlow execution role | Invoke đúng FC/HTTP/cloud service actions cần cho states | `AliyunFullAccess` hay `oss:*` toàn account |
| Outbox dispatcher | Publish vào approved topic | Consume all groups, reset offsets, delete topics |
| Inventory worker | Reserve/release stock theo DB role hẹp | Quyền admin RDS toàn công ty |
| Payment worker | Gọi provider với secret lưu ở Secrets Manager | Ghi full credential vào workflow input/output |
| Email/Analytics group | Subscribe đúng topic, xử lý dữ liệu phù hợp | Đọc raw PII/payment data không cần thiết |
| SRE/on-call | Xem metrics/history, thực thi retry/replay có approval | Tự gọi refund hoặc reset latest cho mọi group |

### 20.2. Network path

```text
Internet clients
  -> Cloud-native API Gateway / ALB with TLS & auth
  -> ACK/ECS services in VPC
  -> Private RDS/PolarDB and message broker endpoints
  -> CloudFlow/FC via supported service integrations and RAM roles
```

Không giả định Flow/FC có thể gọi mọi private HTTP endpoint trong VPC nếu chưa cấu hình **network integration** thích hợp. Dùng TLS, least privilege, security groups, IP/CIDR whitelist hợp lý; không mở MySQL 3306 hoặc RocketMQ admin endpoint tới `0.0.0.0/0` chỉ để vượt lỗi kết nối.

### 20.3. Callback token là quyền để chuyển state

Ở `WaitForCustomCallback`, token có khả năng đánh dấu task thành công hoặc thất bại. Bảo vệ như **secret ngắn hạn**, ràng buộc `operationId/executionId/stepName/attempt`, không cho user tự cung cấp token tùy ý. Human approval API kiểm tra identity/role, quyền duyệt, chữ ký/nonce, deadline và **chỉ callback một lần sau khi ghi audit**.

### 20.4. Webhooks và event targets phải xác thực

HTTP callback/webhook từ payment provider/SMQ/EventBridge cần xác thực chữ ký, chống replay timestamp/nonce, bảo vệ HTTPS, lưu event ID và idempotent effect. Endpoint public chỉ vì broker có subscription không có nghĩa mọi POST tới đó đều đáng tin.

### 20.5. Kiểm soát dữ liệu đa tenant

Topic/ConsumerGroup name và `tenantId` trong message **không tự là tenant isolation**. Authorization phải được check khi API tạo operation, khi worker load dữ liệu theo ID và khi GET status. Có thể tách topics/groups/brokers khi yêu cầu data residency/sensitivity cao, nhưng cần tính quota/cost/ops.

## 21. Performance, scale và hạn mức ở từng tầng

### 21.1. Một pipeline nhanh không có nghĩa tất cả stages đều nhanh

Nếu API nhận 1.000 orders/s trong 10 phút:

```text
API accepted rate:         1000 operations/s
CloudFlow start capacity:  phải theo actual quota/edition
Payment provider quota:     500 authorizations/s
Inventory DB capacity:      700 reservations/s
Notifications consume:     2000 events/s
```

Nút cổ chai critical ở **payment 500/s**, không phải broker email 2.000/s. Nếu cứ khởi động 1.000 workflows/s mà không giới hạn in-flight/payment calls, backlog và fail/retry của CloudFlow sẽ tăng, provider throttle và phí transitions có thể tăng. **Control ingress** theo khả năng xử lý bền vững của critical path và SLO; không lấy peak API TPS làm mục tiêu cho mọi downstream.

### 21.2. Little's law để ước lượng concurrency

Trong hệ gần ổn định:

```text
Average concurrency ≈ arrival_rate × average_duration

Ví dụ: 100 orders/s × 8s/workflow active duration ≈ 800 concurrent executions.
```

Đây là **ước tính số workflows đang tồn tại/active** chứ không phải số FC instances cần chạy liên tục. Một workflow chờ callback vài giờ có thể giữ execution state nhưng không chạy compute trong toàn thời gian. Phải tra **CloudFlow concurrency/active executions quotas**, FC concurrent invocations và API Rate limits thực; không suy số worker từ số workflows.

### 21.3. Parallel và Map có giới hạn ngoài FDL

`Parallel` giúp rút ngắn critical path nếu tasks **thật sự độc lập**. `Map` fan-out tốt cho 1.000 ảnh, nhưng nếu mỗi ảnh gọi OSS/RDS, cần giới hạn concurrency, batching và rate limit để tránh 429/503. Nếu bước Payment và ReserveInventory có dependency/compensation, không tùy ý đặt Parallel chỉ để nhanh hơn.

**Đặt concurrency cap ở nhiều chỗ phù hợp:** API Gateway rate limit, queue worker/HPA max, FC reserved/concurrency quotas, CloudFlow Map integration limits (nếu mode hỗ trợ), RDS connection pool và payment provider quotas. Không tự giả định một parameter `maxConcurrency` hợp lệ trong mọi FDL state/SDK.

### 21.4. Hiệu quả buffer và backpressure

Queue giúp hấp thụ burst **đến giới hạn backlog/retention/storage**. Nếu producer luôn nhanh hơn consumers, backlog sẽ tăng mà không bao giờ về zero. Nếu đã chuyển từ sync sang async và API chấp nhận vô hạn, downstream bị backlog nhưng user vẫn nhận 202, tạo ra **unbounded promise**. Đặt ngưỡng từ chối sớm hoặc nhận hạn chế khi backlog/oldest age/retention headroom vượt SLO.

### 21.5. Tối ưu giữa synchronous critical path và workflow

| Thao tác | Thời lượng | Đường tối ưu thường gặp |
| --- | --- | --- |
| JWT validation | Vài ms | Gateway/app sync |
| Read product catalog | Vài chục ms | Cache/DB read model sync |
| Reserve inventory transaction | Vài chục–trăm ms | Sync Task/FC khi required |
| Payment provider call | Có timeout/unknown outcome | Task với idempotency và reconciliation |
| Book shipment external API | Giây–phút | Async Task/callback nếu lâu |
| Generate invoice PDF | Giây–phút | Queue worker + OSS, có thể workflow step |
| Send notification | Không critical | Queue groups |
| Produce daily analytics | Phút–giờ | DataWorks/MaxCompute batch (có thể orchestration cấp cao) |
| Wait for human approval | Giờ–ngày | Callback durable state, không giữ socket |

## 22. FinOps: chi phí workflow transitions, queue deliveries và ứng dụng

### 22.1. Cùng một use case có nhiều cấu trúc chi phí

| Mô hình | Phí chính | Chi phí ẩn cần tính |
| --- | --- | --- |
| **Sync API** | APIG/ALB request/traffic, ECS/ACK/FC compute, RDS | Waiting threads, timeout retries, cascading failures, peak provision |
| **Queue** | Broker instance, send/receive, storage, retention | Consumer Pods, retries/DLQ, operations và network |
| **CloudFlow** | **Step transitions** theo số states/branches/loops/retries | FC invocations, external HTTP/API, logs/monitoring, callback workers |
| **Hybrid** | Tổng phí các tầng thực sự sử dụng | Correlation, staging/testing, idempotency DB, error recovery |

Tài liệu CloudFlow **15/06/2026** mô tả **pay-as-you-go theo step transitions**, với mức tham khảo **5.000 transitions miễn phí/tháng/account** và **USD 0,25 cho 10.000 transitions**; giá/quota thay đổi theo thị trường/Region/khuyến mãi nên **không dùng làm hóa đơn Production**. `Parallel` và `Map` tính cả transitions của branches/iterations; `Choice` chỉ đi nhánh được chọn.

### 22.2. Dự toán transitions của Saga

Giả sử mỗi OrderSaga có:

```text
ValidateOrder         Task
ReserveStock          Task
AuthorizePayment      Task
Choice (success path) Choice
BookShipment          Task
FinalizeOrder         Task
PublishEvent          Task
```

Đường thành công dự kiến khoảng **7 transitions** theo cách đếm đơn giản cho từng state được chạy. Khi có retry hoặc compensation path, số transitions có thể tăng; cần dùng **CloudFlow metrics `StateTransitions` và pricing rule thật** để ước tính billable count. Nếu 100.000 orders/ngày, 7 transitions mỗi order tạo **700.000 transitions/ngày** trước retries, không tính FC/DB/broker. Đây **không** là con số giá tiền vì quota, execution mode và chi tiết billing cần xác nhận.

### 22.3. Dự toán fan-out của queue

```text
10,000 OrderConfirmed events/min
× 3 independent consumer groups
= 30,000 logical group deliveries/min (nếu tất cả subscribe mọi event)
```

Mức billable units thực còn tùy message size, type, edition, retries và broker pricing. Một event 4 KiB có thể được tính khác event 128 KiB. **Không nhân một giá chung cho RocketMQ, SMQ và Kafka**. Với EventBridge rules, số matching targets cũng ảnh hưởng delivery load/cost.

### 22.4. Hạn chế retry cost amplification

Giả sử một payment step lỗi thường xuyên, CloudFlow retry ba lần; mỗi lần FC tự retry HTTP ba lần. Một order có thể tạo tới **9 provider requests**, đồng thời CloudFlow transitions/FC invocations tăng. Cần chỉ định **retry owner**, provider idempotency, capped backoff và tối ưu endpoint error/timeout. Chi phí incident có thể cao hơn phí broker/flow thông thường.

### 22.5. Công thức chi phí toàn hệ

```text
Monthly_total ≈
    Gateway/ALB requests + traffic/egress
  + ECS/ACK/FC compute/runtime
  + RDS/PolarDB DB CPU/IO/storage/logs
  + Broker message sends/receives/storage/retries/DLQ
  + CloudFlow executed step transitions
  + EventBridge rules/targets (if used)
  + OSS objects/requests/download
  + SLS/ARMS/CloudMonitor traces/log retention
  + backup/DR/cross-region/network
```

Tính từng khoản theo **Alibaba Cloud Pricing Calculator** và hóa đơn của resource IDs thật. **FinOps tốt không chọn rẻ nhất theo một request** nếu phần đó làm tăng RPO, lỗi double payment hoặc vận hành không thể khôi phục.

## 23. Troubleshooting: lỗi đi qua API, queue hay workflow?

### 23.1. Cây chẩn đoán

```mermaid
flowchart TD
    START["User thấy order chưa hoàn thành"] --> API{"HTTP request return gì?"}
    API -->|"504 / timeout"| TIME["Check backend transaction + idempotency ledger"]
    API -->|"202 Accepted"| LEDGER{"Operation ledger còn và status?"}
    LEDGER -->|"Missing"| BUG["202 before durable accept?"]
    LEDGER -->|"ACCEPTED"| DISPATCH["Outbox / workflow StartExecution status"]
    LEDGER -->|"RUNNING"| EXEC["CloudFlow execution history"]
    EXEC --> TASK{"Task stuck/failing?"}
    TASK -->|"Callback wait"| CALLBACK["Check token/worker/deadline"]
    TASK -->|"Payment unknown"| PAY["Query provider by idempotency key"]
    TASK -->|"Retry exhausted"| COMP["Catch/compensation/Manual Review"]
    DISPATCH --> MQ{"Queue lag/retry?"}
    MQ -->|"Lag increasing"| BACK["Scale/repair downstream, retention headroom"]
    MQ -->|"DLQ"| POISON["Fix poison, controlled re-drive"]
```

### 23.2. Sự cố phổ biến

| Triệu chứng | Nguyên nhân thường gặp | Bước cần làm |
| --- | --- | --- |
| `HTTP 504` nhưng có hai orders | Client retry sau commit, thiếu idempotency key | Query DB by key, sửa API unique constraints |
| `202` nhưng không có job | API trả trước durable record/broker acceptance | Sửa write boundary, audit outbox |
| Order `PENDING` mãi | Dispatcher lỗi hoặc flow chưa start | Outbox pending age, StartExecution/DescribeExecution |
| Flow `Failed` do FC quota | FC concurrency/throttling | Giảm fan-out/retry, xin quota đúng |
| Flow `Succeeded` nhưng order vẫn `PENDING` | Terminal Pass thay business update | Query ledger, sửa flow success gate |
| Workflow `Waiting` rất lâu | Custom callback chưa gửi/không valid | Token lifecycle, external worker logs, deadline |
| `StartExecution` báo `ExecutionAlreadyExists` | Duplicate execution name đã kết thúc | Query status, không đổi tên chạy lại payment |
| Flow stopped, FC still running | Cancellation best effort, external job không bị ngắt | Query resource/job, compensate/terminate có quyền |
| Một email được gửi hai lần | Consumer ACK mất, inbox/provider key thiếu | Durable dedup, provider reconciliation |
| Notification lag cao | Worker chậm, provider 429, broker backlog | Group lag, retry/backoff, rate limit |
| FIFO một order kẹt | Poison message/head-of-line blocking | Tìm MessageGroup, DLQ, status recovery |
| Broker DLQ rỗng dù retry hết | Retain policy chưa bật/sai DLQ topic | Kiểm group policy/trace, backfill từ source |
| Callback cũ đặt order thành CONFIRMED sau CANCELLED | Thiếu version/fencing, stale token | Reject stale callback, conditional DB update |
| Charge tiền nhưng inventory bù sai | Saga không query payment status khi timeout | Authoritative payment reconciliation + manual review |
| Cost spike sau deploy flow | Retry loop, Map fanout không cap, high transition count | Metrics StateTransitions/FC/broker, rollback |
| Gateway gọi private service không được | VPC/SG/CIDR/TLS/route misconfiguration | Sửa private networking, không mở Internet bừa |

### 23.3. Runbook khi payment outcome mơ hồ

1. Ghi `operationId`, `orderId`, `idempotencyKey`, provider request/capture/authorization references, thời gian UTC và status RDS.
2. **Tạm dừng retry payment** nếu không có chắc chắn về outcome.
3. Query provider theo idempotency key/reference; so với webhook đã verify chữ ký và payment ledger.
4. Nếu đã authorized/captured, lưu business result và tiếp tục Saga từ state phù hợp (không charge lại); nếu giao dịch thất bại, branch compensation/reject.
5. Nếu provider không trả lời/không rõ outcome, chuyển `MANUAL_REVIEW`, có deadline/escalation; không tự refund rồi authorize lại vô hạn.
6. Sau fix, kiểm tra không double capture/duplicate inventory allocation, lưu log/trace IDs và corrective action.

### 23.4. Runbook khi queue backlog sắp hết retention

1. Lấy broker/topic/group, oldest pending age, retention hours, DLQ và outbox journal availability.
2. Tính `remainingRetention = retention - oldestAge` và `estimatedCatchup = backlog / netDrainRate`.
3. Nếu headroom nhỏ hơn estimated repair + catchup + safety margin, **ưu tiên bảo tồn nguồn events**, xem retention config theo limit và backfill.
4. Sửa lỗi consumer/downstream trước khi scale; nếu DB đã quá tải, tăng Pods làm tình hình xấu hơn.
5. Canary replay/re-drive với inbox dedup, bảo vệ event ordering và business source of truth.
6. Đối soát `source distinct eventIds` với `consumer processed` và business aggregates sau khôi phục.

### 23.5. Runbook khi workflow compensation thất bại

1. Dừng chuyển trạng thái business sang `CANCELLED` hoàn toàn nếu compensation chưa xác minh.
2. Ghi các steps đã committed (`reserveId`, `authorizationId`, `shipmentId`), actions bù đã thử và errors.
3. Retry **chỉ compensation idempotent** (một `releaseReservationId` không release hai lần).
4. Với provider timeout, query trạng thái thật trước; không refund/void theo giả định.
5. Chuyển `MANUAL_REVIEW`, owner và deadline khi không thể bù; có audit.
6. Khi tất cả side effects đã được xử lý, cập nhật operation ledger theo conditional version và thông báo client.

## 24. Bài thực hành: chọn mô hình đúng và xây ứng dụng Orders có thể khôi phục

### 24.1. Phạm vi, giả định và an toàn

Thực hành trên **account Alibaba Cloud lab/sandbox** có quyền và ngân sách được duyệt. Các tài nguyên mẫu:

```text
Region:                   Region lab do tổ chức cấp
Entry point:              Cloud-native API Gateway/ALB (nếu có quyền)
Application:              Spring Boot Orders API trên ECS/ACK hoặc local lab
Database:                 RDS MySQL / PolarDB MySQL lab
Queue:                    RocketMQ 5.x NORMAL topic orders_events_lab
Consumer groups:          cg_email_lab, cg_analytics_lab
Optional job queue:       SMQ queue image_resize_lab
Workflow:                 CloudFlow Standard flow OrderDecisionDemo
Function Compute:         reserve-inventory / dispatch-task functions lab
Object storage:           OSS private bucket (chỉ nếu test image job)
Monitoring:               CloudMonitor, SLS/ARMS theo quota
Budget:                   Giới hạn thời gian và cost guard rõ ràng
Data:                     orders 1001–1020 hoàn toàn giả lập, không PII
```

**Không dùng môi trường checkout/payments thật.** Những ví dụ payment gateway chỉ dùng mock có thể kiểm soát idempotency; không charge thẻ hoặc gửi email thật. Nếu không đủ quyền tạo service, xây mô hình mô phỏng, nộp kết quả **expected**, không tuyên bố đã chạy trên Alibaba Cloud.

### 24.2. Nhiệm vụ A — Ra quyết định kiến trúc

Với các yêu cầu sau, học viên nộp một bảng lựa chọn và lý do:

| Yêu cầu | Tiêu chí | Lựa chọn hợp lý |
| --- | --- | --- |
| Kiểm tra SKU tồn kho để hiển thị | p99 nhỏ, read-only | Sync API |
| Tạo 100 thumbnail từ OSS | Có thể chạy nhiều phút, worker scale | 202 + SMQ/RocketMQ queue |
| Báo `OrderConfirmed` cho 3 services | Fan-out độc lập | RocketMQ topic + groups |
| Reserve + authorize + ship + compensate | Nhiều local transactions và rollback có điều kiện | CloudFlow Saga |
| Chờ người duyệt refund 2 ngày | Durable wait và callback | CloudFlow custom callback |
| Route OSS ObjectCreated tới Function Compute | Cloud service event rules | EventBridge |

Với mỗi quyết định, giải thích **ai giữ trạng thái, source of truth ở đâu, khi thất bại ai retry, có cần idempotency không, người dùng thấy trạng thái gì**. Không chấp nhận chỉ viết “async nên dùng MQ” mà thiếu contract.

### 24.3. Nhiệm vụ B — Sync HTTP và deadline

1. Triển khai endpoint read-only `GET /v1/inventory/sku-001` trả `available` và `checkedAt`.
2. Gọi qua APIG/ALB hoặc ingress lab tới Inventory API, đặt **request deadline ngắn**, logging correlation ID.
3. Mô phỏng downstream delay 1.500 ms (mock service), đặt timeout ở client nhỏ hơn giá trị đó.
4. Xem `timeout`/gateway `504` theo tầng phát sinh, xác nhận **không** ghi thay đổi business nào ở read-only endpoint.
5. Đo p50/p95/p99 trong các runs healthy/degraded; bật circuit breaker/fallback nếu phù hợp.

**Nghiệm thu:** khi inventory down, API không treo vô hạn, không làm cạn toàn bộ thread pool; request trả lỗi/điều kiện fallback đã định nghĩa. Không áp mẫu fallback stock stale cho bước **commit/giữ hàng**.

### 24.4. Nhiệm vụ C — API trả 202 có durable operation

1. Tạo `operations` và `outbox_events` trong MySQL lab theo mục 7/18.
2. `POST /v1/jobs` nhận `Idempotency-Key: lab-user-001-job-001`; trong **một DB transaction**, insert operation `ACCEPTED` và outbox event `ProcessJobRequested`.
3. API trả `HTTP 202` với `operationId` và `Location` chỉ sau khi transaction commit.
4. Worker nhận queue message và đổi status `RUNNING → SUCCEEDED` bằng conditional update.
5. Client gọi `GET /operations/{id}`; nếu chưa xong, trạng thái thể hiện đúng.
6. Gửi cùng idempotency key và cùng payload hai lần: phải trả về **cùng operation**, không tạo job thứ hai.
7. Gửi cùng key với payload khác: API trả **conflict**, không tự chạy job mới.

**Fault injection:** dừng dispatcher sau DB commit nhưng trước broker send. Sau restart, outbox row vẫn `PENDING` và được gửi. Tiếp tục dừng dispatcher **sau broker ACK nhưng trước marking SENT**: có thể gửi lặp nhưng inbox phải suppress duplicate business effect.

### 24.5. Nhiệm vụ D — Queue fan-out và consumer groups

1. Tạo RocketMQ 5.x **NORMAL topic** `orders_events_lab` với policy retention phù hợp.
2. Tạo `cg_email_lab` và `cg_analytics_lab`; mỗi group có subscription cùng topic, filter theo nhu cầu.
3. Chạy hai email workers **trong cùng group** và một analytics worker ở group khác.
4. Publish 10 `OrderConfirmed` events, mỗi `eventId` duy nhất; kiểm broker acceptance/trace.
5. Mỗi group xử lý đúng 10 business events theo scope; **hai email replicas chia tải**, không nhân thành 20 emails.
6. Mô phỏng email worker crash sau inbox commit trước ACK, xác nhận redelivery không tăng business effect count.
7. Mô phỏng schema invalid, bật DLQ/quarantine, sửa consumer và canary re-drive một message có eventId ổn định.

Nếu topic retention expired, **không reset offset để tưởng broker phục hồi data đã xóa**; dùng outbox/OSS journal theo recovery plan. Ghi metrics group lag count/age, retries, DLQ và duplicate suppressed.

### 24.6. Nhiệm vụ E — Chạy CloudFlow FDL

1. Vào CloudFlow Console/Workflow Studio trong Region lab; tạo một **Standard flow** tên `OrderDecisionDemo`.
2. Dùng FDL Choice/Wait/Pass từ mục 11, test input `{"requiresReview":true}` và `false`.
3. Xác minh nhánh `ReviewDelay` tạm dừng khoảng thời gian cấu hình trong giới hạn và `Approved` đi đường không chờ.
4. Ghi execution name, status, input/output (không chứa PII), state history và `StateTransitions`.
5. Với flow `InventoryTaskDemo`, chỉ dùng khi đã có FC function/ARN đúng và RAM role đủ quyền. Mô phỏng `FC.ResourceThrottled` hoặc lỗi có chủ đích an toàn để quan sát Retry/Catch và `ReservationFailed`.
6. Ghi rõ vì sao **Pass terminal state** có thể làm flow báo successful dù business reservation thất bại, và sửa flow/ledger để dùng business-accurate terminal state.
7. Kiểm `StartExecution` với `ExecutionName` duy nhất: attempt trùng khi đang chạy và khi đã kết thúc theo hợp đồng API; đọc `DescribeExecution` trước khi phát task mới.

**Không** thử 1.000 parallel executions để ép quota/cost. Chỉ chạy vài executions nhỏ theo ngân sách đã duyệt; kiểm tra tên FDL không trùng, `StartAt` hợp lệ, IAM/FC ARN đúng.

### 24.7. Nhiệm vụ F — Chờ callback qua queue/FC (nâng cao)

1. Tạo `CallbackDemo` theo FDL mục 12 và FC `dispatch-task` trong lab.
2. CloudFlow tạo task token và đưa cho worker qua kênh **private/trusted**, không log token raw.
3. Worker xử lý một việc giả lập, ghi idempotent result trong RDS lab.
4. Worker gọi `ReportTaskSucceeded` với token sau commit; kiểm flow chuyển state.
5. Gửi callback lần hai/đến trễ sau cancel trên môi trường lab; xác định lỗi/đường xử lý an toàn.
6. Mô phỏng worker mất kết nối; flow giữ trạng thái WAITING theo timeout/limits, không bị biến thành success tự động.

**Bằng chứng:** workflow không advance trước callback hợp lệ; token không lộ trong logs; duplicate callback không tạo thêm stock/payment business effect.

### 24.8. Nhiệm vụ G — Saga và compensation trên mock services

Tạo ba business tasks với state ledger:

```text
T1 ReserveStock(1001) -> reservationId r1001
T2 AuthorizePayment(1001) -> authorizationId a1001
T3 BookShipment(1001) -> shippingId s1001
```

Chạy ba kịch bản:

1. **Happy path:** T1/T2/T3 thành công, final `CONFIRMED`, các reference lưu trong RDS.
2. **Payment rejected:** T1 thành công, T2 trả business rejection; gọi **ReleaseReservation(r1001)** đúng một lần, final `REJECTED`.
3. **Shipping failed after authorization:** T1/T2 thành công, T3 lỗi; gọi **VoidAuthorization(a1001)** rồi **ReleaseReservation(r1001)** theo plan. Nếu mock trả timeout, query trạng thái trước compensation.

**Không gán `ORDER_CANCELLED` khi compensation vẫn FAILED**. Đưa vào `MANUAL_REVIEW` cùng approval owner và audit. Replay cùng step input phải trả status cũ nếu đã commit, không trừ stock/capture money lần hai.

### 24.9. Nhiệm vụ H — Monitoring, SLO và FinOps

1. Thu thập HTTP p99, 504, FC/CloudFlow execution failed/timeout, state transitions.
2. Thu thập outbox pending age, broker group lag/oldest age, retry/DLQ, operation `ACCEPTED` quá SLA.
3. Dự toán một ngày có 10.000 orders, mỗi order trung bình 7 CloudFlow transitions; tính logic **70.000 transitions/ngày**, tách riêng FC/database/broker bill.
4. Tạo cảnh báo nếu operation `RUNNING` quá 10 phút hoặc `MANUAL_REVIEW` không có owner, dùng giá trị minh họa phù hợp lab.
5. Kiểm tra retention job status, outbox/inbox và DLQ đủ cửa sổ retry/replay và business reconciliation.
6. Xóa resource lab theo approval, đặc biệt CloudFlow executions/triggers, FC functions, RocketMQ instance/topic/group, SMQ queue, OSS objects và DB instances.

### 24.10. Biểu mẫu báo cáo thực hành

```text
Environment / Region / Alibaba Cloud service editions:
Chosen pattern per business case and why:
HTTP timeout budget / p95/p99 / 504 count:
OperationId / IdempotencyKey / requestHash:
API 202 durable acceptance evidence:
Outbox count / publish result / duplicate suppression:
RocketMQ topic(s), consumer groups, subscriptions:
Group lag, retry count, DLQ sample and outcome:
CloudFlow FlowName/ExecutionName/FDL version:
State transitions / retry/catch / custom callback result:
Saga committed steps / compensations / final ledger state:
Source-vs-sink business reconciliation:
Security/RAM/network checks and secret handling:
Cost estimate across API, FC, broker, CloudFlow, DB, OSS, monitoring:
Incident notes / blockers / cleanup evidence:
```

**Mọi giá trị đo thực tế phải gắn với run/Region/account lab.** Khi không có môi trường hoặc quyền, ghi **Expected / Not executed**, không báo đã triển khai/benchmark một tài nguyên Alibaba Cloud.

## 25. Ma trận nghiệm thu và những bẫy phải phát hiện

| Mã | Tình huống | Điều kiện đạt |
| --- | --- | --- |
| T01 | Lựa chọn sync | Có lý do cần response ngay và đáp ứng deadline |
| T02 | Lựa chọn queue | Dùng khi background, fan-out hoặc cần buffer; không hứa business result ngay |
| T03 | Lựa chọn workflow | Có steps/dependencies/callback/compensation rõ |
| T04 | Tránh over-engineering | Một read-only call đơn giản không bị biến thành workflow 10 steps |
| T05 | HTTP timeout budget | End-to-end deadline và RPC budgets có margin |
| T06 | Gateway 504 | Phân biệt timeout với chứng cứ callee không commit |
| T07 | Retry HTTP side effects | IdempotencyKey giúp không double payment/order |
| T08 | 202 contract | Chỉ trả sau durable acceptance; có operation ID + status endpoint |
| T09 | POST duplicate | Cùng key/payload trả operation cũ, không nhân job |
| T10 | POST key conflict | Cùng key payload khác bị reject/409 |
| T11 | Outbox atomicity | RDS change và outbox ghi trong một transaction |
| T12 | Dispatcher crash | Restart vẫn phát event từ PENDING outbox |
| T13 | Broker ACK ambiguous | Stable eventId + inbox ngăn business duplicate |
| T14 | Pub/sub groups | Email và analytics có group riêng, nhận event độc lập |
| T15 | Same-group scale | Nhiều email Pods chia tải, không gửi nhiều emails |
| T16 | Broker message type | RocketMQ NORMAL/FIFO/DELAY/TRANSACTION được dùng đúng topic |
| T17 | Queue backlog | Có lag count, oldest age, retention headroom |
| T18 | Poison message | Có bounded retries, DLQ/quarantine và owner |
| T19 | FIFO per aggregate | Giữ thứ tự theo orderId mà không serial mọi orders |
| T20 | CloudFlow FDL syntax | `StateMachine`, `StartAt`, unique state names, `Next/End` hợp lệ |
| T21 | CloudFlow Choice | Rẽ nhánh đúng với hai input values |
| T22 | CloudFlow Wait | Không dùng `Wait` hàng ngày vượt giới hạn; dùng callback phù hợp |
| T23 | CloudFlow Retry/Catch | Lỗi transient retry có giới hạn, lỗi không khắc phục được route xử lý |
| T24 | Flow StartExecution duplicate | Không tạo execution mới vì request timeout/duplicate name |
| T25 | Callback token | Bảo mật token, callback sau business commit, chống duplicate/stale |
| T26 | Saga happy path | T1/T2/T3 thành công, `CONFIRMED` và ledger khớp |
| T27 | Saga payment rejected | Stock được release, business reject rõ |
| T28 | Saga shipping failed | Void/refund theo outcome + release stock đúng một lần |
| T29 | Compensation failure | `MANUAL_REVIEW`, không báo CANCELLED giả |
| T30 | CloudFlow stopped | Không giả định external Task đã tự dừng/hoàn tiền |
| T31 | Execution metrics | Có Failed/TimedOut/StateTransitions và logs theo operation |
| T32 | Business correctness | Source/payment/stock ledger đối soát đúng |
| T33 | Security | RAM/DB/broker least privilege, callback token và PII được bảo vệ |
| T34 | Performance/capacity | HPA/rate limit/FC/CloudFlow concurrency không làm sập downstream |
| T35 | FinOps | Phân biệt broker, FC, CloudFlow transitions, DB, OSS, network |
| T36 | Cleanup | Xóa tài nguyên lab có kiểm soát, không còn dự án phát sinh phí |

### 25.1. Anti-pattern: tưởng đổi transport là giải quyết business correctness

| Anti-pattern | Sai ở đâu? | Cách cải thiện |
| --- | --- | --- |
| Giữ HTTP request chờ image processing 10 phút | Client/gateway timeout, resource pinned | `202` + queue/operation status |
| Trả 202 trước khi ghi DB/queue | Crash mất job mà client đã nhận accepted | Durable operation + outbox hoặc broker ACK |
| Mọi business step đều fire-and-forget event | Không có owner process/result, khó bù | CloudFlow Saga cho critical path |
| Dùng CloudFlow cho từng log entry | Step transitions/coupling không cần thiết | Kafka/RocketMQ/SMQ stream/worker |
| Dùng EventBridge routing như distributed transaction | Không giữ Saga state/compensation | CloudFlow + ledger |
| Retrying payment on 504 ngay | Provider có thể đã capture | Query by idempotency key/authoritative ledger |
| Gateway+app+FC+workflow cùng retry vô hạn | Retry storm và chi phí | Một retry owner/bounded budgets mỗi boundary |
| Hai services dùng cùng RocketMQ consumer group | Các services chia messages, không fan-out | Group riêng theo domain |
| ACK message trước database commit | Crash mất business effect | Commit rồi ACK, inbox unique |
| Dùng broker MessageId làm key nghiệp vụ | Producer có thể publish lại với MessageId mới | Stable application `eventId` |
| Dùng flow `Succeeded` làm xác nhận payment | Flow state không kiểm trực tiếp provider ledger | Business quality gates và reconciliation |
| Compensation = rollback SQL toàn bộ cloud | Payment/refund/shipment đã là side effects riêng | SAGA compensating transactions, manual review |
| `StopExecution` được coi là job đã hủy | External FC/HTTP worker có thể còn chạy | Verify/cancel external jobs và compensate |
| `Wait 172800s` trong FDL | Vượt giới hạn Wait mode được tài liệu nêu | Custom callback cho approval nhiều ngày |
| Bỏ mặc callback token trong logs | Lộ quyền hoàn tất một workflow step | Secret protection, scoped/one-time validation |
| Tăng replicas vì queue lag mà không đo RDS | DB bị connection storm/locks | Bounded concurrency, downstream quota |
| Reset latest vì backlog cao | Bỏ qua business events chưa xử lý | Recover/scale/backfill có approval |
| Trộn PII vào workflow input/logs | Lịch sử execution/traces chứa dữ liệu nhạy cảm | Opaque refs, masking, restricted access |

### 25.2. Nghiệm thu phải dựa trên bằng chứng nào?

- **Sync:** trace theo `requestId`, timeout config, p95/p99, backend transaction side effect.
- **Queue:** eventId, broker send receipt, group delivery trace, inbox row, DLQ/quarantine, backlog/oldest age.
- **Workflow:** FlowName/ExecutionName, FDL version, execution history, state retries/catches, callback event, compensation logs.
- **Business:** source ledger vs destination ledger, count theo order/payment/stock, không duplicate effects, state transition history.
- **FinOps:** CloudFlow `StateTransitions`, FC invocations, broker sends/receives/storage, DB IO, network, monitoring charges.

Không dùng một ảnh Dashboard “Running/Healthy” để kết luận mọi business invariant đã đạt.

## 26. Checklist Production trước khi chọn mô hình và triển khai

### 26.1. Kiến trúc và contract

- [ ] Mỗi bước được phân loại **cần phản hồi ngay / background độc lập / multi-step workflow**.
- [ ] Có deadline p95/p99 cụ thể cho sync request, không chỉ giá trị timeout mặc định.
- [ ] Đã quyết định **API trả 200, 201 hay 202** theo ý nghĩa business chính xác.
- [ ] Với `202`, có durable operation resource, status endpoint và idempotency key.
- [ ] Nếu có nhiều listeners độc lập, dùng topic + groups/subscriptions riêng, không chung group.
- [ ] Nếu có chờ/branch/compensation, có process owner/state machine và terminal state rõ.
- [ ] Chọn CloudFlow Standard/Express đúng nhu cầu trace/history/concurrency/callback/version support.
- [ ] FDL được version-controlled, `Next/End`, state names, Retry/Catch và TaskMode đúng.
- [ ] Mọi long-running external task có callback/timeout/status contract, không giữ HTTP connection vô hạn.
- [ ] Có dữ liệu authoritative trong RDS/PolarDB; không coi queue message là bản duy nhất của order/payment.
- [ ] Có event schema/version, correlation ID, operation ID và aggregate version.

### 26.2. Tính đúng và khả năng phục hồi

- [ ] DB write và event publication được bảo vệ bằng transactional outbox hoặc cơ chế tương đương.
- [ ] Outbox dispatcher có lease/concurrency controls, retry, metrics và cleanup.
- [ ] Consumer có durable inbox hoặc idempotency theo business key; ACK sau commit.
- [ ] External payment/fulfillment có idempotency, reconciliation cho outcome unknown.
- [ ] SAGA task/compensation idempotent; chỉ bù bước đã commit, có manual review khi không rõ.
- [ ] Không cho hai workflows tranh cập nhật cùng order không có optimistic locking/fencing.
- [ ] Có bounded retries, backoff+jitter, circuit breaker, bulkhead và DLQ.
- [ ] Có owner cho DLQ, poison triage và re-drive/replay có approval.
- [ ] Có recovery window/retention cho message, inbox/outbox và job status.
- [ ] Có test client retry sau HTTP 504 và worker crash sau commit trước ACK.
- [ ] Có test long-running callback bị trễ/đến hai lần/bị thiếu.
- [ ] Stop/cancel execution có kế hoạch riêng cho external jobs và business compensation.

### 26.3. Bảo mật, performance, tài chính

- [ ] Public API có authn/authz, rate limit, TLS, input validation và tenant ownership.
- [ ] Broker/DB/FC kết nối qua private network khi phù hợp, SG/RAM least privilege.
- [ ] CloudFlow execution role không có quyền admin toàn account; chỉ gọi services cần thiết.
- [ ] Callback token và provider secrets không được log hoặc đưa vào event payload công khai.
- [ ] Không chứa PII/card/payment tokens raw trong workflow input/output hoặc logs.
- [ ] Có metrics API p99/504, queue lag/oldest age, DLQ, CloudFlow Failed/TimedOut/transitions.
- [ ] Có **business end-to-end SLA**, không đánh đồng API 202 hay broker ACK với order confirmed.
- [ ] Có capacity model cho flow concurrency, FC, broker, ACK HPA, DB và external API quotas.
- [ ] Có báo cáo cost riêng cho Gateway/ALB, FC/ACK, RDS, broker, CloudFlow transitions, OSS và monitoring.
- [ ] Có ngân sách, alerts và cleanup plan cho replay/test resources, DLQ và workflow history.
- [ ] Có disaster/recovery rehearsal với nguồn dữ liệu bền, privacy retention và audit.

## 27. Nguồn tài liệu Alibaba Cloud chính thức

Các liên kết được tham chiếu theo phiên bản tài liệu **2026**. Trước khi áp dụng, cần kiểm tra đúng **Region, edition, CloudFlow workflow mode, API Gateway type, RocketMQ SDK/protocol, service quota và pricing thực tế**. Một số khả năng có mode-specific limits hoặc chỉ được mở ở một số Regions.

### 27.1. API Gateway, Function Compute và tích hợp

- [Cloud-native API Gateway — Configure timeout policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-timeout-policy) — route deadline và HTTP 504 (06/2026).
- [Traditional API Gateway — TCP connection timeouts](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/tcp-connection-timeout-configuration) — connect/write/read timeout (06/2026).
- [CloudFlow — Integrate with Function Compute](https://www.alibabacloud.com/help/en/serverless-workflow/latest/integrated-function-compute) — `FC:InvokeFunction`, TaskMode và data passing.
- [CloudFlow — Integrate with HTTP services](https://www.alibabacloud.com/help/en/serverless-workflow/latest/integrated-http) — `HTTP:Request`, RequestComplete/callback (03/2026).

### 27.2. CloudFlow workflows và FDL

- [CloudFlow — What is CloudFlow?](https://www.alibabacloud.com/help/en/serverless-workflow/latest/what-is-cloudflow) — stateful orchestration, checkpoints và workflow scenarios (03/2026).
- [CloudFlow — Flow Definition Language](https://www.alibabacloud.com/help/en/serverless-workflow/latest/process-definition-introduction) — `Type: StateMachine`, unique state names, `Next/End`, states (03/2026).
- [CloudFlow — Core terms and modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/basic-concepts-new) — Standard/Express và Task/Choice/Parallel/Map/Wait.
- [CloudFlow — Task](https://www.alibabacloud.com/help/en/serverless-workflow/latest/task-task) — Task `Action`/`Parameters`, integrations.
- [CloudFlow — Choice](https://www.alibabacloud.com/help/en/serverless-workflow/latest/select-choice) — branch conditions và `Default`.
- [CloudFlow — Wait](https://www.alibabacloud.com/help/en/serverless-workflow/latest/wait-wait) — max pause theo workflow mode (03/2026).
- [CloudFlow — Error handling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/error-handling) — Retry/Catch, backoff và FnF error types (03/2026).
- [CloudFlow — Service integration modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/service-integration-pattern) — RequestComplete/SystemCallback/CustomCallback và limitations.
- [CloudFlow — StartExecution API](https://www.alibabacloud.com/help/en/serverless-workflow/latest/api-fnf-2019-03-15-startexecution) — execution uniqueness/idempotency (10/2026).
- [CloudFlow — Manage workflow executions](https://www.alibabacloud.com/help/en/serverless-workflow/latest/process-execution-management) — start, stop và execution history (09/2026).
- [CloudFlow — StopExecution](https://www.alibabacloud.com/help/en/serverless-workflow/latest/api-fnf-2019-03-15-stopexecution) — workflow stop và giới hạn (08/2026).
- [CloudFlow — Monitoring metrics](https://www.alibabacloud.com/help/en/serverless-workflow/latest/monitoring-indicators) — executions started/succeeded/failed/timed out, state transitions (03/2026).
- [CloudFlow — View metrics and alerts](https://www.alibabacloud.com/help/en/serverless-workflow/latest/view-metrics-and-set-monitoring-alarm-rules) — CloudMonitor/SLO (09/2026).
- [CloudFlow — Billing overview](https://www.alibabacloud.com/help/en/serverless-workflow/latest/billing-billing) — pay-as-you-go theo transitions, quota và giá tham khảo (06/2026).

### 27.3. Messaging và routing

- [ApsaraMQ for RocketMQ 5.x — Normal messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/normal-messages) — decoupling, Ready/Inflight/Acked lifecycle.
- [RocketMQ 5.x — Message types and attributes](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/messages) — NORMAL/FIFO/DELAY/TRANSACTION và retention timestamps.
- [RocketMQ 5.x — Consumer types](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumer-types) — PushConsumer/SimpleConsumer, ACK, retry (08/2026).
- [RocketMQ 5.x — Consumption retries](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/consumption-retries) — retry state machine và group policies.
- [RocketMQ 5.x — Transactional messages](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/transactional-messages) — half message, local transaction/checker và eventual consistency.
- [RocketMQ 5.x — Send retries and throttling](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/developer-reference/sending-retry-and-throttling) — producer retry ambiguity/backpressure.
- [RocketMQ 5.x — Message traces](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/user-guide/message-traces) — broker/consumer attempt logs (2026).
- [RocketMQ 5.x — Quotas and limits](https://www.alibabacloud.com/help/en/apsaramq-for-rocketmq/cloud-message-queue-rocketmq-5-x-series/product-overview/usage-limits) — message sizes, retries, concurrency by instance (2026).
- [SMQ — Get started with queues](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-queues) — Send/Receive/Delete và visibility.
- [SMQ — Get started with topics](https://www.alibabacloud.com/help/en/mns/getting-started/get-started-with-topics) — subscriptions/fan-out.
- [EventBridge — Manage event rules](https://www.alibabacloud.com/help/en/eventbridge/user-guide/manage-event-rules) — routing patterns/targets (03/2026).
- [EventBridge — Retry and DLQ policies](https://www.alibabacloud.com/help/en/eventbridge/user-guide/retry-and-dead-letter) — delivery backoff, fault tolerance và DLQ (03/2026).

**Kết luận:** Với ứng dụng trên Alibaba Cloud, **không chọn sync, queue hay workflow theo trào lưu**. Hãy xác định trước deadline người dùng, thời gian công việc, business source of truth, lỗi/timeout semantics, yêu cầu fan-out và bước cần compensation. Dùng **sync** cho kết quả phải biết ngay; **queue/event** cho các công việc độc lập, buffer và giao việc; **CloudFlow** cho chuỗi nhiều bước cần trạng thái, retry/callback và recovery. Kết hợp **durable acceptance, transactional outbox, idempotent consumer, Saga compensation, least privilege, monitoring và FinOps** để hệ thống vừa xử lý nhanh vừa có thể giải thích và khôi phục khi xảy ra lỗi.






