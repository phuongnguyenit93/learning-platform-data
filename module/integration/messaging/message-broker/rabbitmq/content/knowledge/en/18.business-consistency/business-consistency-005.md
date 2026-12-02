# Cửa sổ lỗi của thao tác vừa ghi cơ sở dữ liệu vừa publish trong RabbitMQ

## 1. Bối cảnh: đơn hàng đã được tạo nhưng không có sự kiện

Giả sử Order Service nhận HTTP `POST /orders`. Nghiệp vụ yêu cầu **tạo đơn hàng trong PostgreSQL** và gửi `OrderCreated` qua RabbitMQ tới Billing và Inventory:

~~~java
orderRepository.save(order);
rabbitTemplate.convertAndSend(
    "orders.events", "order.created", event
);
~~~

Nếu application chết **sau khi PostgreSQL đã COMMIT nhưng trước khi RabbitMQ nhận event**, database có order, còn Billing không bao giờ biết. Đảo thứ tự hai dòng cũng không an toàn: nếu RabbitMQ nhận event rồi transaction DB rollback, Billing nhận **event cho order chưa tồn tại**.

Đây là bài toán **dual write** (*hai thao tác ghi trên hai hệ thống độc lập*). RabbitMQ publisher confirms, Spring `@Transactional` và database transactions đều quan trọng, nhưng **không cơ chế nào tự tạo atomic commit xuyên cả PostgreSQL lẫn RabbitMQ**.

Bài thuộc chương **Nhất quán nghiệp vụ** của module RabbitMQ: exchange/queue/binding/routing, gửi/nhận bất đồng bộ bằng Java và Spring AMQP, kết hợp publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue và vận hành cluster.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Chỉ ra các **failure windows** của DB-first và broker-first.
2. Phân biệt DB commit, publisher confirm ACK/NACK, `basic.return`, consumer ACK và business completion.
3. Hiểu vì sao publisher timeout là **UNKNOWN**, không phải chắc chắn failed.
4. Ghi **order + outbox event trong cùng transaction** để không quên ý định publish.
5. Thiết kế dispatcher có claim/lease, retry, confirmation handling và fencing token.
6. Giải thích vì sao transactional outbox cung cấp **at-least-once publication**, không phải exactly-once end-to-end.
7. Dùng inbox/idempotency chặn xử lý trùng ở consumer.
8. Bảo toàn business ordering theo aggregate ID/version khi cần.
9. Thiết kế DLQ, reconciliation, monitoring và failure injection tests.
10. Đánh giá các mẫu Spring transaction, Saga, CDC outbox và AMQP transaction theo đúng phạm vi.

> **Quy tắc then chốt:** Ý định publish phải được **ghi bền cùng nghiệp vụ**, rồi một dispatcher gửi RabbitMQ và kiểm tra kết quả. Khi không biết broker đã nhận hay chưa, **giữ event ID và thử lại**, đồng thời chuẩn bị consumer idempotent.

## 2. Những ranh giới transaction độc lập

~~~mermaid
flowchart LR
    H["HTTP client"] --> API["Order Service"]
    API --> DB["PostgreSQL<br/>orders + outbox"]
    API --> P["RabbitMQ publisher"]
    P --> E["orders.events exchange"]
    E --> Q1["billing.orders queue"]
    E --> Q2["inventory.orders queue"]
    Q1 --> C1["Billing consumer"]
    Q2 --> C2["Inventory consumer"]
    C1 --> DB1["Billing DB"]
    C2 --> DB2["Inventory DB"]
~~~

| Giao dịch/xác nhận | Bao phủ | Không bao phủ |
| --- | --- | --- |
| PostgreSQL `COMMIT` | Những writes trong transaction DB | RabbitMQ nhận event |
| Spring `@Transactional` với JPA/JDBC | DB resources tham gia transaction | Tự sinh distributed commit với broker |
| Publisher confirm ACK | RabbitMQ xử lý publication theo confirm semantics | Order DB đã COMMIT hoặc consumer đã chạy |
| RabbitMQ `basic.return` với `mandatory=true` | Publication không route vào queue theo điều kiện mandatory | DB transaction hoặc business status |
| RabbitMQ AMQP `tx.commit` | Những thao tác transactional trên AMQP channel | PostgreSQL transaction |
| Consumer `basicAck` | Broker settle delivery cho consumer | External API side effect hoặc event ID khác |
| HTTP 201 | Order API đã trả kết quả | Client chắc chắn nhận 201, Billing đã hoàn thành |

### 2.1. ACK cho publication vẫn có thể không route được

Một exchange tồn tại nhưng không có binding phù hợp có thể phát publisher confirm `basic.ack` dù không có queue nào nhận. Khi bật `mandatory=true`, RabbitMQ sẽ gửi `basic.return` cho unroutable message, trước confirm ACK.

Vì vậy dispatcher chỉ mark outbox `SENT` khi:

~~~text
Publisher confirm ACK
AND không nhận mandatory basic.return
AND publication tới topology có durability phù hợp
~~~

Với fanout/topic, `mandatory` chỉ kiểm tra publication có ít nhất một đích phù hợp, **không chứng minh mọi subscriber quan trọng đều có queue và nhận event**. Cần quản trị topology và giám sát subscriber riêng.

## 3. DB-first: commit order rồi mới publish

~~~text
T1 BEGIN DB transaction
T2 INSERT orders
T3 COMMIT
T4 basic.publish(order.created)
T5 Broker accepts/routes publication
T6 Publisher confirm ACK
T7 HTTP 201
~~~

| Process chết ở đâu? | Database | RabbitMQ | Hậu quả |
| --- | --- | --- | --- |
| Trước T3 | Rollback | Chưa publish | Không có committed order; HTTP retry có thể xử lý |
| **T3 → T4** | **Đã COMMIT** | **Chưa hề gửi** | **Missing event nếu ý định publish không được lưu bền** |
| T4 → T5 | Đã COMMIT | Broker có thể chưa nhận | Publisher outcome UNKNOWN |
| T5 → T6 | Đã COMMIT | Broker có thể đã nhận | Confirm mất; retry tạo duplicate |
| T6 → T7 | Đã COMMIT | Broker confirmed | HTTP timeout có thể dẫn đến request trùng |
| Sau T7 | Đã COMMIT | Confirmed | Consumer vẫn có thể fail/retry/duplicate |

**Publisher confirms không giải quyết cửa sổ T3 → T4**: chưa gọi `basic.publish` nên RabbitMQ không có gì để confirm.

### 3.1. HTTP retry không thay thế outbox

Không thể tin rằng client sẽ retry sau khi mất kết nối. Kể cả retry, nếu POST không có idempotency key, server có thể tạo hai orders. HTTP idempotency giải quyết **request duplication**, nhưng không tự khôi phục notification cho order đã commit từ lần đầu.

## 4. Broker-first: publish trước DB commit

~~~text
T1 basic.publish(order.created)
T2 RabbitMQ publisher confirm ACK
T3 BEGIN DB transaction
T4 INSERT orders
T5 COMMIT
~~~

Nếu process chết giữa T2 và T5 hoặc DB constraint violation gây rollback, event đã có trong RabbitMQ nhưng database không có order. Consumer có thể xử lý sớm và gây **ghost event**.

| Failure window | RabbitMQ | Database | Hệ quả |
| --- | --- | --- | --- |
| Trước publish | Chưa có | Chưa có | Có thể retry |
| **Broker accept → trước DB COMMIT** | **Event đã xuất hiện** | **Chưa có order** | **Ghost event** |
| DB rollback sau confirm | Có event | Không có order | Nhất quán nghiệp vụ bị phá vỡ |
| DB commit xong | Có event | Có order | Vẫn cần consumer idempotency |
| Publisher confirm mất | Không rõ | Chưa chắc đã ghi | Retries phức tạp, có duplicate |

Consumer “chờ vài giây nếu chưa thấy order” **không chữa được rollback vĩnh viễn**. Chỉ trì hoãn race và có thể tạo một retry loop tốn tài nguyên.

## 5. Publish bên trong `@Transactional` có an toàn không?

~~~java
@Service
public class OrderService {
    @Transactional
    public void create(CreateOrder cmd) {
        orders.save(map(cmd));
        rabbitTemplate.convertAndSend(
            "orders.events", "order.created", toEvent(cmd));
    }
}
~~~

Spring database `@Transactional` không tự biến RabbitMQ thành một participant trong **atomic DB transaction**. Broker có thể nhận event **trước khi transaction SQL commit**, hoặc publisher lỗi khi DB còn chưa commit.

### 5.1. `@TransactionalEventListener(AFTER_COMMIT)` chỉ giảm một cửa sổ

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT)
public void onOrderCreated(OrderCreated event) {
    rabbitTemplate.convertAndSend(
        "orders.events", "order.created", event);
}
~~~

Nó tránh publish từ transaction đã rollback trong flow bình thường, nhưng **COMMIT → callback** vẫn có crash window. Callback lỗi/máy tắt trước lúc chạy cũng không có pending record bền để phục hồi.

### 5.2. AMQP transaction không bao trùm PostgreSQL

`channel.txSelect(); ... channel.txCommit();` là transaction thuộc AMQP channel. Nếu DB đã commit mà `txCommit` broker lỗi, vẫn có dual-write gap; nếu broker commit trước rồi DB rollback, có ghost event. Việc Spring đồng bộ resources không mặc định là XA/two-phase commit giữa PostgreSQL và RabbitMQ.

## 6. Publisher confirm bị thất lạc: kết quả UNKNOWN

~~~mermaid
sequenceDiagram
    participant D as Dispatcher
    participant B as RabbitMQ
    participant DB as Outbox DB
    D->>DB: Claim evt-101
    DB-->>D: Row + claim token
    D->>B: Publish evt-101
    B--xD: Publisher confirm ACK thất lạc
    Note over D: Outcome UNKNOWN
    D->>DB: Lease expires; giữ row
    D->>B: Retry cùng event ID
    B-->>D: Publisher confirm ACK
    Note over B: Có thể đã có hai broker messages
~~~

| Publisher outcome | Điều được biết | Hành động đúng |
| --- | --- | --- |
| Confirm **ACK** + routable | Broker đã accept publication | Mark SENT nếu claim token còn hợp lệ |
| **NACK** | Broker từ chối trách nhiệm publication | Schedule retry/backoff và ghi lỗi |
| **basic.return** (mandatory) | Không route được | Chặn đánh dấu SENT, alert topology |
| **Timeout / connection lost** | **UNKNOWN**: broker có thể đã nhận | Giữ outbox và retry với **cùng event ID** |

Publisher confirm sequence number là **channel-scoped**, không phải business ID. Một connection mới có sequence counter mới, không thể dùng sequence number làm khóa dedupe xuyên restarts.

### 6.1. Dùng persistent và durable đúng vai trò

Persistent messages vào durable queues hoặc quorum queues kết hợp publisher confirms giúp broker xác nhận publication đã được queue chấp nhận bền vững theo semantics tương ứng. Nhưng điều đó **không** gắn thêm database commit của Order Service hoặc chứng minh Billing đã xử lý.

## 7. Transactional outbox: đưa ý định publish vào cùng SQL COMMIT

Thay vì gọi RabbitMQ trực tiếp trong request, ghi:

~~~sql
BEGIN;
INSERT INTO orders (...);
INSERT INTO outbox_events (..., status) VALUES (..., 'PENDING');
COMMIT;
~~~

Nếu transaction rollback thì **cả order và outbox event rollback**. Nếu transaction commit, **cả hai cùng tồn tại**. Sau đó dispatcher:

~~~text
1. Chọn và claim outbox PENDING đủ điều kiện.
2. Publish message bằng RabbitMQ, persistent + mandatory.
3. Đợi publisher confirms, kiểm tra returned messages.
4. ACK+routable -> mark SENT theo claim token.
5. NACK/return/timeout -> giữ record; retry có backoff.
6. Crash -> lease hết hạn; worker khác claim lại.
~~~

~~~mermaid
flowchart LR
    HTTP["POST /orders"] --> S["Order Service"]
    S --> TX["Một DB transaction"]
    TX --> ORD["orders"]
    TX --> OB["outbox PENDING"]
    OB --> DISP["Dispatcher"]
    DISP --> PUB["RabbitMQ publish + confirms"]
    PUB --> EX["orders.events"]
    EX --> B["Billing"]
    EX --> I["Inventory"]
    DISP -->|"ACK+routable"| SENT["Outbox SENT"]
    DISP -->|"NACK/UNKNOWN"| RET["Retry/lease recovery"]
    RET --> DISP
~~~

### 7.1. Outbox bảo đảm điều gì?

Trong điều kiện DB bền và dispatcher được vận hành:

- Order COMMIT ⇒ ý định publish tồn tại bền để khôi phục.
- Không còn cửa sổ “order commit xong, event chỉ tồn tại trong RAM”.
- Broker unavailable ⇒ outbox backlog tăng nhưng event intent không biến mất.
- Publisher timeout ⇒ record còn để retry.
- Có thể audit event nào chưa publish thành công.

### 7.2. Outbox không tự bảo đảm điều gì?

- Không exactly-once publish (confirm lost ⇒ duplicate).
- Không tự dedupe hay ACK giúp consumer.
- Không tự bảo đảm tất cả subscribers đều đã nhận/commit.
- Không đảm bảo thứ tự khi nhiều dispatcher instances chạy song song.
- Không sửa invalid exchange/routing key hoặc schema incompatible.
- Không thay database backup, retention, alert và reconciliation.

## 8. Các bất biến để kiểm chứng

1. **Atomic intent:** Mỗi order đã COMMIT và cần event phải có outbox row trong cùng transaction.
2. **Stable identity:** event ID, aggregate ID/version, payload snapshot, exchange và routing key ổn định qua retries.
3. **Không mark SENT sớm:** mark chỉ sau confirm ACK và không có mandatory return.
4. **Lease recovery:** IN_FLIGHT có lease hết hạn phải claim lại được.
5. **At-least-once dispatch:** UNKNOWN được retry, chấp nhận broker duplicates.
6. **Consumer idempotency:** Cùng event ID không double-apply business effect.
7. **Ordering rule:** Consumer kiểm tra version nếu event dependency quan trọng.
8. **Operator visibility:** Event stuck/invalid phải có alert và owner.
9. **No implicit deletion:** Không xóa pending outbox rows để giải phóng disk khi broker lỗi.
10. **HTTP semantics:** 201 nghĩa order + outbox intent đã commit, không phải payment đã hoàn tất.

## 9. Những cách “vá nhanh” chưa đóng hết failure window

| Cách làm | Giúp được gì? | Rủi ro còn lại |
| --- | --- | --- |
| Retry publish ngay trong HTTP request | Phục hồi vài lỗi tạm | Process chết sau DB COMMIT nhưng trước publish |
| Gửi task vào `@Async`/executor | HTTP response nhanh hơn | Task trong RAM mất khi process crash |
| `@TransactionalEventListener(AFTER_COMMIT)` | Tránh publish nếu DB rollback | COMMIT → callback vẫn có khoảng trống |
| Broker-first | Không quên gọi publish sau DB commit | Ghost event nếu DB rollback |
| DB-first | Không phát event cho transaction rollback theo flow đơn giản | Missing event trước publish |
| RabbitMQ AMQP `tx.commit` | Channel transactional semantics | Không atomic với PostgreSQL |
| Publisher confirms | Phân biệt ACK/NACK/UNKNOWN sau publish | Không sửa được khoảng trống trước `basic.publish` |
| Quét orders rồi đối chiếu Billing | Có thể reconciliation | Không có event snapshot/version đúng thời điểm |
| **Transactional outbox** | **Event intent sống cùng COMMIT nghiệp vụ** | Phải vận hành dispatcher, idempotent consumers |

Một failure window chỉ xuất hiện một lần trong hàng triệu requests cũng có thể gây sai lệch lâu dài nếu không có đường khôi phục. Hãy coi recovery path là yêu cầu thiết kế, không phải ngoại lệ sau cùng.

## 10. PostgreSQL schema: orders và outbox cùng database

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(120) NOT NULL,
    schema_version INTEGER NOT NULL,
    exchange_name VARCHAR(200) NOT NULL,
    routing_key VARCHAR(200) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    claim_token UUID NULL,
    lease_until TIMESTAMPTZ NULL,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_error TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ NULL,
    CONSTRAINT outbox_state_chk
       CHECK (state IN ('PENDING', 'IN_FLIGHT', 'SENT', 'ERROR'))
);

CREATE INDEX idx_outbox_claim
ON outbox_events (next_attempt_at, created_at, id)
WHERE state IN ('PENDING', 'IN_FLIGHT');

CREATE INDEX idx_outbox_unsent_age
ON outbox_events (created_at)
WHERE state <> 'SENT';
~~~

### 10.1. Những cột không nên bỏ

| Cột | Mục đích |
| --- | --- |
| `event_id` | **Stable logical ID** qua mọi publication retry |
| `aggregate_id` + `aggregate_version` | Business identity/order |
| `event_type` + `schema_version` | Contract cho consumers |
| `exchange_name` + `routing_key` | Destination snapshot tại commit time |
| `payload` | Event snapshot, không đọc lại order hiện thời và giả làm event quá khứ |
| `state` | `PENDING`/`IN_FLIGHT`/`SENT`/`ERROR` |
| `attempts` | Dispatch attempts, **không** phải consumer deliveries |
| `claim_token` + `lease_until` | Ownership/fencing cho nhiều dispatchers |
| `next_attempt_at` | Backoff, tránh busy-loop |
| `sent_at` | Thời điểm dispatcher biết broker confirmed publication |

Có thể thêm uniqueness cho `(aggregate_id, aggregate_version, event_type)` **chỉ khi business contract bảo đảm một event cùng loại trên mỗi version**. Không ép một rule giả lên workflow có nhiều events hợp lệ.

### 10.2. Event envelope nên chứa gì?

~~~json
{
  "eventId": "c4d2320c-08a1-4f3c-8f5b-b8510b593d90",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateId": "c7cc1fdd-2737-419c-85be-1c693d9c1a29",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-28T03:00:00Z",
  "customerId": "48da351c-9ced-4022-9903-642e1ba4396b"
}
~~~

Payload cần nhất quán với dữ liệu đã COMMIT và có schema/version rõ. Nếu event chứa PII, áp dụng minimization, encryption/retention; đừng coi outbox/DLQ là nơi được phép lưu vô hạn thông tin nhạy cảm.

## 11. Spring Service: một `@Transactional` ghi cả order và event intent

Java 17+, Spring Boot 3+, Spring JDBC:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

@Service
public class OrderApplicationService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderApplicationService(
            JdbcTemplate jdbc,
            ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public UUID createOrder(UUID customerId) {
        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        Map<String, Object> event = new LinkedHashMap<>();
        event.put("eventId", eventId.toString());
        event.put("eventType", "OrderCreated");
        event.put("schemaVersion", 1);
        event.put("aggregateId", orderId.toString());
        event.put("aggregateVersion", 1);
        event.put("occurredAt", Instant.now().toString());
        event.put("customerId", customerId.toString());

        String json;
        try {
            json = mapper.writeValueAsString(event);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Cannot serialize OrderCreated", e);
        }

        jdbc.update(
            "INSERT INTO orders " +
            "(id, customer_id, status, version) " +
            "VALUES (?, ?, ?, ?)",
            orderId, customerId, "PENDING_PAYMENT", 1L);

        jdbc.update(
            "INSERT INTO outbox_events (" +
            "id, event_id, aggregate_id, aggregate_version, " +
            "event_type, schema_version, exchange_name, " +
            "routing_key, payload, state) VALUES " +
            "(?, ?, ?, ?, ?, ?, ?, ?, CAST(? AS jsonb), ?)",
            UUID.randomUUID(), eventId, orderId, 1L,
            "OrderCreated", 1, "orders.events",
            "order.created", json, "PENDING");

        // Spring transaction interceptor COMMIT sau khi method
        // hoàn thành; không publish RabbitMQ ở đây.
        return orderId;
    }
}
~~~

### 11.1. Hai INSERT phải cùng COMMIT hoặc cùng rollback

~~~mermaid
sequenceDiagram
    participant H as HTTP/API
    participant S as OrderApplicationService
    participant DB as PostgreSQL
    H->>S: createOrder(customerId)
    S->>DB: BEGIN
    S->>DB: INSERT orders
    S->>DB: INSERT outbox_events(PENDING)
    alt Cả hai thành công
        DB-->>S: COMMIT
        S-->>H: Order ID
    else Constraint error / transaction failure
        DB-->>S: ROLLBACK
        S-->>H: Error or ambiguous HTTP outcome
    end
~~~

`@Transactional` trên public method có hiệu lực khi được gọi qua Spring proxy trong cấu hình transaction tương ứng; self-invocation có thể bỏ qua proxy. Dùng cùng DataSource/transaction manager cho cả hai `jdbc.update`.

### 11.2. Không gọi RabbitTemplate trong phương thức này

Request tạo order chỉ phụ thuộc DB COMMIT. Sau đó dispatcher độc lập publish asynchronously. HTTP 201 nghĩa order và **ý định phát event** đã được ghi bền, **không** hứa Billing hay Inventory đã xong.

### 11.3. HTTP idempotency vẫn cần một lớp riêng

Ví dụ dùng `UUID.randomUUID()` mỗi request để dễ minh họa. Production cần idempotency key của POST/unique request key để tránh tạo hai orders nếu client timeout sau DB COMMIT rồi gửi lại. Outbox bảo vệ notification của mỗi committed order, **không ngăn duplicate HTTP business commands**.

## 12. Dispatcher claim bằng `FOR UPDATE SKIP LOCKED`

Nếu nhiều dispatcher pods đều `SELECT state='PENDING'` rồi publish, một row có thể được publish nhiều lần chỉ vì race. Cần claim nguyên tử và không giữ DB row lock trong suốt network wait.

~~~sql
WITH picked AS (
    SELECT id
    FROM outbox_events
    WHERE (
        state = 'PENDING'
        OR (state = 'IN_FLIGHT' AND lease_until < now())
    )
      AND next_attempt_at <= now()
    ORDER BY created_at, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events AS o
SET state = 'IN_FLIGHT',
    claim_token = :new_token,
    lease_until = now() + interval '45 seconds',
    attempts = attempts + 1
FROM picked
WHERE o.id = picked.id
RETURNING o.id, o.event_id, o.exchange_name,
    o.routing_key, o.payload::text, o.claim_token, o.attempts;
~~~

- `SKIP LOCKED` cho phép nhiều workers claim các rows khác nhau.
- `UPDATE ... RETURNING` là một atomic statement, không có SELECT-rồi-UPDATE race.
- `claim_token` cho phép fencing khi đánh dấu SENT hoặc retry.
- `lease_until` giúp row IN_FLIGHT được worker khác phục hồi khi process crash.
- `next_attempt_at` giữ backoff giữa các attempts.
- `attempts` ở đây là số lần row được claim, không phải RabbitMQ failed delivery counter.

### 12.1. Lease không tạo exactly-once

Nếu worker A chờ confirm lâu hơn 45 giây, lease hết hạn và worker B có thể claim lại cùng row. A và B đều **có thể publish**. Token chỉ ngăn A sửa status sau khi đã mất quyền sở hữu, không thu hồi message đã tới broker.

Production cần lease đủ dài, heartbeat renewal và bounded in-flight. **Consumer inbox/idempotency là bắt buộc** cho những duplicates vẫn có thể xảy ra.

## 13. Spring JDBC: repository claim và mark SENT có fencing

Để không giữ DB transaction mở trong lúc chờ broker, dùng một Spring bean riêng cho các thao tác ngắn. Ví dụ Java 17+ dùng `record` và SQL PostgreSQL.

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public class OutboxStore {

    private final JdbcTemplate jdbc;

    public OutboxStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record Claim(
        UUID id, UUID eventId, String exchange,
        String routingKey, String payload,
        UUID token, int attempts
    ) {}

    @Transactional
    public Optional<Claim> claimOne() {
        UUID token = UUID.randomUUID();

        String sql = """
            WITH picked AS (
                SELECT id FROM outbox_events
                WHERE (
                    state = 'PENDING'
                    OR (state = 'IN_FLIGHT'
                        AND lease_until < now())
                )
                  AND next_attempt_at <= now()
                ORDER BY created_at, id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            UPDATE outbox_events AS o
            SET state = 'IN_FLIGHT',
                claim_token = ?,
                lease_until = now() + interval '45 seconds',
                attempts = attempts + 1
            FROM picked
            WHERE o.id = picked.id
            RETURNING o.id, o.event_id,
                o.exchange_name, o.routing_key,
                o.payload::text, o.claim_token, o.attempts
            """;

        List<Claim> claims = jdbc.query(
            sql,
            (rs, rowNum) -> new Claim(
                rs.getObject("id", UUID.class),
                rs.getObject("event_id", UUID.class),
                rs.getString("exchange_name"),
                rs.getString("routing_key"),
                rs.getString("payload"),
                rs.getObject("claim_token", UUID.class),
                rs.getInt("attempts")),
            token
        );
        return claims.stream().findFirst();
    }

    @Transactional
    public boolean markSent(Claim c) {
        int updated = jdbc.update(
            "UPDATE outbox_events SET " +
            "state='SENT', sent_at=now(), " +
            "claim_token=NULL, lease_until=NULL, " +
            "last_error=NULL " +
            "WHERE id=? AND state='IN_FLIGHT' " +
            "AND claim_token=?",
            c.id(), c.token()
        );
        return updated == 1;
    }

    @Transactional
    public boolean retryLater(
            Claim c, int delaySeconds, String reason) {
        int updated = jdbc.update(
            "UPDATE outbox_events SET " +
            "state='PENDING', " +
            "next_attempt_at=now() + (? * interval '1 second'), " +
            "claim_token=NULL, lease_until=NULL, " +
            "last_error=? " +
            "WHERE id=? AND state='IN_FLIGHT' " +
            "AND claim_token=?",
            delaySeconds, reason, c.id(), c.token()
        );
        return updated == 1;
    }
}
~~~

### 13.1. Tại sao `WHERE claim_token=?` quan trọng?

Worker A claim rồi publish, nhưng trước khi mark SENT thì JVM bị pause. Lease hết hạn; worker B claim row và gửi lại. Nếu A thức dậy và `UPDATE WHERE id=?` không cần token, A có thể sửa state trong lúc B đang xử lý. Với token, A nhận `updated=0` và không được ghi đè ownership.

Token vẫn **không ngăn hai broker copies** nếu cả hai workers đã gửi publication. Consumer idempotency giải quyết phần việc đó.

### 13.2. Delay và max retries

`attempts` trong mẫu là số lần dispatcher **claim**, không phải message bị consumer giao lại. Với broker outage, dùng exponential backoff có cap/jitter và alert oldest age. Nếu hết ngưỡng số lần thử, có thể đưa row sang `ERROR` có owner/ticket, nhưng **không xóa event**. Tùy nghiệp vụ, vài loại lỗi đáng tiếp tục retry cho tới khi operator sửa topology.

## 14. Spring publisher: confirms + returns + stable event ID

Spring Boot lab config:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: labuser
    password: change-in-lab
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
app:
  outbox:
    poll-ms: 500
~~~

Đây là cấu hình **lab**; production dùng secrets/TLS, vhost permissions tối thiểu và topology provisioning. Khi `publisher-confirm-type=correlated`, Spring `CorrelationData.getFuture()` trả về future confirm, `getReturn()` chứa returned message nếu mandatory route thất bại.

### 14.1. Dispatcher Java 17+

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

@Component
public class OutboxDispatcher {

    private final OutboxStore store;
    private final RabbitTemplate rabbit;

    public OutboxDispatcher(
            OutboxStore store,
            RabbitTemplate rabbit) {
        this.store = store;
        this.rabbit = rabbit;
    }

    @Scheduled(fixedDelay = 500)
    public void runOnce() {
        store.claimOne().ifPresent(this::sendOne);
    }

    private void sendOne(OutboxStore.Claim c) {
        try {
            MessageProperties props = new MessageProperties();
            props.setMessageId(c.eventId().toString());
            props.setContentType(
                MessageProperties.CONTENT_TYPE_JSON);
            props.setContentEncoding("utf-8");
            props.setDeliveryMode(
                MessageDeliveryMode.PERSISTENT);

            Message msg = new Message(
                c.payload().getBytes(StandardCharsets.UTF_8),
                props);

            CorrelationData corr = new CorrelationData(
                c.eventId() + ":" + c.token());

            rabbit.send(
                c.exchange(), c.routingKey(), msg, corr);

            // Confirm phía publisher, không phải consumer ACK.
            var confirm = corr.getFuture()
                .get(5, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                store.retryLater(
                    c, backoff(c.attempts()),
                    "publisher NACK: " + confirm.getReason());
                return;
            }

            // Mandatory return vẫn có thể đi cùng ACK.
            if (corr.getReturn() != null) {
                store.retryLater(
                    c, 30, "NO_ROUTE from broker");
                // Production: alert routing/topology.
                return;
            }

            if (!store.markSent(c)) {
                // Lease đã bị worker khác sở hữu.
                // Event có thể đã được gửi 2 lần.
                System.err.println(
                    "Stale outbox claim: " + c.eventId());
            }
        } catch (TimeoutException timeout) {
            // Outcome UNKNOWN, không mark SENT.
            store.retryLater(
                c, backoff(c.attempts()),
                "publisher confirm UNKNOWN");
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            // Để lease hết hạn và worker phục hồi.
        } catch (Exception error) {
            // Connection/DB errors: nếu không sửa state
            // thành công, lease recovery tiếp tục phục hồi.
            store.retryLater(
                c, backoff(c.attempts()),
                "publish/confirm error: " + error);
        }
    }

    private int backoff(int attempts) {
        int exp = Math.min(6, Math.max(0, attempts - 1));
        return Math.min(60, 1 << exp);
    }
}
~~~

### 14.2. Những điều kiện để chạy ví dụ

1. Bật Spring scheduling bằng `@EnableScheduling`.
2. Có PostgreSQL schema ở mục 10, DataSource + transaction manager chuẩn.
3. Exchange `orders.events` được tạo và binding `order.created` đến ít nhất một queue.
4. Spring `publisher-confirm-type=correlated`, `publisher-returns=true`, `mandatory=true` có hiệu lực.
5. Messages persistent, queues durable hoặc quorum tùy delivery SLA.
6. Event payload JSON là UTF-8 và message ID là stable `eventId`.
7. Broker user có quyền publish tới exchange và quyền phù hợp theo vhost.
8. Khi RabbitMQ bị block, dispatcher không tăng số outstanding futures vô hạn.

### 14.3. Tại sao check `getReturn()` sau confirm?

Theo Spring AMQP documentation, với confirms và returns đều bật, correlated return được gán vào `CorrelationData` trước khi future confirm hoàn thành theo contract tương ứng. Publisher confirm ACK **không** tự nói publication có queue đích. Kiểm tra cả hai giúp phát hiện unroutable message.

Nếu exchange đích không tồn tại, broker có thể đóng channel và callback báo lỗi/exception; **không** mark SENT. Với fanout hoặc nhiều subscribers, mandatory chỉ phản ánh ít nhất một route, không chứng minh **mọi** queue mong muốn đều có binding.

### 14.4. Giới hạn của code demo

- Poll một row rồi chờ future đồng bộ cho dễ đọc; throughput production cần asynchronous confirms, batching, bounded concurrency và backpressure.
- `@Scheduled(fixedDelay=500)` dùng giá trị cố định; YAML `app.outbox.poll-ms` phía trên là ví dụ setting, trong snippet code hiện tại chưa được wire vào scheduled expression.
- Lease 45 giây lớn hơn confirm wait 5 giây trong lab, nhưng GC pauses/DB outages có thể làm lease hết, gây duplicate.
- `retryLater` cũng có thể ném lỗi DB; khi đó cần log/alert và chờ lease recovery, không kết luận event biến mất.
- Nên giới hạn chiều dài `last_error`, redact secrets và có audit/metrics.
- Code minh họa publication pipeline; production cần integration tests với RabbitMQ/PostgreSQL thật, xử lý config errors và alert thresholds.
- Khi dispatcher retry sau UNKNOWN, **không sinh `eventId` mới**.

## 15. Crash-window matrix cho transactional outbox

Sơ đồ kiểm chứng:

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant DB as PostgreSQL
    participant D as Dispatcher
    participant R as RabbitMQ
    O->>DB: INSERT order + outbox PENDING
    DB-->>O: COMMIT
    D->>DB: Claim PENDING (token)
    DB-->>D: IN_FLIGHT + payload
    D->>R: Publish
    R-->>D: Confirm ACK
    D->>DB: Mark SENT (token matches)
~~~

| Thời điểm process thất bại | Trạng thái bền | Khôi phục | Có thể duplicate? |
| --- | --- | --- | --- |
| Trước DB COMMIT | Rollback cả order/outbox | HTTP retry có idempotency | HTTP duplicates nếu thiếu key |
| Sau DB COMMIT trước dispatcher claim | Outbox PENDING | Poll sau restart | Không do dispatcher ở bước này |
| Sau claim trước publish | Outbox IN_FLIGHT | Lease expires → re-claim | Có thể nếu publish đã được gọi nhưng app không biết |
| Sau publish trước broker ACK | Outbox IN_FLIGHT | Retry khi lease/backoff | **Có** |
| Broker ACK tới nhưng trước mark SENT | Outbox IN_FLIGHT | Retry | **Có** |
| DB mark SENT thất bại sau broker ACK | Outbox IN_FLIGHT | Retry | **Có** |
| DB mark SENT COMMIT xong | Outbox SENT | Không dispatch lại thông thường | Có thể vẫn có duplicate từ attempts trước |
| Consumer commit xong nhưng ACK mất | Outbox SENT, broker redelivery | Consumer inbox chặn lặp | **Có delivery duplicate** |

Kết luận: Outbox biến cửa sổ **không thể biết phải publish** thành cửa sổ **có thể publish lại**. Đổi lại, duplicates là kết quả có thể xảy ra theo thiết kế.

## 16. Message status không giống business status

Outbox `SENT` chỉ nghĩa dispatcher xác nhận publication theo broker/route criteria. Nó **không có nghĩa**:

- Billing đã charge thành công.
- Inventory đã reserve stock.
- Consumer đã ACK.
- Saga đã hoàn tất.
- Mọi subscriber đã nhận event.
- Order có thể chuyển ngay sang `PAID`.

Domain state nên là `PENDING_PAYMENT`/`PAID`/`FAILED`, được cập nhật bằng business events/result handling với transaction riêng. Không gộp `outbox.sent_at` thành business completion flag.

### 16.1. Nếu cần guaranteed processing từ Billing

Billing xử lý và phát `PaymentAuthorized` hoặc `PaymentFailed` bằng **outbox của Billing**. Order Service consume result, cập nhật order state idempotently, rồi ACK. Đây là workflow nhiều local transactions, thường được điều phối bằng Saga/process manager. Publisher confirm không thay callback/result event.

## 17. Không phải mọi “publish thành công” đều là “giao đúng subscriber”

Ví dụ một topic exchange có:

~~~text
Exchange orders.events (topic)
Binding order.* -> audit.orders
Binding order.created -> billing.orders

Nếu billing.orders binding bị xóa:
  Publish order.created vẫn route tới audit.orders
  mandatory=true KHÔNG trả basic.return
  publisher confirm ACK vẫn có
  nhưng Billing mất notification.
~~~

Do đó:

- Provision queues/bindings bằng IaC hoặc một owner có kiểm soát.
- Có canary/health check cho mandatory subscriptions.
- Theo dõi consumer lag, queue ready/unacked, flow completion.
- Đặt application-level required-subscriber contract nếu workflow đòi Billing nhận từng event.
- Đánh giá topology/routing trước khi đánh dấu end-to-end business thành công.
- Không coi mandatory returns như bằng chứng fanout đã đến **tất cả** queues.

### 17.1. Route sai mà retry nguyên xi mãi

Nếu exchange/routing key hardcode sai, outbox row có thể retry đến vô hạn nhưng không có kết quả. Phân loại `NO_ROUTE` là **configuration/contract error**, alert sớm, cân nhắc chuyển `ERROR` có owner thay vì exponential retry không giới hạn; record và payload vẫn phải được giữ để operator sửa đích rồi phát lại.

## 18. Consumer inbox: sự kiện có thể đến hai lần nhưng DB effect chỉ một lần

Giả sử dispatcher gửi cùng `eventId` hai lần vì confirm ACK đầu bị mất. Billing có thể nhận hai broker messages **đều `redelivered=false`** vì chúng là hai publications độc lập.

**Không dùng `redelivered`, delivery tag, consumer tag hoặc x-death làm business dedupe.** Dùng `eventId` được producer gắn ổn định, unique constraint và transaction.

### 18.1. Schema ở Billing database

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_projection (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    state VARCHAR(32) NOT NULL,
    last_version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

`processed_events` thuộc **Billing DB**, không nhất thiết cùng database với Order Service. Key gồm consumer scope vì Billing và Inventory đều được xử lý một event `evt-101` hợp lệ theo cách riêng.

### 18.2. Transactional `applyOnce()`

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.UUID;

@Service
public class BillingEventApplicationService {

    public record OrderCreated(
        UUID eventId,
        String eventType,
        int schemaVersion,
        UUID aggregateId,
        long aggregateVersion,
        String occurredAt,
        UUID customerId
    ) {}

    private final JdbcTemplate jdbc;

    public BillingEventApplicationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(OrderCreated event) {
        if (!"OrderCreated".equals(event.eventType())
                || event.schemaVersion() != 1
                || event.eventId() == null
                || event.aggregateId() == null
                || event.customerId() == null
                || event.aggregateVersion() != 1) {
            throw new IllegalArgumentException(
                "Invalid OrderCreated contract");
        }

        int inserted = jdbc.update(
            "INSERT INTO processed_events " +
            "(consumer_name, event_id) VALUES (?, ?) " +
            "ON CONFLICT DO NOTHING",
            "billing-order-created", event.eventId()
        );

        if (inserted == 0) {
            // Logical duplicate: business side effect đã commit.
            return;
        }

        jdbc.update(
            "INSERT INTO billing_projection " +
            "(order_id, customer_id, state, last_version) " +
            "VALUES (?, ?, ?, ?) " +
            "ON CONFLICT (order_id) DO NOTHING",
            event.aggregateId(),
            event.customerId(),
            "PENDING_PAYMENT", event.aggregateVersion()
        );
    }
}
~~~

**Hai writes trong một DB transaction.** Nếu insert vào `billing_projection` bị lỗi làm transaction rollback, entry `processed_events` cũng rollback. Message redeliver sẽ được thử lại, không bị đánh dấu “processed” sai.

### 18.3. Business uniqueness không chỉ là event ID

`ON CONFLICT (order_id) DO NOTHING` ở projection giữ ví dụ đơn giản cho **OrderCreated version 1**. Production phải xác minh rằng một order đã tồn tại ở state khác là tình huống hợp lệ/duplicate hay data corruption; không được im lặng skip mọi conflict và coi thành công.

Nếu Billing thực hiện charge tiền, **database inbox không tự atomically bao gồm API call ngoài DB**. Cần idempotency key ở payment gateway, operation status/reconciliation và saga/outbox cho event `PaymentAuthorized`.

## 19. Spring AMQP listener: ACK sau DB commit

Ví dụ `@RabbitListener` với AMQP manual acknowledgements:

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class BillingOrderCreatedListener {

    private final ObjectMapper mapper;
    private final BillingEventApplicationService service;

    public BillingOrderCreatedListener(
            ObjectMapper mapper,
            BillingEventApplicationService service) {
        this.mapper = mapper;
        this.service = service;
    }

    @RabbitListener(
        queues = "billing.orders",
        ackMode = "MANUAL",
        concurrency = "1"
    )
    public void onMessage(Message message, Channel channel)
            throws IOException {

        long tag = message.getMessageProperties()
            .getDeliveryTag();

        try {
            var event = mapper.readValue(
                message.getBody(),
                BillingEventApplicationService.OrderCreated.class);

            // Spring transaction hoàn thành COMMIT
            // khi service.applyOnce() trở về thành công.
            service.applyOnce(event);

            // ACK phải dùng cùng channel đã nhận delivery.
            channel.basicAck(tag, false);

        } catch (JsonProcessingException |
                 IllegalArgumentException badEvent) {
            // Lỗi schema/permanent: DLX hoặc drop nếu thiếu DLX.
            channel.basicReject(tag, false);

        } catch (RuntimeException failure) {
            // Demo: gửi lỗi application sang DLX có owner.
            // Nếu muốn retry transient, cần DLX retry policy
            // hoặc durable retry coordinator thay vì hot loop.
            channel.basicReject(tag, false);
        }
    }
}
~~~

### 19.1. Các điều kiện và giới hạn

- Queue `billing.orders` phải tồn tại, có effective DLX và binding tới parking hoặc retry destination phù hợp.
- Nếu source **không** có DLX, `basicReject(tag,false)` có thể **drop**; production cần kiểm tra topology trước khi nhận traffic.
- `MANUAL` đặt trách nhiệm settle delivery cho application, tránh dùng broker autoAck nếu không chấp nhận mất work khi process crash.
- Khi handler lỗi transient, ví dụ mẫu **cũng dead-letter**; retry nhiều tầng cần classifier/router thiết kế rõ, không tự `basicNack(requeue=true)` vô hạn.
- Exception từ `basicAck`/`basicReject` thường là I/O/channel error: không cố ACK lần hai trên channel đã hỏng.
- `ObjectMapper` cần hợp đồng JSON schema tương thích; với payload xấu, phải log event metadata an toàn và DLQ.
- `@Transactional` của `applyOnce()` phải được gọi qua Spring bean proxy và return sau commit thành công.
- Nếu listener thread offload async handler, việc ACK trước khi async task commit sẽ phá invariant.

### 19.2. Crash sau DB commit trước consumer ACK

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant C as Billing Consumer
    participant DB as Billing DB
    B-->>C: Deliver evt-42
    C->>DB: INSERT inbox + projection
    DB-->>C: COMMIT
    Note over C: JVM chết trước basicAck
    B-->>C: Redeliver evt-42 sau recovery
    C->>DB: Inbox unique conflict
    DB-->>C: Already processed
    C->>B: basicAck duplicate
~~~

Inbox đổi một **duplicate delivery** thành một lần **no-op có kiểm chứng**, giúp business side effect DB áp dụng một lần nếu transaction/inbox được thiết kế đúng.

## 20. Cần tách “transaction của Order” và “transaction của Billing”

~~~text
Order Service DB:
  orders + outbox event -> COMMIT

RabbitMQ:
  publish -> confirm -> route -> deliver

Billing Service DB:
  inbox + projection/payment intent -> COMMIT

Billing:
  ACK delivery -> có thể phát result event bằng own outbox
~~~

Không có một database transaction duy nhất bao trùm cả hai services. **Eventual consistency** là trạng thái tự nhiên: order có thể ở `PENDING_PAYMENT` trong thời gian Billing xử lý. API và người dùng phải thấy trạng thái này rõ ràng.

### 20.1. Saga có thay outbox không?

Không. Saga quản lý **chuỗi business transitions và compensations**. Nhưng mỗi transition vẫn cần reliable event publication; một saga step vừa COMMIT DB vừa publish event cũng chịu dual-write problem nếu không có outbox hoặc cơ chế tương đương.

### 20.2. Trạng thái UNKNOWN của payment khác UNKNOWN của publish

- `Publish UNKNOWN`: không biết broker đã nhận message chưa.
- `Payment UNKNOWN`: không biết đối tác đã charge thành công chưa.
- Hai trạng thái có recovery khác. Publish UNKNOWN retry **cùng event ID**; payment UNKNOWN cần **idempotency key/tra cứu giao dịch** trước khi gửi charge mới.

## 21. Event ordering: outbox không tự giải quyết thứ tự song song

Order cùng `aggregateId=O-7` có hai changes:

~~~text
OrderCreated(version=1)
OrderCancelled(version=2)
~~~

Hai rows được COMMIT theo thứ tự version, nhưng dispatcher A claim version 1 và gặp broker timeout; dispatcher B claim version 2 và publish trước. Consumer có thể nhận version 2 trước version 1.

### 21.1. Khi business cần thứ tự

- Phát `aggregateId` và `aggregateVersion` ổn định trong event payload/header.
- Trên consumer, kiểm tra `currentVersion` và **không apply version 2 trước version 1** nếu event protocol yêu cầu.
- Dùng optimistic concurrency hoặc per-aggregate row lock ở DB.
- Nếu muốn publisher seriality, partition dispatcher theo aggregate key với fencing/one-active-owner.
- Giữ event gap trong parking/deferred state có TTL/alert, đừng retry nóng vô hạn.
- RabbitMQ FIFO chỉ có phạm vi cụ thể; multi-publisher channels, consumers, redelivery và retry làm thay đổi observed business completion order.

### 21.2. Ví dụ version gate ở consumer

~~~sql
-- Chỉ update khi current version là tiền nhiệm.
UPDATE order_projection
SET state = :new_state,
    last_version = :new_version
WHERE order_id = :order_id
  AND last_version = :new_version - 1;
~~~

Nếu update count = 0, cần phân biệt **duplicate/stale event** và **missing predecessor** bằng event ID, version và state. Không ACK bỏ qua một version gap chỉ vì message đến “sai thứ tự”.

### 21.3. CDC outbox có bảo đảm thứ tự?

CDC từ PostgreSQL WAL có thể cung cấp thứ tự commit trong log tại một nguồn, nhưng khi đi qua connectors, partitions, retry, RabbitMQ exchanges và consumers, **không thể suy ra end-to-end business ordering tự động**. Phải xác định contract theo aggregate và test toàn tuyến.

## 22. Khi nào cần outbox sự kiện riêng cho từng subscriber?

Một event `OrderCreated` được publish vào topic exchange; Billing và Inventory có queues riêng. Một outbox row `SENT` chứng minh broker accepted publication theo publisher confirm criteria, **không nói** Billing/Inventory đã hoàn thành.

Nếu nghiệp vụ đòi **cả hai kết quả**:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> WAITING: Outbox OrderCreated committed
    WAITING --> BILLED: PaymentAuthorized received
    WAITING --> RESERVED: InventoryReserved received
    BILLED --> COMPLETE: InventoryReserved received
    RESERVED --> COMPLETE: PaymentAuthorized received
    WAITING --> CANCELLED: Timeout / failure policy
    BILLED --> COMPENSATING: InventoryFailed
    COMPENSATING --> CANCELLED: Refund/compensation
~~~

Đây là một state machine minh họa; state model thực tế phải xử lý cả hai kết quả và race bằng transaction/version checks, không chỉ dựa vào thứ tự message đến.

### 22.1. Những thuật ngữ cần tách

| Thuật ngữ | Điều chứng minh |
| --- | --- |
| Outbox `SENT` | Producer publish accepted theo broker conditions |
| Queue Ready/Unacked | Transport backlog của subscriber |
| Consumer ACK | Delivery được settle |
| Inbox processed | Consumer business transaction đã thực hiện một lần |
| `PaymentAuthorized` event | Billing cho biết business result |
| Saga `COMPLETE` | Workflow đã hội đủ các điều kiện nghiệp vụ |

## 23. Database unavailable có ảnh hưởng gì?

Transactional outbox cố tình đặt **tính đúng của order + intent** dưới trách nhiệm PostgreSQL. Khi PostgreSQL unavailable trước commit, **không trả 201 như thể order đã được lưu**. Khi DB COMMIT thành công nhưng response lost, client cần idempotency/retrieve.

Các lỗi cần phân biệt:

| Lỗi | Ảnh hưởng | Recovery |
| --- | --- | --- |
| DB unavailable trong POST | Không có committed order/outbox chắc chắn | Retry request có idempotency |
| DB commit UNKNOWN do network | Có thể đã commit | Query theo request key/order ID, không tạo order mới mù |
| Broker unavailable | Outbox PENDING tăng | Dispatcher retry/backoff |
| DB unavailable sau publish trước mark SENT | Broker có thể đã nhận | Lease/retry → duplicates |
| DB failover, old worker còn lease token | Lease validity phải được kiểm tra | Fencing/clock + new claim |
| Broker cluster unavailable lâu | Outbox backlog cần capacity | Rate-limit, age/lag alerts |

### 23.1. PostgreSQL durability/backup vẫn là gốc

Outbox không thể cứu ý định publish nếu cả DB mất dữ liệu đã commit do storage catastrophe hoặc backup/restore không phù hợp. Lập kế hoạch WAL/durability/replication/backup và reconciliation tương ứng với SLA. Không gán “exactly once” chỉ vì một bảng SQL tồn tại.

## 24. Broker blocked, retry budget và backlog growth

Nếu RabbitMQ có disk/memory alarms, connections publishing có thể bị block hoặc confirms chậm. Dispatcher không nên tạo hàng triệu pending futures và claim vô hạn trong khi broker không nhận.

### 24.1. Backpressure

- Giới hạn outbox poll batch size/in-flight publishes.
- Dùng retry delay với exponential backoff + jitter khi NACK/timeout.
- Khi bị `connection.blocked`, giảm/tạm dừng publisher throughput.
- Có circuit breaker và threshold cho outbox oldest age.
- Không xóa PENDING rows để làm dashboard đẹp.
- Nếu event có business deadline, xử lý terminal state/reconciliation rõ ràng, không tự xóa.
- Đặt fair scheduling tránh một tenant/schema lỗi chặn toàn bộ backlog.

### 24.2. Ước lượng tồn đọng

Nếu Order Service commit 500 events/giây trong 10 phút broker outage:

\[
N \approx 500 \times 600 = 300{,}000\text{ outbox rows}
\]

Nếu trung bình payload và index/row overhead mỗi event ~4 KiB, riêng dữ liệu logic gần 1,2 GiB trước WAL/indices/vacuum/replication overhead. Đây là sizing **minh họa**, phải đo thực tế. Sau broker recovery, dispatcher cần drain có throttle, không phát cả backlog đồng thời gây retry storm.

## 25. Retention và cleanup rows SENT

`SENT` rows vẫn hữu ích để audit và giải thích publisher retry. Nhưng giữ mãi trong OLTP table làm index phình to, vacuum chậm, queries nặng.

Chiến lược:

1. Chỉ cleanup `SENT` đã quá retention/SLA đã phê duyệt.
2. Không xóa `PENDING`/`IN_FLIGHT`/`ERROR` khi chưa reconciled.
3. Retain event ID cần thiết để điều tra duplicates/replays.
4. Nếu cần, archive sang storage/audit store có retention và access controls phù hợp.
5. Phân vùng outbox theo thời gian khi volume lớn, dùng cleanup batch/partition strategy.
6. Xử lý GDPR/PII/minimization/erasure theo quy định, không mặc định archive payload vĩnh viễn.

**Inbox dedupe window** phải bao phủ khoảng thời gian event có thể được redeliver/replay. Xóa inbox record quá sớm rồi replay event cũ có thể làm side effect lần hai.

## 26. Outbox polling khác CDC ở những điểm nào?

| Tiêu chí | SQL polling | CDC từ DB log |
| --- | --- | --- |
| Triển khai | Dễ bắt đầu với Spring/JDBC | Cần connector/stream/offsets |
| DB tải | Polling, indexes, lock | WAL/change stream/connector overhead |
| Latency | Theo poll interval/DB load | Có thể thấp hơn nếu connector khỏe |
| Delivery | At-least-once, duplicates | Cũng phải xử lý at-least-once/duplicates |
| Ordering | SKIP LOCKED nhiều workers có thể đảo | Log order hữu ích nhưng downstream vẫn có thể đảo |
| Recovery | Lease/row status | Connector offsets, snapshots, retry |
| Operational complexity | Schema/job/metrics | CDC infra, version changes, rebalances |
| Broker confirms | Dispatcher phải xử lý | Connector/sink phải có equivalent delivery guarantees |
| Missing event trước DB commit | Không nếu ghi outbox cùng transaction | Không nếu connector đọc đúng committed outbox changes |

**CDC không phải “bỏ outbox”**: một pattern phổ biến là ghi outbox row transactionally, sau đó CDC đọc row changes thay vì SQL polling. Nếu phát events từ bảng orders bằng CDC, phải thiết kế event shape/version và action semantics, không suy từ mọi row update đều là business event.

## 27. Metrics: biến dual-write gaps thành backlog quan sát được

Outbox biến sự cố “không biết cần publish gì” thành **các records cần gửi và thời gian tồn đọng có thể đo**. Cần metrics cả producer, broker lẫn workflow nghiệp vụ.

| Chỉ số gợi ý | Ý nghĩa | Khi bất thường |
| --- | --- | --- |
| `outbox_pending_rows` | Events chưa được claim | Dispatcher lag/broker down |
| `outbox_in_flight_rows` | Events đang có lease | Lease kẹt/callback chậm |
| `outbox_oldest_unsent_age_seconds` | Độ trễ publication lâu nhất | SLO publication bị vi phạm |
| `outbox_claim_attempts_total` | Số lần claim event | Timeout/retry nhiều |
| `outbox_confirm_ack_total` | Broker ACK | Không thay business completion |
| `outbox_confirm_nack_total` | Broker NACK | Broker/publish failure |
| `outbox_publish_unknown_total` | Timeout/connection lost | Có thể duplicate |
| `outbox_returned_total` | Mandatory NO_ROUTE | Thiếu binding/exchange policy |
| `outbox_stale_claim_total` | Token không còn hợp lệ khi mark SENT | Lease quá ngắn |
| `outbox_mark_sent_db_failure_total` | Broker ACK nhưng DB update lỗi | Có thể republish |
| `consumer_inbox_conflict_total` | Logical event đã xử lý | Dedupe hoạt động |
| `consumer_redelivered_total` | Broker delivery lặp | Crash/ACK lost |
| `business_pending_payment_oldest_age` | Order chờ Billing lâu | Không suy từ outbox SENT |
| `broker_disk_free_bytes` | Dung lượng broker | Resource alarms |
| `queue_ready/unacked` | Backlog subscribers | Consumer chậm/không online |

Đây là **tên metrics đề xuất**, không khẳng định RabbitMQ có sẵn tất cả. Kết hợp RabbitMQ Management/Prometheus, application telemetry, DB queries và traces. Không dùng từng `eventId` làm Prometheus label vì cardinality rất cao.

### 27.1. Structured logs theo event ID

~~~text
service=order
eventId=evt-101
aggregateId=order-778
aggregateVersion=3
outboxRowId=outbox-55
publishAttempt=2
exchange=orders.events
routingKey=order.cancelled
publisherOutcome=UNKNOWN
outboxState=IN_FLIGHT
~~~

Consumer log:

~~~text
service=billing
eventId=evt-101
queue=billing.orders
redelivered=false
inboxOutcome=DUPLICATE
businessCommit=ALREADY_APPLIED
consumerAck=SENT
~~~

Chỉ log correlation IDs và metadata cần thiết; không log payment tokens, thông tin riêng tư hoặc full payload vào metrics/tickets công khai.

## 28. Fault-injection matrix: kiểm thử tại từng COMMIT boundary

| ID | Fault point | Kết quả mong muốn |
| --- | --- | --- |
| F1 | Throw trước INSERT order | Không order, không outbox |
| F2 | Throw sau INSERT order nhưng trước INSERT outbox | DB rollback cả hai |
| F3 | Throw sau INSERT outbox nhưng trước COMMIT | DB rollback cả hai |
| F4 | JVM chết ngay sau DB COMMIT | Order + PENDING outbox bền; dispatcher phục hồi |
| F5 | Dispatcher chết sau claim trước publish | IN_FLIGHT lease hết hạn, được claim lại |
| F6 | Publisher kết nối rớt sau publish trước confirm | Outcome UNKNOWN, thử lại cùng event ID |
| F7 | Broker ACK nhưng DB mark SENT chưa chạy | Retry có thể duplicate, inbox chặn |
| F8 | Unroutable exchange/binding | Mandatory return, outbox không SENT |
| F9 | DB update SENT lỗi sau broker ACK | Outbox retry, có thể duplicate |
| F10 | Worker pause quá lease, worker khác claim | Old token mark SENT trả 0 |
| F11 | Consumer commit xong rồi mất ACK | Redelivery nhưng inbox no-op |
| F12 | Publisher publish lại cùng event ID bằng publication mới | Một business effect theo unique inbox |
| F13 | Event version 2 được publish trước version 1 | Consumer version guard không apply sai |
| F14 | RabbitMQ bị blocked | Outbox PENDING/backoff, không flood |
| F15 | Client HTTP timeout sau order COMMIT | HTTP idempotency key trả lại order đã có |
| F16 | Billing subscription mất binding nhưng Audit vẫn còn | Mandatory không phát return; phải có subscription health check |

### 28.1. Assertions có thể tự động hóa

- F2/F3: DB không có order và outbox tương ứng.
- F4: mọi order COMMIT có event intent bền, dispatcher eventually publish.
- F6/F7/F9: ít nhất một publication có thể tới broker; duplicates có thể có nhưng inbox chỉ một commit.
- F8: `SENT` không được ghi khi `getReturn()` cho biết NO_ROUTE.
- F10: `UPDATE ... WHERE claim_token=oldToken` không thay đổi record.
- F11: redelivery không double insert billing projection/charge.
- F13: version gap được defer/reconcile.
- F15: một idempotency key không tạo hai orders.

### 28.2. Test có barrier thay vì dựa vào sleep

Cài **fault hooks/latches** tại các mốc: vừa COMMIT, vừa claim, trước publish, sau broker accepted, trước mark SENT và trước consumer ACK. Chủ động kill process/đóng connection trên môi trường disposable. `Thread.sleep(100)` thường là test flaky và không bảo đảm tái hiện đúng failure window.

**Không kill broker cluster, full disk hoặc sửa bindings trên production/staging dùng chung để kiểm thử.** Dùng Testcontainers/RabbitMQ/PostgreSQL lab riêng.

## 29. Lab A — Tái hiện dual-write gap

Ví dụ CỐ Ý SAI, chỉ để học:

~~~java
public void unsafeCreateOrder(
        UUID orderId, UUID customerId) {
    jdbc.update(
        "INSERT INTO orders " +
        "(id,customer_id,status,version) " +
        "VALUES (?,?,?,?)",
        orderId, customerId, "PENDING_PAYMENT", 1L);

    // Fault hook: crash sau khi DB đã commit,
    // trước khi RabbitMQ được gọi.
    rabbitTemplate.convertAndSend(
        "orders.events", "order.created",
        "OrderCreated:" + orderId);
}
~~~

1. Tạo PostgreSQL/RabbitMQ riêng cho lab.
2. Cho transaction SQL COMMIT nhưng chặn ngay trước `convertAndSend`.
3. Xác minh order có trong DB, message không có ở queue.
4. Thử đổi thứ tự publish trước DB COMMIT và ép DB rollback.
5. Quan sát event có thể tồn tại dù order không tồn tại.
6. Ghi hai sự cố: **missing event** và **ghost event**.
7. Giải thích vì sao publisher confirm không vá được cả hai cửa sổ.

## 30. Lab B — Transactional outbox phục hồi sau crash

Dùng schema mục 10, Spring `OrderApplicationService`, `OutboxStore` và `OutboxDispatcher`.

1. Provision `orders.events` exchange, Binding `order.created` → Billing queue durable.
2. Tạo một order, xác minh order và outbox `PENDING` cùng COMMIT.
3. Dừng dispatcher trước publish: outbox vẫn còn.
4. Restart dispatcher, quan sát `IN_FLIGHT` rồi `SENT` sau ACK+routable.
5. Tắt RabbitMQ broker lab, tạo order khác; DB vẫn ghi order/outbox nếu không cần đồng bộ payment ngay.
6. Bật broker lại: dispatcher retry và eventually mark SENT.
7. Kiểm tra message ID bằng stable event ID.
8. Quan sát outbox oldest age tăng rồi giảm, không xóa PENDING để làm test xanh.

| Mốc | Domain DB | Outbox | RabbitMQ |
| --- | --- | --- | --- |
| Sau COMMIT | Order có | PENDING | Chưa chắc publish |
| Sau claim | Order có | IN_FLIGHT | Đang gửi/đợi |
| Sau confirm ACK+routable | Order có | SENT | Broker accepted |
| Billing commit/ACK | Billing projection có | SENT | Consumer delivery settled |
| Broker outage | Order vẫn có | PENDING/IN_FLIGHT | Backlog được giữ tại DB |

## 31. Lab C — Lost confirm và inbox deduplication

1. Tạo outbox event `evt-42`.
2. Dispatcher publish, sau đó giả lập mất connection **sau khi broker đã nhận**, trước mark SENT.
3. Cho lease hết hạn rồi retry cùng event ID.
4. Quan sát có thể có hai broker publications cùng `messageId=evt-42`; cả hai lần giao đầu có thể `redelivered=false`.
5. Billing xử lý cả hai messages, nhưng unique inbox chỉ cho một business commit.
6. Dù dispatcher marker cuối là SENT, không được suy ra broker chỉ có một copy.
7. Xem broker publisher confirms và consumer ACK là **hai cơ chế độc lập**.

## 32. Lab D — Returned publication và required subscriber

1. Trên vhost lab, tạo exchange `orders.events` nhưng chưa có queue binding.
2. Gửi với `mandatory=true`, correlated publisher confirms.
3. Quan sát `basic.return` **và** publisher confirm ACK có thể cùng xuất hiện.
4. `correlation.getReturn()` không null ⇒ **không mark SENT**.
5. Tạo binding `order.created` → `billing.orders`, retry cùng event ID.
6. Lần này ACK+routable ⇒ mark SENT.
7. Thêm `audit.orders` binding, rồi bỏ `billing.orders` binding.
8. Publish thử: mandatory có thể không returned vì Audit vẫn là đích.
9. Ghi bài học: cần kiểm tra health của những **required subscriptions**, không chỉ mandatory.

## 33. Lab E — Consumer COMMIT rồi mất ACK

1. Tạo Billing inbox và projection như mục 18.
2. Publish `OrderCreated` event ID ổn định.
3. Consumer commit transaction inbox/projection.
4. Ngắt channel trước `basicAck` trong môi trường lab.
5. Broker redeliver message sau recovery.
6. Consumer gặp inbox unique key, không tạo side effect lần hai.
7. Consumer ACK delivery mới.
8. Với payment API bên ngoài, xác minh idempotency key/reconciliation riêng.

## 34. Runbook: Order DB có record nhưng Billing không thấy

### Bước 1 — Xác định identity

Tìm order ID, HTTP idempotency key, `aggregateVersion` và thời điểm COMMIT. Không tạo order mới chỉ vì client timeout.

### Bước 2 — Tìm outbox row

Kiểm tra `event_id`, `state`, `attempts`, `lease_until`, `next_attempt_at`, `sent_at` và `last_error`. Nếu order COMMIT mà outbox không có, đó là **invariant violation** cần reconciliation, không chỉ là RabbitMQ outage.

### Bước 3 — Nếu PENDING hoặc IN_FLIGHT quá lâu

Kiểm tra dispatcher liveness, DB locks, query claim, lease expiry, next attempt gating, broker connection blocks, confirm futures và backlog.

### Bước 4 — Nếu SENT nhưng Billing không có business result

Xem exchange/routing/bindings, required subscriber queues, consumer count, Ready/Unacked, DLQ/TTL, inbox/projection và business state. Outbox SENT chỉ chứng minh publication scope.

### Bước 5 — Nếu Broker ACK nhưng DB chưa SENT

Có thể mark-SENT DB write failure hoặc stale lease. Đừng update thẳng SENT bằng tay trước khi kiểm tra duplicate risk. Có thể retry với cùng event ID và dùng inbox.

### Bước 6 — Nếu đã nhận event mà payment UNKNOWN

Đối soát payment gateway theo business idempotency key, không charge lại mù. Saga có thể cần compensation và result events được lưu qua outbox của Billing.

### Bước 7 — Khôi phục từng phần

Rate-limit dispatcher, replay có kiểm soát, giám sát oldest ages/confirm/consumer business outcomes. Không xả toàn bộ DLQ trong một lần sau outage.

### Bước 8 — Postmortem

Ghi rõ failure window, dữ liệu nào vẫn bền, event IDs affected, có lost/duplicate không, root cause và test/assertion phải thêm.

## 35. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Điều tra hoặc xử lý |
| --- | --- | --- |
| Order có trong DB, Billing không có event | DB-first dual write gap | Outbox row, dispatcher, transaction code |
| RabbitMQ có OrderCreated, DB order không tồn tại | Broker-first hoặc DB rollback | Timeline publish và COMMIT |
| Trong `@Transactional` vẫn có ghost event | Rabbit publish trước DB COMMIT | Ghi event intent vào outbox |
| Dùng `AFTER_COMMIT` mà vẫn mất notification | Crash trước listener/callback | Durable outbox |
| Publisher confirm ACK nhưng intended queue không nhận | Unroutable hoặc route tới subscriber khác | Mandatory return + bindings |
| Publisher confirm timeout, có hai events | Confirm lost → retry | Same event ID + inbox |
| Outbox PENDING lâu | Dispatcher stopped/broker blocked | Poller/alarms/backoff |
| Outbox IN_FLIGHT mãi | Worker chết, lease không hồi phục | SQL claim/lease/DB clock |
| Outbox SENT dù basic.return có NO_ROUTE | Sai success condition | Chặn SENT khi returned |
| `markSent` trả 0 | Claim token stale | Lease/fencing metrics |
| Billing double-apply event | Thiếu inbox hoặc ghi ngoài transaction | Unique event ID + atomic DB writes |
| Consumer bỏ event vì `redelivered=true` | Dedupe dùng boolean sai | Inbox keyed by event ID |
| OrderCancelled đến trước OrderCreated | Parallel dispatcher, broker retries | Aggregate version guard |
| `NO_ROUTE` retry mãi | Binding/queue/config sai | ERROR alert + topology owner |
| Outbox bảng tăng nhanh | Broker outage hoặc capacity không đủ | Backpressure, sizing |
| RabbitMQ queue Ready thấp nhưng Billing PENDING | Messages Unacked/DLQ hoặc business lỗi | Consumer logs và result events |
| Ack-on-send khiến mất order processing | Consumer ACK trước DB commit | Commit rồi ACK |
| HTTP retry sinh hai orders | Không có idempotency key | Unique request key/response reuse |
| Spring transaction không chạy | Self-invocation/transaction manager khác | Spring proxy & DataSource |
| Mark SENT xong nhưng payment chưa xong | Nhầm publish completion với workflow | Saga/payment status |
| DLQ replay gây double charge | Không đối soát business state | Idempotency key/reconciliation |
| Retry throughput tăng làm broker memory alarm | No bounded outstanding publishes | Rate limit, flow control |
| Outbox cleanup xóa PENDING | Retention rule sai | Chỉ cleanup terminal SENT có kiểm soát |

### 35.1. Ba câu hỏi để khoanh vùng nhanh

1. **Domain DB có COMMIT chưa?** Nếu chưa, không được giả vờ event fact tồn tại.
2. **Outbox có record bền không?** Nếu không, order/event invariant có thể đã bị phá.
3. **RabbitMQ accepted publication chưa, và consumer đã xử lý chưa?** Đây là **hai câu khác nhau**; dùng confirms/returns và inbox/business result riêng.

## 36. Các anti-pattern cần tránh

| Anti-pattern | Vì sao sai | Cách thay |
| --- | --- | --- |
| SQL COMMIT rồi gọi `basicPublish` không có record bền | Crash window mất event | Transactional outbox |
| Publish trước DB COMMIT | Ghost event | Outbox local transaction |
| Một `@Transactional` bao gồm publish và SQL nên “atomic” | Hai resources khác nhau | Transaction DB cho domain+outbox |
| `AFTER_COMMIT` callback duy nhất | Không durable qua crash | Outbox/CDC |
| Chỉ bật publisher confirms | Không sửa gap trước publish | Outbox + confirms |
| Chỉ check confirm ACK | Unroutable vẫn có thể ACK | Mandatory returns |
| Mark SENT trước publisher confirm | Có thể mất event | ACK+routable rồi mark |
| Xóa row sau timeout | UNKNOWN có thể là accepted | Retry stable event ID |
| Sinh `eventId` mới khi retry | Consumer không dedupe được | Reuse event ID |
| Không có lease recovery | Worker crash kẹt IN_FLIGHT | Claim/lease/fencing |
| Update SENT không có token | Stale worker ghi đè | Compare-and-set claim token |
| ACK consumer trước DB commit | Crash làm mất work | Commit rồi ACK |
| Dedupe bằng `redelivered`/delivery tag | Không phải logical ID | Transactional inbox |
| Dedupe lưu RAM | Restart mất state | DB unique constraints |
| Gộp `outbox.SENT` với `Order.PAID` | Publish không bằng xử lý | Saga/result event |
| Bỏ qua aggregate version | Event B apply trước A | Version gate |
| Giữ outbox mãi không cleanup | DB/index/vacuum áp lực | Retention/archive |
| Cleanup toàn bộ `IN_FLIGHT` vì quá lâu | Có thể xóa event chưa gửi | Lease retry/reconciliation |
| Retry route lỗi không có cảnh báo | NO_ROUTE vĩnh viễn | Alert/ERROR owner |
| Release hàng triệu backlog cùng lúc | Broker/downstream quá tải | Throttled catch-up |
| Replay DLQ không đối soát payment | Double charge | Business idempotency |
| Coi CDC là exactly-once end-to-end | Connector và sink cũng có retry | Consumer inbox |
| Chỉ test happy path | Không thấy failure windows | Fault injection |

## 37. Câu hỏi ôn tập

1. Dual write là gì trong một Order Service dùng PostgreSQL và RabbitMQ?
2. Cửa sổ nguy hiểm nào xuất hiện khi DB COMMIT trước broker publish?
3. Nếu publish trước DB COMMIT rồi rollback, consumer có thể gặp điều gì?
4. Vì sao Spring `@Transactional` không tự atomic commit với RabbitMQ?
5. `@TransactionalEventListener(AFTER_COMMIT)` giải quyết và không giải quyết những gì?
6. Publisher confirms bao phủ điều gì? Có bao phủ consumer ACK không?
7. Vì sao ACK của publisher có thể xuất hiện ngay cả khi không có queue nào nhận?
8. `mandatory=true` và `basic.return` giúp phát hiện loại lỗi nào?
9. Mandatory có chứng minh tất cả required subscribers đã nhận event không?
10. Vì sao publisher timeout thường là **UNKNOWN**?
11. Vì sao retry UNKNOWN có thể tạo hai broker messages đều `redelivered=false`?
12. Transactional outbox cần được ghi cùng transaction với đối tượng nghiệp vụ nào?
13. Nếu DB transaction rollback, outbox record phải ra sao?
14. Vì sao event payload nên là snapshot và có schema version?
15. Dispatcher có nhiệm vụ gì ngoài gọi `convertAndSend`?
16. `FOR UPDATE SKIP LOCKED` giải quyết race nào?
17. Tại sao cần `claim_token` và `lease_until`?
18. Có thể publish duplicate khi hai workers dùng lease/fencing đúng không?
19. `SENT` có nghĩa Billing đã hoàn thành payment chưa?
20. Consumer manual ACK nên được gửi trước hay sau DB COMMIT?
21. Transactional inbox cần primary key nào để dedupe?
22. Vì sao không dùng `redelivered` hoặc delivery tag cho business deduplication?
23. Database inbox có bảo đảm external payment API không charge hai lần không?
24. Khi event version 2 đến trước version 1, phải xử lý thế nào?
25. Tại sao nhiều dispatcher instances có thể phá thứ tự publish?
26. HTTP idempotency key có thay thế outbox không?
27. Saga có tự giải quyết dual write trong từng service không?
28. CDC outbox khác SQL polling outbox như thế nào?
29. Broker blocked trong 10 phút sẽ ảnh hưởng gì tới outbox size?
30. Khi nào nên đưa một outbox row sang ERROR thay vì retry mãi?
31. Vì sao không xóa PENDING/IN_FLIGHT rows chỉ để giảm dung lượng?
32. Fault injection nào chứng minh dữ liệu không mất khi process chết sau DB COMMIT?
33. Fault injection nào chứng minh consumer inbox hoạt động?
34. Vì sao cần nhìn cả outbox metrics lẫn business workflow metrics?
35. Điều kiện nào để nói hệ thống có **at-least-once event publication** một cách thực dụng?

## 38. Checklist trước production

- [ ] Mọi business transaction cần event đều ghi outbox trong **cùng DB transaction**.
- [ ] Không publish RabbitMQ trước SQL COMMIT rồi tuyên bố atomic consistency.
- [ ] Không lấy `@TransactionalEventListener(AFTER_COMMIT)` làm cơ chế durable duy nhất.
- [ ] Có stable event ID, aggregate ID/version, schema version và payload snapshot.
- [ ] Có unique constraint cho event ID và HTTP idempotency request key khi cần.
- [ ] Outbox state machine phân biệt PENDING/IN_FLIGHT/SENT/ERROR.
- [ ] Dispatcher claim bằng locking/lease và có fencing token.
- [ ] Lease có timeout/renewal và recovery sau worker crash.
- [ ] Có backoff/cap/jitter, không publish tight loop khi broker down.
- [ ] Publisher confirms correlated được bật.
- [ ] Mandatory returns được bật và xử lý; ACK + return không được mark SENT.
- [ ] Destination exchange/queue/bindings được provision và versioned rõ ràng.
- [ ] Có monitor required subscriber routes, không suy từ mandatory rằng mọi subscriber nhận.
- [ ] Messages persistent và queues durable/quorum theo SLA.
- [ ] Unknown publish outcome được retry với cùng event ID.
- [ ] Có bounded in-flight publishes, rate limit và flow-control handling.
- [ ] Dispatcher chỉ mark SENT theo claim token đang hợp lệ.
- [ ] Không gộp outbox SENT với business PAID/CONFIRMED.
- [ ] Consumer ACK sau DB commit/handoff bền vững.
- [ ] Consumer dùng transactional inbox với unique event ID.
- [ ] Có idempotency key/reconciliation cho external APIs.
- [ ] Có per-aggregate ordering/version gate nếu workflow cần.
- [ ] Có DLQ/parking, retention và replay procedure có approval.
- [ ] Có reconciliation cho business workflow chưa hoàn tất.
- [ ] Monitoring outbox PENDING/IN_FLIGHT/ERROR/oldest age.
- [ ] Monitoring publisher ACK/NACK/UNKNOWN/RETURN, stale claims.
- [ ] Monitoring Billing/Inventory Ready/Unacked, inbox duplicates, business completion.
- [ ] Có capacity plan cho PostgreSQL WAL/outbox backlog khi broker outage.
- [ ] Có SENT retention/archive và không xóa rows còn trách nhiệm.
- [ ] DB backups/replication và quyền truy cập outbox phù hợp.
- [ ] Có migration plan khi đổi schema/event contract/routing topology.
- [ ] Đã kiểm thử crash trước/sau DB COMMIT, publisher ACK và mark SENT.
- [ ] Đã kiểm thử lost confirm, mandatory return, stale token, consumer lost ACK.
- [ ] Đã kiểm thử HTTP idempotency và event version gaps.
- [ ] Không fault-inject trên production hoặc cluster dùng chung.
- [ ] Không ghi PII/secrets vào logs, metrics hoặc DLQ không kiểm soát.
- [ ] Có runbook, owner và alert SLO của publication cũng như workflow nghiệp vụ.

## 39. Kết luận

**Ghi cơ sở dữ liệu rồi publish RabbitMQ** không phải một thao tác nguyên tử. Nếu DB COMMIT trước, application có thể chết trước publish và làm mất notification. Nếu broker nhận trước DB COMMIT, consumer có thể xử lý một ghost event. Publisher confirms, channel transactions hay một annotation `@Transactional` riêng lẻ **không đóng được cả hai cửa sổ**.

Thiết kế transactional outbox thay đổi bài toán:

1. **Order data và outbox event intent được COMMIT trong cùng một SQL transaction.**
2. Dispatcher độc lập claim record, publish persistent message, kiểm tra **confirm ACK + no mandatory return**.
3. Không rõ publish outcome ⇒ **giữ record và retry với stable event ID**.
4. Claim lease/fencing bảo vệ state khỏi stale workers, nhưng không loại bỏ duplicate publications.
5. Consumer có **transactional inbox** và chỉ ACK sau DB COMMIT để tránh double-apply.
6. Business workflow cần **result events/Saga, version guard và reconciliation**; outbox SENT chưa phải business completion.
7. Hệ thống phải giám sát oldest unsent age, routing failures, duplicate ratio, backlog và business pending age.

Một thiết kế bền vững không hứa rằng mọi thứ chỉ xảy ra đúng một lần trong RabbitMQ. Nó bảo đảm **ý định không bị quên sau commit**, các tình huống không rõ kết quả có thể phục hồi, và mọi lần phát lại không phá tính đúng đắn của dữ liệu nghiệp vụ.

### Tài liệu tham khảo chính thức

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publishers and Publishing](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Resource Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — RabbitTemplate and Correlated Publisher Confirms/Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html)
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [PostgreSQL — Explicit Locking (SKIP LOCKED)](https://www.postgresql.org/docs/current/explicit-locking.html)
