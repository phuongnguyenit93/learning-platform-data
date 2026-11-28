# MessageRecoverer, RejectAndDontRequeueRecoverer và RepublishMessageRecoverer

Trong hệ thống RabbitMQ sử dụng **Spring AMQP**, một consumer có thể gặp lỗi khi xử lý message: dữ liệu thiếu trường bắt buộc, dịch vụ bên ngoài trả lỗi, database timeout hoặc logic nghiệp vụ từ chối giao dịch. Thử lại một lần đôi khi giải quyết được lỗi tạm thời, nhưng **retry không thể kéo dài vô hạn**. Khi đã dùng hết số lần thử, ứng dụng cần quyết định số phận của message.

Spring AMQP cung cấp giao diện **`MessageRecoverer`** cho bước quyết định đó. Hai triển khai tiêu biểu là **`RejectAndDontRequeueRecoverer`**, yêu cầu container từ chối delivery để broker xử lý dead-letter, và **`RepublishMessageRecoverer`**, dùng một `AmqpTemplate` để publish message lỗi đến một exchange khác. Cùng có mục tiêu không lặp vô hạn, nhưng chúng dẫn đến **luồng ACK, routing, metadata và yêu cầu độ tin cậy khác nhau**.

Bài thuộc chương **Độ tin cậy trong Spring** của module RabbitMQ. Ví dụ sử dụng Spring Boot, Spring AMQP, exchange, queue, binding, routing key, consumer acknowledgement và dead-letter queue; đồng thời liên hệ tới publisher confirms, retry có backoff, quorum queue và vận hành khi broker gặp sự cố.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **khi nào `MessageRecoverer.recover(Message, Throwable)` được gọi** trong Spring Retry và khi nào broker nhận ACK/NACK.
2. Phân biệt retry trong listener với broker redelivery, retry qua DLX/TTL và publisher retry.
3. Cấu hình `RejectAndDontRequeueRecoverer` trong `RetryInterceptorBuilder` để chuyển lỗi sang **DLQ qua broker DLX**.
4. Cấu hình `RepublishMessageRecoverer` để chủ động publish message lỗi sang error exchange, giữ body và đính kèm metadata chẩn đoán.
5. Nêu rủi ro **ACK bản gốc sau khi republish** mà chưa có publisher confirm; biết khi nào cần `RepublishMessageRecovererWithConfirms`.
6. Áp dụng retry có giới hạn, backoff và xử lý idempotent, tránh vòng lặp poison message.
7. Kiểm tra kết quả bằng Spring Boot, RabbitMQ Management và kịch bản lỗi có chủ đích.

## 2. Recoverer nằm ở đâu trong luồng xử lý?

Với `@RabbitListener`, message được RabbitMQ giao đến **listener container**; interceptor retry bao quanh lời gọi listener. Mỗi lần listener ném exception có thể khiến interceptor gọi lại theo chính sách. **Chỉ khi những lần thử được cho phép đã cạn**, recoverer mới được gọi.

```mermaid
flowchart TD
    B["RabbitMQ queue"] --> C["Spring AMQP listener container"]
    C --> R["Spring Retry interceptor"]
    R --> H{"@RabbitListener xử lý"}
    H -->|Thành công| A["Container ACK delivery"]
    H -->|Thất bại, còn lượt| R
    H -->|Hết lượt| M["MessageRecoverer.recover"]
    M --> J{"Chiến lược recover"}
    J -->|"RejectAndDontRequeueRecoverer"| N["Ném AmqpRejectAndDontRequeueException"]
    N --> D["Container basic.reject/nack, requeue=false"]
    D --> L["Broker dead-letter qua DLX nếu có"]
    J -->|"RepublishMessageRecoverer"| P["Ứng dụng publish tới error exchange"]
    P -->|Recoverer trả về thành công| A
    J -->|"Recoverer mặc định"| W["Log cảnh báo, coi message đã xử lý"]
    W --> A
```

Có ba quyết định cần tách biệt:

| Điểm quyết định | Thành phần | Ví dụ |
|---|---|---|
| Có xử lý lại ngay hay không? | Spring Retry, retry interceptor | `maxAttempts(3)` + backoff |
| Đã retry hết thì làm gì? | `MessageRecoverer` | Reject không requeue hoặc republish |
| Broker xử lý delivery thế nào? | ACK/NACK của listener container và DLX/queue | ACK bản gốc, dead-letter hoặc requeue |

**`MessageRecoverer` không phải cơ chế retry tự thân**. Nó không tự đếm lại số lần thất bại; phải gắn vào `RetryOperationsInterceptor` hoặc cấu hình Spring Retry tương ứng. Cũng không nên gọi thủ công `recoverer.recover(...)` trong `@RabbitListener` rồi mặc định rằng mọi bước ACK đã được Spring xử lý.

## 3. Giao diện MessageRecoverer và các implementation

Giao diện thuộc package `org.springframework.amqp.rabbit.retry`:

```java
@FunctionalInterface
public interface MessageRecoverer {
    void recover(
            org.springframework.amqp.core.Message message,
            Throwable cause);
}
```

`message` là **thông điệp AMQP của Spring**, bao gồm body và `MessageProperties`, không phải một POJO được `@RabbitListener` chuyển đổi sẵn. `cause` là exception cuối cùng làm retry thất bại; trong listener annotation, nó có thể được bọc trong `ListenerExecutionFailedException`.

| Recoverer | Khi retry hết | Broker xử lý bản gốc | Đích của message lỗi |
|---|---|---|---|
| Recoverer mặc định của retry interceptor | Log cảnh báo và kết thúc recovery | Thường ACK trong `AcknowledgeMode.AUTO` | Không có bản sao lỗi ở DLQ |
| `RejectAndDontRequeueRecoverer` | Ném `AmqpRejectAndDontRequeueException` | NACK/reject với `requeue=false` | **DLX của queue gốc**, nếu broker cấu hình |
| `RepublishMessageRecoverer` | Publish message có thêm error headers, sau đó trả về nếu thành công ở mức lệnh gọi | ACK bản gốc sau khi recoverer trả về | **Error exchange** do ứng dụng cấu hình |
| `RepublishMessageRecovererWithConfirms` | Republish và chờ publisher confirm/return theo cấu hình | ACK bản gốc nếu bước recovery thành công | Error exchange, có kiểm tra xác nhận tốt hơn |
| `ImmediateRequeueMessageRecoverer` | Ném `ImmediateRequeueAmqpException` | Requeue delivery | Queue gốc, có thể gặp lại rất nhanh |
| Custom `MessageRecoverer` | Do bạn định nghĩa | Phụ thuộc callback trả về hay ném exception | Database, hệ thống cảnh báo, error stream... |

**Cảnh báo với recoverer mặc định:** Sau khi retry cạn, cấu hình không chỉ định recoverer có thể **log rồi coi message là đã xử lý**, khiến delivery được ACK và không vào DLX. Đây là hành vi phải được quyết định rõ ràng thay vì dựa vào mặc định.

### Khi nào không nên dùng MessageRecoverer?

Không phải mọi lỗi đều cần một recoverer: lỗi xác thực broker, connection không thiết lập được, publish bị trả lại vì không có routing hay chứng chỉ TLS sai thuộc **lớp kết nối/publisher**. Chúng cần xử lý ở connection factory, publisher confirms/returns và vận hành broker. `MessageRecoverer` giải quyết **message đã tới consumer, listener xử lý thất bại sau các lần thử**.

## 4. ACK, NACK, redelivery và lựa chọn của recoverer

Trong bài này, listener dùng `AcknowledgeMode.AUTO` của **Spring AMQP**: container ACK khi listener và advice chain hoàn tất thành công; lỗi không được xử lý sẽ được reject/NACK theo cấu hình. Đây **không phải** `autoAck=true` của RabbitMQ Java Client (broker coi là ACK ngay khi giao).

Giả sử queue `orders.work` có DLX:

1. Broker giao message `M` cho Spring container.
2. Listener xử lý `M` lỗi liên tiếp, Spring Retry thử đủ số lần.
3. Với `RejectAndDontRequeueRecoverer`, container reject/NACK `M`, `requeue=false`.
4. **Broker** tạo hành động dead-letter sang exchange được cấu hình; nếu DLX/binding không đúng, thông điệp có thể bị loại bỏ.

Ngược lại, với `RepublishMessageRecoverer`:

1. Spring Retry cạn lượt, gọi recoverer với message `M` và exception.
2. **Ứng dụng** publish một message mới dựa trên `M` đến error exchange.
3. Recoverer trả về không lỗi; trong chế độ `AUTO`, container **ACK delivery gốc**.
4. Broker **không dead-letter bản gốc**, vì bản gốc đã được ACK.

```mermaid
sequenceDiagram
    participant Q as Work queue
    participant L as Spring listener + retry
    participant E as Error exchange / error queue
    Q->>L: Delivery M
    L->>L: Xử lý lỗi, retry hết
    L->>E: Republish M + error headers
    E-->>L: Trả về từ lệnh publish
    L->>Q: ACK bản gốc nếu recovery trả về thành công
    Note over L,E: Bản publish mới cần được xác nhận riêng
```

**Sự khác biệt trọng yếu:** Khi republish, ACK của bản gốc và publish bản lỗi là **hai tác động riêng**. Nếu việc publish lỗi được chấp nhận ở tầng client nhưng chưa thực sự vào error queue, ACK bản gốc có nguy cơ làm mất thông điệp. Dùng publisher confirms/returns để giảm rủi ro, và vẫn thiết kế idempotency vì retry sau sự cố có thể tạo bản sao.

## 5. Retry có giới hạn và backoff

Ví dụ cấu hình:

```java
RetryInterceptorBuilder.stateless()
        .maxAttempts(3)
        .backOffOptions(300L, 2.0, 1_200L)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();
```

Ở đây:

- `stateless()` giữ các lần thử trong phạm vi **một lần gọi listener**; phù hợp khi transaction được bắt đầu trong lần gọi và có thể retry ngay trong ứng dụng.
- `maxAttempts(3)` nghĩa là **tổng cộng ba lần chạy handler**: một lần đầu + tối đa hai lần thử lại.
- `backOffOptions(300L, 2.0, 1_200L)` đặt khoảng nghỉ khởi đầu 300 ms, nhân đôi và giới hạn 1.200 ms; thực tế với ba lần gọi thường có hai quãng chờ khoảng 300 ms và 600 ms.
- `recoverer(...)` xử lý tình huống cả ba lần đều thất bại.

**Stateless retry không phải redelivery từ broker** giữa từng lần thử: cùng một delivery đang được Spring giữ và gọi lại handler. Không lấy `delivery.getRedelivered()` hay broker `x-death` làm cách đếm các lần stateless retry nội bộ. Broker chỉ thấy ACK hoặc NACK cuối cùng.

### Stateless hay stateful?

| Tiêu chí | Stateless retry | Stateful retry |
|---|---|---|
| Retry diễn ra | Trong một lần listener invocation | Trạng thái retry được lưu qua các lần delivery/invocation |
| Dễ cấu hình | Thường đơn giản hơn | Phức tạp hơn, cần nhận diện message |
| Transaction cấp trên phải rollback mỗi lần lỗi | Thường không phù hợp | Thường phù hợp hơn |
| Nhận diện message | Không bắt buộc ID để lưu state | Cần `messageId` ổn định hoặc `MessageKeyGenerator` |
| Recoverer | Chạy khi hết lượt | Chạy khi stateful retry cạn |

Nếu xử lý trong một transaction đã bắt đầu **bên ngoài interceptor**, stateful retry có thể cần thiết để rollback đúng ranh giới giao dịch. Không thay stateless bằng stateful chỉ vì có database; cần xem transaction được mở ở đâu. Với stateful, message thiếu `messageId` có thể dẫn đến hành vi fatal/stop consumer tùy cấu hình; hãy quy định message identity ngay từ publisher.

### Chọn lỗi nào cần retry

Lỗi timeout tạm thời có thể đáng retry; lỗi payload sai schema thường retry vẫn thất bại. Spring Retry có thể phân loại exception để bỏ qua retry với lỗi vĩnh viễn; trong listener annotation, ngoại lệ nghiệp vụ có thể bị bọc, vì vậy khi tạo `RetryPolicy` tùy chỉnh phải cân nhắc **traverse causes** để phân loại đúng nguyên nhân.

Không dùng retry ngay lập tức không giới hạn: poison message có thể chiếm consumer, tăng CPU, tạo log lớn và khiến hàng đợi các message hợp lệ không được xử lý.

## 6. Ví dụ độc lập với Spring Boot 3.5 và RabbitMQ

Để quan sát hai loại recoverer trong cùng môi trường, ta dùng **hai work queue riêng**:

```text
Publisher
   |
   v
demo.orders.events (direct)
   +-- routing "reject" --> demo.orders.reject
   |                           |
   |                           +-- NACK/requeue=false -->
   |                               demo.orders.dead (DLX) -->
   |                               demo.orders.reject.dlq
   |
   +-- routing "republish" --> demo.orders.republish
                               |
                               +-- RepublishMessageRecoverer -->
                                   demo.orders.errors (error exchange) -->
                                   demo.orders.republish.errorq
```

Hai work queue dùng cùng định dạng message, nhưng kết quả lỗi được chuyển theo **hai con đường độc lập**. Không dùng chung queue cho hai handler vì các consumer sẽ cạnh tranh delivery, làm kết quả bài lab thiếu xác định.

### 6.1. Khởi động broker local

```bash
docker run -d --name rabbitmq-recoverer-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

RabbitMQ Management: `http://localhost:15672`, tài khoản mặc định trên broker local là `guest/guest`. Nếu các cổng đã được dùng bởi RabbitMQ khác, hãy sử dụng broker đó hoặc đổi port mapping tương ứng.

### 6.2. Dependency

Với **Spring Boot 3.5 và Java 17+**, dự án từ Spring Initializr cần `spring-boot-starter-amqp` và thư viện Spring Retry:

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

Sử dụng Spring Boot BOM để quản lý phiên bản; không tự trộn những phiên bản Spring Rabbit/Spring Retry không tương thích. Với **Spring Boot 4.x**, tên starter cho RabbitMQ AMQP 0-9-1 và vị trí package của configurer thay đổi; xem tài liệu của chính phiên bản Boot đang chạy khi chuyển ví dụ.

### 6.3. application.yml

```yaml
spring:
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: ${RABBITMQ_VHOST:/}
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 5
        retry:
          enabled: false  # Retry được khai báo trực tiếp trong các factory ở phần sau.
```

Mục đích `retry.enabled=false` là tránh vô tình cài **hai tầng retry interceptor** (một tầng Boot tự tạo và một tầng do code tự thêm). Cấu hình `guest/guest` chỉ dành cho local lab; production dùng user/vhost/secret riêng và TLS khi cần.

## 7. Khai báo topology cho hai con đường lỗi

Tạo `RecovererTopology.java`:

```java
package example.reliability;

import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RecovererTopology {
    public static final String EVENTS = "demo.orders.events";
    public static final String DEAD = "demo.orders.dead";
    public static final String ERRORS = "demo.orders.errors";

    public static final String REJECT_QUEUE = "demo.orders.reject";
    public static final String REPUBLISH_QUEUE = "demo.orders.republish";
    public static final String REJECT_DLQ = "demo.orders.reject.dlq";
    public static final String REPUBLISH_ERROR_QUEUE =
            "demo.orders.republish.errorq";

    public static final String ERROR_ROUTING_KEY = "republish.failed";

    @Bean
    Declarables recovererTopology() {
        DirectExchange events = new DirectExchange(EVENTS, true, false);
        DirectExchange dead = new DirectExchange(DEAD, true, false);
        DirectExchange errors = new DirectExchange(ERRORS, true, false);

        Queue rejectQueue = QueueBuilder.durable(REJECT_QUEUE)
                .deadLetterExchange(DEAD)
                .deadLetterRoutingKey("reject.failed")
                .build();
        Queue republishQueue = QueueBuilder.durable(REPUBLISH_QUEUE).build();
        Queue rejectDlq = QueueBuilder.durable(REJECT_DLQ).build();
        Queue republishErrorQueue =
                QueueBuilder.durable(REPUBLISH_ERROR_QUEUE).build();

        return new Declarables(
                events, dead, errors,
                rejectQueue, republishQueue,
                rejectDlq, republishErrorQueue,
                BindingBuilder.bind(rejectQueue).to(events).with("reject"),
                BindingBuilder.bind(republishQueue).to(events).with("republish"),
                BindingBuilder.bind(rejectDlq).to(dead).with("reject.failed"),
                BindingBuilder.bind(republishErrorQueue).to(errors)
                        .with(ERROR_ROUTING_KEY)
        );
    }
}
```

Giải thích các liên kết:

- `demo.orders.reject` có cấu hình **x-dead-letter-exchange** và **x-dead-letter-routing-key**; broker có thể đẩy message bị reject sang `demo.orders.reject.dlq`.
- `demo.orders.republish` không cần DLX để chuyển lỗi bằng `RepublishMessageRecoverer`; ứng dụng publish thẳng sang `demo.orders.errors`, routing key `republish.failed`.
- Các resource được `RabbitAdmin` khai báo nếu application có quyền. Nếu tên queue tồn tại với các `x-arguments` khác, broker có thể trả `PRECONDITION_FAILED`; nên dùng broker demo sạch hoặc tên được version hóa, không xóa queue có dữ liệu.

## 8. RejectAndDontRequeueRecoverer: để broker dead-letter

Đây là lựa chọn phù hợp khi queue đã có **DLX/DLQ**, ta muốn tận dụng cơ chế routing và lifecycle ở broker.

Tạo `RecovererFactories.java`; ở Spring Boot 3.5, import `SimpleRabbitListenerContainerFactoryConfigurer` từ package `org.springframework.boot.autoconfigure.amqp`:

```java
package example.reliability;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecoverer;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RecovererFactories {
    @Bean("rejectListenerFactory")
    SimpleRabbitListenerContainerFactory rejectListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(5);
        factory.setDefaultRequeueRejected(false);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(300L, 2.0, 1_200L)
                        .recoverer(new RejectAndDontRequeueRecoverer())
                        .build());
        return factory;
    }

    @Bean("republishListenerFactory")
    SimpleRabbitListenerContainerFactory republishListenerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory,
            RabbitTemplate rabbitTemplate) {

        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setPrefetchCount(5);
        factory.setDefaultRequeueRejected(false);

        RepublishMessageRecoverer recoverer = new RepublishMessageRecoverer(
                rabbitTemplate,
                RecovererTopology.ERRORS,
                RecovererTopology.ERROR_ROUTING_KEY);

        factory.setAdviceChain(
                RetryInterceptorBuilder.stateless()
                        .maxAttempts(3)
                        .backOffOptions(300L, 2.0, 1_200L)
                        .recoverer(recoverer)
                        .build());
        return factory;
    }
}
```

Ở factory thứ nhất, `RejectAndDontRequeueRecoverer` ném `AmqpRejectAndDontRequeueException`. Container nhìn thấy exception đặc biệt này và **không requeue**, kể cả nếu chính sách mặc định thường requeue khi lỗi. Broker chỉ chuyển sang DLQ **nếu topology DLX đã hợp lệ**; nếu không có DLX, message bị loại khỏi queue sau reject.

`setDefaultRequeueRejected(false)` trong ví dụ là lớp bảo vệ khi có exception thoát ra ngoài interceptor, nhưng tác động của `RejectAndDontRequeueRecoverer` không phụ thuộc vào việc đặt nó là `false`. Nếu mục tiêu là chỉ reject sau N lần, **đừng thay recoverer bằng `defaultRequeueRejected=false`** rồi kỳ vọng vẫn có ba lượt retry.

### Không nên nhầm cơ chế broker DLX với Republish

`RejectAndDontRequeueRecoverer` **không gọi RabbitTemplate để gửi thông điệp mới**. Nó chuyển tín hiệu thất bại qua container/broker. Thông điệp xuất hiện trong DLQ theo **dead-letter routing của broker**, có thể mang header `x-death`, và không tự được bổ sung những header `x-exception-message`/`x-original-exchange` của Spring republisher.

Với quorum queue, broker có thể có **delivery limit** và điều kiện dead-letter riêng. Đây là cơ chế bổ sung ở broker, không thay thế việc lựa chọn retry và recoverer bên Spring.

## 9. RepublishMessageRecoverer: gửi sang error exchange

Ở factory thứ hai, `RepublishMessageRecoverer` nhận `RabbitTemplate`, tên error exchange và error routing key:

```java
RepublishMessageRecoverer recoverer = new RepublishMessageRecoverer(
        rabbitTemplate,
        "demo.orders.errors",
        "republish.failed");
```

Khi exhausted:

1. Nó lấy body và `MessageProperties` từ delivery bị lỗi.
2. Nó bổ sung một số header chẩn đoán về exception và tuyến gốc.
3. Nó gọi template gửi tới exchange/routing key đã chỉ định.
4. Nếu lời gọi recoverer kết thúc không lỗi, interceptor xem đây là một lần recovery thành công; container **ACK delivery gốc** với `AcknowledgeMode.AUTO`.

Một số header do recoverer bổ sung:

| Header | Ý nghĩa | Lưu ý |
|---|---|---|
| `x-exception-message` | Thông báo lỗi cuối cùng | Có thể chứa dữ liệu nhạy cảm, cần xử lý trong log/quy trình |
| `x-original-exchange` | Exchange của delivery gốc | Phục vụ xác định tuyến ban đầu |
| `x-original-routingKey` | Routing key của delivery gốc | Không nhất thiết trùng routing key mới |
| `x-exception-stacktrace` | Stack trace exception nếu được bật/hỗ trợ | Có thể rất lớn; hành vi mặc định phụ thuộc phiên bản Spring AMQP |

Các header của `RepublishMessageRecoverer` **khác với `x-death`** do RabbitMQ tự gắn khi broker dead-letter. Trong phiên bản Spring AMQP mới, stack trace không nhất thiết được đính kèm mặc định; với thông tin lỗi nhạy cảm hoặc kích thước lớn, nên ưu tiên mã lỗi và correlation ID, hạn chế stack trace trong headers.

### Routing key mặc định của RepublishMessageRecoverer

Các constructor cho phép:

```java
new RepublishMessageRecoverer(rabbitTemplate);                   // template default
new RepublishMessageRecoverer(rabbitTemplate, "demo.orders.errors");
new RepublishMessageRecoverer(
        rabbitTemplate, "demo.orders.errors", "republish.failed");
```

Nếu **không chỉ định error routing key**, recoverer thường dùng routing key gốc có tiền tố **`error.`**, ví dụ bản gốc có routing key `republish` thì bản lỗi dùng `error.republish`. Vì vậy, một binding chỉ khớp `republish.failed` sẽ **không nhận** thông điệp nếu bạn dùng constructor hai đối số và không điều chỉnh routing key. Trong ví dụ chính, ta chỉ định rõ `republish.failed` để tránh nhầm.

### Độ bền của message sau republish

Khi Spring consumer nhận delivery, thuộc tính mode từ broker có thể nằm ở `receivedDeliveryMode`; `deliveryMode` dùng cho publish mới có thể là `null`. `RepublishMessageRecoverer` cung cấp cơ chế đặt `MessageDeliveryMode.PERSISTENT` nếu cần. Cách cấu hình:

```java
import org.springframework.amqp.core.MessageDeliveryMode;

RepublishMessageRecoverer recoverer = new RepublishMessageRecoverer(
        rabbitTemplate, "demo.orders.errors", "republish.failed");
recoverer.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
```

Khi muốn message lỗi tồn tại sau broker restart, cần **queue durable**, message **persistent** và cấu hình broker phù hợp. Chỉ có queue durable không đồng nghĩa mọi message trong nó đều persistent.

## 10. Vì sao RepublishMessageRecoverer cần publisher confirms?

`RepublishMessageRecoverer` tiêu chuẩn chỉ thực hiện thao tác publish thông qua template; **việc lời gọi Java trả về không đủ chứng minh broker đã lưu hoặc route tới queue lỗi**. Đây là điểm nguy hiểm nhất nếu message gốc được ACK ngay sau đó.

Ví dụ tình huống:

```text
Message M từ work queue
  |
  v
Retry hết -> RepublishMessageRecoverer
  |
  +-- Gửi tới error exchange
  |      \-- TCP đứt / broker chưa xác nhận / không có binding
  |
  +-- Recoverer có thể hoàn tất mà không có xác nhận bền vững
  |
  v
Container ACK M gốc

Kết quả xấu có thể xảy ra: M không còn ở queue gốc,
cũng không xuất hiện ở error queue.
```

### Nâng cấp sang RepublishMessageRecovererWithConfirms

Spring AMQP hỗ trợ `RepublishMessageRecovererWithConfirms`. Triển khai này chờ publisher confirms; nếu sử dụng kiểu confirm tương ứng, nó cũng phát hiện các tình huống NACK và message bị return. Để sử dụng, cần cấu hình **RabbitTemplate và connection factory hỗ trợ confirms/returns**.

Ví dụ trên Spring Boot 3.5, thêm vào `application.yml`:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Sau đó **thay dòng tạo recoverer** trong factory republish bằng:

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.retry.RepublishMessageRecovererWithConfirms;

RepublishMessageRecovererWithConfirms recoverer =
        new RepublishMessageRecovererWithConfirms(
                rabbitTemplate,
                RecovererTopology.ERRORS,
                RecovererTopology.ERROR_ROUTING_KEY,
                CachingConnectionFactory.ConfirmType.CORRELATED);
recoverer.setConfirmTimeout(10_000L); // 10 giây
```

Khi publisher confirmation/return cho thấy việc republish không thành công, recoverer ném exception thay vì mặc nhiên coi lỗi đã được xử lý. **Điều kiện cần:** broker phải có exchange và binding đúng; template phải thực sự bật publisher confirms và returns, cùng `mandatory=true` để phát hiện thông điệp không route được.

**Publisher confirm không phải giao dịch exactly-once.** Khi broker đã nhận message lỗi nhưng confirm bị mất vì sự cố mạng, application không thể chắc chắn publish có thành công hay chưa; nếu thử lại có thể tạo duplicate. Vì vậy error consumer cũng cần idempotency, theo dõi message ID và đối soát.

### Không đổi ACK sang MANUAL chỉ để có recoverer

Retry interceptor và recoverer trong bài được minh họa với **`AcknowledgeMode.AUTO`**. Nếu bạn đổi sang `MANUAL`, ứng dụng tự ACK/NACK và phải kiểm soát chính xác khi recoverer được gọi, tránh ACK hai lần hoặc bỏ sót ACK. Đừng giả định rằng recoverer trả về sẽ tự xác nhận delivery trong chế độ MANUAL.

## 11. Hai @RabbitListener để chạy bài lab

Tạo `OrderRecovererListeners.java`:

```java
package example.reliability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderRecovererListeners {

    @RabbitListener(
            id = "orders-reject-listener",
            queues = RecovererTopology.REJECT_QUEUE,
            containerFactory = "rejectListenerFactory")
    public void rejectPath(String payload) {
        System.out.println("REJECT path receives: " + payload);
        handle(payload);
    }

    @RabbitListener(
            id = "orders-republish-listener",
            queues = RecovererTopology.REPUBLISH_QUEUE,
            containerFactory = "republishListenerFactory")
    public void republishPath(String payload) {
        System.out.println("REPUBLISH path receives: " + payload);
        handle(payload);
    }

    private void handle(String payload) {
        if (payload.startsWith("FAIL:")) {
            throw new IllegalArgumentException(
                    "Invalid order event: " + payload);
        }
        System.out.println("Processed: " + payload);
        // Production: side effects phải idempotent, có error classification.
    }
}
```

Với message `FAIL:...`, mỗi listener ném `IllegalArgumentException` ở cả ba lần thử. Người đọc có thể quan sát log `REJECT path receives` hoặc `REPUBLISH path receives` xuất hiện ba lần, rồi kiểm tra queue lỗi.

**Đừng dùng cùng một message không có ID** và trông đợi framework tự khử trùng mọi lần giao. Đặt message ID khi publish, lưu idempotency key ở hệ thống nghiệp vụ nếu handler ghi dữ liệu hoặc gọi external API.

### Sender phục vụ thử nghiệm

Tạo `RecovererLabPublisher.java`, chạy với profile `recoverer-lab`:

```java
package example.reliability;

import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("recoverer-lab")
public class RecovererLabPublisher implements ApplicationRunner {
    private final RabbitTemplate template;

    public RecovererLabPublisher(RabbitTemplate template) {
        this.template = template;
    }

    private void send(String routingKey, String payload) {
        template.convertAndSend(
                RecovererTopology.EVENTS,
                routingKey,
                payload,
                (Message message) -> {
                    message.getMessageProperties()
                            .setMessageId(UUID.randomUUID().toString());
                    message.getMessageProperties()
                            .setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    return message;
                });
        System.out.println("Sent " + routingKey + " -> " + payload);
    }

    @Override
    public void run(ApplicationArguments args) {
        send("reject", "order-101-created");
        send("reject", "FAIL:invalid-currency");
        send("republish", "order-102-created");
        send("republish", "FAIL:missing-customer-id");
    }
}
```

Để chạy ví dụ trong một dự án Spring Boot, đặt các lớp ở cùng package `example.reliability` hoặc dưới package được `@SpringBootApplication` scan. Đảm bảo `RabbitAdmin` khai báo topology trước khi sender chạy. Trong bài lab, các listener khởi tạo và dùng broker connection nên thông thường topology đã sẵn sàng; nếu có hạ tầng provisioning riêng, hãy chờ các exchange/queue/binding được tạo trước khi publish.

Sender ở đây minh họa cách tạo message; production cần publisher confirms và xử lý unroutable messages cho luồng publish ban đầu, tương tự nhánh republish.

## 12. Kết quả mong đợi và cách kiểm chứng

Với cấu hình mẫu:

| Message | Listener | Sau retry | Kết quả trên broker |
|---|---|---|---|
| `order-101-created` | Reject | Thành công lần 1 | ACK; work queue giảm |
| `FAIL:invalid-currency` | Reject | Lỗi 3/3 lượt | Reject không requeue; broker dead-letter vào `demo.orders.reject.dlq` |
| `order-102-created` | Republish | Thành công lần 1 | ACK; work queue giảm |
| `FAIL:missing-customer-id` | Republish | Lỗi 3/3 lượt | Recoverer publish vào `demo.orders.republish.errorq`, sau đó ACK gốc nếu recovery trả về bình thường |

Trên RabbitMQ Management tại `http://localhost:15672`, kiểm tra tên queue và số `Ready`. Khi lấy message lỗi từ queue lỗi (Get messages trong môi trường demo), quan sát:

- Ở `demo.orders.reject.dlq`: broker DLX, thường có metadata `x-death` do broker tạo.
- Ở `demo.orders.republish.errorq`: body lỗi được republish và một số header `x-exception-*`, `x-original-*` từ Spring.
- Message hợp lệ không xuất hiện trong queue lỗi.

Có thể dùng CLI:

```bash
docker exec rabbitmq-recoverer-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

docker exec rabbitmq-recoverer-lab rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key
```

Đừng suy luận message đã được phục hồi thành công chỉ vì queue gốc về số 0. Cần xác nhận **đích lỗi thực sự có message** và có thể đọc lại. Broker có thể discard message nếu DLX không tồn tại, không có binding hoặc không tìm được queue đích.

## 13. Thực hành lỗi routing và mất kết nối khi recover

Sau khi chạy demo cơ bản, thử các kịch bản chỉ trên **broker thử nghiệm**:

### Kịch bản A — Đặt sai error routing key

Thay constructor `RepublishMessageRecoverer` thành:

```java
new RepublishMessageRecoverer(
        rabbitTemplate,
        RecovererTopology.ERRORS,
        "no.such.binding");
```

Nếu error exchange là **direct** và không có binding `no.such.binding`, message lỗi có thể không tới queue error. Với `RepublishMessageRecoverer` thường, việc publish không nhất thiết báo lỗi ứng dụng; sau recoverer trả về, delivery gốc có thể đã ACK.

**Bài học:** kiểm tra routing end-to-end và dùng `mandatory` + publisher returns; trong luồng quan trọng dùng recoverer hỗ trợ publisher confirms/returns.

### Kịch bản B — Tắt broker khi recoverer publish

Tạo exception trong listener rồi dừng broker ngay khi hết retry; quan sát log publish/recovery. Khi publish sang error exchange thất bại, `RepublishMessageRecovererWithConfirms` có thể ném exception. Original delivery có thể được broker giao lại, hoặc được reject/dead-letter tùy trạng thái channel, cấu hình `defaultRequeueRejected` và việc broker thực tế đã nhận ACK/NACK hay chưa.

**Không đảm bảo chính xác một bản duy nhất** trong kịch bản mạng đứt. Dùng idempotent consumer và quy trình kiểm tra chênh lệch giữa queue gốc, error queue và trạng thái xử lý.

### Kịch bản C — Quên khai báo DLX

Trong môi trường thử nghiệm mới, bỏ `deadLetterExchange(...)` trên reject queue và gửi message lỗi. `RejectAndDontRequeueRecoverer` vẫn yêu cầu reject không requeue, nhưng broker **không có đích dead-letter**: bản tin có thể bị loại bỏ.

**Bài học:** recoverer không tự tạo DLX/DLQ; **topology** phải đúng và cần quyền configure/write/read thích hợp để khai báo.

### Kịch bản D — Lỗi luôn lặp và consumer backlog tăng

Gửi 1.000 message `FAIL:...`. Vì mỗi message có ba lượt retry và hai lần backoff, tổng thời gian xử lý tăng đáng kể. Quan sát queue `Ready/Unacked`, tốc độ ACK/NACK, DLQ rate và độ trễ. Điều chỉnh chính sách retry theo loại lỗi, thay vì tăng vô hạn số consumer.

**Gợi ý:** payload sai validation nên bỏ qua retry hoặc chỉ thử rất ít; dependency timeout tạm thời có thể retry với backoff; outage dài nên chuyển sang delayed retry queue/circuit breaker để không giữ consumer thread quá lâu.

## 14. Phân biệt Republish với broker-side DLX

| Khía cạnh | Reject + broker DLX | Application Republish |
|---|---|---|
| Thành phần gửi message lỗi | RabbitMQ broker | Spring application/`RabbitTemplate` |
| Điều kiện phát sinh | Broker xử lý reject/nack `requeue=false` hoặc trường hợp dead-letter khác | Retry exhaustion và recoverer được gọi |
| Điểm cấu hình routing | `x-dead-letter-exchange`, `x-dead-letter-routing-key` hoặc policy | Tên error exchange + error routing key trong recoverer |
| Metadata lỗi | `x-death`, lý do dead-letter và lịch sử routing của broker | Header nguyên nhân exception, original exchange/key do Spring thêm |
| Có phải gửi một message mới qua publisher path không? | Broker chuyển tiếp theo DLX | Có; cần chú ý publisher confirms/returns |
| Bản gốc được ACK? | **Không**, bị reject/NACK | **Có** sau khi recovery trả về thành công trong `AUTO` |
| Thao tác khôi phục message | Dùng retry/DLQ workflow ở broker | Dùng consumer đọc error queue, điều tra và republish có kiểm soát |

Hai chiến lược có thể cùng tồn tại trong một hệ thống. Ví dụ, một queue quan trọng dùng `RepublishMessageRecovererWithConfirms` để gắn metadata lỗi, còn các queue đơn giản dùng DLX để gom lỗi. Nhưng **không nên cho cả hai cùng xử lý một bản thất bại theo hai đường** mà không có chủ đích, vì dễ tạo bản sao hoặc logic replay khó theo dõi.

## 15. Các giới hạn cần lưu ý khi vận hành

### 15.1. Retry không tương đương exactly-once

Giả sử listener cập nhật database thành công, nhưng sau đó lỗi khi gọi hệ thống ngoài hoặc ACK bị mất do network. RabbitMQ có thể giao lại message. Bất kể recoverer nào, bạn vẫn cần **idempotency key**, unique constraint, transaction/outbox và kiểm tra trạng thái nghiệp vụ trước khi thực hiện side effect.

```text
Message ID = evt-2397
  |
  +-- Lần 1: DB đã cập nhật; ACK chưa được broker nhận
  |
  +-- Redelivery cùng ID
         |
         +-- Bảng processed_events đã có evt-2397
         +-- Bỏ qua side effect đã làm
         +-- ACK delivery hiện tại
```

Không dùng `deliveryTag` làm idempotency key: tag được đánh số theo channel và có thể thay đổi sau reconnect. Dùng ID nghiệp vụ ổn định hoặc `messageId` được producer gắn ngay khi tạo message.

### 15.2. Đặc điểm các loại listener

- **Batch listener do consumer tự gom batch**: recoverer không luôn biết message nào lỗi; không nên mặc định áp retry/recoverer dành cho single message. Với producer-created batch (một AMQP message chứa batch), có thể xử lý toàn bộ message.
- **Manual ACK listener**: phải quản lý ACK/NACK rõ ràng; tránh ACK trước khi recoverer/republish hoàn tất.
- **Async/reactive listener**: thời điểm ACK gắn với kết quả bất đồng bộ; cần kiểm tra tài liệu của phiên bản Spring AMQP đang dùng.
- **Listener transactional**: cân nhắc rollback và stateful retry. Cần lưu ý giao dịch database và broker không tự trở thành một atomic transaction xuyên hệ thống.

### 15.3. Theo dõi số lần thử

Phân biệt ba số đếm:

1. **Spring Retry attempts**: số lần interceptor gọi handler cho một message.
2. **RabbitMQ redeliveries**: broker giao lại một delivery sau requeue/channel failure.
3. **Broker dead-letter history**: header `x-death` trong message do broker dead-letter.

Không lấy riêng `x-death.count` để suy ra số lần retry Spring stateless. Ở RabbitMQ 4.x, broker không tin cậy một số `x-*` header do client tự gửi theo cách cũ; nếu xây retry qua republish, cần dùng cơ chế đánh dấu riêng phù hợp với phiên bản Spring AMQP, ví dụ `retry_count` trong các phiên bản hỗ trợ.

### 15.4. Tránh rò rỉ dữ liệu trong error headers

Exception message và stack trace có thể chứa token, email, PII, payload nhạy cảm hoặc chi tiết database. Kiểm soát quyền đọc error queue, retention, masking, thời gian lưu và cách vận hành replay. Trước khi bật lưu stack trace đầy đủ vào header, đánh giá kích thước frame AMQP và chính sách bảo mật; header lớn có thể bị cắt hoặc gây overhead không mong muốn.

## 16. Những lỗi cấu hình thường gặp

| Dấu hiệu | Nguyên nhân hay gặp | Cách giải quyết |
|---|---|---|
| Listener xử lý lỗi ba lần rồi message biến mất | Không đặt recoverer; recoverer mặc định log rồi ACK | Chọn `RejectAndDontRequeueRecoverer` hoặc republisher có chủ đích |
| `RejectAndDontRequeueRecoverer` chạy nhưng DLQ vẫn rỗng | Work queue không có DLX hoặc thiếu binding | Kiểm tra queue arguments/policy, dead exchange và routing key |
| Queue lỗi có nhiều message giống nhau | Publish lỗi đã tới broker nhưng confirm mất, ứng dụng retry | Áp idempotency và kiểm tra publisher confirms/returns |
| Republish message không tới error queue | Exchange không tồn tại hoặc routing key không khớp binding | Kiểm tra topology, mandatory returns, RabbitMQ Management |
| Message gốc được ACK nhưng không thấy bản lỗi | Republish không được broker xác nhận; recoverer thông thường trả về | Dùng `RepublishMessageRecovererWithConfirms` và theo dõi return/NACK |
| `maxAttempts(3)` mà log thấy ba lượt gọi | Đây là đúng: bao gồm lần đầu | Không hiểu là ba lần retry bổ sung |
| Spring Retry không chạy | Thiếu `spring-retry` hoặc factory không gắn advice chain | Kiểm tra dependency, containerFactory và bean |
| Message cứ requeue vô hạn | Không có giới hạn retry hoặc dùng `ImmediateRequeueMessageRecoverer` | Xem điều kiện retry/backoff, dùng DLQ và cảnh báo |
| Exception nghiệp vụ không được phân loại đúng | Bị bọc trong `ListenerExecutionFailedException` | Bật traverse causes khi cấu hình retry policy |
| Có hai vòng retry liên tiếp | Boot property retry đã bật và custom factory lại gắn retry | Chọn một cấu hình retry thống nhất |
| Channel bị đóng do `unknown delivery tag` | Manual ACK trùng hoặc ACK sai channel | ACK/NACK một lần, đúng delivery tag của channel |
| Bật manual ACK nhưng queue có nhiều `Unacked` | Handler không settle delivery sau lỗi | Thiết kế ACK/NACK rõ ràng cho cả success/recovery |
| Work queue bị loại message khi không có DLX | Broker nhận reject `requeue=false` | Provision DLX/DLQ trước khi bật reject recoverer |
| Republish payload lớn gây lỗi header/frame | Thông tin lỗi quá lớn | Giới hạn header, kiểm soát stack trace, dùng correlation ID |
| DLQ đầy, khó phân tích | Không có retention/alert/workflow triage | Đặt cảnh báo, TTL/retention hợp lý, replay có kiểm soát |

## 17. Thực hành mở rộng: custom MessageRecoverer

Nếu doanh nghiệp cần ghi metric hoặc audit trước khi quyết định reject, bạn có thể bọc recoverer bằng một `MessageRecoverer` tùy chỉnh. Ví dụ dưới đây **luôn từ chối không requeue** sau khi ghi log thống kê; metric phải được thiết kế theo tên queue và loại lỗi, không gắn message ID làm metric label:

```java
import org.springframework.amqp.rabbit.retry.MessageRecoverer;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

MessageRecoverer delegate = new RejectAndDontRequeueRecoverer();

MessageRecoverer measuredRecoverer = (message, cause) -> {
    String id = message.getMessageProperties().getMessageId();
    String reason = cause.getClass().getSimpleName();

    System.err.printf("Retries exhausted; messageId=%s, cause=%s%n",
            id, reason);
    // Production: publish metric counter with bounded labels.
    delegate.recover(message, cause); // Ném exception để container reject.
};
```

Nếu custom recoverer **chỉ log rồi return**, Spring xem là recovered: với `AUTO`, bản gốc sẽ được ACK. Do đó **không được viết callback recovery bỏ trống** khi cần bảo toàn message. Mỗi custom recoverer phải có hành động rõ: gửi đến nơi lưu bền vững rồi return, hoặc ném exception được container hiểu để quyết định NACK/rollback.

### Câu hỏi thiết kế

Hệ thống xử lý thanh toán có 100.000 message mỗi giờ, trong đó 0,2% lỗi do payload sai schema, còn 1% lỗi do dịch vụ thanh toán tạm thời không phản hồi. Bạn sẽ chọn chiến lược retry/recoverer nào cho từng nhóm? Gợi ý: **lỗi schema** gần như không có giá trị retry, nên đưa vào DLQ và báo lỗi nhanh; **lỗi dependency tạm thời** có thể retry ngắn có giới hạn, sau đó chuyển qua hàng đợi retry trì hoãn hoặc error queue để tránh giữ consumer thread lâu.

## 18. Câu hỏi tự kiểm tra

1. `MessageRecoverer.recover(...)` được gọi ở bước nào của `RetryInterceptorBuilder`?
2. Vì sao cấu hình retry mà không chọn recoverer tường minh có thể làm message lỗi không tới DLQ?
3. Khi `RejectAndDontRequeueRecoverer` chạy, ai publish bản tin đến DLX và điều kiện nào phải đúng?
4. Vì sao `RepublishMessageRecoverer` có thể ACK delivery gốc ngay cả khi error queue không nhận được bản tin mới?
5. `RepublishMessageRecovererWithConfirms` giải quyết rủi ro nào và còn những tình huống duplicate nào?
6. `maxAttempts(3)` có nghĩa là ba lượt retry sau lần đầu hay ba lượt chạy handler tổng cộng?
7. `x-death` do broker tạo có giống `x-exception-message` do Spring republisher thêm không?
8. Tại sao Spring AMQP `AcknowledgeMode.AUTO` không phải RabbitMQ client `autoAck=true`?
9. Một listener bắt đầu transaction ngoài retry interceptor thì vì sao stateful retry có thể phù hợp hơn?
10. Nếu broker dead-letter nhưng DLX không có binding tới queue lỗi, bản tin có chắc được lưu lại không?
11. Thêm `setDefaultRequeueRejected(false)` có tự giới hạn ba lượt xử lý không?
12. Message ID giúp gì trong xử lý redelivery và republish?

**Đáp án gợi ý:** (1) khi retry interceptor đã hết lượt; (2) mặc định có thể log rồi consume message; (3) broker dead-letter sau reject không requeue, cần DLX/binding hợp lệ; (4) recoverer thường không chờ confirm trước khi return; (5) kiểm tra confirm/return, nhưng mất xác nhận vẫn có thể tạo duplicate; (6) ba tổng; (7) khác nguồn và mục đích; (8) Spring AUTO ACK sau khi handler thành công; (9) rollback transaction đúng ranh giới; (10) không; (11) không, chỉ điều khiển requeue khi reject; (12) idempotency và truy vết qua nhiều lần giao.

## 19. Những điểm cần nhớ

- **`MessageRecoverer`** là bước xử lý **sau khi Spring Retry cạn lượt**, không phải một loại retry tự chạy.
- **`RejectAndDontRequeueRecoverer`** yêu cầu container reject/NACK không requeue; **RabbitMQ DLX** xử lý hướng đi của bản tin lỗi nếu topology đã được cấu hình.
- **`RepublishMessageRecoverer`** tự publish bản lỗi đến exchange/routing key mà ứng dụng chọn, có metadata chẩn đoán; khi recoverer return thành công, **delivery gốc được ACK** trong chế độ AUTO.
- **`RepublishMessageRecovererWithConfirms`** giúp kiểm soát xác nhận publish lỗi và phát hiện unroutable returns trong cấu hình phù hợp; vẫn cần idempotency và đối soát.
- Mặc định recovery của Spring Retry có thể log rồi ACK; phải **chọn recoverer tường minh** cho flow quan trọng.
- Kết hợp **retry giới hạn, backoff, phân loại lỗi, publisher confirms, consumer idempotency, DLQ giám sát** để vận hành ổn định.

## Tài liệu tham khảo

- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): recoverer, stateless/stateful retry, dead-letter và republish.
- [Spring AMQP — MessageRecoverer API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/MessageRecoverer.html): chữ ký callback.
- [Spring AMQP — RejectAndDontRequeueRecoverer API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/RejectAndDontRequeueRecoverer.html): hành vi từ chối không requeue.
- [Spring AMQP — RepublishMessageRecoverer API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/RepublishMessageRecoverer.html): constructors, định tuyến, headers và delivery mode.
- [Spring AMQP — RepublishMessageRecovererWithConfirms API](https://docs.spring.io/spring-amqp/docs/3.2.x/api/org/springframework/amqp/rabbit/retry/RepublishMessageRecovererWithConfirms.html): xác nhận publish và return.
- [Spring AMQP — Listener Error Handling](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): exception, error handler và phạm vi can thiệp.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): điều kiện dead-letter, binding và cấu hình broker.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACK/NACK và publisher confirms.
- [Spring Boot 3.5 — AMQP](https://docs.spring.io/spring-boot/3.5/reference/messaging/amqp.html): Spring Boot AMQP auto-configuration và cấu hình kết nối.
