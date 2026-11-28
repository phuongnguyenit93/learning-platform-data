# Kết hợp retry của Spring với DLX mà không tạo chu kỳ vô hạn

## 1. Tình huống: một message lỗi lặp lại mãi

Giả sử `Order Service` gửi sự kiện tạo đơn hàng vào queue `orders.created.q`. `Inventory Service` dùng `@RabbitListener` để giữ tồn kho, nhưng database đang tạm thời không truy cập được. Nếu consumer cứ thất bại rồi yêu cầu RabbitMQ **requeue ngay**, broker có thể giao lại chính message đó liên tục. Consumer lại ném exception, nhận lại message, tiếp tục ném exception: một vòng lặp nóng tiêu tốn CPU, network và tài nguyên của broker nhưng không giúp database phục hồi.

Một thiết kế thực tế thường tách hai giai đoạn:

1. **Retry ngắn, có giới hạn ngay trong Spring:** thử xử lý lại vài lần với khoảng nghỉ tăng dần cho lỗi tạm thời.
2. **Kết thúc lần delivery khi đã hết cơ hội:** reject/nack với `requeue=false`, để RabbitMQ chuyển thông điệp sang **dead-letter exchange (DLX)** và **dead-letter queue (DLQ)**, nơi có người hoặc quy trình riêng xem xét.

Bài này thuộc chương **Độ tin cậy trong Spring** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, hướng tới xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ qua Java/Spring AMQP, exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn có thể:

- Phân biệt **Spring Retry tại consumer**, **broker requeue**, **dead-lettering** và **republish**.
- Cấu hình `RetryOperationsInterceptor` với số lần thử và backoff hữu hạn cho `@RabbitListener`.
- Dùng `RejectAndDontRequeueRecoverer` để chuyển message thất bại sang DLX theo cấu hình queue.
- Khai báo exchange/queue/binding cho main queue và DLQ mà không hình thành tuyến quay lại vô hạn.
- Đo số lần retry, phát hiện message độc hại (*poison message*), giữ nguyên định danh nghiệp vụ khi xử lý lại và kiểm thử đường đi cuối cùng.

## 2. Bốn cơ chế thường bị nhầm

| Cơ chế | Nơi thực hiện | Khi nào xảy ra? | Điều cần chú ý |
| --- | --- | --- | --- |
| **Spring Retry** | Bên trong tiến trình consumer | Listener gặp exception; advice/interceptor gọi lại handler theo retry policy. | Có số lần thử và backoff; thường giữ **một delivery đang chờ ack** trong lúc thử lại. |
| **Broker requeue** | RabbitMQ broker | Consumer gửi `basicNack(..., requeue=true)` hoặc `basicReject(..., requeue=true)`, hoặc delivery chưa ack bị trả lại khi connection/channel đóng. | Có thể được giao lại rất nhanh, kể cả cho consumer khác; nếu không có chiến lược dừng sẽ thành vòng lặp. |
| **Dead-lettering qua DLX** | RabbitMQ broker | Message bị reject/nack với `requeue=false`, hết TTL, vượt giới hạn độ dài queue hoặc gặp điều kiện dead-letter khác được broker hỗ trợ. | Queue nguồn phải có DLX và đường routing hợp lệ; DLX chỉ là exchange, cần queue/binding để lưu message. |
| **Republish bởi ứng dụng** | Code producer/consumer | Ứng dụng chủ động publish một message mới sang exchange/queue khác. | Đây là một lần publish mới; cần xác nhận publish và xử lý ack message cũ cẩn thận để tránh mất/trùng. |

**Spring Retry không tự tạo DLQ.** Cơ chế retry chỉ gọi lại logic theo policy; DLX/DLQ được khai báo ở RabbitMQ. Ngược lại, chỉ cấu hình DLX cũng không tự thêm backoff hoặc giới hạn số lần thử trong Spring.

### Luồng có điểm dừng

```mermaid
flowchart TD
    P[Publisher] --> X{{orders.events.x}}
    X -->|orders.created| Q[(orders.created.q)]
    Q --> L[@RabbitListener]
    L --> D{Xử lý thành công?}
    D -->|Có| ACK[Container basicAck]
    D -->|Không| R{Còn lượt retry nội bộ?}
    R -->|Có| BO[Backoff có giới hạn]
    BO --> L
    R -->|Hết lượt| NACK[RejectAndDontRequeueRecoverer]
    NACK -->|basicReject / basicNack requeue=false| DLX{{orders.dlx}}
    DLX -->|orders.failed| DLQ[(orders.failed.q)]
    DLQ --> HOLD[Lưu để kiểm tra và xử lý lại có kiểm soát]
```

DLQ trong sơ đồ là **đích cuối có chủ đích**. Không gắn TTL/DLX để tự trả mọi message lỗi trong DLQ về `orders.created.q`; chỉ chuyển lại khi đã hiểu nguyên nhân và có giới hạn thử lại.

## 3. Những điều kiện quyết định message có vào DLQ hay không

Với `AcknowledgeMode.AUTO` của Spring Rabbit, listener container thông thường gửi `basicAck` sau khi handler xử lý thành công. Khi handler ném exception, container áp dụng error handler, retry advice và quyết định reject/nack hoặc requeue theo cấu hình.

Trong bài này, ta chọn:

1. **`acknowledge-mode: auto`:** container sở hữu acknowledgement.
2. **Stateless retry với `maxAttempts(3)`:** tối đa **ba lần thực thi handler cho một lần delivery**, gồm lần đầu và tối đa hai lần retry.
3. **`RejectAndDontRequeueRecoverer`:** khi đã hết số lần thử, báo cho container **không requeue** message.
4. **DLX trên queue nguồn:** RabbitMQ định tuyến message bị reject sang DLQ nếu exchange/binding tồn tại và hợp lệ.

Trường hợp message không được chuyển DLQ có thể bắt nguồn từ nhiều điểm: listener đã nuốt exception rồi trả về bình thường (container sẽ ack), không có DLX, DLX không tồn tại hoặc binding không khớp, lỗi quyền truy cập, hoặc listener/recoverer cấu hình không đúng.

### Ba kiểu phản ứng với một exception

| Hành vi sau khi listener lỗi | Broker xử lý delivery | Nguy cơ |
| --- | --- | --- |
| `basicAck` hoặc handler bắt lỗi rồi trả về bình thường | Message được coi là đã xử lý. | Mất cơ hội retry và không vào DLQ dù nghiệp vụ thất bại. |
| `basicNack(..., requeue=true)` | Message quay lại queue nguồn để giao lại. | Vòng lặp nóng không giới hạn nếu lỗi cố định. |
| `basicReject(..., requeue=false)` hoặc `basicNack(..., requeue=false)` | Message bị loại khỏi queue nguồn; nếu cấu hình hợp lệ, broker dead-letter nó. | Cần chắc chắn DLX/DLQ tồn tại và được giám sát. |

Không nên vừa dùng `acknowledge-mode: manual` tự ack/nack trong listener, vừa để một cơ chế retry/recoverer giả định container đang sở hữu ack theo `AUTO`. Hai cách quản lý acknowledgement cần được thiết kế riêng.

## 4. Chuẩn bị dự án Spring Boot

Ví dụ dưới đây dùng Java 17+, Spring Boot 3.x, Spring AMQP 3.x và AMQP 0-9-1. Các API được minh họa là `RabbitTemplate`, `@RabbitListener`, `SimpleRabbitListenerContainerFactory` và Spring Retry interceptor. Với phiên bản Spring Boot/Spring AMQP khác, cần đối chiếu dependency và API trước khi áp dụng production.

### 4.1. Dependency Maven

Trong dự án đã dùng Spring Boot parent/BOM để quản lý phiên bản, khai báo:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
    </dependency>
</dependencies>
```

Với Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.springframework.retry:spring-retry")
}
```

`spring-boot-starter-amqp` cung cấp Spring Rabbit và các abstraction AMQP. `spring-retry` cung cấp hạ tầng retry cần thiết khi tự cấu hình `RetryOperationsInterceptor`. Không cần tự thêm RabbitMQ Java Client phiên bản khác với dependency management của Spring Boot.

**Một đường retry là đủ cho ví dụ này:** ta cấu hình Spring Retry bằng interceptor Java; không bật song song `spring.rabbitmq.listener.simple.retry.enabled=true` để tránh vô tình tạo các tầng retry lồng nhau.

### 4.2. Kết nối RabbitMQ và listener mode

Trong `src/main/resources/application.yml`:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:/}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 5
        default-requeue-rejected: false
```

Các biến `RABBITMQ_USERNAME` và `RABBITMQ_PASSWORD` được cấp qua biến môi trường/secret, không viết mật khẩu vào source code. `localhost` chỉ dùng khi broker truy cập được từ môi trường chạy Java; Docker/Kubernetes thường cần tên service. Port AMQP không TLS phổ biến là `5672`; dùng TLS phải cấu hình listener và xác thực chứng chỉ phù hợp.

`acknowledge-mode: auto` của **Spring** có nghĩa container gửi ack sau thành công, khác với `autoAck=true` trong native `basicConsume()` vốn không chờ xử lý nghiệp vụ. `default-requeue-rejected: false` là cấu hình bảo vệ bổ sung cho những exception thông thường chưa được retry advice chuyển thành `AmqpRejectAndDontRequeueException`. Ở ví dụ chính, chính `RejectAndDontRequeueRecoverer` quyết định không requeue sau khi hết lượt.

Với một số lỗi conversion xảy ra **trước khi vào listener/advice**, error handler của Spring Rabbit có thể áp dụng chính sách fatal riêng. Vì vậy cấu hình này không có nghĩa mọi loại lỗi chắc chắn đều đi qua đủ ba lần retry.

## 5. Khai báo main queue, DLX và DLQ

Trong môi trường thử nghiệm, ta tạo topology:

```mermaid
flowchart LR
    PUB[OrderPublisher] -->|orders.created| MAIN_EX{{Direct exchange<br/>orders.events.x}}
    MAIN_EX -->|orders.created| MAIN_Q[(Main queue<br/>orders.created.q)]
    MAIN_Q -->|reject requeue=false<br/>x-dead-letter-exchange| DEAD_EX{{Direct DLX<br/>orders.dlx}}
    DEAD_EX -->|orders.failed| DEAD_Q[(DLQ<br/>orders.failed.q)]
```

Để dễ học, dùng một main queue và một DLQ riêng. Queue nguồn có hai argument: `x-dead-letter-exchange` và `x-dead-letter-routing-key` trỏ tới dead-letter exchange cùng routing key của DLQ. **DLQ không có cấu hình dead-letter quay lại main queue**.

Tạo `src/main/java/example/reliability/LocalRetryTopology.java`:

```java
package example.reliability;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("local")
public class LocalRetryTopology {
    public static final String MAIN_EXCHANGE = "orders.events.x";
    public static final String MAIN_QUEUE = "orders.created.q";
    public static final String MAIN_KEY = "orders.created";
    public static final String DEAD_EXCHANGE = "orders.dlx";
    public static final String DEAD_QUEUE = "orders.failed.q";
    public static final String DEAD_KEY = "orders.failed";

    @Bean
    public DirectExchange ordersExchange() {
        return new DirectExchange(MAIN_EXCHANGE, true, false);
    }

    @Bean
    public DirectExchange ordersDeadLetterExchange() {
        return new DirectExchange(DEAD_EXCHANGE, true, false);
    }

    @Bean
    public Queue ordersMainQueue() {
        return QueueBuilder.durable(MAIN_QUEUE)
                .deadLetterExchange(DEAD_EXCHANGE)
                .deadLetterRoutingKey(DEAD_KEY)
                .build();
    }

    @Bean
    public Queue ordersDeadLetterQueue() {
        // Không cấu hình DLX, TTL hay tuyến quay lại main queue ở đây.
        return QueueBuilder.durable(DEAD_QUEUE).build();
    }

    @Bean
    public Binding ordersMainBinding(
            @Qualifier("ordersMainQueue") Queue queue,
            @Qualifier("ordersExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(MAIN_KEY);
    }

    @Bean
    public Binding ordersDeadBinding(
            @Qualifier("ordersDeadLetterQueue") Queue queue,
            @Qualifier("ordersDeadLetterExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange).with(DEAD_KEY);
    }
}
```

`@Profile("local")` giới hạn ví dụ tự khai báo topology ở local. Trong production, nên thống nhất ownership giữa ứng dụng và hạ tầng: nếu IaC/broker policy sở hữu DLX, service chỉ publish/consume trên tài nguyên đã có và không tự thay đổi queue arguments. Các tham số khai báo cứng (`x-arguments`) có thể gây `PRECONDITION_FAILED` khi queue cùng tên đã tồn tại với cấu hình khác. RabbitMQ hỗ trợ cấu hình dead-letter bằng policy và việc quản lý policy tập trung thường dễ thay đổi hơn hardcoded `x-dead-letter-exchange`; nếu vừa có policy vừa có x-argument tường minh, argument của client thường được ưu tiên.

**Chú ý về tính bền vững:** queue `durable` không làm mọi message tự động bền vững. Publisher cần cân nhắc `deliveryMode=PERSISTENT`, publisher confirms và khả năng sẵn sàng của broker. Quá trình dead-lettering cũng có những giới hạn bảo đảm riêng; đừng giả định một DLX luôn chuyển dữ liệu thành công khi queue đích, quyền hoặc cluster gặp sự cố.

## 6. Cấu hình retry có giới hạn cho `@RabbitListener`

Spring Rabbit cho phép gắn `RetryOperationsInterceptor` vào advice chain của listener container. Khi handler báo lỗi nghiệp vụ tạm thời, interceptor quyết định thử lại trong **cùng luồng xử lý một delivery**. Khi quá số lần cho phép, `RejectAndDontRequeueRecoverer` yêu cầu container reject message mà không requeue.

Tạo `src/main/java/example/reliability/RetryListenerConfiguration.java`:

```java
package example.reliability;

import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RetryListenerConfiguration {

    @Bean("boundedRetryContainerFactory")
    public SimpleRabbitListenerContainerFactory boundedRetryContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();

        // Giữ các thuộc tính do Boot cấu hình: ack mode, prefetch,
        // concurrency, converter và các thiết lập container khác.
        configurer.configure(factory, connectionFactory);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(500L, 2.0, 2_000L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build()
        );

        return factory;
    }
}
```

`ConnectionFactory` ở đây là interface `org.springframework.amqp.rabbit.connection.ConnectionFactory` của Spring, không phải native `com.rabbitmq.client.ConnectionFactory`. `SimpleRabbitListenerContainerFactoryConfigurer` giúp áp dụng các thiết lập `spring.rabbitmq.listener.simple.*` của Spring Boot vào custom factory.

Ý nghĩa các tham số:

| Thiết lập | Giá trị demo | Ý nghĩa |
| --- | --- | --- |
| `stateless()` | Bật | Retry diễn ra khi interceptor vẫn đang xử lý cùng một delivery; không cố duy trì retry state xuyên qua broker redelivery. |
| `maxAttempts(3)` | 3 | **Lần gọi đầu + tối đa 2 lần gọi lại**, không phải 3 lần retry bổ sung. |
| `backOffOptions(500, 2.0, 2000)` | Mili giây | Khoảng nghỉ thử lại tăng theo hệ số 2, có trần 2 giây; với ba attempts điển hình có khoảng nghỉ 500 ms rồi 1.000 ms. |
| `RejectAndDontRequeueRecoverer` | Bật | Sau khi retry cạn, làm phát sinh điều kiện reject không requeue để queue nguồn dead-letter message theo cấu hình RabbitMQ. |

**Giới hạn:** retry nội bộ giữ consumer thread bận trong thời gian xử lý và chờ backoff; nhiều message lỗi đồng thời có thể làm cạn khả năng xử lý message tốt. Với độ trễ dài hàng phút/giờ, nên cân nhắc thiết kế delayed retry bằng queue hoặc scheduler, với **ngân sách retry hữu hạn**, thay vì giữ thread sleep quá lâu.

### Vì sao không chọn `ImmediateRequeueMessageRecoverer` ở đây?

`ImmediateRequeueMessageRecoverer` hoặc việc ném `ImmediateRequeueAmqpException` thể hiện ý định đưa message về queue nguồn. Nếu không bổ sung cơ chế giới hạn số lần redelivery của broker, message cố định lỗi có thể quay lại liên tục. Bài này dùng **terminal dead-letter** sau retry nội bộ để có điểm dừng quan sát được.

## 7. Listener và publisher tối giản để kiểm thử

### 7.1. Listener ném exception để Spring Retry xử lý

Tạo `src/main/java/example/reliability/OrderConsumer.java`:

```java
package example.reliability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConsumer {

    @RabbitListener(
            queues = LocalRetryTopology.MAIN_QUEUE,
            containerFactory = "boundedRetryContainerFactory"
    )
    public void consume(String payload) {
        System.out.println("Processing delivery: " + payload);

        // Chỉ để mô phỏng poison message trong môi trường test.
        if (payload.startsWith("fail:")) {
            throw new IllegalStateException("Simulated inventory failure");
        }

        System.out.println("Processed successfully: " + payload);
    }
}
```

Nếu payload là `ok:order-101`, listener trả về bình thường: container ACK và message không vào DLQ. Với `fail:order-102`, handler ném exception ở cả ba lần thử. Sau retry cuối cùng, recoverer từ chối requeue; broker dead-letter delivery đó sang `orders.failed.q` nếu topology hợp lệ.

**Không bắt exception chỉ để log rồi return:** với `acknowledge-mode: auto`, một method nuốt lỗi và trả về bình thường có thể khiến message bị ack ngay cả khi nghiệp vụ chưa hoàn tất. Nếu muốn quản lý lỗi tại listener, chỉ return khi đã có kết quả nghiệp vụ hợp lệ hoặc một chính sách xử lý thay thế đã hoàn tất đáng tin cậy.

### 7.2. Publisher phát message thử

Tạo `src/main/java/example/reliability/OrderPublisher.java`:

```java
package example.reliability;

import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String eventId, String payload) {
        rabbitTemplate.convertAndSend(
                LocalRetryTopology.MAIN_EXCHANGE,
                LocalRetryTopology.MAIN_KEY,
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                }
        );
    }
}
```

`eventId` là định danh sự kiện nghiệp vụ để hỗ trợ log và idempotency. Ví dụ chưa triển khai publisher confirms hoặc transactional outbox; `convertAndSend()` kết thúc thành công **không xác nhận consumer đã xử lý** và cũng chưa cung cấp bảo đảm gửi đúng một lần. Khi đưa vào production, kết hợp publisher confirms và cơ chế đảm bảo lưu thông tin phát sự kiện phù hợp.

### 7.3. Entry point Spring Boot

Tạo `src/main/java/example/reliability/RetryDlqApplication.java`:

```java
package example.reliability;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class RetryDlqApplication {
    public static void main(String[] args) {
        SpringApplication.run(RetryDlqApplication.class, args);
    }
}
```

Khi kiểm thử local, đặt `SPRING_PROFILES_ACTIVE=local`, cấu hình credentials/vhost rồi gọi `OrderPublisher.publish("evt-101", "ok:order-101")` và `OrderPublisher.publish("evt-102", "fail:order-102")` từ một integration test hoặc endpoint dành riêng cho dev. Không tự động gửi message giả mỗi lần service khởi động.

### 7.4. Kỳ vọng khi chạy

Với một message thành công, log thông thường có một dòng `Processed successfully`. Với message cố tình thất bại, có thể thấy ba dòng `Processing delivery: fail:order-102` (tương ứng ba attempts), sau đó message xuất hiện ở **`orders.failed.q`** với metadata dead-letter do broker bổ sung. Đừng dựa vào thứ tự log tuyệt đối khi có nhiều consumer, hoặc giả định các lần retry nội bộ là ba lần broker giao message mới.

Xem `orders.created.q` và `orders.failed.q` ở RabbitMQ Management UI trên đúng vhost: sau khi xử lý ổn định, message lỗi không còn trong queue nguồn và được lưu ở DLQ; số lượng có thể khác nếu có consumer khác đang đọc DLQ hoặc bạn gửi nhiều message. **Chưa cấu hình consumer tự xử lý DLQ** trong ví dụ này để tránh xóa nhầm thông điệp cần điều tra.

## 8. Chặn vòng lặp ở cả Spring lẫn RabbitMQ

Vòng lặp có thể xuất hiện ở nhiều tầng. Cần xem đầy đủ đường đi, không chỉ đặt `maxAttempts`.

### 8.1. Retry nội bộ phải có giới hạn

Một `RetryOperationsInterceptor` với max attempts hữu hạn sẽ thoát sau khi handler liên tục ném exception. Nhưng nếu interceptor hết lượt rồi lại ném lỗi để container gửi **requeue=true**, broker sẽ tạo một delivery mới và bắt đầu lại từ attempt đầu tiên. Như vậy **maxAttempts=3 vẫn có thể bị lặp vô hạn qua nhiều delivery**.

Vì thế điểm kết thúc phải là **reject/nack với `requeue=false`**, hoặc một cơ chế retry bên ngoài được giới hạn ngân sách. Trong ví dụ, `RejectAndDontRequeueRecoverer` và cấu hình bảo vệ `default-requeue-rejected=false` ngăn việc tự động requeue lỗi thường gặp.

### 8.2. DLQ là đích cuối, không nối tự động trở lại main queue

Một cấu hình dễ gây vòng lặp nguy hiểm:

```text
main queue --reject--> DLX --> DLQ --TTL hết--> main exchange --> main queue
```

Nếu message vẫn chứa lỗi cố định và không có bộ đếm ngân sách được thực thi đáng tin cậy, nó có thể đi qua chu trình vô hạn. TTL chỉ trì hoãn vòng lặp; **TTL không tự giới hạn số lượt**. Không tự động cấu hình queue DLQ để dead-letter về lại main queue trong ví dụ.

Với retry dài hơn vài giây, có thể thiết kế **retry queues riêng** hoặc scheduler, nhưng phải có số tầng cố định hoặc retry budget được lưu/kiểm tra rõ ràng trước mỗi lần chuyển tiếp. Ví dụ chỉ cho phép `main -> retry-1 -> retry-2 -> terminal-DLQ`; không có tuyến từ terminal-DLQ quay về main. Nếu dùng republish do ứng dụng quản lý, phân biệt logical `eventId` với attempt ID, cập nhật số lần thử trước khi gửi lại và bảo vệ bằng idempotency.

### 8.3. `x-death` và `redelivered` không phải số lần Spring Retry

RabbitMQ có thể bổ sung header `x-death` khi dead-letter một message, chứa thông tin về queue, lý do và số lần dead-letter; chi tiết encoding, thứ tự và các trường có thể phụ thuộc phiên bản broker. `x-death` không tăng theo mỗi lần handler bị Spring Retry gọi lại **trong cùng một delivery**. Flag `redelivered` cũng không phải bộ đếm attempts đáng tin cậy.

Vì thế không lấy `x-death.count == maxAttempts` để suy ra số lần Spring Retry đã chạy. Khi thiết kế retry xuyên broker, cần quản lý ngân sách thử lại ở tầng kiểm soát phù hợp, không chỉ dựa vào header do message tự mang. Header có thể bị thay đổi hoặc mất qua quá trình republish; một message không có `x-death` chưa chắc chưa từng được ứng dụng xử lý.

### 8.4. DLQ consumer không được tự tạo vòng lặp mới

Một consumer đọc DLQ và tự động publish mọi message về main exchange ngay khi nhận được sẽ phá vỡ điểm dừng vừa thiết kế. Nếu `@RabbitListener` của DLQ dùng AUTO ack nhưng công cụ redrive trả về thành công ngay sau khi submit tác vụ bất đồng bộ, message có thể bị xóa trước khi phát lại thực sự được xác nhận.

Hãy coi redrive là **một thao tác quản trị/khôi phục có kiểm soát**: ghi nhận lý do lỗi, sửa nguyên nhân hoặc loại bỏ poison message, giới hạn số lượt phát lại, xác nhận publish vào exchange đích và chỉ ack bản DLQ khi điều kiện nghiệp vụ đã thỏa. Với message có thể được gửi lại, consumer chính phải xử lý idempotent.

### 8.5. Không trộn lẫn nhiều cơ chế retry ngoài dự kiến

Trong Spring có nhiều tầng có thể tự retry: Spring Retry interceptor ở container, `@Retryable` trên service, retry của HTTP client/database, tác vụ republish và requeue từ broker. Nếu mỗi tầng đều thử ba lần, tổng số lần gọi tới dịch vụ phía sau có thể tăng theo tích của các tầng (ví dụ 3 × 3 = 9, chưa tính broker redelivery).

Chọn **một retry budget thống nhất theo yêu cầu nghiệp vụ**, biết tầng nào giữ thread/delivery, tầng nào tạo message mới và đâu là điểm dừng. Retry có backoff và jitter phù hợp giúp tránh nhiều consumer đồng loạt thử lại khi một phụ thuộc bị sự cố.

## 9. Khi nào nên retry và khi nào nên reject ngay?

Không phải mọi exception đều đáng retry. Việc thử lại một JSON không hợp lệ thường chỉ tốn tài nguyên; ngược lại lỗi tạm thời từ database hoặc API có thể tự phục hồi sau khoảng chờ.

| Loại lỗi | Ví dụ | Hướng xử lý thường hợp lý |
| --- | --- | --- |
| **Tạm thời** | Timeout khi gọi database, mạng mất chốc lát, downstream báo quá tải. | Một số lần retry có backoff, sau đó DLQ hoặc delayed retry có giới hạn. |
| **Vĩnh viễn do dữ liệu** | Schema sai, thiếu trường bắt buộc, định danh không hợp lệ. | Reject không requeue và đưa vào DLQ/quarantine để kiểm tra; tránh retry lặp vô ích. |
| **Thất bại sau khi đã thực hiện một phần** | Database commit thành công nhưng lỗi trước khi ack. | Idempotency và transaction boundary rõ ràng; vẫn có thể bị redelivery. |
| **Broker/topology không sẵn sàng** | DLX không có binding, queue đã đổi argument, thiếu quyền. | Khắc phục cấu hình và broker; không tăng maxAttempts một cách mù quáng. |

Ví dụ `RetryInterceptorBuilder.stateless()` phía trên thử lại lỗi ném từ listener mà interceptor nhận được theo retry policy mặc định. Nếu nghiệp vụ có nhiều loại lỗi, bổ sung phân loại exception trong retry policy hoặc tách luồng reject lỗi vĩnh viễn; cần tính đến exception wrapper do Spring listener tạo ra. Đừng giả định chỉ ném `AmqpRejectAndDontRequeueException` từ business method là đủ để bỏ qua mọi tầng retry đã gắn trước nó.

**Lưu ý conversion error:** một message JSON sai có thể thất bại trong bước converter, trước khi method `@RabbitListener` được gọi. Spring Rabbit có `ConditionalRejectingErrorHandler` với cách phân loại một số lỗi fatal để reject không requeue; hành vi cụ thể phụ thuộc phiên bản và cấu hình. Cần kiểm thử riêng lỗi dữ liệu và lỗi nghiệp vụ, không dùng một ca test để suy ra mọi loại exception.

## 10. Acknowledgement và tính nhất quán khi ghi dữ liệu

Retry + DLX chủ yếu quyết định **message đi về đâu khi handler thất bại**, không bảo đảm nghiệp vụ xử lý đúng một lần. Xem các tình huống:

| Thời điểm lỗi | Điều có thể xảy ra | Yêu cầu thiết kế |
| --- | --- | --- |
| Handler lỗi trước khi ghi DB | Spring retry trong cùng delivery. | Xác định lỗi tạm thời hay vĩnh viễn, chọn backoff hợp lý. |
| DB ghi một phần rồi handler ném exception | Retry có thể lặp lại tác vụ đã thực hiện một phần. | Transaction, outbox và idempotency. |
| DB commit xong nhưng connection mất trước ack | Broker có thể giao lại message dù nghiệp vụ đã hoàn thành. | Kiểm tra `eventId` đã xử lý, tránh trừ tồn kho hai lần. |
| Retry cạn, DLX/DLQ lỗi hoặc không có binding | Message có thể không được lưu tại DLQ như mong đợi. | Giám sát DLX, xác minh cấu hình/permission và xem xét bảo đảm dead-letter tùy queue type. |
| Operator redrive DLQ về main queue | Có một delivery mới của cùng logical event. | Giới hạn redrive và giữ logical event ID để xử lý chống trùng. |

Đối với một ứng dụng Spring dùng `acknowledge-mode: auto`, để container ACK sau khi dữ liệu ghi thành công, handler nên hoàn thành đồng bộ theo transaction boundary phù hợp. Không ACK ngay sau khi đưa tác vụ vào executor rồi để công việc chạy nền mà không có cơ chế bảo đảm tiếp nhận bền vững.

Nếu cần tính nhất quán xuyên database và RabbitMQ publisher, cơ chế **transactional outbox** cùng publisher confirms thường hữu ích. Nếu cần consumer chống trùng, lưu processed-event ID hoặc dùng cập nhật có điều kiện/unique constraint trong cùng transaction của nghiệp vụ. Những cơ chế này bổ trợ cho retry và DLQ; không thể thay bằng tăng số lần retry.

## 11. Kiểm thử để chứng minh không còn vòng lặp

Trong môi trường local/test cô lập, thực hiện các trường hợp sau:

| Ca | Hành động | Kỳ vọng |
| --- | --- | --- |
| **T1 — Thành công** | Publish `ok:order-101`. | Listener chạy một lần trong điều kiện bình thường; container ACK; không vào DLQ. |
| **T2 — Poison message** | Publish `fail:order-102`. | Handler tối đa ba attempts trong cùng delivery; sau đó reject không requeue; DLQ nhận một message nếu tuyến DLX hợp lệ. |
| **T3 — Restart consumer** | Sau T2, restart ứng dụng. | Message vẫn ở DLQ; không tự quay lại main queue chỉ vì consumer restart. |
| **T4 — DLX/binding sai** | Trong vhost test, cố tình cấu hình routing dead-letter không khớp. | Phát hiện message không tới DLQ; quan sát log/metric thay vì giả định DLX luôn bảo đảm lưu message. |
| **T5 — Lỗi conversion** | Gửi payload sai loại với listener chuyển đổi DTO trong test riêng. | Quan sát error handler; không mặc định chạy đúng ba attempts của business handler. |
| **T6 — Mô phỏng downstream chậm** | Tăng latency giả lập và số message lỗi. | Theo dõi số thread bận, `unacked`, `ready`, DLQ depth; xác nhận hệ thống không cạn tài nguyên. |
| **T7 — Redrive thủ công** | Chỉ sau khi sửa lỗi, phát lại một message DLQ bằng công cụ có kiểm soát. | Không phát lại vô hạn; message có ID ổn định và consumer xử lý idempotent. |

### Các chỉ số nên theo dõi

- **Ở listener:** tổng số delivery, số lần gọi handler, số lần retry, exception type, thời gian backoff, thành công/thất bại cuối cùng.
- **Ở broker:** `messages_ready`, `messages_unacknowledged` của main queue; số message và độ tuổi ở DLQ; consumer count và delivery rate.
- **Ở quy trình redrive:** số message chờ xem xét, số được phát lại, số tiếp tục thất bại và số vượt retry budget.
- **Ở tầng nghiệp vụ:** độ trễ database/API, số lỗi tạm thời, số event bị phát lại hoặc xử lý trùng.

Quan sát log theo `eventId`/`messageId`, routing key và thời điểm xử lý; tránh in password, URI có secret hoặc toàn bộ payload nhạy cảm. Một DLQ tăng liên tục là dấu hiệu cần xử lý nguyên nhân, không phải lời mời tự động gửi lại mọi message.

## 12. Những lỗi cấu hình phổ biến

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| Message lỗi bị giao lại mãi, không vào DLQ | Recoverer requeue, `defaultRequeueRejected=true`, thiếu terminal reject hoặc có consumer/redrive loop. | Xem exception cuối cùng, advice chain và đường route. |
| `maxAttempts=3` nhưng tổng số lần xử lý rất nhiều | Broker redelivery hoặc các tầng retry lồng nhau. | Phân biệt handler attempts và broker deliveries; rà soát `@Retryable`/interceptor/republish. |
| DLQ trống dù listener đã reject | DLX không tồn tại, binding không khớp, sai vhost hoặc quyền, message bị dead-letter sang nơi khác. | Xem `x-dead-letter-exchange`, routing key, queue bindings và broker logs. |
| Message “mất” sau lỗi | Handler đã nuốt exception rồi trả về; không cấu hình DLX; dead-letter publish thất bại. | Kiểm tra ACK/NACK, DLX, lỗi broker và code error handling. |
| `PRECONDITION_FAILED` khi startup | Queue đã tồn tại với DLX/argument khác. | So sánh queue arguments/policy; thiết kế migration thay vì redeclare bừa. |
| Consumer treo/chậm khi downstream lỗi | Backoff nội bộ chiếm thread; prefetch/concurrency không phù hợp. | Đo latency, số thread và `unacked`; giảm retry ngắn, dùng delayed retry có budget khi cần. |
| DLQ bị xử lý lại rồi lặp lỗi | Consumer của DLQ tự động republish hoặc queue TTL chuyển lại main. | Xóa route vòng tròn hoặc thêm ngân sách retry hữu hạn và quy trình redrive riêng. |

## 13. Câu hỏi tự kiểm tra và bài tập

1. Vì sao đặt `maxAttempts(3)` vẫn có thể gây xử lý vô hạn nếu lỗi cuối cùng làm container requeue về broker?
2. Với `maxAttempts(3)`, listener chạy bao nhiêu lần cho một delivery? `x-death` có tăng ba lần không?
3. `RejectAndDontRequeueRecoverer` làm gì, và RabbitMQ cần cấu hình topology gì để đưa message vào DLQ?
4. Vì sao DLQ có TTL rồi dead-letter trở lại queue chính là rủi ro nếu không có cơ chế giới hạn số vòng?
5. Tại sao `AcknowledgeMode.AUTO` của Spring không đồng nghĩa broker auto-ack ngay khi giao message?
6. Một message có JSON sai schema có nhất thiết đi qua đủ ba lần gọi `@RabbitListener` không? Điều gì xử lý lỗi xảy ra trước method?
7. Nếu business handler commit DB rồi mất connection trước ACK, retry và DLQ có ngăn được xử lý trùng không? Cần cơ chế nào?
8. Khi cần thử lại sau 30 phút, nên cân nhắc giải pháp nào thay cho việc giữ consumer thread ngủ trong Spring Retry?

**Bài tập mở rộng:** thiết kế một hệ thống có lỗi tạm thời được thử lại ngắn trong consumer, lỗi kéo dài được giữ ở terminal DLQ và một công cụ redrive của operator. Hãy ghi rõ ngân sách retry tổng, thời gian chờ, người sở hữu việc phát lại, logical event ID, điểm ghi nhận publisher confirm và cách xử lý dữ liệu trùng.

**Tiêu chí hoàn thành:** cấu hình được Spring Retry có **max attempts hữu hạn**, gắn recoverer để reject với **`requeue=false`**, khai báo và quan sát main queue → DLX → terminal DLQ, chứng minh một poison message dừng sau số lần thử mong đợi, đồng thời phân biệt được retry trong ứng dụng với redelivery từ broker. Đây là nền tảng để xây dựng consumer RabbitMQ đáng tin cậy trong Spring AMQP mà không tạo vòng lặp retry vô hạn.
