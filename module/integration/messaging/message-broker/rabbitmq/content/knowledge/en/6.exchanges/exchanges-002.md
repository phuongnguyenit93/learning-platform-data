# Default exchange và cơ chế định tuyến theo tên queue trong RabbitMQ

## 1. Mục tiêu bài học

Trong RabbitMQ, **publisher gửi thông điệp tới exchange**, còn exchange quyết định thông điệp đi đến queue nào. Tuy nhiên, nhiều ví dụ Java hoặc Spring AMQP chỉ cần gọi `basicPublish("", queueName, ...)` hoặc `convertAndSend(queueName, message)` mà vẫn gửi được thông điệp. Cơ chế đứng sau là **default exchange**.

Bài thuộc chương **Exchange** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Sau bài này, bạn có thể:

- Giải thích vì sao publisher có thể “gửi trực tiếp vào queue” dù AMQP 0-9-1 vẫn dùng exchange.
- Xác định **tên exchange**, **routing key** và **binding key** khi sử dụng default exchange.
- Dự đoán thông điệp sẽ đi đến queue nào, và điều gì xảy ra nếu queue không tồn tại.
- Viết ví dụ gửi/nhận với RabbitMQ Java client và Spring AMQP.
- Phân biệt default exchange với **direct exchange tự khai báo**, biết khi nào nên chuyển sang mô hình exchange và binding tường minh.
- Liên hệ định tuyến với publisher confirms, consumer acknowledgements, retry, dead-letter, giới hạn tải và bảo mật khi đưa ứng dụng vào vận hành.

Ví dụ xuyên suốt: **Order Service** tạo thông điệp `order.created`, muốn chuyển việc xử lý sang **Billing Service** qua queue tên `billing.orders.q`. Phương án đơn giản nhất là dùng default exchange với routing key **đúng bằng** `billing.orders.q`.

> Bài dùng giao thức **AMQP 0-9-1**. Các API `basicPublish`, `queueDeclare` và `RabbitTemplate` thuộc RabbitMQ Java client/Spring AMQP. Các giao thức như AMQP 1.0, MQTT, STOMP và RabbitMQ Streams có mô hình API riêng.

## 2. Default exchange là gì?

**Default exchange** là một **direct exchange đặc biệt**, được RabbitMQ tạo sẵn trong từng virtual host (vhost). Theo AMQP 0-9-1, nó có ba đặc tính quan trọng:

1. **Luôn có sẵn**: ứng dụng không cần gọi `exchangeDeclare` để tạo.
2. **Tên exchange là chuỗi rỗng** `""` trong lời gọi publish. Đây là tên thực tế ở API, không phải chữ `default`, `amq.direct` hay tên queue.
3. **Mỗi queue vừa được khai báo sẽ tự có binding tới default exchange**, với **binding key đúng bằng tên queue**.

Ví dụ, sau khi tạo queue `billing.orders.q`, RabbitMQ cung cấp đường định tuyến tương đương:

```text
Exchange:     ""                (default exchange, type direct)
Binding key:  "billing.orders.q"
Destination:  queue "billing.orders.q"
```

Publisher gửi tới exchange `""` với routing key `"billing.orders.q"` thì message được định tuyến đến queue `billing.orders.q`. Exchange vẫn tồn tại và thực hiện định tuyến ở bên trong broker; publisher **không kết nối trực tiếp vào queue**.

```mermaid
flowchart LR
    P["Order Service<br/>publisher"] -->|"basicPublish(exchange = \"\",<br/>routingKey = \"billing.orders.q\")"| E["Default exchange<br/>name = \"\"<br/>type = direct"]
    E -->|"implicit binding key<br/>billing.orders.q"| Q["billing.orders.q<br/>queue"]
    Q -->|"deliver"| C["Billing Service<br/>consumer"]
```

Đây là cách diễn đạt kỹ thuật đầy đủ của câu “gửi thẳng tới queue”: **gửi qua default exchange, sử dụng tên queue làm routing key**.

### Phân biệt bốn tên thường thấy

| Tên/giá trị | Thuộc thành phần nào? | Ví dụ | Tác dụng |
| --- | --- | --- | --- |
| `exchange` | Đích publish của AMQP | `""` | Chọn default exchange |
| `routingKey` | Tham số của `basic.publish` | `billing.orders.q` | Được so với binding key |
| `bindingKey` | Khóa liên kết exchange → queue | `billing.orders.q` (tự có) | Quy tắc khớp **chính xác** của direct exchange |
| `queueName` | Tên queue trên broker | `billing.orders.q` | Đích lưu/phân phối thông điệp |

Đối với default exchange, **routing key trùng tên queue** vì binding key được RabbitMQ tạo ra theo cách đó. Với các exchange khác, routing key và tên queue **không nhất thiết giống nhau**.

## 3. Quy tắc định tuyến: so khớp chính xác tên queue

Giả sử trong cùng một vhost đã có ba queue:

```text
billing.orders.q
shipping.orders.q
audit.events.q
```

Mỗi queue có một liên kết tự động tới default exchange:

```mermaid
flowchart LR
    X["Default exchange<br/>name = \"\""]
    X -->|"billing.orders.q"| B["billing.orders.q"]
    X -->|"shipping.orders.q"| S["shipping.orders.q"]
    X -->|"audit.events.q"| A["audit.events.q"]
```

Kết quả định tuyến sẽ như sau:

| Routing key khi publish vào `""` | Đích nhận | Tại sao? |
| --- | --- | --- |
| `billing.orders.q` | Queue `billing.orders.q` | Tên khớp binding key tự động |
| `shipping.orders.q` | Queue `shipping.orders.q` | Tên khớp binding key tự động |
| `audit.events.q` | Queue `audit.events.q` | Tên khớp binding key tự động |
| `billing.orders` | **Không có queue nào**, nếu không có queue đúng tên này | Không khớp `billing.orders.q` |
| `orders.*` | **Không có queue nào**, trừ khi queue thực sự có tên `orders.*` | Default exchange là **direct**, không phải topic |
| `order.created` | Queue `order.created`, **nếu** queue này tồn tại | Không định tuyến theo ý nghĩa sự kiện |

Không có wildcard `*` hoặc `#` theo ngữ nghĩa topic khi gửi qua default exchange. Routing key được xem như **một chuỗi cần khớp chính xác** với tên queue. Nó cũng không kiểm tra `BasicProperties.type`, `messageId` hoặc nội dung JSON để quyết định đích.

### Tạo queue là lúc binding tự xuất hiện

Trong Java client:

```java
channel.queueDeclare("billing.orders.q", true, false, false, null);
```

Sau khi khai báo thành công, queue này có đường định tuyến qua default exchange **mà không cần thêm** `queueBind(...)`.

Điều này đúng cho queue có tên được ứng dụng chọn và cả queue có tên do RabbitMQ sinh ra. Với queue server-named:

```java
String generatedName = channel.queueDeclare(
        "", false, true, true, null).getQueue();

channel.basicPublish("", generatedName, null, "hello".getBytes());
```

RabbitMQ trả về tên queue thực tế; publisher dùng **chính giá trị trả về** làm routing key. Queue exclusive/auto-delete trong ví dụ trên có vòng đời tạm và không phù hợp để lưu dữ liệu bền vững sau khi connection kết thúc.

### Mỗi vhost có default exchange riêng

Vhost `/` và vhost `/orders` là hai không gian topology độc lập. Nếu `billing.orders.q` chỉ được khai báo trong `/orders` thì publisher đang kết nối vhost `/` **không thể gửi tới queue đó** qua default exchange của `/`.

```text
Vhost "/"                       Vhost "/orders"
  exchange ""                      exchange ""
  queue "audit.events.q"           queue "billing.orders.q"
```

Không có đường đi tự động xuyên vhost. Địa chỉ mạng broker, quyền truy cập, virtual host và tên queue đều cần đúng khi cấu hình publisher/consumer.

## 4. Default exchange có phải direct exchange thông thường không?

Về **quy tắc so khớp routing key**, default exchange là direct exchange. Nhưng cách quản lý binding khác với direct exchange do ứng dụng tạo:

| Đặc điểm | Default exchange `""` | Direct exchange đặt tên, ví dụ `orders.direct` |
| --- | --- | --- |
| Được tạo sẵn | **Có** trong mỗi vhost | Phải được khai báo hoặc triển khai bằng công cụ quản trị |
| Tên | Chuỗi rỗng `""` | Tên do ứng dụng chọn |
| Loại | `direct` | `direct` |
| Binding tới queue | **Tự động** theo tên queue | **Khai báo tường minh** với binding key |
| Có thể thêm/xóa binding bằng API | Không dùng bind/unbind thủ công với default exchange; RabbitMQ từ chối thao tác này | Có thể `queueBind`/`queueUnbind` theo quyền |
| Routing key phải bằng tên queue | **Có** để đi theo binding tự động | **Không**: có thể dùng `orders.created` để đến `billing.orders.q` |
| Dùng cho nhiều subscriber độc lập | Mỗi subscriber cần biết rõ queue đích hoặc publisher gửi nhiều lần | Một publish có thể đến nhiều queue được bind trùng key |
| Mức độ gắn kết publisher với topology | Publisher cần biết tên queue | Publisher có thể chỉ biết exchange/routing key logic |

**Lưu ý:** Không gọi `channel.exchangeDeclare("", "direct", ...)`, `channel.queueBind(queue, "", key)` hoặc `queueUnbind(..., "", ...)` để quản lý default exchange. Broker đã quản lý exchange và binding tự động. RabbitMQ không cho thao tác bind/unbind trực tiếp với default exchange.

Nếu cần điều khiển binding bằng code, cấu hình policy hoặc mô hình nhiều đích, hãy dùng exchange có tên riêng.

### Default exchange không giống `amq.direct`

RabbitMQ cũng tạo sẵn một số exchange hệ thống như `amq.direct`, `amq.fanout`, `amq.topic`. Chúng **khác** default exchange `""`. Không thay `""` bằng `"amq.direct"` nếu chưa tự cấu hình binding phù hợp cho đích mong muốn.

## 5. Khi tên queue sai hoặc queue chưa tồn tại

Đây là điểm quan trọng nhất khi dùng default exchange: **publisher gửi được tới exchange `""` không có nghĩa message đã vào một queue**.

Giả sử queue tồn tại là `billing.orders.q`, nhưng publisher gửi:

```java
channel.basicPublish(
        "", "billing.order.q", null, payload); // Sai: thiếu 's'
```

Không có binding tự động nào khớp routing key `billing.order.q`. Message trở thành **unroutable** (không định tuyến được).

### 5.1. Mặc định: `mandatory=false`

Với publish AMQP 0-9-1 bình thường, `mandatory` mặc định là `false`. Nếu không có queue phù hợp, broker **loại bỏ thông điệp** theo ngữ nghĩa mặc định, trừ khi exchange có tuyến xử lý thay thế áp dụng được.

Điều này có nghĩa:

- Lệnh `basicPublish` ở Java có thể trả về thành công ở phía client.
- Publisher có thể nhận **publisher confirm ACK** từ broker, ngay cả khi message không tới queue nào.
- Consumer sẽ không có message để xử lý.

Do đó, **publisher confirm không tự chứng minh rằng message đã được định tuyến tới một queue**.

### 5.2. Yêu cầu trả lại bằng `mandatory=true`

Khi publish với `mandatory=true`, RabbitMQ phát **`basic.return`** nếu không queue nào nhận message; client cần đăng ký listener/callback để nhận thông tin.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ default exchange
    participant Q as billing.orders.q
    P->>B: basic.publish(exchange="",<br/>routingKey="billing.order.q", mandatory=true)
    B--xQ: Không có binding khớp tên queue
    B-->>P: basic.return (NO_ROUTE, payload)
    B-->>P: publisher confirm basic.ack
    Note over P: ACK xác nhận broker xử lý publish<br/>không có nghĩa message đã tới queue
```

Với publisher confirms đang bật, nếu một publish `mandatory=true` không định tuyến được, broker gửi `basic.return` **trước** publisher confirm tương ứng. Client nên phối hợp cả callback returns và confirm tracking để xử lý tình huống thất bại khi route.

**Đừng gửi lại vô hạn cùng một routing key sai**: nếu queue không tồn tại, retry lặp lại vẫn thất bại. Thường cần sửa topology/tên queue, cảnh báo vận hành hoặc ghi vào luồng lưu lỗi phù hợp.

### 5.3. Publish tới exchange không tồn tại là lỗi khác

- **Exchange `""` luôn được RabbitMQ cung cấp** trong vhost, nên không gặp lỗi “exchange không tồn tại” khi chọn đúng tên rỗng.
- **Exchange đặt tên nhưng chưa khai báo** là trường hợp khác: publish tới nó thường gây **channel error** và channel bị đóng.
- **Exchange có thật nhưng routing key không khớp binding** là lỗi định tuyến; channel có thể vẫn hoạt động, trong khi message bị return/drop tùy `mandatory`.

Phân biệt ba trường hợp này giúp chẩn đoán chính xác thay vì chỉ nói “RabbitMQ không nhận message”.

## 6. Ví dụ Java client: publish qua default exchange

Ví dụ dùng `com.rabbitmq:amqp-client`, Java 17 trở lên và RabbitMQ chạy tại `localhost:5672`. Có thể bổ sung dependency sau vào Maven (phiên bản mang tính minh họa, hãy dùng phiên bản tương thích dự án):

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Tạo lớp `DefaultExchangeDemo` với mã sau:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.MessageProperties;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class DefaultExchangeDemo {
    private static final String QUEUE = "demo.default.orders.q";
    private static final String MISSING_QUEUE = "demo.default.missing.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        // Nếu lab có user/vhost riêng, thêm setUsername,
        // setPassword và setVirtualHost tương ứng.

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // 1. Tạo queue bền vững. RabbitMQ tự tạo binding
            //    default exchange "" -> tên queue làm binding key.
            channel.queueDeclare(QUEUE, true, false, false, null);

            // 2. Bật publisher confirms và theo dõi returns.
            channel.confirmSelect();
            CountDownLatch returned = new CountDownLatch(1);
            channel.addReturnListener(
                    (replyCode, replyText, exchange, routingKey,
                     properties, body) -> {
                        System.out.println(
                                "RETURN code=" + replyCode
                                + ", reason=" + replyText
                                + ", exchange='" + exchange + "'"
                                + ", routingKey=" + routingKey);
                        returned.countDown();
                    }
            );

            // 3. Gửi qua default exchange; routing key = tên queue.
            String payload = "order-created:ORD-1042";
            channel.basicPublish(
                    "", QUEUE, true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    payload.getBytes(StandardCharsets.UTF_8));

            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Publish confirmed to routingKey=" + QUEUE);

            // 4. Lấy message từ queue để minh họa đích nhận.
            //    Trong dịch vụ thật, consumer nên đăng ký basicConsume.
            GetResponse delivery = channel.basicGet(QUEUE, false);
            if (delivery == null) {
                throw new IllegalStateException(
                        "Expected message in " + QUEUE);
            }

            String received = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
            System.out.println("Received body=" + received);
            System.out.println("Delivery exchange='"
                    + delivery.getEnvelope().getExchange() + "'");
            System.out.println("Delivery routingKey="
                    + delivery.getEnvelope().getRoutingKey());

            // Manual acknowledgement sau khi xử lý thành công.
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);

            // 5. Thử publish vào tên queue không tồn tại.
            //    KHÔNG khai báo MISSING_QUEUE trong thí nghiệm này.
            channel.basicPublish(
                    "", MISSING_QUEUE, true,
                    MessageProperties.PERSISTENT_TEXT_PLAIN,
                    "unroutable".getBytes(StandardCharsets.UTF_8));

            // Broker có thể ACK publish dù nó vừa basic.return.
            channel.waitForConfirmsOrDie(5_000);

            if (!returned.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Expected basic.return: verify that "
                        + MISSING_QUEUE + " does not exist");
            }
        }
    }
}
```

### Giải thích từng bước

1. **`queueDeclare(QUEUE, true, false, false, null)`** tạo queue durable, không exclusive và không auto-delete. Binding tự động tới default exchange xuất hiện cùng queue.
2. **`channel.basicPublish("", QUEUE, true, ...)`** chọn default exchange (chuỗi rỗng), routing key là tên queue, `mandatory=true`.
3. **`MessageProperties.PERSISTENT_TEXT_PLAIN`** đặt chế độ persistent cho message; kết hợp queue durable và publisher confirms để hỗ trợ độ bền. Điều này **chưa xác nhận consumer đã xử lý**.
4. **`basicGet(..., false)`** lấy message không tự ack; `basicAck` cho phép broker loại message sau khi xử lý.
5. **`delivery.getEnvelope().getExchange()`** giúp quan sát exchange thực tế trong delivery; khi đi qua default exchange, giá trị là `""`.
6. **`MISSING_QUEUE`** cố ý khác queue đang tồn tại. Broker gửi `basic.return`; lệnh chờ confirm sau đó vẫn có thể thành công vì publish đã được broker xử lý.

**Kết quả kỳ vọng** (rút gọn):

```text
Publish confirmed to routingKey=demo.default.orders.q
Received body=order-created:ORD-1042
Delivery exchange=''
Delivery routingKey=demo.default.orders.q
RETURN code=312, reason=NO_ROUTE, exchange='', routingKey=demo.default.missing.q
```

Mã `312` tương ứng `NO_ROUTE` trong AMQP 0-9-1. Thứ tự in log của callback không nên được dùng như giao thức xác nhận nghiệp vụ.

**Điều kiện để chạy lại đúng:** Hãy chạy với queue demo không có message cũ và bảo đảm `demo.default.missing.q` **chưa được tạo**. Nếu bạn chạy lại nhiều lần, queue durable `demo.default.orders.q` có thể còn các message chưa tiêu thụ từ lần trước; phần `basicGet` sẽ lấy message đầu tiên có sẵn. Dùng queue riêng, kiểm tra `messageId` hoặc dọn dữ liệu thử nghiệm có kiểm soát để có kết quả xác định.

## 7. Java consumer độc lập: nhận từ queue, không nhận từ exchange

Đối với ứng dụng thật, publisher và consumer thường là hai tiến trình. Consumer chỉ cần biết **queue** mình phụ trách và đăng ký `basicConsume`; nó không subscribe trực tiếp vào default exchange.

Ví dụ:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class BillingConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        Connection connection = factory.newConnection();
        Channel channel = connection.createChannel();

        channel.queueDeclare(
                "billing.orders.q", true, false, false, null);
        channel.basicQos(10); // Prefetch: tối đa 10 delivery chưa ack.

        channel.basicConsume(
                "billing.orders.q",
                false, // Manual ack.
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String text = new String(
                                delivery.getBody(), StandardCharsets.UTF_8);

                        // Thực tế: validate, idempotency, ghi database.
                        System.out.println("Process " + text);
                        channel.basicAck(tag, false);
                    } catch (Exception ex) {
                        // Đừng requeue vô hạn trong hệ thống thật.
                        // Với DLX đã cấu hình, false có thể dead-letter.
                        channel.basicNack(tag, false, false);
                    }
                },
                consumerTag -> {
                    System.out.println("Consumer cancelled: " + consumerTag);
                }
        );

        System.out.println("Waiting for messages on billing.orders.q");
        // Ứng dụng được giữ sống cho tới khi người vận hành dừng.
        // Khi shutdown, đóng channel rồi connection có kiểm soát.
    }
}
```

Đây là ví dụ minh họa listener; vòng đời connection/channel cần được quản lý bởi thành phần chạy dài hạn trong một dịch vụ production. Khi ứng dụng kết thúc hoặc connection lỗi, consumer subscription biến mất. Queue vẫn còn nếu khai báo durable và không bị xóa theo chính sách.

Dòng `basicQos(10)` điều tiết số delivery **chưa ack**; nó không thay đổi mapping từ routing key tới queue. Quorum queue, retry và dead-letter cũng thay đổi chính sách lưu trữ/xử lý thất bại ở phía queue, không thay quy tắc định tuyến ban đầu của default exchange.

## 8. Spring AMQP: `RabbitTemplate` gửi theo tên queue

Spring AMQP có API ngắn gọn vì `RabbitTemplate` sử dụng default exchange khi không cấu hình exchange khác. Để tránh nhầm nếu template đã được cấu hình dùng exchange mặc định riêng, bạn có thể **truyền rõ `""`**.

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Configuration
class RabbitQueues {
    @Bean
    Queue billingOrdersQueue() {
        return new Queue("billing.orders.q", true);
    }
}

@Service
class OrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    OrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    void send(String orderId) {
        // Exchange = ""; routing key = tên queue.
        rabbitTemplate.convertAndSend(
                "", "billing.orders.q", "order.created:" + orderId);
    }
}

@Component
class BillingListener {
    @RabbitListener(queues = "billing.orders.q")
    public void onOrderCreated(String payload) {
        // Kiểm tra dữ liệu và xử lý nghiệp vụ.
        System.out.println("Billing received " + payload);
    }
}
```

Khi Spring Boot dùng `spring-boot-starter-amqp`, một `Queue` bean thường được khai báo với broker qua cơ chế `RabbitAdmin` tự động của Spring, nếu đã bật và kết nối có quyền cấu hình. Khi queue được tạo, RabbitMQ tự thêm binding tới default exchange. Không cần một `DirectExchange` bean hay `Binding` bean cho trường hợp này.

Hai cách gọi cần phân biệt:

```java
// Dựa vào exchange mặc định đã cấu hình trong RabbitTemplate.
rabbitTemplate.convertAndSend("billing.orders.q", message);

// Luôn chỉ rõ AMQP default exchange tên rỗng.
rabbitTemplate.convertAndSend("", "billing.orders.q", message);
```

Nếu `RabbitTemplate` đã được cấu hình `exchange = "orders.events"`, overload chỉ truyền routing key có thể dùng **`orders.events`** thay cho default exchange. Vì vậy trong code dễ bị thay đổi cấu hình, dạng **ba tham số** rõ ràng hơn khi cố ý dùng default exchange.

### Bắt lỗi không định tuyến được với Spring

Trong Spring Boot, có thể bật publisher returns và mandatory:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

Sau đó cấu hình `RabbitTemplate.ReturnsCallback` để ghi nhận publish không có queue phù hợp, kết hợp với `ConfirmCallback` hoặc `CorrelationData` nếu nghiệp vụ cần theo dõi cả confirms. Tài liệu [Spring AMQP: Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html) giải thích chi tiết vòng đời callback.

**`mandatory` và publisher returns không tự tạo queue**. Nếu routing key là tên queue không tồn tại, ứng dụng phải xử lý kết quả trả về, sửa tên queue hoặc bổ sung cơ chế bảo toàn dữ liệu phù hợp.

## 9. Khi nào nên dùng default exchange, khi nào nên dùng exchange riêng?

Default exchange thường rất hữu ích khi publisher **biết chính xác queue đích**, chỉ cần chuyển giao vào queue đó và topology đơn giản.

| Nhu cầu | Default exchange `""` | Exchange đặt tên riêng |
| --- | --- | --- |
| Gửi trực tiếp tới một queue có tên đã biết | Rất thuận tiện | Có thể, nhưng cần binding |
| Demo “Hello World” và giao tiếp điểm đến xác định | Đơn giản, ít cấu hình | Có thể thừa cấu hình |
| Nhiều dịch vụ cần cùng một event | Publisher phải biết từng queue/gửi từng message | Một publish có thể fan-out đến nhiều queue |
| Đổi tên queue mà không sửa publisher | Không thuận tiện | Có thể đổi binding, giữ routing key logic |
| Routing theo mẫu `orders.*`, `orders.#` | Không hỗ trợ theo nghĩa wildcard | Dùng **topic exchange** |
| Routing quảng bá tới mọi subscriber | Không có cơ chế fanout tương đương | Dùng **fanout exchange** |
| Routing theo metadata trong header | Không dựa vào header | Dùng **headers exchange** nếu phù hợp |
| Bảo trì/triển khai binding bằng IaC | Binding tự động theo tên queue | Binding được quản lý tường minh |
| Kiến trúc event-driven với consumer độc lập | Gắn publisher với queue cụ thể | Publisher gắn với loại event/routing key, bớt phụ thuộc tên queue |

### Ví dụ chuyển sang direct exchange có tên

Thay vì cho publisher biết `billing.orders.q`, bạn có thể tạo một exchange tên `orders.events` và binding:

```java
channel.exchangeDeclare("orders.events", "direct", true);
channel.queueDeclare("billing.orders.q", true, false, false, null);
channel.queueBind(
        "billing.orders.q", "orders.events", "orders.created");

channel.basicPublish(
        "orders.events", "orders.created", null, payload);
```

Ở đây routing key là **`orders.created`**, không phải tên queue. Nếu thêm `audit.orders.q` với cùng binding key, mỗi queue có thể nhận một bản sao của cùng publish. Đây là điểm khác biệt then chốt khi hệ thống phát triển sang nhiều subscriber.

### Các đánh đổi cần cân nhắc

**Độ gắn kết:** Với default exchange, đổi tên queue thường đòi sửa publisher hoặc bổ sung giai đoạn chuyển tiếp. Nếu nhiều ứng dụng cần tiêu thụ chung sự kiện, publisher không nên phải biết tên mọi queue của consumer.

**Quyền truy cập:** RabbitMQ kiểm tra quyền thao tác trên exchange/queue theo vhost và cấu hình user. Không tin rằng “chỉ biết tên queue” là quyền được phép gửi. Broker vẫn thực thi authentication/authorization; ứng dụng cần bảo vệ thông tin kết nối bằng TLS và cơ chế quản lý secrets phù hợp.

**Độ bền:** Chọn exchange không quyết định message có được lưu bền hay không. Hãy xem queue durable/quorum, message persistence, publisher confirms, consumer acknowledgements, idempotency và phương án xử lý lỗi mạng.

## 10. Theo dõi và kiểm tra trên broker

Có thể dùng RabbitMQ Management UI hoặc các lệnh quản trị sau (giả định lệnh được chạy trên máy/container có công cụ RabbitMQ và quyền phù hợp):

```bash
# Liệt kê exchanges trong vhost mặc định, gồm exchange tên rỗng.
rabbitmqctl list_exchanges -p / name type durable

# Kiểm tra queue và số message đang chờ.
rabbitmqctl list_queues -p / name durable messages_ready messages_unacknowledged

# Xem bindings; đường định tuyến của default exchange được broker quản lý.
rabbitmqctl list_bindings -p / source_name destination_name destination_kind routing_key
```

Trong Management UI, một số màn hình gắn nhãn **“(AMQP default)”** hoặc cách hiển thị tương đương cho exchange tên rỗng. Khi lập trình, vẫn phải dùng `""`, không dùng chuỗi nhãn hiển thị đó.

Để xác minh đường đi, làm theo trình tự:

1. Khai báo queue `billing.orders.q` và kiểm tra queue xuất hiện đúng **vhost**.
2. Publish qua `""` với routing key `billing.orders.q`.
3. Quan sát `messages_ready` tăng nếu chưa có consumer hoặc xác nhận consumer đã nhận/ack nếu đang chạy.
4. Kiểm tra `delivery.getEnvelope().getExchange()` trả về chuỗi rỗng và routing key giữ giá trị tên queue.
5. Publish tới tên queue chưa tồn tại với `mandatory=true`, xác nhận có `basic.return` và phân biệt với publisher confirm.
6. Thử một **exchange đặt tên riêng** nếu muốn so sánh khi binding key khác tên queue.

### Các lỗi dễ gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `basicPublish("", "billing.orders.q", ...)` không thấy message | Queue chưa được tạo, sai tên/vhost, hoặc consumer đã lấy và ack | Kiểm tra queue/vhost, queue ready/unacked, returns và logs |
| Publisher nhận confirm ACK nhưng consumer không nhận | Message có thể **unroutable**; confirm không chứng minh có đích | Bật `mandatory`/returns và kiểm tra routing key |
| `queueBind(queue, "", key)` báo lỗi | Default exchange không cho bind/unbind thủ công | Bỏ bind; dùng chính tên queue hoặc exchange riêng |
| Dùng `"amq.direct"` mà không có binding | `amq.direct` khác exchange tên rỗng | Chọn `""` hoặc cấu hình binding cho exchange có tên |
| `convertAndSend(queueName, message)` gửi sai đích | Template đã cấu hình exchange khác | Dùng `convertAndSend("", queueName, message)` nếu chủ đích là default exchange |
| Tên routing key `"orders.*"` không match `orders.created` | Default exchange so khớp **chính xác** | Chọn tên queue đúng hoặc dùng topic exchange |
| Sau khi đổi tên queue, publisher cũ không gửi được | Publisher phụ thuộc tên queue | Đồng bộ cấu hình, cân nhắc named exchange/routing key logic |
| Queue tồn tại nhưng message không bền sau restart | Queue/message không đủ điều kiện độ bền, không có confirms | Dùng durable/quorum queue và persistent message theo chính sách, kiểm tra confirms |
| Consumer nhận lại message sau crash | Ack chưa được gửi/được broker ghi nhận | Xử lý idempotent; phân loại retry, DLQ và redelivery |

## 11. Bài tập kiểm tra hiểu biết

**Tình huống A — Sai một ký tự trong queue name.** Broker có queue `payment.requests.q`. Publisher gọi `basicPublish("", "payment.request.q", null, body)` với `mandatory=false`. Điều gì xảy ra?

**Đáp án:** Không có binding tự động khớp tên `payment.request.q`, nên message không được định tuyến tới `payment.requests.q`. Theo hành vi mặc định, broker loại bỏ message; publisher có thể vẫn thấy API trả về thành công.

**Tình huống B — Một sự kiện cho hai dịch vụ.** Publisher muốn `Billing Service` và `Audit Service` đều nhận độc lập sự kiện `order.created` chỉ bằng **một** lần publish. Default exchange có tự phân phối tới cả `billing.orders.q` và `audit.orders.q` chỉ vì hai queue đều tồn tại không?

**Đáp án:** **Không.** Mỗi routing key của default exchange khớp tên queue tương ứng. Dùng exchange có tên với hai binding thích hợp, chẳng hạn một direct hoặc fanout exchange, để một publish đến cả hai queue.

**Tình huống C — Không cần tự bind.** Sau `queueDeclare("email.jobs.q", true, false, false, null)`, developer lại gọi `queueBind("email.jobs.q", "", "email.jobs.q")`. Có cần thiết không?

**Đáp án:** Không. RabbitMQ đã tự bind queue vào default exchange theo tên. Bind thủ công với default exchange bị RabbitMQ từ chối; bỏ lệnh đó.

**Tình huống D — Publisher confirm và mandatory.** Publish vào queue không tồn tại với `mandatory=true`, nhận `basic.return` rồi nhận publisher confirm ACK. Đây có phải mâu thuẫn không?

**Đáp án:** Không. `basic.return` báo không định tuyến được; confirm ACK báo broker đã xử lý publish theo ngữ nghĩa confirms. Hai tín hiệu phản ánh hai khía cạnh khác nhau.

**Tình huống E — Vhost khác nhau.** Consumer trong vhost `/orders` tạo queue `orders.payments.q`, trong khi publisher đăng nhập vhost `/` rồi gửi với routing key `orders.payments.q`. Queue ở `/orders` có nhận không?

**Đáp án:** Không. Exchange và queue thuộc từng vhost độc lập; publisher cần kết nối đúng vhost, có quyền cần thiết và sử dụng đúng routing key.

**Tình huống F — Spring AMQP và template default.** `RabbitTemplate` đã cấu hình exchange `notifications.events`. Đoạn `convertAndSend("emails.q", message)` có chắc đi qua AMQP default exchange không?

**Đáp án:** Không. Overload đó sử dụng exchange được cấu hình trong template. Nếu cố ý dùng AMQP default exchange, truyền `convertAndSend("", "emails.q", message)`.

## 12. Ghi nhớ và tài liệu tham khảo

- Default exchange **luôn tồn tại trong mỗi vhost** và có tên AMQP 0-9-1 là **`""`**.
- Nó là **direct exchange** có binding **tự động** từ queue theo **chính tên queue**; không cần và không được quản lý binding mặc định bằng `queueBind/queueUnbind`.
- Để gửi tới queue `billing.orders.q`, publisher dùng **exchange `""` + routing key `"billing.orders.q"`**.
- Nếu không queue nào khớp, message **unroutable**. Theo dõi `mandatory`/returns để phát hiện thay vì chỉ dựa vào publisher confirms.
- Dùng default exchange cho luồng đơn giản, một queue đích đã biết. Khi cần nhiều subscriber, routing key nghiệp vụ, wildcard hoặc quản lý binding độc lập, dùng **exchange đặt tên** với loại phù hợp.
- Routing chỉ là bước đầu của hệ thống nhắn tin bất đồng bộ: vẫn cần publisher confirms, consumer acknowledgements, retry/dead-letter, queue bền vững hoặc quorum queue, giới hạn tải, bảo mật và giám sát cụm.

### Tài liệu tham khảo

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — AMQP 0-9-1 Model Explained](https://www.rabbitmq.com/tutorials/amqp-concepts)
- [RabbitMQ — Java Tutorial 1: Hello World](https://www.rabbitmq.com/tutorials/tutorial-one-java)
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template-confirms.html)
- [Spring AMQP — Tutorial 3: Publish/Subscribe](https://www.rabbitmq.com/tutorials/tutorial-three-spring-amqp)
