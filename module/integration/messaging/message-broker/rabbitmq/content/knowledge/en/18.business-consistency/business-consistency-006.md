# Transactional outbox và tiến trình chuyển thông điệp sang RabbitMQ

**Chương:** Nhất quán nghiệp vụ  
**Module:** INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ — Thiết kế hệ thống nhắn tin bất đồng bộ với RabbitMQ; sử dụng exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, điều tiết tải và vận hành cụm.

Một lệnh **CreateOrder** cần làm hai việc:

1. Ghi đơn hàng mới vào PostgreSQL.
2. Phát sự kiện `OrderCreated` sang RabbitMQ để các dịch vụ Inventory, Billing và Notifications nhận.

Nếu ứng dụng chỉ thực hiện:

```java
orderRepository.save(order);
rabbitTemplate.convertAndSend("orders.events", "order.created", event);
```

thì hai thao tác trên nằm ở **hai hệ thống khác nhau**. PostgreSQL có thể COMMIT nhưng tiến trình chết trước khi RabbitMQ nhận publish; hoặc broker nhận sự kiện nhưng giao dịch database sau đó ROLLBACK. Một publisher confirm cũng **không tự biến** database transaction và RabbitMQ publish thành một giao dịch nguyên tử.

**Transactional outbox** giải quyết phần bất nhất này bằng cách **ghi dữ liệu nghiệp vụ và bản ghi sự kiện vào cùng một database transaction**. Một tiến trình riêng (gọi là **outbox relay**, **message relay** hoặc **publisher worker**) đọc các bản ghi đã COMMIT, chuyển chúng sang RabbitMQ và theo dõi publish confirm/routing để biết khi nào có thể đánh dấu đã gửi.

```text
Không có outbox:
  DB COMMIT → JVM crash → không publish → downstream không biết order

Với outbox:
  DB transaction:
    INSERT orders
    INSERT outbox_events
  COMMIT
  → dù ứng dụng API chết, relay khác vẫn đọc được outbox
  → publish lại với cùng eventId cho tới khi có xác nhận phù hợp
```

> **Bảo đảm trọng tâm:** Transactional outbox đóng **khoảng hở dual-write** giữa **business state và ý định gửi thông điệp** trong một nguồn lưu trữ bền. Relay có thể gửi **ít nhất một lần**, nên downstream **phải chống trùng**. Không coi outbox là tính năng exactly-once xuyên DB, broker và API ngoài.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chỉ ra hai cửa sổ gây mất tính nhất quán khi gọi database và RabbitMQ trực tiếp.
2. Mô tả bất biến transaction: **business commit iff outbox intent commit**.
3. Thiết kế bảng `outbox_events` với `eventId`, `aggregateId`, `aggregateVersion`, routing, payload, status, retry/lease metadata.
4. Viết transaction PostgreSQL để cập nhật business aggregate và INSERT outbox trong **cùng transaction**.
5. Xây relay bằng **polling publisher** và so sánh với **CDC** (Debezium/log tailing).
6. Claim batches an toàn bằng `FOR UPDATE SKIP LOCKED` và giải thích vì sao cần **lease + fencing generation** cho worker nhiều pods.
7. Dùng Java RabbitMQ `confirmSelect`, `basicPublish(mandatory=true)`, `basic.return`, `waitForConfirmsOrDie` để xử lý publish ACK/NACK/UNKNOWN.
8. Biết vì sao **confirm ACK vẫn có thể đi kèm unroutable return**, và vì sao chưa thể ACK/đánh dấu SENT khi kết quả chưa rõ.
9. Bảo toàn `eventId` qua retries, xử lý duplicate publish và consumer redelivery bằng **idempotent inbox/processed_events**.
10. Thiết kế thứ tự theo aggregate; nhận diện race khi nhiều relays claim `version=2` trước `version=1`.
11. Thực hành Java JDBC + RabbitMQ, Spring `@Transactional`, `RabbitTemplate` + `CorrelationData` và listener manual ACK.
12. Lập test matrix crash/timeout/routing/lease/DB failure; monitor outbox lag, backlog, retry, DLQ và replication safety.

## 2. Vì sao dual-write trực tiếp không an toàn?

Giả sử code tạo đơn hàng và sau đó publish:

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant MQ as RabbitMQ
    API->>DB: INSERT orders
    DB-->>API: COMMIT OK
    Note over API: JVM crash ngay tại đây
    API-xMQ: Publish OrderCreated KHÔNG XẢY RA
    Note over DB,MQ: Order có trong DB,<br/>không có event cho downstream
```

Nếu đảo thứ tự:

```mermaid
sequenceDiagram
    participant API as Order API
    participant MQ as RabbitMQ
    participant DB as PostgreSQL
    API->>MQ: Publish OrderCreated
    MQ-->>API: Publisher confirm ACK
    API->>DB: INSERT orders
    DB-->>API: ROLLBACK (vi phạm constraint)
    Note over MQ: Downstream thấy OrderCreated<br/>nhưng order không tồn tại
```

**Không có thứ tự gọi nào loại bỏ được cả hai lỗi.**

| Thứ tự thao tác | Failure window | Hậu quả |
|---|---|---|
| DB COMMIT → publish | Crash sau COMMIT trước publish | **Missing event** |
| Publish → DB COMMIT | Publish thành công rồi DB rollback | **Ghost event** |
| Publish trong phương thức có `@Transactional` | RabbitTemplate publish không đồng nhất với DB transaction | Broker vẫn có thể nhận event dù DB rollback |
| DB COMMIT → publish + confirm | Crash trước publish/ACK hoặc confirm UNKNOWN | Không có nguồn bền để quyết định retry |
| RabbitMQ transaction + DB transaction | Hai resource managers độc lập | Không có atomic commit xuyên hai hệ thống mặc định |

**Không dùng:** `Thread.sleep`, `try/catch` quanh publish, `@Transactional` đơn lẻ, `basicPublish` return hay publisher confirms **để suy ra** hai giao dịch đã commit nguyên tử.

### 2.1. Tại sao không đơn giản dùng distributed 2PC?

PostgreSQL hỗ trợ transaction mạnh trong DB và RabbitMQ có AMQP transactions/confirm semantics riêng, nhưng **không đồng nghĩa có một XA/2PC coordinator mặc định** phối hợp atomically giữa hai hệ thống. 2PC mang coupling, timeout, recovery và availability tradeoffs.

Transactional outbox chọn một nguồn sự thật (business database) để atomic commit **business state + intent**, rồi truyền intent bất đồng bộ qua relay. Đây là lựa chọn thực dụng trong microservices.

### 2.2. Các sự kiện trong outbox có phải đã được publish?

**Chưa.** Một outbox row tồn tại chỉ chứng minh ý định phát sự kiện **đã được lưu bền**.

```text
DB business COMMITTED
DB outbox row PENDING
RabbitMQ message có thể CHƯA TỒN TẠI
```

Relay có trách nhiệm biến `PENDING` thành một publish được xác nhận rồi đánh dấu `SENT` theo tiêu chí đã công bố.

## 3. Kiến trúc transactional outbox end-to-end

```mermaid
flowchart LR
    REQ["CreateOrder request"] --> TX["DB transaction"]
    TX --> ORD[("orders table")]
    TX --> BOX[("outbox_events<br/>PENDING")]
    BOX --> REL["Outbox relay<br/>poll / CDC"]
    REL -->|"persistent publish<br/>mandatory + confirms"| EX{"orders.events<br/>direct/topic exchange"}
    EX --> Q1[("inventory.order-events")]
    EX --> Q2[("billing.order-events")]
    EX --> Q3[("notifications.order-events")]
    REL -->|"ACK/return outcome"| BOX
    Q1 --> C1["Inventory consumer<br/>idempotent + ACK"]
    Q2 --> C2["Billing consumer<br/>idempotent + ACK"]
    Q3 --> C3["Notifications consumer<br/>idempotent + ACK"]
```

**Các thành phần:**

- **Business API:** áp domain rules, update aggregate và INSERT outbox trong **cùng DB transaction**.
- **Outbox table:** nguồn bền chứa sự kiện và metadata; row không bị mất chỉ vì process publish crash.
- **Relay:** đọc rows đã commit, claim work, publish với confirms, quản lý retries/backoff và trạng thái.
- **RabbitMQ exchange:** route publish vào một hoặc nhiều queues thông qua bindings.
- **Consumers:** áp side effect một cách idempotent, ACK sau commit hoặc durable handoff; có DLQ/triage cho lỗi không thể xử lý.

**Phạm vi của outbox:** bảo đảm business transaction đã COMMIT thì có một *durable intent* để publisher tiếp tục cố gửi. Nó **không** tự bảo đảm rằng consumer online, queue không bị xóa, retention chưa hết, DLX không mất message hoặc downstream business effect exactly-once.

## 4. Bất biến quan trọng và giới hạn bảo đảm

### 4.1. Bất biến nguồn

Gọi `T` là transaction tạo order và event `E`:

```text
T commit:
  orders(OrderId) exists
  outbox_events(E, OrderId) exists

T rollback:
  neither new business state nor new outbox E exists
```

Nếu API cập nhật business table ở DB A nhưng ghi outbox ở DB B **không có cùng transaction**, pattern đã bị phá.

### 4.2. Bất biến relay

Một event không được coi đã gửi khi chỉ mới gọi `basicPublish`:

```text
PENDING → CLAIMED/SENDING → publisher confirm ACK
                          + routability criteria
                          → SENT
```

Nếu outcome NACK/RETURN/UNKNOWN, row phải ở trạng thái có thể retry/triage. Nếu confirm được nhận nhưng DB update `SENT` thất bại, row có thể được claim lại, gây **duplicate publish**.

### 4.3. Bất biến consumer

```text
For each (consumerSubscription,eventId):
  durable business effect count ≤ 1
```

Với một database, có thể dùng unique constraint và business update **trong cùng transaction**. Với external API, cần provider idempotency key hoặc workflow đối soát.

### 4.4. Ba trục độ tin cậy khác nhau

| Trục | Công cụ chính | Không suy được |
|---|---|---|
| DB business + event intent | Cùng một DB transaction | Event đã tới broker |
| Outbox → broker | Relay, publisher confirms, mandatory returns | Consumer đã xử lý |
| Broker → consumer effect | Manual ACK, durable inbox/processed_events, idempotency | End-to-end exactly-once mọi external side effect |

**At-least-once delivery** thường cho phép duplicate. “Exactly-once effect” chỉ có thể phát biểu **trong phạm vi dữ liệu/side effect được transaction hoặc idempotency bao phủ**.

## 5. Message contract của một outbox event

Một envelope minh họa:

```json
{
  "eventId": "evt-8dc4e242",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 1,
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T08:20:00Z",
  "payload": {
    "orderId": "O-1001",
    "currency": "VND",
    "totalAmount": 125000
  }
}
```

| Trường | Vai trò | Kiểm soát |
|---|---|---|
| `eventId` | Logical event identity, dedup | Ổn định qua publish attempts/replay |
| `aggregateType` | Nhóm aggregate/business domain | Có registry/schema rõ ràng |
| `aggregateId` | Partition/ordering key | Không rỗng; gồm tenant khi multi-tenant |
| `aggregateVersion` | Thứ tự nghiệp vụ trên aggregate | Cấp phát atomically, không dùng timestamp |
| `eventType` | Domain event name | Versioned contract |
| `schemaVersion` | Parse/upcast | Reject/quarantine không tương thích |
| `occurredAt` | Audit khi business commit | Không là global ordering oracle |
| `payload` | Business facts đã commit | Serialize deterministic, giới hạn kích thước |
| `exchange` / `routingKey` | Đường RabbitMQ mà relay publish | Validate/allowlist để tránh routing sai |
| `publishAttempt` | Một lần chuyển, không phải logical event | Lưu tách để quan sát |
| `correlationId` / `traceId` | Correlation qua hệ thống | Không dùng làm idempotency duy nhất |

**Không tạo `eventId` mới cho cùng logical event chỉ vì publisher confirm timeout**; nếu không, consumer không biết các publish attempts là cùng một việc.

### 5.1. Transaction time khác event time

Event có thể được tạo lúc 10:00 nhưng relay publish lúc 10:05 do broker outage. `occurredAt` nói về sự kiện nghiệp vụ; `publishedAt` nói về lần relay xác nhận; `consumedAt` và `committedAt` thuộc phía nhận. Không đánh đồng latency của relay với thời điểm domain fact xuất hiện.

### 5.2. Version theo aggregate, không theo mỗi relay instance

Nếu hai API pods cập nhật cùng order:

```text
Order O-1001:
  version=2 OrderPaid
  version=3 OrderCancelled
```

Version phải cấp trong DB transaction có optimistic locking/row lock. Một biến `AtomicLong` trong từng pod hoặc publisher channel sequence **không đủ**.

## 6. Thiết kế bảng PostgreSQL cho polling outbox

Schema mẫu dùng PostgreSQL; thay kiểu/DDL theo database thật:

```sql
CREATE TABLE orders (
    order_id VARCHAR(120) PRIMARY KEY,
    state VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL,
    total_amount BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (version > 0),
    CHECK (total_amount >= 0)
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(120) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    schema_version INT NOT NULL,
    payload JSONB NOT NULL,
    exchange_name VARCHAR(200) NOT NULL,
    routing_key VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempt_count INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    lease_owner VARCHAR(150),
    lease_until TIMESTAMPTZ,
    claim_generation BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at TIMESTAMPTZ,
    last_error VARCHAR(500),
    CHECK (aggregate_version > 0),
    CHECK (schema_version > 0),
    CHECK (attempt_count >= 0),
    CHECK (status IN (
        'PENDING', 'SENDING', 'SENT', 'QUARANTINED'
    )),
    UNIQUE (
        aggregate_type, aggregate_id, aggregate_version
    )
);

CREATE INDEX outbox_claim_idx
ON outbox_events (next_attempt_at, created_at, event_id)
WHERE status IN ('PENDING', 'SENDING');

CREATE INDEX outbox_by_aggregate_idx
ON outbox_events (
    aggregate_type, aggregate_id, aggregate_version
);

CREATE TABLE processed_events (
    subscription VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    payload_hash VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (subscription, event_id)
);

CREATE TABLE order_projection (
    order_id VARCHAR(120) PRIMARY KEY,
    state VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL,
    apply_count INT NOT NULL DEFAULT 0
);
```

### 6.1. Tại sao có trạng thái?

| Status | Ý nghĩa | Hành động tiếp |
|---|---|---|
| `PENDING` | Business DB đã COMMIT intent; chưa có publish được xác nhận | Relay có thể claim khi `nextAttemptAt` tới |
| `SENDING` | Relay đã claim với lease và đang chuyển | Đợi confirm; khi lease hết, worker khác reclaim |
| `SENT` | Relay ghi nhận confirm + routing validation theo policy | Retain để audit rồi cleanup an toàn |
| `QUARANTINED` | Lỗi dữ liệu/routing/config không thể tự retry trong budget | Alert/operator triage, **không coi là delivered** |

Không dùng `SENT` để khẳng định tất cả consumers đã ACK hoặc business effect đã chạy. Consumer outcome là một domain/observability dimension **khác**.

### 6.2. Vì sao lưu exchange/routing key?

Relay không nên suy đường đi chỉ từ một version code mới nhất, vì event được tạo trước một deployment có thể cần topology/canonical routing lúc tạo. Có thể lưu `exchange_name`/`routing_key` như dữ liệu outbox, nhưng phải:

- Validate với **allowlist** của service/vhost.
- Không cho payload bên ngoài định danh exchange tùy ý (security).
- Có migration plan khi routing/bindings đổi.
- Phân biệt “publisher ACK” với yêu cầu event thực sự được route đến subscription dự kiến.

Có thể lưu `destinationPolicyVersion` để lập kế hoạch migration khi topology thay đổi.

### 6.3. Không đặt quá nhiều payload vào outbox

Outbox vừa là transaction log nghiệp vụ vừa là queue để relay quét; message quá lớn làm tăng WAL, index/IO, backup và lag. Dùng payload có giới hạn, dữ liệu nhạy cảm được bảo vệ; khi business contract cho phép, gửi reference tới object store có retention và ACL phù hợp.

### 6.4. Row identity và business identity

`event_id` là UUID độc nhất cho logical event. `aggregate_version` là thứ tự nghiệp vụ theo aggregate. `claim_generation` là fencing token do DB relay quản lý; **không** thay thế publisher-confirm sequence trên AMQP channel. Ba loại ID này phải được mô hình hóa riêng.

## 7. Ghi business state và outbox trong cùng transaction

Một transaction tạo order:

```sql
BEGIN;

INSERT INTO orders (
    order_id, state, version, total_amount
)
VALUES (
    'O-1001', 'CREATED', 1, 125000
);

INSERT INTO outbox_events (
    event_id,
    aggregate_type, aggregate_id, aggregate_version,
    event_type, schema_version,
    payload, exchange_name, routing_key
)
VALUES (
    '11111111-2222-4333-8444-555555555555',
    'Order', 'O-1001', 1,
    'OrderCreated', 1,
    '{"eventId":"11111111-2222-4333-8444-555555555555","aggregateType":"Order","aggregateId":"O-1001","aggregateVersion":1,"eventType":"OrderCreated","schemaVersion":1,"payload":{"orderId":"O-1001","totalAmount":125000}}',
    'orders.events', 'order.created'
);

COMMIT;
```

Nếu `INSERT outbox` vi phạm unique constraint, **toàn transaction rollback**; order không được tạo một mình. Nếu process API crash sau COMMIT, outbox vẫn tồn tại.

### 7.1. Spring `@Transactional` đúng phạm vi

```java
@Service
public class CreateOrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public CreateOrderService(
            OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public String create(CreateOrderCommand command) {
        String orderId = command.orderId();
        UUID eventId = UUID.randomUUID();

        // Cả hai repositories phải dùng CÙNG transaction manager
        // và CÙNG database/datasource có atomic COMMIT.
        orders.insert(orderId, "CREATED", 1, command.totalAmount());

        outbox.insert(
                eventId, "Order", orderId, 1,
                "OrderCreated", 1,
                command.toEventPayload(eventId),
                "orders.events", "order.created"
        );

        // KHÔNG gọi RabbitTemplate ở đây như một dual-write.
        return orderId;
    }
}
```

Các class `CreateOrderCommand`, `OrderRepository`, `OutboxRepository` là **application components minh họa**. Trong production, transaction manager phải trùng datasource; nếu repository thứ hai dùng một DB khác hoặc `@Transactional` bị bypass vì self-invocation, atomicity không được bảo đảm.

### 7.2. Với update aggregate và optimistic concurrency

```sql
BEGIN;

UPDATE orders
SET state = 'PAID',
    version = version + 1
WHERE order_id = 'O-1001'
  AND version = 1
RETURNING version;

-- YÊU CẦU rowCount=1, trả version=2.
-- Nếu rowCount=0: ROLLBACK, không tạo event v2.

INSERT INTO outbox_events (
  event_id, aggregate_type, aggregate_id, aggregate_version,
  event_type, schema_version, payload, exchange_name, routing_key
)
VALUES (
  '66666666-7777-4888-8999-aaaaaaaaaaaa',
  'Order', 'O-1001', 2,
  'OrderPaid', 1,
  '{"aggregateId":"O-1001","aggregateVersion":2,"eventType":"OrderPaid"}',
  'orders.events', 'order.paid'
);

COMMIT;
```

**Chú ý:** đây là SQL minh họa một success path. Ở ứng dụng thật, phải thực thi/kiểm tra kết quả UPDATE trước khi INSERT, và hai bước cùng transaction; nếu không, sự kiện có thể mô tả state chưa từng COMMIT.

### 7.3. Một API request có thể retry

Nếu HTTP client không nhận response từ `createOrder` dù DB đã COMMIT, nó có thể gửi lại. Khi ấy cần **command idempotency key**/unique business request ID để không tạo hai orders/events khác nhau. Transactional outbox chỉ giải quyết DB+event atomic intent; không tự chống HTTP duplicate.

## 8. Relay polling: từ PENDING tới SENT

```mermaid
flowchart TD
    POLL["Poll eligible outbox rows"] --> CLAIM["DB TX: claim batch<br/>SKIP LOCKED, lease, generation"]
    CLAIM --> PUB["AMQP basicPublish<br/>persistent, mandatory, confirm mode"]
    PUB --> RESULT{"Broker outcome?"}
    RESULT -->|"ACK + route valid"| SENT["DB TX: mark SENT<br/>if lease generation current"]
    RESULT -->|"NACK/RETURN"| RETRY["Release claim / backoff<br/>or quarantine, alert"]
    RESULT -->|"Timeout/connection lost"| UNKNOWN["UNKNOWN: keep retryable<br/>same eventId"]
    UNKNOWN --> RETRY
    SENT --> CLEAN["Archive after retention<br/>and consumer policy"]
```

### 8.1. Không giữ transaction DB mở khi chờ broker

Anti-pattern:

```text
BEGIN DB
SELECT outbox FOR UPDATE
basicPublish()
waitForConfirms(30s)
UPDATE outbox SET SENT
COMMIT
```

Rủi ro: giữ row locks và connection trong lúc RabbitMQ chậm/blocked, dẫn đến DB pool starvation, lock contention, deadlock hoặc transaction timeout.

**Tốt hơn:**

```text
TX-1: claim rows + lease + generation → COMMIT
RabbitMQ publish + wait confirm, no DB TX open
TX-2: mark SENT/retry using eventId + generation → COMMIT
```

Do có hai transaction và broker ở giữa, **duplicate window tồn tại**; xử lý bằng idempotency, không hứa exactly-once publisher.

### 8.2. Claim row bằng SKIP LOCKED

PostgreSQL:

```sql
WITH candidates AS (
    SELECT o.event_id
    FROM outbox_events AS o
    WHERE
        (
            (o.status = 'PENDING'
                AND o.next_attempt_at <= NOW())
            OR
            (o.status = 'SENDING'
                AND o.lease_until <= NOW())
        )
    ORDER BY o.created_at, o.event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 50
)
UPDATE outbox_events AS o
SET status = 'SENDING',
    lease_owner = :worker_id,
    lease_until = NOW() + INTERVAL '30 seconds',
    claim_generation = o.claim_generation + 1,
    attempt_count = o.attempt_count + 1
FROM candidates
WHERE o.event_id = candidates.event_id
RETURNING
    o.event_id, o.payload, o.exchange_name,
    o.routing_key, o.aggregate_type, o.aggregate_id,
    o.aggregate_version, o.claim_generation;
```

**`SKIP LOCKED`** giúp nhiều relay instances tránh cùng claim một row trong **cùng thời điểm** mà không phải chờ lock. Nó **không bảo đảm** global ordering, không xử lý duplicate sau lease expiry, và không thay consumer idempotency.

Cần index phù hợp với query và TTL/quota cho số rows đang đợi.

### 8.3. Lease hết hạn không đồng nghĩa worker cũ đã chết

```text
Worker A claim event E, lease generation=3, expires 30s
A bị GC pause hoặc mạng chậm 40s
Worker B reclaim event E, generation=4
B publish/confirm
A tỉnh lại, có thể cũng đã publish
```

**Fencing update** ngăn A đánh dấu trạng thái DB bằng lease cũ:

```sql
UPDATE outbox_events
SET status = 'SENT',
    published_at = NOW(),
    lease_owner = NULL,
    lease_until = NULL,
    last_error = NULL
WHERE event_id = :event_id
  AND status = 'SENDING'
  AND lease_owner = :worker_id
  AND claim_generation = :claim_generation;
```

Nếu `rowCount=0`, worker **không sở hữu lease hiện tại**, không được ghi đè kết quả. Tuy nhiên B và A **vẫn có thể đều đã publish** trước fencing DB — đó là lý do **duplicate publish là bình thường trong failure model**.

### 8.4. Retry có backoff và state bền

Khi publish NACK hoặc RETURN:

```sql
UPDATE outbox_events
SET status = 'PENDING',
    next_attempt_at = NOW() + INTERVAL '5 seconds',
    lease_owner = NULL,
    lease_until = NULL,
    last_error = :error_code
WHERE event_id = :event_id
  AND status = 'SENDING'
  AND lease_owner = :worker_id
  AND claim_generation = :claim_generation;
```

Production nên dùng exponential backoff + jitter + rate limit; không retry liên tục mỗi 10 ms khi broker disk alarm hoặc exchange missing. Nếu lỗi payload/routing bất biến, chuyển **QUARANTINED** với audit và manual recovery thay vì bắn vô hạn.

**Publisher NACK không giống consumer basicNack.** Publisher confirms báo kết quả broker tiếp nhận lần publish; consumer acknowledgements báo tiến độ xử lý delivery.

## 9. Thứ tự theo aggregate và race giữa nhiều relays

Một lỗi thường gặp khi tăng số worker:

```text
Outbox:
  Order O-1, version=1, E1, PENDING
  Order O-1, version=2, E2, PENDING

Relay A claim E1, broker chậm 5s
Relay B claim E2, confirm ngay

Queue:
  E2 trước E1
```

`ORDER BY created_at` trong `SELECT ... SKIP LOCKED` **không** có nghĩa publish/confirm theo cùng thứ tự khi nhiều instances. `created_at` còn có thể trùng hoặc lệch clock.

### 9.1. Cách đơn giản: relay ordered per aggregate

Với yêu cầu **publish theo version mỗi aggregate**, chỉ cho claim version tiếp theo khi **mọi version thấp hơn trong outbox đã SENT**:

```sql
WITH candidates AS (
    SELECT o.event_id
    FROM outbox_events AS o
    WHERE
       (
         (o.status = 'PENDING' AND o.next_attempt_at <= NOW())
         OR
         (o.status = 'SENDING' AND o.lease_until <= NOW())
       )
       AND NOT EXISTS (
           SELECT 1
           FROM outbox_events AS older
           WHERE older.aggregate_type = o.aggregate_type
             AND older.aggregate_id = o.aggregate_id
             AND older.aggregate_version < o.aggregate_version
             AND older.status <> 'SENT'
       )
    ORDER BY o.created_at, o.event_id
    FOR UPDATE OF o SKIP LOCKED
    LIMIT 50
)
UPDATE outbox_events AS o
SET status = 'SENDING',
    lease_owner = :worker_id,
    lease_until = NOW() + INTERVAL '30 seconds',
    claim_generation = o.claim_generation + 1
FROM candidates
WHERE o.event_id = candidates.event_id
RETURNING o.*;
```

**Hạn chế/điều kiện bắt buộc:**

- Cần giữ metadata của outbox rows cũ đủ lâu để không làm mất ràng buộc version; sau khi cleanup phải có **publisher high-water mark theo aggregate** hoặc partition ownership/checkpoint thích hợp.
- Dùng cùng `aggregateType/aggregateId` và phạm vi sự kiện cần order; nếu mỗi service subscription lọc version, cần sequence contract riêng.
- Bản query không tự bảo đảm **thứ tự enqueue** khi một phiên bản trước đã confirm UNKNOWN rồi được đánh dấu SENT sai, hoặc khi v1 duplicate được republish sau v2.
- Một event `v1` bị QUARANTINED sẽ chặn v2 (theo điều kiện `status <> 'SENT'`); cần policy xử lý gap/poison có audit.
- Nếu cần strict business order, consumer vẫn kiểm `aggregateVersion` và idempotency; không chỉ dựa relay.

### 9.2. Partition/lease theo aggregate key

Một lựa chọn khác là stable hash `aggregateId` đến shard publisher worker; mỗi shard có single-threaded ordered dispatcher và một hoặc nhiều channels theo key ownership. Tăng số shards cần migration: chuyển cùng một key khi backlog old shard đã được xử lý hoặc có version gate tại consumer.

### 9.3. “SENT” là thứ tự publish đã xác nhận, không phải xử lý downstream

E1 được mark SENT và E2 được gửi sau E1 không chứng minh consumer đã COMMIT E1 trước E2 nếu có nhiều competing consumers hoặc retry/redelivery. Consumer cần version gate/DLQ policy phù hợp domain.

## 10. Polling relay so với Change Data Capture (CDC)

Hai cách phổ biến để đưa outbox row sang message transport:

| Đặc điểm | Polling publisher | CDC/log tailing |
|---|---|---|
| Nguồn | `SELECT` các rows `PENDING` | DB transaction log/WAL |
| Triển khai | Dễ bắt đầu với JDBC/Spring | Cần connector, CDC infrastructure |
| Độ trễ | Tối thiểu gần polling interval + publish lag | Có thể thấp khi log streaming khỏe |
| Retry state | Row status/lease/backoff | Connector offset/checkpoint + sink retry |
| DB overhead | Repeated queries/index, status updates | WAL retention, replication slot lag |
| Mở rộng | Multi relay claim/partition | Connector tasks/partitioning/offset |
| Ordering | Phải thiết kế theo aggregate | CDC giữ thứ tự commit trong phạm vi nguồn, nhưng bridge/sink có thể reorder |
| Failure handling | Retry từ row còn PENDING | Replay từ log/offset khi còn retention |
| Cleanup | Archive/delete SENT rows có policy | Phụ thuộc CDC consumption; SMT insert-only cần chú ý DELETE |
| RabbitMQ integration | Java/Spring AMQP publish trực tiếp | **Cần sink/bridge phù hợp**, không tự mặc định DB connector gửi tới RabbitMQ |

### 10.1. CDC không phải “bật Debezium rồi RabbitMQ tự có event”

[Debezium Outbox Event Router](https://debezium.io/documentation/reference/transformations/outbox-event-router.html) thường được mô tả trong pipeline Kafka Connect; các field mặc định như `id`, `aggregatetype`, `aggregateid`, `type`, `payload` phục vụ event routing.

**Nếu đích là RabbitMQ**, phải xác định một **sink/bridge có hỗ trợ** hoặc tự triển khai adapter nhận CDC records và publish RabbitMQ với confirms, returns, error handling, checkpoints và idempotency. Debezium `EventRouter` **không tự tạo RabbitMQ exchange/queue hoặc tự xác nhận publisher confirms**.

Đừng lẫn “CDC connector đã đọc DB change event” với “RabbitMQ đã nhận message”.

### 10.2. Append-only CDC outbox và mutable polling outbox

Debezium Outbox Event Router khuyến nghị outbox **INSERT-only**; transform có hành vi riêng với UPDATE/DELETE. Polling relay ở Mục 6 sử dụng `status=PENDING/SENDING/SENT`, tức **UPDATE row**.

Nếu chọn CDC Event Router:

- Có thể dùng **append-only outbox event table** chỉ INSERT.
- Tracking relay/offset nằm ngoài bảng hoặc ở một bảng khác.
- Thiết kế cleanup DELETE/retention theo hướng dẫn CDC để không tạo side effects ngoài ý muốn.
- Không bê nguyên mutable polling schema vào EventRouter rồi coi mọi UPDATE status là event mới hợp lệ.

### 10.3. CDC cũng cần outbox cùng DB transaction

CDC chỉ thay cách relay đọc, không sửa dual-write nếu producer ghi business state vào DB A nhưng event intent vào DB B. Transactional outbox **luôn bắt đầu từ atomic business+intent write**.


## 11. Publisher confirms và routing: khi nào relay được đánh dấu SENT?

RabbitMQ phân biệt:

1. **Lần publish được broker chấp nhận**.
2. **Message được route tới ít nhất một queue đích**.
3. **Consumer thực sự xử lý và COMMIT business effect**.

Ba sự kiện này không đồng nhất.

### 11.1. Bật publisher confirm trên channel

```java
channel.confirmSelect();
long seq = channel.getNextPublishSeqNo();

channel.basicPublish(
        exchangeName, routingKey,
        true, // mandatory, muốn biết khi không route được
        properties, bodyBytes);

channel.waitForConfirmsOrDie(10_000);
```

`getNextPublishSeqNo()` là sequence của **channel**, không phải business `aggregateVersion`. Với một relay gửi nhiều messages bất đồng bộ, phải dùng map theo channel publish sequence/correlation ID và xử lý `multiple=true` confirmations; đừng giả định mỗi ACK luôn đến tuần tự từng message.

Trong một lab gửi **một message tại một thời điểm**, `waitForConfirmsOrDie` dễ giải thích nhưng có thể giảm throughput. Production thường dùng **asynchronous confirms + bounded in-flight window** và một state machine đầy đủ.

### 11.2. Vì sao ACK có thể đi kèm basic.return?

Nếu exchange tồn tại nhưng message không route tới queue nào, với `mandatory=true` RabbitMQ phát `basic.return` **trước** publisher confirm `basic.ack`. Publisher ACK chỉ nói broker đã xử lý publish đúng contract của exchange, không nói có một queue đích.

```text
publish exchange=orders.events, key=order.created
  |
  +-- không có binding match
      |
      +-- basic.return: NO_ROUTE
      +-- publisher confirm ACK
```

Relay chỉ mark `SENT` khi:

- Confirm ACK cho đúng attempt;
- **Không** có mandatory return nếu policy đòi at least one queue;
- Và nếu nghiệp vụ yêu cầu **một queue cụ thể**, topology/queue binding đã được kiểm chứng bằng quản trị/test riêng (mandatory chỉ chứng minh *có nơi nhận*).

Nếu exchange không tồn tại, channel có thể bị đóng do protocol error; đó là **khác** no-route trên exchange có thật.

### 11.3. Alternate exchange làm định nghĩa routability phức tạp hơn

Nếu exchange chính có **alternate exchange**, một message không khớp binding chính có thể route vào một queue backup qua AE. Khi ấy mandatory return có thể **không xảy ra**, nhưng event **chưa chắc đến consumer mong đợi**.

Do đó có ít nhất hai chính sách:

- **Transport accepted:** broker đã nhận và route tới ít nhất một queue theo topology, kể cả alternate.
- **Business destination accepted:** expected routing/binding/subscription thực sự đáp ứng contract.

Chọn và ghi rõ policy cho `SENT`; nếu cần stronger evidence, dùng topology validation, canary messages và monitoring của downstream queues, không chỉ nhìn confirm.

### 11.4. NACK, RETURN và UNKNOWN

| Publish outcome | Có nên mark SENT? | Hành động |
|---|---|---|
| ACK, route hợp lệ | **Có** | DB fenced mark SENT |
| ACK nhưng `basic.return` | **Không** nếu yêu cầu queue đích | Fix routing, alert, retry/quarantine |
| NACK | Không | Backoff retry với cùng eventId |
| Channel close, connection reset | Không biết chắc | **UNKNOWN** → vẫn giữ row retryable |
| Timeout chờ confirm | Không biết chắc | Retry cùng eventId, có thể duplicate |
| Process crash sau ACK trước DB SENT | Chưa update DB | Worker sau có thể retry; duplicate hợp lệ |
| DB lỗi khi mark SENT | Chưa update DB | Retry khi lease hết; duplicate hợp lệ |
| Confirm ACK nhưng không có consumer | Vẫn có thể SENT theo transport contract | Theo dõi consumer backlog/end-to-end riêng |

Trong RabbitMQ, publisher confirm ACK của persistent message đến durable queue có ý nghĩa bền theo cơ chế queue type; quorum queue yêu cầu quorum replicas chấp nhận. Nhưng durability phụ thuộc queue type, topology, availability/retention và failure model, **không phải lời hứa mọi downstream đều nhận đúng một bản**.

## 12. Bài lab Java: DB transaction → outbox → relay → RabbitMQ → consumer

Bài lab chứng minh một đường đi **tự chứa, có xác minh duplicate**:

1. PostgreSQL COMMIT một order và một outbox event trong cùng transaction.
2. Không gọi RabbitMQ trong transaction đó.
3. Một relay mô phỏng claim **đúng eventId của lab**, COMMIT lease, publish persistent với mandatory + confirms.
4. Khi ACK và không bị return, relay mark `SENT` bằng `eventId + leaseOwner + claimGeneration`.
5. Consumer đọc từ RabbitMQ bằng manual ACK, ghi `processed_events` và `order_projection` trong một DB transaction.
6. Lab cố ý **publish thêm một queued copy với cùng eventId** để mô phỏng duplicate sau confirm timeout/ACK mất.
7. Consumer thấy duplicate đã xử lý, **không tăng apply_count lần hai**, rồi ACK.
8. Không purge/delete queue chung hoặc update outbox rows của người khác.

### 12.1. Môi trường

Yêu cầu JDK 17+, PostgreSQL, RabbitMQ AMQP 0.9.1 và Java client 5.x. Tạo databases/queues **chỉ trên lab được cấp quyền**.

Ví dụ container local khi ports chưa bị dùng:

```bash
docker run -d --name outbox-pg-lab \
  -p 127.0.0.1:5432:5432 \
  -e POSTGRES_DB=outbox_lab \
  -e POSTGRES_USER=labuser \
  -e POSTGRES_PASSWORD=labpass \
  postgres:17

docker run -d --name outbox-rabbit-lab \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  -e RABBITMQ_DEFAULT_USER=labuser \
  -e RABBITMQ_DEFAULT_PASS=labpass \
  rabbitmq:4.4.1-management
```

**Không** chạy nếu ports/container names đang thuộc bài khác; đổi host ports hoặc dùng lab hiện có. Username/password chỉ cho local test, production dùng secrets/TLS/least privilege.

Dependency Maven:

```xml
<dependencies>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.7</version>
  </dependency>
  <dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.36.0</version>
  </dependency>
</dependencies>
```

Các versions là **ví dụ**; thực tế dùng dependency management và security patch của tổ chức.

### 12.2. Chuẩn bị schema

Tạo các bảng `orders`, `outbox_events`, `processed_events` và `order_projection` bằng SQL trong **Mục 6** trên database `outbox_lab`.

Không chạy DDL lên production DB vì có thể trùng schema và policy. Lab tạo mỗi order/event mới với UUID, không xóa rows sẵn có.

### 12.3. Mã Java AMQP + JDBC độc lập

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.HexFormat;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;

public final class TransactionalOutboxRabbitLab {

    private record OutboxRow(
            UUID eventId, String aggregateId, long aggregateVersion,
            String exchange, String routingKey,
            String payload, long claimGeneration) {}

    public static void main(String[] args) throws Exception {
        // Môi trường LAB, tất cả credentials có thể override.
        String jdbcUrl = env("LAB_JDBC_URL",
                "jdbc:postgresql://localhost:5432/outbox_lab");
        String dbUser = env("LAB_DB_USER", "labuser");
        String dbPass = env("LAB_DB_PASS", "labpass");

        String rabbitHost = env("LAB_RABBIT_HOST", "localhost");
        String rabbitUser = env("LAB_RABBIT_USER", "labuser");
        String rabbitPass = env("LAB_RABBIT_PASS", "labpass");

        String suffix = UUID.randomUUID()
                .toString().substring(0, 8);
        String orderId = "LAB-O-" + suffix;
        UUID eventId = UUID.randomUUID();
        String relayId = "lab-relay-" + suffix;
        String exchange = "lab.outbox.exchange." + suffix;
        String queue = "lab.outbox.queue." + suffix;
        String routingKey = "order.created";

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost(rabbitHost);
        factory.setUsername(rabbitUser);
        factory.setPassword(rabbitPass);

        try (java.sql.Connection db = DriverManager.getConnection(
                    jdbcUrl, dbUser, dbPass)) {

            // API COMMIT độc lập với tình trạng broker online.
            createBusinessAndOutbox(
                    db, eventId, orderId, exchange, routingKey);
            System.out.println(
                    "COMMIT: order and PENDING outbox " + eventId);
            // RabbitMQ connection chỉ cần khi relay chạy tiếp.

            try (Connection mq =
                    factory.newConnection("outbox-lab-" + suffix);
             Channel admin = mq.createChannel();
             Channel publisher = mq.createChannel();
             Channel reader = mq.createChannel()) {

            // Chỉ tạo exchange/queue riêng của run hiện tại.
            admin.exchangeDeclare(
                    exchange, BuiltinExchangeType.DIRECT, true);

            admin.queueDeclare(
                    queue, true, false, false,
                    Map.of("x-queue-type", "classic"));
            admin.queueBind(queue, exchange, routingKey);

            // 2. Claim một eventId DUY NHẤT của lab
            // và COMMIT claim trước khi publish.
            OutboxRow row = claimOne(db, eventId, relayId);
            require(row != null, "Could not claim lab event");

            publisher.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);

            // Lab chỉ có 1 message outstanding trên channel.
            publisher.addReturnListener(response -> {
                String returnedId =
                        response.getProperties().getMessageId();
                if (eventId.toString().equals(returnedId)) {
                    returned.set(true);
                }
            });

            // 3. Publish, chờ confirm, kiểm mandatory return.
            publishConfirmed(publisher, row, returned);

            // 4. Mark SENT có fencing generation.
            markSent(db, row, relayId);
            System.out.println("SENT: outbox " + eventId);

            // 5. Consumer xử lý và ACK sau DB COMMIT.
            consumeOnce(db, reader, queue, orderId);

            // 6. SIMULATE duplicate publish với cùng eventId.
            // Vì outcome UNKNOWN có thể xảy ra trong production.
            returned.set(false);
            publishConfirmed(publisher, row, returned);

            // 7. Consumer nhận duplicate; không lặp effect.
            consumeOnce(db, reader, queue, orderId);

            int effects = projectionApplyCount(db, orderId);
            require(effects == 1,
                    "Expected one business effect, got " + effects);

            require("SENT".equals(outboxStatus(db, eventId)),
                    "Outbox row should be SENT");

            System.out.println(
                    "PASS: eventId=" + eventId
                    + " relay SENT, duplicate suppressed, effectCount=1");
            System.out.println("Exchange: " + exchange);
            System.out.println("Queue: " + queue);
            System.out.println("Order: " + orderId);

            // Giữ resource để inspect. Chỉ cleanup đúng
            // suffix của run này khi đã lưu evidence.
            }
        }
    }

    private static void createBusinessAndOutbox(
            java.sql.Connection db, UUID eventId,
            String orderId, String exchange, String routingKey)
            throws SQLException {

        boolean oldAutoCommit = db.getAutoCommit();
        db.setAutoCommit(false);

        String json = """
                {"eventId":"%s","aggregateType":"Order",
                 "aggregateId":"%s","aggregateVersion":1,
                 "eventType":"OrderCreated","schemaVersion":1,
                 "payload":{"orderId":"%s","totalAmount":125000}}
                """.formatted(eventId, orderId, orderId);

        try {
            try (PreparedStatement ps = db.prepareStatement("""
                    INSERT INTO orders(
                        order_id, state, version, total_amount
                    ) VALUES (?, 'CREATED', 1, 125000)
                    """)) {
                ps.setString(1, orderId);
                require(ps.executeUpdate() == 1,
                        "Order insert failed");
            }

            try (PreparedStatement ps = db.prepareStatement("""
                    INSERT INTO outbox_events (
                        event_id, aggregate_type, aggregate_id,
                        aggregate_version, event_type,
                        schema_version, payload,
                        exchange_name, routing_key
                    ) VALUES (
                        ?, 'Order', ?, 1, 'OrderCreated',
                        1, ?::jsonb, ?, ?
                    )
                    """)) {
                ps.setObject(1, eventId);
                ps.setString(2, orderId);
                ps.setString(3, json);
                ps.setString(4, exchange);
                ps.setString(5, routingKey);
                require(ps.executeUpdate() == 1,
                        "Outbox insert failed");
            }

            db.commit(); // Atomic business + outbox.
        } catch (SQLException | RuntimeException error) {
            db.rollback();
            throw error;
        } finally {
            db.setAutoCommit(oldAutoCommit);
        }
    }

    private static OutboxRow claimOne(
            java.sql.Connection db, UUID eventId, String relayId)
            throws SQLException {

        boolean oldAutoCommit = db.getAutoCommit();
        db.setAutoCommit(false);

        String sql = """
                WITH candidate AS (
                  SELECT event_id
                  FROM outbox_events
                  WHERE event_id = ?
                    AND (
                      (status = 'PENDING'
                        AND next_attempt_at <= NOW())
                      OR
                      (status = 'SENDING'
                        AND lease_until <= NOW())
                    )
                  FOR UPDATE SKIP LOCKED
                )
                UPDATE outbox_events o
                SET status = 'SENDING',
                    lease_owner = ?,
                    lease_until = NOW()
                        + INTERVAL '30 seconds',
                    claim_generation = claim_generation + 1,
                    attempt_count = attempt_count + 1
                FROM candidate
                WHERE o.event_id = candidate.event_id
                RETURNING
                    o.event_id, o.aggregate_id,
                    o.aggregate_version, o.exchange_name,
                    o.routing_key, o.payload::text,
                    o.claim_generation
                """;

        try {
            try (PreparedStatement ps =
                         db.prepareStatement(sql)) {
                ps.setObject(1, eventId);
                ps.setString(2, relayId);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        db.rollback();
                        return null;
                    }

                    OutboxRow result = new OutboxRow(
                            (UUID) rs.getObject(1),
                            rs.getString(2),
                            rs.getLong(3),
                            rs.getString(4),
                            rs.getString(5),
                            rs.getString(6),
                            rs.getLong(7));

                    db.commit();
                    return result;
                }
            }
        } catch (SQLException | RuntimeException error) {
            db.rollback();
            throw error;
        } finally {
            db.setAutoCommit(oldAutoCommit);
        }
    }

    private static void publishConfirmed(
            Channel channel, OutboxRow row,
            AtomicBoolean returned) throws Exception {

        returned.set(false);

        AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                        .messageId(row.eventId().toString())
                        .deliveryMode(2)
                        .contentType("application/json")
                        .contentEncoding("UTF-8")
                        .headers(Map.of(
                                "aggregate-id", row.aggregateId(),
                                "aggregate-version",
                                    Long.valueOf(row.aggregateVersion())))
                        .build();

        channel.basicPublish(
                row.exchange(), row.routingKey(),
                true, props, row.payload()
                        .getBytes(StandardCharsets.UTF_8));

        // Một message outstanding tại một thời điểm:
        // không cần map nhiều publisher sequence trong lab.
        channel.waitForConfirmsOrDie(10_000);

        // Với mandatory, basic.return được gửi trước
        // publisher confirm ACK nếu unroutable.
        require(!returned.get(),
                "Unroutable publish (NO_ROUTE)");
    }

    private static void markSent(
            java.sql.Connection db, OutboxRow row, String relayId)
            throws SQLException {

        String sql = """
                UPDATE outbox_events
                SET status = 'SENT',
                    published_at = NOW(),
                    lease_owner = NULL,
                    lease_until = NULL,
                    last_error = NULL
                WHERE event_id = ?
                  AND status = 'SENDING'
                  AND lease_owner = ?
                  AND claim_generation = ?
                """;

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setObject(1, row.eventId());
            ps.setString(2, relayId);
            ps.setLong(3, row.claimGeneration());
            require(ps.executeUpdate() == 1,
                    "Lost lease before mark SENT");
        }
    }

    private static void consumeOnce(
            java.sql.Connection db, Channel channel,
            String queue, String expectedOrderId)
            throws Exception {

        GetResponse message = channel.basicGet(queue, false);
        require(message != null,
                "Expected a delivery in lab queue");

        String id = message.getProps().getMessageId();
        require(id != null, "Missing messageId");

        UUID eventId = UUID.fromString(id);
        Object value = message.getProps()
                .getHeaders().get("aggregate-id");
        require(expectedOrderId.equals(String.valueOf(value)),
                "Unexpected aggregateId");

        Object versionObj = message.getProps()
                .getHeaders().get("aggregate-version");
        require(versionObj instanceof Number
                        && ((Number) versionObj).longValue() == 1L,
                "Unexpected aggregateVersion");

        byte[] body = message.getBody();
        String sha256 = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(body));

        boolean oldAutoCommit = db.getAutoCommit();
        db.setAutoCommit(false);

        try {
            int inserted;
            try (PreparedStatement ps = db.prepareStatement("""
                    INSERT INTO processed_events(
                        subscription, event_id, payload_hash
                    ) VALUES ('lab-order-projection', ?, ?)
                    ON CONFLICT DO NOTHING
                    """)) {
                ps.setObject(1, eventId);
                ps.setString(2, sha256);
                inserted = ps.executeUpdate();
            }

            if (inserted == 1) {
                try (PreparedStatement ps =
                             db.prepareStatement("""
                    INSERT INTO order_projection(
                        order_id, state, version, apply_count
                    ) VALUES (?, 'CREATED', 1, 1)
                    ON CONFLICT (order_id) DO UPDATE
                    SET state = EXCLUDED.state,
                        version = EXCLUDED.version,
                        apply_count =
                            order_projection.apply_count + 1
                    WHERE order_projection.version = 0
                    """)) {
                    ps.setString(1, expectedOrderId);
                    require(ps.executeUpdate() == 1,
                            "Domain version conflict");
                }
                System.out.println("APPLIED " + id);
            } else {
                // Nếu eventId trùng mà payload khác → CONFLICT,
                // không được bỏ qua im lặng.
                try (PreparedStatement ps =
                             db.prepareStatement("""
                    SELECT payload_hash
                    FROM processed_events
                    WHERE subscription =
                        'lab-order-projection'
                      AND event_id = ?
                    """)) {
                    ps.setObject(1, eventId);
                    try (ResultSet rs = ps.executeQuery()) {
                        require(rs.next(), "Missing receipt");
                        require(sha256.equals(rs.getString(1)),
                                "Conflicting duplicate payload");
                    }
                }
                System.out.println("DUPLICATE suppressed " + id);
            }

            db.commit();
        } catch (SQLException | RuntimeException error) {
            db.rollback();
            throw error; // Không ACK; broker redeliver khi channel mất.
        } finally {
            db.setAutoCommit(oldAutoCommit);
        }

        // ACK CHỈ SAU DB COMMIT. Nếu ACK mất, dedup hoạt động.
        channel.basicAck(
                message.getEnvelope().getDeliveryTag(), false);
    }

    private static int projectionApplyCount(
            java.sql.Connection db, String orderId)
            throws SQLException {

        try (PreparedStatement ps = db.prepareStatement("""
                SELECT apply_count
                FROM order_projection
                WHERE order_id = ?
                """)) {
            ps.setString(1, orderId);
            try (ResultSet rs = ps.executeQuery()) {
                require(rs.next(), "Projection row missing");
                return rs.getInt(1);
            }
        }
    }

    private static String outboxStatus(
            java.sql.Connection db, UUID eventId)
            throws SQLException {

        try (PreparedStatement ps = db.prepareStatement("""
                SELECT status FROM outbox_events
                WHERE event_id = ?
                """)) {
            ps.setObject(1, eventId);
            try (ResultSet rs = ps.executeQuery()) {
                require(rs.next(), "Outbox event missing");
                return rs.getString(1);
            }
        }
    }

    private static String env(String name, String fallback) {
        String raw = System.getenv(name);
        return raw == null || raw.isBlank() ? fallback : raw;
    }

    private static void require(boolean ok, String detail) {
        if (!ok) {
            throw new IllegalStateException(detail);
        }
    }
}
```

### 12.4. Dự kiến output

```text
COMMIT: order and PENDING outbox <uuid>
SENT: outbox <uuid>
APPLIED <uuid>
DUPLICATE suppressed <uuid>
PASS: eventId=<uuid> relay SENT, duplicate suppressed, effectCount=1
Exchange: lab.outbox.exchange.<run>
Queue: lab.outbox.queue.<run>
Order: LAB-O-<run>
```

Đây là **output dự kiến**, không phải kết quả chạy trong môi trường người học. Bài lab sử dụng queue mới không có consumer cạnh tranh và một message outstanding mỗi lần publish.

### 12.5. Điều gì đã được kiểm chứng?

| Bằng chứng | Ý nghĩa |
|---|---|
| Row `orders` và `outbox_events` cùng commit | Có durable intent cùng business state |
| Không gọi RabbitMQ trong TX-1 | Không tạo dual-write trực tiếp |
| Claim row trước publish, commit lease | DB không khóa trong khi chờ confirm |
| Confirm ACK + no mandatory return | Broker đã chấp nhận publish và có routing hợp lệ theo topology lab |
| `SENT` cập nhật có `claim_generation` | Worker cũ không ghi đè DB lease mới |
| Hai queued copies cùng `messageId` | Cố ý tạo duplicate logical event |
| `processed_events` unique và projection applyCount=1 | Business effect local DB chỉ áp một lần |
| Manual ACK sau DB commit | Redelivery có thể xử lý lại an toàn theo marker |

### 12.6. Giới hạn có chủ đích

- Lab chỉ dùng **một process** và một relay claim đúng eventId; không kiểm độ bền cluster đa node.
- Lab mô phỏng duplicate bằng publish lần hai, không kill connection đúng failure window.
- Trong lab, `orders` và `processed_events` cùng DB để dễ minh họa. Production consumer có thể có DB riêng; **consumer phải quản lý transaction của DB mình**.
- `x-queue-type=classic` được dùng để giảm yêu cầu lab; muốn kiểm quorum replication cần cluster riêng có quorum và test failover.
- Code đánh dấu `SENT` ngay sau routing confirmation, không chứng minh billing/inventory/notifications đã xử lý xong.
- Hash body được kiểm tra với duplicate cùng eventId; production còn cần validate schema, aggregate key, version, tenant, authorization và stale/conflict rules.
- DB connection trong lab được tái sử dụng tuần tự. Production dùng connection pool, bounded batch, retry backoff, lease heartbeat và publisher per-channel concurrency policy.
- Lab không chạy auto cleanup: chỉ xóa đúng resource mang UUID suffix sau khi lưu log/metrics; không purge dữ liệu của ai khác.
- Nếu mark `SENT` thất bại sau confirm, một relay mới có thể publish lại khi lease hết; đó là **expected duplicate window**, không phải lý do xóa event.

## 13. Spring AMQP relay có correlated confirms/returns

### 13.1. Cấu hình Spring Boot

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    # SPRING_RABBITMQ_PASSWORD được cấp từ môi trường
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Production:** cấu hình password qua secret manager; dùng TLS và least privilege. `publisher-confirm-type: correlated` yêu cầu `CachingConnectionFactory` bật correlated confirms. `publisher-returns: true` và `mandatory: true` giúp nhận kết quả không route.

### 13.2. Xây publisher không đánh dấu thành công khi chỉ gửi xong

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class ConfirmingOutboxPublisher {

    private final RabbitTemplate template;

    public ConfirmingOutboxPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishAndConfirm(OutboxEvent event)
            throws Exception {

        MessageProperties props = new MessageProperties();
        props.setContentType("application/json");
        props.setMessageId(event.eventId().toString());
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setHeader(
                "aggregate-id", event.aggregateId());
        props.setHeader(
                "aggregate-version", event.aggregateVersion());

        Message message = new Message(
                event.payloadJson()
                        .getBytes(StandardCharsets.UTF_8),
                props);

        CorrelationData correlation =
                new CorrelationData(event.eventId().toString());

        template.send(
                event.exchangeName(), event.routingKey(),
                message, correlation);

        // Đây là chờ async future cho MỘT event.
        // Production thường dùng nhiều in-flight futures
        // và bounded inflight window.
        CorrelationData.Confirm result =
                correlation.getFuture()
                        .get(10, TimeUnit.SECONDS);

        if (!result.isAck()) {
            throw new IllegalStateException(
                    "Broker NACK: " + result.getReason());
        }

        // Spring đảm bảo CorrelationData.getReturn()
        // được set trước confirm future ACK khi returns bật.
        if (correlation.getReturn() != null) {
            throw new IllegalStateException(
                    "Unroutable: "
                    + correlation.getReturn().getReplyText());
        }
    }
}
```

`OutboxEvent` là DTO/record ứng dụng chứa các trường và method được gọi trong ví dụ. Đoạn này phụ thuộc Spring AMQP version có `CorrelationData.getFuture()`, `Confirm.isAck()` và `getReturn()` tương ứng.

**Điều kiện:** nếu `mandatory=false` hoặc `publisherReturns` chưa bật, `getReturn()==null` **không chứng minh** route thành công. Cần kiểm cấu hình thực tế và integration test missing binding.

### 13.3. Spring scheduler relay

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxRelayWorker {

    private final OutboxClaimService claimService;
    private final ConfirmingOutboxPublisher publisher;

    public OutboxRelayWorker(
            OutboxClaimService claimService,
            ConfirmingOutboxPublisher publisher) {
        this.claimService = claimService;
        this.publisher = publisher;
    }

    @Scheduled(fixedDelayString = "PT1S")
    public void drainOutbox() {
        // claimBatch() COMMIT transaction trước khi return.
        var rows = claimService.claimBatch(50);

        for (var event : rows) {
            try {
                publisher.publishAndConfirm(event);

                // markSent dùng eventId+leaseOwner+generation,
                // chạy transaction DB NGẮN, có row-count check.
                claimService.markSentIfCurrentLease(event);

            } catch (Exception problem) {
                // Timeout/connection errors => UNKNOWN.
                // Không tạo eventId khác; không mark SENT.
                claimService.scheduleRetryIfCurrentLease(
                        event, problem);
            }
        }
    }
}
```

`OutboxClaimService` và `OutboxEvent` là **application interfaces/records cần tự triển khai**, không phải Spring components có sẵn. Các phương thức claim/finalize dùng transactions riêng; không annotate toàn bộ `drainOutbox()` bằng `@Transactional`.

**Hạn chế của snippet:** bắt `Exception` chỉ để minh họa transition; production phân biệt `NACK`, `RETURN`, transient, timeout/UNKNOWN, lỗi schema và DB finalize failure để có backoff/quarantine chính xác.

### 13.4. Spring @Scheduled không thay hệ thống claim bền

Mỗi replica có thể chạy scheduler một lần mỗi giây. `@Scheduled` chỉ là trigger, **không** cấp quyền sở hữu event. `SKIP LOCKED`, row lease/fencing và idempotency mới quyết định an toàn nhiều pods.

### 13.5. Tránh lỗi @Transactional bao cả confirm wait

```java
// Anti-pattern:
@Transactional
public void publishAll() {
    List<OutboxEvent> rows = repo.lockRows();
    for (OutboxEvent row : rows) {
        rabbitTemplate.send(...);
        waitForConfirms();
    }
}
```

Transaction DB có thể giữ locks chờ network; không atomic với broker. Tách TX claim, publish ngoài TX và TX finalize.

## 14. Consumer inbox/idempotency: phần còn lại của bảo đảm

### 14.1. Vì sao duplicate là điều phải thiết kế?

```mermaid
sequenceDiagram
    participant DB as Outbox DB
    participant R as Relay
    participant MQ as RabbitMQ
    participant C as Consumer
    R->>DB: Claim E-101
    R->>MQ: Publish E-101
    MQ-->>R: Confirm ACK
    Note over R: Crash trước mark SENT
    C->>C: Xử lý E-101, COMMIT
    C-->>MQ: ACK
    R->>DB: Reclaim E-101 sau restart
    R->>MQ: Publish E-101 lần nữa
    MQ->>C: Delivery cùng eventId E-101
    Note over C: Dedupe: không lặp business effect
```

Tình huống này **không phải** lỗi RabbitMQ; là hệ quả tự nhiên của việc relay phải retry khi không có một distributed transaction atomic.

### 14.2. Inbox marker cùng transaction với side effect

```sql
BEGIN;

-- Claim eventId cho một subscription.
WITH claim AS (
    INSERT INTO processed_events (
        subscription, event_id, payload_hash
    ) VALUES (
        'inventory-reserver',
        :event_id,
        :payload_hash
    )
    ON CONFLICT DO NOTHING
    RETURNING event_id
)
INSERT INTO inventory_reservations (
    order_id, quantity
)
SELECT :order_id, :quantity
FROM claim
ON CONFLICT (order_id) DO UPDATE
SET quantity =
    inventory_reservations.quantity + EXCLUDED.quantity;

COMMIT;
```

Ý tưởng: **business update chỉ diễn ra nếu INSERT marker thành công**. Nếu insert marker conflict vì eventId trùng, CTE không có row và không chạy business effect.

**Điều kiện:** phải validate rằng eventId trùng nhưng payload/hash/key **thực sự** cùng logical event; nếu không, đó là IDENTITY CONFLICT cần quarantine/alert. Trong production kiểm `rowCount`, lưu audit và dùng giao dịch riêng cho từng subscription.

### 14.3. Consumer manual ACK sau DB COMMIT

```java
@RabbitListener(
    queues = "inventory.order-events",
    ackMode = "MANUAL")
public void handle(Message message, Channel channel)
        throws IOException {

    long tag = message.getMessageProperties()
            .getDeliveryTag();

    // Hàm này phải commit DB marker + business effect,
    // hoặc xác minh duplicate đã xử lý.
    processedEventService.processOnce(message);

    channel.basicAck(tag, false);
}
```

Đây là **snippet**: `processedEventService` là application service; cần exception handling để không ACK khi DB commit thất bại. Nếu `basicAck` mất sau COMMIT, broker có thể redeliver; marker unique tránh lặp effect.

### 14.4. External APIs ngoài local DB transaction

Nếu consumer charge payment API, gửi email hoặc gọi SaaS, bảng `processed_events` ở DB **không tự đảm bảo side effect bên ngoài exactly-once**.

Phương án:

- Truyền **stable idempotency key** đến provider nếu hỗ trợ.
- Dùng local command-outbox cho side effect tiếp theo rồi đối soát.
- Khi response timeout sau call, coi là **UNKNOWN OUTCOME**, tra cứu theo transactionId trước khi retry.
- Có manual reconciliation/compensation nếu provider không có idempotency.

“Exactly-once effect” phải nói rõ **tác động nào được bảo vệ**, không dùng nó để mô tả toàn bộ pipeline một cách mơ hồ.

## 15. Vì sao inbox khác outbox?

| Tiêu chí | Outbox | Inbox / processed_events |
|---|---|---|
| Chủ sở hữu | Producer service | Consumer/subscription |
| Dữ liệu | Ý định publish đã commit | Logical events đã nhận/xử lý |
| Mục đích | Tránh DB commit mà mất publish | Tránh redelivery/duplicate gây lặp effect |
| Transaction | Cùng business update ở producer DB | Cùng business side effect ở consumer DB |
| Unique key | `eventId`, per-aggregate version | `(subscription,eventId)` |
| Retry state | Pending/claim/confirm/Sent | Received/applied/dead-letter/trace tùy thiết kế |
| Có tạo exactly-once end-to-end? | Không | Không, chỉ trong phạm vi effect được transaction bảo vệ |
| Điều kiện xóa | Sau retention/reconciliation | Sau retention phù hợp retry/replay horizon |

Không có quy tắc “producer ghi inbox, consumer ghi outbox” mặc định; một service có thể vừa consume vừa publish, khi đó nó **vừa có inbox cho input, vừa có outbox cho output**.

### 15.1. Consumer→Producer chain

Nếu consumer của `OrderPaid` cập nhật Inventory rồi phát `StockReserved`:

```text
RabbitMQ input → consumer
  DB transaction:
    INSERT processed_events(OrderPaid)
    UPDATE inventory
    INSERT outbox_events(StockReserved)
  COMMIT
  → ACK OrderPaid

Relay inventory:
  publish StockReserved
```

Đây là kết hợp **inbox + outbox** để tránh mất intent khi biến đổi message thành downstream event. Nếu transaction rollback, marker/side effect/output event đều rollback.

### 15.2. Outbox không phải Saga

Transactional outbox chỉ giải quyết **atomic local DB state + event intent**. Nó không định nghĩa toàn bộ business orchestration, compensation hay timeout của multi-service Saga.

Một Saga có thể **dùng outbox ở nhiều bước**, nhưng không vì có outbox mà tất cả bước của Order/Inventory/Payment trở thành một transaction ACID toàn cục.


## 16. Ma trận sự cố: kiểm chứng đúng bảo đảm, không chỉ happy path

| ID | Điểm gây lỗi | Trạng thái có thể quan sát | Hành vi đúng / test oracle |
|---|---|---|---|
| **O-01** | DB transaction rollback sau INSERT business, trước INSERT outbox | Không COMMIT cả hai | Không có order mới, không có outbox event |
| **O-02** | INSERT outbox vi phạm unique constraint | Transaction rollback | Không có business state mới đi một mình |
| **O-03** | API crash sau DB COMMIT, trước khi relay chạy | Order tồn tại, event PENDING | Relay khác về sau publish |
| **O-04** | RabbitMQ offline trong nhiều phút | Outbox backlog tăng | Rows còn bền, retry bounded, có alert |
| **O-05** | Exchange không tồn tại | Publish channel error/close | Không mark SENT; lỗi config được điều tra |
| **O-06** | Exchange tồn tại nhưng không binding match | `basic.return NO_ROUTE` rồi confirm ACK | **Không** mark SENT theo policy cần queue đích |
| **O-07** | Alternate exchange route sang backup | Confirm ACK, có thể không return | Test yêu cầu business destination riêng; monitor AE |
| **O-08** | Publisher NACK | Broker không ACK publish attempt | Retry với cùng eventId |
| **O-09** | Broker đã nhận publish nhưng ACK confirm mất | Outcome UNKNOWN | Retry có thể tạo duplicate, consumer idempotent |
| **O-10** | Crash sau publisher confirm ACK trước DB mark SENT | Queue có E, row vẫn SENDING | Lease expiry, republish E, duplicate suppression |
| **O-11** | DB unavailable khi mark SENT | Row chưa được finalized | Retry/fencing; không coi status đã cập nhật |
| **O-12** | Worker A lease hết, worker B reclaim | Cùng E có thể publish hai lần | Fencing chặn stale DB writes; consumer dedup |
| **O-13** | Hai relay cùng claim một row tại cùng thời điểm | DB row locked | Một claim trong một transaction snapshot với SKIP LOCKED |
| **O-14** | E2 claimed khi E1 chưa SENT | Publish E2 trước E1 | Strict-order test **FAIL**; dùng per-key gating |
| **O-15** | E1 ở QUARANTINED, E2 chờ | Một aggregate bị chặn | Alert/gap triage, không skip tự động |
| **O-16** | Consumer COMMIT effect nhưng ACK mất | RabbitMQ redelivery | Unique marker, effect chỉ một lần |
| **O-17** | Consumer ACK trước DB commit | Crash làm mất effect | Test phải **FAIL** thiết kế; sửa ACK timing |
| **O-18** | Same eventId, different payload hash | Identity conflict | Quarantine/alert, không bỏ qua như duplicate lành tính |
| **O-19** | Queue overflow `reject-publish` | Publisher bị NACK/negative outcome | Outbox giữ event; backpressure |
| **O-20** | Queue TTL/retention xóa event sau khi publish | Event SENT nhưng downstream chưa xử lý | Outbox không che lỗi retention; có DLQ/monitor/end-to-end SLO |
| **O-21** | Outbox cleanup xóa SENT sớm rồi replay cũ | Không còn lịch sử per-key | Giữ checkpoint/high-water mark và dedup retention |
| **O-22** | Multi-tenant payload route sang sai vhost/queue | Cross-tenant leakage risk | Routing allowlist, ACL, contract tests |
| **O-23** | CDC connector restart giữa event và sink confirm | Offset/publish outcome ambiguous | Bridge retry, same eventId, consumer idempotency |
| **O-24** | PostgreSQL logical slot/WAL retention vượt hạn | CDC lag/data loss risk | Slot monitoring, WAL capacity, recovery plan |
| **O-25** | Payload schema mới, consumer chưa hỗ trợ | DLQ/poison | Versioned contract/upcaster; không retry nóng |
| **O-26** | External payment timeout sau server commit | UNKNOWN business outcome | Query/idempotency provider; không charge hai lần |
| **O-27** | Quorum queue mất majority | Publish confirms chậm/NACK/timeout | Outbox giữ rows, retry sau cluster recovery |
| **O-28** | RabbitMQ flow control/blocking publishers | In-flight backlog, slow confirms | Bounded in-flight/timeout, backoff, không cạn DB pool |
| **O-29** | API HTTP request retry sau response loss | Same command có thể tạo hai rows | Command idempotency key và unique business identity |
| **O-30** | Service release đổi routing key khi PENDING cũ | Event có thể route sai | Validate persisted routing, migration/version |
| **O-31** | Relay permanent SQL error hoặc malformed payload | Event stuck | QUARANTINED + alert, không vòng retry vô hạn |
| **O-32** | Operator xóa queue khi events đã SENT | Downstream mất dữ liệu | DR/runbook; outbox SENT không phải backup mọi queue |
| **O-33** | Consumer dùng nhiều threads và version bị đảo | Business apply order v2 trước v1 | Aggregate version gate/serial processing theo key |

### 16.1. Fault-injection phải dừng đúng ranh giới

Không chỉ giết process ngẫu nhiên. Muốn chứng minh O-10, cần hook:

```text
relay.publishWithConfirm(E101)
assert broker confirmed E101
<kill relay BEFORE update outbox status>
restart relay after lease expiry
assert:
  outbox eventually SENT
  consumer businessEffectCount(E101) = 1
  publisher may publish E101 more than once
```

Muốn chứng minh O-17, cố ý viết ACK trước DB COMMIT trong môi trường lab và kill consumer; test phải nhận diện business state thiếu dù queue không còn delivery.

### 16.2. Oracle phân biệt ba loại số lượng

```text
Logical event count:       1
Publish attempt count:     2
Queued/delivery copies:    >=1, may be 2
Business effect count:     1
```

Nếu ứng dụng test “RabbitMQ đã nhận hai messages nên outbox sai”, oracle đó **sai failure model**. Outbox at-least-once cho phép duplicate; lỗi thực sự là **mất event committed, gửi ghost event từ rollback hoặc lặp side effect** trong phạm vi đã cam kết.

### 16.3. Kiểm end-to-end sau khi retry hội tụ

Ví dụ:

```text
Given:
  business order O-1001 committed at version=2
  outbox includes event E-v2
  broker/consumer eventually healthy

Eventually:
  outbox(E-v2).status = SENT
  expected queue accepts message
  projection(lastAppliedVersion) >= 2
  business effect for E-v2 committed exactly once
```

Điều kiện “eventually healthy” và retention/capacity phải được ghi rõ. Không hứa liveness vô hạn khi broker/DB luôn down hoặc worker bị dừng vĩnh viễn.

## 17. Observability cho outbox và relay

Không nên chỉ nhìn `messages_ready` trong RabbitMQ. Một đợt broker outage có thể làm RabbitMQ queue rỗng **trong khi hàng chục nghìn rows PENDING đã tích tụ trong PostgreSQL**.

### 17.1. Metrics gợi ý

| Metric | Câu hỏi vận hành |
|---|---|
| `outbox_pending_rows` | Có bao nhiêu intent chưa publish? |
| `outbox_oldest_pending_age_seconds` | Đã chậm bao lâu so với business commit? |
| `outbox_sending_rows` | Có bao nhiêu rows đang giữ lease? |
| `outbox_expired_lease_rows` | Workers nào chết/stall? |
| `outbox_publish_attempts_total` | Có retry storm không? |
| `outbox_publish_confirm_ack_total` | Bao nhiêu attempts được ACK? |
| `outbox_publish_confirm_nack_total` | Broker từ chối bao nhiêu attempts? |
| `outbox_publish_return_total` | Routing thiếu binding/NO_ROUTE? |
| `outbox_publish_unknown_total` | Bao nhiêu attempts outcome ambiguous? |
| `outbox_retries_scheduled_total` | Năng lực retry có đủ? |
| `outbox_quarantined_rows` | Có bao nhiêu events cần triage? |
| `outbox_mark_sent_conflicts_total` | Lost lease/fencing hay DB race? |
| `outbox_relay_batch_duration_seconds` | Worker processing batch quá chậm? |
| `outbox_relay_inflight_messages` | Bounded in-flight window có đang đầy? |
| `outbox_event_bytes_total` | Payload growth/backlog disk cost? |
| `consumer_duplicate_suppressed_total` | Publisher retry/ACK loss có tạo duplicates? |
| `consumer_business_version_gap_total` | Relay/consumer có đảo event version? |
| `queue_messages_ready` / `queue_messages_unacknowledged` | Broker queue backlog? |
| `db_pool_wait_seconds` / `db_deadlocks_total` | Relay có làm DB nghẽn? |
| `cdc_connector_lag_seconds` | CDC pipeline có tụt hậu? |

Đây là **tên metrics gợi ý** để instrument, **không khẳng định broker exporter có sẵn** nguyên các tên đó. Không dùng eventId, aggregateId hay traceId làm Prometheus labels high-cardinality; giữ chúng trong logs/traces có quyền truy cập phù hợp.

### 17.2. Dashboard nên có các trạng thái riêng

```text
Business:
  committed aggregate count, version lag

Outbox:
  PENDING / SENDING / SENT / QUARANTINED
  oldest pending age, attempts, leasing

Broker:
  publish ACK/NACK/RETURN/UNKNOWN
  exchange routing, queue Ready/Unacked
  quorum availability/disk-memory alarms

Consumer:
  processed_events dedup, DB committed effects
  retry/DLQ, business version gaps
```

Không gom tất cả thành chỉ số “messages delivered” vì trạng thái gửi, giao và xử lý là ba tầng khác nhau.

### 17.3. Structured audit record

```json
{
  "eventId": "evt-8dc4e242",
  "aggregateType": "Order",
  "aggregateId": "O-1001",
  "aggregateVersion": 2,
  "eventType": "OrderPaid",
  "outboxStatus": "SENDING",
  "attemptCount": 3,
  "claimGeneration": 4,
  "relayOwner": "orders-relay-2",
  "exchange": "orders.events",
  "routingKey": "order.paid",
  "publishOutcome": "UNKNOWN",
  "nextAttemptAt": "2026-11-28T09:30:00Z",
  "lastErrorCode": "CONFIRM_TIMEOUT"
}
```

Không log raw payload nhạy cảm, token, thông tin thẻ hay bí mật RabbitMQ. Dùng trace/correlation ID để tìm message giữa DB, relay và consumer.

### 17.4. Alerts đề xuất

- `outbox_oldest_pending_age_seconds` vượt SLO xuất bản (ví dụ 60s cho order events).
- `SENDING` có lease hết hạn tăng liên tục.
- `publisher_returns_total > 0` sau deployment topology mới.
- `quarantined_rows > 0` đối với event bắt buộc.
- `outbox_publish_unknown_total` tăng cùng connection resets.
- DB table/WAL/index storage tăng nhanh, autovacuum lag.
- Consumer version gaps tăng dù relay confirms vẫn ACK (có thể ordering/missing routing).
- `processed_events` conflict payload hash cùng eventId (producer bug hoặc data corruption).

## 18. Capacity planning, cleanup và an toàn dữ liệu

### 18.1. Outbox là queue nằm trong database

Nếu service tạo 5.000 events/giây, relay chỉ gửi 3.000/giây trong 30 phút:

\[
backlogGrowth = (5000-3000) \times 1800 = 3{,}600{,}000\ rows
\]

Cần tính:

- Row size trung bình và JSONB/TOAST overhead.
- B-tree indexes, WAL, backups, replication lag.
- Batch size, polling frequency, DB pool budget.
- Publisher in-flight window, broker flow control.
- Retention của SENT rows và dedup markers.
- Quota/admission policy nếu outage kéo dài.

Không nâng polling tần suất cực cao khi DB đã bão hòa. Có thể dùng **LISTEN/NOTIFY như tín hiệu đánh thức** kết hợp polling hồi phục, nhưng NOTIFY **không thay** outbox durable rows vì notification không phải durable event store.

### 18.2. Cleanup không làm mất khả năng điều tra

Ví dụ policy:

```text
SENT rows:
  keep 7 days for audit/replay window
  then archive metadata to cold storage
  delete in small batches with checkpoints

PENDING/SENDING/QUARANTINED:
  NEVER auto-delete just because row is old
  alert and triage according to data retention policy
```

Nếu strict per-aggregate ordering dựa trên “mọi version nhỏ hơn đã SENT”, xóa SENT rows cần một **high-water mark/checkpoint** cho aggregate hoặc contract tương đương; nếu không relay mới có thể mất thông tin thứ tự từng key.

Không dùng `TRUNCATE outbox_events` để “giải phóng disk” khi còn events chưa gửi.

### 18.3. Replica/read-only node không thay primary transaction state

Một relay đọc từ database replica có replication lag có thể chưa thấy row mới hoặc status đã đổi. Điều này ảnh hưởng correctness của claim/lease nếu writes và locks không cùng authoritative DB.

Các transaction claim/mark SENT và lock/version checks phải chạy trên nguồn được thiết kế hỗ trợ **atomic writes/locking**; không chạy `FOR UPDATE` trên read replica không cho ghi rồi kỳ vọng an toàn.

### 18.4. Quorum queues và publisher confirms

Nếu nghiệp vụ cần chống node failure, cân nhắc RabbitMQ **quorum queues**, phù hợp replication/HA policy và publisher confirms. Nhưng:

- Quorum availability cần đa số replicas.
- Publisher confirms có thể timeout khi quorum unavailable.
- At-least-once publish vẫn tạo duplicates khi outcome unknown.
- Consumer ACK loss vẫn tạo redelivery.
- Outbox không thay backup/DR và retention policy ở broker.

## 19. Bảo mật, quyền truy cập và quyền sở hữu

Transactional outbox đưa business payload vào ít nhất hai nơi: **database** và **broker**, nên bảo mật cần bao phủ cả hai.

- DB credentials cho API chỉ đủ ghi các tables cần thiết; relay user chỉ có quyền claim/update outbox và đọc các trường cần publish.
- RabbitMQ relay user chỉ có `write` trên exchange/vhost định sẵn, không tự cấp `.*` toàn cluster.
- Consumer có `read` trên queues, ACK/NACK đúng channel; publisher không cần quyền quản trị queue production.
- Validate `exchange_name`, `routing_key` từ outbox với allowlist để payload ngoài không điều khiển topology.
- Dùng TLS, secret rotation, audit config change; không in secrets/payload nhạy cảm trong logs.
- Multi-tenant: include `tenantId` trong ordering key/dedup scope và không route cross-tenant.
- Retention/PII: outbox và inbox là nơi lưu bản sao dữ liệu; xác định ai được đọc, bao lâu giữ và phương án xóa theo quy định.
- Với CDC, replication slot, connector credentials và sink có quyền cao; giám sát WAL growth và bảo vệ đường transport.

**Đừng gọi “message đã vào DLQ” là dữ liệu đã an toàn theo mọi nghĩa.** DLQ cũng là queue có retention, permissions và failure modes; cần vận hành/backup theo mức quan trọng của nghiệp vụ.

## 20. Các hiểu nhầm thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “Có `@Transactional` quanh save và convertAndSend là atomic” | Spring DB transaction không tự bao trùm RabbitMQ |
| “Publisher confirms giải quyết dual-write DB+broker” | Confirms chỉ nói về broker publish outcome |
| “Outbox row PENDING nghĩa RabbitMQ đã nhận message” | PENDING chỉ là durable intent chưa xác nhận |
| “Outbox dùng một relay thì không bao giờ duplicate” | Crash sau confirm trước mark SENT vẫn có thể duplicate |
| “`SKIP LOCKED` đảm bảo thứ tự publish” | Chỉ giảm concurrent claim cùng row, không giữ per-key publish order |
| “Cùng eventId thì RabbitMQ tự loại message trùng” | RabbitMQ queues không mặc định dedup theo messageId |
| “Confirm ACK luôn đồng nghĩa đã route tới queue đích” | Mandatory return có thể xảy ra rồi confirm ACK |
| “Không có basic.return nghĩa chắc đã vào consumer mong muốn” | Có thể route tới AE/queue khác hoặc publisherReturns chưa bật |
| “SENT nghĩa consumer xử lý thành công” | SENT là relay transport milestone |
| “DB commit rồi ACK consumer mất thì xử lý lại cũng không sao” | Phải có durable dedup/side-effect idempotency |
| “Lease+fencing ngăn được mọi duplicate publish” | Fencing chặn stale DB updates, không thu hồi được publish trên wire |
| “Outbox bảo đảm strict ordering với nhiều relay threads” | Cần ordered per-key relay và/or consumer version gate |
| “CDC có sẵn để publish thẳng RabbitMQ” | Cần sink/bridge/checkpoint/confirms cụ thể |
| “Debezium EventRouter phù hợp mọi bảng outbox mutable” | SMT mặc định insert-only, UPDATE/DELETE có semantics riêng |
| “Outbox thay Saga” | Outbox là local transaction messaging pattern |
| “Quorum queue tạo exactly-once” | Có thể redelivery/duplicate; cần idempotency |
| “Bỏ message PENDING quá hạn để giảm backlog” | Có thể mất event đã commit, phá consistency |
| “Chạy relay trong DB transaction kéo dài là an toàn hơn” | Gây lock contention, không atomic broker |
| “OrderCreated publish trước thì chắc OrderPaid commit sau” | Delivery/consumer concurrency và retries có thể reorder |
| “Một message không vào queue mà status SENT thì do consumer” | Kiểm binding/AE/return/confirm policy trước |

## 21. Bài tập và hướng dẫn kiểm thử

### Bài A — Hai khoảng hở dual-write

Viết sequence diagram cho:

1. `DB COMMIT → crash → không publish`.
2. `Publish confirmed → DB ROLLBACK`.

Giải thích vì sao đổi thứ tự gọi không sửa được cả hai. Thay bằng transaction `orders + outbox` và relay.

### Bài B — Transaction rollback

Giả sử `INSERT orders` thành công nhưng `INSERT outbox` vi phạm unique constraint. Hãy chứng minh cả hai rollback trong một transaction và không tồn tại ghost order mới.

**Oracle:** Order count delta 0, outbox count delta 0; không phụ thuộc RabbitMQ.

### Bài C — Confirm ACK nhưng không route

Exchange `orders.events` tồn tại nhưng chưa có binding `order.created`. Relay publish `mandatory=true`, nhận `basic.return NO_ROUTE` rồi publisher confirm ACK.

1. Có được mark SENT không?
2. Nếu code chỉ kiểm `waitForConfirmsOrDie` thì sao?
3. Khi AE route vào backup queue thì cần kiểm gì thêm?

**Đáp án:** Không theo contract yêu cầu queue nghiệp vụ; cần xử lý return và kiểm topology/alternate routing.

### Bài D — Crash sau confirm

Relay publish E1, broker ACK nhưng process chết trước mark SENT. Khi restart, relay gửi E1 lại.

- Vì sao retry là hợp lý?
- Vì sao phải giữ nguyên eventId?
- Consumer bảo vệ side effect thế nào?
- Có thể đưa ra promise “exactly-once publish” không?

### Bài E — Lease cũ và fencing

Worker A claim gen=7, dừng 45s; B reclaim gen=8 và publish. A tỉnh lại chạy UPDATE `status=SENT` với gen=7.

**Oracle:** UPDATE A ảnh hưởng 0 rows; B có quyền mark theo gen=8. Tuy nhiên vẫn có khả năng **hai publish attempts** trên wire; phải có idempotency downstream.

### Bài F — SKIP LOCKED và thứ tự nghiệp vụ

Hai outbox events cùng `orderId`: E1/v1, E2/v2. Relay A claim v1 rồi chậm; relay B claim v2.

1. `ORDER BY created_at` có giúp v1 vào RabbitMQ trước v2 không?
2. Cần điều kiện gì trong claim SQL để v2 chỉ eligible sau v1 SENT?
3. Nếu v1 bị QUARANTINED thì liveness policy ra sao?
4. Nếu cleanup xóa v1 SENT, cần checkpoint nào?

### Bài G — Java lab

Chạy `TransactionalOutboxRabbitLab` trên môi trường riêng, thu:

- Row `orders`/`outbox_events` ngay sau COMMIT nhưng trước publish.
- Publisher confirm và trạng thái `SENT` sau relay.
- Hai deliveries cùng `messageId`.
- `processed_events` có đúng một marker.
- `order_projection.apply_count` bằng 1.
- Sơ đồ crash sau confirm trước mark SENT (bài mở rộng).

### Bài H — Spring configuration

Cấu hình `publisher-confirm-type=correlated`, `publisher-returns=true`, `template.mandatory=true`. Viết test bằng một binding thiếu:

- `CorrelationData.getFuture().get(...)` có thể trả ACK?
- `getReturn()` được set khi nào?
- Code relay phải phân loại `RETURN` khác `ACK` thế nào?

### Bài I — CDC bridge

Thiết kế pipeline PostgreSQL CDC → bridge → RabbitMQ.

Nêu rõ:

1. DB outbox append-only inserts.
2. Connector offset/checkpoint.
3. Mapping `aggregateid`/eventId/routing.
4. RabbitMQ publisher confirms/returns và sink error handling.
5. Cơ chế retry khi bridge crash sau publish nhưng trước checkpoint.
6. Consumer idempotency và monitoring WAL lag.

### Bài J — Lập thử nghiệm chaos có kiểm soát

Tạo ma trận ba điểm kill:

```text
K1: after DB COMMIT, before publish
K2: after publisher ACK, before outbox SENT
K3: after consumer business COMMIT, before consumer ACK
```

Expected: K1 eventual event, K2 duplicate possible/no duplicate effect, K3 redelivery possible/no duplicate effect.

### Bài K — Capacity planning

Producer ghi 1.500 events/s, relay chỉ publish 1.000 events/s liên tục 40 phút. Tính backlog phát sinh:

\[
(1500-1000) \times (40 \times 60) = 1{,}200{,}000\ rows
\]

Đề xuất index, batch, retention, backpressure, WAL/disk alarms và dashboard để phát hiện sớm.

### Bài L — Chính sách SENT và consumer ACK

Một outbox event `SENT`, RabbitMQ queue Ready=0 nhưng consumer `processed_events` chưa có eventId. Nêu ít nhất bốn khả năng: consumer giữ Unacked, bị TTL/overflow, đi DLQ, binding sai/AE, hoặc consumer ở subscription khác. Vì sao không được kết luận event đã xử lý?

### Bài M — Tính đúng đắn khi external API timeout

Billing consumer charge với idempotencyKey=eventId, response timeout. Nếu provider có thể đã commit, cần query/reconcile trước khi phát thêm lệnh. Nếu provider không hỗ trợ idempotency, cần workflow/compensation và manual review thay vì tự cho exactly-once.

### Bài N — Thiết kế production checklist

Lập bảng các cột:

```text
Invariant | Owner | Durable source | Failure window |
Detection | Retry/Recovery | Duplicate policy | Test evidence
```

Điền tối thiểu 10 bất biến, gồm DB atomic intent, confirm, return, fencing, ordering, consumer effect, DLQ và cleanup.

## 22. Checklist production

- [ ] Business state và outbox cùng **database/transaction manager**, COMMIT/ROLLBACK nguyên tử.
- [ ] Không publish RabbitMQ trực tiếp trong business DB transaction rồi coi là atomic.
- [ ] Outbox có `eventId` ổn định, `aggregateId`, `aggregateVersion` và schema/routing metadata.
- [ ] Có unique constraints cho logical event và per-aggregate version trong đúng phạm vi.
- [ ] Producer command có idempotency khi API request có thể retry.
- [ ] Relay đọc **chỉ rows đã COMMIT**, có index cho trạng thái/next attempt.
- [ ] Claim batch có `SKIP LOCKED`/locking/lease khi nhiều instances.
- [ ] Lease có `claim_generation`/fencing; stale worker không ghi đè DB owner mới.
- [ ] Không giữ DB transaction/row lock trong khi chờ publisher confirms.
- [ ] Có `nextAttemptAt`, exponential backoff/jitter, retry budget và quota.
- [ ] Lỗi schema/routing lâu dài được quarantine và alert, không retry nóng.
- [ ] Message publish persistent, exchange/queue durability phù hợp contract.
- [ ] Publisher dùng confirms, handle ACK/NACK và confirm timeout UNKNOWN.
- [ ] `mandatory=true`/returns bật khi cần chứng minh message route được.
- [ ] Có kiểm expected routing/topology, kể cả alternate exchange khi liên quan.
- [ ] `SENT` chỉ sau confirm + routing criteria, không sau `basicPublish` return.
- [ ] Outbox row giữ retryable khi confirm UNKNOWN, eventId giữ nguyên.
- [ ] Bounded in-flight window và backpressure khi RabbitMQ blocked/down.
- [ ] Không coi publisher ACK là consumer ACK hoặc DB business effect.
- [ ] Consumers có idempotent inbox/processed_events theo `(subscription,eventId)`.
- [ ] Processed marker và DB side effect trong cùng consumer transaction.
- [ ] Consumer manual ACK sau COMMIT hoặc durable handoff; xử lý redelivery.
- [ ] External API side effects có provider idempotency/reconciliation.
- [ ] Nếu cần per-aggregate ordering, relay claim có gate/partition; consumer có version checks.
- [ ] Không dùng `ORDER BY created_at` và `SKIP LOCKED` làm bằng chứng global FIFO.
- [ ] Nếu dùng CDC, đã thiết kế sink/bridge RabbitMQ và checkpoint/offset recovery.
- [ ] CDC Event Router insert-only semantics được tôn trọng.
- [ ] Outbox cleanup retention không xóa unsent/quarantined events không kiểm soát.
- [ ] Per-aggregate ordering checkpoint vẫn còn sau xóa SENT rows.
- [ ] Metrics đo PENDING age, SENDING lease, confirm, RETURN, UNKNOWN, retry, quarantined.
- [ ] Có alert backlog/disk/WAL/CDC replication lag và queue retention/consumer DLQ.
- [ ] Cấu hình RabbitMQ vhost/TLS/ACL, payload validation/PII protection.
- [ ] Đã test các cửa sổ K1/K2/K3 bằng fault injection đúng boundary.
- [ ] Thử nghiệm với quorum/network failures chỉ trên cluster được cấp quyền.
- [ ] Không purge/delete production queues/outbox để làm sạch dashboard.
- [ ] Có runbook replay với **stable eventId**, audit operator và kiểm business state.

## 23. Tổng kết và tài liệu tham khảo

**Bảy kết luận cốt lõi:**

1. **Transactional outbox đóng khoảng hở dual-write** bằng cách COMMIT business state và ý định gửi event trong **một DB transaction**. Một relay khác chuyển row sang RabbitMQ sau đó.
2. **Relay không phải transaction thứ hai của cùng atomic commit.** Sau publisher ACK trước mark SENT có thể crash; retry sẽ tạo duplicate. Vì thế outbox thường cho **at-least-once publication**, không phải exactly-once.
3. **Publisher confirms và mandatory returns đều cần được hiểu đúng.** Confirm ACK có thể đi kèm `basic.return NO_ROUTE`; cả hai chỉ nói về transport, không phải consumer business processing.
4. **Polling relay cần concurrency control và durability.** `SKIP LOCKED` tránh cùng claim một row; lease/fencing chống stale DB updates; vẫn không loại duplicate publish.
5. **Thứ tự theo aggregate cần thiết kế riêng.** Nhiều relays/channels có thể phát `v2` trước `v1`; version checks và per-key ordering gate mới bảo vệ invariant.
6. **Consumers cần idempotency và ACK sau COMMIT.** Khi publisher retry hoặc consumer ACK mất, một logical event có thể được giao nhiều lần. Local exactly-once effect đòi marker và business state cùng transaction.
7. **Polling và CDC là hai cách vận chuyển outbox, không thay pattern nguồn.** Với CDC→RabbitMQ cần bridge/sink có publisher confirms, offset recovery và tracing; không nhầm mặc định Debezium Kafka EventRouter với RabbitMQ publisher.

Tài liệu tham khảo chính thức và nguồn pattern:

1. [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): dual-write problem, transactionally persisting message intent, polling publisher/log tailing và duplicate.
2. [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirms, basic.return order, publisher ACK/NACK, consumer ACK independence.
3. [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): AMQP publish lifecycle, mandatory returns, flow control, publisher data safety.
4. [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): network/connection failures, at-least-once, repeated delivery và recovery.
5. [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange routing, bindings và alternate exchange.
6. [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): replicated queue semantics, majority availability và confirm implications.
7. [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, returns, confirms, thread safety, automatic recovery.
8. [Spring AMQP — RabbitTemplate/AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData.getFuture()`, publisher returns, mandatory, correlated confirms.
9. [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, channel lifecycle và publisher connection.
10. [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): local DB/Rabbit transaction boundaries và giới hạn.
11. [PostgreSQL — SELECT with SKIP LOCKED](https://www.postgresql.org/docs/current/sql-select.html): row locking và concurrent claim work queues.
12. [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transaction behavior và concurrency correctness.
13. [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): unique constraints/atomic idempotency markers.
14. [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/transformations/outbox-event-router.html): append-only outbox structure, eventId/aggregateId key, CDC event routing.
15. [Debezium — Change Data Capture](https://debezium.io/documentation/reference/stable/): connector/source log, offsets và vận hành CDC pipelines.

**Thông điệp cuối:** Hãy coi database COMMIT là sự thật nghiệp vụ, outbox là bằng chứng bền rằng cần phát sự kiện, relay là bộ chuyển thông điệp **có thể retry**, RabbitMQ là hệ thống vận chuyển và consumer là nơi xác nhận tác động của sự kiện. Sự nhất quán đạt được khi **mỗi tầng giữ đúng trách nhiệm, có idempotency và kiểm chứng failure windows**, thay vì kỳ vọng một annotation hoặc một publisher confirm sẽ biến tất cả thành một giao dịch phân tán duy nhất.
