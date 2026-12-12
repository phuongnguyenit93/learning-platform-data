# Producer, broker, consumer và ranh giới tích hợp cần kiểm tra

## Mục tiêu học tập

Trong hệ thống dùng messaging, một lời gọi `producer.send()` thành công không có nghĩa nghiệp vụ đã hoàn tất. Message có thể đã được ghi vào broker nhưng consumer chưa xử lý; consumer có thể ghi database thành công rồi chết trước khi xác nhận offset; hoặc service có thể commit đơn hàng nhưng crash trước khi gửi sự kiện. Những trường hợp này chỉ xuất hiện khi kiểm thử đúng **ranh giới giữa producer, broker, consumer và tài nguyên nghiệp vụ**.

Bài thuộc chương **Messaging và sự kiện** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, nơi trọng tâm là thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài. Bạn sẽ học cách áp dụng JUnit 5, Spring TestContext, Spring Kafka, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm xây dựng bộ test tin cậy trong CI.

Sau bài này, bạn có thể:

- Vẽ và phân biệt rõ các ranh giới `service → producer → broker → consumer → database/dependency`.
- Định nghĩa event contract có `eventId`, aggregate ID, key, schema version và metadata cần thiết để truy vết, chống trùng.
- Xác minh message thực sự được serialize, publish, lưu và consume qua broker thật thay vì chỉ verify một mock method.
- Giải thích delivery semantics như **at-most-once**, **at-least-once**, retry, offset/ack, duplicate và ordering.
- Viết integration test với Kafka và PostgreSQL Testcontainers, Spring TestContext và assertion bất đồng bộ có thời hạn.
- Kiểm tra transaction boundary, transactional outbox, consumer idempotency, lỗi poison message, retry và dead-letter topic/queue.
- Thiết kế test ổn định khi chạy lặp, song song hoặc khi một dependency phản hồi chậm trong CI.

## 1. Một sự kiện đi qua những đâu?

Giả sử dịch vụ đơn hàng nhận HTTP request tạo đơn, rồi phát `OrderCreated` để dịch vụ báo cáo cập nhật read model.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as Order API
    participant D as PostgreSQL (orders + outbox)
    participant P as Producer / Outbox relay
    participant K as Kafka broker
    participant U as Order consumer
    participant R as Projection database
    C->>A: POST /api/orders
    A->>D: BEGIN, INSERT order + outbox
    D-->>A: COMMIT
    A-->>C: 201 Created
    P->>D: Đọc outbox chưa publish
    P->>K: Publish OrderCreated (key = orderId)
    K-->>P: Acknowledgement
    P->>D: Đánh dấu outbox đã gửi
    K->>U: Deliver record
    U->>R: Transaction: dedupe + update projection
    R-->>U: COMMIT
    U->>K: Commit offset / acknowledgement
~~~

Có ít nhất **sáu ranh giới** độc lập:

1. HTTP → application service: input, authentication, validation, idempotency.
2. Service → database: atomicity của order, outbox và business constraint.
3. Outbox relay/producer → broker: serialization, topic, key, headers, acknowledgement và lỗi gửi.
4. Broker → consumer: subscription, group, partition, deserialization, offset hoặc acknowledgement.
5. Consumer → database/external API: biến sự kiện thành side effect bền vững, duplicate handling.
6. Consumer → broker (ack/retry/DLT): lỗi, retry, chuyển dead-letter và cam kết tiến độ.

Không có một assertion duy nhất như `verify(kafkaTemplate).send(...)` có thể chứng minh toàn bộ hành trình này. Nó chỉ xác nhận code **đã gọi** một mock.

### Năm loại “thành công” dễ nhầm

| Quan sát | Điều thật sự được chứng minh | Chưa được chứng minh |
| --- | --- | --- |
| `service.create()` trả về ID | Service đã trả kết quả | DB có commit chưa, event có phát chưa |
| `kafkaTemplate.send(...)` trả future | Client đã lên lịch gửi | Broker đã lưu record và có ack chưa |
| Future send hoàn thành thành công | Broker đã acknowledgement theo cấu hình producer | Consumer đã xử lý chưa |
| Consumer nhận được record | Broker có phân phối cho consumer | Transaction nghiệp vụ đã commit chưa |
| Database projection có row | Có side effect được quan sát | Offset đã commit chưa, replay có an toàn không |

Khi report kết quả kiểm thử, phải nói rõ **ranh giới nào đã được chứng minh**, không gộp tất cả thành “event đã xử lý thành công”.

## 2. Producer, broker và consumer có trách nhiệm khác nhau

### Producer

Producer nhận event từ domain/application, serialize thành wire format, chọn topic/exchange, key/routing key, headers và gửi đến broker. Với Kafka, `KafkaTemplate.send(...)` trả `CompletableFuture<SendResult<K,V>>` trong các phiên bản Spring Kafka hiện đại. Test cần kiểm payload, key, partition/headers khi cần và send acknowledgement, không chỉ method invocation.

### Broker

Broker là hệ thống trung gian quản lý record, độ bền, routing, phân phối và khả năng replay theo công nghệ cụ thể.

- **Kafka:** topic phân thành partitions, record có offset; consumer group phân công partitions, tiến độ đọc gắn với committed offsets. Record vẫn được giữ theo retention, không bị xóa ngay chỉ vì một consumer đã đọc.
- **RabbitMQ/AMQP:** exchange định tuyến tới queue thông qua binding/routing key, consumer acknowledgement xử lý message; khi nack/requeue, broker có thể phân phối lại theo cấu hình.
- **Các hệ khác:** SQS, NATS JetStream, Pulsar hoặc hệ cloud managed có cơ chế visibility timeout/ack/redelivery và ordering riêng.

### Consumer

Consumer nhận record, deserialize, validate contract, quyết định có thể xử lý không, gọi service/domain, ghi DB và xác nhận đã xử lý. Một consumer đúng cần có chính sách cho duplicate, retry, poison message, concurrency và commit/ack.

| Khía cạnh | Kafka | RabbitMQ điển hình |
| --- | --- | --- |
| Đích gửi | Topic/partition | Exchange → queue |
| Thứ tự | Theo partition; không bảo đảm thứ tự toàn topic | Phụ thuộc queue, concurrency và requeue |
| Tiến độ | Offset commit cho consumer group | Ack/nack cho delivery |
| Replay | Có thể seek/reset offset trong retention | Message đã ack thường không có cơ chế replay tương đương |
| Dead-letter | Thường quy ước `.DLT` và publisher xử lý lỗi | DLX/DLQ theo policy/binding |
| Test tích hợp quan trọng | Key, offset, group, partition, redelivery | Routing, binding, ack/nack, prefetch, DLQ |

Bài dùng **Kafka + Spring Kafka** làm ví dụ triển khai. Các nguyên tắc xác định ranh giới, transaction, idempotency và dữ liệu cô lập áp dụng rộng hơn, nhưng đừng chuyển nguyên API Kafka sang RabbitMQ.

## 3. Event contract phải độc lập với entity Java

Định nghĩa sự kiện một đơn hàng vừa được tạo:

~~~json
{
  "eventId": "f2b08ec5-d22d-4cbf-a3f4-cce0dbdc330c",
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "0b56eb6c-875a-45db-9cf7-4acdbe3d6f85",
  "tenantId": "tenant-a",
  "customerId": "customer-42",
  "totalAmount": 149.90,
  "occurredAt": "2026-05-14T09:30:00Z"
}
~~~

| Trường | Mục đích | Integration test nên kiểm |
| --- | --- | --- |
| `eventId` | Danh tính duy nhất của **một sự kiện**, phục vụ dedupe | Cùng event replay vẫn giữ ID |
| `eventType` | Phân loại nghiệp vụ | Đúng giá trị công bố; không phụ thuộc tên class Java |
| `schemaVersion` | Phân biệt định dạng contract | Consumer hỗ trợ version nào thì nhận đúng version đó |
| `orderId` | Aggregate ID; dùng làm Kafka key | Cùng order có key ổn định |
| `tenantId` | Phân vùng nghiệp vụ/authorization | Không trộn dữ liệu tenant; validate giá trị |
| `customerId` | Reference nghiệp vụ | Không thay ID khách bằng dữ liệu giả |
| `totalAmount` | Giá trị tiền từ nguồn sự thật | Không mất precision do binary floating point |
| `occurredAt` | Thời điểm nghiệp vụ phát sinh | Không dùng làm nguồn duy nhất quyết định thứ tự xử lý |

Event **không nên** là bản serialize thẳng JPA entity. Entity có thể chứa lazy association, field nội bộ hoặc cấu trúc thay đổi theo ORM. Dùng DTO/event versioned để giữ contract ổn định.

Trong Java:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderCreatedEvent(
        UUID eventId,
        String eventType,
        int schemaVersion,
        UUID orderId,
        String tenantId,
        String customerId,
        BigDecimal totalAmount,
        Instant occurredAt
) {}
~~~

Code minh họa có các giả định: Java 17+, Jackson được Spring Boot cấu hình để xử lý `Instant`; validation nghiệp vụ và giới hạn kích thước payload cần thêm vào adapter phù hợp.

### Key, header và payload là ba phần khác nhau

- Kafka **record key** có thể là `orderId`, giúp các event của cùng order được phân vào cùng partition (nếu partitioner/topic không đổi).
- **Headers** có thể chứa correlation ID, trace ID, content type và version khi contract quy định.
- **Value/body** là event JSON/Avro/Protobuf cần schema rõ ràng.

Không tin `tenantId` hoặc `userId` trong message từ nguồn bất kỳ nếu hệ thống có nhiều producer với mức độ tin cậy khác nhau. Kiểm signature/ACL/producer identity hoặc ranh giới network theo kiến trúc, và validate nội dung trước khi cập nhật dữ liệu tenant.

## 4. Vạch ranh giới kiểm thử trước khi viết test

Có thể chia bài toán thành một số câu hỏi độc lập:

| Ranh giới | Câu hỏi | Bằng chứng cần có |
| --- | --- | --- |
| Order API → DB | Order có được commit cùng outbox không? | PostgreSQL row và outbox row sau commit |
| Outbox → producer | Event nào được lấy để publish? | Đúng event ID/payload/key, không gửi record chưa commit |
| Producer → Kafka | Broker có nhận record thật không? | Kafka consumer test đọc đúng record từ topic |
| Kafka → consumer | Listener có subscribe đúng topic/group không? | Consumer thực chạy và ghi side effect |
| Consumer → DB | Record được xử lý đúng một lần về **hiệu ứng nghiệp vụ** không? | Inbox/dedupe và projection row |
| Consumer failure → retry/DLT | Message lỗi có bị retry vô hạn hoặc mất không? | Số attempt có giới hạn, DLT có record |
| Schema evolution | Consumer cũ có đọc được event mới không? | Versioned fixtures + contract test |
| CI isolation | Có chạy lại không ảnh hưởng test khác? | Topic/group/ID namespace riêng, cleanup, deadline |

**Nguyên tắc:** Khi muốn xác minh **broker integration**, không mock `KafkaTemplate` và cũng không gọi trực tiếp listener method. Khi muốn kiểm logic tính toán nghiệp vụ thuần, unit test có thể không cần broker. Chọn đúng tầng và tránh kết luận quá mức.

## 5. Các mức kiểm thử hợp lý

| Mức | Thành phần thật | Phạm vi |
| --- | --- | --- |
| Unit test producer/serializer | Mapper và event builder | Giá trị field, schema validation |
| Unit test consumer handler | Handler + fake/mock repository | Quy tắc domain và nhánh lỗi |
| Client integration | `KafkaTemplate` + Kafka Testcontainers + test consumer | Topic, key, serialization, broker acknowledgement |
| Consumer integration | Kafka Testcontainers + `@KafkaListener` + PostgreSQL Testcontainers | Listener, deserialize, DB transaction, ack/retry |
| End-to-end module | HTTP API/service + PostgreSQL/outbox + Kafka + consumer | Hành trình nghiệp vụ và eventual consistency |
| Contract test giữa service | Producer/consumer schema, fixtures cũ/mới | Compatibility khi deploy lệch phiên bản |

`@SpringBootTest` một mình không có nghĩa đã chạy Kafka hoặc database thật; phải kiểm dependencies test được kết nối đúng. Ngược lại, chỉ có Testcontainers Kafka mà repository dùng mock cũng chưa chứng minh hiệu ứng dữ liệu sau consumer.

## 6. Kafka, offset, partition và các bảo đảm cần hiểu đúng

### Thứ tự

Kafka bảo đảm thứ tự record theo offset **bên trong một partition**. Không có thứ tự tổng quát giữa nhiều partition. Dùng `orderId` làm key giúp các event của cùng order cùng vào một partition trong điều kiện partitioner/partition count ổn định; đổi số partition có thể ảnh hưởng cách phân bố key đối với các record mới.

~~~mermaid
flowchart LR
    P["Producer: key=orderId"] --> K["Kafka topic: order-events"]
    K --> K0["Partition 0: offsets 0,1,2..."]
    K --> K1["Partition 1: offsets 0,1,2..."]
    K --> K2["Partition 2: offsets 0,1,2..."]
    K0 --> C0["Consumer instance A"]
    K1 --> C0
    K2 --> C1["Consumer instance B"]
~~~

Test theo thứ tự phải tạo **hai event có cùng key** và assert thứ tự xử lý dựa trên contract; đừng dựa vào thứ tự hai event ở hai key/partition khác nhau. Nếu có multiple threads, retry hoặc handler bất đồng bộ, cần xác định cơ chế giữ thứ tự trong consumer.

### Consumer group

- Các consumer trong **cùng group** chia nhau partitions của topic; không phải mỗi instance đều nhận mọi record.
- Hai group khác nhau có tiến độ riêng, mỗi group có thể xử lý cùng một record.
- Một test consumer với group ID trùng production group có thể **tranh partition** với listener được kiểm, khiến test flaky hoặc làm thay đổi hành vi ứng dụng.
- Dùng group riêng cho observer/test probe và namespace/topic riêng nếu cần.

### Offset commit khác transaction commit

Commit Kafka offset nói rằng consumer group đã ghi nhận tiến độ. Commit PostgreSQL nói rằng dữ liệu nghiệp vụ được lưu bền vững. Không tự coi hai commit là một atomic transaction. Nếu DB commit xong nhưng consumer chết trước offset commit, broker có thể phát lại record. Đây là lý do consumer cần idempotent processing.

## 7. Delivery semantics và hệ quả kiểm thử

| Ngữ nghĩa | Hành vi | Rủi ro |
| --- | --- | --- |
| At-most-once | Có thể xử lý tối đa một lần, nhưng mất message khi lỗi | Lost update/event |
| At-least-once | Có thể giao lại đến khi thành công | Duplicate side effects |
| Exactly-once trong phạm vi cụ thể | Một số broker/transaction API bảo đảm chính xác trong phạm vi đã định nghĩa | Không tự bảo đảm external HTTP/DB side effect exactly once |

Kafka hỗ trợ idempotent producer và transactional Kafka processing trong những điều kiện nhất định. Nhưng “exactly-once” của một pipeline Kafka **không tự làm cho** PostgreSQL, email hoặc external payment idempotent. Với consumer ghi SQL, cần deduplication/transaction đúng hoặc một protocol phối hợp đã được thiết kế và kiểm chứng.

### Hai cửa sổ lỗi điển hình

**Cửa sổ A — gửi sau khi commit DB:**

1. Order đã commit.
2. Process crash trước khi producer gửi event.
3. Order tồn tại nhưng downstream không nhận được thông báo.

**Cửa sổ B — consumer commit DB trước ack offset:**

1. Listener nhận event.
2. Handler ghi projection và commit.
3. Process crash trước offset commit.
4. Consumer khởi động lại, đọc lại record và có thể ghi thêm lần nữa.

Một kiến trúc mạnh thường dùng **transactional outbox ở producer** và **idempotent consumer/inbox ở consumer**. Integration test nên mô phỏng hoặc kiểm chứng hai cửa sổ lỗi này, không chỉ happy path.

## 8. Thiết kế schema database cho Order, outbox và inbox

Ví dụ PostgreSQL:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    customer_id VARCHAR(80) NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL
        CHECK (total_amount >= 0),
    status VARCHAR(24) NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events(created_at, event_id)
    WHERE published_at IS NULL;

CREATE TABLE order_projection (
    consumer_name VARCHAR(80) NOT NULL,
    order_id UUID NOT NULL,
    tenant_id VARCHAR(80) NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL,
    PRIMARY KEY (consumer_name, order_id)
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Ở đây `order_projection` là read model dành cho một consumer, có thể nằm trong một DB/schema khác trong kiến trúc thực tế; cùng PostgreSQL test chỉ để minh họa dễ quan sát. Trong ứng dụng đa service, không nên tự biến một database chung thành coupling production chỉ vì các bảng cùng xuất hiện ở ví dụ.

### Vì sao cần hai bảng outbox và processed_events?

- **Outbox** ghi lại ý định publish trong **cùng transaction với order**; relay xử lý sau commit.
- **Processed events (inbox/dedupe)** ghi nhận event đã áp dụng trong **cùng transaction với projection update**.
- Producer có thể publish một outbox event nhiều lần khi crash/retry; consumer dedupe theo `(consumer_name,event_id)` để hiệu ứng nghiệp vụ không bị lặp.

Khóa dedupe phải gắn với **định danh event thật**, không dùng `orderId` thay eventId nếu cùng order có thể phát nhiều sự kiện hợp lệ.

## 9. Producer boundary: tạo order và outbox atomically

Ví dụ service nhận lệnh tạo order. Trong cùng transaction:

~~~java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

@Service
class OrderCreationService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;
    private final Clock clock;

    OrderCreationService(
            JdbcTemplate jdbc, ObjectMapper mapper, Clock clock) {
        this.jdbc = jdbc;
        this.mapper = mapper;
        this.clock = clock;
    }

    @Transactional
    public UUID create(
            String tenantId, String customerId,
            BigDecimal amount) {

        if (tenantId == null || tenantId.isBlank()
                || customerId == null || customerId.isBlank()
                || amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        UUID orderId = UUID.randomUUID();
        OrderCreatedEvent event = new OrderCreatedEvent(
                UUID.randomUUID(),
                "order.created",
                1,
                orderId,
                tenantId,
                customerId,
                amount,
                Instant.now(clock));

        // Serialize trước SQL để lỗi JSON không để lại
        // lệnh INSERT dở dang trong transaction.
        String payload;
        try {
            payload = mapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                    "Cannot serialize OrderCreated", ex);
        }

        jdbc.update("""
            INSERT INTO orders
                (id, tenant_id, customer_id, total_amount, status)
            VALUES (?, ?, ?, ?, 'CREATED')
            """, orderId, tenantId, customerId, amount);

        jdbc.update("""
            INSERT INTO outbox_events
                (event_id, aggregate_id, event_type,
                 schema_version, payload, created_at)
            VALUES (?, ?, ?, ?, CAST(? AS jsonb), ?)
            """,
            event.eventId(), event.orderId(),
            event.eventType(), event.schemaVersion(),
            payload,
            java.sql.Timestamp.from(event.occurredAt()));

        return orderId;
    }
}
~~~

Cấu hình `Clock` bean test/system phù hợp là giả định của ví dụ. Code chủ động serialize **trước cả hai lệnh INSERT** và chuyển lỗi serialization thành runtime exception; như vậy, không có dữ liệu nghiệp vụ nào được ghi nếu JSON không hợp lệ. Trong Spring, checked `JsonProcessingException` thoát khỏi một method `@Transactional` không mặc định kích hoạt rollback; nếu để serialization xảy ra sau INSERT, cần thiết lập `rollbackFor` rõ ràng hoặc chuyển lỗi thành runtime exception. Việc lưu order và outbox vẫn phải trong **cùng database transaction**.

**Test cần chứng minh:**

- Khi tạo order thành công và transaction commit, cả order và outbox row đều tồn tại với cùng `orderId`.
- Khi constraint của order hoặc outbox thất bại, **cả hai** đều rollback.
- Khi service trả lỗi trước commit, không có event “thành công” được gửi ra broker ngoài ý muốn.
- Schema version, total amount và tenant ID trong outbox khớp order đã commit.

Không gửi Kafka trực tiếp **trước** khi PostgreSQL commit rồi giả định nó được rollback cùng DB. Không có atomicity tự động giữa hai tài nguyên độc lập.

## 10. Outbox relay: sau commit không có nghĩa exactly-once publish

Outbox relay có thể dùng scheduler, CDC (chẳng hạn đọc WAL), hoặc một worker đọc bảng chưa publish. Luồng thường là:

~~~mermaid
flowchart TD
    A["SELECT outbox chưa publish"] --> B["Serialize / chọn Kafka key"]
    B --> C["Gửi record đến broker"]
    C --> D{"Broker ack?"}
    D -->|Không| E["Giữ event chưa publish, thử lại"]
    D -->|Có| F["UPDATE outbox.published_at"]
    F --> G{"Crash trước UPDATE?"}
    G -->|Có| H["Relay sẽ publish lại cùng eventId"]
    G -->|Không| I["Đã ghi dấu publish"]
~~~

**Đặc tính quan trọng:** Một process có thể crash sau Kafka ack nhưng trước khi UPDATE outbox. Khi relay chạy lại, cùng event sẽ được publish thêm lần nữa. Vì vậy outbox **giảm nguy cơ mất event**, nhưng tự nó không tạo bảo đảm xử lý đúng một lần ở consumer.

Khi nhiều relay instance chạy, cần claim/lease/locking như `SELECT ... FOR UPDATE SKIP LOCKED` hoặc cơ chế CDC thích hợp để tránh cùng claim một event quá nhiều. Cẩn thận với việc giữ database transaction và row lock trong suốt một HTTP/Kafka call chậm: có thể gây lock contention. Thiết kế lease/timeout và publish acknowledgement rõ ràng.

### Producer dùng KafkaTemplate

~~~java
import java.util.concurrent.CompletableFuture;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Component;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

@Component
class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafka;
    private final ObjectMapper mapper;

    OrderEventPublisher(
            KafkaTemplate<String, String> kafka,
            ObjectMapper mapper) {
        this.kafka = kafka;
        this.mapper = mapper;
    }

    CompletableFuture<SendResult<String, String>> publish(
            String topic, OrderCreatedEvent event)
            throws JsonProcessingException {

        String key = event.orderId().toString();
        String payload = mapper.writeValueAsString(event);
        return kafka.send(topic, key, payload);
    }
}
~~~

Publisher trả future; thành công của future là **ack từ broker theo producer config**. Relay chỉ đánh dấu published theo kết quả thật (và phải xử lý retry khi fail). Với Kafka, cấu hình producer `acks=all` và idempotence phù hợp giúp tăng độ bền/giảm duplicate do producer retry, nhưng không loại bỏ khả năng duplicate từ outbox relay hoặc consumer side effects.

## 11. Cấu hình Spring Kafka và topic test

Ví dụ application properties:

~~~yaml
app:
  events:
    topic: order-events
    consumer-group: order-projection

spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      auto-offset-reset: earliest
      enable-auto-commit: false
~~~

Đây là cấu hình minh họa. Trong production, số partition, retention, durability, ACL, retry, group ID, listener concurrency và DLT cần được triển khai theo yêu cầu của hệ thống.

Định nghĩa topic test (Spring Kafka `KafkaAdmin/NewTopic`) để tránh phụ thuộc broker bật auto topic creation:

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
class MessagingTopics {
    @Bean
    NewTopic orderEvents(
            @Value("${app.events.topic}") String topic) {
        return TopicBuilder.name(topic)
                .partitions(3)
                .replicas(1)
                .build();
    }

    @Bean
    NewTopic orderEventsDlt(
            @Value("${app.events.topic}") String topic) {
        return TopicBuilder.name(topic + ".DLT")
                .partitions(3)
                .replicas(1)
                .build();
    }
}
~~~

Có ba partition nên DLT cùng số partition nếu recoverer mặc định muốn ghi vào partition tương ứng. Các phiên bản Kafka client/Spring Kafka/Testcontainers có thể thay đổi API và image; đoạn code là mẫu định hướng, phải chọn dependencies tương thích trong project thật.

**Không** dùng group ID production trong test. Nếu hai test suite chia broker/topic và dùng chung consumer group, chúng sẽ cạnh tranh partition, khiến mỗi suite chỉ nhận một phần dữ liệu và flaky.

## 12. Consumer handler và idempotency bằng transaction database

Dùng `processed_events` để phân biệt **message được giao lại** với **nghiệp vụ cần áp dụng lần nữa**.

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderProjectionHandler {
    private static final String CONSUMER_NAME = "order-projection-v1";

    private final JdbcTemplate jdbc;

    OrderProjectionHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreatedEvent event) {
        if (event == null || event.eventId() == null
                || event.orderId() == null
                || event.tenantId() == null
                || event.tenantId().isBlank()
                || event.totalAmount() == null
                || event.totalAmount().signum() < 0
                || !"order.created".equals(event.eventType())
                || event.schemaVersion() != 1) {
            throw new InvalidEventException(
                    "Invalid OrderCreated event");
        }

        int firstTime = jdbc.update("""
            INSERT INTO processed_events
                (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, event_id)
                DO NOTHING
            """, CONSUMER_NAME, event.eventId());

        if (firstTime == 0) {
            return; // Duplicate: event đã xử lý ở lần commit trước.
        }

        jdbc.update("""
            INSERT INTO order_projection
                (consumer_name, order_id, tenant_id, total_amount)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (consumer_name, order_id)
            DO UPDATE SET
                tenant_id = EXCLUDED.tenant_id,
                total_amount = EXCLUDED.total_amount
            """,
            CONSUMER_NAME, event.orderId(),
            event.tenantId(), event.totalAmount());
    }
}

class InvalidEventException extends RuntimeException {
    InvalidEventException(String message) {
        super(message);
    }
}
~~~

Điểm cốt lõi: INSERT vào `processed_events` và INSERT/UPDATE `order_projection` nằm trong **cùng transaction**.

- Nếu update projection thất bại, marker processed cũng rollback, cho phép retry.
- Nếu projection commit thành công mà Kafka offset chưa commit, lần giao lại có eventId giống nhau nên handler không áp dụng lại.
- Nếu cùng event được phát lại nhưng body đã bị sửa dù eventId giống nhau, chỉ dedupe theo eventId có thể che lỗi; contract nên cấm tái sử dụng eventId cho hai nội dung khác nhau, và khi cần lưu checksum để phát hiện.
- Với nhiều consumer process song song, unique constraint `(consumer_name,event_id)` là lớp bảo vệ concurrency chứ không chỉ một `Set` trong RAM.

Đây là **idempotent effect**, không khẳng định broker đã giao event đúng một lần. Kafka có thể chứa hai record giống nhau; handler bảo vệ trạng thái cuối.

## 13. @KafkaListener là ranh giới từ broker vào ứng dụng

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventsListener {
    private final ObjectMapper mapper;
    private final OrderProjectionHandler handler;

    OrderEventsListener(
            ObjectMapper mapper, OrderProjectionHandler handler) {
        this.mapper = mapper;
        this.handler = handler;
    }

    @KafkaListener(
        topics = "${app.events.topic}",
        groupId = "${app.events.consumer-group}"
    )
    public void consume(String json) {
        OrderCreatedEvent event;
        try {
            event = mapper.readValue(
                    json, OrderCreatedEvent.class);
        } catch (JsonProcessingException ex) {
            throw new InvalidEventException(
                    "Cannot deserialize event");
        }

        handler.apply(event);
    }
}
~~~

Lý tưởng, Kafka listener container xác nhận tiến độ **sau khi handler trả thành công**. Trong ví dụ, `OrderProjectionHandler.apply` được gọi qua Spring bean proxy, vì vậy DB transaction của handler commit trước khi listener method trả về. Nếu handler throw exception, Spring Kafka error handler sẽ quyết định retry, seek/recover hoặc DLT theo cấu hình.

**Không** commit offset trước khi transaction database hoàn thành rồi tin rằng sẽ không mất message khi crash. Cũng không dựa vào auto-commit không kiểm soát khi cần tối thiểu at-least-once processing.

### Kafka ack mode và transaction manager

Cần kiểm runtime cụ thể:

- `enable-auto-commit=false` để tiến độ do listener container/ứng dụng kiểm soát.
- Container ack mode như `BATCH` hoặc `RECORD` ảnh hưởng thời điểm commit offset.
- Manual ack đòi hỏi method signature và cấu hình tương ứng; **không** gọi `ack.acknowledge()` trước khi xử lý DB thành công.
- Kafka transaction và JDBC transaction là hai tài nguyên khác nhau. Transaction managers có thể kết hợp theo thứ tự trong một pipeline nhưng không mặc định biến Kafka + PostgreSQL thành một transaction phân tán atomic.

Test có thể cố tình gây lỗi DB rồi khởi chạy lại/cho redelivery để xác minh marker và projection không bị ghi nửa vời.

## 14. Dead-letter và retry khi gặp poison message

*Poison message* là record mà consumer không thể xử lý thành công theo contract, ví dụ JSON invalid, schema version chưa hỗ trợ, tenant ID trống hoặc field tiền âm.

Các loại lỗi không nên xử lý như nhau:

| Loại lỗi | Ví dụ | Chính sách thường phù hợp |
| --- | --- | --- |
| Transient dependency | DB mất kết nối tạm thời, HTTP 503 | Retry với giới hạn và backoff |
| Invalid event | JSON sai, field bắt buộc thiếu, version không hỗ trợ | DLT/quarantine, không retry vô hạn |
| Business conflict có thể hết hạn | Resource đang lock | Retry có điều kiện theo use case |
| Authorization/tenant violation | Event đến từ producer không được tin cậy | Từ chối/giám sát, tránh phát tán dữ liệu |
| Duplicate | Cùng eventId đã commit | Bỏ qua hiệu ứng, ack thành công |
| Không nhận diện event type | Consumer chưa hỗ trợ type | Routing/version policy hoặc DLT |

Ví dụ cấu hình Spring Kafka với `DefaultErrorHandler` và `DeadLetterPublishingRecoverer`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
class KafkaErrorHandlingConfig {
    @Bean
    DefaultErrorHandler errorHandler(
            KafkaTemplate<String, String> template) {

        var recoverer =
                new DeadLetterPublishingRecoverer(template);

        // Hai lần retry sau lần xử lý ban đầu.
        var handler = new DefaultErrorHandler(
                recoverer, new FixedBackOff(200L, 2L));

        handler.addNotRetryableExceptions(
                InvalidEventException.class);

        return handler;
    }
}
~~~

Với cấu hình này, convention mặc định của recoverer thường là topic gốc có hậu tố `.DLT` và partition gốc (tùy cấu hình Spring Kafka). Test phải kiểm topic DLT tồn tại, có đủ partition và message giữ được payload/metadata cần điều tra. Không dựa vào việc DLT tự động tồn tại nếu broker tắt auto creation.

### Test lỗi cần kiểm gì?

1. Gửi record JSON sai vào topic thật.
2. Consumer nhận, parser báo lỗi có phân loại non-retryable.
3. Record xuất hiện ở DLT đúng topic/key/headers hoặc theo policy ứng dụng.
4. `processed_events` và `order_projection` không có marker/row thành công cho record lỗi.
5. Consumer có thể tiếp tục xử lý một record hợp lệ sau đó; không bị kẹt vô hạn ở một offset.
6. Nếu consumer gặp lỗi tạm thời, test giới hạn số retries; không đưa transient event thẳng vào DLT khi policy cho phép retry.

**Cảnh báo:** DLT không phải “đã xử lý xong nghiệp vụ”. Nó là nơi cách ly record thất bại. Cần monitoring, alerting, quyền truy cập an toàn và quy trình replay sau khi sửa lỗi. Đừng đưa toàn bộ payload nhạy cảm vào log hoặc gửi sang queue công khai.

## 15. Thiết lập Kafka và PostgreSQL Testcontainers cho integration test

Với Spring Boot có `@ServiceConnection` (Spring Boot 3.1+) và phiên bản Testcontainers tương thích, có thể chạy hai container:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class OrderMessagingIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static KafkaContainer kafka = new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void brokerProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
        registry.add("app.events.topic",
                () -> "order-events-it");
        registry.add("app.events.consumer-group",
                () -> "order-projection-it");
    }

    @Autowired OrderCreationService creationService;
    @Autowired OrderEventPublisher publisher;
    @Autowired org.springframework.jdbc.core.JdbcTemplate jdbc;

    // Các test minh họa trong mục tiếp theo.
}
~~~

**Giới hạn phụ thuộc:** Package `org.testcontainers.kafka.KafkaContainer` và image `apache/kafka-native` yêu cầu phiên bản Testcontainers hỗ trợ chúng. Các phiên bản cũ sử dụng `org.testcontainers.containers.KafkaContainer` và image phù hợp riêng; không trộn tùy tiện hai namespace. Ví dụ cần bổ sung dependency Spring Kafka, Spring Boot Test, Testcontainers Kafka/PostgreSQL/JUnit, PostgreSQL driver, Jackson Java Time và migration. Khi dự án dùng Spring Kafka phiên bản khác, kiểm signature `KafkaTemplate.send`/`NewTopic` phù hợp.

### Vì sao không dùng EmbeddedKafka cho mọi thứ?

`@EmbeddedKafka` giúp test nhanh với Kafka broker embedded, có thể phù hợp với nhiều tình huống. Nhưng Kafka Testcontainers gần production hơn ở một số khía cạnh version/broker networking, và giúp chạy đồng thời PostgreSQL container. Dù chọn cách nào, cần xác định chính xác ranh giới mình đang kiểm. Không dùng một broker ngoài dùng chung làm fixture mặc định cho CI.

### Độc lập broker và DB

Testcontainers khởi tạo broker và DB; Spring Boot connect theo dynamic properties. Nếu cùng một test class dùng application context cache, không để container được dừng trong khi context vẫn giữ Kafka consumer/client beans cần kết nối. Với nhiều class, cân nhắc lifetime/context isolation hoặc môi trường container dùng chung một cách có chủ đích.

## 16. Test producer → broker bằng KafkaConsumer thật

Để kiểm producer, dùng một **observer consumer** riêng group, không tranh partition với consumer nghiệp vụ.

Ví dụ mô hình JUnit tích hợp:

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

@Test
void producerPublishesPayloadAndKey() throws Exception {
    String topic = "order-events-it";
    UUID orderId = UUID.randomUUID();
    OrderCreatedEvent event = new OrderCreatedEvent(
            UUID.randomUUID(), "order.created", 1,
            orderId, "tenant-a", "customer-42",
            new BigDecimal("149.90"), Instant.now());

    Properties props = new Properties();
    props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers());
    props.put(ConsumerConfig.GROUP_ID_CONFIG,
            "observer-" + UUID.randomUUID());
    props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
    props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);
    props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);

    try (KafkaConsumer<String, String> observer =
                 new KafkaConsumer<>(props)) {
        observer.subscribe(List.of(topic));

        // Join group và đợi assignment bằng bounded poll trước khi gửi.
        long readyUntil = System.nanoTime()
                + Duration.ofSeconds(10).toNanos();
        while (observer.assignment().isEmpty()
                && System.nanoTime() < readyUntil) {
            observer.poll(Duration.ofMillis(200));
        }
        assertThat(observer.assignment()).isNotEmpty();

        publisher.publish(topic, event).get(10, TimeUnit.SECONDS);

        boolean found = false;
        long deadline = System.nanoTime()
                + Duration.ofSeconds(10).toNanos();
        while (!found && System.nanoTime() < deadline) {
            var records = observer.poll(Duration.ofMillis(200));
            for (var record : records) {
                if (!record.key().equals(orderId.toString())) {
                    continue;
                }
                OrderCreatedEvent actual = mapper.readValue(
                        record.value(), OrderCreatedEvent.class);
                if (event.eventId().equals(actual.eventId())) {
                    assertThat(actual.schemaVersion()).isEqualTo(1);
                    assertThat(actual.totalAmount())
                            .isEqualByComparingTo("149.90");
                    assertThat(actual.tenantId())
                            .isEqualTo("tenant-a");
                    found = true;
                }
            }
        }
        assertThat(found).isTrue();
    }
}
~~~

Đây là test method minh họa đặt trong test class với `publisher`, `kafka`, `mapper` được inject/cấu hình và import AssertJ, BigDecimal, Instant tương ứng. `KafkaConsumer` không thread-safe; chỉ dùng trong thread test này.

Test chứng minh producer/serializer gửi record vào Kafka thật và observer đọc được với **đúng key và payload**. Nó chưa chứng minh consumer nghiệp vụ đã ghi database; phần đó cần test riêng.

### Vì sao cần đợi assignment?

Gọi `subscribe` chỉ đăng ký ý định; consumer có thể chưa join group/được assign partitions cho đến lần `poll` đầu tiên. Nếu publish rồi mới join mà config `auto.offset.reset` hoặc offset cũ khác mong đợi, test có thể bỏ lỡ event. Sử dụng group mới, topic cô lập và **bounded polling** giúp test có thời hạn rõ ràng.

## 17. Test consumer → database bằng record thật

Trong test này, listener `OrderEventsListener` được Spring Boot khởi chạy và subscribe vào topic Kafka container. Test gửi event bằng `KafkaTemplate`, rồi đợi projection xuất hiện.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

@Test
void consumerWritesProjectionAfterRealDelivery() throws Exception {
    UUID orderId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    OrderCreatedEvent event = new OrderCreatedEvent(
            eventId, "order.created", 1,
            orderId, "tenant-a", "customer-42",
            new BigDecimal("149.90"), Instant.now());

    publisher.publish("order-events-it", event)
            .get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> {
                Integer rows = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM order_projection
                    WHERE consumer_name = ?
                      AND order_id = ?
                      AND tenant_id = ?
                    """,
                    Integer.class,
                    "order-projection-v1", orderId, "tenant-a");
                assertThat(rows).isEqualTo(1);

                Integer processed = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM processed_events
                    WHERE consumer_name = ?
                      AND event_id = ?
                    """,
                    Integer.class,
                    "order-projection-v1", eventId);
                assertThat(processed).isEqualTo(1);
            });
}
~~~

Để chạy ví dụ, cần dependency Awaitility và các import được gộp trong class test. Nếu Spring Boot starter test của dự án đã cung cấp Awaitility thì dùng phiên bản tương thích hiện hành.

**Cần hiểu giới hạn của assertion:** Test chứng minh record đã đến handler và DB đã commit projection/marker. Nó **chưa** chứng minh consumer offset đã commit bền vững, hoặc lần replay sau crash được xử lý đúng. Cần test recovery/duplicate riêng.

### Vì sao dùng polling có thời hạn?

Broker delivery, consumer poll, DB transaction và scheduling là bất đồng bộ. Viết `Thread.sleep(1000)` rồi assert sẽ flaky trên CI chậm và lãng phí trên máy nhanh. Dùng `await().atMost(...).untilAsserted(...)` để test kiểm trạng thái bền vững cho tới deadline, với thông báo thất bại cụ thể.

## 18. Test duplicate delivery và hiệu ứng idempotent

Gửi **hai record có cùng eventId** vào Kafka thật. Mục tiêu không phải chứng minh broker chỉ chứa một record; mục tiêu là handler chỉ áp dụng **một hiệu ứng nghiệp vụ**.

~~~java
@Test
void repeatedEventIdDoesNotDuplicateProjection() throws Exception {
    OrderCreatedEvent event = new OrderCreatedEvent(
            UUID.randomUUID(), "order.created", 1,
            UUID.randomUUID(), "tenant-a", "customer-42",
            new BigDecimal("20.00"), Instant.now());

    publisher.publish("order-events-it", event)
            .get(10, TimeUnit.SECONDS);
    publisher.publish("order-events-it", event)
            .get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> {
                Integer rows = jdbc.queryForObject("""
                    SELECT COUNT(*) FROM processed_events
                    WHERE consumer_name = ? AND event_id = ?
                    """, Integer.class,
                    "order-projection-v1", event.eventId());
                assertThat(rows).isEqualTo(1);
            });

    // Thêm observation về lần nhận thứ hai/offset đã đi qua event
    // nếu cần chứng minh đã thật sự xử lý duplicate, không chỉ
    // quan sát trạng thái sau lần đầu.
}
~~~

**Bẫy kiểm thử:** Khi `processed_events` đếm được 1 ngay sau record đầu, test có thể kết thúc **trước khi consumer nhận record thứ hai**. Nếu muốn chứng minh duplicate branch đã chạy, dùng test-only listener probe/counter nhận cả hai, observer offset/lag có kiểm soát hoặc một cơ chế synchronization xác nhận lần giao thứ hai trước khi kết luận. Đừng viết một assertion quá sớm rồi tự gọi nó là “đã kiểm replay”.

### Replay/crash recovery có thể kiểm thế nào?

- Tạo event, đợi projection đã commit.
- Tái phát **cùng eventId** từ fixture hoặc reset/restart consumer group theo cách kiểm soát.
- Đợi xác nhận replay đã được consumer quan sát.
- Assert processed marker còn một và projection chỉ có hiệu ứng một lần.
- Với logic tăng số dư hoặc trừ tồn kho, test phải kiểm **giá trị cuối**, không chỉ row count; một `UPSERT` có thể vô tình che lỗi lặp trên ca đơn giản.

Nếu record được xử lý bởi nhiều consumer loại khác nhau, khóa dedupe phải bao gồm `consumer_name`, vì mỗi consumer có thể cần áp dụng cùng event một lần theo chức năng riêng.

## 19. Test lỗi và DLT bằng Kafka broker thật

Gửi một payload sai định dạng:

~~~text
{"eventId":"not-a-uuid","eventType":"order.created",
 "schemaVersion":1,"orderId":"missing"...}
~~~

Với `OrderEventsListener`, Jackson parse fail và listener ném `InvalidEventException`. `DefaultErrorHandler` ở mục 14 đánh dấu lỗi không retry và chuyển sang DLT.

Một integration test đáng tin cậy nên có một **DLT observer** với group riêng:

1. Subscribe `order-events-it.DLT` và đợi assignment.
2. Publish record invalid vào `order-events-it`.
3. Poll DLT đến khi thấy payload/record key của đúng fixture.
4. Assert key, raw value hoặc headers DLT theo policy; không kiểm nguyên văn stack trace.
5. Assert projection và marker không bị ghi thành công.
6. Publish record hợp lệ tiếp theo rồi đợi projection xuất hiện, chứng minh consumer không bị poison message chặn vô hạn.

Nếu handler cấu hình backoff/retry, kiểm **số attempt và thời gian tối đa**, không dùng sleep dài. Khi DLT publish thất bại, chính sách container có thể retry recovery; test nên có trường hợp broker/DLT không khả dụng nếu độ tin cậy hệ thống yêu cầu.

### DLT và thông tin nhạy cảm

Không đưa raw payload chứa PII/secret vào metric label hoặc public API. DLT cần retention, quyền truy cập và quy trình replay. Trong CI, sử dụng fixture vô hại, không dữ liệu production.

## 20. Trật tự các event, key và event version

Giả sử vòng đời đơn hàng:

~~~json
{"eventId":"...","eventType":"order.created","orderId":"ORDER-1","version":1}
~~~

~~~json
{"eventId":"...","eventType":"order.paid","orderId":"ORDER-1","version":2}
~~~

Nếu hai event gửi cùng Kafka key `ORDER-1` và đến cùng partition, Kafka giữ thứ tự offset. Nhưng consumer có thể gặp retry, rebalance hoặc ứng dụng xử lý song song dẫn đến side effect ngoài thứ tự nếu không thiết kế cẩn thận.

Các chiến lược bảo vệ:

- Sử dụng **aggregate version** tăng đơn điệu và lưu version mới nhất trong projection; bỏ qua event cũ hoặc defer event đến sai thứ tự.
- Dùng key ổn định theo aggregate, không random mỗi event khi cần ordering.
- Hạn chế concurrency/retry làm đảo thứ tự trong cùng partition.
- Quy định ý nghĩa của replay/backfill: consumer version cũ có thể nhận event mới trước event cũ.
- Test event có **cùng key** và version 1,2; xác minh projection cuối là version 2, không bị event trễ ghi đè.

**Đừng đồng nhất `eventId` với aggregate version.** Event ID phục vụ uniqueness/dedupe; version phục vụ ordering và phát hiện event thiếu. Timestamp cũng không phải thứ tự đáng tin cậy nếu producer chạy ở nhiều node có clock skew.

## 21. Schema evolution và hợp đồng giữa producer/consumer

Khi producer thay đổi payload, consumer có thể đang chạy phiên bản cũ. Schema evolution phải được kiểm như một **hợp đồng liên dịch vụ**.

| Thay đổi event | Nguy cơ | Test cần có |
| --- | --- | --- |
| Thêm field optional | Consumer cũ có thể fail vì unknown field strict | Consumer fixture phiên bản mới |
| Bỏ/đổi tên required field | Consumer cũ không deserialize được | Schema compatibility test |
| Đổi `totalAmount` number thành string | Kiểu/precision thay đổi | Raw JSON và consumer DTO test |
| Thêm enum event type | Listener cũ có thể đưa vào DLT | Routing/version policy |
| Đổi semantics của `tenantId` | Lỗi cross-tenant, phân quyền sai | Multi-tenant fixture và consumer authorization |
| Đổi key Kafka từ `orderId` sang eventId | Mất ordering theo order | Assert record key/partition behavior |
| Thay `schemaVersion` | Consumer chưa hỗ trợ version | DLT/rejection hoặc compatibility path |
| Thay cấu trúc ngày giờ | Sai timezone/parse | Fixture timestamp UTC/offset |
| Đổi tên topic | Producer/consumer không còn gặp nhau | End-to-end topic wiring test |

Với JSON, phải quy định Jackson xử lý unknown field thế nào; không coi tolerant hay strict là chân lý tuyệt đối. Với Avro/Protobuf/JSON Schema + Schema Registry, kiểm compatibility mode và schema ID/version cụ thể, không suy đoán từ JSON đơn giản.

### Consumer-driven contract

Một cách bảo vệ là giữ **fixtures chuẩn** của event đã phát trong quá khứ và của version sắp triển khai:

- Producer test serialize event mới theo schema công bố.
- Consumer version cũ được thử với payload mới khi yêu cầu forward compatibility.
- Consumer version mới đọc được event cũ còn nằm trong retention/DLT khi replay.
- Payload sai schema/version được xử lý có kiểm soát.
- Test có cả trường vắng, explicit null, default, unknown và numeric boundary khi contract liên quan.

Không phát tán Java class nội bộ như một contract nếu các service có vòng đời deploy độc lập.

## 22. Error handling không chỉ là retry rồi bỏ qua

Một consumer có thể gọi thêm database, HTTP API hoặc một broker khác. Chính sách lỗi cần phân biệt điểm thất bại:

~~~mermaid
flowchart TD
    A["Nhận Kafka record"] --> B{"Deserialize/validate?"}
    B -->|Không| C["Non-retryable → DLT"]
    B -->|Có| D["Mở DB transaction"]
    D --> E{"Đã xử lý eventId?"}
    E -->|Có| F["Không đổi state, ACK"]
    E -->|Không| G["Áp dụng business effect"]
    G --> H{"DB commit?"}
    H -->|Có| I["ACK/commit offset"]
    H -->|Lỗi tạm thời| J["Rollback, retry có giới hạn"]
    H -->|Lỗi vĩnh viễn| C
~~~

**Hai nguy cơ đối lập:**

- Ack quá sớm khiến **mất hiệu ứng** nếu DB chưa commit mà process crash.
- Ack quá muộn mà không dedupe khiến **lặp hiệu ứng** nếu DB commit rồi process crash trước ack.

Test phải kiểm state trong hai cửa sổ đó. DLT có thể dùng cho lỗi vĩnh viễn, nhưng nếu handler ghi marker `processed_events` **trước khi** phát hiện lỗi rồi marker vẫn commit, replay sau sửa lỗi có thể bị bỏ qua nhầm; tất cả mutation và marker phải atomic.

### Gọi external HTTP từ consumer

Nếu consumer gọi dịch vụ thanh toán/notification:

1. DB transaction không tự rollback request HTTP đã được bên ngoài xử lý.
2. Timeout không chứng minh upstream chưa xử lý.
3. Retry sau timeout có thể gọi trùng hành động.
4. Dùng idempotency key như `eventId` với API ngoài nếu có hỗ trợ.
5. Test bằng WireMock/MockWebServer có kiểm soát để xác minh request key, số lần gọi, lỗi 503/timeout và retry policy.
6. Nếu không thể bảo đảm exactly-once, cần reconciliation/compensation và quan sát trạng thái thực.

Consumer integration test không nên tự gọi Internet production chỉ để test timeout.

## 23. Transaction và offset: kiểm ở đúng connection/thread

Trong Spring TestContext, một `@Transactional` trên method test thường tạo transaction ở thread test. `@KafkaListener` xử lý trên **container thread**, dùng transaction/connection riêng. Vì vậy:

- Row seed trong test transaction **chưa commit** có thể không nhìn thấy từ consumer.
- Rollback cuối test **không rollback** row consumer đã commit.
- Query bằng repository trong test transaction dài có thể nhìn thấy snapshot cũ, dẫn đến assertion sai hoặc timeout.
- `@TransactionalEventListener(AFTER_COMMIT)` có thể không chạy nếu producer service trong test transaction bị rollback.
- Broker record gửi từ test **không** tự rollback theo JDBC transaction test.

Một anti-pattern:

~~~java
@Test
@Transactional
void fragileMessagingTest() {
    repository.save(new SomeFixture(...)); // chưa commit
    publisher.publish(...);                // consumer thread khác
    // Consumer có thể không thấy row fixture này.
}
~~~

Thiết kế tốt hơn:

1. Tạo fixture và **commit trước khi publish** nếu consumer cần đọc nó.
2. Tránh mở test-managed transaction bao quanh assertion eventual consistency khi isolation/snapshot làm che dữ liệu mới.
3. Consumer tự quản lý DB transaction và chỉ ack sau khi handler thành công theo policy.
4. Cleanup dữ liệu đã commit trong transaction mới khi test kết thúc.
5. Nếu cần kiểm producer after-commit/outbox, dùng `TestTransaction.flagForCommit()/end()` hoặc luồng HTTP/service commit thật, không dùng rollback mặc định rồi kỳ vọng event xuất hiện.

**Nhớ:** `entityManager.flush()` không bằng `commit()`. Consumer khác không nhất thiết nhìn thấy dữ liệu đã flush nhưng chưa commit.

## 24. CI isolation và tính quyết định của integration tests

Messaging test có nhiều nguồn nondeterminism: lịch broker, group rebalance, topic retention, consumer offset, context caching, network delay và cleanup DB. Cách tổ chức test cần có chủ đích.

| Vấn đề | Thiết kế ổn định |
| --- | --- |
| Test cùng topic và group | Dùng topic/group riêng theo suite/test hoặc khóa parallel phù hợp |
| Consumer chưa assign partition | Đợi assignment/ready có deadline trước khi publish khi test phụ thuộc thời điểm |
| Test xong trước khi consumer xử lý | Bounded polling trên **side effect bền vững**, không sleep cố định |
| Event cũ còn trong topic | Dùng correlation/eventId duy nhất, fresh topic/group, lọc đúng fixture |
| DB row từ test khác | UUID/tenant namespace, cleanup đúng ID, schema/container cô lập |
| DLT còn record cũ | DLT observer group riêng, lọc eventId/key, không assert số tổng record toàn topic |
| Outbox relay chạy nền trong test | Có công tắc bật/tắt/trigger tường minh để kiểm từng ranh giới |
| Parallel consumer count thay đổi | Không assert thứ tự cross-partition hoặc số call không thuộc contract |
| Context cache giữ Kafka listener cũ | Quản lý container/topic/lifecycle phù hợp với Spring TestContext |
| Cần retry/backoff | Cấu hình timeout/backoff test nhỏ nhưng hữu hạn |
| Test bị lỗi giữa chừng | Cleanup bằng `@AfterEach`/finally với transaction riêng; không xóa data người khác |
| Container không khởi động | CI phải hỗ trợ container runtime và cung cấp logs/mapping config chẩn đoán |

**Không dùng `Thread.sleep(5000)` làm cơ chế đồng bộ chính.** Nó vừa chậm khi hệ thống nhanh, vừa flaky khi CI bận. Dùng Awaitility hoặc polling có deadline và assertion cụ thể.

### Quan sát đúng thay vì đoán

- Producer test: inspect real Kafka record (topic, key, payload, headers) trong observer group.
- Consumer test: inspect DB/outbox/external fake sau khi handler hoàn thành.
- Retry test: inspect attempt count, DLT hoặc ack, tránh chỉ assert database state cuối.
- Ordering test: inspect version/state theo từng aggregate, không dựa vào thứ tự iteration của map/list.
- Throughput test: đo trên workload đại diện; không biến kiểm thử correctness thành benchmark thiếu kiểm soát.

## 25. Ma trận test cần có

| Tình huống | Kỳ vọng producer/broker | Kỳ vọng consumer/DB |
| --- | --- | --- |
| Tạo order hợp lệ | Outbox row được commit; message publish đúng topic/key | Projection xuất hiện với amount, tenant đúng |
| Order transaction rollback | Không có outbox đã commit | Không xuất hiện projection/event thành công |
| Broker không sẵn sàng | Outbox còn pending để retry | Không kết luận nghiệp vụ thất bại chỉ từ thiếu event tạm thời |
| Relay crash sau broker ack | Có thể có duplicate record | Dedupe eventId, không duplicate effect |
| Consumer crash sau DB commit | Record có thể replay vì offset chưa commit | Projection không bị cập nhật hai lần |
| Event JSON invalid | Record có trong topic/DLT đúng policy | Không có marker hoặc projection thành công |
| Version chưa hỗ trợ | Error/DLT hoặc xử lý tương thích | Không áp dụng schema sai |
| Duplicate eventId | Có thể có hai Kafka records | Một processed marker và một hiệu ứng |
| Cùng order, hai versions | Key nhất quán, order theo partition | Version cuối phản ánh sự kiện mới nhất |
| Khác order, khác partition | Không giả định thứ tự tổng | Mỗi order độc lập |
| Consumer DB tạm mất kết nối | Retry có giới hạn/backoff | Không commit processed marker nửa chừng |
| HTTP dependency timeout | Retry/idempotency đúng contract | Không double charge/call thành công sai |
| Tenant không hợp lệ | Reject/quarantine theo policy | Không ghi projection tenant khác |
| DLT publish lỗi | Recovery/retry/alert theo policy | Không bỏ mất event âm thầm |
| Schema mới thêm field optional | Producer gửi version được công bố | Consumer cũ xử lý theo compatibility |
| Chạy suite lần hai | Không lẫn old offsets/messages | Kết quả ổn định, cleanup không ảnh hưởng suite khác |

Các ca có thể chia theo lớp; không nhất thiết chạy một full journey đắt tiền cho từng variation. Nhưng những rủi ro lớn — duplicate, crash windows, poison message, transaction và ordering — phải có bằng chứng tích hợp ở ít nhất một nơi phù hợp.

## 26. Chiến lược tách nhóm test

Để giữ CI nhanh và dễ chẩn đoán:

### Nhóm A — Event contract

- Test serializer/deserializer với JSON fixture.
- Kiểm event ID, version, numeric precision, missing/null/unknown fields.
- Kiểm event key và header mapping bằng producer adapter unit test hoặc broker test nhỏ.

### Nhóm B — Producer + broker

- Kafka Testcontainers và observer consumer thật.
- Kiểm topic, key, payload, header, send result.
- Cấu hình acks/idempotence/timeout theo policy test.

### Nhóm C — Consumer + database

- Kafka Testcontainers + PostgreSQL Testcontainers.
- Listener, deserialize, dedupe, transaction, retry và DLT.
- DB assertion với bounded polling, không mock business repository.

### Nhóm D — Application flow

- HTTP/API/service → order + outbox → relay → Kafka → consumer → projection.
- Kiểm commit, event sau commit, business outcome.
- Thêm timeout/outage và cleanup side effects nếu kiến trúc yêu cầu.

### Nhóm E — Compatibility và performance

- Producer/consumer version fixtures.
- Ordering theo key/partition, batch size, lag/concurrency.
- Test tải/benchmark tách khỏi phần lớn test correctness nếu chi phí cao.

Có thể chạy nhóm A/B thường xuyên trong PR, nhóm C/D trong integration pipeline có container runtime, và nhóm E ở lịch/cấu hình phù hợp. Điều này là tổ chức kiểm thử, không giảm các hợp đồng bảo mật/dữ liệu cần thiết.

## 27. Bài thực hành

**Bối cảnh:** Khi tạo đơn hàng, Order Service ghi `orders` và `outbox_events` trong PostgreSQL. Một relay đọc outbox và publish `OrderCreatedEvent` lên Kafka topic. Consumer nhận event, xây dựng `order_projection` và lưu marker `processed_events`.

Hãy thực hiện:

1. Viết migration PostgreSQL cho bốn bảng ở mục 8.
2. Định nghĩa `OrderCreatedEvent` theo contract mục 3, dùng `eventId` duy nhất, `orderId` ổn định, `schemaVersion=1`, `tenantId` và `totalAmount BigDecimal`.
3. Viết service tạo order + outbox atomic trong `@Transactional`; kiểm rollback khi SQL constraint thất bại.
4. Implement publisher Kafka key = `orderId`, xác minh bằng observer `KafkaConsumer` thật.
5. Viết relay có policy đánh dấu publish sau broker ack, có khả năng gửi lại khi crash.
6. Implement `@KafkaListener` với validation, DB transaction, `processed_events` dedupe và projection update.
7. Viết integration test Kafka + PostgreSQL Testcontainers cho consumer happy path, assert projection bằng Awaitility có deadline.
8. Publish hai record có cùng `eventId`; xác nhận cả hai được consumer quan sát và DB chỉ có một hiệu ứng.
9. Publish JSON malformed; kiểm message tới `.DLT`, không tạo marker/projection và listener tiếp tục xử lý event hợp lệ.
10. Tạo hai event cùng order có version 1 và 2; kiểm ordering/key và projection version cuối theo thiết kế.
11. Mô phỏng broker outage hoặc relay retry; sau khi khôi phục, event pending được gửi, không mất nhưng có thể lặp.
12. Bổ sung test schema version mới/cũ, missing/unknown fields và trường hợp tenant sai.
13. Nếu có HTTP API/external service, kiểm toàn luồng qua MockMvc hoặc HTTP thật và các side effect sau commit.
14. Chạy suite hai lần với fixture/topic/group riêng để chứng minh không phụ thuộc thứ tự test và offset cũ.

**Tiêu chí hoàn thành:** Bộ test phân biệt rõ *đã gọi producer*, *broker đã nhận*, *consumer đã xử lý*, *DB đã commit* và *offset đã xác nhận*. Khi record lặp, dữ liệu không bị áp dụng hai lần; khi lỗi, retry/DLT đúng policy và không có hiệu ứng thành công giả.

## 28. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có vẽ rõ ranh giới producer–broker–consumer–DB? | Sơ đồ và test map tới mỗi ranh giới |
| Event contract có ID/version/key/tenant/time? | Versioned fixture và serializer assertions |
| Producer test có dùng broker thật? | Kafka Testcontainers + consumer observer |
| Có kiểm key/partition/order khi nghiệp vụ yêu cầu? | Same-aggregate events, correct ordering |
| Có phân biệt broker ack với business completion? | Send future và consumer side effect assertions |
| Order và outbox có atomic trong DB transaction? | Commit/rollback test trên PostgreSQL |
| Relay có xử lý crash sau broker ack? | Duplicate/re-publish test |
| Consumer có idempotent processing không? | Unique processed marker + same event replay |
| Marker và business effect có cùng transaction? | Failure rollback test |
| Ack/offset diễn ra sau xử lý thành công? | Config/test redelivery và crash recovery |
| Có chính sách retry cho transient error? | Bounded attempts/backoff |
| Poison message có được đưa vào DLT/quarantine? | DLT observer + no business side effect |
| Schema evolution có được kiểm? | Old/new version fixtures, compatibility policy |
| Có kiểm tenant/authorization của event? | Cross-tenant/invalid metadata test |
| HTTP dependency từ consumer có idempotency? | WireMock verify key/retries |
| Test có tránh thread/test transaction trap? | Committed fixtures, independent listener transaction |
| Có dùng bounded wait và ID duy nhất? | Awaitility + UUID/correlation ID |
| Có tránh shared topic/group cạnh tranh? | Test namespace/container isolation |
| Có cleanup DB, outbox, DLT và side effects? | Không tác động dữ liệu ngoài fixture |
| Có biết giới hạn của mock/embedded broker? | Không tuyên bố test production khi chưa có evidence |

**Ghi nhớ:** Messaging integration test không chỉ hỏi “`send()` có được gọi không?” mà phải hỏi **record đã đi qua ranh giới nào, khi nào được commit/ack và điều gì xảy ra nếu bước kế tiếp thất bại**. Một hệ thống vững cần publisher có khả năng phục hồi, broker/test environment thật và consumer idempotent, cùng assertions trên dữ liệu đã commit và hiệu ứng nghiệp vụ cuối.
