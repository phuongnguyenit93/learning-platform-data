# Chờ message được xử lý và quan sát tác dụng phụ

> **Chương:** Messaging và sự kiện  
> **Phạm vi module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST — học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài thực hành với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể phân biệt producer send, broker acknowledgement, consumer delivery, handler completion, database commit và business side effect; chọn điều kiện chờ đúng; dùng JUnit, Spring TestContext, Kafka Testcontainers và Awaitility; quan sát side effect theo event ID; thiết kế idempotent consumer; kiểm thử retry/DLT/business rejection; và cô lập fixture cho CI.

## 2. Bài toán: producer gửi thành công nhưng consumer còn đang xử lý

Order Service ghi order và outbox trong PostgreSQL. Publisher gửi OrderCreated lên Kafka. Consumer nhận event rồi cập nhật projection downstream. Producer future hoàn tất chỉ chứng minh broker acknowledgement theo cấu hình; consumer có thể chưa poll, chưa deserialize hoặc chưa commit DB.

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant P as Producer
    participant K as Kafka
    participant C as Consumer
    participant DB as PostgreSQL
    T->>P: send event E
    P->>K: publish E
    K-->>P: broker acknowledgement
    P-->>T: send future complete
    Note over T,C: Consumer có thể chưa poll
    K->>C: deliver E
    C->>C: deserialize + validate
    C->>DB: BEGIN / apply effect / COMMIT
    C-->>K: offset commit theo policy
    Note over T,DB: Test chờ side effect đã commit
~~~

“Đã xử lý xong” phải được định nghĩa theo mục tiêu: broker nhận, consumer nhận, handler hoàn tất, DB side effect commit, offset commit hay toàn workflow hoàn tất. Mỗi mốc có oracle khác nhau.

## 3. Các mốc khác nhau của một message

| Mốc | Bằng chứng phù hợp | Chưa chứng minh |
|---|---|---|
| Event được tạo | Unit assertion/payload validation | Record đã rời process |
| Producer send | Send future/callback | Broker đã nhận |
| Broker ack | SendResult + topic/partition/offset | Consumer đã poll |
| Consumer delivery | Listener/consumer probe theo event ID | Handler đã commit |
| Deserialize/validate | Typed event/schema validation | Business rule chấp nhận |
| Handler completion | Listener terminal/ack path | DB commit nếu transaction boundary khác |
| DB commit | SQL query độc lập theo event ID | Kafka offset commit |
| Offset commit | Consumer group offset/Ack metrics | Mọi side effect ngoài DB đã xong |
| Workflow terminal | Business projection/status theo correlation | Không còn retry nếu contract không nói |

Producer acknowledgement không phải consumer completion. Consumer delivery cũng chưa phải business success: handler có thể từ chối nghiệp vụ, retry, rollback hoặc commit DB rồi bị giao lại do offset chưa commit. Trong mô hình JDBC transaction độc lập với Kafka offset, cửa sổ DB commit xong nhưng offset chưa commit là lý do cần idempotency.

## 4. Chọn oracle: chờ điều gì để nói “đã xử lý”?

| Kết luận | Oracle |
|---|---|
| Broker đã nhận event | Producer acknowledgement + metadata |
| Consumer đã nhận event | Consumer-side trace/probe theo event ID |
| Projection đã cập nhật | SQL query theo event ID |
| Business rejection đúng lý do | Outcome terminal REJECTED + reason code |
| Duplicate không tạo effect trùng | Dedup marker + số side effect cuối |
| Offset đã commit | Consumer group offset |
| Event vào DLT | DLT record có key/header/reason |

Không phải test nào cũng cần mọi oracle. Chọn điểm quan sát nhỏ nhất khiến implementation sai bị FAIL. “Không có projection” không chứng minh business rejection: consumer có thể chưa nhận event hoặc đang retry. Count toàn bảng cũng không đủ khi test song song.

## 5. Chờ bằng điều kiện có timeout, không dùng sleep cố định

Sleep cố định có thể lãng phí thời gian khi consumer nhanh và vẫn FAIL khi CI bận. Dùng Awaitility để poll điều kiện:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow row = probe.findByEventId(eventId)
            .orElseThrow();
        assertThat(row.status()).isEqualTo("CREATED");
    });
~~~

Poll phải đọc nguồn dữ liệu độc lập, theo event ID riêng và có timeout hữu hạn. Không nuốt lỗi DB rồi trả true. Nếu cần nhiều side effect, chờ một trạng thái workflow terminal hoặc query tổng hợp. Negative assertion phải có mốc kết thúc; “đợi hai giây không thấy row” không chứng minh consumer đã từ chối.

## 6. Event contract và định danh

Một OrderCreatedV1 có thể mang eventId, eventType, eventVersion, orderId, requestKey, sku, quantity và occurredAt. Mỗi định danh có mục đích riêng:

- eventId: định danh một event logic, giữ nguyên qua publish retry/redelivery.
- orderId: định danh aggregate; một order có thể phát nhiều event.
- requestKey: theo dõi yêu cầu nghiệp vụ.
- eventVersion: phiên bản schema/contract.
- Kafka key: chọn partitioning/ordering, thường theo aggregate ID.

Consumer không được tạo event ID mới mỗi lần delivery. Projection/ledger nên lưu source event ID để truy vấn side effect và đặt unique constraint chống áp dụng một event hai lần. Không dùng orderId làm dedup key nếu order có thể phát OrderCreated, OrderPaid và OrderCancelled.

## 7. Idempotent consumer: xử lý duplicate không tạo side effect trùng

Lưu dedup marker và side effect DB trong **cùng một transaction**. Nếu side effect lỗi, marker rollback; nếu transaction commit, duplicate delivery trở thành no-op. Các side effect ngoài DB cần outbox/idempotency/compensation riêng. Kafka exactly-once trong ranh giới Kafka không tự biến PostgreSQL và HTTP payment provider thành một transaction ACID chung.

## 8. JUnit, Spring TestContext và Kafka Testcontainers

Phần thực hành dựng consumer integration test qua **Kafka broker thật** và PostgreSQL thật. Producer gửi event vào topic, Spring Kafka listener xử lý, handler commit dedup marker và projection; test dùng Awaitility chờ projection xuất hiện theo `eventId`.

### 8.1. Dependency minh họa

Với Gradle Groovy DSL và Spring Boot BOM:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    implementation 'org.springframework.kafka:spring-kafka'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:kafka'
    testImplementation 'org.testcontainers:postgresql'
    testImplementation 'org.awaitility:awaitility'
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

Dependency version phải được quản lý nhất quán với Spring Boot và Testcontainers BOM. Ví dụ dùng JUnit Jupiter, Spring Kafka, PostgreSQL JDBC, Kafka Testcontainers và Awaitility; không trộn các major versions tùy ý.

### 8.2. Kafka container và bootstrap server động

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@TestConfiguration(proxyBeanMethods = false)
class KafkaITConfig {
    @Bean
    @ServiceConnection
    KafkaContainer kafka() {
        return new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));
    }
}
~~~

Ví dụ dùng `org.testcontainers.kafka.KafkaContainer` và image Apache Kafka; class/API và image tương thích phụ thuộc phiên bản Testcontainers. Spring Boot hỗ trợ service connection cho Kafka trong các phiên bản phù hợp với `spring-boot-testcontainers`. Nếu version dự án không nhận diện container, cung cấp `spring.kafka.bootstrap-servers` qua `@DynamicPropertySource` dùng `kafka.getBootstrapServers()` và quản lý lifecycle container đúng cách.

Không hard-code `localhost:9092`: Testcontainers ánh xạ port động và broker listener có thể khác. Dùng bootstrap server do container cung cấp.

### 8.3. PostgreSQL container và migration

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ProjectionDbITConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Connection details phải trỏ đến đúng `DataSource` mà consumer handler dùng. Migration cần tạo `processed_events` và `order_projection` trước khi test publish. Container đã start chưa chứng minh migration đã chạy; nên query smoke test qua `JdbcTemplate` của application.

### 8.4. Topic và listener

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.annotation.EnableKafka;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
@EnableKafka
class OrderEventsKafkaConfiguration {
    @Bean
    NewTopic orderCreatedTopic() {
        return TopicBuilder.name("it-order-created")
            .partitions(1)
            .replicas(1)
            .build();
    }
}
~~~

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderCreatedListener {
    private final OrderCreatedHandler handler;
    OrderCreatedListener(OrderCreatedHandler handler) {
        this.handler = handler;
    }
    @KafkaListener(
        topics = "it-order-created",
        groupId = "it-order-projection-v1")
    public void onMessage(OrderCreatedV1 event) {
        handler.apply(event);
    }
}
~~~

`handler.apply()` gọi qua Spring bean proxy, nên transaction JDBC trong `OrderCreatedHandler` được áp dụng. Listener chỉ return sau khi service transaction method đã kết thúc; với `@Transactional` proxy, commit/rollback diễn ra trước khi lời gọi proxy trả kết quả. Kafka container sau đó áp dụng acknowledgement/offset commit theo `AckMode` và error handler. Đây là hai resource và hai mốc commit khác nhau.

Spring Kafka cần serializer/deserializer phù hợp với `OrderCreatedV1`. Có thể dùng `JsonSerializer`/`JsonDeserializer` và trusted packages/target type được cấu hình an toàn. Đừng để test dùng JSON deserializer permissive trong khi production dùng schema registry/Avro/Protobuf khác.

## 9. Publish và chờ side effect bằng Awaitility

### 9.1. Producer acknowledgement

~~~java
import java.util.concurrent.TimeUnit;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderEventPublisher {
    private final KafkaTemplate<String, OrderCreatedV1> kafka;
    OrderEventPublisher(KafkaTemplate<String, OrderCreatedV1> kafka) {
        this.kafka = kafka;
    }
    public void publish(OrderCreatedV1 event) throws Exception {
        // Chờ broker ack, không chờ consumer completion.
        kafka.send("it-order-created",
                event.orderId().toString(), event)
            .get(5, TimeUnit.SECONDS);
    }
}
~~~

Key dùng `orderId` để event cùng aggregate có thể vào cùng partition. `send().get()` ở đây chỉ là producer acknowledgement. Test tiếp theo phải chờ projection.

### 9.2. Repository probe đọc từ PostgreSQL

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

record ProjectionRow(
    UUID orderId, UUID lastEventId, String sku,
    int quantity, String status) {}

@Repository
class ProjectionProbe {
    private final JdbcTemplate jdbc;
    ProjectionProbe(JdbcTemplate jdbc) { this.jdbc = jdbc; }
    Optional<ProjectionRow> findByEventId(UUID eventId) {
        return jdbc.query(
            "select order_id, last_event_id, sku, quantity, status " +
            "from order_projection where last_event_id = ?",
            rs -> rs.next()
                ? Optional.of(new ProjectionRow(
                    rs.getObject("order_id", UUID.class),
                    rs.getObject("last_event_id", UUID.class),
                    rs.getString("sku"), rs.getInt("quantity"),
                    rs.getString("status")))
                : Optional.empty(),
            eventId);
    }

    long processedEventCount(UUID eventId) {
        Long count = jdbc.queryForObject(
            "select count(*) from processed_events where event_id = ?",
            Long.class, eventId);
        return count == null ? 0L : count;
    }
}
~~~

Query qua `JdbcTemplate` và connection lấy từ pool sau transaction handler. Không gắn `@Transactional` lên test class/method nếu mục tiêu là quan sát commit của consumer. Không query từ persistence context đã cache entity cũ để kết luận consumer chưa cập nhật.

### 9.3. Integration test producer → broker → listener → PostgreSQL

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;

@SpringBootTest
@Import({KafkaITConfig.class, ProjectionDbITConfig.class,
         OrderEventsKafkaConfiguration.class})
class OrderConsumerSideEffectIT {
    @Autowired OrderEventPublisher publisher;
    @Autowired ProjectionProbe probe;
    @Autowired org.springframework.jdbc.core.JdbcTemplate jdbc;

    private UUID eventId;
    private UUID orderId;

    @org.junit.jupiter.api.AfterEach
    void cleanupOwnedRows() {
        if (eventId == null) return;
        jdbc.update(
            "delete from order_projection where last_event_id = ?",
            eventId);
        jdbc.update(
            "delete from processed_events where event_id = ?",
            eventId);
    }

    @Test
    void waitsUntilConsumerCommitsProjection() throws Exception {
        eventId = UUID.randomUUID();
        orderId = UUID.randomUUID();
        String sku = "it-sku-" + UUID.randomUUID();
        OrderCreatedV1 event = new OrderCreatedV1(
            eventId, "OrderCreated", 1, orderId,
            "it-request-" + UUID.randomUUID(),
            sku, 2, Instant.now());

        assertThat(probe.findByEventId(eventId)).isEmpty();
        publisher.publish(event); // Broker acknowledgement.

        await()
            .alias("projection committed for eventId=" + eventId)
            .atMost(Duration.ofSeconds(15))
            .pollInterval(Duration.ofMillis(100))
            .untilAsserted(() -> {
                ProjectionRow row = probe.findByEventId(eventId)
                    .orElseThrow();
                assertThat(row.orderId()).isEqualTo(orderId);
                assertThat(row.lastEventId()).isEqualTo(eventId);
                assertThat(row.sku()).isEqualTo(sku);
                assertThat(row.quantity()).isEqualTo(2);
                assertThat(row.status()).isEqualTo("CREATED");
            });
    }
}
~~~

Đây là khung integration test: cần khai báo `OrderCreatedV1` record, cấu hình Kafka producer/consumer JSON serde, Spring component scan, schema migration và container beans. Event ID và SKU riêng giúp query đúng dữ liệu scenario.

**Bằng chứng:** broker đã ack record, sau đó consumer đã tạo projection đúng trong PostgreSQL. Test chưa khẳng định Kafka offset đã commit; nếu mục tiêu bao gồm offset, cần quan sát consumer group offset/ack path riêng.

### 9.4. Tại sao `untilAsserted` tốt hơn polling boolean?

`untilAsserted` cho phép kiểm tra đầy đủ row, status và marker mỗi lần poll. Nếu projection tồn tại nhưng sai orderId, quantity hoặc status, assertion tiếp tục fail; test chỉ PASS khi **mọi bất biến** đều đúng.

~~~java
await()
    .until(() -> true); // Sai: không kiểm tra message hay side effect.
~~~

Không nuốt lỗi DB rồi trả true; khi database down, test sẽ tạo PASS giả. Nếu probe ném lỗi kết nối/SQL không mong đợi, để test fail với diagnostics phù hợp.
## 10. Quan sát business rejection và trạng thái terminal

Không phải event nào cũng tạo projection `CREATED`. Consumer có thể nhận event hợp lệ nhưng business rule từ chối. Nếu chỉ chờ “không có row” thì không phân biệt được consumer đã từ chối, chưa nhận event, đang retry, deserialize lỗi hay probe dùng sai key.

### 10.1. Ghi trạng thái xử lý có cấu trúc

~~~sql
create table event_outcomes (
    event_id uuid primary key,
    event_type varchar(100) not null,
    outcome varchar(40) not null,
    reason_code varchar(100),
    completed_at timestamptz not null default now()
);
~~~

Các outcome terminal có thể là `APPLIED`, `REJECTED`, `QUARANTINED` theo hợp đồng. `RETRYING`/`PENDING` là trạng thái chưa hoàn tất. Không dùng free-form message làm reason chính để test.

### 10.2. Consumer xử lý event hợp lệ nhưng từ chối nghiệp vụ

~~~java
@Transactional
public void handle(InventoryReservedEvent event) {
    int claimed = claimEvent(event.eventId(), event.eventType());
    if (claimed == 0) return;
    if (event.quantity() > availableQuantity(event.sku())) {
        recordOutcome(event.eventId(), "REJECTED", "OUT_OF_STOCK");
        return;
    }
    applyReservation(event);
    recordOutcome(event.eventId(), "APPLIED", null);
}
~~~

Đây là pseudocode minh họa; `claimEvent`, `availableQuantity`, `applyReservation` và `recordOutcome` phải cùng dùng transaction/resource để bảo đảm marker + business outcome nguyên tử. Nếu `OUT_OF_STOCK` là quyết định hợp lệ, listener có thể hoàn tất và ack event theo policy, đồng thời ghi outcome `REJECTED`. Nếu handler ném exception, container có thể retry/DLT; đó là đường lỗi khác.

### 10.3. Test chờ đúng trạng thái terminal

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        EventOutcome outcome = outcomeProbe.find(eventId)
            .orElseThrow();
        assertThat(outcome.status()).isEqualTo("REJECTED");
        assertThat(outcome.reasonCode()).isEqualTo("OUT_OF_STOCK");
    });
assertThat(paymentProbe.countFor(eventId)).isZero();
~~~

Đây là oracle mạnh hơn “payment row không tồn tại”: nó chứng minh event đã được consumer xử lý tới **business rejection terminal state**, và không tạo payment ngoài ý muốn. Nếu event outcome được lưu trong transaction khác với side effect, phải xác định atomicity/retry semantics cho cả hai.

### 10.4. Negative assertion phải có mốc kết thúc

Assertion `payment count = 0` ngay sau producer ack không chứng minh consumer đã từ chối; consumer có thể chưa poll. Muốn kiểm tra không có payment do một business rejection:

1. Chờ outcome `REJECTED` theo `eventId` xuất hiện.
2. Kiểm tra reason code chính xác.
3. Sau khi trạng thái terminal được commit, query payment/projection và xác nhận không có side effect.

Không dùng “đợi 2 giây rồi không thấy row” làm bằng chứng tuyệt đối rằng consumer không bao giờ tạo row. Với asynchronous workflow, cần terminal state, deadline/horizon được công bố hoặc barrier cho biết handler đã hoàn tất.
## 11. Duplicate delivery và idempotency

### 11.1. Schema dedup và side effect

~~~sql
create table processed_events (
    event_id uuid primary key,
    event_type varchar(100) not null,
    processed_at timestamptz not null default now()
);

create table order_projection (
    order_id uuid primary key,
    last_event_id uuid not null,
    sku varchar(120) not null,
    quantity integer not null,
    status varchar(40) not null
);
~~~

Schema chỉ minh họa một event `OrderCreated` cho mỗi aggregate. Nếu một order có nhiều event cập nhật projection, hãy thiết kế history/version/sequence key phù hợp; không ép `order_id` unique nếu domain cho phép nhiều side effect.

### 11.2. Marker và side effect trong cùng transaction

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCreatedHandler {
    private final JdbcTemplate jdbc;
    OrderCreatedHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreatedV1 event) {
        int inserted = jdbc.update(
            "insert into processed_events(event_id, event_type) " +
            "values (?, ?) on conflict (event_id) do nothing",
            event.eventId(), event.eventType());
        if (inserted == 0) return;

        jdbc.update(
            "insert into order_projection(" +
            "order_id, last_event_id, sku, quantity, status) " +
            "values (?, ?, ?, ?, ?)",
            event.orderId(), event.eventId(),
            event.sku(), event.quantity(), "CREATED");
    }
}
~~~

`ON CONFLICT DO NOTHING` là cú pháp PostgreSQL. Marker và projection cùng transaction nên:

- Nếu projection insert lỗi, transaction rollback marker; redelivery có thể xử lý lại.
- Nếu transaction commit, marker và projection cùng tồn tại.
- Nếu cùng event được giao lại sau commit, `inserted == 0`, handler không tạo projection trùng.

**Quan trọng:** ví dụ giả định mọi side effect của handler nằm trong cùng PostgreSQL transaction. Nếu handler còn gửi email, gọi payment API hoặc publish Kafka trực tiếp, rollback DB không hoàn tác side effect ngoài DB. Dùng outbox/command idempotency/compensation theo contract.

### 11.3. Test gửi cùng event ID hai lần

~~~java
@Test
void duplicateDeliveryDoesNotDuplicateBusinessEffect() throws Exception {
    OrderCreatedV1 event = new OrderCreatedV1(
        UUID.randomUUID(), "OrderCreated", 1,
        UUID.randomUUID(), "it-request-" + UUID.randomUUID(),
        "it-sku-" + UUID.randomUUID(), 2, Instant.now());
    publisher.publish(event);
    publisher.publish(event); // Cùng eventId, cùng payload.

    await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            assertThat(probe.processedEventCount(event.eventId()))
                .isEqualTo(1);
            assertThat(probe.findByEventId(event.eventId()))
                .isPresent();
        });
}
~~~

Cả hai record gửi đi phải có cùng event ID và cùng semantic payload; tạo hai event ID khác nhau không phải duplicate delivery. Probe kiểm tra marker đúng một lần và projection của event tồn tại.

### 11.4. Hai thứ tự ghi sai thường gặp

**Marker commit trước, side effect lỗi sau:**

~~~text
INSERT processed_events; COMMIT
INSERT projection; FAIL
Redelivery -> marker exists -> skip
Kết quả: event bị đánh dấu xử lý nhưng side effect mất.
~~~

**Side effect commit trước, marker lỗi sau:**

~~~text
INSERT projection; COMMIT
INSERT processed_events; FAIL
Redelivery -> projection được insert lần nữa
Kết quả: side effect trùng.
~~~

Đặt dedup marker và side effect DB trong **cùng một transaction** loại bỏ hai trạng thái nửa chừng đối với database đó.

### 11.5. Duplicate delivery không đồng nghĩa producer gửi hai record

Một record có thể được broker giao lại do offset chưa commit, rebalance hoặc consumer crash. Test gửi cùng event hai lần chủ động kiểm tra tính idempotent của handler; nó không mô phỏng đầy đủ mọi failure window của Kafka offset commit. Để kiểm tra crash sau DB commit nhưng trước offset commit, cần controlled container/listener lifecycle hoặc fault injection ở đúng mốc.

### 11.6. Exactly-once cần nêu phạm vi

Kafka transactions/EOS có thể hỗ trợ exactly-once processing trong các ranh giới Kafka phù hợp. Chúng **không tự biến PostgreSQL và HTTP payment provider thành một transaction ACID chung**. Với side effect ngoài Kafka, idempotency và transaction design vẫn cần thiết. Trong nhiều hệ thống, mô hình thực tế là **at-least-once delivery + idempotent effect**.
## 12. Transactional outbox: chờ publisher và consumer ở hai boundary

Trong Order Service, cách ghi order và event đáng tin cậy thường là:

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant PUB as Outbox Publisher
    participant K as Kafka
    participant CON as Consumer
    participant D as Downstream DB
    API->>DB: BEGIN
    API->>DB: INSERT orders
    API->>DB: INSERT outbox_events
    API->>DB: COMMIT
    PUB->>DB: SELECT unpublished outbox
    PUB->>K: Publish eventId E
    K-->>PUB: Broker ack
    PUB->>DB: Mark published / store offset metadata
    K->>CON: Deliver E
    CON->>D: Commit projection
~~~

Order và outbox row phải commit trong **cùng PostgreSQL transaction**. Nếu publisher crash sau broker ack nhưng trước khi đánh dấu outbox published, publisher có thể gửi lại cùng event. Consumer idempotency xử lý duplicate; không dựa vào việc publisher chắc chắn chỉ gửi một lần.

### 12.1. Oracle của transactional outbox

| Kịch bản | Orders | Outbox | Broker | Consumer projection |
|---|---:|---:|---|---|
| Order transaction rollback | 0 | 0 | Không có event hợp lệ để publish | 0 |
| Order commit | 1 | 1 | Chưa chắc đã publish ngay | Chưa chắc đã xử lý |
| Publisher nhận broker ack | 1 | Published theo thiết kế | Broker đã nhận theo ack policy | Chưa chắc consumer đã xử lý |
| Consumer commit | 1 | 1/published | Record đã được giao | Side effect downstream đã commit |
| Publisher gửi duplicate | 1 | Một outbox logic | Có thể có nhiều physical delivery | Một business effect nếu consumer idempotent |

### 12.2. Test order và outbox atomicity

Một API–DB integration test cần:

1. Gọi API tạo order với request key riêng.
2. Query PostgreSQL sau transaction boundary.
3. Khi thành công, xác nhận đúng một order và một outbox event với cùng aggregate/request key.
4. Khi lỗi SQL sau order insert nhưng trước commit, xác nhận cả order và outbox đều không tồn tại.
5. Chỉ sau assertion mới cleanup fixture.

Đừng dùng test producer send trực tiếp vào Kafka thay cho test outbox; nó bỏ qua transaction giữa order và outbox. Ngược lại, test outbox commit cũng chưa chứng minh broker/consumer đã xử lý.

### 12.3. Event ID được tạo một lần ở outbox

`eventId` nên được tạo khi ghi outbox và giữ nguyên khi publisher retry. Nếu mỗi lần publish tạo UUID mới, consumer dedup không thể nhận ra đó là cùng một event logic. Outbox row cần lưu đủ payload/version/key để publisher có thể gửi lại cùng semantics.

## 13. Retry, error handler và Dead Letter Topic

Consumer có thể gặp lỗi tạm thời hoặc lỗi không thể phục hồi:

| Loại lỗi | Ví dụ | Chính sách thường cần cân nhắc |
|---|---|---|
| Transient dependency | DB connection reset, provider 503 | Retry bounded với backoff |
| Throttle | HTTP 429 | Tuân thủ Retry-After/policy |
| Invalid schema | JSON/Avro không decode | Không retry vô hạn; quarantine/DLT |
| Business rejection | OUT_OF_STOCK hợp lệ | Ghi REJECTED, ack theo contract |
| Poison event | Payload luôn gây lỗi handler | Retry hữu hạn rồi DLT |
| Duplicate | Event ID đã xử lý | Idempotent no-op/ack |

### 13.1. Retry không phải business outcome

Khi consumer ném exception vì dependency tạm thời, record có thể được retry. Trong khoảng retry, trạng thái PENDING hoặc chưa có projection **không có nghĩa business đã từ chối**. Test phải chờ:

- Một terminal side effect APPLIED.
- Một terminal business outcome REJECTED.
- Một terminal routing outcome DLT/QUARANTINED.

Hoặc chờ hết retry budget rồi kiểm tra DLQ. Không assert row vắng mặt sau một khoảng ngắn rồi kết luận consumer từ chối.

### 13.2. Cấu hình error handler và DLT minh họa

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
class KafkaErrorHandlingConfiguration {
    @Bean
    DefaultErrorHandler kafkaErrorHandler(
            KafkaTemplate<Object, Object> template) {
        DeadLetterPublishingRecoverer recoverer =
            new DeadLetterPublishingRecoverer(template);
        FixedBackOff backOff = new FixedBackOff(500L, 1L);
        return new DefaultErrorHandler(recoverer, backOff);
    }
}
~~~

Đây là cấu hình minh họa cho Spring Kafka; cần đăng ký error handler với listener container factory thực tế của ứng dụng. Recoverer dùng quy ước topic DLT mặc định (thường là topic gốc cộng hậu tố .DLT, partition tương ứng) nếu không cấu hình resolver khác. Topic DLT phải tồn tại hoặc broker/topic policy phải cho phép tạo; serializer của DLT phải xử lý được payload lỗi và header metadata.

Đừng áp error handler lên tất cả exception mà không phân loại. Một IllegalArgumentException do business rejection có thể cần ghi outcome terminal và ack, còn database unavailable có thể cần retry. Error handler phải phù hợp semantics listener và transaction manager.

### 13.3. Quan sát DLT record bằng consumer riêng

Một test DLT có thể:

1. Gửi poison event có event ID riêng vào topic gốc.
2. Cấu hình handler test cố ý ném exception có thể lặp lại.
3. Chờ record xuất hiện trên DLT bằng Kafka consumer độc lập với auto.offset.reset=earliest và group ID riêng.
4. Assert key, payload bytes/headers, original topic/partition/offset và exception/reason header theo cấu hình recoverer.
5. Query downstream DB để xác nhận không có business side effect sai.

**Broker nhận record ở DLT** chứng minh routing đã xảy ra theo producer ack của recoverer. Nó không tự chứng minh người vận hành đã xử lý DLQ hoặc message đã được sửa và replay.

### 13.4. Retry và DLT test không nên phụ thuộc thời gian cố định

Dùng Awaitility hoặc consumer poll có timeout cho record DLT. Nếu retry có backoff, timeout tổng của test phải lớn hơn tổng retry budget + thời gian broker/consumer startup với margin hợp lý. In attempt count và event ID khi timeout.

## 14. Quan sát Kafka offset và acknowledgement

Nếu yêu cầu test bao gồm **consumer group đã commit offset**, hãy kiểm tra offset thay vì suy từ DB row.

### 14.1. Ack mode và commit position

Spring Kafka có các acknowledgement modes như RECORD, BATCH, MANUAL và MANUAL_IMMEDIATE với semantics khác nhau. Offset commit thường lưu **offset kế tiếp cần đọc**, không phải offset record vừa xử lý. Vì vậy nếu record được ghi ở offset n, committed group offset thường phải **lớn hơn n** để chứng minh consumer group đã tiến qua record đó.

Với AckMode.RECORD, listener xử lý record xong rồi container commit offset theo cấu hình. Với BATCH, commit có thể đợi cả batch poll hoàn tất. Với manual ack, listener phải ack theo contract. Transactional listener còn phụ thuộc transaction manager và commit behavior.

### 14.2. Probe committed offset bằng AdminClient

~~~java
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

long committedOffset(
        String bootstrapServers,
        String groupId,
        TopicPartition partition) throws Exception {
    try (Admin admin = AdminClient.create(
            Map.of("bootstrap.servers", bootstrapServers))) {
        return admin.listConsumerGroupOffsets(groupId)
            .partitionsToOffsetAndMetadata()
            .get(5, TimeUnit.SECONDS)
            .getOrDefault(partition, new OffsetAndMetadata(0L))
            .offset();
    }
}
~~~

Imports minh họa Admin API; cần dùng đúng phiên bản Kafka client và xử lý trường hợp group/partition chưa có committed offset. Test biết record metadata từ producer send result (topic, partition, offset), rồi poll cho đến khi committed offset của partition **lớn hơn record offset**.

### 14.3. Vì sao DB row và offset cần được quan sát riêng?

| DB side effect | Offset commit | Có thể xảy ra? | Ý nghĩa |
|---|---|---|---|
| Chưa commit | Chưa commit | Có | Consumer chưa xử lý xong hoặc rollback |
| Commit | Chưa commit | Có | Crash sau DB commit, trước offset commit; redelivery có thể xảy ra |
| Chưa commit | Commit | Có thể xảy ra nếu cấu hình sai/không phối hợp | Event có thể bị bỏ qua dù side effect chưa có |
| Commit | Commit | Mục tiêu thường mong muốn | DB effect bền vững và group đã tiến qua record |

Trong mô hình JDBC transaction độc lập với Kafka offset, cửa sổ thứ hai là lý do cần idempotency. Một query DB không chứng minh offset; một committed offset không chứng minh business side effect đã commit nếu commit ordering/configuration sai.

### 14.4. Không ép offset commit vào mọi test

Nếu câu hỏi chỉ là “consumer đã tạo projection chưa?”, SQL side effect có thể đủ. Chỉ thêm AdminClient/offset assertion khi commit semantics là yêu cầu cần chứng minh. Thêm quá nhiều oracle không liên quan làm test phức tạp và tăng điểm flaky.

## 15. Transaction boundary trong listener

### 15.1. DB transaction của handler và Kafka offset là hai việc

~~~text
Kafka container giao record
  -> listener gọi handler proxy
     -> DB BEGIN
     -> insert processed_events
     -> insert projection
     -> DB COMMIT
  -> listener return
  -> container ack/commit offset theo AckMode
~~~

Nếu DB commit thành công rồi process chết trước offset commit, Kafka giao lại record. Dedup marker trong cùng DB transaction giúp lần giao lại không tạo projection trùng.

### 15.2. Đừng đặt @Transactional ở test để che transaction consumer

Nếu JUnit test được Spring TestContext bọc trong test-managed transaction, query probe trong cùng persistence context có thể nhìn thấy dữ liệu chưa commit, hoặc snapshot/isolation không phản ánh thời điểm consumer commit. Để quan sát tác dụng phụ thật:

- Không gắn @Transactional lên test class/method trong bài này.
- Handler service có transaction riêng do Spring proxy quản lý.
- Probe query bằng JdbcTemplate sau đó, ngoài transaction test.
- Cleanup chỉ sau khi assertion terminal đã PASS/FAIL.

### 15.3. Kafka transaction không tự bao gồm PostgreSQL

Kafka transaction có thể atomically commit output Kafka records và consumed offsets trong một Kafka transaction phù hợp. PostgreSQL JDBC transaction là resource khác. Nếu ứng dụng dùng chained transaction manager hoặc cơ chế phối hợp, phải hiểu failure window và semantics thực; không gọi đó là atomic ACID chung nếu không có bằng chứng. Outbox/inbox và idempotency thường là những pattern rõ ràng hơn cho DB + broker.

### 15.4. Test lỗi sau khi ghi marker nhưng trước side effect

Fault injection trong handler có thể:

1. Insert marker.
2. Cố ý ném exception trước insert projection.
3. Để transaction rollback.
4. Cho retry/redelivery.
5. Chờ projection cuối cùng được commit và marker chỉ có một.

Đừng để handler catch exception rồi return bình thường nếu mục tiêu là test rollback. Exception phải truyền ra transaction boundary hoặc transaction phải được đánh dấu rollback-only theo policy.
## 16. Event ordering, partition và consumer group

Một test chờ side effect theo event ID phải tính đến partitioning và ordering. Kafka chỉ bảo đảm thứ tự trong **một partition**, không bảo đảm thứ tự tổng giữa các partition.

### 16.1. Key xác định partitioning

~~~text
Order O-1:
  OrderCreated  -> key=O-1 -> partition 2
  OrderPaid     -> key=O-1 -> partition 2
  OrderShipped  -> key=O-1 -> partition 2

Order O-2:
  OrderCreated  -> key=O-2 -> partition 0
~~~

Các event cùng key thường được đưa vào cùng partition theo partitioner của producer. Nếu test cần chứng minh thứ tự cho một aggregate, hãy gửi cùng key và quan sát sequence/version ở consumer. Không assert thứ tự giữa hai order ở hai partition nếu contract không quy định.

### 16.2. Test thứ tự event bằng version/sequence

Một event có thể mang trường aggregateVersion:

~~~json
{
  "eventId": "event-2",
  "orderId": "order-1",
  "aggregateVersion": 2,
  "eventType": "OrderPaid"
}
~~~

Consumer có thể chỉ áp dụng version kế tiếp hợp lệ, bỏ qua event cũ đã áp dụng, đưa event đến quá sớm vào retry buffer/quarantine, hoặc phát hiện gap version và chờ event còn thiếu.

Test nên gửi event theo thứ tự có chủ đích, sau đó query projection version cuối. Nếu muốn kiểm tra reorder, dùng nhiều partition/producer concurrency có kiểm soát; không giả định gửi hai message gần nhau sẽ luôn bị đảo thứ tự.

### 16.3. Consumer group và parallelism

Một consumer group chia partition cho các consumer instance. Nếu topic có một partition, chỉ một consumer trong group có thể sở hữu partition đó tại một thời điểm. Tăng concurrency listener không tự làm một partition được xử lý song song theo thứ tự bất kỳ.

Với integration test:

- Dùng group ID riêng cho từng test class/job nếu không muốn offset cũ ảnh hưởng.
- Topic riêng hoặc event key/ID riêng để tránh record của test khác.
- Không chạy hai consumer test dùng cùng group ID và topic dùng chung mà không có ownership rõ.
- Nếu test rebalance, phải tạo điều kiện partition/consumer phù hợp và quan sát assignment/offset.

### 16.4. Vì sao chờ đúng event ID quan trọng hơn chờ count?

Nếu một bảng projection đang có record từ test trước, count(*) > 0 sẽ PASS ngay. Nếu test khác cùng chạy, số row có thể tăng ngoài ý muốn. Query theo eventId hoặc requestKey riêng chứng minh **đúng event của scenario hiện tại** đã tạo side effect.
## 17. Spring Kafka test infrastructure: chọn đúng công cụ

### 17.1. Embedded Kafka và Kafka Testcontainers

| Lựa chọn | Ưu điểm | Giới hạn | Dùng khi |
|---|---|---|---|
| Unit test handler | Nhanh, tập trung business rule | Không có broker/serialization thật | Kiểm tra logic domain |
| Spring Kafka test utilities | Hỗ trợ listener/container test | Có thể không mô phỏng broker distribution thật | Test cấu hình listener, serializer, ack behavior |
| Embedded Kafka | Broker test trong JVM/test dependency | Semantics/phiên bản khác cluster deploy; lifecycle riêng | Test Spring Kafka integration nhanh |
| Kafka Testcontainers | Broker process/container thật, cấu hình gần production hơn | Cần Docker, startup chậm hơn | Broker protocol, partition, consumer group, retry/DLT |
| Provider/cluster sandbox | Gần môi trường triển khai | Credentials/network/dữ liệu ngoài | Contract và compatibility end-to-end |

Không phải mọi test messaging đều cần Kafka Testcontainers. Nhưng nếu kết luận phụ thuộc broker, partition, group offset, broker ack hoặc DLT routing, dùng broker thật là oracle phù hợp hơn mock.

### 17.2. Spring context cache và lifecycle container

Spring TestContext có thể cache ApplicationContext giữa các test class có cấu hình tương thích. Nếu container được khai báo như bean trong test context, lifecycle của nó nên gắn với context để không xảy ra:

- Test A đóng Kafka container trong khi context vẫn được cache.
- Test B tái sử dụng KafkaTemplate cũ trỏ đến bootstrap server đã tắt.
- Topic/consumer group state còn từ scenario trước.
- Một test dừng broker dùng chung rồi làm hỏng các test song song.

Dùng container bean/managed lifecycle nhất quán hoặc Testcontainers static container theo mô hình đã chọn; không trộn cách quản lý container khiến startup/shutdown không rõ.

### 17.3. Topic và group ID cô lập

~~~text
topic = it-order-created-<runId>
group = it-order-projection-<runId>
eventId = UUID
requestKey = it-<runId>-<testCase>
~~~

Tên topic có thể được cấp bằng NewTopic bean hoặc AdminClient trước khi listener khởi động. Nếu listener annotation yêu cầu tên topic compile-time, có thể dùng property placeholder hoặc cấu hình container factory phù hợp. Nếu topic cố định, dùng event ID riêng và dọn state broker/group theo cách được hỗ trợ; không xóa topic dùng chung trong lúc test khác chạy.

### 17.4. JSON serde không phải schema registry test

Nếu production dùng Avro/Protobuf/JSON Schema + Schema Registry, test chỉ dùng JsonSerializer/JsonDeserializer không chứng minh compatibility của schema registry, subject naming strategy hay schema evolution. Hãy dùng serializer/registry test service phù hợp nếu những yếu tố đó nằm trong phạm vi yêu cầu.

## 18. Thiết kế test cho outbox publisher và consumer riêng biệt

Một pipeline event-driven có ít nhất hai thành phần độc lập:

1. **Outbox publisher:** đọc row đã commit và gửi Kafka.
2. **Consumer:** đọc Kafka và tạo side effect downstream.

Không gộp mọi oracle vào một test duy nhất nếu điều đó làm khó xác định failure.

### 18.1. Test publisher

Given:

- PostgreSQL có outbox row đã commit với event ID E.
- Publisher đang chạy hoặc được kích hoạt.
- Kafka broker thật có topic tương ứng.

When publisher gửi event.

Then:

- Consumer test độc lập đọc được record có event ID E, key và headers đúng.
- Outbox row được đánh dấu published theo cơ chế publisher.
- Nếu publisher crash sau broker ack trước khi update trạng thái, retry có thể publish lại **cùng event ID**.

Oracle của publisher là **record broker + outbox state**, không phải downstream payment projection.

### 18.2. Test consumer

Given:

- Kafka có record với payload/schema hợp lệ và event ID riêng.
- Consumer group đang subscribe topic.
- PostgreSQL projection schema/migration đã sẵn sàng.

When consumer nhận record.

Then:

- Consumer decode/validate event.
- Dedup marker và side effect được commit theo transaction.
- Query projection theo event ID trả nội dung đúng.
- Duplicate delivery không tạo side effect trùng.

Oracle của consumer là **downstream committed state**, không phải producer future.

### 18.3. Test tích hợp publisher + consumer

Chỉ tạo test lớn bao gồm outbox publisher, broker và consumer khi cần chứng minh workflow nối liền:

~~~text
API -> PostgreSQL order/outbox
   -> publisher -> Kafka
   -> consumer -> downstream PostgreSQL
~~~

Chờ cả order/outbox và downstream projection theo correlation/event ID. Timeout tổng phải phản ánh SLA của workflow; khi fail, báo rõ mốc cuối đã đạt (outbox committed, broker ack, consumer received, downstream committed). Nếu không, một timeout chung sẽ khó xác định lỗi ở publisher hay consumer.

## 19. Cô lập fixture, cleanup và chạy song song trong CI

### 19.1. Mỗi test sở hữu dữ liệu của nó

Tạo các ID riêng:

~~~java
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
String requestKey = "it-" + UUID.randomUUID();
String sku = "it-sku-" + UUID.randomUUID();
~~~

Những ID này phải đi xuyên suốt producer, payload, key/headers (nếu contract dùng), consumer và SQL probe. Không dùng SKU/request key cố định nếu DB/topic được chia sẻ giữa nhiều test.

### 19.2. Cleanup đúng thứ tự và đúng owner

- Xóa downstream child rows theo event ID/order ID.
- Xóa dedup/outcome markers thuộc event ID của test.
- Xóa parent order nếu fixture tạo trong DB.
- Không FLUSHALL Redis hoặc delete mọi Kafka topic/group trên broker dùng chung.
- Nếu dùng topic riêng, xóa topic sau khi consumer dừng và không còn test nào sở hữu.
- Khi JVM bị kill cứng, @AfterEach có thể không chạy; dùng container/schema riêng, TTL/namespace hoặc job cleanup có ownership.

### 19.3. Không cleanup trước assertion

Sai:

~~~java
try {
    publisher.publish(event);
} finally {
    deleteProjection(event.eventId());
}
assertThat(probe.findByEventId(event.eventId())).isEmpty();
~~~

Đoạn này có thể xóa side effect sai trước khi kiểm tra. Đúng là chờ terminal outcome, assert projection/marker/DLT trước, rồi cleanup trong @AfterEach hoặc finally.

### 19.4. Parallel test và broker state

Khi chạy JUnit parallel:

- Dùng topic/group/event ID riêng hoặc phân vùng namespace theo run.
- Đừng dùng chung response queue/stateful fake không có correlation.
- Tránh nhiều test cùng seek/commit cùng group offset.
- Không reset topic/offset trong khi consumer khác đang hoạt động.
- Dùng Awaitility query theo event ID, không dùng count toàn bảng.
- Giữ timeout hữu hạn nhưng đủ startup broker/consumer trong runner.

### 19.5. Diagnostics khi Awaitility timeout

~~~text
topic=it-order-created-...
eventId=...
orderId=...
consumerGroup=...
producerAck=success / pending / error
expectedState=projection CREATED
lastObservedState=absent / PENDING / REJECTED
processedMarkerCount=...
partition/offset=...
lastConsumerError=...
elapsedMs=...
~~~

Đây là schema diagnostics gợi ý; instrument đúng dữ liệu thực có thể cần listener interceptor, error handler, trace hoặc AdminClient. Không log payload nhạy cảm, token, PII hoặc dữ liệu payment không cần thiết.
## 20. Event DTO, serialization và consumer configuration

### 20.1. Event record minh họa

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderCreatedV1(
    UUID eventId,
    String eventType,
    int eventVersion,
    UUID orderId,
    String requestKey,
    String sku,
    int quantity,
    Instant occurredAt
) {}
~~~

Record này dùng cho ví dụ JSON serde. Trong hệ thống thật, contract cần quy định required fields, unknown fields, timestamp format, enum/version compatibility và cách xử lý event cũ. Nếu schema registry quản lý schema, generated class và serializer phải dùng đúng schema artifact đã đăng ký.

### 20.2. Cấu hình JSON serializer/deserializer minh họa

~~~yaml
spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
    consumer:
      group-id: it-order-projection-v1
      enable-auto-commit: false
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        spring.json.value.default.type: com.example.events.OrderCreatedV1
        spring.json.trusted.packages: com.example.events
    listener:
      ack-mode: record
~~~

Tên package com.example.events phải thay bằng package thực. Chỉ trust package cần thiết, không mở wildcard không kiểm soát nếu payload đến từ nguồn không tin cậy. auto-offset-reset=earliest chỉ áp dụng khi group chưa có committed offset; nó không tua một group đã có offset về đầu.

Đây là cấu hình giản lược. Spring Boot/Spring Kafka version có thể khác property binding, type mapping, header type information và serializer behavior. Nếu producer/consumer dùng type mapping khác package, cần cấu hình mapping rõ thay vì kỳ vọng class name tự khớp.

### 20.3. Kiểm tra bytes/headers khi schema là một phần của contract

Với một contract test, hãy quan sát:

- Topic, partition key và event ID.
- Content type/schema ID hoặc version header theo serializer.
- Field bắt buộc và kiểu dữ liệu trong payload.
- Timestamp/UUID serialization.
- Unknown field/version policy.
- Consumer deserialize thành đúng event class và business value.

Một Java object đúng trong memory chưa chứng minh serializer phát đúng bytes. Nếu serializer là một phần rủi ro tích hợp, test phải gửi qua broker và đọc lại bằng deserializer thật hoặc kiểm tra bytes/headers theo contract.

### 20.4. Poison payload và deserialize error

Khi payload không thể deserialize, listener method có thể **chưa được gọi**. Vì vậy không đặt assertion “handler đã ghi FAILED” nếu lỗi xảy ra trước khi handler có DTO. Tùy error handling configuration, lỗi deserialize có thể đi qua ErrorHandlingDeserializer, container error handler hoặc DLT recoverer. Test cần xác định đúng nơi ghi nhận failure:

- Raw record vào broker.
- Deserializer báo lỗi và giữ thông tin exception/header.
- Error handler quyết định retry hay DLT.
- Consumer business handler không tạo side effect.

Không gửi JSON sai rồi chờ bảng business outcome do handler tạo nếu handler chưa bao giờ nhận được object.

## 21. Ma trận integration test cho asynchronous side effect

| ID | Given / When | Điều kiện chờ | Side effect/oracle |
|---|---|---|---|
| MSG-01 | Publish event hợp lệ | Producer future complete | Broker ack và metadata topic/partition/offset |
| MSG-02 | Consumer nhận event | Listener/consumer probe theo event ID | Xác nhận delivery, chưa kết luận commit |
| MSG-03 | Consumer xử lý thành công | Awaitility query projection | Projection committed đúng event/order/value |
| MSG-04 | Consumer business reject | Chờ outcome terminal REJECTED | Reason code đúng, không có payment/projection trái phép |
| MSG-05 | Gửi duplicate cùng event ID | Chờ handler hoàn tất | Một dedup marker và một business effect |
| MSG-06 | DB lỗi trong handler | Retry hoặc terminal failure theo policy | Không có marker/side effect nửa chừng |
| MSG-07 | Poison message | Retry budget hết | Record ở DLT với key/payload/headers/reason |
| MSG-08 | Broker unavailable khi publish | Producer send error/timeout | Outbox còn pending, không đánh dấu published sai |
| MSG-09 | Publisher crash sau broker ack | Restart/retry publisher | Có thể duplicate delivery nhưng giữ cùng event ID |
| MSG-10 | DB commit xong, offset chưa commit | Redelivery có kiểm soát | Consumer dedup, side effect vẫn một |
| MSG-11 | Consumer group commit offset | AdminClient/group offset probe | Offset lớn hơn record offset |
| MSG-12 | Event cùng aggregate có version | Gửi cùng partition key | Projection version/order đúng contract |
| MSG-13 | Event version không hỗ trợ | Consumer contract validation | Quarantine/DLT hoặc policy công bố |
| MSG-14 | Event sai schema/deserialize | Error handler observation | Handler không tạo side effect |
| MSG-15 | Chạy test song song | Topic/group/ID riêng | Không lẫn event/offset/cleanup |
| MSG-16 | Outbox order transaction rollback | Query PostgreSQL sau boundary | Không order, không outbox |
| MSG-17 | Outbox commit và publisher gửi | Chờ broker record | Order/outbox cùng commit, record đúng event ID |
| MSG-18 | Toàn workflow đến downstream | Chờ downstream projection terminal | Correlation từ API tới side effect cuối |

Không nhất thiết chạy mọi case trong một test class. MSG-01/02 có thể dùng broker consumer probe; MSG-03/04/05 cần DB; MSG-07 cần DLT; MSG-10 cần fault injection offset; MSG-18 là workflow lớn. Tách theo oracle giúp lỗi dễ định vị.
## 22. Bài tập thực hành

### Bài tập A — Phân biệt broker ack với consumer commit

Một test gọi KafkaTemplate.send(...).get() thành công. Ngay sau đó query bảng projection trả về rỗng.

Hãy nêu ít nhất bốn khả năng và thiết kế bước quan sát tiếp:

1. Consumer chưa poll record.
2. Consumer đã poll nhưng deserialize lỗi.
3. Handler đang retry hoặc bị block.
4. Handler đã chạy nhưng transaction rollback.
5. Consumer ghi sang database/schema khác với probe.
6. Probe query sai event ID.

**Hướng giải:** xác minh metadata producer, consumer group/listener delivery, error handler/DLT, correlation/event ID và query đúng downstream datasource. Chỉ kết luận sau khi đạt terminal outcome hoặc hết deadline với diagnostics rõ.

### Bài tập B — Viết Awaitility assertion theo event ID

Cho bảng payment_projection với các cột source_event_id, order_id, amount_minor_units, currency. Hãy viết điều kiện chờ:

- Một row có source event ID đúng.
- Order ID đúng.
- Amount/currency đúng.
- Không có duplicate row.

Không dùng count(*) > 0 trên toàn bảng và không dùng Thread.sleep.

**Gợi ý:** dùng await().atMost(...).untilAsserted(...), query theo source event ID, assert tất cả field và unique count bằng 1.

### Bài tập C — Business rejection hay consumer chưa chạy?

Sau khi publish một event, payment table không có row. Bạn có thể kết luận OUT_OF_STOCK không? Vì sao?

**Đáp án:** không. Cần outcome record hoặc terminal signal REJECTED với reason code, sau đó xác nhận không có payment. Không có row có thể chỉ có nghĩa consumer chưa nhận hoặc đang retry.

### Bài tập D — Duplicate delivery sau DB commit

Mô tả failure window:

~~~text
1. Consumer nhận E.
2. DB transaction ghi processed_events + projection.
3. DB COMMIT thành công.
4. Process chết trước khi Kafka offset commit.
5. Kafka giao lại E.
~~~

Hãy giải thích tại sao handler phải idempotent, tại sao marker và projection cần cùng transaction, và assertion nào chứng minh cuối cùng chỉ có một side effect.

### Bài tập E — DLT không đồng nghĩa business reject

Một event vào DLT sau ba attempts. Hãy liệt kê các nguyên nhân có thể: dependency outage kéo dài, schema/deserialize error, handler exception, business exception bị phân loại retryable sai, DB constraint. Thiết kế DLT record assertion có reason/header và xác định liệu handler đã tạo business outcome hay chưa.

### Bài tập F — Chứng minh offset commit

Producer send result cho biết partition P, offset 12. Consumer group G phải có committed offset bao nhiêu để chứng minh đã tiến qua record đó?

**Đáp án:** offset commit lưu vị trí tiếp theo cần đọc, vì vậy phải lớn hơn 12 (thường ít nhất 13) với partition đó. Chỉ query committed offset không chứng minh DB side effect; phải kết hợp nếu đó là yêu cầu.

### Bài tập G — Tách test theo boundary

Một yêu cầu: “Order tạo thành công, event được publish, payment projection được cập nhật.” Hãy chia thành ba test:

1. Order + outbox atomicity trong PostgreSQL.
2. Outbox publisher gửi event đến Kafka.
3. Consumer xử lý event và commit projection.

Sau đó xác định một end-to-end test nào cần thiết để chứng minh correlation xuyên cả ba bước. Không đưa tất cả lỗi retry/DLT vào một test duy nhất.

## 23. Checklist trước khi đưa messaging integration test vào CI

- [ ] Nêu rõ mục tiêu là producer ack, consumer delivery, handler completion, DB commit, offset commit hay workflow completion.
- [ ] Event có event ID ổn định qua publish retry/redelivery.
- [ ] Query side effect theo event ID/correlation/request key riêng.
- [ ] Chờ điều kiện terminal bằng Awaitility/poll có timeout, không dùng sleep cố định.
- [ ] Predicate kiểm tra đúng nội dung/status, không chỉ row count lớn hơn 0.
- [ ] Negative assertion có mốc xử lý xong; không suy rejection từ việc chưa thấy row.
- [ ] Kafka broker thật được dùng khi test phụ thuộc broker protocol/partition/group/ack/DLT.
- [ ] PostgreSQL Testcontainers được dùng khi cần chứng minh transaction và side effect DB.
- [ ] Producer ack không bị coi là consumer completion.
- [ ] Consumer delivery không bị coi là business success.
- [ ] DB commit và Kafka offset commit được hiểu là hai boundary nếu dùng local JDBC transaction.
- [ ] Dedup marker và side effect DB cùng transaction.
- [ ] Duplicate delivery được test với cùng event ID và cùng semantic payload.
- [ ] Side effect ngoài DB có idempotency/outbox/compensation phù hợp.
- [ ] Business rejection có reason code terminal, không bị nhầm với retry/DLT.
- [ ] Retry có số attempts/backoff/budget rõ; poison message có DLT path kiểm chứng.
- [ ] Serializer/deserializer test dùng đúng format/version của production trong phạm vi cần chứng minh.
- [ ] Consumer group, topic, event ID và fixture được cô lập giữa các test.
- [ ] Cleanup sau assertion, đúng owner và đúng thứ tự FK.
- [ ] Không đặt @Transactional ở test khi nó che commit của consumer.
- [ ] Nếu assert offset, dùng đúng partition và so sánh committed offset với record offset.
- [ ] Timeout của Awaitility/test harness có diagnostics event ID, topic, group, last state và exception.
- [ ] CI thực sự chạy integration tests, có Docker/broker/database runner phù hợp; không silently skip.

## 24. Tổng kết

**Chờ producer gửi xong không đồng nghĩa chờ message được xử lý xong.** Producer acknowledgement chỉ xác nhận broker đã nhận record theo cấu hình; consumer còn phải poll, deserialize, validate, thực hiện business rule, commit transaction và có thể commit offset. Nếu muốn khẳng định một side effect đã xảy ra, hãy chờ trạng thái bền vững có thể truy vấn theo event ID/correlation, chẳng hạn projection hoặc ledger row sau transaction commit. Nếu cần chứng minh offset, quan sát consumer group offset riêng.

Với JUnit, Spring TestContext, Kafka Testcontainers, PostgreSQL Testcontainers và Awaitility, có thể kiểm chứng đường đi thật từ producer qua broker tới consumer và database mà không phụ thuộc Thread.sleep. Event ID ổn định, dedup marker cùng transaction với side effect, bounded retry/DLT và fixture cô lập giúp xử lý duplicate delivery và lỗi bất đồng bộ một cách có thể tái lập trong CI. Mỗi assertion nên nói rõ nó chứng minh **broker ack**, **consumer completion**, **business outcome** hay **side effect đã commit**; không dùng một mốc thay cho tất cả.
