# Thông điệp không chuyển đổi được và xử lý trước khi vào listener trong Spring AMQP

Giả sử `billing-service` nhận sự kiện `orders.created` qua RabbitMQ và triển khai:

```java
@RabbitListener(queues = "billing.orders.inbox")
public void onOrderCreated(OrderCreatedEvent event) {
    // Xử lý nghiệp vụ
}
```

Một producer khác gửi body `{"orderId": ` (JSON chưa hoàn chỉnh) với `contentType=application/json`. Message đã vào queue và đã được RabbitMQ giao tới consumer, nhưng Spring không thể tạo đối tượng `OrderCreatedEvent`. **Method `onOrderCreated` chưa chạy**, nên đặt `try/catch` bên trong method không giúp bắt lỗi này.

Bài học thuộc chương **Gửi nhận với Spring AMQP**, tập trung vào đường đi của message trước `@RabbitListener`, cách phân loại lỗi chuyển đổi, cách `ConditionalRejectingErrorHandler` quyết định reject, và cách cấu hình **dead-letter queue (DLQ)** để cách ly dữ liệu hỏng. Ví dụ dùng Spring Boot và AMQP 0-9-1; Spring AMQP 4.x sử dụng Jackson 3, trong khi các dự án Spring AMQP 3.x có thể vẫn sử dụng Jackson 2.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả các giai đoạn từ AMQP delivery đến Java method `@RabbitListener`.
- Phân biệt lỗi JSON/`MessageConverter`, lỗi ánh xạ tham số, validation và lỗi nghiệp vụ xảy ra **sau khi** listener bắt đầu chạy.
- Giải thích vì sao một số message bị đánh dấu **fatal** và reject mà không requeue.
- Phân biệt `ErrorHandler` của listener container với `RabbitListenerErrorHandler` gắn vào `@RabbitListener`.
- Cấu hình JSON converter, xử lý lỗi và DLX/DLQ với ví dụ Spring Boot có thể thực hành.
- Hiểu tác động của `defaultRequeueRejected`, `AmqpRejectAndDontRequeueException`, `x-death` và acknowledge mode.
- Chẩn đoán message lỗi qua log, metadata và Management UI mà không làm mất dữ liệu nhạy cảm.

## 2. Đường đi của một message trước khi vào listener

RabbitMQ chỉ lưu và vận chuyển body dưới dạng bytes cùng properties/headers; nó không chuyển JSON sang Java DTO. Việc chuyển đổi xảy ra **trong Spring AMQP ở phía consumer**.

```mermaid
flowchart TD
    R["RabbitMQ queue<br/>AMQP body + properties"] --> C["Listener container<br/>nhận delivery"]
    C --> MC{"AMQP MessageConverter<br/>body + contentType + type info"}
    MC -->|"Lỗi JSON / encoding / class mapping"| E["Exception trước listener<br/>error handling"]
    MC -->|"Chuyển đổi bước 1 thành công"| ARG{"Method argument conversion<br/>đến tham số @RabbitListener"}
    ARG -->|"Lỗi kiểu / validation"| E
    ARG -->|"Thành công"| M["@RabbitListener method<br/>thực thi nghiệp vụ"]
    M -->|"Thành công"| ACK["Ack theo container"]
    M -->|"Ném exception"| E
    E --> H{"Fatal? Chính sách requeue?"}
    H -->|"Reject, requeue=false"| DLX["DLX/DLQ nếu có cấu hình"]
    H -->|"Requeue=true"| R
```

Sơ đồ biểu diễn luồng logic; thứ tự cụ thể của adapter, message converter, method argument converter và error handler còn phụ thuộc phiên bản/cấu hình Spring AMQP. Điều nhất quán là **một lỗi xảy ra trước khi phương thức người dùng được gọi thì không thể bắt bằng `try/catch` nằm trong phương thức đó**.

Spring AMQP phân biệt hai giai đoạn chuyển đổi trong listener gắn annotation:

1. **AMQP message conversion:** `org.springframework.amqp.support.converter.MessageConverter` đọc `org.springframework.amqp.core.Message` (body bytes + `MessageProperties`), tạo payload/đối tượng Java.
2. **Method argument conversion:** hạ tầng Spring Messaging ánh xạ payload vào tham số của phương thức, ví dụ `OrderCreatedEvent`, và có thể thực hiện validation nếu đã cấu hình.

Điều này giải thích vì sao một payload có thể parse thành công nhưng vẫn lỗi khi Spring cố gọi một method có tham số không phù hợp.

## 3. Những lỗi xuất hiện ở từng giai đoạn

| Tình huống | Giai đoạn thường bị lỗi | Listener đã chạy? | Cách xử lý |
| --- | --- | :---: | --- |
| Body `{"orderId":` không phải JSON hợp lệ | Jackson JSON converter | Chưa | Xem là dữ liệu hỏng; cách ly, sửa producer/schema |
| Khai báo `contentEncoding` không hợp lệ | AMQP converter/giải mã | Chưa | Sửa metadata/encoding |
| Body JSON có trường số nhưng khai báo object/kiểu Java không tương thích | Jackson deserialize | Chưa | Kiểm tra contract, Jackson mapping |
| `contentType=text/plain` nhưng listener yêu cầu DTO | Có thể converter trả `byte[]`; sau đó lỗi method argument | Chưa | Đồng bộ content type và converter |
| `@RabbitListener` yêu cầu tham số không ánh xạ được | Spring Messaging method argument conversion | Chưa | Sửa signature hoặc converter |
| `@Valid` thất bại và validation đã được cấu hình | Validation trước invocation | Chưa | Phân loại là lỗi contract nếu dữ liệu không hợp lệ |
| JSON hợp lệ, DTO tạo được nhưng `schemaVersion=99` không hỗ trợ | Thường trong validation/logic ứng dụng | Tùy cách triển khai | Reject không requeue theo chính sách |
| JSON hợp lệ; method đang chạy nhưng database lỗi tạm thời | Logic nghiệp vụ | **Rồi** | Retry hữu hạn/backoff, tránh gửi lại vô hạn |

**Phân biệt quan trọng:** JSON không hợp lệ thường gây lỗi parse ngay; còn **sai `contentType` không nhất thiết làm JSON converter ném exception**. Tùy version và cấu hình, converter có thể trả raw `byte[]` để bước ánh xạ tham số xử lý. Vì vậy phải theo dõi exception chain, đừng kết luận mọi trường hợp đều là `MessageConversionException` từ Jackson.

Thêm một tình huống khác: `{"orderId":null}` vẫn là JSON hợp lệ và có thể deserialize thành DTO có trường rỗng. Converter **không tự đảm bảo** contract nghiệp vụ được thỏa mãn. Validation phải được thiết kế riêng.

## 4. `MessageConverter`, `contentType` và kiểu DTO

`SimpleMessageConverter` mặc định xử lý `String`, `byte[]` và một số dữ liệu Java Serializable. Để nhận JSON thành DTO, cấu hình Jackson JSON converter.

### Spring AMQP 4.x

```java
import org.springframework.amqp.support.converter.JacksonJsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class JsonMessageConfig {
    @Bean
    MessageConverter jsonMessageConverter() {
        return new JacksonJsonMessageConverter();
    }
}
```

`JacksonJsonMessageConverter` dùng Jackson 3 trong Spring AMQP 4.x. **Nếu dự án dùng Spring AMQP 3.x**, thay bằng `Jackson2JsonMessageConverter` (Jackson 2):

```java
import org.springframework.amqp.support.converter.Jackson2JsonMessageConverter;
import org.springframework.amqp.support.converter.MessageConverter;
import org.springframework.context.annotation.Bean;

@Bean
MessageConverter jsonMessageConverter() {
    return new Jackson2JsonMessageConverter();
}
```

Hai đoạn trên là **hai phương án theo phiên bản**, không đăng ký cả hai bean trong cùng ứng dụng. Khi dùng `spring-boot-starter-amqp` và Spring Boot auto-configuration thông thường, Spring có thể gắn bean `MessageConverter` phù hợp vào `RabbitTemplate` và listener factory mặc định. Nếu tạo factory riêng, phải tự gắn converter vào factory đó.

### Metadata trên message

Message gửi bởi producer Java hoặc producer ngôn ngữ khác nên có body và properties nhất quán:

```text
exchange: orders.events
routingKey: orders.created
contentType: application/json
contentEncoding: UTF-8 (nếu thiết lập thuộc tính này)
messageId: 3c770cb5-7e58-4247-a09b-82b88ec38f25
body: {"eventId":"3c770cb5-7e58-4247-a09b-82b88ec38f25",
       "eventType":"orders.created","schemaVersion":1,
       "orderId":"ORD-1001"}
```

Trong Spring AMQP, converter Jackson có thể suy ra Java class từ tham số **concrete** của `@RabbitListener` ở cấp method, ngay cả khi producer không cung cấp header `__TypeId__`. Khi class là interface, abstract type, hoặc dùng multi-method listener, cần xem quy tắc type mapping/headers tương ứng.

Không coi header `__TypeId__` chứa tên đầy đủ Java class là hợp đồng dữ liệu liên dịch vụ. Nếu để dữ liệu không đáng tin cậy quyết định class được deserialize, phải giới hạn trusted packages hoặc dùng alias mapping cụ thể; không mở quyền cho tất cả class một cách tùy tiện.

## 5. Vì sao `try/catch` bên trong listener không bắt được?

Ví dụ:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingListener {
    @RabbitListener(queues = "billing.orders.inbox")
    public void handle(OrderCreatedEvent event) {
        try {
            // Chỉ vào đây khi Spring tạo được OrderCreatedEvent
            // và chuyển đổi/ánh xạ tham số thành công.
            createBillingRecord(event);
        } catch (RuntimeException failure) {
            // Không bắt được malformed JSON từ trước khi invoke.
            throw failure;
        }
    }

    private void createBillingRecord(OrderCreatedEvent event) {
        System.out.println("Order: " + event.orderId());
    }
}
```

```java
public record OrderCreatedEvent(
        String eventId,
        String eventType,
        int schemaVersion,
        String orderId) {
}
```

Nếu Jackson không parse được body, Spring không thể tạo `event`, nên method `handle(...)` không được gọi. Lỗi sẽ đi theo chuỗi exception của listener adapter/container và tới error handling. Do đó **quan sát log ở tầng container** là cần thiết để phân biệt lỗi pre-listener với lỗi do chính method ném ra.

## 6. `ConditionalRejectingErrorHandler` mặc định xử lý ra sao?

Trong Spring AMQP, error handler mặc định cho listener container là **`ConditionalRejectingErrorHandler`**. Nó dùng `FatalExceptionStrategy` để phát hiện một số lỗi không thể tự hết nếu broker giao lại **cùng một message**.

Các lỗi thuộc nhóm fatal được hỗ trợ mặc định bao gồm:

| Loại lỗi | Ý nghĩa |
| --- | --- |
| `org.springframework.amqp.support.converter.MessageConversionException` | Chuyển AMQP body/properties thành đối tượng thất bại |
| `org.springframework.messaging.converter.MessageConversionException` | Chuyển đổi ở tầng Spring Messaging thất bại |
| `org.springframework.messaging.handler.annotation.support.MethodArgumentNotValidException` | Validation tham số method không thành công |
| `org.springframework.messaging.handler.annotation.support.MethodArgumentTypeMismatchException` | Payload không khớp kiểu tham số method |
| `NoSuchMethodException`, `ClassCastException` trong exception chain liên quan | Không chọn được handler/kiểu xử lý thích hợp |

Nếu xác định exception là **fatal**, handler thường bọc/làm phát sinh `AmqpRejectAndDontRequeueException`. Listener container sau đó từ chối message với ý nghĩa **`requeue=false`**. Khi queue có cấu hình DLX hợp lệ, RabbitMQ có thể chuyển message sang DLQ; nếu không có, message có thể bị loại bỏ.

Đây là lựa chọn hợp lý cho dữ liệu cố định bị hỏng: giao lại cùng bytes không thể làm một JSON sai cú pháp trở nên hợp lệ.

### `defaultRequeueRejected` không ghi đè mọi quyết định

Thông thường, thuộc tính `defaultRequeueRejected` của listener container là `true`, nghĩa là lỗi handler thông thường có thể khiến message được requeue. Nhưng **fatal conversion** được `ConditionalRejectingErrorHandler` nhận diện và chuyển thành `AmqpRejectAndDontRequeueException`, nên vẫn bị reject **không requeue**.

| Trường hợp | Chính sách thông dụng | Hệ quả |
| --- | --- | --- |
| Converter lỗi fatal | `ConditionalRejectingErrorHandler` → không requeue | Dead-letter hoặc discard tùy cấu hình broker |
| Nghiệp vụ ném exception thông thường | `defaultRequeueRejected=true` | Có thể requeue liên tục nếu không có retry limit |
| Nghiệp vụ ném `AmqpRejectAndDontRequeueException` | Không requeue | Dead-letter hoặc discard |
| Nghiệp vụ ném `ImmediateRequeueAmqpException` | Buộc requeue | Dùng cẩn trọng, tránh retry không giới hạn |
| `defaultRequeueRejected=false` | Lỗi thông thường cũng không requeue | Chỉ phù hợp khi đã có DLQ/chính sách xử lý |

Không nên tắt `ConditionalRejectingErrorHandler` rồi tin rằng việc đặt `defaultRequeueRejected=true` sẽ xử lý tốt mọi lỗi: một message độc hại hoặc sai schema có thể khiến consumer đọc lặp vô hạn.

### AcknowledgeMode.MANUAL

Ở chế độ manual ack, lỗi conversion có thể xảy ra trước khi method có cơ hội gọi `basicAck` hoặc `basicNack`. Với các phiên bản Spring AMQP hiện đại, `ConditionalRejectingErrorHandler` có hành vi **reject fatal message ngay cả ở MANUAL mode** (thuộc tính `rejectManual` mặc định là `true`). Nếu tùy biến `rejectManual=false`, phải tự thiết kế đường giải phóng delivery tránh message nằm ở trạng thái unacked.

Với `spring.rabbitmq.listener.simple.acknowledge-mode: auto` trong Spring Boot, `AUTO` nghĩa là **container ack sau khi method thành công**; khác với `autoAck=true` của raw RabbitMQ Java Client.

### Thận trọng với header `x-death`

Message từng đi qua DLX/DLQ có thể có `x-death` do broker thêm vào. Với một message fatal đã có `x-death`, `ConditionalRejectingErrorHandler` mặc định có hành vi **discard** để ngăn vòng lặp dead-letter/retry không hồi kết; cấu hình `discardFatalsWithXDeath` có thể thay đổi hành vi đó.

Hệ quả vận hành: đừng xây quy trình chỉ dựa vào việc message malformed sẽ mãi quay lại queue qua TTL/DLX. Dữ liệu không sửa sẽ tiếp tục lỗi; với trường hợp fatal và `x-death`, ứng dụng có thể discard trong lần xử lý tiếp theo. Thiết kế **quarantine queue** và quy trình replay sau khi đã sửa nguyên nhân.

## 7. Hai cấp error handler: container và `@RabbitListener`

Spring AMQP có các điểm mở rộng gần tên nhau nhưng khác phạm vi:

| Thành phần | Gắn ở đâu? | Xử lý gì? | Chú ý |
| --- | --- | --- | --- |
| `org.springframework.util.ErrorHandler` (thực thi bằng `ConditionalRejectingErrorHandler`) | `SimpleRabbitListenerContainerFactory` / listener container | Exception từ quá trình nhận, chuyển đổi, gọi listener; quyết định fatal/reject | Ảnh hưởng quyết định requeue/ack cuối cùng |
| `RabbitListenerErrorHandler` | Bean được tham chiếu bằng `@RabbitListener(errorHandler="...")` | Lỗi trong adapter của listener, có raw AMQP message và exception | Có thể trả reply/throw; không thay mọi lỗi container/broker |
| `try/catch` trong method | Trong Java method listener | Lỗi xảy ra **sau khi** method bắt đầu | Không thấy lỗi chuyển đổi trước invocation |
| Retry advice/interceptor | Listener container/advice chain | Retry trong ứng dụng với backoff và recovery policy | Phải giới hạn, phân biệt lỗi có thể retry |

### 7.1. `RabbitListenerErrorHandler` nhận raw message khi conversion lỗi

Trong Spring AMQP hiện đại, `@RabbitListener(errorHandler="...")` có thể nhận cả lỗi message conversion; khi lỗi xảy ra trước khi tạo `org.springframework.messaging.Message<?>`, tham số `message` của handler **có thể bằng `null`**, còn `amqpMessage` vẫn cho phép xem metadata của delivery.

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.listener.api.RabbitListenerErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerErrorConfig {
    @Bean("conversionAuditHandler")
    RabbitListenerErrorHandler conversionAuditHandler() {
        return (amqpMessage, convertedMessage, exception) -> {
            var props = amqpMessage.getMessageProperties();
            System.err.printf(
                    "Rejected message: id=%s, contentType=%s, exception=%s%n",
                    props.getMessageId(),
                    props.getContentType(),
                    exception.getClass().getSimpleName());

            // Ném lỗi để container thực hiện reject/no-requeue.
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid event payload or listener conversion", exception);
        };
    }
}
```

Áp dụng bean này vào method:

```java
@RabbitListener(
        queues = "billing.orders.inbox",
        errorHandler = "conversionAuditHandler")
public void onOrderCreated(OrderCreatedEvent event) {
    // Chỉ chạy sau khi conversion hoàn thành.
    createBillingRecord(event);
}
```

Đoạn code chủ đích **không đọc hay in raw body**: payload có thể chứa thông tin nhạy cảm hoặc quá lớn. Trong production, ghi thêm event ID, queue name, correlation ID, trace ID, fingerprint của payload, loại lỗi và thời điểm, theo chính sách log an toàn.

Lưu ý việc handler trên **reject mọi exception đi qua nó**. Khi áp dụng vào thực tế, hãy phân loại: lỗi database tạm thời có thể cần retry có giới hạn, còn JSON sai syntax nên cách ly. Không dùng cấu hình này nguyên xi cho listener đang xử lý sự cố tạm thời nếu muốn retry.

**Giới hạn:** `RabbitListenerErrorHandler` xử lý lỗi đi qua listener adapter; nó không phải callback cho lỗi TCP/AMQP channel, sự cố broker, lỗi cấu hình topology hoặc mọi lỗi trước adapter. Những tình huống đó vẫn được xử lý ở container, connection factory và hệ thống vận hành.

### 7.2. Tùy biến quy tắc fatal ở cấp container

Nếu cần đánh dấu một exception nghiệp vụ **vĩnh viễn** là fatal, Spring AMQP cho phép triển khai `FatalExceptionStrategy` hoặc mở rộng `ConditionalRejectingErrorHandler.DefaultExceptionStrategy`:

```java
import org.springframework.amqp.rabbit.listener.ConditionalRejectingErrorHandler;

class BusinessFatalStrategy
        extends ConditionalRejectingErrorHandler.DefaultExceptionStrategy {

    @Override
    protected boolean isUserCauseFatal(Throwable cause) {
        return cause instanceof UnsupportedSchemaVersionException;
    }
}

// Bổ sung vào SimpleRabbitListenerContainerFactory do ứng dụng tạo:
factory.setErrorHandler(
        new ConditionalRejectingErrorHandler(new BusinessFatalStrategy()));
```

Trong ví dụ, `UnsupportedSchemaVersionException` là exception ứng dụng tự định nghĩa; `factory` là `SimpleRabbitListenerContainerFactory` đã được tạo, gắn connection factory và converter. Hãy kiểm tra chính sách lỗi đang có trước khi thay thế error handler mặc định, đặc biệt khi dùng custom listener container factory. Trong Spring Boot, tự tạo factory khác có thể cần đồng bộ thêm cấu hình từ `SimpleRabbitListenerContainerFactoryConfigurer`.

Không định nghĩa tất cả `RuntimeException` là fatal: timeout database và lỗi mạng tạm thời thường cần retry khác với sai schema không thể tự sửa.

## 8. Tạo queue cách ly để không mất dấu message hỏng

Mục tiêu là khi converter thất bại, message được **reject không requeue**, broker dead-letter sang queue riêng để điều tra. Dùng:

- Exchange đầu vào `orders.events` kiểu `topic`.
- Queue chính `billing.orders.inbox`, bind với `orders.created`.
- Dead-letter exchange `billing.invalid.dlx`.
- Queue cách ly `billing.orders.invalid`, bind với routing key `invalid`.

```mermaid
flowchart LR
    P["Producer"] -->|"orders.created"| X{{"orders.events<br/>topic"}}
    X --> Q["billing.orders.inbox<br/>main queue"]
    Q -->|"convert lỗi"| REJ["Reject<br/>requeue=false"]
    REJ -->|"dead-letter"| D{{"billing.invalid.dlx<br/>direct"}}
    D -->|"invalid"| DLQ["billing.orders.invalid<br/>quarantine"]
    Q -->|"convert OK"| L["@RabbitListener"]
```

### Topology minh họa với Spring AMQP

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
public class BillingQueueTopology {
    @Bean
    TopicExchange ordersEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    DirectExchange billingInvalidDlx() {
        return new DirectExchange("billing.invalid.dlx", true, false);
    }

    @Bean
    Queue billingInbox() {
        return QueueBuilder.durable("billing.orders.inbox")
                .deadLetterExchange("billing.invalid.dlx")
                .deadLetterRoutingKey("invalid")
                .build();
    }

    @Bean
    Queue billingInvalidQueue() {
        return QueueBuilder.durable("billing.orders.invalid").build();
    }

    @Bean
    Binding inboxBinding(Queue billingInbox, TopicExchange ordersEvents) {
        return BindingBuilder.bind(billingInbox)
                .to(ordersEvents).with("orders.created");
    }

    @Bean
    Binding invalidBinding(
            Queue billingInvalidQueue, DirectExchange billingInvalidDlx) {
        return BindingBuilder.bind(billingInvalidQueue)
                .to(billingInvalidDlx).with("invalid");
    }
}
```

Đây là ví dụ cho **vhost thực hành mới**. Lệnh `deadLetterExchange(...)` và `deadLetterRoutingKey(...)` ghi cứng các `x-arguments` vào định nghĩa queue. Với production, **RabbitMQ khuyến nghị khai báo DLX bằng policy** để có thể đổi cấu hình khi vận hành mà không phải xóa/tạo lại queue. Nếu queue `billing.orders.inbox` đã tồn tại với arguments khác, khai báo lại có thể lỗi `406 PRECONDITION_FAILED`.

Đừng nhầm hai điều:

1. `AmqpRejectAndDontRequeueException` chỉ giúp container **yêu cầu broker không requeue**.
2. **Broker mới là bên quyết định dead-letter**. Nếu thiếu DLX, binding sai, sai quyền hoặc đích không có queue, message có thể không được lưu như mong đợi.

**Quarantine queue** nên có quyền đọc/ghi hạn chế, retention và quy trình xử lý thủ công hoặc tự động có kiểm soát. Không cho consumer chính lặp lại message hỏng mãi mà không có người quan sát.

## 9. Thử gửi message JSON hỏng mà không qua converter

Khi muốn kiểm tra lỗi trước listener, phải gửi **raw bytes** trực tiếp, vì `RabbitTemplate.convertAndSend(...)` với DTO hợp lệ thường tạo JSON hợp lệ. `RabbitTemplate.send(...)` cho phép gửi `Message` với body cố ý sai.

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class InvalidMessagePublisher {
    private final RabbitTemplate template;

    public InvalidMessagePublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishMalformedJson() {
        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding(StandardCharsets.UTF_8.name());
        props.setMessageId(UUID.randomUUID().toString());

        byte[] badBody = "{\"orderId\": ".getBytes(StandardCharsets.UTF_8);
        template.send(
                "orders.events",
                "orders.created",
                new Message(badBody, props));
    }
}
```

Khi `@RabbitListener` yêu cầu `OrderCreatedEvent` và factory có Jackson converter, body trên thường dẫn tới lỗi parse. Với `ConditionalRejectingErrorHandler` mặc định, message được nhận diện là fatal và reject không requeue. Nếu topology/DLX của phần 8 đã được khai báo thành công, message sẽ được chuyển tới `billing.orders.invalid`.

Thao tác gửi trong ví dụ là phương thức gọi từ một component Java; để chạy, tạo `InvalidMessagePublisher` như Spring bean hoặc gọi từ một runner/controller trong **môi trường test**. Không gửi payload hỏng vào hàng đợi production đang phục vụ nghiệp vụ thật.

### Gửi message sai content type để thấy một nhánh khác

Nếu gửi body JSON hợp lệ nhưng đặt `contentType=text/plain`, JSON converter có thể **không xử lý body như JSON** mà trả `byte[]`, sau đó Spring không chuyển được bytes thành DTO method. Hoặc hành vi khác tùy converter/version/config. Đây vẫn có thể là lỗi **trước listener**, nhưng không nhất thiết là Jackson parse exception.

Vì vậy khi chẩn đoán, ghi lại cả `contentType`, `contentEncoding`, class exception và cause chain, thay vì chỉ log "Invalid JSON".

## 10. Khi nào dùng retry, khi nào reject?

Không nên dùng một chính sách retry cho mọi exception.

| Lỗi | Có khả năng tự hết khi giao lại *cùng bytes*? | Phương án ưu tiên |
| --- | :---: | --- |
| JSON sai cú pháp | Không | Reject không requeue, DLQ, sửa producer |
| Charset/`contentType` sai so với contract | Thường không | Quarantine và sửa metadata/producer |
| Type header trỏ tới Java class không tin cậy/không có | Không nếu consumer cấu hình không đổi | Giới hạn type mapping, sửa contract |
| Schema version không hỗ trợ | Không nếu service chưa được nâng cấp | DLQ/đường xử lý version riêng |
| Thiếu trường bắt buộc | Không | Validation + reject/DLQ |
| Database mất kết nối | Có thể | Retry có giới hạn, backoff, rồi DLQ/alert |
| Downstream HTTP 503 | Có thể | Retry có giới hạn, circuit breaker nếu thích hợp |
| Message đã xử lý nhưng ack thất bại khi đứt mạng | Có thể bị gửi lại | Xử lý idempotent theo `eventId` |

Với lỗi tạm thời, chọn **retry hữu hạn** ở consumer hoặc retry queue có delay phù hợp; sau giới hạn đưa sang DLQ hoặc cảnh báo. Với lỗi dữ liệu không thể chuyển đổi, đừng dùng TTL/DLX đưa ngay về chính queue cũ nhiều lần.

### Một cấu hình Spring Boot cần hiểu rõ

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: true
        retry:
          enabled: false
```

Ví dụ trên giữ hành vi requeue mặc định cho lỗi handler thông thường và **không bật retry advice**. Dù `default-requeue-rejected: true`, `ConditionalRejectingErrorHandler` vẫn có thể reject fatal conversion với `requeue=false`. Nếu bật retry advice, phải xác định ngoại lệ nào nên retry và cách xử lý sau khi hết lần; Spring Retry có thể lặp gọi xử lý ngay cả trước khi method listener thực thi.

**Không nên chỉ đặt `default-requeue-rejected: false` rồi xem như đã có DLQ.** Khi chưa cấu hình DLX, message thất bại có thể bị loại bỏ. Hãy thiết lập và kiểm tra đường dead-letter trước.

## 11. Quan sát để phân biệt lỗi trước listener và lỗi nghiệp vụ

Cần theo dõi ít nhất bốn nhóm thông tin:

| Nhóm | Ví dụ chỉ số/log | Ý nghĩa |
| --- | --- | --- |
| Tính hợp lệ của message | `message_conversion_failed_total`, content type, schema version | Sự cố hợp đồng giữa producer và consumer |
| Hoạt động listener | `listener_invoked_total`, `listener_failed_total` | Nếu conversion lỗi thì số lần method được gọi có thể không tăng |
| Xử lý của broker | `messages_ready` tại DLQ, reject/dead-letter events | Message đã được giữ ở đâu |
| Độ ổn định hạ tầng | Channel/connection shutdown, redeliveries, consumer count | Phân biệt lỗi dữ liệu với lỗi broker/network |

Một số công cụ giám sát không cung cấp sẵn tất cả metric trên; các tên có hậu tố `_total` trong bảng chỉ là **gợi ý metric ứng dụng tự định nghĩa**, không phải lời khẳng định RabbitMQ/Spring mặc định xuất đúng tên đó.

Gợi ý log an toàn:

```text
level=WARN
queue=billing.orders.inbox
messageId=3c770cb5-7e58-4247-a09b-82b88ec38f25
contentType=application/json
schemaVersion=1
stage=amqp-conversion
exception=MessageConversionException
action=reject-no-requeue
```

Đừng log toàn bộ raw payload theo mặc định. Một message hỏng có thể chứa dữ liệu nhạy cảm, payload cực lớn hoặc ký tự điều khiển nhằm phá cấu trúc log. Khi phải lưu raw body phục vụ điều tra, dùng quarantine có kiểm soát truy cập và thời gian lưu phù hợp.

### Những câu hỏi khi có sự cố

1. RabbitMQ có thực sự route message đến đúng queue/vhost không?
2. Body có phải UTF-8 JSON theo contract đã công bố không? `contentType` có đúng không?
3. Converter mà listener container đang dùng là `SimpleMessageConverter` hay Jackson converter?
4. Exception bắt đầu từ Jackson, từ Spring Messaging argument converter hay từ Java method?
5. `ConditionalRejectingErrorHandler` có đánh dấu fatal không? Message bị reject, requeue hay đi DLQ?
6. DLX, binding, quyền và queue đích có đủ để giữ message không?
7. Nếu message từng đi qua DLX (`x-death`), handler có đang discard fatal để tránh vòng lặp không?

## 12. Bài thực hành: kiểm chứng lỗi xảy ra trước khi listener chạy

**Chuẩn bị:** RabbitMQ test, Spring Boot có `spring-boot-starter-amqp`, bean converter ở phần 4, topology/DLQ phần 8, và một listener nhận `OrderCreatedEvent` như phần 5. Nếu dùng Spring AMQP 3.x, dùng `Jackson2JsonMessageConverter`; Spring AMQP 4.x dùng `JacksonJsonMessageConverter`.

### Thí nghiệm A — JSON hợp lệ

1. Publish raw JSON hợp lệ:

   ```json
   {
     "eventId": "evt-1001",
     "eventType": "orders.created",
     "schemaVersion": 1,
     "orderId": "ORD-1001"
   }
   ```

2. Đặt `contentType=application/json`, gửi tới `orders.events` với routing key `orders.created`.
3. Xác nhận `BillingListener.handle(...)` chạy một lần cho delivery đó; trong consumer thực tế vẫn phải chuẩn bị xử lý redelivery.

### Thí nghiệm B — JSON sai syntax

1. Dùng `InvalidMessagePublisher.publishMalformedJson()` gửi body `{"orderId": `.
2. Đặt điểm dừng/log tại đầu method `BillingListener.handle`; xác nhận method **không được gọi** vì converter thất bại.
3. Quan sát exception chain và `ConditionalRejectingErrorHandler`.
4. Kiểm tra message được dead-letter tới `billing.orders.invalid` nếu DLX đã được cấu hình đúng; xác nhận broker gắn metadata về lý do `rejected`.
5. Kiểm tra `messageId` và các metadata từ raw message; không cần đọc toàn bộ payload ở log production.

### Thí nghiệm C — Content type không phù hợp

1. Publish **body JSON hợp lệ** nhưng dùng `contentType=text/plain`.
2. Ghi nhận converter trả dữ liệu gì và lỗi xuất hiện ở bước chuyển đổi nào với phiên bản đang dùng.
3. Sửa `contentType=application/json` và gửi lại **trên vhost test**, xác nhận DTO được tạo đúng.
4. Giải thích vì sao một exception chuyển kiểu khác với exception parse JSON.

### Thí nghiệm D — Tách lỗi nghiệp vụ khỏi lỗi pre-listener

1. Gửi JSON hợp lệ để method thực sự được gọi.
2. Tạm thời khiến method ném exception mô phỏng database timeout; quan sát chính sách requeue/retry.
3. Trả `default-requeue-rejected` theo cấu hình mong muốn và thiết lập retry hữu hạn nếu cần.
4. Gửi message có `schemaVersion=99` và validate trong method (hoặc tại tầng validation trước invocation nếu được cấu hình); quyết định reject không requeue vì version không hỗ trợ.
5. Không đưa message sai cú pháp từ DLQ quay lại main queue trước khi sửa dữ liệu/producer.

### Tiêu chí hoàn thành

Bạn có thể chỉ ra chính xác **lỗi phát sinh ở conversion, argument binding hay trong listener**, giải thích được vì sao `try/catch` bên trong listener không bắt lỗi pre-invocation, và chứng minh message fatal được cách ly ở DLQ khi topology hợp lệ.

## 13. Câu hỏi tự kiểm tra

1. Vì sao có message đã được RabbitMQ giao nhưng `@RabbitListener` không được gọi?
2. Hai giai đoạn conversion của annotated listener khác nhau như thế nào?
3. Body JSON hợp lệ với `contentType=text/plain` có chắc chắn làm Jackson ném parse exception không?
4. Những exception nào được `ConditionalRejectingErrorHandler` mặc định xem là fatal?
5. Vì sao `defaultRequeueRejected=true` vẫn có thể dẫn đến `requeue=false`?
6. `RabbitListenerErrorHandler` khác container `ErrorHandler` ở phạm vi nào?
7. Khi `convertedMessage` bằng `null` trong `RabbitListenerErrorHandler`, nên dùng đối tượng nào để lấy message ID/content type?
8. Vì sao reject không requeue **không** đồng nghĩa message được lưu ở DLQ?
9. Header `x-death` liên quan gì đến nguy cơ lặp vô hạn của message fatal?
10. Khi dùng `AcknowledgeMode.MANUAL`, ai xử lý delivery nếu lỗi xảy ra trước method listener?
11. Thêm trường bắt buộc vào contract JSON có thể gây lỗi ở tầng nào?
12. Khi nào nên dùng retry với backoff và khi nào nên cách ly message ngay?

## Tài liệu tham khảo

- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): `ConditionalRejectingErrorHandler`, fatal conversion, `defaultRequeueRejected`, `x-death` và manual ack.
- [Spring AMQP — Message Conversion for Annotated Methods](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/conversion.html): hai giai đoạn conversion trước khi gọi `@RabbitListener`.
- [Spring AMQP — Handling Exceptions in Annotated Listeners](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html): `RabbitListenerErrorHandler` và raw AMQP message khi conversion thất bại.
- [Spring AMQP — Message Converters](https://docs.spring.io/spring-amqp/reference/amqp/message-converters.html): Jackson JSON converter, content type và type mapping.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): auto-configuration cho `RabbitTemplate`, `MessageConverter`, listener factory.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): lý do dead-letter, cấu hình policy, DLX/binding, `x-death` và giới hạn vận hành.

**Ghi nhớ:** Không phải lỗi của consumer nào cũng xuất hiện trong thân `@RabbitListener`. Nếu body hoặc metadata làm conversion thất bại, Spring có thể reject message **trước khi phương thức bắt đầu**, thông qua chính sách của listener container. Muốn vận hành an toàn, cần hiểu rõ điểm xảy ra lỗi, phân biệt fatal và transient, cấu hình DLX/DLQ có kiểm chứng, và chỉ replay message hỏng sau khi đã xử lý nguyên nhân.
