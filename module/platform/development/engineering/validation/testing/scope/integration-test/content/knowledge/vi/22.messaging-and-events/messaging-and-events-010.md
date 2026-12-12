# Cô lập topic, queue và dọn message giữa các test

## 1. Bài toán: message cũ làm bài kiểm thử mới thất bại

Một ứng dụng Spring Boot nhận sự kiện `OrderCreated` từ Kafka, cập nhật PostgreSQL và gửi thông báo. Test A gửi sự kiện E1, kiểm tra producer gửi thành công rồi kết thúc. Test B chạy cùng topic và consumer group, gửi E2 và kỳ vọng listener xử lý đúng một event. Nhưng E1 có thể chưa được xử lý/commit offset, hoặc có bản sao trong retry topic. B vừa chạy đã nhận E1, dẫn đến assertion sai, tạo dữ liệu ngoài fixture và kết quả flaky.

Với RabbitMQ, test A có thể để lại message ở trạng thái `ready` hoặc `unacked`. Khi consumer A đóng channel mà chưa ACK, broker có thể redeliver sang consumer của test B. Lệnh purge queue trước test không tự bảo đảm loại bỏ những deliveries đang in-flight hay những message ở dead-letter queue.

**Cô lập bài test messaging là quản lý toàn bộ destination, reader identity, progress, sự kiện đang xử lý và business side effects; không phải chỉ đổi một tên topic hoặc xóa vài messages.**

Chủ đề thuộc chương **Messaging và sự kiện** trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module hướng đến thiết kế integration test để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích Kafka topic/partition/offset/group và RabbitMQ exchange/queue/binding/ack khác nhau thế nào.
2. Chọn isolation theo broker, topic/queue, group, event ID, correlation ID hoặc tenant/resource fixture.
3. Biết việc đổi consumer group, reset offset, purge queue, delete topic/queue làm được và không làm được gì.
4. Cấu hình Testcontainers, Spring Kafka và Spring AMQP để listeners chỉ theo dõi destination của test.
5. Viết integration test bất đồng bộ có điều kiện hoàn tất và deadline, không dựa vào sleep.
6. Kiểm tra duplicate delivery, requeue, retry, DLQ, poison messages và crash/commit boundary.
7. Dọn đúng tài nguyên thuộc test mà không phá tests khác đang chạy song song.
8. Thu thập dữ liệu lỗi hữu ích để test suite chạy tin cậy trong CI.

## 2. Vì sao broker chạy trong Testcontainers vẫn có thể bị rò state?

Hai test classes có thể cùng dùng một broker container hoặc cùng Spring ApplicationContext. Nếu một class dùng topic `orders` và group `orders-handler` cố định, class khác có thể đọc backlog hoặc tranh assignment.

~~~mermaid
sequenceDiagram
    participant A as Test A
    participant K as Kafka
    participant B as Test B
    A->>K: produce E1 to orders
    Note over A: A kết thúc khi chưa biết listener đã xử lý
    B->>K: subscribe group G
    K-->>B: deliver E1
    B->>K: produce E2
    K-->>B: deliver E2
    Note over B: B mong một event, thực nhận hai
~~~

RabbitMQ tương tự nhưng lý do kỹ thuật khác:

~~~text
Test A → publish E1 → queue Q
Consumer A → receive E1 (unacked)
Consumer A đóng channel → broker requeues E1
Test B → consumer B subscribe Q
Broker → redelivers E1 trước message E2
~~~

Test riêng lẻ xanh nhưng chạy toàn suite/parallel lại đỏ là triệu chứng **state contamination**. Nếu cùng DB/Redis cũng không có fixture ownership, message cũ còn tạo ra những side effects kéo dài sau khi test kết thúc.

### 2.1. Năm loại state phải quản lý

| Lớp | Kafka | RabbitMQ | Câu hỏi |
| --- | --- | --- | --- |
| Destination | Topic, partitions | Exchange, queue, bindings | Ai sở hữu tên này? |
| Reader | Consumer group, assignment | Consumer, channel, queue | Có consumer khác tranh messages? |
| Progress | Position và committed offsets | Ready, unacked, ACK/NACK | Có message đang chờ/redeliver? |
| Failure path | Retry topics, dead-letter topic | Retry queues, DLX/DLQ | Message lỗi còn ở đâu? |
| Side effects | DB, cache, outbox, HTTP | DB, cache, outbox, HTTP | Event lặp có tạo thay đổi kép? |

Vì vậy, producer acknowledgment, consumer poll, listener invocation và **business transaction commit** là các mốc khác nhau. Test phải nói rõ mình đo mốc nào.

## 3. Kafka là log; RabbitMQ là queue

| Đặc điểm | Kafka | RabbitMQ |
| --- | --- | --- |
| Đích publish | Topic, chọn partition theo key/partitioner | Exchange + routing key |
| Đọc | Consumer group đọc records từ log | Consumer nhận deliveries từ queue |
| Sau xử lý | Record thường vẫn ở log tới retention/compaction | ACK thành công loại delivery khỏi queue |
| Tiến độ | Offset theo group và topic-partition | Broker theo dõi ready/unacked |
| Reader mới | Group mới xác định vị trí theo offset reset | Consumer mới có thể lấy ready messages |
| Nhiều readers | Groups khác nhau có thể đọc cùng record | Queues riêng bind cùng exchange có thể nhận bản sao |
| Dọn | Delete topic, retention, broker mới | Purge/delete queue, vhost hoặc broker mới |

**Không lấy Kafka offset commit làm lệnh “xóa message”.** Một record đã được group G1 xử lý vẫn có thể được group G2 đọc lại. Cũng không áp khái niệm Kafka replay vào RabbitMQ một cách máy móc: message RabbitMQ ACK đã không còn trong queue đó theo semantics thông thường.

### 3.1. Event ID không phải offset hoặc delivery tag

- Kafka offset xác định vị trí record trong **một topic-partition**, không định danh business event toàn cục.
- RabbitMQ delivery tag gắn với channel và delivery, không phải event ID bền vững.
- `eventId` phải do producer tạo, có ý nghĩa idempotency theo contract.
- `correlationId` dùng trace một lần chạy test; có thể trùng hoặc khác `eventId`.
- Kafka message key thường giúp partition routing, không đồng nghĩa message ID duy nhất.
- RabbitMQ message properties `messageId` chỉ hữu ích khi publisher đặt và consumers có chính sách đối chiếu.

Test nên tạo IDs riêng và verify business state theo chính chúng, không suy luận thứ tự từ IDs/offsets của cả broker dùng chung.

## 4. Chọn mức cô lập đúng với rủi ro

| Mức | Phạm vi cô lập | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Broker riêng mỗi class/suite | Kafka/RabbitMQ container | Ít contamination từ suites khác | Startup cost, lifecycle |
| Kafka topic + group riêng | Log và offsets riêng | Isolation tốt ở consumer flow | Topic creation/deletion |
| RabbitMQ queue + binding riêng | Message mailbox riêng | Không tranh queue | Cần dọn topology và DLQ |
| RabbitMQ vhost riêng | Exchanges, queues, permissions | Cô lập mạnh khi broker share | Cần quản lý vhost/users |
| Kafka group riêng trên topic chung | Offsets độc lập | Không tranh cùng group | Group mới vẫn có thể đọc old records |
| Event/correlation IDs riêng | Business fixture độc lập | Nhẹ, phù hợp chạy nhiều cases | Không ngăn consumer nhận noise |
| Purge/delete sau test | Dọn resources thuộc test | Giảm state tồn dư | Race, async deletion, resource ownership |

Mô hình thực dụng cho Spring listeners cấu hình topic bằng property ở startup là **một topic và group riêng theo test class/ApplicationContext**, còn mỗi test method có event IDs và DB rows riêng. Nếu cần một topic khác mỗi method, phải quản lý listener/container binding/refresh tương ứng; đổi property trong `@BeforeEach` không tự làm listener đã subscribe đổi topic.

### 4.1. Khi nên cấp broker riêng?

Broker riêng đáng dùng khi test phá network, restart broker, đổi auth/ACL, quotas, retention hoặc intentionally gửi poison messages làm ảnh hưởng nhiều consumers. Nếu chỉ kiểm tra một handler bình thường, topic/queue riêng trên một test broker thường đủ, miễn không chia sẻ danh tính reader ngoài chủ đích.

### 4.2. Naming convention

~~~text
runId:      8f2e6c7a
Kafka:      it.order-events.8f2e6c7a
Group:      it.order-consumer.8f2e6c7a
Kafka DLT:  it.order-events.8f2e6c7a.dlt

Rabbit exchange: it.order.exchange.8f2e6c7a
Rabbit queue:    it.order.queue.8f2e6c7a
Rabbit DLQ:      it.order.dlq.8f2e6c7a
Rabbit routing:  it.order.created.8f2e6c7a
~~~

UUID/suffix không chứa secrets, PII hoặc dữ liệu khách hàng. Có thể thêm build ID/worker ID để chẩn đoán. Khi chạy song song, **tên riêng và fixture riêng** quan trọng hơn việc test có tên file khác nhau.

## 5. Kafka offsets: vị trí đọc và trạng thái record là hai chuyện

Kafka lưu:

- Log start offset: vị trí record đầu còn lưu theo retention.
- Log end offset: offset tiếp theo ở cuối partition.
- Consumer position: offset tiếp theo một consumer instance đọc.
- Committed offset: checkpoint group lưu trên broker.
- Assignment: tập partitions consumer hiện đang sở hữu.

~~~text
Kafka topic T, partition 0:
  offset 0 -> E-old
  offset 1 -> E-1
  offset 2 -> E-2

Consumer group G1: committed offset 2
  → khi resume thường bắt đầu xử lý offset 2.

Consumer group G2: chưa có offset
  earliest → có thể bắt đầu từ offset 0.
  latest   → bắt đầu từ cuối log ở lần khởi tạo vị trí.
~~~

### 5.1. Đổi group không xóa record cũ

Nếu test B dùng group mới trên topic chung và `auto.offset.reset=earliest`, B có thể đọc tất cả records còn lưu của A. Với `latest`, B có thể bỏ lỡ message vừa send nếu listener chưa được assigned và chưa xác lập initial position. `auto.offset.reset` không ghi đè một committed offset hợp lệ đã có.

Vì vậy:

- Topic riêng (trống) + group riêng đơn giản hóa kiểm soát.
- Với topic chung, phải có barrier chờ assignment/seek và event filtering rõ ràng.
- Không thay `latest`/`earliest` ngẫu nhiên để che flaky test.

### 5.2. Seek-to-end chỉ thay vị trí consumer

`seekToEnd` không xóa data trong topic hay offsets của các groups khác. Nó chỉ giúp consumer xác định vị trí mới với partitions đã assigned. Nếu producer gửi trong khoảng giữa assignment/seek hoặc rebalances, test vẫn có race. Dùng explicit coordination và deadline trước khi send.

### 5.3. Thứ tự chỉ được bảo đảm trong partition

Một topic nhiều partitions không có tổng thứ tự các records giữa partitions. Nếu nghiệp vụ đòi ordering per order ID, producer dùng key theo order và test đảm bảo cùng key route tới cùng partition theo configuration. Test không nên assert thứ tự toàn topic khi messages có keys/partitions khác nhau.

## 6. Cấu hình Spring Kafka với topic và group riêng

Ví dụ dành cho Spring Boot 3.x, Spring Kafka và Testcontainers với APIs tương thích. Fragment Maven:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>kafka</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Version quản lý theo Spring Boot/Testcontainers BOM tương thích. KafkaContainer class/package và images được hỗ trợ thay đổi theo phiên bản; ví dụ sau dùng Testcontainers Kafka module có class `org.testcontainers.kafka.KafkaContainer` và image Apache Kafka.

### 6.1. Một KafkaContainer, một topic test theo class

~~~java
@SpringBootTest
@Testcontainers
@Import(KafkaTopicTestConfig.class)
class OrderEventsKafkaIT {

    static final String RUN = UUID.randomUUID()
            .toString().replace("-", "");
    static final String TOPIC = "it.order.created." + RUN;
    static final String GROUP = "it.order.handler." + RUN;

    @Container
    static final KafkaContainer KAFKA =
            new KafkaContainer(
                DockerImageName.parse("apache/kafka:3.8.0"));

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                KAFKA::getBootstrapServers);
        registry.add("it.kafka.order-topic", () -> TOPIC);
        registry.add("it.kafka.group", () -> GROUP);
    }

    @Autowired KafkaTemplate<String, String> template;
    // Tests ở mục 7.
}
~~~

Cần imports Testcontainers/JUnit/Spring Kafka/UUID phù hợp với API đã chọn. `@Container` static lifecycle gắn với test class; nếu Spring context được cache qua classes khác sau khi container stop, context có thể giữ bootstrap address đã chết. Với suite lớn, dùng singleton container có lifetime đủ dài, Spring-managed lifecycle hoặc context riêng khi thích hợp.

### 6.2. Khai báo topic trước listener startup

~~~java
@TestConfiguration(proxyBeanMethods = false)
class KafkaTopicTestConfig {

    @Bean
    NewTopic orderTopic(
            @Value("${it.kafka.order-topic}") String name) {
        return TopicBuilder.name(name)
                .partitions(1)
                .replicas(1)
                .build();
    }
}
~~~

Ký hiệu `${...}` trong bản soạn được thay thành Spring property placeholder bắt đầu bằng ký tự dollar trong file sau khi lưu. Spring Kafka `KafkaAdmin` phải được bật và broker ready để khai báo topic khi context khởi tạo. Không dựa vào broker auto-create topic ngầm: nó có thể dùng partition count/retention khác kỳ vọng.

### 6.3. Listener cũng dùng property riêng

~~~java
@Component
public class OrderCreatedListener {

    private final OrderEventHandler handler;

    public OrderCreatedListener(OrderEventHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(
        topics = "${it.kafka.order-topic}",
        groupId = "${it.kafka.group}")
    public void onMessage(String payload) {
        handler.process(payload);
    }
}
~~~

Listener trong ví dụ là bean thật cần được component-scanned. Không được có một listener khác vẫn subscribe vào `orders.production` hoặc shared test topic theo cấu hình mặc định. Hãy kiểm tra startup logs/registered listener container IDs khi test full context.

### 6.4. Chờ listener ready rồi mới send

Một listener container khởi động không đồng nghĩa nó đã được assigned partition và xác định position. Khi test muốn group mới và `latest`, cần tránh gửi event trước thời điểm assignment. Có thể sử dụng `ContainerTestUtils.waitForAssignment` với `MessageListenerContainer` và expected partition count, hoặc một readiness probe phù hợp.

Nếu topic riêng mới tinh và group mới dùng earliest, rủi ro bỏ lỡ event do latest được giảm, nhưng readiness check vẫn giúp CI ổn định và làm rõ điều kiện test.

## 7. RabbitMQ topology phải có queue thuộc test

Kafka group khác RabbitMQ queue. Một exchange có thể route vào nhiều queues, nhưng **hai consumers trên cùng một queue** thường chia những deliveries chứ không nhận bản sao độc lập.

~~~mermaid
flowchart LR
    P[Producer] --> X[Exchange order.events]
    X -- created --> QA[Queue test A]
    X -- created --> QB[Queue test B]
    QA --> CA[Consumer A]
    QB --> CB[Consumer B]
    QA -- dead letter --> DLX[Dead letter exchange]
    DLX --> DLQ[DLQ test A]
~~~

Nếu test B phải độc lập với A, cho B một queue riêng (và routing/binding phù hợp). Nếu hai queues bind chung exchange/routing key, **mỗi queue có thể nhận message của A**; queue riêng tránh tranh consumption nhưng không tự tránh nhận traffic ngoài scenario. Với isolation hoàn toàn, dùng exchange/routing key riêng hoặc vhost riêng.

### 7.1. Ready, unacked, DLQ là những nơi khác nhau

| State | Ý nghĩa | Purge có loại bỏ? |
| --- | --- | --- |
| Ready | Message chờ consumer | Purge thường loại bỏ |
| Unacked | Message đã giao, chưa ACK | **Không** dọn chỉ bằng purge |
| Requeued | Delivery bị NACK/reject/connection close | Có thể trở lại ready |
| DLQ | Message bị dead-letter qua exchange | Queue chính không xóa DLQ |
| Retry/delay | Message đang chờ TTL/delay | Purge queue chính không chắc dọn |

Một queue có ready count 0 vẫn có thể có unacked hoặc delayed messages sẽ quay lại. Khi test shutdown listener, broker có thể requeue unacked messages, làm test kế tiếp nhận lại.

### 7.2. Exclusive, auto-delete, non-durable khác nhau

- Exclusive queue thường gắn với connection; phù hợp temporary reply queues, không thể được dùng tùy tiện giữa nhiều app connections.
- Auto-delete queue thường bị xóa sau khi consumer cuối rời đi theo broker semantics và điều kiện đã có consumer; không phải `@AfterEach` tự động.
- Non-durable queue không sống qua broker restart, nhưng vẫn sống giữa các test methods khi broker chưa restart.
- Durable queue giữ declaration sau restart; message durability còn phụ thuộc message properties/queue type.

Với queue sở hữu theo test, tự quản lifecycle và xác minh deletion thay vì kỳ vọng một flag giải quyết mọi cleanup.

## 8. Khi nào dùng virtual host RabbitMQ?

RabbitMQ vhost tách exchanges, queues, bindings và quyền truy cập theo namespace. Trong shared broker dùng cho nhiều suites, một vhost riêng theo run giúp tránh trùng tên ngay cả khi hai nhóm đều dùng queue `order.created`.

Nhưng:

- Tạo/xóa vhost cần management/admin credentials và permissions phù hợp.
- Xóa vhost sẽ phá **mọi** resources trong nó; chỉ được xóa vhost do test sở hữu.
- Spring connection factory phải trỏ tới đúng vhost trước khi listener startup.
- DLQ, retry queue, publisher confirms/returns và topology recovery phải được khai báo ở đúng vhost.
- Không dùng default vhost `/` rồi xóa toàn bộ topology nếu broker được chia sẻ.

Trong broker container riêng per test class, unique queue/exchange thường đủ; vhost riêng có thể là overhead không cần thiết.

## 9. Spring AMQP + RabbitMQ Testcontainers: queue thực sự do test sở hữu

Trong RabbitMQ, tạo unique queue là bước đầu; binding/exchange cũng phải được kiểm soát. Ví dụ dưới đây dùng một RabbitMQContainer cho test class và tên exchange/queue/routing key riêng.

### 9.1. Dependencies

Fragment Maven theo Spring Boot 3.x và Testcontainers:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>rabbitmq</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

Chọn versions thông qua dependency management tương thích. Testcontainers RabbitMQ có class `RabbitMQContainer`; APIs/artefact versions cần đối chiếu project thực.

### 9.2. DynamicPropertySource cho RabbitMQ

~~~java
@SpringBootTest
@Testcontainers
@Import(RabbitTopologyITConfig.class)
class OrderEventsRabbitIT {

    static final String RUN = UUID.randomUUID()
            .toString().replace("-", "");
    static final String EXCHANGE = "it.order.exchange." + RUN;
    static final String QUEUE = "it.order.queue." + RUN;
    static final String ROUTING = "it.order.created." + RUN;

    @Container
    static final RabbitMQContainer RABBIT =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:3.13-alpine"));

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add("spring.rabbitmq.username",
                RABBIT::getAdminUsername);
        registry.add("spring.rabbitmq.password",
                RABBIT::getAdminPassword);

        registry.add("it.rabbit.exchange", () -> EXCHANGE);
        registry.add("it.rabbit.queue", () -> QUEUE);
        registry.add("it.rabbit.routing", () -> ROUTING);
    }

    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired RabbitAdmin rabbitAdmin;
}
~~~

Với Testcontainers/version khác, tên methods lấy username/password hoặc hình thức cấu hình container có thể khác; phải dùng API thực của phiên bản. Ví dụ chọn credentials container test, **không** dùng secrets production.

### 9.3. Spring declarations: exchange, queue, binding

~~~java
@TestConfiguration(proxyBeanMethods = false)
class RabbitTopologyITConfig {

    @Bean
    DirectExchange orderExchange(
            @Value("${it.rabbit.exchange}") String name) {
        return new DirectExchange(name, false, false);
    }

    @Bean
    Queue orderQueue(
            @Value("${it.rabbit.queue}") String name) {
        return QueueBuilder.nonDurable(name).build();
    }

    @Bean
    Binding orderBinding(
            Queue orderQueue,
            DirectExchange orderExchange,
            @Value("${it.rabbit.routing}") String key) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange).with(key);
    }

    @Bean
    RabbitAdmin rabbitAdmin(ConnectionFactory factory) {
        return new RabbitAdmin(factory);
    }
}
~~~

Spring Boot có thể tự cấu hình RabbitAdmin/AmqpAdmin, nên **không định nghĩa bean trùng hoặc không tương thích** nếu context đã có một admin. Đoạn này minh họa các declarations, cần chỉnh theo auto-configuration thực của dự án. Auto-declare chỉ hoạt động khi admin/context được cấu hình đúng; kiểm tra readiness/binding trước publish.

### 9.4. Listener chỉ subscribe queue property của test

~~~java
@Component
public class OrderRabbitListener {

    private final OrderEventHandler handler;

    public OrderRabbitListener(OrderEventHandler handler) {
        this.handler = handler;
    }

    @RabbitListener(queues = "${it.rabbit.queue}")
    public void onMessage(String json) {
        handler.process(json);
    }
}
~~~

Cần bảo đảm listener factory/converter được cấu hình để nhận String/JSON như mong muốn. Nếu production có thêm listeners nằm ngoài scenario, chúng có thể cùng khởi động khi `@SpringBootTest` và gây network or message side effects. Test profile/configuration phải giới hạn đúng listener topology.

### 9.5. Gửi message vào exchange riêng

~~~java
String eventId = UUID.randomUUID().toString();
String payload = """
    {"eventId":"%s","orderId":"%s"}
    """.formatted(eventId, orderId);

rabbitTemplate.convertAndSend(
    EXCHANGE,
    ROUTING,
    payload);
~~~

`RabbitTemplate.convertAndSend` không tự bảo đảm message đã được route đến queue hoặc handler đã ACK. Với RabbitMQ, muốn chứng minh publish-to-queue, bật publisher confirms/returns/mandatory khi phù hợp, kiểm tra bindings và business outcome. Test không được gọi `purge` ngay sau `convertAndSend` rồi tuyên bố handler đã xử lý.

## 10. Kafka listener business transaction và idempotency

Mục đích của isolation không chỉ tránh các messages cũ; nó còn giúp nhìn thấy duplicate delivery đúng bản chất. Kafka thường cung cấp at-least-once behavior ở đường processing có database side effects: nếu DB commit nhưng offset chưa commit, event có thể bị đọc lại.

### 10.1. SQL schema cho một consumer xử lý event

~~~sql
CREATE TABLE processed_order_events (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_projection (
    order_id UUID PRIMARY KEY,
    last_event_id UUID NOT NULL,
    state VARCHAR(30) NOT NULL
);
~~~

`processed_order_events.event_id` là idempotency ledger. Trong hệ thống thật cần quyết định scope eventId (ví dụ toàn domain hay per producer/tenant), retention và lifecycle ledger. Không chọn eventId cố định cho mọi test.

### 10.2. Handler cập nhật ledger và projection trong một DB transaction

~~~java
@Service
public class OrderEventHandler {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderEventHandler(
            JdbcTemplate jdbc,
            ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public void process(String json) {
        OrderCreated event = readEvent(json);

        int inserted = jdbc.update("""
            INSERT INTO processed_order_events(event_id)
            VALUES (?)
            ON CONFLICT (event_id) DO NOTHING
            """, event.eventId());

        if (inserted == 0) {
            return; // Delivery lặp không tạo business effect mới.
        }

        jdbc.update("""
            INSERT INTO order_projection(
                order_id, last_event_id, state)
            VALUES (?, ?, 'CREATED')
            ON CONFLICT (order_id)
            DO UPDATE SET
                last_event_id = EXCLUDED.last_event_id,
                state = EXCLUDED.state
            """, event.orderId(), event.eventId());
    }

    private OrderCreated readEvent(String json) {
        try {
            return mapper.readValue(json, OrderCreated.class);
        } catch (JsonProcessingException ex) {
            throw new IllegalArgumentException(
                "Invalid OrderCreated JSON", ex);
        }
    }
}

public record OrderCreated(UUID eventId, UUID orderId) {}
~~~

Đây là ví dụ Java cần imports `JdbcTemplate`, `ObjectMapper`, `JsonProcessingException`, `@Transactional`, `UUID`. Với nghiệp vụ có event version, tenant và state transitions phức tạp, cần validate event schema, ordering và tenant context; đoạn code chỉ minh họa một idempotency ledger.

**Điểm giao dịch:** `@Transactional` trên handler chỉ có tác dụng khi listener gọi **bean được Spring proxy** xử lý. Không tự gọi `this.process(...)` trong cùng bean rồi tin rằng annotation luôn tạo DB transaction.

### 10.3. Vì sao idempotency ledger phải cùng transaction?

Phản mẫu:

~~~text
T1: INSERT processed_event COMMIT
T2: bắt đầu UPDATE business projection
T3: crash trước UPDATE
Replay: eventId đã tồn tại → skip → business effect bị mất
~~~

Đúng hơn, ledger insert và business update commit/rollback cùng PostgreSQL transaction. Nếu handler thất bại giữa chừng, transaction rollback cả ledger; event được retry sau đó có thể xử lý lại.

### 10.4. Commit offset sau DB commit không biến DB và Kafka thành XA

Trong flow thông thường:

~~~mermaid
sequenceDiagram
    participant K as Kafka
    participant L as Listener
    participant DB as PostgreSQL
    K-->>L: Poll event E1
    L->>DB: BEGIN + ledger INSERT + projection UPDATE
    DB-->>L: COMMIT
    L->>K: Offset commit / ACK theo container policy
    Note over L,K: Crash trước ACK → E1 có thể được giao lại
~~~

Spring Kafka có nhiều ack modes, transactions/error handlers và retry semantics tùy cấu hình. **Không đồng nhất** `@Transactional` của DB với Kafka transaction; phải xác minh cấu hình listener container thực. Idempotency giúp chịu duplicate delivery, không thay thế isolation giữa tests.

## 11. Integration test Kafka: quan sát processing qua PostgreSQL thật

Bổ sung PostgreSQL Testcontainer để quan sát side effect của consumer. Một Kafka test chỉ `verify(handler)` trên Mockito không chứng minh actual DB commit, serialization hay consumer retry.

### 11.1. Hạ tầng kép Kafka + PostgreSQL

Trong `OrderEventsKafkaIT` có thể thêm:

~~~java
@Container
static final PostgreSQLContainer<?> POSTGRES =
    new PostgreSQLContainer<>("postgres:16-alpine");

@DynamicPropertySource
static void databaseProps(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url",
            POSTGRES::getJdbcUrl);
    registry.add("spring.datasource.username",
            POSTGRES::getUsername);
    registry.add("spring.datasource.password",
            POSTGRES::getPassword);
}

@Autowired JdbcTemplate jdbc;
~~~

Spring hỗ trợ nhiều methods `@DynamicPropertySource` static trên một test class nếu cấu hình phù hợp. Cần migration tạo `processed_order_events`/`order_projection` và listener chỉ subscribe đúng topic test. Hai container phải sẵn sàng trước context; nếu Spring context cache reuse với container đã stop, test khác có thể bị connection refused.

### 11.2. Gửi message và chờ business condition

~~~java
@Test
void eventIsConsumedAndCommitted() throws Exception {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    String json = """
        {"eventId":"%s","orderId":"%s"}
        """.formatted(eventId, orderId);

    template.send(TOPIC, orderId.toString(), json)
            .get(10, TimeUnit.SECONDS);

    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(150))
        .untilAsserted(() -> {
            String state = jdbc.queryForObject("""
                SELECT state FROM order_projection
                WHERE order_id = ?
                """, String.class, orderId);
            assertThat(state).isEqualTo("CREATED");

            Integer ledgerCount = jdbc.queryForObject("""
                SELECT COUNT(*) FROM processed_order_events
                WHERE event_id = ?
                """, Integer.class, eventId);
            assertThat(ledgerCount).isEqualTo(1);
        });
}
~~~

Đoạn test giả định `OrderEventsKafkaIT` có `template`/`jdbc` và Awaitility/AssertJ imports, Kafka producer/consumer String serializers/deserializers, topic đã tạo và listener subscribed. Khi vừa gửi, `queryForObject` có thể ném `EmptyResultDataAccessException` trước khi listener insert; Awaitility `untilAsserted` có thể retry assertion/lỗi tùy cấu hình, nhưng nên kiểm tra loại exception để tránh che lỗi thực như schema missing. Một cách ổn định hơn là query `COUNT(*)` trước, rồi query state khi row tồn tại.

### 11.3. Không assert ngay sau producer ACK

~~~java
template.send(TOPIC, key, json).get(10, TimeUnit.SECONDS);
assertThat(jdbc.queryForObject(
        "SELECT COUNT(*) FROM order_projection WHERE order_id=?",
        Integer.class, orderId)).isEqualTo(1);
~~~

Đoạn này có race: producer completion không đồng nghĩa consumer đã commit PostgreSQL. Test có thể fail khi CI chậm dù ứng dụng đúng. Dùng bounded polling trên **outcome có ý nghĩa nghiệp vụ**, không dùng sleep cố định.

### 11.4. Test idempotency và replay

Gửi hai records cùng `eventId`:

~~~java
template.send(TOPIC, orderId.toString(), json)
        .get(10, TimeUnit.SECONDS);
template.send(TOPIC, orderId.toString(), json)
        .get(10, TimeUnit.SECONDS);
~~~

Sau khi chắc chắn cả hai deliveries đã được listener quan sát, ledger row count vẫn bằng 1 và projection không có hai business effects. **Chỉ assert count=1 ngay sau lần send thứ hai là chưa đủ**: có thể duplicate vẫn đang chờ xử lý. Cần test-specific attempt counter/completion probe, listener instrumentation hoặc xác minh consumer đã tiến qua cả hai records trước final assertion. Không dùng global listener invocation count nếu nhiều tests cùng topic.

### 11.5. Khi có Kafka DLT

Nếu listener dùng `DeadLetterPublishingRecoverer` hoặc retry-topic configuration, cần bảo đảm DLT/retry topics cũng được tách tên theo test. Spring Kafka `@RetryableTopic` có thể tạo retry/DLT destinations theo naming strategy; đừng giả định chỉ một topic chính phải unique.

Test poison message cần kiểm tra:

1. Message thất bại và retry theo đúng max attempts/backoff.
2. Message xuất hiện trong **DLT được sở hữu** sau khi exhausted.
3. Main topic consumer không bị kẹt vô hạn.
4. Không có record lỗi từ test cũ xuất hiện trong DLT mới.
5. Cleanup cả main/retry/DLT topics theo owner, khi broker được share.

## 12. Integration test RabbitMQ: từ queue đến DB outcome

RabbitMQ listener với default ack mode thường ACK khi method xử lý thành công, tùy Spring AMQP container configuration. Nếu method throws, error handler/requeue/DLX behavior thay đổi theo `defaultRequeueRejected`, retry advice, manual vs AUTO ack và message converter.

### 12.1. Publish rồi chờ DB effect

~~~java
@Test
void rabbitMessageIsProcessed() {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    String json = """
        {"eventId":"%s","orderId":"%s"}
        """.formatted(eventId, orderId);

    rabbitTemplate.convertAndSend(
        EXCHANGE, ROUTING, json);

    await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            Integer count = jdbc.queryForObject("""
                SELECT COUNT(*) FROM processed_order_events
                WHERE event_id=?
                """, Integer.class, eventId);
            assertThat(count).isEqualTo(1);
        });
}
~~~

Đây là ví dụ nếu `OrderEventsRabbitIT` đồng thời được cấu hình PostgreSQL Testcontainers, `JdbcTemplate`/migrations và handler thực của mục 10. Nếu chỉ có RabbitMQ container, thay probe DB bằng test-owned application state/probe thích hợp, nhưng không tuyên bố đã kiểm chứng DB transaction.

### 12.2. Queue ready=0 không đồng nghĩa processing thành công

Một consumer đã nhận message làm ready count giảm, nhưng message có thể đang unacked hoặc handler bị treo. Test nên dùng business outcome/ack evidence theo scenario. RabbitMQ Management API có thể phân biệt ready/unacked counts; passive queue declaration thường chỉ cung cấp message count cho ready state, không đủ để chứng minh không còn in-flight messages.

### 12.3. Publisher confirms và unroutable messages

Nếu exchange không có binding phù hợp, `convertAndSend` có thể vẫn hoàn thành phía publisher nhưng message không tới queue kỳ vọng. Muốn bảo vệ routing, cấu hình publisher confirms/returns với mandatory flag hoặc assert queue/handler outcome. Không dùng một empty queue rồi kết luận message đã được ACK; có thể message chưa từng route tới queue.

## 13. Dọn Kafka đúng nghĩa

Có ba hướng tùy ownership.

### 13.1. Broker disposable: teardown container là cleanup cuối

Nếu KafkaContainer chỉ thuộc một class và mọi test trong class dùng đúng topic/group riêng, dừng container sau class sẽ loại toàn bộ Kafka data trong container disposable. Đây là cách đơn giản khi không có broker reuse/shared CI.

Tuy nhiên trước khi container stop vẫn cần:

- Đợi xử lý events cần assert.
- Dừng listeners/producers đúng lifecycle.
- Dọn DB/Redis fixture của test (nếu các dependencies khác sống lâu hơn).
- Không để async tasks còn chạy và cố reconnect tới container đã stop.

### 13.2. Broker shared: delete duy nhất owned topic

Quy trình:

~~~text
1. Ngừng publishers và background schedulers thuộc test.
2. Đợi in-flight processing/offset commit/DB effects theo contract.
3. Stop owned Kafka listener containers.
4. Close test-owned producers/consumers.
5. Delete owned main topic, retry topics và DLT theo đúng names.
6. Đợi delete operation và metadata disappearance với deadline.
7. Cleanup các owned consumer groups nếu thật sự cần và APIs cho phép.
8. Không đụng tới shared topics/groups.
~~~

Với AdminClient:

~~~java
try (AdminClient admin = AdminClient.create(adminProperties)) {
    admin.deleteTopics(List.of(ownedTopic, ownedDlt))
            .all().get(20, TimeUnit.SECONDS);
}
~~~

Đây là fragment với `adminProperties`, `ownedTopic`, `ownedDlt` được xác lập từ test scope. Xác minh topics thật sự do test sở hữu và tồn tại; nếu broker policy không cho delete, failure phải hiển thị rõ. Xóa topic là operation async về metadata/replica cleanup, cần kiểm tra topic không còn qua `listTopics`/`describeTopics` trong bounded polling khi tái sử dụng names. Không gọi delete trên topic production/shared chỉ vì trùng prefix mơ hồ.

### 13.3. Retention không phải immediate cleanup

Đặt retention nhỏ có thể tự loại records sau một khoảng thời gian, nhưng Kafka log retention/compaction là tiến trình bất đồng bộ và không xóa đúng giữa hai `@Test` methods. Không tạo test phụ thuộc “sleep N giây để Kafka tự dọn”.

### 13.4. Không xóa group của service thật

`deleteConsumerGroups` và `alterConsumerGroupOffsets` có thể làm service khác replay hoặc bỏ qua records. Chỉ dùng cho group được cấp cho test; yêu cầu group inactive/permissions tùy API. Trong nhiều trường hợp chỉ cần unique group và để broker retention dọn metadata; không cần xóa ngay.

## 14. Dọn RabbitMQ đúng nghĩa

### 14.1. Vì sao purge queue có thể chưa đủ?

~~~text
Q có 1 message ready, 1 message unacked.
Test gọi purge(Q) → ready message bị xóa.
Consumer channel đóng → unacked message bị requeue.
Q lại có message sẵn sàng sau purge.
~~~

Purge chỉ xử lý messages đang ready theo semantics; nó không ngăn producer khác gửi thêm, không cancel ongoing deliveries và không dọn DLQ/retry queue khác. Trước khi purge/delete cần dừng **producer và consumer do test sở hữu**, chờ in-flight work dừng/settle.

### 14.2. Xóa owned queue/exchange sau khi consumer dừng

Ví dụ dùng Spring RabbitAdmin:

~~~java
listenerContainer.stop(); // Owned listener only.

rabbitAdmin.purgeQueue(ownedQueue, false);
rabbitAdmin.deleteQueue(ownedQueue);
rabbitAdmin.deleteExchange(ownedExchange);
~~~

Đây là fragment: `listenerContainer` phải là đúng listener thuộc test và `ownedQueue`/`ownedExchange` do test tạo. `purgeQueue(name,false)` có overload/behavior theo Spring AMQP version; nếu delete queue ngay sau đó thì purge có thể là dư thừa. Nếu có DLQ, retry queues, DLX riêng, cleanup những resources đó theo thứ tự phù hợp và không xóa shared DLX của test khác.

RabbitMQ queue delete thường loại cả messages trong queue và bindings tới queue đó. Cần xác minh topology đã biến mất nếu suite reuse cùng tên, nhất là với automatic declarations/recovery có thể tạo lại queue.

### 14.3. Auto-delete không phải contract của @AfterEach

Queue auto-delete có thể tự xóa khi consumer cuối rời đi, nhưng cơ chế này phụ thuộc việc queue từng có consumer, connection state và broker semantics. Nó không bảo đảm queue biến mất đúng thời điểm test method kết thúc, và không dọn độc lập DLQ/exchange. Với kiểm thử isolation, dùng unique resource + explicit lifecycle mà test kiểm soát.

### 14.4. Delete vhost chỉ khi vhost thuộc test

Nếu mỗi run tạo vhost riêng và toàn bộ clients/queues/exchanges nằm trong vhost đó, xóa vhost có thể là cleanup namespace hiệu quả. Nhưng đừng xóa default/shared vhost hoặc vhost có resources không thuộc suite. Kiểm quyền admin và disable auto-recovery connection trước khi delete, tránh clients tự tạo lại topology khi cleanup.

## 15. Completion signal: producer ack, consumer ack và DB commit

Một bài messaging integration test cần phân biệt năm mốc:

~~~mermaid
sequenceDiagram
    participant T as JUnit Test
    participant B as Broker
    participant L as Listener
    participant D as Database
    T->>B: Publish event E
    B-->>T: Producer ack / confirm
    B-->>L: Deliver E
    L->>D: BEGIN / business write
    D-->>L: COMMIT
    L-->>B: Offset commit / ACK
    T->>D: Query committed outcome E
    D-->>T: Expected state
~~~

**Mốc nào chứng minh điều gì?**

| Mốc | Bằng chứng | Chưa chứng minh |
| --- | --- | --- |
| Producer send returned | Client API đã enqueue thao tác | Broker nhận event |
| Kafka send future/producer ack | Broker accepted record theo acks policy | Consumer đã xử lý |
| Rabbit publisher confirm | Broker nhận publish theo confirm semantics | Có queue phù hợp/consumer ACK |
| Listener invoked | Handler đã nhận delivery | Database commit hoặc success |
| DB row committed | Side effect database thành công | Broker offset/ACK đã commit |
| Kafka offset commit / Rabbit ACK | Reader báo đã hoàn tất delivery theo policy | Downstream HTTP/kho dữ liệu khác đã hội tụ |
| Business outcome + idempotency | Điều kiện nghiệp vụ của test được đáp ứng | Toàn bộ log/queue vĩnh viễn sạch |

Với Kafka at-least-once hay RabbitMQ redelivery, **message processing thành công** thường còn phải bảo vệ duplicate. Tests không nên giả định exactly-once trên cả broker và PostgreSQL khi chưa có protocol/transaction design hỗ trợ.

### 15.1. Đừng dùng sleep làm readiness

~~~java
Thread.sleep(2000);
assertThat(jdbc.queryForObject(...)).isEqualTo(...);
~~~

Độ trễ broker, consumer group assignment, CI load và DB pool khác nhau. Dùng readiness check khi bắt đầu và bounded polling theo business outcome sau publish.

### 15.2. Polling cũng cần là read-only

Nếu assertion polling vô tình consume messages trực tiếp từ cùng queue/group với service listener, test **cướp messages của consumer đang kiểm tra**, khiến test pass/fail sai. Probe database state, test-owned metrics hoặc một observer có group/queue riêng. Với Kafka observer group mới, cần hiểu nó có thể đọc toàn topic; với RabbitMQ observer cần queue riêng hoặc management API, không dùng `basicGet` trên queue của service chỉ để “nhìn”.

## 16. Message identity và fixture là lớp isolation thứ hai

Ngay cả khi topic/queue riêng, mỗi test nên dùng:

~~~java
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
String correlationId = "it-" + UUID.randomUUID();
~~~

`eventId` phục vụ idempotency; `orderId` dùng query business state; `correlationId` dùng logs/traces và assertions của scenario. Nếu có tenant, thêm tenant ID test-owned và bảo vệ chống cross-tenant messages ở handler.

Một fixture hữu ích:

~~~text
Test CreateOrderEvent:
  owned Kafka topic: it.order.created.<classRun>
  owned consumer group: it.order.handler.<classRun>
  eventId: E-a
  orderId: O-a
  expected DB projection: O-a CREATED
  expected outbox: none

Test DuplicateOrderEvent:
  same class topic and group
  eventId: E-b, sent twice
  orderId: O-b
  expected ledger: 1 row E-b
  expected projection: 1 row O-b
~~~

Cleanup theo IDs, không theo tất cả rows:

~~~sql
DELETE FROM order_projection
WHERE order_id = :ownedOrderId;

DELETE FROM processed_order_events
WHERE event_id = :ownedEventId;
~~~

Nếu handler còn xử lý/đang retry sau cleanup, nó có thể ghi lại row đã xóa. Vì vậy, **đợi in-flight processing hoàn tất trước khi cleanup**, hoặc cô lập môi trường disposable với listener đã stop và kiểm soát ownership.

## 17. Spring TestContext cache và lifecycle broker

Một lỗi CI điển hình:

~~~text
Class A:
  @Container KafkaContainer start ở port P
  Spring context tạo Kafka consumers/producers trỏ P
  Class A kết thúc → container stop

Class B:
  Spring TestContext cache hit (reuses context cũ)
  Kafka listeners vẫn trỏ port P đã stop
  Connection refused, retry mãi
~~~

Khi dùng `@DynamicPropertySource`, giá trị liên quan static containers và context cache có thể cần được phân biệt giữa classes. Các chiến lược:

1. Container được quản lý bởi Spring/application test context với lifetime phù hợp.
2. Singleton broker container cho một tập contexts dùng chung, được shutdown sau tất cả.
3. Test class/context riêng dùng `@DirtiesContext` có chủ đích nếu container dừng sau class.
4. Tránh chạy hai contexts dùng cùng topic/group khi không cố tình kiểm tra competition.

Không dùng `@DirtiesContext` như biện pháp dọn message hoặc fixture; nó chỉ ảnh hưởng cache của Spring context.

### 17.1. Listener auto-start

`@KafkaListener` và `@RabbitListener` có thể tự start khi Spring context refresh. Với tests cần cấu hình topic/queue trước, đảm bảo Spring properties, admin declarations và broker readiness có mặt trước listener startup.

Nếu test muốn chủ động start listeners:

~~~text
Set listener autoStartup=false theo test profile.
Start broker and declare topology.
Start selected listener container.
Wait assignment/subscription readiness.
Publish owned event.
Wait business outcome.
Stop selected listener container.
~~~

Đây là pattern chung; config và APIs cụ thể khác nhau giữa Kafka/Rabbit. **Đừng dừng toàn bộ RabbitListenerEndpointRegistry hoặc KafkaListenerEndpointRegistry** nếu context đang chia sẻ với tests chạy song song, trừ khi lifecycle owner thật sự là cả class/suite.

## 18. Dead-letter, retry và poison messages cần destination riêng

Một test negative thường chủ động phát event sai schema, thiếu field, hoặc gây DB constraint failure. Nếu không cô lập retry/DLT, message lỗi có thể:

- Liên tục được redeliver và làm chậm mọi tests.
- Chuyển vào DLQ dùng chung, khiến test khác thấy bất ngờ.
- Quay về main queue sau retry delay đúng lúc test khác chạy.
- Gây poison partition/rebalance khiến listener không tiến.
- Được consumer của deployment khác xử lý nếu topic/queue tên chung.

### 18.1. Kafka retry topics và DLT

Spring Kafka retry/dlt naming có thể được cấu hình từ topic chính, suffix, number of attempts, delays và concurrency. Khi dùng unique main topic, vẫn cần xác nhận **tất cả retry/DLT topics phát sinh cũng unique**. Nếu ứng dụng dùng một DLT cố định `orders.dlt`, các bài test độc lập vẫn có thể rò qua DLT đó.

Test:

~~~text
Given:
  Main topic và DLT thuộc test, listener ready.
  Event E-invalid với eventId riêng.
When:
  Produce E-invalid.
Then:
  Listener retry đúng max attempts/backoff.
  Event được publish vào owned DLT.
  Main consumer không bị block vô hạn.
  DB không có business write sai.
Finally:
  Stop listener + DLT consumer, cleanup owned topics/DB.
~~~

Một test chỉ verify exception không chứng minh event đã tới DLT. Dùng DLT observer với group riêng và eventId filtering hoặc Spring Kafka test utility phù hợp, không tranh offsets của production handler group.

### 18.2. RabbitMQ retry/DLQ

Một queue có thể cấu hình dead-letter exchange và TTL:

~~~text
Main queue Q
  error → dead-letter exchange DLX
  route → retry queue QR
  TTL expires → route back to Q
  after final failure → DLQ
~~~

Cơ chế thực phụ thuộc RabbitMQ policies, TTL, delivery-limit của quorum queues, reject/requeue flags và application retry settings; **không suy luận** mọi NACK đều vào DLQ. Đặt tên `Q`, `QR`, `DLQ` và DLX theo cùng test run ID; khi cleanup, dừng publishers/consumers, dọn cả retry + DLQ, không chỉ main queue.

### 18.3. Không tái sử dụng poison messages giữa tests

Nếu test A đã tạo poison record để kiểm DLT, test B không nên dùng chung destination để kiểm happy path. Tách topic/queue/class hoặc clear scope có owner. Một test negative tốt tự chuẩn bị poison event, tự chứng minh handling và tự cleanup trạng thái mà nó tạo.

## 19. Kiểm tra message không bị nhận nhầm giữa hai test

### 19.1. Kafka: cách ly theo topic và group

~~~text
Test A:
  topic T-A, group G-A
  eventId E-A, order O-A
  expect projection O-A CREATED

Test B:
  topic T-B, group G-B
  eventId E-B, order O-B
  expect projection O-B CREATED

Negative assertions:
  Listener A không xử lý E-B.
  Listener B không xử lý E-A.
  Không có business side effects ngoài owned order IDs.
~~~

Nếu chỉ assert projection O-A tồn tại, test có thể pass dù listener A cũng xử lý nhầm E-B. Dùng test-owned attempts probe hoặc database event ledger theo eventId để phát hiện unexpected processing. Không dùng global listener count khi context có nhiều listeners.

### 19.2. Kafka group mới trên topic cũ

Một test có thể chủ động tạo một **topic riêng có E-old**, sau đó tạo group G-new với `auto.offset.reset=earliest` và nhận lại E-old. Đây là negative demonstration: **group mới không làm log rỗng**. Không thử trên topic của service thật; sau test xóa owned topic/broker container theo lifecycle.

### 19.3. RabbitMQ: queue riêng vẫn có thể nhận chung message

Nếu Q-A và Q-B bind cùng exchange X, cùng routing key `order.created`, một publish vào X có thể đi tới **cả hai queues**. Queue riêng tránh competing consumption nhưng không nhất thiết cách ly input. Nếu mục tiêu là độc lập, dùng exchange riêng, routing key unique hoặc vhost test-owned; nếu muốn test fan-out, assert có chủ đích rằng cả hai nhận bản sao.

## 20. Cleanup phải dừng producers/consumers trước khi xóa resources

Một quy trình dọn sai có thể tạo race mới:

~~~text
T1: Test A purge/delete queue.
T2: Outbox publisher còn chạy → publish E1.
T3: RabbitAdmin tự khai báo queue khi reconnect.
T4: Test B starts → nhận E1 tồn dư.
~~~

### 20.1. Trình tự teardown Kafka

1. Ngừng scheduler, outbox relays, test producers thuộc scenario.
2. Đợi các business outcomes và in-flight deliveries cần kiểm tra.
3. Dừng đúng owned Kafka listener containers.
4. Đóng test-owned producers/consumers, không để background retries.
5. Nếu broker dùng chung, xóa **đúng** owned main/retry/DLT topics.
6. Chờ topic deletion/metadata visibility với bounded deadline.
7. Cleanup DB/Redis fixtures theo eventId/orderId.
8. Đóng context/broker theo ownership.

Trong test cố ý tạo backlog, bước 2 có thể thay bằng điều kiện khác theo policy, không được đợi vô hạn. Lưu cả failure cause lẫn cleanup exception nếu teardown bị lỗi.

### 20.2. Trình tự teardown RabbitMQ

1. Ngừng publishers và dispatchers.
2. Đợi hoặc cancel in-flight work có timeout.
3. Stop owned listener containers/channels.
4. Quan sát ready/unacked state khi cần diagnostics.
5. Delete owned queue, retry queues, DLQ và bindings.
6. Delete owned exchanges/DLX hoặc toàn vhost **chỉ nếu vhost thuộc test**.
7. Cleanup DB/Redis và close connection/context theo lifecycle.

Một queue có unacked messages khi channel đóng có thể requeue trước khi delete. Không chạy `purge` khi consumer còn active rồi coi đó là hàng rào giữa hai tests.

### 20.3. Cleanup trong finally

~~~java
@Test
void ownedScenario() {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    try {
        publishOwnedEvent(eventId, orderId);
        awaitExpectedBusinessOutcome(eventId, orderId);
    } finally {
        stopOwnedBackgroundWork();
        cleanupOwnedData(eventId, orderId);
    }
}
~~~

Các methods là pseudocode cho contract của test. Nếu listener sống chung với tests chạy parallel, `stopOwnedBackgroundWork()` **không được** dừng global registry indiscriminately. Nếu cleanup DB trước khi listener stop, handler có thể tạo lại rows sau khi đã bị xóa.

## 21. Retention, TTL và expiration không phải lệnh cleanup

### 21.1. Kafka retention

`retention.ms`, `retention.bytes` và compaction giới hạn data tồn tại theo policy lưu trữ, nhưng việc dọn log diễn ra bất đồng bộ và phụ thuộc segments. Đặt `retention.ms=5000` rồi sleep 5 giây **không bảo đảm** topic rỗng để test kế tiếp chạy.

### 21.2. RabbitMQ message TTL và queue expiration

Message TTL có thể làm messages hết hạn, được dead-letter sang queue khác thay vì biến mất. Queue expiration liên quan lifecycle của queue theo điều kiện broker, không tự động tương đương `@AfterEach`. Test expiry cần queue thuộc test, TTL nhỏ có kiểm soát, deadline rõ và assert routing/DLQ theo topology.

### 21.3. Thời điểm dọn nằm trong test ownership

Nếu mỗi class có broker container disposable, container teardown là cleanup broker cuối cùng. Nếu broker share, delete owned topic/queue rõ ràng. **Không dựa vào retention/TTL như một biện pháp bảo đảm test isolation ngay giữa hai methods.**

## 22. Parallel execution: không tranh group/queue ngoài chủ đích

| Cấu hình | Mức an toàn khi parallel | Điểm chú ý |
| --- | --- | --- |
| Broker container riêng per class | Cao khi setup đúng | Docker resources/startup |
| Kafka broker chung, topic+group riêng per class | Khá cao | Admin cleanup và context lifecycle |
| RabbitMQ broker chung, vhost riêng | Khá cao | Permissions, delete đúng vhost |
| Topic Kafka chung, group chung | Thấp | Group rebalance và partition assignment |
| RabbitMQ queue chung với nhiều consumers | Thấp | Competing consumers |
| Topic/queue chung nhưng eventId khác | Có điều kiện | Consumers vẫn có thể nhận noise |
| Poison test dùng retry/DLT shared | Thấp | Retry loop/late delivery |
| Cùng class một listener, IDs per method | Có thể | Completion và no-side-effect assertions |

Kafka topic một partition chỉ được assigned tới một consumer trong cùng group tại một thời điểm. Nếu test B mong listener B nhận event trong khi listener A cùng group đang giữ partition, B có thể timeout dù broker hoạt động. Trong RabbitMQ, cùng queue có thể phân phối message cho bất kỳ consumer nào, không hứa mỗi consumer đều nhận bản sao.

Nếu topology không thể hỗ trợ parallel isolation, chạy tuần tự phần suite đó là lựa chọn thực dụng, nhưng vẫn phải có IDs/cleanup riêng.

## 23. Tenant, security và synthetic event payload

Message fixture không được chứa dữ liệu khách hàng thật hoặc secrets. Ví dụ:

~~~json
{
  "eventId": "8ef0583e-f138-47f3-83ba-2a50a42e1c5b",
  "tenantId": "f2b1b931-f654-49c1-882c-4a1181a9d0b0",
  "orderId": "ed3b857e-5f85-4b32-96a5-f4ecb5548782",
  "customerEmail": "customer@test.invalid",
  "eventType": "OrderCreated"
}
~~~

Handler dùng elevated service credentials vẫn phải bảo vệ tenant scope theo trusted source: một `tenantId` trong payload chưa chứng minh producer được phép thao tác trên tenant đó. Test cross-tenant misrouting trên DB bằng tenant IDs riêng. Không dùng production broker/credentials làm default; inject Testcontainers bootstrap URL/AMQP host trong test properties, thiếu cấu hình thì fail.

Nếu handler gọi HTTP, email hoặc payment provider sau broker delivery, broker isolation không tự chặn side effects đó. Dùng local HTTP stub/network egress deny theo test scope.

## 24. Chẩn đoán lỗi theo đúng broker state

| Triệu chứng | Nghi ngờ | Dữ liệu cần lấy |
| --- | --- | --- |
| Kafka nhận E-old | Group mới earliest + topic shared | Topic, partition, offset, group |
| Send success nhưng DB chưa đổi | Consumer chưa ready/commit | Assignment, listener logs, DB |
| Kafka event xử lý đôi | At-least-once replay, producer duplicate | Event ID, offset, DB ledger |
| Rabbit queue ready=0 nhưng test fail | Unacked hoặc message unroutable | Management counts, binding, DB |
| Rabbit purge xong E1 vẫn trở lại | In-flight unacked requeued | Channel/consumer lifecycle |
| Rabbit Q-A nhận message của B | Shared exchange/routing key | Exchange bindings |
| Poison message làm suite treo | Infinite retry/requeue loop | Retry/DLT/DLQ config |
| DLT chứa message từ test khác | Shared dead-letter destination | DLT name, eventId |
| Kafka topic delete chưa biến mất | Async deletion/metadata propagation | Admin future, topic metadata |
| Test riêng pass, full suite fail | Shared ID/topic/group/context | Resource ownership |
| Consumer kết nối port đã chết | TestContext reuse container stopped | Container/context lifetime |
| Queue delete rồi tự xuất hiện | Auto-declare/recovery còn active | RabbitAdmin/listener lifecycle |
| Offset reset của test tác động app khác | Shared consumer group | Group ownership and admin audit |
| Handler ghi DB hai lần | Missing idempotency/transaction split | Event ledger, DB commits |
| CI không kết thúc | Listener/executor chưa stop | Thread dump, in-flight operations |

### 24.1. Logging có correlation ID

Kafka:

~~~text
run=it-42 topic=it.orders.a1 partition=0 offset=12
group=it.handler.a1 eventId=E1 orderId=O1
phase=listener-received
phase=db-commit
phase=offset-commit-attempt
~~~

RabbitMQ:

~~~text
run=it-42 queue=it.orders.a1 deliveryTag=23
redelivered=true eventId=E1 orderId=O1
phase=listener-received
phase=ack
~~~

Không log raw credentials, customer email thật hoặc full payload nhạy cảm. Logs cần giúp xác định message nào, consumer nào, transaction nào và ACK/commit diễn ra khi nào.

## 25. Readiness và deadline trong CI

| Mốc | Điều kiện thực tế | Cách quan sát |
| --- | --- | --- |
| Broker ready | Kafka/RabbitMQ nhận connection | Testcontainers wait/health |
| Kafka topic ready | Topic có partitions hợp lệ | Admin create/describe result |
| Kafka consumer ready | Partitions assigned | ContainerTestUtils/registry probe |
| Rabbit queue ready | Queue/exchange/binding declared | RabbitAdmin/passive declare |
| DB ready | Migrations hoàn tất | Spring startup/schema checks |
| Handler complete | Business DB state committed | Awaitility with deadline |
| DLT ready | Failure message xuất hiện đúng destination | Test-owned observer |
| Teardown complete | Listeners stop, resources removed | Admin/registry checks |

Không dùng `Thread.sleep(3000)` thay cho assignment barrier. Với Kafka, chờ consumer assigned trước send trong những scenarios dựa vào `latest`. Với RabbitMQ, queue tồn tại không có nghĩa consumer đã xử lý hoặc ACK.

### 25.1. Polling không được cướp message

Nếu test dùng `basicGet` trên **cùng queue RabbitMQ** để thăm dò, nó có thể nhận message mà service listener cần xử lý. Nếu một Kafka observer dùng **cùng group ID**, nó có thể tranh partition với handler. Thay bằng database read-only probe, management metrics hoặc một observer độc lập được thiết kế rõ.

## 26. Ma trận tests tối thiểu

| Test | Cần hạ tầng | Bằng chứng |
| --- | --- | --- |
| Kafka happy path | Kafka + DB | Topic/group riêng; DB state theo ID |
| Kafka new-group earliest | Kafka | Old record có thể replay |
| Kafka listener readiness | Kafka | Không bỏ lỡ record do latest race |
| Kafka replay duplicate | Kafka + DB | Idempotency ledger 1 row |
| Kafka DLT | Kafka | Retry và DLT riêng |
| Kafka cleanup | Owned/shared test broker | Chỉ xóa owned topics |
| Rabbit happy path | Rabbit + DB | Queue/binding riêng; DB commit |
| Rabbit competing consumers | Rabbit | Cùng queue chia deliveries |
| Rabbit fan-out | Rabbit | Hai queues nhận đúng bản sao |
| Rabbit unacked requeue | Rabbit | Redelivery sau channel close |
| Rabbit purge behavior | Rabbit | Không coi unacked là đã mất |
| Rabbit DLQ | Rabbit | Poison message vào owned DLQ |
| Cross-test isolation | Broker + DB | Không nhận hoặc xử lý E-other |
| Parallel classes | Broker + contexts | Không tranh group/queue |
| Context cache reuse | Spring + Testcontainers | Không reconnect tới port đã stop |
| Async cleanup | Broker + app | No late events sau teardown |
| Tenant-scoped event | Broker + DB | Không ghi sai tenant |

Tách suite nhanh gồm happy path, duplicate, ownership, cleanup khỏi suite fault injection/restart/stress tốn chi phí. Không cần mọi test phải khởi động Kafka lẫn RabbitMQ: dùng đúng broker mà ứng dụng thực sự cần bảo vệ.

## 27. Phản mẫu cần tránh

- **Một topic/group Kafka cố định:** dễ tranh assignment và đọc backlog từ test khác. Dùng topic/group theo class.
- **Chỉ đổi group ID:** group mới dùng earliest vẫn thấy records cũ. Cần topic isolation hoặc controlled position.
- **Đặt latest rồi gửi trước listener ready:** có nguy cơ bỏ lỡ record. Chờ assignment trước produce.
- **Rabbit purge khi listener active:** unacked có thể requeue sau purge. Dừng/settle consumer trước.
- **Queue riêng nhưng exchange/routing shared ngoài ý muốn:** queues vẫn nhận cùng message. Scope cả binding.
- **DLT/DLQ shared:** poison event từ test trước vào bài mới. Scope retry/dead-letter topology.
- **Producer future complete được coi là DB commit:** sai boundary. Poll business outcome.
- **ID cố định:** ledger của test sau có thể coi event đã xử lý. Dùng UUID riêng.
- **Xóa mọi topic prefix `it.`:** có thể xóa tài nguyên worker khác. Ghi exact ownership registry.
- **Giả định DB rollback xóa broker message:** local transaction rollback không tự rollback Kafka/Rabbit publish. Cleanup từng hệ thống.
- **Dùng sleep thay readiness:** CI flaky. Dùng barrier/deadline.
- **Stop container nhưng reuse Spring context:** stale bootstrap/AMQP port. Đồng bộ lifecycles.
- **Assert queue empty bằng ready count:** không chứng minh không còn unacked/delayed. Kiểm business state.
- **Cleanup fixture trước khi dừng listener:** handler có thể tạo lại dữ liệu. Đảo đúng thứ tự.
- **Mockito-only listener test được gọi là integration test broker:** thiếu wire serialization, offsets/routing và ack. Dùng Testcontainers thật.

## 28. Bài tập thực hành

### Bài 1 — Group mới nhưng nhận E-old

Topic T có E-old. Test tạo group G-new với `auto.offset.reset=earliest` rồi gửi E-new.

**Câu hỏi:** vì sao G-new có thể nhận cả hai? **Gợi ý:** committed offsets mới không làm log rỗng.

### Bài 2 — `latest` làm mất event

Listener còn chưa assigned partition; test gửi E1 rồi mới đợi readiness.

**Câu hỏi:** vì sao E1 có thể bị bỏ qua? **Gợi ý:** initial latest position được xác lập sau send.

### Bài 3 — Rabbit purge rồi E1 xuất hiện lại

Consumer A giữ unacked E1, test purge Q, sau đó A đóng channel.

**Câu hỏi:** điều gì xảy ra? **Gợi ý:** broker requeue unacked.

### Bài 4 — Hai listeners, một Rabbit queue

Test mong consumer A và B đều nhận E1 từ queue Q.

**Câu hỏi:** thiết kế test nào đúng cho fan-out? **Gợi ý:** hai queues cùng binding có chủ đích.

### Bài 5 — Idempotency ledger commit sớm

Handler insert eventId và commit, business write sau đó fail.

**Câu hỏi:** replay có phục hồi được không? **Gợi ý:** ledger và write trong cùng transaction.

### Bài 6 — Kafka DLT dùng chung

Hai tests có main topics riêng nhưng chung `orders.dlt`.

**Câu hỏi:** lỗi isolation ở đâu? **Gợi ý:** scope cả retry/DLT, không chỉ main.

### Bài 7 — Rabbit queue riêng nhưng routing chung

Q-A và Q-B bind vào cùng exchange/routing key.

**Câu hỏi:** khi producer A gửi E-A, Q-B có nhận không? **Gợi ý:** broker routing không dựa trên “queue owner”.

### Bài 8 — Producer ack rồi teardown ngay

Test send future complete, lập tức xóa DB order và dừng broker.

**Câu hỏi:** listener có chắc đã xử lý? **Gợi ý:** producer ACK khác DB commit.

### Bài 9 — Spring context giữ port Kafka đã chết

Class A stop @Container, class B reuse context.

**Câu hỏi:** sửa lifecycle ra sao? **Gợi ý:** container sống ít nhất bằng context hoặc context riêng.

### Bài 10 — Parallel group Kafka

Hai tests cùng group trên topic một partition. Test B không nhận event.

**Câu hỏi:** vì sao? **Gợi ý:** group membership chia partition assignment.

### Bài 11 — Rabbit DLQ còn old poison

Test purge main queue nhưng DLQ còn message.

**Câu hỏi:** cleanup resource nào đã bị quên? **Gợi ý:** DLQ/retry queue cũng thuộc topology.

### Bài 12 — Retention như cleanup

Test đặt Kafka retention ngắn rồi sleep đến khi test kế tiếp chạy.

**Câu hỏi:** có bảo đảm topic trống không? **Gợi ý:** async log cleanup/segments.

### Bài 13 — Test chỉ assert own event

Listener xử lý E-own và E-other, DB row own vẫn đúng.

**Câu hỏi:** test phát hiện contamination thế nào? **Gợi ý:** instrumentation/event ledger/no-side-effect asserts.

### Bài 14 — Xóa toàn bộ topics bắt đầu `it.`

Cleanup script làm hỏng test đang chạy ở worker khác.

**Câu hỏi:** sửa ownership ra sao? **Gợi ý:** registry exact names theo run UUID.

## 29. Checklist cô lập message trước khi xác nhận test hoàn thành

- [ ] Biết rõ đang test Kafka log hay RabbitMQ queue.
- [ ] Đã ghi lại owner của broker, main topic/queue, consumer group và retry/DLT/DLQ.
- [ ] Không dùng production/staging broker mặc định hoặc credential thật.
- [ ] Kafka topic+group có namespace riêng khi cần tránh contamination.
- [ ] Không coi new group là clean topic; không coi offset commit là xóa record.
- [ ] Hiểu `auto.offset.reset` và chờ assignment/position trước send.
- [ ] Không giả định total order khi topic có nhiều partitions.
- [ ] Không reset/delete offsets của group không thuộc test.
- [ ] RabbitMQ exchange/queue/bindings được scope đúng, không chỉ khác queue name.
- [ ] Hiểu ready, unacked, requeued và DLQ khác nhau.
- [ ] Không coi purge là dọn in-flight messages.
- [ ] Nếu dùng auto-delete/exclusive, test đúng lifecycle của broker.
- [ ] Retry topics/queues và DLT/DLQ có namespace test-owned.
- [ ] Producer acknowledgment và consumer business commit được xác minh riêng.
- [ ] Bounded polling chờ DB/business outcome, không dùng sleep tùy tiện.
- [ ] Polling không tranh queue/group với consumer đang được test.
- [ ] eventId/orderId/correlationId riêng cho từng scenario, không dùng mutable ID cố định.
- [ ] Handler idempotent với duplicate delivery, ledger cùng DB transaction khi cần.
- [ ] Khi có Kafka offset/requeue race, tests mô phỏng với semantics chính xác.
- [ ] Cleanup dừng owned publishers/consumers trước khi xóa resources.
- [ ] Không xóa shared topic/queue/vhost của tests khác.
- [ ] Metadata/deletion được kiểm tra trong deadline khi reuse destination names.
- [ ] Spring TestContext cache không giữ broker client trỏ port đã stop.
- [ ] Parallel tests không tranh group/queue ngoài chủ đích.
- [ ] Async handlers dừng hẳn trước khi cleanup DB fixture.
- [ ] Event tenant context được xác minh, không xử lý cross-tenant vô ý.
- [ ] Broker logs có topic/group/offset hoặc queue/delivery tag và eventId.
- [ ] Không có unbounded retry/requeue loops gây treo CI.
- [ ] Maven/Gradle test discovery thật sự chạy các `*IT` tests theo cấu hình.
- [ ] Chỉ tuyên bố những điều test quan sát được, không suy đoán broker sạch từ một flag.

## 30. Kết luận

**Cô lập topic, queue và dọn message giữa các integration tests là quản lý state trên toàn đường đi, không phải chỉ gọi một lệnh purge hoặc đổi group ID.** Kafka giữ records trên log theo topic-partition và checkpoints của từng consumer group; RabbitMQ giữ deliveries trong queue với các trạng thái ready/unacked/requeued và retry/DLQ. Một test không tự cô lập những tầng đó có thể nhận nhầm event, xử lý lại dữ liệu cũ hoặc làm hỏng bài test khác.

Chiến lược thực hành là **broker hoặc namespace riêng → listener readiness → eventId/correlationId và fixture riêng → business outcome assertion có deadline → dừng producers/consumers → cleanup chính xác owned destinations**. Khi có duplicate/replay, kiểm idempotency trên PostgreSQL thật; khi có poison message, scope cả dead-letter/retry topology; khi chạy song song, tránh chia sẻ group/queue và global admin cleanup ngoài chủ đích.

Với JUnit, Spring Kafka/Spring AMQP, Spring TestContext, Testcontainers và dữ liệu thử nghiệm độc lập, có thể kiểm chứng API–service–broker–database một cách đáng tin trong CI. **Không nhận nhầm, không xử lý dư, không xóa nhầm và không để lại tác động nền** là những tiêu chí cốt lõi của bộ messaging integration tests ổn định.
