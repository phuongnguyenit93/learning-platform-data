# Gọi dịch vụ ngoài và giới hạn của giao dịch cơ sở dữ liệu cục bộ

> **Chương:** Nhất quán nghiệp vụ  
> **Bài học:** Gọi dịch vụ ngoài và giới hạn của giao dịch cơ sở dữ liệu cục bộ  
> **Module:** `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` — xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, hiểu exchange, queue, binding, routing và cơ chế gửi nhận qua Java hoặc Spring AMQP; thực hành publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Bài toán và mục tiêu

Giả sử hệ thống nhận message `shipment.requested` từ RabbitMQ. Consumer cần lưu yêu cầu giao hàng vào PostgreSQL rồi gọi HTTP API của đối tác vận chuyển để tạo vận đơn. Cả hai bước đều có thể thành công hoặc thất bại **độc lập**. Nếu đối tác đã tạo vận đơn nhưng TCP connection bị ngắt trước khi client nhận HTTP response, ứng dụng có thể lầm tưởng thất bại và tạo thêm một vận đơn trong lần retry tiếp theo.

Câu hỏi trọng tâm: **Một transaction cơ sở dữ liệu cục bộ có thể bảo đảm nguyên tử cho cả RabbitMQ delivery, bản ghi PostgreSQL và lời gọi HTTP ngoài hệ thống không?** Câu trả lời thông thường là **không**. Cần thiết kế ranh giới giao dịch, trạng thái bền vững và chiến lược đối soát thay vì giả định ba thành phần cùng COMMIT.

Sau bài học, người học có thể:

1. Giải thích phạm vi **ACID transaction cục bộ** và vì sao `@Transactional`/JDBC COMMIT **không rollback được HTTP API bên ngoài**.
2. Phân biệt **publisher confirm**, **consumer ACK**, **database COMMIT**, **HTTP acknowledgement** và **side effect thực tế** của đối tác.
3. Liệt kê các cửa sổ lỗi khi gọi external API **trước**, **trong**, hoặc **sau** transaction database; nhận biết đặc biệt trường hợp **remote effect thành công nhưng response thất lạc**.
4. So sánh các thiết kế synchronous call, ACK trước/sau network, **transactional inbox + outbox**, durable handoff và saga/compensation.
5. Thiết kế schema inbox/outbox dùng unique event ID và **operation ID/idempotency key ổn định**, ghi trong cùng transaction với state nghiệp vụ.
6. Tổ chức dispatcher tách transaction claim khỏi HTTP call, dùng lease/recovery, retry có budget/backoff và trạng thái **UNKNOWN/RECONCILE**.
7. Phân loại các HTTP status `200/201/202/400/401/403/404/409/408/429/5xx` theo **contract API cụ thể**, không suy đoán outcome từ status đơn lẻ.
8. Kết hợp **RabbitMQ manual ACK sau durable handoff**, publisher confirms, dedupe/unique constraints và quarantine/DLX hợp lý.
9. Thực hành **Java 17, RabbitMQ Java Client, H2 file database và HTTP mock**: tạo local intent, mô phỏng remote commit nhưng mất response, sau đó tra trạng thái và hoàn tất mà không tạo side effect trùng.
10. Áp dụng mô hình với **Spring AMQP** và `@Transactional`, theo dõi hai backlog, triển khai runbook xử lý unknown outcome và giới hạn khi dùng saga.

**Nghiệm thu thực hành:** Sau khi consumer commit **inbox + local request + outbox** và ACK RabbitMQ, dispatcher có thể chạy ở một process khác; mock provider cố ý lưu operation thành công rồi cắt response HTTP. Outbox phải chuyển sang **RECONCILE**, không thành “FAILED chắc chắn”; chạy status query xác nhận remote effect tồn tại và chuyển thành **DONE**. Provider chỉ tạo **một operation** dù lời gọi bị thử lại với cùng idempotency key.

> **Thông điệp quan trọng:** **Transaction cục bộ chỉ bao phủ tài nguyên tham gia transaction đó.** RabbitMQ ACK và HTTP side effect không tự nằm trong PostgreSQL/JPA transaction. Để bảo đảm không mất ý định xử lý, hãy **COMMIT durable intent rồi ACK**, sau đó gọi dịch vụ ngoài bằng **stable idempotency key + reconciliation**.

## 2. Ba hệ thống, ba điểm xác nhận khác nhau

```mermaid
flowchart LR
    P["Publisher"] -->|"basic.publish"| Q[("RabbitMQ work queue")]
    Q -->|"basic.deliver"| C["Consumer"]
    C -->|"BEGIN/COMMIT"| DB[("Local database")]
    C -->|"HTTP POST"| EXT["External provider"]
    C -.->|"basicAck"| Q
    EXT -->|"HTTP response hoặc timeout"| C
```

| Tín hiệu | Nó nói lên điều gì? | Nó **không** nói lên điều gì? |
|---|---|---|
| **Publisher confirm ACK** | Broker xác nhận lần publish theo queue/routing semantics. | Consumer đã nhận, DB đã commit hoặc external API đã thực hiện. |
| **RabbitMQ delivery** | Broker gửi payload tới consumer. | Business effect đã hoàn tất hoặc đây là delivery duy nhất. |
| **Database COMMIT** | Những thay đổi thuộc **transaction local** đã commit. | Broker đã nhận consumer ACK hoặc external API đã COMMIT. |
| **Consumer `basicAck`** | Ứng dụng yêu cầu broker settle delivery. | External API đã trả kết quả terminal nếu ứng dụng chỉ ACK sau handoff. |
| **HTTP 200/201** | Provider đã trả response thành công theo contract. | Mọi workflow downstream của provider chắc chắn hoàn tất nếu response chỉ là acceptance. |
| **HTTP 202** | Request được nhận cho xử lý bất đồng bộ. | Side effect đã hoàn thành; có thể cần polling/webhook. |
| **HTTP timeout / connection reset** | Caller **không nhận được** response xác nhận. | Provider chưa nhận request hoặc side effect chắc chắn thất bại. |
| **HTTP 409** | Có xung đột theo quy tắc provider. | Không thể tự suy là “thành công duplicate”; cần đối chiếu identity và provider contract. |

### 2.1 Phạm vi ACID của PostgreSQL/JPA

```text
BEGIN TRANSACTION
    INSERT local_request(...)
    INSERT outbox(...)
    UPDATE local_business_state(...)
COMMIT
```

Ba lệnh SQL này **có thể atomic với nhau** nếu cùng database/transaction manager. Nhưng:

```text
BEGIN TRANSACTION
    INSERT local_request(...)
    HTTP POST https://partner.example/shipments
COMMIT
```

HTTP POST **không** trở thành một lệnh SQL transactional chỉ vì nằm giữa `BEGIN` và `COMMIT`. Nếu HTTP POST thành công rồi local COMMIT thất bại, đối tác **không biết** local transaction đã rollback; vận đơn vẫn có thể tồn tại.

### 2.2 RabbitMQ cũng không là participant mặc định của transaction DB

Spring `@Transactional` chỉ quản lý các tài nguyên được transaction manager enlist; bản thân RabbitMQ `basicAck`/`basicPublish` thường không tham gia JDBC transaction. Ngay cả khi một stack hỗ trợ transaction/channels đặc thù, không được giả định sẽ có **atomic distributed commit** với HTTP API.

Do đó câu hỏi thiết kế không phải “làm sao bật annotation để cả ba cùng rollback?” mà là:

- **Đâu là trạng thái bền vững tối thiểu** chứng minh nhiệm vụ đã được nhận và sẽ tiếp tục?
- **Bước nào cho phép ACK RabbitMQ** mà không bỏ mất nhiệm vụ?
- **Làm sao thử lại external call** khi không biết outcome mà không tạo effect trùng?
- **Ai giám sát và reconcile** khi dịch vụ ngoài không phản hồi hoặc workflow dở dang?

## 3. Các cửa sổ lỗi khi gọi dịch vụ ngoài

### 3.1 Gọi external trước khi local COMMIT

```mermaid
sequenceDiagram
    participant C as Consumer
    participant DB as Local DB
    participant API as Partner API
    C->>DB: BEGIN
    C->>DB: INSERT request (chưa commit)
    C->>API: POST /shipments (operationId=O1)
    API-->>C: 201 Created
    Note over C,DB: Crash hoặc DB ROLLBACK
    Note over API: Vận đơn có thể đã tồn tại
    Note over DB: Không có local record committed
```

**Kết quả:** local transaction rollback nhưng vận đơn vẫn tồn tại. Consumer redeliver không thấy marker, có thể gọi tạo vận đơn lần nữa. Nếu provider không hỗ trợ idempotency, có thể tạo **hai vận đơn**.

### 3.2 Local COMMIT rồi mới gọi external, nhưng chưa có durable intent

```text
DB COMMIT trạng thái ORDER_READY
process CRASH trước HTTP POST
RabbitMQ ACK đã gửi hoặc consumer không còn được redeliver
→ local record nói "ready" nhưng không có ai chắc chắn gọi provider
```

**Kết quả:** mất một phần workflow dù database không bị rollback. Nếu đã ACK RabbitMQ mà không có durable outbox/worker quét trạng thái, nhiệm vụ external có thể **bị quên**.

### 3.3 HTTP đã thực hiện, response bị mất

```mermaid
sequenceDiagram
    participant D as Dispatcher
    participant P as Provider
    D->>P: POST operationId=O1, Idempotency-Key=O1
    P->>P: COMMIT external effect (shipment created)
    Note over P,D: Network drop trước HTTP response
    D--xP: Timeout / IOException / connection reset
    Note over D: Outcome = UNKNOWN, không phải FAILED chắc chắn
    D->>P: GET /operations/O1
    P-->>D: 200, status=SUCCEEDED
    Note over D: Mark local outbox DONE
```

**Kết quả:** nếu caller retry bằng **operation ID mới**, provider có thể tạo thêm một effect. Nếu retry bằng cùng key theo hợp đồng idempotency, hoặc query status trước khi resend, có thể tránh duplicate.

### 3.4 DB COMMIT rồi consumer ACK thất lạc

```text
Consumer:
  BEGIN
  INSERT consumer_inbox(eventId=E1)
  INSERT external_outbox(operationId=O1, PENDING)
  COMMIT
  basicAck(deliveryTag)
  connection lost → ACK có thể chưa tới RabbitMQ

RabbitMQ:
  redeliver E1

Consumer:
  INSERT inbox E1 → duplicate
  Verify payload hash + outbox intent
  COMMIT no-op
  ACK delivery mới
```

**Kết quả:** hai deliveries, nhưng chỉ **một local intent O1**. Đây là một thiết kế **effectively-once cho durable handoff trong database**, không đồng nghĩa external side effect đúng một lần trên toàn hệ thống.

### 3.5 Bảng failure windows

| Thời điểm lỗi | Local database | External provider | Broker | Cách phục hồi |
|---|---|---|---|---|
| Crash trước local COMMIT | Inbox/outbox rollback | Chưa gọi provider trong thiết kế tốt | Redelivery | Thử lại local transaction. |
| Crash **sau COMMIT, trước ACK** | Intent đã bền vững | Chưa cần gọi | Có thể redelivery | Inbox dedupe, ACK; dispatcher vẫn xử lý outbox. |
| Crash **sau ACK, trước dispatcher chạy** | Outbox PENDING | Chưa gọi | Message đã settle | Dispatcher quét PENDING và tiếp tục. |
| Crash lúc outbox claim | IN_FLIGHT với lease | Có thể chưa gọi | Không liên quan RabbitMQ delivery | Lease timeout → RECONCILE hoặc retry an toàn. |
| Remote effect commit nhưng response lost | Outbox chưa DONE | **Đã thực hiện** | Consumer đã ACK handoff | Query provider bằng O1; nếu confirmed, mark DONE. |
| Provider báo HTTP 202 | Outbox RECONCILE/PENDING | **Đang xử lý** | Consumer đã ACK | Poll/webhook; chỉ DONE khi terminal success. |
| Provider từ chối invalid request | Outbox NEEDS_REVIEW | Không thực hiện theo contract | Consumer đã ACK handoff | Sửa payload, audit và phê duyệt redrive. |
| Dispatcher mark DONE bị lỗi DB | Outbox chưa DONE | Có thể đã thực hiện | Consumer đã ACK | Reconcile/retry bằng cùng O1. |
| Provider không hỗ trợ idempotency/status | Outbox UNKNOWN | Không thể biết chắc | Consumer đã ACK handoff | Manual review/saga; không hứa exactly-once. |
| Outbox tồn tại nhưng dispatcher bị dừng | Outbox PENDING tăng | Chưa gọi hoặc chưa hoàn tất | Broker queue Ready có thể 0 | Monitor outbox oldest age; khôi phục worker. |

**Điểm then chốt:** đừng nhìn RabbitMQ Ready=0 rồi kết luận toàn bộ vận đơn đã tạo xong. Hệ thống có thể đã **ACK sau durable handoff**, trong khi outbox còn PENDING/RECONCILE nhiều giờ.

## 4. Những thiết kế tưởng đúng nhưng vẫn có lỗ hổng

### 4.1 ACK ngay sau khi nhận delivery

```java
channel.basicAck(tag, false);
partnerApi.createShipment(request); // crash = mất việc
```

**Sai cho nhiệm vụ quan trọng:** ACK khiến broker không còn trách nhiệm redeliver; nếu process crash sau ACK trước HTTP hoặc local persistence, có thể bỏ sót nhiệm vụ.

### 4.2 Gọi HTTP trước, rồi mới ACK

```java
partnerApi.createShipment(request);
channel.basicAck(tag, false);
```

**Có thể tạo duplicate:** nếu partner đã thực hiện nhưng reply/ACK thất lạc, broker redeliver và consumer gọi lại. Không có stable idempotency key/reconciliation, at-least-once delivery biến thành at-least-once **side effect**, có thể không chấp nhận được với payment/shipping/email.

### 4.3 Đặt HTTP bên trong `@Transactional`

```java
@Transactional
public void handle(Event event) {
    repository.save(event.toEntity());
    partnerClient.createShipment(event); // Không rollback được API!
}
```

**Sai kỳ vọng atomicity:** transaction database có thể rollback, remote shipment vẫn tồn tại. Ngoài ra transaction mở trong lúc chờ HTTP giữ DB connection/locks, dễ gây timeout, deadlock, connection-pool exhaustion và cascading failure.

### 4.4 Local COMMIT xong, không lưu nhiệm vụ external

```java
repository.commitOrder();
channel.basicAck(tag, false);
partnerApi.createShipment(event);
```

**Sai durability:** crash giữa ACK và HTTP làm lời gọi mất khỏi pipeline, trừ khi có **durable scheduler/outbox** độc lập tìm thấy và tiếp tục.

### 4.5 Retry toàn bộ handler không xét duplicate

```text
POST /charge → request timeout
retry entire handler với NEW operationId
POST /charge → provider thực hiện lần hai
```

**Sai idempotency:** timeout nghĩa kết quả **không biết**, không phải chắc chắn chưa charge. Stable key và API status query/saga rất quan trọng; dedupe mỗi event trong local DB **không ngăn** dispatcher gọi external API hai lần với key khác.

## 5. So sánh phương án theo yêu cầu nghiệp vụ

| Mô hình | Khi có thể phù hợp | Rủi ro/điều kiện bắt buộc |
|---|---|---|
| **Synchronous HTTP + ACK sau confirmed remote success** | Demo đơn giản, side effect idempotent, latency thấp, không cần hàng đợi riêng; có cơ chế durable retry đầy đủ. | Handler giữ delivery Unacked lâu; HTTP unknown/crash vẫn tạo lặp. Không dùng cho external không idempotent. |
| **Local DB COMMIT + HTTP rồi ACK** | Chỉ khi local state và provider hợp đồng retry/reconcile được quản lý, có recovery toàn bộ workflow. | Crash sau COMMIT/HTTP trước ACK, broker redelivery; không được xem mỗi delivery là operation mới. |
| **Inbox + outbox + ACK sau local COMMIT** | **Khuyến nghị** cho event-driven workflow cần durability, retry độc lập và chịu outage provider. | Dispatcher/monitoring/cleanup cần vận hành; ACK chỉ đánh dấu **đã bàn giao bền vững**, chưa phải external complete. |
| **Saga orchestration/choreography** | Nhiều dịch vụ và business steps, có các hành động bù/từ chối. | Compensation không atomic rollback; có các bước không đảo ngược. |
| **Distributed transaction/2PC** | Chỉ khi mọi tài nguyên hỗ trợ giao thức phối hợp và tổ chức chấp nhận trade-offs. | HTTP API/RabbitMQ thông thường không cùng participate; locks/coordinator failures/tính khả dụng cao. |
| **Fire-and-forget HTTP** | Telemetry mất được, yêu cầu không quan trọng. | Không đủ cho payment, shipping, inventory, compliance. |

**Quy tắc chọn:** bắt đầu từ **business invariant và failure budget**, không từ annotation. Nếu yêu cầu “không được mất vận đơn” và “không được tạo hai vận đơn”, thiết kế phải có **durable intent**, **idempotency key**, **status query hoặc reconciliation** và cảnh báo khi không thể xác định outcome.

## 6. Transactional inbox + outbox: ranh giới COMMIT đúng

```mermaid
flowchart LR
    Q[("RabbitMQ shipment.requested")] --> C["Consumer"]
    C --> T[("One local DB transaction\ninbox + order_state + outbox intent")]
    T -->|"COMMIT"| A["ACK RabbitMQ"]
    T -->|"durable PENDING"| D["Outbox dispatcher"]
    D -->|"POST idempotency key O1"| P["Shipping provider"]
    P -->|"Confirmed/queried terminal result"| D
    D -->|"Mark DONE"| T
```

### 6.1 Vai trò từng bảng

- **Consumer inbox:** unique `(handler_name,event_id)`, ngăn ứng dụng xử lý hai lần cùng logical event inbound.
- **Local business state:** một yêu cầu giao hàng tại local DB, trạng thái ban đầu `PENDING_EXTERNAL` — **không** nói shipment đã được tạo.
- **External outbox:** một ý định gọi provider mang `operation_id` và payload đã validate, trạng thái `PENDING`; dispatcher có thể tìm thấy sau restart.
- **Provider operation:** bản ghi hoặc kết quả ở hệ thống ngoài, dedupe theo **operationId** khi provider hỗ trợ.
- **Monitoring/audit:** giải thích event nào còn PENDING/RECONCILE/NEEDS_REVIEW, ai quyết định retry/compensate.

### 6.2 Transaction local cần bao cả ba writes

```text
BEGIN (local DB)
  INSERT consumer_inbox(handler,E1,payload_hash)
      ON CONFLICT DO NOTHING
  IF new event:
      INSERT shipping_requests(event_id=E1,...,status=PENDING_EXTERNAL)
      INSERT external_outbox(operation_id=O1,event_id=E1,...,status=PENDING)
  ELSE:
      VERIFY payload hash / expected intent
COMMIT

basicAck(RabbitMQ deliveryTag)  // SAU COMMIT
```

Nếu transaction rollback, **không giữ** inbox marker đơn lẻ và không ACK như đã hoàn thành. Nếu COMMIT thành công nhưng ACK chưa tới RabbitMQ, unique inbox ngăn insert thêm một outbox intent mới.

### 6.3 ACK ở thời điểm durable handoff, không phải remote completion

Khi workflow được thiết kế asynchronous, **consumer có thể ACK sau khi commit outbox** dù đối tác chưa gọi xong. Nhưng API/UI và business process phải phân biệt:

- **RECEIVED / PENDING_EXTERNAL:** hệ thống đã nhận và lưu công việc bền vững.
- **EXTERNAL_IN_PROGRESS / RECONCILE:** đang xử lý hoặc chưa rõ kết quả.
- **COMPLETED:** provider đã xác nhận terminal success và local state được cập nhật.
- **NEEDS_REVIEW / FAILED_TERMINAL:** không thể tự hoàn tất, cần can thiệp hoặc bù.

**Không** đánh dấu order `SHIPPED` chỉ vì consumer RabbitMQ đã ACK. Đây là lỗi ngữ nghĩa nghiệp vụ, dù tầng transport có thể không làm mất event.

### 6.4 Một local transaction không làm provider side effect đúng một lần

Cùng operation O1 có thể được POST hai lần khi worker crash hoặc confirm mất. Outbox đảm bảo **ý định không mất**, không tự đảm bảo remote effect đúng một lần. Cần **provider-managed idempotency**, dedupe ở phía đối tác, status query và guardrails cho loại nghiệp vụ cụ thể.

## 7. Thiết kế schema và ràng buộc dữ liệu

Ví dụ dùng SQL tương thích PostgreSQL; lab Java phía dưới sử dụng **H2 với SQL gần tương đương**, hai hệ thống là hai database/process độc lập.

### 7.1 Consumer inbox

```sql
CREATE TABLE consumer_inbox (
    handler_name    varchar(100) NOT NULL,
    event_id        varchar(128) NOT NULL,
    body_sha256     char(64) NOT NULL,
    processed_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (handler_name, event_id)
);
```

Unique key theo handler scope: cùng event E1 được nhiều subscribers hợp lệ xử lý riêng, nhưng **một handler** không ghi hai lần. Nếu event IDs unique chỉ trong tenant, cần thêm trusted tenant scope vào khóa, không tin tenant ID không được xác thực từ payload.

### 7.2 Local shipping request và outbox

```sql
CREATE TABLE shipping_requests (
    event_id         varchar(128) PRIMARY KEY,
    order_id         varchar(128) NOT NULL,
    status           varchar(32) NOT NULL DEFAULT 'PENDING_EXTERNAL',
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN (
      'PENDING_EXTERNAL', 'EXTERNAL_IN_PROGRESS',
      'COMPLETED', 'NEEDS_REVIEW'
    ))
);

CREATE TABLE external_outbox (
    operation_id     varchar(128) PRIMARY KEY,
    event_id         varchar(128) NOT NULL UNIQUE,
    body_sha256      char(64) NOT NULL,
    request_json     jsonb NOT NULL,
    status           varchar(24) NOT NULL DEFAULT 'PENDING',
    attempt_count    integer NOT NULL DEFAULT 0,
    next_attempt_at  timestamptz NOT NULL DEFAULT now(),
    lease_until      timestamptz,
    last_error_code  varchar(64),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    CHECK (status IN (
      'PENDING', 'IN_FLIGHT', 'RECONCILE', 'DONE', 'NEEDS_REVIEW'
    ))
);

CREATE INDEX idx_external_outbox_due
    ON external_outbox(status, next_attempt_at);
```

**Không dùng event ID vừa làm route vừa làm log secret:** operation ID phải an toàn, không chứa PII/password/token. `request_json` có thể chứa dữ liệu nhạy cảm, nên có encryption/retention/RBAC phù hợp.

### 7.3 Khóa ứng dụng và payload fingerprint

Giả sử mỗi logical event E1 luôn cần tạo đúng **một** external shipment, có thể định nghĩa:

```text
eventId      = evt-shipment-1001
operationId  = ship-evt-shipment-1001
handlerName  = shipment-external-handoff-v1
```

**Ràng buộc:** `operationId` không đổi qua broker redelivery, worker restart hay HTTP retry. Nếu cùng operation ID xuất hiện với body khác, **không** cho provider thực hiện như cùng yêu cầu: báo `IDEMPOTENCY_KEY_PAYLOAD_MISMATCH` và phân loại incident.

`SHA-256(raw body)` là fingerprint đơn giản; JSON khác whitespace/key order có thể khác digest dù ý nghĩa giống nhau. Production có thể canonicalize schema, sử dụng business fields bất biến và cùng version trước khi so sánh, nhưng **không** âm thầm cho cùng ID mang hai ý nghĩa nghiệp vụ khác nhau.

### 7.4 Trạng thái outbox không được tùy tiện nhảy

```mermaid
stateDiagram-v2
    [*] --> PENDING : Commit local intent
    PENDING --> IN_FLIGHT : Dispatcher claim
    IN_FLIGHT --> DONE : Confirmed terminal success
    IN_FLIGHT --> RECONCILE : Timeout / HTTP 202 / unknown
    IN_FLIGHT --> PENDING : Transient failure + backoff
    IN_FLIGHT --> NEEDS_REVIEW : Permanent/config/invalid
    IN_FLIGHT --> RECONCILE : Lease expired
    RECONCILE --> DONE : Status query confirms success
    RECONCILE --> PENDING : Provider confirms not found and safe to retry
    RECONCILE --> NEEDS_REVIEW : Ambiguous or budget exhausted
    NEEDS_REVIEW --> PENDING : Operator approved repair
    DONE --> [*]
```

`IN_FLIGHT` là một **lease có thời hạn**, không là bảo đảm worker vẫn sống. Nếu lease quá hạn, đừng tự suy “HTTP chưa gửi”: worker có thể đã gửi và process chết sau provider commit. **Phục hồi vào RECONCILE trước khi POST lại** là lựa chọn an toàn hơn khi provider có endpoint trạng thái.

## 8. HTTP outcome: thành công, thất bại hay chưa xác định?

| HTTP/client outcome | Phân loại tham khảo | Hành động |
|---|---|---|
| `200 OK` / `201 Created` | Thành công **nếu provider contract nói terminal success**. | Verify operation ID/result, mark DONE + cập nhật business state trong local DB transaction. |
| `202 Accepted` | **Asynchronous/nonterminal** trừ khi contract khác. | Giữ RECONCILE/PENDING, poll status hoặc chờ webhook, không đánh dấu đã hoàn tất. |
| `400 Bad Request` / `422 Unprocessable Entity` | Thường permanent validation error. | NEEDS_REVIEW/quarantine, sửa payload/schema, tránh retry nguyên xi. |
| `401 Unauthorized` / `403 Forbidden` | Authentication/authorization/configuration. | Alert/secret rotation/quyền; có thể recover sau fix, không retry nóng. |
| `404 Not Found` khi **GET status** | Có thể chưa có operation, nhưng cũng có thể eventual consistency. | Chỉ resend nếu contract cho phép và idempotency key còn hiệu lực; nếu không, RECONCILE. |
| `404` khi **POST** | Endpoint/route sai hoặc domain resource thiếu. | Phân loại theo API contract, thường cần fix hơn là retry tức thì. |
| `409 Conflict` | Key đã dùng hoặc business conflict; nghĩa khác nhau theo provider. | Query original operation, verify payload/key/status; không tự chuyển DONE. |
| `408 Request Timeout` / `429 Too Many Requests` | Có thể retryable nhưng **outcome POST có thể chưa biết**. | Honor Retry-After, query status trước khi retry nếu có side effect. |
| `500–599` | Server lỗi; **effect có thể đã commit trước khi server trả 500**. | RECONCILE/status query/idempotent retry theo contract. |
| TCP reset / TLS error / IOException / client timeout | **UNKNOWN** nếu request có thể đã tới provider. | RECONCILE; không kết luận “failed/no effect”; không tạo operation ID mới. |
| DNS failure trước khi kết nối | Có thể không được gửi tới provider, nhưng cần phân loại có căn cứ. | Backoff, telemetry; giữ durable intent. |
| Client cancellation/interruption | Outcome có thể UNKNOWN nếu request đã phát. | Reconcile và tránh đánh dấu DONE/FAILED sai. |

### 8.1 Đừng chỉ dựa vào HTTP status code

Một provider có thể trả `200` với body `{"status":"PROCESSING"}`, hoặc `409` cho cùng idempotency key và trả original result. Cần đọc **provider-specific response contract, state machine, idempotency guarantees, TTL và consistency model**. Bảng trên là khung phân loại, không phải đặc tả dùng chung bắt buộc cho mọi API.

### 8.2 Quy tắc retry và idempotency key

Nếu dùng exponential backoff có jitter:

\[
d_n=\min(d_{\max}, d_0\cdot2^{n-1}) + \operatorname{jitter}
\]

Đặt hard limit theo **attempt count + wall-clock deadline + business SLA**. `Retry-After` có thể điều chỉnh next attempt. Khi outcome của request side-effecting không rõ, **ưu tiên GET operation status** thay vì POST lại; nếu POST lại thì **giữ nguyên idempotency key** theo hợp đồng provider.

Không giả định provider lưu idempotency key vô hạn. Nếu TTL của key là 24 giờ nhưng outbox replay sau 30 ngày, một retry có thể trở thành operation mới; **chặn automatic retry khi ngoài key validity window**, chuyển NEEDS_REVIEW/reconciliation.

### 8.3 Sự khác nhau giữa “request đã đến” và “side effect đã commit”

Mất TCP response không cho biết request dừng ở đâu:

```text
A. Client chưa gửi byte nào → provider chưa nhận
B. Provider nhận request, validation fail → không có effect
C. Provider bắt đầu xử lý, đang pending
D. Provider COMMIT effect, response thất lạc
E. Provider COMMIT effect, trả 202/pending cho workflow tiếp
```

**Chỉ đối soát bằng contract/provider state** mới cho phép quyết định DONE/resend/manual review an toàn. Không có bằng chứng, trạng thái trung thực là **UNKNOWN**, không phải FAILED.

## 9. Outbox dispatcher: claim, lease, network call và finalize

### 9.1 Vì sao cần tách ba giai đoạn?

Một dispatcher tốt thường chia thành:

1. **Claim nhanh trong DB transaction:** chọn một operation `PENDING` đến hạn, đánh dấu `IN_FLIGHT`, ghi lease/attempt count rồi COMMIT.
2. **Gọi mạng ngoài transaction:** POST hoặc GET status với timeout và stable operation ID.
3. **Finalize trong transaction mới:** ghi DONE/RECONCILE/PENDING/NEEDS_REVIEW, cập nhật local business state, giải phóng lease.

```mermaid
sequenceDiagram
    participant W as Outbox Worker
    participant DB as Local DB
    participant API as External Provider
    W->>DB: BEGIN, claim PENDING O1, lease 30s
    DB-->>W: COMMIT (no DB locks retained)
    W->>API: POST /operations Idempotency-Key=O1
    API-->>W: 201 or timeout/unknown
    W->>DB: BEGIN, update DONE or RECONCILE
    DB-->>W: COMMIT
```

**Không** thực hiện `HTTP POST` giữa `SELECT ... FOR UPDATE` và `COMMIT`. Nếu provider treo 30 giây, DB locks/transactions/connection pool sẽ bị giữ vô ích, làm broker consumer và dispatcher khác kẹt dây chuyền.

### 9.2 Chọn operation đến hạn với nhiều workers

PostgreSQL thường dùng claim transaction với `FOR UPDATE SKIP LOCKED`:

```sql
BEGIN;

SELECT operation_id, request_json, attempt_count
FROM external_outbox
WHERE status IN ('PENDING', 'RECONCILE')
  AND next_attempt_at <= now()
ORDER BY next_attempt_at, updated_at
FOR UPDATE SKIP LOCKED
LIMIT 1;

-- Với operation lấy được:
UPDATE external_outbox
SET status = 'IN_FLIGHT',
    attempt_count = attempt_count + 1,
    lease_until = now() + interval '30 seconds',
    updated_at = now()
WHERE operation_id = :operationId;

COMMIT;

-- Sau COMMIT mới POST/GET HTTP.
```

`SKIP LOCKED` giúp nhiều workers không cùng chờ một row đang claim, nhưng **không thay thế** idempotency ở provider: worker A có thể chết sau POST thành công nhưng trước khi ghi DONE, worker B phải xử lý operation đó lại.

**Lưu ý:** `SELECT FOR UPDATE SKIP LOCKED` là syntax PostgreSQL; code lab H2 dưới dùng một claim bằng conditional UPDATE và chạy tuần tự, không giả định mọi database có cùng locking behavior.

### 9.3 Lease bị hết hạn không chứng minh API chưa được gọi

```sql
-- Ví dụ PostgreSQL: chuyển claim mồ côi sang đối soát,
-- KHÔNG giả định "cứ PENDING thì POST lại".
UPDATE external_outbox
SET status = 'RECONCILE',
    lease_until = NULL,
    next_attempt_at = now(),
    last_error_code = 'LEASE_EXPIRED',
    updated_at = now()
WHERE status = 'IN_FLIGHT'
  AND lease_until < now();
```

Nếu worker crash sau khi provider COMMIT, trạng thái outbox vẫn `IN_FLIGHT`; quá lease phải hỏi provider về O1 trước khi tự POST lại. Khi GET trả `404`, contract API phải quy định liệu kết quả **read-after-write** có nhất quán và có thể kết luận “chưa từng thực hiện” hay không.

### 9.4 Cần tránh old worker finalize sau khi lease hết

Trong hệ thống nhiều dispatchers, worker A có thể bị chậm, lease hết, worker B reclaim O1, rồi A quay lại ghi DONE/PENDING theo kết quả lỗi cũ. Để bảo vệ state machine:

- Gán **`lease_token`/`claim_version`** tăng mỗi lần claim.
- Finalize bằng `UPDATE ... WHERE operation_id=? AND status='IN_FLIGHT' AND claim_version=?`.
- Nếu update=0, **không ghi đè** state của worker mới; báo metric stale claim.
- Thiết lập lease dài hơn expected request timeout, có heartbeat hoặc bounded HTTP deadline.
- Luôn dùng provider idempotency dù lease/fencing đã đúng — vì fencing DB chỉ bảo vệ local state, **không bảo vệ remote effects**.

Ví dụ:

```sql
UPDATE external_outbox
SET status='DONE',
    lease_until=NULL,
    updated_at=now()
WHERE operation_id = :operationId
  AND status = 'IN_FLIGHT'
  AND claim_version = :myClaimVersion;
```

Đây là **mở rộng production**; schema mẫu ở mục 7 chưa khai báo `claim_version`. Nếu áp dụng, thêm cột `claim_version bigint NOT NULL DEFAULT 0` và tăng trong claim transaction. Lab đơn giản ở dưới chạy **một dispatcher command tại một thời điểm**; không dùng nó để chứng minh safe multi-worker fencing.

### 9.5 Retry budget và queue pressure

- Giới hạn số attempts, thời gian tối đa và chi phí external calls.
- Thêm jitter vào backoff; `Retry-After` khi provider rate-limit.
- Nếu provider outage kéo dài, **circuit breaker** hoặc pause dispatcher để tránh hàng nghìn POST đồng thời.
- Không làm `Thread.sleep` hàng phút trong RabbitMQ consumer: consumer chỉ nên commit durable handoff rồi ACK; dispatcher xử lý lịch sau.
- Có alert cho **oldest PENDING**, **RECONCILE age**, `NEEDS_REVIEW` count, provider idempotency-key TTL.
- Nếu backlog quá lớn, giới hạn concurrency theo tenant/provider và phục hồi từ từ để không gây retry storm.

## 10. Idempotency bên provider: hợp đồng và giới hạn

### 10.1 Hợp đồng lý tưởng

```http
POST /operations HTTP/1.1
Content-Type: application/json
Idempotency-Key: ship-evt-shipment-1001

{"operationId":"ship-evt-shipment-1001","orderId":"order-1001"}
```

Provider nên:

1. Lưu **operation ID** trong hệ thống bền vững với **unique constraint**.
2. Nếu key lần đầu: tạo effect, ghi result và status.
3. Nếu key lặp với **cùng payload hợp lệ**: trả original operation/result (hoặc status để caller query).
4. Nếu key lặp với **payload khác**: báo conflict `409`/domain-specific error.
5. Có endpoint `GET /operations/{operationId}` hoặc cơ chế query/reconciliation.
6. Công bố **retention TTL** của idempotency key, eventual consistency và trạng thái nonterminal/terminal.
7. Bảo đảm status phản ánh effect đã durable, không chỉ HTTP worker nhận request.

**Không phải provider nào cũng hỗ trợ tất cả.** Email có thể không có status query đáng tin, thanh toán có idempotency nhưng thời gian giữ key hạn chế, hoặc API logistics trả 202 rồi xử lý sau. Tài liệu contract cụ thể quyết định chiến lược an toàn.

### 10.2 Idempotency key cần gắn với **operation nghiệp vụ**

Một đơn hàng có thể có nhiều tác vụ khác nhau:

```text
order-1001:
  ship-order-1001-fulfillment-v1
  notify-order-1001-fulfillment-v1
  invoice-order-1001-fulfillment-v1
```

Không dùng một key duy nhất `order-1001` cho **mọi loại** HTTP operation, vì có thể khiến provider coi email/ship/invoice là cùng một việc. Ngược lại không tạo UUID mới cho mỗi retry của cùng **shipment create**.

Trong lab, mapping đơn giản là một incoming event → một shipment operation; production cần scope bằng action/partner/tenant/version của logical operation.

### 10.3 Không thể thay bằng unique key ở local DB

Local inbox unique `(handler,eventId)` ngăn consumer tạo **hai outbox intents** cho cùng event, nhưng dispatcher vẫn có thể gửi **hai HTTP POST** cho một intent (crash sau send, before DONE). Chỉ provider dedupe/status contract hoặc workflow reconcile mới có thể giới hạn external duplicate.

### 10.4 Provider không có idempotency

Nếu API không hỗ trợ idempotency key và cũng không thể query theo business reference:

- **Không** thể chứng minh “HTTP POST timeout chắc chắn không tạo effect”.
- Cân nhắc **manual reconciliation** theo hóa đơn/vận đơn, provider portal/settlement reports, call-backs hoặc business reference nếu được phép.
- Dùng **saga và compensation** cho effects có thể bù, ví dụ yêu cầu hủy vận đơn (cũng có thể fail).
- Nếu side effect **không thể đảo ngược** (email, SMS, tiền đã chuyển), phải chấp nhận giới hạn hoặc thay đối tác/API; không quảng cáo exactly-once.

## 11. Saga và compensation không phải rollback ACID

### 11.1 Workflow nhiều bước

Ví dụ nhận đơn hàng:

```mermaid
flowchart LR
    A["Order accepted"] --> B["Reserve inventory"]
    B --> C["Charge payment"]
    C --> D["Create shipment"]
    D --> E["Confirm order"]
    D -->|"Shipment fails"| X["Compensate charge\nrefund/release reservation"]
    C -->|"Payment fails"| Y["Release inventory"]
```

Saga phối hợp **các transactions cục bộ** và **compensating actions** theo business semantics. Refund không xóa lịch sử charge, hủy vận đơn không đảm bảo đối tác chưa giao hàng, và gửi email thông báo không thể “thu hồi” từ hộp thư người nhận.

### 11.2 Lựa chọn orchestration/choreography

| Lựa chọn | Ưu điểm | Rủi ro |
|---|---|---|
| **Saga orchestrator** | Nhìn rõ state machine, retry/compensation status, một nơi điều phối. | Coordinator phải durable/HA, không trở thành single point of failure. |
| **Choreography qua events** | Các services loose coupling, không có coordinator trung tâm. | Khó quan sát vòng sự kiện, duplicate/ordering và vòng bù. |
| **Temporal/workflow engine** (nếu tổ chức dùng) | Durable workflow execution, timers, retries, visibility. | Không tự atomic với remote; vẫn cần idempotency và đúng activity boundaries. |
| **Manual review workflow** | Phù hợp tác vụ ít, có rủi ro cao hoặc provider không hỗ trợ dedupe. | Latency cao, cần audit và SLA vận hành. |

Không coi `compensate()` là thao tác đảo ngược hoàn hảo. Phải lưu **trạng thái bồi hoàn đang chạy, thành công, thất bại và cần can thiệp**, và các compensation calls cũng phải idempotent.

### 11.3 Phân biệt `UNKNOWN` với `FAILED` trong saga

Nếu provider trả timeout khi charge, không được tự kích hoạt refund ngay **trước khi biết có charge hay không**. Cũng không nên retry charge với key mới để “chắc ăn”. Saga phải có bước **reconcile provider status**, sau đó mới quyết định proceed/compensate/escalate.

## 12. RabbitMQ ACK, DLX, publisher confirms và retry đúng chỗ

### 12.1 Consumer ACK sau durable handoff

Trong mô hình async:

```java
// Consumer nhận shipment.requested
// service.persistInboxAndOutbox(...) COMMIT thành công:
channel.basicAck(deliveryTag, false);
```

**ACK ở đây có nghĩa:** consumer đã lưu nhiệm vụ bền vững để **outbox dispatcher tiếp tục**, **không** có nghĩa shipment đã tạo. Nếu process crash ngay sau COMMIT trước ACK, redelivery cần dedupe `eventId` rồi ACK mới.

### 12.2 Database lỗi trước COMMIT

Khi local DB unavailable hoặc transaction rollback, không ACK như thành công. Có thể tạm dừng consumer, NACK/requeue có backoff, hoặc dùng delay/retry flow. **`basicNack(tag,false,true)` lặp nóng là anti-pattern**: không tạo độ trễ, có thể chiếm CPU và broker resources.

Nếu SQL COMMIT báo timeout, **outcome có thể UNKNOWN** ngay tại DB local; unique inbox và outbox invariant cho phép redelivery reconcile. Đừng tạo operation ID mới trong lần thử sau.

### 12.3 Payload lỗi vĩnh viễn

Malformed JSON, event ID mismatch hoặc outbox operation collision cần **quarantine** qua DLX với `basicReject(tag,false)` nếu broker topology đúng. Source queue phải có DLX exchange, binding và DLQ được quản lý.

`basicReject(...,false)` không bảo đảm DLQ đã lưu trong mọi trường hợp; classic dead-lettering mặc định thường at-most-once khi DLX/target lỗi. Nếu yêu cầu giữ dữ liệu tối đa, cân nhắc source quorum queue có at-least-once DLX với các điều kiện phù hợp, nhưng vẫn phải monitor và idempotent redrive.

### 12.4 Publisher confirms khác consumer ACK

- **Publisher confirm ACK:** broker xác nhận publish vào queue/route theo cấu hình.
- **Consumer ACK:** consumer cho phép broker settle delivery đã giao.
- **DB COMMIT:** local state durable.
- **Provider success:** external operation terminal theo contract.

Chúng là **bốn boundaries**. Không có một signal đơn lẻ nào chứng minh cả bốn cùng hoàn tất. Đừng lấy publisher confirm ACK của event inbound làm bằng chứng provider vận chuyển đã tạo vận đơn.

### 12.5 Prefetch, unacked và slow HTTP

Nếu consumer gọi HTTP đồng bộ trong listener, một request kéo dài 30 giây giữ delivery Unacked, có thể gây prefetch saturation và consumer acknowledgement timeouts. Với outbox handoff, listener xử lý DB transaction ngắn, ACK sớm hơn theo nghĩa durable intent, tách external HTTP latency khỏi RabbitMQ delivery.

**Không** nên tăng prefetch vô hạn để che giấu network latency; capacity downstream, DB pool và retry cần được giới hạn bằng metrics.

### 12.6 Quorum delivery limit và retry budget

Trên quorum queues, delivery limit có thể dead-letter poison messages sau repeated failures. Từ RabbitMQ 4.0, mặc định delivery limit là 20; phiên bản 4.3 điều chỉnh counting semantics của `basicNack(requeue=true)` so với bản trước. **Đừng dùng broker delivery count thay cho application HTTP retry budget** — dispatcher đã ACK inbound RabbitMQ, nên số lần POST sau đó **không** còn tương ứng với số lần consumer delivery.

### 12.7 Outbox có thể dùng RabbitMQ để dispatch tiếp không?

Có. Có thể đặt:

```text
RabbitMQ inbound event
   → local inbox + outbox COMMIT → ACK inbound
   → outbox worker publish external-work event (publisher confirms)
   → dedicated external-worker consumer
   → HTTP provider + status/reconcile
```

Nhưng đường đi qua một RabbitMQ queue khác **không loại bỏ unknown external outcome**. Cần idempotency ở external-worker/provider và outbox claim/ACK tương ứng. Đừng nhầm “nhiều queues” với distributed atomicity.

## 13. Lab thực hành: RabbitMQ → local DB → HTTP provider độc lập

### 13.1 Tại sao dùng hai databases?

Lab dùng **hai H2 file databases độc lập**:

- `./external-009-local-db`: consumer inbox, shipping requests và external outbox của ứng dụng.
- `./external-009-provider-db`: provider shipments, chỉ HTTP mock server truy cập.

Provider chạy bằng process Java khác; consumer/dispatcher **không mở transaction** trên provider database. Điều này giúp tái hiện chính xác giới hạn **local COMMIT không thể rollback remote commit**.

```mermaid
flowchart LR
    Q[("RabbitMQ\nlab.external.009.work.q")] --> C["consume-once\ninbox + outbox"]
    C --> D[("H2 LOCAL\ninbox, request, outbox")]
    C -->|"ACK after COMMIT"| Q
    D --> W["dispatch-once\nclaim + POST"]
    W -->|"Idempotency-Key"| H["Mock HTTP provider"]
    H --> P[("H2 PROVIDER\nunique operation_id")]
    H -.->|"Mất response sau commit"| W
    W -->|"RECONCILE"| D
    D --> R["reconcile-once\nGET status"]
    R --> H
    R -->|"remote success"| D
```

### 13.2 Các lệnh chương trình

| Mode | Hành động |
|---|---|
| `setup` | Khai báo RabbitMQ source + DLX/DLQ và tạo local H2 schema. |
| `publish <eventId> <orderId>` | Publish `shipment.requested` persistent và chờ publisher confirm. |
| `publish-bad <eventId>` | Gửi JSON sai để kiểm tra reject/quarantine. |
| `consume-once` | Validate, ghi inbox + shipping request + outbox trong một transaction, ACK sau commit. |
| `consume-hold` | COMMIT rồi chờ Enter trước ACK; dùng Ctrl+C mô phỏng crash. |
| `server` | Provider HTTP mock trên `127.0.0.1:8787`; POST idempotent, GET status. |
| `server-drop-first` | Provider COMMIT **operation mới đầu tiên** rồi đóng response trước khi trả status. |
| `dispatch-once` | Claim một outbox PENDING và POST tới provider. |
| `reconcile-once` | Claim một outbox RECONCILE rồi GET provider status. |
| `provider-status <operationId>` | Đọc status operation ở provider (HTTP GET). |
| `inspect` | Xem RabbitMQ Ready, inbox, request và outbox states. |
| `inspect-dead` | Lấy một DLQ delivery, in metadata và NACK requeue=true để giữ lại. |

**Chú ý:** `server` hoặc `server-drop-first` chạy lâu trong một terminal riêng. Không chạy đồng thời hai server cùng cổng. Khi thử mất response, sử dụng **event ID chưa có ở provider DB** vì duplicate đã có từ lần trước sẽ nhận kết quả idempotent bình thường.

### 13.3 Điều kiện và giới hạn

- Java 17+, Maven 3.9+, RabbitMQ test ở `127.0.0.1:5672` hoặc endpoint hợp lệ.
- Vhost/queues chỉ dành cho lab, quyền configure/read/write vừa đủ.
- Cổng `127.0.0.1:8787` còn trống; mock server chỉ bind localhost.
- Mỗi lần chạy **một dispatcher command**, không load-test concurrent workers bằng đoạn code tối giản này.
- Không dùng payload khách hàng, thông tin thanh toán thật hoặc credential production.
- Local/provider H2 giữ dữ liệu qua restart để quan sát failure recovery.

**Security:** mock dùng HTTP không TLS trên loopback; production phải dùng HTTPS, auth, secret manager, egress allow-list, timeouts, rate limiting, request signing nếu provider yêu cầu. Bản bài **không chạy Maven/Java build** trong module tác giả, chỉ cung cấp code để người học làm lab riêng.

### 13.4 Cấu trúc Maven

```text
external-boundary-lab/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── demo/
                └── ExternalBoundaryLab.java
```

### 13.5 `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>demo</groupId>
    <artifactId>external-boundary-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>com.rabbitmq</groupId>
            <artifactId>amqp-client</artifactId>
            <version>5.25.0</version>
        </dependency>

        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.19.2</version>
        </dependency>

        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Các dependency versions để minh họa API của bài, không cam kết luôn phù hợp security policy production. Khi dùng thật hãy cập nhật dependency management/BOM và kiểm tra CVEs.

## 14. Java 17 — class, local transaction và RabbitMQ handoff

**Hướng dẫn lắp mã:** nối **các khối Java từ mục 14 đến mục 16** theo đúng thứ tự vào một file `src/main/java/demo/ExternalBoundaryLab.java`. Khối 14.1 mở class; khối cuối 16 đóng class. Không tạo nhiều class cùng tên, không chèn lại `package` ở giữa.

### 14.1 Imports, models, local/provider connections

```java
package demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ExternalBoundaryLab {

    private static final String PREFIX = "lab.external.009.";
    private static final String WORK = PREFIX + "work.q";
    private static final String DLX = PREFIX + "dead.x";
    private static final String DLQ = PREFIX + "dead.q";
    private static final String DEAD_KEY = "invalid";
    private static final String HANDLER = "external-shipment-v1";

    // H2 files separate and durable across Java process restarts.
    private static final String LOCAL_DB =
            "jdbc:h2:file:./external-009-local-db";
    private static final String PROVIDER_DB =
            "jdbc:h2:file:./external-009-provider-db";

    private static final ObjectMapper JSON =
            new ObjectMapper();
    private static final HttpClient HTTP =
            HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(2))
                    .build();
    private static final int MAX_ATTEMPTS = 6;

    private record Event(
            String eventId, String orderId) {}

    private record Claim(
            String operationId,
            String eventId,
            String requestJson,
            String previousStatus,
            int attempt) {}

    private static final class InvalidEvent
            extends RuntimeException {
        InvalidEvent(String reason) {
            super(reason);
        }
    }

    private static String env(String key, String fallback) {
        String v = System.getenv(key);
        return v == null || v.isBlank() ? fallback : v;
    }

    private static ConnectionFactory rabbitFactory() {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(env("RABBITMQ_HOST", "127.0.0.1"));
        cf.setPort(Integer.parseInt(
                env("RABBITMQ_PORT", "5672")));
        cf.setVirtualHost(env("RABBITMQ_VHOST", "/"));
        cf.setUsername(env("RABBITMQ_USER", "guest"));
        cf.setPassword(env("RABBITMQ_PASS", "guest"));
        cf.setRequestedHeartbeat(30);
        cf.setAutomaticRecoveryEnabled(false);
        return cf;
    }

    private static Connection local() throws SQLException {
        return DriverManager.getConnection(LOCAL_DB, "sa", "");
    }

    private static Connection provider() throws SQLException {
        return DriverManager.getConnection(PROVIDER_DB, "sa", "");
    }

    private static String baseUrl() {
        return env("LAB_PROVIDER_URL",
                "http://127.0.0.1:8787");
    }

    private static void validateId(
            String label, String value) {
        if (value == null
                || !value.matches("[A-Za-z0-9._-]{1,120}")) {
            throw new InvalidEvent(
                    label + ": INVALID_IDENTIFIER");
        }
    }

    private static String sha256(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256")
                            .digest(bytes));
        } catch (Exception e) {
            throw new IllegalStateException(
                    "SHA-256 unavailable", e);
        }
    }

    private static String operationId(String eventId) {
        return "ship-" + eventId;
    }

    private static String requestJson(
            String opId, String orderId) {
        // IDs đã validate; chỉ dùng input giả lập.
        return """
            {"operationId":"%s","orderId":"%s"}
            """.formatted(opId, orderId).trim();
    }
```

### 14.2 Setup RabbitMQ topology và local H2 schema

```java
    private static void setup(Channel ch)
            throws Exception {

        ch.exchangeDeclare(
                DLX, BuiltinExchangeType.DIRECT, true);
        ch.queueDeclare(
                DLQ, true, false, false,
                Map.of("x-queue-type", "classic"));
        ch.queueBind(DLQ, DLX, DEAD_KEY);

        ch.queueDeclare(
                WORK, true, false, false,
                Map.of(
                    "x-queue-type", "classic",
                    "x-dead-letter-exchange", DLX,
                    "x-dead-letter-routing-key", DEAD_KEY
                ));

        try (Connection db = local();
             Statement st = db.createStatement()) {

            st.execute("""
                CREATE TABLE IF NOT EXISTS consumer_inbox(
                    handler_name VARCHAR(100) NOT NULL,
                    event_id VARCHAR(128) NOT NULL,
                    body_sha256 VARCHAR(64) NOT NULL,
                    PRIMARY KEY(handler_name, event_id)
                )
                """);

            st.execute("""
                CREATE TABLE IF NOT EXISTS shipping_requests(
                    event_id VARCHAR(128) PRIMARY KEY,
                    order_id VARCHAR(128) NOT NULL,
                    status VARCHAR(32) NOT NULL,
                    provider_ref VARCHAR(180)
                )
                """);

            st.execute("""
                CREATE TABLE IF NOT EXISTS external_outbox(
                    operation_id VARCHAR(150) PRIMARY KEY,
                    event_id VARCHAR(128) NOT NULL UNIQUE,
                    request_json VARCHAR(2048) NOT NULL,
                    request_sha256 VARCHAR(64) NOT NULL,
                    status VARCHAR(24) NOT NULL,
                    attempt_count INTEGER NOT NULL DEFAULT 0,
                    next_attempt_at TIMESTAMP NOT NULL,
                    lease_until TIMESTAMP,
                    last_error_code VARCHAR(80),
                    updated_at TIMESTAMP NOT NULL
                )
                """);
        }

        System.out.println(
                "RabbitMQ topology and LOCAL H2 schema ready.");
        System.out.println(
                "Provider schema created in server mode.");
    }

    private static Event parseEvent(
            byte[] body, String messageId) {

        final JsonNode root;
        try {
            root = JSON.readTree(body);
        } catch (JsonProcessingException e) {
            throw new InvalidEvent("INVALID_JSON");
        } catch (Exception e) {
            throw new InvalidEvent("INVALID_PAYLOAD");
        }

        if (root == null || !root.isObject()
                || !"shipment.requested".equals(
                    root.path("eventType").asText())
                || root.path("schemaVersion").asInt(-1) != 1) {
            throw new InvalidEvent(
                    "INVALID_EVENT_CONTRACT");
        }

        String eventId =
                root.path("eventId").asText("");
        String orderId =
                root.path("orderId").asText("");
        validateId("eventId", eventId);
        validateId("orderId", orderId);

        if (!eventId.equals(messageId)) {
            throw new InvalidEvent("MESSAGE_ID_MISMATCH");
        }
        return new Event(eventId, orderId);
    }

    private static void publish(
            com.rabbitmq.client.Connection broker,
            String eventId, String orderId,
            boolean malformed) throws Exception {

        validateId("eventId", eventId);
        validateId("orderId", orderId);

        String body = malformed
                ? "{\"eventId\":"
                : """
                  {"eventId":"%s","orderId":"%s",
                   "eventType":"shipment.requested",
                   "schemaVersion":1}
                  """.formatted(eventId, orderId).trim();

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(eventId)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .deliveryMode(2)
                        .type("shipment.requested")
                        .build();

        try (Channel ch = broker.createChannel()) {
            ch.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);

            ch.addReturnListener(
                    (code, replyText, exchange, route, p, b) -> {
                returned.set(true);
                System.err.println(
                        "BASIC.RETURN " + replyText);
            });

            ch.basicPublish(
                    "", WORK, true, props,
                    body.getBytes(StandardCharsets.UTF_8));
            ch.waitForConfirmsOrDie(5_000);

            if (returned.get()) {
                throw new IllegalStateException(
                        "Unroutable publish.");
            }
            System.out.println(
                    "PUBLISH CONFIRMED eventId=" + eventId
                    + " malformed=" + malformed);
        }
    }
```

**Lưu ý:** publisher confirm ACK của inbound message không chứng minh provider đã thực hiện. Demo gửi từng message và chờ confirm tuần tự; production cần durable producer outbox, bound in-flight confirms, mandatory/basic.return và retry an toàn.

### 14.3 Atomic handoff: inbox + local request + outbox

```java
    private static boolean handoffOnce(
            Event event, byte[] raw) throws SQLException {

        String bodyHash = sha256(raw);
        String opId = operationId(event.eventId());
        String request = requestJson(opId, event.orderId());
        String requestHash = sha256(
                request.getBytes(StandardCharsets.UTF_8));

        try (Connection db = local()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement in = db.prepareStatement("""
                        INSERT INTO consumer_inbox(
                            handler_name, event_id, body_sha256
                        ) VALUES (?, ?, ?)
                        """)) {

                    in.setString(1, HANDLER);
                    in.setString(2, event.eventId());
                    in.setString(3, bodyHash);
                    in.executeUpdate();
                }

                try (PreparedStatement localRequest =
                        db.prepareStatement("""
                        INSERT INTO shipping_requests(
                            event_id, order_id, status
                        ) VALUES (?, ?, 'PENDING_EXTERNAL')
                        """)) {

                    localRequest.setString(1, event.eventId());
                    localRequest.setString(2, event.orderId());
                    localRequest.executeUpdate();
                }

                try (PreparedStatement out =
                        db.prepareStatement("""
                        INSERT INTO external_outbox(
                            operation_id, event_id,
                            request_json, request_sha256,
                            status, next_attempt_at, updated_at
                        ) VALUES (?,?,?,?,'PENDING',?,?)
                        """)) {

                    Timestamp now =
                            Timestamp.from(Instant.now());

                    out.setString(1, opId);
                    out.setString(2, event.eventId());
                    out.setString(3, request);
                    out.setString(4, requestHash);
                    out.setTimestamp(5, now);
                    out.setTimestamp(6, now);
                    out.executeUpdate();
                }

                db.commit();
                return true;

            } catch (SQLException sql) {
                try {
                    db.rollback();
                } catch (SQLException rollbackError) {
                    sql.addSuppressed(rollbackError);
                }

                if ("23505".equals(sql.getSQLState())) {
                    // Có unique violation từ inbox hoặc bảng khác.
                    // Kiểm tra hiện trạng đã COMMIT trước khi ACK.
                    return verifyHandoff(
                            event, bodyHash, opId, requestHash);
                }
                throw sql;

            } catch (RuntimeException failure) {
                db.rollback();
                throw failure;
            }
        }
    }

    private static boolean verifyHandoff(
            Event event, String bodyHash,
            String opId, String requestHash)
            throws SQLException {

        try (Connection db = local()) {
            String oldHash;

            try (PreparedStatement ps = db.prepareStatement("""
                    SELECT body_sha256
                    FROM consumer_inbox
                    WHERE handler_name=? AND event_id=?
                    """)) {

                ps.setString(1, HANDLER);
                ps.setString(2, event.eventId());

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        // Conflict ở table khác, hoặc state hỏng.
                        // Đây KHÔNG phải duplicate bình thường.
                        throw new SQLException(
                                "Conflict without inbox marker",
                                "40001");
                    }
                    oldHash = rs.getString(1);
                }
            }

            if (!bodyHash.equals(oldHash)) {
                throw new InvalidEvent(
                        "EVENT_ID_COLLISION");
            }

            try (PreparedStatement ps = db.prepareStatement("""
                    SELECT r.order_id, o.request_sha256
                    FROM shipping_requests r
                    JOIN external_outbox o
                      ON o.event_id=r.event_id
                    WHERE r.event_id=? AND o.operation_id=?
                    """)) {

                ps.setString(1, event.eventId());
                ps.setString(2, opId);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException(
                                "Inbox marker but no durable intent",
                                "40001");
                    }

                    if (!event.orderId().equals(rs.getString(1))
                            || !requestHash.equals(
                                rs.getString(2))) {
                        throw new InvalidEvent(
                                "OUTBOX_INTENT_COLLISION");
                    }
                }
            }

            // Marker, request và outbox đều đã COMMIT.
            return false; // duplicate inbound.
        }
    }
```

**Bảo đảm trong phạm vi lab:** khi event mới, cả ba inserts cùng một transaction; lỗi SQL rollback tất cả. Khi broker giao lại cùng `eventId`, duplicate phải so payload hash **và** outbox intent, sau đó ACK không tạo thêm operation. Unique violation ở bảng khác không mặc nhiên là duplicate; khi không có inbox marker đã commit, cần retry/điều tra thay vì ACK.

### 14.4 Consume: ACK sau COMMIT, không gọi HTTP trong listener

```java
    private static void consumeOne(
            Channel ch, boolean holdBeforeAck)
            throws Exception {

        GetResponse d = ch.basicGet(WORK, false);

        if (d == null) {
            System.out.println(
                    "No Ready message in work queue.");
            return;
        }

        long tag = d.getEnvelope().getDeliveryTag();
        String messageId = d.getProps().getMessageId();

        System.out.println(
                "RECEIVED messageId=" + messageId
                + " redelivered="
                + d.getEnvelope().isRedeliver());

        try {
            Event event = parseEvent(
                    d.getBody(), messageId);

            boolean created = handoffOnce(
                    event, d.getBody());

            System.out.println(
                    "LOCAL COMMIT: outbox created=" + created
                    + " operationId=" + operationId(event.eventId()));

            if (holdBeforeAck) {
                System.out.println(
                    "AFTER LOCAL COMMIT, BEFORE RabbitMQ ACK.");
                System.out.println(
                    "Ctrl+C to simulate crash; "
                    + "Enter to ACK normally.");

                int input = System.in.read();

                if (input < 0) {
                    throw new IOException(
                            "Noninteractive stdin; leave unacked");
                }
            }

            ch.basicAck(tag, false);
            System.out.println(
                    "ACK after durable handoff.");

        } catch (InvalidEvent invalid) {
            System.err.println(
                    "PERMANENT messageId=" + messageId
                    + " code=" + invalid.getMessage());

            ch.basicReject(tag, false);

        } catch (SQLException transientDb) {
            System.err.println(
                    "LOCAL DB failed/COMMIT outcome unknown: "
                    + transientDb.getSQLState());

            // Một lệnh xử lý duy nhất, không tự tạo hot loop.
            ch.basicNack(tag, false, true);

            System.err.println(
                    "Requeued once; production requires "
                    + "bounded delayed retry/backoff.");
        }
    }
```

**Giải thích crash sau COMMIT:** nếu process bị kill khi đang chờ ở `consume-hold`, DB local đã có `consumer_inbox` và `external_outbox`. Broker sẽ requeue khi xác định channel/connection đóng; lần nhận sau `handoffOnce` trả `created=false`, và dispatcher vẫn có một operation để xử lý.

**Lưu ý thực hành:** `System.in.read()` cần terminal tương tác. Khi chạy bằng IDE/CI mà stdin đóng, nó có thể ném IOException và đóng channel trước ACK, tạo redelivery; không kết luận duplicate detection sai. Nếu COMMIT database báo outcome UNKNOWN, code sẽ không ACK; lần sau phải verify bằng unique key và local intent trước bất kỳ external POST.

## 15. Java 17 — HTTP mock với provider database riêng

Provider mock cho phép kiểm thử “**đã tạo vận đơn nhưng mất HTTP response**”. Nó có một bảng `provider_shipments` trong **database provider**, không nằm trong local database transaction.

### 15.1 HTTP response helper và provider schema

```java
    private static void sendJson(
            HttpExchange ex, int status, String json)
            throws IOException {

        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");

        ex.sendResponseHeaders(status, bytes.length);

        try (var out = ex.getResponseBody()) {
            out.write(bytes);
        }
    }

    private static void providerSchema()
            throws SQLException {

        try (Connection db = provider();
             Statement st = db.createStatement()) {

            st.execute("""
                CREATE TABLE IF NOT EXISTS provider_shipments(
                    operation_id VARCHAR(150) PRIMARY KEY,
                    payload_sha256 VARCHAR(64) NOT NULL,
                    provider_ref VARCHAR(180) NOT NULL,
                    status VARCHAR(24) NOT NULL
                )
                """);
        }
    }

    private static String successJson(
            String opId, String providerRef) {

        return """
            {"operationId":"%s","providerRef":"%s",
             "status":"SUCCEEDED"}
            """.formatted(opId, providerRef).trim();
    }
```

### 15.2 `POST /operations`: unique key và cố ý cắt response

```java
    private static void handlePost(
            HttpExchange ex,
            AtomicBoolean dropFirstNewResponse)
            throws Exception {

        String idempotencyKey = ex.getRequestHeaders()
                .getFirst("Idempotency-Key");

        if (idempotencyKey == null
                || !idempotencyKey.matches(
                    "[A-Za-z0-9._-]{1,150}")) {

            sendJson(ex, 400,
                    "{\"error\":\"INVALID_IDEMPOTENCY_KEY\"}");
            return;
        }

        byte[] bytes = ex.getRequestBody().readAllBytes();
        JsonNode root;

        try {
            root = JSON.readTree(bytes);
        } catch (JsonProcessingException invalid) {
            sendJson(ex, 422,
                    "{\"error\":\"INVALID_JSON\"}");
            return;
        }

        if (root == null || !root.isObject()
                || !idempotencyKey.equals(
                        root.path("operationId").asText(""))
                || !root.path("orderId").asText("")
                        .matches("[A-Za-z0-9._-]{1,120}")) {

            sendJson(ex, 422,
                    "{\"error\":\"CONTRACT_MISMATCH\"}");
            return;
        }

        String fingerprint = sha256(bytes);
        String providerRef = "tracking-" + idempotencyKey;
        boolean created = false;

        try (Connection db = provider()) {
            db.setAutoCommit(false);

            try {
                try (PreparedStatement insert =
                        db.prepareStatement("""
                        INSERT INTO provider_shipments(
                            operation_id, payload_sha256,
                            provider_ref, status
                        ) VALUES (?,?,?,'SUCCEEDED')
                        """)) {

                    insert.setString(1, idempotencyKey);
                    insert.setString(2, fingerprint);
                    insert.setString(3, providerRef);
                    insert.executeUpdate();
                }

                db.commit();
                created = true;

            } catch (SQLException duplicateOrError) {
                db.rollback();

                if (!"23505".equals(
                        duplicateOrError.getSQLState())) {
                    throw duplicateOrError;
                }

                // Unique key đã tồn tại:
                // chỉ là idempotent duplicate nếu payload y hệt.
                try (PreparedStatement query =
                        db.prepareStatement("""
                        SELECT payload_sha256
                        FROM provider_shipments
                        WHERE operation_id=?
                        """)) {

                    query.setString(1, idempotencyKey);

                    try (ResultSet rs = query.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                    "Provider unique state missing");
                        }

                        if (!fingerprint.equals(
                                rs.getString(1))) {
                            sendJson(ex, 409,
                                    "{\"error\":\"KEY_PAYLOAD_MISMATCH\"}");
                            return;
                        }
                    }
                }
            }
        }

        if (created
                && dropFirstNewResponse.compareAndSet(
                    true, false)) {

            // Cốt lõi lab:
            // provider COMMIT thành công rồi hủy response.
            System.out.println(
                    "REMOTE EFFECT COMMITTED operationId="
                    + idempotencyKey
                    + " then HTTP RESPONSE DROPPED");

            ex.close(); // Caller có thể nhận IOException/timeout.
            return;
        }

        sendJson(ex, created ? 201 : 200,
                successJson(idempotencyKey, providerRef));
    }
```

Đây là demo idempotency thực chất ở phía **provider**: `PRIMARY KEY(operation_id)` bảo vệ effect, đồng thời payload hash ngăn cùng key bị dùng cho yêu cầu khác. Nếu client POST lại với key O1 và cùng request, provider trả `200` nhưng không tạo shipment thứ hai. Nếu cùng key nhưng payload khác, trả `409` và phải điều tra.

### 15.3 `GET /operations/{operationId}`: đối soát

```java
    private static void handleGet(
            HttpExchange ex,
            String opId) throws Exception {

        if (!opId.matches("[A-Za-z0-9._-]{1,150}")) {
            sendJson(ex, 400,
                    "{\"error\":\"BAD_OPERATION_ID\"}");
            return;
        }

        try (Connection db = provider();
             PreparedStatement ps = db.prepareStatement("""
                 SELECT provider_ref, status
                 FROM provider_shipments
                 WHERE operation_id=?
                 """)) {

            ps.setString(1, opId);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    sendJson(ex, 404,
                            "{\"status\":\"NOT_FOUND\"}");
                    return;
                }

                String providerRef = rs.getString(1);
                String status = rs.getString(2);

                if (!"SUCCEEDED".equals(status)) {
                    sendJson(ex, 202,
                            "{\"status\":\"PROCESSING\"}");
                    return;
                }

                sendJson(ex, 200,
                        successJson(opId, providerRef));
            }
        }
    }

    private static void runServer(boolean dropFirst)
            throws Exception {

        providerSchema();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8787), 0);

        AtomicBoolean drop =
                new AtomicBoolean(dropFirst);

        server.createContext("/operations", ex -> {
            try {
                String method = ex.getRequestMethod();
                String path = ex.getRequestURI().getPath();

                if ("POST".equals(method)
                        && "/operations".equals(path)) {
                    handlePost(ex, drop);

                } else if ("GET".equals(method)
                        && path.startsWith("/operations/")) {
                    handleGet(
                            ex,
                            path.substring(
                                    "/operations/".length()));

                } else {
                    sendJson(ex, 404,
                            "{\"error\":\"NOT_FOUND\"}");
                }

            } catch (Exception error) {
                System.err.println(
                        "PROVIDER INTERNAL ERROR "
                        + error.getClass().getSimpleName());

                try {
                    sendJson(ex, 500,
                            "{\"error\":\"INTERNAL\"}");
                } catch (IOException ignored) {
                    // Client đã đóng connection; outcome có thể UNKNOWN.
                }

            } finally {
                ex.close();
            }
        });

        Runtime.getRuntime().addShutdownHook(
                new Thread(() -> server.stop(0)));

        server.start();

        System.out.println(
                "Mock provider listening on 127.0.0.1:8787");
        System.out.println(
                "drop first NEW operation response=" + dropFirst);
        System.out.println(
                "Ctrl+C to stop this server.");

        new CountDownLatch(1).await();
    }
```

### 15.4 Các giới hạn của mock provider

- GET query đọc một database local nên gần **read-after-write consistent**. Provider thật có thể eventual consistency hoặc 202 workflow lâu.
- Dedupe key được giữ suốt thời gian tồn tại database lab; provider thật có **idempotency-key TTL** có thể ngắn hơn DLQ replay horizon.
- Mock không kiểm tra authentication, signature, quotas, tenant/partner permissions hay request size limit; production bắt buộc có.
- `server-drop-first` chỉ làm mất **một response của một operation mới** trong mỗi lần server start. Nếu client tự retry POST cùng key, provider sẽ trả idempotent `200`; khi đó outbox vẫn chỉ cần đúng một DONE.
- Mock tạo một local provider record; **không** đại diện cho nhiều workflow steps, external settlement, shipment cancellation hay irreversible effects trong thực tế.

## 16. Java 17 — outbox dispatcher, reconcile và CLI

### 16.1 Claim operation có lease rồi COMMIT trước HTTP

```java
    private static Claim claimOne(String expectedStatus)
            throws SQLException {

        Timestamp now = Timestamp.from(Instant.now());
        Timestamp lease = Timestamp.from(
                Instant.now().plusSeconds(30));

        try (Connection db = local()) {
            db.setAutoCommit(false);

            try {
                // Worker cũ có thể đã gửi HTTP rồi crash.
                // LEASE_EXPIRED -> RECONCILE, không POST ngay.
                try (PreparedStatement expired =
                        db.prepareStatement("""
                        UPDATE external_outbox
                        SET status='RECONCILE',
                            lease_until=NULL,
                            next_attempt_at=?,
                            last_error_code='LEASE_EXPIRED',
                            updated_at=?
                        WHERE status='IN_FLIGHT'
                          AND lease_until < ?
                        """)) {

                    expired.setTimestamp(1, now);
                    expired.setTimestamp(2, now);
                    expired.setTimestamp(3, now);
                    expired.executeUpdate();
                }

                String operationId;
                String eventId;
                String request;
                int previousAttempts;

                try (PreparedStatement find =
                        db.prepareStatement("""
                        SELECT operation_id, event_id,
                               request_json, attempt_count
                        FROM external_outbox
                        WHERE status=?
                          AND next_attempt_at <= ?
                        ORDER BY next_attempt_at, updated_at
                        LIMIT 1
                        """)) {

                    find.setString(1, expectedStatus);
                    find.setTimestamp(2, now);

                    try (ResultSet rs = find.executeQuery()) {
                        if (!rs.next()) {
                            db.commit();
                            return null;
                        }

                        operationId = rs.getString(1);
                        eventId = rs.getString(2);
                        request = rs.getString(3);
                        previousAttempts = rs.getInt(4);
                    }
                }

                // Conditional UPDATE là claim atomic ở lab.
                // Concurrent workers production cần fencing.
                try (PreparedStatement update =
                        db.prepareStatement("""
                        UPDATE external_outbox
                        SET status='IN_FLIGHT',
                            attempt_count=attempt_count+1,
                            lease_until=?,
                            updated_at=?
                        WHERE operation_id=?
                          AND status=?
                        """)) {

                    update.setTimestamp(1, lease);
                    update.setTimestamp(2, now);
                    update.setString(3, operationId);
                    update.setString(4, expectedStatus);

                    if (update.executeUpdate() != 1) {
                        db.rollback();
                        return null;
                    }
                }

                db.commit();
                return new Claim(
                        operationId, eventId,
                        request, expectedStatus,
                        previousAttempts + 1);

            } catch (SQLException | RuntimeException failure) {
                db.rollback();
                throw failure;
            }
        }
    }

    private static long backoffSeconds(Claim claim) {
        // Lab deterministic backoff, production thêm jitter.
        long delay = 1L << Math.min(claim.attempt(), 5);
        return Math.min(30L, delay);
    }
```

**Chú ý:** lab claim chỉ xử lý một command/lần; conditional update tránh hai processes cùng chuyển một row từ cùng status trong một race đơn giản. Nó **chưa** có claim_version/fencing hoặc heartbeat chống old worker finalize sau lease. Production dùng `FOR UPDATE SKIP LOCKED` + fencing token, đo locks/lease expiry và provider idempotency.

### 16.2 Finalize transaction riêng, cập nhật trạng thái nghiệp vụ

```java
    private static void finishClaim(
            Claim claim,
            String state,
            String errorCode,
            String providerRef,
            long delaySeconds) throws SQLException {

        Timestamp now = Timestamp.from(Instant.now());
        Timestamp next = Timestamp.from(
                Instant.now().plusSeconds(delaySeconds));

        try (Connection db = local()) {
            db.setAutoCommit(false);

            try {
                int updated;

                try (PreparedStatement out =
                        db.prepareStatement("""
                        UPDATE external_outbox
                        SET status=?,
                            lease_until=NULL,
                            next_attempt_at=?,
                            last_error_code=?,
                            updated_at=?
                        WHERE operation_id=?
                          AND status='IN_FLIGHT'
                        """)) {

                    out.setString(1, state);
                    out.setTimestamp(2, next);
                    out.setString(3, errorCode);
                    out.setTimestamp(4, now);
                    out.setString(5, claim.operationId());
                    updated = out.executeUpdate();
                }

                if (updated != 1) {
                    throw new SQLException(
                            "Stale claim or missing operation",
                            "40001");
                }

                if ("DONE".equals(state)) {
                    // CHỈ khi provider confirmed terminal success:
                    try (PreparedStatement req =
                            db.prepareStatement("""
                            UPDATE shipping_requests
                            SET status='COMPLETED',
                                provider_ref=?
                            WHERE event_id=?
                            """)) {

                        req.setString(1, providerRef);
                        req.setString(2, claim.eventId());
                        if (req.executeUpdate() != 1) {
                            throw new SQLException(
                                    "Local shipping request missing",
                                    "40001");
                        }
                    }

                } else if ("NEEDS_REVIEW".equals(state)) {
                    try (PreparedStatement req =
                            db.prepareStatement("""
                            UPDATE shipping_requests
                            SET status='NEEDS_REVIEW'
                            WHERE event_id=?
                            """)) {

                        req.setString(1, claim.eventId());
                        req.executeUpdate();
                    }
                }

                db.commit();

                System.out.println(
                        "OUTBOX operationId=" + claim.operationId()
                        + " state=" + state
                        + " errorCode=" + errorCode);

            } catch (SQLException | RuntimeException failure) {
                db.rollback();
                throw failure;
            }
        }
    }

    private static void nextState(
            Claim claim, String state,
            String code, long delaySeconds)
            throws SQLException {

        finishClaim(
                claim, state, code, null, delaySeconds);
    }
```

Nếu local DB lỗi khi ghi `DONE` sau remote success, operation có thể vẫn `IN_FLIGHT`. Khi lease hết hạn, `claimOne` đổi sang `RECONCILE` và worker GET status. **Không** coi lỗi finalize là bằng chứng provider chưa COMMIT.

### 16.3 HTTP client và xác thực response từ provider

```java
    private static HttpResponse<String> postOperation(
            Claim claim)
            throws IOException, InterruptedException {

        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(baseUrl() + "/operations"))
                .timeout(Duration.ofSeconds(4))
                .header("Content-Type", "application/json")
                .header(
                        "Idempotency-Key",
                        claim.operationId())
                .POST(HttpRequest.BodyPublishers.ofString(
                        claim.requestJson(),
                        StandardCharsets.UTF_8))
                .build();

        return HTTP.send(
                req, HttpResponse.BodyHandlers.ofString());
    }

    private static HttpResponse<String> queryOperation(
            String operationId)
            throws IOException, InterruptedException {

        if (operationId == null || !operationId.matches(
                "[A-Za-z0-9._-]{1,150}")) {
            throw new InvalidEvent("INVALID_OPERATION_ID");
        }

        HttpRequest req = HttpRequest.newBuilder()
                .uri(URI.create(
                        baseUrl() + "/operations/" + operationId))
                .timeout(Duration.ofSeconds(4))
                .GET()
                .build();

        return HTTP.send(
                req, HttpResponse.BodyHandlers.ofString());
    }

    private static String verifiedProviderRef(
            String expectedOp,
            HttpResponse<String> response) {

        try {
            JsonNode result = JSON.readTree(response.body());

            if (result == null
                    || !expectedOp.equals(
                            result.path("operationId").asText(""))
                    || !"SUCCEEDED".equals(
                            result.path("status").asText(""))) {
                return null;
            }

            String ref =
                    result.path("providerRef").asText("");

            return ref.isBlank() ? null : ref;

        } catch (Exception malformedResponse) {
            return null;
        }
    }
```

**Đừng chỉ check status=200:** xác minh body có `operationId` khớp với intent và status terminal. Nếu response không parse được hoặc định danh sai, **không** mark DONE. Một provider thật còn cần verify authentication/signature, order amount/currency/tenant/partner account và response body fields theo contract.

### 16.4 Dispatch một outbox PENDING

```java
    private static void dispatchOnce()
            throws SQLException {

        Claim claim = claimOne("PENDING");

        if (claim == null) {
            System.out.println(
                    "No due PENDING operation.");
            return;
        }

        if (claim.attempt() > MAX_ATTEMPTS) {
            nextState(
                    claim, "NEEDS_REVIEW",
                    "POST_ATTEMPT_BUDGET", 0);
            return;
        }

        System.out.println(
                "POST operationId=" + claim.operationId()
                + " attempt=" + claim.attempt());

        try {
            HttpResponse<String> response =
                    postOperation(claim);

            int status = response.statusCode();

            if (status == 200 || status == 201) {
                String ref = verifiedProviderRef(
                        claim.operationId(), response);

                if (ref != null) {
                    finishClaim(
                            claim, "DONE", null, ref, 0);
                    return;
                }

                // HTTP 200/201 với payload chưa xác nhận
                // terminal success không đủ để DONE.
                nextState(
                        claim, "RECONCILE",
                        "NONTERMINAL_OR_INVALID_SUCCESS_BODY",
                        backoffSeconds(claim));
                return;
            }

            if (status == 202 || status == 408
                    || status == 429 || status >= 500) {

                // Provider có thể đã nhận/COMMIT request.
                nextState(
                        claim, "RECONCILE",
                        "HTTP_" + status,
                        backoffSeconds(claim));
                return;
            }

            if (status == 409) {
                // Provider key collision hoặc business conflict:
                // KHÔNG suy ra đã thành công cùng payload.
                nextState(
                        claim, "NEEDS_REVIEW",
                        "HTTP_409_CONFLICT", 0);
                return;
            }

            // 400/401/403/404/422: không retry nóng;
            // admin/contract cần điều tra.
            nextState(
                    claim, "NEEDS_REVIEW",
                    "HTTP_" + status, 0);

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();

            // HTTP đã có thể tới provider.
            nextState(
                    claim, "RECONCILE",
                    "HTTP_INTERRUPTED_UNKNOWN",
                    backoffSeconds(claim));

        } catch (IOException network) {
            // Trường hợp server-drop-first:
            // remote COMMIT nhưng HTTP response thất lạc.
            System.err.println(
                    "HTTP outcome UNKNOWN: "
                    + network.getClass().getSimpleName());

            nextState(
                    claim, "RECONCILE",
                    "HTTP_IO_UNKNOWN",
                    backoffSeconds(claim));
        }
    }
```

Trong lab, mọi IO exception sau POST được phân loại **UNKNOWN** cho an toàn. `IOException` có thể bao cả DNS/connect failure chưa gửi request, nhưng phân loại bảo thủ giúp tránh false negative “remote không làm”. Muốn retry được, cần **query theo operation ID hoặc provider idempotency contract**.

### 16.5 Reconcile khi HTTP response chưa chắc chắn

```java
    private static void reconcileOnce()
            throws SQLException {

        Claim claim = claimOne("RECONCILE");

        if (claim == null) {
            System.out.println(
                    "No due RECONCILE operation.");
            return;
        }

        System.out.println(
                "GET provider status for "
                + claim.operationId());

        try {
            HttpResponse<String> response =
                    queryOperation(claim.operationId());

            int status = response.statusCode();

            if (status == 200) {
                String ref = verifiedProviderRef(
                        claim.operationId(), response);

                if (ref != null) {
                    finishClaim(
                            claim, "DONE", null, ref, 0);
                    return;
                }
            }

            if (status == 404) {
                // CHỈ trong mock provider (GET strong consistency):
                // 404 nghĩa chưa có operation, có thể POST lại
                // VỚI CÙNG idempotency key.
                if (claim.attempt() >= MAX_ATTEMPTS) {
                    nextState(
                            claim, "NEEDS_REVIEW",
                            "NOT_FOUND_BUDGET_EXHAUSTED", 0);
                } else {
                    nextState(
                            claim, "PENDING",
                            "NOT_FOUND_SAFE_TO_RETRY",
                            backoffSeconds(claim));
                }
                return;
            }

            // 202/nonterminal, 5xx hoặc response sai:
            // chưa đủ dữ kiện để DONE hay resend.
            String next = claim.attempt() >= MAX_ATTEMPTS
                    ? "NEEDS_REVIEW" : "RECONCILE";

            nextState(
                    claim, next,
                    "STATUS_" + status,
                    backoffSeconds(claim));

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();

            nextState(
                    claim, "RECONCILE",
                    "STATUS_QUERY_INTERRUPTED",
                    backoffSeconds(claim));

        } catch (IOException network) {
            String next = claim.attempt() >= MAX_ATTEMPTS
                    ? "NEEDS_REVIEW" : "RECONCILE";

            nextState(
                    claim, next,
                    "STATUS_QUERY_IO",
                    backoffSeconds(claim));
        }
    }
```

**Lưu ý tính đúng đắn:** chỉ khi provider status contract đủ mạnh (như mock: ghi bền vững và GET đọc nhất quán) mới có thể xem `404` là căn cứ resend. Với provider eventual consistency, `404` ngay sau timeout **không đủ**; giữ RECONCILE hoặc chờ consistency delay/settlement theo documentation. `NEEDS_REVIEW` không khẳng định operation thất bại; chỉ nói automatic decision không còn an toàn.

### 16.6 Inspect local states và status provider

```java
    private static void inspect(
            Channel ch) throws Exception {

        for (String queue : new String[] {WORK, DLQ}) {
            AMQP.Queue.DeclareOk info =
                    ch.queueDeclarePassive(queue);

            System.out.printf(
                    "%s Ready=%d consumers=%d%n",
                    queue,
                    info.getMessageCount(),
                    info.getConsumerCount());
        }

        try (Connection db = local();
             Statement st = db.createStatement()) {

            try (ResultSet rs = st.executeQuery("""
                    SELECT handler_name, event_id, body_sha256
                    FROM consumer_inbox ORDER BY event_id
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                        "INBOX %s eventId=%s hash=%s%n",
                        rs.getString(1),
                        rs.getString(2),
                        rs.getString(3));
                }
            }

            try (ResultSet rs = st.executeQuery("""
                    SELECT event_id, order_id, status,
                           provider_ref
                    FROM shipping_requests
                    ORDER BY event_id
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                        "LOCAL REQUEST eventId=%s orderId=%s "
                        + "status=%s providerRef=%s%n",
                        rs.getString(1),
                        rs.getString(2),
                        rs.getString(3),
                        rs.getString(4));
                }
            }

            try (ResultSet rs = st.executeQuery("""
                    SELECT operation_id, event_id, status,
                           attempt_count, last_error_code,
                           next_attempt_at, lease_until
                    FROM external_outbox
                    ORDER BY operation_id
                    """)) {

                while (rs.next()) {
                    System.out.printf(
                        "OUTBOX op=%s eventId=%s status=%s "
                        + "attempt=%d error=%s next=%s lease=%s%n",
                        rs.getString(1),
                        rs.getString(2),
                        rs.getString(3),
                        rs.getInt(4),
                        rs.getString(5),
                        rs.getTimestamp(6),
                        rs.getTimestamp(7));
                }
            }
        }

        System.out.println(
                "RabbitMQ passive count means Ready only; "
                + "Unacked via Management UI/CLI.");
    }

    private static void providerStatus(
            String opId) throws Exception {

        HttpResponse<String> response =
                queryOperation(opId);

        System.out.println(
                "PROVIDER GET statusCode="
                + response.statusCode());
        System.out.println(
                "PROVIDER body=" + response.body());
    }

    private static void inspectDead(Channel ch)
            throws Exception {

        // Không phải API read-only: lấy một delivery từ DLQ.
        GetResponse d = ch.basicGet(DLQ, false);

        if (d == null) {
            System.out.println(
                    "DLQ has no Ready message.");
            return;
        }

        long tag = d.getEnvelope().getDeliveryTag();

        try {
            System.out.println(
                    "DLQ messageId=" + d.getProps().getMessageId());

            // Chỉ lab synthetic data mới in body.
            System.out.println(
                    "Synthetic body="
                    + new String(
                        d.getBody(), StandardCharsets.UTF_8));

            Map<String, Object> headers =
                    d.getProps().getHeaders();

            if (headers != null) {
                System.out.println(
                        "x-death=" + headers.get("x-death"));
                System.out.println(
                        "x-first-death-reason="
                        + headers.get("x-first-death-reason"));
            }

        } finally {
            // Giữ lại message điều tra,
            // nhưng redelivery state vẫn thay đổi.
            ch.basicNack(tag, false, true);
        }
    }
```

### 16.7 Main: chọn mode theo command line

```java
    private static void usage() {
        System.out.println("""
            Usage:
              ExternalBoundaryLab setup
              ExternalBoundaryLab publish <eventId> <orderId>
              ExternalBoundaryLab publish-bad <eventId>
              ExternalBoundaryLab consume-once
              ExternalBoundaryLab consume-hold
              ExternalBoundaryLab server
              ExternalBoundaryLab server-drop-first
              ExternalBoundaryLab dispatch-once
              ExternalBoundaryLab reconcile-once
              ExternalBoundaryLab provider-status <operationId>
              ExternalBoundaryLab inspect
              ExternalBoundaryLab inspect-dead
            """);
    }

    public static void main(String[] args)
            throws Exception {

        if (args.length == 0 || args.length > 3) {
            usage();
            return;
        }

        String mode = args[0];

        if ((mode.equals("publish") && args.length != 3)
                || ((mode.equals("publish-bad")
                     || mode.equals("provider-status"))
                    && args.length != 2)
                || (!mode.equals("publish")
                    && !mode.equals("publish-bad")
                    && !mode.equals("provider-status")
                    && args.length != 1)) {
            usage();
            return;
        }

        switch (mode) {
            case "server" -> runServer(false);
            case "server-drop-first" -> runServer(true);
            case "dispatch-once" -> dispatchOnce();
            case "reconcile-once" -> reconcileOnce();
            case "provider-status" ->
                    providerStatus(args[1]);

            default -> {
                try (com.rabbitmq.client.Connection broker =
                            rabbitFactory().newConnection();
                     Channel ch = broker.createChannel()) {

                    switch (mode) {
                        case "setup" -> setup(ch);

                        case "publish" ->
                                publish(
                                    broker, args[1], args[2],
                                    false);

                        case "publish-bad" ->
                                publish(
                                    broker, args[1],
                                    "synthetic-order", true);

                        case "consume-once" ->
                                consumeOne(ch, false);

                        case "consume-hold" ->
                                consumeOne(ch, true);

                        case "inspect" -> inspect(ch);
                        case "inspect-dead" -> inspectDead(ch);

                        default -> usage();
                    }
                }
            }
        }
    }
}
```

### 16.8 Giới hạn đã biết của code lab

- **Một dispatcher tại một thời điểm**, chưa có production-grade fencing token, heartbeat, worker pool hay multi-node recovery.
- `MAX_ATTEMPTS` đếm **các lần claim** ở code này (bao gồm reconcile queries), không chỉ số lần provider tạo side effect. Production cần counters riêng POST attempts, GET polls, overall deadlines.
- Backoff dùng delay xác định để dễ test, production thêm jitter, `Retry-After`, rate limiting, circuit breaker và provider-specific budgets.
- Tình huống GET 404 → PENDING chỉ đúng vì **mock provider có strong consistency** và stable key; provider thật có thể eventual consistency.
- Local H2 và provider H2 là hai transaction domains. Không có distributed commit, không có exactly-once tổng thể.
- `finishClaim` không có `claim_version`; old worker có thể overwrite state khi lease đã hết. Production phải thêm fencing/conditional versions như mục 9.4.
- Không có external auth/signing/PII handling, không giả lập event version migration, không triển khai full saga.
- DLQ source classic queue dùng at-most-once DLX và basicGet inspection có tác dụng lên delivery state.
- Không thực hiện full build/test trên máy tác giả khi viết nội dung; người học cần chạy lab trong môi trường thử nghiệm của mình.

## 17. Chạy lab theo từng failure scenario

### 17.1 Kết nối RabbitMQ test

**Bash:**

```bash
export RABBITMQ_HOST=127.0.0.1
export RABBITMQ_PORT=5672
export RABBITMQ_VHOST=/
export RABBITMQ_USER=lab-admin
read -r -s -p "RabbitMQ test password: " RABBITMQ_PASS
echo
export RABBITMQ_PASS
```

**PowerShell:**

```powershell
$env:RABBITMQ_HOST = "127.0.0.1"
$env:RABBITMQ_PORT = "5672"
$env:RABBITMQ_VHOST = "/"
$env:RABBITMQ_USER = "lab-admin"
$env:RABBITMQ_PASS = Read-Host "RabbitMQ test password"
```

Nếu dùng `guest/guest` trong RabbitMQ test localhost, có thể bỏ các biến USER/PASS để dùng default của lab; broker RabbitMQ mặc định thường chỉ cho guest kết nối từ loopback. Trong production không dùng password mặc định, không commit credentials trong Git.

### 17.2 Setup topology và local schema

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=setup

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect
```

Dự kiến nếu database/queues mới:

```text
RabbitMQ topology and LOCAL H2 schema ready.
Provider schema created in server mode.
lab.external.009.work.q Ready=0 consumers=0
lab.external.009.dead.q Ready=0 consumers=0
```

Nếu queue đã tồn tại với arguments không tương đương, broker có thể trả `406 PRECONDITION_FAILED`; **không xóa queue đang có data production để sửa**. Dùng vhost/prefix lab khác có kiểm soát.

### 17.3 Scenario A — local handoff thành công, external chưa chạy

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="publish evt-ship-001 order-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect
```

Ví dụ:

```text
PUBLISH CONFIRMED eventId=evt-ship-001 malformed=false
RECEIVED messageId=evt-ship-001 redelivered=false
LOCAL COMMIT: outbox created=true operationId=ship-evt-ship-001
ACK after durable handoff.
LOCAL REQUEST eventId=evt-ship-001 orderId=order-001 status=PENDING_EXTERNAL
OUTBOX op=ship-evt-ship-001 status=PENDING attempt=0
```

**PASS:** RabbitMQ source Ready giảm nhưng **local request chưa COMPLETED** và outbox PENDING. Đây là điểm cần hiểu nhất: **ACK sau durable intent không tương đương đối tác đã tạo vận đơn**.

### 17.4 Scenario B — provider chạy bình thường

Mở **terminal riêng 1**, tại thư mục Maven project, chạy:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=server
```

Giữ terminal server mở. Ở **terminal 2**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=dispatch-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="provider-status ship-evt-ship-001"
```

Kỳ vọng:

```text
POST operationId=ship-evt-ship-001 attempt=1
OUTBOX operationId=ship-evt-ship-001 state=DONE errorCode=null
LOCAL REQUEST ... status=COMPLETED providerRef=tracking-ship-evt-ship-001
PROVIDER GET statusCode=200
PROVIDER body={"operationId":"ship-evt-ship-001",...,"status":"SUCCEEDED"}
```

**PASS:** local outbox DONE sau remote terminal success, không đánh dấu COMPLETED ngay ở `consume-once`.

### 17.5 Scenario C — provider COMMIT nhưng HTTP response bị mất

Dừng server thường bằng Ctrl+C ở **terminal server**. Mở server lại ở chế độ **drop first**:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=server-drop-first
```

**Terminal 2:** dùng **event ID mới** để chắc chắn provider chưa từng thấy operation tương ứng:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="publish evt-ship-lost-001 order-lost-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=dispatch-once
```

Ở **terminal server**, kỳ vọng:

```text
REMOTE EFFECT COMMITTED operationId=ship-evt-ship-lost-001
then HTTP RESPONSE DROPPED
```

Ở **terminal dispatcher**, thường thấy:

```text
POST operationId=ship-evt-ship-lost-001 attempt=1
HTTP outcome UNKNOWN: IOException
OUTBOX operationId=ship-evt-ship-lost-001 state=RECONCILE
```

**Nếu Java HTTP client hoặc network stack retry POST trong cùng một call**, provider trả `200` cho cùng idempotency key và dispatcher có thể kết thúc ở DONE ngay. Điều đó **không làm duplicate side effect**. Để quan sát chính xác nhánh RECONCILE cần runtime không tự retry method này và/hoặc mô phỏng network failure tương ứng; không chỉnh provider operation ID để ép “lần hai”.

Khi outbox RECONCILE, chạy:

```bash
sleep 3

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=reconcile-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="provider-status ship-evt-ship-lost-001"
```

Kỳ vọng:

```text
GET provider status for ship-evt-ship-lost-001
OUTBOX operationId=ship-evt-ship-lost-001 state=DONE
LOCAL REQUEST ... status=COMPLETED
PROVIDER GET statusCode=200
```

**PASS:** remote effect đã tồn tại dù POST response mất; local status chỉ chuyển DONE sau **GET đối soát xác nhận**. Provider có đúng **một row** cho operation ID nhờ unique constraint. Không tạo một operation ID mới chỉ vì HTTP timeout.

### 17.6 Scenario D — ACK lost sau local COMMIT, không có thêm outbox

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="publish evt-ship-ack-001 order-ack-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-hold
```

Sau khi console in `LOCAL COMMIT` và `AFTER LOCAL COMMIT, BEFORE RabbitMQ ACK`, nhấn **Ctrl+C** thay vì Enter. Khi RabbitMQ nhận biết channel/connection đóng, delivery sẽ requeue.

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect
```

Kỳ vọng:

```text
RECEIVED messageId=evt-ship-ack-001 redelivered=true
LOCAL COMMIT: outbox created=false operationId=ship-evt-ship-ack-001
ACK after durable handoff.
```

**PASS:** dù RabbitMQ redeliver, local inbox và outbox mỗi bảng chỉ có một record cho event. Dispatcher vẫn có thể xử lý PENDING record. Nếu terminal/IDE stdin không tương tác, mode hold có thể kết thúc trước ACK do EOF; xem Ready/Unacked để xác định trạng thái.

### 17.7 Scenario E — malformed inbound message vào quarantine

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="publish-bad evt-ship-bad-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=inspect-dead
```

Expected log:

```text
PERMANENT messageId=evt-ship-bad-001 code=INVALID_JSON
DLQ messageId=evt-ship-bad-001
x-first-death-reason=rejected
```

**Không có outbox intent cho invalid message.** `inspect-dead` requeue message trong DLQ thay vì ACK/xóa, nhưng không phải read-only; **không dùng trên quarantine production**.

### 17.8 Scenario F — provider unavailable từ đầu

Dừng mock provider, publish event mới, consume, dispatch:

```bash
mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args="publish evt-ship-down-001 order-down-001"

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=consume-once

mvn -q compile exec:java \
  -Dexec.mainClass=demo.ExternalBoundaryLab \
  -Dexec.args=dispatch-once
```

Khi connect thất bại, lab vẫn phân loại POST outcome **UNKNOWN** để giữ tính bảo thủ và đưa outbox RECONCILE. Sau khi server trở lại, `reconcile-once` thường GET 404 (mock strongly consistent) và chuyển về PENDING với delay. Tiếp tục `dispatch-once` cùng operation ID sau khi đến hạn.

**Không bỏ outbox record** khi provider unavailable. Đừng sửa status trực tiếp từ RECONCILE thành DONE chỉ vì RabbitMQ queue trống.

### 17.9 PowerShell chạy trên Windows

```powershell
mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=setup"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=publish evt-ship-001 order-001"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=consume-once"

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=inspect"

# Terminal server riêng:
mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=server-drop-first"

# Terminal dispatcher riêng:
mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=dispatch-once"

Start-Sleep -Seconds 3

mvn -q compile exec:java "-Dexec.mainClass=demo.ExternalBoundaryLab" "-Dexec.args=reconcile-once"
```

Trong `cmd.exe` hoặc PowerShell, cú pháp nối dòng và quoting khác Bash. Những lệnh PowerShell trên dùng **một dòng mỗi command** và quote giá trị `-Dexec.args=...` để tránh Maven nhận sai tham số.

### 17.10 Bảng nghiệm thu

| Scenario | RabbitMQ | Local H2 | Provider H2 | PASS khi |
|---|---|---|---|---|
| New inbound event | ACK sau COMMIT | Inbox + request + outbox PENDING | Chưa có | Không bỏ mất intent và chưa đánh dấu COMPLETED. |
| Normal dispatch | Không đổi | Outbox DONE, request COMPLETED | Một operation SUCCEEDED | Provider đã xác nhận terminal result. |
| Remote commit, lost response | Inbound đã ACK | RECONCILE rồi DONE | Một operation SUCCEEDED | GET status xác nhận, không tạo effect trùng. |
| ACK lost, broker redelivery | Giao E1 lần nữa, ACK mới | Một inbox/outbox record duy nhất | Chưa nhất thiết có | `outbox created=false` cho duplicate. |
| Malformed event | Reject(false) qua DLX | Không inbox/outbox | Không có | DLQ có reason rejected. |
| Provider down | Inbound đã ACK durable handoff | PENDING/RECONCILE còn đó | Chưa có | Có thể retry sau phục hồi, không mất intent. |
| Same operation repeated POST | Không liên quan inbound | Vẫn một outbox | Một row theo unique operationId | Provider trả original result/idempotent. |

**Nhiều lần chạy:** hai H2 databases là file bền vững, queues cũng durable nên số records/Ready có thể không bằng giá trị tuyệt đối trong bảng. Dùng event IDs mới và đọc từng operation. Không xóa shared queues/DB để “làm sạch” khi chưa chắc chúng là của riêng mình.

## 18. Spring AMQP: consumer chỉ commit durable intent

Spring AMQP có thể quản lý consumer connection, listener container, RabbitTemplate và exception handling. Tuy nhiên, **Spring `@Transactional` không tự bao HTTP call hoặc RabbitMQ ACK vào một database transaction**. Hãy dùng `@Transactional` cho local DB writes và tách external dispatcher.

### 18.1 Topology với broker DLX/quarantine

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ShipmentTopologyConfig {

    @Bean
    DirectExchange shipmentDeadExchange() {
        return new DirectExchange(
                "lab.external.009.spring.dead.x",
                true, false);
    }

    @Bean
    Queue shipmentDeadQueue() {
        return QueueBuilder.durable(
                "lab.external.009.spring.dead.q").build();
    }

    @Bean
    Binding shipmentDeadBinding(
            Queue shipmentDeadQueue,
            DirectExchange shipmentDeadExchange) {

        return BindingBuilder.bind(shipmentDeadQueue)
                .to(shipmentDeadExchange)
                .with("invalid");
    }

    @Bean
    Queue shipmentWorkQueue() {
        return QueueBuilder.durable(
                "lab.external.009.spring.work.q")
                .deadLetterExchange(
                    "lab.external.009.spring.dead.x")
                .deadLetterRoutingKey("invalid")
                .build();
    }
}
```

Đây là các **names riêng** để không xung đột topology Java lab. RabbitAdmin/AmqpAdmin có thể auto-declare nếu được cấu hình và được cấp quyền. Với production, ưu tiên RabbitMQ **policies** để cấu hình DLX động; `x-dead-letter-*` từ queue arguments có thể khó sửa sau khi queue tồn tại (`406 PRECONDITION_FAILED` khi redeclare không tương đương).

### 18.2 Listener MANUAL, ACK sau service transaction

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.dao.DataAccessException;
import org.springframework.stereotype.Component;

@Configuration
class ShipmentListenerConfig {

    @Bean("shipmentManualFactory")
    SimpleRabbitListenerContainerFactory manualFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory f =
                new SimpleRabbitListenerContainerFactory();

        f.setConnectionFactory(connectionFactory);
        f.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        f.setPrefetchCount(5);
        f.setConcurrentConsumers(2);
        return f;
    }
}

@Component
class ShipmentInboundListener {

    private final ShipmentDecoder decoder;
    private final ShipmentHandoffService service;

    ShipmentInboundListener(
            ShipmentDecoder decoder,
            ShipmentHandoffService service) {

        this.decoder = decoder;
        this.service = service;
    }

    @RabbitListener(
            queues="lab.external.009.spring.work.q",
            containerFactory="shipmentManualFactory")
    public void onMessage(Message msg, Channel channel)
            throws IOException {

        long tag = msg.getMessageProperties()
                .getDeliveryTag();

        try {
            ShipmentRequested event =
                    decoder.validate(msg.getBody(),
                        msg.getMessageProperties().getMessageId());

            String fingerprint =
                    decoder.fingerprint(msg.getBody());

            // Service ở BEAN KHÁC: @Transactional COMMIT
            // trước khi method return thành công.
            service.acceptOnce(event, fingerprint);

            // Đã có durable intent trong database,
            // chưa nhất thiết có remote shipment.
            channel.basicAck(tag, false);

        } catch (PermanentShipmentException permanent) {
            channel.basicReject(tag, false);

        } catch (DataAccessException transientDb) {
            // Minh họa: requeue một lần; production cần
            // delayed retry/backoff/budget/circuit breaker.
            channel.basicNack(tag, false, true);
        }
    }
}
```

**Các types `ShipmentDecoder`, `ShipmentRequested`, `ShipmentHandoffService`, `PermanentShipmentException` là hợp đồng minh họa** của ứng dụng, chưa phải project Spring Boot chạy hoàn chỉnh. Khi triển khai cần phân loại exception đầy đủ, không để MANUAL ACK lỗi nằm Unacked vô hạn, và kiểm thử container behavior cho cả errors ngoài hai catch.

### 18.3 Service `@Transactional` thực hiện inbox + outbox

Ví dụ PostgreSQL dùng `JdbcTemplate`:

```java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ShipmentRequested(
        String eventId, String orderId) {}

class PermanentShipmentException extends RuntimeException {
    PermanentShipmentException(String message) {
        super(message);
    }
}

@Service
public class ShipmentHandoffService {

    private static final String HANDLER =
            "shipment-external-handoff-v1";

    private final JdbcTemplate jdbc;

    ShipmentHandoffService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean acceptOnce(
            ShipmentRequested event,
            String payloadHash) {

        String opId = "ship-" + event.eventId();
        String requestJson = """
            {"operationId":"%s","orderId":"%s"}
            """.formatted(opId, event.orderId()).trim();

        // Các IDs đã được decoder validate trước;
        // production dùng JSON serializer + prepared params.
        int inserted = jdbc.update("""
                INSERT INTO consumer_inbox(
                    handler_name, event_id, body_sha256
                ) VALUES (?,?,?)
                ON CONFLICT (handler_name,event_id)
                DO NOTHING
                """,
                HANDLER, event.eventId(), payloadHash);

        if (inserted == 0) {
            List<String> hashes = jdbc.query("""
                    SELECT body_sha256 FROM consumer_inbox
                    WHERE handler_name=? AND event_id=?
                    """,
                    (rs, row) -> rs.getString(1).trim(),
                    HANDLER, event.eventId());

            if (hashes.size() != 1) {
                throw new IllegalStateException(
                        "Inbox row not visible");
            }

            if (!payloadHash.equals(hashes.get(0))) {
                throw new PermanentShipmentException(
                        "EVENT_ID_COLLISION");
            }

            // Production: assert matching outbox intent
            // also exists before accepting dedupe.
            return false;
        }

        jdbc.update("""
                INSERT INTO shipping_requests(
                    event_id,order_id,status
                ) VALUES (?,?,'PENDING_EXTERNAL')
                """,
                event.eventId(), event.orderId());

        jdbc.update("""
                INSERT INTO external_outbox(
                    operation_id,event_id,
                    body_sha256,request_json,
                    status,next_attempt_at
                ) VALUES (?,?,?,CAST(? AS jsonb),'PENDING',now())
                """,
                opId, event.eventId(),
                payloadHash, requestJson);

        // Không HTTP call ở đây. Transaction COMMIT
        // sau khi method return qua Spring proxy.
        return true;
    }
}
```

Ví dụ Spring này dựa trên **PostgreSQL DDL ở mục 7**, nơi outbox có cột `body_sha256` và `request_json jsonb`. Trong khi đó **H2 lab ở mục 14 dùng cột `request_sha256`** để lưu fingerprint của request gọi provider. Hai lựa chọn minh họa khác nhau: khi triển khai cần thống nhất xem hash là của **incoming event** hay **external request**, kiểm tra đúng identity/payload và đồng bộ DDL với code. Cú pháp `CAST(? AS jsonb)` là PostgreSQL, không dùng nguyên xi với H2.

**Quan trọng về transaction:** `@Transactional` phải được thực thi bởi **đúng `PlatformTransactionManager`** của database chứa inbox/business/outbox và được gọi qua Spring proxy. Không tự gọi `this.acceptOnce(...)` trong cùng bean rồi nghĩ annotation vẫn hoạt động. Exception runtime rollback mặc định; checked exceptions và custom rollback rules phải kiểm tra theo Spring configuration.

**Giới hạn snippet:** Trong duplicate branch, production cần verify **cả durable outbox intent và local request** như Java lab `verifyHandoff`, không chỉ hash. Không dùng một snippet rút gọn để tuyên bố bảo đảm khi có corrupt/missing rows.

### 18.4 Scheduled dispatcher: tách transaction claim và HTTP

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ShipmentOutboxPoller {

    private final OutboxClaimService claimService;
    private final ShippingProviderClient provider;
    private final OutboxFinalizer finalizer;

    ShipmentOutboxPoller(
            OutboxClaimService claimService,
            ShippingProviderClient provider,
            OutboxFinalizer finalizer) {

        this.claimService = claimService;
        this.provider = provider;
        this.finalizer = finalizer;
    }

    @Scheduled(fixedDelay = 1000)
    public void pollOnce() {
        // claimDue() là method @Transactional trong BEAN khác:
        // claim row + lease + COMMIT trước HTTP.
        OutboxClaim claim = claimService.claimDue();

        if (claim == null) {
            return;
        }

        try {
            // Không có database transaction mở ở đây.
            ProviderOutcome outcome =
                    provider.postOrQueryByOperationId(claim);

            // finalizer được gọi qua Spring proxy, @Transactional
            // cập nhật outbox + local status nguyên tử.
            finalizer.recordOutcome(claim, outcome);

        } catch (ProviderOutcomeUnknownException unknown) {
            finalizer.markForReconciliation(claim);

        } catch (RuntimeException unexpected) {
            finalizer.markForReviewOrRetry(claim, unexpected);
        }
    }
}
```

Các types `OutboxClaimService`, `ShippingProviderClient`, `OutboxFinalizer`, `OutboxClaim`, `ProviderOutcome` và exception là **interfaces/services ứng dụng cần xây dựng**. Scheduled processing yêu cầu enable scheduling theo Spring Boot setup; ngoài ra cần distributed locking/claim versions/lease expiry cho multi-instance, không chạy nhiều scheduled pollers cùng operation mà thiếu fencing.

### 18.5 Spring transaction không thể rollback remote side effect

Ngay cả khi `ShipmentHandoffService.acceptOnce` dùng `@Transactional`, provider HTTP call nằm ở service khác sau COMMIT. Nếu provider response mất, `OutboxFinalizer` không thể “rollback” provider DB. Nó phải cập nhật local outbox thành RECONCILE và chạy status query.

**Spring `AcknowledgeMode.AUTO` khác Java Client `autoAck=true`:** Spring AUTO thường ACK sau listener thành công; Java Client autoAck=true là no-ack khi delivery được gửi. Với MANUAL listener, code phải settle delivery phù hợp sau transaction; không tự nghĩ database rollback sẽ tự settle RabbitMQ.

## 19. Quan sát trên RabbitMQ, database và provider

### 19.1 Management UI

Vào RabbitMQ Management UI (thường `http://127.0.0.1:15672` trên broker test) → **Queues and Streams**, chọn đúng vhost và source `lab.external.009.work.q`.

| Dấu hiệu | Cách diễn giải |
|---|---|
| Source Ready giảm sau `consume-once` | Delivery đã được ACK sau local durable handoff. **Không** có nghĩa HTTP provider đã thành công. |
| Source Unacked tăng | Consumer đang xử lý hoặc đã crash/ACK chậm; xem channel/connection. |
| DLQ Ready tăng | Invalid payload/collision bị reject, hoặc trigger dead-letter khác. |
| Publish/Deliver/Ack rates | Cho biết broker flow, **không** phải outbox completion. |
| Publisher confirm latency | Độ trễ broker xác nhận publish, khác HTTP response latency. |
| Quorum source delivery limit (nếu dùng quorum) | Có thể dead-letter khi repeated delivery failure, không đại diện POST attempts của dispatcher. |
| Dead-letter exchange/binding | Cần kiểm tra nếu permanent message biến mất mà DLQ không tăng. |

### 19.2 RabbitMQ CLI

```bash
rabbitmqctl version

rabbitmqctl list_queues -p / \
  name type arguments policy \
  messages_ready messages_unacknowledged messages consumers

rabbitmqctl list_exchanges -p / name type durable

rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key
```

Nếu RabbitMQ chạy Docker container tên `rabbitmq-lab`:

```bash
docker exec rabbitmq-lab rabbitmqctl list_queues -p / \
  name type messages_ready messages_unacknowledged messages
```

Tên một số CLI fields thay đổi theo broker version; kiểm tra `rabbitmqctl help list_queues` nếu cần. Không chạy commands sửa queue/policy production chỉ để quan sát.

### 19.3 Management HTTP API

Vhost `/` URL-encode thành `%2F`:

```bash
curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.external.009.work.q"

curl --user lab-admin \
  "http://127.0.0.1:15672/api/queues/%2F/lab.external.009.dead.q"
```

Ví dụ JSON rút gọn:

```json
{
  "name": "lab.external.009.work.q",
  "vhost": "/",
  "type": "classic",
  "messages_ready": 0,
  "messages_unacknowledged": 0,
  "consumers": 0
}
```

Số liệu minh họa, không phải snapshot thật. Management API yêu cầu quyền phù hợp. **Không dùng** `/api/queues/.../get` để “peek” production không tác dụng phụ: đó là operation lấy delivery và có thể ACK/requeue/thay đổi state theo tham số.

### 19.4 Quan sát hai loại backlog khác nhau

```text
RabbitMQ source backlog:
  messages_ready
  messages_unacknowledged
  oldest ready age / redelivery

Local outbox backlog:
  PENDING count / oldest age
  IN_FLIGHT count / expired leases
  RECONCILE count / oldest unknown duration
  NEEDS_REVIEW count / incident owner
  DONE count / provider terminal result

Provider:
  operation status by stable ID
  duplicate/idempotency hit rate
  HTTP p95/p99
  429/5xx/timeouts
  consistency lag, idempotency-key TTL
```

**Một backlog bằng 0 không chứng minh backlog còn lại bằng 0.** Consumer nhanh có thể drain RabbitMQ trong vài phút, trong khi external provider outage làm outbox PENDING hoặc RECONCILE tăng hàng giờ.

### 19.5 Metric/alert khuyến nghị

| Metric đề xuất | Dùng để phát hiện |
|---|---|
| `inbound_consumer_handoff_commits_total` | Số events có local intent bền vững. |
| `inbound_consumer_duplicate_total` | Broker redelivery hoặc producer retry được inbox dedupe. |
| `inbound_consumer_event_collision_total` | Same event ID khác body; lỗi integrity. |
| `inbound_consumer_ack_failure_total` | ACK lost/channel errors; có thể redelivery. |
| `external_outbox_pending_total` | Backlog chưa gọi provider. |
| `external_outbox_pending_oldest_age_seconds` | Worker dừng hoặc throughput không đủ. |
| `external_outbox_reconcile_total` | Số operations có outcome UNKNOWN/nonterminal. |
| `external_outbox_reconcile_oldest_age_seconds` | External unknown quá SLO, cần incident. |
| `external_outbox_inflight_lease_expired_total` | Worker crash hoặc network/lease timeout bất thường. |
| `external_outbox_needs_review_total` | Những operation không thể tự quyết định. |
| `external_post_attempts_total` | Số HTTP POST attempts (khác RabbitMQ deliveries). |
| `external_http_timeout_total` / `external_http_5xx_total` | Provider/network bất ổn. |
| `external_provider_status_query_total` | Chi phí reconciliation. |
| `external_provider_idempotency_replay_total` | POST cùng key được provider dedupe. |
| `external_outbox_done_latency_seconds` | Từ local handoff tới provider terminal success. |
| `external_state_mismatch_total` | Local DONE nhưng provider không có effect, hoặc ngược lại. |
| `provider_idempotency_key_expiry_risk_total` | Outbox chưa DONE gần/vượt provider TTL window. |
| `outbox_stale_claim_finalize_total` | Worker cũ định ghi state sau khi bị reclaim. |

Tên metric **mang tính gợi ý**, không khẳng định RabbitMQ/exporter/SDK phát sẵn tất cả series với đúng tên. Tránh label `eventId`/`orderId`/`operationId` trực tiếp trong Prometheus, vì cardinality và privacy; dùng structured logs/traces có quyền truy cập.

### 19.6 Correlation qua bốn boundaries

Một structured log nên ghi:

```json
{
  "eventId": "evt-ship-001",
  "operationId": "ship-evt-ship-001",
  "handler": "external-shipment-v1",
  "phase": "RECONCILE",
  "localOutboxStatus": "RECONCILE",
  "httpStatus": null,
  "errorCode": "HTTP_IO_UNKNOWN",
  "providerStatus": "SUCCEEDED",
  "retryAttempt": 1,
  "outcome": "REMOTE_CONFIRMED_AFTER_QUERY"
}
```

Đây là ví dụ. Không log bearer tokens, raw sensitive request bodies hay thông tin khách hàng từ provider. `eventId` là correlation stable, không tự chứng minh identity nếu producer có thể giả mạo.

## 20. Runbook xử lý kết quả HTTP không xác định

### 20.1 Khi nhận alert RECONCILE tăng

1. Xác định **provider**, endpoint, operation type, vhost/queue và time window.
2. Kiểm tra local `external_outbox`: operation ID, original payload fingerprint, trạng thái, attempt count, lease expiry, next attempt, last error code.
3. Xem provider API/status endpoint/portal/settlement records theo **cùng operation ID/business reference**.
4. Tách loại failure: network timeout, 202 pending, 409 conflict, 429 rate-limit, 5xx, provider auth/config, local DB finalize failure.
5. **Không đổi operation ID** để retry khi còn nghi ngờ provider đã thực hiện.
6. Với provider status terminal success đúng operation/payload: mark DONE + cập nhật local state trong **một DB transaction**.
7. Với provider status pending: tiếp tục polling hoặc callback/webhook theo documented SLA; chưa mark DONE.
8. Với status 404: xem consistency model. Nếu API eventual, chờ cửa sổ an toàn; không dùng 404 sớm làm kết luận chưa có effect.
9. Với ID collision/status mismatch: NEEDS_REVIEW và incident, không silent ACK/done.
10. Nếu quá budget/key TTL hoặc provider không có status query: **escalate manual review**, đối soát sổ sách/đối tác/saga; không tự động POST không hạn chế.

### 20.2 Khi local outbox vẫn PENDING lâu

- Kiểm tra dispatcher có chạy hay bị dừng/CI/deploy lỗi.
- Kiểm tra `next_attempt_at` có nằm trong tương lai do backoff hoặc clock skew không.
- Kiểm tra worker claim lease và DB locks/connection pool.
- Kiểm tra quotas theo partner/tenant, rate limiter và circuit breaker.
- Kiểm tra local DB disk/resource alarms, H2 file lock trong lab và PostgreSQL HA trong production.
- Nếu queue inbound đã ACK và empty, **đừng nghĩ** không còn pending business work.

### 20.3 Khi provider đã DONE nhưng local chưa DONE

Có thể worker chết sau remote success trước local finalization, hoặc local DB UPDATE lỗi. Không gọi lại với new key. Dùng status query bằng existing operation ID để đồng bộ local DONE. Nếu local database đang không sẵn sàng, giữ durable outbox IN_FLIGHT/RECONCILE, retry local finalize sau recovery.

### 20.4 Khi provider có hai effects

Kiểm tra:

- Operation IDs có khác nhau dù cùng logical event không?
- Producer có tạo `eventId` mới cho retry không?
- Provider idempotency TTL đã hết chưa?
- HTTP POST có đi đến **hai partner accounts/tenants** làm key scope khác không?
- Provider có lưu key **trong cùng transaction** với effect không?
- Dispatcher có implement lease/fencing nhưng quên provider idempotency không?
- Có manual redrive/corrected payload tạo operation mới mà không audit không?

Cần business remediation như hủy vận đơn/hoàn tiền/đối soát, không chỉ xóa một record local để che giấu.

### 20.5 Khi RabbitMQ có repeated redelivery

Nếu `basicAck` thất lạc sau local handoff, consumer duplicate path phải kiểm tra inbox/outbox và ACK mà không tạo thêm ý định. Nếu local DB COMMIT timeout UNKNOWN, không ACK theo phỏng đoán; redelivery sẽ đối soát unique key. Nếu redelivery hot-loop vì DB outage, dừng/pause consumer và thiết kế retry backoff, không tăng prefetch vô hạn.

### 20.6 Đối soát dữ liệu định kỳ

Một số read-only SQL ví dụ PostgreSQL:

```sql
-- Inbox đã xử lý nhưng thiếu local outbox intent:
SELECT i.handler_name, i.event_id
FROM consumer_inbox i
LEFT JOIN external_outbox o
  ON o.event_id=i.event_id
WHERE i.handler_name='shipment-external-handoff-v1'
  AND o.event_id IS NULL;

-- Local request completed nhưng outbox không DONE:
SELECT r.event_id, r.status, o.status AS outbox_status
FROM shipping_requests r
JOIN external_outbox o ON o.event_id=r.event_id
WHERE r.status='COMPLETED'
  AND o.status <> 'DONE';

-- Lease quá hạn có khả năng worker crash:
SELECT operation_id, status, lease_until
FROM external_outbox
WHERE status='IN_FLIGHT' AND lease_until < now();

-- Operations chưa hoàn tất lâu nhất:
SELECT operation_id, status, next_attempt_at, updated_at
FROM external_outbox
WHERE status IN ('PENDING','IN_FLIGHT','RECONCILE',
                 'NEEDS_REVIEW')
ORDER BY updated_at
LIMIT 100;
```

Nếu hệ thống có nhiều outbox operation cho **một event**, phép JOIN trên `event_id` phải có thêm **operation type/scope**. Đừng áp nguyên truy vấn đối soát một-operation-per-event này cho multi-action saga mà không điều chỉnh domain schema.

## 21. Bảo mật, tài nguyên và lưu trữ

### 21.1 Không giữ DB transaction qua network

Một HTTP request lâu trong transaction có thể giữ:

- PostgreSQL connections và row/unique-index locks.
- Application worker threads và RabbitMQ Unacked deliveries.
- Transaction locks làm những events khác chờ.
- Memory buffers, circuit breaker slots, retry queues và HTTP pool.

Thiết kế claim/COMMIT trước HTTP và finalize/COMMIT sau HTTP giúp giới hạn DB transaction duration. Với nhiều dispatchers cần fencing/leases và bounded concurrency, không chỉ “tách method” mà vẫn giữ Spring transaction context vô tình qua HTTP.

### 21.2 Security boundaries

- HTTP TLS/identity/authn/authz của provider, không chỉ có `Idempotency-Key` (idempotency không phải credential).
- Whitelist egress endpoint; không để untrusted message body quyết định URL gọi ra mạng gây SSRF.
- Restrict RabbitMQ vhost permissions (publisher vs consumer vs administrator).
- Database runtime role chỉ SELECT/INSERT/UPDATE cần thiết; không cho quyền xóa hàng loạt production.
- Outbox `request_json` có thể chứa address/phone/payment metadata; encrypt and retain theo policy.
- Secret manager, rotation, request signature nếu provider yêu cầu; không đưa bearer tokens vào DLQ/logs.
- Consumer validate tenant/account/order ID từ identity đáng tin cậy, không tin tùy ý dữ liệu do client cung cấp.
- Audit mọi manual redrive/compensation với operator, rationale và before/after states.

### 21.3 Retention của inbox, outbox và provider keys

| Dữ liệu | Thời gian giữ phải xét |
|---|---|
| Consumer inbox dedupe keys | Toàn bộ broker redelivery, DLQ replay, producer retry và disaster recovery horizon. |
| Outbox PENDING/RECONCILE/NEEDS_REVIEW | Cho tới khi đã xử lý/đối soát có bằng chứng; không xóa do “quá cũ” mà không audit. |
| Outbox DONE | Theo business audit/retention; cần vẫn bảo vệ idempotency nếu có khả năng replay. |
| Provider idempotency keys | Provider TTL có thể khác local retention; không giả định provider nhớ mãi. |
| Provider operation/status records | Theo contract, settlement/audit và khả năng query. |
| Raw request/error logs | Privacy/security retention, tối thiểu hóa dữ liệu và phân quyền. |

Một failure case nguy hiểm: **outbox PENDING còn tồn tại 90 ngày nhưng provider dedupe key chỉ được giữ 24 giờ**. Tự động POST lại sau 90 ngày có thể tạo effect trùng, dù local operation ID không đổi. Cần manual reconciliation, ngưỡng dừng và provider-specific retention policy.

### 21.4 Rate limits và fairness

Một đối tác vận chuyển có giới hạn 100 RPS. Dispatcher cần limit concurrency/in-flight và backoff nếu 429; không đổ toàn bộ backlog sau outage vào API cùng lúc. Nếu nhiều tenants dùng chung provider, cần per-tenant fairness/quotas để không để một tenant chiếm hết worker slots.

### 21.5 Clock skew, lease và failover

- Dựa vào DB-generated timestamps khi claim nếu nhiều app nodes có clock skew lớn.
- Lease > HTTP deadline với margin, có heartbeat/fencing khi call dài.
- Worker failover sau POST có thể gây resend; provider idempotency vẫn bắt buộc.
- Khi điều chỉnh `IN_FLIGHT` → `RECONCILE`, không làm mất event ID/operation ID.
- DB replication failover có thể làm mất vừa-COMMIT nếu durability settings không bảo đảm yêu cầu; cần cấu hình HA và consistency theo SLO thực tế.
- Không dùng cache/local memory làm nguồn sự thật duy nhất của outbox.

## 22. Bảng lỗi thường gặp và cách chẩn đoán

| Triệu chứng/nhận định sai | Giải thích nguyên nhân | Hướng xử lý |
|---|---|---|
| `@Transactional` đã rollback nhưng provider vẫn tạo vận đơn | Remote HTTP không tham gia transaction DB local. | Inbox + outbox + idempotency/status query; compensation nếu cần. |
| ACK RabbitMQ xong nhưng chưa thấy vận đơn | ACK sau durable handoff, outbox vẫn PENDING/RECONCILE. | Kiểm tra outbox oldest age/dispatcher, không suy workflow đã hoàn tất. |
| Provider tạo 2 vận đơn sau POST timeout | Retry dùng operation ID mới hoặc provider không dedupe. | Stable key, provider idempotency contract, reconcile/migrate partner. |
| Outbox DONE nhưng remote không có operation | Mark DONE chỉ từ HTTP 200 không verify body/status, hoặc fake provider response. | Verify operation ID, terminal state, tenant, provider ref và audit. |
| HTTP 202 bị coi là thành công cuối | 202 thường chỉ nhận xử lý bất đồng bộ. | Poll/webhook terminal state rồi mới DONE. |
| HTTP 409 bị coi là duplicate success | Có thể là payload collision/business conflict. | Query provider key + verify payload/operation, NEEDS_REVIEW nếu mismatch. |
| HTTP timeout bị đánh dấu FAILED chắc chắn | Timeout không chứng minh side effect không xảy ra. | RECONCILE/status query, không cấp key mới. |
| HTTP 500 sau provider COMMIT | Backend có thể commit rồi lỗi trong response path. | Giữ UNKNOWN, query original operation ID. |
| GET status 404 rồi POST lại, tạo trùng | Provider eventual consistency hoặc key TTL hết. | Chờ consistency window, provider-specific status protocol, manual review. |
| Consumer tạo hai outbox intents khi ACK lost | Inbox marker ngoài transaction hoặc không unique; producer dùng event ID mới. | One DB transaction + unique event ID + stable operation mapping. |
| Consumer thấy inbox marker nhưng thiếu outbox | Marker đã commit trước outbox, hoặc corruption/cleanup. | Reconcile integrity, không ACK như duplicate bình thường. |
| Local order được đánh dấu COMPLETED trước HTTP | Business state machine nhầm ACK handoff với provider completion. | Dùng PENDING_EXTERNAL/RECONCILE/COMPLETED tách biệt. |
| Outbox PENDING lâu nhưng RabbitMQ Ready=0 | Consumer đã ACK rồi, dispatcher chưa chạy/provider down. | Theo dõi cả outbox và RabbitMQ. |
| Outbox IN_FLIGHT vĩnh viễn sau worker crash | Không có lease expiry/recovery worker. | Lease timeout → RECONCILE, query provider. |
| Worker A cũ ghi PENDING sau worker B đã DONE | Thiếu fencing/claim_version. | Finalize WHERE claim_version=?, bảo vệ transitions. |
| Hàng chục workers cùng POST O1 | Claim không atomic hoặc lease timeout/reclaimer race. | DB locking/conditional UPDATE, provider idempotency và fencing. |
| 429 liên tục gây storm | Không dùng Retry-After, thiếu rate limiter/backoff. | Quota/concurrency cap, circuit breaker và jitter. |
| Database pool cạn khi partner chậm | Giữ `@Transactional` mở xuyên HTTP. | Claim COMMIT trước HTTP, finalize transaction mới. |
| NACK requeue=true liên tục khi local DB down | Không có delayed retry/pause. | Bounded retry, breaker, source backpressure; không hot loop. |
| Publisher confirm ACK tưởng đã hoàn tất external | Nhầm broker confirmation với provider result. | Phân biệt bốn boundaries, theo dõi outbox DONE. |
| Provider idempotency key hết hạn nhưng outbox vẫn retry | Dedupe horizon không khớp retention/replay. | Key-expiry policy, reconciliation/manual review. |
| Outbox DONE chưa có updated local business state | Finalize thành hai transactions hoặc failure giữa writes. | Update DONE và business COMPLETED cùng DB transaction. |
| Local DB COMMIT timeout rồi consumer ACK | Đoán outcome, nguy cơ bỏ mất intent. | Để redelivery, verify unique inbox/outbox. |
| Duplicate `eventId` với payload khác bị ACK | Code không validate fingerprint/contract. | EVENT_ID_COLLISION → quarantine/incident. |
| Quarantine DLQ rỗng dù reject(false) | DLX missing/binding sai/target đang consume/at-most-once loss. | Kiểm tra source arguments/policy, routing, logs, DLQ Unacked. |
| Provider status API cũng không hoạt động | Không có đủ thông tin quyết định remote outcome. | NEEDS_REVIEW, reconcile offline/portal/billing, không auto replay. |
| Compensate xong vẫn còn side effect | Compensation không phải transaction rollback. | Saga audit, compensation state, manual resolution. |
| Email đã gửi hai lần dù inbox unique | Dispatcher retries remote không có provider idempotency. | Stable operation ID, status query nếu có, chấp nhận/rào rủi ro. |
| Spring service transaction không COMMIT như dự kiến | Self-invocation, wrong transaction manager, async work ngoài transaction. | Service bean proxy riêng, integration tests, correct datasource. |
| Restart mock provider khiến state mất | Dùng in-memory DB thay vì file DB hoặc chạy sai working directory. | H2 file URL, working directory cố định; không xóa DB file khi test recovery. |
| `server-drop-first` không ra RECONCILE | Operation đã tồn tại, hoặc HTTP client tự retry same key và nhận 200. | Dùng event ID mới, xem provider log và outbox; không sửa key để tạo trùng. |

### 22.1 Phân tích sự cố theo một đường đi

```mermaid
flowchart TD
    A["Business shipment chưa hoàn tất"] --> B{"Inbox/outbox đã COMMIT?"}
    B -->|"Chưa"| C["Xem RabbitMQ Ready/Unacked\nDB rollback, DLQ, retry"]
    B -->|"Có"| D{"Outbox status?"}
    D -->|"PENDING"| E["Worker, lease, next_attempt,\nprovider capacity"]
    D -->|"IN_FLIGHT"| F["Lease expired? Claim fencing?\nWorker/network logs"]
    D -->|"RECONCILE"| G["GET provider status bằng operationId"]
    D -->|"NEEDS_REVIEW"| H["Owner/incident/manual approval"]
    D -->|"DONE"| I["Verify local COMPLETED\nprovider ref/ledger"]
    G -->|"SUCCEEDED"| J["Atomic finalize DONE"]
    G -->|"PENDING"| K["Continue status polling"]
    G -->|"NOT_FOUND / unknown"| L["Contract consistency/TTL\nsafe resend hoặc manual"]
```

## 23. Bài tập thực hành và tình huống thiết kế

### Bài tập A — Ba ranh giới khác nhau

Vẽ timeline cho một event với các bước publisher confirm, RabbitMQ delivery, PostgreSQL COMMIT, consumer ACK, HTTP POST, provider COMMIT và HTTP response. Đánh dấu **những bước nào có transaction atomic với nhau**.

**PASS:** không gộp ACK RabbitMQ hoặc HTTP provider vào local database transaction; giải thích ít nhất hai cửa sổ crash.

### Bài tập B — Tránh ACK quá sớm

Cho handler:

```java
channel.basicAck(tag, false);
partner.createShipment(orderId);
localDatabase.insertShipment(orderId);
```

Hãy chỉ ra các cửa sổ mất việc, vì sao không chỉ đảo ACK xuống cuối là đủ, và thiết kế lại với inbox + outbox.

**PASS:** COMMIT local intent rồi ACK; external operation xử lý riêng bằng stable operation ID và reconciliation.

### Bài tập C — Provider commit nhưng response thất lạc

1. Chạy `server-drop-first`.
2. Publish `evt-homework-lost-001` rồi `consume-once`.
3. Chạy `dispatch-once`, quan sát provider log và local state.
4. Nếu outbox RECONCILE, chạy `reconcile-once` sau backoff.
5. Kiểm tra `provider-status ship-evt-homework-lost-001`.
6. Đối chiếu local DONE và provider một operation duy nhất.

**PASS:** không tạo operation ID mới; GET xác nhận remote success; ACK inbound đã diễn ra sau local handoff, không chờ GET.

### Bài tập D — ACK lost sau DB COMMIT

1. Publish `evt-homework-ack-001`.
2. Chạy `consume-hold`; sau COMMIT nhấn Ctrl+C.
3. Chờ broker requeue, dùng `consume-once`.
4. Kiểm tra local inbox/outbox chỉ một record.
5. Giải thích vì sao `redelivered=true` không phải unique ID.

**PASS:** duplicate inbound không tạo thêm outbox intent.

### Bài tập E — Provider không hỗ trợ idempotency

Partner chỉ có `POST /shipments`, không có GET status hay idempotency key. HTTP timeout sau POST.

Hãy trả lời: có thể bảo đảm không tạo hai vận đơn mà vẫn tự động retry vô hạn không? Thiết kế business reference, reconciliation portal, manual approval, saga compensation nếu có, điều kiện dừng automatic retry.

**PASS:** thừa nhận giới hạn và nêu rõ khi nào cần manual review hoặc đổi contract/provider.

### Bài tập F — HTTP 202 và eventual consistency

Provider trả 202, sau đó GET status 404 trong 2 giây đầu, nhưng shipment được tạo thành công sau 10 giây.

1. Vì sao không được xem 202 là terminal success?
2. Vì sao GET 404 sớm không đủ căn cứ POST lại?
3. Đặt state RECONCILE/poll interval/backoff/timeout thế nào?
4. Nếu 10 phút sau vẫn pending, khi nào escalate?
5. Nếu provider idempotency TTL chỉ 1 giờ, outbox replay sau 2 ngày thì sao?

**PASS:** không phát lại với key mới; áp consistency window và business deadline cụ thể.

### Bài tập G — Concurrent dispatcher và stale lease

Worker A claim operation O1 lease 30 giây, HTTP chậm 40 giây. Worker B lấy lại O1 ở giây 31, reconcile thành DONE. Ở giây 40, worker A nhận HTTP 503 và cố ghi PENDING.

Hãy bổ sung `claim_version` vào bảng, ghi SQL `UPDATE ... WHERE claim_version=?` khi finalize, và giải thích vì sao **vẫn** cần provider idempotency dù DB fencing chặn stale write.

**PASS:** old worker không overwrite DONE, remote duplicates bị bảo vệ theo provider key.

### Bài tập H — Saga thất bại ở bước giao hàng

Workflow gồm reserve inventory → charge payment → create shipment. Provider vận chuyển timeout với outcome unknown. Đề xuất trạng thái saga, status query, rollback/reserve release/refund có điều kiện, xử lý thất bại của chính compensation.

**PASS:** không refund/charge lại dựa duy nhất vào timeout; compensation không phải ACID rollback.

### Bài tập I — Outbox và inbox retention

RabbitMQ DLQ có thể replay sau 90 ngày; provider idempotency key chỉ giữ 24 giờ; inbox được dọn sau 7 ngày.

1. Chỉ ra ba retention horizons bất tương thích.
2. Thiết kế chính sách ngăn duplicate after replay.
3. Tại sao không thể “dọn toàn bộ DONE/PENDING sau 7 ngày” một cách an toàn?
4. Viết alert cho operations gần key expiry.
5. Đề xuất archive unique dedupe ledger hoặc manual reconciliation.

**PASS:** retention phải xét **toàn bộ replay horizon**, không chỉ TTL queue.

### Bài tập J — Spring service boundaries

Một `@RabbitListener` đặt `@Transactional` rồi gọi `WebClient` trong transaction và ACK ngay sau gọi client async (chưa có response).

Yêu cầu: nhận diện hai lỗi (external không atomic; async work chưa durable), sửa thành bean service transaction inbox+outbox, ACK sau COMMIT, scheduled dispatcher ngoài transaction và finalizer transaction khác.

**PASS:** xác định đúng Spring proxy/transaction manager và không coi async subscription là remote completion.

### Bài tập K — Operational dashboard

Thiết kế dashboard gồm:

- RabbitMQ Ready/Unacked, ACK/redelivery/DLX rates.
- Local inbox duplicates/collisions.
- Outbox PENDING/IN_FLIGHT/RECONCILE/NEEDS_REVIEW counts và oldest age.
- Provider POST p95/p99, 429/5xx/timeout, GET query latency và idempotency duplicate rate.
- Key TTL expiry risk, stale lease finalize, compensation pending.
- Correlation eventId/operationId **trong logs**, không đặt thành metric labels.

**PASS:** phát hiện được tình huống **RabbitMQ queue trống nhưng external operation chưa hoàn tất**.

### Mẫu biên bản lab

```text
Ngày giờ:
RabbitMQ node/version/vhost/source queue:
Local DB path/schema:
Provider URL + provider DB path:
Event ID / operation ID:
Payload hash và contract version:
Publisher confirm ACK/NACK/UNKNOWN:
Consumer delivery tag/redelivered:
Local inbox present?:
Shipping request local status:
Outbox initial state:
Outbox claim/attempt/lease:
Provider POST status hoặc IOException:
Provider side effect tồn tại?:
Provider GET status / consistency model:
Outbox final state:
Có duplicate effect?:
Provider idempotency key TTL:
Retry budget / next_attempt_at:
DLQ x-death (nếu có):
SLA/incident owner:
Bằng chứng logs/DB/HTTP/Management:
PASS/FAIL/uncertainty:
```

## 24. Câu hỏi tự kiểm tra

1. Transaction PostgreSQL có rollback được một HTTP POST đã thực hiện ở provider không?
2. RabbitMQ `basicAck` và PostgreSQL COMMIT có mặc định atomic với nhau không?
3. Publisher confirm ACK bảo đảm điều gì?
4. HTTP timeout sau POST side-effecting cho biết provider chắc chắn không COMMIT không?
5. Vì sao `@Transactional` bọc HTTP call không tạo distributed transaction?
6. Nguy cơ khi ACK trước local COMMIT là gì?
7. Nguy cơ khi gọi HTTP trước local COMMIT là gì?
8. Nguy cơ khi local COMMIT rồi ACK nhưng chưa lưu nhiệm vụ external là gì?
9. Consumer inbox dùng unique key gì?
10. Outbox bảo đảm điều gì, và không bảo đảm điều gì?
11. Vì sao inbox marker và outbox intent phải cùng DB transaction?
12. ACK RabbitMQ ở đâu trong mô hình durable handoff?
13. ACK sau durable handoff có nghĩa provider đã tạo vận đơn chưa?
14. Trạng thái local nào phù hợp trước khi provider terminal success?
15. Vì sao `operationId` phải ổn định qua retries?
16. Có nên dùng một operationId chung cho ship/email/invoice khác nhau không?
17. Dedupe key chỉ ở local DB có đủ chặn remote duplicate không?
18. Provider cần điều kiện gì để trả idempotent result?
19. Cùng idempotency key nhưng payload khác cần xử lý thế nào?
20. Provider idempotency TTL quan trọng vì sao?
21. HTTP 202 có chứng minh remote effect đã completed không?
22. HTTP 409 luôn đồng nghĩa duplicate success không?
23. HTTP 500 có thể xuất hiện sau remote COMMIT không?
24. Khi GET operation trả 404, điều kiện nào mới cho phép resend?
25. Vì sao GET status 404 từ eventual-consistent API có thể gây lỗi?
26. Khi POST outcome UNKNOWN, bước tiếp theo an toàn là gì?
27. Lease hết hạn chứng minh provider chưa nhận POST không?
28. Tại sao claim DB phải COMMIT trước HTTP?
29. `FOR UPDATE SKIP LOCKED` giúp giải quyết điều gì?
30. Vì sao cần `claim_version`/fencing khi nhiều workers?
31. Nếu old worker finalize sau lease, chuyện gì có thể xảy ra?
32. Khi DONE local update thất bại sau provider success, nên làm gì?
33. Vì sao retries cần backoff và jitter?
34. Dùng `basicNack(requeue=true)` liên tục khi provider down có phù hợp không?
35. `x-death.count` có nên dùng làm số HTTP POST attempts của dispatcher không?
36. Saga compensation có giống database ROLLBACK không?
37. Refund có làm charge như chưa từng xảy ra không?
38. Khi remote charge outcome unknown, nên compensate ngay không?
39. RabbitMQ Ready=0 có đủ chứng minh external work đã done không?
40. Hai backlog khác nhau nào cần theo dõi?
41. `RECONCILE` khác `NEEDS_REVIEW` thế nào?
42. Vì sao Spring `@Transactional` self-invocation có nguy cơ không hoạt động?
43. Spring `AcknowledgeMode.AUTO` khác Java Client `autoAck=true` thế nào?
44. Nếu provider thiếu status query/idempotency, có thể hứa exactly-once side effect không?
45. External provider key TTL 24 giờ nhưng outbox retry sau 90 ngày gây rủi ro gì?
46. Khi nào nên dùng saga thay vì chỉ inbox/outbox?
47. Tại sao cần verify response operation ID/body, không chỉ HTTP status?
48. Source DLX thiếu binding khi reject malformed message có rủi ro gì?
49. Chỉ cần tăng RabbitMQ prefetch có chữa được provider outage không?
50. Bài học quan trọng nhất về local DB transaction và external HTTP side effect là gì?

**Đáp án gợi ý:** (1) Không. (2) Không. (3) Broker xác nhận publish theo semantics. (4) Không, outcome UNKNOWN. (5) HTTP không phải DB resource enlisted. (6) Mất nhiệm vụ khi crash. (7) Provider effect có thể tồn tại dù DB rollback. (8) Mất bước external nếu crash. (9) Composite handler+eventId hoặc scope domain phù hợp. (10) Giữ intent bền vững, không tự làm remote exactly-once. (11) Tránh marker committed mà thiếu work. (12) Sau local COMMIT. (13) Chưa. (14) PENDING_EXTERNAL. (15) Dedupe/reconcile cùng logical operation. (16) Không, scope theo loại action. (17) Không. (18) Provider unique key + payload/result consistency. (19) Conflict/incident, không blind success. (20) Retry sau TTL có thể duplicate. (21) Không. (22) Không. (23) Có. (24) Provider strong/read-after-write status contract và key còn hiệu lực. (25) Chưa thấy nhưng effect có thể tồn tại. (26) Query provider bằng stable ID, hoặc manual reconciliation. (27) Không. (28) Tránh DB locks/connection giữ khi network chậm. (29) Nhiều workers claim rows không chờ khóa nhau. (30) Chặn stale worker ghi đè state mới. (31) PENDING đè DONE/incorrect status. (32) RECONCILE và finalize lại sau DB recovery. (33) Giảm load/retry storm. (34) Không, cần bounded delay/pause. (35) Không, broker delivery count khác HTTP attempts. (36) Không, business compensation. (37) Không, có lịch sử/fees/latency. (38) Không, reconcile trước. (39) Không. (40) RabbitMQ queue và local outbox. (41) Unknown cần query vs cần người xử lý/budget. (42) Bypass Spring proxy. (43) Container ACK after listener vs no-ack broker mode. (44) Không. (45) Provider quên key, có thể tạo operation mới. (46) Multi-step distributed business workflow có compensation. (47) Response có thể nonterminal/mismatched. (48) At-most-once dead letter có thể mất. (49) Không, tăng in-flight. (50) Local COMMIT không bao HTTP; durable outbox + stable idempotency + reconciliation.

## 25. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms) — phân biệt publisher confirms với consumer ACK; redelivery/unknown outcomes.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability) — broker/network failures và giới hạn giao hàng.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx) — reject without requeue, DLX routing và failure handling.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues) — quorum delivery limits, at-least-once DLX khi đủ điều kiện.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch) — Unacked/in-flight và capacity.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide) — publish/consume/ACK/channel.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/) — listener containers, RabbitTemplate, message acknowledgements.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — local `@Transactional`, Spring proxy và transaction manager.
- [Spring Framework — JDBC Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/jdbc/transactions.html) — JDBC local transaction boundary.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — concurrency và transaction visibility.
- [PostgreSQL — INSERT ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — unique dedupe/claim patterns.
- [PostgreSQL — SELECT / FOR UPDATE SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html) — locking/claim nhiều workers.
- [HTTP Semantics, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) — HTTP status codes, `202 Accepted` và `409 Conflict`.
- [Java 17 HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html) — timeouts và HTTP response handling.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html) — atomic local state + outbound intent, eventual relay.
- [Microservices.io — Idempotent Consumer](https://microservices.io/patterns/communication-style/idempotent-consumer.html) — dedupe khi consumer redelivery.
- [Microservices.io — Saga](https://microservices.io/patterns/data/saga.html) — chuỗi local transactions/compensating actions.

> **Ghi nhớ:** **Transaction database cục bộ không thể rollback một HTTP side effect ở dịch vụ ngoài, và RabbitMQ ACK không tự động atomic với database COMMIT.** Đặt **inbox + trạng thái nghiệp vụ + outbox intent trong một transaction**, ACK RabbitMQ **sau COMMIT** để có durable handoff, rồi để dispatcher gọi provider **ngoài transaction** bằng **stable operation ID/idempotency key**. Khi response bị mất, coi outcome là **UNKNOWN** và **reconcile** trước khi resend; chỉ đánh dấu DONE sau khi xác nhận remote terminal success. Với workflows đa dịch vụ, dùng saga/compensation có audit, không hứa exactly-once hay rollback xuyên hệ thống nếu contract không hỗ trợ.


















