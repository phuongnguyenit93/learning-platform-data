# Cấu hình retry interceptor với backoff và giới hạn số lần trong Spring AMQP

Một `@RabbitListener` xử lý đơn hàng có thể gặp lỗi tạm thời: database bận, HTTP downstream trả `503`, hoặc transaction bị deadlock. Thử lại sau một khoảng đợi có thể giúp message được xử lý thành công. Tuy nhiên, nếu message sai schema hoặc dịch vụ phụ thuộc ngừng hoạt động kéo dài, **retry không giới hạn làm tăng tải, chiếm consumer thread và có thể khiến queue tắc nghẽn**.

Trong chương **Độ tin cậy trong Spring**, `retry interceptor` của Spring AMQP cho phép giới hạn số lần thử, đặt khoảng đợi (**backoff**) và quyết định hành động sau khi thử hết. Bài này tập trung vào `@RabbitListener` và `SimpleRabbitListenerContainerFactory` trong Spring Boot, dùng RabbitMQ **AMQP 0-9-1**. Cơ chế này khác với retry của producer `RabbitTemplate`, tự động kết nối lại RabbitMQ và retry queue do broker quản lý.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt retry trong tiến trình consumer, broker requeue/redelivery, retry queue và connection recovery.
- Sử dụng `RetryInterceptorBuilder.stateless()`, `stateful()`, `maxRetries`, `backOffOptions` và `MessageRecoverer`.
- Đếm đúng lần xử lý đầu tiên, số lần retry bổ sung và khoảng thời gian chờ.
- Cấu hình listener retry qua `application.yml` theo đúng phiên bản Spring Boot hoặc qua Java advice chain.
- Chọn `RejectAndDontRequeueRecoverer` hoặc `RepublishMessageRecoverer` sau khi cạn lần thử.
- Thiết kế luồng dead-letter an toàn, phân loại exception, giám sát và xử lý duplicate bằng idempotency.

## 2. Retry interceptor nằm ở đâu trong luồng xử lý?

`RetryOperationsInterceptor` nằm trong **advice chain của listener container**. Với stateless retry, khi method listener ném exception, interceptor có thể gọi lại handler ngay trong cùng lần giao message, sau một khoảng đợi. RabbitMQ **không cần gửi một delivery mới** giữa các lần xử lý nội bộ.

```mermaid
flowchart TD
    Q["RabbitMQ<br/>billing.orders"] --> D["Listener container<br/>nhận một delivery"]
    D --> I["Retry interceptor"]
    I --> L{"@RabbitListener<br/>xử lý thành công?"}
    L -->|"Có"| ACK["Container ack"]
    L -->|"Lỗi, còn lần retry"| B["Chờ backoff"]
    B --> L
    L -->|"Cạn retry"| R["MessageRecoverer"]
    R -->|"RejectAndDontRequeueRecoverer"| N["Reject/Nack<br/>requeue=false"]
    N --> X{"Có DLX và route hợp lệ?"}
    X -->|"Có"| DLQ["Dead-letter queue"]
    X -->|"Không"| DROP["Message có thể bị loại bỏ"]
    R -->|"RepublishMessageRecoverer"| PUB["Publish sang error exchange<br/>ack bản gốc nếu recovery thành công"]
```

**Broker redelivery** là cơ chế khác: khi delivery bị reject/nack với `requeue=true` hoặc connection đứt trước ack, RabbitMQ có thể phát lại message. Nó không tự áp dụng backoff của retry interceptor cho từng lần delivery. Nếu cứ requeue ngay, message lỗi có thể quay lại liên tục.

| Cơ chế | Bên thực hiện | Đặc điểm |
| --- | --- | --- |
| Stateless retry interceptor | Spring Retry trên listener | Lặp lời gọi handler trong cùng delivery, có backoff tại ứng dụng |
| Stateful retry interceptor | Spring Retry + trạng thái theo message identity | Phù hợp khi transaction bên ngoài phải rollback, message có thể được broker giao lại |
| Broker requeue/redelivery | RabbitMQ + listener container | Broker phát lại message; không suy ra số lần retry nội bộ |
| Retry queue + TTL/DLX hoặc delay | Topology RabbitMQ | Đợi dài hơn, không chiếm consumer thread trong thời gian chờ |
| Connection recovery | Spring AMQP | Tái lập connection/consumer khi broker hoặc mạng gặp sự cố |
| `RabbitTemplate` retry | Spring Retry ở producer | Thử lại thao tác gửi; không phải retry của `@RabbitListener` |

## 3. Tính số lần thử và exponential backoff

Giả sử một message được xử lý tối đa **ba lần**: lần đầu và hai retry, với initial backoff một giây, hệ số nhân hai, giới hạn năm giây.

| Lần gọi handler | Kết quả ví dụ | Chờ trước lần gọi |
| --- | --- | --- |
| 1: lần đầu | Lỗi | 0 giây |
| 2: retry thứ nhất | Lỗi | 1 giây |
| 3: retry thứ hai | Thành công hoặc lỗi | 2 giây |
| Nếu lần 3 vẫn lỗi | Gọi recoverer | Không thử thêm |

Với API Java `RetryInterceptorBuilder.stateless().maxRetries(2)`, số `2` nghĩa là **hai lần retry bổ sung**, vì vậy có thể có **ba lần gọi handler**. Đừng nhầm `maxRetries` với `max-attempts` của Spring Boot 3.x, nơi tổng số attempts thường bao gồm cả lần đầu.

```text
delay(k) = min(maxInterval, initialInterval * multiplier^(k - 1))

initial=1s, multiplier=2, max=5s
Các khoảng chờ liên tiếp: 1s, 2s, 4s, 5s, 5s, ...
```

Trong ví dụ có ba lần gọi, tổng backoff là **1 + 2 = 3 giây**, cộng thời gian thực hiện nghiệp vụ trong mỗi lần thử. Nếu downstream timeout 20 giây/lần, tổng thời gian giữ consumer có thể lớn hơn 63 giây.

Backoff tại **stateless interceptor** thường giữ thread xử lý trong thời gian chờ. Vì vậy tránh dùng backoff nhiều phút nếu muốn duy trì throughput ổn định; cân nhắc retry queue hoặc lịch xử lý lại dựa trên broker cho thời gian chờ dài.

## 4. Bật retry bằng cấu hình Spring Boot

Spring Boot có property cho retry listener. **Tên property giới hạn khác giữa phiên bản 3.x và 4.x**; phải đối chiếu version đang chạy.

### 4.1. Spring Boot 3.5.x: `max-attempts`

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        retry:
          enabled: true
          stateless: true
          max-attempts: 3
          initial-interval: 1s
          multiplier: 2.0
          max-interval: 5s
```

Với Spring Boot 3.5, `max-attempts: 3` nghĩa là **tổng cộng tối đa 3 lần**, gồm lần đầu và hai lần thử lại. Retry listener không được bật mặc định.

### 4.2. Spring Boot 4.x: `max-retries`

Theo tài liệu cấu hình của Spring Boot 4.x, property được đổi thành `max-retries`, diễn đạt **số lần retry bổ sung**:

```yaml
spring:
  rabbitmq:
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        retry:
          enabled: true
          stateless: true
          max-retries: 2
          initial-interval: 1s
          multiplier: 2.0
          max-interval: 5s
```

Hai đoạn YAML là **hai phương án thay thế nhau**, không dùng đồng thời hai key ở cùng ứng dụng. Khi nâng cấp Spring Boot, kiểm tra configuration metadata và chạy bài test đếm số lần gọi handler. Với `listener.type: direct`, cấu hình retry tương ứng nằm dưới `spring.rabbitmq.listener.direct.retry.*`.

Spring Boot cung cấp recoverer mặc định cho listener retry, thường là `RejectAndDontRequeueRecoverer`, khi đã bật retry bằng property. Nếu cần điều kiện retry, recoverer hoặc listener cụ thể khác nhau, dùng Java configuration bên dưới.

## 5. Cấu hình `RetryInterceptorBuilder` bằng Java

Spring AMQP cung cấp hai builder:

- `RetryInterceptorBuilder.stateless()`: phù hợp với xử lý đồng bộ, không có transaction bên ngoài interceptor đòi rollback.
- `RetryInterceptorBuilder.stateful()`: dành cho tình huống cần giữ trạng thái retry theo message identity qua các lần xử lý.

Các API chính gồm `maxRetries(n)`, `backOffOptions(initialInterval, multiplier, maxInterval)` với đơn vị **milliseconds**, và `recoverer(messageRecoverer)`.

Ví dụ tạo một listener factory riêng cho nghiệp vụ billing với **Spring Boot 3.5.x**:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingRetryConfig {
    @Bean
    SimpleRabbitListenerContainerFactory billingRetryFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxRetries(2) // Lần đầu + tối đa 2 retry
                        .backOffOptions(1_000L, 2.0, 5_000L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());
        return factory;
    }
}
```

`SimpleRabbitListenerContainerFactoryConfigurer` giúp tái sử dụng cấu hình từ Spring Boot trước khi gắn advice chain. Trong **Spring Boot 4.0**, import của configurer được chuyển sang `org.springframework.boot.amqp.autoconfigure`; ở các bản 4.x mới hơn có thể khác, nên đối chiếu API theo BOM đang dùng. Các class `RetryInterceptorBuilder`, `SimpleRabbitListenerContainerFactory` và `RejectAndDontRequeueRecoverer` vẫn thuộc Spring AMQP.

**Khi dùng factory Java này**, giữ `spring.rabbitmq.listener.simple.retry.enabled=false` (hoặc không bật property đó). Đừng vô tình tạo retry advice từ Boot rồi lại gắn thêm retry interceptor tùy chỉnh: retry lồng nhau có thể làm tổng số lần thử vượt dự kiến.

Listener chỉ định rõ factory:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {

    @RabbitListener(
            queues = "billing.orders",
            containerFactory = "billingRetryFactory")
    public void onOrderCreated(String orderId) {
        createInvoiceIdempotently(orderId);
    }

    private void createInvoiceIdempotently(String orderId) {
        // Tạo hóa đơn trong transaction theo khóa idempotency bền vững.
        // Ném exception khi downstream gặp sự cố tạm thời.
    }
}
```

Ví dụ dành cho `@RabbitListener` nhận `String`, chưa yêu cầu JSON converter. Chỉ những listener trỏ tới `billingRetryFactory` mới có chính sách retry riêng này. Trong ứng dụng thực tế, cần code nghiệp vụ đủ rõ để phân biệt lỗi có thể thử lại với lỗi dữ liệu sai vĩnh viễn.

## 6. Sau khi cạn retry, message đi đâu?

`MessageRecoverer` quyết định bước tiếp theo khi interceptor đã gọi handler đủ số lần nhưng vẫn lỗi:

| Recoverer | Hành động | Số phận message gốc |
| --- | --- | --- |
| `RejectAndDontRequeueRecoverer` | Ném `AmqpRejectAndDontRequeueException` | Container reject với `requeue=false`; broker dead-letter nếu có DLX |
| `RepublishMessageRecoverer` | Publish message sang error exchange, kèm thông tin lỗi | Nếu recoverer trả về thành công, bản gốc được ack; không đi qua DLX gốc |
| `RepublishMessageRecovererWithConfirms` | Republish với khả năng nhận publisher confirm/return | Có thể phát hiện broker không xác nhận message lỗi |
| Recoverer tự viết chỉ log rồi return | Kết thúc bình thường | Bản gốc có thể được ack và mất dấu nếu không lưu nơi khác |
| Không chỉ rõ recoverer khi dùng builder | Hành vi tùy mặc định interceptor / cách Boot cấu hình | Không giả định có DLQ; nên khai báo tường minh |

### 6.1. Dùng `RejectAndDontRequeueRecoverer` với DLX

`RejectAndDontRequeueRecoverer` **không tạo DLQ**. Nó chỉ khiến container yêu cầu RabbitMQ reject không requeue. Nếu queue có dead-letter exchange, message được route tới DLQ. Nếu không, message **có thể bị loại bỏ**.

```mermaid
flowchart LR
    P["Order producer"] --> X{{"orders.events"}}
    X --> Q["billing.orders"]
    Q --> L["BillingListener<br/>Retry interceptor"]
    L -->|"Thử hết -> reject(false)"| D{{"billing.dlx"}}
    D -->|"routingKey=failed"| DLQ["billing.orders.failed"]
```

Ví dụ topology **chỉ dùng trên vhost test riêng**:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopology {

    @Bean
    TopicExchange ordersExchange() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange billingDlx() {
        return new DirectExchange("billing.dlx", true, false);
    }

    @Bean
    Queue billingQueue() {
        return QueueBuilder.durable("billing.orders")
                .deadLetterExchange("billing.dlx")
                .deadLetterRoutingKey("failed")
                .build();
    }

    @Bean
    Queue billingFailedQueue() {
        return QueueBuilder.durable("billing.orders.failed").build();
    }

    @Bean
    Binding orderBinding(Queue billingQueue, TopicExchange ordersExchange) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersExchange).with("orders.created");
    }

    @Bean
    Binding dlqBinding(Queue billingFailedQueue, DirectExchange billingDlx) {
        return BindingBuilder.bind(billingFailedQueue)
                .to(billingDlx).with("failed");
    }
}
```

DLX được chỉ định bằng `x-arguments` khi khai báo queue để dễ quan sát trong lab. Ở production, RabbitMQ khuyến nghị **policy** để cấu hình DLX linh hoạt; sửa hard-coded `x-dead-letter-exchange` trên queue đã tồn tại có thể dẫn tới `406 PRECONDITION_FAILED`. Không xóa queue chứa dữ liệu chỉ để chỉnh một thuộc tính.

### 6.2. Dùng `RepublishMessageRecoverer`

Nếu muốn message lỗi được **chủ động publish** sang exchange riêng:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

// rabbitTemplate đã được inject; billing.error.exchange và binding phải có sẵn.
var interceptor = RetryInterceptorBuilder.stateless()
        .maxRetries(2)
        .backOffOptions(1_000L, 2.0, 5_000L)
        .recoverer(new RepublishMessageRecoverer(
                rabbitTemplate, "billing.error.exchange", "billing.error"))
        .build();
```

Ví dụ này thay thế interceptor/recoverer phần 5 bằng một lựa chọn khác; gắn `interceptor` vào factory. `RepublishMessageRecoverer` có thể gắn metadata lỗi cùng exchange/routing key gốc trong headers. Khi republish thành công và recoverer kết thúc bình thường, **bản gốc được ack**, vì vậy không đồng thời tự đi qua broker DLX của queue nguồn.

Với message quan trọng, cân nhắc `RepublishMessageRecovererWithConfirms` để có xác nhận khi publish sang error exchange và xử lý trường hợp confirm/route thất bại. Đừng đưa raw stack trace chứa secret vào header nếu không có yêu cầu bảo mật và giới hạn kích thước phù hợp.

## 7. Stateless và stateful retry: chọn theo ranh giới transaction

### 7.1. Stateless retry

`RetryInterceptorBuilder.stateless()` thực hiện những lần thử lại trong cùng invocation của listener. Đây là lựa chọn dễ hiểu khi:

- Handler xử lý đồng bộ; những transaction cần thiết nằm **bên trong mỗi lần** thử.
- Lỗi tạm thời dự kiến hồi phục nhanh.
- Có thể giữ một consumer thread chờ backoff mà không làm hệ thống thiếu capacity.
- Đã biết rõ hành động khi số lần thử cạn.

Vì broker không nhất thiết nhận reject/requeue giữa các lần gọi handler, các trường `redelivered` hoặc `x-delivery-count` của RabbitMQ **không đo được chính xác** số lần retry stateless do Spring thực hiện.

### 7.2. Stateful retry

`RetryInterceptorBuilder.stateful()` ghi nhớ trạng thái theo **message identity** qua các lần xử lý. Nó phù hợp khi transaction ở tầng ngoài listener interceptor bắt buộc rollback sau exception, thay vì retry toàn bộ trong một transaction đã hỏng.

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

var statefulInterceptor = RetryInterceptorBuilder.stateful()
        .maxRetries(2)
        .backOffOptions(1_000L, 2.0, 5_000L)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();
```

Khi dùng stateful retry, cần lưu ý:

1. **Phải có khóa message ổn định**, mặc định là `MessageProperties.messageId`. Producer nên gửi message ID duy nhất hoặc ứng dụng cung cấp `MessageKeyGenerator` phù hợp.
2. Thiếu `messageId` có hành vi đặc biệt: mặc định có thể coi là lỗi fatal của consumer sau lần thử liên quan. Có thể điều chỉnh `statefulRetryFatalWithNullMessageId` theo chính sách phiên bản Spring AMQP, nhưng tốt nhất là tạo identity ổn định ngay từ producer.
3. Khi transaction rollback, message có thể được broker giao lại. Vì vậy phải đo cả số lần xử lý **stateful** và số lần delivery từ broker.
4. Không đặt `messageId` bằng một ID mới mỗi lần chuyển lại **cùng message nghiệp vụ**, vì retry state không còn nhận diện được nó.
5. Cần kiểm tra transaction manager, acknowledgement, redelivery, listener concurrency và cơ chế cache trạng thái trước khi triển khai rộng.

Với service không có transaction bên ngoài cần rollback, stateless thường đơn giản hơn và là điểm khởi đầu hợp lý.

## 8. Phân loại exception để tránh retry vô ích

Mặc định Spring Retry có thể áp dụng retry cho nhiều loại exception. Điều này phù hợp để minh họa, nhưng chưa đủ cho một dịch vụ sản xuất. Một payload sai cấu trúc sẽ không tự trở nên đúng sau khi thử lại cùng bytes.

| Lỗi | Có khả năng tự hồi phục? | Cách xử lý đề xuất |
| --- | :---: | --- |
| Database timeout tạm thời | Có thể | Retry ngắn với backoff, có giới hạn |
| HTTP downstream `503`, `429` | Có thể | Retry theo ngân sách; tôn trọng rate limit/circuit breaker |
| Deadlock/lock contention | Có thể | Retry nếu thao tác an toàn khi chạy lại |
| JSON sai cú pháp | Không | Reject/DLQ, điều tra producer |
| Schema version không hỗ trợ | Không khi code chưa đổi | Đưa sang luồng xử lý version hoặc quarantine |
| Thiếu trường bắt buộc | Không | Validation và DLQ |
| Sai quyền vhost, sai kiểu queue | Không phải lỗi nghiệp vụ tạm thời | Sửa bảo mật/topology; không lặp handler |
| Bug lập trình như `NullPointerException` | Thường không | Điều tra code, cách ly/replay sau sửa |

Các exception từ `@RabbitListener` thường được bọc trong `ListenerExecutionFailedException`. Nếu thiết kế retry theo **loại nguyên nhân gốc**, classifier phải được cấu hình để duyệt `cause chain`, nếu không có thể chỉ thấy exception wrapper và retry sai loại.

Spring Retry hỗ trợ cấu hình `RetryPolicy` và phân loại exception, ngoài API builder đơn giản. Một cách dùng ở các phiên bản hỗ trợ `SimpleRetryPolicy` là bật chức năng **traverse causes** khi chọn tập exception được phép retry. Khi triển khai, phải đối chiếu chữ ký constructor và retry builder đúng với phiên bản Spring Retry mà BOM dự án chọn; không tự tạo một bộ lọc chỉ nhìn exception ở lớp ngoài.

**Không nên tự bắt tất cả exception rồi gọi `Thread.sleep(...)` bên trong listener**. Cách đó dễ che lỗi, không áp dụng được recoverer chuẩn và khó đo metrics hoặc dừng ứng dụng an toàn.

## 9. Retry, requeue, acknowledgement và DLQ tương tác ra sao?

| Kết quả cuối cùng | Hành vi với `AcknowledgeMode.AUTO` | Hậu quả |
| --- | --- | --- |
| Handler thành công ở lần đầu hoặc lần retry | Container ack delivery sau khi xử lý hoàn thành | Message được xóa khỏi queue khi broker ghi nhận ack |
| Cạn retry, `RejectAndDontRequeueRecoverer` | Container reject/nack với `requeue=false` | Có thể đến DLQ nếu broker cấu hình đúng |
| Cạn retry, `RepublishMessageRecoverer` hoàn thành | Container ack bản gốc | Bản mới được gửi đến error exchange |
| Cạn retry, recoverer chỉ log rồi return | Có thể ack bản gốc | Có thể mất dấu nếu chưa lưu lỗi nơi khác |
| Exception thoát ra sau interceptor | Theo `defaultRequeueRejected` và các exception đặc biệt | Có thể requeue hoặc dead-letter |

`spring.rabbitmq.listener.simple.acknowledge-mode: auto` là chế độ **Spring container ack sau khi handler hoàn thành**, **khác** với `autoAck=true` trong RabbitMQ Java Client. Khi chuyển sang `AcknowledgeMode.MANUAL` và gọi `basicAck`/`basicNack` thủ công, cần thiết kế thứ tự ack phù hợp để tránh ack trùng, ack sớm hoặc message nằm unacked.

Ba trường hợp quan trọng:

- `defaultRequeueRejected=true` có thể khiến lỗi thông thường bị requeue **vô hạn** nếu không có chính sách kết thúc.
- `AmqpRejectAndDontRequeueException` buộc không requeue, bất kể default thông thường.
- `ImmediateRequeueAmqpException` có thể buộc requeue, vì vậy không nên dùng để thử lại dữ liệu lỗi vĩnh viễn.

Các lỗi fatal ở **bước chuyển đổi message trước khi method listener chạy** được `ConditionalRejectingErrorHandler` xử lý riêng. Không giả định malformed JSON sẽ đi qua đúng cùng một chu trình retry như exception ném ra từ method nghiệp vụ.

## 10. Thực hành: kiểm chứng số lần thử và DLQ

### 10.1. Listener minh họa

Để dễ quan sát, dùng payload `String` thay vì JSON. Đoạn mã ghi số lần xử lý trong RAM **chỉ phục vụ thí nghiệm**, không phải cơ chế idempotency:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DemoRetryListener {
    private final ConcurrentHashMap<String, AtomicInteger> calls =
            new ConcurrentHashMap<>();

    @RabbitListener(
            queues = "billing.orders",
            containerFactory = "billingRetryFactory")
    public void onMessage(String orderId) {
        int attempt = calls.computeIfAbsent(
                orderId, ignored -> new AtomicInteger()).incrementAndGet();

        System.out.printf("orderId=%s attempt=%d%n", orderId, attempt);

        if (orderId.startsWith("always-fail-")) {
            throw new IllegalStateException("Simulated permanent failure");
        }
        if (orderId.startsWith("fail-twice-") && attempt <= 2) {
            throw new IllegalStateException("Simulated transient failure");
        }

        System.out.println("Handled order: " + orderId);
    }
}
```

Với cấu hình `maxRetries(2)`, khi gửi `fail-twice-001`, trình tự log kỳ vọng:

```text
orderId=fail-twice-001 attempt=1
(chờ khoảng 1 giây)
orderId=fail-twice-001 attempt=2
(chờ khoảng 2 giây)
orderId=fail-twice-001 attempt=3
Handled order: fail-twice-001
```

Nếu gửi `always-fail-001`, handler được gọi tối đa ba lần trong một chu kỳ stateless; sau đó recoverer yêu cầu reject không requeue. Nếu đã khai báo DLX/DLQ như phần 6.1, message sẽ xuất hiện tại `billing.orders.failed`.

`ConcurrentHashMap` ở đây không an toàn để đếm retry xuyên qua khởi động lại, nhiều replica hoặc các redelivery khác nhau. Một message có thể được xử lý lại sau khi ack thất bại. Trong production, nhận diện sự kiện bằng `eventId` ổn định và bảo vệ ghi nghiệp vụ bằng unique constraint hoặc bảng `processed_events` trong **cùng một transaction** với thay đổi nghiệp vụ.

### 10.2. Các bước thực hành

1. Tạo **vhost test**, khai báo exchange `orders.events`, queue `billing.orders`, DLX và queue `billing.orders.failed`.
2. Dùng `billingRetryFactory` với `maxRetries(2)`, `backOffOptions(1_000, 2.0, 5_000)` và `RejectAndDontRequeueRecoverer`. Giữ retry do Boot tự cấu hình tắt trên factory đó.
3. Publish `ok-001`: xác nhận handler chạy một lần và message được ack.
4. Publish `fail-twice-001`: xác nhận ba lần gọi, thời gian đợi gần 1 và 2 giây, **không** vào DLQ.
5. Publish `always-fail-001`: xác nhận ba lần gọi, broker nhận reject không requeue, message vào DLQ nếu route hợp lệ.
6. Tạo một queue test khác **không có DLX**, khiến handler thất bại: giải thích vì sao message bị reject có thể bị bỏ đi. Không thay đổi/xóa queue nghiệp vụ đang chứa dữ liệu.
7. Chuyển sang `RepublishMessageRecoverer` trên vhost test, tạo error exchange và binding tương ứng; xác nhận error queue nhận message republish còn queue gốc được ack khi recoverer hoàn thành.
8. Restart RabbitMQ test khi có message chưa ack: quan sát sự khác biệt giữa **redelivery do broker** và **các lần retry nội bộ**; cùng một message có thể được xử lý lại sau reconnect.

**Tiêu chí hoàn thành:** Bạn giải thích được số lần handler được gọi, khoảng đợi giữa các lần, recoverer quyết định điều gì, và sự khác biệt giữa reject có DLX với recoverer republish.

## 11. Những giới hạn trong production

### 11.1. Retry không đồng nghĩa exactly-once

Giả sử consumer đã commit giao dịch lập hóa đơn, nhưng connection hỏng trước khi broker nhận ack. RabbitMQ có thể giao lại cùng message dù interceptor đã xử lý thành công. `maxRetries(2)` **không giới hạn tuyệt đối số lần xử lý một sự kiện suốt vòng đời** nếu broker redeliver, producer republish, hoặc ứng dụng restart.

Hệ thống cần:

- Producer giữ `eventId` ổn định khi gửi lại **cùng một sự kiện**.
- Consumer xử lý idempotent theo event ID/khóa nghiệp vụ bằng dữ liệu bền vững và transaction.
- Publisher confirms/returns để nhận biết broker đã chấp nhận và định tuyến message.
- Quan sát retry rate, số sự kiện trong DLQ, số redelivery và tỉ lệ lỗi.

### 11.2. Stateful retry và quorum delivery limit

Quorum queue có thể áp dụng **delivery limit** ở broker. Đây là giới hạn gắn với broker redelivery/requeue theo quy tắc của RabbitMQ, **không phải** giới hạn số lần gọi Java handler trong stateless retry. Cách tính số delivery bị ảnh hưởng bởi cách ack/nack và phiên bản RabbitMQ/Spring AMQP.

Với broker retry thông qua DLX/republish, không giả định `x-death` do producer tự đặt sẽ được RabbitMQ 4.x tin tưởng. Spring AMQP có hỗ trợ `retry_count` trong những luồng republish; nếu sử dụng, cần quản lý tăng đếm có chủ đích và theo đúng API version.

### 11.3. Retry lâu làm giảm throughput

Nếu 20 consumer cùng đợi 5 giây do lỗi downstream, hệ thống có thể giữ nhiều thread nhưng xử lý ít message. Khi tính capacity, cần quan sát concurrency, prefetch, timeout database/HTTP, số retry, khoảng backoff và giới hạn tài nguyên downstream.

Với lỗi dài hạn, nên ưu tiên retry queue có delay hoặc quy trình replay/alert rõ ràng để không chiếm thread consumer quá lâu.

### 11.4. Retry với batch listener

Spring AMQP không khuyến nghị dùng retry đơn giản cho **consumer-created batch**, vì framework không biết chính xác message nào trong batch làm hỏng xử lý. Nếu dùng producer-created batch trong một AMQP message, có thể xử lý toàn batch theo một message; khi recover cần hiểu đúng message gốc và giới hạn riêng.

## 12. Chẩn đoán và giám sát

| Hiện tượng | Khả năng xảy ra | Hành động kiểm tra |
| --- | --- | --- |
| Log handler lặp mãi dù `maxRetries` thấp | Sau mỗi đợt local retry, broker lại redeliver | Kiểm tra `defaultRequeueRejected`, recoverer và redelivery flag |
| `maxRetries(2)` nhưng thấy 3 lần gọi | Lần đầu + 2 retry | Đúng kỳ vọng |
| Property `max-attempts` bị bỏ qua sau upgrade | Spring Boot 4 dùng `max-retries` | Kiểm tra configuration metadata theo version |
| Message biến mất khi cạn retry | Recoverer return bình thường hoặc reject không có DLX | Kiểm tra recoverer, DLX policy, bindings |
| DLQ vẫn trống | Sai dead-letter exchange, routing key hoặc quyền | Kiểm tra broker topology và logs |
| Downstream quá tải trong đợt sự cố | Quá nhiều retry đồng thời, backoff nhỏ | Tăng backoff phù hợp, giới hạn concurrency, circuit breaker |
| Trùng nghiệp vụ sau reconnect | Không có idempotency hoặc transaction bị tách rời ack | Dùng event ID + unique constraint |
| Stateful retry khiến consumer dừng | Thiếu `messageId` hoặc khóa message không ổn định | Kiểm tra key generator và null message ID policy |
| Queue backlog tăng mạnh | Consumer bị giữ trong backoff | Đo thời gian chờ và cân nhắc retry queue |

Nên có metrics về **số lần thử, số lần hết retry, số message vào DLQ, thời gian retry, latency của handler, độ trễ queue và số consumer đang hoạt động**. Những tên metric như `business_retry_attempts_total` chỉ là gợi ý metric **do ứng dụng tự định nghĩa**, không phải mặc định của RabbitMQ.

Không log toàn bộ payload hoặc secret khi ghi lỗi. Dùng `messageId`, event type, exception class, correlation ID và thông tin thời điểm với mức chi tiết phù hợp.

## 13. Câu hỏi tự kiểm tra

1. Stateless retry khác broker requeue ở số lần delivery như thế nào?
2. `maxRetries(2)` có nghĩa tối đa bao nhiêu lần handler được gọi khi hai lần đầu đều lỗi?
3. Vì sao `max-attempts: 3` (Boot 3.5) và `max-retries: 2` (Boot 4) có thể thể hiện cùng ba lần xử lý?
4. Với initial=1s, multiplier=2, max=5s, những khoảng đợi đầu là bao nhiêu?
5. Vì sao backoff dài có thể làm consumer throughput giảm dù CPU không cao?
6. `RejectAndDontRequeueRecoverer` chạy có bảo đảm message nằm trong DLQ không?
7. `RepublishMessageRecoverer` khác broker DLX thế nào về hành động với bản gốc?
8. Vì sao recoverer chỉ log rồi return có thể gây mất message?
9. Khi nào stateful retry phù hợp hơn stateless và vì sao cần `messageId`?
10. Khi dùng exception classifier, vì sao phải quan tâm `ListenerExecutionFailedException` và nguyên nhân bên trong?
11. Tại sao retry thành công chưa bảo đảm kết quả nghiệp vụ exactly-once?
12. Delivery limit của quorum queue có bằng số retry của Spring interceptor không?
13. JSON sai cú pháp xảy ra trước listener method thì cần quan sát error handler nào?

## Tài liệu tham khảo

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): stateless/stateful retry, backoff, recoverer, broker delivery limit và exception classification.
- [Spring AMQP — RetryInterceptorBuilder API](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/rabbit/config/RetryInterceptorBuilder.html): `stateless()`, `stateful()`, `maxRetries(...)`, `backOffOptions(...)` và `recoverer(...)`.
- [Spring AMQP — RejectAndDontRequeueRecoverer API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/RejectAndDontRequeueRecoverer.html): hành vi reject không requeue.
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `spring.rabbitmq.listener.simple.retry.max-attempts`.
- [Spring Boot 4.0 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/): `spring.rabbitmq.listener.simple.retry.max-retries` và các tham số backoff.
- [Spring Boot 4.0 — AMQP](https://docs.spring.io/spring-boot/4.0/reference/messaging/amqp.html): cấu hình listener retry và recoverer.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): requeue, DLX, policy và routing sang DLQ.

**Ghi nhớ:** Retry interceptor cần **giới hạn lần thử, backoff phù hợp và recoverer rõ ràng**. Hãy đếm lần đầu và các retry bổ sung chính xác, chọn property đúng phiên bản Spring Boot, phân loại lỗi có thể hồi phục và xác minh DLQ hoạt động trước khi triển khai. Retry luôn phải đi cùng idempotency để tránh tác động nghiệp vụ trùng lặp.
