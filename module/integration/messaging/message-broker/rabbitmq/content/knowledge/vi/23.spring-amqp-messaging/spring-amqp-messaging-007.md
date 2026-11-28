# RabbitListenerContainerFactory và cấu hình theo nhóm listener

Khi ứng dụng Spring Boot nhận thông điệp RabbitMQ bằng `@RabbitListener`, phương thức Java chỉ là phần xử lý nghiệp vụ. Phía sau mỗi listener là một **message listener container** duy trì kết nối với broker, đăng ký consumer, nhận delivery, gọi phương thức xử lý, quản lý acknowledgement, lỗi và vòng đời. **`RabbitListenerContainerFactory`** là nơi tạo và cấu hình những container này.

Một hệ thống có thể có listener xử lý thanh toán cần kiểm soát chặt số message đang xử lý, listener gửi thông báo cần throughput cao và listener ghi sổ kiểm toán cần ACK thủ công. Mỗi loại có thể dùng một factory riêng. Đồng thời, thuộc tính **`group`** của `@RabbitListener` cho phép gom các container thành một nhóm để quản lý chúng cùng lúc.

Bài học thuộc chương **Gửi nhận với Spring AMQP** của module RabbitMQ. Phạm vi là **AMQP 0-9-1 qua Spring AMQP**, tích hợp exchange, queue, binding, routing, consumer acknowledgement, retry, dead-letter và kiểm soát tải. Ví dụ sử dụng **Spring Boot 3.5, Java 17+**; lưu ý khác biệt tên starter và package configurer ở Spring Boot 4.x.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả vai trò của `RabbitListenerContainerFactory`, `MessageListenerContainer`, `RabbitListenerEndpointRegistry` và `@RabbitListener`.
2. Phân biệt **factory dùng chung** với **group chứa các container**; hiểu rằng group không phải một consumer group của RabbitMQ.
3. Tạo nhiều `SimpleRabbitListenerContainerFactory` và gắn factory theo từng listener bằng `containerFactory`.
4. Cấu hình riêng concurrency, prefetch, acknowledgement mode, retry và cách xử lý message thất bại.
5. Chọn giữa `SimpleMessageListenerContainer` và `DirectMessageListenerContainer` theo đặc điểm workload.
6. Dùng `id`, `group` và `RabbitListenerEndpointRegistry` để quan sát, tạm dừng hoặc tiếp tục từng listener/nhóm listener.
7. Đo và điều chỉnh tải trên RabbitMQ, kiểm thử ACK, dead-letter và graceful shutdown.

## 2. Kiến trúc của annotation-driven consumer

Khi Spring quét một phương thức `@RabbitListener`, hạ tầng listener tìm một bean `RabbitListenerContainerFactory` để **tạo container** phục vụ endpoint đó. Container chạy trong thời gian ứng dụng hoạt động; nó là bộ phận thực sự giao tiếp với RabbitMQ.

```mermaid
flowchart TD
    S["Spring ApplicationContext"] --> A["@RabbitListener endpoints"]
    S --> F1["paymentsListenerFactory"]
    S --> F2["notificationsListenerFactory"]
    A -->|containerFactory = paymentsListenerFactory| F1
    A -->|containerFactory = notificationsListenerFactory| F2
    F1 --> C1["Container: payments-main"]
    F2 --> C2["Container: notifications-main"]
    C1 --> Q1["Queue: demo.payments"]
    C2 --> Q2["Queue: demo.notifications"]
    C1 -.-> G1["group: payment-listeners"]
    C2 -.-> G2["group: notification-listeners"]
    R["RabbitListenerEndpointRegistry"] --> C1
    R --> C2
```

| Thành phần | Vai trò | Được dùng khi nào? |
|---|---|---|
| `@RabbitListener` | Mô tả endpoint: queue, ID, factory, group và các override | Khi đánh dấu phương thức/lớp xử lý |
| `RabbitListenerContainerFactory` | Giao diện tạo listener container cho endpoint | Khi Spring đăng ký listener |
| `SimpleRabbitListenerContainerFactory` | Tạo `SimpleMessageListenerContainer` (SMLC) | Khi cần SMLC với concurrency và prefetch riêng |
| `DirectRabbitListenerContainerFactory` | Tạo `DirectMessageListenerContainer` (DMLC) | Khi muốn mô hình dispatch trực tiếp |
| `MessageListenerContainer` | Giữ consumer đang chạy, xử lý delivery và lifecycle | Trong runtime |
| `RabbitListenerEndpointRegistry` | Quản lý container tạo từ annotation theo `id` | Khi cần start/stop hoặc quan sát |
| `group` của `@RabbitListener` | Đăng ký collection các container có cùng tên group | Khi cần quản lý một tập listener |

**Factory khác container:** Một bean factory có thể tạo **nhiều container**, mỗi `@RabbitListener` thông thường có container riêng. Thay đổi thuộc tính của factory sau khi các container đã được tạo **không tự bảo đảm** cập nhật toàn bộ container đang chạy; hãy cấu hình trước khi đăng ký endpoint hoặc thay đổi qua API runtime phù hợp.

**Group khác factory:** Các listener cùng `group` có thể dùng các factory khác nhau. Ngược lại, hai listener cùng factory vẫn có thể thuộc hai group khác nhau. `group` là cơ chế quản lý trong **Spring ApplicationContext**, không tự tạo exchange, queue, partition, routing hay cơ chế consumer group trên broker.

## 3. Chọn SMLC hay DMLC?

Spring AMQP có hai container chính cho RabbitMQ AMQP 0-9-1:

| Tiêu chí | SMLC: `SimpleMessageListenerContainer` | DMLC: `DirectMessageListenerContainer` |
|---|---|---|
| Mô hình gọi listener | Delivery qua queue nội bộ, consumer có thread xử lý riêng | Callback trên thread dispatch của RabbitMQ Java Client |
| Cấu hình concurrency | `concurrentConsumers`, `maxConcurrentConsumers` | `consumersPerQueue` |
| Tăng/giảm consumer tự động theo tải | Có cơ chế điều chỉnh từ min tới max | Không có autoscale tương tự; điều chỉnh consumers/queue bằng API |
| Thêm/bớt queue lúc đang chạy | Có thể cần khởi tạo lại consumer liên quan | Có thể thay đổi hiệu quả hơn cho các queue không bị ảnh hưởng |
| `consumerBatchEnabled` và batching một số tính năng | Hỗ trợ | Không hỗ trợ toàn bộ tính năng batching của SMLC |
| Thích hợp | Nhiều workload nghiệp vụ, cần scaling cấu hình đơn giản | Workload cần dispatch trực tiếp, mô hình consumer theo queue |

**SMLC không có nghĩa luôn chậm hơn DMLC**, và DMLC không có nghĩa luôn tốt hơn. Quyết định phải dựa trên throughput, latency, số queue, mô hình thread, tính năng batching và kết quả đo tải. Với ứng dụng Spring Boot đơn giản, SMLC thường là lựa chọn ban đầu hợp lý.

Ở `@RabbitListener(concurrency = "...")`, cú pháp phụ thuộc container:

- **SMLC**: `"3"` đặt số consumer cố định ban đầu; `"2-6"` đặt min/max concurrency.
- **DMLC**: dùng một số nguyên như `"3"` để đặt **consumers per queue**; không dùng cú pháp `"2-6"`.

## 4. Spring Boot tạo factory mặc định ra sao?

Với dependency RabbitMQ và hạ tầng listener đã được bật, Spring Boot tạo factory mặc định khi không có bean `RabbitListenerContainerFactory` do ứng dụng tự định nghĩa. Bean quy ước có tên:

```text
rabbitListenerContainerFactory
```

Khi viết `@RabbitListener(queues = "demo.payments")` mà không chỉ rõ `containerFactory`, annotation infrastructure sử dụng factory mặc định này. Nếu tự đăng ký bean có cùng tên, bạn đang thay thế điểm mặc định; nên đảm bảo bean được cấu hình đầy đủ.

Với **Spring Boot 3.5**, sử dụng starter:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Với **Spring Boot 4.x**, starter dành riêng cho RabbitMQ AMQP 0-9-1 là `spring-boot-starter-rabbitmq`. Cùng tên class `SimpleRabbitListenerContainerFactoryConfigurer` nhưng package từ `org.springframework.boot.autoconfigure.amqp` (Boot 3.x) thành `org.springframework.boot.rabbitmq.autoconfigure` (Boot 4.x). **Không lấy class configurer từ package của Boot khác phiên bản đang dùng.**

Cấu hình mặc định trong `application.yml`, dùng biến môi trường cho mật khẩu:

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 1
        max-concurrency: 3
        prefetch: 20
        default-requeue-rejected: false
```

Ví dụ `guest/guest` chỉ dành cho broker local có cấu hình mặc định; production cần account riêng, quyền phù hợp và secret an toàn. Thuộc tính `spring.rabbitmq.listener.simple.*` tác động lên **factory simple được Boot cấu hình**; với custom factory, nên gọi `SimpleRabbitListenerContainerFactoryConfigurer.configure(...)` trước rồi mới override những giá trị cần phân biệt.

> **Đặc biệt về ACK:** `acknowledge-mode: auto` trong Spring AMQP là **container tự ACK sau khi listener xử lý thành công**. Đây **không phải** `basicConsume(autoAck=true)` của RabbitMQ Java Client. Chế độ `none` mới tương ứng broker coi message là được xác nhận khi giao, không chờ xử lý nghiệp vụ.

## 5. Tạo nhiều RabbitListenerContainerFactory theo nhóm nghiệp vụ

Hệ thống ví dụ có ba loại message:

1. **Payment:** cần bảo vệ database khỏi quá nhiều công việc đồng thời, `prefetch` thấp và đẩy lỗi vĩnh viễn sang DLQ.
2. **Notification:** tác vụ nhanh, chấp nhận prefetch lớn hơn; cũng có DLQ khi lỗi.
3. **Audit:** ưu tiên xác nhận thủ công sau khi ghi dữ liệu idempotent.

Một cấu hình rõ ràng là tạo **ba factory riêng và một default factory**. Dùng `SimpleRabbitListenerContainerFactoryConfigurer` để thừa hưởng thiết lập chung của Spring Boot (converter, observation/retry properties được Boot hỗ trợ), rồi thay đổi những thông số liên quan từng workload.

Tạo `RabbitListenerFactories.java` cho **Spring Boot 3.5**:

```java
package example.messaging;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitListenerFactories {

    @Bean("rabbitListenerContainerFactory")
    SimpleRabbitListenerContainerFactory defaultListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        return factory;
    }

    @Bean("paymentsListenerFactory")
    SimpleRabbitListenerContainerFactory paymentsListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(4);
        factory.setPrefetchCount(10);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("notificationsListenerFactory")
    SimpleRabbitListenerContainerFactory notificationsListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(50);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }

    @Bean("auditListenerFactory")
    SimpleRabbitListenerContainerFactory auditListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setConcurrentConsumers(1);
        factory.setMaxConcurrentConsumers(1);
        factory.setPrefetchCount(1);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        return factory;
    }
}
```

Trong **Spring Boot 4.x**, chỉ đổi import configurer thành:

```java
import org.springframework.boot.rabbitmq.autoconfigure.SimpleRabbitListenerContainerFactoryConfigurer;
```

Các tên bean `paymentsListenerFactory`, `notificationsListenerFactory` và `auditListenerFactory` phải trùng chính xác với giá trị `containerFactory` trên `@RabbitListener`.

**Phân biệt ba lớp cấu hình:** connection factory giải quyết kết nối tới broker; listener container factory giải quyết cách consumer được chạy; topology bean hoặc `RabbitAdmin` giải quyết exchange/queue/binding. Đổi concurrency/prefetch **không tự khai báo thêm queue**.

## 6. Khai báo topology, binding và DLQ cho ví dụ

Để quan sát đúng hậu quả khi từ chối message, ta khai báo direct exchange `demo.events`, DLX `demo.dead` và ba queue làm việc cùng ba dead-letter queue:

```mermaid
flowchart LR
    P["RabbitTemplate"] --> E["demo.events (direct)"]
    E -->|"payments.created"| Q1["demo.payments"]
    E -->|"notifications.send"| Q2["demo.notifications"]
    E -->|"audit.recorded"| Q3["demo.audit"]
    Q1 -->|"reject / no requeue"| X["demo.dead (direct)"]
    Q2 -->|"reject / no requeue"| X
    Q3 -->|"reject / no requeue"| X
    X --> D1["demo.payments.dlq"]
    X --> D2["demo.notifications.dlq"]
    X --> D3["demo.audit.dlq"]
```

Ví dụ Java bên dưới dùng `QueueBuilder` và `BindingBuilder`. Để bài lab độc lập, các khai báo không cần plugins bổ sung:

```java
package example.messaging;

import org.springframework.amqp.core.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingTopology {
    public static final String EVENTS = "demo.events";
    public static final String DLX = "demo.dead";

    @Bean
    DirectExchange eventsExchange() {
        return new DirectExchange(EVENTS, true, false);
    }

    @Bean
    DirectExchange deadExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Queue paymentsQueue() {
        return QueueBuilder.durable("demo.payments")
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("payments.failed")
                .build();
    }

    @Bean
    Queue notificationsQueue() {
        return QueueBuilder.durable("demo.notifications")
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("notifications.failed")
                .build();
    }

    @Bean
    Queue auditQueue() {
        return QueueBuilder.durable("demo.audit")
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey("audit.failed")
                .build();
    }

    @Bean
    Queue paymentsDlq() {
        return QueueBuilder.durable("demo.payments.dlq").build();
    }

    @Bean
    Queue notificationsDlq() {
        return QueueBuilder.durable("demo.notifications.dlq").build();
    }

    @Bean
    Queue auditDlq() {
        return QueueBuilder.durable("demo.audit.dlq").build();
    }

    @Bean
    Binding paymentsRoute(
            @Qualifier("paymentsQueue") Queue paymentsQueue,
            @Qualifier("eventsExchange") DirectExchange eventsExchange) {
        return BindingBuilder.bind(paymentsQueue)
                .to(eventsExchange).with("payments.created");
    }

    @Bean
    Binding notificationsRoute(
            @Qualifier("notificationsQueue") Queue notificationsQueue,
            @Qualifier("eventsExchange") DirectExchange eventsExchange) {
        return BindingBuilder.bind(notificationsQueue)
                .to(eventsExchange).with("notifications.send");
    }

    @Bean
    Binding auditRoute(
            @Qualifier("auditQueue") Queue auditQueue,
            @Qualifier("eventsExchange") DirectExchange eventsExchange) {
        return BindingBuilder.bind(auditQueue)
                .to(eventsExchange).with("audit.recorded");
    }

    @Bean
    Binding paymentsFailedRoute(
            @Qualifier("paymentsDlq") Queue paymentsDlq,
            @Qualifier("deadExchange") DirectExchange deadExchange) {
        return BindingBuilder.bind(paymentsDlq)
                .to(deadExchange).with("payments.failed");
    }

    @Bean
    Binding notificationsFailedRoute(
            @Qualifier("notificationsDlq") Queue notificationsDlq,
            @Qualifier("deadExchange") DirectExchange deadExchange) {
        return BindingBuilder.bind(notificationsDlq)
                .to(deadExchange).with("notifications.failed");
    }

    @Bean
    Binding auditFailedRoute(
            @Qualifier("auditDlq") Queue auditDlq,
            @Qualifier("deadExchange") DirectExchange deadExchange) {
        return BindingBuilder.bind(auditDlq)
                .to(deadExchange).with("audit.failed");
    }
}
```

Mục đích của DLX ở đây là **quan sát message thất bại**. Ở production, cấu hình DLX/TTL thường phù hợp để quản trị bằng **RabbitMQ policy**. Khi thay đổi DLX hard-coded của một queue đã tồn tại, `RabbitAdmin` có thể gặp `PRECONDITION_FAILED` vì queue arguments không tương đương. Không xóa queue có dữ liệu chỉ để chạy lại demo.

## 7. Gắn mỗi listener vào đúng factory và group

Tạo `BusinessListeners.java`:

```java
package example.messaging;

import com.rabbitmq.client.Channel;
import java.io.IOException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
public class BusinessListeners {

    @RabbitListener(
            id = "payments-main",
            queues = "demo.payments",
            containerFactory = "paymentsListenerFactory",
            group = "payment-listeners")
    public void onPayment(String payload) {
        System.out.println("PAYMENT: " + payload);
        if (payload.startsWith("INVALID:")) {
            throw new IllegalArgumentException("Invalid payment event");
        }
        // Production: validate + xử lý idempotent + transaction phù hợp.
    }

    @RabbitListener(
            id = "notifications-main",
            queues = "demo.notifications",
            containerFactory = "notificationsListenerFactory",
            group = "notification-listeners")
    public void onNotification(String payload) {
        System.out.println("NOTIFICATION: " + payload);
        if (payload.startsWith("INVALID:")) {
            throw new IllegalArgumentException("Invalid notification");
        }
        // Production: gửi thông báo với idempotency key.
    }

    @RabbitListener(
            id = "audit-main",
            queues = "demo.audit",
            containerFactory = "auditListenerFactory",
            group = "audit-listeners")
    public void onAudit(
            String payload,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long tag) throws IOException {

        try {
            if (payload.isBlank() || payload.startsWith("INVALID:")) {
                throw new IllegalArgumentException("Invalid audit event");
            }
            // Production: chỉ ACK sau khi ghi sổ audit bền vững,
            // có unique key để chống duplicate.
            System.out.println("AUDIT STORED: " + payload);
        } catch (IllegalArgumentException badMessage) {
            channel.basicReject(tag, false); // reject; DLX nhận message
            return;
        }

        channel.basicAck(tag, false);
    }
}
```

Đối chiếu cấu hình:

| Listener ID | Queue | Factory | Group | ACK | Consumer / prefetch |
|---|---|---|---|---|---|
| `payments-main` | `demo.payments` | `paymentsListenerFactory` | `payment-listeners` | `AUTO` | 2–4 consumer; prefetch 10 |
| `notifications-main` | `demo.notifications` | `notificationsListenerFactory` | `notification-listeners` | `AUTO` | 1–2 consumer; prefetch 50 |
| `audit-main` | `demo.audit` | `auditListenerFactory` | `audit-listeners` | `MANUAL` | 1 consumer; prefetch 1 |

**Container factory name** điều khiển cấu hình. **Listener ID** cho phép lookup container cụ thể. **Group name** gom các container lại để quản lý. Không được hoán đổi mục đích của ba trường này.

### Cú pháp override tại từng listener

Khi hai listener có cùng factory nhưng cần concurrency khác nhau, có thể override bằng annotation:

```java
@RabbitListener(
    id = "payments-priority",
    queues = "demo.priority-payments",
    containerFactory = "paymentsListenerFactory",
    group = "payment-listeners",
    concurrency = "1-2",
    autoStartup = "false")
public void onPriorityPayment(String payload) {
    // Queue demo.priority-payments cần được provision riêng.
}
```

Với SMLC, `concurrency="1-2"` đặt min/max cho **endpoint này**, ghi đè concurrency của factory ở thời điểm container được tạo. `autoStartup="false"` khiến container không tự chạy lúc startup, nhưng vẫn được quản lý qua registry. Thuộc tính `ackMode="MANUAL"` cũng có thể override mode của factory, miễn là listener nhận `Channel` và tự ACK/NACK chính xác.

Đoạn code minh họa override nên được coi là **tùy chọn**; không kích hoạt trong lab nếu chưa provision queue `demo.priority-payments`.

## 8. Quản lý listener và group bằng RabbitListenerEndpointRegistry

Các container tạo từ `@RabbitListener` thường **không phải bean riêng** trong `ApplicationContext`. Spring quản lý chúng qua `RabbitListenerEndpointRegistry`. Mỗi container được truy cập bằng `id`:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Service;

@Service
public class ListenerOperations {
    private final RabbitListenerEndpointRegistry registry;

    public ListenerOperations(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void stopOneListener() {
        MessageListenerContainer container =
                registry.getListenerContainer("payments-main");
        if (container == null) {
            throw new IllegalStateException("Unknown listener ID");
        }
        container.stop();
    }

    public void startOneListener() {
        MessageListenerContainer container =
                registry.getListenerContainer("payments-main");
        if (container == null) {
            throw new IllegalStateException("Unknown listener ID");
        }
        container.start();
    }
}
```

Muốn quản lý mọi container thuộc một **group**, Spring đăng ký một bean có **tên bằng group name** và loại `Collection<MessageListenerContainer>`. Ví dụ:

```java
import java.util.Collection;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.context.ApplicationContext;
import org.springframework.stereotype.Service;

@Service
public class PaymentGroupOperations {
    private final ApplicationContext applicationContext;

    public PaymentGroupOperations(ApplicationContext applicationContext) {
        this.applicationContext = applicationContext;
    }

    public void pausePayments() {
        Object group = applicationContext.getBean("payment-listeners");
        for (Object entry : (Collection<?>) group) {
            if (entry instanceof MessageListenerContainer container) {
                container.stop();
            }
        }
    }

    public void resumePayments() {
        Object group = applicationContext.getBean("payment-listeners");
        for (Object entry : (Collection<?>) group) {
            if (entry instanceof MessageListenerContainer container) {
                container.start();
            }
        }
    }
}
```

Ở ví dụ hiện tại, group `payment-listeners` có một container. Nếu có thêm endpoint khác cũng dùng `group="payment-listeners"`, cả hai sẽ được pause/resume cùng nhau. Trong một ứng dụng thực tế, cần bảo vệ đường điều khiển này bằng quyền quản trị và ghi audit log.

**Chú ý:** group không phải một entity của RabbitMQ và broker không biết group name này. Nếu hai listener cùng đọc một queue, broker phân phối message giữa các consumer theo mô hình **competing consumers**; cả hai không tự nhận cùng một bản sao từ queue. Nếu cần fan-out cho hai nhóm nghiệp vụ, phải tạo **hai queue riêng** và binding phù hợp vào exchange.

### Dừng mềm và message đang xử lý

`container.stop()` chủ động dừng consumer và cho phép xử lý message đang nhận theo cơ chế của container. Khi cấu hình mặc định, Spring cố gắng xử lý hết các delivery đã prefetch trước khi dừng. Tùy phiên bản/thiết lập có thể dùng `forceStop=true` để dừng nhanh hơn sau message hiện tại, khiến các message prefetched chưa xử lý được requeue. Các delivery chưa ACK khi channel/connection đóng có thể được broker giao lại.

Không nên dùng `stop()` để thay thế retry logic hoặc để "xóa lỗi" dữ liệu. Muốn giảm tải tạm thời, pause một group, kiểm tra queue depth và chuẩn bị consumer idempotent khi resume.

## 9. Chọn concurrency, prefetch và lượng công việc in-flight

Một listener container với nhiều consumer sẽ chia việc xử lý trong cùng queue. Mỗi consumer có thể giữ tối đa một số delivery chưa ACK theo prefetch. Vì vậy có thể ước lượng lượng công việc in-flight tối đa tại một thời điểm:

```text
approximate in-flight ≈ active consumer count × prefetch per consumer

Payments: 4 consumers × prefetch 10 = khoảng 40 delivery chưa ACK
Notifications: 2 consumers × prefetch 50 = khoảng 100 delivery chưa ACK
Audit: 1 consumer × prefetch 1 = khoảng 1 delivery chưa ACK
```

Đây là **giới hạn lý thuyết gần đúng của outstanding deliveries** (tính theo consumer), không phải số lời gọi phương thức Java thực sự chạy song song. Với SMLC, concurrency giới hạn số consumer/thread đang xử lý. Prefetch lớn hơn không tự làm tăng số thread xử lý.

### Khi nào giảm prefetch?

- Message lớn, cần bảo vệ bộ nhớ application.
- Thời gian xử lý lâu, side effect tốn tài nguyên.
- Muốn chia đều tải hơn giữa các consumer.
- Cần kiểm soát chặt thứ tự trong một queue/consumer.
- Có manual ACK và cần tránh giữ quá nhiều message `Unacked`.

### Khi nào tăng concurrency?

- Có backlog lớn, nhiều message độc lập và có khả năng xử lý song song.
- Database/API downstream chịu được tải tăng.
- Thời gian xử lý một message không quá ngắn đến mức chi phí thread/channel vượt lợi ích.
- Queue là loại cho phép đủ concurrent consumers với yêu cầu thứ tự và giới hạn broker.

**Đừng mặc định tăng concurrency khi queue chậm.** Nếu bottleneck là connection tới database, dịch vụ thanh toán bên ngoài hoặc một hot key phải tuần tự hóa, tăng consumer có thể làm timeout, retry và tài nguyên bị nghẽn nhiều hơn.

Nếu nghiệp vụ cần thứ tự tuyệt đối theo từng aggregate, hãy thiết kế partition/routing phù hợp thay vì cho nhiều consumer cạnh tranh trên cùng queue và kỳ vọng thứ tự side effect luôn bảo toàn.

## 10. ACK mode và chính sách lỗi theo từng factory

Spring AMQP phân biệt ba chế độ acknowledgement:

| Mode | Ai xác nhận? | Hậu quả khi listener lỗi |
|---|---|---|
| `AUTO` | Container ACK sau khi listener return thành công; container xử lý reject/nack nếu có exception | Có thể requeue hoặc dead-letter tùy cấu hình |
| `MANUAL` | Chính ứng dụng dùng channel để ACK/NACK | Phải đảm bảo mỗi delivery được xử lý đúng một lần về mặt ACK; dễ để lại `Unacked` nếu quên |
| `NONE` | Broker coi delivery được ACK lúc giao (RabbitMQ auto-ack) | Message có thể mất khỏi queue dù phương thức xử lý thất bại |

Trong ví dụ, `paymentsListenerFactory` có:

```java
factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
factory.setDefaultRequeueRejected(false);
```

Nếu `onPayment()` ném exception thông thường, container sẽ reject/nack message với `requeue=false`; queue có DLX nên broker định tuyến nó sang `demo.payments.dlq`. **Nếu queue không có DLX**, message có thể bị loại bỏ. Việc bỏ requeue tránh vòng lặp retry nóng, nhưng không phù hợp nếu mọi lỗi đều là tạm thời; cần phân loại lỗi, retry có giới hạn và backoff.

Với `auditListenerFactory`, phương thức listener nhận thêm `Channel` và `delivery tag`. ACK **sau khi ghi thành công**, hoặc `basicReject(tag, false)` khi phát hiện payload sai. ACK trên channel khác hoặc ACK hai lần có thể gây lỗi `PRECONDITION_FAILED - unknown delivery tag`.

**Manual ACK không được Spring tự giải cứu sau lỗi nghiệp vụ:** nếu handler ném exception mà không ACK/NACK, hãy hiểu hành vi container/phiên bản framework và đảm bảo luồng xử lý không để message mắc kẹt ở `Unacked`. Thiết kế rõ nhánh thành công, nhánh lỗi tạm thời, nhánh lỗi vĩnh viễn và đóng connection.

## 11. Retry riêng cho một nhóm listener

Nếu listener có lỗi tạm thời, có thể gắn **advice chain** retry cho một factory thay vì bật cùng chính sách cho tất cả endpoint. Ví dụ factory thanh toán được phép retry tối đa ba lần **trong ứng dụng** trước khi reject:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

// Sau lời gọi configurer.configure(factory, connectionFactory):
factory.setAdviceChain(
    RetryInterceptorBuilder.stateless()
        .maxAttempts(3)
        .backOffOptions(1_000L, 2.0, 5_000L)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build()
);
```

Đặt đoạn này trong bean `paymentsListenerFactory` nếu triển khai retry theo cách đó. `maxAttempts(3)` tính **cả lần thử đầu tiên**; không phải ba lần retry bổ sung. Khi hết lần thử, `RejectAndDontRequeueRecoverer` khiến delivery bị reject, nhờ DLX trong mục 6, message chuyển sang DLQ.

Nếu Spring Boot cũng được cấu hình với `spring.rabbitmq.listener.simple.retry.enabled=true`, `configurer.configure(...)` có thể đã cài retry advice. **Đừng gắn chồng hai cơ chế retry** nếu chưa chủ ý tính tổng số lần xử lý. Cấu hình retry ở một nơi có owner rõ ràng, đo thời gian backoff và giới hạn tổng số lần thử để không cản trở những message khác.

Trong hệ thống thực tế:

- **Retry tại consumer** phù hợp lỗi ngắn và tạm thời, với backoff vừa đủ.
- **Delayed retry queue/TTL + DLX** phù hợp khi cần delay dài mà không giữ thread xử lý.
- **DLQ** chứa message thất bại cần kiểm tra hoặc quyết định replay có kiểm soát.
- **Idempotency** vẫn bắt buộc vì side effect có thể hoàn thành nhưng ACK thất bại.

Retry của listener **không** giống publisher confirm hay retry của `RabbitTemplate`. Chúng bảo vệ các điểm thất bại khác nhau.

## 12. So sánh cấu hình qua application.yml và qua annotation

Không phải lúc nào cũng cần nhiều factory. Chọn phương án đơn giản nhất giải quyết được sự khác biệt:

| Nhu cầu | Phương án nên cân nhắc |
|---|---|
| Tất cả listener cùng ACK, retry và concurrency | Một `rabbitListenerContainerFactory` mặc định, cấu hình `spring.rabbitmq.listener.simple.*` |
| Một listener chỉ khác số lượng consumer | `@RabbitListener(concurrency = "2-4")` |
| Một listener cần manual ACK | `@RabbitListener(ackMode = "MANUAL")` hoặc factory riêng |
| Một nhóm cần prefetch và retry policy khác | Factory riêng, khai báo `containerFactory` ở từng endpoint |
| Cần dừng/khởi động nhiều listener cùng nhau | Dùng `group` và quản lý collection container |
| Cần tắt một listener khi startup | `autoStartup = "false"` rồi start theo ID |
| Cần thay đổi nhiều thuộc tính ở runtime | Tìm container qua `RabbitListenerEndpointRegistry` và API tương ứng, hoặc restart có quản lý |

**Quy tắc phân biệt:** factory giúp **tái sử dụng cấu hình**, group giúp **tái sử dụng thao tác quản trị**. Trong một số hệ thống, đặt cùng tên logic cho factory và group làm người đọc nhầm lẫn; dùng tên rõ như `paymentsListenerFactory` và `payment-listeners`.

## 13. Thực hành chạy đủ hai nhóm AUTO và một nhóm MANUAL

### Bước 1 — Chạy RabbitMQ cục bộ

```bash
docker run -d --name rabbitmq-spring-listeners-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Truy cập RabbitMQ Management tại `http://localhost:15672`. Broker local mặc định dùng `guest/guest`. Nếu đang có RabbitMQ chạy cổng 5672/15672, sử dụng instance đó hoặc đổi port mapping phù hợp.

### Bước 2 — Tạo project Spring Boot

Dùng **Spring Boot 3.5, Java 17+** với `spring-boot-starter-amqp`. Thêm `application.yml` ở mục 4 và ba file Java `RabbitListenerFactories`, `MessagingTopology`, `BusinessListeners`. Các file cùng package `example.messaging`; bảo đảm main class `@SpringBootApplication` nằm ở package cha hoặc cùng package để component scan tìm thấy chúng.

Chạy ứng dụng. Nếu sử dụng `RabbitAdmin` mặc định và tài khoản đủ quyền, các bean topology sẽ được khai báo khi kết nối đầu tiên mở. Kiểm tra exchange và sáu queue trong Management.

### Bước 3 — Gửi message bằng RabbitTemplate

Ví dụ tạo một `ApplicationRunner` chỉ dành cho bài lab:

```java
package example.messaging;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("listener-lab")
public class SampleMessageSender implements ApplicationRunner {
    private final RabbitTemplate template;

    public SampleMessageSender(RabbitTemplate template) {
        this.template = template;
    }

    @Override
    public void run(ApplicationArguments args) {
        template.convertAndSend("demo.events", "payments.created", "payment-101");
        template.convertAndSend("demo.events", "payments.created",
                "INVALID:missing-currency");
        template.convertAndSend("demo.events", "notifications.send",
                "notify-customer-101");
        template.convertAndSend("demo.events", "audit.recorded", "audit-101");
        template.convertAndSend("demo.events", "audit.recorded", "INVALID:");
    }
}
```

Chạy với profile `listener-lab` để gửi message thử. Bảo đảm topology đã tồn tại trước khi gửi (qua admin hoặc provisioning). Đây là sender tối giản phục vụ bài lab; production cần publisher confirms, mandatory returns và quy trình retry phù hợp.

### Bước 4 — Quan sát kết quả

| Message | Listener | Kết quả mong đợi |
|---|---|---|
| `payment-101` | `payments-main` | Handler hoàn tất; container ACK |
| `INVALID:missing-currency` | `payments-main` | Handler ném exception; `requeue=false`; chuyển sang `demo.payments.dlq` |
| `notify-customer-101` | `notifications-main` | Handler xử lý thành công |
| `audit-101` | `audit-main` | Handler `basicAck` sau khi ghi |
| `INVALID:` | `audit-main` | Handler `basicReject(false)`; chuyển sang `demo.audit.dlq` |

Đo số consumer của mỗi queue, các cột `Ready`, `Unacked` và dữ liệu trong các DLQ. Sau đó thử gọi `stopOneListener()` hoặc `pausePayments()` từ một đường điều khiển nội bộ có bảo vệ; gửi thêm message payment, quan sát backlog tăng khi không còn consumer, rồi gọi `startOneListener()`/`resumePayments()` để tiếp tục xử lý.

**Bước bổ sung:** Thêm một `@RabbitListener` mới cùng `group="payment-listeners"` nhưng dùng queue khác; xác minh `pausePayments()` dừng cả hai. Hãy provision queue mới và route phù hợp trước khi chạy. Nếu thay `group` mà không thay `containerFactory`, concurrency/ACK **không tự đổi**.

## 14. Giám sát và xử lý tải theo từng nhóm listener

Khi chia nhóm, nên đo metric ở cả broker, application và tầng nghiệp vụ:

| Metric | Nguồn | Dấu hiệu cần quan sát |
|---|---|---|
| Queue `messages_ready` | RabbitMQ | Backlog tăng liên tục dù consumer chạy |
| Queue `messages_unacknowledged` | RabbitMQ | Prefetch quá lớn, xử lý chậm hoặc quên manual ACK |
| Consumer count | RabbitMQ | Số consumer thực tế khác với cấu hình mong đợi |
| Listener processing duration/error count | Micrometer/Actuator hoặc app metrics | Độ trễ và lỗi theo listener ID/group |
| DLQ depth | RabbitMQ | Message lỗi tăng, schema không khớp hoặc dependency hỏng |
| CPU/heap/thread count | JVM & container | Concurrency vượt khả năng xử lý |
| Database/API latency | Downstream | Tăng concurrency nhưng làm nghẽn phụ thuộc |

Ví dụ thanh toán có 4 consumer, prefetch 10 nhưng DB chỉ cho phép 5 truy vấn concurrent. Queue `Unacked` có thể tăng nhanh trong khi thông lượng thực không tăng. Cần chỉnh concurrency/prefetch và connection pool cùng nhau, không chỉ một tham số.

**Không đưa group name động tùy theo order ID hoặc customer ID** vào metric label; `group` nên là một tên cấu hình ổn định như `payment-listeners`. Với tracing/observation Spring AMQP, ghi listener ID, queue và loại lỗi ở mức cardinality phù hợp.

## 15. Các lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| `No bean named 'paymentsListenerFactory'` | Sai tên `containerFactory`, bean không được component scan | Đối chiếu `@Bean` và `@RabbitListener` |
| Listener không nhận message | Queue chưa tồn tại, sai vhost/binding hoặc container chưa start | Xem queue, routing key, consumer count, registry ID |
| Đã đặt `group` nhưng ACK/prefetch không thay đổi | `group` chỉ tập hợp container để quản lý | Đặt lại cấu hình trong factory hoặc annotation |
| Gửi vào exchange nhưng không thấy cả hai handler nhận | Hai consumer cùng đọc một queue là cạnh tranh, không fan-out | Tạo queue riêng và binding cho mỗi nhóm |
| `Unknown listener ID` khi gọi registry | ID sai hoặc annotation chưa được đăng ký | Dùng `getListenerContainerIds()` để kiểm tra |
| `concurrency="2-6"` gây lỗi với DMLC | DMLC chỉ nhận số `consumersPerQueue` | Dùng một số nguyên, hoặc chuyển sang SMLC |
| Message liên tục được giao lại sau exception | Default requeue và retry chưa giới hạn | Dùng `defaultRequeueRejected(false)` cùng DLX hoặc retry giới hạn |
| Message lỗi biến mất sau khi reject | Không có DLX hoặc binding tới DLQ sai | Kiểm tra queue arguments/policy, DLX và binding |
| Hàng đợi có nhiều `Unacked` | Prefetch cao, handler treo hoặc quên ACK thủ công | Xem tag/channel, timeout, thread dump và QoS |
| `PRECONDITION_FAILED - unknown delivery tag` | ACK/NACK sai channel hoặc lặp tag | ACK đúng một lần trên channel của delivery |
| Đổi cấu hình factory nhưng container chạy không đổi | Container đã được tạo và chạy trước khi đổi factory | Cập nhật container qua API hoặc triển khai/restart có kiểm soát |
| Không tắt được listener khi gọi group | Sai tên group, chưa có container trong group | Kiểm tra `@RabbitListener(group=...)` và bean collection |
| Sau deploy, listener khởi động nhưng nhận lỗi `ACCESS_REFUSED` | Runtime user thiếu read queue hoặc admin thiếu quyền khai báo | Kiểm tra permissions theo vhost, provisioning topology |
| Thread/connection tăng quá mạnh | Quá nhiều instance, concurrency và channel | Đo số consumer trên tất cả instance, không chỉ một JVM |
| SMLC xử lý chậm dù tăng prefetch | Prefetch không quyết định số thread xử lý | Xem concurrency và bottleneck downstream |

## 16. Câu hỏi tự kiểm tra

1. `RabbitListenerContainerFactory` tạo container vào lúc nào và khác `MessageListenerContainer` ra sao?
2. `containerFactory` và `group` của `@RabbitListener` khác nhau về chức năng như thế nào?
3. Vì sao hai listener cùng `group="payment-listeners"` không nhất thiết có cùng prefetch?
4. Khi dùng SMLC, `concurrency="2-6"` nghĩa là gì? Tại sao không nên dùng chính chuỗi này cho DMLC?
5. Với 4 consumer và prefetch 10, có thể có tối đa bao nhiêu outstanding deliveries theo tính toán gần đúng?
6. `AcknowledgeMode.AUTO` trong Spring AMQP có giống RabbitMQ Java Client `autoAck=true` không?
7. Với `defaultRequeueRejected(false)` nhưng không cấu hình DLX, message lỗi có thể gặp điều gì?
8. Tại sao hai listener đọc cùng queue không tương đương hai nhóm nhận bản sao message?
9. Làm sao dừng đúng listener có ID `payments-main` mà không dừng các listener khác?
10. Muốn thay đổi retry/prefetch chung cho toàn nhóm payment nhưng không ảnh hưởng notification, nên làm ở `group` hay `paymentsListenerFactory`?
11. Tại sao tự động retry ngay trong callback với vòng lặp vô hạn có thể làm RabbitMQ quá tải?
12. Khi nâng cấp lên Spring Boot 4.x, cần kiểm tra điều gì về starter và import configurer?

**Đáp án gợi ý:** (1) factory tạo cấu hình/container cho endpoint, container thực hiện consumer runtime; (2) factory cấp cấu hình, group gom container cho lifecycle; (3) có thể dùng factory khác; (4) SMLC min/max 2–6, DMLC là consumers/queue nguyên; (5) khoảng 40; (6) không, AUTO là framework ACK sau xử lý; (7) bị loại bỏ; (8) queue hoạt động competing consumers, cần queue riêng cho fan-out; (9) `RabbitListenerEndpointRegistry.getListenerContainer("payments-main").stop()`; (10) factory; (11) requeue nóng gây vòng lặp; (12) `spring-boot-starter-amqp`/`spring-boot-starter-rabbitmq` và package configurer.

## 17. Ghi nhớ

- `RabbitListenerContainerFactory` quyết định **cách tạo và cấu hình container**. Có thể có nhiều factory cho nhiều loại workload.
- `@RabbitListener(containerFactory="...")` chọn factory, `id` xác định container, còn `group` gom các container để quản lý.
- `RabbitListenerEndpointRegistry` tìm container theo ID; group tạo collection bean trong Spring ApplicationContext.
- SMLC dùng `concurrentConsumers/maxConcurrentConsumers`; DMLC dùng `consumersPerQueue`. Chọn theo đặc điểm workload và benchmark.
- Prefetch giới hạn delivery chưa ACK của mỗi consumer; concurrency giới hạn khả năng xử lý song song của listener.
- `AcknowledgeMode.AUTO` của Spring **ACK sau khi xử lý thành công**; `MANUAL` cần ACK/NACK chính xác, và `NONE` tương ứng broker auto-ack.
- Retry cần giới hạn và backoff, phối hợp DLX/DLQ và idempotency. Đừng dùng group như cơ chế retry, routing hoặc consumer group broker.
- Kiểm tra queue, binding, consumer count, `Ready/Unacked` và DLQ sau khi triển khai, kể cả khi ứng dụng khởi động thành công.

## Tài liệu tham khảo

- [Spring AMQP — Enable Listener Endpoint Annotations](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/enable.html): bean mặc định, `containerFactory`, `concurrency` và `ackMode`.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `RabbitListenerEndpointRegistry`, listener `id`, `group` và dừng container.
- [Spring AMQP — Choosing a Container](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/choose-container.html): khác biệt SMLC/DMLC và mô hình thread.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, concurrency, ACK, requeue, threading và các thuộc tính khác.
- [Spring AMQP — Resilience](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): retry, `AmqpRejectAndDontRequeueException` và DLX.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): starter, configurer và Spring AMQP autoconfiguration trong Boot 3.5.
- [Spring Boot 4.x — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): starter và package configurer trong Boot 4.x.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): semantics ACK/NACK và redelivery.
