# messageId, correlationId và định danh phục vụ truy vết

Trong hệ thống RabbitMQ, một sự kiện có thể đi qua publisher, exchange, queue, nhiều consumer, cơ chế retry và dead-letter queue (DLQ). Khi một khách hàng báo “tôi đã đặt hàng nhưng không nhận được email”, việc chỉ tìm log theo thời gian thường không đủ để biết thông điệp được phát lúc nào, đã vào queue nào, có bị giao lại hay đã lỗi ở bước nào. **Các định danh gắn với thông điệp** giúp nối những mảnh thông tin đó thành một luồng có thể kiểm tra.

Bài học thuộc chương **Cấu trúc thông điệp** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Trọng tâm là `messageId`, `correlationId`, định danh nghiệp vụ và trace context trong **AMQP 0-9-1**; cách dùng chúng qua **RabbitMQ Java Client** và **Spring AMQP**; và vai trò của định danh trong publisher confirms, consumer acknowledgements, retry, DLQ, xử lý trùng lặp và quan sát hệ thống. Đây là các thuộc tính phục vụ **liên kết thông tin và chẩn đoán**, không tự động bảo đảm message được lưu bền, được định tuyến hoặc chỉ xử lý một lần.

## 1. Vì sao cần nhiều loại định danh?

Giả sử `Order Service` phát sự kiện `order.created` qua RabbitMQ. `Notification Service` nhận sự kiện để gửi email, còn `Analytics Service` ghi thống kê. Khi notification thất bại, sự kiện được thử lại hoặc đưa vào DLQ. Tại mỗi điểm, hệ thống cần trả lời những câu hỏi khác nhau:

| Câu hỏi | Định danh hữu ích |
| --- | --- |
| Đây là bản tin nào trên đường vận chuyển? | **messageId** |
| Đây là sự kiện nghiệp vụ nào, kể cả khi publish lại? | **eventId** hoặc khóa nghiệp vụ ổn định |
| Bản tin phản hồi thuộc yêu cầu nào? | **correlationId** |
| Những hoạt động nào thuộc cùng một luồng xử lý xuyên dịch vụ? | **traceId** và **spanId** trong trace context |
| Đơn hàng hay tác vụ nào được đề cập? | **orderId**, **jobId** hoặc ID miền nghiệp vụ |
| Broker giao lại bản tin trên kênh nào? | **deliveryTag**, cờ **redelivered** và thông tin queue |
| Publisher confirm xác nhận lần publish nào? | **publish sequence number** trên channel hoặc đối tượng tương quan phía client |

Không có một ID duy nhất thay thế tốt cho tất cả mục đích trên. Ví dụ `orderId` có thể xuất hiện trong nhiều sự kiện `order.created`, `order.paid`, `order.cancelled`; còn `correlationId` có thể được chia sẻ bởi nhiều thông điệp thuộc cùng yêu cầu.

~~~mermaid
flowchart LR
    A["HTTP POST /orders<br/>traceId=T"] --> O["Order Service"]
    O -->|"eventId=E<br/>messageId=M1<br/>trace context=T"| X{"Exchange<br/>orders.events"}
    X --> Q1[("notification.q")]
    X --> Q2[("analytics.q")]
    Q1 --> N["Notification Service<br/>traceId=T"]
    Q2 --> S["Analytics Service<br/>traceId=T"]
    N -->|"Lỗi / dead-letter"| D[("notification.dlq<br/>eventId=E")]
~~~

Sơ đồ thể hiện cùng một **sự kiện nghiệp vụ** được phân phối đến hai queue. Các consumer có thể tạo span truy vết riêng nhưng vẫn liên kết với trace context của thao tác phát sự kiện. Một lần republish có thể nhận `messageId` mới trong khi `eventId` vẫn giữ nguyên; quy tắc cụ thể phải do ứng dụng xác định.

## 2. Cấu trúc bản tin AMQP 0-9-1

Một message được RabbitMQ chuyển đến consumer thường được nhìn dưới ba nhóm thông tin:

1. **Body (payload):** nội dung nghiệp vụ, ví dụ JSON mô tả đơn hàng.
2. **Message properties và headers:** metadata do publisher đặt, gồm `messageId`, `correlationId`, `replyTo`, `contentType`, `type`, `timestamp`, `deliveryMode` và headers tùy biến.
3. **Delivery envelope:** thông tin của lần giao message đến consumer như `exchange`, `routingKey`, `deliveryTag`, `redeliver`/`redelivered`; các trường này gắn với lần delivery chứ không phải payload nghiệp vụ.

Ví dụ minh họa:

~~~text
AMQP BasicProperties
  messageId:     "msg-3d0e..."
  correlationId: "req-726b..."
  contentType:   "application/json"
  type:          "order.created"
  headers:
    traceparent: "00-<32 hex>-<16 hex>-01"
    schemaVersion: "1"

Body (JSON)
  {
    "eventId": "evt-f41a...",
    "orderId": "ORD-1001",
    "occurredAt": "2026-11-28T04:00:00Z"
  }

Delivery envelope (khi consumer nhận)
  exchange:    "orders.events"
  routingKey:  "order.created"
  deliveryTag: 42
  redelivered: false
~~~

`BasicProperties` là thuật ngữ và API thường gặp trong **RabbitMQ Java Client**. Trong Spring AMQP, các trường tương ứng được biểu diễn qua `MessageProperties`. Cách chuyển đổi từ JSON sang đối tượng Java là một bước riêng; RabbitMQ không tự hiểu `eventId` hay `orderId` nằm trong body.

### RabbitMQ có tự sinh messageId hoặc correlationId không?

**Không có mặc định phổ quát rằng broker sẽ gán `messageId` và `correlationId` cho mọi thông điệp AMQP 0-9-1.** Publisher phải đặt các trường đó hoặc cấu hình ứng dụng/framework gán chúng theo chính sách cụ thể. Một message có thể được publish hợp lệ khi hai trường đều vắng mặt.

Mặt khác, broker **không tự kiểm tra tính duy nhất** của `messageId` và **không tự loại bỏ message trùng** chỉ vì hai message có cùng ID. Muốn dùng ID để chống xử lý trùng, phải thiết kế cơ chế idempotency ở tầng ứng dụng hoặc dùng một tính năng riêng có bảo đảm phù hợp.

## 3. messageId: định danh của thông điệp

`messageId` là một thuộc tính chuẩn của AMQP 0-9-1 dành cho bên gửi đặt tên một message. Một cách thường dùng là gán UUID:

~~~text
messageId = "4c9f62c5-98a6-4c40-b5ef-c293a2d6cc77"
~~~

Nên thống nhất quy tắc trong toàn hệ thống:

- **Tạo ID trước khi publish**, đồng thời ghi nhận ID trong log publisher.
- **Định dạng rõ ràng:** UUID chuỗi, ULID hoặc định danh khác đáp ứng yêu cầu duy nhất và khả năng truyền qua header/property.
- **Không dùng PII hay secret** làm messageId; ưu tiên giá trị ngẫu nhiên hoặc opaque.
- **Đặt kỳ vọng về vòng đời ID:** một lần publish lại cùng sự kiện có tái dùng `messageId` hay tạo cái mới phải được quy định nhất quán.
- **Kiểm tra ID có tồn tại trước khi log hoặc dựa vào nó**, nhất là khi nhận message từ ứng dụng cũ hoặc hệ thống bên ngoài.

### messageId và eventId không bắt buộc giống nhau

Ví dụ, một sự kiện đơn hàng được tạo và lưu vào transactional outbox:

~~~json
{
  "eventId": "evt-7f4c",
  "eventType": "order.created",
  "orderId": "ORD-1001",
  "schemaVersion": 1
}
~~~

`eventId` đại diện cho **một sự kiện nghiệp vụ cụ thể**. Khi relay của outbox gửi lại vì publisher confirm thất lạc, vẫn là sự kiện `evt-7f4c`. Ứng dụng có thể quyết định giữ cùng `messageId` khi retry hoặc tạo một `messageId` mới cho mỗi lần đóng gói/đẩy lên broker. Trong cả hai cách, **eventId ổn định** thường là khóa thích hợp hơn để consumer tránh áp dụng sự kiện nghiệp vụ hai lần.

Nếu kiến trúc bảo đảm **mỗi message luôn đúng một event** và giữ `messageId` ổn định qua mọi lần publish lại, có thể dùng `messageId` để deduplicate. Nhưng điều đó là **hợp đồng của hệ thống**, không phải bảo đảm mặc định của RabbitMQ.

| Tình huống | eventId | messageId |
| --- | --- | --- |
| Publish sự kiện E lần đầu | E | M1 |
| Broker giao lại cùng message do mất ack | E | Thường vẫn là M1 |
| Ứng dụng tạo một lần publish mới để retry E | E | Có thể M1 hoặc M2, tùy quy ước |
| Một sự kiện nghiệp vụ mới cho cùng order | E2 | M3 |

**Lưu ý:** RabbitMQ có thể thêm/chỉnh một số header khi dead-letter; việc một ứng dụng tự lấy message từ DLQ rồi republish có thể tạo metadata khác. Không thể suy luận rằng mọi đường đi và mọi công cụ đều bảo toàn `messageId` nếu chưa kiểm chứng.

## 4. correlationId: liên hệ các thông điệp với nhau

`correlationId` là một thuộc tính AMQP do publisher đặt để cho biết thông điệp này liên quan đến yêu cầu hoặc công việc nào. Trường hợp phổ biến nhất là **request/reply**:

1. Client tạo một **requestId R**, đưa vào `correlationId` của request.
2. Client đặt `replyTo` để consumer biết nơi gửi phản hồi.
3. Consumer xử lý request, rồi publish reply với `correlationId = R`.
4. Client đọc reply và so khớp `correlationId` với request đang chờ.

~~~mermaid
sequenceDiagram
    participant C as Pricing API (requester)
    participant R as RabbitMQ
    participant W as Pricing Worker (replier)
    C->>R: Request correlationId=R-123, replyTo=reply.q
    R->>W: Deliver request R-123
    W->>W: Tính toán giá
    W->>R: Reply correlationId=R-123
    R->>C: Deliver reply R-123
    C->>C: Ghép reply với request đang chờ
~~~

Nếu nhiều request đồng thời dùng chung reply queue, `correlationId` giúp bên yêu cầu phân biệt phản hồi. Một reply đến muộn sau timeout không nhất thiết còn request đang chờ để nhận kết quả.

### correlationId không phải traceId

Một `correlationId` có thể được dùng để **nhóm các log** của một luồng nghiệp vụ, nhưng nó không thay thế hoàn toàn chuẩn distributed tracing. Trong hệ thống có OpenTelemetry, **traceId** định danh một trace, **spanId** định danh một thao tác riêng trong trace; trace context còn mang thông tin phục vụ lấy mẫu và quan hệ cha-con.

| Thuộc tính | Chức năng chính | Phạm vi thông thường |
| --- | --- | --- |
| `messageId` | Nhận diện bản tin | Message hoặc lần publish theo quy ước |
| `correlationId` | Ghép request/reply hoặc nhóm các message liên quan | Một tương tác/yêu cầu |
| `eventId` | Nhận diện sự kiện nghiệp vụ để xử lý lặp an toàn | Vòng đời sự kiện |
| `traceId` | Liên kết các span xuyên dịch vụ | Một trace phân tán |
| `spanId` | Nhận diện một span riêng | Một thao tác trong trace |
| `orderId` / `jobId` | Chỉ đến thực thể miền nghiệp vụ | Vòng đời đơn hàng/tác vụ |

Không phải hệ thống nào cũng cần cả sáu trường. Tuy nhiên, nếu gộp hết chúng thành một chuỗi `id`, việc phân tích lỗi và kiểm soát trùng lặp sẽ trở nên mơ hồ.

## 5. traceId, spanId và W3C Trace Context

Trong distributed tracing, một HTTP request có thể tạo span ở API Gateway, rồi tiếp tục sang `Order Service`, publisher và consumer RabbitMQ. Khi có **ngữ cảnh truy vết được lan truyền**, công cụ quan sát có thể ghép các thao tác vào cùng một hành trình.

Một cách phổ biến để truyền ngữ cảnh là header chuẩn **W3C Trace Context**:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate:  <tùy chọn, nếu có>
~~~

Trong `traceparent`, phần 32 ký tự hex là **trace ID** và phần 16 ký tự hex là **parent span ID**; phần cuối là flags. Giá trị phải được sinh theo hệ thống tracing thực tế. **Không copy một traceparent cố định vào tất cả message production**, vì như vậy nhiều yêu cầu độc lập sẽ bị gán vào cùng trace giả.

Trong RabbitMQ AMQP 0-9-1, các giá trị này thường được mang qua **application headers** của message. Publisher dùng tracing SDK hoặc instrumentation để **inject** ngữ cảnh hiện tại, consumer **extract** từ message nhận được rồi tạo span xử lý. Không nên tự điền traceId giả và cho rằng đã có distributed tracing đầy đủ.

### Khi một sự kiện có nhiều consumer

Với exchange định tuyến đến nhiều queue, mỗi consumer là một nhánh xử lý độc lập. Hệ thống tracing có thể mô tả quan hệ qua parent/child hoặc **span links** tùy instrumentation và ngữ nghĩa công việc; điều quan trọng là metadata phải được **truyền cùng message** và consumer tạo span đúng ngữ cảnh. Khi trace bị ngắt ở bước consume, hãy kiểm tra instrumentation và header propagation trước khi tìm lỗi ở RabbitMQ routing.

**Bảo mật:** không nhét token truy cập, session ID, email, số điện thoại hoặc thông tin nhạy cảm vào `correlationId`, `messageId` hay trace headers. Các ID này thường xuất hiện trong log, dashboard, DLQ và hệ thống quan sát bên ngoài.

## 6. Ví dụ Java Client: gắn ID khi publish

Ví dụ dùng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`). Giả định exchange **orders.events** đã tồn tại trong vhost của connection. Đoạn mã này minh họa một publisher có thể tái sử dụng connection/channel trong phạm vi phù hợp; các import cần thiết được nêu đầy đủ.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

public class IdentifiedEventPublisher {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        // Thực tế eventId nên đến từ sự kiện/outbox đã được tạo.
        String eventId = UUID.randomUUID().toString();
        String messageId = UUID.randomUUID().toString();
        String orderId = "ORD-1001";
        String traceparent = System.getenv("TRACEPARENT"); // Có thể vắng mặt

        Map<String, Object> headers = new HashMap<>();
        headers.put("schemaVersion", 1);
        headers.put("eventId", eventId);
        if (traceparent != null && !traceparent.isBlank()) {
            // Chỉ minh họa propagation: SDK tracing nên inject giá trị hợp lệ.
            headers.put("traceparent", traceparent);
        }

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
            .messageId(messageId)
            .correlationId(orderId)  // Quy ước minh họa nhóm theo đơn hàng
            .type("order.created")
            .contentType("application/json")
            .contentEncoding("utf-8")
            .timestamp(Date.from(Instant.now()))
            .deliveryMode(2)         // Persistent message (cần queue phù hợp)
            .headers(headers)
            .build();

        String json = "{\"eventId\":\"" + eventId + "\","
            + "\"orderId\":\"" + orderId + "\"}";
        byte[] body = json.getBytes(StandardCharsets.UTF_8);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicPublish(
                "orders.events", "order.created", properties, body
            );
            System.out.printf(
                "published messageId=%s eventId=%s orderId=%s%n",
                messageId, eventId, orderId
            );
        }
    }
}
~~~

**Điểm cần phân biệt:**

- `messageId` và `correlationId` trong `BasicProperties` là **metadata AMQP**, không phải tên exchange hay routing key.
- Header `eventId` có thể hữu ích cho middleware hoặc log mà không cần giải mã body. Nếu có cả trong body và header, phải giữ chúng nhất quán.
- `correlationId(orderId)` ở đây chỉ là **quy ước minh họa liên kết các message về cùng đơn hàng**. Trong hệ thống request/reply, thường đặt correlationId bằng **requestId** thay vì orderId.
- `deliveryMode(2)` đánh dấu persistent message nhưng **không tự bảo đảm đã lưu an toàn** khi thiếu cấu hình queue và publisher confirm.
- Mẫu trên **chưa bật publisher confirms**; lệnh `basicPublish` trả về không có nghĩa consumer đã xử lý hoặc broker đã xác nhận bền vững. Bài về publisher confirms sẽ xử lý phần này.

Trong ứng dụng thực tế, nên tạo ID khi ghi sự kiện (ví dụ trong **transactional outbox**) rồi đưa ID vào lệnh publish. Nếu mỗi lần retry đều sinh một `eventId` mới, consumer không thể nhận biết đó vẫn là cùng sự kiện.

## 7. Ví dụ Java Client: đọc ID ở consumer

Để đọc metadata của một delivery, callback `DeliverCallback` truy cập `Delivery.getProperties()` và `Delivery.getEnvelope()`. Ví dụ:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;

// Giả định channel đã được tạo từ connection tới đúng vhost.
boolean autoAck = false;
DeliverCallback callback = (consumerTag, delivery) -> {
    String messageId = delivery.getProperties().getMessageId();
    String correlationId = delivery.getProperties().getCorrelationId();
    Object eventId = delivery.getProperties().getHeaders() == null
        ? null : delivery.getProperties().getHeaders().get("eventId");
    Object traceparent = delivery.getProperties().getHeaders() == null
        ? null : delivery.getProperties().getHeaders().get("traceparent");
    long deliveryTag = delivery.getEnvelope().getDeliveryTag();

    try {
        System.out.printf(
            "messageId=%s correlationId=%s eventId=%s traceparent=%s redelivered=%s%n",
            messageId, correlationId, eventId,
            traceparent, delivery.getEnvelope().isRedeliver()
        );

        // Xử lý nghiệp vụ + kiểm tra idempotency tại đây.
        processBusiness(delivery.getBody()); // Pseudocode: tự hiện thực
        channel.basicAck(deliveryTag, false);
    } catch (Exception ex) {
        // Ví dụ minh họa: không requeue ngay để tránh retry vô hạn.
        // Cần cấu hình DLX/DLQ phù hợp hoặc chiến lược retry có giới hạn.
        channel.basicNack(deliveryTag, false, false);
    }
};
channel.basicConsume("orders.notification", autoAck, callback, tag -> {});
~~~

**Mẫu consumer mang tính minh họa:** `processBusiness` là hàm nghiệp vụ do bạn tự định nghĩa. Khi thực hiện production, cần đảm bảo cơ chế ack/nack và thread/channel phù hợp với thư viện đang dùng, kiểm soát exception, retry và DLQ. Đặc biệt, nếu không có DLX thích hợp, `basicNack(..., requeue=false)` có thể khiến message bị loại bỏ.

`deliveryTag` chỉ có ý nghĩa **trên một channel và một lần delivery**. Nếu connection/channel được mở lại hoặc message bị giao lại, deliveryTag có thể khác; **không dùng deliveryTag làm khóa idempotency**. Cờ `redelivered` giúp chẩn đoán nhưng không đủ để xác định message đã tạo tác dụng nghiệp vụ hay chưa.

## 8. Spring AMQP: đặt và đọc message properties

Trong Spring AMQP, `RabbitTemplate` cho phép truyền `MessagePostProcessor` để bổ sung thuộc tính trước khi publish:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;
import java.util.UUID;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishOrderCreated(String orderId, String eventId) {
        String messageId = UUID.randomUUID().toString();
        rabbitTemplate.convertAndSend(
            "orders.events",
            "order.created",
            orderId,
            message -> {
                var properties = message.getMessageProperties();
                properties.setMessageId(messageId);
                properties.setCorrelationId(orderId);
                properties.setType("order.created");
                properties.setHeader("eventId", eventId);
                properties.setHeader("schemaVersion", 1);
                // Tracing SDK có thể inject traceparent/tracestate ở đây.
                return message;
            }
        );
    }
}
~~~

Ví dụ dùng payload chuỗi `orderId` cho gọn. Với message JSON, hãy cấu hình converter và schema/version tương ứng, tránh phụ thuộc việc consumer tự đoán kiểu của byte array. `RabbitTemplate` không mặc định thay bạn tạo một `eventId` bền vững xuyên qua retry.

Consumer đọc metadata bằng `org.springframework.amqp.core.Message`:

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventConsumer {
    @RabbitListener(queues = "orders.notification")
    public void handle(Message message) {
        MessageProperties p = message.getMessageProperties();
        String messageId = p.getMessageId();
        String correlationId = p.getCorrelationId();
        Object eventId = p.getHeaders().get("eventId");
        Object traceparent = p.getHeaders().get("traceparent");

        System.out.printf(
            "messageId=%s correlationId=%s eventId=%s traceparent=%s%n",
            messageId, correlationId, eventId, traceparent
        );
        // Kiểm tra ID hợp lệ, idempotency rồi xử lý nghiệp vụ.
        // Ném exception nếu xử lý thất bại để container xử lý theo policy.
    }
}
~~~

Ở cấu hình listener container với acknowledgement mode **AUTO**, Spring AMQP thường ack sau khi listener kết thúc thành công; nếu listener ném exception, kết quả retry/reject/requeue phụ thuộc cấu hình. **Việc log ra messageId hoặc correlationId không thay thế consumer acknowledgement.**

### Spring CorrelationData khác với AMQP correlationId

Tên gần giống nhau nhưng dùng ở hai cấp:

- **`MessageProperties.correlationId`:** một property được truyền **bên trong message AMQP**, thường dùng để ghép request/reply hoặc liên hệ luồng nghiệp vụ.
- **`CorrelationData` của Spring AMQP:** một đối tượng **phía publisher** giúp ứng dụng ghép kết quả publisher confirm (và thông tin return tùy cấu hình) với lần publish tương ứng; nó không mặc nhiên là trường `correlationId` trong AMQP BasicProperties.

Ví dụ khi bật correlated publisher confirms trên `RabbitTemplate`:

~~~java
import org.springframework.amqp.rabbit.connection.CorrelationData;
import java.util.UUID;

String publishAttemptId = UUID.randomUUID().toString();
CorrelationData data = new CorrelationData(publishAttemptId);

rabbitTemplate.convertAndSend(
    "orders.events", "order.created", "ORD-1001", data
);

// Tùy phiên bản Spring AMQP, dùng callback/future của CorrelationData
// để nhận publisher confirm và kết hợp với publishAttemptId.
~~~

`publishAttemptId` phục vụ kiểm tra một **lần publish**. Nếu dùng cùng chuỗi cho messageId/correlationId ở một ứng dụng cụ thể, đó là **quy ước chủ động**, không nên coi là việc framework luôn tự đồng bộ các trường này.

## 9. Request/reply: tương quan phản hồi đúng yêu cầu

Ở mức AMQP 0-9-1, cách triển khai RPC thông thường là publisher đặt cả `replyTo` và `correlationId`. Consumer trả lời tới địa chỉ `replyTo` và **sao chép `correlationId` từ request sang reply**.

~~~java
// Request publisher (minh họa BasicProperties):
String requestId = UUID.randomUUID().toString();
AMQP.BasicProperties requestProps = new AMQP.BasicProperties.Builder()
    .messageId(UUID.randomUUID().toString())
    .correlationId(requestId)
    .replyTo("pricing.reply.q")
    .build();

channel.basicPublish(
    "pricing.requests", "calculate.price",
    requestProps, requestBody
);

// Phía replier, sau khi xử lý request:
AMQP.BasicProperties replyProps = new AMQP.BasicProperties.Builder()
    .messageId(UUID.randomUUID().toString())
    .correlationId(request.getProperties().getCorrelationId())
    .build();
channel.basicPublish(
    "", request.getProperties().getReplyTo(),
    replyProps, replyBody
);
~~~

Đoạn mã là **ví dụ lõi**: `request`, `requestBody`, `replyBody` và channel là những giá trị được cung cấp bởi chương trình ứng dụng; reply queue `pricing.reply.q` phải tồn tại và đường định tuyến phải hợp lệ. Code production cần xử lý request hết hạn, reply đến muộn, queue không tồn tại, quyền publish reply, retry và idempotency.

Một triển khai khác là **direct reply-to** của RabbitMQ (thường có tên `amq.rabbitmq.reply-to`), không cần một reply queue thông thường được ứng dụng tự tạo. Lựa chọn này có đặc điểm và giới hạn riêng; vẫn phải tương quan request và reply ở mức ứng dụng/framework.

**Spring AMQP** cung cấp `RabbitTemplate.convertSendAndReceive(...)` để hỗ trợ cơ chế request/reply, có thể tự xử lý phần thiết lập correlation/reply theo cách tương thích với phiên bản và cấu hình. Khi dùng API đó, tránh tùy tiện ghi đè correlation ID do template quản lý, vì có thể làm hỏng quá trình ghép phản hồi.

## 10. Truy vết luồng message trong logs

Một log tốt cần giúp trả lời: **message nào**, **sự kiện nào**, **đang ở bước nào**, **thuộc trace nào**, **đã xử lý ra sao**. Có thể sử dụng structured logging:

~~~json
{
  "timestamp": "2026-11-28T04:10:15Z",
  "service": "notification-service",
  "operation": "consume.order-created",
  "vhost": "orders-prod",
  "queue": "orders.notification",
  "messageId": "msg-6b42",
  "eventId": "evt-7f4c",
  "correlationId": "req-726b",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "orderId": "ORD-1001",
  "attempt": 2,
  "result": "retry-scheduled"
}
~~~

Đây là **ví dụ định dạng log ứng dụng**, không phải cấu trúc log mà RabbitMQ tự sinh. Trường `attempt` phải được đo/duy trì bởi hệ thống retry; không suy ra chính xác từ cờ `redelivered` hoặc một deliveryTag.

### Các điểm nên ghi nhận

| Điểm xử lý | Nên log hoặc đo |
| --- | --- |
| Publisher chuẩn bị message | `eventId`, `messageId`, loại sự kiện, exchange, routing key, vhost |
| Broker confirm/return | Kết quả confirm/return, ID lần publish tương ứng |
| Consumer nhận message | Queue, `messageId`, `eventId`, `correlationId`, trace context, thời điểm nhận |
| Consumer xử lý xong | Thời gian xử lý, thành công/thất bại, ID, phiên bản schema |
| Retry | ID ổn định, số lần thử do ứng dụng quản lý, lỗi đã phân loại, thời điểm thử lại |
| DLQ | Queue gốc, lý do dead-letter nếu có, số lần dead-letter và ID để điều tra |
| Replay thủ công | ID ban đầu và ID của lần replay, người/quy trình thực hiện, kết quả |

Để điều tra nhiều phiên bản triển khai, nên ghi thêm **tên service**, **environment**, **version/build**, **vhost**, **queue**, **exchange** và **routing key**. Một queue tên `orders.notification` có thể tồn tại ở nhiều vhost; chỉ lưu tên queue là chưa đủ.

### Không gán toàn bộ ngữ nghĩa cho broker log

RabbitMQ biết exchange, queue, message properties và delivery, nhưng **không tự hiểu** “đơn hàng đã thanh toán”, “email đã gửi thành công” hay “sự kiện này là bản sao nghiệp vụ”. Những kết luận đó phải đến từ consumer, database, hệ thống tracing và các hợp đồng dữ liệu đã định nghĩa.

## 11. Truy vết xuyên retry, DLQ và republish

Một message có thể qua chuỗi:

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant E as orders.events
    participant Q as notification.q
    participant C as Consumer
    participant D as notification.dlq
    P->>E: Publish eventId=E1, messageId=M1
    E->>Q: Route E1
    Q->>C: Deliver E1 (lần 1)
    C-->>Q: Nack theo chính sách retry
    Q->>C: Có thể redeliver E1
    C-->>Q: Reject/dead-letter sau giới hạn
    Q->>D: Dead-letter E1
    Note over D: Kiểm tra ID và nguyên nhân trước khi replay
~~~

Khi RabbitMQ dead-letter, một số metadata có thể thay đổi và header như `x-death` có thể được thêm/cập nhật để ghi nhận lịch sử dead-letter. Header này giúp điều tra, nhưng **không nên coi nó là bộ đếm retry nghiệp vụ chung cho mọi kiểu retry**: retry được ứng dụng thực hiện bằng publish mới, TTL+DLX hoặc thay đổi topology có thể cho kết quả khác nhau.

Nếu một tool đọc DLQ rồi publish lại sự kiện vào exchange gốc:

- Giữ **`eventId` gốc** khi vẫn đang xử lý cùng sự kiện nghiệp vụ.
- Giữ hoặc tạo lại `messageId` theo quy ước; nếu tạo mới, log **`originalMessageId`** và **`replayMessageId`** để liên kết hai lần vận chuyển.
- Ghi lý do replay và số lần thử; kiểm tra idempotency và phiên bản schema.
- Không giả định `correlationId` của một request/reply cũ vẫn có requester đang chờ. Reply cũ có thể đã hết hạn.
- Tạo span tracing mới hoặc span link phù hợp với hệ thống observability, thay vì tùy tiện kéo dài một trace đã kết thúc vô hạn.

Khi chọn **quorum queue** hoặc nhiều consumer chia tải, những thông tin này càng hữu ích vì message có thể được giao lại sau lỗi node, mất kết nối hoặc consumer thất bại. Tăng độ bền của queue **không loại bỏ nhu cầu idempotency**.

## 12. Định danh và xử lý trùng lặp (idempotency)

RabbitMQ thường được sử dụng với mô hình **at-least-once delivery** khi publisher/consumer áp dụng confirm và acknowledgement phù hợp. Một message có thể đến nhiều lần, chẳng hạn consumer đã ghi dữ liệu thành công nhưng mất connection trước khi ack.

Nếu consumer chỉ kiểm tra `messageId` rồi gọi một dịch vụ thanh toán trước khi ghi dấu, hai lần delivery song song vẫn có thể thực hiện cùng nghiệp vụ. Cần **kết hợp kiểm tra ID với cập nhật dữ liệu theo nguyên tắc nguyên tử**, hoặc dùng cơ chế khóa/ràng buộc phù hợp với nghiệp vụ.

Ví dụ bảng ghi nhận event đã xử lý trong PostgreSQL:

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Với một consumer xử lý thay đổi dữ liệu **trong cùng database**, có thể thực hiện trong một transaction:

1. Tìm cách `INSERT` cặp `(consumer_name, event_id)` với ràng buộc duy nhất.
2. Nếu cặp đã tồn tại, coi đó là sự kiện đã xử lý theo hợp đồng và bỏ qua tác dụng nghiệp vụ trùng.
3. Nếu insert thành công, thực hiện thay đổi nghiệp vụ **trong cùng transaction**.
4. Commit transaction, sau đó mới ack message.

Ví dụ câu lệnh idempotency PostgreSQL:

~~~sql
INSERT INTO processed_events (consumer_name, event_id)
VALUES ('inventory-reserver', 'evt-7f4c')
ON CONFLICT DO NOTHING
RETURNING event_id;
~~~

Nếu có hàng trả về, ứng dụng đang sở hữu lượt xử lý mới; nếu không, sự kiện đã có dấu xử lý. **Không commit riêng dấu `processed_events` trước khi công việc nghiệp vụ thành công**: làm vậy có thể khiến lần retry sau bỏ qua một công việc chưa hoàn tất. Nếu tác vụ gọi email, HTTP API hoặc thanh toán ngoài transaction database, cần thiết kế idempotency key ở dịch vụ đích, outbox hoặc quy trình bù trừ phù hợp.

**Lựa chọn khóa:** `eventId` ổn định theo sự kiện nghiệp vụ thường thích hợp hơn `deliveryTag` và nhiều khi hơn `messageId`. Việc thêm `consumer_name` vào khóa cho phép các chức năng độc lập (notification, analytics, inventory) xử lý cùng event theo mục đích riêng.

## 13. Định danh có ảnh hưởng tới publisher confirm và consumer ack không?

Ba cơ chế có phạm vi khác nhau:

| Cơ chế | ID liên quan | Nó thực sự xác nhận điều gì? |
| --- | --- | --- |
| **Publisher confirm** | Sequence number trên publishing channel; hoặc `CorrelationData` do Spring quản lý | Broker xác nhận lần publish theo cơ chế confirm |
| **Consumer acknowledgement** | `deliveryTag` trên channel của consumer | Consumer đã báo broker rằng delivery được xử lý theo chính sách của ứng dụng |
| **messageId/correlationId/eventId/traceId** | Thuộc tính hoặc dữ liệu do ứng dụng quản lý | Giúp định danh, ghép luồng, theo dõi và xử lý trùng |

`deliveryTag` có phạm vi trên **channel của consumer**, không phải ID toàn cục của message. `publish sequence number` có phạm vi trên **channel của publisher**, không phải `messageId`. Một sequence number confirm không thể dùng để ack delivery ở consumer.

Nếu publisher timeout khi chờ confirm, kết quả publish có thể **không chắc chắn**: broker đã nhận nhưng confirm về trễ hoặc mất kết nối. Khi publish lại cần bảo toàn `eventId` và thiết kế idempotent. Khi consumer ack sau khi lưu nghiệp vụ mà ack bị mất, message có thể được giao lại; ID giúp nhận ra lần xử lý lặp.

## 14. Hợp đồng dữ liệu nên quy định những trường nào?

Một đề xuất thực tế cho sự kiện gửi qua RabbitMQ:

| Trường | Vị trí khuyến nghị | Ý nghĩa / quy tắc |
| --- | --- | --- |
| `messageId` | AMQP message property | Do publisher gán; quy định tính ổn định qua retry |
| `eventId` | Body; có thể lặp lại ở header | ID bất biến của một sự kiện nghiệp vụ |
| `eventType` | Body hoặc property `type` | Chẳng hạn `order.created` |
| `schemaVersion` | Body/header | Giúp consumer xử lý thay đổi schema |
| `occurredAt` | Body | Thời gian sự kiện nghiệp vụ xảy ra |
| `orderId`/`jobId` | Body | ID của đối tượng miền nghiệp vụ |
| `correlationId` | AMQP property khi cần | Ghép request/reply hoặc liên kết một chuỗi công việc |
| `traceparent`/`tracestate` | AMQP headers | Ngữ cảnh tracing để tiếp tục trace/span |
| `causationId` | Body/header nếu có thiết kế | ID sự kiện/lệnh đã gây ra sự kiện hiện tại |

**`correlationId` và `causationId` khác nhau:** correlation nhóm nhiều hoạt động thuộc một tương tác; causation mô tả mối quan hệ “A gây ra B”. Chúng có thể trùng trong một trường hợp cụ thể nhưng không đồng nghĩa.

Ví dụ body sự kiện:

~~~json
{
  "eventId": "evt-7f4c",
  "eventType": "order.created",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T04:00:00Z",
  "orderId": "ORD-1001",
  "customerReference": "CUST-0042"
}
~~~

Không tự động đưa tất cả dữ liệu đơn hàng hoặc hồ sơ khách hàng vào mọi message. Tối thiểu hóa payload và metadata, hạn chế thông tin nhạy cảm ở header vì chúng có thể được lưu hoặc xuất sang nhiều hệ thống quan sát.

## 15. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra hoặc khắc phục |
| --- | --- | --- |
| Log consumer không có `messageId` | Publisher không gán property; converter bỏ sót metadata | Kiểm tra `BasicProperties`/Spring `MessageProperties`; xử lý trường vắng mặt |
| Một sự kiện có nhiều `messageId` | Retry/republish tạo lần publish mới | Kiểm tra `eventId` ổn định và chính sách đánh ID |
| Reply đến nhưng không khớp request | Reply thiếu hoặc đổi `correlationId`; requester đã timeout | Kiểm tra `replyTo`, correlation và lifecycle request |
| Publisher nhận confirm nhưng consumer không xử lý | Có thể chưa được route, queue backlog hoặc consumer lỗi | Kiểm tra binding, mandatory/returns, queue và consumer |
| Tracing bị đứt ở RabbitMQ | Không inject/extract `traceparent` hoặc thiếu instrumentation | Kiểm tra headers và span context tại publisher/consumer |
| Consumer tạo side effect hai lần | Redelivery, retry và thiếu idempotency | Dùng eventId ổn định, unique constraint/khóa nghiệp vụ |
| Log nhầm sang môi trường khác | Chỉ ghi queue name, thiếu vhost/cluster | Ghi broker/vhost/queue/exchange, phiên bản ứng dụng |
| Replay DLQ không liên kết được log gốc | ID bị thay mà không ghi original ID | Lưu `originalMessageId`/`eventId` và audit replay |
| Lộ dữ liệu cá nhân trong dashboard | Dùng email/điện thoại làm correlation ID | Chuyển sang ID opaque, lọc và hạn chế retention log |

### Quy trình điều tra một message thất bại

1. Tìm **eventId** hoặc **messageId** từ log producer hoặc cơ sở dữ liệu outbox.
2. Xác định exchange, routing key, vhost và thời gian publish; xem publisher confirm và publisher return nếu có.
3. Đối chiếu queue, backlog, thời gian delivery, log consumer theo cùng ID.
4. Xác định đã ack, nack/requeue, retry hay chuyển DLQ; đọc lý do lỗi cùng lịch sử dead-letter nếu có.
5. Nếu có `traceId`, mở trace để xem bước xử lý nào chậm/lỗi; nhớ rằng một số span có thể thiếu nếu propagation chưa thiết lập.
6. Nếu cần replay, xác minh event chưa được áp dụng nghiệp vụ hoặc consumer có cơ chế idempotency và ghi lại quyết định replay.

## 16. Thực hành nhỏ: theo dấu hai bản tin cùng một sự kiện

**Mục tiêu:** phân biệt event ID ổn định với message ID của từng lần publish.

1. Tạo một event `order.created` với `eventId = E-1001`, `orderId = ORD-1001`.
2. Publish một message với `messageId = M-1`, `correlationId = REQ-9`, body chứa `eventId = E-1001`.
3. Cố ý mô phỏng publisher không nhận được confirm (trong môi trường lab) và publish lại **cùng event** với `messageId = M-2`, `eventId = E-1001`.
4. Cho consumer log `messageId`, `correlationId`, `eventId` và xử lý theo unique key `(consumer_name, eventId)`.
5. Quan sát: hai bản tin vận chuyển có thể khác `messageId`, nhưng consumer chỉ áp dụng sự kiện `E-1001` một lần nếu cơ chế idempotency đúng.
6. Thử request/reply với hai `correlationId` khác nhau và gửi reply đảo thứ tự; xác minh requester vẫn ghép được đúng phản hồi.
7. Nếu có tracing, bật instrumentation và kiểm tra `traceparent` được đưa vào headers và consumer đã tạo span xử lý.

**Không mô phỏng lỗi trên production**. Có thể thực hiện trong một vhost lab riêng, tránh tác động hàng đợi nghiệp vụ thật.

## 17. Câu hỏi tự đánh giá

1. RabbitMQ có bắt buộc mọi publisher phải gửi `messageId` không? Broker có tự loại bỏ message trùng `messageId` không?
2. Một sự kiện nghiệp vụ được publish lại ba lần. Nên giữ nguyên ID nào để consumer xử lý idempotent? Vì sao?
3. `correlationId` và `replyTo` phối hợp ra sao trong RPC qua RabbitMQ? Điều gì xảy ra nếu reply đến sau timeout?
4. Vì sao `deliveryTag` không thích hợp làm định danh toàn cục hoặc khóa chống trùng?
5. `CorrelationData` trong Spring AMQP có luôn tương đương property `correlationId` của message không?
6. Có `traceId` trong log publisher nhưng consumer không có: cần kiểm tra những bước nào?
7. Khi một message chuyển vào DLQ rồi được republish, cần giữ và ghi lại những ID nào để điều tra được nguồn gốc?
8. Nếu consumer ghi `processed_events` thành công nhưng thao tác nghiệp vụ thất bại, thiết kế idempotency đã đúng chưa? Cần điều chỉnh transaction thế nào?

### Ghi nhớ

**`messageId` nhận diện thông điệp, `correlationId` liên kết những thông điệp liên quan hoặc ghép request/reply, `eventId` nhận diện sự kiện nghiệp vụ, còn `traceId`/`spanId` phục vụ distributed tracing.** RabbitMQ AMQP 0-9-1 cho phép mang chúng trong message properties, application headers và body; ứng dụng phải tự đặt, lan truyền và diễn giải nhất quán. Những ID này giúp tìm lỗi, xử lý retry/DLQ và xây dựng idempotency, nhưng không thay thế publisher confirms, consumer acknowledgements, bảo đảm định tuyến, chính sách queue hoặc quan sát và bảo mật hạ tầng.
