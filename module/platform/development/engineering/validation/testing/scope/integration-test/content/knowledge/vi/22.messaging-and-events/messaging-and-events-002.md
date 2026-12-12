# Khởi tạo topic, queue, subscription và consumer group

## 1. Vì sao integration test phải khởi tạo đúng tài nguyên messaging?

Một nền tảng học tập có thể phát sự kiện **EnrollmentCreated** sau khi học viên ghi danh. Dịch vụ cấp quyền học tập nhận sự kiện, dịch vụ phân tích nhận bản sao để cập nhật báo cáo, còn dịch vụ thông báo gửi email. Các thành phần giao tiếp qua broker thay vì gọi trực tiếp nhau.

Một bài integration test có thể xanh dù messaging chưa được kiểm tra:

- Producer gửi vào topic/queue hardcode từ môi trường developer; CI không có resource đó.
- Consumer nghe nhầm topic hoặc queue, nhưng test gọi trực tiếp method handler nên vẫn pass.
- Hai consumer dùng cùng Kafka group ID, khiến test này nhận message của test khác hoặc chỉ một instance nhận record.
- Kafka tự động tạo topic với một partition mặc định; production cần nhiều partition và retention khác.
- RabbitMQ exchange tồn tại nhưng thiếu binding tới queue, nên message bị route sai hoặc mất.
- Test gửi message rồi assert ngay, trong khi consumer chưa subscribe hoặc chưa commit offset/ack.
- Một test để lại topic, queue, consumer group offset hoặc DLQ khiến lần chạy sau nhận dữ liệu cũ.

**Khởi tạo topic, queue, subscription và consumer group là một phần của thiết kế test**, không chỉ là bước cài đặt broker. Tài nguyên phải được tạo trước khi producer/consumer sử dụng, cấu hình đúng contract, cô lập theo test và được quản lý cùng vòng đời container/application context.

Bài học thuộc chương **Messaging và sự kiện** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module hướng dẫn kiểm thử tích hợp tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt topic, partition, queue, exchange, binding, subscription và consumer group theo từng broker.
2. Xác định tài nguyên nào phải khai báo trước, tài nguyên nào được tạo khi consumer đăng ký.
3. Khởi tạo Kafka topic/partition và consumer group phù hợp trong integration test.
4. Khởi tạo RabbitMQ exchange, queue, binding, DLQ và consumer bằng Spring AMQP.
5. Dùng Testcontainers và Spring TestContext để cung cấp broker endpoint động.
6. Kiểm tra producer/consumer thật qua broker, không gọi trực tiếp handler để thay thế messaging.
7. Cô lập topic, queue, group ID, offset, message ID và fixture giữa các test song song.
8. Phân tích ack, commit offset, retry, duplicate delivery, ordering và dead-letter.
9. Xác minh database side effect chỉ sau khi consumer đã xử lý message.
10. Tổ chức test messaging có readiness, timeout và cleanup rõ ràng trong CI.

## 2. Từ vựng messaging không giống nhau giữa các broker

Các thuật ngữ “topic”, “queue”, “subscription” và “consumer group” thường bị dùng lẫn. Chúng mô tả những phần khác nhau của broker và client.

| Khái niệm | Kafka | RabbitMQ | Ý nghĩa tổng quát |
| --- | --- | --- | --- |
| **Topic** | Resource lưu log record theo partition | Exchange kiểu topic là nơi nhận và route message theo routing key | Tên luồng/điểm nhận message; không đồng nhất giữa hai broker |
| **Partition** | Phân đoạn log có thứ tự riêng, offset riêng | Không có đối tượng tương đương trực tiếp trong queue classic thông thường | Đơn vị song song và ordering trong Kafka |
| **Queue** | Không có queue resource như RabbitMQ; consumer đọc log theo offset | Buffer message được route vào queue | Nơi message chờ consumer trong mô hình queue |
| **Exchange** | Không có exchange resource tương đương | Nhận message và route qua binding | Điểm định tuyến message của RabbitMQ |
| **Binding** | Không phải resource route exchange/queue kiểu RabbitMQ | Quy tắc nối exchange với queue bằng routing key/arguments | Quy tắc định tuyến |
| **Subscription** | Consumer gọi subscribe(topics) hoặc pattern; subscription thường là trạng thái client | Consumer đăng ký nhận từ queue; durable topic subscription có semantics riêng ở protocol khác | Ý định/đăng ký nhận message |
| **Consumer group** | Nhóm consumer chia partition và chia sẻ offset theo group ID | Không phải khái niệm cùng nghĩa; nhiều consumer cùng queue cạnh tranh message | Danh tính/đơn vị phối hợp tiêu thụ |
| **Offset/ack** | Consumer position/committed offset theo partition và group | Broker delivery tag + ack/nack/reject theo channel | Xác nhận tiến độ tiêu thụ |

**Đặc biệt:** Kafka topic không phải RabbitMQ topic exchange. Kafka consumer group không phải một RabbitMQ queue. Trong Kafka, mỗi consumer group có thể đọc độc lập cùng một topic; các consumer trong cùng group chia partition. Trong RabbitMQ, nhiều consumer cùng queue thường cạnh tranh message từ queue đó.

### Hình dung hai mô hình

```mermaid
flowchart LR
    subgraph Kafka
        KP["Producer"] --> KT["Topic"]
        KT --> P0["Partition 0"]
        KT --> P1["Partition 1"]
        P0 --> G1A["Consumer A<br/>Group G1"]
        P1 --> G1B["Consumer B<br/>Group G1"]
        P0 --> G2["Consumer<br/>Group G2"]
        P1 --> G2
    end
    subgraph RabbitMQ
        RP["Producer"] --> EX["Exchange"]
        EX -->|binding key| Q1["Queue A"]
        EX -->|binding key| Q2["Queue B"]
        Q1 --> RC1["Consumer A"]
        Q1 --> RC2["Consumer B<br/>competing"]
        Q2 --> RC3["Consumer C"]
    end
```

Sơ đồ nhấn mạnh cách phân phối khác nhau: Kafka group chia partition; hai group độc lập đều có thể đọc cùng topic. RabbitMQ exchange route message tới queue theo binding; consumer cùng queue thường cạnh tranh message.

## 3. Xác định tài nguyên cần tạo trước khi test

Trước khi viết code, lập danh sách tài nguyên theo broker và chủ sở hữu.

### Kafka

- Broker/container và listener endpoint.
- Topic với partition count, replication factor và topic configs phù hợp.
- Producer serializer, key serializer, acks và delivery settings.
- Consumer group.id, subscription topics/pattern, deserializer và offset reset policy.
- Offset/commit semantics và listener concurrency.
- Retry topic/DLT hoặc error handler nếu ứng dụng dùng.
- Message key, event ID, schema/version và correlation ID.

### RabbitMQ

- Broker/container và credentials/vhost.
- Exchange type (direct, topic, fanout, headers) và durability.
- Queue type/durability/exclusive/auto-delete/arguments.
- Binding từ exchange tới queue với routing key.
- Consumer registration, ack mode, prefetch và concurrency.
- Dead-letter exchange/queue, TTL và retry topology nếu có.
- Message properties: content type, delivery mode, message ID, correlation ID.

### Checklist resource ownership

| Câu hỏi | Lý do |
| --- | --- |
| Resource do ứng dụng hay test tạo? | Tránh test khai báo trùng hoặc phá config production |
| Ai xóa resource? | Container teardown, admin API hay test cleanup |
| Tên có unique theo test không? | Tránh collision và message rác từ lần chạy trước |
| Consumer đã sẵn sàng trước khi publish chưa? | Tránh mất message do chưa subscribe |
| Có chạy song song không? | Quyết định resource namespace và group ID |
| Offset/ack được quản lý thế nào? | Xác định khi nào test được phép assert side effect |
| Retry/DLQ nằm trong scope không? | Cần kiểm tra cả topology và trạng thái cuối |

Không nhất thiết tạo tất cả tài nguyên trong mỗi test method. Có thể tạo một lần theo class/container nếu nhiều test dùng chung, miễn là **ownership, isolation và lifecycle** được xác định.

## 4. Kafka: topic, partition và consumer group

Kafka lưu record trong topic. Topic có một hoặc nhiều partition; mỗi partition là log có thứ tự riêng. Record có offset tăng theo partition. Consumer group dùng group ID để điều phối assignment và lưu committed offsets.

### 4.1. Topic và partition

| Thuộc tính | Tác động | Điều test nên kiểm tra |
| --- | --- | --- |
| Topic name | Namespace luồng sự kiện | Producer/consumer dùng cùng tên |
| Partition count | Song song và ordering theo partition | Key được route đúng partition; concurrency phù hợp |
| Replication factor | Khả năng chịu lỗi trong cluster | Không cấu hình RF lớn hơn broker count trong single-broker test |
| cleanup.policy | Retention theo time/size hoặc compaction | Event replay có còn dữ liệu theo contract |
| retention.ms/retention.bytes | Thời gian/dung lượng lưu log | Cursor cũ, replay và dữ liệu test |
| min.insync.replicas | Điều kiện ghi khi producer yêu cầu | Cấu hình tương thích với cluster test |
| auto.create.topics.enable | Có tự tạo topic khi client truy cập không | Không dựa vào implicit creation để che lỗi provisioning |

**Ordering chỉ được đảm bảo trong một partition**, không phải toàn topic khi có nhiều partition. Nếu nghiệp vụ yêu cầu các event của cùng enrollment/job có thứ tự, producer thường dùng business key ổn định để chúng vào cùng partition.

### 4.2. Consumer group không phải topic resource cần tạo trước

Kafka consumer group được nhận diện bằng group.id. Broker theo dõi group khi consumer tham gia và/hoặc commit offset. Trong bài test, thường cần:

1. Tạo topic/partition trước khi consumer hoạt động.
2. Cấu hình group.id duy nhất hoặc được kiểm soát theo test.
3. Cấu hình auto.offset.reset rõ ràng nếu group chưa có offset.
4. Khởi động consumer và chờ assignment/readiness.
5. Publish record.
6. Chờ listener xử lý và commit offset/ack theo semantics.

Không cần tạo “consumer group object” bằng AdminClient như cách tạo topic. Có thể query group/offset qua Admin API sau khi consumer đã tham gia. Nếu consumer group tồn tại từ lần test trước, committed offsets có thể khiến test không đọc record cũ; vì vậy group ID cô lập rất quan trọng.

### 4.3. Subscription là hành động của consumer

Kafka consumer đăng ký topic bằng subscribe(...) hoặc regex pattern. Spring Kafka thường làm điều này từ @KafkaListener(topics=...)/container configuration. Subscription không giống RabbitMQ binding resource. Consumer cần được start và partition assignment hoàn tất trước khi test phát message nếu không muốn dựa vào timing ngẫu nhiên.

## 5. RabbitMQ: exchange, queue, binding và consumer

RabbitMQ thường cần topology gồm exchange, queue và binding:

1. Producer publish message tới exchange.
2. Exchange xét type và routing key.
3. Binding quyết định queue nào nhận message.
4. Queue giữ message cho đến khi consumer nhận và ack, hoặc message bị dead-letter/expire theo policy.

### 5.1. Các exchange type

| Type | Routing behavior | Ví dụ |
| --- | --- | --- |
| direct | Routing key phải khớp binding key | enrollment.created |
| topic | Pattern * / # khớp routing key theo segment | enrollment.*, course.# |
| fanout | Gửi tới tất cả queue bound, bỏ qua routing key | Broadcast invalidation |
| headers | Dựa trên header arguments và match mode | Route theo loại event/header |

### 5.2. Queue và binding

Một queue có thể được khai báo durable, exclusive, auto-delete, với arguments cho TTL, max length, dead-letter exchange hoặc queue type. Các tham số phải phù hợp broker version và policy. Durable queue không đồng nghĩa mọi message tự durable: message delivery mode/persistence và broker guarantees cũng quan trọng.

### 5.3. Consumer subscription

Consumer đăng ký consume queue; broker giao message tới consumer theo prefetch/ack/concurrency. Nếu có hai consumer cùng queue, chúng thường **cạnh tranh** message. Muốn hai dịch vụ độc lập đều nhận bản sao, thông thường tạo **hai queue riêng** cùng bind vào exchange thay vì hai consumer group kiểu Kafka.

### 5.4. Dead-letter topology

Khi consumer reject/nack message không requeue, hoặc message hết TTL/quá giới hạn theo cấu hình, broker có thể route tới dead-letter exchange/queue. Test phải kiểm tra đúng trigger và routing; chỉ assert handler ném exception không chứng minh message thực sự vào DLQ.

## 6. Khởi tạo Kafka topic bằng Spring Kafka

Spring Kafka có thể khai báo topic qua bean NewTopic; KafkaAdmin dùng broker connection để tạo resource lúc context khởi động.

### 6.1. Cấu hình topic

```java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
class MessagingTopicConfiguration {

    @Bean
    NewTopic enrollmentEventsTopic() {
        return TopicBuilder.name("enrollment-events")
            .partitions(3)
            .replicas(1)
            .build();
    }
}
```

Ví dụ dùng ba partition và replication factor một, phù hợp broker đơn trong test. Production có thể yêu cầu replication cao hơn. Nếu topic name được cấp qua property động, dùng @Value/configuration properties thay chuỗi cố định. Không khai báo bean topic trùng với một resource có lifecycle do test khác quản lý.

### 6.2. Kiểm tra topic qua AdminClient

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.admin.TopicDescription;

Map<String, Object> config = Map.of(
    AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
    bootstrapServers
);

try (Admin admin = Admin.create(config)) {
    Set<String> names = admin.listTopics()
        .names()
        .get(10, TimeUnit.SECONDS);
    assertThat(names).contains(topicName);

    TopicDescription description = admin.describeTopics(
        List.of(topicName)
    ).allTopicNames().get(10, TimeUnit.SECONDS).get(topicName);
    assertThat(description.partitions()).hasSize(3);
}
```

Đây là mẫu kiểm tra metadata cần biến bootstrapServers, topicName và AssertJ trong test. Trong ứng dụng Spring, có thể inject KafkaAdmin hoặc dùng Admin với bootstrap URL của container. Không query metadata ngay sau khi gọi asynchronous create topic mà không đợi future hoàn thành.

### 6.3. Vì sao không dựa vào auto-create?

Nếu broker bật auto-create, một producer gửi nhầm tên topic có thể vô tình tạo topic mới với default partition/config, khiến message không tới consumer mong muốn nhưng producer vẫn thành công. Integration test nên chủ động tạo topic và có thể tắt auto-create trong broker test config nếu muốn bắt lỗi provisioning. Hành vi mặc định tùy image/config/version; xác minh cấu hình thay vì giả định.

## 7. Spring Kafka producer và consumer

### 7.1. Producer

```java
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class EnrollmentEventPublisher {
    private final KafkaTemplate<String, EnrollmentCreated> kafka;

    EnrollmentEventPublisher(
            KafkaTemplate<String, EnrollmentCreated> kafka) {
        this.kafka = kafka;
    }

    void publish(EnrollmentCreated event) {
        kafka.send(
            "enrollment-events",
            event.enrollmentId().toString(),
            event
        );
    }
}
```

Ví dụ giả định serializer JSON đã được cấu hình cho EnrollmentCreated. Key theo enrollment ID giúp các event cùng enrollment thường được route tới cùng partition với partitioner mặc định theo key. Không dựa vào ordering toàn topic.

### 7.2. Consumer

```java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class EnrollmentProjectionListener {
    private final EnrollmentProjectionService service;

    EnrollmentProjectionListener(EnrollmentProjectionService service) {
        this.service = service;
    }

    @KafkaListener(
        topics = "${app.messaging.enrollment-topic}",
        groupId = "${app.messaging.projection-group}"
    )
    void onEnrollmentCreated(EnrollmentCreated event) {
        service.apply(event);
    }
}
```

EnrollmentProjectionService là bean nghiệp vụ giả định. Trong test, topic/group ID có thể được cấp qua @DynamicPropertySource. Không viết groupId cố định cho mọi test class nếu các lớp dùng chung broker và có thể chạy song song.

### 7.3. Consumer group và concurrency

groupId xác định group offset/partition assignment. concurrency của Spring listener container tạo nhiều consumer instances trong group, nhưng số consumer hữu ích không thể vượt số partition được gán. Với topic ba partition và concurrency năm, ít nhất hai consumer không có partition trong group tại một thời điểm.

Test nên xác minh topology thật cần thiết: partition count, group ID, concurrency và key. Không cần kiểm tra mọi thông số production trong mỗi method; có thể có một bài topology test riêng.

## 8. RabbitMQ topology bằng Spring AMQP

Spring AMQP cho phép khai báo exchange, queue và binding như bean. RabbitAdmin có thể tự động declare khi context kết nối broker.

### 8.1. Exchange, queue, binding

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitTopologyConfiguration {

    @Bean
    TopicExchange enrollmentExchange() {
        return new TopicExchange("enrollment.events", true, false);
    }

    @Bean
    Queue projectionQueue() {
        return QueueBuilder.durable("enrollment.projection")
            .build();
    }

    @Bean
    Binding projectionBinding(
            Queue projectionQueue,
            TopicExchange enrollmentExchange) {
        return BindingBuilder
            .bind(projectionQueue)
            .to(enrollmentExchange)
            .with("enrollment.created");
    }
}
```

Ví dụ tạo durable topic exchange, durable queue và binding. Queue builder có thể thêm dead-letter exchange, TTL hoặc length limits nếu contract cần. Đừng khai báo một queue cùng tên với arguments khác giữa test và application: RabbitMQ có thể trả PRECONDITION_FAILED khi redeclare không tương thích.

### 8.2. Consumer

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class RabbitEnrollmentListener {
    private final EnrollmentProjectionService service;

    RabbitEnrollmentListener(EnrollmentProjectionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "enrollment.projection")
    void receive(EnrollmentCreated event) {
        service.apply(event);
    }
}
```

@RabbitListener container đăng ký consumer cho queue khi Spring context khởi động. **Queue/exchange/binding là broker resources**; consumer subscription là đăng ký runtime. Test phải chờ listener container khởi động/queue bind hoàn tất trước khi publish.

### 8.3. Producer và routing key

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
class RabbitEnrollmentPublisher {
    private final RabbitTemplate rabbit;

    RabbitEnrollmentPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    void publish(EnrollmentCreated event) {
        rabbit.convertAndSend(
            "enrollment.events",
            "enrollment.created",
            event
        );
    }
}
```

Nếu exchange/queue/binding thiếu hoặc routing key sai, producer có thể publish thành công nhưng không queue nào nhận. Với yêu cầu phát hiện unroutable message, cấu hình publisher returns/mandatory hoặc alternate exchange phù hợp và test return/callback; không chỉ kiểm tra convertAndSend không ném exception.

## 9. Khởi tạo Kafka bằng Testcontainers

Testcontainers chạy broker thật trong container, giúp kiểm tra serialization, metadata, consumer group, offset và protocol mà mock broker không thể chứng minh.

### 9.1. Dependencies và version

Các dependency thường dùng:

- org.springframework.kafka:spring-kafka
- org.springframework.boot:spring-boot-starter-test
- org.testcontainers:junit-jupiter
- Module Kafka Testcontainers tương ứng phiên bản Testcontainers đang dùng.

Testcontainers có API Kafka thay đổi giữa các thế hệ; dự án có thể gặp org.testcontainers.containers.KafkaContainer cũ hoặc org.testcontainers.kafka.KafkaContainer mới. Pin dependency theo BOM/version catalog của repository và dùng package/image tương thích, không trộn hai API trong cùng snippet.

### 9.2. KafkaContainer minh họa

```java
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class EnrollmentKafkaIT {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0")
        );
}
```

Đây là ví dụ cho API Testcontainers Kafka thế hệ mới; image/version phải tương thích với bản thư viện được project pin. Một số dự án dùng image Confluent hoặc API container cũ; hãy chọn một cặp package/image tương thích đã được kiểm chứng. Testcontainers sẽ cung cấp bootstrap server đã map cổng động.

### 9.3. Dynamic properties cho Spring

```java
@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.kafka.bootstrap-servers",
        kafka::getBootstrapServers
    );
    registry.add(
        "spring.kafka.consumer.auto-offset-reset",
        () -> "earliest"
    );
}
```

auto-offset-reset=earliest chỉ có hiệu lực khi group chưa có committed offset hợp lệ cho partition. Nó không tua group hiện hữu về đầu. Vì vậy, group ID cô lập vẫn cần thiết.

### 9.4. Vòng đời container và Spring context cache

@Container static thường sống theo class test. Spring TestContext có thể cache ApplicationContext giữa các class; nếu context giữ Kafka connection tới container đã dừng, test sau có thể lỗi. Dùng container sống đủ lâu cho context, cấu hình context riêng hoặc @DirtiesContext có chủ đích. Không gọi @DirtiesContext bừa bãi chỉ để xóa message.

## 10. Một Kafka integration test về broker delivery

Test sau minh họa kiểm tra message đi qua Kafka broker thật tới consumer group. Nó dùng probe listener trong test để tập trung vào topology và delivery; một bài khác nên kiểm tra listener nghiệp vụ production và database side effect.

### 10.1. Cấp tên topic/group duy nhất theo lớp

```java
static final String TOPIC =
    "it-enrollment-" + UUID.randomUUID();
static final String GROUP =
    "it-projection-" + UUID.randomUUID();
```

Tên có UUID giảm va chạm khi nhiều test class dùng chung broker. Nếu tên vượt giới hạn broker hoặc policy naming, dùng prefix ngắn và hash; tránh đưa dữ liệu người dùng vào resource name.

### 10.2. Truyền tên resource vào Spring context

```java
@DynamicPropertySource
static void messagingProperties(DynamicPropertyRegistry registry) {
    registry.add("app.messaging.topic", () -> TOPIC);
    registry.add("app.messaging.group", () -> GROUP);
}
```

Đặt method này trong test class sở hữu hai hằng số TOPIC và GROUP. Import KafkaProbeConfiguration và KafkaTopicTestConfiguration bằng @Import để Spring đăng ký probe listener và bean NewTopic. Các property phải được resolve trước khi ApplicationContext khởi tạo listener container.

### 10.3. Khai báo topic bằng test configuration

```java
@TestConfiguration
class KafkaTopicTestConfiguration {
    @Bean
    NewTopic integrationTopic(
            @Value("${app.messaging.topic}") String topic) {
        return TopicBuilder.name(topic)
            .partitions(1)
            .replicas(1)
            .build();
    }
}
```

KafkaAdmin của Spring Boot/Spring Kafka sẽ xử lý khai báo bean NewTopic khi được cấu hình trong context. Topic một partition phù hợp test ordering đơn giản; test partitioning nên có bài riêng với nhiều partition và key.

### 10.4. Probe consumer

```java
@TestConfiguration
class KafkaProbeConfiguration {

    @Bean
    KafkaProbe kafkaProbe() {
        return new KafkaProbe();
    }
}

class KafkaProbe {
    private final BlockingQueue<ConsumerRecord<String, String>> records =
        new LinkedBlockingQueue<>();

    @KafkaListener(
        topics = "${app.messaging.topic}",
        groupId = "${app.messaging.group}"
    )
    void receive(ConsumerRecord<String, String> record) {
        records.add(record);
    }

    ConsumerRecord<String, String> awaitRecord(Duration timeout)
            throws InterruptedException {
        return records.poll(timeout.toMillis(), TimeUnit.MILLISECONDS);
    }
}
```

Đây là cấu hình test-only để xác minh broker delivery. Cần imports Kafka ConsumerRecord, BlockingQueue, LinkedBlockingQueue, Duration, TimeUnit, @Bean, @KafkaListener. Queue của probe nên có giới hạn nếu test phát lượng lớn; ví dụ này chỉ dùng một vài record.

### 10.5. Test gửi và nhận

```java
@Test
void publishesRecordAndConsumerReceivesIt() throws Exception {
    String key = UUID.randomUUID().toString();
    String payload = """
        {"eventId":"evt-123","type":"EnrollmentCreated"}
        """;

    kafkaTemplate.send(TOPIC, key, payload)
        .get(10, TimeUnit.SECONDS);

    ConsumerRecord<String, String> record =
        kafkaProbe.awaitRecord(Duration.ofSeconds(10));

    assertThat(record).isNotNull();
    assertThat(record.key()).isEqualTo(key);
    assertThat(record.value()).contains("EnrollmentCreated");
    assertThat(record.topic()).isEqualTo(TOPIC);
}
```

Test này cần inject KafkaTemplate<String,String> và KafkaProbe; dynamic properties phải cung cấp đúng topic/group/bootstrap URL, test config được import và consumer đã được start. send().get() đợi producer send result, **không đợi consumer xử lý**; awaitRecord là synchronization riêng. Không thay awaitRecord bằng sleep.

### 10.6. Chờ listener assignment trước khi publish

Nếu producer gửi ngay khi context vừa start, listener có thể chưa join group/được assign partition. Với Spring Kafka có KafkaListenerEndpointRegistry và container lifecycle, có thể đợi container running/assignment:

```java
@Autowired KafkaListenerEndpointRegistry registry;

void awaitListenerReady(String listenerId) {
    MessageListenerContainer container =
        registry.getListenerContainer(listenerId);

    await()
        .atMost(Duration.ofSeconds(10))
        .until(() ->
            container != null
            && container.isRunning()
            && container.getAssignedPartitions() != null
            && !container.getAssignedPartitions().isEmpty()
        );
}
```

Đây là mẫu khi listener khai báo id rõ và Spring Kafka version cung cấp API tương ứng. Cần import Awaitility; container isRunning đơn lẻ chưa luôn chứng minh partition assignment đã hoàn tất. Với version khác, dùng ContainerTestUtils.waitForAssignment(...) nếu API/dependency hỗ trợ.

## 11. Consumer group: cô lập offsets và hiểu phân phối

### 11.1. Group ID duy nhất

Nếu hai test dùng chung group.id, consumer thứ hai có thể:

- Tham gia group cùng consumer thứ nhất và chia partition.
- Đọc từ committed offset mà test trước đã để lại.
- Trigger rebalance khi test khác bắt đầu/kết thúc.
- Không nhận record mà test gửi vì record được giao cho instance kia.

**Cách đơn giản:** mỗi test class có group ID riêng; với test method song song, cân nhắc group/topic riêng hoặc một listener duy nhất có correlation filter. Đừng tạo một group mới cho mỗi message nếu muốn kiểm tra consumer group ổn định như production; test phải phản ánh topology mục tiêu.

### 11.2. Hai consumer cùng group chia partition

Ví dụ topic có hai partition và group có hai consumers:

```mermaid
flowchart TD
    T["Topic: enrollment-events"] --> P0["Partition 0"]
    T --> P1["Partition 1"]
    P0 --> C1["Consumer 1<br/>group projection"]
    P1 --> C2["Consumer 2<br/>group projection"]
```

Trong cùng group, một partition tại một thời điểm được gán cho tối đa một consumer member. Nếu có hai consumer nhưng topic chỉ một partition, consumer còn lại có thể idle. Khi consumer join/leave, rebalance có thể đổi assignment.

### 11.3. Hai group độc lập đều đọc được cùng record

```mermaid
flowchart TD
    T["Topic: enrollment-events"] --> P["Partitions"]
    P --> G1["Group: projection"]
    P --> G2["Group: analytics"]
    G1 --> C1["Projection consumer"]
    G2 --> C2["Analytics consumer"]
```

Mỗi group có offset riêng. Đây là cách Kafka hỗ trợ nhiều logical subscribers độc lập. Nếu test cần chứng minh cả hai consumer group nhận record, hãy tạo **hai group ID khác nhau** và đợi cả hai nhận cùng event ID.

### 11.4. Offset reset không phải cleanup

auto.offset.reset=earliest hoặc latest chỉ quyết định vị trí ban đầu khi group không có committed offset hợp lệ. Nó không xóa offsets cũ. Muốn test isolation, dùng group ID unique hoặc xóa group/offset có kiểm soát qua Admin API trong broker riêng; không dựa vào thay property để tua một group đã tồn tại.

## 12. Partition key và ordering

Kafka chỉ đảm bảo thứ tự record trong một partition. Nếu EnrollmentCreated, PaymentConfirmed, AccessGranted cùng một enrollment cần xử lý theo thứ tự, dùng key ổn định theo aggregate:

```java
kafkaTemplate.send(
    topic,
    event.enrollmentId().toString(),
    event
);
```

### Test partition routing

Một test có thể gửi nhiều event cùng key, đọc từ consumer/partition hoặc kiểm tra metadata để xác minh chúng nằm cùng partition. Không hardcode partition index nếu partitioner/config có thể thay đổi; điều cần chứng minh thường là **cùng key → cùng partition trong cùng topic config**.

### Ordering không đồng nghĩa global order

Với nhiều partition, hai event khác key có thể được tiêu thụ đồng thời và hoàn tất theo thứ tự khác nhau. Nếu business logic cần global ordering, phải cân nhắc một partition, sequence/version ở aggregate hoặc coordination khác; đừng assert một thứ tự toàn topic mà Kafka không cam kết.

## 13. RabbitMQ Testcontainers và Spring Boot

### 13.1. Container

```java
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class EnrollmentRabbitIT {
    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:3.13-management-alpine")
        );
}
```

Ví dụ sử dụng RabbitMQ image có management plugin để tiện chẩn đoán; test chỉ cần AMQP port cũng có thể dùng image không có management UI. Pin image version/digest theo chính sách dự án; tránh tag latest.

### 13.2. Dynamic properties

```java
@DynamicPropertySource
static void rabbitProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.rabbitmq.host", rabbit::getHost);
    registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
    registry.add("spring.rabbitmq.username", rabbit::getAdminUsername);
    registry.add("spring.rabbitmq.password", rabbit::getAdminPassword);
}
```

Spring context nhận port động. Nếu test dùng vhost riêng, TLS hoặc custom connection factory, cung cấp đúng properties tương ứng. Container readiness phải được kiểm tra trước khi RabbitAdmin declare topology.

### 13.3. Kiểm tra exchange, queue và binding

```java
@Autowired RabbitAdmin rabbitAdmin;

@Test
void topologyIsDeclared() {
    QueueInformation queue =
        rabbitAdmin.getQueueInfo("enrollment.projection");

    assertThat(queue).isNotNull();
}
```

getQueueInfo kiểm tra queue tồn tại/metadata ở mức RabbitAdmin; để xác minh exchange/binding, có thể dùng management HTTP API trong container test hoặc test publish/consume theo routing key. Không nên chỉ assert một queue tồn tại rồi kết luận binding đúng.

### 13.4. Publish và consume qua broker thật

```java
@Autowired RabbitTemplate rabbitTemplate;

@Test
void routesMessageToBoundQueue() {
    String eventId = UUID.randomUUID().toString();
    EnrollmentCreated event = new EnrollmentCreated(
        eventId, UUID.randomUUID(), UUID.randomUUID()
    );

    rabbitTemplate.convertAndSend(
        "enrollment.events",
        "enrollment.created",
        event
    );

    Object received = rabbitTemplate.receiveAndConvert(
        "enrollment.projection",
        5000
    );

    assertThat(received).isInstanceOf(EnrollmentCreated.class);
    assertThat(((EnrollmentCreated) received).eventId())
        .isEqualTo(eventId);
}
```

Ví dụ dùng receiveAndConvert như một test consumer đồng bộ để kiểm tra routing và message converter; nó **không** kiểm tra @RabbitListener production container, ack policy hoặc business service. Để kiểm tra consumer thật, chạy listener bean và chờ DB/business effect với timeout. Tránh vừa có listener tự động consume queue vừa gọi receiveAndConvert vào cùng queue trong một test vì hai consumer sẽ cạnh tranh message.

## 14. RabbitMQ ack, requeue và dead-letter

RabbitMQ delivery acknowledgment khác Kafka committed offset:

| Cơ chế | RabbitMQ | Kafka |
| --- | --- | --- |
| Xác nhận | basic.ack, basic.nack, basic.reject theo delivery/channel | Commit offset của record/partition |
| Re-delivery | Unacked message có thể được requeue khi channel/connection đóng hoặc nack requeue | Record có thể đọc lại nếu offset chưa commit |
| Retry | Requeue, TTL + DLX, retry queue, app policy | Consumer retry, retry topic, error handler/DLT |
| Dead-letter | Dead-letter exchange route tới DLQ | DLT là topic/luồng được app/framework publish |
| Parallelism | Consumer cạnh tranh message trong queue, prefetch | Consumer trong group chia partition |

### Test ack/requeue

Muốn kiểm tra message không bị mất khi handler thất bại:

1. Publish message có event ID riêng.
2. Consumer xử lý và ném exception ở bước có kiểm soát.
3. Xác minh policy: requeue, retry queue hay DLQ.
4. Đợi trạng thái cuối bằng management API/queue probe/DB record.
5. Kiểm tra số lần xử lý và duplicate side effects.

Không chỉ assert method listener ném exception. Nếu container error handler nuốt lỗi hoặc requeue liên tục, test cần phát hiện message đang bị redeliver vô hạn.

### Dead-letter topology minh họa

```java
@Bean
Queue enrollmentDlq() {
    return QueueBuilder.durable("enrollment.dlq").build();
}

@Bean
DirectExchange deadLetterExchange() {
    return new DirectExchange("enrollment.dlx", true, false);
}

@Bean
Binding dlqBinding(
        Queue enrollmentDlq,
        DirectExchange deadLetterExchange) {
    return BindingBuilder.bind(enrollmentDlq)
        .to(deadLetterExchange)
        .with("failed");
}

@Bean
Queue enrollmentQueue() {
    return QueueBuilder.durable("enrollment.projection")
        .deadLetterExchange("enrollment.dlx")
        .deadLetterRoutingKey("failed")
        .build();
}
```

Đây là các bean minh họa; thứ tự bean và RabbitAdmin declaration cần đảm bảo exchange/queue/binding được tạo tương thích. Nếu ứng dụng cấu hình DLX bằng policy broker thay vì queue arguments, test phải xác minh policy thật đó.

## 15. Subscription readiness: đợi consumer sẵn sàng trước khi publish

Một nguyên nhân phổ biến khiến test flake là publish message trước khi consumer thực sự subscribe/queue bind xong.

### Kafka

- Đợi listener container isRunning.
- Với topic có partition, đợi assignment hoàn tất.
- Chỉ sau đó publish record.
- Dùng correlation/event ID để chọn record của test.

### RabbitMQ

- Đợi broker container ready.
- Đợi RabbitAdmin declare exchange/queue/binding.
- Đợi listener container start và consumer được đăng ký.
- Sau đó publish.

### Vì sao Thread.sleep không giải quyết?

Thread.sleep(1000) chỉ đoán consumer sẽ sẵn sàng sau một giây. CI chậm có thể cần lâu hơn; máy nhanh thì test chỉ tốn thời gian. Dùng readiness condition có timeout, như Awaitility hoặc API của listener container.

### Test readiness có thể tách riêng

Một topology test xác minh:

1. Topic/queue tồn tại.
2. Partition/binding có cấu hình đúng.
3. Listener container đã start và group/consumer đã tham gia.
4. Một probe event được nhận trong timeout.

Các test business sau có thể tái sử dụng fixture/resource lifecycle, nhưng phải tránh phụ thuộc thứ tự giữa test methods.

## 16. Consumer group và queue subscription trong các kịch bản nhiều consumer

### Kafka: competing consumers trong một group

Hai consumer cùng group chia partitions. Chúng không phải hai subscribers độc lập nhận bản sao của mọi record. Test nên xác minh:

- Partition count đủ cho concurrency mục tiêu.
- Mỗi record được xử lý bởi một member trong group theo assignment hiện tại (trừ duplicate do retry/rebalance).
- Khi một consumer rời group, partition có thể được assign lại.
- Group offsets được commit theo policy.

### Kafka: fan-out qua nhiều groups

Nếu projection và analytics đều cần mọi event, mỗi ứng dụng dùng group ID khác nhau. Test publish một record và đợi cả hai group nhận event ID tương ứng. Dùng cùng group cho cả hai ứng dụng sẽ khiến chúng chia partition, không phải fan-out.

### RabbitMQ: fan-out qua nhiều queues

Một exchange fanout hoặc topic có thể route một message tới hai queue. Mỗi queue giữ bản sao độc lập; consumer của projection và analytics đọc queue riêng. Nếu cả hai consumers cùng đọc một queue, chúng cạnh tranh message.

### Bảng chọn topology

| Yêu cầu | Kafka | RabbitMQ |
| --- | --- | --- |
| Nhiều consumer cùng chia tải | Cùng consumer group, partition assignment | Nhiều consumers cùng queue |
| Nhiều hệ thống độc lập đều nhận mọi event | Nhiều consumer groups | Nhiều queues bind cùng exchange |
| Replay theo vị trí | Offset/retention | Thường cần queue/message retention hoặc lưu event riêng; queue đã ack thì không tự replay |
| Ordering theo entity | Key → partition | Queue/routing/concurrency cần thiết kế; một queue đơn giản có thể giữ enqueue order nhưng parallel consumers làm completion order khác |
| Dead letter | DLT topic theo app/framework | DLX + DLQ |

## 17. Cô lập test: topic, group, queue và message IDs

### 17.1. Namespace riêng

```java
String suffix = UUID.randomUUID().toString().replace("-", "");
String topic = "it-enrollment-" + suffix;
String group = "it-projection-" + suffix;
String queue = "it-projection-" + suffix;
```

Tên resource cần tuân thủ giới hạn và quy ước broker. Dùng prefix dễ nhận biết để debug; không nhúng user email, tenant secrets hoặc dữ liệu cá nhân vào tên topic/queue.

### 17.2. Kafka cleanup

- Topic unique theo class/test giúp tránh offset cũ và record cũ.
- Group ID unique giúp tránh committed offset từ lần chạy trước.
- Nếu dùng topic cố định, phải có chiến lược cleanup offset/message và test không chạy song song trên cùng resource.
- Admin delete topic là asynchronous; đợi hoàn tất và metadata cập nhật trước khi tạo lại cùng tên.
- Không giả định đổi auto.offset.reset xóa committed offsets.

### 17.3. RabbitMQ cleanup

- Queue exclusive/auto-delete chỉ dùng khi semantics cho phép; durable business queue có lifecycle khác.
- Delete queue/exchange theo test namespace khi container còn sống.
- Purge queue không xóa exchange/binding; delete queue rồi declare lại có thể cần khai báo binding lại.
- Không purge queue production hoặc queue chia sẻ giữa tests.

### 17.4. Correlation ID quan trọng hơn chỉ đếm message

Mỗi event test nên có eventId, requestId hoặc correlationId riêng. Khi nhiều test cùng broker, không assert “nhận được một message bất kỳ”; assert **đúng event ID của test**. Nếu message của test khác lọt vào, test phải bỏ qua có giới hạn hoặc fail vì isolation bị vi phạm, không vô tình pass.

## 18. Serialization và message contract

Producer/consumer có thể cùng chạy trong một JVM và dùng cùng DTO, nhưng điều đó không đảm bảo schema wire đúng. Broker lưu bytes; serializer/deserializer là một phần contract.

### Kiểm tra các điểm sau

- Topic/queue nhận đúng content type/encoding.
- JSON field names, enum representation, timestamp/timezone và null semantics.
- Schema version, compatibility và unknown fields.
- Kafka key và headers (correlation ID, event type, schema ID nếu có).
- RabbitMQ properties: content type, delivery mode, message ID, correlation ID, expiration.
- Payload không vô tình serialize entity JPA/lazy proxies hoặc thông tin nhạy cảm.

### Golden payload

Một test contract có thể publish JSON fixture độc lập:

```json
{
  "eventId": "evt-1001",
  "eventType": "EnrollmentCreated",
  "schemaVersion": 1,
  "enrollmentId": "33333333-3333-4333-8333-333333333333",
  "occurredAt": "2027-03-01T08:00:00Z"
}
```

Sau đó consumer thật đọc bytes/record và deserialize vào contract DTO. Không chỉ serialize DTO bằng mapper đang test rồi lại deserialize bằng đúng mapper đó; hai phía có thể cùng sai field name.

### Kafka key và headers

Key thường quyết định partition routing; headers có thể chứa trace/correlation/schema metadata. Test cần assert chúng khi là contract. Không hardcode partition number nếu không kiểm tra partitioner/config; ưu tiên assert key đúng và cùng key route ổn định trong cùng topic config.

### RabbitMQ message properties

RabbitTemplate.convertAndSend có thể dùng MessagePostProcessor để đặt message ID, correlation ID, delivery mode và headers. Consumer cần đọc properties đúng, đặc biệt nếu retry/DLQ dựa trên metadata.

## 19. Transactional outbox và thời điểm publish

Một nghiệp vụ thường cần ghi DB và phát event. Database transaction và Kafka/RabbitMQ publish không tự động trở thành một transaction ACID duy nhất.

### Vấn đề dual write

```text
BEGIN DB
  INSERT enrollment
COMMIT DB
PUBLISH EnrollmentCreated

Nếu publish thất bại sau DB commit:
  Enrollment đã tồn tại nhưng không có event.

Hoặc:
PUBLISH event thành công
DB ROLLBACK
  Consumer đã thấy event cho dữ liệu chưa commit.
```

### Outbox pattern

```mermaid
flowchart TD
    API["Enrollment service"] --> TX["DB transaction"]
    TX --> E[("enrollments")]
    TX --> O[("outbox_events")]
    O --> P["Outbox publisher"]
    P --> K[("Kafka topic / Rabbit exchange")]
    K --> C["Consumer"]
    C --> DB2[("Projection DB")]
```

Trong cùng DB transaction, ghi enrollment và outbox row. Publisher chỉ lấy outbox đã commit, gửi message, rồi đánh dấu published theo policy. Consumer cần idempotent vì publish có thể lặp khi publisher gửi thành công nhưng chết trước khi cập nhật outbox.

### Test đúng từng boundary

| Bài test | Ranh giới | Oracle |
| --- | --- | --- |
| Service atomicity | Service + PostgreSQL | Enrollment và outbox cùng commit/rollback |
| Publisher | Outbox row → broker thật | Message có event ID/key/payload đúng |
| Consumer | Broker → listener thật → DB | Side effect đúng, idempotent |
| Failure giữa publish và mark | Publisher + broker + DB | Duplicate có thể xảy ra nhưng consumer không tạo side effect kép |

Không assert broker đã nhận event ngay sau saveAndFlush() trong transaction chưa commit. Không dùng test-managed transaction rollback để kiểm tra publisher AFTER_COMMIT; hãy gọi application transaction thật rồi quan sát broker/consumer.

## 20. Ack, offset commit và thời điểm assert

### Kafka

Kafka consumer đọc record tại offset; committed offset thường biểu thị vị trí tiếp theo sẽ đọc. Auto commit hoặc manual ack/container mode ảnh hưởng thời điểm commit. Nếu consumer xử lý DB rồi commit offset:

- Commit offset trước side effect DB có thể làm mất xử lý khi process chết sau commit.
- Commit DB trước offset có thể khiến record được giao lại, nên handler cần idempotency.
- Exactly-once semantics có phạm vi và điều kiện cụ thể; không mặc định bao gồm một database ngoài Kafka.

### RabbitMQ

Với manual ack, consumer xác nhận sau khi xử lý. Nếu process chết trước ack, message có thể được redeliver. Nếu ack trước khi DB commit, side effect có thể bị mất. Nếu DB commit trước ack, duplicate có thể xảy ra.

### Test không được assert quá sớm

KafkaTemplate.send(...).get() chỉ đợi producer send result; nó không đợi listener commit offset hay transaction DB. RabbitTemplate.convertAndSend(...) cũng không chứng minh consumer đã xử lý. Test nên chờ:

1. Event ID xuất hiện ở probe/listener hoặc DB side effect.
2. Consumer xử lý hoàn tất theo signal/ack semantics nếu cần.
3. DB query độc lập nhìn thấy commit nếu business contract yêu cầu commit.

Dùng Awaitility, CountDownLatch hoặc probe có timeout. Không dùng Thread.sleep rồi suy đoán.

## 21. Retry, duplicate và dead-letter

### Kafka retry

Spring Kafka có error handler/retry configuration và DLT pattern tùy version/cấu hình. Test phải xác minh:

- Retry tối đa bao nhiêu lần.
- Có blocking retry hay non-blocking retry topic.
- Offset/ack xử lý thế nào trong từng lần thất bại.
- Record cuối cùng vào DLT với key/headers/error metadata đúng không.
- Consumer group không bị kẹt ở partition do poison message.

### RabbitMQ retry

Các mẫu phổ biến:

- Requeue ngay (có nguy cơ hot loop).
- Retry queue với TTL rồi dead-letter về queue chính.
- Dead-letter sang DLQ sau số lần thử.
- Application retry với backoff rồi ack/reject.

Test phải quan sát message ở đúng queue sau khi chờ topology hoàn tất. Đừng assert ngay sau nack rằng DLQ đã có message nếu broker route/TTL chưa diễn ra.

### Idempotency

Consumer có thể nhận duplicate do retry/rebalance/redelivery. Một event ID duy nhất và unique constraint ở projection DB giúp ngăn side effect lặp. Integration test nên:

1. Gửi cùng event ID hai lần.
2. Đợi cả hai lần xử lý theo contract.
3. Assert business row chỉ tạo/cập nhật đúng một lần.
4. Xác minh duplicate được ack/ignore hoặc xử lý theo policy, không retry vô hạn.

## 22. Testcontainers và Spring TestContext: lifecycle phải khớp

Một cấu hình container thường dùng:

```java
@Testcontainers
@SpringBootTest
class MessagingIntegrationIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

Đây chỉ là ví dụ PostgreSQL; Kafka/RabbitMQ có container và dynamic properties riêng như các mục trước. Dùng @ServiceConnection nếu Spring Boot/Testcontainers version hỗ trợ và project đã thêm dependency phù hợp; không cấu hình đồng thời hai cơ chế với values mâu thuẫn.

### Context cache

Spring TestContext cache context giữa test classes có cùng configuration. Nhưng Testcontainers extension có thể dừng static container sau class. Nếu cached context còn giữ producer/consumer connection tới broker đã dừng, test class sau có thể fail.

Chọn một chiến lược:

- Container sống cùng vòng đời context/suite.
- Context riêng cho từng container topology.
- @DirtiesContext ở đúng ranh giới khi context không thể tái sử dụng.

Không dùng @DirtiesContext để thay cleanup topic/queue/offset nếu broker còn sống và resource cần dọn riêng.

### Readiness và startup order

Đợi container ready trước khi Spring khởi tạo client. Đợi KafkaAdmin tạo topic hoặc RabbitAdmin khai báo topology. Đợi consumer listener subscribe/assign trước publish. Một container đang running chưa chắc mọi application resource đã sẵn sàng.

## 23. Chạy nhiều broker hoặc nhiều instance trong test

### Khi nào cần cluster?

Một Kafka broker đơn đủ cho phần lớn test producer/consumer, serialization, topic/partition và group basics. Cần cluster nhiều broker khi kiểm tra replication, leader election, broker failure hoặc min.insync.replicas. Một RabbitMQ node đủ cho exchange/queue/binding và consumer ack cơ bản; cluster/quorum queue behavior cần môi trường riêng.

### Nhiều application instances

Nếu production chạy nhiều instance, một Spring context duy nhất không chứng minh group rebalance/fan-out. Có thể dựng hai listener containers hoặc hai application contexts cùng broker:

- Cùng Kafka group: kiểm tra partition assignment và competing consumers.
- Group khác nhau: kiểm tra cả hai logical subscribers nhận cùng record.
- Rabbit cùng queue: kiểm tra cạnh tranh delivery.
- Rabbit queues khác nhau bind cùng exchange: kiểm tra fan-out.

Không khởi tạo hai instance rồi giả định chúng đều nhận mọi message; topology quyết định điều đó.

### Rebalance test

Một test rebalance có thể start consumer A, chờ assignment, start B, chờ rebalance, rồi kiểm tra partition assignment thay đổi. Đây là test concurrency/time-sensitive; dùng listener/container events và timeout, không dùng sleep cố định. Chỉ viết nếu rebalance là rủi ro quan trọng; không bắt mọi test CRUD phải khởi tạo nhiều consumers.

## 24. Bài thực hành: EnrollmentCreated từ producer tới projection

### Bối cảnh

Khi học viên ghi danh, application ghi enrollment và outbox row. Publisher phát EnrollmentCreated lên Kafka topic enrollment-events. Projection service dùng group enrollment-projection để nhận event và ghi course_memberships.

### Yêu cầu

1. Dựng Kafka bằng Testcontainers.
2. Tạo topic trước khi listener subscribe, với partition count được xác định.
3. Cấu hình group ID riêng cho test; chờ listener assignment.
4. Gửi event có event ID, enrollment ID và key riêng.
5. Xác minh consumer nhận đúng topic/key/payload.
6. Xác minh DB projection commit theo event ID.
7. Gửi duplicate event ID và kiểm tra idempotency.
8. Gây lỗi consumer có kiểm soát, xác minh retry/DLT theo policy.
9. Chạy test song song với topic/group namespace riêng.

### Ma trận Given–When–Then

| Test | Given | When | Then |
| --- | --- | --- | --- |
| Topic provisioning | Broker ready, topic chưa có | Spring KafkaAdmin tạo topic | Topic/partition count đúng |
| Basic delivery | Listener group đã assign | Producer gửi event | Probe nhận đúng key/topic/value |
| Group fan-out | Hai group khác nhau đã sẵn sàng | Publish một event | Cả hai group nhận event |
| Competing consumers | Hai consumers cùng group, nhiều partitions | Publish records | Partition được chia, không giả định mỗi consumer nhận mọi record |
| Projection | DB fixture hợp lệ, listener thật | Publish event | Projection row commit |
| Duplicate | Cùng event ID gửi hai lần | Consumer xử lý cả hai | Side effect business chỉ một lần |
| Retry/DLT | Consumer lỗi lặp lại | Publish poison event | Retry budget và DLT đúng |
| Isolation | Hai test namespace khác nhau | Chạy song song | Không đọc message/offset của test khác |

### Câu hỏi tự đánh giá

1. Kafka topic và RabbitMQ topic exchange khác nhau thế nào?
2. Vì sao Kafka consumer group không cần tạo như một topic resource?
3. auto.offset.reset=earliest có xóa committed offset cũ không?
4. Hai consumers cùng Kafka group nhận bản sao hay chia partition?
5. Muốn hai ứng dụng độc lập cùng nhận mọi record, nên dùng topology nào?
6. RabbitMQ exchange, queue và binding có vai trò gì?
7. Hai RabbitMQ consumers cùng queue thường nhận message theo cách nào?
8. Vì sao producer send thành công không chứng minh consumer đã xử lý?
9. Tại sao listener readiness/partition assignment cần chờ trước publish?
10. Thread.sleep có phải cách đáng tin để đợi consumer không?
11. Kafka ordering được đảm bảo ở phạm vi nào?
12. RabbitMQ ack khác Kafka offset commit ra sao?
13. Vì sao DB commit trước Kafka offset commit có thể gây duplicate?
14. Transactional outbox giải quyết dual write như thế nào?
15. Làm thế nào kiểm tra DLQ thay vì chỉ assert handler ném exception?
16. Vì sao group ID/topic/queue unique giúp test chạy song song?
17. Spring context cache có thể giữ connection tới container đã dừng như thế nào?
18. Một test gọi trực tiếp listener method bỏ qua những ranh giới nào?

## 25. Ma trận lỗi và chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
| --- | --- | --- |
| Producer gửi thành công nhưng consumer không nhận | Sai topic/group, listener chưa subscribe, offset ở cuối | Topic name, assignment, group offsets |
| Kafka tạo topic sai partition count | Auto-create hoặc NewTopic config không được áp dụng | Topic metadata, broker auto-create |
| Consumer nhận record cũ từ test trước | Group ID/offset dùng chung | Committed offsets, unique group |
| Chỉ một trong hai ứng dụng nhận event | Dùng chung Kafka group | Group IDs và partition assignment |
| Rabbit producer không lỗi nhưng queue rỗng | Exchange/binding/routing key sai | Binding metadata, mandatory returns |
| Rabbit consumer không nhận message | Queue chưa declare, listener chưa start | Queue info, container state |
| Message bị xử lý nhiều lần | Redelivery, offset chưa commit, retry | Event ID, ack/commit, handler idempotency |
| Message biến mất sau consumer lỗi | Ack quá sớm hoặc error handler sai | Ack mode, transaction ordering |
| DLQ không có message | DLX/binding/TTL/reject policy sai | Queue arguments, DLX, routing key |
| Test pass đơn lẻ nhưng fail trong suite | Resource/offset/queue dùng chung | Topic/group/queue namespace |
| connection refused sau class khác | Cached Spring context trỏ container đã dừng | Container lifecycle/context cache |
| Test treo chờ latch | Consumer không start hoặc event không match | Startup logs, group assignment, topic |
| Projection DB chưa có row dù probe nhận | Listener/service lỗi hoặc transaction chưa commit | Consumer exception, DB transaction |
| Duplicate projection row | Thiếu idempotency/unique constraint | Event ID và DB uniqueness |
| Ordering khác kỳ vọng | Nhiều partitions/keys khác nhau/concurrency | Partition key và consumer concurrency |

### Quy trình triage

1. Xác nhận broker/container ready và bootstrap/AMQP URL đúng.
2. Kiểm tra resource name, partition/queue arguments, exchange/binding.
3. Kiểm tra listener container start, subscription/assignment/consumer registration.
4. Xác minh producer gửi đúng topic/exchange/routing key, key và headers.
5. Kiểm tra group ID/offset hoặc queue ack state.
6. Đọc consumer logs và error handler/retry/DLT state.
7. Query database theo event ID/correlation ID sau khi consumer hoàn tất.
8. So sánh chạy độc lập và suite; xem resource naming, parallelism và lifecycle.

## 26. Checklist review integration test messaging

- [ ] Đã xác định broker và topology thực tế (Kafka hay RabbitMQ, không trộn khái niệm).
- [ ] Topic/queue/exchange/binding được tạo trước khi cần dùng.
- [ ] Partition count/replication hoặc queue durability/arguments phù hợp scope.
- [ ] Kafka group ID và subscription được cấu hình rõ; không nhầm group với resource cần pre-create.
- [ ] RabbitMQ exchange type, queue, binding và routing key được xác minh.
- [ ] Consumer listener thực sự subscribe/assign/ready trước khi publish.
- [ ] Producer/consumer dùng broker thật trong Testcontainers khi mục tiêu là broker integration.
- [ ] Dynamic properties lấy endpoint/cổng từ container; không hardcode localhost ports.
- [ ] Event có ID/key/correlation ID riêng; test assert đúng message của mình.
- [ ] Offset/ack semantics và thời điểm commit được hiểu rõ.
- [ ] Test chờ consumer completion/DB commit bằng latch/Awaitility với timeout.
- [ ] Không dùng Thread.sleep để đoán readiness hoặc delivery.
- [ ] Có test partition/key ordering nếu nghiệp vụ cần.
- [ ] Có test duplicate/idempotency khi broker có thể redeliver.
- [ ] Retry budget, poison message và DLQ được kiểm tra khi nằm trong scope.
- [ ] Outbox/publish/consumer DB side effects được kiểm tra ở từng boundary.
- [ ] Không dùng test-managed transaction để che application commit.
- [ ] Topic/group/queue names và fixture được cô lập khi chạy song song.
- [ ] Cleanup không xóa resource dùng chung của test khác.
- [ ] Spring TestContext cache tương thích container lifecycle.
- [ ] CI thực sự chạy test, lưu logs, test count và diagnostics đã mask dữ liệu nhạy cảm.

## 27. Tổng kết

**Khởi tạo topic, queue, subscription và consumer group đúng cách là nền tảng của integration test messaging đáng tin cậy.** Kafka topic/partition, consumer group ID và subscription của client là những khái niệm riêng; RabbitMQ exchange, queue, binding và consumer registration cũng có lifecycle khác. Nếu trộn chúng thành một khái niệm “queue”, test dễ tạo sai topology mà vẫn xanh.

Hãy xác định resource ownership, tạo topology trước khi consumer/producer sử dụng, dùng broker thật qua Testcontainers khi cần kiểm chứng protocol và routing, chờ listener readiness trước khi publish, rồi xác minh message theo event ID và business side effect sau commit. Cô lập topic/group/queue/offset, quản lý ack/retry/DLQ và đồng bộ Spring TestContext với vòng đời container. Kết hợp JUnit, Spring Kafka/Spring AMQP, Testcontainers, fixture riêng và oracle có timeout sẽ giúp bộ integration test phát hiện lỗi provisioning, routing, consumer coordination và xử lý sự kiện một cách ổn định trong CI.
