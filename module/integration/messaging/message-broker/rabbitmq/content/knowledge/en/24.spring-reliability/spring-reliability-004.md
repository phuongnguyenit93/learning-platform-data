# Ngoại lệ listener và quyết định acknowledgement của container

> **Chương:** Độ tin cậy trong Spring  
> **Phạm vi:** RabbitMQ AMQP 0-9-1, ứng dụng Java/Spring Boot dùng Spring AMQP và `@RabbitListener`.

## 1. Vấn đề: một listener ném exception thì message đi đâu?

Giả sử dịch vụ thanh toán đọc sự kiện `order.created` từ RabbitMQ. Trong lúc xử lý có thể xảy ra lỗi dữ liệu, lỗi kết nối database hoặc lỗi lập trình. Nếu listener ném exception, Spring AMQP phải quyết định liệu message sẽ được **xác nhận đã xử lý (ack)**, **trả lại hàng đợi (requeue)** hay **từ chối không requeue (reject/nack)**.

Đây là quyết định về **delivery vật lý** giữa consumer và RabbitMQ, khác với HTTP response, Java return value và publisher confirm. Phương thức `@RabbitListener` trả về bình thường không tự chứng minh dữ liệu nghiệp vụ đã được ghi bền vững; ngược lại, ném exception không tự tạo ra retry có giới hạn.

Sau bài này, học viên có thể:

- Mô tả đường đi của exception từ `@RabbitListener` qua listener adapter, error handler và listener container.
- Phân biệt các mode `AcknowledgeMode.AUTO`, `MANUAL` và `NONE`.
- Dự đoán kết quả khi đổi `defaultRequeueRejected` hoặc ném `AmqpRejectAndDontRequeueException`/`ImmediateRequeueAmqpException`.
- Nhận biết lỗi trước khi gọi business method và vai trò `ConditionalRejectingErrorHandler`.
- Viết listener xử lý lỗi có giới hạn, đưa message hỏng vào dead-letter queue (DLQ) và bảo vệ idempotency.
- Thiết kế thí nghiệm quan sát số message `ready`, `unacked`, `redelivered` và `dead-lettered`.

## 2. Đường đi của một exception

```mermaid
flowchart TD
    A["RabbitMQ chuyển một delivery"] --> B["Listener container nhận message"]
    B --> C["Chuyển đổi payload / chọn method"]
    C -->|"Thành công"| D["@RabbitListener xử lý nghiệp vụ"]
    C -->|"Lỗi chuyển đổi"| F["ErrorHandler của container"]
    D -->|"Trả về thành công"| E["Container ack nếu AUTO"]
    D -->|"Ném exception"| G["RabbitListenerErrorHandler nếu cấu hình"]
    G -->|"Trả về bình thường"| E
    G -->|"Ném tiếp lỗi"| F
    D -->|"Không cấu hình handler"| F
    F --> H{"Exception + cấu hình requeue"}
    H -->|"requeue=true"| I["Broker đưa delivery về queue"]
    H -->|"requeue=false"| J["Broker dead-letter nếu có DLX, nếu không thì loại bỏ"]
```

Sơ đồ minh họa **chế độ `AUTO` với xử lý đồng bộ**. Với `MANUAL`, mã ứng dụng chịu trách nhiệm `basicAck`, `basicReject` hoặc `basicNack`; với `NONE`, broker coi message đã được xác nhận ngay lúc giao, nên exception sau đó không tạo cơ hội retry từ cùng delivery.

Trong Spring AMQP, ngoại lệ được ném từ method listener thường được gói trong `ListenerExecutionFailedException` để container biết message thất bại. `ErrorHandler` ở cấp container có thể phân loại lỗi trước khi quyết định reject/requeue. Lỗi kết nối hoặc lỗi protocol/channel lại có luồng phục hồi riêng; không nên coi mọi lỗi đều là lỗi nghiệp vụ của một message.

## 3. Ba chế độ acknowledgement

| Mode trong Spring AMQP | Ai phát ACK? | Khi method listener thành công | Khi method listener ném exception |
| --- | --- | --- | --- |
| `AUTO` (**mặc định**) | Listener container | Container gửi `basic.ack` theo chính sách của nó | Container chọn reject/nack và requeue dựa trên loại exception, error handler, `defaultRequeueRejected` và retry/recoverer |
| `MANUAL` | Ứng dụng | Ứng dụng phải tự `basicAck` | Ứng dụng phải xử lý ack/nack; một số lỗi fatal trước method vẫn có thể bị container từ chối tự động |
| `NONE` | Broker tự coi đã xác nhận khi giao (`autoAck=true`) | Không có manual ack | Delivery đã được coi là xác nhận; exception không thể tự đưa lại chính message ấy vào queue |

**Tên dễ gây nhầm:** `AcknowledgeMode.AUTO` trong Spring **không** phải RabbitMQ `autoAck=true`. Với `AUTO`, container gửi ack sau xử lý; với `NONE`, RabbitMQ tự xem message đã ack ngay khi giao.

Lựa chọn thường gặp:

- Dùng `AUTO` khi muốn container quản lý ack và có thể phân loại lỗi bằng exception.
- Dùng `MANUAL` khi thực sự cần xác nhận từng delivery sau khi một công việc hoàn tất, hoặc phải quyết định ack/nack bằng code. Phải kiểm soát delivery tag và channel.
- Tránh `NONE` cho nghiệp vụ cần phát lại khi ứng dụng lỗi, vì delivery đã được coi là hoàn tất trước khi việc xử lý thành công.

> Không thể suy ra “exactly once” chỉ từ ack. Nếu consumer ghi database thành công nhưng mất kết nối trước ACK, broker có thể redeliver message. Consumer phải idempotent theo định danh sự kiện.

## 4. Ma trận kết quả khi listener ném lỗi trong chế độ AUTO

Trong tình huống thông thường, không có retry interceptor hoặc fatal error đặc biệt:

| Tình huống | Requeue? | Kết quả ở broker |
| --- | --- | --- |
| Method chạy xong, không ném exception | Không | Container ack, delivery rời khỏi queue |
| Method ném `RuntimeException`, `defaultRequeueRejected=true` | **Có** | Nack/reject với `requeue=true`, có thể nhận lại rất nhanh |
| Method ném `RuntimeException`, `defaultRequeueRejected=false` | **Không** | Reject/nack với `requeue=false`; dead-letter nếu queue có DLX |
| Method ném `AmqpRejectAndDontRequeueException` | **Không**, bất kể giá trị mặc định | Broker dead-letter nếu có DLX hợp lệ, hoặc loại bỏ |
| Method ném `ImmediateRequeueAmqpException` | **Có**, kể cả mặc định false | Delivery quay lại queue để được phân phối lại |
| Payload gây lỗi fatal ở `ConditionalRejectingErrorHandler` | **Không** theo hành vi mặc định | Bị reject không requeue; có thêm quy tắc đặc biệt với `x-death` |

**Chú ý:** Tên `defaultRequeueRejected` diễn đạt **chính sách cho message bị reject do lỗi**, không liên quan đến publisher return, consumer `prefetch` hay việc ứng dụng tự gửi một bản sao mới.

Requeue từ `basic.nack(..., requeue=true)` **không phải delayed retry**. Broker có thể phân phối lại ngay cho chính consumer hoặc consumer khác; một poison message có thể tạo vòng lặp xử lý liên tục, tăng CPU, log và lưu lượng mạng.

## 5. Cấu hình một ví dụ có dead-letter queue

Ví dụ sẽ dùng queue chính `orders.processing`; khi lỗi không được requeue, broker chuyển message tới `orders.failed` thông qua direct dead-letter exchange. Dùng exchange mặc định để publish vào queue chính bằng tên queue, giúp tập trung vào luồng lỗi.

### 5.1. Dependency

Thêm dependency RabbitMQ đúng phiên bản Spring Boot:

```groovy
dependencies {
    // Ví dụ với Spring Boot 3.x:
    implementation 'org.springframework.boot:spring-boot-starter-amqp'

    // Nếu dự án chạy Spring Boot 4.2+, chọn starter RabbitMQ AMQP 0-9-1
    // theo tài liệu đúng phiên bản, thay dependency phía trên.
}
```

Ở Spring Boot 4.2+, starter cho `RabbitTemplate`/AMQP 0-9-1 là `spring-boot-starter-rabbitmq`. Các API `@RabbitListener`, `AcknowledgeMode` và exception dưới đây thuộc Spring AMQP.

### 5.2. Khai báo topology

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersTopology {
    public static final String MAIN = "orders.processing";
    public static final String DLQ = "orders.failed";
    public static final String DLX = "orders.deadletters";
    public static final String FAILED_KEY = "orders.failed";

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(MAIN)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(FAILED_KEY)
                .build();
    }

    @Bean
    Queue failedQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    DirectExchange deadLetterExchange() {
        return new DirectExchange(DLX, true, false);
    }

    @Bean
    Binding failedBinding(
            @Qualifier("failedQueue") Queue failedQueue,
            DirectExchange deadLetterExchange) {
        return BindingBuilder.bind(failedQueue)
                .to(deadLetterExchange)
                .with(FAILED_KEY);
    }
}
```

Trong môi trường production, thường quản lý DLX bằng **policy của RabbitMQ** để thay đổi định tuyến mà không phải xóa/tạo lại queue. Ví dụ trên dùng queue arguments để dễ thực hành. Nếu queue cùng tên đã tồn tại với bộ arguments khác, khai báo có thể lỗi `PRECONDITION_FAILED`; nên dùng vhost thử nghiệm mới hoặc khớp định nghĩa hiện có.

**DLQ không xuất hiện chỉ vì ném exception.** Broker chỉ dead-letter khi queue nguồn có cấu hình DLX và một đường định tuyến hợp lệ. Nếu không có DLX hoặc dead-letter không định tuyến được, message có thể bị loại bỏ. Cần theo dõi queue đích và cấu hình bảo vệ độ bền phù hợp.

### 5.3. Cấu hình container qua Spring Boot

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 10
```

Với cấu hình này, exception nghiệp vụ thông thường được đưa vào nhánh `requeue=false`, nên message sẽ đến DLQ nếu topology tồn tại. Đây là chính sách **không thử lại tự động ở broker**; khi cần xử lý lỗi tạm thời, hãy bổ sung retry có giới hạn ở mục sau.

Nếu dự án có nhiều listener với các yêu cầu khác nhau, có thể tạo `SimpleRabbitListenerContainerFactory` riêng thay vì áp dụng cấu hình toàn cục:

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersListenerConfig {
    @Bean("ordersListenerFactory")
    SimpleRabbitListenerContainerFactory ordersListenerFactory(
            ConnectionFactory connectionFactory) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        factory.setDefaultRequeueRejected(false);
        factory.setPrefetchCount(10);
        return factory;
    }
}
```

Factory tạo thủ công không tự kế thừa tất cả tùy chọn `spring.rabbitmq.listener.simple.*` của Boot. Hãy đặt đủ thuộc tính cần thiết hoặc sử dụng configurer do Boot cung cấp. Trong ví dụ phía dưới, listener chọn factory này một cách tường minh.

## 6. Listener đồng bộ: phân loại lỗi bằng exception

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersListener {
    @RabbitListener(
            queues = OrdersTopology.MAIN,
            containerFactory = "ordersListenerFactory"
    )
    public void onOrder(String payload) {
        if (!payload.startsWith("order:")) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid event format: expected order:<id>"
            );
        }

        String orderId = payload.substring("order:".length());

        if ("TIMEOUT".equals(orderId)) {
            // Giả lập lỗi tạm thời từ phụ thuộc bên ngoài.
            throw new IllegalStateException("Payment service unavailable");
        }

        // Thực tế: gọi service xử lý và ghi trạng thái bền vững.
        System.out.println("Processed order " + orderId);
    }
}
```

Gửi thử bằng `RabbitTemplate` ở một lệnh test hoặc `CommandLineRunner`:

```java
rabbitTemplate.convertAndSend("", OrdersTopology.MAIN, "order:123");
rabbitTemplate.convertAndSend("", OrdersTopology.MAIN, "bad-format");
rabbitTemplate.convertAndSend("", OrdersTopology.MAIN, "order:TIMEOUT");
```

Với `AUTO`, `defaultRequeueRejected=false` và topology hợp lệ:

| Payload | Kết quả của listener | Hành động dự kiến |
| --- | --- | --- |
| `order:123` | Trả về bình thường | Container ack, queue chính giảm 1 |
| `bad-format` | Ném `AmqpRejectAndDontRequeueException` | Reject không requeue; tới `orders.failed` |
| `order:TIMEOUT` | Ném `IllegalStateException` | Theo cấu hình mặc định false, reject không requeue; tới `orders.failed` |

Đây là lý do **không nên đánh đồng lỗi tạm thời và lỗi không thể phục hồi**. Một lỗi timeout có thể cần chờ và thử lại vài lần, trong khi một payload sai schema thường không thể tự sửa chỉ bằng lặp lại.

Nếu thay `defaultRequeueRejected=true`, lỗi `IllegalStateException` có thể tạo requeue liên tục; `AmqpRejectAndDontRequeueException` vẫn yêu cầu reject không requeue.

## 7. Đừng bắt exception rồi vô tình ACK

```java
@RabbitListener(queues = OrdersTopology.MAIN)
public void problematicListener(String payload) {
    try {
        saveToDatabase(payload);
    } catch (Exception ex) {
        log.error("Processing failed", ex);
        // Method kết thúc bình thường.
    }
}
```

Trong `AUTO`, container thấy method **trả về bình thường** và có thể ACK message dù thao tác nghiệp vụ thất bại. Log lỗi không thay đổi kết quả acknowledgement.

Cách sửa phụ thuộc yêu cầu:

- Nếu lỗi cần retry hoặc DLQ, **ném tiếp** exception để chính sách container áp dụng.
- Nếu nghiệp vụ đã xử lý một cách hoàn chỉnh (ví dụ idempotency phát hiện event đã xử lý), trả về bình thường và ACK là hợp lý.
- Nếu chủ động chuyển event sang một hệ thống lưu trữ lỗi khác rồi quyết định ACK, phải bảo đảm việc chuyển/lưu đã bền vững; tránh mất cả event lẫn dấu vết.

Ví dụ tốt hơn:

```java
@RabbitListener(queues = OrdersTopology.MAIN)
public void safeListener(String payload) {
    try {
        saveToDatabase(payload);
    } catch (KnownInvalidDataException ex) {
        throw new AmqpRejectAndDontRequeueException(
                "Permanent business error", ex
        );
    }
    // Các exception khác tiếp tục propagate cho retry/container.
}
```

`KnownInvalidDataException` và `saveToDatabase` là các thành phần nghiệp vụ minh họa; khi áp dụng cần định nghĩa trong dự án. Không chạy đồng thời hai listener trên cùng queue chỉ để so sánh, vì chúng là các competing consumers.

## 8. Hai tầng xử lý ngoại lệ trong Spring AMQP

### 8.1. `RabbitListenerErrorHandler` của phương thức `@RabbitListener`

Khai báo `@RabbitListener(errorHandler = "orderExceptionHandler")` để can thiệp ở tầng **adapter** của một method listener:

```java
import org.springframework.amqp.rabbit.listener.api.RabbitListenerErrorHandler;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrdersErrorHandlingConfig {
    @Bean("orderExceptionHandler")
    RabbitListenerErrorHandler orderExceptionHandler() {
        return (rawAmqpMessage, convertedMessage, exception) -> {
            // Ghi eventId, correlationId, nguyên nhân và metric tại đây.
            // Không log toàn bộ payload nếu chứa dữ liệu nhạy cảm.
            throw exception;  // Chuyển lỗi cho container quyết định ack/nack.
        };
    }
}
```

```java
@RabbitListener(
        queues = OrdersTopology.MAIN,
        containerFactory = "ordersListenerFactory",
        errorHandler = "orderExceptionHandler"
)
public void onOrder(String payload) {
    processOrder(payload);
}
```

Nếu `RabbitListenerErrorHandler` **trả về bình thường** thay vì ném tiếp lỗi, container thường coi lời gọi listener là thành công và ACK trong mode `AUTO`. Với RPC, giá trị trả về có thể trở thành reply. Do đó, lỗi được ghi log ở handler rồi bị nuốt sẽ làm mất cơ hội retry/DLQ.

Tham số `convertedMessage` có thể bằng `null` khi lỗi chuyển đổi xảy ra trước khi có đối tượng Spring Messaging. Không được giả định lúc nào cũng truy cập được payload đã chuyển đổi.

### 8.2. `ErrorHandler` của listener container

Ở mức container, `org.springframework.util.ErrorHandler` (triển khai mặc định `ConditionalRejectingErrorHandler`) phân loại exception đã thoát khỏi listener adapter. Nó được áp dụng cho cả những tình huống method nghiệp vụ **chưa được gọi**, chẳng hạn lỗi chuyển đổi payload hoặc không thể gắn tham số method.

| Tầng | Được cấu hình ở đâu? | Vai trò chính |
| --- | --- | --- |
| Method `@RabbitListener` | `errorHandler = "beanName"` | Log, chọn response hoặc ném exception mới cho riêng listener |
| Container `ErrorHandler` | `factory.setErrorHandler(...)` | Phân loại exception chưa được xử lý, nhất là lỗi fatal trước method |
| Retry advice/recoverer | `factory.setAdviceChain(...)` hoặc cấu hình Boot | Giới hạn số lần gọi listener; định đoạt hành động khi hết retry |
| Broker DLX | Policy/queue arguments + binding | Định tuyến message bị reject với `requeue=false` đến dead-letter queue |

Các tầng có thể phối hợp nhưng không đồng nghĩa. `ErrorHandler` không tự tạo DLQ; `@RabbitListener(errorHandler=...)` không tự bảo đảm broker ACK.

## 9. `ConditionalRejectingErrorHandler` và poison message

Spring AMQP cung cấp `ConditionalRejectingErrorHandler` mặc định để tránh vòng lặp vô hạn với những message không thể được xử lý do lỗi **fatal**. Danh sách mặc định bao gồm các nhóm như:

- `org.springframework.amqp.support.converter.MessageConversionException` khi converter không thể đọc body.
- `org.springframework.messaging.converter.MessageConversionException` khi chuyển đổi đầu vào cho tham số method thất bại.
- `MethodArgumentNotValidException` hoặc `MethodArgumentTypeMismatchException` do validation/type mismatch.
- Một số lỗi reflection/type như `NoSuchMethodException`, `ClassCastException` trong chuỗi nguyên nhân.

Khi phân loại là fatal, handler mặc định tạo `AmqpRejectAndDontRequeueException`; delivery bị reject **không requeue** ngay cả khi `defaultRequeueRejected=true`. Danh sách này có thể khác giữa phiên bản, cần kiểm tra tài liệu đang sử dụng trước khi mở rộng quy tắc.

Ví dụ: listener cần DTO JSON nhưng publisher gửi chuỗi không hợp lệ. Converter có thể ném lỗi **trước khi method listener chạy**. Việc đặt `try/catch` trong method sẽ không xử lý được tình huống này.

### 9.1. Lỗi fatal với `MANUAL` và `x-death`

Một số chi tiết dễ bỏ qua:

- Với các phiên bản Spring AMQP hiện đại, lỗi fatal xảy ra trước method có thể được container reject ngay cả khi cấu hình `MANUAL` (mặc định `rejectManual=true` ở `ConditionalRejectingErrorHandler`), vì không có method nào nhận được delivery để tự ack.
- Nếu một message mang `x-death` quay lại và tiếp tục gặp lỗi fatal, `ConditionalRejectingErrorHandler` mặc định có thể **discard** message để ngăn vòng lặp dead-letter/TTL. Hành vi được điều khiển bởi `discardFatalsWithXDeath`. Cần kiểm tra audit/metric để tránh nghĩ mọi poison message chắc chắn luôn nằm trong DLQ.
- `x-death` phản ánh các lần **dead-letter do broker**; nó không phải bộ đếm phổ quát cho mọi lần `basic.nack(requeue=true)`. Từ RabbitMQ 4, broker không tin `x-death` do client tự gửi như header điều khiển.

Khi muốn gắn lỗi nghiệp vụ của riêng dự án vào nhóm fatal, có thể cung cấp custom `FatalExceptionStrategy`, hoặc mở rộng `ConditionalRejectingErrorHandler.DefaultExceptionStrategy` và override `isUserCauseFatal(Throwable)`. Chỉ làm khi phân loại có quy tắc rõ ràng; phân loại nhầm lỗi tạm thời thành fatal có thể làm mất cơ hội thử lại.

## 10. MANUAL acknowledgement: tự quyết định từng delivery

Khi cần xác định rõ lúc nào một message được ack, cấu hình factory `AcknowledgeMode.MANUAL`:

```java
@Bean("manualOrdersFactory")
SimpleRabbitListenerContainerFactory manualOrdersFactory(
        ConnectionFactory connectionFactory) {
    var factory = new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
    factory.setPrefetchCount(5);
    return factory;
}
```

Listener nhận `org.springframework.amqp.core.Message` và channel RabbitMQ Java client:

```java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ManualOrdersListener {
    @RabbitListener(
            queues = OrdersTopology.MAIN,
            containerFactory = "manualOrdersFactory"
    )
    public void onMessage(Message message, Channel channel) throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String value = new String(message.getBody(), StandardCharsets.UTF_8);

        try {
            if (!value.startsWith("order:")) {
                throw new IllegalArgumentException("Wrong format");
            }
            if (value.equals("order:TIMEOUT")) {
                throw new IllegalStateException("Temporary dependency failure");
            }

            // Xử lý thành công và lưu kết quả nghiệp vụ trước khi ack.
            persistOrder(value);
        } catch (IllegalArgumentException permanent) {
            channel.basicReject(tag, false);      // Không requeue: DLX hoặc loại bỏ
            return;
        } catch (IllegalStateException transientFailure) {
            channel.basicNack(tag, false, true);  // Requeue: có thể nhận lại ngay
            return;
        }

        channel.basicAck(tag, false); // Chỉ ack delivery hiện tại
    }

    private void persistOrder(String order) {
        // Minh họa: thay bằng hàm ghi DB có kiểm soát idempotency.
    }
}
```

**Lưu ý khi áp dụng:**

1. Các lệnh `basicAck`, `basicReject`, `basicNack` chỉ có ý nghĩa khi sử dụng đúng **channel và delivery tag** của message. Delivery tag là số thứ tự **trong channel**, không phải ID nghiệp vụ toàn cục.
2. Tham số `multiple=false` của `basicAck`/`basicNack` giới hạn ở delivery hiện tại. Với `multiple=true`, có thể tác động lên **mọi delivery chưa ack đến tag đó** trên cùng channel; rất nguy hiểm khi xử lý bất đồng bộ hoặc nhiều message in-flight.
3. Nếu ném exception trước khi ack/nack trong mode `MANUAL`, đừng mặc định container sẽ tự giải quyết thay cho bạn. Một delivery còn unacked sẽ chiếm prefetch và có thể được phân phối lại khi channel/connection đóng.
4. Đoạn demo requeue lỗi `TIMEOUT` **ngay lập tức**. Production cần retry hữu hạn, backoff/delay và nhánh dead-letter khi vượt ngưỡng.
5. Nếu `basicAck` gửi thất bại do mất channel sau khi DB commit, trạng thái xác nhận có thể không rõ ràng. Redelivery và idempotency là điều cần dự kiến.

Trong ví dụ thật, nên dùng một listener đang hoạt động trên `orders.processing` tại một thời điểm thử nghiệm. Nếu bật cả AUTO và MANUAL listener trên cùng queue, RabbitMQ sẽ chia message giữa các competing consumers nên kết quả quan sát không ổn định.

## 11. Retry hữu hạn trước khi quyết định reject

Đối với lỗi mạng, database timeout hoặc API bên ngoài, cách gọi `ImmediateRequeueAmqpException` liên tục thường quá nhanh. Một chính sách retry có giới hạn cho phép vài lần thử với backoff, sau đó chuyển sang nhánh recovery/DLQ.

### 11.1. Cấu hình qua Spring Boot

Ví dụ cho **Spring Boot 3.x** với simple listener container dùng factory Boot mặc định:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        retry:
          enabled: true
          initial-interval: 500ms
          multiplier: 2
          max-interval: 2s
          max-attempts: 3
```

**Đối với Spring Boot 4.x**, thuộc tính `retry.max-attempts` được đổi thành `retry.max-retries`. Để có tổng cộng ba lần gọi listener (một lần đầu và hai lần retry), thay dòng cấu hình cuối bằng:

```yaml
          max-retries: 2  # Spring Boot 4.x: số lần retry sau lần gọi đầu
```

Cấu hình trên áp dụng cho factory mặc định được Boot auto-configure; factory `ordersListenerFactory` tự tạo ở mục 5 không tự động kế thừa retry settings này. Khi triển khai cần kiểm tra metadata thuộc tính đúng phiên bản Spring Boot vì tên và cách đếm số lần thử khác nhau giữa 3.x và 4.x.

Ý nghĩa `max-attempts: 3`: tối đa ba lần thực thi trong một chu kỳ retry ở phía consumer, **tính cả lần đầu tiên**, với khoảng chờ ngắn giữa các lần thử. Retry interceptor thực thi logic retry trong ứng dụng; không phải RabbitMQ tạo thêm ba message mới.

Spring Boot thường cấu hình `RejectAndDontRequeueRecoverer` khi listener retry hết lần, trừ khi ứng dụng thay đổi recoverer. Nên xác minh `MessageRecoverer` đang hoạt động nếu yêu cầu message phải vào DLQ; một recoverer tự xử lý và trả về bình thường sẽ dẫn đến ACK, nên broker sẽ **không** dead-letter message ấy.

### 11.2. Cấu hình retry tường minh cho custom factory

Để tránh phụ thuộc vào auto-configuration khi dùng riêng `ordersListenerFactory`, thêm advice vào factory:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;

// Trong ordersListenerFactory(...) của mục 5:
factory.setAdviceChain(
        RetryInterceptorBuilder.stateless()
                .maxAttempts(3)                // 1 lần đầu + tối đa 2 lần retry
                .backOffOptions(500, 2.0, 2_000)
                .recoverer(new RejectAndDontRequeueRecoverer())
                .build()
);
```

Cần có `spring-retry` trên classpath nếu starter/phiên bản dự án chưa cung cấp. `RejectAndDontRequeueRecoverer` ném `AmqpRejectAndDontRequeueException` sau khi hết retry, để container reject với `requeue=false`. Nếu được cấu hình DLX, broker sẽ route delivery đến DLQ.

**Phân loại trước retry:** Stateful/stateless retry mặc định có thể áp dụng cho nhiều loại exception, kể cả lỗi dữ liệu không thể tự phục hồi. Cần thiết lập retry policy có phân loại root cause và `traverseCauses` khi muốn **chỉ retry exception tạm thời**; exception của method listener thường được bọc trong `ListenerExecutionFailedException`. Tránh retry dài hạn khi giữ transaction/channel hoặc thread consumer đang bận.

### 11.3. Recovery không đồng nghĩa với dead-letter

| Recovery sau khi retry hết | Hành động với delivery gốc |
| --- | --- |
| `RejectAndDontRequeueRecoverer` | Ném reject không requeue; broker có thể DLX |
| `RepublishMessageRecoverer` | Ứng dụng publish **một message mới** sang exchange lỗi; khi recoverer trả về bình thường, delivery gốc có thể được ACK |
| Recoverer chỉ log và return | Container có thể ACK; message gốc không tự vào DLQ |
| Requeue bằng exception đặc biệt | Broker có thể giao lại; cần giới hạn vòng lặp |

Với `RepublishMessageRecoverer`, phải cân nhắc publisher confirm và rủi ro xuất bản bản sao không thành công. Nếu republish thất bại mà delivery gốc đã ack, có thể mất sự kiện. Khi cần độ tin cậy cao, dùng recoverer và cơ chế xác nhận phù hợp.

## 12. ACK, transaction và xử lý bất đồng bộ

### 12.1. Database transaction không tự chung với RabbitMQ acknowledgement

```text
Consumer nhận event E
    -> INSERT/UPDATE database
    -> database COMMIT
    -> container gửi ACK
```

Nếu tiến trình dừng **sau COMMIT nhưng trước ACK**, RabbitMQ có thể phát lại event `E`. Cơ chế Spring `@Transactional` cho database không tự tạo giao dịch phân tán nguyên tử với RabbitMQ. Một listener có thể chạy lại sau lỗi dù tác dụng phụ đã diễn ra thành công.

Thiết kế cần có:

- `eventId` ổn định; unique constraint hoặc inbox `processed_events(event_id)`.
- Kiểm tra/ghi idempotency trong **cùng DB transaction** với thay đổi nghiệp vụ.
- ACK sau khi trạng thái nghiệp vụ cần thiết đã bền vững.
- Với workflow nhiều hệ thống, cân nhắc transactional outbox, saga hoặc các thao tác idempotent thay vì hứa hẹn exactly-once chỉ qua ack.

### 12.2. Async listener

Khi `@RabbitListener` trả về `CompletableFuture` hoặc `Mono`, việc method **trả về một future** chưa có nghĩa xử lý đã hoàn tất. Spring AMQP hỗ trợ trì hoãn ACK/NACK cho đến khi kết quả async hoàn thành và có cơ chế chuyển sang MANUAL acknowledgement tương ứng trong những phiên bản hỗ trợ. Cần cấu hình và kiểm thử đúng version, bao gồm nhánh future hoàn thành exceptionally.

Đừng viết listener tạo task trong thread khác rồi trả `void` ngay và giả định container biết khi nào task xong: với `AUTO`, nó có thể ACK trước khi tác vụ nền hoàn tất.

### 12.3. Batch listener và nhiều delivery

Khi listener gom nhiều message vào `List`, một exception có thể làm ảnh hưởng cả nhóm delivery đang được container xử lý. Với producer-created batch, broker chỉ thấy một AMQP message vật lý. Với consumer-created batch, broker thấy nhiều message vật lý nhưng retry/recovery không tự nhận biết chính xác phần tử nào hỏng.

Hãy đánh giá kỹ ranh giới transaction, cách ACK khi partial failure và idempotency trước khi áp dụng retry interceptor lên batch listener. Không được suy luận rằng chỉ một phần tử lỗi sẽ tự động được nack riêng.

## 13. Quyết định lỗi dựa trên đặc điểm nghiệp vụ

Bảng gợi ý cách tổ chức chính sách thay vì bắt mọi exception theo cùng cách:

| Loại lỗi | Ví dụ | Cách xử lý thường phù hợp |
| --- | --- | --- |
| Không thể sửa bằng thử lại | Sai schema, thiếu field bắt buộc | Reject không requeue; DLQ và cảnh báo |
| Tạm thời, có thể phục hồi | Database timeout, API 503 | Retry hữu hạn với backoff, sau đó DLQ |
| Trùng sự kiện đã xử lý | Cùng `eventId` đã commit | Không lặp tác dụng phụ; return thành công để ACK |
| Vi phạm trạng thái nghiệp vụ cần điều tra | Đơn hàng không tồn tại, dữ liệu xung đột | Phân loại theo khả năng dữ liệu đến muộn; retry trễ hoặc DLQ tùy hợp đồng |
| Lỗi lập trình lặp trên mọi message | `NullPointerException`, bug converter | Cảnh báo, giảm vòng lặp, điều tra và sửa |
| Mất kết nối broker/channel | TCP reset, broker restart | Cơ chế reconnect/recovery của container; phân biệt với lỗi business |

Không nên dựa duy nhất vào class `RuntimeException` để phân loại. Ví dụ `IllegalStateException` có thể mô tả một lỗi mạng tạm thời hoặc một invariant bị phá vỡ vĩnh viễn. Tạo exception nghiệp vụ rõ nghĩa, có logging/correlation ID và kiểm soát số lần xử lý.

### Một cây quyết định thực dụng

```mermaid
flowchart TD
    A["Listener thất bại"] --> B{"Đã thực hiện xong nghiệp vụ trước đó?"}
    B -->|"Có, eventId đã xử lý"| C["Trả thành công -> ACK"]
    B -->|"Chưa"| D{"Lỗi có thể hết sau khi chờ?"}
    D -->|"Không"| E["Reject không requeue -> DLQ"]
    D -->|"Có"| F{"Còn retry budget?"}
    F -->|"Có"| G["Backoff / retry hữu hạn"]
    F -->|"Hết"| E
    G --> H{"Thành công?"}
    H -->|"Có"| I["Commit và ACK"]
    H -->|"Không"| F
```

## 14. Quan sát và xử lý sự cố

Một quyết định ACK sai thường chỉ lộ ra khi production có lỗi. Khi vận hành cần kết hợp log của ứng dụng với trạng thái RabbitMQ:

| Tín hiệu | Có thể cho biết | Cần kiểm tra |
| --- | --- | --- |
| `messages_ready` cao | Consumer không theo kịp hoặc message đang được requeue | Throughput, số consumer, backpressure |
| `messages_unacknowledged` cao | Message đã giao nhưng chưa ack | Thời gian xử lý, prefetch, manual ack thiếu |
| Redelivery tăng nhanh | Vòng requeue hoặc consumer/channel bị restart | `defaultRequeueRejected`, retry policy, crash |
| DLQ tăng nhanh | Lỗi dữ liệu hoặc phụ thuộc liên tục thất bại | `x-death`, reason, schema, loại exception |
| Listener báo lỗi nhưng queue giảm bình thường | Exception có thể bị swallow hoặc recoverer trả về | Catch block, `RabbitListenerErrorHandler`, recoverer |
| Queue chính rỗng và DLQ rỗng dù có lỗi | Message có thể bị reject không có DLX hoặc ack ngoài ý muốn | Topology DLX, binding, logic return |

Khi log lỗi, nên kèm `eventId`, queue, routing key, loại exception, số retry ứng dụng và `redelivered` (nếu có), nhưng **không log payload nhạy cảm**. `redelivered=true` chỉ chỉ ra broker từng phân phối delivery trước đó; không phải bộ đếm chính xác số lần thử.

Ở quorum queue có cơ chế delivery limit và dead-lettering riêng của broker. Phân biệt số lần delivery ở broker với số lần retry xảy ra **ngay trong ứng dụng** trước khi ack/nack, vì hai bộ đếm và hai tầng chính sách này không đồng nhất.

## 15. Bài thực hành: kiểm chứng từng quyết định

Thực hiện trên vhost/queue thực hành. Bật **một listener** xử lý queue chính cho mỗi thí nghiệm.

1. **ACK thành công.** Với `acknowledge-mode=AUTO`, gửi `order:123`. Kiểm tra listener xử lý, queue chính giảm một message, DLQ không tăng.
2. **Reject không requeue.** Gửi `bad-format`. Kiểm tra message từ `orders.processing` được broker dead-letter sang `orders.failed` và có metadata `x-death`.
3. **Thay chính sách mặc định.** Với `defaultRequeueRejected=false`, gửi `order:TIMEOUT` và quan sát DLQ. Đổi thành `true` trong test ngắn, quan sát redelivery có thể xảy ra liên tục; tắt consumer ngay sau khi xác nhận hiện tượng.
4. **Ngoại lệ đặc biệt.** Khi `defaultRequeueRejected=true`, ném `AmqpRejectAndDontRequeueException` từ một payload hợp lệ về mặt format; xác minh nó vẫn vào nhánh reject không requeue. Khi default false, thử `ImmediateRequeueAmqpException` trong môi trường kiểm soát để thấy requeue vẫn xảy ra.
5. **Retry có giới hạn.** Áp dụng cấu hình 3 lần với backoff và `RejectAndDontRequeueRecoverer`. Giả lập timeout luôn thất bại, đếm số lần method được gọi và xác minh delivery gốc cuối cùng vào DLQ.
6. **MANUAL ack.** Dùng `ManualOrdersListener`, gửi message hợp lệ và không hợp lệ. Quan sát ack, reject, nack. Trong một thí nghiệm riêng, cố tình bỏ qua ack để nhận biết `unacked`; đóng consumer/channel để kiểm chứng khả năng redelivery.
7. **Idempotency.** Gửi hai message có cùng `eventId`, giả lập database đã ghi thành công nhưng ACK chưa đến broker; bảo đảm dữ liệu chỉ được cập nhật một lần dù có redelivery.

**Đầu ra cần ghi nhận:** Số lần gọi listener, policy requeue, biến động `ready/unacked`, DLQ, exception và trạng thái nghiệp vụ. Đừng chỉ kiểm tra có stack trace: cần xác nhận message được xử lý đúng **sau lỗi**.

## 16. Câu hỏi tự kiểm tra

1. `AUTO` của Spring AMQP khác `autoAck=true` của RabbitMQ như thế nào?
2. Với `defaultRequeueRejected=true`, vì sao một message JSON sai schema vẫn có thể bị reject không requeue?
3. Nếu listener bắt `Exception`, ghi log rồi trả về, container có tự động hiểu đây là thất bại không?
4. `AmqpRejectAndDontRequeueException` và `ImmediateRequeueAmqpException` thay đổi quyết định nào?
5. Vì sao `basicNack(tag, false, true)` không được coi là backoff retry?
6. Nếu không cấu hình DLX mà listener reject với `requeue=false`, điều gì xảy ra?
7. Khi `@RabbitListener(errorHandler=...)` trả về bình thường, nó tác động thế nào đến ACK?
8. Một message lỗi trước khi method được gọi sẽ được xử lý ở tầng nào?
9. Vì sao commit database thành công vẫn có thể dẫn tới redelivery?
10. Khi dùng custom `MessageRecoverer` sau khi hết retry, phải kiểm tra điều gì để chắc chắn message đến DLQ?

## Tài liệu tham khảo

- [Spring AMQP — Exception Handling (ConditionalRejectingErrorHandler)](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring AMQP — @RabbitListener: Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/error-handling.html)
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
- [Spring AMQP — Resilience, Retry and Recoverers](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html)
- [Spring AMQP — Asynchronous @RabbitListener Return Types](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-returns.html)
- [Spring Boot 3.5 — Application Properties (RabbitMQ retry.max-attempts)](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring Boot 4.1 — Application Properties (RabbitMQ retry.max-retries)](https://docs.spring.io/spring-boot/4.1/appendix/application-properties/)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
