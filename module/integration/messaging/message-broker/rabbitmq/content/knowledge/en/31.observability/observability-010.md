# Theo dõi listener Spring bằng Micrometer và cơ chế observation phù hợp

## 1. Mục tiêu và tình huống thực tế

Trong chương **Quan sát hệ thống** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**, chúng ta học cách xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding và routing, gửi nhận qua Java/Spring AMQP; xử lý publisher confirms, consumer acknowledgement, retry, dead-lettering, quorum queues, giới hạn tải, bảo mật và vận hành cluster.

Ở production, việc **message đã vào RabbitMQ** không đồng nghĩa với **listener Java đã xử lý thành công**. Một queue có thể tăng độ sâu dù broker khỏe; listener có thể còn đăng ký consumer nhưng thread đang bị chặn ở database; lỗi có thể bị retry rồi chuyển DLQ; message đã được ack nhưng side effect nghiệp vụ vẫn không đúng.

Hãy xét dịch vụ `order-worker`:

- Exchange `shop.events` route tới quorum queue `shop.orders.work`.
- Spring Boot chạy `@RabbitListener(id="orders-handler", queues="shop.orders.work")`.
- Listener validate JSON, kiểm tra idempotency, ghi database, gọi một service phụ và chỉ coi là thành công khi nghiệp vụ đã commit.
- Retry/backoff có thể làm một message được xử lý nhiều lần; kết nối RabbitMQ có thể bị ngắt, listener container tự khôi phục.
- Hệ thống vận hành cần biết **tốc độ xử lý, thời gian xử lý, lỗi, retry, backlog, unacked, redelivery và trace đi qua producer → broker → consumer**.

Bài này dùng **Micrometer metrics**, **Micrometer Observation** và **Micrometer Tracing** để thấy hoạt động phía Spring listener, rồi đối chiếu với RabbitMQ broker metrics. Không nhầm việc instrument Java method với việc đo trực tiếp nội dung queue.

### 1.1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **Micrometer Timer truyền thống** của Spring AMQP với **Micrometer Observation** mới dùng cho cả metric và trace.
2. Nhận diện chính xác metric names/tags: `spring.rabbitmq.listener` (legacy) khác `spring.rabbit.listener` (Observation).
3. Bật Observation trên `SimpleRabbitListenerContainerFactory`, `DirectRabbitListenerContainerFactory` và `RabbitTemplate` qua Spring Boot properties hoặc Java configuration.
4. Triển khai Prometheus endpoint bằng Actuator và đọc `count`, `rate`, thời gian trung bình, p95/p99 khi có histogram.
5. Hiểu vì sao `@RabbitListener` id ổn định và các low-cardinality tags quan trọng đối với chi phí metrics.
6. Cấu hình `RabbitListenerObservationConvention` để thêm nhãn cố định, tránh message ID/order ID/tenant ID động gây cardinality explosion.
7. Theo dõi distributed trace giữa `RabbitTemplate` publisher và `@RabbitListener` consumer, nắm giới hạn sampling/context propagation.
8. Kết hợp **broker queue depth/Unacked/redelivery/consumer count** với **listener duration/errors** để tìm bottleneck.
9. Đo retry, DLQ, idempotency, publisher confirms và hiệu năng nghiệp vụ bằng counters/timers riêng khi built-in observation không đủ.
10. Kiểm thử instrumentation, xử lý batch listener, tránh double-count, và viết alert/runbook có ý nghĩa cho vận hành.

> **Phạm vi:** Spring AMQP 3.0+ có Observation cho `RabbitTemplate` và listener containers. Cách cấu hình phụ thuộc Spring Boot 3.x/4.x và AMQP 0-9-1; không trộn với Generic AMQP 1.0 hoặc RabbitMQ AMQP 1.0 client mới. Bài đối chiếu tài liệu Spring AMQP 4.x và Spring Boot hiện hành; luôn pin phiên bản thực tế khi triển khai.

## 2. Observability có nhiều nguồn dữ liệu

### 2.1. Ba tín hiệu và hai góc nhìn

**Metrics** là dữ liệu số được gom theo khoảng thời gian (lượt gọi/giây, độ trễ, số lỗi, queue depth).

**Traces** là các spans liên kết để theo dõi một yêu cầu/sự kiện qua nhiều dịch vụ, có thể quan sát đường đi producer → messaging → consumer → DB.

**Logs** ghi sự kiện/ngoại lệ chi tiết, giúp tìm `eventId`, nguyên nhân retry hoặc kết quả xử lý. Logs phải redacted và có trace ID để nối với trace khi có thể.

RabbitMQ có hai vantage points:

```mermaid
flowchart LR
    P["Order API / RabbitTemplate"] -->|"AMQP publish"| B["RabbitMQ broker / quorum queue"]
    B -->|"AMQP deliver"| L["@RabbitListener"]
    L --> DB["Business DB / API"]
    P -.-> M1["Micrometer template observation"]
    L -.-> M2["Micrometer listener observation"]
    B -.-> M3["rabbitmq_prometheus broker metrics"]
    M1 --> O["Prometheus / Tracing backend"]
    M2 --> O
    M3 --> O
    DB -.-> M4["DB / application metrics"]
    M4 --> O
```

- **Micrometer ở Spring app:** thời gian listener invocation, số lần gọi, trace context, metrics tự định nghĩa quanh business code.
- **Prometheus plugin của RabbitMQ broker:** số Ready/Unacked, publishes, deliveries, acknowledgements, redeliveries, connections, queue/cluster state, resource alarms.
- **Ứng dụng/DB:** thời gian thực thi transaction, số đơn thực sự hoàn tất, retry/backoff, duplicates bị chặn, kết quả downstream.

**Không có một metric duy nhất phản ánh đầy đủ end-to-end delivery.**

### 2.2. Tại sao “listener xử lý nhanh” chưa chắc queue khỏe?

Ví dụ:

```text
Publisher:             120 messages/second
Spring listeners:        80 invocations/second
Mean listener duration:  0.12 second
Broker ready:           tăng +40 messages/second
Broker unacked:         có thể tới prefetch x consumers
Consumer redelivery:    thấp
```

Listener latency có thể “đẹp”, nhưng **throughput vẫn thấp hơn input**, nên backlog tiếp tục tăng. Ngược lại, listener invocation rate tăng bất thường có thể là **requeue loop**, không phải số đơn hàng thành công tăng.

### 2.3. Bảng chẩn đoán nhanh

| Tín hiệu | Đọc từ đâu? | Diễn giải đúng |
| --- | --- | --- |
| Listener duration p95 | Micrometer trong Spring | Thời gian xử lý của listener/invocation theo instrumentation |
| Listener invocation rate | Timer count/rate | **Số lần gọi**, không phải số event IDs duy nhất |
| Business completed count | Counter do ứng dụng định nghĩa | Số nghiệp vụ thành công, cần định nghĩa tránh double count |
| Queue `messages_ready` | RabbitMQ broker | Message đang sẵn sàng giao, không bao gồm Unacked |
| Queue `messages_unacked` | RabbitMQ broker | Message giao cho consumer nhưng chưa ack |
| Queue total depth | RabbitMQ broker | Ready + Unacked theo semantics queue |
| Redelivered messages rate | RabbitMQ broker | Hàng được giao lại; có thể do timeout/crash/requeue |
| DLQ depth | RabbitMQ broker | Tồn đọng dữ liệu lỗi, cần business review |
| Publisher confirms/returns | RabbitTemplate/Java Client + app counters | Phân biệt broker accept và không route |
| Trace producer→consumer | Micrometer Tracing + collector | Theo dõi đường đi đã được sampling, không phải chứng nhận delivery đầy đủ |

## 3. Hai chế độ Spring AMQP: Micrometer Timer vs Micrometer Observation

### 3.1. Legacy Micrometer Timer (`spring.rabbitmq.listener`)

Từ Spring AMQP 2.2, listener containers tạo và cập nhật Micrometer `Timer` khi classpath có Micrometer và ApplicationContext có đúng một `MeterRegistry` phù hợp.

Tên meter **legacy**:

```text
spring.rabbitmq.listener
```

Các tags điển hình:

| Key | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `listenerId` | `orders-handler` | Id/bean name của listener container |
| `queue` | `shop.orders.work` | Queue name (hoặc danh sách queue trong consumer batch) |
| `result` | `success`, `failure` | Kết quả listener invocation |
| `exception` | `none`, `ListenerExecutionFailedException` | Nhãn exception theo container |

Spring AMQP duy trì timer cho successful/failed listener invocations. Có thể tắt bằng `micrometerEnabled=false` trên container và thêm tags bằng `micrometerTags`.

**Giới hạn:** Chế độ này tạo **metrics**, không tự cấu thành pipeline tracing/span context đầy đủ của Micrometer Observation.

### 3.2. Micrometer Observation (`spring.rabbit.listener`)

Spring AMQP 3.0+ hỗ trợ Observation cho `RabbitTemplate` và listener containers. Khi bật `observationEnabled=true`:

- Framework tạo Observation cho quá trình publish/listener theo instrumentation tương ứng.
- Observation có thể đi qua **metrics handlers** (Timer) và **tracing handlers** (spans) nếu `ObservationRegistry` được cấu hình.
- **Legacy Micrometer Timers của container bị tắt** để tránh hai timer cùng đo listener invocation.
- Có thể cấu hình `RabbitListenerObservationConvention` cho key-values và contextual name.
- Khi dùng annotated listeners, bật Observation trên **container factory** (hoặc properties Boot tương ứng).

Metric/tên span **Observation** cho listener:

```text
spring.rabbit.listener
spring.rabbit.listener.active   # long task timer
```

Low-cardinality keys trong tài liệu Spring AMQP hiện hành:

| Key | Giá trị | Lưu ý |
| --- | --- | --- |
| `messaging.destination.name` | Tên queue listener gắn vào | Tên queue cố định/đã quản lý |
| `spring.rabbit.listener.id` | Id của listener | Nên ổn định qua deploys |

Trace span mặc định có thể có thêm high-cardinality information như delivery tag `messaging.rabbitmq.message.delivery_tag`; **không đưa delivery tag vào metrics labels**.

### 3.3. Bảng so sánh cần ghi nhớ

| Tiêu chí | Legacy Micrometer Timer | Micrometer Observation |
| --- | --- | --- |
| Xuất hiện từ | Spring AMQP 2.2 | Spring AMQP 3.0 |
| Bật khi | Micrometer + `MeterRegistry` phù hợp, container timers enabled | `observationEnabled=true` trên template/container factory |
| Listener meter | `spring.rabbitmq.listener` | `spring.rabbit.listener` |
| Tags mặc định | `listenerId`, `queue`, `result`, `exception` | `messaging.destination.name`, `spring.rabbit.listener.id`; thêm tags theo convention |
| Traces | Không trực tiếp từ Timer | Có thể tạo spans qua tracing handlers |
| Kết hợp | Khi bật Observation thì legacy timer của container bị tắt | Không cộng hai nhóm metrics như thể là cùng một metric |
| Tuỳ biến | `micrometerTags`/`micrometerEnabled` | `RabbitListenerObservationConvention` |
| Phù hợp | Hệ thống đang dùng legacy dashboard, chỉ cần listener timers | Hệ thống muốn thống nhất metrics+tracing và context propagation |

**Sai lầm dễ gặp:** bật `spring.rabbitmq.listener.simple.observation-enabled=true`, sau đó dashboard vẫn query `spring_rabbitmq_listener_seconds_count` rồi kết luận listener không xử lý. Có thể thực tế metric đã chuyển sang `spring_rabbit_listener_seconds_count`.

### 3.4. Không tự trộn cả hai trong báo cáo

Khi migration:

1. Ghi nhận RabbitMQ/Spring AMQP/Boot versions hiện có.
2. Lưu tên metrics và labels của dashboard đang dùng.
3. Bật Observation trên staging/nhóm canary.
4. Tạo query tương ứng `spring.rabbit.listener`; không dùng lại bộ labels legacy một cách máy móc.
5. Xác nhận app exporter có timer mới; kết hợp business counters để tránh mất tín hiệu lỗi.
6. Cập nhật Grafana/alert rules rồi mới rollout toàn bộ.

**Không cộng các `_count` của hai meter families** vào tổng throughput trong giai đoạn rollout hỗn hợp; có thể đếm gộp sai vì các pod đang dùng chế độ khác nhau.

## 4. Spring Boot dependencies: metrics, tracing và exporter là những phần riêng

### 4.1. Chọn starter đúng theo Spring Boot/AMQP

Ví dụ cho **Spring Boot 3.x với RabbitMQ AMQP 0-9-1**:

```xml
<!-- pom.xml: phiên bản do Spring Boot BOM quản lý -->
<dependencies>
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
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
</dependencies>
```

Với **Spring Boot 4.x**, RabbitMQ AMQP **0-9-1** starter là `spring-boot-starter-rabbitmq`; `spring-boot-starter-amqp` ở Boot 4 có thể là generic **AMQP 1.0**, vì vậy không thay starter dựa vào tên một cách mù quáng. Cần đối chiếu Boot documentation tương ứng.

**Tránh nhầm hệ sinh thái:**

| Giao thức/integration | Listener thường dùng | Cấu hình |
| --- | --- | --- |
| RabbitMQ AMQP 0-9-1, Spring Rabbit | `@RabbitListener` | `spring.rabbitmq.*` |
| RabbitMQ Streams qua Spring Rabbit stream | Stream listener container | `spring.rabbitmq.listener.stream.*` và thư viện stream phù hợp |
| Generic AMQP 1.0 (Boot 4) | `@AmqpListener` | `spring.amqp.*` |
| RabbitMQ-specific AMQP 1.0 (Boot 4) | API/containers riêng | `spring.amqp.rabbitmq.*` |

Mẫu ở bài này chỉ cho Spring AMQP **0-9-1** trừ những mục nói rõ stream.

### 4.2. Nếu muốn distributed tracing

Thêm bridge cho **Micrometer Tracing** và exporter theo stack sử dụng, ví dụ Boot 3.x:

```xml
<!-- Thêm khi muốn spans gửi tới OpenTelemetry Collector -->
<dependency>
  <groupId>io.micrometer</groupId>
  <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>
<dependency>
  <groupId>io.opentelemetry</groupId>
  <artifactId>opentelemetry-exporter-otlp</artifactId>
</dependency>
```

Dùng các versions do Boot BOM quản lý. Cấu hình OTLP endpoint/auth/trust theo triển khai, không hardcode token. Có Micrometer Observation **không tự đồng nghĩa** đã có collector/exporter hoặc spans được gửi đi.

### 4.3. Kiến trúc triển khai quan sát

```mermaid
flowchart TB
    A["Spring Rabbit application"]
    A --> T["@RabbitListener + observationEnabled"]
    A --> P["RabbitTemplate + observationEnabled"]
    T --> REG["Micrometer ObservationRegistry"]
    P --> REG
    REG --> MET["MeterRegistry / Actuator Prometheus"]
    REG --> TR["Micrometer Tracing Bridge"]
    TR --> OT["OpenTelemetry Collector / Tempo / Jaeger"]
    MET --> PROM["Prometheus"]
    B["RabbitMQ Broker"] --> PLG["rabbitmq_prometheus /metrics"]
    PLG --> PROM
    PROM --> GRAF["Grafana + alerting"]
    OT --> GRAF
```

App metrics và broker metrics là **hai scrape targets** có tên/labels khác nhau, không phải một exporter duy nhất.

## 5. Bật Observation bằng `application.yml`

### 5.1. Mẫu Spring Boot dùng SimpleMessageListenerContainer

```yaml
spring:
  application:
    name: orders-worker
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: /shop

    listener:
      type: simple
      simple:
        observation-enabled: true
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 6
        prefetch: 16

    template:
      observation-enabled: true
      mandatory: true
    publisher-confirm-type: correlated
    publisher-returns: true

management:
  endpoints:
    web:
      exposure:
        # Lab only. Production giới hạn bằng mạng + Spring Security.
        include: health,info,metrics,prometheus
  metrics:
    tags:
      application: orders-worker
  tracing:
    sampling:
      probability: 0.1
```

**Giải thích:**

- `spring.rabbitmq.listener.simple.observation-enabled=true`: bật Observation cho default simple listener factory do Spring Boot auto-configure.
- `spring.rabbitmq.template.observation-enabled=true`: quan sát quá trình gửi bằng RabbitTemplate.
- `acknowledge-mode=auto` của Spring container **không** phải broker autoAck: container ack sau xử lý thành công theo cấu hình.
- `management.endpoints.web.exposure.include` mở actuator endpoints phù hợp; **không** public `/actuator/metrics` hoặc `/actuator/prometheus` ra Internet không kiểm soát.
- `management.tracing.sampling.probability` điều khiển sampling spans, **không** mặc nhiên giảm tần suất thu thập metrics.
- `publisher-confirm-type`/`publisher-returns` phục vụ reliability, **không tự sinh** business-level confirmed/returned counters đủ để đo mất message.

Cấu hình host/port không dùng TLS ở lab; production cần AMQPS, truststore/SAN verification, secrets và quyền runtime thích hợp.

### 5.2. Nếu dùng DirectMessageListenerContainer

```yaml
spring:
  rabbitmq:
    listener:
      type: direct
      direct:
        observation-enabled: true
        acknowledge-mode: auto
        consumers-per-queue: 2
        prefetch: 16
    template:
      observation-enabled: true
```

Đừng cấu hình `listener.type=direct` rồi chỉ bật `listener.simple.observation-enabled=true`; property đó dành cho **simple factory**. Kiểm tra loại container thực tế khi app sử dụng custom factory hoặc annotation `containerFactory`.

### 5.3. Stream listener có đường riêng

Với Spring Rabbit Stream integration, property `spring.rabbitmq.listener.stream.observation-enabled` điều khiển stream listener (khi auto-config được sử dụng và dependency phù hợp). Metrics mặc định cho stream listener **khác**:

```text
spring.rabbit.stream.listener
spring.rabbit.stream.listener.active
```

Không gom `spring.rabbit.stream.listener` vào nhóm `spring.rabbit.listener` rồi kết luận chúng là cùng semantics: stream sử dụng offsets/retention, khác AMQP 0-9-1 work queue acknowledgements.

### 5.4. Boot properties không chi phối mọi custom factory

Nếu project tự tạo `SimpleRabbitListenerContainerFactory`/`DirectRabbitListenerContainerFactory` hoặc sử dụng nhiều factories cho các queues:

- Không chắc custom factory đã nhận tất cả auto-config properties của Boot.
- Nếu cần giữ Boot defaults, dùng đúng *factory configurer* của Boot version đang dùng, rồi tùy biến `observationEnabled`.
- Mỗi factory phải được bật Observation một cách có chủ đích.
- `@RabbitListener(containerFactory="...")` dùng đúng tên bean.
- Kiểm tra registry/context có `ObservationRegistry` phù hợp.

## 6. Java configuration: một listener được quan sát có chủ đích

### 6.1. Tạo listener factory theo API Spring AMQP

```java
package example.observability;

import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ListenerObservationConfig {

    @Bean
    public SimpleRabbitListenerContainerFactory observedListenerFactory(
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(6);
        factory.setPrefetchCount(16);
        factory.setObservationEnabled(true);

        return factory;
    }
}
```

Nếu dùng factory này thay mặc định do Spring Boot quản lý, **nó không tự kế thừa mọi setting về retry, error handler, converter hoặc advice chain**. Các thiết lập cần được bổ sung hoặc sử dụng Boot configurer tương thích với phiên bản.

### 6.2. Listener id ổn định

```java
package example.observability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderMessageListener {

    private final OrderProcessingService service;

    public OrderMessageListener(OrderProcessingService service) {
        this.service = service;
    }

    @RabbitListener(
        id = "orders-handler",
        queues = "shop.orders.work",
        containerFactory = "observedListenerFactory"
    )
    public void receive(String json) {
        // Validate JSON, dedupe và commit DB theo nghiệp vụ.
        service.processIdempotently(json);
    }
}
```

`OrderProcessingService` là dependency ứng dụng (cần Bean riêng) có hành vi idempotent. Việc **không bắt exception** tại listener cho phép Spring error handler/retry/DLX xử lý failure theo cấu hình. Nếu bắt rồi nuốt mọi lỗi, Observation có thể thấy invocation kết thúc thành công dù nghiệp vụ đã thất bại.

**Không đưa JSON, orderId, email, customerId hoặc messageId trực tiếp vào metric tags.** Dùng trace/logs có kiểm soát thay vì tăng cardinality metrics.

### 6.3. Vì sao `id="orders-handler"` quan trọng?

Nếu framework tạo id tự động hoặc các listener được đăng ký động với UUID, mỗi lần deploy có thể tạo giá trị label mới, gây tăng series.

```text
Tốt:
  spring.rabbit.listener.id=orders-handler
  messaging.destination.name=shop.orders.work

Xấu:
  spring.rabbit.listener.id=orders-handler-6f5aee08-...
  orderId=84a10fd7-...        # KHÔNG là label
  eventId=E-2026-000001 ...  # KHÔNG là label
```

Những tên queue auto-generated/broker-named hoặc tenant-specific cũng có thể khiến `messaging.destination.name` rất nhiều giá trị. Cần quy hoạch namespace và tránh quay vòng queue names không cần thiết.

## 7. Custom Observation Convention đúng cách

### 7.1. Tại sao cần convention?

Default Observation conventions cung cấp những labels được thư viện quy định. Đội vận hành có thể muốn thêm **một nhãn cố định và ít giá trị**, ví dụ `business.flow=order_ingestion` hoặc `app.component=order-worker`, để nhóm dashboards theo domain.

Không dùng convention để đưa toàn bộ message headers, payload, routing key động hoặc request IDs thành metric low-cardinality labels.

### 7.2. Thêm một nhãn low-cardinality hằng

```java
package example.observability;

import io.micrometer.common.KeyValue;
import io.micrometer.common.KeyValues;
import org.springframework.amqp.rabbit.support.micrometer.RabbitListenerObservation;
import org.springframework.amqp.rabbit.support.micrometer.RabbitMessageReceiverContext;
import org.springframework.amqp.rabbit.support.micrometer.RabbitListenerObservationConvention;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitObservationConventionConfig {

    @Bean
    public RabbitListenerObservationConvention listenerObservationConvention() {
        return new RabbitListenerObservation.DefaultRabbitListenerObservationConvention() {
            @Override
            public KeyValues getLowCardinalityKeyValues(
                    RabbitMessageReceiverContext context) {

                return super.getLowCardinalityKeyValues(context)
                    .and(KeyValue.of("business.flow", "order_ingestion"));
            }
        };
    }
}
```

**Theo Spring Boot auto-configuration**, một Bean `RabbitListenerObservationConvention` được liên kết với **default factory** khi có hỗ trợ. Nếu bạn dùng `observedListenerFactory` tự tạo ở mục 6.1, phải **gắn convention vào factory**:

```java
@Bean
SimpleRabbitListenerContainerFactory observedListenerFactory(
        ConnectionFactory connectionFactory,
        RabbitListenerObservationConvention convention) {

    SimpleRabbitListenerContainerFactory factory =
        new SimpleRabbitListenerContainerFactory();

    factory.setConnectionFactory(connectionFactory);
    factory.setObservationEnabled(true);
    factory.setObservationConvention(convention);
    return factory;
}
```

Ví dụ trên là **cấu hình thay thế** cho Bean `observedListenerFactory` ở mục 6.1, không đăng ký đồng thời hai Bean cùng tên. Nếu đã có configurer của Boot, có thể đặt custom convention sau khi configurer áp dụng defaults.

### 7.3. Low-cardinality và high-cardinality

| Loại dữ liệu | Nên đặt ở đâu? | Ví dụ |
| --- | --- | --- |
| Tên listener ổn định | Metric tag + span | `orders-handler` |
| Queue name cố định | Metric tag + span | `shop.orders.work` |
| Service/env có giá trị hữu hạn | Common metric tags/spans | `orders-worker`, `production` |
| Loại nghiệp vụ hữu hạn | Metric tag tùy chọn | `order_ingestion` |
| Event/message ID | Trace/logs, không dùng metric labels | `E-7cd...` |
| Customer/tenant/user ID động | Logs có kiểm soát, không mặc nhiên gắn span | Dữ liệu nhạy cảm/cardinality cao |
| Payload JSON hoặc exception stack | Structured logs/exception reporting đã scrub | Không phải metric tag |
| Delivery tag | Trace span mặc định theo docs, không phải low-cardinality metric | Số động per channel |

Với Prometheus, số chuỗi metrics gần đúng tăng theo **tích số lượng giá trị của các nhãn**. Ví dụ 20 listener IDs × 100 queue names × 2 results × 5 envs = **20.000 series** trước cả histogram buckets và instance labels. Thêm `orderId` với hàng triệu giá trị là sai thiết kế.

### 7.4. Convention và business errors không phải cùng việc

`RabbitListenerObservationConvention` quyết định **tên/key-values** cho observation; nó không tự biết một nghiệp vụ “thất bại” nếu code chủ động catch lỗi rồi return như thành công. Với lỗi nghiệp vụ, cần:

- Để exception propagate tới container error handler khi muốn retry/nack/DLX.
- Hoặc phát **counter kết quả nghiệp vụ** riêng khi policy là “handle-and-ack”.
- Gắn trace error status/exception bằng cơ chế Observation/Tracing được hỗ trợ.
- Không lạm dụng exception class name động làm low-cardinality label.

## 8. Observation, traces và trace context qua AMQP

### 8.1. Đường đi mong muốn

```mermaid
sequenceDiagram
    participant HTTP as Order API
    participant TM as RabbitTemplate publisher
    participant MQ as RabbitMQ exchange/queue
    participant LI as @RabbitListener consumer
    participant DB as Database
    HTTP->>TM: HTTP request / parent trace
    TM->>MQ: Publish message + trace context headers
    Note over TM: Producer observation/span
    MQ->>LI: Delivery với properties/headers
    Note over LI: Consumer observation/span
    LI->>DB: Idempotent transaction
    DB-->>LI: Commit result
    LI-->>MQ: Ack hoặc xử lý error/retry
```

Khi cả `RabbitTemplate` và listener container bật Observation, Micrometer Tracing handlers có thể inject/extract trace context vào AMQP headers, giúp nối spans qua hai ứng dụng. Điều này vẫn phụ thuộc cấu hình tracing bridge, propagators, collector và sampling.

### 8.2. Các khoảng thời gian khác nhau

| Khoảng | Đo bằng | Không nên nhầm |
| --- | --- | --- |
| API → broker publish | RabbitTemplate Observation + confirms đo riêng | Không phải time DB consumer |
| Broker queue waiting time | Custom enqueue timestamp hoặc broker metrics có semantics phù hợp | Listener duration thường **không gồm** thời gian ở Ready |
| Broker → listener dispatch | Broker delivery metrics hoặc instrumentation phù hợp | Không đồng nghĩa processing time |
| Listener invocation | `spring.rabbit.listener` Timer | Không tự bao gồm thời gian message chờ vài phút trong queue |
| Listener → DB/HTTP | Child spans, DB/HTTP metrics | Có thể bị timeout/retry bên trong |
| Consumer ack hoàn tất | App/container state + broker ack counters | Không có response per-ack giống publisher confirm |
| Business request end-to-end | Custom event timestamp/histogram + tracing | Trace có thể không được sample cho mọi event |

**Trace liền mạch không chứng minh message đã exactly once**. Trong at-least-once delivery, event có thể được nhận lại, mỗi delivery/retry có thể tạo spans riêng. Correlation theo event ID hữu ích cho logs, không biến event ID thành Prometheus metric label.

### 8.3. Propagation qua retry/DLX/DLQ

Trong RabbitMQ:

- Redelivery do requeue có thể dùng message headers đã có, nhưng một processing attempt khác tạo consumer Observation khác.
- Retry bằng republish/delay queue/DLX có thể thay đổi headers hoặc tạo message mới; propagation phụ thuộc cách republish và converter/client.
- `x-death` và routing metadata giúp phân tích dead-lettering, không thay traceparent.
- Nếu bridge dùng Java Client thuần hoặc Shovel/Federation, không giả định instrumentations đều có chung propagator và header semantics.
- Khi ứng dụng tự tạo message và loại bỏ headers, trace context có thể mất.
- Trace phải hỗ trợ **không có parent**: listener tạo root span khi publisher không gửi context hoặc trace chưa được chọn sampling.

### 8.4. Bảo vệ trace/baggage

Không đưa customerId, bearer token, password, payment detail hay raw message body vào span tags/baggage mặc định. Baggage có thể được truyền qua nhiều hệ thống, cần quy tắc privacy/retention rõ ràng. Nếu muốn log correlate trace ID, sử dụng MDC integration được cấu hình đúng; **không tự copy toàn bộ AMQP headers vào log**.

### 8.5. Thứ tự instrumentation trong async/thread boundaries

`RabbitListener` thường chạy trên threads của container; Observation scope ở thread đó bao quanh listener invocation theo cơ chế framework. Nếu listener tự tạo `CompletableFuture`/executor mới, trace/current Observation có thể **không tự qua thread mới** nếu không có context propagation.

Với tác vụ bất đồng bộ:

- Dùng `ContextSnapshot`/context propagation hoặc executor được instrument tương ứng.
- Không tự giả định thread-local trace ID tồn tại trong callback chạy sau.
- Kết thúc Observation đúng lifecycle, tránh leak scopes hoặc long-task spans kéo dài vô hạn.
- Đảm bảo cơ chế acknowledge phù hợp với async listener lifecycle và channel/thread safety; không ack quá sớm khi nghiệp vụ vẫn đang chạy.

## 9. Đo business success, retry và DLQ: metric mặc định chưa đủ

### 9.1. Timer không nói rõ “đơn hàng đã xử lý thành công”

Micrometer listener timer trả lời câu hỏi về **invocation**; product/business monitoring còn cần biết:

- Có bao nhiêu **event IDs khác nhau** đã được commit?
- Bao nhiêu delivery attempts gặp lỗi validation, database hoặc downstream?
- Có bao nhiêu retries được thực hiện trước khi message đi DLQ?
- Có bao nhiêu message được delivery lại nhưng **bỏ qua side effect** nhờ idempotency?
- Thời gian tính từ khi event được tạo/publish đến khi business DB commit là bao lâu?
- Số events đang chờ trong outbox, tuổi của event cũ nhất?

Một event có thể chạy qua listener **nhiều lần** khi redelivery. Vì thế `spring.rabbit.listener` count **không bằng** số đơn hàng được tạo duy nhất.

### 9.2. Custom counter với số lượng tags hữu hạn

```java
package example.observability;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class MeasuredOrderListener {

    private final OrderService service;
    private final Counter success;
    private final Counter failure;

    public MeasuredOrderListener(OrderService service, MeterRegistry registry) {
        this.service = service;

        this.success = Counter.builder("orders.listener.outcomes")
            .description("Order processing outcomes")
            .tag("result", "success")
            .register(registry);

        this.failure = Counter.builder("orders.listener.outcomes")
            .description("Order processing outcomes")
            .tag("result", "failure")
            .register(registry);
    }

    @RabbitListener(
        id = "orders-outcome-handler",
        queues = "shop.orders.work"
    )
    public void onMessage(String json) {
        try {
            service.processIdempotently(json);
            success.increment();
        }
        catch (RuntimeException ex) {
            failure.increment();
            // Để retry/error handler của Spring AMQP quyết định
            // reject/nack/DLX theo policy.
            throw ex;
        }
    }
}
```

`OrderService` là Spring Bean nghiệp vụ. Mẫu interface tách rời:

```java
package example.observability;

public interface OrderService {
    /** Commit transaction idempotently; do not double-apply duplicate events. */
    void processIdempotently(String json);
}
```

**Khi nào tăng counter?** Sau khi transaction đã commit hoặc khi có kết quả nghiệp vụ được xác nhận. Nếu increment trước transaction rồi rollback, counter sẽ sai. Counters trong memory cũng không là sổ cái tài chính: khi pod crash chúng không thể thay thế DB/inbox.

### 9.3. Phân loại lỗi hữu hạn

| Tag `failure.kind` | Ý nghĩa |
| --- | --- |
| `validation` | Schema/value không hợp lệ |
| `database` | DB timeout, deadlock, connection exhaustion |
| `downstream` | HTTP/gRPC phụ thuộc lỗi |
| `conversion` | Deserialize JSON thất bại |
| `security` | Business authorization từ chối |
| `unknown` | Fallback có kiểm soát |

Đừng đặt `exception.getMessage()` hoặc tên class tạo động vào tag. Exception message có thể chứa SQL, PII và order IDs. Nhiều message bị recoverer chuyển DLQ sau retry mà listener method không thấy ngoại lệ cuối: muốn đếm chính xác, instrument ở **recoverer/republish boundary** và quan sát queue DLQ.

### 9.4. Retry có nhiều lớp

1. Retry trong Spring Retry advice ngay trong một listener invocation;
2. Nack/requeue khiến broker **redeliver** (invocation mới);
3. TTL/delay queue + DLX tạo delivery sau khoảng chờ;
4. Outbox retry từ publisher;
5. HTTP/DB retry bên trong service method.

Mỗi lớp có semantics khác nhau. Một timer count không phân biệt các loại trên. Nên định nghĩa các custom metrics có low-cardinality tags:

```text
orders.listener.outcomes{result=success|failure|duplicate_skipped}
orders.listener.retry.attempts{failure_kind=database|downstream|...}
orders.dlq.published{reason=validation|retry_exhausted|...}
orders.outbox.pending                     # Gauge từ business DB
orders.processing.end_to_end.duration    # Timer có event timestamp rõ
```

Đây là **metrics do ứng dụng tự thiết kế**, không phải built-in Spring AMQP. Nếu đo Counter bằng Prometheus, tên metric có thể được xuất thêm hậu tố `_total`.

## 10. Spring Actuator: xác nhận metrics thực sự tồn tại

### 10.1. Các endpoints hữu ích

Sau khi tạo một message test đi qua `@RabbitListener`:

```bash
# Lab, endpoint cần được kiểm soát truy cập.
curl --fail --silent --show-error \
  http://localhost:8080/actuator/metrics

# Observation timer (canonical Micrometer name):
curl --fail --silent --show-error \
  http://localhost:8080/actuator/metrics/spring.rabbit.listener

# Legacy listener timer nếu chưa bật Observation:
curl --fail --silent --show-error \
  http://localhost:8080/actuator/metrics/spring.rabbitmq.listener

# Prometheus exposition:
curl --fail --silent --show-error \
  http://localhost:8080/actuator/prometheus
```

Nếu meter **chưa có** trước khi listener được gọi, có thể là do Micrometer đăng ký series khi traffic đầu tiên xuất hiện; không kết luận `observationEnabled` sai khi queue đang rỗng. Tạo một delivery thử, chờ recorder/exporter và kiểm tra lại.

### 10.2. Timer names ở Prometheus

Canonical Micrometer meter `spring.rabbit.listener` là Timer. Trong nhiều Spring Boot/Micrometer Prometheus deployments nó được expose thành:

```text
spring_rabbit_listener_seconds_count
spring_rabbit_listener_seconds_sum
spring_rabbit_listener_seconds_max
spring_rabbit_listener_seconds_bucket  # chỉ nếu histogram được bật phù hợp
```

Các tên/suffix/labels phải kiểm tra **trực tiếp từ endpoint thực tế**; Prometheus client implementation, Micrometer version và registry filters có thể ảnh hưởng cách hiển thị.

`spring.rabbit.listener.active` là **long-task timer**, không phải Timer thường. Đọc tên series active task thực tế trong exporter; không tự coi nó có các hậu tố giống `_seconds_count`/`_sum`.

### 10.3. Tính p95/p99 cần histogram

Timer mặc định có count và tổng thời gian; `histogram_quantile` cần `_bucket` và nhãn `le`. Bật histograms theo meter cụ thể:

```yaml
management:
  metrics:
    distribution:
      percentiles-histogram:
        "spring.rabbit.listener": true
```

Histogram tăng số series và scrape cost. Chỉ bật cho các meters và labels thật sự phục vụ SLO, đo overhead trên staging trước rollout. Không bật histogram cho mọi event/tenant ID.

### 10.4. PromQL: throughput, mean, p95

**Invocations mỗi giây, theo listener ID** (với metric/labels được exporter thực sự xuất):

```promql
sum by (spring_rabbit_listener_id) (
  rate(spring_rabbit_listener_seconds_count[5m])
)
```

**Mean processing time, đơn vị giây:**

```promql
sum(rate(spring_rabbit_listener_seconds_sum[5m]))
/
clamp_min(sum(rate(spring_rabbit_listener_seconds_count[5m])), 1e-9)
```

**p95 theo listener ID, chỉ nếu `_bucket` có dữ liệu:**

```promql
histogram_quantile(
  0.95,
  sum by (le, spring_rabbit_listener_id) (
    rate(spring_rabbit_listener_seconds_bucket[5m])
  )
)
```

Dấu chấm trong Micrometer tags thường được chuyển thành gạch dưới trong Prometheus labels. Tuy nhiên cần đọc tên nhãn thực từ `/actuator/prometheus` trước khi dùng. Nếu đang dùng legacy meter, metric name có chữ `rabbitmq`, labels có `listenerId`/`queue`/`result`/`exception`, nên truy vấn khác.

### 10.5. RabbitTemplate có meter riêng

Spring AMQP RabbitTemplate Observation dùng:

```text
spring.rabbit.template
spring.rabbit.template.active
```

Key-values trong docs có thể gồm `messaging.destination.name` (exchange), `messaging.rabbitmq.destination.routing_key` và `spring.rabbit.template.name`. Nếu routing key chứa order ID hoặc user ID, phải xem lại cardinality trước khi bật rộng.

**RabbitTemplate invocation timer không tự đo broker publisher-confirm latency.** Callback confirm/nack/return và outbox state cần instrumentation riêng nếu mục tiêu là publish reliability.

## 11. RabbitMQ Prometheus plugin: góc nhìn broker

### 11.1. App Actuator và broker exporter là hai nguồn độc lập

`/actuator/prometheus` của Spring app phản ánh Micrometer đã ghi lại trong JVM. Nó **không phải bản đầy đủ** của RabbitMQ queue metrics.

RabbitMQ có plugin `rabbitmq_prometheus`, expose metrics qua cổng thường dùng `15692`:

```bash
# Lab/triển khai được phê duyệt, không tự đổi plugin production.
rabbitmq-plugins enable rabbitmq_prometheus

# Broker metrics endpoint:
curl --fail --silent --show-error \
  http://rabbitmq-node-a:15692/metrics

# Detailed queue metrics theo families khi có hỗ trợ:
curl --fail --silent --show-error \
  "http://rabbitmq-node-a:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_delivery_metrics"
```

Trong production, quản lý plugin qua Operator/IaC và scrape từng broker node theo cấu hình đã được duyệt. Không mở public port metrics thiếu firewall/network policy. Endpoint `/metrics/detailed` giúp yêu cầu metrics theo family nhưng nhiều queue/tags có thể làm scrape response rất lớn.

### 11.2. Queue-side metrics cần hiểu

| RabbitMQ broker metric | Ý nghĩa |
| --- | --- |
| `rabbitmq_queue_messages_ready` hoặc `rabbitmq_detailed_queue_messages_ready` | Số message Ready |
| `rabbitmq_queue_messages_unacked` hoặc `rabbitmq_detailed_queue_messages_unacked` | Số delivery đã gửi nhưng chưa ack |
| `rabbitmq_queue_messages` hoặc `rabbitmq_detailed_queue_messages` | Queue depth tổng (Ready + Unacked) |
| `rabbitmq_queue_consumers` | Consumer registrations |
| `rabbitmq_detailed_queue_messages_acked_total` | Acknowledged messages theo detailed queue-delivery family |
| `rabbitmq_detailed_queue_messages_redelivered_total` | Redelivery counter theo detailed queue-delivery family |
| Queue-level publish/deliver counters | Message arrival/dispatch theo metric family đang bật |
| Connection/channel/alarm/cluster metrics | Availability và resource pressure tại broker |

**Tên và phạm vi metrics phụ thuộc endpoint/version/family.** `/metrics` có coarse/aggregated metrics, `/metrics/detailed` có các per-queue metrics theo family được yêu cầu. Không suy rằng mọi nhãn `queue`/`vhost` đều tồn tại ở mọi metric đã scrape.

### 11.3. Kết hợp broker và listener signals

| Broker | Spring listener | Diễn giải có thể | Kiểm tra thêm |
| --- | --- | --- | --- |
| Ready tăng; Consumers=0 | Invocation rate=0 | Listener chưa đăng ký, auth/topology lỗi | Connection/container logs, `@RabbitListener` |
| Ready tăng; Consumers>0 | Listener p95 tăng | DB/API chậm hoặc thiếu capacity | Child spans, DB pool, JVM |
| Unacked tăng; Ready gần 0 | Active listeners bận lâu | Processing/ack bị kẹt | Prefetch, DB locks, async handoff |
| Redelivery tăng | Invocation rate tăng; business completed đứng yên | Requeue loop/retry storm | Nack, retry backoff, DLX |
| DLQ Ready tăng | Failure counters tăng | Poison messages hoặc downstream outage | DLQ reasons, error classification |
| Publish confirms tốt | Listener rate thấp, Ready tăng | Producer nhanh hơn consumer | Scaling, rate limits |
| App metrics khỏe nhưng customer latency cao | Listener p95 thấp | Queue waiting time dài, không thấy từ listener Timer | End-to-end event age |
| Queue Ready/Unacked thấp | API lỗi tăng | Vấn đề nằm trước/ngoài RabbitMQ | HTTP/DB/SLO |
| Quorum queue không leader | Listener invocation=0 | Broker availability, không chỉ app instrumentation | Quorum status, node alarms |

### 11.4. Ready=0 không có nghĩa backlog đã xử lý xong

Nếu `messages_ready=0` nhưng `messages_unacked=500`, queue vẫn đang chờ 500 deliveries được ack. Điều này có thể do prefetch×consumers lớn, DB chậm hoặc handlers bị treo. Cần nhìn **cả Ready và Unacked**, consumer count và ack rate.

Nếu `Unacked=0` cũng chưa đủ kết luận khỏe: có thể không có consumer đăng ký. Kết hợp chúng với business counters/outbox state và input rate.

## 12. Batch listeners: không mặc định có Observation cho từng message

### 12.1. Giới hạn từ Spring AMQP docs

Do semantics tạo distributed traces cho batch gồm nhiều messages không rõ ràng, Spring AMQP docs nêu **không tạo Observations cho Batch Listener Containers** theo cơ chế hỗ trợ tương ứng.

- Bật `observationEnabled=true` **không bảo đảm** một Observation/span cho từng message trong batch.
- Legacy Micrometer timer nếu có thường đo **một listener invocation/batch**, không phải N messages.
- Không tự chọn traceparent của message đầu làm parent cho cả batch nếu không có design rõ.
- Với RabbitMQ Streams, instrumentation/metrics khác AMQP work queue; không trộn series.

### 12.2. Hai chiến lược tự instrument batch

**Đo theo batch:**

```text
orders.batch.process.duration
orders.batch.size
orders.batch.result
orders.batch.messages.processed
```

Dùng Timer cho mỗi batch, DistributionSummary cho batch size và Counter cho số message thực sự thành công, có chính sách partial failure.

**Đo từng message:**

Instrument trong loop theo event type hữu hạn và đo business outcome. Nếu dùng tracing per-message, kiểm soát sampling và overhead; tránh tạo số spans bằng mọi message trong một high-throughput stream mà không có quota.

### 12.3. Ví dụ batch metrics (pseudocode)

```java
@RabbitListener(
    id = "orders-batch-handler",
    queues = "shop.orders.work",
    containerFactory = "batchListenerFactory"
)
public void handleBatch(java.util.List<String> batch) {
    // metrics/orderService là dependencies do ứng dụng định nghĩa.
    metrics.recordBatchSize(batch.size());
    int committedCount = orderService.processBatchIdempotently(batch);
    metrics.recordSuccessCount(committedCount);
}
```

Đây là pseudocode, không phải ví dụ compile độc lập. Khi batch chỉ xử lý một phần rồi lỗi, phải khớp cách ack/retry với transaction và số thành công thực tế.

## 13. SLO và alerting: đo trải nghiệm thay vì chỉ một Timer

### 13.1. Đặt tiêu chí end-to-end

Ví dụ một SLO cho đơn hàng:

- 99% events đã được broker xác nhận phải được xử lý nghiệp vụ thành công trong giới hạn thời gian đã thỏa thuận.
- Không có duplicate side effect khi một event redeliver.
- DLQ có người xử lý trong thời gian SLA.
- Không bảo trì node làm mất quorum của queue quan trọng.

Muốn đo “event creation → business commit” phải có **enqueue/event timestamp đáng tin**, đồng hồ đồng bộ và custom histogram/timer; listener Timer không mặc nhiên bao gồm thời gian chờ trong Ready.

### 13.2. Alert nên ghép nhiều signals

| Alert | Điều kiện minh họa (phải chỉnh theo baseline) | Tác động |
| --- | --- | --- |
| Queue backlog rising | Ready tăng 10–15 phút và publish rate > ack rate | Listener thiếu capacity hoặc đang lỗi |
| No consumers | Consumers=0 trên queue quan trọng > vài phút | App down/connection mất |
| Listener stalled | Ready>0 và processing rate≈0 | Listener bị treo, không subscribe |
| Listener slow | p95 > SLO qua nhiều cửa sổ | DB/HTTP/concurrency |
| Failures spike | Business failure counter tăng | Error nghiệp vụ/hạ tầng |
| Redelivery storm | Redeliver/acked ratio tăng | Requeue loop |
| DLQ oldest age | Age/depth vượt SLA | Poison messages chưa xử lý |
| Outbox overdue | Oldest pending event age lớn | Publish/confirm stuck |
| Telemetry missing | Scrape fail hoặc series biến mất dù traffic có | Exporter/app/dashboard issue |
| Quorum unavailable | Online members < majority | Broker data availability |

Các ngưỡng là **ví dụ**, không phải khuyến nghị cố định cho mọi workload. Một listener rate=0 khi Ready=0 có thể đơn giản là idle bình thường, **không phải service outage**.

### 13.3. Tracing sampling khác metrics count

Sampling ví dụ 10% giúp giảm spans/chi phí exporter; nó **không phải tỷ lệ thực tế của messages đã xử lý**. Metrics handlers thường ghi đủ invocation counts độc lập với trace sampling. Không dùng số spans của Jaeger/Tempo thay tổng throughput hay tính exactly-once.

## 14. Ma trận kiểm thử observability

### 14.1. Những trường hợp phải kiểm chứng

| Test | Kịch bản | Điều cần quan sát |
| --- | --- | --- |
| OBS-01 | Simple listener, observation enabled | Có meter `spring.rabbit.listener` sau invocation |
| OBS-02 | Direct listener, observation enabled | Có metric trên direct container |
| OBS-03 | Observation disabled, legacy timer enabled | Meter `spring.rabbitmq.listener` xuất hiện theo điều kiện classpath/registry |
| OBS-04 | Template và listener cùng bật Observation | Có producer/consumer spans theo pipeline tracing |
| OBS-05 | Listener `id` ổn định | Tag `spring.rabbit.listener.id` không đổi qua deploy |
| OBS-06 | Custom convention `business.flow` | Giá trị hữu hạn, đúng factory |
| OBS-07 | Custom factory quên enable Observation | Phát hiện thiếu metric/span dù Boot property bật |
| OBS-08 | Listener bắt exception rồi return | Framework có thể thấy success, business counter vẫn ghi failure |
| OBS-09 | Listener ném exception | Retry/error handler chạy đúng; invocation vẫn được đo |
| OBS-10 | Nack/requeue, redelivery | Invocation count > unique event IDs |
| OBS-11 | DB commit rồi ack thất lạc | Có thể redeliver nhưng business side effect một lần |
| OBS-12 | Poison message được đưa vào DLQ | DLQ depth và recoverer counters phản ánh đúng |
| OBS-13 | Batch listener container | Không mặc định kỳ vọng per-message Observations |
| OBS-14 | Queue rỗng, chưa có invocation | Meter có thể chưa được tạo; không coi idle là outage |
| OBS-15 | Histogram disabled | Không giả định có `_bucket` và p95 query |
| OBS-16 | Histogram enabled cho đúng meter | Có bucket series theo exporter thực tế |
| OBS-17 | Legacy dashboard query Observation | Phát hiện sai tên meter/labels |
| OBS-18 | MessageId động thành metric label | Unit/security test chặn cardinality cao |
| OBS-19 | Trace sampling 0.1 | Spans chỉ phản ánh sample, metrics count vẫn đầy đủ |
| OBS-20 | Broker Ready cao nhưng listener rate=0 | Báo listener stalled nếu queue vẫn có traffic |
| OBS-21 | Broker Unacked cao và DB chậm | Đối chiếu listener p95, DB metrics, prefetch |
| OBS-22 | Broker redelivery cao | Không nhầm invocation rate cao với throughput hữu ích |
| OBS-23 | Consumer registrations=0 | Phát hiện topology/auth/connection error |
| OBS-24 | Outbox confirm UNKNOWN | Metric business phản ánh pending retry, không đánh dấu failed chắc chắn |
| OBS-25 | Spring AMQP Stream container | Dùng stream metric names và semantics riêng |
| OBS-26 | Async task chạy executor khác | Trace context propagation không bị mất |
| OBS-27 | Boot 3→4 upgrade | Starter AMQP 0-9-1, factory/property và labels được xác minh |
| OBS-28 | Metrics endpoint bị public | Security check fail; phải giới hạn truy cập |
| OBS-29 | Broker scrape timeout | Phân biệt missing telemetry và queue không có dữ liệu |
| OBS-30 | Client consumer khỏe, business DB fail | App metrics và logs phân biệt đúng layer |

**Không chỉ test rằng `/actuator/prometheus` trả HTTP 200.** Endpoint có thể hoạt động nhưng không có listener meter vì sai factory, sai property, hoặc chưa có message nào được xử lý.

### 14.2. Unit test cho custom business counter

```java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.assertj.core.api.Assertions.assertThat;

class OutcomeCounterTest {

    @Test
    void meterHasStableTags() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            registry.counter(
                "orders.listener.outcomes", "result", "success"
            ).increment();

            double count = registry.get("orders.listener.outcomes")
                .tag("result", "success")
                .counter()
                .count();

            assertThat(count).isEqualTo(1.0);
        }
    }
}
```

Test này xác minh **một custom Counter**, không chứng minh listener container đã tạo Observation. Để test built-in listener meter phải có Spring AMQP container thực sự, `ObservationRegistry` với meter handlers phù hợp và ít nhất một invocation.

### 14.3. Integration test bằng RabbitMQ Testcontainers

1. Khởi động RabbitMQ test instance/cluster, không dùng queue production.
2. Provision exchange, queue và binding test; bật Observation trong simple/direct listener factory thực tế.
3. Khởi tạo Spring Boot Actuator registry/ObservationRegistry.
4. Publish message test `E-101` đến đúng queue, dùng `Awaitility`/latch với timeout hữu hạn để chờ listener hoàn tất.
5. Kiểm tra `/actuator/metrics/spring.rabbit.listener` hoặc `MeterRegistry` có meter tương ứng và tag listener ID.
6. Gửi một message gây lỗi xác định; kiểm tra error handler/retry policy và custom outcome counter.
7. Cho message requeue và redeliver; assert số processing attempts khác số business commits.
8. Đo DLQ và idempotency với event IDs; không đo chỉ `message count` làm kết quả.
9. Kiểm tra metric labels không chứa event IDs hoặc raw payload.
10. Nếu cần trace context, dùng `TestObservationRegistry` hoặc test trace exporter thích hợp thay vì bắt buộc gọi backend bên ngoài.
11. Vệ sinh queue, registry, workers/containers sau test; không để retries từ test cũ ảnh hưởng test mới.

**Tránh test flaky** bằng cách chỉ `Thread.sleep(1000)` rồi assert Timer count. Chờ theo điều kiện có timeout và kiểm tra trace/meter async đúng nơi.

### 14.4. Với listener reply/request-reply

Spring AMQP 4.2 còn cải tiến việc instrument **reply messages** khi Observation bật, dùng producer Observation con của consumer Observation để propagate tracing context tới reply. Với phiên bản trước đó, behavior reply có thể khác. Nếu hệ thống dùng RPC/reply-to, test producer→consumer→reply chain trên **đúng release**, không mặc định mọi version đều tạo producer reply span tự động.

## 15. Bốn case study để phân tích

### 15.1. Case A — Listener p95 tốt nhưng đơn hàng tới chậm

```text
RabbitMQ publish rate:           100 messages/s
Listener invocations:            60 /s
Listener p95:                    80 ms
Queue messages_ready:            tăng 40 messages/s
End-to-end order age p95:        25 seconds
```

**Nhận định:** Listener xử lý nhanh mỗi invocation, nhưng **throughput tổng không đủ** so với input. Có thể thiếu instances, concurrency hoặc DB connections; cần xem consumer count, prefetch, CPU/DB và queue age. Không kết luận “consumer khỏe” chỉ vì p95 thấp.

**Hướng khắc phục:** Scale có kiểm soát, chọn concurrency/prefetch phù hợp, điều chỉnh backpressure và theo dõi queue age giảm.

### 15.2. Case B — Ready=0 nhưng còn nhiều message chưa hoàn tất

```text
RabbitMQ Ready    = 0
RabbitMQ Unacked  = 600
Consumers         = 30
Prefetch          = 20
Listener p95      = 12 seconds
Database pool wait= high
```

**Nhận định:** Đã giao message cho consumers, chưa ack. 30 consumers × prefetch 20 tạo mức Unacked tới 600. DB pool nghẽn, không phải backlog đã hết.

**Hướng khắc phục:** Child spans/DB metrics, transaction locks, giảm concurrent in-flight nếu hạ tầng phụ thuộc không chịu được; không tăng concurrency mù quáng.

### 15.3. Case C — Listener invocation tăng nhưng business hoàn tất không tăng

```text
Listener invocations in 5m:          12,000
Unique events committed in 5m:         100
Broker redelivered messages:         high
DLQ growth:                           0
```

**Nhận định:** Có thể retry/requeue loop, ví dụ `basicNack(requeue=true)` liên tục hoặc Spring error handler requeue vô hạn. Metric timer count **đang đo attempts**, không phải throughput hữu ích.

**Hướng khắc phục:** Xử lý retry/backoff + DLX/DLQ; thêm custom retry count và idempotency. Quan sát logs/traces để tìm root exception.

### 15.4. Case D — Sau nâng cấp không còn panel “listener success”

```text
Trước khi bật Observation:
  spring.rabbitmq.listener
  labels: listenerId, queue, result, exception

Sau khi bật Observation:
  spring.rabbit.listener
  labels: messaging.destination.name, spring.rabbit.listener.id

Dashboard cũ:
  spring_rabbitmq_listener_seconds_count
=> Không có series, nhưng app vẫn xử lý message.
```

**Nhận định:** Dashboard đang dùng **metric name/tag schema cũ**.

**Hướng khắc phục:** Đọc exporter, cập nhật query/alert, dùng business outcome counters để đo success/failure. Không diễn giải panel empty là message bị mất.

## 16. Runbook khi không thấy metrics hoặc traces

### 16.1. Kiểm tra từ dễ đến khó

1. **Xác định lỗi chức năng hay telemetry.** Queue có consumers/messages được ack không?
2. **Kiểm tra Spring Boot/AMQP version.** Có Observation support và đúng starter AMQP 0-9-1 không?
3. **Xác định loại listener.** Simple/Direct/Stream? `@RabbitListener(containerFactory=...)` trỏ bean nào?
4. **Xác định property đang áp dụng.** `simple.observation-enabled`, `direct.observation-enabled` hoặc custom `setObservationEnabled(true)`?
5. **Xác định Actuator registry.** Có `MeterRegistry`, `ObservationRegistry` và Prometheus registry không?
6. **Tạo một message thử.** Meter có thể chưa được đăng ký khi không có invocation.
7. **Đọc `/actuator/metrics` và `/actuator/prometheus` trực tiếp.** Không bắt đầu debug từ Grafana panel.
8. **Phân biệt metric names.** Legacy `spring.rabbitmq.listener` hay Observation `spring.rabbit.listener`?
9. **Đọc labels thực tế.** Observation có thể không có `result` hoặc `exception` kiểu legacy.
10. **Nếu chỉ thiếu tracing:** kiểm tra tracing bridge, exporter, propagation, sampling, header preservation.
11. **Nếu là batch:** không giả định per-message Observations có sẵn.
12. **Nếu queue backlog tăng:** xem Ready/Unacked/redelivery/consumer count, không chỉ listener timer.
13. **Nếu lỗi khó tìm:** instrument business DB/HTTP spans và custom outcome counters, không đưa payload/PII vào tags.
14. **Nếu time series quá nhiều:** kiểm tra listener IDs, queue names, routing keys và các nhãn custom.
15. **Kết thúc:** sửa code/config/dashboard, bổ sung regression test và ghi metric schema contract.

### 16.2. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `/actuator/prometheus` 404 | Thiếu registry Prometheus hoặc endpoint chưa expose | Thêm dependency, giới hạn/expose endpoint đúng |
| `/metrics` có nhưng không có listener | Không có traffic, thiếu Observation hoặc sai factory | Publish test, xác minh config |
| Có legacy meter, không có Observation meter | Chưa bật `observationEnabled` | Bật đúng Simple/Direct/Stream |
| Có Observation meter, mất legacy meter | **Hành vi dự kiến** | Cập nhật dashboards |
| Metric mới có nhưng p95 query rỗng | Chưa bật histogram hoặc label sai | Kiểm tra `_bucket`/`le` |
| Trace có publisher span nhưng không có consumer | Factory chưa bật, thiếu bridge hoặc sampling | Kiểm tra từng app |
| Trace context mất sau republish | Headers bị loại hoặc bridge khác propagator | Bảo tồn/convert headers an toàn |
| Batch listener không có per-message spans | Giới hạn Observation cho batch | Custom batch instrumentation |
| Listener error nhưng timer success | Code nuốt exception | Phân biệt business counters, error handler |
| Redelivery tăng nhưng success count không tăng | Retry loop, poison message | Nack/requeue, DLQ, idempotency |
| Listener rate thấp trong giờ nghỉ | Không có messages | Kiểm tra Ready/input rate trước khi alert |
| Prometheus scrape tăng rất lớn | High-cardinality tags/histogram quá rộng | Fix labels, giảm histograms |
| RabbitMQ broker `/metrics` thiếu queue labels | Đang scrape coarse family | Kiểm tra `/metrics/detailed` và cấu hình |
| Unacked cao nhưng Ready thấp | Prefetch/consumer processing giữ message | Quan sát DB/CPU/thời gian listener |
| Actuator lộ nội bộ ra Internet | Thiếu network/security restrictions | Giới hạn endpoint ngay |

## 17. Bảo mật, hiệu năng và chi phí của observability

### 17.1. Metric tags là một phần của dữ liệu người dùng

Không đưa vào metrics labels:

- Order ID, customer ID, email, phone, địa chỉ hoặc tenant ID có hàng triệu giá trị;
- Trọn `routing_key` động chứa user/customer ID;
- RabbitMQ credentials, tokens, private key fingerprint chưa được policy cho phép;
- Message body, raw exception message, SQL text hoặc HTTP authorization header.

Với traces, high-cardinality tags vẫn có chi phí và nguy cơ PII; chỉ giữ dữ liệu phục vụ điều tra, có retention/sampling và access controls. Với logs, dùng trace ID và event ID đã được xử lý privacy thay vì copy nguyên headers.

### 17.2. Quản trị cardinality

Ví dụ 12 listeners × 40 queue names × 4 environments × 3 result labels = **5.760 series**, chưa kể instance labels và histogram buckets. Nếu mỗi eventId trở thành label, số series có thể tăng tới hàng triệu và gây lỗi scrape/storage.

Giải pháp:

1. Dùng listener ids/queue names cố định và có owner;
2. Chỉ thêm labels với tập giá trị được định nghĩa trước;
3. Loại bỏ eventId/userId/URL động;
4. Giới hạn histogram trên meters quan trọng;
5. Giám sát active time series, scrape bytes, target duration và disk retention;
6. Test dashboards trước và sau mỗi schema migration.

### 17.3. Giới hạn truy cập endpoints

- `/actuator/metrics`/`prometheus` chỉ trong monitoring network hoặc qua authentication/RBAC.
- `rabbitmq_prometheus` cổng 15692 cũng cần network isolation.
- Không log toàn bộ AMQP headers vào trace collector không được kiểm soát.
- Trace exporters đi HTTPS với credential và trust CA hợp lệ.
- Bảo vệ dashboard query privileges và quyền truy cập spans/logs có metadata nội bộ.

## 18. Checklist production

- [ ] Xác định Spring AMQP/Boot versions và loại AMQP protocol.
- [ ] Chọn legacy Timer hay Observation, có kế hoạch migration metric schema.
- [ ] `@RabbitListener` có `id` ổn định; queue name được quản lý.
- [ ] Bật `observationEnabled` ở **đúng factory** Simple/Direct/Stream.
- [ ] Bật `RabbitTemplate` Observation nếu cần producer spans/metrics.
- [ ] Có Micrometer `MeterRegistry`, `ObservationRegistry` và Actuator hợp lệ.
- [ ] Có tracing bridge/exporter nếu muốn distributed traces, sampling được kiểm soát.
- [ ] Default/custom low-cardinality labels không chứa event IDs/PII.
- [ ] Business counters phân biệt success/failure/duplicate/retry/DLQ đúng semantics.
- [ ] Tạo histogram chỉ khi cần p95/p99 và có budget series.
- [ ] Tên Prometheus meters/labels được kiểm tra trên endpoint thật.
- [ ] App metrics và RabbitMQ broker metrics được scrape **riêng**.
- [ ] Dashboard có Ready, Unacked, consumer count, redeliveries, DLQ và outbox.
- [ ] Alert dựa vào nhiều tín hiệu và SLO, không chỉ timer rate=0.
- [ ] Phân biệt listener time với thời gian queue waiting/end-to-end.
- [ ] Có publisher confirm/return instrumentation riêng.
- [ ] Consumer ack và idempotent DB commit có test failure/recovery.
- [ ] Batch listeners được đo riêng; không giả định per-message traces.
- [ ] Async executor/tracing propagation được kiểm chứng.
- [ ] Metrics/traces/logs endpoints được giới hạn access và retention.
- [ ] Có integration test metrics/tracing sau Boot/Spring AMQP upgrade.
- [ ] Có runbook khi queue backlog tăng nhưng listener metrics bình thường.

## 19. Câu hỏi tự kiểm tra

1. **Listener Timer truyền thống có metric name gì?** — `spring.rabbitmq.listener`.
2. **Observation Timer có metric name gì?** — `spring.rabbit.listener`.
3. **Bật Observation có còn phát legacy listener Timer song song mặc định không?** — Không; timers cũ của container bị tắt.
4. **Boot property cho simple listener?** — `spring.rabbitmq.listener.simple.observation-enabled=true`.
5. **Boot property cho direct listener?** — `spring.rabbitmq.listener.direct.observation-enabled=true`.
6. **Bật publisher Observation?** — `spring.rabbitmq.template.observation-enabled=true`.
7. **Hai low-cardinality tags mặc định của listener Observation?** — `messaging.destination.name` và `spring.rabbit.listener.id`.
8. **Tại sao nên đặt `@RabbitListener(id="...")`?** — Ổn định labels và định danh listener trong metrics.
9. **Vì sao không đưa orderId thành label?** — Cardinality cao, chi phí và có thể lộ dữ liệu.
10. **Một invocation Timer có đo thời gian message chờ queue không?** — Không mặc định.
11. **Timer count có bằng số events duy nhất không?** — Không, retry/redelivery tạo nhiều attempts.
12. **Listener bắt exception rồi return có thể được ghi success không?** — Có nếu instrumentation chỉ thấy method return thành công.
13. **Tại sao cần business outcome counter?** — Đo DB/business commit, khác listener execution.
14. **Observation có tự gửi spans tới collector khi thiếu exporter không?** — Không.
15. **Sampling trace 10% có thể dùng để đếm tổng events không?** — Không.
16. **Một trace producer→consumer cần bật ở đâu?** — Producer template và receiver container, cùng tracing bridge/propagation.
17. **Baggage có nên chứa password/customer PII không?** — Không.
18. **Batch Listener Containers có tự tạo per-message Observations theo docs không?** — Không.
19. **Stream listener có dùng metric `spring.rabbit.listener` không?** — Không; có `spring.rabbit.stream.listener` riêng.
20. **RabbitMQ queue Ready/Unacked có nằm đầy đủ trong Actuator app metrics không?** — Không; cần broker exporter.
21. **Ready=0 có nghĩa mọi message đã hoàn tất không?** — Không; có thể còn Unacked.
22. **Redelivery tăng mạnh và listener count tăng là tốt không?** — Có thể là retry loop.
23. **PromQL p95 cần metric gì?** — Histogram buckets và `le` label.
24. **RabbitTemplate timer có đo publisher confirm latency không?** — Không mặc định.
25. **Không có traffic, metric chưa có có chắc là cấu hình lỗi không?** — Không; cần tạo traffic test.
26. **Custom factory có tự nhận mọi Boot property không?** — Không chắc; cần Boot configurer hoặc cấu hình rõ.
27. **Nên alert idle listener khi nào?** — Khi Ready>0 và processing gần 0, không khi queue rỗng.
28. **Khi Prometheus query legacy trống sau bật Observation, kiểm tra gì?** — Metric family/tag schema mới.
29. **Idempotent DB có còn cần khi quorum queue replicated không?** — Có, ack/retry vẫn có thể redelivery.
30. **Một event redeliver nhiều lần tạo mấy spans/invocations?** — Có thể một cho mỗi attempt, tùy sampling/batch config.

## 20. Kết luận

Quan sát listener RabbitMQ trong Spring không chỉ là thêm dependency Micrometer. Cần **chọn cơ chế instrumentation đúng**:

- **Legacy Micrometer Timers**: meter `spring.rabbitmq.listener`, tags `listenerId`/`queue`/`result`/`exception`, thích hợp cho dashboard performance đã có.
- **Micrometer Observation**: meter/span `spring.rabbit.listener`, tags mặc định `messaging.destination.name` và `spring.rabbit.listener.id`, có thể tạo metrics và distributed traces khi registry/handlers được cấu hình; dùng cùng producer `RabbitTemplate` để truyền trace context.
- **RabbitMQ broker exporter**: đo queue Ready/Unacked, consumers, redelivery, alarms; không trùng với listener invocation latency.

Một metric p95 đẹp chưa chứng minh sự kiện hoàn tất trong SLA; một listener invocation thành công chưa chứng minh DB không có duplicate; một producer span chưa chứng minh broker đã route message. Hãy ghép **Observation + custom business counters + broker metrics + publisher confirms/returns + consumer acks + outbox/idempotency**, rồi thiết kế SLO/alerts dựa trên dữ liệu đã kiểm chứng.

## Tài liệu tham khảo

- [Spring AMQP — Micrometer Integration](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer.html): legacy timers, names và tags.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): enable, template, listener, conventions và batch limitations.
- [Spring AMQP — Observation Documentation](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): meter/span names và default key-values.
- [Spring AMQP — Annotation-Driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): factories và `@RabbitListener`.
- [Spring AMQP — Rabbit Streams Support](https://docs.spring.io/spring-amqp/reference/stream.html): stream listener observation và offset semantics.
- [Spring Boot — AMQP Integration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): AMQP 0-9-1 starter, factory auto-configurer và conventions.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): Observation flags và Actuator properties.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): MeterRegistry, histogram, Prometheus.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, context propagation, sampling.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html): ObservationRegistry, handlers và conventions.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): count, time, histograms/percentiles.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): broker `/metrics`, queue metrics và detailed families.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): confirm/ack semantics.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): recoveries, duplicate deliveries và application responsibilities.





