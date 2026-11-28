# Thiết kế đường dự phòng cho thông điệp không được định tuyến

Một hệ thống RabbitMQ có thể hoạt động bình thường về kết nối nhưng vẫn **không đưa được message vào queue nào**. Ví dụ, `Order Service` publish sự kiện `order.refunded` đến exchange `orders.events`; hiện tại exchange chỉ có binding cho `order.created` và `order.paid`. Nếu không có đường xử lý bổ sung, sự kiện hoàn tiền có thể biến mất khỏi luồng tiêu thụ mà publisher không nhận được một lỗi rõ ràng.

Bài học thuộc chương **Topology và định tuyến** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Trọng tâm là thiết kế **đường dự phòng cho thông điệp không được định tuyến** (*unroutable messages*) bằng **alternate exchange (AE)**, kết hợp **`mandatory` và publisher returns**, rồi triển khai qua **RabbitMQ Java Client** và **Spring AMQP**. Bài cũng làm rõ quan hệ với publisher confirms, consumer acknowledgements, retry, dead-letter exchange (DLX), quorum queue, giới hạn tải, bảo mật và vận hành cụm.

## 1. Khi nào một thông điệp trở thành unroutable?

Trong giao thức **AMQP 0-9-1**, publisher gửi message đến một **exchange** cùng **routing key** và message properties. Exchange đối chiếu thông điệp với các **binding** theo thuật toán của nó (direct, topic, fanout, headers).

~~~mermaid
flowchart LR
    P["Order Publisher"] -->|"exchange=orders.events<br/>routingKey=order.refunded"| E{"orders.events<br/>Direct"}
    E -->|"binding order.created"| Q1[("orders.created.q")]
    E -->|"binding order.paid"| Q2[("orders.paid.q")]
    E -.->|"Không binding nào khớp"| U["Unroutable"]
~~~

Với topology ví dụ trên:

| Routing key | Binding hiện có | Kết quả |
| --- | --- | --- |
| `order.created` | `order.created → orders.created.q` | Có queue đích |
| `order.paid` | `order.paid → orders.paid.q` | Có queue đích |
| `order.refunded` | Không có binding tương ứng | **Unroutable** |
| `order.cancelled` | Không có binding tương ứng | **Unroutable** |

Một message **unroutable** là message mà exchange không tìm được **đường định tuyến thành công đến queue** qua topology tương ứng. Không đồng nghĩa broker bị tắt hay producer mất TCP connection.

**Phân biệt ba trường hợp dễ nhầm:**

1. **Exchange không tồn tại:** publish đến tên exchange sai có thể gây `NOT_FOUND` và broker đóng channel. Đây là lỗi protocol/topology, **không phải** message đã đến một exchange hợp lệ nhưng không được route.
2. **Exchange tồn tại nhưng không có queue đích:** đây là trường hợp cần cơ chế đường dự phòng được học trong bài.
3. **Message đã đến queue nhưng consumer không xử lý được:** đây là vấn đề **consumer acknowledgement, retry và dead-letter**, không phải unroutable tại exchange ban đầu.

## 2. Chuyện gì xảy ra nếu không thiết kế đường dự phòng?

Mặc định, khi một exchange thông thường không tìm được đích:

- Nếu publisher gửi với **`mandatory=false`** và không có alternate exchange phù hợp, broker có thể **loại bỏ message**.
- Nếu publisher gửi với **`mandatory=true`**, broker có thể gửi **`basic.return`** để báo message không định tuyến được, khi không có một đường alternate exchange nào đưa message đến queue.
- Trong chế độ publisher confirms, broker **vẫn có thể ack lần publish** dù thông điệp không tới queue nào. Confirm không thay cho thông báo return.

Điều này có nghĩa “lệnh `basicPublish` trả về bình thường” hoặc “nhận publisher confirm ack” **không đủ chứng minh message đã vào queue mong muốn**.

~~~mermaid
flowchart TD
    A["Publisher gửi tới exchange"] --> B{"Có đường route đến queue?"}
    B -->|"Có"| C["Queue nhận message"]
    B -->|"Không"| D{"Có alternate exchange hữu hiệu?"}
    D -->|"Có"| E["Thử định tuyến qua alternate exchange"]
    E --> F{"Alternate route tới queue?"}
    F -->|"Có"| G["Fallback queue nhận message"]
    F -->|"Không"| H{"mandatory=true?"}
    D -->|"Không"| H
    H -->|"Có"| I["basic.return gửi về publisher"]
    H -->|"Không"| J["Message không được giữ lại"]
~~~

Sơ đồ tập trung vào hành vi routing; không mô tả mọi loại lỗi broker hoặc cơ chế confirm. Nếu có nhiều tầng alternate exchange, kết quả cuối còn phụ thuộc toàn bộ chuỗi định tuyến và việc broker xử lý chu kỳ trong topology.

## 3. Hai chiến lược chính: server-side fallback và client-side return

| Phương án | Xử lý ở đâu? | Cơ chế | Điểm mạnh | Điều phải tự quản lý |
| --- | --- | --- | --- | --- |
| **Alternate exchange (AE)** | RabbitMQ broker | Chuyển message chưa có đích đến exchange dự phòng | Không cần publisher tự republish khi routing không khớp | Topology AE, queue dự phòng, vận hành backlog |
| **`mandatory` + publisher returns** | Broker thông báo, publisher quyết định | Broker trả `basic.return` khi cuối cùng không định tuyến được | Publisher biết thất bại và có thể cảnh báo/sửa routing | Callback, xử lý message return, retry và an toàn dữ liệu |
| **Kết hợp AE + mandatory/returns** | Cả broker và publisher | AE thử cứu message trước; nếu vẫn không có queue, return | Có đường dự phòng tự động và tín hiệu khi fallback hỏng | Phải hiểu return **không phát** khi AE đã route thành công |

Trong nhiều hệ thống, **AE + queue chuyên biệt để kiểm tra** là mô hình hợp lý cho sự kiện bất ngờ, còn `mandatory`/returns là lớp kiểm tra thêm cho các lần publish thực sự không có đường đi cuối cùng.

Không nên mặc định **mọi** message unroutable là dữ liệu có thể bỏ: sự kiện liên quan thanh toán, tồn kho hoặc hoàn tiền cần được lưu lại, truy vết và phân loại trước khi quyết định replay.

## 4. Thiết kế topology alternate exchange (AE)

Ví dụ thiết kế gồm:

- Exchange chính **`orders.events`**: loại `direct`, có binding `order.created`.
- Queue nghiệp vụ **`orders.created.q`**: nhận sự kiện được định tuyến bình thường.
- Exchange dự phòng **`orders.unroutable`**: loại `fanout`.
- Queue dự phòng **`orders.unroutable.q`**: bind vào `orders.unroutable`.
- Exchange chính có argument **`alternate-exchange = orders.unroutable`**.

~~~mermaid
flowchart LR
    P["Order Publisher"] -->|"basic.publish:<br/>orders.events + routing key"| E{"orders.events<br/>Direct exchange"}
    E -->|"order.created khớp"| Q[("orders.created.q")]
    E -->|"Không route được<br/>alternate-exchange"| AE{"orders.unroutable<br/>Fanout exchange"}
    AE -->|"binding"| FQ[("orders.unroutable.q")]
    Q --> C["Order consumer"]
    FQ --> FC["Fallback inspector<br/>phân loại + cảnh báo"]
~~~

Với sơ đồ này:

| Message | Routing key | Queue nhận |
| --- | --- | --- |
| A | `order.created` | `orders.created.q` |
| B | `order.refunded` | **`orders.unroutable.q`** |
| C | `order.cancelled` | **`orders.unroutable.q`** |

**Tại sao chọn fanout cho AE?** Fanout không yêu cầu thêm điều kiện routing key, nên một queue dự phòng có thể nhận các message chưa được route từ exchange chính. Nếu AE là direct/topic mà không có binding key khớp, message vẫn có thể bị unroutable ở **cấp AE**.

### AE không phải một queue

`orders.unroutable` vẫn là **exchange** và không tự lưu message. Phải **bind một queue** để dữ liệu có nơi chờ consumer. Chỉ khai báo AE nhưng quên queue/binding dự phòng sẽ không đạt mục tiêu bảo vệ message.

### Vòng đời của topology

Trong ví dụ production lâu dài, thường chọn:

| Tài nguyên | Thuộc tính nên xem xét |
| --- | --- |
| Exchange chính | `durable=true`, thuộc đúng vhost, tên ổn định |
| Alternate exchange | `durable=true`, `fanout` hoặc loại được thiết kế rõ |
| Queue nghiệp vụ | Durable, loại queue theo yêu cầu chịu lỗi |
| Queue fallback | Durable; cân nhắc **quorum queue** nếu cần replication, dựa trên tài nguyên/phiên bản |
| Message | Persistent và có định danh `eventId`/`messageId` |
| Publisher | Publisher confirms; `mandatory` nếu cần phát hiện trường hợp không còn đích |
| Fallback consumer | Xử lý idempotent, giám sát, phân loại và quy trình replay |

**Durable không đồng nghĩa exactly-once hoặc không mất dữ liệu.** Nó cần được kết hợp với xác nhận publish, lưu trữ phù hợp, chính sách TTL/giới hạn và phương án khôi phục.

## 5. Khai báo AE: argument và policy

RabbitMQ có thể cấu hình alternate exchange cho **exchange nguồn** bằng:

1. **Exchange argument `alternate-exchange`** lúc declare.
2. **Policy** của RabbitMQ với khóa cấu hình `alternate-exchange` áp dụng cho exchange phù hợp.

### 5.1. Khai báo bằng exchange argument

Một lời gọi AMQP minh họa:

~~~java
channel.exchangeDeclare(
    "orders.events",
    com.rabbitmq.client.BuiltinExchangeType.DIRECT,
    true, false,
    java.util.Map.of("alternate-exchange", "orders.unroutable")
);
~~~

**Tên khóa chính xác là `alternate-exchange`**, không phải `x-dead-letter-exchange`. Nó nằm trên **exchange chính**, không phải trên queue nghiệp vụ. Broker sẽ thử route qua AE khi message không được định tuyến từ exchange nguồn.

Khi một exchange đã được tạo, khai báo lại **cùng tên nhưng khác argument không tương đương** có thể dẫn tới `PRECONDITION_FAILED` và đóng channel. Vì vậy không nên tự tiện thay argument của exchange production bằng một lệnh declare mới.

### 5.2. Sử dụng policy trong vận hành

Ví dụ ý tưởng cấu hình policy:

~~~json
{
  "alternate-exchange": "orders.unroutable"
}
~~~

Trong **RabbitMQ Management UI**, quản trị viên có thể tạo policy chỉ áp dụng cho exchange nguồn cần bảo vệ, ví dụ tên chính xác `orders.events`, trên đúng vhost. Việc dùng policy giúp đổi cấu hình trong quy trình vận hành thay vì phải sửa cứng argument trong từng ứng dụng.

**Lưu ý về ưu tiên:** alternate exchange khai báo tường minh bằng **client x-arguments** thường có ưu tiên so với **regular policy** cho cùng thuộc tính. Nếu hệ thống đã hardcode `alternate-exchange` trong code, việc chỉ cập nhật policy có thể không thay đổi tác dụng như mong muốn. Hãy chọn một nguồn cấu hình chủ đạo, kiểm tra trạng thái exchange thực tế và cách áp dụng policy theo phiên bản broker.

### 5.3. Thứ tự tạo tài nguyên

Một thứ tự dễ kiểm tra trong lab:

1. Tạo `orders.unroutable` (fanout, durable).
2. Tạo `orders.unroutable.q` (durable).
3. Bind queue dự phòng vào AE.
4. Tạo `orders.events` với argument AE (hoặc áp dụng policy cho exchange nguồn).
5. Tạo `orders.created.q` và binding `order.created`.
6. Publish thử **một routing key khớp** và **một routing key không khớp**.

Nếu vận hành topology qua migration, đừng sửa/xóa tài nguyên đang mang message mà chưa có phương án tương thích và xử lý backlog.

## 6. `mandatory`, `basic.return` và publisher confirms

Publisher có thể gửi:

~~~java
channel.basicPublish(
    "orders.events",   // exchange
    "order.refunded",  // routing key
    true,              // mandatory
    properties,
    body
);
~~~

`mandatory=true` yêu cầu broker **trả message về publisher** bằng `basic.return` khi message không thể được định tuyến tới queue cuối cùng theo các cơ chế routing được hỗ trợ.

### Bảng kết hợp AE và mandatory

| Exchange chính | AE | `mandatory` | Điều publisher thường thấy |
| --- | --- | --- | --- |
| Route được vào queue thường | Không cần dùng | `true` hoặc `false` | Không có `basic.return` do lỗi unroutable |
| Không route, **AE route được** tới fallback queue | Có, hoạt động | `true` | **Không có `basic.return`** cho việc unroutable ở exchange chính |
| Không route, AE cũng **không tìm được queue** | Có nhưng không có đường đích cuối | `true` | Có thể nhận `basic.return` |
| Không route và không có AE | Không | `true` | Có thể nhận `basic.return` |
| Không route và không có AE | Không | `false` | Message có thể bị loại bỏ mà không có return |

Do đó, **không có `basic.return` không chứng minh message đã đến queue nghiệp vụ mong muốn**: nó có thể đã được chuyển sang fallback queue qua AE.

### `basic.return` khác publisher confirm

- **Publisher return:** báo rằng message không có đường định tuyến phù hợp đến queue.
- **Publisher confirm:** broker ack/nack **lần publish** theo cơ chế xác nhận; confirm không phải consumer ack.
- Một message unroutable có thể có **return** và vẫn có **publisher confirm ack**. Vì thế chỉ đọc trạng thái ack của publisher không đủ để phát hiện lỗi routing.
- RabbitMQ gửi `basic.return` trước publisher confirm cho một message mandatory không định tuyến được, nhưng các callback phía client có thể được xử lý bất đồng bộ. Đừng thiết kế logic dựa vào giả định một lệnh `basicPublish` đồng bộ trả về kết quả routing.

**Nếu channel/connection đứt**, không nhận return cũng không đồng nghĩa publish thành công. Kết quả không chắc chắn cần được ghi nhận và xử lý theo chính sách retry/idempotency.

## 7. Ví dụ RabbitMQ Java Client: AE cứu một sự kiện chưa có binding

Ví dụ dưới đây dùng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`). Giả sử broker lắng nghe tại `localhost:5672`, vhost `orders-dev` đã tồn tại và user có quyền khai báo exchange, queue, binding. Mã tạo topology và gửi **hai message khác routing key**.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public final class AlternateExchangeDemo {
    private static final String MAIN = "orders.events";
    private static final String AE = "orders.unroutable";
    private static final String NORMAL_QUEUE = "orders.created.q";
    private static final String FALLBACK_QUEUE = "orders.unroutable.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            // 1. Tạo đích dự phòng trước.
            channel.exchangeDeclare(AE, BuiltinExchangeType.FANOUT, true);
            channel.queueDeclare(
                FALLBACK_QUEUE, true, false, false, null);
            channel.queueBind(FALLBACK_QUEUE, AE, "");

            // 2. Exchange chính chuyển unroutable messages sang AE.
            channel.exchangeDeclare(
                MAIN, BuiltinExchangeType.DIRECT,
                true, false,
                Map.of("alternate-exchange", AE));

            channel.queueDeclare(
                NORMAL_QUEUE, true, false, false, null);
            channel.queueBind(NORMAL_QUEUE, MAIN, "order.created");

            // 3. Bật publisher confirms (khác với xác nhận của consumer).
            channel.confirmSelect();

            publish(channel, "order.created", "evt-1001");
            publish(channel, "order.refunded", "evt-1002");

            // 4. Chờ publisher confirms cho hai lần gửi trong lab.
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Broker confirmed both publishes");
        }
    }

    private static void publish(
            Channel channel, String routingKey, String eventId)
            throws Exception {
        String json = "{\"eventId\":\"" + eventId + "\","
            + "\"eventType\":\"" + routingKey + "\"}";

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(UUID.randomUUID().toString())
            .contentType("application/json")
            .deliveryMode(2)
            .headers(Map.of(
                "eventId", eventId,
                "originalExchange", MAIN,
                "originalRoutingKey", routingKey
            ))
            .build();

        channel.basicPublish(
            MAIN, routingKey, true, props,
            json.getBytes(StandardCharsets.UTF_8)
        );
        System.out.printf(
            "published eventId=%s key=%s%n", eventId, routingKey);
    }
}
~~~

**Kết quả dự kiến** khi hai queue trống và chưa có consumer:

- `orders.created.q` nhận `evt-1001` (đường bình thường).
- `orders.unroutable.q` nhận `evt-1002` (không khớp binding trên MAIN, được AE fanout đưa vào queue dự phòng).
- Vì cả hai message đã có queue đích cuối cùng, `mandatory=true` **không làm `evt-1002` bị trả về publisher**.

### Vì sao đặt `originalExchange` và `originalRoutingKey`?

Queue dự phòng có thể thu gom message từ nhiều nguồn. Hai header tùy biến này giúp consumer dự phòng hiểu **publisher ban đầu định gửi đến đâu và bằng key nào** mà không phải đoán từ dữ liệu delivery. RabbitMQ không tự bắt buộc các header này. Cần thống nhất hợp đồng dữ liệu khi thêm service khác sử dụng AE.

Message trong ví dụ có `eventId` ổn định theo sự kiện và `messageId` cho lần đóng gói hiện tại. Trong hệ thống production, **eventId nên được tạo khi ghi sự kiện hoặc outbox**, trước khi thử publish, để có thể giữ nguyên qua các lần retry.

### Những giới hạn của demo

Ví dụ tạo topology và publish; chưa có consumer xử lý fallback queue, chưa có chính sách giữ message, kiểm tra return callback hoặc retry. `waitForConfirmsOrDie` không biến một lần publish thành exactly-once và không chứng minh consumer đã thực thi logic nghiệp vụ.

## 8. Java Client: nhận `basic.return` khi cả đường dự phòng cũng hỏng

Để quan sát `mandatory`, có thể **tạm thời gỡ binding fallback queue** trong vhost lab, hoặc thử một exchange riêng không có AE và không có queue đích. Với Java Client, đăng ký return listener **trước khi publish**:

~~~java
import com.rabbitmq.client.Channel;

// Giả định channel còn mở; chỉ dùng trên môi trường lab.
channel.addReturnListener(
    (replyCode, replyText, exchange, routingKey, props, body) -> {
        System.err.printf(
            "RETURN code=%d reason=%s exchange=%s key=%s messageId=%s%n",
            replyCode, replyText, exchange, routingKey,
            props.getMessageId()
        );
        // Production: ghi nhận để điều tra, không nuốt lỗi âm thầm.
    }
);

// Publisher phải gửi mandatory=true.
channel.basicPublish(
    "orders.events", "order.unknown",
    true, properties, bodyBytes
);
~~~

Đây là **snippet minh họa**: `properties` và `bodyBytes` do chương trình caller cung cấp, listener nhận return bất đồng bộ. Trong một chương trình kết thúc ngay sau publish, cần giữ connection hoạt động đủ để nhận callback và xử lý confirm/timeout; không lấy việc callback chưa kịp chạy làm bằng chứng đã route thành công.

Trong production, return handler nên ghi **`messageId`/`eventId`**, exchange, routing key, mã và lý do trả về, rồi đưa sự kiện vào một cơ chế xử lý lỗi **bền vững** (ví dụ outbox, lưu trữ riêng, hàng đợi giám sát nếu đường route còn hoạt động). **Không tự publish vô hạn lại vào cùng exchange/key** vì topology không khớp sẽ không tự biến thành đúng.

## 9. Spring AMQP: khai báo alternate exchange và các binding

Với **Spring Boot** có `spring-boot-starter-amqp`, cấu hình kết nối tới một vhost lab:

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: orders-dev
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
~~~

Hai thông tin xác thực dùng **biến môi trường/secret**, không hardcode trong mã nguồn.

Khai báo topology bằng các bean Spring AMQP:

~~~java
import java.util.Map;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrdersFallbackTopology {
    public static final String MAIN = "orders.events";
    public static final String AE = "orders.unroutable";
    public static final String NORMAL = "orders.created.q";
    public static final String FALLBACK = "orders.unroutable.q";

    @Bean
    FanoutExchange ordersUnroutableExchange() {
        return new FanoutExchange(AE, true, false);
    }

    @Bean
    DirectExchange ordersMainExchange() {
        // Argument alternate-exchange được đặt ở exchange chính.
        return new DirectExchange(
            MAIN, true, false, Map.of("alternate-exchange", AE));
    }

    @Bean
    Queue ordersCreatedQueue() {
        return QueueBuilder.durable(NORMAL).build();
    }

    @Bean
    Queue ordersUnroutableQueue() {
        return QueueBuilder.durable(FALLBACK).build();
    }

    @Bean
    Binding normalBinding(
            @Qualifier("ordersCreatedQueue") Queue queue,
            @Qualifier("ordersMainExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
            .to(exchange).with("order.created");
    }

    @Bean
    Binding fallbackBinding(
            @Qualifier("ordersUnroutableQueue") Queue queue,
            @Qualifier("ordersUnroutableExchange") FanoutExchange exchange) {
        return BindingBuilder.bind(queue).to(exchange);
    }
}
~~~

Với `RabbitAdmin` được cấu hình phù hợp, các bean có thể được khai báo lên broker. Ở môi trường production, nhóm vận hành có thể dùng policy/migration thay vì để mọi ứng dụng runtime tự khai báo. Nếu đã áp dụng policy cho exchange chính, **không đồng thời hardcode argument khác giá trị** rồi kỳ vọng policy ghi đè.

### Spring publisher và callback return

~~~java
import java.util.UUID;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;

        // Ví dụ lab: một nơi duy nhất đăng ký callback cho RabbitTemplate.
        template.setReturnsCallback(returned -> {
            System.err.printf(
                "UNROUTABLE exchange=%s key=%s reason=%s%n",
                returned.getExchange(),
                returned.getRoutingKey(),
                returned.getReplyText()
            );
        });
        template.setConfirmCallback((correlation, ack, cause) -> {
            if (!ack) {
                System.err.printf(
                    "PUBLISH NACK id=%s cause=%s%n",
                    correlation == null ? "unknown" : correlation.getId(),
                    cause
                );
            }
        });
    }

    public void send(String eventId, String routingKey, String json) {
        CorrelationData confirmId = new CorrelationData(eventId);
        template.convertAndSend(
            OrdersFallbackTopology.MAIN,
            routingKey,
            json,
            message -> {
                var p = message.getMessageProperties();
                p.setMessageId(UUID.randomUUID().toString());
                p.setContentType("application/json");
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                p.setHeader("eventId", eventId);
                p.setHeader("originalExchange", OrdersFallbackTopology.MAIN);
                p.setHeader("originalRoutingKey", routingKey);
                return message;
            },
            confirmId
        );
    }
}
~~~

Ví dụ sử dụng overload `convertAndSend(exchange, routingKey, object, MessagePostProcessor, CorrelationData)` của Spring AMQP trong các phiên bản có hỗ trợ. Với message JSON, hãy dùng converter thích hợp thay vì mặc định coi chuỗi JSON đã tương đương một đối tượng domain có schema; ví dụ trên đặt `contentType` và `deliveryMode` tường minh cho chuỗi JSON minh họa.

**Hai điểm cần hiểu:**

1. `CorrelationData` ở publisher dùng **liên kết kết quả confirm của lần publish**, không tự động là property AMQP `correlationId` dùng cho request/reply.
2. Khi AE đưa message tới fallback queue, **returns callback sẽ không chạy vì exchange đã route thành công ở tầng dự phòng**. Muốn biết có bao nhiêu event bị fallback, phải quan sát **fallback queue/consumer** và các chỉ số liên quan.

Trong ứng dụng có nhiều publisher dùng chung `RabbitTemplate`, nên đăng ký confirm/returns callback **tập trung một lần**, không để từng service tự ghi đè callback của nhau. Ví dụ chỉ trình bày API, chưa tạo hệ thống persistence và xử lý retry hoàn chỉnh.

## 10. Consumer của queue dự phòng nên làm gì?

**Fallback queue không phải “thùng rác” để bỏ qua dữ liệu.** Nếu xử lý sự kiện quan trọng, nên có một luồng kiểm tra:

~~~mermaid
flowchart TD
    F[("orders.unroutable.q")] --> C["Fallback inspector"]
    C --> V{"Payload, schema,<br/>key, nguồn hợp lệ?"}
    V -->|"Sai định tuyến có thể sửa"| T["Ghi nhận sự cố<br/>sửa topology/routing key"]
    V -->|"Không hợp lệ / nghi ngờ"| I["Cách ly + cảnh báo"]
    T --> R{"Replay được phê duyệt?"}
    R -->|"Có"| P["Republish có kiểm soát<br/>và idempotency"]
    R -->|"Không"| K["Giữ trạng thái điều tra"]
    P --> Q["Queue đích phù hợp"]
~~~

Một fallback consumer cơ bản cần:

- Ghi **eventId/messageId**, exchange/routing key ban đầu, vhost, thời điểm, `eventType`, phiên bản schema và lỗi phân loại.
- Theo dõi **nguyên nhân**: publisher dùng key mới chưa có binding; cấu hình sai vhost; queue/binding bị xóa; hay event type không hợp lệ.
- Chỉ **ack** sau khi đã lưu kết quả kiểm tra hoặc thực hiện công việc bền vững mà nghiệp vụ quy định.
- Có retry giới hạn, backoff và DLQ riêng cho lỗi xử lý *của chính fallback consumer*; tránh loop vô hạn.
- Có quy trình replay rõ ràng và **khóa idempotency** khi message có thể đã tạo tác dụng ở một nhánh khác.

### Ví dụ đọc metadata bằng Spring AMQP

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class UnroutableInspector {
    @RabbitListener(queues = OrdersFallbackTopology.FALLBACK)
    public void inspect(Message message) {
        var props = message.getMessageProperties();
        var headers = props.getHeaders();
        System.out.printf(
            "fallback messageId=%s eventId=%s from=%s key=%s%n",
            props.getMessageId(),
            headers.get("eventId"),
            headers.get("originalExchange"),
            headers.get("originalRoutingKey")
        );

        // Lab: chỉ quan sát. Production: lưu hồ sơ kiểm tra
        // và xử lý ngoại lệ theo chính sách để tránh thất lạc sự kiện.
    }
}
~~~

Với listener container dùng `AUTO` acknowledgement, Spring thường ack khi phương thức kết thúc bình thường. Nếu code chỉ `System.out.println` rồi trả về, message **có thể bị loại khỏi queue** mà chưa được lưu để điều tra. Vì vậy ví dụ trên **không phải** một fallback processor production; ở production cần ghi lại sự kiện hoặc điều tra trong hệ thống bền vững trước khi ack.

## 11. Alternate exchange khác dead-letter exchange (DLX)

Hai cơ chế đều có thể dùng từ “exchange dự phòng”, nhưng **kích hoạt tại các giai đoạn khác nhau**:

| Tiêu chí | **Alternate exchange (AE)** | **Dead-letter exchange (DLX)** |
| --- | --- | --- |
| Được cấu hình trên | **Exchange nguồn**, bằng argument/policy `alternate-exchange` | **Queue nguồn**, bằng `dead-letter-exchange` hoặc policy tương ứng |
| Khi nào dùng? | Message chưa route được tới queue theo đường định tuyến bình thường | Message đã vào queue nhưng bị reject/nack không requeue, hết TTL, vượt giới hạn hoặc điều kiện dead-letter khác |
| Câu hỏi giải quyết | “Không có queue nào nhận message này?” | “Queue đã nhận nhưng không còn giữ/xử lý message này?” |
| Nơi message đi tiếp | Exchange dự phòng rồi qua binding tới queue | DLX rồi qua binding tới DLQ hoặc queue khác |
| Có thay consumer acknowledgement? | Không | Không |
| Có tự retry công việc ứng dụng? | Không | Không; retry cần topology/chính sách và logic phù hợp |

~~~mermaid
flowchart LR
    P["Publisher"] --> E{"orders.events"}
    E -->|"Không có binding khớp"| AE{"orders.unroutable<br/>AE"}
    AE --> AQ[("orders.unroutable.q")]
    E -->|"Routing khớp"| Q[("orders.created.q")]
    Q -->|"Reject / TTL / điều kiện DLX"| DLX{"orders.dlx"}
    DLX --> DQ[("orders.failed.q")]
~~~

Một message bị consumer xử lý lỗi **không tự quay về AE** chỉ vì exchange ban đầu có AE. Nó đã qua bước định tuyến đầu tiên. Hãy cấu hình DLX/DLQ cho queue xử lý lỗi và chính sách retry độc lập.

**Không nhầm `alternate-exchange` với `x-dead-letter-exchange`.** Một cái là thuộc tính của exchange nguồn, một cái gắn với queue (hoặc policy của queue). Gắn nhầm sẽ không tạo đường dự phòng đúng thời điểm.

## 12. Lab từng bước: kiểm chứng AE và publisher returns

**Phạm vi:** vhost lab `orders-dev`, không dùng queue production. Có thể dùng Java Client, Spring AMQP hoặc RabbitMQ Management UI có quyền tạo tài nguyên. Bảng kết quả dưới đây giả định chưa có message cũ, chưa có consumer và không có binding ngoài những gì lab tạo.

### 12.1. Tạo sơ đồ

| Tài nguyên | Thuộc tính | Liên kết |
| --- | --- | --- |
| `orders.events` | Direct, durable, `alternate-exchange=orders.unroutable` | Exchange chính |
| `orders.created.q` | Durable queue | Binding `order.created` từ `orders.events` |
| `orders.unroutable` | Fanout, durable | Exchange dự phòng |
| `orders.unroutable.q` | Durable queue | Binding từ `orders.unroutable` |

Với Management UI, khi tạo exchange chính có thể nhập argument `alternate-exchange` kiểu **string** với giá trị `orders.unroutable`. Nếu đã có exchange cùng tên mà không có argument này, **đừng thử redeclare xung đột**; dùng exchange lab mới hoặc quy trình cấu hình policy/migration phù hợp.

### 12.2. Gửi ba message

| Lần gửi | Exchange | Routing key | Dự kiến |
| --- | --- | --- | --- |
| A | `orders.events` | `order.created` | `orders.created.q` +1 |
| B | `orders.events` | `order.refunded` | `orders.unroutable.q` +1 |
| C | `orders.events` | `order.cancelled` | `orders.unroutable.q` +1 |

Nếu hai queue ban đầu trống và không có consumer:

~~~text
orders.created.q        messages_ready = 1
orders.unroutable.q     messages_ready = 2
~~~

Kết quả này chứng minh **AE có queue đích**; không chứng minh mọi lần publish từ mọi client đã được confirm hoặc mọi message đều có vòng đời an toàn.

### 12.3. Quan sát bằng CLI

Từ máy/pod có `rabbitmqctl` và quyền quản trị thích hợp:

~~~bash
rabbitmqctl list_exchanges -p orders-dev name type durable arguments
rabbitmqctl list_bindings -p orders-dev
rabbitmqctl list_queues -p orders-dev name messages_ready messages_unacknowledged consumers
~~~

Đối chiếu tên exchange, `alternate-exchange`, binding và số lượng message ready. Nếu có consumer chạy, `messages_ready` có thể bằng 0 vì consumer đã nhận/ack; hãy xem log và chỉ số delivered/acked.

### 12.4. Kiểm chứng return khi fallback không còn đích

Trong **vhost lab**, tạm bỏ binding giữa `orders.unroutable` và `orders.unroutable.q`, **không xóa queue chứa dữ liệu**. Publish message D với routing key `order.unknown` và `mandatory=true`, đồng thời bật return callback.

Kỳ vọng: exchange chính không có binding khớp; AE fanout không có queue được bind; message D **không có queue đích cuối** và có thể được trả về bằng `basic.return`. Sau khi thử, tạo lại binding fallback.

Điều quan trọng là **phân biệt việc gỡ binding với xóa queue**: queue có thể đang giữ dữ liệu từ A–C, nên không xóa tài nguyên để tạo lỗi mô phỏng.

### 12.5. Kiểm chứng trường hợp exchange không tồn tại

Thử trong một chương trình lab riêng publish vào exchange `orders.no-such-exchange`. Đây không phải ca AE xử lý được; broker có thể đóng channel với `NOT_FOUND`. Ứng dụng phải chẩn đoán lỗi khai báo/topology, thay vì chờ message xuất hiện ở `orders.unroutable.q`.

### 12.6. Thêm binding mới

Tạo binding `order.refunded → orders.refunded.q` trên exchange chính, rồi publish **message mới** `order.refunded`. Lúc này exchange chính có queue đích, nên message mới **không đi sang AE**. Những message `order.refunded` cũ đã nằm ở fallback queue **không tự được chuyển sang queue mới**; muốn xử lý chúng cần quy trình replay có kiểm soát.

## 13. Vì sao có AE mà vẫn thất lạc hoặc sai đích?

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Publish thành công nhưng fallback queue trống | Message thật ra đã khớp một binding khác; consumer đã ack; sai vhost; thiếu AE argument/policy | Kiểm tra binding, exchange arguments, vhost và log consumer |
| Broker báo `NOT_FOUND` | Exchange nguồn không tồn tại | Khai báo đúng source exchange, không đổ lỗi cho AE |
| `PRECONDITION_FAILED` khi declare | Exchange có sẵn với type/arguments khác | So sánh topology hiện tại; dùng migration/policy hợp lệ |
| Callback return chạy dù có AE | AE không route vào queue cuối hoặc cấu hình sai | Kiểm tra existence/type/binding của AE |
| Không có return nhưng queue nghiệp vụ không tăng | Message đã đi vào AE hoặc một queue khác; consumer xử lý quá nhanh | Quan sát cả fallback queue và tất cả binding |
| Queue fallback tăng mãi | Producer dùng routing key không được hỗ trợ, deploy thiếu binding hoặc consumer fallback ngừng chạy | Cảnh báo, phân loại lỗi, sửa hợp đồng routing |
| Replay xong lại vào fallback | Chưa sửa binding/key hoặc vẫn publish sai exchange/vhost | Dừng vòng lặp, sửa topology trước khi replay |
| Một sự kiện bị xử lý hai lần | Republish sau timeout, consumer redelivery hoặc replay thiếu idempotency | Dùng `eventId` ổn định và kiểm soát tác dụng phụ |
| Queue dự phòng bị đầy | Không có consumer, TTL/queue limit hoặc backlog tăng | Điều chỉnh năng lực tiêu thụ, policy, cảnh báo và quy trình điều tra |

**AE không giám sát sự kỳ vọng của từng consumer.** Nếu `orders.events` route message vào `audit.q` nhưng thiếu binding tới `billing.q`, message đã có ít nhất một đích hợp lệ nên AE không tự nhận được một bản sao để báo rằng billing không nhận. Muốn kiểm tra *mọi đích bắt buộc*, cần smoke test topology, quan sát theo queue và hợp đồng routing của từng dịch vụ.

## 14. Replay message trong fallback queue một cách an toàn

Không nên tự động publish lại mọi message từ fallback queue **ngay lập tức với exchange/key cũ**: nếu topology chưa thay đổi, message sẽ đi vòng về chính fallback queue, gây tăng tải và khó truy vết.

Quy trình gợi ý:

1. **Cách ly và ghi nhận:** lưu `eventId`, `messageId`, `originalExchange`, `originalRoutingKey`, body hash hoặc metadata cần thiết; lưu lý do và thời điểm fallback.
2. **Phân loại lỗi:** routing key mới chưa hỗ trợ, typo, sai môi trường, consumer tạm ngừng hay message không hợp đồng.
3. **Khắc phục nguyên nhân:** sửa binding/exchange/schema hoặc yêu cầu producer sửa key; kiểm thử bằng một message canary.
4. **Đánh giá trùng lặp:** kiểm tra sự kiện đã tác động một phần ở consumer khác chưa; dùng idempotency theo khóa nghiệp vụ/event.
5. **Republish có giới hạn:** dùng exchange/routing key đã được phê duyệt; đặt backoff, rate limit và tối đa số lần replay.
6. **Theo dõi kết quả:** publisher confirm + returns, backlog queue đích, consumer ack và log correlation; chỉ đánh dấu hoàn tất sau các bước xác minh phù hợp.

Trong hệ thống có **transactional outbox**, bản ghi sự kiện gốc có thể hỗ trợ xác định `eventId` và trạng thái phát. Nếu replay qua nhiều consumer, mỗi consumer cần idempotency riêng; một queue được phục hồi không đảm bảo tất cả tác dụng nghiệp vụ xảy ra đúng một lần.

### Ví dụ ghi nhận replay

~~~json
{
  "eventId": "evt-1002",
  "originalMessageId": "msg-1",
  "originalExchange": "orders.events",
  "originalRoutingKey": "order.refunded",
  "replayMessageId": "msg-2",
  "replayReason": "missing-binding-fixed",
  "attempt": 1,
  "requestedBy": "operations-workflow"
}
~~~

Đây là **metadata ứng dụng minh họa**, không phải schema broker tự sinh. Các giá trị `attempt`, `requestedBy` cần được hệ thống audit quản lý, không tự suy ra từ delivery tag hoặc cờ redelivered.

## 15. Bảo mật, tính bền và giới hạn tải của đường dự phòng

Một fallback queue có thể chứa message bất ngờ từ nhiều service, kể cả thông tin nghiệp vụ nhạy cảm. Cần thiết kế tương xứng:

| Vấn đề | Khuyến nghị |
| --- | --- |
| **Quyền truy cập** | Dùng vhost và ACL ít quyền; không cho mọi service đọc queue dự phòng |
| **Mã hóa** | Dùng TLS khi truyền qua mạng cần bảo vệ, quản lý secret riêng |
| **Message persistence** | Queue durable, message persistent, publisher confirm; chọn quorum queue nếu yêu cầu replication phù hợp |
| **Backlog** | Theo dõi `messages_ready`, tốc độ publish/consume, số consumer và dung lượng |
| **Giới hạn queue** | TTL, max-length/max-length-bytes và overflow cần được chọn có chủ ý; tránh cấu hình làm mất sự kiện quan trọng |
| **Không gian đĩa** | Cảnh báo disk alarm, memory alarm và flow control; tránh biến fallback queue thành nơi tích trữ vô hạn |
| **Lưu giữ và bảo mật dữ liệu** | Chính sách retention, tránh log toàn bộ payload có PII; cân nhắc mask và audit |
| **Dữ liệu xấu/poison message** | Retry giới hạn, DLQ của fallback consumer và quy trình cách ly |
| **Replication/cluster** | Kiểm tra loại queue, số replica, quorum, trạng thái node, recovery và test khôi phục |

Đối với sự kiện có giá trị cao, **không để chính sách max-length “drop-head” vô tình loại message cũ** mà không có cảnh báo hoặc phương án bảo toàn. Ngược lại, giữ mọi message vô thời hạn cũng có thể làm cạn dung lượng broker. Phải thống nhất giới hạn và chiến lược vận hành với yêu cầu nghiệp vụ.

### Nên theo dõi chỉ số nào?

- **Số message và tốc độ tăng ở fallback queue**: tín hiệu sớm cho thay đổi routing key hoặc deploy thiếu binding.
- **Số lượng publisher returns**: phát hiện thất bại cả đường routing cuối.
- **Publisher confirm nack/timeout**: phát hiện vấn đề khác routing, không trộn thành cùng một loại lỗi.
- **Số message vào DLQ** của queue nghiệp vụ và fallback consumer: phát hiện lỗi xử lý sau khi route.
- **Tỷ lệ xử lý, backlog, tuổi message, disk/memory alarms**: đánh giá nguy cơ quá tải.

Cảnh báo nên dựa trên baseline và mức nghiêm trọng: một hệ thống có fallback bình thường hiếm khi dùng có thể cảnh báo ngay khi backlog mới xuất hiện; môi trường khác cần ngưỡng theo tốc độ tích lũy và thời gian phục hồi. Không tự gán tất cả message trong fallback queue là “đã mất”.

## 16. Kịch bản lựa chọn thiết kế

| Nhu cầu | Phương án nên cân nhắc | Vì sao? |
| --- | --- | --- |
| Cần tự động giữ sự kiện không có binding thay vì loại bỏ | **AE fanout → fallback queue** | Broker thực hiện đường định tuyến bổ sung |
| Cần publisher nhận được tín hiệu khi hoàn toàn không có queue đích | **`mandatory` + returns** | Trả message về client khi cuối đường routing thất bại |
| Cần bảo vệ cả khi fallback queue bị gỡ binding | **AE + `mandatory`/returns** | Có thể nhận return nếu AE cũng không route được |
| Consumer đã nhận message nhưng xử lý lỗi | **DLX/DLQ + retry** | Lỗi xảy ra *sau* routing, không do AE |
| Cần nhiều service độc lập nhận cùng sự kiện | **Mỗi service một queue/binding** | AE không phải cơ chế fanout cho message đã route thành công |
| Muốn xử lý một event type mới | **Thêm binding/queue thích hợp rồi replay có chọn lọc** | Sửa nguyên nhân, không giữ mọi sự kiện mãi ở fallback |
| Cần biết từng queue bắt buộc đã nhận | **Smoke test + metrics theo queue + hợp đồng topology** | AE chỉ bắt message không route tới queue nào, không bắt thiếu một trong nhiều đích |

**Cách chọn ngắn gọn:** AE bảo vệ *khi exchange không tìm thấy đường đi*. Publisher returns cho *tín hiệu khi không còn đích cuối cùng*. DLX/DLQ xử lý *message đã vào queue nhưng bị loại khỏi luồng xử lý bình thường*. Ba thứ bổ sung lẫn nhau, không nên dùng tráo đổi.

## 17. Bài tập và câu hỏi tự đánh giá

1. Exchange `orders.events` có binding `order.created` nhưng producer gửi `order.refunded`. Tại sao message trở thành unroutable?
2. Nếu không có AE và publisher dùng `mandatory=false`, nguy cơ gì xảy ra dù publisher không nhận lỗi ngay?
3. Tại sao `orders.unroutable` phải có queue và binding? Exchange này có tự lưu message không?
4. Nếu AE là fanout, routing key `order.refunded` có cần được bind chính xác trên queue dự phòng không?
5. Trong trường hợp nào `mandatory=true` **không** tạo `basic.return` dù exchange chính không có binding phù hợp?
6. Publisher confirm ack có chứng minh message đã vào queue nghiệp vụ hay consumer đã xử lý không? Vì sao?
7. Phân biệt `alternate-exchange` trên exchange với `dead-letter-exchange` trên queue.
8. Nếu chỉ còn binding tới `audit.q` và mất binding tới `billing.q`, AE có tự phát hiện việc `billing.q` không nhận message không?
9. Một consumer fallback tự republish message với cùng exchange/key trong khi binding vẫn thiếu. Điều gì sẽ xảy ra và ngăn vòng lặp bằng cách nào?
10. Hãy thiết kế quy trình lưu `eventId`, cảnh báo, sửa topology và replay một sự kiện hoàn tiền, có tính đến publisher confirm và xử lý idempotent.

## 18. Tài liệu tham khảo

- [RabbitMQ — Alternate Exchanges](https://www.rabbitmq.com/docs/ae): cấu hình và hành vi alternate exchange.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): cơ chế exchange, binding và routing.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): `mandatory`, unroutable messages và publisher returns.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): phạm vi publisher confirm và consumer acknowledgement.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): xử lý message dead-letter sau khi vào queue.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): độ bền và replication của queue.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Channel`, `basicPublish`, return listener và properties.
- [Spring AMQP — Reference](https://docs.spring.io/spring-amqp/reference/): `RabbitTemplate`, publisher returns và khai báo topology.

### Ghi nhớ

**Thông điệp không được định tuyến** là thông điệp đã được gửi đến exchange hợp lệ nhưng **không có đường đi tới queue** theo topology hiện tại. Có hai cơ chế chủ đạo: **alternate exchange** để broker tự thử một đường dự phòng tới fallback queue, và **`mandatory`/publisher returns** để thông báo về publisher khi không còn đích nhận cuối cùng. AE chỉ có ý nghĩa nếu bản thân AE định tuyến được vào queue; khi AE đã đưa message tới fallback queue, publisher không nhận `basic.return` chỉ vì exchange chính không khớp. **DLX/DLQ là cơ chế khác**, phục vụ message đã vào queue nhưng bị reject, hết hạn hoặc dead-letter. Một hệ thống RabbitMQ tin cậy cần cả topology đúng, publisher confirms, consumer acknowledgements, xử lý retry/replay có giới hạn, idempotency, độ bền queue, bảo mật và giám sát backlog.
