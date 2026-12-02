# Kết hợp log ứng dụng với `messageId`, `correlationId` và trace context

## 1. Tình huống: một message đi qua nhiều dịch vụ nhưng log bị đứt đoạn

Trong hệ thống RabbitMQ, `Order Service` gửi sự kiện `OrderCreated` đến exchange, `Inventory Service` nhận từ queue, cập nhật database rồi phát `InventoryReserved` cho `Shipping Service`. Mỗi dịch vụ có nhiều replica, nhận message bằng những thread khác nhau; có lúc message phải retry hoặc đi vào dead-letter queue (DLQ). Khi người vận hành hỏi **“Đơn hàng `order-1001` bị trễ ở đâu?”**, ba câu log rời rạc:

```text
14:01:00 INFO  publish success
14:01:01 INFO  received message
14:03:02 ERROR database timeout
```

gần như vô dụng: không biết chúng liên quan cùng sự kiện hay không, `publish success` nghĩa là lời gọi Java đã trả về hay RabbitMQ đã publisher-confirm ACK, và consumer nào bị lỗi.

Để quan sát luồng bất đồng bộ, cần phối hợp **ba loại định danh khác nhau**:

- **`messageId`:** nhận diện một message hoặc, theo hợp đồng ứng dụng, một sự kiện logic cụ thể.
- **`correlationId`:** liên kết message với request/workflow/RPC hoặc một nghiệp vụ mà nhiều message cùng tham gia.
- **Trace context:** truyền ngữ cảnh truy vết phân tán giữa process, gồm `traceId`, `spanId` và thông tin propagation như W3C `traceparent`.

Bài thuộc chương **Quan sát hệ thống** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module hướng dẫn xây dựng messaging bất đồng bộ với exchange, queue, binding, routing và gửi nhận qua Java/Spring AMQP; thực hành publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queues, giới hạn tải, bảo mật và vận hành cluster. Việc gắn log với đúng danh tính sự kiện giúp kiểm tra **từng ranh giới độ tin cậy**, thay vì kết luận từ những dòng log mơ hồ.

Sau bài học, bạn có thể:

1. Phân biệt `messageId`, `correlationId`, `traceId`, `spanId`, `deliveryTag` và publisher `CorrelationData`.
2. Thiết kế một **logging contract** xuyên publisher, broker, consumer, retry và DLQ.
3. Gắn ID vào RabbitMQ `MessageProperties` và log có cấu trúc qua SLF4J MDC trong Spring AMQP.
4. Bật Micrometer Observation/tracing cho `RabbitTemplate` và `@RabbitListener`, hiểu propagation qua message headers.
5. Kiểm tra trace continuity qua request HTTP → publish → consume → downstream, tránh làm rò dữ liệu.
6. Xây test matrix, dashboard và runbook cho các sự cố mất confirm, redelivery, RPC timeout và message lỗi.

## 2. Bản đồ danh tính: không có một ID làm tất cả

| Tên | Phạm vi hợp lý | Nguồn tạo | Khi retry/forward |
| --- | --- | --- | --- |
| **`messageId`** | Message logic/event cụ thể. | Publisher đặt trong AMQP properties. | Thường **giữ nguyên** nếu gửi lại **cùng event**; event mới có ID mới. |
| **`eventId`** | ID bất biến ở tầng nghiệp vụ để idempotency. | Outbox/event producer. | Giữ ổn định qua retry, redelivery và cross-cluster forwarding. |
| **`correlationId`** | Request, RPC hoặc workflow liên quan nhiều events. | Edge request/orchestrator hoặc RPC client. | Theo contract: có thể giữ xuyên các message thuộc cùng workflow. |
| **`traceId`** | Distributed trace cho một chuỗi công việc. | Tracing SDK/observation context. | Có thể được truyền qua message headers; phụ thuộc sampling, lifetime và tracing policy. |
| **`spanId`** | Một đơn vị thao tác trong trace, ví dụ publish hoặc consumer processing. | Tracing instrumentation. | **Khác** giữa spans; không copy span ID như ID sự kiện. |
| **`traceparent`** | Envelope W3C truyền trace context tới chặng tiếp theo. | Tracing propagator. | Được **inject/extract**, không dùng làm khóa dedup nghiệp vụ. |
| **`deliveryTag`** | Delivery trên **một AMQP channel** phục vụ ACK/NACK. | Broker cấp. | Không phải global ID; đổi theo channel/delivery, không dùng cross-service correlation. |
| **`CorrelationData.id`** | Một lần publish được theo dõi bằng Spring publisher confirm. | Publisher/Spring AMQP. | Có thể gắn attempt ID riêng; **không đồng nghĩa** AMQP `correlationId`. |
| **`redelivered` / `x-death`** | Dấu hiệu delivery đã được gửi lại hoặc đi qua dead-lettering. | RabbitMQ broker theo cơ chế tương ứng. | Hữu ích khi điều tra retry; không tự thay `messageId`/`eventId`. |

Ví dụ một đơn hàng đi qua nhiều events:

| Sự kiện | `messageId` / `eventId` | `correlationId` | Mối liên hệ |
| --- | --- | --- | --- |
| `OrderCreated` | `evt-101` | `order-flow-77` | Bắt đầu quy trình. |
| `InventoryReserved` | `evt-102` | `order-flow-77` | Event **mới**, không reuse `evt-101`. |
| `PaymentCaptured` | `evt-103` | `order-flow-77` | Cùng quy trình, message mới. |
| Retry lần 2 của `InventoryReserved` | `evt-102` | `order-flow-77` | Cùng logical event được phát lại. |

**Quy tắc quan trọng:** RabbitMQ **không tự sinh `messageId` cho mọi message** và **không tự deduplicate theo `messageId`**. Producer phải đặt giá trị nếu hệ thống cần; consumer phải có cơ chế idempotency riêng, ví dụ unique constraint trên `(consumer, eventId)`.

### `messageId` và `correlationId` không nhất thiết giống nhau

Với request-reply (RPC), một client đặt `correlationId` để chọn đúng response tương ứng với request đang chờ. Với event-driven workflow, nhiều message có thể chia sẻ một `correlationId` nhưng vẫn có `messageId` khác nhau. Nếu hai trường luôn được gán cùng một UUID mà không có mục đích rõ, việc tìm nguyên nhân retry/duplicate hoặc request timeout sẽ khó hơn.

### `CorrelationData` trong Spring AMQP là một trục theo dõi khác

`CorrelationData` giúp ánh xạ **publisher confirm** từ broker về một lần gửi của `RabbitTemplate`. Bạn có thể đặt `CorrelationData.id` là **attempt ID** và đồng thời đặt:

```text
messageId = evt-102                # logical event, ổn định qua retry
correlationId = order-flow-77      # workflow
CorrelationData.id = attempt-3f6   # một lần publish
traceId = ...                      # do tracing context tạo/quản lý
```

Publisher confirm ACK chỉ chứng minh broker xác nhận publish theo cơ chế xác nhận, **không** tự chứng minh message đã định tuyến tới queue đích hoặc consumer đã commit nghiệp vụ. Nếu yêu cầu phát hiện unroutable, cần mandatory publishing/returns; nếu cần kiểm tra business completion, đo trạng thái consumer/DB riêng.

## 3. Sơ đồ trace của một luồng bất đồng bộ

```mermaid
sequenceDiagram
    participant H as HTTP / API Client
    participant O as Order Service
    participant R as RabbitMQ broker
    participant I as Inventory Service
    participant D as Inventory DB

    H->>O: POST /orders (workflow order-flow-77)
    Note over O: Server span, traceId=T
    O->>R: Publish OrderCreated\nmessageId=evt-101\ncorrelationId=order-flow-77\ntraceparent=...
    R-->>O: Publisher confirm ACK
    Note over O: ACK broker != consumer completed
    R->>I: Deliver evt-101 (consumer span)
    Note over I: Extract trace context\nlog with evt-101 + order-flow-77 + traceId
    I->>D: Transaction updates inventory
    D-->>I: Commit
    I-->>R: Consumer ACK
```

Các trường `messageId` và `correlationId` là RabbitMQ **message properties**, còn `traceparent` thường được truyền dưới **message headers** bởi propagator. Trace consumer là một đơn vị xử lý riêng, không phải continuation của cùng thread HTTP. Nếu công việc bị đưa vào queue nhiều giờ, một số tracing systems dùng **span links** thay vì cha-con trực tiếp để mô hình hóa sự bất đồng bộ; cách thể hiện phụ thuộc instrumentation và ngữ nghĩa trace của phiên bản sử dụng.

Một distributed trace có thể nối các spans phục vụ một request ban đầu, nhưng không nên kỳ vọng mọi sự kiện trong một workflow kéo dài nhiều ngày đều nằm trong **một trace duy nhất**. Trong trường hợp đó, `correlationId`/workflow ID và durable event IDs là chìa khóa để tìm tất cả logs và traces liên quan.

## 4. Logging contract: tìm được một message ở mọi dịch vụ

Đặt các trường log có cùng tên và cùng ý nghĩa trên mọi publisher/consumer:

| Trường log | Giá trị ví dụ | Lưu ý |
| --- | --- | --- |
| `timestamp` | `2026-11-28T08:00:00Z` | UTC/ISO-8601 để so sánh giữa khu vực; NTP/time sync. |
| `level`, `logger`, `service` | `INFO`, `OrderPublisher`, `orders-service` | Xác định process/version và vị trí phát log. |
| `event` hoặc `action` | `rabbit.publish.attempt`, `rabbit.consume.completed` | Tên hành động có kiểm soát, không dùng text mơ hồ. |
| `messageId` | `evt-101` | Cùng logical event giữ nguyên qua retry. |
| `correlationId` | `order-flow-77` | Nhóm request/workflow liên quan. |
| `traceId` / `spanId` | Do tracer phát sinh | Không lấy thông tin này từ một header bất kỳ rồi gọi là span đang hoạt động. |
| `eventType` / `schemaVersion` | `OrderCreated` / `1` | Hỗ trợ lọc lỗi schema và routing. |
| `exchange`, `routingKey`, `queue` | `orders.events.x`, `orders.created`, `orders.created.q` | Phân biệt đường publish và receive. |
| `vhost` / `cluster` | `orders` / `rabbit-a` | Quan trọng với đa môi trường/đa cluster. |
| `attemptId` / `retryAttempt` | `attempt-3f6` / `2` | Chỉ số retry phải rõ nguồn đếm (app, broker, Spring Retry). |
| `redelivered`, `errorType`, `durationMs` | `true`, `DatabaseTimeout`, `236` | Không đưa toàn bộ exception payload nhạy cảm vào labels. |

Ví dụ **log có cấu trúc** (các giá trị minh họa, không lấy từ hệ thống thật):

```json
{
  "timestamp": "2026-11-28T08:00:00Z",
  "level": "INFO",
  "service": "inventory-service",
  "event": "rabbit.consume.completed",
  "messageId": "evt-101",
  "correlationId": "order-flow-77",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "eventType": "OrderCreated",
  "queue": "orders.created.q",
  "redelivered": false,
  "durationMs": 236
}
```

Không ghi body đầy đủ của message, password, Authorization headers, card data, tokens hoặc PII để “dễ trace”. Nếu cần điều tra payload lỗi, dùng cơ chế quarantine được phân quyền và che dữ liệu; log chỉ nên có ID, schema và thông tin lỗi tối thiểu.

## 5. Bật tracing trong Spring Boot và Spring AMQP

Ví dụ sau sử dụng Java 17+, Spring Boot 3.x, Spring AMQP 3.x, RabbitMQ AMQP 0-9-1 và Micrometer Tracing. Các API/configuration properties có thể khác theo phiên bản: khi nâng cấp, kiểm tra hướng dẫn chính thức của **đúng bản Spring Boot/Spring AMQP** và thử nghiệm trên môi trường test.

### 5.1. Dependencies

Với Maven dùng Spring Boot parent/BOM quản lý phiên bản:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
        <scope>runtime</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Với Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    implementation("io.micrometer:micrometer-tracing-bridge-otel")
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Tổ hợp này cho phép ứng dụng sử dụng Micrometer Observation/Tracing và một exporter OTLP theo cấu hình. **Không phải** cứ thêm dependency là mọi `RabbitTemplate` hoặc listener tự động truyền trace: cần bật observation trên các thành phần AMQP tương ứng và kiểm tra header propagation thực tế.

### 5.2. `application.yml` dành cho lab

```yaml
spring:
  application:
    name: orders-observability-demo
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true

management:
  tracing:
    sampling:
      probability: 1.0 # Chỉ dùng trong lab; production thường sampling có kiểm soát.
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces

logging:
  pattern:
    level: "%5p [traceId=%X{traceId:-}, spanId=%X{spanId:-}, messageId=%X{messageId:-}, correlationId=%X{correlationId:-}]"
```

Các biến môi trường phải được cấp từ secret store hoặc môi trường test có kiểm soát; **không thêm password thật vào Git**. OTLP endpoint ở trên chỉ hoạt động khi có collector nhận HTTP traces tại địa chỉ đó; nếu collector chưa chạy, ứng dụng có thể ghi log nhưng exporter gặp lỗi gửi trace. Nếu collector nằm trong container hoặc máy khác, `localhost` phải đổi thành endpoint phù hợp với network thực tế.

`management.tracing.sampling.probability = 1.0` giúp quan sát mọi trace trong bài lab, nhưng có thể tăng chi phí/lượng dữ liệu khi chạy production. Log luôn có `messageId`/`correlationId` là cách hỗ trợ tìm kiếm ngay cả khi trace bị sampling, không export hoặc hết thời gian lưu.

### 5.3. Bật observation rõ ràng trên publisher và listener

Tạo `src/main/java/example/observability/RabbitObservabilityConfiguration.java`:

```java
package example.observability;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RabbitObservabilityConfiguration {
    public static final String EXCHANGE = "obs.orders.events.x";
    public static final String ROUTING_KEY = "orders.created";
    public static final String QUEUE = "obs.orders.created.q";

    @Bean
    DirectExchange observedExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue observedQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding observedBinding(Queue observedQueue, DirectExchange observedExchange) {
        return BindingBuilder.bind(observedQueue)
                .to(observedExchange)
                .with(ROUTING_KEY);
    }

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        template.setMandatory(true);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            SimpleRabbitListenerContainerFactoryConfigurer configurer) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setObservationEnabled(true);
        return factory;
    }
}
```

Ví dụ tạo một topology **dành riêng cho lab**. RabbitMQ `RabbitAdmin` có thể tự khai báo exchange/queue/binding nếu ứng dụng có quyền `configure` thích hợp và cơ chế auto declaration được bật. Trong production, nên phân định owner topology; một tài khoản runtime chỉ có `write`/`read` thường không nên tự tạo tài nguyên. Đừng cấp admin cho ứng dụng chỉ để chạy được demo.

Chúng ta khai báo `RabbitTemplate` riêng để bật `observationEnabled`. Khi làm vậy, cần tự rà soát những tùy chọn Boot auto-config thường áp dụng cho template (retry, converter, returns callback, v.v.) để không vô tình bỏ sót. Trong dự án có sẵn một `RabbitTemplate` được auto-configure, có thể bật observation qua customizer/API phù hợp thay vì tạo bean trùng. Với listener, cấu hình factory qua `SimpleRabbitListenerContainerFactoryConfigurer` nhằm giữ các tùy chọn listener của Boot rồi bật observation.

**Không bật instrumentation trùng:** nếu hệ thống đã dùng Java agent OpenTelemetry hoặc một lớp instrumentation khác cho cùng RabbitTemplate/listener, hãy kiểm tra mô hình spans và tránh tự tạo thêm spans tương đương dẫn tới trùng trace, tăng chi phí hoặc sai quan hệ parent-child.

### 5.4. Điểm khởi động ứng dụng

```java
package example.observability;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ObservabilityDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(ObservabilityDemoApplication.class, args);
    }
}
```

Ví dụ dưới đây dùng HTTP endpoint để bắt đầu một request được instrument bằng Spring MVC, sau đó gửi message vào RabbitMQ. Để truy cập broker local, phải có broker, vhost, account và credentials đã được provisioning đúng; việc bật trace **không tạo** các thông tin đó.

## 6. Publisher: ghi `messageId`, `correlationId` và log đúng ý nghĩa

Tạo `src/main/java/example/observability/OrderPublisher.java`:

```java
package example.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private static final Logger log = LoggerFactory.getLogger(OrderPublisher.class);
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String workflowId) {
        // Demo: payload tĩnh hợp lệ JSON, không chứa thông tin nhạy cảm.
        String eventJson = "{\"eventType\":\"OrderCreated\",\"schemaVersion\":1}";

        try (MDC.MDCCloseable m = MDC.putCloseable("messageId", eventId);
             MDC.MDCCloseable c = MDC.putCloseable("correlationId", workflowId)) {

            log.info("rabbit.publish.attempt exchange={} routingKey={}",
                    RabbitObservabilityConfiguration.EXCHANGE,
                    RabbitObservabilityConfiguration.ROUTING_KEY);

            rabbitTemplate.convertAndSend(
                    RabbitObservabilityConfiguration.EXCHANGE,
                    RabbitObservabilityConfiguration.ROUTING_KEY,
                    eventJson,
                    message -> {
                        MessageProperties props = message.getMessageProperties();
                        props.setMessageId(eventId);
                        props.setCorrelationId(workflowId);
                        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                        props.setHeader("eventType", "OrderCreated");
                        props.setHeader("schemaVersion", 1);
                        return message;
                    });

            // Lệnh gửi trả về chưa chứng minh consumer nhận hoặc broker confirm.
            log.info("rabbit.publish.send_call_returned");
        }
    }
}
```

`MessageProperties.setMessageId(...)` và `setCorrelationId(...)` đi vào AMQP basic properties; tùy instrumentation, các W3C trace headers như `traceparent` được inject riêng vào `MessageProperties.headers`. **Không tự gán `traceparent` bằng một giá trị ngẫu nhiên**: trace context phải được propagator có cấu hình hợp lệ tạo và truyền tiếp.

`MDC.putCloseable` bảo đảm hai trường correlation được xóa sau phạm vi xử lý; **traceId/spanId** do tracing integration quản lý. Nếu log writer chạy trên thread hoặc executor khác với đoạn publisher, MDC là thread-local và **không tự đi theo**: phải có cơ chế context propagation phù hợp thay vì copy MDC thủ công không cleanup.

Lệnh `convertAndSend` hoàn tất chỉ cho biết lần gọi API client đã trả về (hoặc ném exception). Muốn nói “broker accepted”, phải theo dõi **publisher confirm** cho đúng publish attempt; muốn nói “business completed”, phải quan sát consumer/DB theo correlation.

### 6.1. Tạo request để có parent trace

Tạo `src/main/java/example/observability/OrderDemoController.java`:

```java
package example.observability;

import java.util.Map;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/demo/orders")
public class OrderDemoController {
    private final OrderPublisher publisher;

    public OrderDemoController(OrderPublisher publisher) {
        this.publisher = publisher;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.ACCEPTED)
    public Map<String, String> create() {
        String eventId = UUID.randomUUID().toString();
        String workflowId = UUID.randomUUID().toString();
        publisher.publish(eventId, workflowId);
        return Map.of("eventId", eventId, "correlationId", workflowId);
    }
}
```

Request HTTP tạo event ID mới và một workflow ID mới, giúp người học copy hai ID để tìm log. Với một đơn hàng thật, workflow ID có thể được xác lập ở API gateway hoặc saga orchestrator và **phải giữ nguyên** khi các message sau thuộc cùng nghiệp vụ. Ví dụ demo này **chưa có transactional outbox hoặc ghi đơn hàng vào DB**, nên không dùng nó để cam kết “nhận HTTP 202 thì event không thể mất”.

## 7. Consumer: lấy ID từ message properties và gắn MDC

Tạo `src/main/java/example/observability/OrderEventConsumer.java`:

```java
package example.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventConsumer {
    private static final Logger log =
            LoggerFactory.getLogger(OrderEventConsumer.class);

    @RabbitListener(queues = RabbitObservabilityConfiguration.QUEUE)
    public void consume(Message message) {
        MessageProperties props = message.getMessageProperties();
        String messageId = props.getMessageId();
        String correlationId = props.getCorrelationId();

        // Demo: hỗ trợ tìm message thiếu metadata mà không dùng null làm MDC.
        String safeMessageId =
                messageId == null ? "missing" : messageId;
        String safeCorrelationId =
                correlationId == null ? "missing" : correlationId;

        try (MDC.MDCCloseable m = MDC.putCloseable("messageId", safeMessageId);
             MDC.MDCCloseable c = MDC.putCloseable(
                     "correlationId", safeCorrelationId)) {

            log.info(
                    "rabbit.consume.received queue={} eventType={} redelivered={} payloadBytes={}",
                    RabbitObservabilityConfiguration.QUEUE,
                    props.getHeaders().get("eventType"),
                    props.isRedelivered(),
                    message.getBody().length);

            // Demo chỉ minh họa log; ứng dụng thật cần validate,
            // idempotency, transaction DB và logic nghiệp vụ.
            log.info("rabbit.consume.handler_returning");
        }
    }
}
```

Ở chế độ acknowledgement tự động của Spring listener container (thường là `AcknowledgeMode.AUTO`), khi method listener **trả về không lỗi**, container xử lý ACK theo lifecycle của nó. Do đó log `handler_returning` ở ví dụ **không phải** bằng chứng broker đã nhận consumer ACK. Nếu handler ném exception, kết quả requeue/reject/dead-letter còn phụ thuộc container, retry advice và error handler được cấu hình.

Trong ứng dụng thật cần đặt log `business.committed` **sau khi transaction nghiệp vụ commit** hoặc quan sát một trạng thái DB bền vững, không log “processed” ngay sau khi nhận message. Với ngoại lệ không mong đợi, ghi `errorType` và route/vhost/queue liên quan, tránh log nguyên payload hoặc secret.

### 7.1. Tại sao phải dọn MDC?

Thread của `@RabbitListener` có thể được tái sử dụng để nhận các message khác. MDC thường dựa vào **thread-local state**. Nếu consumer A đặt `messageId=evt-101` nhưng không xóa, log xử lý `evt-102` của cùng thread có thể vẫn mang `evt-101`, tạo **false correlation** nguy hiểm.

```java
// ANTI-PATTERN: không xóa MDC.
MDC.put("messageId", messageId);
process(message);
// Nếu process ném exception, thread được reuse và MDC có thể còn giá trị cũ.
```

Thay bằng `try-with-resources` như ví dụ, hoặc `try/finally` khôi phục các giá trị cũ khi có MDC lồng nhau. Chỉ xóa **các key do code đó quản lý**; đừng gọi `MDC.clear()` bừa bãi nếu một instrumentation/tracer khác đang quản lý `traceId`/`spanId` trên cùng thread.

### 7.2. Điều gì xảy ra khi handler gọi `@Async` hoặc một executor?

MDC và nhiều tracing contexts có phạm vi gắn với thread. Nếu listener đưa công việc vào một executor mà không propagate context, các logs ở thread nền có thể mất `traceId`, `messageId` và `correlationId`.

Hướng xử lý:

1. Tách **metadata nghiệp vụ bất biến** (`messageId`/`correlationId`) khỏi trạng thái thread-local.
2. Chuyển các metadata đó tới worker qua command/event object có kiểu rõ ràng.
3. Dùng **context propagation** được Micrometer/Spring hoặc OpenTelemetry hỗ trợ cho executor/task decorator.
4. Tạo span mới cho công việc async (hoặc link tới span nguồn theo semantics) thay vì copy thủ công `spanId` của thread trước.
5. Khi task kết thúc hoặc ném exception, restore/close scope.

Không bao giờ chỉ copy text `traceId` vào MDC rồi tuyên bố đã propagate distributed tracing: exporter/tracer vẫn cần một **active span context hợp lệ**.

## 8. W3C Trace Context đi qua RabbitMQ như thế nào?

Trong HTTP, tracing headers đi qua request headers. Với AMQP 0-9-1, tracing instrumentations có thể **inject** ngữ cảnh vào `MessageProperties.headers` khi publish và **extract** ở listener khi consume.

W3C Trace Context dùng một header như:

```text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
             |  |                                |                |
          version           trace ID          parent span ID    flags
```

- `traceId` dài 16 bytes (32 ký tự hex), cùng một giá trị qua các spans của một trace được nối đúng.
- `spanId` dài 8 bytes (16 ký tự hex), thay đổi theo span; phần parent trong `traceparent` định nghĩa ngữ cảnh được truyền sang chặng nhận.
- `trace-flags` bao gồm sampled bit; không thay thế logic sampling cấu hình của hệ thống.
- `tracestate` có thể bổ sung dữ liệu tracing vendor; `baggage` có thể truyền metadata ứng dụng nhưng **phải quản lý bảo mật và kích thước**.

Việc tracing dùng W3C hay một format khác (ví dụ B3) phụ thuộc **propagator configuration**. Không kỳ vọng đồng thời mọi header luôn có mặt; publisher và consumer cần sử dụng các propagators tương thích. Khi tự republish qua Shovel, Federation, ứng dụng bridge hoặc converter, hãy kiểm tra tracing headers có được bảo toàn hay không; không giả định mọi thành phần trung gian đều giữ lại tất cả headers.

### 8.1. Auto-instrumentation là lựa chọn ưu tiên

Với `RabbitTemplate.setObservationEnabled(true)` và listener container observation enabled, instrumentation có thể tạo span cho publish/receive và dùng configured propagator để truyền context. Với cấu hình Micrometer Tracing/OpenTelemetry phù hợp, log bên trong span có `traceId`/`spanId` được tracing integration đưa vào MDC.

Một luồng HTTP → RabbitMQ → listener nên được kiểm tra bằng bằng chứng:

1. HTTP server span được tạo khi request đến API.
2. RabbitTemplate gửi message với AMQP `messageId`/`correlationId` do app đặt.
3. Tracing propagator inject header khi publish; trong lab có thể quan sát metadata **đã được lọc thông tin nhạy cảm**.
4. Listener nhận được message và tạo consumer observation/span hoặc context liên kết hợp lệ.
5. Các spans được xuất tới cùng backend/collector, có quan hệ parent/child hoặc span links **đúng với semantics phiên bản**.

Nếu chỉ xuất hiện `messageId` mà không có `traceId` trong listener log, có thể chưa bật observation ở consumer, thiếu tracing bridge, khác propagator, mất header ở intermediate service, hoặc logging pattern không đọc đúng MDC keys. Không sửa bằng cách tự sinh một trace ID ngẫu nhiên rồi ghi vào MDC.

### 8.2. Khi cần tự inject/extract context cho một custom bridge

Một bridge không đi qua `RabbitTemplate` được instrument hoặc sử dụng thư viện raw AMQP có thể phải tự gọi propagator. **Chỉ dùng cách thủ công khi luồng đó chưa được instrument tự động**, tránh tạo các headers/spans trùng lặp.

Ví dụ helper Java để sử dụng với một OpenTelemetry SDK/propagator **đã được cấu hình**:

```java
package example.observability;

import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.MessageProperties;

public final class ManualTracePropagation {
    private ManualTracePropagation() {}

    private static final TextMapSetter<MessageProperties> SETTER =
            (properties, key, value) -> properties.setHeader(key, value);

    private static final TextMapGetter<MessageProperties> GETTER =
            new TextMapGetter<>() {
                @Override
                public Iterable<String> keys(MessageProperties properties) {
                    return properties.getHeaders().keySet();
                }

                @Override
                public String get(MessageProperties properties, String key) {
                    Object value = properties.getHeaders().get(key);
                    if (value instanceof String s) {
                        return s;
                    }
                    if (value instanceof byte[] bytes) {
                        return new String(bytes, StandardCharsets.UTF_8);
                    }
                    return value == null ? null : value.toString();
                }
            };

    // Gọi sau khi tạo properties và trước khi thực sự publish.
    public static void inject(OpenTelemetry otel, MessageProperties outgoing) {
        otel.getPropagators().getTextMapPropagator()
                .inject(Context.current(), outgoing, SETTER);
    }

    // Gọi khi nhận để lấy context gốc cho processing span hoặc span link.
    public static Context extract(
            OpenTelemetry otel, MessageProperties incoming) {
        return otel.getPropagators().getTextMapPropagator()
                .extract(Context.current(), incoming, GETTER);
    }
}
```

Helper này có thể lưu thành `ManualTracePropagation.java` trong dự án Java 17+ có OpenTelemetry API và Spring AMQP tương thích. Caller phải truyền **`OpenTelemetry` instance đã cấu hình thực sự** (SDK và propagators), không mặc định lấy một instance no-op. Ví dụ, tại bước publish gọi `ManualTracePropagation.inject(otel, properties)`; tại bước nhận gọi `Context parent = ManualTracePropagation.extract(otel, properties)`. `extract` **chỉ khôi phục context**, không tự tạo một span xử lý consumer; khi cần span, tạo với parent/link phù hợp rồi close scope/end span trong `finally`.

Một ví dụ ngắn về lifecycle của span khi đã có `parent`:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

Tracer tracer = otel.getTracer("example.custom-bridge");
Span span = tracer.spanBuilder("bridge.forward")
        .setSpanKind(SpanKind.PRODUCER)
        .setParent(parent)
        .startSpan();
try (Scope scope = span.makeCurrent()) {
    // Gửi hoặc xử lý nghiệp vụ; log trong active span.
} catch (Exception error) {
    span.recordException(error);
    throw error;
} finally {
    span.end();
}
```

Đoạn này cũng là một **mảnh logic tích hợp**, không phải file Java độc lập; đảm bảo dependency và API OpenTelemetry tương thích. Nếu công việc là consumer hoặc một span async được link, hãy chọn `SpanKind` và parent/link semantics theo mô hình messaging của hệ thống, không tự dùng `PRODUCER` cho mọi thao tác.

### 8.3. Tracing context không được là khóa nghiệp vụ

- Trace có thể bị sampling; một message quan trọng vẫn phải xử lý khi không export trace.
- Một retry hoặc event nghiệp vụ mới có thể nằm trong trace khác; `eventId`/`correlationId` vẫn nên giữ ổn định theo contract.
- `tracestate`/`baggage` có thể chứa dữ liệu do bên khác gửi; phải có allowlist, giới hạn kích thước và không đưa bí mật vào logging.
- Một trace dài có thể hết retention trước khi workflow kéo dài nhiều giờ hoàn thành. Dùng workflow ID để nối nhiều traces khi cần.
- Không phát tán raw `traceparent` từ nguồn chưa xác thực rồi coi trace IDs là một chứng cứ an toàn về nguồn gốc.

## 9. Theo dõi publisher confirms mà không trộn lẫn các ID

Đối với publisher, một dòng `rabbit.publish.send_call_returned` không đủ để biết RabbitMQ đã chấp nhận publish. Nếu yêu cầu reliability, dùng `CorrelationData` và log rõ **một publish attempt**, đồng thời giữ `messageId` bất biến cho logical event.

### 9.1. Ví dụ future confirm theo từng lần publish

Đoạn dưới là method minh họa bổ sung vào `OrderPublisher` phía trên. Nó cần các imports và `RabbitTemplate` đã được khai báo ở ví dụ:

```java
import java.util.UUID;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.slf4j.MDC;

public void publishWithConfirm(String eventId, String workflowId) {
    String attemptId = UUID.randomUUID().toString();
    CorrelationData attempt = new CorrelationData(attemptId);

    try {
        rabbitTemplate.convertAndSend(
                RabbitObservabilityConfiguration.EXCHANGE,
                RabbitObservabilityConfiguration.ROUTING_KEY,
                "{\"eventType\":\"OrderCreated\"}",
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties().setCorrelationId(workflowId);
                    return message;
                },
                attempt);
    } catch (AmqpException sendFailure) {
        // Có thể có lỗi đồng bộ ngay khi thao tác gửi.
        log.error(
                "rabbit.publish.send_failed messageId={} correlationId={} attemptId={} errorType={}",
                eventId, workflowId, attemptId,
                sendFailure.getClass().getSimpleName());
        return;
    }

    attempt.getFuture().whenComplete((confirm, failure) -> {
        // Callback có thể chạy trên thread khác: MDC gốc không tự đi theo.
        try (MDC.MDCCloseable m = MDC.putCloseable("messageId", eventId);
             MDC.MDCCloseable c = MDC.putCloseable("correlationId", workflowId)) {
            if (failure != null) {
                log.warn("rabbit.publish.confirm_failed attemptId={} errorType={}",
                        attemptId, failure.getClass().getSimpleName());
            } else if (confirm != null && confirm.isAck()) {
                boolean unroutable = attempt.getReturned() != null;
                log.info("rabbit.publish.confirm_ack attemptId={} unroutable={}",
                        attemptId, unroutable);
            } else {
                log.warn("rabbit.publish.confirm_nack attemptId={}", attemptId);
            }
        }
    });
}
```

Lưu ý method này là **mảnh code bổ sung** để minh họa API, không phải file biên dịch độc lập:

- `spring.rabbitmq.publisher-confirm-type=correlated` phải bật và ConnectionFactory thực sự hỗ trợ correlated confirms.
- `publisher-returns=true` và `mandatory=true` cần thiết khi muốn phát hiện các message không định tuyến được qua cơ chế returned message, với callback/CorrelationData được tích hợp đúng.
- Broker **ACK confirm** không loại trừ `unroutable=true`. Confirm cho thấy exchange/broker xử lý publish, còn returned message báo không có tuyến đến queue theo semantics mandatory.
- `attempt.getFuture()` hoàn tất không đồng nghĩa consumer đã nhận hoặc ACK. Timeout hoặc lỗi connection có thể khiến **kết quả publish không xác định**; không suy luận chắc chắn “broker không nhận”.
- Log một `attemptId` **riêng** khi retry cùng `eventId` để xác định số lần gửi; không dùng `attemptId` làm ID nghiệp vụ tại consumer.
- Method demo chỉ log kết quả, chưa triển khai durable outbox, bounded in-flight confirms, retry controller hoặc phương án phục hồi khi thiếu confirm. Production cần các thành phần đó theo yêu cầu.

### 9.2. Bảng log điều tra một lần publish

| Hành động | `messageId` | `correlationId` | `attemptId` | Ý nghĩa |
| --- | --- | --- | --- | --- |
| `rabbit.publish.attempt` | `evt-101` | `flow-77` | `att-1` | Ứng dụng bắt đầu gửi. |
| `rabbit.publish.confirm_timeout` | `evt-101` | `flow-77` | `att-1` | **Chưa rõ kết quả** của lần gửi 1. |
| `rabbit.publish.attempt` | `evt-101` | `flow-77` | `att-2` | Retry cùng event logic. |
| `rabbit.publish.confirm_ack` | `evt-101` | `flow-77` | `att-2` | Broker xác nhận lần gửi 2. |
| `rabbit.consume.received` | `evt-101` | `flow-77` | Không bắt buộc | Đích có thể thấy một hoặc hai deliveries. |

Trong trường hợp lần gửi đầu thực sự thành công nhưng confirm thất lạc, retry có thể làm message xuất hiện hai lần. Consumer phải kiểm soát side effect bằng `eventId`/`messageId` và durable idempotency store; **distributed tracing không thay thế chống trùng**.

## 10. Retry, redelivery và dead-letter: giữ cùng sự kiện, ghi rõ lần xử lý

RabbitMQ/Spring AMQP có nhiều cơ chế retry khác nhau. Log phải phân biệt:

1. **Spring Retry tại listener:** có thể gọi lại handler nhiều lần trong **một AMQP delivery**; broker có thể chưa phát lại message.
2. **Broker redelivery:** delivery trước chưa ACK, channel/connection đóng hoặc message requeued; `redelivered` có thể xuất hiện.
3. **TTL/DLX retry queue:** message được dead-lettered qua một hoặc nhiều queues; broker có thể bổ sung `x-death`.
4. **Ứng dụng republish:** code tạo một AMQP message mới để retry hoặc chuyển DLQ; nếu không copy properties/headers, `messageId`/trace context có thể bị mất.

| Tầng retry | ID nên giữ | Thuộc tính quan sát | Sai lầm thường gặp |
| --- | --- | --- | --- |
| Handler retry nội bộ | Cùng logical `eventId` và workflow ID. | Application attempt index từ retry context. | Xem `x-death` như số lần method được gọi. |
| Broker redelivery | Cùng logical `eventId` (nếu publisher đã đặt). | Delivery `redelivered`, channel/consumer khác có thể xuất hiện. | Dùng `deliveryTag` như global message ID. |
| DLX chuyển sang retry/DLQ | Giữ ID nếu cơ chế chuyển message bảo toàn properties; **phải kiểm tra**. | `x-death`, queue/routing changes và headers hiện có. | Cho rằng mọi plugin/bridge luôn giữ tracing headers. |
| Application republish | Giữ logical event ID, tạo **attempt ID mới**. | New producer span và confirm; ghi causation/retry metadata. | Tạo event ID mới cho cùng business event. |

### 10.1. Dòng log minh họa một poison message

```text
service=orders-consumer event=rabbit.consume.received
  messageId=evt-501 correlationId=flow-88
  redelivered=false queue=orders.created.q

service=orders-consumer event=rabbit.consume.failed
  messageId=evt-501 correlationId=flow-88
  errorType=InvalidSchema retryAttempt=1

service=orders-consumer event=rabbit.consume.failed
  messageId=evt-501 correlationId=flow-88
  errorType=InvalidSchema retryAttempt=2

service=orders-observer event=rabbit.dlq.observed
  messageId=evt-501 correlationId=flow-88
  queue=orders.failed.q deathReason=rejected
```

Đây là **log minh họa**: `retryAttempt` và `deathReason` cần được adapter/ứng dụng rút ra từ đúng nguồn; không giả định chúng tự được Spring AMQP đưa vào MDC. Các trường `x-death` có định dạng danh sách metadata theo cơ chế RabbitMQ và không tương đương bộ đếm số lần handler Spring Retry chạy.

### 10.2. Trace qua DLQ có thể bị đứt ở đâu?

Khi broker dead-letter trực tiếp, một phần message properties/headers thường đi theo message đã được chuyển; nhưng khi một **ứng dụng** đọc lỗi rồi xây dựng message mới để republish, tracing headers có thể bị bỏ qua hoặc bị thay đổi. Một số plugin/bridge cũng có transform riêng.

Vì vậy:

- Khi **retry cùng logical event**, giữ `eventId`/`messageId` và workflow `correlationId` theo contract.
- Khi tạo **new processing attempt**, instrumentation có thể tạo span mới; không copy `spanId` của attempt cũ vào span mới.
- Nếu trace continuity không giữ nguyên vì message được xử lý sau nhiều giờ, dùng `correlationId`/event IDs để tìm những traces khác nhau và cân nhắc span links.
- Không phục hồi trace bằng cách sửa một header ngẫu nhiên; dùng propagator và context có tính hợp lệ.
- Quan sát DLQ theo **message ID + queue + death reason + thời gian**, không dùng queue depth làm chỉ báo duy nhất.

### 10.3. Không log “ACK đã hoàn tất” quá sớm

Với manual acknowledgement, `channel.basicAck(deliveryTag, false)` gửi tín hiệu ACK cho delivery trên channel, nhưng delivery tag chỉ có ý nghĩa trên channel ấy. Nếu bạn log trước khi gọi `basicAck`, log “ack_success” là sai; ngay cả khi method `basicAck` trả về, ứng dụng không có một publisher-confirm-like ACK từ broker xác nhận đã xử lý tín hiệu ACK này. Nên dùng tên event như `rabbit.consume.ack_requested` hoặc ghi rõ điểm đo thực tế.

Với `AcknowledgeMode.AUTO`, log cuối method listener vẫn diễn ra **trước bước ACK do container xử lý**. Để chứng minh nghiệp vụ hoàn tất, kiểm tra DB transaction và trạng thái cuối; để quan sát delivery, kết hợp metrics broker về `messages_ready`/`messages_unacknowledged` và lỗi consumer.

## 11. RPC và request-reply: `correlationId` là khóa ghép đúng response

Trong RabbitMQ RPC pattern, một client gửi request có `replyTo` và `correlationId`; response trả về dùng correlation ID tương ứng, cho phép client khớp đúng request đang chờ. `messageId` của response có thể là ID khác request.

```mermaid
sequenceDiagram
    participant C as RPC Client
    participant R as RabbitMQ
    participant S as RPC Server
    C->>R: Request messageId=req-101\ncorrelationId=rpc-77\nreplyTo=reply.q
    R->>S: Deliver request
    S-->>R: Reply messageId=rep-102\ncorrelationId=rpc-77
    R-->>C: Deliver reply
    Note over C: Match pending[rpc-77]\nresponse correlation must match
```

Một pending map minh họa:

```java
ConcurrentMap<String, CompletableFuture<String>> pending =
        new ConcurrentHashMap<>();

String correlationId = UUID.randomUUID().toString();
CompletableFuture<String> result = new CompletableFuture<>();
pending.put(correlationId, result);
try {
    // Gửi request với properties.correlationId = correlationId.
    sendRpcRequest(correlationId);
    String reply = result.get(5, TimeUnit.SECONDS);
    // Log messageId, correlationId, traceId (nếu có) và outcome.
} finally {
    pending.remove(correlationId, result);
}
```

Đây là một **mảnh pseudocode Java** cần imports, `sendRpcRequest` và reply listener của ứng dụng. Callback reply phải đọc đúng correlation ID từ response, lấy đúng future rồi complete nó. Log `rpc.timeout correlationId=...` không chứng minh server chưa thực thi request; reply có thể đến muộn, nên cần timeout policy, cleanup và idempotency.

Đối với Spring `RabbitTemplate.convertSendAndReceive(...)` hoặc reply listener container, hãy tận dụng cơ chế correlation/reply handling của Spring đúng phiên bản thay vì viết lại pending map nếu không cần. Nếu application đã dùng một `correlationId` cho workflow và RabbitTemplate cũng cần ID nội bộ để match RPC, hãy phân biệt/đặt mapping rõ ràng để không làm hỏng request-reply.

## 12. Tìm log theo một sự kiện, workflow hoặc trace

Ba truy vấn có mục đích khác nhau:

| Câu hỏi | Ưu tiên tìm | Sau đó |
| --- | --- | --- |
| “`evt-101` đã đi đâu?” | `messageId=evt-101` hoặc `eventId=evt-101`. | Xem publish attempt, confirm, receive, retry, DLQ và DB outcome. |
| “Quy trình đơn hàng `flow-77` ở đâu?” | `correlationId=flow-77`. | Liệt kê **nhiều message IDs** và nhiều traces trong workflow. |
| “HTTP request này chậm ở span nào?” | `traceId=<trace-id>`. | Dùng trace backend theo spans; đối chiếu message ID và broker metrics. |
| “Tại sao queue bị backlog?” | `queue`, `cluster`, `eventType`, time window. | Metrics ready/unacked, consumer lag, error rates và một tập IDs mẫu. |

Ví dụ truy vấn **giả mã** cho log platform bất kỳ:

```text
service in ("orders-service", "inventory-service")
AND messageId = "evt-101"
ORDER BY timestamp ASC

correlationId = "flow-77"
AND timestamp BETWEEN incident_start AND incident_end

traceId = "4bf92f3577b34da6a3ce929d0e0e4736"
```

Đây không phải cú pháp PromQL, LogQL hay SQL cụ thể; hãy chuyển sang ngôn ngữ query của ELK/OpenSearch, Loki, Datadog hoặc công cụ tương ứng. Khi nối log với trace backend, đảm bảo clocks được đồng bộ để thứ tự timeline gần đúng; timestamp log từ nhiều máy vẫn có thể có sai lệch nhỏ.

### 12.1. Timeline điều tra nên có đủ các ranh giới

```text
T0  HTTP accepted                correlationId=flow-77
T1  Event persisted to outbox    messageId=evt-101
T2  Publish attempt started      attemptId=att-1
T3  Broker confirm ACK           attemptId=att-1
T4  Consumer received            messageId=evt-101
T5  DB transaction committed     messageId=evt-101
T6  Listener method completed    messageId=evt-101
T7  Optional new event emitted   messageId=evt-102, same workflow
```

Các mốc này là **mô hình quan sát mong muốn**, không có nghĩa một bản demo không dùng outbox sẽ tự phát sinh log `outbox.persisted`. Mốc T3 không chứng minh T5; mốc T6 chưa phải xác nhận broker đã nhận ACK; khi network lỗi, một số mốc có thể bị thiếu dù việc xử lý đã xảy ra.

## 13. Kết hợp logs, traces và metrics thay vì chỉ dùng một nguồn

| Loại dữ liệu | Trả lời tốt nhất | Điểm cần lưu ý |
| --- | --- | --- |
| **Logs có IDs** | Message cụ thể đã đi qua những bước nào? Lỗi thuộc loại gì? | Chỉ đáng tin nếu thống nhất contract và không làm lộ dữ liệu. |
| **Distributed traces** | Thời gian nằm ở spans nào? Chặng nào mất propagation? | Sampling, span links và retention có thể làm trace không đầy đủ. |
| **Broker/consumer metrics** | Backlog, throughput, redelivery, confirm latency hoặc resource alarms có tăng không? | Metrics tổng hợp không chứa lịch sử của một event ID riêng. |
| **Business state/outbox ledger** | Đơn hàng đã được commit/tiếp nhận/chuyển trạng thái chưa? | Nguồn sự thật cho kết quả nghiệp vụ, không thay thế logs/metrics. |

Một dashboard tối thiểu nên thể hiện:

- Publish attempt rate, publisher confirm ACK/NACK/timeout rate và confirm latency p95/p99.
- Consumer receive/processing rate, failure/retry rate và duration p95/p99.
- Queue `messages_ready`/`messages_unacknowledged`, oldest pending event age nếu ứng dụng đo được.
- DLQ growth, redelivery, poison message count và số job/replay thất bại.
- CPU, memory, disk alarms, connections/channels, cluster availability/quorum health.
- Tỷ lệ messages thiếu `messageId`/`correlationId` và tỷ lệ tracing headers không được extract khi kỳ vọng có.
- End-to-end business latency, ví dụ từ tạo event tới `InventoryReserved` được commit.

Tên metrics và tập dimensions chính xác phụ thuộc RabbitMQ Prometheus plugin, Micrometer Observation, Spring AMQP version hoặc metrics tự định nghĩa. **Không mặc định** mọi metric trên đều được broker cung cấp với đúng tên này. Những chỉ số như **oldest business event age** và **missing correlation ID rate** thường cần tính tại application hoặc qua ledger.

### 13.1. Tránh bẫy cardinality

Metrics labels như `eventId`, `messageId`, `correlationId` hoặc `traceId` thường có số lượng giá trị **tăng không giới hạn**. Đưa từng ID làm label của Prometheus counter/histogram có thể làm tăng memory, chi phí lưu trữ và thời gian query.

Nên dùng:

```text
# Ví dụ các dimensions có số lượng giá trị hữu hạn:
rabbit_consume_failed_total{
  service="inventory",
  queue="orders.created.q",
  errorClass="InvalidSchema",
  environment="staging"
}

# Không khuyến nghị cho metrics:
rabbit_consume_failed_total{messageId="evt-<mỗi-message-một-ID>"}
```

Ở ví dụ metrics trên, các names chỉ mang tính minh họa; implementation có thể dùng các tên khác. **ID riêng lẻ thuộc logs/traces**, không phải labels phân loại của mọi data point. Các label như `queue`/`routingKey` cũng có thể tạo cardinality cao nếu tài nguyên được tạo động theo từng request/tenant; phải đặt giới hạn theo thiết kế.

### 13.2. Từ metrics quay lại một log và trace

Giả sử alert báo `consumer_error_rate` tăng trên `orders.created.q`. Quy trình:

1. Lấy cửa sổ thời gian, queue, service và `errorType` từ metrics.
2. Lọc logs của consumer cùng queue/time window và lấy một `messageId` mẫu.
3. Tìm toàn bộ logs của `messageId` ở publisher, consumer, retry và DLQ; đối chiếu `correlationId`.
4. Mở trace có `traceId` tương ứng nếu còn được lưu; xem các spans và thời gian từng chặng.
5. Kiểm tra kết quả nghiệp vụ/outbox ledger và trạng thái queue, không kết luận chỉ từ một span màu đỏ.
6. Đối chiếu configuration change, deploy, routing rules hoặc secret rotation cùng thời điểm.

## 14. An toàn dữ liệu, trace sampling và retention

Các ID được dùng để tìm sự kiện không phải là secrets trong mọi hệ thống, nhưng chúng có thể **gián tiếp tiết lộ thông tin** nếu được tạo từ email, số điện thoại, số tài khoản hoặc định danh khách hàng. Ưu tiên UUID/ULID hoặc business ID được đánh giá độ nhạy cảm; tránh đặt payload/PII vào `correlationId`.

| Rủi ro | Mẫu lỗi | Khuyến nghị |
| --- | --- | --- |
| Password/AMQP URI lộ trong log | Log `ConnectionFactory`, `amqp://user:pass@host` hoặc toàn bộ environment. | Redact credentials; không ghi secret trong structured logs/tracing attributes. |
| Payload chứa PII | Log toàn bộ `Message.getBody()` khi consumer lỗi. | Chỉ ghi event type, ID, byte count, schema/error code; payload lỗi vào quarantine được phân quyền. |
| Trace baggage quá rộng | Đưa email/token vào `baggage` rồi forward qua nhiều clusters. | Allowlist, giới hạn kích thước, không truyền secret/PII và kiểm tra trust boundary. |
| Trace context spoofing | Tin mọi incoming trace header như chứng minh caller đã xác thực. | Authentication/authorization ở protocol/API; trace ID chỉ là context quan sát. |
| ID thiếu validation | Một message có `messageId` rất dài/chèn ký tự điều khiển. | Giới hạn độ dài, normalize/escape khi log và đánh dấu invalid metadata. |
| Logging quá nhiều | INFO mỗi retry hoặc payload mỗi message ở hàng trăm nghìn events/giây. | Lựa chọn event levels, sampling có cân nhắc, log lỗi/transition hữu ích. |
| Không đủ trace retention | Workflow chạy 24 giờ nhưng traces chỉ giữ vài giờ. | Sử dụng `correlationId` và durable state để nối các traces, thiết kế lưu trữ phù hợp. |
| Metrics label bùng nổ | Gắn `eventId` vào mọi label. | Giữ cardinality hữu hạn; tra ID bằng logs/traces. |

### Sampling phải tôn trọng khả năng điều tra

Sampling `10%` traces không có nghĩa 90% messages sẽ **không có `messageId`**. Application logs về sự kiện quan trọng có thể vẫn chứa ID, còn spans chỉ được export theo policy. Không đồng nhất **“không tìm thấy trace”** với **“message chưa từng được xử lý”**.

Với hệ thống có yêu cầu audit, đừng chỉ dựa vào sampled trace: cần bảng trạng thái nghiệp vụ, outbox/processed-event store hoặc audit log riêng có quyền truy cập/retention phù hợp.

### Đừng phá ngữ nghĩa log để truy vết thuận tiện

- `rabbit.publish.send_call_returned`: lệnh client hoàn tất, **chưa có confirm**.
- `rabbit.publish.confirm_ack`: broker xác nhận lần gửi, không phải consumer commit.
- `rabbit.consume.received`: consumer nhận delivery, chưa xử lý xong.
- `rabbit.business.committed`: business DB transaction đã commit theo contract.
- `rabbit.consume.handler_returning`: method chuẩn bị trả về, không phải ACK đã được broker xác nhận.
- `rabbit.dlq.observed`: observer đã thấy event ở DLQ, không phải đã xử lý xong.

Tên log mang ý nghĩa kỹ thuật rõ sẽ giúp SRE không xây alert hoặc dashboard từ một khẳng định sai.

## 15. Chẩn đoán các lỗi correlation thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách khắc phục |
| --- | --- | --- |
| Consumer log không có `messageId` | Publisher không set AMQP property; converter/bridge làm mất. | Kiểm tra producer properties và việc bảo toàn khi republish. |
| `messageId` đổi mỗi khi retry | Ứng dụng sinh UUID mỗi attempt cho cùng logical event. | Sinh ID ở outbox/event creation, giữ ổn định khi retry. |
| Nhiều events khác loại dùng cùng `messageId` | Reuse ID event trước cho event mới. | Tạo eventId mới, dùng `correlationId`/`causationId` để liên kết. |
| `correlationId` luôn rỗng | Caller không khởi tạo workflow/RPC correlation. | Định nghĩa boundary tạo ID và propagation contract. |
| Trace ID có ở publisher nhưng mất ở consumer | Observation listener chưa bật, header mất, propagator khác, converter thay header. | Kiểm tra `traceparent` và runtime instrumentation trong lab. |
| Consumer có trace ID mới sau mỗi retry | Async processing context/republish mới hoặc span policy thay đổi. | Tìm theo `messageId`, xem span links và propagation, không ép trace một cây dài. |
| Logs của hai messages có cùng `messageId` dù không liên quan | MDC leak trên listener/executor thread. | `try-with-resources`/`finally`, thêm test thread reuse. |
| Trace ID trên log nhưng backend không có span | Sampling/exporter/collector lỗi hoặc chưa flush. | Kiểm tra exporter, endpoint, sampling và retention. |
| Log có trace ID nhưng listener business state sai | Trace chỉ phản ánh các spans đã ghi nhận. | Kiểm tra DB transaction, ACK, retry, DLQ và event ID. |
| Publisher log “success” nhưng queue rỗng | Chỉ log send call; mandatory returns, binding/exchange sai. | Kiểm tra confirm/return và topology. |
| `CorrelationData.id` giống `correlationId` nhưng log ACK nhầm event | Callback theo attempt được reuse giữa nhiều publish. | CorrelationData riêng mỗi attempt; log cả attemptId và logical eventId. |
| RPC reply tới nhưng caller đã timeout | Client đã xóa pending future hoặc response đến muộn. | Match `correlationId`, cleanup deadline và idempotency. |
| DLQ có message nhưng không thấy cùng trace | Properties không giữ, sampling/retention, republish thiếu propagation. | Tra `messageId`/`correlationId`, kiểm tra từng hop. |
| Dashboard chậm do metrics quá nhiều time series | ID ngẫu nhiên dùng làm metric tag. | Loại high-cardinality labels, chuyển IDs sang logs/traces. |
| Logs lộ dữ liệu khi tracing bật | Baggage, raw payload hoặc headers được log tự động quá rộng. | Redaction, allowlist, giới hạn quyền truy cập và retention. |

### Quy trình 5 bước khi một message “mất dấu”

1. **Bắt đầu từ `eventId`/`messageId`** được ghi vào outbox hoặc trả về từ API. Nếu không có, dùng workflow `correlationId` và thời gian.
2. Tìm publish attempts, confirm ACK/NACK/timeout và mandatory returns; phân biệt broker nhận với định tuyến.
3. Tìm receive logs ở queue đúng vhost, kiểm tra redelivery, retries, exception và terminal DLQ.
4. Mở trace từ log tương ứng để xem spans; nếu trace đứt, kiểm tra context propagation hoặc dùng workflow ID nối nhiều traces.
5. Xác minh DB/outbox state và trạng thái business cuối. Nếu vẫn thiếu, tiếp tục qua broker metrics/topology/network, không kết luận “message bị RabbitMQ xóa” khi chưa có bằng chứng.

## 16. Ma trận kiểm thử correlation và distributed tracing

Sử dụng RabbitMQ test riêng, có thể khởi chạy qua Testcontainers hoặc container local. Với các ca cố tình ngắt connection, lỗi schema hoặc tắt collector, **không chạy trên production**. Mỗi ca dùng `eventId` riêng và timeout hữu hạn thay vì `Thread.sleep` cố định.

| Ca | Hành động | Điều cần chứng minh |
| --- | --- | --- |
| **T1 — Publish bình thường** | Tạo `evt-101` và `flow-77`; gửi vào exchange với routing hợp lệ. | Message properties ở consumer chứa đúng cả hai ID; logs có cùng giá trị. |
| **T2 — Trace HTTP → RabbitMQ** | Gọi `POST /demo/orders` khi observation đang bật. | Logs publisher/consumer có tracing context liên kết hợp lệ; backend thấy spans theo semantics đã cấu hình. |
| **T3 — Không có trace export** | Tắt collector hoặc tạm giảm sampling trong lab. | Message vẫn xử lý; vẫn có `messageId`/`correlationId` để tìm log. |
| **T4 — Publish confirm** | Publish với `CorrelationData` riêng. | Log attempt ID và confirm result; không gán nhãn consumer completed cho confirm ACK. |
| **T5 — Unroutable** | Dùng routing key không có binding, bật mandatory + returns. | Phân biệt returned message và publisher confirm; ghi đúng outcome. |
| **T6 — Replay cùng event** | Gửi lại `evt-101` sau timeout ở publisher. | Cùng logical ID, attempt IDs khác; consumer chống side effect trùng. |
| **T7 — Redelivery** | Trong lab, đóng consumer connection trước ACK. | Log đúng event ID với `redelivered` thích hợp; không dùng delivery tag làm ID toàn cục. |
| **T8 — Spring Retry** | Handler cố ý lỗi tạm thời rồi thành công. | Retry attempt tại ứng dụng được đếm riêng; không suy từ `x-death`. |
| **T9 — Terminal DLQ** | Gửi poison event vào queue có retry/DLX phù hợp. | `messageId`/workflow ID theo contract xuất hiện trong log observer DLQ; không loop vô hạn. |
| **T10 — Republish qua bridge** | App đọc A, publish lại B. | Trace headers được kiểm tra/inject lại khi cần; logical event ID không bị đổi. |
| **T11 — Async executor** | Listener chuyển work sang thread pool. | Context propagation hoạt động; không leak MDC sang event kế tiếp. |
| **T12 — RPC timeout** | Server trả reply muộn hơn client deadline. | Log theo đúng correlation ID, pending map cleanup, không match nhầm response. |
| **T13 — Sampling** | Giảm xác suất tracing export. | Missing trace không được diễn giải là missing message; logs/event state vẫn tra cứu được. |
| **T14 — Security** | Gửi payload có dữ liệu giả trông giống secret/PII. | Không log raw body/credentials; trace baggage được lọc. |
| **T15 — Metrics cardinality** | Gửi nhiều event IDs độc nhất. | Không tạo Prometheus time series mới trên mỗi event ID. |
| **T16 — Multi-instance** | Chạy hai consumers cùng queue test. | Mỗi delivery có `messageId` đúng, không nhầm correlation do MDC/thread reuse. |
| **T17 — Missing metadata** | Gửi message cố ý không có `messageId`. | Consumer báo `missing`/invalid metadata theo policy, không nhận nhầm ID từ message trước. |
| **T18 — Long workflow** | Hai events thuộc `flow-77` được phát ở hai thời điểm khác nhau. | Có thể có hai trace IDs nhưng vẫn tra được theo workflow `correlationId`. |

### 16.1. Unit test vòng đời MDC

Ví dụ JUnit 5 kiểm tra một key do ứng dụng quản lý được xóa khi rời scope:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;

class MdcScopeTest {
    @Test
    void shouldRemoveMessageIdAfterScope() {
        MDC.remove("messageId");
        try (MDC.MDCCloseable scope =
                MDC.putCloseable("messageId", "evt-test-101")) {
            assertEquals("evt-test-101", MDC.get("messageId"));
        }
        assertNull(MDC.get("messageId"));
    }
}
```

Test này xác minh logic MDC đơn giản, không thay thế integration test để kiểm tra tracing headers khi RabbitMQ gửi qua thread khác. Khi một phần code đã đặt giá trị trước đó cho cùng key, cần cơ chế **restore previous value** thay vì chỉ xóa, tùy cách kết hợp các scopes.

### 16.2. Từ broker tới business result: chờ điều kiện

Một integration test đáng tin cậy nên chờ kết quả có thể quan sát của **đúng event ID**:

```java
String eventId = UUID.randomUUID().toString();
String workflowId = UUID.randomUUID().toString();
publisher.publish(eventId, workflowId);

await().atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() ->
                assertThat(processedEventRepository.existsByEventId(eventId))
                        .isTrue());
```

Đây là đoạn tích hợp giả định có Awaitility, AssertJ, repository và publisher của ứng dụng; **không** phải test độc lập trong demo không lưu DB. Nếu `@RabbitListener` chạy trên thread/transaction khác, fixture cần được commit trước khi publish; tránh `@Transactional` test giữ dữ liệu chưa commit khiến consumer không thấy.

Assertion trên chứng minh event đã được ghi nhận bởi repository theo logic của ứng dụng, **không** tự chứng minh publisher confirm hoặc trace export đã thành công. Muốn kiểm tra các điều kiện ấy, tạo assertions riêng trên future confirm và spans/headers tương ứng.

## 17. Thực hành hoàn chỉnh với bài demo

### Bước A — Chuẩn bị môi trường

1. Chuẩn bị RabbitMQ broker test (có thể dùng Docker/Testcontainers) với `vhost` và service account đã provision. Các user/permissions phải cho phép demo **khai báo topology** và publish/consume trong môi trường lab; production dùng owner riêng.
2. Khai báo các dependencies Maven/Gradle ở mục 5, cấu hình `application.yml` tương ứng.
3. Nếu có OpenTelemetry Collector tại HTTP OTLP endpoint, bật nó và kiểm tra receiver; nếu không có, vẫn có thể thử logs nhưng **không thể xác nhận trace backend đã nhận spans**.
4. Chạy `ObservabilityDemoApplication` với Java 17+ và các biến `RABBITMQ_USERNAME`, `RABBITMQ_PASSWORD` được cấp an toàn.

### Bước B — Gửi sự kiện và tìm log

Tại terminal được phép gọi API local:

```bash
curl --fail --silent --show-error --request POST \
  http://localhost:8080/demo/orders
```

Response minh họa:

```json
{
  "eventId": "a95a75c1-7915-4f8c-8d89-a6a08a1552db",
  "correlationId": "fbe8c8e5-a701-4e1a-ae46-3c9cb6c0bf4b"
}
```

Tìm log có hai ID này:

- `rabbit.publish.attempt` và `rabbit.publish.send_call_returned` ở HTTP/publisher.
- `rabbit.consume.received` và `rabbit.consume.handler_returning` ở listener.
- `traceId`/`spanId` trong log khi Micrometer Tracing và observation đang hoạt động đúng, với sampling phù hợp.

Thứ tự thời gian có thể thay đổi nhẹ do xử lý bất đồng bộ. Nếu có collector/tracing backend, kiểm tra các spans HTTP publish/consume và quan hệ propagation; đừng chỉ thấy một trường `traceId` trong text rồi kết luận exporter đã chạy đúng.

### Bước C — Thử thay đổi failure modes

1. **Sai routing key:** chỉ trong lab, gửi key không có binding và quan sát returned/confirm riêng biệt.
2. **Consumer lỗi schema:** tạo một message test không hợp lệ, đi qua retry/DLQ có giới hạn; đối chiếu `messageId` và `correlationId`.
3. **Mất connection:** ngắt connection consumer test khi còn delivery chưa ACK, xem redelivery và idempotency.
4. **Bridge A → B:** tái publish cùng event sang cluster B, kiểm tra giữ business IDs và trace propagation qua serializer.
5. **Thread pool:** xử lý một phần việc trên executor; nếu mất trace context, bổ sung task context propagation và test MDC cleanup.
6. **Sampling:** giảm xác suất sample, xác nhận khả năng tìm logs theo event ID không phụ thuộc việc có trace hoàn chỉnh.

### Bước D — Báo cáo kết quả không lộ dữ liệu

Với mỗi case, ghi:

| Trường bằng chứng | Ví dụ |
| --- | --- |
| `eventId` và `correlationId` | `evt-test-101` / `flow-test-77` |
| Publisher outcome | `attemptId`, confirm ACK/NACK/unknown, returned hay không |
| Consumer outcome | Queue/vhost, received/redelivery, DB commit, retry/DLQ |
| Trace outcome | Có traceId? Span có được export không? Có đúng parent/link semantics không? |
| Độ trễ | Produce→receive→business commit, p95 nếu thực hiện nhiều mẫu |
| Rủi ro bảo mật | Có secret/PII bị log ra không? Có high-cardinality metric label không? |

Không gửi nguyên file environment, thông tin xác thực, raw payload nhạy cảm hoặc một URL chứa password kèm báo cáo.

## 18. Checklist đưa observability vào production

### Contract và instrumentation

- [ ] Publisher tạo `messageId`/logical `eventId` ổn định cho sự kiện và một `correlationId` có ý nghĩa với workflow/RPC.
- [ ] Các event **mới** có messageId mới; retry cùng event giữ ID cũ.
- [ ] AMQP `MessageProperties` chứa IDs trước publish; bridge/republish không vô tình xóa chúng.
- [ ] Micrometer/OpenTelemetry instrumentation được bật ở những producer/consumer cần trace; không bị double instrumentation.
- [ ] Configured trace propagators tương thích giữa services, bao gồm nơi dùng non-Spring client hoặc Shovel/Federation.
- [ ] Span semantics phản ánh publish/consume, async task và links thích hợp; không reuse `spanId` thủ công.
- [ ] MDC có scope/cleanup, được propagate đúng qua executor khi cần.
- [ ] Sampling/exporter/collector có kiểm thử, đồng thời khả năng tìm business IDs vẫn tồn tại khi trace không được lưu.

### Logging, metrics và reliability

- [ ] Event names phân biệt send call, publisher confirm, returned, receive, DB commit, ACK requested và DLQ observed.
- [ ] Log có cluster/vhost/queue, event type, error class và thời điểm đủ để lập timeline.
- [ ] Publisher confirms được ánh xạ theo **attempt ID**, không nhầm với application correlation ID.
- [ ] Có xử lý unknown publish outcome, retries, durable idempotency và terminal DLQ.
- [ ] Số lần Spring Retry, broker redelivery và `x-death` được diễn giải đúng nguồn.
- [ ] Metrics gồm publish/consume rate, confirm latency, DLQ, ready/unacked, resource alarms và business freshness.
- [ ] IDs có cardinality cao **không** được gắn làm metrics labels.
- [ ] Alert liên kết tới một log query/trace theo các fields cố định.

### Bảo mật và vận hành

- [ ] Không log password, tokens, AMQP URI credential, private key hoặc payload/PII đầy đủ.
- [ ] Dữ liệu trong `baggage`, `tracestate` và message headers được kiểm soát qua ranh giới tin cậy.
- [ ] Logs/traces/metrics có quyền truy cập, retention, redaction và quy trình xóa phù hợp.
- [ ] CI/staging đã test missing IDs, retry, DLQ, cross-cluster forwarding, concurrent consumers và MDC cleanup.
- [ ] SRE có runbook tìm một message bằng ID, theo workflow và theo trace, rồi xác minh business state.

## 19. Câu hỏi tự kiểm tra

1. RabbitMQ có tự sinh `messageId` cho mọi message không? Nếu không, ai nên đặt nó?
2. Vì sao `messageId` và `correlationId` không nên được hiểu là hai tên của cùng một khái niệm?
3. Một workflow có ba events khác nhau nên có bao nhiêu logical event IDs và bao nhiêu workflow correlation IDs?
4. `traceId` khác `spanId` ra sao? Vì sao không copy `spanId` khi tạo một consumer span mới?
5. `traceparent` được truyền qua đâu trong AMQP 0-9-1?
6. Vì sao consumer và publisher cần cấu hình tracing propagator tương thích?
7. Nếu một trace bị sampling, bạn còn cách nào tìm ra các logs liên quan cùng sự kiện?
8. `CorrelationData.id` là định danh gì? Nó có bắt buộc bằng AMQP `correlationId` không?
9. Broker confirm ACK có chứng minh message đã vào queue đích hoặc consumer đã commit DB không?
10. Nếu publisher mất confirm và retry cùng `eventId`, tại sao consumer vẫn cần idempotency?
11. Với Spring `@RabbitListener`, vì sao log cuối method không có nghĩa broker đã nhận ACK?
12. `MDC.putCloseable` giúp tránh lỗi nào khi listener thread được tái sử dụng?
13. Vì sao một `@Async` task có thể mất `traceId` dù listener trước đó có trace?
14. `redelivered` và `x-death` phản ánh các sự kiện nào? Có thể dùng chúng để đếm mọi Spring Retry attempts không?
15. Khi ứng dụng tự republish vào retry queue, những thông tin nào dễ bị mất nếu tạo message mới không copy properties/headers?
16. Một RPC response đến muộn sau timeout phải được match theo trường nào để không gán nhầm future?
17. Tại sao một workflow dài ngày có thể cần nhiều traces nhưng vẫn giữ một `correlationId` nghiệp vụ?
18. Vì sao log có `traceId` không đồng nghĩa trace backend chắc chắn đã lưu span?
19. Vì sao không đưa `messageId`/`traceId` làm label của tất cả Prometheus metrics?
20. Khi điều tra một message không thấy consumer log, nên kiểm tra những ranh giới nào trước khi kết luận RabbitMQ làm mất message?

**Tiêu chí hoàn thành:** người học đặt và giữ đúng `messageId`, `correlationId` và logical `eventId` trong Java/Spring AMQP; sử dụng MDC và Micrometer/OpenTelemetry trace context để nối logs giữa publisher, broker và consumer; phân biệt publisher confirm, ACK và kết quả nghiệp vụ; truy vết đúng khi retry/redelivery/DLQ/RPC; kết hợp logs–traces–metrics mà không tạo high-cardinality labels hoặc làm lộ dữ liệu nhạy cảm. Chỉ xem observability thành công khi có thể truy từ **một event ID đến từng ranh giới kỹ thuật và trạng thái nghiệp vụ thực**, không chỉ khi dashboard có vài spans hoặc queue depth bằng không.
