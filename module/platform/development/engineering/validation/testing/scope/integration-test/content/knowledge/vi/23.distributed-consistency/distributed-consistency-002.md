# Giao dịch database kết hợp gửi message có thể thất bại ở đâu

> **Chương:** Nhất quán phân tán  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài học sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để kiểm tra các cửa sổ lỗi giữa commit database và gửi message.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **một transaction PostgreSQL và một lần publish Kafka** không tự tạo thành một transaction nguyên tử.
2. Liệt kê các cửa sổ lỗi khi ghi DB trước gửi message, gửi message trước ghi DB, chờ acknowledgement, cập nhật trạng thái outbox và commit consumer offset.
3. Phân biệt lỗi **message bị mất**, **message bị gửi trùng**, **kết quả không xác định do timeout**, **consumer xử lý trùng** và **event đến sai thứ tự**.
4. Thiết kế **transactional outbox** để ghi business state và ý định phát event trong cùng DB transaction.
5. Thiết kế relay có retry, lease/claim, acknowledgement, observability và event ID ổn định; hiểu vì sao outbox thường cho delivery **at-least-once**.
6. Dùng **inbox/processed-events** và idempotent consumer để bảo vệ business effect khi Kafka giao lại message.
7. Phân biệt Kafka transaction/exactly-once trong phạm vi Kafka với tính nguyên tử xuyên PostgreSQL, HTTP provider và các hệ thống khác.
8. Viết JUnit/Spring Boot integration test dùng PostgreSQL và Kafka Testcontainers, tạo lỗi có kiểm soát ở các ranh giới quan trọng và kiểm tra kết quả sau commit.
9. Xử lý side effect ngoài DB bằng idempotency key, saga, compensation và reconciliation khi không thể rollback một dịch vụ đã thực hiện.
10. Đặt deadline, fixture, namespace và cleanup rõ ràng để bài test chạy ổn định trên CI.

## 1. Tình huống: tạo order và phát OrderCreated

Một API nhận yêu cầu tạo đơn hàng. Ứng dụng cần lưu order vào PostgreSQL rồi phát `OrderCreated` để Invoice Service và Reporting Service tiếp tục xử lý:

```text
POST /orders
    -> OrderController
    -> OrderService
         -> PostgreSQL: INSERT orders
         -> Kafka: publish OrderCreated
    -> HTTP 201 Created

Kafka:
    -> InvoiceConsumer
    -> ReportingConsumer
```

Giả sử order có `orderId`, `requestId`, `eventId` và `correlationId`. Đội phát triển muốn bảo đảm:

- Order đã commit thì event cuối cùng phải được phát.
- Nếu order rollback thì consumer không được nhìn thấy event “order đã tạo”.
- Nếu relay hoặc consumer retry, không tạo invoice/report/business effect trùng.
- Mọi hop có thể được liên hệ bằng event ID và correlation ID.
- Khi Kafka hoặc PostgreSQL tạm thời lỗi, hệ thống có thể phục hồi mà không giả vờ thao tác đã thành công.

Đây là bài toán **dual-write**: một business operation cần ghi vào hai hệ thống độc lập. PostgreSQL quản lý transaction của database; Kafka quản lý record và transaction của broker. Một lệnh Java gọi hai API liên tiếp không tự làm cho hai resource cùng commit hoặc cùng rollback.

## 2. Vì sao hai lệnh ghi không nguyên tử?

### 2.1. Ghi DB trước, rồi publish Kafka

Code đơn giản thường trông như sau:

```java
@Transactional
public Order create(CreateOrderCommand command) {
    Order order = orderRepository.save(toOrder(command));

    kafkaTemplate.send(
        "orders.events",
        order.getId().toString(),
        toOrderCreated(order)
    );

    return order;
}
```

Nhìn qua có vẻ hợp lý: method có `@Transactional`, nên người viết có thể nghĩ cả database lẫn Kafka cùng rollback nếu có lỗi. Nhưng annotation này **không tự mở một distributed transaction** bao trùm Kafka.

Các tình huống:

1. PostgreSQL INSERT thành công trong transaction chưa commit.
2. Kafka nhận event và consumer đọc được.
3. Sau đó DB commit thất bại hoặc transaction rollback.
4. Consumer đã nhìn thấy `OrderCreated` nhưng order không tồn tại.

Đó là **phantom event**: message công bố một sự kiện mà database cuối cùng không xác nhận.

Một biến thể khác: DB commit thành công, process chết ngay trước khi gọi `kafkaTemplate.send`. Order tồn tại nhưng event không được phát. Đó là **lost event**.

### 2.2. Publish Kafka trước, rồi commit DB

```java
public Order create(CreateOrderCommand command) {
    Order order = toOrder(command);
    kafkaTemplate.send("orders.events", order.getId().toString(),
            toOrderCreated(order));

    return orderRepository.save(order);
}
```

Nếu Kafka publish thành công nhưng DB insert/commit thất bại, consumer vẫn nhận event. Đổi thứ tự thao tác chỉ đổi cửa sổ lỗi, không giải quyết dual-write.

### 2.3. Chờ future acknowledgement vẫn không tạo atomicity

`KafkaTemplate.send(...)` thường trả về future. Gọi `get(timeout)` giúp producer biết kết quả publish theo acknowledgement/configuration, nhưng vẫn có khoảng trống:

```text
Kafka broker đã nhận record và xác nhận
             |
             v
Ứng dụng nhận acknowledgement
             |
             X  process crash / DB rollback / network response bị mất
             |
             v
PostgreSQL commit hoặc trạng thái local không đồng bộ
```

Acknowledgement của Kafka chỉ nói điều gì đó về **record ở broker** theo cấu hình producer và replication; nó không phải PostgreSQL commit. Tương tự, PostgreSQL commit không chứng minh Kafka đã nhận record.

### 2.4. Bảng cửa sổ lỗi cơ bản

| Trình tự | Điểm lỗi | Kết quả có thể xảy ra | Hệ quả |
| --- | --- | --- | --- |
| DB write → Kafka send | DB rollback sau khi Kafka đã nhận | Event tồn tại, order không tồn tại | Consumer xử lý dữ liệu mồ côi |
| DB commit → process crash trước send | Không có publish attempt | Order có, event mất | Downstream không cập nhật |
| Kafka send → DB commit | DB commit fail | Event có, order không có | Phantom event |
| Kafka send async → method trả về | Future fail sau đó | API đã báo thành công nhưng event không đến | Mất event khó phát hiện |
| Kafka broker ack → response timeout | Client không biết broker đã ghi chưa | Retry có thể gửi trùng | Duplicate record |
| Kafka ack → process crash trước đánh dấu published | Outbox còn pending | Relay gửi lại | At-least-once duplicate |
| Đánh dấu published → send Kafka | Process crash giữa hai thao tác | Không có record nhưng outbox đã hoàn tất | Lost event |
| Consumer DB commit → offset chưa commit | Consumer crash | Kafka giao lại | Duplicate processing |
| Commit offset → consumer DB commit | DB rollback/crash | Kafka không giao lại record | Lost business effect |
| Event mới đến trước event cũ | Relay/consumer concurrency | State bị ghi đè ngược | Sai thứ tự nghiệp vụ |

**Điểm cần nhớ:** Timeout không đồng nghĩa thao tác thất bại. Khi request/ack bị mất, kết quả có thể là **unknown**: hệ thống không biết chắc phía kia đã commit hay chưa.

## 3. Transaction của Spring quản lý phạm vi nào?

### 3.1. `@Transactional` bảo vệ transaction manager được áp dụng

Trong một ứng dụng Spring JDBC/JPA thông thường:

```text
@Transactional
    -> PlatformTransactionManager (ví dụ JpaTransactionManager)
    -> PostgreSQL transaction
        BEGIN
        INSERT / UPDATE / DELETE
        COMMIT hoặc ROLLBACK
```

`@Transactional` không tự biến một `KafkaTemplate.send` thành SQL statement nằm trong transaction PostgreSQL. Kafka producer có cơ chế transaction riêng và một `KafkaTransactionManager` riêng.

Nếu ứng dụng có nhiều transaction manager, cần biết bean nào được chọn, annotation chỉ định manager nào và transaction propagation thực tế ra sao. Không nên suy luận từ việc method có annotation rằng mọi side effect bên trong method đều rollback cùng nhau.

### 3.2. `@TransactionalEventListener(AFTER_COMMIT)` có ích nhưng không durable

Một cách cải thiện là chỉ publish sau khi DB commit:

```java
@Transactional
public Order create(CreateOrderCommand command) {
    Order order = orderRepository.save(toOrder(command));
    applicationEventPublisher.publishEvent(
            new OrderCreatedLocalEvent(order.getId()));
    return order;
}

@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
public void onOrderCreated(OrderCreatedLocalEvent event) {
    kafkaTemplate.send("orders.events",
            event.orderId().toString(),
            loadEvent(event.orderId()));
}
```

Điều này tránh phát event trước commit trong luồng transaction thông thường. Nhưng vẫn có một khoảng trống:

1. PostgreSQL commit thành công.
2. Process chết trước khi callback được chạy hoặc trước khi callback hoàn tất publish.
3. DB đã có order nhưng không có durable record nào cho biết event cần được phát.

Nếu listener chạy bất đồng bộ, lỗi có thể xảy ra sau HTTP response. Nếu Kafka publish timeout, callback cũng không thể rollback DB đã commit.

`AFTER_COMMIT` hữu ích cho một số side effect best-effort hoặc tác vụ có thể tái tạo, nhưng **không thay thế outbox** khi việc phát event là nghĩa vụ bền vững của business transaction.

### 3.3. `REQUIRES_NEW` cũng không giải quyết dual-write

Đưa việc ghi log/event sang một transaction DB độc lập có thể làm transaction đó commit dù transaction business rollback. Điều này phù hợp cho một số audit về **attempt thất bại**, nhưng nếu event mô tả business state đã commit thì có thể tạo dữ liệu sai.

Đừng thêm `REQUIRES_NEW` chỉ để “bảo đảm event không mất”. Nó tạo một transaction database khác, không làm Kafka và transaction business trở thành nguyên tử.

## 4. Các chiến lược giải quyết và giới hạn của chúng

| Chiến lược | Bảo đảm chính | Giới hạn |
| --- | --- | --- |
| Dual-write trực tiếp | Code đơn giản, ít thành phần | Có cửa sổ mất/trùng/phantom event |
| Publish sau commit | Tránh phát trước DB commit | Process crash sau commit vẫn làm mất event |
| Transactional outbox | DB state và ý định phát event cùng commit | Relay có thể gửi trùng; cần consumer idempotent |
| CDC từ outbox | Đọc thay đổi đã commit từ DB log | Cần connector/schema/offset/retention/ops |
| Kafka transaction | Nguyên tử các thao tác trong Kafka transaction | Không tự commit PostgreSQL và HTTP provider |
| XA/distributed transaction | Có thể phối hợp một số XA resources | Chi phí vận hành, lock, availability và tương thích cao |
| Saga | Quản lý nhiều local transactions và compensation | Không phải rollback tức thời; cần state machine/reconciliation |

### 4.1. Khi nào nên dùng outbox?

Outbox phù hợp khi:

- Một thay đổi DB phải tạo event đáng tin cậy.
- DB và broker không chia sẻ transaction manager nguyên tử.
- Event có thể phát trễ trong một khoảng eventual consistency chấp nhận được.
- Hệ thống có thể retry relay và consumer.
- Team có thể vận hành outbox cleanup/retention, lag, retry và alert.

### 4.2. Khi nào CDC có ích?

CDC (Change Data Capture) có thể đọc WAL/binlog của PostgreSQL/MySQL và chuyển outbox row đã commit tới Kafka. Nó giảm việc viết polling relay, nhưng vẫn cần:

- Outbox row được ghi trong cùng DB transaction với business state.
- Connector theo dõi offset và khôi phục sau restart.
- Schema/event contract được quản lý.
- Duplicate/replay vẫn được consumer xử lý an toàn.
- Retention và cleanup không xóa dữ liệu trước khi connector đọc.
- Monitoring connector lag, snapshot, slot/binlog và lỗi serialization.

CDC thay cách **vận chuyển** outbox, không biến consumer effect thành exactly-once xuyên database.

### 4.3. Khi nào cần saga?

Nếu business workflow gọi nhiều dịch vụ có side effect độc lập (reserve inventory, authorize payment, create shipment), một transaction PostgreSQL không thể rollback các hệ thống đó. Saga lưu trạng thái workflow và dùng **compensating action** như release reservation hoặc void authorization khi bước sau thất bại.

Compensation là một thao tác business mới, có thể thất bại hoặc cần retry; nó không xóa lịch sử như DB rollback. Cần idempotency, timeout, state machine và reconciliation.

## 5. Transactional outbox: ghi ý định phát event cùng business state

### 5.1. Luồng cơ bản

```mermaid
flowchart LR
    C["HTTP command"] --> S["OrderService"]
    S --> TX["Một PostgreSQL transaction"]
    TX --> O[("orders")]
    TX --> B[("outbox_events")]
    B --> R["Outbox relay / CDC"]
    R --> K["Kafka broker"]
    K --> I["Idempotent consumer"]
    I --> P[("Projection / downstream DB")]
```

Trong **cùng một PostgreSQL transaction**:

1. Tạo hoặc cập nhật order.
2. Tạo event ID duy nhất.
3. Serialize payload theo schema đã xác định.
4. Ghi outbox row gồm event type, aggregate ID/version, correlation metadata và payload.
5. Commit cả hai.

Nếu transaction rollback, order và outbox row cùng rollback. Nếu commit thành công, outbox row là bằng chứng bền vững rằng event cần được phát, kể cả process chết trước khi relay chạy.

### 5.2. Schema PostgreSQL minh họa

```sql
CREATE TABLE orders (
    id               UUID PRIMARY KEY,
    request_id       UUID NOT NULL UNIQUE,
    sku              VARCHAR(100) NOT NULL,
    quantity         INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor >= 0),
    amount_minor     BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency         CHAR(3) NOT NULL,
    status           VARCHAR(30) NOT NULL,
    version          BIGINT NOT NULL DEFAULT 1,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id          UUID PRIMARY KEY,
    aggregate_type    VARCHAR(80) NOT NULL,
    aggregate_id      UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type        VARCHAR(120) NOT NULL,
    schema_version    INTEGER NOT NULL,
    correlation_id    VARCHAR(160) NOT NULL,
    causation_id      UUID,
    content_type      VARCHAR(100) NOT NULL,
    payload           JSONB NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    attempts          INTEGER NOT NULL DEFAULT 0,
    locked_by         VARCHAR(120),
    locked_until      TIMESTAMPTZ,
    published_at      TIMESTAMPTZ,
    last_error_code   VARCHAR(80)
);

CREATE INDEX ix_outbox_pending
    ON outbox_events(created_at, event_id)
    WHERE published_at IS NULL;
```

Các cột `locked_by`/`locked_until` là gợi ý cho polling relay nhiều worker. Nếu dùng CDC, trạng thái claim/publish có thể khác hoặc không cần các cột này. Không xóa outbox row ngay sau khi gửi nếu retention/replay/audit policy cần giữ lại.

### 5.3. Payload nên là snapshot của sự kiện

Một outbox row có thể lưu snapshot:

```json
{
  "eventId": "9d41b5c4-04bd-4d2e-a84c-8b0d8d9b7b8c",
  "orderId": "6f0f79c5-38d6-41d5-bc93-0d7c985c3b3e",
  "requestId": "a3c2c2c9-96d0-40df-ae6f-4c2ad1ac9a7c",
  "sku": "BOOK-1",
  "quantity": 2,
  "unitPriceMinor": 1500,
  "amountMinor": 3000,
  "currency": "USD",
  "schemaVersion": 1
}
```

Nếu relay chỉ lưu `orderId` rồi sau này query order hiện tại để dựng event, dữ liệu có thể đã đổi. Ví dụ order được tạo ở version 1, sau đó quantity đổi ở version 2 trước khi relay chạy; relay dựng `OrderCreated` bằng trạng thái version 2 sẽ phát sai lịch sử.

Payload outbox nên mô tả **đúng sự kiện đã xảy ra tại transaction commit**, hoặc mang aggregate version/snapshot đủ để tái dựng chính xác. Nếu event được thiết kế theo kiểu notification “order changed” và consumer phải đọc state hiện tại, hãy công bố semantics đó rõ ràng.

### 5.4. Service ghi order và outbox trong một transaction

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    OrderCommandService(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional(rollbackFor = JsonProcessingException.class)
    public OrderCreatedEvent create(
            CreateOrderCommand command,
            String correlationId) throws JsonProcessingException {

        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        long unitPriceMinor = 1500L; // Fixture/catalog price for illustration.
        long amountMinor =
                Math.multiplyExact(unitPriceMinor, command.quantity());

        jdbc.update("""
            INSERT INTO orders(
                id, request_id, sku, quantity,
                unit_price_minor, amount_minor, currency,
                status, version)
            VALUES (?, ?, ?, ?, ?, ?, 'USD', 'CREATED', 1)
            """,
            orderId, command.requestId(), command.sku(),
            command.quantity(), unitPriceMinor, amountMinor);

        OrderCreatedEvent event = new OrderCreatedEvent(
                eventId, orderId, command.requestId(),
                command.sku(), command.quantity(),
                unitPriceMinor, amountMinor, "USD",
                1, correlationId);

        String payload = mapper.writeValueAsString(event);

        jdbc.update("""
            INSERT INTO outbox_events(
                event_id, aggregate_type, aggregate_id,
                aggregate_version, event_type, schema_version,
                correlation_id, content_type, payload)
            VALUES (?, 'Order', ?, 1, 'OrderCreated',
                    1, ?, 'application/json', ?::jsonb)
            """,
            eventId, orderId, correlationId, payload);

        return event;
    }
}
```

Đây là code minh họa; cần DTO/command/imports, schema migration và validation thật của ứng dụng. Điểm cốt lõi là **không gọi Kafka trong transaction này**. Nếu JSON serialization fail trước commit, exception khiến DB transaction rollback; nếu payload đã ghi thành công, order và outbox cùng commit.

Một lưu ý khác: `unitPriceMinor` trong ví dụ là fixture minh họa. Production phải đọc giá authoritative theo business rule và bảo vệ nhất quán của catalog/price snapshot; không hardcode giá trong service.

## 6. Outbox relay: gửi, xác nhận và đánh dấu published

### 6.1. Vì sao thứ tự send/mark quan trọng?

Hai cách sai:

```text
A. UPDATE outbox SET published_at = now()
   rồi mới Kafka send
   -> crash trước send => event mất.

B. Kafka send
   rồi UPDATE outbox SET published_at = now()
   -> crash sau broker ack, trước UPDATE => event có thể gửi lại.
```

Cách B được chọn trong outbox phổ biến vì **duplicate có thể xử lý bằng idempotency**, còn event bị mất sau khi đã đánh dấu published thường khó phục hồi hơn. Điều này dẫn đến delivery **at-least-once**: một logical event có thể xuất hiện nhiều lần.

### 6.2. Relay tối giản cho một worker

```java
@Component
class OutboxRelay {

    private final OutboxRepository outbox;
    private final EventPublisher publisher;

    OutboxRelay(
            OutboxRepository outbox,
            EventPublisher publisher) {
        this.outbox = outbox;
        this.publisher = publisher;
    }

    public void publishPending() {
        for (OutboxMessage message : outbox.findPendingBatch(100)) {
            try {
                publisher.publish(message); // Chờ broker ack.
                outbox.markPublished(message.eventId());
            } catch (Exception failure) {
                outbox.recordAttemptFailure(
                        message.eventId(), classify(failure));
                // Giữ pending để retry theo backoff.
            }
        }
    }
}
```

Đây là **skeleton**, không phải triển khai concurrency đầy đủ. `findPendingBatch` và `markPublished` phải dùng transaction/repository phù hợp; cần backoff, alert, lock/lease và giới hạn batch. Một worker đơn giản có thể xử lý tuần tự; nhiều relay instance cần claim row để tránh cùng xử lý một batch cùng lúc.

Không nuốt lỗi rồi báo toàn bộ relay thành công. Hệ thống cần metric/log cho pending count, oldest pending age, attempt count và last error category.

### 6.3. Publish phải quan sát acknowledgement

```java
@Component
class KafkaEventPublisher implements EventPublisher {

    private final KafkaTemplate<String, OrderCreatedEvent> kafka;

    KafkaEventPublisher(
            KafkaTemplate<String, OrderCreatedEvent> kafka) {
        this.kafka = kafka;
    }

    @Override
    public void publish(OutboxMessage message) throws Exception {
        ProducerRecord<String, OrderCreatedEvent> record =
                new ProducerRecord<>(
                        "orders.events",
                        message.aggregateId().toString(),
                        message.toEvent());

        record.headers().add(
                "event-id", utf8(message.eventId().toString()));
        record.headers().add(
                "event-type", utf8(message.eventType()));
        record.headers().add(
                "schema-version",
                utf8(Integer.toString(message.schemaVersion())));
        record.headers().add(
                "X-Correlation-Id", utf8(message.correlationId()));

        kafka.send(record).get(10, TimeUnit.SECONDS);
    }
}
```

Code minh họa dùng `KafkaTemplate` đồng bộ chờ future để relay chỉ đánh dấu published sau khi nhận ack. Production cần cấu hình producer `acks`, retries, idempotence, timeout, serializer, TLS/SASL và exception classification phù hợp. `get(10, SECONDS)` là ví dụ deadline, không phải giá trị dùng chung cho mọi môi trường.

Ngay cả khi future thành công, relay vẫn có thể chết trước khi DB cập nhật `published_at`. Khi đó message sẽ được gửi lại sau khi lease/pending logic cho phép. **Đừng xóa eventId hoặc sinh event mới trong lần retry.**

### 6.4. Claim batch khi có nhiều relay worker

Một relay production cần tránh hai worker cùng publish một row trong điều kiện bình thường. PostgreSQL có thể dùng `FOR UPDATE SKIP LOCKED` trong transaction ngắn để claim:

```sql
WITH candidates AS (
    SELECT event_id
    FROM outbox_events
    WHERE published_at IS NULL
      AND (locked_until IS NULL OR locked_until < now())
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_events AS o
SET locked_by = :worker_id,
    locked_until = now() + interval '30 seconds',
    attempts = attempts + 1
FROM candidates AS c
WHERE o.event_id = c.event_id
RETURNING o.*;
```

Quy trình:

1. Transaction claim một batch và commit **nhanh**.
2. Relay publish các record ra Kafka **ngoài DB transaction**.
3. Khi broker ack, update `published_at` và clear lease với điều kiện `locked_by=:worker_id`.
4. Nếu publish fail hoặc process chết, lease hết hạn; worker khác có thể claim lại.
5. Nếu broker đã nhận nhưng worker không kịp mark published, row được claim lại và có thể phát trùng.

Không giữ row lock/database transaction mở trong lúc chờ network Kafka lâu: điều đó tăng lock duration, connection usage và nguy cơ ảnh hưởng giao dịch business.

Lease cần lớn hơn thời gian xử lý dự kiến hoặc có heartbeat/renewal. Nếu lease hết hạn trong khi worker đầu vẫn publish, hai worker có thể cùng phát. Vì vậy **lease giảm cạnh tranh**, không thay consumer idempotency.

### 6.5. Không dùng thứ tự created_at làm bảo đảm ordering tuyệt đối

Nhiều relay worker claim batch có thể publish event của cùng aggregate theo thứ tự khác nhau. Nếu domain cần thứ tự:

- Lưu `aggregate_version`/sequence.
- Chỉ claim event tiếp theo khi version trước đã được publish hoặc dùng partition/aggregate lane phù hợp.
- Giữ Kafka key bằng `aggregateId` để các event cùng aggregate vào cùng partition theo partitioner.
- Consumer kiểm version, bỏ/đợi event cũ hoặc quarantine event sai thứ tự theo policy.

Kafka bảo đảm thứ tự trong partition theo offset; nó không sửa được việc relay đã append event theo thứ tự sai.

## 7. Consumer: DB commit và Kafka offset cũng là hai ranh giới

### 7.1. Kịch bản giao lại message

Consumer nhận event và ghi projection:

```text
Kafka poll record E
    -> validate/deserialize
    -> BEGIN PostgreSQL transaction
       INSERT processed_events(E)
       UPDATE order_projection
    -> COMMIT PostgreSQL
    -> commit Kafka offset
```

Nếu process chết sau PostgreSQL commit nhưng trước khi Kafka offset commit, Kafka có thể giao lại event E. Điều này là bình thường với at-least-once processing.

Nếu consumer không deduplicate, lần giao lại có thể:

- Tăng số lượng invoice hai lần.
- Ghi ledger entry duplicate.
- Gửi email hoặc webhook lặp.
- Tăng counter hoặc phát event downstream trùng.

### 7.2. Inbox/processed-events

```sql
CREATE TABLE processed_events (
    event_id       UUID NOT NULL,
    consumer_name  VARCHAR(120) NOT NULL,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    correlation_id VARCHAR(160) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE invoice_projection (
    order_id        UUID PRIMARY KEY,
    amount_minor    BIGINT NOT NULL,
    currency        CHAR(3) NOT NULL,
    source_event_id UUID NOT NULL
);
```

Nếu nhiều consumer độc lập dùng một bảng inbox chung, uniqueness theo `(consumer_name, event_id)` giúp mỗi consumer có side effect riêng.

### 7.3. Insert inbox và business effect trong cùng transaction

```java
@Service
class InvoiceConsumerService {

    private final JdbcTemplate jdbc;

    InvoiceConsumerService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreatedEvent event) {
        int inserted = jdbc.update("""
            INSERT INTO processed_events(
                event_id, consumer_name, correlation_id)
            VALUES (?, 'invoice-projection', ?)
            ON CONFLICT DO NOTHING
            """,
            event.eventId(), event.correlationId());

        if (inserted == 0) {
            return; // Event này đã tạo business effect.
        }

        if (event.amountMinor() < 0
                || event.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid OrderCreated event");
        }

        jdbc.update("""
            INSERT INTO invoice_projection(
                order_id, amount_minor, currency, source_event_id)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (order_id) DO UPDATE SET
                amount_minor = EXCLUDED.amount_minor,
                currency = EXCLUDED.currency,
                source_event_id = EXCLUDED.source_event_id
            """,
            event.orderId(), event.amountMinor(),
            event.currency(), event.eventId());
    }
}
```

Nếu validate hoặc projection update thất bại, transaction rollback cả row `processed_events` và projection. Khi message được giao lại, consumer có thể thử lại. Nếu inbox insert đã commit trong một transaction riêng trước business effect, lỗi sau đó có thể khiến lần retry bị deduplicate nhầm và **mất effect**.

**Chú ý:** Ví dụ dùng `ON CONFLICT DO NOTHING` và uniqueness theo consumer/event. Schema thực cần constraint đúng. Nếu xử lý nhiều event cùng aggregate, upsert phải kiểm aggregate version để event cũ không ghi đè trạng thái mới.

### 7.4. Commit offset sau business transaction

Với Kafka listener, cần thiết kế ack/offset sao cho consumer chỉ xác nhận record sau khi business processing thành công theo policy. Trong một cấu hình listener đồng bộ, handler trả về sau khi service transaction hoàn tất; container mới có thể commit/ack offset theo ack mode.

Nếu listener dispatch sang executor rồi return ngay, container có thể commit offset trước khi DB work hoàn tất. Đó là lỗi nguy hiểm: process chết giữa chừng sẽ khiến message không được giao lại dù effect chưa commit.

Cần kiểm tra rõ:

- Listener có xử lý đồng bộ hay async?
- DB transaction được mở/commit ở đâu?
- Kafka container ack mode/transaction manager nào?
- Retry có thực sự redeliver record sau lỗi?
- Exception có bị catch rồi nuốt không?
- DLT/recovery handler có đánh dấu offset hoàn tất theo policy không?

**Không suy luận** offset semantics chỉ từ `@KafkaListener` annotation; chúng phụ thuộc cấu hình container, transaction manager và error handler.

## 8. Kafka transactions và giới hạn exactly-once

### 8.1. Kafka transaction có thể bảo vệ luồng Kafka → Kafka

Kafka producer transaction có thể kết hợp consume offsets và produce records trong một Kafka transaction, ví dụ Kafka Streams hoặc read-process-write Kafka-native. Nó giúp bảo đảm các Kafka records liên quan được commit/abort cùng nhau theo cơ chế broker.

### 8.2. Nó không tự bao trùm PostgreSQL

Luồng:

```text
Consume Kafka event
    -> UPDATE PostgreSQL
    -> Kafka transaction commit output + offset
```

vẫn có cửa sổ giữa DB commit và Kafka transaction commit:

- DB commit trước, Kafka transaction abort → event được giao lại, cần DB idempotency.
- Kafka offset commit trước DB commit (nếu sắp xếp sai) → có thể mất DB effect.
- Một distributed transaction/XA coordinator có thể phối hợp một số resource có hỗ trợ, nhưng không tự có chỉ vì dùng Spring Kafka + `@Transactional`.

Với PostgreSQL và Kafka, **outbox + inbox/idempotency** thường là cách tiếp cận thực dụng và dễ phục hồi hơn cho nhiều hệ thống.

### 8.3. “Exactly once” phải nói rõ ở ranh giới nào

| Phát biểu | Có thể có nghĩa | Không nên suy ra |
| --- | --- | --- |
| Kafka producer idempotence | Giảm duplicate do retry trong producer session/protocol | Không duplicate qua mọi relay restart/replay |
| Kafka transaction | Atomic commit/abort một nhóm Kafka records/offsets | PostgreSQL/HTTP side effect cũng atomic |
| Consumer idempotency | Một event ID tạo tối đa một business effect trong DB transaction được bảo vệ | Email/provider ngoài DB không tự exactly-once |
| Outbox + retry | Event cuối cùng được phát nếu DB/relay/broker phục hồi và retry tiếp tục | Không bao giờ có duplicate |
| Saga | Workflow tiến tới trạng thái cuối hoặc compensation theo policy | Rollback toàn bộ lịch sử tức thời |

Một câu tuyên bố tốt phải nêu **event delivery, business effect, database boundary, consumer group và điều kiện lỗi**.

## 9. External side effects: payment, email và dịch vụ bên thứ ba

Outbox giải quyết DB → broker nhưng không tự giải quyết DB → HTTP provider:

```text
Order transaction commit
    -> outbox PaymentRequested
    -> Payment worker calls provider
    -> provider may authorize/charge
    -> worker records result
```

Nếu provider đã charge nhưng response timeout, worker không biết chắc charge thành công. Gửi lại với idempotency key mới có thể charge lần hai.

### 9.1. Dùng idempotency key của provider

- Một payment intent có một `paymentAttemptId`/idempotency key ổn định.
- Retry cùng intent giữ nguyên key và payload tương thích.
- Provider phải có contract lưu và deduplicate key.
- Nếu provider không cung cấp idempotency, cần query/reconciliation trước khi retry side effect không an toàn.
- Lưu provider reference và trạng thái `UNKNOWN`/`PENDING` khi kết quả chưa xác định.

### 9.2. Saga và compensation

Một saga minh họa:

```mermaid
stateDiagram-v2
    [*] --> OrderCreated
    OrderCreated --> InventoryReserved: reserve inventory
    InventoryReserved --> PaymentAuthorized: authorize payment
    PaymentAuthorized --> OrderConfirmed: confirm order
    PaymentAuthorized --> Compensation: shipment step fails
    InventoryReserved --> Compensation: payment fails
    Compensation --> InventoryReleased: release reservation
    InventoryReleased --> OrderFailed
    OrderConfirmed --> [*]
    OrderFailed --> [*]
```

Mỗi bước cần:

- State transition bền vững.
- Command/event có idempotency key.
- Timeout và retry budget.
- Compensation có thể retry và có trạng thái riêng.
- Reconciliation khi provider response không rõ.
- Correlation ID/saga ID/causation ID để theo dõi.

Compensation không luôn đảo ngược hoàn toàn hành động: email đã gửi không thể “thu hồi”; payment refund là giao dịch mới; hàng đã giao cần quy trình trả hàng.

## 10. Integration test cần chứng minh điều gì?

### 10.1. Các ranh giới quan trọng

| Test | Môi trường | Bằng chứng | Giới hạn |
| --- | --- | --- | --- |
| DB transaction + outbox | PostgreSQL Testcontainers | Order và outbox commit/rollback cùng nhau | Chưa chứng minh broker |
| Relay → Kafka | PostgreSQL + Kafka Testcontainers | Outbox row được serialize/publish; key/headers đúng | Chưa chứng minh consumer effect |
| Broker ack lost | Kafka thật + deterministic failpoint | Retry có thể tạo duplicate cùng event ID | Không mô phỏng mọi lỗi mạng vật lý |
| Consumer inbox | Kafka + PostgreSQL | Duplicate event chỉ tạo một DB effect | Không bảo vệ provider ngoài DB |
| Consumer offset failure | Kafka + DB + failpoint | Replay sau DB commit không duplicate | Phải kiểm ack config thực |
| Schema evolution | Fixture V1/V2 + real serializer | Consumer đọc dữ liệu lịch sử | Chưa chứng minh semantic nếu thiếu oracle |
| Saga/provider | Provider stub/sandbox + DB | Retry, idempotency, compensation | Stub không chứng minh provider production |
| End-to-end | HTTP + DB + Kafka + consumer | Workflow và trạng thái cuối hội tụ | Đắt hơn, nên chọn critical path |

### 10.2. Test matrix theo cửa sổ lỗi

| ID | Điểm chèn lỗi | Hành động kiểm soát | Kỳ vọng |
| --- | --- | --- | --- |
| D01 | Trước DB commit | Ném exception sau insert order/outbox | Cả hai row rollback, không event |
| D02 | Sau DB commit, trước relay | Dừng relay/process trong test | Order + outbox còn bền vững |
| D03 | Kafka broker không sẵn sàng | Publisher fail trước ack | Outbox vẫn pending, retry sau phục hồi |
| D04 | Broker ack nhưng relay tưởng timeout | Failpoint sau delegate publish | Retry có thể duplicate record nhưng eventId giữ nguyên |
| D05 | Sau publish ack, trước mark published | Crash/failpoint ở relay boundary | Outbox retry; consumer không tạo effect trùng |
| D06 | Consumer trước DB commit | Throw trong transaction handler | Inbox/projection rollback, offset chưa xác nhận theo policy |
| D07 | DB commit xong, trước offset ack | Failpoint trước ack | Redelivery, inbox ngăn duplicate |
| D08 | Consumer nhận duplicate | Gửi cùng eventId hai lần | Một business effect |
| D09 | Event sai schema | Gửi raw bytes malformed | Không cập nhật DB; retry/DLT đúng policy |
| D10 | Event sai aggregate version | Gửi version cũ sau version mới | Không rollback projection về state cũ |
| D11 | Provider response timeout | Provider stub có thể đã nhận request | UNKNOWN/reconcile hoặc retry cùng idempotency key |
| D12 | Hai relay cùng claim | Chạy worker song song | Không tranh lease; duplicate vẫn được xử lý an toàn |
| D13 | Correlation metadata bị mất | Xóa header ở relay/test adapter | Test phát hiện trace workflow đứt |
| D14 | Kafka publish success, DB mark failure | Lỗi PostgreSQL sau ack | Retry cùng eventId |
| D15 | Saga compensation fail | Provider compensation trả lỗi | State còn pending/retry, alert/reconcile |

## 11. JUnit + PostgreSQL và Kafka Testcontainers

### 11.1. Dependencies minh họa

Với Spring Boot 3.x, Java 17+ và Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.kafka:spring-kafka")
    implementation("org.springframework.boot:spring-boot-starter-json")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.springframework.kafka:spring-kafka-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.testcontainers:kafka")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Tên package/API của Kafka Testcontainers thay đổi giữa các major version. Ví dụ dưới đây dùng `org.testcontainers.containers.KafkaContainer` với Confluent Kafka image tương thích với phiên bản Testcontainers hỗ trợ lớp này. Với Testcontainers mới hơn có package Kafka riêng, điều chỉnh dependency/import đồng bộ; không trộn API của các major version.

### 11.2. Khởi động hai dependency thật

```java
@Testcontainers
@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderOutboxIntegrationIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka =
            new KafkaContainer(
                DockerImageName.parse("confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }

    @Autowired OrderCommandService orderService;
    @Autowired OutboxRelay relay;
    @Autowired JdbcTemplate jdbc;

    // Các test methods ở dưới dùng service/relay thật.
}
```

Đây là khung minh họa. `@ServiceConnection` hỗ trợ PostgreSQL trong Spring Boot phù hợp; Kafka bootstrap server được nối qua `@DynamicPropertySource`. Ứng dụng cần migration thật tạo bảng orders/outbox, topic và producer/relay beans được cấu hình từ property này.

Nếu Spring Boot/Testcontainers version của dự án không hỗ trợ `@ServiceConnection` cho PostgreSQL, dùng `@DynamicPropertySource` cho JDBC URL, username và password. Không hardcode `localhost:5432` hoặc `localhost:9092` trong CI.

### 11.3. Kiểm tra DB và outbox cùng commit

```java
@Test
void orderAndOutboxCommitTogether() {
    UUID requestId = UUID.randomUUID();
    String correlationId = "it-" + UUID.randomUUID();

    OrderCreatedEvent event = orderService.create(
            new CreateOrderCommand(
                    requestId, "BOOK-1", 2),
            correlationId);

    Integer orders = jdbc.queryForObject("""
        SELECT COUNT(*) FROM orders
        WHERE id = ? AND request_id = ?
        """, Integer.class, event.orderId(), requestId);

    Integer outbox = jdbc.queryForObject("""
        SELECT COUNT(*) FROM outbox_events
        WHERE event_id = ? AND aggregate_id = ?
          AND correlation_id = ?
        """, Integer.class,
        event.eventId(), event.orderId(), correlationId);

    assertThat(orders).isEqualTo(1);
    assertThat(outbox).isEqualTo(1);
}
```

Method body trên giả định `OrderCommandService` chạy transaction và trả sau khi proxy commit thành công. Vì test gọi Spring-managed bean từ ngoài transaction, query JDBC sau đó quan sát state đã commit.

### 11.4. Kiểm tra rollback không để lại order hoặc outbox

Có thể thêm một failpoint test-only **sau khi cả hai INSERT đã chạy nhưng trước khi method kết thúc**:

```java
@Test
void failureBeforeCommitRollsBackOrderAndOutbox() {
    UUID requestId = UUID.randomUUID();
    String correlationId = "it-" + UUID.randomUUID();

    assertThatThrownBy(() ->
            failingOrderService.createThenFail(
                    new CreateOrderCommand(
                            requestId, "BOOK-1", 2),
                    correlationId))
        .isInstanceOf(InjectedFailure.class);

    Integer orders = jdbc.queryForObject("""
        SELECT COUNT(*) FROM orders WHERE request_id = ?
        """, Integer.class, requestId);

    Integer outbox = jdbc.queryForObject("""
        SELECT COUNT(*) FROM outbox_events
        WHERE correlation_id = ?
        """, Integer.class, correlationId);

    assertThat(orders).isZero();
    assertThat(outbox).isZero();
}
```

`failingOrderService` phải là một Spring bean có `@Transactional` thật; failpoint ném runtime exception trong cùng transaction. Nếu chỉ ném lỗi sau khi transaction đã commit, assertion rollback này không còn đúng.

### 11.5. Kiểm tra relay phát Kafka record từ outbox

Một test tiếp theo dùng consumer riêng đọc raw bytes hoặc DTO:

1. Tạo order qua service.
2. Xác minh outbox row đã commit.
3. Gọi relay một lần.
4. Đọc record từ Kafka Testcontainers bằng consumer group mới.
5. Assert key = `aggregate_id`, header eventId/correlation/schema và payload đúng outbox snapshot.
6. Query `published_at` để xác minh relay chỉ đánh dấu sau acknowledgement theo implementation.

Không lấy Java event object trong cùng method làm expected duy nhất; expected phải dựa vào fixture/database business rule độc lập để bắt lỗi serializer hoặc payload.

### 11.6. Kiểm tra duplicate sau acknowledgement không chắc chắn

Để tái hiện cửa sổ khó, dùng một publisher decorator **chỉ trong test**:

```java
@TestConfiguration
static class AckLossTestConfiguration {

    @Bean
    @Primary
    EventPublisher failOnceAfterBrokerAck(
            KafkaEventPublisher realPublisher) {
        AtomicBoolean first = new AtomicBoolean(true);

        return message -> {
            realPublisher.publish(message); // Đã chờ Kafka ack.
            if (first.compareAndSet(true, false)) {
                throw new TimeoutException(
                    "Injected: acknowledgement lost after broker accepted");
            }
        };
    }
}
```

Đây là **failpoint xác định**, không phải mô phỏng network partition vật lý: broker đã nhận record nhưng relay được báo lỗi như thể ack không tới. Lần chạy relay tiếp theo sẽ publish cùng outbox event lần nữa nếu row vẫn pending.

Test nên chứng minh:

- Kafka có thể có hai records với **cùng eventId** trong cửa sổ lỗi.
- Hai records giữ nguyên `aggregateId`, request ID và correlation ID.
- Consumer inbox ghi nhận một logical event và chỉ tạo một business effect.
- Relay cuối cùng đánh dấu outbox published khi một lần retry nhận ack.

Trong test thực tế, decorator cần được cấu hình vào đúng `EventPublisher` mà relay inject; không tạo bean trùng không kiểm soát. Nếu muốn mô phỏng broker/network thật, có thể dùng Toxiproxy/fault injection riêng; test decorator ở trên hữu ích vì tái lập chính xác cửa sổ “broker accepted, caller không biết”.

### 11.7. Kiểm tra consumer DB commit rồi redelivery

Kịch bản:

1. Kafka giao event E.
2. Consumer ghi `processed_events` + projection trong một PostgreSQL transaction.
3. Test inject lỗi **sau DB commit nhưng trước khi offset được xác nhận**.
4. Broker giao lại E.
5. Consumer chạy lại, inbox insert conflict và bỏ qua business effect.
6. Projection/invoice cuối cùng chỉ có một effect.

Đây là test quan trọng nhất cho at-least-once. Phải kiểm đúng container ack/offset policy; gọi trực tiếp `InvoiceConsumerService.apply(event)` hai lần chỉ kiểm service idempotency, chưa chứng minh Kafka redelivery và offset behavior.

### 11.8. HTTP request thật và transaction test

Nếu luồng bắt đầu từ HTTP:

- Dùng `@SpringBootTest(webEnvironment=RANDOM_PORT)` và `TestRestTemplate`/HTTP client.
- Gửi request với `requestId` và `X-Correlation-Id` riêng.
- Sau HTTP 201, query PostgreSQL xác minh order + outbox đã commit.
- Đợi Kafka record/consumer projection bằng Awaitility có deadline.
- Không dùng `@Transactional` trên test method để kỳ vọng rollback transaction server chạy ở thread khác.
- Cleanup order/outbox/projection theo request/event ID và quan hệ FK.

## 12. Tạo lỗi có kiểm soát thay vì dựa vào timing ngẫu nhiên

### 12.1. Failure injection theo boundary

Một test đáng tin cần điều khiển **đúng điểm thất bại**:

| Điểm cần kiểm tra | Cách tiêm lỗi có thể tái lập | Điều cần quan sát |
| --- | --- | --- |
| Trước DB commit | Test-only exception hook trong transactional service | Order + outbox cùng rollback |
| Sau DB commit, trước relay | Không chạy relay hoặc dừng scheduler | Outbox vẫn pending |
| Trước Kafka broker ack | Publisher decorator ném lỗi trước delegate/ack | Outbox chưa published, retry sau |
| Sau broker ack, trước mark | Delegate publish thành công rồi decorator ném timeout | Retry có thể gửi duplicate cùng eventId |
| Consumer trước DB commit | Throw trong transaction handler | Inbox + projection rollback |
| Consumer sau DB commit, trước offset | Controlled listener/container failpoint | Redelivery và dedup |
| DB tạm unavailable | Fault proxy/stop riêng DB container trong test chuyên biệt | Retry/alert, không đánh dấu success |
| Kafka tạm unavailable | Broker fault/stop/Toxiproxy | Outbox giữ pending và phục hồi |
| External provider response lost | Stub ghi nhận request rồi timeout response | UNKNOWN/reconcile/idempotency |

Đừng dùng một exception ở bất kỳ đâu rồi tuyên bố đã test tất cả failure windows. Vị trí lỗi quyết định resource nào đã commit.

### 12.2. Không dùng `Thread.sleep` để tạo race

Sai:

```java
Thread.sleep(3000);
assertThat(outboxRepository.countPending()).isEqualTo(0);
```

Thời gian trôi qua không chứng minh relay đã chạy hay consumer đã xử lý. Dùng Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertThat(outboxRepository.findByEventId(eventId)
                .orElseThrow().publishedAt())
            .isNotNull();
    });
```

Điều kiện poll cần **đúng mục tiêu**. Nếu test muốn chứng minh “không có event”, polling không thấy event trong một lần chưa phải bằng chứng; phải điều khiển relay/consumer và quan sát trạng thái durable tương ứng.

### 12.3. Clock, lease và retry backoff

- Nếu relay có `next_attempt_at`/lease, inject `Clock` vào business scheduling logic để test retry deterministically.
- PostgreSQL `now()` sử dụng clock của DB; fake Java Clock không tự thay đổi thời gian server.
- Test lease expiry có thể set `locked_until` vào quá khứ trong fixture hoặc dùng DB clock có kiểm soát, thay vì sleep 30 giây.
- Backoff test kiểm số attempt và next retry window, không cần chờ production delay hàng phút.
- Test broker readiness riêng với test business retry để startup latency không bị nhầm thành lỗi outbox.

## 13. Saga, compensation và reconciliation

### 13.1. Local transaction không thể undo provider

Ví dụ order workflow:

1. DB commit order.
2. Inventory service reserve stock.
3. Payment provider authorize.
4. Shipment provider create shipment.
5. Shipment provider timeout nhưng có thể đã tạo shipment.

Không có một `@Transactional` nào trên OrderService có thể rollback những side effect đã commit ở Inventory/Payment/Shipment.

### 13.2. Saga state machine

```mermaid
stateDiagram-v2
    [*] --> OrderCreated
    OrderCreated --> InventoryReserved: reserve inventory
    InventoryReserved --> PaymentAuthorized: authorize payment
    PaymentAuthorized --> OrderConfirmed: confirm order
    PaymentAuthorized --> Compensation: shipment step fails
    InventoryReserved --> Compensation: payment fails
    Compensation --> InventoryReleased: release reservation
    InventoryReleased --> OrderFailed
    OrderConfirmed --> [*]
    OrderFailed --> [*]
```

Mỗi bước cần:

- State transition bền vững.
- Command/event có idempotency key.
- Timeout và retry budget.
- Compensation có thể retry và có trạng thái riêng.
- Reconciliation khi provider response không rõ.
- Correlation ID/saga ID/causation ID để theo dõi.

Compensation không luôn đảo ngược hoàn toàn hành động: email đã gửi không thể “thu hồi”; payment refund là giao dịch mới; hàng đã giao cần quy trình trả hàng.

### 13.3. Reconciliation là một phần của thiết kế

Khi kết quả unknown:

- Query provider bằng provider reference hoặc idempotency key.
- So sánh trạng thái provider với local workflow state.
- Chuyển sang confirmed/failed/compensation pending theo kết quả.
- Ghi audit event và alert khi vượt SLA.
- Không tạo command mới với idempotency key mới chỉ vì request trước timeout.

Integration test có thể dùng WireMock/provider sandbox để mô phỏng “provider đã nhận, response bị mất”, rồi test reconciliation lấy trạng thái cũ thay vì tạo side effect mới.

## 14. Những lỗi phổ biến và cách nhận biết

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Order có nhưng event không có | Crash sau DB commit trước publish | Query outbox/pending lag |
| Consumer nhận event nhưng order không có | Publish trước DB commit hoặc transaction boundary sai | Compare event/order IDs and commit evidence |
| Event xuất hiện hai lần | Ack timeout hoặc crash trước mark published | Same eventId across records |
| Consumer tạo hai invoice | Không có inbox/dedup hoặc inbox tách transaction | Query processed_events + invoice rows |
| Outbox pending tăng mãi | Kafka unavailable, serializer lỗi, relay chết/lease kẹt | Attempts, oldest age, last error |
| Một event bị phát liên tục | Retry không giới hạn, poison event, ack/config sai | DLT, retry budget, error category |
| Consumer state lùi version | Event out-of-order hoặc upsert thiếu version guard | Aggregate sequence và partition/order |
| DB transaction rollback nhưng event vẫn có | Direct publish trước commit | Test failpoint trong DB transaction |
| `@Transactional` không rollback | Self-invocation, sai transaction manager, exception policy | Proxy boundary, manager, rollback rules |
| API trả 201 nhưng outbox không có | Transaction annotation không áp dụng hoặc ghi ngoài tx | Query sau response, transaction integration test |
| Outbox đánh dấu published nhưng Kafka không có record | Mark trước ack hoặc swallowed exception | Audit sequence, relay code |
| Consumer offset đã commit nhưng DB không có effect | Ack trước commit hoặc async work chưa xong | Listener transaction/ack ordering |
| DLT chứa secret | Error handler serialize headers/payload nhạy cảm | DLT fixture/log redaction |
| CI fail ngẫu nhiên | Shared IDs/topics, timing, container lifecycle | UUID fixture, deadline, namespace |

## 15. Bài tập thực hành: Enrollment và EnrollmentCreated

**Bối cảnh:** `Enrollment API` tạo đăng ký khóa học trong PostgreSQL. Sau commit, event `EnrollmentCreated` được phát tới Kafka để Billing và Learning Progress cập nhật.

### 15.1. Business contract

- `POST /enrollments` nhận `requestId`, `learnerId`, `courseId`.
- Một `requestId` chỉ tạo một enrollment theo idempotency policy.
- Enrollment và outbox row phải commit/rollback cùng nhau.
- Event có `eventId` ổn định, `enrollmentId`, `requestId`, schema version và correlation ID.
- Kafka key là `enrollmentId`.
- Consumer Billing ghi processed event và billing projection trong một DB transaction.
- Cùng eventId được giao lại không tạo duplicate charge/invoice.
- Nếu provider thanh toán timeout, workflow ở trạng thái UNKNOWN/PENDING và reconcile bằng provider idempotency key.

### 15.2. Failure matrix

| Case | Tiêm lỗi | Kỳ vọng |
| --- | --- | --- |
| E01 | Validation fail trước transaction | Không có enrollment/outbox |
| E02 | Ném lỗi sau hai INSERT trước commit | Cả hai rollback |
| E03 | DB commit xong, relay chưa chạy | Outbox còn pending |
| E04 | Kafka unavailable | Outbox không đánh dấu published |
| E05 | Broker nhận record nhưng relay nhận timeout giả lập | Retry giữ eventId/correlation |
| E06 | Relay crash trước mark published | Event có thể lặp, consumer idempotent |
| E07 | Consumer fail trước DB commit | Inbox/projection rollback |
| E08 | Consumer DB commit xong, offset ack fail | Redelivery, một business effect |
| E09 | Cùng eventId nhưng payload khác | Phát hiện conflict; không âm thầm chấp nhận |
| E10 | Event schema V1 được replay bởi consumer V2 | Reader/default đúng theo contract |
| E11 | Event version cũ đến sau version mới | Projection không bị ghi lùi |
| E12 | Payment provider đã authorize nhưng response timeout | Reconcile bằng cùng idempotency key |
| E13 | Compensation release inventory timeout | Saga giữ compensation pending và retry |
| E14 | Hai relay workers cùng chạy | Claim/lease và idempotency bảo vệ |
| E15 | Correlation ID bị mất qua outbox | Test phát hiện metadata không khớp |

### 15.3. Các bước thực hành

1. Tạo migration PostgreSQL cho `enrollments`, `outbox_events`, `processed_events` và projection.
2. Viết `EnrollmentCommandService` với `@Transactional`; ghi enrollment và outbox trong cùng transaction.
3. Dùng PostgreSQL Testcontainers để chứng minh commit/rollback atomic trong phạm vi DB.
4. Viết relay dùng publisher abstraction; chờ broker ack trước khi mark published.
5. Dùng Kafka Testcontainers để xác minh key, payload bytes, eventId và correlation headers.
6. Tiêm lỗi sau broker ack nhưng trước mark published; xác minh duplicate cùng eventId có thể xảy ra.
7. Viết consumer idempotent dùng unique processed event ID và transaction chung với projection.
8. Tiêm lỗi sau DB commit nhưng trước offset ack; kiểm tra Kafka redelivery không tạo effect trùng.
9. Gửi event sai schema/metadata; kiểm retry/DLT/quarantine theo policy.
10. Kiểm out-of-order event bằng aggregate version.
11. Mô phỏng payment provider timeout sau khi nhận request; kiểm reconciliation.
12. Ghi rõ bảo đảm ở mỗi boundary và những điều chưa được test.

### 15.4. Câu hỏi tự đánh giá

1. **Vì sao DB commit rồi publish Kafka vẫn có thể mất event?** Process có thể chết giữa hai thao tác; không có outbox nếu chưa lưu durable intent.
2. **Vì sao publish Kafka rồi DB commit vẫn có thể tạo phantom event?** DB có thể rollback sau khi broker đã nhận record.
3. **`@Transactional` có tự bao trùm KafkaTemplate không?** Không; transaction manager và resource khác nhau.
4. **`AFTER_COMMIT` listener có durable không?** Không; process có thể chết sau commit trước callback/publish.
5. **Outbox bảo đảm gì?** Business state và ý định phát event cùng commit trong một DB transaction.
6. **Tại sao outbox có thể phát trùng?** Broker ack có thể đến nhưng relay chết trước khi đánh dấu row published.
7. **Tại sao không mark published trước send?** Crash giữa mark và send sẽ làm mất event.
8. **Inbox insert phải cùng transaction với business effect vì sao?** Nếu inbox commit trước nhưng effect fail, retry bị deduplicate nhầm và mất effect.
9. **Consumer DB commit xong nhưng offset chưa commit thì sao?** Kafka có thể giao lại; inbox/idempotency ngăn duplicate effect.
10. **Kafka exactly-once có bao trùm PostgreSQL không?** Không; Kafka transaction tự nó không tạo distributed transaction.
11. **EventId khác Kafka offset thế nào?** EventId định danh logical business event; offset định vị record trong partition.
12. **Lease có bảo đảm không duplicate không?** Không; worker cũ có thể vẫn publish sau khi lease hết hạn.
13. **Vì sao event cần aggregate version?** Để phát hiện và xử lý out-of-order updates.
14. **Timeout provider payment có nghĩa chưa charge không?** Không; outcome có thể unknown, cần idempotency/reconciliation.
15. **Compensation có phải rollback không?** Không; đó là business action mới để bù một side effect đã xảy ra.

## 16. Checklist trước khi đưa distributed consistency integration test vào CI

- [ ] Tôi xác định rõ DB transaction manager, Kafka producer transaction manager và consumer ack/offset policy.
- [ ] Tôi không giả định `@Transactional` bao trùm PostgreSQL và Kafka chỉ vì cùng nằm trong một Java method.
- [ ] Tôi có test DB write → publish và publish → DB commit failure windows nếu ứng dụng còn dual-write trực tiếp.
- [ ] Với event bắt buộc, order/business state và outbox row được ghi trong **cùng PostgreSQL transaction**.
- [ ] Rollback test chứng minh cả business row và outbox row đều không tồn tại.
- [ ] Payload outbox là snapshot/contract đúng tại thời điểm commit hoặc semantics notification được công bố rõ.
- [ ] EventId, aggregate ID/version, requestId và correlationId có semantics riêng, ổn định qua retry.
- [ ] Relay chỉ mark published sau broker acknowledgement theo policy.
- [ ] Relay retry không sinh eventId mới cho cùng logical event.
- [ ] Relay nhiều worker có claim/lease/locking phù hợp và không giữ DB transaction mở khi chờ network.
- [ ] Tôi chấp nhận duplicate delivery có thể xảy ra và đã có consumer idempotency.
- [ ] Inbox/processed event và business effect nằm trong cùng DB transaction.
- [ ] Consumer offset/ack chỉ được xác nhận sau business processing thành công theo cấu hình.
- [ ] Test có case DB commit xong nhưng offset ack thất bại và kiểm redelivery.
- [ ] Event cùng aggregate có key/partition/sequence policy; consumer xử lý out-of-order rõ.
- [ ] Schema V1/V2, malformed payload, poison message, retry budget và DLT được kiểm tra.
- [ ] Kafka transaction không bị quảng cáo là exactly-once xuyên PostgreSQL/provider.
- [ ] External HTTP side effect có idempotency key và trạng thái UNKNOWN/reconciliation.
- [ ] Saga compensation có state, retry và test lỗi compensation.
- [ ] Testcontainers dùng PostgreSQL/Kafka thật, port động và readiness; không mock broker khi mục tiêu là wire behavior.
- [ ] Failure injection đặt đúng boundary: trước commit, sau commit, trước ack, sau ack, trước offset.
- [ ] Polling dùng deadline/correlation/eventId, không dựa vào `Thread.sleep` cố định.
- [ ] Test fixture có UUID/requestId/eventId/topic/group riêng; cleanup chỉ xóa dữ liệu test sở hữu.
- [ ] Spring TestContext cache và container lifecycle không làm bean trỏ vào container đã dừng.
- [ ] Nếu test HTTP RANDOM_PORT, tôi không kỳ vọng `@Transactional` ở JUnit rollback transaction server.
- [ ] CI ghi oldest outbox age, attempts, event ID an toàn và failure category mà không log secret/PII.
- [ ] Kết luận ghi rõ boundary đã chứng minh: DB atomicity, broker publish, consumer effect hay saga/provider.
- [ ] Không dùng từ “exactly once” nếu chưa chỉ rõ phạm vi và điều kiện.

## Ghi nhớ

Một DB transaction và một lần gửi message là **hai thao tác trên hai resource**, nên luôn có cửa sổ lỗi nếu không có cơ chế phối hợp. Gửi trước commit có thể tạo phantom event; commit trước publish có thể làm mất event; timeout/ack không rõ có thể dẫn tới gửi trùng; consumer commit DB rồi chưa commit offset có thể bị giao lại. **Transactional outbox** ghi business state và ý định phát event trong cùng transaction; relay thường phải chấp nhận at-least-once và giữ event ID ổn định. **Inbox/idempotent consumer** biến duplicate delivery thành một business effect; saga/idempotency/reconciliation xử lý side effect bên ngoài không thể rollback. Hãy dùng **JUnit, Spring TestContext, PostgreSQL và Kafka Testcontainers**, cùng failpoint có kiểm soát, polling có deadline và fixture riêng để kiểm tra từng cửa sổ trước khi tin vào distributed workflow trong CI.
