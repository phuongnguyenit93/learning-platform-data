# Tách kết nối gửi và nhận khi cần cô lập áp lực tải trong RabbitMQ

## 1. Bài toán: publisher và consumer cùng làm việc trên một TCP connection

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, một ứng dụng có thể vừa **nhận message** từ queue, vừa **phát message mới** sang exchange. Ví dụ `OrderProcessor` nhận `OrderCreated`, cập nhật dữ liệu, sau đó publish `OrderValidated`. Hai chiều công việc thường có đặc tính tải khác nhau:

- **Publisher** có thể phát thông điệp theo đợt, chờ publisher confirm, bị nghẽn đường truyền hoặc chịu backpressure từ broker.
- **Consumer** phải liên tục nhận message, xử lý nghiệp vụ, gửi acknowledgement và điều chỉnh số lượng delivery đang xử lý bằng prefetch.

Nếu cả hai vai trò đi qua cùng **một connection AMQP/TCP**, áp lực hoặc việc connection bị chặn ở chiều gửi có thể ảnh hưởng đến hoạt động nhận và xác nhận ở chiều còn lại. Trong một số tình huống resource alarm/flow control, việc cùng publish và consume trên một connection có thể gây đình trệ khó gỡ.

Giải pháp khi có nhu cầu cô lập là **tạo connection riêng cho publisher và consumer**, mỗi connection có channel, timeout, chính sách phục hồi và vòng đời phù hợp. Đây là biện pháp ở **tầng kết nối ứng dụng**; nó cần được kết hợp với publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và quan sát cụm RabbitMQ nếu hệ thống yêu cầu độ tin cậy cao.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa TCP connection, AMQP channel và consumer.
2. Xác định khi nào publisher và consumer nên dùng connection riêng.
3. Thiết lập hai connection trong RabbitMQ Java Client, mỗi connection có channel phù hợp.
4. Cấu hình hai `CachingConnectionFactory` và hai luồng xử lý riêng trong Spring AMQP.
5. Thiết kế backpressure, prefetch, publisher confirms và acknowledgement mà không giả định tách connection sẽ giải quyết mọi nghẽn tải.
6. Quan sát và xử lý lỗi kết nối mà không làm mất hoặc xử lý trùng message ngoài dự tính.

## 2. Connection và channel: đâu là ranh giới cô lập?

**Connection** là kết nối TCP từ client tới một RabbitMQ node (có thể dùng TLS). Một connection có thể mang **nhiều channel AMQP**. Channel là phiên logic để publish, consume, ack và quản lý các phương thức giao thức. Trong một ứng dụng Java, mở thêm channel trên cùng connection nhẹ hơn mở thêm connection TCP, nhưng **không tạo ra đường TCP độc lập**.

| Lựa chọn | Tài nguyên | Điều được tách | Điều vẫn dùng chung |
|---|---|---|---|
| Một connection, một channel | Một TCP, một AMQP channel | Hầu như không có ranh giới giữa hai vai trò | Mọi thao tác và trạng thái channel; dễ gây lỗi khi xử lý song song |
| Một connection, hai channel | Một TCP, channel publish và channel consume riêng | Delivery tags, confirms và vòng đời channel tương ứng | TCP connection, cơ chế flow control/connection shutdown, tài nguyên socket |
| **Hai connection, mỗi bên có channel riêng** | Hai TCP connection độc lập | Đường vận chuyển và trạng thái connection giữa publisher và consumer | Node, vhost, queue, tài nguyên broker và các phụ thuộc nghiệp vụ |
| Hai service/process khác nhau | Thường có connection riêng theo từng process | Vòng đời triển khai, tài nguyên ứng dụng và connection | Có thể vẫn dùng chung RabbitMQ cluster và hệ thống downstream |

**Không nên dùng một `Channel` đồng thời từ nhiều thread Java** nếu không có cơ chế đồng bộ/chính sách sử dụng được kiểm soát. Việc tách connection không thay thế nguyên tắc quản lý channel đúng cách. Delivery tag của consumer phải được ack trên **channel đã giao delivery đó**; publisher confirm chỉ liên quan đến channel publish.

### Sơ đồ trước và sau khi tách

```mermaid
flowchart TB
    subgraph BEFORE["Ban đầu: chung connection"]
        BP["Publisher"] --> BC["Một TCP connection"]
        BR["Consumer"] --> BC
        BC --> BN["RabbitMQ node"]
    end
    subgraph AFTER["Khi cần cô lập: connection riêng"]
        AP["Publisher"] --> PC["TCP connection: publish<br/>publisher confirms"]
        AR["Consumer"] --> RC["TCP connection: consume<br/>manual ack / prefetch"]
        PC --> AN["RabbitMQ node / cluster"]
        RC --> AN
    end
```

Tách connection chủ yếu nhằm tránh tình trạng **gửi nhiều làm gián đoạn đường nhận/ack trên cùng TCP connection**, giúp cấu hình và giám sát từng vai trò riêng biệt. Nếu broker hết đĩa, cụm thiếu quorum hoặc database xử lý quá chậm thì việc tách connection **không tạo thêm tài nguyên broker hay sửa được lỗi nghiệp vụ**.

## 3. Cơ chế backpressure và lý do tách đường gửi/nhận

### 3.1. Áp lực phát sinh ở đâu?

Một publisher tạo `OrderValidated` nhanh hơn tốc độ consumer xử lý có thể làm `messages_ready` của queue tăng. Tùy loại queue, cấu hình và giới hạn tài nguyên, RabbitMQ có các cơ chế bảo vệ như **flow control**, memory/disk alarms và connection blocking để hạn chế publisher khi cần.

Các hiện tượng có thể gặp:

| Hiện tượng | Biểu hiện | Vai trò bị tác động |
|---|---|---|
| Tốc độ publish cao | Confirm trễ, lượng message tồn tăng, bộ đệm ứng dụng đầy | Publisher trước tiên; broker và consumer chịu tải gián tiếp |
| Memory/disk alarm của broker | Broker hạn chế/chặn hoạt động phát message của những connection liên quan | Publisher; connection dùng chung cho consume cũng có nguy cơ bị ảnh hưởng |
| Consumer xử lý chậm | `messages_unacknowledged` tăng đến giới hạn prefetch; `messages_ready` tích tụ | Consumer và queue; cuối cùng tạo áp lực ngược lên publisher |
| Kết nối mạng chậm hoặc mất | Socket write/heartbeat timeout; reconnect | Các channel trên connection bị lỗi |
| Confirm hoặc ack không chắc chắn sau mất kết nối | Publisher không biết message đã tới broker chưa; consumer có thể bị giao lại | Cả hai vai trò, nhưng cần cách xử lý **khác nhau** |

RabbitMQ có thể gửi thông báo `connection.blocked` và `connection.unblocked` cho connection publish khi điều kiện tài nguyên thay đổi, nếu client sử dụng extension này. Trong Java Client, có thể gắn `BlockedListener` để giám sát. Một số loại điều tiết tải diễn ra ở mức socket/transport và không nhất thiết có cùng tín hiệu trong mọi tình huống.

### 3.2. Nguy cơ khi dùng chung connection

Giả sử một consumer cần `basic.ack` để giải phóng message đã xử lý, nhưng cùng TCP connection cũng đang được publisher dùng để đẩy thêm nhiều message. Khi broker chặn hoặc trì hoãn lưu lượng publish do áp lực tài nguyên, đường xử lý hai chiều có thể bị ảnh hưởng; ở trường hợp bất lợi, việc tiếp tục xử lý/ack bị đình trệ và càng khó giảm số message tồn.

**Hai channel trong một connection chưa giải quyết đầy đủ vấn đề** bởi chúng vẫn multiplex trên cùng socket và chịu một số trạng thái chung của connection. Tách hai connection sẽ giữ đường consumer độc lập hơn với connection đang publish và có thể đang bị broker chặn.

Điều này **không bảo đảm consumer luôn tiến lên**: broker quá tải, node mất kết nối, queue leader không sẵn sàng, consumer bị nghẽn database hoặc CPU đều vẫn có thể khiến tiêu thụ chậm hoặc dừng. Đối với RabbitMQ cluster, khả năng phục hồi của dữ liệu còn phụ thuộc classic/quorum queue, số replica, quorum và cấu hình mạng.

## 4. Khi nào nên tách và khi nào chưa cần?

| Hoàn cảnh | Lựa chọn hợp lý | Lý do |
|---|---|---|
| Microservice chỉ publish, không có consumer | Dùng connection publish được tái sử dụng | Không cần tạo connection consume không sử dụng |
| Microservice chỉ consume, không phát event | Dùng connection consume được tái sử dụng | Không có traffic publisher cần cô lập |
| Cùng process vừa consume vừa publish với tải ổn định, thấp | Có thể dùng chung connection nhưng **channel riêng** theo nhu cầu và cân nhắc tách sớm | Đơn giản hóa vận hành; cần theo dõi dấu hiệu nghẽn |
| Cùng process vừa consume vừa publish, nhiều message/confirm chậm | **Tách publisher và consumer connection** | Giảm sự phụ thuộc của đường tiêu thụ vào pressure trên đường publish |
| Consumer xử lý nghiệp vụ nặng, publish đột biến | Tách connection và thêm giới hạn luồng/chủ động giảm tốc | Tách socket thôi chưa giới hạn hàng đợi nội bộ hay CPU |
| Một ứng dụng dùng nhiều nhóm publisher độc lập | Có thể tách theo workload hoặc phân bổ connection theo mức tải | Tránh để một workload bị nghẽn làm ảnh hưởng tất cả, nhưng tăng chi phí socket/channel |
| RabbitMQ cluster quá tải chung | Tách connection **và** tối ưu topology, queue type, consumer capacity, giới hạn tải | Broker/cluster vẫn là tài nguyên dùng chung |

Nếu publisher và consumer đã chạy ở hai service riêng, chúng thông thường đã sử dụng connection khác nhau. Khi đó bài toán chính là **capacity planning, retry và quan sát**, thay vì tạo thêm connection chỉ để đạt một con số cố định.

## 5. Thiết kế kiến trúc đề xuất

Một kiến trúc cho service vừa nhận vừa phát sự kiện:

```mermaid
flowchart LR
    IN[("orders.created.q")] -->|deliver| CC["Consumer connection<br/>Consumer channel"]
    CC --> PROC["Business handler<br/>commit / idempotency"]
    PROC -->|ack sau xử lý| CC
    PROC -->|"đưa sự kiện vào outbox<br/>nếu cần bảo đảm DB + event"| OUTBOX[("Outbox table")]
    OUTBOX --> SENDER["Outbox publisher"]
    SENDER --> PC["Publisher connection<br/>Publisher channel"]
    PC -->|"basic.publish + confirm"| X{"orders.events"}
    X --> OUTQ[("orders.validated.q")]
```

Trong sơ đồ này, **consumer connection** chỉ phục vụ nhận, ack/nack và đăng ký listener; **publisher connection** gửi thông điệp và nhận confirms/returns. Có thể dùng chung `ConnectionFactory` của RabbitMQ Java Client để tạo **hai đối tượng `Connection`**, hoặc dùng các factory riêng nếu cần cấu hình/chứng thực/endpoint khác nhau.

**Một lưu ý nghiệp vụ quan trọng:** nếu xử lý message yêu cầu vừa commit database vừa chắc chắn phát được sự kiện tiếp theo, chỉ tách connection không làm hai hành động thành một transaction nguyên tử. Có thể sử dụng **transactional outbox** trong cùng transaction với thay đổi dữ liệu, rồi tiến trình publisher gửi outbox và xử lý publisher confirm. Consumer vẫn cần idempotency vì redelivery hoặc publisher retry có thể dẫn đến message trùng.

## 6. Ví dụ RabbitMQ Java Client: hai connection độc lập

Ví dụ dưới đây dùng thư viện `com.rabbitmq:amqp-client` với API AMQP 0-9-1. Giả sử topology `orders.events` (exchange `direct` hoặc `topic`) và queue `orders.created.q` đã tồn tại, binding `orders.created` hợp lệ; user có quyền publish và consume trên đúng vhost. Thay các tên này theo môi trường lab.

### 6.1. Khởi tạo connection cho hai vai trò

```java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class ConnectionSeparation {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("RABBITMQ_URI chưa được cấu hình");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);
        factory.setConnectionTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        try (Connection publisherConnection =
                 factory.newConnection("orders-publisher");
             Connection consumerConnection =
                 factory.newConnection("orders-consumer")) {
            System.out.println("Publisher connected: " +
                publisherConnection.isOpen());
            System.out.println("Consumer connected: " +
                consumerConnection.isOpen());
            // Tạo publisher channel từ publisherConnection.
            // Tạo consumer channel từ consumerConnection.
        }
    }
}
```

Hai lần `newConnection(...)` trả về **hai connection vật lý**, dù sử dụng chung thông số của một `ConnectionFactory`. Tên `orders-publisher` và `orders-consumer` là **client-provided connection names**, giúp nhận diện các connection trong Management UI; chúng không phải tên queue hay tên user.

URI có thể có dạng `amqps://order_app:<encoded-secret>@rabbitmq.internal:5671/orders` nếu broker hỗ trợ TLS. Đừng ghi secret vào source hoặc log. Nếu hai connection cần dùng các node trong cluster, có thể cấu hình danh sách `Address` hoặc load balancer phù hợp cho từng connection; khả năng chọn endpoint còn sống không thay thế quorum của queue.

### 6.2. Demo publish và consume trên hai channel khác connection

Đoạn Java này chủ đích minh họa **hai luồng độc lập** trong cùng process. Nó gửi một message thử, chờ xác nhận broker và đợi consumer xử lý một lần; không tự khai báo topology. Đây là code demo có thời gian chờ hữu hạn, không phải worker chạy mãi.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class PublishAndConsumeSeparately {
    private static void process(byte[] bytes) {
        // DEMO: thay bằng kiểm tra schema, chống trùng eventId,
        // transaction nghiệp vụ và commit thành công.
        System.out.println(new String(bytes, StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);
        factory.setRequestedHeartbeat(30);

        try (Connection publishConnection =
                 factory.newConnection("demo-publisher");
             Connection consumeConnection =
                 factory.newConnection("demo-consumer");
             Channel publishChannel = publishConnection.createChannel();
             Channel consumeChannel = consumeConnection.createChannel()) {

            publishChannel.confirmSelect(); // xác nhận publisher
            consumeChannel.basicQos(10);    // giới hạn delivery chưa ack
            CountDownLatch processedOne = new CountDownLatch(1);

            consumeChannel.basicConsume(
                "orders.created.q",
                false, // manual consumer acknowledgement
                (consumerTag, delivery) -> {
                    long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                    boolean successful = false;
                    try {
                        process(delivery.getBody()); // phải commit trước ack
                        successful = true;
                    } catch (Exception error) {
                        System.err.println(
                            "Xử lý message lỗi: " + error.getMessage()
                        );
                    }

                    if (successful) {
                        consumeChannel.basicAck(deliveryTag, false);
                    } else {
                        // Cần DLX/DLQ nếu muốn giữ message lỗi để điều tra.
                        consumeChannel.basicNack(deliveryTag, false, false);
                    }
                    processedOne.countDown();
                },
                consumerTag -> { }
            );

            String json = """
                {"eventId":"evt-601","eventType":"OrderCreated",
                 "orderId":"ORD-601"}
                """;
            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .messageId("evt-601")
                    .contentType("application/json")
                    .deliveryMode(2)
                    .build();

            publishChannel.basicPublish(
                "orders.events", "orders.created", true,
                properties, json.getBytes(StandardCharsets.UTF_8)
            );
            publishChannel.waitForConfirmsOrDie(5_000);

            if (!processedOne.await(30, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Không quan sát thấy consumer xử lý trong thời gian chờ"
                );
            }
        }
    }
}
```

Điểm cần quan sát:

- `publishChannel` được tạo từ `publishConnection`; `consumeChannel` được tạo từ `consumeConnection`. Hai channel **không chia sẻ TCP connection**.
- `waitForConfirmsOrDie(...)` đợi **publisher confirm**, không đợi nghiệp vụ consumer hoàn tất. Demo chưa đăng ký `basic.return` listener, nên cờ `mandatory=true` chưa đủ để ứng dụng ghi nhận một publish không thể route; ứng dụng thực phải xử lý returned messages.
- `basicQos(10)` giới hạn delivery chưa ack; `basicAck` dùng **delivery tag từ consumer channel** sau khi `process` hoàn tất. Demo `process` chỉ in payload, nên chưa phải bằng chứng commit nghiệp vụ bền vững.
- `basicNack(..., requeue=false)` có thể đẩy message vào DLQ nếu queue cấu hình DLX và binding phù hợp; nếu không có đường dead-letter, message có thể bị loại. Lỗi tạm thời cần thiết kế retry có giới hạn và độ trễ thích hợp.
- Connection riêng làm giảm ảnh hưởng lẫn nhau ở tầng TCP; nếu cùng node mất kết nối hoặc broker chịu resource alarm, cả hai vai trò vẫn có thể bị ảnh hưởng.

### 6.3. Những điều phải bổ sung khi chạy production

Trong ứng dụng lâu dài, đừng tạo mới rồi đóng cả hai connection cho mỗi sự kiện. Nên khởi tạo connection ở **vòng đời service**, quản lý channel phù hợp từng thread/consumer và đóng khi shutdown. Với workload lớn, có thể dùng riêng executor, nhóm channel và cấu hình phục hồi cho publisher/consumer.

Java Client hỗ trợ automatic recovery trong những lỗi kết nối phù hợp, nhưng khi connection được phục hồi, ứng dụng vẫn phải xử lý kết quả publish **chưa được confirm** và delivery **chưa được ack**. Không dùng confirm sequence number hoặc delivery tag của connection cũ như định danh nghiệp vụ bền vững.

## 7. Spring AMQP: hai CachingConnectionFactory tách biệt

Trong Spring AMQP, `CachingConnectionFactory` quản lý và cache connection/channel cho các component. Nếu một ứng dụng Spring vừa publish qua `RabbitTemplate` vừa có `@RabbitListener`, có thể **chỉ định hai connection factory** để tách riêng hai luồng. Ví dụ dùng Spring AMQP trong một Spring Boot application, với credentials lấy từ environment.

### 7.1. Tạo hai factory và gán đúng vai trò

```java
import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SeparateRabbitConnectionsConfig {
    private CachingConnectionFactory createFactory(String role) {
        String host = System.getenv("RABBITMQ_HOST");
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (host == null || user == null || password == null) {
            throw new IllegalStateException("Thiếu RabbitMQ environment");
        }

        CachingConnectionFactory factory =
            new CachingConnectionFactory(host);
        factory.setPort(5672);
        factory.setVirtualHost("orders");
        factory.setUsername(user);
        factory.setPassword(password);
        factory.setConnectionNameStrategy(
            ignored -> "order-service-" + role
        );
        return factory;
    }

    @Bean("publishConnectionFactory")
    public CachingConnectionFactory publishConnectionFactory() {
        CachingConnectionFactory factory = createFactory("publisher");
        factory.setPublisherConfirmType(
            CachingConnectionFactory.ConfirmType.CORRELATED
        );
        factory.setPublisherReturns(true);
        return factory;
    }

    @Bean("consumeConnectionFactory")
    public CachingConnectionFactory consumeConnectionFactory() {
        return createFactory("consumer");
    }

    @Bean("ordersRabbitTemplate")
    public RabbitTemplate ordersRabbitTemplate(
        @Qualifier("publishConnectionFactory")
        CachingConnectionFactory publishConnectionFactory
    ) {
        RabbitTemplate template =
            new RabbitTemplate(publishConnectionFactory);
        template.setMandatory(true);
        // Cấu hình ConfirmCallback và ReturnsCallback nếu cần theo dõi.
        return template;
    }

    @Bean("ordersListenerContainerFactory")
    public SimpleRabbitListenerContainerFactory ordersListenerFactory(
        @Qualifier("consumeConnectionFactory")
        CachingConnectionFactory consumeConnectionFactory
    ) {
        SimpleRabbitListenerContainerFactory listenerFactory =
            new SimpleRabbitListenerContainerFactory();
        listenerFactory.setConnectionFactory(consumeConnectionFactory);
        listenerFactory.setConcurrentConsumers(2);
        listenerFactory.setMaxConcurrentConsumers(4);
        listenerFactory.setPrefetchCount(20);
        listenerFactory.setAcknowledgeMode(AcknowledgeMode.AUTO);
        return listenerFactory;
    }
}
```

Các tên trong ví dụ (`host`, vhost `orders`, port `5672`) chỉ phù hợp một môi trường AMQP không TLS có cấu hình tương ứng. Trong production, đọc vhost/port/TLS từ cấu hình triển khai và dùng secret manager; cần thiết lập TLS/truststore/hostname verification nếu broker dùng `amqps`. Cần khai báo topology `orders.events` và `orders.created.q` bằng cách nhất quán với quy trình triển khai. Với nhiều `ConnectionFactory` bean, hãy gán rõ bean cho `RabbitTemplate`, listener container và `RabbitAdmin` nếu cần tự động khai báo topology.

Đoạn code dùng **hai factory riêng**, nên đây là ví dụ tách rõ ràng. Một lựa chọn khác ở những phiên bản Spring AMQP hỗ trợ là sử dụng connection dành riêng cho publisher qua cấu hình `RabbitTemplate.setUsePublisherConnection(true)` cùng publisher connection factory liên quan; khi chọn hướng đó cần xác minh phiên bản và cấu hình thực tế. Không giả định chỉ vì có hai channel cache mà publisher và consumer đã dùng hai TCP connection khác nhau.

### 7.2. Dùng đúng RabbitTemplate và listener factory

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
public class OrderMessagingHandler {
    private final RabbitTemplate ordersRabbitTemplate;

    public OrderMessagingHandler(
        @Qualifier("ordersRabbitTemplate") RabbitTemplate template
    ) {
        this.ordersRabbitTemplate = template;
    }

    @RabbitListener(
        queues = "orders.created.q",
        containerFactory = "ordersListenerContainerFactory"
    )
    public void onOrderCreated(String json) {
        // Thực hiện nghiệp vụ idempotent, commit trước khi return.
        System.out.println("Received: " + json);
    }

    public void publishOrderValidated(String json) {
        ordersRabbitTemplate.convertAndSend(
            "orders.events", "orders.validated", json
        );
    }
}
```

`@RabbitListener` lấy connection từ `consumeConnectionFactory`; `RabbitTemplate` lấy connection từ `publishConnectionFactory`. Với `AcknowledgeMode.AUTO`, listener container thường ack sau khi method xử lý **trả về thành công**; đó không phải cơ chế `autoAck=true` của AMQP. Nếu method throw exception, cách reject/requeue hoặc retry phụ thuộc cấu hình container và error handler: cần chọn chính sách có kiểm soát để tránh requeue liên tục.

Ví dụ xử lý `String` để làm rõ luồng kết nối. Nếu muốn gửi/nhận Java object dưới dạng JSON, hãy cấu hình JSON message converter và schema tương ứng. Khi dùng `CORRELATED` publisher confirms và returns, cần đăng ký callback/correlation data và xử lý confirm `nack`, `return` hoặc timeout; lời gọi `convertAndSend` trở về không đồng nghĩa consumer đã xử lý sự kiện.

### 7.3. Có cần thêm số lượng connection nữa không?

`CachingConnectionFactory` mặc định tối ưu việc tái sử dụng connection và channel; listener container có thể mở nhiều channel trên connection consume tùy concurrency. Thêm nhiều consumer không tự tạo một connection TCP riêng cho từng consumer trong mọi cấu hình. Tách **một publisher connection** và **một consumer connection** thường là điểm khởi đầu hợp lý cho service vừa gửi vừa nhận; điều chỉnh số lượng connection dựa trên metric thực tế, không theo khẩu hiệu “mỗi message một connection”.

## 8. Tách connection chưa đủ: phải cô lập luồng xử lý và tải

Khi dùng hai connection, publisher và consumer vẫn có thể cạnh tranh **CPU, thread pool, database pool, memory và network** trong cùng process. Một publisher tạo hàng triệu message chờ confirm vẫn có thể làm đầy heap ứng dụng dù consumer dùng TCP socket riêng.

### 8.1. Giới hạn số message chưa xử lý

Ví dụ listener có `concurrency=4` và `prefetch=20`, trong điều kiện thông thường có thể có khoảng:

\[
4\ \text{consumer} \times 20\ \text{delivery chưa ack/consumer}
=80\ \text{delivery đang chờ xác nhận}.
\]

Đây là **giới hạn delivery chưa ack**, không phải giới hạn toàn bộ queue. Nếu mỗi message giữ nhiều dữ liệu hoặc dùng API downstream chậm, mức 80 có thể đã quá lớn. Ngược lại, prefetch quá thấp có thể làm giảm throughput. Việc chọn phải dựa trên thời gian xử lý, độ trễ mạng, memory và khả năng downstream.

Nên kết hợp:

- **Consumer:** đặt prefetch và concurrency có giới hạn; tránh bắt đầu nhiều task async rồi ack trước khi công việc thật hoàn tất.
- **Publisher:** giới hạn số message đang chờ confirm, số task publish đang xếp hàng, kích thước payload và tốc độ phát theo tín hiệu backpressure.
- **Database/downstream:** giới hạn thread/connection pool và timeout; áp dụng circuit breaker hoặc retry có giới hạn nếu phù hợp.
- **Queue:** quan sát `messages_ready`, `messages_unacknowledged`, consumer capacity, dead-letter rate và độ trễ xử lý.

### 8.2. Publisher confirm và consumer ack là hai mốc độc lập

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher connection
    participant B as RabbitMQ
    participant C as Consumer connection
    participant DB as Business DB
    P->>B: basic.publish(exchange, routing key, payload)
    B-->>P: Publisher confirm
    B->>C: basic.deliver(queue, delivery tag)
    C->>DB: Xử lý và commit nghiệp vụ
    DB-->>C: Commit thành công
    C-->>B: basic.ack(delivery tag)
```

Thứ tự quan sát confirm và delivery có thể xen kẽ, vì chúng thuộc các luồng độc lập. Publisher confirm báo broker đã nhận trách nhiệm với message theo cơ chế xác nhận; nó không nói consumer đã commit. Consumer ack báo broker có thể kết thúc lần giao message trên queue đó; nó không báo ngược tới publisher nếu ứng dụng không xây thêm giao thức kết quả.

Các tình huống phải xử lý riêng:

| Cửa sổ sự cố | Rủi ro | Biện pháp |
|---|---|---|
| Publisher mất connection khi chưa thấy confirm | Message có thể đã đến broker nhưng confirm bị mất; retry tạo trùng | Giữ `eventId` ổn định, retry có giới hạn, consumer idempotent |
| Consumer commit xong nhưng mất connection trước ack | Broker có thể redeliver cùng sự kiện | Inbox/unique constraint theo `eventId`, ack sau khi xác minh đã xử lý |
| Consumer ack trước khi commit | Broker có thể xóa message dù nghiệp vụ chưa xong | Commit rồi mới ack; cân nhắc outbox/inbox phù hợp |
| Lỗi liên tục và `nack(requeue=true)` ngay | Vòng lặp nóng làm tăng tải | Retry có backoff và giới hạn, sau đó dead-letter |
| Broker mất quorum hoặc hết tài nguyên | Cả publish và consume có thể bị ảnh hưởng | HA queue/cluster đúng thiết kế, capacity planning và cảnh báo |

## 9. Giám sát sự cô lập trong RabbitMQ Management UI

Đặt **client-provided name** hoặc connection name strategy để quan sát rõ các vai trò trong tab **Connections**:

| Connection name | Vai trò | Những điều nên quan sát |
|---|---|---|
| `orders-publisher` | Publish và nhận publisher confirm/return | Tốc độ publish, confirm latency, blocked/unblocked, reconnect, số channel |
| `orders-consumer` | Consume và gửi ack/nack | Consumer count, deliver/ack rate, unacked, reconnect, số channel |

Cần ghép thêm metric tại queue và node:

- `messages_ready`: queue đang tích tụ message chờ giao hay không?
- `messages_unacknowledged`: consumer đang giữ bao nhiêu delivery chưa ack?
- `publish`, `deliver`, `ack`, `redeliver`, `return`: tốc độ đưa vào, giao, xác nhận, giao lại và không route được.
- Memory/disk alarms, trạng thái node và quorum queue: tài nguyên broker có đang là nút thắt?
- Confirm latency, tuổi message, thời gian thực thi nghiệp vụ và số sự kiện trong outbox: tác động từ ứng dụng tới end-to-end latency.

**Một kết nối publish bị blocked không đồng nghĩa consumer chắc chắn khỏe**. Hãy kiểm tra consumer ack rate cùng `unacked`, lỗi downstream và tình trạng broker. Ngược lại, `ready` tăng không tự chứng minh connection consumer lỗi; có thể publisher sản xuất nhanh hơn năng lực xử lý.

### Thử nghiệm lab an toàn

1. Sử dụng RabbitMQ lab riêng, khai báo exchange/queue/binding và tạo publisher + consumer theo ví dụ Java hoặc Spring.
2. Gán hai tên connection khác nhau, mở Management UI → **Connections** để xác nhận tồn tại **hai connection TCP** khi chương trình đang hoạt động.
3. Publish một loạt message có `eventId` riêng; theo dõi tốc độ publish/confirm, `ready`, `unacked` và ack.
4. Làm consumer xử lý chậm **trong môi trường lab** (ví dụ delay giả lập được giới hạn), quan sát ready/unacked tăng và xác định publisher queue có giới hạn hay không.
5. Tắt riêng **publisher connection** trong lab và xác minh consumer connection còn hoạt động; sau đó đánh giá cách ứng dụng retry publish chưa confirm.
6. Tắt riêng **consumer connection** và quan sát các delivery chưa ack được giao lại khi consumer phục hồi; xác minh `eventId` không tạo hiệu ứng nghiệp vụ trùng.

Không cần cố tình gây **disk/memory alarm** trên cluster dùng chung để chứng minh bài học: thao tác đó có thể ảnh hưởng mọi ứng dụng trên broker. Việc kiểm thử resource alarm chỉ nên thực hiện trên môi trường cô lập đã được chuẩn bị cho thử nghiệm lỗi.

## 10. Những lỗi thiết kế thường gặp

| Cách làm sai hoặc thiếu | Vì sao có vấn đề? | Cách sửa |
|---|---|---|
| Mở hai channel rồi khẳng định đã tách publisher/consumer connection | Channel vẫn dùng chung TCP connection | Tạo hai đối tượng `Connection` hoặc hai connection factory thực sự |
| Mở một connection mới cho mỗi message publish | Tăng handshake, socket, authentication và tài nguyên node | Giữ connection lâu dài, cache/quản lý channel |
| Dùng một channel chung cho nhiều thread | Race condition, confirm/delivery tag lẫn nhau và lỗi protocol | Channel theo vai trò/thread phù hợp, hoặc dùng framework quản lý channel |
| Tách connection nhưng dùng cùng executor không giới hạn | Publisher backlog vẫn chiếm CPU/heap và làm consumer thiếu tài nguyên | Tách executor, bounded queue, giới hạn số request in-flight |
| Thấy publisher confirm rồi ack sớm message đang consume | Confirm không bảo đảm đã commit nghiệp vụ của consumer | Ack sau khi business transaction hoàn tất |
| Coi TCP reconnect là retry message tự động đúng một lần | Kết quả publish/ack lúc đứt mạng có thể không chắc chắn | Dùng event ID, idempotency, outbox/inbox nếu cần |
| Chỉ tăng consumer count khi ready tăng | Downstream có thể là nút thắt; quá nhiều consumer càng nghẽn | Đo thời gian xử lý, tối ưu downstream, chọn concurrency/prefetch |
| Chỉ tách connection để khắc phục memory/disk alarm broker | Alarm là giới hạn tài nguyên dùng chung | Capacity planning, queue limits, quorum/cluster và backpressure |
| Hai factory dùng sai vhost hoặc topology | Publisher và consumer có thể nhìn thấy những tài nguyên khác nhau | Kiểm tra URI/vhost, quyền configure/write/read, exchange/queue/binding |
| Có DLX nhưng không có queue/binding nhận dead-letter | Message lỗi có thể không đến đích điều tra | Kiểm tra đầy đủ dead-letter exchange, route, DLQ và quy trình replay |

## 11. Checklist triển khai thực tế

Trước khi đưa ứng dụng vừa publish vừa consume vào môi trường production, hãy xác minh:

- [ ] Có bằng chứng rõ ràng về việc **hai TCP connection độc lập** được dùng khi cần cô lập; chỉ thêm channel không được tính là tách connection.
- [ ] Connection/channel được tái sử dụng, đóng đúng vòng đời service, có timeout/heartbeat/recovery phù hợp.
- [ ] Publisher bật confirms và xử lý nacks, returns, timeout, reconnect; số publish đang chờ confirm được giới hạn.
- [ ] Consumer dùng acknowledgement mode đúng, ack sau commit và xử lý redelivery idempotent.
- [ ] Prefetch, listener concurrency, executor, DB pool và retry được giới hạn theo năng lực hệ thống.
- [ ] Exchange/queue/binding được khai báo nhất quán; dead-letter và retry có cơ chế giám sát/điều tra.
- [ ] Nếu dùng quorum queue/cluster, đã đánh giá quorum, replication, giới hạn tải và hành vi khi node/connection lỗi.
- [ ] Credentials, vhost permissions, TLS và secrets đáp ứng yêu cầu bảo mật; publish và consume có thể dùng account quyền khác nhau nếu cần.
- [ ] Management UI/metrics phân biệt được connection publisher và consumer, cùng các chỉ số confirm, ready, unacked và ack.

**Ghi nhớ:** tách kết nối gửi và nhận là cách thiết lập **hai con đường AMQP/TCP riêng**, nhằm giảm tác động lẫn nhau khi publisher chịu backpressure hoặc connection bị chặn. Nó không tách tài nguyên broker, database hay tính đúng đắn nghiệp vụ. Khi kết hợp giới hạn tải, publisher confirms, manual ack/idempotency, retry và giám sát, kiến trúc này giúp một dịch vụ RabbitMQ vừa phát vừa xử lý thông điệp ổn định hơn dưới tải thực tế.
