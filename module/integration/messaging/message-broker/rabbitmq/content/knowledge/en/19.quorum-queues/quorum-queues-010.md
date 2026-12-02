# Poison message, delivery limit và dead lettering đáng tin cậy ở quorum queue

## 1. Vấn đề: một thông điệp lỗi có thể làm cả hàng đợi bất ổn

Giả sử dịch vụ `payment-worker` nhận các sự kiện `PaymentCaptureRequested` từ RabbitMQ và gọi PostgreSQL để ghi trạng thái nghiệp vụ. Một message chứa phiên bản schema không hỗ trợ; consumer ném exception, channel đóng, broker giao lại message đó. Một consumer khác cũng thất bại, rồi một consumer nữa. Trong khi message cứ quay lại, hàng nghìn sự kiện hợp lệ phải chờ xử lý và logs/error rate tăng nhanh.

Thông điệp như vậy thường được gọi là **poison message**: message liên tục gây lỗi khi được consumer xử lý hoặc giao lại, có nguy cơ trở thành vòng lặp. Quorum queue của RabbitMQ có **delivery limit** nhằm giới hạn các lần giao thất bại và **dead-letter exchange (DLX)** để tách message khỏi luồng chính khi đã vượt giới hạn.

Nhưng còn một câu hỏi khó hơn: **khi message bị loại khỏi queue nguồn, làm sao biết nó đã được chuyển an toàn sang queue đích?** Dead-letter theo mặc định không cung cấp chuyển giao at-least-once cho mọi tình huống. Với quorum source, RabbitMQ hỗ trợ **at-least-once dead lettering**, giữ message nguồn tới khi các target xác nhận, với điều kiện và đánh đổi riêng.

```mermaid
flowchart LR
  P["Java / Spring publisher"] --> X{"Business exchange"}
  X --> Q[("Quorum work queue")]
  Q --> C["Consumer"]
  C -->|"Business COMMIT"| A["Consumer ACK"]
  C -->|"Lỗi, requeue có kiểm soát"| Q
  Q -->|"delivery-limit / reject / expired"| DX{"Dead-letter exchange"}
  DX --> DLQ[("Terminal DLQ / parking")]
  DLQ --> R["Review, sửa lỗi, replay có kiểm soát"]
```

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt poison message, lỗi tạm thời, lỗi vĩnh viễn, duplicate và lỗi hạ tầng.
2. Giải thích `delivery-limit` của quorum queue, default theo phiên bản và điều gì xảy ra khi vượt giới hạn.
3. Phân biệt `x-delivery-count`, `x-acquired-count`, `redelivered` và `x-death`, tránh suy diễn sai về số lần nghiệp vụ đã chạy.
4. Hiểu sự thay đổi **RabbitMQ 4.3** giữa `basic.reject` và `basic.nack` đối với bộ đếm lỗi.
5. Khai báo quorum queue, DLX, terminal queue và policies cho at-least-once dead lettering.
6. Viết consumer Java RabbitMQ Client và Spring AMQP ACK/NACK/REJECT đúng, tránh vòng lặp nóng.
7. Thực hành các failure cases: DLX target không có binding, mất quorum, overflow, delivery limit, duplicate và thay policy nguy hiểm.
8. Thiết kế giám sát, retry budget, idempotency, replay và vận hành cluster có bảo vệ dữ liệu.

Bài thuộc chương **Quorum queue** của mô-đun **RabbitMQ** dành cho hệ thống nhắn tin bất đồng bộ Java/Spring AMQP, gồm exchange, queue, binding, routing, publisher confirms, consumer acknowledgements, retry, DLX, quorum, giới hạn tải, bảo mật và vận hành cụm.

## 2. Phân loại nguyên nhân trước khi quyết định thử lại

Poison message là **triệu chứng lặp lỗi**, không phải một exception class cụ thể. Cùng một message có thể thất bại vì dữ liệu không hợp lệ hoặc vì hạ tầng gặp sự cố tạm thời. Hai trường hợp cần chiến lược khác nhau.

| Loại lỗi | Ví dụ | Có đáng retry? | Xử lý đề xuất |
|---|---|---|---|
| Sai schema/phiên bản không hỗ trợ | Event thiếu `orderId`, loại message không nhận dạng | Thường **không** cho cùng payload | Reject không requeue, terminal DLQ, sửa contract |
| Business invariant không hợp lệ | Order bị hủy, amount/currency sai | Chỉ khi business state có thể thay đổi hợp lệ | Terminal hoặc reconciliation, không retry vô hạn |
| Lỗi tài nguyên tạm | PostgreSQL timeout, HTTP 503/429 | Có, **bounded** | Backoff/jitter, circuit breaker, retry deadline |
| Consumer bug | NullPointerException tái lập với cùng payload | Không nên hot retry | Fix code, quarantine, replay sau deploy |
| Consumer crash/connection loss | DB commit thành công nhưng ACK chưa tới broker | Có thể redeliver | Inbox/idempotent consumer, ACK delivery mới |
| Phụ thuộc ngoài trả kết quả chưa rõ | Payment provider timeout sau request | Không thể suy là chưa xử lý | Giữ operation ID, tra cứu/reconcile trước retry |
| Sự kiện cũ hoặc trùng | Một `eventId` đã hoàn thành trước đó | Không chạy side effect lần nữa | Dedupe/no-op, ACK |
| Thứ tự nghiệp vụ chưa đủ điều kiện | `OrderPaid(v2)` đến trước `OrderCreated(v1)` | Có thể chờ/park có deadline | Version guard, per-key reconciliation |

**Nguyên tắc:** `delivery-limit` là **hàng rào bảo vệ broker**, không phải chính sách nghiệp vụ hoàn chỉnh. Nó không biết payment đã thành công ở provider, không biết deadline giữ hàng và cũng không biết một event đã được consumer khác COMMIT DB trước khi ACK thất lạc.

### 2.1. Vì sao requeue tức thì có hại?

```text
T=0ms   Consumer A nhận message lỗi → requeue
T=2ms   Consumer B nhận lại → requeue
T=4ms   Consumer A nhận lại → requeue
...
```

Một vòng lặp như vậy có thể dùng CPU, network, log I/O và queue leader resources rất lớn mà không làm dependency hồi phục nhanh hơn. Trong quorum queue, những return/requeue liên tục còn có thể cản trở log compaction và làm giảm throughput message hợp lệ.

Cách tốt hơn là **chặn lỗi tạm bằng retry hữu hạn + delay** và **tách lỗi không thể tự sửa sang terminal DLQ**. Với RabbitMQ **4.3+**, quorum queue có native delayed retry; phiên bản trước có thể dùng ứng dụng scheduler hoặc TTL+DLX, nhưng phải đánh giá độ an toàn của đường chuyển giao.

### 2.2. “Poison” đôi khi là lỗi dữ liệu đến từ nơi khác

Ví dụ message hợp lệ về mặt JSON:

```json
{
  "eventId": "evt-pp-1001",
  "tenantId": "tenant-a",
  "operationId": "charge-op-1001",
  "eventType": "PaymentCaptureRequested",
  "schemaVersion": 2,
  "amountMinor": -250000
}
```

Nếu business contract yêu cầu `amountMinor > 0`, đây là lỗi **không được giải bằng cách cứ gọi lại payment provider**. Consumer cần validate schema/authorization, ghi error category và đưa vào nơi điều tra. Một broker delivery limit dù đạt ngưỡng cũng không thay việc xử lý dữ liệu sai đúng cách.

## 3. Delivery limit: bộ đếm của broker và phạm vi bảo đảm

### 3.1. Cơ chế chung

Quorum queues theo dõi các lần giao message không hoàn tất thành công. Khi một message vượt **delivery limit** theo semantics của phiên bản, broker có thể:

- **Dead-letter** sang DLX nếu source queue có cấu hình dead lettering.
- **Loại bỏ message** khỏi queue nguồn nếu không có DLX hợp lệ.

Không thiết kế hệ thống quan trọng dựa trên việc broker tự bỏ message khi vượt giới hạn. Luôn xem cần terminal DLQ/parking với route, retention, alert và replay policy nào để không làm mất dấu một nghiệp vụ.

### 3.2. Mặc định khác nhau theo phiên bản

| RabbitMQ | Default quorum delivery limit | Lưu ý |
|---|---|---|
| 3.13.x | Không có limit mặc định như 4.x | Poison loop có thể kéo dài nếu app không quản lý |
| 4.0–4.2 | **20** | Các lần requeue `basic.nack` có thể đóng góp vào limit |
| 4.3+ (bao gồm tài liệu 4.4 hiện hành) | **20** | Limit dựa trên **`delivery-count` của failure**; `basic.nack` requeue không tăng counter này |

Nguồn: [RabbitMQ — Quorum Queues: Poison Message Handling](https://www.rabbitmq.com/docs/quorum-queues) và [RabbitMQ 4.3 Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release).

Nếu không kiểm tra broker version, ví dụ cũ hướng dẫn “`basic.nack(tag,false,true)` ba lần sẽ tự vào DLQ” có thể **sai nghiêm trọng** trên RabbitMQ 4.3+.

### 3.3. Cấu hình giới hạn

Qua **policy** (phù hợp khi muốn thay đổi tập queues được quản trị):

```bash
# Ví dụ trên vhost lab /qq-poison, không chạy trên production.
rabbitmqctl set_policy -p /qq-poison qq-poison-limit \
  '^lab[.]poison[.]work[.]qq$' \
  '{"delivery-limit":3}' \
  --apply-to quorum_queues --priority 20
```

Qua **queue argument lúc khai báo**:

```java
Map<String, Object> args = Map.of(
    "x-queue-type", "quorum",
    "x-delivery-limit", 3
);
channel.queueDeclare("lab.poison.work.qq",
    true, false, false, args);
```

Trong các examples đầy đủ phía sau, ta dùng **policy** để dễ sửa limit mà không biến code thành nơi hard-code toàn bộ vận hành. Nếu đồng thời đặt optional argument và policy cùng một thuộc tính, phải hiểu precedence/property-equivalence của RabbitMQ version. Kiểm tra **effective policy/arguments trên queue** thay vì đoán config nào đang thắng.

Giá trị `-1` có thể vô hiệu hóa limit trong RabbitMQ versions hỗ trợ, nhưng **không khuyến nghị** vì poison message có thể requeue mãi. Chỉ áp dụng như trường hợp tương thích có đánh giá rủi ro và guard khác đủ mạnh.

### 3.4. Không suy ra chính xác số callback từ giá trị limit

Một consumer giữ `prefetch=20`, app crash liên tục có thể làm **nhiều Unacked deliveries bị giao lại cùng lúc**; nếu nhiều messages cùng vượt limit, tất cả có thể bị terminal/drop trong một incident.

Ngoài ra:

- Publisher có thể tạo duplicate messages với cùng `eventId` nhưng **khác broker message instances**.
- `delivery-count` là counter của **bản message trong quorum queue**, không đếm mọi HTTP request hay DB transaction của ứng dụng.
- Message được republish từ DLQ/replay bằng producer mới có thể tạo một bản mới không mang chính xác bộ đếm broker cũ.
- Spring Retry interceptor có thể gọi cùng handler nhiều lần **trong một delivery**; broker không có đủ thông tin để đếm mọi handler invocation.

Vì thế, đừng áp công thức `businessAttempts = x-delivery-count + 1` một cách tuyệt đối. Nếu nghiệp vụ cần đúng tổng số lần thử, lưu **operation attempt ledger** ở DB hoặc metadata ứng dụng có contract/reconciliation.

## 4. Thay đổi quan trọng ở RabbitMQ 4.3: `basic.reject` khác `basic.nack`

### 4.1. Từ 4.3: acquired không còn là failed

RabbitMQ 4.3 phân biệt hai bộ đếm của quorum message:

- **`x-acquired-count`**: số lần message được **gán** cho consumer. Được gán không chứng minh code đã nhận/hoàn thành xử lý.
- **`x-delivery-count`**: số **failed delivery attempts** mà broker ghi nhận, là counter dùng cho quorum delivery limit.

Trong phiên bản trước, explicit return/requeue có thể tăng bộ đếm áp dụng cho delivery limit; từ **4.3**, các lần return **không được đánh dấu thất bại** không tiêu thụ ngân sách poison limit.

| Tình huống AMQP 0-9-1 / broker | `x-acquired-count` (4.3+) | `x-delivery-count` (4.3+) | Điểm cần nhớ |
|---|---|---|---|
| `basic.reject(tag, true)` | Tăng | **Tăng** | Requeue có đánh dấu delivery thất bại |
| `basic.reject(tag, false)` | Tăng theo semantics acquisition | **Tăng** | **Dead-letter ngay**, không chờ limit |
| `basic.nack(tag, false, true)` | Tăng | **Không tăng** | Explicit return; không dựa vào limit để dừng loop |
| `basic.nack(tag, false, false)` | Tăng theo semantics acquisition | **Không tăng theo bảng failure** | Nhưng **dead-letter ngay** vì `requeue=false` |
| Channel/connection mất với Unacked | Tăng | **Tăng** | Broker coi là failed delivery |
| Consumer timeout (theo 4.3 semantics) | Tăng | Không tăng | Không mặc định tính là business failure |
| Network partition khiến broker nghi node consumer đã mất | Tăng | Không tăng | Không nhầm acquired với business attempt |

Bảng dựa vào phần **When is delivery count incremented?** trong [RabbitMQ quorum queue documentation](https://www.rabbitmq.com/docs/quorum-queues). Với `basic.reject(tag,false)` và `basic.nack(...,false)`, message đã **rời đường main để dead-letter**, nên quyết định có nên chạy lại không nằm ở **DLX/replay policy**, không nằm ở counter trên main queue.

### 4.2. Hai lệnh nhìn giống nhau nhưng khác poison budget

```java
// Trên RabbitMQ 4.3+:
channel.basicNack(tag, false, true);   // requeue, KHÔNG tăng failed count
channel.basicReject(tag, true);        // requeue, CÓ tăng failed count

// Những lệnh dưới đây chuyển khỏi queue ngay:
channel.basicNack(tag, false, false);  // dead-letter theo DLX policy
channel.basicReject(tag, false);       // dead-letter theo DLX policy
```

**Đặc biệt:** nếu code hiện tại dùng `basicNack(requeue=true)` và tin rằng `delivery-limit=20` sẽ cuối cùng tự chặn message lỗi, **sau nâng cấp lên 4.3 nó có thể lặp vô hạn**. Cần thay bằng `basicReject(tag,true)` nếu thực sự muốn tính failure cho broker limit, hoặc (thường tốt hơn) thiết kế một **bounded business retry policy** riêng.

### 4.3. Tại sao vẫn phải có delay?

`basicReject(tag,true)` tăng failed count nhưng nếu không có delay và consumer lập tức xử lý lại, nó vẫn có thể chạy qua hàng loạt attempts trong vài mili giây, tạo log/CPU spike. Từ 4.3, cấu hình **quorum native delayed retry** để có backoff phù hợp, hoặc dùng scheduler/TTL+DLX được thiết kế đáng tin cậy.

`delivery-limit` là **circuit breaker an toàn cuối cùng**, không thay thế backoff/jitter, rate limit, business deadline hay dependency circuit breaker.

### 4.4. `redelivered` không phải nguồn sự thật cho business

AMQP `redelivered=true` cho biết broker cho rằng message đã từng được giao, không có nghĩa:

- Transaction trước đã COMMIT (nó có thể rollback).
- Message chỉ được nhận đúng một lần.
- Một bản publish mới của cùng `eventId` không trùng (bản mới có thể `redelivered=false`).

Consumer idempotency phải dựa vào **event/business operation identity** và state/transaction ledger, không dựa vào delivery tag hoặc cờ redelivery.

## 5. `x-death` khác `x-delivery-count`: biết lỗi đã xảy ra ở đâu

Một message bị dead-letter sẽ có lịch sử trong header `x-death` (AMQP 0-9-1), gồm các entries gộp theo **queue/reason**.

Các lý do thường gặp:

| `x-death.reason` | Nghĩa |
|---|---|
| `rejected` | Message bị consumer reject/nack không requeue |
| `expired` | TTL trong queue hết hạn |
| `maxlen` | Queue vượt giới hạn chiều dài theo overflow/policy |
| `delivery_limit` | Quorum delivery limit bị vượt |

Ví dụ một message ở terminal DLQ:

```text
x-death = [
  {queue: "lab.poison.work.qq",
   reason: "delivery_limit",
   count: 1,
   exchange: "lab.poison.work.x",
   routing-keys: ["work.execute"] }
]
```

`count=1` ở entry `delivery_limit` nghĩa là broker **dead-letter message một lần từ queue đó vì lý do này**, không phải chỉ có một delivery attempt thất bại. `x-delivery-count` trong lần consume trước DLQ có thể cho thấy những failures trước đó, nhưng không lấy `x-death.count` để thay bộ đếm.

Nếu một vòng TTL+DLX tồn tại:

```text
main queue: rejected → retry wait queue
wait queue: expired  → main queue
```

một vòng retry tạo **hai lý do dead-letter trên hai queues**. Không cộng `x-death.rejected(main)+x-death.expired(wait)` thành tổng business attempts — sẽ đếm đôi hoặc sai khi có republish/outbox replay.

Các headers `x-delivery-count`, `x-acquired-count`, `x-death` là **thông tin vận hành**, có mặt/phạm vi tùy broker version và đường đi. Nếu cần audit chính xác “đã charge provider bao nhiêu lần”, dùng **business operation ledger** và provider idempotency key; broker không thể biết toàn bộ side effects bên ngoài.

## 6. Topology: source quorum queue, DLX và terminal queue

### 6.1. Một exchange dùng để gửi việc, một exchange để chuyển lỗi

Một sơ đồ dễ quan sát:

```mermaid
flowchart LR
    PROD["Publisher<br/>confirm + mandatory"] --> EX{"lab.poison.work.x<br/>direct"}
    EX -->|"work.execute"| WORK[("lab.poison.work.qq<br/>quorum, delivery-limit=3")]
    WORK --> CON["Java/Spring consumer<br/>manual ACK"]
    CON -->|"Thành công + DB commit"| ACK["ACK"]
    CON -->|"Transient failure"| WORK
    WORK -->|"rejected / delivery_limit"| DLX{"lab.poison.dead.x<br/>direct"}
    DLX -->|"failed"| DLQ[("lab.poison.failed.q<br/>durable terminal queue")]
    DLQ --> REVIEW["Điều tra, sửa lỗi,<br/>manual redrive hữu hạn"]
```

Các tên `lab.*` cố ý chỉ dành cho **vhost lab**:

| Loại | Tên | Vai trò |
|---|---|---|
| Direct exchange | `lab.poison.work.x` | Producer publish bình thường |
| Quorum queue | `lab.poison.work.qq` | Source với delivery-limit |
| Binding | `work.execute` | Đưa message vào source |
| Direct dead-letter exchange | `lab.poison.dead.x` | Broker republish message đã bị dead-letter |
| Terminal durable queue | `lab.poison.failed.q` | Giữ message để audit/replay |
| Binding | `failed` | Đưa dead letters vào terminal |

**DLX là một exchange bình thường, không phải một queue tự động có sẵn.** Nếu khai báo `dead-letter-exchange` nhưng không khai báo exchange/queue/binding đích, dead lettering có thể thất bại hoặc không route. Đối với message giá trị cao, bạn phải giám sát lỗi định tuyến này và không chỉ tin `basicReject(false)` đã “gửi vào DLQ”.

### 6.2. Những sự kiện làm message đi vào DLX

RabbitMQ có thể dead-letter khi:

- Consumer gọi `basic.reject(tag,false)` hoặc `basic.nack(tag,false,false)`.
- Message hết TTL khi còn nằm trong queue.
- Queue length/overflow policy gây loại message theo semantics tương ứng.
- Quorum message **vượt delivery-limit**.

Đường đi cụ thể phụ thuộc `dead-letter-exchange`, `dead-letter-routing-key`, bindings trong đúng vhost, permissions và tình trạng queue đích. Nếu routing key bị cấu hình sai, một dead letter có thể **không có queue nhận**.

### 6.3. Chọn terminal queue là classic, quorum hay stream?

| Target | Khi nào hợp lý | Rủi ro/đánh đổi |
|---|---|---|
| Durable classic queue | DLQ nhỏ, tiêu chí lưu trữ/chạy lại đơn giản | Data safety phụ thuộc node/storage, không có quorum replication mặc định |
| Quorum queue | Terminal messages quan trọng, cần chịu lỗi node bằng majority | Tốn replicas/network/disk; nếu target mất quorum, transfer có thể pending |
| RabbitMQ stream | Cần giữ lịch sử DLQ lớn, nhiều readers hoặc replay qua offset | Retention theo segments/age/bytes, semantics consumer khác queue |

Lựa chọn target **không làm source DLX an toàn một cách tự động**. Một quorum target với 3 members nhưng chỉ còn 1 online không thể xác nhận publish; với **at-least-once** source sẽ có xu hướng giữ pending dead letters, còn với cơ chế mặc định **at-most-once** có nguy cơ mất message trong handoff.

### 6.4. Tách terminal DLQ khỏi retry wait queue

Retry queue với TTL quay lại main khác về mục đích với terminal DLQ:

```text
Retry wait queue:
  → còn khả năng hồi phục tự động
  → backoff, retry deadline, quay về main

Terminal DLQ:
  → cần người vận hành, sửa dữ liệu hoặc reconciliation
  → không tự quay về main vô hạn
```

Nếu `dead-letter-exchange` của source luôn trỏ tới **retry wait queue**, message vượt broker delivery-limit cũng có thể đi theo **cùng DLX** đó nếu không có logic khác. Không giả định RabbitMQ tự chọn terminal exchange khác riêng cho `reason=delivery_limit`. Cần thiết kế routing, chính sách retry hoặc application terminal publisher để tránh poison message vào vòng lặp mới.

## 7. Handoff mặc định là at-most-once, không phải chuyển queue nguyên tử

### 7.1. Broker republish khi dead-letter

Dead-lettering là một dạng **broker republish** từ source queue tới dead-letter exchange. Với chiến lược **at-most-once mặc định**, source có thể bỏ message khỏi queue trước khi chắc chắn rằng mọi queue đích đã xác nhận lưu message.

```mermaid
sequenceDiagram
    autonumber
    participant C as Consumer
    participant S as Source quorum queue
    participant X as Dead-letter exchange
    participant T as Target DLQ
    C-->>S: basic.reject(requeue=false)
    S->>X: Republish dead letter (default at-most-once)
    X--xT: Target unavailable / binding sai / no quorum
    Note over S: Source có thể đã loại message
    Note over T: Không có bản đích được xác nhận
```

Điều đáng lo là **source work queue có Raft replication** nhưng message vẫn bị mất trên **đường sang DLQ**. Data safety của Raft source không tự bao trùm broker republish nếu không bật chế độ dead-letter an toàn hơn.

### 7.2. Những trường hợp làm republish thất bại

1. DLX không tồn tại trong vhost.
2. Exchange tồn tại nhưng không có binding phù hợp với `dead-letter-routing-key`.
3. Target quorum queue mất majority/leader không phục vụ.
4. Target queue đầy và đang `overflow=reject-publish`.
5. Network partition hoặc disk/storage alarms trong cluster.
6. Broker permissions hoặc policy bị thay đổi sai trong quá trình deploy.

Với message thanh toán/audit không được phép thất lạc, **không kết luận** `consumer basicReject(false)` thành công nghĩa là message chắc chắn đã nằm trong terminal DLQ.

### 7.3. DLX mặc định vẫn có use case

Đối với telemetry/notification ít giá trị, at-most-once dead-letter có thể là đánh đổi có chủ đích để giảm backpressure. Khi đó tổ chức phải chấp nhận khả năng một dead letter bị mất và có nguồn replay khác (ví dụ upstream retained log) nếu cần.

Đối với payment, inventory reservation hoặc operational commands quan trọng, nên đánh giá **at-least-once DLX của quorum source**, hoặc **application-managed republish + confirms rồi ACK source** với idempotency; không dùng một câu “RabbitMQ durable nên không mất” thay cho thiết kế giao nhận.

## 8. Quorum at-least-once dead lettering hoạt động thế nào?

### 8.1. Internal dead-letter consumer và publisher confirms

Khi bật `dead-letter-strategy=at-least-once` cho **source quorum queue**, RabbitMQ dùng một **internal dead-letter consumer** được đặt cùng node với source leader. Nó đọc các dead letters đang chờ, **publish tới DLX target(s) với publisher confirms**, rồi chỉ xác nhận/xóa khỏi source khi các target cần thiết đã xác nhận.

```mermaid
sequenceDiagram
    autonumber
    participant C as App consumer
    participant S as Source quorum queue
    participant I as Internal DL consumer
    participant X as Dead-letter exchange
    participant T as Target DLQ
    C-->>S: reject requeue=false / delivery-limit
    Note over S: Giữ pending dead letter
    S->>I: Internal dead-letter delivery
    I->>X: Republish (internal confirms)
    X->>T: Route
    T-->>I: Publisher confirm ACK
    I-->>S: Acknowledge dead-letter handoff
    Note over S: Source có thể giải phóng message
```

Nếu message được route tới **nhiều queues**, RabbitMQ cần nhận confirms từ các target theo cơ chế này; một target lỗi có thể làm **source giữ pending**, dù những target khác đã nhận. Khi retry sau đó, một target đã nhận trước có thể nhận **bản trùng**.

**At-least-once ở đây là bảo đảm chuyển giao message từ source tới target trong các điều kiện vận hành được hỗ trợ, không phải exactly-once.** Consumer của terminal DLQ vẫn phải idempotent trong workflow replay.

### 8.2. Bốn điều kiện tối thiểu

Để bật at-least-once:

1. **Source queue type phải là `quorum`**. Classic source không nhận cơ chế này chỉ vì target là quorum.
2. `dead-letter-strategy=at-least-once`.
3. `overflow=reject-publish`, **không** để mặc định `drop-head`.
4. Có `dead-letter-exchange` được khai báo, route được tới các targets và các điều kiện feature flag/version phù hợp (tài liệu RabbitMQ còn ghi yêu cầu `stream_queue` feature flag nếu cluster cũ chưa bật).

Có thể thêm `dead-letter-routing-key` và giới hạn `max-length`/`max-length-bytes` để kiểm soát nguồn nhưng cần hiểu backlog pending DLX **vẫn tính vào giới hạn queue**.

### 8.3. Vì sao `overflow=reject-publish` bắt buộc?

Với `drop-head`, queue có thể loại message cũ để chứa message mới; điều này mâu thuẫn với việc **giữ dead letter tới khi đã xác nhận**. RabbitMQ docs nêu rõ: nếu source dùng `drop-head`, cơ chế at-least-once **không hoạt động** và dead lettering **fallback về at-most-once**, kể cả khi chưa đặt max-length.

Do đó một policy tưởng là an toàn:

```json
{
  "dead-letter-strategy": "at-least-once",
  "dead-letter-exchange": "lab.poison.dead.x"
}
```

vẫn **thiếu** `"overflow": "reject-publish"`. Kiểm tra **effective policy** sau deploy thay vì chỉ xem một key `dead-letter-strategy` xuất hiện trong cấu hình.

### 8.4. Khi target không nhận, source phải giữ message

Nếu target quorum mất quorum hoặc routing sai, internal dead-letter consumer không có confirms. Source giữ message đang chờ, do đó:

- Dead letters có thể tăng lâu ngày trong source.
- `max-length` hoặc `max-length-bytes` có thể đầy, khiến **publisher mới bị reject/backpressure**.
- Message body pending có thể tiêu thụ **memory** của internal dead-letter worker (prefetch mặc định 32 theo tài liệu RabbitMQ hiện hành), disk/Raft log và CPU.
- Khi target phục hồi, internal worker retry, **target có thể nhận duplicates**.

Đây là đánh đổi bản chất giữa **không âm thầm mất dead letters** và **backpressure/resources**. Nếu business không chấp nhận mất message, cần chấp nhận có lúc **tạm dừng ingress** khi terminal đích không hoạt động.

### 8.5. Thay policy sai có thể làm mất pending messages

RabbitMQ cảnh báo khi chuyển:

```text
dead-letter-strategy: at-least-once → at-most-once
```

hoặc gián tiếp đổi:

```text
overflow: reject-publish → drop-head
```

các dead letters **chưa được target xác nhận** có thể bị **xóa khỏi source**. Đây không phải thay đổi vô hại về performance. Phải có runbook, audit, queue pending/backlog, test và phê duyệt trước khi sửa policy trên source có message quan trọng.

### 8.6. Persistent delivery mode vẫn quan trọng ở DLQ

Quorum source persist các messages theo đặc tính queue, nhưng khi dead-lettering, message có thể **giữ delivery mode gốc**. Nếu target là **durable classic queue** và cần tồn tại sau broker restart, publisher đầu vào nên dùng **persistent message** (`deliveryMode=2`), và target phải durable.

**Đừng hiểu nhầm:** “quorum source đã persist” không biến một message với delivery mode transient thành persistent trên classic DLQ. Sự bền vững phải được xem **trên toàn bộ đường đi**.

Nguồn chính thức: [RabbitMQ — Quorum Queues, At-Least-Once Dead Lettering](https://www.rabbitmq.com/docs/quorum-queues) và [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx).

## 9. Cấu hình đúng bằng policy (ví dụ vhost lab)

### 9.1. Những thành phần cần chuẩn bị trước

Trước khi áp policy:

```text
Vhost: /qq-poison
Cluster: tối thiểu 3 broker nodes healthy cho 3-member quorum
Exchange source: lab.poison.work.x (direct, durable)
Queue source: lab.poison.work.qq (quorum, durable)
Binding: source work.execute
Exchange DLX: lab.poison.dead.x (direct, durable)
Queue target: lab.poison.failed.q (durable; classic/quorum tùy SLA)
Binding: target failed
```

**Thứ tự:** tạo/verify DLX + target binding **trước** khi bật routing dead letters. Nếu source đã có poison messages nhưng target chưa tồn tại, at-least-once source có thể tích pending và backpressure; at-most-once source có thể mất messages khi republish.

### 9.2. Lệnh policy mẫu

```bash
# Chỉ áp dụng trong vhost lab, pattern cực hẹp.
rabbitmqctl set_policy -p /qq-poison lab-poison-safe \
  '^lab[.]poison[.]work[.]qq$' \
  '{"delivery-limit":3, "dead-letter-exchange":"lab.poison.dead.x", "dead-letter-routing-key":"failed", "dead-letter-strategy":"at-least-once", "overflow":"reject-publish", "max-length":10000}' \
  --apply-to quorum_queues --priority 50
```

Ý nghĩa từng key:

| Policy key | Giá trị lab | Tác dụng |
|---|---|---|
| `delivery-limit` | `3` | Broker poison failure budget rất nhỏ để dễ quan sát |
| `dead-letter-exchange` | `lab.poison.dead.x` | Broker republish lỗi |
| `dead-letter-routing-key` | `failed` | Binding tới terminal DLQ |
| `dead-letter-strategy` | `at-least-once` | Internal confirms, giữ source pending |
| `overflow` | `reject-publish` | Điều kiện để at-least-once hoạt động |
| `max-length` | `10000` | Bảo vệ queue resources, **không** hard guarantee chính xác về count |

**Giới hạn nhỏ 3 và 10.000 chỉ là lab.** Production phải đo throughput, backlog peak, consumer capacity, quorum replication headroom, max-length-bytes, disk alarms và SLA; không copy giá trị một cách máy móc.

### 9.3. Không nên nhồi optional arguments cứng vào consumer code

Quorum type/initial members là thuộc tính của topology lúc khai báo; các cài đặt như delivery-limit, DLX, overflow thường thích hợp để điều phối bằng **policy** khi được hỗ trợ/version phù hợp. Nếu đặt đồng thời queue optional arguments và policy cho cùng key, precedence có thể gây nhầm; kiểm tra effective arguments/policies từ Management UI/CLI.

Các ví dụ Java/Spring tiếp theo khai báo **source `x-queue-type=quorum`**, còn at-least-once DLX dùng policy đã áp dụng trước. Điều này giúp không vô tình redeclare queue cũ với arguments xung đột khi change policy.

### 9.4. Kiểm tra sau cấu hình

```bash
# Trên broker lab có RabbitMQ CLI và quyền phù hợp:
rabbitmqctl list_policies -p /qq-poison
rabbitmqctl list_queues -p /qq-poison \
  name type messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /qq-poison \
  source_name destination_name routing_key
rabbitmq-queues quorum_status --vhost /qq-poison lab.poison.work.qq
```

Xác minh có đủ **ba members, quorum healthy**, source queue type `quorum`, effective `overflow=reject-publish`, DLX/exchange/binding đúng, terminal queue có quyền và storage capacity. CLI field names có thể khác giữa RabbitMQ versions; Management UI/HTTP API cũng là nguồn để xác minh effective configuration.

### 9.5. Fail-safe cho policy migration

Khi deploy thay đổi:

1. Snapshot effective policies/topology trước thay đổi.
2. Xác nhận target DLQ đã route/nhận message test.
3. Kiểm tra feature flags nếu broker nâng cấp từ đời rất cũ.
4. Áp policy pattern **hẹp**, không bật lên mọi quorum queue chưa được kiểm thử.
5. Quan sát pending dead letters, max-length, confirm latency và broker alarms.
6. Nếu rollback policy, **không** bỏ `at-least-once`/chuyển `drop-head` khi còn pending chưa confirm.
7. Đối soát source/DLQ/business ledger trước khi đóng change.

## 10. Java RabbitMQ Client: tạo topology và publish message để thử poison

### 10.1. Chuẩn bị

Ví dụ dùng **Java 17+**, RabbitMQ Java Client 5.x và broker RabbitMQ **4.3+** để minh họa `basic.reject` so với `basic.nack`. Với phiên bản 4.2 trở xuống, kết quả delivery counter có thể khác. Mọi ví dụ chỉ chạy trên **vhost `/qq-poison` và cluster lab cô lập**.

Các dependencies và phương thức như `ConnectionFactory`, `Channel`, `AMQP.BasicProperties` là các APIs của RabbitMQ Java Client; bài không giả định repository/build file nào đã tồn tại.

### 10.2. Một ứng dụng lab có hai modes

Lưu đoạn Java vào class `QuorumPoisonLab` trong dự án Java đã có RabbitMQ Java Client:

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumPoisonLab {
    static final String WORK_X = "lab.poison.work.x";
    static final String WORK_Q = "lab.poison.work.qq";
    static final String WORK_KEY = "work.execute";
    static final String DEAD_X = "lab.poison.dead.x";
    static final String DEAD_Q = "lab.poison.failed.q";
    static final String DEAD_KEY = "failed";

    static ConnectionFactory factory() throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException(
                "Thiếu RABBITMQ_URI cho /qq-poison"
            );
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        // Lab: quan sát failure windows dễ hơn.
        factory.setAutomaticRecoveryEnabled(false);
        return factory;
    }

    static void declareTopology(Channel admin) throws Exception {
        admin.exchangeDeclare(
            WORK_X, BuiltinExchangeType.DIRECT, true
        );
        admin.exchangeDeclare(
            DEAD_X, BuiltinExchangeType.DIRECT, true
        );

        // Delivery-limit/DLX/overflow do policy ở phần 9 quản lý.
        // Không redeclare khác arguments trên queue đã tồn tại.
        admin.queueDeclare(
            WORK_Q, true, false, false,
            Map.of(
                "x-queue-type", "quorum",
                "x-quorum-initial-group-size", 3
            )
        );
        admin.queueDeclare(
            DEAD_Q, true, false, false,
            Map.of("x-queue-type", "classic")
        );
        admin.queueBind(WORK_Q, WORK_X, WORK_KEY);
        admin.queueBind(DEAD_Q, DEAD_X, DEAD_KEY);
    }

    static void publish(Channel channel, String value)
        throws Exception {
        // Lab gửi một message outstanding tại mỗi thời điểm.
        String eventId = "evt-" + UUID.randomUUID();
        var props = new AMQP.BasicProperties.Builder()
            .messageId(eventId)
            .contentType("text/plain")
            .deliveryMode(2) // persistent kể cả khi vào classic DLQ
            .build();
        byte[] body = value.getBytes(StandardCharsets.UTF_8);

        channel.basicPublish(
            WORK_X, WORK_KEY, true, props, body
        );
        channel.waitForConfirmsOrDie(10_000);
        System.out.println("BROKER CONFIRM ACK " + eventId);
    }

    static void producer() throws Exception {
        try (Connection conn =
                 factory().newConnection("quorum-poison-publisher");
             Channel admin = conn.createChannel();
             Channel publisher = conn.createChannel()) {
            declareTopology(admin);
            publisher.confirmSelect();

            AtomicBoolean wasReturned = new AtomicBoolean();
            publisher.addReturnListener(r -> wasReturned.set(true));

            for (String type : List.of(
                    "OK", "BAD_SCHEMA", "ALWAYS_FAIL")) {
                wasReturned.set(false);
                // Chỉ gửi một publish rồi chờ confirm
                // nên boolean return tương ứng đúng attempt.
                publish(publisher, type);
                if (wasReturned.get()) {
                    throw new IllegalStateException(
                        "Published nhưng unroutable: " + type
                    );
                }
            }
        }
    }

    static Long headerCount(Map<String, Object> headers,
                            String key) {
        if (headers == null) return null;
        Object value = headers.get(key);
        return value instanceof Number n ? n.longValue() : null;
    }

    static void consumer() throws Exception {
        try (Connection conn =
                 factory().newConnection("quorum-poison-consumer");
             Channel admin = conn.createChannel();
             Channel channel = conn.createChannel()) {
            declareTopology(admin);

            channel.basicQos(1); // Một unacked để lab dễ quan sát.
            CountDownLatch successAndTerminal = new CountDownLatch(2);

            String tag = channel.basicConsume(
                WORK_Q,
                false, // manual ACK
                (consumerTag, delivery) -> {
                    long dt =
                        delivery.getEnvelope().getDeliveryTag();
                    String type = new String(
                        delivery.getBody(),
                        StandardCharsets.UTF_8
                    );
                    Map<String, Object> headers =
                        delivery.getProperties().getHeaders();
                    Long failed = headerCount(
                        headers, "x-delivery-count"
                    );
                    Long acquired = headerCount(
                        headers, "x-acquired-count"
                    );
                    System.out.printf(
                        "RECEIVED type=%s failed=%s acquired=%s redelivered=%s%n",
                        type, failed, acquired,
                        delivery.getEnvelope().isRedeliver()
                    );

                    if ("OK".equals(type)) {
                        // Production: commit business DB + inbox
                        // trước khi gọi basicAck.
                        channel.basicAck(dt, false);
                        successAndTerminal.countDown();
                    } else if ("BAD_SCHEMA".equals(type)) {
                        // Permanent: vào DLX ngay; không retry.
                        channel.basicReject(dt, false);
                        successAndTerminal.countDown();
                    } else if ("ALWAYS_FAIL".equals(type)) {
                        // RabbitMQ 4.3+: counts as FAILED attempt.
                        // Nếu policy có delayed-retry=failed,
                        // broker sẽ trì hoãn redelivery.
                        channel.basicReject(dt, true);
                    } else {
                        // Unknown event type cũng là contract error.
                        channel.basicReject(dt, false);
                    }
                },
                cancelledTag -> System.err.println(
                    "Consumer cancelled: " + cancelledTag
                )
            );

            // Cho terminal workflow thời gian để thực hiện.
            if (!successAndTerminal.await(
                    30, TimeUnit.SECONDS)) {
                System.err.println(
                    "Không thấy cả OK và BAD_SCHEMA trong thời hạn"
                );
            }
            System.out.println(
                "Mở Management UI kiểm tra terminal DLQ;"
                + " dừng consumer bằng Ctrl+C khi lab hoàn tất."
            );
            // Lab only: giữ connection mở để quan sát.
            new CountDownLatch(1).await();
            // channel.basicCancel(tag) khi ứng dụng có stop signal.
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Dùng mode publish hoặc consume"
            );
        }
        switch (args[0]) {
            case "publish" -> producer();
            case "consume" -> consumer();
            default -> throw new IllegalArgumentException(
                "Chỉ dùng publish/consume"
            );
        }
    }
}
```

### 10.3. Cách chạy lab

1. Tạo **cluster ba nodes** với quorum source member group 3, vhost `/qq-poison`, đầy đủ permissions.
2. Chạy mode `publish` **một lần** để tạo topology và gửi ba message; hoặc khởi chạy mode `consume` sau khi policy đã có để nó khai báo topology.
3. Áp policy ở phần 9 (nếu đã có topology) và bổ sung **native delayed retry** ở phần 12 khi muốn tránh hot loop.
4. Chạy mode `consume` trong terminal khác, quan sát log `x-delivery-count`/`x-acquired-count`.
5. Sau khi message `ALWAYS_FAIL` vượt limit, kiểm tra `lab.poison.failed.q` trên Management UI. Message `BAD_SCHEMA` vào DLQ **ngay**.
6. Kết thúc chương trình consumer theo cơ chế stop của terminal lab, không kill service/queue dùng chung.

**Lưu ý Java:** mode consumer giữ connection chờ tín hiệu stop; trong ứng dụng production cần shutdown hook/supervisor, cancellation, bounded retry và xử lý async callback failures. Không copy `new CountDownLatch(1).await()` như production lifecycle.

### 10.4. Ba kết quả cần quan sát

| Loại message | Consumer action | Expected path |
|---|---|---|
| `OK` | `basicAck(dt,false)` | Không DLQ |
| `BAD_SCHEMA` | `basicReject(dt,false)` | DLX → terminal, `x-death.reason=rejected` |
| `ALWAYS_FAIL` | `basicReject(dt,true)` | Requeue/failed counter tăng; khi vượt limit → DLX, `x-death.reason=delivery_limit` |

**Đừng khẳng định lần gọi callback chính xác là 4 hay 5** chỉ dựa vào `delivery-limit=3` mà không quan sát version, headers và transition. Điều cần học là cách broker giới hạn **failed attempts** và routing outcome, không phải hard-code một số callbacks cho mọi version.

### 10.5. Nếu đổi thành `basicNack(dt,false,true)`?

Trên RabbitMQ 4.3+, case `ALWAYS_FAIL` có thể **tiếp tục quay lại mà không tăng `x-delivery-count`**, và do đó không tự vượt delivery-limit. Chỉ test một số ít vòng có giám sát trên vhost lab, không để consumer quay nóng vô hạn.

Đây là lý do tài liệu RabbitMQ yêu cầu các ứng dụng nâng từ 4.2 trở xuống phải **xem lại semantics của `basic.nack`**, không chỉ xem queue policy đã đặt `delivery-limit`.

## 11. Spring AMQP: phân loại lỗi và điều khiển ACK/REJECT rõ ràng

### 11.1. Khai báo topology bằng Spring beans

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PoisonTopology {
    public static final String WORK_X = "lab.poison.work.x";
    public static final String WORK_Q = "lab.poison.work.qq";
    public static final String DEAD_X = "lab.poison.dead.x";
    public static final String DEAD_Q = "lab.poison.failed.q";

    @Bean
    Declarables declarePoisonQueues() {
        DirectExchange work =
            new DirectExchange(WORK_X, true, false);
        DirectExchange dead =
            new DirectExchange(DEAD_X, true, false);
        Queue source = QueueBuilder.durable(WORK_Q)
            .quorum()
            .withArgument("x-quorum-initial-group-size", 3)
            .build();
        Queue terminal = QueueBuilder.durable(DEAD_Q).build();

        return new Declarables(
            work, dead, source, terminal,
            BindingBuilder.bind(source).to(work)
                .with("work.execute"),
            BindingBuilder.bind(terminal).to(dead)
                .with("failed")
        );
    }
}
```

Với Spring bean `Declarables`, cần `RabbitAdmin` hoặc provisioning mechanism thực sự khai báo topology. Không khởi động Java Client lab và Spring bean ở **cùng vhost** nếu một bên khai báo target `x-queue-type=classic` tường minh còn bên kia để default queue type có thể khác; declaration equivalence có thể gây `PRECONDITION_FAILED`. Chọn một topology owner và kiểm tra DQT/version.

### 11.2. Spring Boot config

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
```

`manual` nghĩa ứng dụng gửi `basicAck/basicReject/basicNack` theo kết quả. `prefetch=1` chỉ để lab dễ quan sát và tránh một app crash làm hàng chục Unacked deliveries bị requeue theo nhóm; production cần đo throughput, latency/DB pool, concurrent consumers và giới hạn tải.

### 11.3. Listener phân biệt permanent và retryable

Các classes `BusinessProcessor`, `ValidatedWork`, `PermanentWorkException`, `RetryableWorkException` bên dưới là **abstractions ứng dụng phải triển khai**:

```java
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PoisonWorkListener {
    private final BusinessProcessor processor;

    public PoisonWorkListener(BusinessProcessor processor) {
        this.processor = processor;
    }

    @RabbitListener(
        queues = PoisonTopology.WORK_Q,
        ackMode = "MANUAL"
    )
    public void handle(Message message, Channel channel)
        throws Exception {
        long tag = message.getMessageProperties()
            .getDeliveryTag();

        try {
            // Cần validate eventId/tenant/schema.
            ValidatedWork work =
                ValidatedWork.from(message.getBody());
            // BusinessProcessor nên gọi service @Transactional:
            // INSERT inbox + UPDATE business + COMMIT.
            processor.processIdempotently(work);
            channel.basicAck(tag, false);
        } catch (PermanentWorkException invalid) {
            // Không lặp lại dữ liệu sai: broker chuyển tới DLX.
            channel.basicReject(tag, false);
        } catch (RetryableWorkException temporary) {
            // RabbitMQ 4.3+: ghi failed attempt vào delivery-count.
            // Policy delayed-retry=failed làm giãn lần giao lại.
            channel.basicReject(tag, true);
        }
    }
}
```

Đây là **ví dụ thiết kế**, không phải một class compile độc lập nếu chưa định nghĩa các abstractions. Quan trọng là **business commit trước ACK**. Khi `processIdempotently` đã commit nhưng ACK mất, broker có thể giao lại: lần sau service nhận diện inbox đã xử lý và ACK no-op.

### 11.4. Spring `AcknowledgeMode.AUTO` có khác không?

Trong `AcknowledgeMode.AUTO` của **Spring container**, listener return thành công thì container ACK; khi exception, container chọn reject/requeue theo error handler, `defaultRequeueRejected`, retry interceptor và cách exception được map. Không nên giả định container **luôn gửi chính xác `basic.reject`** thay vì `basic.nack` cho mọi lỗi và mọi Spring AMQP version.

Nếu bạn **dựa vào native quorum delivery limit của RabbitMQ 4.3+**, phải kiểm tra **AMQP settlement thực tế** trên phiên bản framework đang chạy. Manual mode với `basicReject(tag,true)` là cách **chủ động và rõ nghĩa** trong lab.

`AmqpRejectAndDontRequeueException` là một cơ chế của Spring để yêu cầu không requeue trong error handling phù hợp; nó không phải cách tăng failed counter rồi retry nhiều lần. Với MANUAL, dùng lệnh channel rõ ràng và tránh gửi ACK/NACK hai lần cho cùng delivery.

### 11.5. Lỗi không thuộc hai exception đã phân loại

Nếu `processor.processIdempotently` ném exception bất ngờ:

- Không ACK như success.
- Không mặc định `catch(Exception) → basicNack(requeue=true)` nóng vô hạn.
- Có supervisor/container policy để dừng, đóng/recover channel hoặc phân loại exception thành retryable/permanent.
- Cảnh báo exception và correlation ID ở logs được bảo vệ.
- Với DB commit UNKNOWN, giữ operation ID và để idempotent retry/reconciliation quyết định.

Một consumer exception thoát khỏi callback **không phải thiết kế retry hoàn chỉnh**. Cần hiểu behavior của listener container, channel lifecycle, default requeue flag và exception handling của Spring version cụ thể.

### 11.6. Một business operation có thể gặp lỗi nhiều lần trong một broker delivery

Spring Retry hoặc custom `RetryTemplate` có thể thử xử lý DB ba lần **trong listener invocation**, rồi listener mới gọi `basicReject(tag,true)`. Broker chỉ thấy **một delivery** bị reject, không biết ba lần DB calls.

Nếu nghiệp vụ quy định tối đa ba lần thanh toán, **không** chọn `delivery-limit=3` rồi bật Spring Retry 3 lần, vì có thể có nhiều hơn ba external API calls. Sử dụng **business retry budget/operation ledger** và provider idempotency key để kiểm soát external side effects.

## 12. Retry có delay: native quorum 4.3+ so với TTL+DLX

### 12.1. Native delayed retry của quorum queue

Từ **RabbitMQ 4.3**, quorum queues hỗ trợ delayed retry có backoff **tuyến tính**, giữ message ở trạng thái delayed trong queue thay vì phải republish qua một retry wait queue.

Policy ví dụ:

```bash
# Áp trên cùng vhost/queue lab, nhưng chú ý policy priority.
rabbitmqctl set_policy -p /qq-poison lab-poison-safe \
  '^lab[.]poison[.]work[.]qq$' \
  '{"delivery-limit":3, "dead-letter-exchange":"lab.poison.dead.x", "dead-letter-routing-key":"failed", "dead-letter-strategy":"at-least-once", "overflow":"reject-publish", "max-length":10000, "delayed-retry-type":"failed", "delayed-retry-min":1000, "delayed-retry-max":5000}' \
  --apply-to quorum_queues --priority 50
```

Lệnh này **cập nhật cùng tên policy `lab-poison-safe`** để vừa giữ các keys DLX vừa thêm delayed retry. Nếu bạn tạo một policy khác cùng pattern/priority và quên keys trong policy thứ hai, policy precedence có thể khiến một số thiết lập không còn áp dụng; luôn xem **effective policy**.

### 12.2. Ý nghĩa bốn retry types

| `delayed-retry-type` | Ý nghĩa |
|---|---|
| `disabled` | Mặc định: không tự tạo retry delay |
| `all` | Delay mọi lần return/requeue phù hợp |
| `failed` | Delay những returns **được ghi là failed delivery** |
| `returned` | Delay những returns **không tăng failed counter** |

Ở lab này consumer dùng `basicReject(tag,true)`, nên `failed` phù hợp. Nếu consumer dùng `basicNack(tag,false,true)` thì `returned` hoặc `all` mới khớp delayed type từ 4.3, nhưng **nack không tăng broker delivery-limit**. Không gắn `returned` với kỳ vọng poison limit tự dừng.

### 12.3. Backoff tuyến tính và giới hạn thời gian

Tài liệu RabbitMQ mô tả dạng:

\[
delay = \min(minDelay \times deliveryCount, maxDelay).
\]

Ví dụ `minDelay=1000ms`, `maxDelay=5000ms` có thể cho các mức 1, 2, 3, 4, 5 giây rồi cap, tùy failed count/return semantics của message. **Đây không phải exponential backoff** và cũng không phải business deadline.

Quorum delayed retry:

- Không phải timer hard real-time; queue load, leader recovery và broker scheduling có thể ảnh hưởng thời điểm thực.
- Vẫn tính vào queue resource limits.
- Giúp tránh vòng TTL+DLX chỉ để trì hoãn message.
- Không tự phân loại lỗi vĩnh viễn, không thay terminal DLQ.
- Cần kiểm tra phiên bản broker và Management UI deferred/delayed metrics.

### 12.4. TTL+DLX với RabbitMQ cũ

Trước 4.3, một pattern phổ biến:

```text
Main quorum work queue
    → reject/nack(requeue=false)
    → wait queue x-message-ttl=5000
    → wait queue DLX về main exchange
```

Ưu điểm là làm được delay trên nhiều phiên bản. Nhưng nó yêu cầu **nhiều lần dead-letter handoff**, không đơn giản giữ message trong same quorum queue. Cần bảo vệ cả hai chiều chuyển giao, tránh lost messages khi target unavailable (chọn at-least-once quorum source ở những đường quan trọng), retry budget và `x-death` theo queue/reason.

**Không nhầm:** `basicReject(tag,false)` với source DLX trỏ tới terminal sẽ đi terminal ngay, không tự vào wait queue. Muốn phân nhánh “transient retry” và “permanent terminal”, phải thiết kế topology/republish application riêng nếu dùng TTL+DLX, hoặc dùng native delayed retry + terminal DLX theo điều kiện.

### 12.5. Chọn phương án

| Tiêu chí | Native delayed retry (quorum 4.3+) | TTL+DLX retry cycle |
|---|---|---|
| Thời điểm áp dụng | RabbitMQ 4.3+ | Có trên nhiều đời RabbitMQ |
| Cần queue wait riêng | Không | Có |
| Republish qua DLX ở mỗi retry | Không | Có |
| Bảo đảm không mất khi chuyển giữa queues | Không có handoff cho mỗi delay | Phải đánh giá **DLX safety** trên từng chặng |
| Backoff | Linear với config `min/max` | Fixed TTL buckets hoặc application scheduler |
| Poison terminal | `delivery-limit` + DLX | Budget/terminal routing riêng |
| Đánh đổi | Semantics 4.3 của return vs failed, queue internal delay | More topology, `x-death` accounting, HOL/TTL caveats |

Với cluster 4.3+ mới triển khai, **ưu tiên đánh giá native delayed retry** cho transient error và **at-least-once terminal dead-lettering** cho poison/hết budget. Với hệ thống 4.2 hoặc topology có nhiều retry buckets sẵn, cần migration plan thử lỗi hạ tầng chứ không chuyển ồ ạt rồi đổi semantics.

## 13. Failure matrix: đường đi nào giữ được dữ liệu, đường nào có thể mất?

### 13.1. Không gộp nhiều loại “ACK”

Trong hệ thống có ít nhất ba loại xác nhận riêng:

1. **Publisher confirm:** producer biết broker xử lý publish attempt ra sao.
2. **Consumer ACK:** broker biết một **delivery** đã được consumer xử lý theo contract.
3. **Internal DLX publisher confirm:** trong at-least-once DLX, broker biết các **target queues** có xác nhận message đã được chuyển từ source hay chưa.

Không loại xác nhận nào tự chứng minh một HTTP payment đã thành công **một lần**, hay PostgreSQL đã commit một business operation. Cần phân biệt broker-level transfer, consumer-level delivery và business transaction.

### 13.2. Ma trận sự cố khi dead-letter

| Sự cố | At-most-once DLX (mặc định) | At-least-once DLX (source quorum + cấu hình đúng) |
|---|---|---|
| Exchange và binding đúng, target healthy | Thường chuyển được | Chuyển, nhận confirms rồi source giải phóng |
| DLX exchange không tồn tại | Có thể bỏ mất message nguồn | Source giữ pending, worker thử lại khi topology sửa |
| Exchange không route tới queue | Có thể mất message | Source giữ pending tới khi route/confirm hợp lệ |
| Target quorum mất majority | Có nguy cơ mất khi republish | Source giữ pending, chờ target hồi phục |
| Target max-length và reject-publish | Có thể mất message | Source giữ pending, có thể chặn ingress mới |
| Một trong nhiều targets không confirm | Không chứng minh các targets đều nhận | Source chờ; target đã nhận có thể thấy duplicate khi retry |
| Source thay policy từ at-least sang at-most | N/A | **Pending unconfirmed có thể bị xóa** |
| Source đổi overflow sang drop-head | Không bảo đảm giữ | **Fallback về at-most-once**, nguy cơ xóa pending |
| Broker đã confirm source publish, consumer ACK thất lạc | Có thể redeliver | Có thể redeliver; cần idempotency |

**Đánh đổi cốt lõi:** at-most-once tránh tích tụ source dead letters nhưng có thể đánh rơi message; at-least-once giảm nguy cơ mất khi handoff nhưng có thể **tích tụ pending, duplicate và backpressure**. Hãy chọn theo business SLA và khả năng vận hành target DLQ.

### 13.3. Thử mất target quorum không đồng nghĩa mất source quorum

Source và target có thể là hai quorum queues trên **cùng RabbitMQ cluster** nhưng đặt members khác nhau. Khi target mất majority mà source vẫn healthy:

```text
Source work.qq: 2/3 available  → vẫn có thể commit
Target failed.qq: 1/3 available → không xác nhận publish
```

Với at-least-once DLX, source sẽ không giải phóng pending dead letters chỉ vì source có majority. Đó là lý do cần quan sát **membership/leader/online status của cả source và terminal target**, không chỉ cluster node count.

### 13.4. Nếu target đã nhận nhưng confirm bị thất lạc?

Internal worker không chắc chắn target đã nhận hay chưa; nó có thể retry cùng dead letter:

```text
Source dead letter X
  → Target nhận X
  → Confirm mất
  → Internal worker retry X
  → Target có X lần thứ hai
```

At-least-once cho phép duplicate. Nếu công cụ terminal replay đọc hai copies rồi gửi chúng trở lại main, consumer vẫn cần **eventId/operationId ổn định** và transactional inbox để không tạo hai business effects.

### 13.5. “DLQ Ready=0” có thể có nhiều nghĩa

Terminal queue trống không chứng minh không có poison messages:

- Chưa có message nào lỗi.
- Source đang giữ pending vì target route sai.
- Message đã bị mất dưới at-most-once.
- DLQ đã có consumer khác lấy/ACK.
- Terminal queue đã hết TTL hoặc bị overflow/purge.
- Operator đã replay hoặc xóa dữ liệu trước khi ghi audit.

Để điều tra, đối chiếu **source dead-letter rates/pending, DLX topology, terminal queue depth/age, application error category, publisher confirms và business operation state**.

## 14. Bảo vệ business effect: quorum + DLX vẫn phải idempotent

### 14.1. Tình huống DB đã commit nhưng consumer chưa ACK

```mermaid
sequenceDiagram
    autonumber
    participant Q as Quorum work queue
    participant A as Consumer A
    participant DB as PostgreSQL
    participant B as Consumer B
    Q->>A: Deliver evt-order-401
    A->>DB: BEGIN + INSERT inbox + UPDATE order
    DB-->>A: COMMIT OK
    A--xQ: basic.ack thất lạc do connection đóng
    Q->>B: Redeliver evt-order-401
    B->>DB: Kiểm tra inbox/eventId
    DB-->>B: Đã xử lý, no-op
    B-->>Q: ACK delivery mới
```

Nếu A không có inbox hoặc dùng `redelivered=false` để quyết định có apply effect không, business transition có thể xảy ra lần hai. Quorum replication, publisher confirms và dead-letter reliability **không khép kín transaction giữa RabbitMQ và PostgreSQL**.

### 14.2. Transactional inbox đơn giản

Ví dụ SQL PostgreSQL:

```sql
CREATE TABLE IF NOT EXISTS processed_events (
    tenant_id TEXT NOT NULL,
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, consumer_name, event_id)
);

CREATE TABLE IF NOT EXISTS business_operations (
    tenant_id TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    result TEXT NOT NULL,
    PRIMARY KEY (tenant_id, operation_id)
);
```

Consumer algorithm:

```text
BEGIN một PostgreSQL transaction
  validate tenant/schema/eventId
  INSERT processed_events(... eventId ...)
    ON CONFLICT DO NOTHING
  Nếu trùng eventId:
    so fingerprint/operation identity
    nếu khớp → COMMIT no-op rồi consumer ACK
    nếu khác → ROLLBACK, quarantine
  Nếu event mới:
    INSERT business_operations(... operationId ...)
      ON CONFLICT DO NOTHING
    nếu operation đã tồn tại:
      đối chiếu aggregate/result/amount
      COMMIT event marker, không apply effect lần hai
    nếu operation mới:
      conditional UPDATE business state
      nếu không hợp lệ → ROLLBACK toàn bộ
COMMIT
consumer basicAck đúng deliveryTag/channel
```

**Ghi dấu processed và UPDATE nghiệp vụ trong hai transactions khác nhau là sai**: crash ở giữa có thể để dấu giả hoặc cập nhật trùng. Tương tự, gọi payment provider trong PostgreSQL transaction **không làm HTTP side effect được rollback**. Provider idempotency key và reconciliation vẫn bắt buộc.

### 14.3. Đừng dùng broker delivery count làm business retry budget duy nhất

Ví dụ payment provider timeout:

```text
AMQP delivery #1:
  application retry provider call 3 lần
  rồi basic.reject(requeue=true)

AMQP delivery #2:
  application retry provider call thêm 3 lần
```

Broker có thể mới ghi một hoặc hai failed delivery attempts nhưng provider đã nhận **tới sáu HTTP requests**. Nếu developer tạo `paymentOperationId` mới ở mỗi attempt, nguy cơ double charge lớn.

Business policy nên ghi:

- Stable `eventId` và `operationId`.
- Total attempts theo operation, max elapsed time và deadline.
- Phân biệt `FAILED`, `UNKNOWN`, `CONFIRMED` của external dependency.
- Idempotency key được provider hỗ trợ, status lookup/reconciliation.
- Terminal action và khả năng manual replay an toàn.

### 14.4. Producer outbox cùng publisher confirms

Producer nên ghi **business event + outbox row trong cùng DB transaction** rồi dispatcher publish với confirms, mandatory returns. Nếu confirm timeout, event vẫn `PENDING/UNKNOWN`; dispatcher retry với **cùng event ID**, dù message có thể đã đến broker.

```text
Producer DB transaction:
  UPDATE business state
  INSERT outbox(eventId, payload)
COMMIT

Dispatcher:
  publish persistent event
  wait for broker confirm + no mandatory return
  mark outbox CONFIRMED
```

Outbox có thể publish duplicate khi confirm ACK tới nhưng DB status update thất bại; consumer inbox làm duplicate **không lặp business effect**. Không gọi giải pháp này là exactly-once distributed transaction.

### 14.5. Giới hạn TTL và replay horizon

Nếu terminal DLQ được giữ 60 ngày nhưng inbox dedup chỉ 7 ngày, một operator replay sau 30 ngày có thể khiến message cũ được coi là mới. Cần giữ **processed event marker/operation tombstone** đủ dài, hoặc chặn/reconcile replay ngoài supported horizon.

Đừng thay message IDs hoặc operation IDs khi replay cùng ý định nghiệp vụ để lách unique constraints. Bản sửa lỗi nghiệp vụ mới phải có contract/version/state transition rõ, khác với retry bản event cũ.

## 15. Metrics, cảnh báo và giám sát poison message

### 15.1. Quan sát ba nơi: source, target và business

| Thành phần | Chỉ số/tín hiệu | Ý nghĩa |
|---|---|---|
| Source quorum | Ready/Unacked, dead-letter pending, delivered/redelivered | Mức backlog, poison loops, handoff tiến triển không |
| Source members | Leader/online Raft members, majority status | Broker còn commit được không |
| Delivery limit | Vượt limit, `x-delivery-count`, `x-acquired-count` sampling | Lỗi xử lý thực hay chỉ return/requeue |
| Internal DLX worker | Retry, failed target confirms, pending bodies | At-least-once DLX có bị kẹt không |
| Terminal DLQ | Depth, oldest message age, reason categories | Có message cần xử lý thủ công |
| Publisher | Confirm ACK/NACK/timeout, mandatory returns, blocked | Client publish đúng chưa |
| Consumer | Success, permanent, transient, retry loop, callback latency | App đang làm gì với delivery |
| PostgreSQL | Business commits, inbox duplicates, operation ledger conflicts | Side effect có lặp/mất không |
| Storage/cluster | Disk/memory alarms, quorum leader, network partitions | Source hoặc target không nhận được messages |

Không có một metric broker duy nhất chứng minh **business succeeded**. Một counter `messages_ready=0` không đủ; cần consumer DB commits, idempotency results và nếu có external provider thì reconciliation.

### 15.2. Metrics ứng dụng minh họa

```text
consumer_processing_total{service,event_type,outcome}
consumer_retryable_error_total{service,error_category}
consumer_permanent_error_total{service,error_category}
consumer_poison_redelivery_total{queue}
consumer_business_duplicate_total{service}
consumer_business_commit_latency_seconds{service}

publisher_confirm_ack_total{exchange}
publisher_confirm_nack_total{exchange}
publisher_confirm_unknown_total{exchange}
publisher_return_unroutable_total{exchange}

quorum_dead_letter_pending{queue}
terminal_dlq_depth{queue}
terminal_dlq_oldest_age_seconds{queue}
dead_letter_handoff_failure_total{source_queue,reason}
business_operation_unknown_total{service}
```

Đây là **tên metrics đề xuất**, không khẳng định RabbitMQ/Prometheus exporter mặc định có tất cả. Tránh `eventId`, `operationId`, `tenantId` không giới hạn làm Prometheus labels vì cardinality lớn. Dùng structured logs/traces có access control, correlation IDs và retention thích hợp.

### 15.3. Các cảnh báo có ý nghĩa

| Dấu hiệu | Nguyên nhân khả dĩ | Hành động đầu tiên |
|---|---|---|
| Redelivery tăng nhanh nhưng failed count không tăng (4.3+) | Code dùng `basic.nack(requeue=true)` và chờ delivery-limit | Kiểm tra settlement, đổi sang bounded retry/`basic.reject` khi phù hợp |
| Terminal DLQ tăng đột ngột sau deploy | Schema incompatibility, bug, config limit quá thấp | Kiểm tra release, sample reason/fingerprint, stop replay |
| Source pending DLX tăng, target Ready vẫn 0 | DLX thiếu binding, target unavailable/quorum lost | Verify exchange/binding/vhost/target confirms |
| Queue đầy khi terminal target down | At-least-once source giữ pending, `reject-publish` | Phục hồi target, throttle ingress, tăng headroom nếu hợp lý |
| Mất message vào DLQ dù source vẫn healthy | At-most-once dead lettering hoặc policy fallback | Xem effective strategy/overflow, logs, incident review |
| Message bị drop khi vượt limit | Không có DLX route hoặc policy sai | Khai báo/kiểm chứng terminal route và audit |
| Confirm latency tăng, nhiều UNKNOWN | Disk alarms, leader failover, replication backlog | Kiểm tra quorum health/flow, bounded publish |
| Consumer DB commit xong vẫn redeliver | Consumer ACK lost, connection closed | Dùng inbox/no-op duplicate; không tăng side effect |
| DLQ replay làm charge đôi | Operation identity/idempotency thiếu | Dừng replay, provider reconciliation, sửa business guard |

### 15.4. Kiểm tra bằng CLI

```bash
# Trên RabbitMQ broker LAB, quyền đúng vhost:
rabbitmqctl list_policies -p /qq-poison
rabbitmqctl list_queues -p /qq-poison \
  name type messages_ready messages_unacknowledged consumers
rabbitmqctl list_bindings -p /qq-poison \
  source_name destination_name routing_key
rabbitmq-queues quorum_status --vhost /qq-poison lab.poison.work.qq
rabbitmq-diagnostics alarms
```

Quorum source và quorum target (nếu dùng) cần **đa số members**; khi mất majority, client publish và internal DLX worker có thể không có confirms. Cần xem logs, alarms, network partitions và actual membership thay vì chỉ số node cluster đang up.

### 15.5. Vì sao terminal DLQ có thể lớn vô hạn?

Khi một release tạo schema incompatibility diện rộng, hàng chục nghìn messages có thể rơi vào DLQ. At-least-once dead lettering giúp giảm nguy cơ mất trong handoff nhưng **không sửa bug**. Cần admission control/stop problematic producer, rollback release, rate-limit replay, retention policy và điều tra dữ liệu thay vì mặc định tăng cluster nodes cho tới khi hết cảnh báo.

## 16. Runbook: phân loại, phục hồi và redrive terminal DLQ

### 16.1. Khi thấy một message lặp lỗi

1. Tìm `eventId`, `operationId`, `tenantId`, `schemaVersion` từ nguồn logs/traces có quyền, không trích payload PII nguyên văn lên ticket công khai.
2. Xác minh lỗi **permanent**, **transient** hay **UNKNOWN external side effect**; không suy chỉ từ stack trace.
3. Kiểm tra `redelivered`, `x-delivery-count` và `x-acquired-count` theo broker version; nếu dùng `basic.nack` trên 4.3+, coi chừng failed count không tăng.
4. Kiểm tra source queue có `delivery-limit`, DLX và `dead-letter-strategy` **effective** đúng không.
5. Kiểm tra target terminal queue có tồn tại, binding/key/vhost đúng, có quorum/space/permission không.
6. Nếu lỗi transient, tạm ngắt/reduce ingress và dùng bounded delayed retry, không hot-loop.
7. Nếu lỗi permanent, terminal/quarantine và sửa producer schema/consumer bug; không replay trước khi sửa nguyên nhân.
8. Nếu provider trả UNKNOWN, **reconcile theo operation ID** trước khi phát thêm side effect.
9. Ghi audit remediation, release phiên bản sửa và kết quả kiểm thử.

**Không dùng `basicAck` chỉ để làm Unacked giảm** nếu business transaction chưa commit hoặc message chưa được handoff an toàn theo SLA. Một queue “đẹp” không thay business correctness.

### 16.2. Khi at-least-once DLX bị kẹt

Triệu chứng:

```text
Source quorum: nhiều dead letters đang pending
Terminal target: Ready không tăng
Publishers: bị reject-publish hoặc confirm latency tăng
```

Quy trình:

1. Kiểm tra DLX đã tồn tại và route đúng key tới terminal queue.
2. Kiểm tra target queue type, leader, quorum members online, length limit/overflow và storage alarms.
3. Xem broker logs về lỗi internal republish, target confirm và message routing.
4. Kiểm tra source thực sự có `at-least-once` + `reject-publish`; không đổi sang `drop-head` để “đẩy nhanh” bằng cách loại dữ liệu.
5. Phục hồi target hoặc sửa binding/policy theo change được duyệt.
6. Theo dõi backlog pending DLX giảm, terminal tăng, duplicates và business handoff.
7. Chỉ đóng incident khi đối soát các event/operation IDs quan trọng; không chỉ thấy source queue giảm.

**Khả năng duplicate khi target hồi phục là bình thường của at-least-once.** Nếu operator thấy hai bản của cùng event trong DLQ, không purge một bản theo mắt thường; kiểm tra identity và replay tooling idempotent.

### 16.3. Khi target queue mất quorum

Một target quorum có ba members mà chỉ còn một online **không thể confirm new publishes**. Source at-least-once tiếp tục giữ pending dead letters, có thể làm source đầy.

Ưu tiên:

- Phục hồi members/network để target đạt majority.
- Không force leader ở minority hoặc xóa/redeclare target để hết cảnh báo.
- Không reset source policy làm rơi pending messages.
- Nếu cần thay node vĩnh viễn, dùng runbook quorum membership/disaster recovery theo RabbitMQ version.
- Giới hạn publisher ingress và quan sát source/target disk headroom.

Với classic target, failure mode khác nhưng nguyên tắc vẫn là **cần nhận confirms** và tránh xóa messages chưa được đích xác nhận.

### 16.4. Khi `delivery-limit` quá thấp

Giả sử application đã tự retry `@Retryable(maxAttempts=3)` trong cùng listener, rồi broker delivery-limit=3. Business handler có thể được gọi **nhiều hơn ba lần**; khi DB outage, messages hợp lệ có thể bị gửi terminal quá sớm.

Giải pháp:

1. Xác định **nguồn đếm tổng attempts** là broker failed deliveries hay business operation ledger.
2. Kiểm tra Spring Retry/Java retry loops, DB timeouts, provider retries, broker redelivery.
3. Chọn backoff/limit phù hợp với business deadline.
4. Nếu đổi broker policy, thử trên lab với cùng RabbitMQ/Spring version.
5. Đặt terminal inspection/replay flow để xử lý những messages hết attempts.

Không vô hiệu hóa broker delivery-limit bằng `-1` mặc định để “chữa” message đã bị terminal. Hãy sửa taxonomy/retry policy và bảo vệ consumer khỏi hot loop.

### 16.5. Redrive có kiểm soát

```mermaid
flowchart TD
  DLQ[("Terminal DLQ")] --> SELECT["Chọn event theo reason, tenant, age"]
  SELECT --> CHECK{"Schema/business state/deadline<br/>và idempotency guard hợp lệ?"}
  CHECK -->|Không| HOLD["Hold / manual reconciliation"]
  CHECK -->|Có| PUB["Publish lại có rate limit,<br/>mandatory returns + confirms"]
  PUB --> CF{"Confirm ACK và không return?"}
  CF -->|Không / UNKNOWN| RETRY["Giữ source DLQ delivery<br/>hoặc durable replay ledger"]
  CF -->|Có| ACK["ACK delivery từ DLQ"]
  ACK --> TRACK["Theo dõi business outcome<br/>và duplicate/no-op"]
```

Với công cụ redrive đọc DLQ bằng manual consumer ACK:

```text
Consume terminal delivery (manual ACK)
  → validate tenant, schema, operation ID và deadline
  → publish tới main exchange với cùng eventId/business operationId
  → chờ publisher confirm + mandatory returns
  → ACK terminal delivery
```

Nếu crash **sau publish thành công nhưng trước ACK DLQ**, terminal delivery có thể quay lại và publish thêm một bản. Đây là **at-least-once handoff** có duplicate window, phải dùng inbox/operation ledger ở main consumer. Nếu ACK DLQ trước publish, crash có thể làm **mất message** — tránh.

**Không giữ tất cả DLQ messages trong RAM rồi republish ào ạt.** Chọn batch size, rate limits, in-flight bytes, per-tenant quotas, audit approvals và circuit breaker. Replay chỉ sau khi bug/dependency đã được sửa, nếu không sẽ lại tạo poison messages.

### 16.6. Nhận diện data corruption và tenant isolation

Payload trong DLQ có thể chứa PII, payment reference, order identity. Quản trị viên không nên copy full message body vào chat/ticket hoặc chia sẻ credential của broker. Dùng least-privilege read/replay accounts, TLS, audit và retention phù hợp.

Không tin `tenantId`/routing key do publisher không xác thực tự gửi là authorization. Consumer và redrive tool phải xác minh tenant ownership trước khi áp side effect hoặc replay vào queue tenant khác.

## 17. Bài thực hành: mười một phép thử poison/delivery-limit/DLX safety

### 17.1. Chuẩn bị lab

Chỉ chạy trên **vhost `/qq-poison` và RabbitMQ cluster lab cô lập**. Những phép thử dừng node, xóa binding, sửa DLX strategy hoặc gây queue đầy có rủi ro mất dữ liệu, **không được làm trên production/shared broker**.

Chuẩn bị:

- RabbitMQ **4.3+** cho thử nghiệm counters và native delayed retry; nếu thử 4.2, ghi rõ khác biệt.
- Quorum source `lab.poison.work.qq` trên cluster ba members healthy.
- DLX/terminal queue/bindings có đúng tên ở phần 6.
- Policy `lab-poison-safe` gồm delivery-limit=3, at-least-once, reject-publish, DLX và native delayed retry nếu phù hợp.
- Java producer/consumer từ phần 10 hoặc Spring listener tương đương.
- Management UI, CLI và khả năng xem broker logs/metrics.
- Một bảng ghi event IDs, nhận dạng reason và business operation outcomes cho từng test.

**Lưu ý:** các bài thử dùng source/test queues riêng khi cần phá topology. Không xóa target DLQ đang giữ message quan trọng ngay cả trên lab nếu chưa xác định không cần dữ liệu.

### 17.2. Test A — Message thành công

1. Publish `OK` với persistent delivery mode và `messageId`.
2. Consumer xử lý thành công, gọi `basicAck(tag,false)`.
3. Quan sát source Ready/Unacked, terminal DLQ.

**Kỳ vọng:** message không vào DLQ, không bị xử lý lại. Trong ứng dụng thật, ACK phải **sau business DB commit**.

### 17.3. Test B — Permanent bad schema

1. Publish `BAD_SCHEMA`.
2. Consumer phân loại lỗi không tự sửa được và gọi `basicReject(tag,false)`.
3. Xem terminal queue và header `x-death`.

**Kỳ vọng:** dead letter trực tiếp, `reason=rejected`; **không phải chờ delivery-limit**. At-least-once internal worker xác nhận target trước khi source giải phóng.

### 17.4. Test C — Always fail với `basicReject(requeue=true)`

1. Publish `ALWAYS_FAIL` với Java Client lab.
2. Consumer gọi `basicReject(tag,true)` cho mỗi lần xử lý.
3. Quan sát `x-delivery-count`/acquired headers, native delayed retry wait và queue depth.
4. Khi vượt broker limit, kiểm tra terminal và `x-death.reason=delivery_limit`.

**Kỳ vọng:** failed delivery count tăng trên RabbitMQ 4.3+, vượt limit sẽ dead-letter thay vì requeue vô hạn. Số callbacks/thời gian chính xác phụ thuộc broker semantics/version/scheduling; ghi dữ liệu thật thay vì hard-code.

### 17.5. Test D — So sánh `basicNack(requeue=true)`

Trên **queue lab riêng với thời gian test ngắn và giám sát**, đổi consumer action:

```java
channel.basicNack(tag, false, true);
```

**Kỳ vọng ở RabbitMQ 4.3+:** acquired counter có thể tăng còn failed delivery counter không tăng do explicit return; **delivery-limit không tự dừng** vòng này. Nếu không có delayed-retry policy phù hợp, loop có thể rất nóng. Ngừng consumer sớm; không chạy vô hạn để “xem bao lâu thì dừng”.

### 17.6. Test E — Không có DLX khi vượt limit

Tạo **quorum source test mới** có `delivery-limit=2` nhưng **không cấu hình DLX**, gửi message vô giá trị và làm nó vượt limit.

**Kỳ vọng:** message có thể bị **drop** thay vì có bản ở terminal. Đây là lý do RabbitMQ docs khuyến nghị cấu hình DLX cho quorum queues dùng poison limit. Không làm thử nghiệm này trên queue công việc thật.

### 17.7. Test F — DLX binding sai ở at-most-once

Tạo **source quorum test khác** dùng `dead-letter-strategy=at-most-once`, trỏ tới exchange có routing key **không match queue nào**. Gửi một message test rồi reject không requeue.

**Kỳ vọng:** không có bản được xác nhận ở target; source có thể đã loại message. Đây là failure mode at-most-once, không sửa bằng việc tăng replicas của source quorum.

### 17.8. Test G — DLX binding sai ở at-least-once

Tạo source quorum **test riêng** với đầy đủ conditions at-least-once và một DLX có **binding không match**:

1. Reject message test.
2. Quan sát source pending dead letters / broker logs.
3. Tạo binding đúng trên target queue khỏe.
4. Quan sát internal retry chuyển message sang target.

**Kỳ vọng:** source giữ pending thay vì âm thầm mất; khi sửa routing, target nhận message. Có thể thấy duplicate nếu target từng nhận nhưng confirms thất lạc.

### 17.9. Test H — Target quorum mất majority

Chỉ trên **cluster lab độc lập**, dùng terminal target quorum ba members. Giả lập hai target members offline trong khi source còn quorum (có thể cần bố trí group members khác):

1. Reject một message source.
2. Quan sát target không confirm, source pending tăng.
3. Khôi phục target majority, chờ internal worker retry.
4. Kiểm tra terminal records và source queue resource usage.

**Kỳ vọng:** at-least-once bảo toàn pending handoff trong điều kiện được hỗ trợ, nhưng có thể gây **backpressure**. Không force minority leader; phục hồi quorum đúng.

### 17.10. Test I — Giới hạn source và reject-publish

Tạo source test có `max-length` nhỏ, `overflow=reject-publish`, at-least-once DLX và target bị giả lập unavailable. Gửi số ít messages với publisher confirms:

**Kỳ vọng:** pending dead letters chiếm queue limit; publisher mới có thể bị reject hoặc blocked theo broker/limit semantics. Đây là **phản ứng bảo vệ tài nguyên**, không phải bug cần chữa bằng `drop-head`.

### 17.11. Test J — Đổi policy nguy hiểm (dry-run + mô phỏng)

Không đổi at-least-once sang at-most-once trên source có message cần giữ. Trên **mô hình lab với fake events**:

1. Tạo một pending dead letter bằng cách cố ý làm target unavailable.
2. Ghi lại queue depths, message IDs và effective policy.
3. Tham khảo docs về kết quả nếu chuyển strategy hoặc overflow sang drop-head.
4. Chỉ với dữ liệu test được phép bỏ, thử thay policy và kiểm tra message còn hay mất.

**Kỳ vọng:** hiểu rằng **pending unconfirmed dead letters có thể bị xóa** khi strategy fallback. Production change phải có preflight pending=0 hoặc phương án chuyển giao/audit an toàn.

### 17.12. Test K — Prefetch lớn và consumer crash theo nhóm

Trên queue lab riêng, đặt `prefetch=10`, giữ nhiều Unacked test messages, rồi cố ý dừng **consumer process lab**. Quan sát redelivery/counters và giới hạn.

**Kỳ vọng:** nhiều unacked messages có thể bị coi là failed theo session/channel crash và cùng tiến gần delivery limit. Nếu limit nhỏ, **nhiều message hợp lệ** có thể vào terminal vì crash lặp theo batch. Đo tradeoff giữa throughput/prefetch và blast radius, không chọn limit chỉ theo một poison message đơn lẻ.

### 17.13. Bảng nghiệm thu lab

| Case | Điều cần nhìn | Kết luận |
|---|---|---|
| A | ACK, DLQ không tăng | Success path |
| B | Terminal `reason=rejected` | Permanent error đi terminal ngay |
| C | Failed count tăng, `delivery_limit` | Poison limit trên 4.3+ |
| D | `basicNack` không tăng failed count | Không dựa vào limit để dừng explicit returns |
| E | Message bị drop khi không có DLX | Poison data loss risk |
| F | At-most-once sai binding | DLX không an toàn khi target unavailable |
| G | At-least-once sai binding → pending | Bảo vệ message nhưng gây backlog |
| H | Target mất quorum → pending | Source/target availability liên quan |
| I | Source limit đạt, reject-publish | Data safety đi kèm backpressure |
| J | Policy fallback nguy hiểm | Không đổi strategy khi pending còn |
| K | Crash với prefetch lớn | Có thể dead-letter cả nhóm unacked |

**Đánh giá qua event IDs và headers thật.** Management UI có sampling interval, vì vậy có thể không thấy một message nằm ở Ready lâu trước khi consumer lấy. Không dùng một snapshot queue depth làm chứng cứ chính cho delivery-limit hoặc at-least-once handoff.

## 18. Câu hỏi tự đánh giá và đáp án

### 18.1. Poison message và cơ chế đếm

**Câu 1.** Poison message có luôn là JSON invalid không?

**Đáp án:** Không. Có thể là payload không hợp lệ, business invariant sai, code bug, consumer crash hoặc một dependency tạm thời bị lỗi; điều khiến message trở thành poison là nó **liên tục thất bại/requeue mà không hoàn tất**, làm ảnh hưởng luồng chính. Phân loại lỗi trước khi chọn retry.

**Câu 2.** Default `delivery-limit` của quorum queue trên RabbitMQ 4.0+ là bao nhiêu?

**Đáp án:** Theo tài liệu RabbitMQ hiện hành, **20**. RabbitMQ 3.13 có hành vi không đặt limit mặc định tương ứng. Phải kiểm tra version và effective policy; không giả định default giống nhau giữa các releases.

**Câu 3.** `delivery-limit=3` có đảm bảo business service chỉ gọi payment provider tối đa ba lần không?

**Đáp án:** Không. Đó là giới hạn **failed broker deliveries** theo semantics version, không đếm Spring Retry interceptor hoặc HTTP retries trong một delivery. Cần business operation attempt ledger và provider idempotency.

**Câu 4.** Từ RabbitMQ 4.3, `basicNack(tag,false,true)` có làm tăng broker `delivery-count` không?

**Đáp án:** **Không** theo semantics “explicit return không đánh dấu failure”. Nó có thể làm tăng acquisition count nhưng không đẩy message đến limit; nếu dùng để retry poison mà chờ broker loại message, có nguy cơ loop vô hạn.

**Câu 5.** Lệnh nào trong Java Client 4.3+ thể hiện một delivery thất bại mà vẫn muốn broker requeue?

**Đáp án:** `channel.basicReject(tag, true)`. Nó đánh dấu failed delivery và có thể kết hợp quorum native delayed retry `delayed-retry-type=failed`. Đây vẫn không thay business retry budget.

**Câu 6.** `basicReject(tag,false)` có chờ tới delivery limit mới vào DLQ không?

**Đáp án:** Không. Nó yêu cầu **reject không requeue ngay**, nên message đi theo DLX hiện có; nếu không có DLX hợp lệ, có nguy cơ bị loại. Khi dùng nó cho lỗi schema permanent, không cần thử lại hết broker limit.

**Câu 7.** `x-acquired-count` bằng 7 có chứng minh application business handler đã chạy đúng bảy lần không?

**Đáp án:** Không. Nó đếm broker **gán message cho consumer**, không chứng minh callback đã chạy, transaction đã commit hoặc HTTP call đã xảy ra.

**Câu 8.** Terminal message có `x-death.reason=delivery_limit` và `count=1`. Có nghĩa nó chỉ fail một lần?

**Đáp án:** Không. Nó chỉ được **dead-letter một lần từ queue vì reason đó**. Các failed deliveries trước khi limit bị vượt là khái niệm khác.

### 18.2. Dead lettering đáng tin cậy

**Câu 9.** Quorum source đã có Raft majority, vậy default DLX republish có at-least-once guarantee chưa?

**Đáp án:** Chưa. Dead-letter **mặc định at-most-once**; source có thể bỏ message trước khi target chắc chắn nhận. Cần at-least-once strategy trên source quorum với các điều kiện bắt buộc.

**Câu 10.** Điều kiện quan trọng nhất thường bị quên khi cấu hình at-least-once dead-lettering là gì?

**Đáp án:** `overflow=reject-publish`. Nếu để `drop-head`, RabbitMQ có thể fallback về **at-most-once**, kể cả khi đã đặt `dead-letter-strategy=at-least-once`.

**Câu 11.** At-least-once source sẽ làm gì nếu target quorum mất majority?

**Đáp án:** Nó giữ **pending dead letters** cho tới khi target có thể confirm theo conditions được hỗ trợ, thử lại internal republish. Backlog có thể chiếm queue limits, gây reject-publish và resource pressure.

**Câu 12.** Khi target đã nhận bản dead letter nhưng confirm bị thất lạc, có thể xuất hiện hai copies ở terminal không?

**Đáp án:** Có. Internal dead-letter worker có thể retry, tạo **duplicate**. At-least-once không phải exactly-once; terminal replay phải giữ event IDs và downstream idempotency.

**Câu 13.** Đổi source policy từ `at-least-once` sang `at-most-once` có luôn an toàn khi đang có pending dead letters không?

**Đáp án:** Không. Những messages chưa được các targets confirm **có thể bị xóa**. Cả đổi `overflow` sang `drop-head` cũng có thể gây fallback; cần change plan và kiểm tra pending trước.

**Câu 14.** Source quorum có message delivery mode transient; target là durable classic queue. Message ở target có chắc tồn tại sau restart không?

**Đáp án:** Không. RabbitMQ có thể giữ **original delivery mode** khi dead-letter; target durable không tự biến transient message thành persistent. Producer nên publish persistent messages khi cần data safety xuyên cả source và target.

**Câu 15.** DLX exchange đã tồn tại nhưng không có binding tới queue đích. `basicReject(false)` có đủ chứng minh message đã lưu an toàn trong DLQ?

**Đáp án:** Không. Routing thiếu target là lỗi; với at-most-once có thể mất, còn at-least-once source giữ pending và báo/retry. Cần verify exchange, key, binding, vhost, queue health.

### 18.3. Retry, vận hành và business

**Câu 16.** RabbitMQ 4.3 native delayed retry có bắt buộc cần một wait queue TTL không?

**Đáp án:** Không. Nó giữ returns trong quorum queue với delay/backoff được cấu hình. TTL+DLX là một thiết kế khác, có thêm handoff giữa queues và rủi ro dead-letter safety.

**Câu 17.** `delayed-retry-type=failed` có trì hoãn `basicNack(requeue=true)` trên 4.3+ như một failed attempt không?

**Đáp án:** Không theo semantics phân loại: `basic.nack` không tăng failed count nên thuộc **returned** hơn là **failed**. Chọn `all` hoặc `returned` nếu thật sự muốn delay explicit returns; vẫn cần budget riêng.

**Câu 18.** Vì sao `prefetch=100` có thể làm nhiều messages vào DLQ cùng lúc sau nhiều lần crash?

**Đáp án:** Một crash requeue nhiều Unacked deliveries; những failed deliveries này có thể cùng tăng counters và vượt limit sau các crash lặp. Quorum docs cảnh báo cả nhóm messages có thể bị discard/dead-letter theo cơ chế poison handling.

**Câu 19.** Producer được publisher confirm ACK, consumer sau đó đã chắc chắn commit DB chưa?

**Đáp án:** Chưa. Publisher confirm thuộc broker publish; consumer phải xử lý transaction, ACK đúng delivery sau commit và có inbox cho redelivery. Quorum replication không biến hai operations thành một distributed transaction.

**Câu 20.** Một operator replay terminal message cũ và tạo `eventId` mới để tránh unique inbox. Có an toàn?

**Đáp án:** Không nếu đó vẫn là cùng business operation. Nó có thể bypass dedup và làm side effect lặp. Giữ original event/operation ID cho retry cùng intent; nếu là business correction mới phải có contract/state transition riêng.

### 18.4. Bài tập phân tích log

Ứng dụng sau nâng cấp RabbitMQ 4.2 → 4.3 ghi:

```text
eventId=evt-999
consumer failures=153
x-acquired-count=154
x-delivery-count=0
queue policy delivery-limit=20
settlement=basic.nack(requeue=true)
```

**Hỏi:** Vì sao message chưa vào DLQ? Có thể khắc phục bằng những cách nào?

**Đáp án định hướng:** 4.3 không tính explicit `basic.nack` return là failure, nên failed counter không vượt 20. Có thể dùng `basic.reject(requeue=true)` để ghi failure và native delayed retry `failed`, hoặc một application retry budget/terminal branch riêng. Đồng thời kiểm tra business exception, idempotency và circuit breaker; không chỉ đổi broker limit sang 1 vì counter vẫn không tăng.

### 18.5. Bài tập thiết kế payment

Một service nhận `ChargeInvoice`, có:

```json
{
  "eventId": "evt-charge-881",
  "tenantId": "tenant-a",
  "invoiceId": "INV-881",
  "paymentOperationId": "payop-881",
  "businessExpiresAt": "2026-12-01T10:00:00Z"
}
```

Yêu cầu:

1. Không double charge khi publisher confirm mất hoặc consumer ACK mất.
2. Retry lỗi HTTP 429/503 có backoff, không vượt deadline.
3. Invalid schema và authorization conflict đi terminal ngay.
4. Nếu provider timeout sau request, phải reconcile trạng thái `UNKNOWN` trước khi gọi lại.
5. Terminal DLQ cần at-least-once handoff và manual replay có audit.
6. Khi terminal target unavailable, không âm thầm bỏ payment events.
7. Có metrics phát hiện source pending DLX, broker reject-publish và business outcome.

**Gợi ý:** producer transactional outbox, stable operation ID, quorum source có `delivery-limit` như safety guard, native delayed retry `failed` cho transient failures (4.3+), at-least-once DLX với `reject-publish`, terminal durable queue, transactional inbox + payment operation ledger và provider idempotency/reconciliation. Áp deadline guard **trước side effect**, không coi TTL/number of deliveries thay thế deadline.

## 19. Những nhầm lẫn và anti-pattern cần tránh

| Anti-pattern | Vì sao sai? | Cách thay |
|---|---|---|
| `basicNack(requeue=true)` trên 4.3 rồi chờ delivery-limit tự dừng | Explicit returns không tăng failed counter | `basicReject(requeue=true)` hoặc application bounded retry |
| `basicReject(requeue=true)` liên tục không delay | Vẫn tạo loop nóng dù có limit | Native delayed retry/backoff, circuit breaker |
| Đặt `delivery-limit=-1` mặc định | Poison có thể quay mãi | Limit hữu hạn + DLX/alert |
| Không có DLX | Message vượt limit có thể bị drop | Terminal DLX/queue có retention |
| Bật at-least-once nhưng để `drop-head` | Fallback thành at-most-once | `overflow=reject-publish` |
| Thấy `dead-letter-strategy=at-least-once` rồi bỏ qua effective policy | Precedence, policy khác hoặc queue type có thể sai | Verify effective config/type |
| Target thiếu binding/không quorum mà coi source reject là success | Handoff chưa được target confirm | At-least-once source pending + repair target |
| Thay at-least thành at-most lúc backlog pending | Pending unconfirmed có thể bị xóa | Change plan, drain/reconcile |
| Đặt source max-length thấp rồi kỳ vọng at-least-once không chặn ingress | Dead letters giữ trong source vẫn tính vào limits | Headroom, alerts, rate limits |
| Đọc `x-death.count=1` thành một lần business attempt | Nó đếm dead-letter events theo queue/reason | Business attempt ledger |
| Dùng `x-acquired-count` làm số HTTP calls | Acquisition không chứng minh handler/provider chạy | App metrics và operation ledger |
| ACK trước DB COMMIT | Crash có thể mất business effect | ACK sau commit |
| Bật AMQP autoAck cho payment work | Crash sau delivery không requeue | Manual ACK/Spring AUTO phù hợp |
| Dùng publisher confirm ACK làm bằng chứng consumer đã xử lý | Hai loại ACK độc lập | Business completion/reconciliation |
| Không xử lý mandatory returns | Unroutable publish có thể vẫn confirm | Confirm + return correlation |
| Replay DLQ sinh event/operation ID mới cho cùng intent | Vượt dedup, có thể lặp effect | Giữ IDs, idempotent redrive |
| Vô tình dùng Spring Retry 3× và broker limit 3× | Tổng business attempts có thể nhân lên | Một budget/reconciliation rõ ràng |
| Tăng prefetch mạnh khi app hay crash | Nhiều Unacked có thể cùng bị redeliver/dead-letter | Bounded prefetch, supervisor |
| Xóa DLQ để giảm cảnh báo | Mất bằng chứng/message cần xử lý | Review, retention, controlled cleanup |
| Xóa topology/queue trong production để test | Có nguy cơ mất dữ liệu thật | Vhost/cluster lab cô lập |

**Kết luận của bảng:** broker-level delivery limits và at-least-once DLX là lớp bảo vệ tốt nhưng **không phải hệ thống retry/transaction nghiệp vụ hoàn chỉnh**. Ranh giới phải được ghi rõ trong contract và kiểm thử theo **broker version thực tế**.

## 20. Checklist production, tài liệu tham khảo và kết luận

### 20.1. Checklist phiên bản và counter

- [ ] Đã xác định chính xác **RabbitMQ broker version** của cluster, không chỉ Java Client/Spring AMQP version.
- [ ] Biết default delivery limit của quorum queue trên bản hiện dùng (**20 từ RabbitMQ 4.0+**).
- [ ] Đã kiểm tra `delivery-limit` effective của queue, policy priority và optional arguments.
- [ ] Nếu nâng cấp lên 4.3+, đã xem lại `basic.nack` vs `basic.reject` cho mọi consumer có poison logic.
- [ ] Không dùng `x-acquired-count` làm số lần business handler chạy.
- [ ] Không dùng `x-death.count` làm số lần DB/API thực thi.
- [ ] Không dựa vào `redelivered` flag làm business dedup evidence.
- [ ] Có application-owned attempt budget khi domain cần giới hạn số external calls.

### 20.2. Checklist dead-letter handoff

- [ ] Source queue khai báo đúng `x-queue-type=quorum`, durable/non-exclusive và group đủ members/majority.
- [ ] DLX exchange đã tồn tại trước, có binding/routing key đúng với terminal queue.
- [ ] Target có type/durability/members/space phù hợp business SLA.
- [ ] Với message quan trọng, source đã bật `dead-letter-strategy=at-least-once`.
- [ ] Source cũng có **`overflow=reject-publish`**, không `drop-head` hoặc policy fallback.
- [ ] Broker feature flag/version conditions của at-least-once DLX đã được xác nhận.
- [ ] Có `max-length`/`max-length-bytes`/capacity plan; biết dead letters pending vẫn tính queue limits.
- [ ] Publisher gửi persistent messages nếu target durable classic cần giữ qua restart.
- [ ] Theo dõi source pending/unconfirmed DLX, target confirmations/routing, queue ages và duplicate risk.
- [ ] Không tự đổi at-least-once → at-most-once hoặc overflow → drop-head khi còn pending dead letters.
- [ ] Đã mô phỏng target unavailable, binding sai, target full, target quorum lost trên cluster lab.

### 20.3. Checklist consumer và retry

- [ ] Consumer phân loại **permanent**, **transient**, **UNKNOWN** và **duplicate**.
- [ ] Lỗi permanent được reject không requeue vào terminal.
- [ ] Lỗi transient có bounded backoff, deadline, circuit breaker; không hot loop.
- [ ] Nếu dùng native quorum delayed retry, broker **4.3+**, `delayed-retry-type` khớp settlement.
- [ ] Nếu dùng TTL+DLX retry, mỗi handoff được đánh giá safety riêng, `x-death` đếm theo queue/reason.
- [ ] Trên 4.3+, nếu dùng broker limit cho failure attempts, consumer thực sự dùng `basic.reject`/failed settlement chứ không `basic.nack` explicit return.
- [ ] Prefetch và concurrency không gây crash blast radius quá lớn, có supervisor khi dependency outage.
- [ ] Consumer ACK **sau business DB commit**; có transactional inbox/unique operation ledger.
- [ ] Publisher confirms/mandatory returns và outbox tồn tại trên producer, retry UNKNOWN giữ original event ID.
- [ ] Provider payment/HTTP có idempotency key và reconciliation; không coi RabbitMQ ACK/confirm là external transaction.

### 20.4. Checklist vận hành và bảo mật

- [ ] Có dashboard source Ready/Unacked, DLQ age/depth, DLX pending/handoff, broker alarms/quorum health.
- [ ] Có cảnh báo khi fail counters/consumer errors tăng, target DLQ không route, source reject-publish.
- [ ] Có runbook khi source pending tăng do target quorum unavailable.
- [ ] Có runbook sửa policy an toàn, record before/after effective policy và message reconciliation.
- [ ] Redrive theo batch/rate limit, publisher confirms và ACK terminal source sau handoff.
- [ ] Manual replay giữ event/operation IDs, tenant isolation, business deadline và audit.
- [ ] Không lưu full sensitive payload trong logs/tickets; permissions RabbitMQ/DB theo least privilege.
- [ ] Không purge/xóa queue hoặc force-reset quorum để hết cảnh báo poison.
- [ ] Tất cả failure injections chỉ diễn ra trên vhost/cluster lab được cấp phép.

### 20.5. Tài liệu chính thức

Các nguồn dưới đây được dùng để kiểm tra semantics; khi triển khai, phải đối chiếu **đúng RabbitMQ và Spring AMQP version của môi trường**:

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): poison handling, delivery-limit, header counts, behavior 4.3+, dead-letter strategies, at-least-once requirements/caveats, native delayed retry.
- [RabbitMQ — Quorum Queues 4.2](https://www.rabbitmq.com/docs/4.2/quorum-queues): phiên bản cũ trước thay đổi `basic.nack`/failed count.
- [RabbitMQ — Quorum Queues 4.3](https://www.rabbitmq.com/docs/4.3/quorum-queues): thay đổi acquired/delivery count và native delayed retry.
- [RabbitMQ — RabbitMQ 4.3 Release Highlights](https://www.rabbitmq.com/blog/2026/04/23/rabbitmq-4.3-release): giải thích unlimited returns và hai bộ đếm.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reasons `rejected`, `expired`, `maxlen`, `delivery_limit`, `x-death`, at-most-once safety và internal confirms.
- [RabbitMQ — At-Least-Once Dead Lettering](https://www.rabbitmq.com/blog/2022/03/29/at-least-once-dead-lettering): các failure scenarios, policy và đánh đổi backpressure.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.reject`, `basic.nack`, publisher confirms và mandatory return behavior.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network failures, message duplicates, acknowledgement loss và recovery.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): policy scopes, priorities, operator policies và dynamic changes.
- [RabbitMQ — Queue Length Limits](https://www.rabbitmq.com/docs/maxlength): `max-length`, `reject-publish`, overflow và giới hạn thực tế.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): prefetch/Unacked và ảnh hưởng crash.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): manual vs Spring AUTO ACK, container lifecycle.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): error handler, reject/requeue và exceptions.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): confirms/returns, `CorrelationData` và publish APIs.

### 20.6. Sơ đồ ra quyết định

```mermaid
flowchart TD
    IN["Consumer nhận delivery"] --> V{"Payload/tenant/schema hợp lệ?"}
    V -->|"Không"| P["basicReject(requeue=false)"]
    V -->|"Có"| B{"Business operation đã commit?"}
    B -->|"Có, duplicate hợp lệ"| ACK["basicAck"]
    B -->|"Chưa"| DO["Thử xử lý có transaction/idempotency"]
    DO --> RESULT{"Outcome"}
    RESULT -->|"DB commit success"| ACK
    RESULT -->|"Permanent"| P
    RESULT -->|"Transient, còn budget"| RETRY["basicReject(requeue=true)<br/>native delayed retry trên 4.3+"]
    RESULT -->|"UNKNOWN external"| REC["Operation reconciliation / hold"]
    RETRY --> IN
    RETRY -->|"Vượt delivery-limit"| DLX{"DLX at-least-once?"}
    P --> DLX
    DLX -->|"Đúng điều kiện"| HOLD["Source giữ pending<br/>chờ target confirms"]
    DLX -->|"At-most-once mặc định"| RISK["Target unavailable<br/>có nguy cơ mất"]
    HOLD --> TARGET[("Terminal DLQ")]
    TARGET --> MANUAL["Review, replay hữu hạn<br/>giữ event/operation ID"]
```

Sơ đồ tóm tắt **một chiến lược tham khảo**: với lỗi không phù hợp requeue, hoặc broker không phải 4.3+, cần nhánh retry/scheduler khác. Nhánh `UNKNOWN external` phải đối soát provider trước khi có bất kỳ quyết định charge/retry mới.

### 20.7. Kết luận

**Poison message** không được giải chỉ bằng “cứ requeue cho tới khi thành công”. Quorum queue cung cấp `delivery-limit` để bảo vệ broker, nhưng semantics của **failed deliveries** đã đổi đáng kể ở RabbitMQ **4.3**: `basic.nack` explicit return không còn tăng `x-delivery-count` dùng cho limit, còn `basic.reject` đánh dấu một attempt thất bại. Vì vậy consumer phải chọn settlement, backoff và business retry budget **theo đúng broker version**.

**Dead-letter exchange không tự bảo đảm dữ liệu đến được terminal queue.** Mặc định dead-letter republish là **at-most-once**. Muốn at-least-once transfer từ **source quorum queue**, phải bật `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, DLX/bindings đúng và đáp ứng version/feature requirements. Khi target không sẵn sàng, source giữ pending và có thể gây backpressure; khi phục hồi, terminal target có thể nhận duplicates. Không đổi policy sang `drop-head` trong lúc còn pending chưa confirm.

Cuối cùng, **quorum replication, poison delivery limit và at-least-once DLX chỉ giải quyết những phần riêng của messaging pipeline**. Business safety vẫn cần persistent publisher + confirms/returns, consumer ACK sau database commit, transactional inbox/outbox, stable operation ID, idempotency, deadline và reconciliation. Kết hợp các lớp này với thử nghiệm failover/topology trên cluster lab sẽ giúp hệ thống RabbitMQ/Java/Spring AMQP **giữ được thông điệp quan trọng, cô lập poison messages và phục hồi có kiểm soát**.
