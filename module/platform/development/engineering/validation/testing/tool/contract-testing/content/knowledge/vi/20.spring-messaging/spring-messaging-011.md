# Kết hợp kiểm thử hợp đồng và kiểm thử giao vận bằng Testcontainers

Trong hệ thống Java/Spring dùng Kafka hoặc RabbitMQ, một message có thể đúng schema nhưng vẫn không đến được consumer. Ngược lại, message có thể được broker chuyển tới đúng topic hoặc queue nhưng payload hay metadata lại không còn tương thích với consumer. Vì vậy, kiểm thử messaging cần bảo vệ hai câu hỏi riêng:

- **Contract testing:** producer và consumer có thống nhất cấu trúc, metadata và ý nghĩa của message không?
- **Transport integration testing:** ứng dụng có thực sự publish, route, consume, acknowledge và xử lý message qua broker như cấu hình không?

Testcontainers giúp khởi chạy broker thật trong container cho test, thay vì chỉ mock `KafkaTemplate`, `RabbitTemplate` hoặc listener. Khi kết hợp với Pact message contracts hoặc Spring Cloud Contract messaging contracts, nhóm có thể kiểm tra cả tính tương thích của message lẫn đường đi giao vận. Hai lớp này bổ sung cho nhau: contract không chứng minh broker đang cấu hình đúng; broker test không tự chứng minh mọi consumer hiểu payload theo cùng một hợp đồng.

Bài thuộc chương **Thông điệp với Spring** của module thực hành kiểm thử hợp đồng Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Nội dung trình bày cách phân tầng test, thiết kế bộ kiểm thử dùng Testcontainers, ví dụ Kafka với Spring Boot, cách kiểm tra payload/headers/key, acknowledgment và retry, cách kết hợp với provider/consumer message verification, cô lập dữ liệu và tích hợp CI. Các ví dụ phiên bản/API cần được điều chỉnh theo Spring Boot, Spring Kafka, Testcontainers và broker image mà dự án đang ghim.

## 1. Hai lớp kiểm thử trả lời hai câu hỏi khác nhau

Giả sử `orders-api` phát sự kiện `OrderCreated` lên Kafka topic `orders.created`; `billing-service` nhận sự kiện để tạo khoản phải thu.

Một message có thể có dạng:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ord-100",
  "customerId": "cust-123",
  "amountMinor": 12500,
  "currency": "VND"
}
```

Metadata có thể chứa:
- Kafka key: `ord-100`.
- Header `event-type`: `OrderCreated`.
- Header `schema-version`: `1`.
- Header `content-type`: `application/json`.
- Correlation/trace ID để liên kết xử lý.

**Contract test** kiểm tra producer tạo message mà consumer có thể đọc: field bắt buộc, kiểu dữ liệu, format, metadata và các semantics consumer phụ thuộc. Với Pact message testing, consumer định nghĩa message expectation và provider verification kiểm tra message producer thực tế. Với Spring Cloud Contract messaging, contract có thể sinh provider tests/stubs theo cấu hình messaging của dự án.

**Transport test bằng Testcontainers** kiểm tra message đi qua broker thật: ứng dụng có publish vào đúng topic/exchange không, key/header có được giữ không, serializer có tạo bytes hợp lệ không, consumer có nhận message và ack đúng không, retry/DLQ có vận hành không.

| Lớp | Thành phần thật | Thành phần có thể giả lập | Bằng chứng |
|---|---|---|---|
| Consumer message contract | Consumer code/expectation | Message delivery | Consumer hiểu message theo contract |
| Provider verification | Producer code tạo message | Message trigger hoặc harness | Producer phát message đáp ứng contract |
| Transport integration | Broker container và ứng dụng Spring | External dependencies không thuộc phạm vi | Routing, serialization, ack/retry qua broker |
| End-to-end nhiều service | Nhiều ứng dụng và broker | Có thể dùng container cho dependencies | Luồng nghiệp vụ tích hợp trong test environment |

Không gọi một test chỉ kiểm tra JSON là transport test. Cũng không gọi test gửi message qua Kafka container là contract verification nếu không có expectation/schema/consumer contract được xác minh.

## 2. Kiến trúc kiểm thử kết hợp

Một pipeline có thể chia thành ba bước:

1. Consumer và producer xác minh message contract bằng Pact hoặc SCC.
2. Producer/consumer integration tests khởi chạy broker container để kiểm tra giao vận.
3. CI lưu kết quả và chỉ công bố verification evidence tương ứng với contract/build đã kiểm tra.

```mermaid
flowchart TD
    C["Consumer message contract"] --> PC["Consumer contract test"]
    P["Provider message implementation"] --> PV["Provider message verification"]
    PC --> E["Contract evidence"]
    PV --> E
    E --> B["Versioned contract / Broker or CI records"]
    K["Testcontainers broker"] --> T["Transport integration test"]
    P --> T
    C --> T
    T --> R["Routing / serialization / ack / retry assertions"]
    E --> G["CI verification gate"]
    R --> G
```

Broker container là hạ tầng test tạm thời. Nó không thay Pact Broker. Pact Broker là nơi lưu Pact contracts và verification/deployment records; Kafka/RabbitMQ container là message broker mà ứng dụng dùng để gửi/nhận event trong test.

### 2.1. Tại sao không chỉ dùng embedded broker hoặc mock?

Mock `KafkaTemplate` có thể kiểm tra service gọi `send()` với topic/key/payload mong muốn, nhưng không kiểm tra:
- Broker chấp nhận connection và protocol.
- Serialization/deserialization thực sự.
- Topic/partition/queue/exchange tồn tại.
- Header được truyền qua client và broker.
- Consumer group, offset và acknowledgment.
- Retry, redelivery hoặc dead-letter routing.

Embedded broker có thể hữu ích cho một số test nhanh, nhưng có thể khác phiên bản, cấu hình và lifecycle so với broker thực tế. Testcontainers cho phép chọn broker image/version rõ ràng và chạy cùng client/protocol mà ứng dụng dùng. Nó vẫn là môi trường test, không mô phỏng mọi tính năng của dịch vụ Kafka/RabbitMQ được quản lý trên cloud.

## 3. Chọn đúng broker container

Hãy dùng cùng loại broker và protocol với production.

| Production transport | Container test phù hợp | Điều cần kiểm tra |
|---|---|---|
| Apache Kafka | Kafka Testcontainers module | Kafka protocol, topic, partition, group, offsets |
| Confluent Kafka | Container image/variant tương thích | Version và cấu hình broker/client |
| RabbitMQ | RabbitMQ container | Exchange, queue, binding, routing key, ack |
| ActiveMQ Artemis | Artemis container nếu dự án dùng | Address/queue, JMS semantics, redelivery |
| Pulsar | Pulsar Testcontainers support nếu dự án dùng | Topic, subscription, ack và schema |

Đừng dùng Kafka container để kết luận RabbitMQ routing đúng. Mỗi broker có semantics riêng.

### 3.1. Pin image và dependency version

Trong Gradle, các dependency minh họa có thể gồm:

```groovy
dependencies {
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.kafka:spring-kafka-test"

    testImplementation "org.testcontainers:junit-jupiter:<testcontainers-version>"
    testImplementation "org.testcontainers:kafka:<testcontainers-version>"
}
```

Tên module/package và phiên bản cần khớp Testcontainers release đang sử dụng. Đồng bộ version các module Testcontainers bằng BOM nếu dự án áp dụng. Không để image tag là `latest` trong CI vì broker version thay đổi có thể làm test không tái lập.

### 3.2. Docker là prerequisite

Testcontainers cần Docker-compatible runtime có thể truy cập từ test process. CI runner phải cho phép chạy container và pull image, có đủ memory/CPU và network. Nếu Docker không khả dụng, test cần fail/skip theo policy rõ; không tự động chuyển sang mock rồi vẫn ghi nhận transport verification PASS.

## 4. Khởi chạy Kafka bằng Testcontainers

Ví dụ dưới đây dùng Kafka Testcontainers module với class `org.testcontainers.kafka.KafkaContainer`. Package/class và image cần được đối chiếu với version Testcontainers đã ghim; một số project cũ dùng class/package khác.

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class OrderEventTransportTest {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }
}
```

Đây là skeleton minh họa cho Spring Boot/Spring Kafka. Image tag phải được chọn tương thích với Testcontainers version và kiến trúc runner. Nếu dùng image Confluent hoặc broker image khác, dùng container class/compatibility declaration tương ứng.

`@Container` static chia sẻ container trong vòng đời class theo JUnit 5 extension. `@DynamicPropertySource` chuyển bootstrap server động của container vào Spring context. Không hardcode `localhost:9092`: Testcontainers có thể ánh xạ broker sang port ngẫu nhiên trên host.

### 4.1. Vì sao phải dùng bootstrap server do container cung cấp?

Broker trong container có thể expose port khác trên host. Test cần gọi `getBootstrapServers()` để nhận endpoint đã được Testcontainers cấu hình. Nếu Spring application vẫn trỏ vào `localhost:9092`, test có thể kết nối nhầm broker đang chạy trên máy developer hoặc thất bại trong CI.

### 4.2. Container lifecycle và Spring context

Nếu Spring context được cache giữa nhiều test classes, cần bảo đảm container tồn tại trong toàn bộ thời gian context dùng bootstrap address. Không đóng container quá sớm trong khi Spring listener vẫn chạy. Dùng lifecycle pattern nhất quán:
- Container static ở test class khi scope chỉ trong class.
- Base test/container singleton phù hợp khi nhiều classes dùng chung context.
- Testcontainers-managed lifecycle thay vì tự start/stop không đồng bộ.
- Tránh static mutable bootstrap property bị ghi đè khi chạy parallel.

## 5. Cấu hình producer và consumer Spring

Một producer đơn giản dùng `KafkaTemplate`:

```java
public record OrderCreated(
    String eventId,
    String eventType,
    int schemaVersion,
    String orderId,
    String customerId,
    long amountMinor,
    String currency
) {}

@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderCreated>> publish(
            OrderCreated event) {
        return kafkaTemplate.send(
            "orders.created",
            event.orderId(),
            event
        );
    }
}
```

Ví dụ phụ thuộc Spring Kafka version vì kiểu return của `KafkaTemplate.send()` đã thay đổi giữa một số dòng version. Nếu dự án dùng API trả về `ListenableFuture`, thay kiểu future tương ứng. Ý nghĩa là đợi send result trong test để biết producer client đã nhận acknowledgment từ broker; không chỉ gọi method rồi kết thúc test.

Consumer:

```java
@Component
public class BillingOrderListener {

    @KafkaListener(
        topics = "orders.created",
        groupId = "billing-service"
    )
    public void onOrderCreated(OrderCreated event) {
        // Validate and process the event.
    }
}
```

Để test listener, nên inject một application service hoặc test observer có thể ghi nhận event đã xử lý. Tránh kiểm tra private method trực tiếp; test nên đi qua listener/container và broker thật khi mục tiêu là transport integration.

### 5.1. Serializer và deserializer là một phần của test

Spring Kafka có thể dùng JSON serializer/deserializer, String serializer hoặc schema-based serialization. Nếu production cấu hình JSON, test cũng phải dùng cùng kiểu serializer và type mapping. Một test gửi raw String rồi assert consumer nhận object không chứng minh cấu hình `JsonSerializer` của production hoạt động.

Kiểm tra:
- Key serializer/deserializer.
- Value serializer/deserializer.
- Trusted packages/type mapping nếu dùng JSON deserializer.
- Content type/type headers nếu framework phát chúng.
- Schema registry configuration nếu dùng Avro/Protobuf/JSON Schema.
- Error handling khi deserialize thất bại.

## 6. Tạo topic và cô lập test data

Một số broker có auto topic creation; không nên dựa vào đó nếu production yêu cầu topic được provisioning rõ. Có thể tạo topic bằng Kafka Admin API trong test setup:

```java
Map<String, Object> adminConfig = Map.of(
    AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
    kafka.getBootstrapServers()
);

try (AdminClient admin = AdminClient.create(adminConfig)) {
    NewTopic topic = new NewTopic("orders.created", 1, (short) 1);
    admin.createTopics(List.of(topic))
         .all()
         .get(10, TimeUnit.SECONDS);
}
```

Đây là ví dụ cho broker test đơn giản với một partition và replication factor 1. Cấu hình production có thể khác; nếu behavior phụ thuộc partition count hoặc replication, tạo test topology tương ứng.

Cô lập dữ liệu:
- Dùng topic riêng theo test suite hoặc namespace.
- Dùng consumer group ID riêng cho từng test.
- Dùng event ID duy nhất.
- Đặt `auto.offset.reset=earliest` nếu test cần đọc record từ đầu topic.
- Không dùng lại offset/group từ test trước.
- Dọn topic/container sau suite theo lifecycle.
- Không giả định một consumer poll đã đọc hết mọi record.

### 6.1. Không assert partition cố định nếu không cần

Partition assignment có thể phụ thuộc số partition, key partitioner và broker configuration. Nếu contract chỉ yêu cầu event có key bằng `orderId`, hãy assert key. Chỉ assert partition cụ thể khi partition placement là yêu cầu thiết kế consumer cần bảo vệ.

## 7. Một transport test tối thiểu qua Kafka

Ví dụ test gửi event bằng publisher của ứng dụng và đọc record từ broker bằng Kafka consumer. Test kiểm tra đường đi serialization và metadata, không chỉ mock method call.

```java
@Test
void publishesOrderCreatedToKafka() throws Exception {
    Properties props = new Properties();
    props.put(
        ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        kafka.getBootstrapServers()
    );
    props.put(ConsumerConfig.GROUP_ID_CONFIG, "transport-test-" + UUID.randomUUID());
    props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
    props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
    props.put(
        ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class
    );
    props.put(
        ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class
    );

    try (KafkaConsumer<String, String> consumer =
             new KafkaConsumer<>(props)) {
        consumer.subscribe(List.of("orders.created"));

        long assignmentDeadline =
            System.nanoTime() + Duration.ofSeconds(10).toNanos();

        while (consumer.assignment().isEmpty()
                && System.nanoTime() < assignmentDeadline) {
            consumer.poll(Duration.ofMillis(100));
        }

        assertFalse(consumer.assignment().isEmpty());

        OrderCreated event = new OrderCreated(
            "evt-1001",
            "OrderCreated",
            1,
            "ord-100",
            "cust-123",
            12500L,
            "VND"
        );

        publisher.publish(event).get(10, TimeUnit.SECONDS);

        ConsumerRecord<String, String> received = null;
        long receiveDeadline =
            System.nanoTime() + Duration.ofSeconds(10).toNanos();

        while (received == null
                && System.nanoTime() < receiveDeadline) {
            ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(200));

            for (ConsumerRecord<String, String> record : records) {
                if ("evt-1001".equals(readEventId(record.value()))) {
                    received = record;
                    break;
                }
            }
        }

        assertNotNull(received);
        assertEquals("ord-100", received.key());
        assertEquals("orders.created", received.topic());
        assertEquals("OrderCreated", readHeader(received, "event-type"));
        assertEquals(1, Integer.parseInt(
            readHeader(received, "schema-version")
        ));
    }
}
```

Đây là skeleton, cần helper `readEventId`/`readHeader`, topic setup, publisher bean và JSON serializer phù hợp. Consumer poll phải được thực hiện trên cùng thread sở hữu `KafkaConsumer`. Đợi assignment trước khi publish giúp tránh race khi consumer group chưa kịp subscribe. Trong code thực tế, có thể dùng Awaitility hoặc helper bounded-poll để giảm boilerplate, nhưng luôn đặt timeout hữu hạn.

### 7.1. Điều test trên chứng minh

Nếu test pass, nó cho thấy:
- Spring publisher dùng được bootstrap address của broker container.
- Kafka client đã gửi record và nhận send result.
- Record xuất hiện ở topic được đọc.
- Key và headers được truyền qua broker.
- Value có thể được đọc dưới dạng serialized JSON string.

Nó **chưa chứng minh** `BillingOrderListener` của ứng dụng đã deserialize và xử lý message đúng, vì test consumer ở đây là KafkaConsumer test riêng. Để kiểm tra consumer path, cần một test bổ sung gửi record vào broker rồi xác nhận listener thực tế xử lý.

## 8. Kiểm tra listener thực tế của Spring

Có thể inject một observer/test sink để xác nhận listener đã xử lý message:

```java
@Component
public class OrderEventProbe {

    private final BlockingQueue<OrderCreated> received =
        new LinkedBlockingQueue<>();

    public void record(OrderCreated event) {
        received.add(event);
    }

    public OrderCreated await(Duration timeout)
            throws InterruptedException {
        return received.poll(
            timeout.toMillis(),
            TimeUnit.MILLISECONDS
        );
    }
}
```

Listener gọi application service và probe trong test profile hoặc test observer:

```java
@KafkaListener(
    topics = "orders.created",
    groupId = "billing-transport-test"
)
public void onOrderCreated(OrderCreated event) {
    billingService.handle(event);
    probe.record(event);
}
```

Ví dụ trên minh họa cấu trúc. Trong production code, không nên gắn test-only observer vào application artifact; có thể dùng spy/bean test configuration hoặc assert side effect qua repository/outbound port. Điều quan trọng là test đi qua listener container thật, serializer/deserializer và broker container.

### 8.1. Đợi bất đồng bộ bằng timeout, không sleep cố định

Không dùng `Thread.sleep(5000)` như cơ chế đồng bộ. Nó vừa làm suite chậm vừa không bảo đảm event đã được xử lý. Dùng queue poll với timeout, Awaitility hoặc điều kiện eventually có giới hạn. Nếu hết thời gian, báo lỗi gồm topic, group ID, event ID và consumer state.

### 8.2. Xác nhận đúng event, không chỉ có “một event”

Topic có thể chứa record cũ từ test khác hoặc retry. Dùng event ID duy nhất và filter đúng ID. Consumer group riêng giúp giảm ảnh hưởng offset, còn topic/container riêng giúp cô lập hoàn toàn hơn khi test chạy song song.

## 9. Contract test cho message: payload và metadata

Transport test cần một lớp assertion contract. Có hai hướng phổ biến trong module này:

- **Pact message contracts:** consumer định nghĩa message content và metadata mà nó cần; provider message verification gọi message producer để xác nhận payload thực tế.
- **Spring Cloud Contract messaging:** DSL mô tả message input/output và sinh verification/stubs theo integration mà dự án cấu hình.

Không nên chỉ assert rằng JSON có thể parse. Contract cần mô tả những gì consumer thực sự dựa vào.

Ví dụ expectation:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ord-100",
  "customerId": "cust-123",
  "amountMinor": 12500,
  "currency": "VND"
}
```

Metadata contract có thể bao gồm:
- `event-type` là `OrderCreated`.
- `schema-version` là `1`.
- `content-type` là `application/json`.
- Correlation ID có format được quy định, không cần exact random value.
- Key là `orderId` nếu consumer dựa vào ordering per order.

### 9.1. Kiểm tra field có ý nghĩa

| Field | Điều nên bảo vệ | Vì sao |
|---|---|---|
| `eventId` | String/UUID format | Deduplication và tracing |
| `eventType` | Exact discriminator hoặc allowed set | Chọn handler |
| `schemaVersion` | Version semantics | Chọn deserializer/compatibility |
| `orderId` | Required, format ổn định | Correlation với aggregate |
| `amountMinor` | Integer, đơn vị minor currency | Tránh đổi semantics |
| `currency` | Mã tiền tệ hợp lệ | Diễn giải amount |
| Metadata `content-type` | JSON/Avro/Protobuf theo hệ thống | Decoder chọn format |
| Kafka key | order ID nếu ordering cần | Partitioning/ordering |

Nếu provider đổi `amountMinor` sang `amountMajor` nhưng vẫn là JSON number, type-only matching có thể pass dù consumer tính sai. Contract và semantic tests cần bảo vệ unit/meaning.

## 10. Pact message verification và broker transport test không thay thế nhau

Pact message testing thường có hai phần:
- Consumer message test mô tả nội dung/metadata consumer cần và tạo Pact message contract.
- Provider message verification gọi message producer để xác nhận payload thực tế tương thích.

Testcontainers thêm một lớp:
- Provider event publisher gửi message qua broker container.
- Consumer listener nhận message qua broker.
- Test xác minh broker-level headers/key/topic/ack/retry.
- Có thể kiểm tra payload được capture tương ứng với Pact contract.

Không bắt buộc mọi Pact provider verification phải gửi message qua Kafka broker để chứng minh payload contract. Nếu contract concern là payload, kiểm tra message trực tiếp có thể đủ. Nếu contract concern gồm topic/key/header/routing mà Pact model không biểu đạt hoặc dự án cần xác minh, bổ sung transport assertions.

### 10.1. Spring Cloud Contract messaging

SCC messaging contract có thể mô tả message được gửi/nhận và sinh tests/stubs theo message integration của ứng dụng, ví dụ Spring Integration, Stream/binder hoặc cơ chế trigger. Testcontainers có thể cung cấp broker cho phần integration test riêng hoặc cho generated tests nếu base class/test harness được thiết kế để dùng broker container.

Không giả định SCC tự động khởi chạy Kafka chỉ vì có contract message. Cần cấu hình test base, message channel/binder, topic và provider state. Hãy kiểm tra generated tests để biết message được trigger bằng stub mechanism hay broker thật.

## 11. Kết hợp contract assertion với Kafka record

Có thể xây dựng helper kiểm tra contract để tái sử dụng trong transport test:

```java
void assertOrderCreatedContract(
        JsonNode payload,
        Headers headers,
        String key) {

    assertEquals("evt-1001", payload.path("eventId").asText());
    assertEquals("OrderCreated", payload.path("eventType").asText());
    assertEquals(1, payload.path("schemaVersion").asInt());
    assertEquals("ord-100", payload.path("orderId").asText());
    assertEquals(12500L, payload.path("amountMinor").asLong());
    assertEquals("VND", payload.path("currency").asText());

    assertEquals("ord-100", key);
    assertEquals(
        "OrderCreated",
        new String(
            headers.lastHeader("event-type").value(),
            StandardCharsets.UTF_8
        )
    );
}
```

Helper trên minh họa assertions trong integration test. Để tránh có hai nguồn contract drift, hãy đặt expectation/schema/matcher trong contract artifact hoặc test utility được quản lý từ contract, thay vì duy trì JSON và assertion độc lập không đồng bộ. Nếu dùng Pact/SCC, provider verification phải chạy trên cùng contract source. Transport test có thể bổ sung assertions broker-specific như topic/key/headers.

### 11.1. Contract version trong message envelope

Nếu envelope có `schemaVersion`, đừng chỉ kiểm tra field bằng 1. Cần có chính sách tương thích:
- Consumer hiện tại có đọc version đó không?
- Producer có thể publish version mới trong khi consumer cũ còn chạy không?
- Field mới có optional/default không?
- Field bị rename/remove có breaking không?
- Có migration/dual publish cần thiết không?

Schema registry compatibility, nếu sử dụng, là một lớp kiểm soát khác. Testcontainers broker không tự thay thế schema registry hoặc compatibility policy của registry.

## 12. Kiểm tra metadata, key và routing

Một record đúng payload nhưng sai key có thể phá ordering hoặc partition distribution. Một event đúng topic nhưng thiếu header có thể khiến consumer không chọn được handler.

Các assertions transport thường có giá trị:

| Thuộc tính | Test nên xác minh khi nào |
|---|---|
| Topic | Topic là public integration contract hoặc consumer subscribe cố định |
| Key | Ordering/dedup/partitioning phụ thuộc key |
| Headers | Consumer chọn handler/schema/correlation theo metadata |
| Partition | Chỉ khi partition assignment là requirement cụ thể |
| Timestamp | Khi event time semantics là một phần contract |
| Content type | Consumer decoder phụ thuộc |
| Correlation ID | Trace workflow hoặc request/event causality |
| Schema version | Consumer dispatch/deserialization theo version |

Không assert partition number cố định nếu cluster topology không bảo đảm. Không assert timestamp chính xác đến millisecond nếu nó do clock runtime tạo; dùng range hoặc invariant.

## 13. Acknowledgment, retry và dead-letter queue

Contract testing thường tập trung vào message content/metadata; transport test có thể kiểm tra cơ chế giao vận.

### 13.1. Acknowledgment

Với Kafka, consumer offset commit thể hiện progress của consumer group; với RabbitMQ, acknowledgment xác nhận message đã được xử lý. Hai semantics khác nhau. Test phải xác định:
- Ack/commit sau khi business processing thành công hay trước?
- Khi handler throw exception, record có được redeliver không?
- Có duplicate processing không?
- Handler có idempotent không?

Không chỉ assert listener method được gọi. Cần quan sát side effect hoặc offset/redelivery behavior theo cấu hình.

### 13.2. Retry

Một test retry cần failure có kiểm soát:
- Lần đầu consumer handler ném exception.
- Các lần sau xử lý thành công hoặc tiếp tục fail theo kịch bản.
- Xác minh số lần delivery/retry và khoảng thời gian theo policy.
- Đảm bảo test có timeout và không chờ vô hạn.

Không dùng sleep cố định để đo retry. Poll trạng thái có giới hạn và dùng clock/test hook nếu policy cần xác minh backoff chính xác.

### 13.3. Dead-letter topic/queue

Khi message vượt retry policy, nó có thể được chuyển sang DLT/DLQ. Testcontainers có thể xác minh:
- Message được gửi đến đúng dead-letter destination.
- Payload gốc và headers quan trọng được giữ hoặc bổ sung đúng.
- Error metadata có thể truy vết.
- Consumer chính không xử lý lặp vô hạn.
- DLQ consumer/operations có thể đọc message.

Không mặc định mọi broker dùng cùng dead-letter semantics. Kafka DLT thường là topic do application/error handler publish; RabbitMQ DLX/DLQ dùng exchange/queue bindings và broker policy. Viết test theo cơ chế thật của hệ thống.

## 14. Serialization/deserialization và schema evolution

Một message contract có thể đúng ở object model nhưng sai trên wire do serializer configuration.

Ví dụ Java record:

```java
public record OrderCreated(
    String eventId,
    String eventType,
    int schemaVersion,
    String orderId,
    String customerId,
    long amountMinor,
    String currency
) {}
```

Object có thể chứa `amountMinor` dạng long, nhưng JSON serializer có thể thay naming policy, bỏ null fields hoặc thêm type metadata. Test transport cần đọc bytes thực từ broker và kiểm tra representation consumer sẽ nhận.

### 14.1. Consumer deserialization test

Gửi raw bytes/payload vào topic, dùng đúng consumer listener container/deserializer của ứng dụng. Xác minh:
- Payload hợp lệ được deserialize.
- Unknown optional fields được xử lý theo policy.
- Missing required field bị từ chối hoặc đưa vào error handling.
- Schema version không hỗ trợ được xử lý an toàn.
- Poison message không gây retry loop vô hạn.

### 14.2. Schema registry

Nếu dùng Avro, Protobuf hoặc JSON Schema với registry, một broker container đơn lẻ không đủ. Cần test registry/client integration hoặc dùng container cho registry phù hợp. Xác minh subject naming, schema ID, compatibility mode và serializer/deserializer. Không dùng raw JSON test để tuyên bố schema registry integration đã hoạt động.

### 14.3. Backward/forward compatibility

Transport test gửi một event version cũ và mới có thể kiểm tra consumer deserializer thực tế. Nhưng quyết định backward/forward compatibility nên được xác định bởi schema/contract policy và các consumer versions cần hỗ trợ. Testcontainers chỉ cung cấp broker để truyền dữ liệu, không tự quyết định một schema change là safe.

## 15. Kết hợp Spring Cloud Contract messaging với Testcontainers

Trong SCC, contract message có thể mô tả input/output event và sinh tests theo message integration của ứng dụng. Để kết hợp broker container:

1. Khai báo contract message trong source DSL.
2. Cấu hình generated provider test và base class.
3. Trong base class/test harness, khởi chạy hoặc kết nối tới broker container.
4. Thiết lập channel/topic/binding theo application configuration.
5. Trigger provider message hoặc publish input event qua broker tùy chiều contract.
6. Capture output message từ broker/consumer channel.
7. So sánh payload và metadata với expectation của contract.
8. Lưu generated test result và transport integration result riêng.

Ví dụ luồng:

```text
SCC messaging contract
  -> generated provider test
  -> provider state / message trigger
  -> application publishes event
  -> Kafka Testcontainer
  -> test consumer captures record
  -> assert contract payload + broker metadata
```

Đây là cách thiết kế harness; không phải mọi SCC messaging module đều tự động kết hợp Testcontainers. Cần xác định SCC integration/binder và API trigger đúng phiên bản. Nếu generated provider test chỉ gọi một message producer callback trả object, nó có thể verify contract mà không gửi qua Kafka; lúc đó transport test là một test khác nhưng cùng sử dụng contract fixture/expectation.

## 16. Kết hợp Pact message contracts với Testcontainers

Pact message testing thường có hai phần:
- Consumer định nghĩa message content và metadata cần, tạo Pact message contract.
- Provider message verification gọi message producer để xác nhận payload thực tế tương thích.

Testcontainers thêm một lớp:
- Provider event publisher gửi message qua broker container.
- Consumer listener nhận message qua broker.
- Test xác minh broker-level headers/key/topic/ack/retry.
- Có thể kiểm tra payload được capture tương ứng với Pact contract.

Không bắt buộc Pact verifier chạy qua Kafka broker để chứng minh payload contract. Nên giữ ranh giới:
- Pact verification chứng minh producer message đáp ứng consumer expectation.
- Testcontainers transport test chứng minh ứng dụng/broker integration vận hành đúng.
- Nếu cần end-to-end, chạy test qua producer và consumer application thực, không chỉ callback hoặc raw KafkaConsumer.

### 16.1. Đừng nhầm Pact Broker với Kafka

Pact Broker lưu contract và verification records; Kafka vận chuyển business events. Hai hệ thống có thể đều được gọi là “broker” nhưng không thay thế nhau.

## 17. Test RabbitMQ với Testcontainers

Nếu ứng dụng dùng RabbitMQ, transport concerns khác Kafka:
- Exchange type: direct, topic, fanout, headers.
- Queue và binding.
- Routing key.
- Publisher confirms/returns.
- Consumer acknowledgment.
- Requeue/reject.
- Dead-letter exchange/queue.
- Prefetch và concurrency.

Một container RabbitMQ có thể được cấu hình bằng `RabbitMQContainer` nếu module/version dự án hỗ trợ. Spring Boot connection properties cần trỏ vào host/port do container cung cấp, ví dụ qua `@DynamicPropertySource` hoặc service connection integration phù hợp.

Ví dụ cấu hình khái niệm:

```java
@Container
static final RabbitMQContainer rabbit =
    new RabbitMQContainer(
        DockerImageName.parse("rabbitmq:3.13-management")
    );

@DynamicPropertySource
static void rabbitProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.rabbitmq.host", rabbit::getHost);
    registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
    registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
    registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
}
```

Class/package và API getter phụ thuộc Testcontainers RabbitMQ module/version. Ví dụ này cần được kiểm tra với dependency đã ghim. Trong test, khai báo exchange/queue/binding tương tự topology production, publish message bằng `RabbitTemplate`, rồi consume/await message hoặc xác minh listener side effect.

Không dùng một Kafka test để xác minh RabbitMQ exchange binding. Contract payload có thể dùng chung, nhưng routing và delivery semantics phải được test với đúng broker.

## 18. Cô lập test: topic, group, queue và dữ liệu

Testcontainers thường tạo broker tạm, nhưng test vẫn có thể bị nhiễu nếu dùng chung topic/group hoặc state.

Các nguyên tắc:
1. Dùng event ID duy nhất theo test.
2. Dùng consumer group ID riêng hoặc reset offset có kiểm soát.
3. Tạo topic/queue/exchange theo suite hoặc test.
4. Dùng routing key/tenant test riêng.
5. Xác định retention/cleanup để không đọc record cũ.
6. Không chia sẻ một static consumer giữa test methods.
7. Đóng consumer/admin/client đúng lifecycle.
8. Không chạy parallel nếu test resources còn dùng chung state chưa cô lập.
9. Kiểm soát clock/timestamp nếu event ordering dựa trên thời gian.
10. Nếu test outbox, dùng database container riêng và kiểm tra transaction/publisher relay.

### 18.1. Khi nào cần thêm database container?

Nếu producer ghi order vào database và phát event qua transactional outbox, chỉ có Kafka container không đủ để kiểm tra atomicity. Cần database Testcontainers tương ứng, khởi chạy cả DB và Kafka:
- Ghi business row và outbox row trong một transaction.
- Commit.
- Outbox relay publish message.
- Xác nhận Kafka nhận event.
- Mô phỏng publish failure/retry nếu cần.
- Kiểm tra không mất event hoặc duplicate ngoài semantics cho phép.

Đây là test tích hợp nhiều dependency; giữ nó riêng với contract verification nhanh để CI có thể phân tầng thời gian chạy.

### 18.2. Shared container và parallel tests

Dùng một container cho nhiều test class giúp tiết kiệm thời gian, nhưng phải quản lý topic/group isolation. Mỗi test tạo unique topic có thể gây tăng metadata; mỗi test group unique cần cleanup hoặc container reset. Chọn giữa container-per-class, container-per-suite hoặc shared container theo chi phí và isolation cần thiết.

## 19. CI pipeline: tách contract gate và transport gate

Một pipeline có thể tổ chức:

| Stage | Kiểm tra | Infrastructure | Kết quả |
|---|---|---|---|
| Consumer contract | Consumer expectation/message contract | Pact/SCC artifacts, mock/contract harness | Consumer contract pass |
| Provider verification | Producer message đáp ứng contract | Provider test context/fixture | Verification evidence |
| Transport integration | Publish/consume qua broker thật | Kafka/RabbitMQ Testcontainer | Routing/serialization/ack pass |
| Combined flow | Producer và consumer cùng chạy qua broker | Broker + ứng dụng/dependencies cần thiết | Cross-service behavior |
| Release | Version compatibility theo environment | Pact Broker hoặc release policy | Deploy decision |

Không gộp tất cả thành một boolean duy nhất nếu cần chẩn đoán. Ví dụ provider contract PASS nhưng Kafka transport FAIL nghĩa payload phù hợp nhưng giao vận có lỗi. Ngược lại transport PASS nhưng contract FAIL nghĩa message có thể được gửi/nhận thành công nhưng schema/semantics không tương thích.

### 19.1. CI runner cần Docker

Để Testcontainers chạy:
- Runner phải có Docker daemon/socket hoặc runtime tương thích.
- Quyền pull broker images.
- CPU/RAM đủ để start broker.
- Network/port mapping được phép.
- Test timeout hợp lý.
- Image version được pin và cache có kiểm soát.

Nếu Docker unavailable, job transport integration phải báo infrastructure/test setup failure. Không đánh dấu transport PASS chỉ vì CI chuyển sang mock.

### 19.2. Reports cần phân biệt

Lưu:
- Contract source version/digest.
- Consumer/provider participant và application version.
- Pact/SCC verification report.
- Testcontainers broker image/version.
- Test class và transport scenario.
- Topic/queue/group và test run ID.
- JUnit XML.
- Container startup failure/logs đã redact.

Nếu dùng Pact Broker, publish verification result theo đúng Pact/provider version. Testcontainers result không tự tạo Pact Broker verification record trừ khi pipeline có bước publish đúng result.

## 20. Chẩn đoán lỗi khi kết hợp contract và Testcontainers

| Triệu chứng | Lớp có thể lỗi | Cách điều tra |
|---|---|---|
| Container không start | Docker/image/runtime | Kiểm tra Docker availability, image pull, logs |
| Spring kết nối localhost:9092 nhưng container dùng port khác | Dynamic property | Dùng bootstrap address do container cung cấp |
| Producer send timeout | Broker/topic/network/serializer | Kiểm tra startup, topic metadata, send future |
| Consumer không nhận record | Subscription/group/offset/key | Kiểm tra assignment, auto offset reset, topic |
| Record có nhưng listener không xử lý | Deserializer/handler/error handler | Xem listener logs và deserialization |
| Payload JSON đúng nhưng contract fail | Field/metadata/matcher | Đối chiếu contract source và message |
| Contract PASS nhưng transport fail | Routing/connection/ack | Xem broker topology và client config |
| Transport PASS nhưng contract fail | Schema/semantic drift | Chạy provider message verification |
| Test flake do record cũ | Shared topic/group | Unique event ID, group/topic isolation |
| Retry không kết thúc | Error handler/backoff | Giới hạn attempts, bounded wait |
| DLQ không có record | Routing/error policy | Kiểm tra DLT/DLQ setup và publish path |
| CI fail nhưng local pass | Docker/network/resource/version | Pin image, log runtime, check runner |
| Pact Broker không có result | Publish verification step | Kiểm tra participant/version và publisher |

### 20.1. Connection refused khác consumer timeout

- Connection refused: client chưa kết nối được broker endpoint.
- Send timeout: connection có thể tồn tại nhưng broker/metadata/ack không hoàn tất.
- Consumer timeout: broker có thể đã nhận record nhưng consumer chưa nhận/đã đọc offset cũ/sai group.
- Contract mismatch: message được capture nhưng payload/metadata không thỏa expectation.

Xác định đúng điểm dừng trước khi sửa.

## 21. Ví dụ: contract PASS nhưng broker route sai

Pact message provider verification PASS: producer tạo message đúng `OrderCreated` payload và metadata. Nhưng Testcontainers Kafka test cho thấy record được gửi vào topic `orders.events` trong khi billing consumer subscribe `orders.created`.

Kết quả:
- Contract payload PASS.
- Provider message verification PASS.
- Transport integration FAIL vì topic không khớp.

Cách sửa:
1. Xác định topic là một phần của integration contract hay chỉ là implementation routing.
2. Thống nhất topic/route giữa publisher và consumer.
3. Cấu hình producer và listener.
4. Chạy lại broker test.
5. Nếu topic là metadata/binding được consumer phụ thuộc, cập nhật contract/evidence tương ứng.
6. Không đổi payload matcher để che lỗi routing.

## 22. Ví dụ: transport PASS nhưng message contract FAIL

Producer gửi JSON lên topic, consumer đọc được record. Tuy nhiên provider đổi `amountMinor` thành `amount` và gửi giá trị 125.0. Broker không quan tâm schema business; Kafka chuyển record thành công.

Kết quả:
- Broker connectivity PASS.
- Serialization/deserialization có thể PASS nếu consumer dùng generic JSON.
- Message contract FAIL vì field/unit semantics thay đổi.

Cách xử lý:
1. Xác nhận API event có chủ đích đổi đơn vị không.
2. Cập nhật schema/version hoặc giữ field tương thích.
3. Kiểm tra consumers đang chạy phiên bản cũ.
4. Thêm semantic assertions cho currency/unit.
5. Provider verification và consumer contract tests phải chạy lại.
6. Chỉ publish evidence mới sau khi tương thích được xác nhận.

## 23. Ví dụ: acknowledgment và retry sai

Consumer listener deserialize đúng message nhưng gọi downstream database bị lỗi. Nếu listener ack/commit trước khi xử lý hoàn tất, event có thể bị mất. Nếu không idempotent và retry, cùng event có thể tạo hai khoản phải thu.

Transport integration test nên:
- Gửi một event ID xác định qua broker container.
- Cấu hình handler fail có kiểm soát lần đầu.
- Quan sát redelivery/retry theo policy.
- Xác nhận side effect chỉ được commit một lần theo idempotency key.
- Kiểm tra cuối cùng event thành công hoặc chuyển DLQ.
- Xác minh offset/ack behavior phù hợp broker.

Message contract cần đảm bảo event có `eventId` và các field consumer cần cho deduplication. Testcontainers xác minh broker/listener delivery; database assertion xác minh side effect. Không thể kết luận exactly-once chỉ từ việc một test nhận đúng một record; semantics thực tế cần xem transaction, consumer group và idempotency design.

## 24. Test strategy: giữ test nhanh và có phạm vi rõ

Không phải test nào cũng cần container. Một test pyramid hợp lý:

| Tầng | Công cụ | Mục tiêu | Tần suất |
|---|---|---|---|
| Unit | JUnit/Mockito | Logic tạo/consume event, validation | Mỗi thay đổi |
| Message contract | Pact/SCC | Payload, metadata, compatibility | PR/CI |
| Transport integration | Testcontainers Kafka/RabbitMQ | Broker protocol, routing, serialization, ack | PR hoặc CI stage |
| Multi-service integration | Testcontainers + nhiều app | Cross-service flow | CI/release |
| Environment smoke | Deployed broker/services | Config, credentials, network, ops | Pre-release/post-deploy |

Contract tests nên đủ nhanh để chạy thường xuyên. Testcontainers broker có chi phí start-up cao hơn unit/mock tests nhưng cung cấp độ tin cậy transport tốt hơn. Multi-service full stack chỉ nên chạy khi rủi ro cần kiểm tra.

## 25. Checklist triển khai

### Contract layer
- [ ] Consumer message expectations được định nghĩa rõ.
- [ ] Provider message verification chạy trên message producer thực.
- [ ] Payload field/type/requiredness được bảo vệ.
- [ ] Metadata/header/key semantics được mô tả nếu consumer phụ thuộc.
- [ ] Unit, amount, timestamp, enum và schema version có ý nghĩa rõ.
- [ ] Contract version/digest được ghi nhận.
- [ ] Pact/SCC verification result được publish/lưu đúng version.

### Testcontainers transport layer
- [ ] Broker container cùng loại với production.
- [ ] Broker image/version được pin.
- [ ] Testcontainers dependencies tương thích nhau.
- [ ] Docker runtime khả dụng trong local/CI.
- [ ] Spring bootstrap/connection properties dùng endpoint động.
- [ ] Topic/queue/exchange/binding được tạo đúng.
- [ ] Producer dùng serializer/config thực.
- [ ] Consumer dùng deserializer/listener thực.
- [ ] Key, headers, topic/routing key được kiểm tra.
- [ ] Consumer group/offset được cô lập.
- [ ] Ack/retry/DLQ được test nếu là requirement.
- [ ] Async assertions có timeout, không dùng sleep cố định.
- [ ] Container/client được đóng theo lifecycle.
- [ ] Không có fallback sang broker ngoài container khi container lỗi.

### CI/evidence
- [ ] Contract verification và transport test có report riêng.
- [ ] Provider generated tests thực sự chạy, không phải 0 tests.
- [ ] Testcontainers image, test run và broker config được ghi nhận.
- [ ] Artifact/verification evidence gắn đúng contract/provider version.
- [ ] Docker failure được phân loại là infrastructure failure.
- [ ] Không gọi transport PASS là contract PASS hoặc ngược lại.
- [ ] Nếu publication phụ thuộc verification, CI gate được cấu hình rõ.
- [ ] Logs không chứa secrets/PII.

## Kết luận

Kết hợp contract testing với Testcontainers giúp kiểm tra hai mặt của messaging integration. Pact hoặc Spring Cloud Contract xác minh **message mà producer tạo ra có đáp ứng expectation của consumer hay không**; Testcontainers khởi chạy broker thật để xác minh **ứng dụng Spring có giao vận message đúng qua protocol, topic/queue, key/header, serialization, acknowledgment và retry hay không**.

Một test broker xanh không thay provider message verification, vì broker không hiểu ý nghĩa business của payload. Một contract xanh cũng không chứng minh broker topology, credentials, port, listener, offset hay DLQ được cấu hình đúng. Hãy giữ hai bộ evidence riêng, dùng cùng contract/version và fixture có thể tái lập, pin broker image, cô lập topic/group và chạy consumer/provider code thật qua container. Với Java/Spring, cách phân tầng này tạo feedback nhanh ở contract layer và bằng chứng transport đáng tin ở integration layer, đồng thời giúp CI xác định rõ lỗi nằm ở message compatibility hay giao vận.

