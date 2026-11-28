# RabbitTemplate, AmqpTemplate và cách gửi thông điệp

> **Chương:** Gửi nhận với Spring AMQP  
> **Phạm vi:** RabbitMQ qua giao thức AMQP 0-9-1, ứng dụng Java/Spring Boot.

## 1. Bài toán và mục tiêu học tập

Một dịch vụ bán hàng cần phát sự kiện `order.created` sau khi tạo đơn. Dịch vụ gửi email, lập hóa đơn hoặc cập nhật thống kê có thể xử lý sự kiện vào thời điểm khác mà không giữ luồng HTTP của dịch vụ bán hàng chờ từng công việc hoàn tất. RabbitMQ đóng vai trò message broker; Spring AMQP cung cấp API để ứng dụng Java xuất bản thông điệp đến broker.

Sau bài này, bạn có thể:

- Phân biệt vai trò của `AmqpTemplate`, `RabbitTemplate`, `Message`, `MessageConverter` và `ConnectionFactory`.
- Dùng `convertAndSend(...)` để gửi một giá trị Java và `send(...)` để gửi thông điệp tự tạo.
- Chọn đúng exchange, routing key và binding; giải thích vì sao gọi phương thức gửi thành công vẫn có thể không có consumer nhận được thông điệp.
- Gắn message properties/headers và lựa chọn cách chuyển đổi payload phù hợp.
- Nhận biết khi nào cần publisher confirm, publisher return, retry và idempotency trong hệ thống thực tế.

## 2. Hai API thường gặp

`AmqpTemplate` là **interface** khai báo tập thao tác AMQP cơ bản, gồm `send`, `convertAndSend`, `receive`, `receiveAndConvert` và các biến thể request/reply. `RabbitTemplate` là lớp triển khai cho RabbitMQ, hiện thực `RabbitOperations` (interface mở rộng `AmqpTemplate`) và bổ sung các khả năng đặc thù như publisher confirms/returns, correlation và cấu hình giao tiếp với broker.

| Thành phần | Vai trò | Khi nên dùng |
| --- | --- | --- |
| `AmqpTemplate` | API mức trừu tượng để gửi/nhận thông điệp | Inject vào service chỉ cần `send` hoặc `convertAndSend` |
| `RabbitTemplate` | Triển khai thao tác qua RabbitMQ, quản lý việc mượn channel từ connection factory | Khi cần `CorrelationData`, confirm/return callback hoặc thiết lập riêng của RabbitMQ |
| `Message` | Body dạng `byte[]` kèm `MessageProperties` | Khi cần kiểm soát chính xác byte payload và metadata |
| `MessageConverter` | Biến đối tượng Java thành `Message` và ngược lại | Khi sử dụng `convertAndSend` hoặc `receiveAndConvert` |
| `CachingConnectionFactory` | Quản lý kết nối và cache channel RabbitMQ | Thường để Spring Boot tự cấu hình; tùy chỉnh khi cần |

**Chọn theo nhu cầu:** Nếu chỉ cần phát sự kiện, service có thể phụ thuộc `AmqpTemplate`. Nếu cần theo dõi publisher confirm cho từng sự kiện bằng `CorrelationData`, inject `RabbitTemplate` trực tiếp. Trong ứng dụng Spring Boot có starter RabbitMQ đúng phiên bản, một `RabbitTemplate` thường được auto-configure và dùng được ở cả hai vị trí inject.

Đường đi của một lần gửi:

```mermaid
flowchart LR
    A["Business service"] --> B["AmqpTemplate / RabbitTemplate"]
    B --> C["MessageConverter"]
    C --> D["RabbitMQ exchange"]
    D -->|"binding + routing key"| E["Queue"]
    E --> F["Consumer"]
```

`RabbitTemplate` gửi đến **exchange**; RabbitMQ dùng binding và routing key để quyết định queue đích. Publisher không gửi trực tiếp vào consumer. Riêng exchange mặc định có tên rỗng (`""`) định tuyến theo **tên queue**.

## 3. Chuẩn bị dự án và kết nối RabbitMQ

Bài sử dụng Spring Boot và AMQP 0-9-1. Starter phụ thuộc phiên bản Spring Boot:

| Spring Boot | Dependency để dùng `RabbitTemplate` |
| --- | --- |
| 3.x, 4.0 và 4.1 | `org.springframework.boot:spring-boot-starter-amqp` |
| 4.2 trở lên | `org.springframework.boot:spring-boot-starter-rabbitmq` (AMQP 0-9-1) |

Từ Spring Boot 4.2, `spring-boot-starter-amqp` dành cho AMQP 1.0 tổng quát; bài này sử dụng `RabbitTemplate` của AMQP 0-9-1. Luôn đối chiếu starter với tài liệu đúng phiên bản đang chạy.

Ví dụ Gradle, chọn **một** dependency RabbitMQ tương ứng bảng trên:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rabbitmq' // Spring Boot 4.2+
    // Với Spring Boot 3.x - 4.1, dùng spring-boot-starter-amqp thay dòng trên
}
```

Có thể chạy broker cục bộ để thực hành:

```bash
docker run -d --name rabbitmq-demo \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

Cổng `5672` dành cho client AMQP; `15672` dành cho giao diện quản trị tại `http://localhost:15672`. Tài khoản mặc định `guest/guest` chỉ phù hợp thực hành cục bộ.

Cấu hình `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: ${RABBITMQ_USERNAME:guest}
    password: ${RABBITMQ_PASSWORD:guest}
    virtual-host: /
```

Spring Boot tự tạo connection factory, template và bộ khai báo topology khi có dependency phù hợp. Đối với môi trường triển khai, sử dụng tài khoản riêng, phân quyền vhost và cấu hình TLS theo chính sách hệ thống.

## 4. Khai báo exchange, queue và binding

Ví dụ một sự kiện đơn hàng được định tuyến qua direct exchange. Tạo lớp `OrderMessagingConfig.java`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrderMessagingConfig {
    public static final String EXCHANGE = "orders.events";
    public static final String QUEUE = "orders.created.queue";
    public static final String ROUTING_KEY = "orders.created";

    @Bean
    DirectExchange orderExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue orderQueue() {
        return QueueBuilder.durable(QUEUE).build();
    }

    @Bean
    Binding orderCreatedBinding(Queue orderQueue, DirectExchange orderExchange) {
        return BindingBuilder.bind(orderQueue)
                .to(orderExchange)
                .with(ROUTING_KEY);
    }
}
```

Trong ví dụ trên:

- `orders.events` là exchange loại **direct**; routing key phải khớp chính xác key của binding.
- `orders.created.queue` là queue **durable**, có định nghĩa tồn tại sau khi broker khởi động lại (tùy kiểu queue, cấu hình và trạng thái cluster).
- `orders.created` là routing key, **không phải tên queue**.
- `Binding` nối exchange với queue để broker định tuyến thông điệp đúng chỗ.

Các bean `Queue`, `Exchange`, `Binding` được `RabbitAdmin` của Spring Boot khai báo trên broker khi kết nối được thiết lập, nếu auto-declaration đang bật và tài khoản có quyền. Trong môi trường có hạ tầng quản lý topology riêng, cần thống nhất quyền sở hữu khai báo để tránh xung đột cấu hình.

## 5. Gửi đơn giản với AmqpTemplate

Inject interface vào service để mã nghiệp vụ chỉ phụ thuộc các thao tác gửi cơ bản. Tạo `OrderEventPublisher.java`:

```java
import org.springframework.amqp.core.AmqpTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final AmqpTemplate amqpTemplate;

    public OrderEventPublisher(AmqpTemplate amqpTemplate) {
        this.amqpTemplate = amqpTemplate;
    }

    public void publishCreated(String orderId) {
        String payload = "order-created:" + orderId;

        amqpTemplate.convertAndSend(
                OrderMessagingConfig.EXCHANGE,
                OrderMessagingConfig.ROUTING_KEY,
                payload
        );
    }
}
```

`convertAndSend(exchange, routingKey, payload)` gồm ba bước ở phía publisher:

1. Gọi `MessageConverter` để biến payload Java (`String` ở ví dụ) thành một `Message`.
2. Gửi nội dung và properties của `Message` đến exchange với routing key đã chỉ định.
3. Trả quyền điều khiển cho mã gọi sau thao tác publish ở client; **không chờ consumer xử lý thành công**.

Để nhìn thấy thông điệp được nhận, tạo consumer minh họa:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {
    @RabbitListener(queues = OrderMessagingConfig.QUEUE)
    public void onOrderCreated(String text) {
        System.out.println("Received: " + text);
    }
}
```

Có thể kích hoạt sự kiện một lần khi ứng dụng khởi động:

```java
import org.springframework.boot.CommandLineRunner;
import org.springframework.stereotype.Component;

@Component
public class DemoPublisher implements CommandLineRunner {
    private final OrderEventPublisher publisher;

    public DemoPublisher(OrderEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Override
    public void run(String... args) {
        publisher.publishCreated("ORD-001");
    }
}
```

Khi ứng dụng kết nối thành công đến broker, log của consumer dự kiến có `Received: order-created:ORD-001`. Đây là ví dụ trong **cùng ứng dụng** để kiểm chứng; khi tách publisher và consumer thành hai dịch vụ, cả hai cần cùng hiểu exchange, routing key và định dạng payload.

## 6. Khi nào dùng send(), khi nào dùng convertAndSend()?

| API | Đầu vào | Đặc điểm |
| --- | --- | --- |
| `convertAndSend(exchange, key, object)` | Đối tượng Java | Converter chọn cách mã hóa body và content type |
| `convertAndSend(exchange, key, object, postProcessor)` | Đối tượng + xử lý properties | Cho phép gắn headers/properties sau khi chuyển đổi |
| `send(exchange, key, message)` | `Message` đã có `byte[]` và properties | Kiểm soát toàn bộ payload AMQP |
| `convertAndSend(key, object)` | Routing key + đối tượng | Dùng exchange mặc định đã cấu hình trên template |
| `convertAndSend(object)` | Đối tượng | Dùng cả exchange và routing key mặc định của template |

Ví dụ **gửi qua default exchange** vào queue `orders.created.queue` (queue phải tồn tại):

```java
amqpTemplate.convertAndSend(
        "",                            // exchange mặc định của RabbitMQ
        "orders.created.queue",        // routing key bằng tên queue
        "order-created:ORD-002"
);
```

Không được nhầm `convertAndSend("orders.created", payload)` với việc truyền tên exchange. Ở overload hai tham số, `"orders.created"` được hiểu là **routing key**, exchange vẫn lấy từ template.

### Tự xây dựng Message

Nếu tích hợp với hệ thống khác và cần đặt content type, encoding, message ID theo contract, `send()` sẽ rõ ràng hơn:

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class RawMessageExample {
    private final RabbitTemplate rabbitTemplate;

    public RawMessageExample(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        byte[] body = ("order-created:" + orderId)
                .getBytes(StandardCharsets.UTF_8);

        Message message = MessageBuilder.withBody(body)
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .setContentEncoding(StandardCharsets.UTF_8.name())
                .setMessageId(UUID.randomUUID().toString())
                .setHeader("eventType", "OrderCreated")
                .build();

        rabbitTemplate.send(
                OrderMessagingConfig.EXCHANGE,
                OrderMessagingConfig.ROUTING_KEY,
                message
        );
    }
}
```

`send()` không tự chạy message converter cho payload đã là `Message`. Vì vậy, publisher phải tự bảo đảm encoding và content type khớp với điều consumer mong đợi.

### Bổ sung headers mà vẫn dùng converter

```java
amqpTemplate.convertAndSend(
        OrderMessagingConfig.EXCHANGE,
        OrderMessagingConfig.ROUTING_KEY,
        "order-created:ORD-003",
        message -> {
            message.getMessageProperties().setHeader("source", "order-service");
            message.getMessageProperties().setHeader("schemaVersion", 1);
            message.getMessageProperties().setMessageId("evt-ORD-003");
            return message;
        }
);
```

`MessagePostProcessor` trong overload này được gọi **sau bước chuyển đổi đối tượng** và trước khi publish. Nó thích hợp cho metadata của từng thông điệp; tránh dùng headers như nơi lưu toàn bộ dữ liệu nghiệp vụ.

## 7. Chuyển đổi đối tượng Java thành JSON

Converter mặc định thường là `SimpleMessageConverter`: xử lý trực tiếp `String`, `byte[]` và một số đối tượng `Serializable`. Việc dùng Java native serialization cho event giữa các dịch vụ không phù hợp vì phụ thuộc ngôn ngữ Java, phiên bản class và tạo thêm rủi ro khi giải mã dữ liệu không đáng tin. Với event liên dịch vụ, thường chọn **JSON với schema rõ ràng**.

Ví dụ DTO Java 17+:

```java
public record OrderCreatedEvent(
        String eventId,
        String orderId,
        String occurredAt
) {}
```

Đăng ký converter JSON cho **Spring AMQP 4.x** (thường dùng với Spring Boot 4.x):

```java
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class JsonMessagingConfig {
    @Bean
    MessageConverter jsonMessageConverter() {
        return new JacksonJsonMessageConverter();
    }
}
```

Với **Spring AMQP 3.x** (thường đi cùng Spring Boot 3.x), dùng `Jackson2JsonMessageConverter` thay cho `JacksonJsonMessageConverter`. Từ Spring AMQP 4.x, API Jackson 2 cũ được đánh dấu để loại bỏ, vì vậy nên chọn converter tương ứng phiên bản dự án.

Khi auto-configuration của Spring Boot dùng bean `MessageConverter` này, có thể gửi POJO:

```java
OrderCreatedEvent event = new OrderCreatedEvent(
        "evt-001", "ORD-004", "2026-11-28T06:00:00Z");

amqpTemplate.convertAndSend(
        OrderMessagingConfig.EXCHANGE,
        OrderMessagingConfig.ROUTING_KEY,
        event
);
```

Converter JSON tạo body JSON và thiết lập content type phù hợp. Producer và consumer phải thống nhất schema, kiểu dữ liệu, chính sách tương thích phiên bản và cách dùng type header; không tự động tin tưởng tên class do bên gửi không kiểm soát cung cấp. Nếu chỉ cần gửi một chuỗi JSON sẵn có, cũng có thể dùng `send()` cùng `contentType=application/json`.

## 8. Gửi thành công có nghĩa là gì?

Lời gọi `convertAndSend()` thường trả về `void`. Việc không ném exception **không** bảo đảm message đã vào queue hay đã được consumer xử lý. Cần tách các giai đoạn:

| Giai đoạn | Dấu hiệu/đảm bảo |
| --- | --- |
| Client thực hiện publish | Phương thức gửi không lỗi ngay ở client |
| Broker xác nhận publisher | Publisher **confirm** `ack/nack` xác nhận broker xử lý publish ở mức giao thức |
| Exchange định tuyến tới queue | **Publisher return** cho biết message `mandatory` không định tuyến được |
| Consumer nhận và xử lý | Consumer acknowledgement và nghiệp vụ của consumer; độc lập với publisher confirm |

Ví dụ một `DirectExchange` đã tồn tại nhưng `routingKey` không khớp binding: broker vẫn có thể publisher-confirm `ack` dù không queue nào nhận thông điệp. Vì vậy **confirm và return bổ sung cho nhau**.

### Bật confirms và returns

Thêm cấu hình sau vào `spring.rabbitmq` của `application.yml`:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Bật `mandatory` và `publisher-returns` để nhận callback khi message không được route vào queue. Bật `publisher-confirm-type: correlated` để nhận confirm có thể ghép với một lần publish cụ thể.

Đăng ký callbacks cho template dùng chung:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Component;

@Component
public class PublishCallbacks {
    private static final Logger log =
            LoggerFactory.getLogger(PublishCallbacks.class);

    public PublishCallbacks(RabbitTemplate template) {
        template.setConfirmCallback((correlation, ack, cause) -> {
            String id = correlation == null ? "unknown" : correlation.getId();
            if (ack) {
                log.info("Broker confirmed event={}", id);
            } else {
                log.error("Broker nacked event={} cause={}", id, cause);
            }
        });

        template.setReturnsCallback(returned ->
                log.error(
                        "Unroutable exchange={} key={} reason={}",
                        returned.getExchange(),
                        returned.getRoutingKey(),
                        returned.getReplyText()
                )
        );
    }
}
```

Để liên hệ confirm với sự kiện thực tế, dùng overload của **`RabbitTemplate`** có `CorrelationData`:

```java
import org.springframework.amqp.rabbit.connection.CorrelationData;

String eventId = "evt-005";
rabbitTemplate.convertAndSend(
        OrderMessagingConfig.EXCHANGE,
        OrderMessagingConfig.ROUTING_KEY,
        "order-created:ORD-005",
        new CorrelationData(eventId)
);
```

Callback được gọi bất đồng bộ, nên không suy ra `ack` ngay sau lệnh gửi. Mỗi `RabbitTemplate` chỉ có một `ConfirmCallback` và một `ReturnsCallback`; tập trung cấu hình callback tại một nơi để tránh ghi đè hành vi của thành phần khác. Nếu cần theo dõi riêng từng thông điệp bằng `CompletableFuture`, sử dụng `CorrelationData.getFuture()` theo API của phiên bản Spring AMQP tương ứng.

**Giới hạn của confirm:** Broker `ack` không có nghĩa consumer đã xử lý nghiệp vụ hoặc dữ liệu đã được ghi vào hệ thống đích. Đối với yêu cầu không mất sự kiện, cần phối hợp queue bền vững, message persistent, publisher confirms, xử lý lỗi và cơ chế ghi dữ liệu nghiệp vụ phù hợp.

## 9. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `AmqpConnectException`, `Connection refused` | Broker chưa chạy, sai host/port | Kiểm tra kết nối tới `5672`, host, port và container |
| `ACCESS_REFUSED` | Sai credentials hoặc quyền vhost | Kiểm tra user, password, vhost, quyền configure/write |
| Channel bị đóng khi publish | Exchange không tồn tại hoặc tham số topology không hợp lệ | Kiểm tra exchange, tên, loại và log broker |
| Publish không lỗi nhưng queue trống | Sai routing key/binding; message bị unroutable | Bật mandatory returns; so sánh exchange, key, binding |
| Consumer nhận `byte[]` thay vì DTO | Content type/converter hoặc schema không khớp | Kiểm tra converter ở cả hai bên, header `contentType` |
| Nhận event trùng lặp | Publisher retry sau timeout/đứt kết nối hoặc consumer được redeliver | Thiết kế consumer idempotent theo event ID |

**Retry:** Spring Boot có thể bật retry thao tác gửi tạm thời bằng `spring.rabbitmq.template.retry.enabled=true`. Tuy nhiên, khi kết nối đứt sau lúc broker nhận message nhưng trước khi publisher biết kết quả, retry có thể phát lại cùng một sự kiện. Hãy dùng `eventId` ổn định và xử lý idempotency tại consumer; không coi việc gọi `convertAndSend()` một lần là cam kết exactly-once.

**Điểm giao dịch:** Nếu nghiệp vụ vừa commit database vừa publish RabbitMQ, hai hành động không tự động là một transaction chung. Với yêu cầu nhất quán cao, tìm hiểu transactional outbox: ghi business data và outbox event trong một DB transaction, sau đó một publisher chuyển event ra RabbitMQ và xử lý confirm/retry.

**Hiệu năng:** Thường dùng một `RabbitTemplate` do Spring quản lý, tận dụng channel cache; không tự tạo connection hoặc template mới cho từng thông điệp. Không dùng `receiveAndConvert()` để polling liên tục trong khi một `@RabbitListener` phù hợp hơn với xử lý nhận bất đồng bộ.

## 10. Bài thực hành có tiêu chí kiểm chứng

1. Chạy RabbitMQ và ứng dụng chứa `OrderMessagingConfig`, `OrderEventPublisher`, `OrderEventListener`, `DemoPublisher`. Kiểm tra log nhận được `order-created:ORD-001` và exchange/queue/binding trong Management UI.
2. Đổi routing key của lần publish thành `orders.unknown`, giữ exchange đúng, bật `mandatory` và publisher returns. Xác minh callback báo `NO_ROUTE`; đối chiếu queue không tăng message.
3. Khôi phục routing key, bật correlated publisher confirms, truyền `CorrelationData("evt-005")`. Xác minh callback hiển thị đúng correlation ID khi broker xác nhận.
4. Thay payload `String` bằng `OrderCreatedEvent`; cấu hình JSON converter phù hợp phiên bản. Kiểm tra body, content type và dữ liệu nhận được.
5. Thử gửi một event với cùng `eventId` hai lần. Thảo luận vì sao consumer cần chặn xử lý trùng thay vì giả định message chỉ đến một lần.

**Câu hỏi tự kiểm tra:**

- `AmqpTemplate` khác `RabbitTemplate` ở mức API và khả năng cấu hình thế nào?
- Hai tham số của `convertAndSend(String, Object)` đại diện điều gì?
- Vì sao broker publisher-confirm `ack` vẫn có thể đi cùng publisher return?
- Khi nào chọn `send(Message)` thay vì `convertAndSend(Object)`?
- Thiết kế gì giúp tránh xử lý lặp khi retry sau trạng thái confirm không rõ ràng?

## Tài liệu tham khảo

- [Spring AMQP — AmqpTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html)
- [Spring AMQP — Sending Messages](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html)
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot 4.2 Release Notes — AMQP 0.9 Support Moved](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)
