# Phân biệt dữ liệu thông điệp với dữ liệu khai báo topology trong RabbitMQ

## 1. Hai nhóm dữ liệu thường bị nhầm lẫn

Trong một hệ thống nhắn tin bất đồng bộ với RabbitMQ, **dữ liệu thông điệp (message data)** và **dữ liệu khai báo topology (topology declaration data)** có vai trò, thời điểm sử dụng và vòng đời khác nhau. Hiểu ranh giới này giúp thiết kế đúng đường định tuyến, xây dựng publisher/consumer bằng Java hoặc Spring AMQP và tránh lỗi khi khởi động dịch vụ, triển khai phiên bản mới, retry hoặc vận hành cụm.

Ví dụ dịch vụ đơn hàng phát sự kiện `OrderCreated`:

- **Dữ liệu thông điệp** mô tả *đơn hàng nào vừa được tạo*, mã sự kiện, payload JSON, thuộc tính AMQP và routing key sử dụng cho **lần publish đó**.
- **Dữ liệu khai báo topology** mô tả *hạ tầng nhận sự kiện*: exchange `orders.events` thuộc loại nào, queue `orders.created.q` được cấu hình ra sao, binding nào nối exchange với queue, cùng những thiết lập áp dụng cho tài nguyên ấy.

Một thông điệp đi qua topology; bản thân thông điệp **không phải** là một lệnh tạo exchange, queue hay binding.

| Câu hỏi | Dữ liệu thông điệp | Dữ liệu khai báo topology |
|---|---|---|
| Nó mô tả gì? | Một sự kiện/lệnh/yêu cầu cụ thể cần được truyền đi. | Các tài nguyên và quy tắc chuyển tiếp trong broker. |
| Được dùng khi nào? | Khi publish, route, lưu và deliver từng message. | Khi khai báo, kiểm tra và quản lý tài nguyên broker. |
| Ví dụ | JSON body, `messageId`, `contentType`, header, routing key. | Exchange type, queue type, durable, auto-delete, binding key, queue arguments. |
| Thay đổi bao lâu một lần? | Có thể khác với mỗi sự kiện. | Thường thay đổi khi triển khai/cập nhật kiến trúc. |
| Ai sở hữu? | Ứng dụng phát sự kiện và hợp đồng dữ liệu giữa các dịch vụ. | Quy trình bootstrap hạ tầng/ứng dụng và quyền quản trị RabbitMQ. |
| Phạm vi | Một lần publish; nội dung có thể được sao chép đến nhiều queue. | Tài nguyên thường thuộc **virtual host (vhost)** cụ thể. |
| Khi dữ liệu sai | Consumer hiểu sai schema, thiếu thuộc tính, không route đúng. | Không có đích nhận, sai binding, lỗi khai báo lại, queue khác loại dự kiến. |

## 2. Đặt hai nhóm dữ liệu lên cùng một sơ đồ

```mermaid
flowchart LR
    subgraph CONTROL["Topology — các tài nguyên và quy tắc đã khai báo"]
      X{"Exchange<br/>orders.events<br/>type=topic"}
      Q[("Queue<br/>orders.created.q<br/>type=quorum")]
      X -->|"Binding key:<br/>orders.created"| Q
    end
    P["Publisher"]
    M["Message<br/>body: OrderCreated JSON<br/>properties: messageId, contentType<br/>routing key: orders.created"]
    C["Consumer"]
    P -->|"basic.publish"| M
    M -->|"exchange=orders.events"| X
    Q -->|"delivery"| C
```

Khi publisher gọi `basic.publish`, broker lấy **tên exchange** và **routing key** từ lệnh publish, sau đó đối chiếu với **exchange và binding đang tồn tại**. Nó không lấy `binding key` từ payload JSON. Consumer cuối cùng nhận body và properties của message, chứ không được gửi một bản khai báo topology đi kèm mỗi lần nhận.

Trong AMQP 0-9-1, có thể hình dung hai nhóm thao tác:

| Nhóm thao tác | Ví dụ AMQP | Tác động |
|---|---|---|
| **Khai báo/quản lý topology** | `exchange.declare`, `queue.declare`, `queue.bind`, `queue.unbind`, `queue.delete` | Tạo, xác minh hoặc thay đổi các tài nguyên và liên kết trong vhost. |
| **Truyền/tiêu thụ message** | `basic.publish`, `basic.deliver`, `basic.consume`, `basic.ack`, `basic.nack` | Gửi, giao và xác nhận các message trên topology đã có. |

`basic.consume` là đăng ký tiêu thụ tại thời điểm chạy; **consumer subscription** không đồng nghĩa khai báo một queue mới. `basic.ack` xác nhận lần giao message, không chỉnh sửa định nghĩa exchange/queue.

## 3. Dữ liệu thông điệp gồm những gì?

### 3.1. Body: nội dung nghiệp vụ

Đây là payload mà các dịch vụ thống nhất đọc và xử lý. Với JSON:

```json
{
  "eventId": "evt-1001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "occurredAt": "2026-11-28T03:00:00Z",
  "orderId": "ORD-42",
  "customerId": "CUS-8",
  "totalAmount": 250000,
  "currency": "VND"
}
```

`orderId`, `totalAmount` và `customerId` là **thông tin nghiệp vụ**; việc thêm trường `couponCode` hoặc tăng `schemaVersion` là thay đổi hợp đồng message. Thay đổi payload không yêu cầu tạo exchange mới, trừ khi hệ thống chủ động dùng versioning topology như một quyết định kiến trúc.

RabbitMQ xem body là **chuỗi byte**; broker không tự kiểm tra JSON schema hay hiểu `totalAmount`. Ứng dụng phải tự serialize/deserialize và kiểm tra dữ liệu.

### 3.2. AMQP properties: metadata của từng thông điệp

Properties giúp consumer diễn giải message hoặc giúp broker áp dụng hành vi liên quan đến message:

| Property | Ý nghĩa thông thường | Phạm vi |
|---|---|---|
| `contentType` | Gợi ý định dạng body, chẳng hạn `application/json`. | Message cụ thể. |
| `contentEncoding` | Encoding của nội dung, nếu ứng dụng sử dụng. | Message cụ thể. |
| `messageId` | ID để truy vết/khử trùng lặp phía ứng dụng. | Message cụ thể; RabbitMQ không tự deduplicate theo ID này. |
| `correlationId` | Liên kết request và response hoặc nhiều bước trong một workflow. | Message cụ thể. |
| `replyTo` | Địa chỉ phản hồi theo quy ước request/reply. | Message cụ thể. |
| `timestamp` | Thời điểm do publisher gán, không phải bằng chứng broker đã nhận lúc đó. | Message cụ thể. |
| `type` | Tên kiểu sự kiện theo quy ước ứng dụng. | Message cụ thể. |
| `deliveryMode=2` | Yêu cầu message persistent cho loại queue hỗ trợ. | Message cụ thể; không thay thế queue durability. |
| `expiration` | TTL theo **từng message**, thường thể hiện dưới dạng chuỗi mili giây. | Message cụ thể. |
| `priority` | Mức ưu tiên nếu queue phù hợp hỗ trợ và đã cấu hình. | Message cụ thể. |
| `headers` | Các cặp khóa/giá trị như `schema-version`, `trace-id`. | Message cụ thể; headers exchange có thể dùng để route. |

Không đưa khóa truy cập, mật khẩu hoặc thông tin khách hàng nhạy cảm vào headers chỉ để thuận tiện debug. Headers vẫn là dữ liệu đi cùng message và có thể bị log hoặc quan sát bởi thành phần được cấp quyền.

### 3.3. Thuộc tính của lần publish: routing key và exchange

Khi publish, ứng dụng cung cấp:

```text
exchange   = "orders.events"
routingKey = "orders.created"
mandatory  = true
properties = { messageId: "evt-1001", contentType: "application/json", ... }
body       = JSON bytes
```

**Routing key** là giá trị *tại thời điểm publish* để exchange quyết định đích nhận. Nó khác **binding key**, là điều kiện được khai báo khi nối exchange với queue.

- Với **direct exchange**, routing key của message so khớp chính xác binding key.
- Với **topic exchange**, binding key có thể là mẫu `orders.*` hoặc `orders.#`; message vẫn mang giá trị routing key cụ thể như `orders.created`.
- Với **fanout exchange**, routing key không quyết định queue nào nhận.
- Với **headers exchange**, broker dùng message headers và các điều kiện khai báo ở binding; routing key thường không được dùng để chọn đích.

Tên exchange trong lệnh publish là **tham chiếu đến tài nguyên**, không phải dữ liệu yêu cầu broker tạo exchange đó. Broker báo lỗi nếu exchange được chỉ định không tồn tại. Ngay cả khi exchange tồn tại, message có thể không được route đến queue nào nếu binding không khớp.

### 3.4. Đừng nhầm delivery metadata với business payload

Khi một consumer nhận message, nó còn có thể thấy `deliveryTag`, cờ `redelivered`, exchange nguồn và routing key đã dùng. Đây là metadata của **lần giao**, do broker cung cấp trong phương thức deliver:

- `deliveryTag` chỉ có ý nghĩa trên **channel** nhận và được dùng để ack/nack; không phải ID nghiệp vụ ổn định.
- `redelivered=true` gợi ý message có thể từng được giao trước đó, nhưng không chứng minh business operation đã chạy thành công.
- `eventId` trong body hoặc `messageId` là lựa chọn phù hợp hơn để thiết kế idempotency.

Một message có thể được giao lại với delivery tag mới sau khi consumer mất kết nối. Vì vậy, lưu `deliveryTag` vào database để khử trùng lặp là sai phạm vi.

## 4. Dữ liệu khai báo topology gồm những gì?

Topology thường được dựng trước khi publisher gửi hoặc consumer đăng ký nhận. Tài nguyên thuộc một **vhost** và có các đặc điểm tồn tại độc lập với từng message.

### 4.1. Exchange declaration

```text
exchange.declare(
  exchange = "orders.events",
  type = "topic",
  durable = true,
  autoDelete = false,
  arguments = {}
)
```

| Trường | Ý nghĩa |
|---|---|
| `exchange` | Tên exchange duy nhất trong phạm vi vhost. |
| `type` | Thuật toán định tuyến: `direct`, `topic`, `fanout`, `headers`, v.v. |
| `durable` | Có giữ định nghĩa exchange qua broker restart hay không. |
| `autoDelete` | Exchange có thể tự bị xóa khi đáp ứng điều kiện auto-delete. |
| `internal` | Nếu bật, ứng dụng không publish trực tiếp vào exchange, dùng cho exchange-to-exchange routing. |
| `arguments` | Thuộc tính mở rộng như `alternate-exchange` khi được hỗ trợ. |

Định nghĩa exchange **không lưu** `orderId`, `eventId`, JSON schema hay nội dung của các message.

### 4.2. Queue declaration

```text
queue.declare(
  queue = "orders.created.q",
  durable = true,
  exclusive = false,
  autoDelete = false,
  arguments = { "x-queue-type": "quorum" }
)
```

| Trường | Ý nghĩa |
|---|---|
| `queue` | Tên queue trong vhost. |
| `durable` | Có giữ định nghĩa queue qua broker restart; khác với persistence của từng message. |
| `exclusive` | Queue bị ràng buộc với connection khai báo và bị xóa khi connection đó đóng; thích hợp cho một số queue tạm thời. |
| `autoDelete` | Queue có thể tự xóa khi consumer cuối cùng không còn, theo điều kiện của broker. |
| `x-queue-type` | Loại queue, chẳng hạn `classic` hoặc `quorum` (tùy phiên bản/cấu hình). |
| `x-message-ttl` | TTL mặc định cho message nằm trong queue, đơn vị mili giây. |
| `x-dead-letter-exchange` | Exchange nhận message bị dead-letter nếu cấu hình hợp lệ. |
| `x-max-length` | Giới hạn số message trong queue khi loại queue hỗ trợ. |

Đây là cấu hình **áp dụng cho tài nguyên queue**. Chẳng hạn `x-message-ttl=60000` áp dụng quy tắc hết hạn tại queue; còn `expiration="60000"` trong AMQP property là TTL gắn với một message cụ thể. Khi cả hai được thiết lập, thời hạn hiệu lực tuân theo quy tắc của RabbitMQ; không nên coi chúng là một trường duy nhất.

**Queue type** là quyết định thiết kế quan trọng: quorum queue sử dụng cơ chế sao chép theo quorum, phù hợp nhiều kịch bản cần sẵn sàng cao nhưng có đặc tính, giới hạn và chi phí khác classic queue. Không thể chỉ thay `x-queue-type` trong code rồi kỳ vọng RabbitMQ chuyển đổi queue đã tồn tại sang loại khác.

### 4.3. Binding declaration

```text
queue.bind(
  queue = "orders.created.q",
  exchange = "orders.events",
  routingKey = "orders.created"
)
```

Binding là **quy tắc gắn exchange với queue**, tồn tại độc lập với những message đi qua:

| Thành phần | Giá trị ví dụ | Thuộc nhóm |
|---|---|---|
| Exchange đang được bind | `orders.events` | Topology. |
| Queue đích | `orders.created.q` | Topology. |
| Binding key | `orders.created` | Topology. |
| Routing key khi publish sự kiện A | `orders.created` | Dữ liệu lần publish A. |
| Routing key khi publish sự kiện B | `orders.cancelled` | Dữ liệu lần publish B. |

Binding trong ví dụ chỉ đưa sự kiện A vào queue. Nếu muốn nhận cả `orders.cancelled`, cần thêm binding phù hợp hoặc sửa thiết kế routing. **Đổi routing key trong payload JSON** không có tác dụng nếu publisher vẫn gọi `basic.publish` với routing key cũ.

Binding của headers exchange có thể chứa các argument như `x-match=all` và điều kiện header cụ thể. **Điều kiện là topology; giá trị header trên message được kiểm tra tại runtime**.

### 4.4. Policy, permissions và runtime state có phải topology?

Để phân biệt chính xác, nên chia thành ba lớp:

1. **Topology declaration:** exchanges, queues, bindings và các thuộc tính khai báo của chúng.
2. **Broker administration/configuration:** vhost, policies, operator policies, user, permissions, TLS, cluster/node configuration. Những mục này quản trị hoặc chi phối topology nhưng không phải body của message và không phải tất cả đều được khai báo bằng `queue.declare`.
3. **Runtime state:** số message `ready`/`unacked`, số consumer, connection/channel hiện mở, queue leader, tốc độ publish/deliver/ack. Đây là trạng thái đang vận hành, **không phải** định nghĩa topology mong muốn.

Ví dụ policy có thể cung cấp `dead-letter-exchange`, TTL hoặc giới hạn queue cho những queue khớp mẫu; việc cấu hình qua policy thường thuận tiện hơn nhúng cứng `x-arguments` trong ứng dụng vì có thể điều chỉnh theo chính sách hỗ trợ mà không cần khai báo lại queue. Một số thuộc tính, như loại queue đã tạo, không thể chuyển đổi tự do bằng policy.

## 5. Minh họa Java: lệnh khai báo và lệnh gửi message là hai việc riêng

Ví dụ dùng RabbitMQ Java Client (`com.rabbitmq:amqp-client`) và AMQP 0-9-1. Cấu hình exchange và queue được minh họa bằng một chương trình bootstrap; chương trình publisher chỉ cần tham chiếu topology đã có. Chọn RabbitMQ và Java Client có phiên bản hỗ trợ loại quorum queue được dùng.

### 5.1. Khai báo topology

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class DeclareOrderTopology {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                "orders.events", BuiltinExchangeType.TOPIC, true
            );
            channel.queueDeclare(
                "orders.created.q",
                true, false, false,
                Map.of("x-queue-type", "quorum")
            );
            channel.queueBind(
                "orders.created.q", "orders.events", "orders.created"
            );
        }
    }
}
```

Lời gọi `exchangeDeclare`, `queueDeclare` và `queueBind` trao đổi **dữ liệu khai báo topology** với broker. Chúng không tạo `OrderCreated` và không đặt message vào queue. Nếu chạy lại với định nghĩa tương thích, khai báo thường mang tính idempotent. Nếu queue đã tồn tại với các thuộc tính không tương đương, broker có thể đóng channel với lỗi `PRECONDITION_FAILED` (thường là mã 406).

### 5.2. Publish message

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public class PublishOrderCreated {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        String json = """
            {"eventId":"evt-1001","eventType":"OrderCreated",
             "schemaVersion":1,"orderId":"ORD-42"}
            """;

        AMQP.BasicProperties properties = new AMQP.BasicProperties.Builder()
            .contentType("application/json")
            .messageId("evt-1001")
            .type("OrderCreated")
            .headers(Map.of("schema-version", 1))
            .deliveryMode(2) // message persistent
            .build();

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.confirmSelect();
            channel.basicPublish(
                "orders.events", "orders.created", true,
                properties, json.getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5000);
        }
    }
}
```

Trong `basicPublish`, `"orders.events"` và `"orders.created"` là **tham số của lần gửi**, còn `properties` và `json` là metadata/body của message. Publisher không khai báo exchange, queue hay binding trong đoạn code này. Cờ `mandatory=true` cho phép broker trả `basic.return` nếu không route được; **ví dụ chưa đăng ký return listener**, nên cần bổ sung listener và xử lý returned messages trong ứng dụng thực tế. Publisher confirm chỉ cho biết broker nhận trách nhiệm theo cơ chế confirm; nó không có nghĩa consumer đã xử lý xong hoặc message chắc chắn đến đúng queue nghiệp vụ.

Phân biệt hai đoạn code giúp tránh quan niệm rằng *gửi một message sẽ tự tạo queue*. RabbitMQ yêu cầu topology phù hợp tồn tại; lựa chọn khai báo ở giai đoạn triển khai, ở startup ứng dụng hoặc qua quản trị hạ tầng phụ thuộc tổ chức.

## 6. Minh họa Spring AMQP: bean topology khác với message gửi qua RabbitTemplate

Trong Spring AMQP, `Declarables` biểu diễn tài nguyên cần khai báo qua `RabbitAdmin`, còn `RabbitTemplate` thực hiện gửi message:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRabbitConfiguration {
    @Bean
    public Declarables orderTopology() {
        TopicExchange exchange =
            new TopicExchange("orders.events", true, false);
        Queue queue =
            QueueBuilder.durable("orders.created.q").quorum().build();
        Binding binding = BindingBuilder
            .bind(queue).to(exchange).with("orders.created");
        return new Declarables(exchange, queue, binding);
    }
}
```

```java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void sendCreatedEvent(String json, String eventId) {
        rabbitTemplate.convertAndSend(
            "orders.events", "orders.created", json,
            message -> {
                message.getMessageProperties()
                    .setContentType("application/json");
                message.getMessageProperties().setMessageId(eventId);
                return message;
            }
        );
    }
}
```

Các đối tượng `TopicExchange`, `Queue`, `Binding` chứa **dữ liệu định nghĩa topology**. Chuỗi `json`, `eventId` và các properties của `Message` chứa **dữ liệu thông điệp**. Với cấu hình Spring phù hợp, `RabbitAdmin` có thể tự khai báo các bean topology khi thiết lập connection; nếu quy trình triển khai quản lý topology tập trung, cần điều chỉnh auto-declaration cho nhất quán.

Đoạn `RabbitTemplate` chỉ minh họa phân biệt hai lớp dữ liệu. Muốn sản xuất tin cậy cần cấu hình và xử lý publisher confirms, returned messages, retry và idempotency thích hợp. Cũng cần cấu hình JSON converter nếu truyền object Java thay vì JSON string; đừng nhầm Java object serialization mặc định với JSON.

## 7. Những cặp dễ nhầm nhất

| Dễ nhầm | Dữ liệu message | Dữ liệu topology | Hệ quả nếu nhầm |
|---|---|---|---|
| Routing key / binding key | `routingKey="orders.created"` ở `basic.publish`. | `queueBind(..., "orders.*")` ở topic exchange. | Publish xong nhưng không có queue phù hợp; không phải lỗi JSON body. |
| Per-message TTL / queue TTL | Property `expiration="30000"`. | Queue argument `x-message-ttl=30000` hoặc policy tương ứng. | Đặt nhầm nơi khiến tất cả message hoặc chỉ một message hết hạn ngoài dự tính. |
| Persistent message / durable queue | `deliveryMode=2`. | `durable=true` khi khai báo queue. | Chỉ bật một thuộc tính không đủ cho yêu cầu phục hồi sau restart. |
| Headers / headers binding | `headers={"region":"vn"}` trên message. | Binding arguments: `x-match`, `region`. | Không đặt quy tắc route đúng dù message có header. |
| Message ID / queue name | `messageId="evt-1001"`. | `queue="orders.created.q"`. | Không thể dùng message ID thay tên queue hoặc ngược lại. |
| Schema version / queue type | `schemaVersion=2` trong JSON/header. | `x-queue-type="quorum"`. | Nâng cấp hợp đồng event không biến đổi loại queue. |
| Message retry count / DLX | ID, số thử theo quy ước ứng dụng; broker có metadata dead-letter như `x-death`. | `x-dead-letter-exchange`, binding của DLX, policy retry. | Chỉ đặt header “retry” không tự tạo đường retry. |
| Reply address / queue declaration | Property `replyTo` chỉ địa chỉ phản hồi. | Queue phản hồi phải tồn tại hoặc sử dụng cơ chế direct reply-to được hỗ trợ. | Đặt `replyTo` không tạo một queue phản hồi bền vững. |

### Ví dụ sai và cách sửa

**Tình huống A — đã gửi JSON nhưng không thấy message trong queue.**

Publisher gửi đến exchange `orders.events` với routing key `orders.created.v2`. Queue lại chỉ bind với `orders.created` trên **direct** exchange. Vì không khớp, message không vào queue mong đợi. **Cách sửa:** cập nhật routing key của publisher cho khớp hợp đồng đã thiết kế, hoặc thêm binding mới khi cần nhận event version khác. Không sửa `eventType` trong JSON rồi kỳ vọng routing thay đổi.

**Tình huống B — đổi queue sang quorum trong code nhưng startup lỗi.**

Queue `orders.created.q` đã tồn tại ở dạng classic; code được đổi thành `x-queue-type=quorum` rồi gọi `queueDeclare` trên cùng tên. RabbitMQ có thể báo `PRECONDITION_FAILED` do khai báo không tương đương. **Cách sửa:** lên kế hoạch di chuyển queue/topology, chuyển luồng publisher/consumer và xử lý message tồn đọng theo yêu cầu nghiệp vụ; không xem việc sửa source code như một lệnh chuyển đổi queue đã tạo.

**Tình huống C — message persistent nhưng vẫn mất sau sự cố.**

Publisher đặt `deliveryMode=2`, nhưng queue không durable hoặc luồng publish không dùng publisher confirms. Cấu hình này chưa đáp ứng yêu cầu bảo đảm bền vững. **Cách sửa:** kết hợp topology bền vững, message persistence/phương án queue phù hợp và xác nhận publish; kiểm thử phục hồi theo loại lỗi cần chịu được.

**Tình huống D — thông điệp poison không đi vào DLQ.**

Consumer `basic.nack(requeue=false)`, nhưng queue không được cấu hình DLX hợp lệ hoặc DLX thiếu binding tới DLQ. **Cách sửa:** kiểm tra **cấu hình queue, exchange và binding**; việc thêm `"deadLetterQueue":"..."` vào payload JSON không tạo đường dead-letter.

## 8. Vòng đời, versioning và quyền truy cập

### 8.1. Hai nhịp thay đổi khác nhau

**Khi thêm trường vào message**, ví dụ `schemaVersion=2` và `customerSegment`, nên xem xét backward/forward compatibility, cách consumer xử lý trường lạ hoặc thiếu, thời gian chuyển tiếp giữa publisher và consumer. Đây là vấn đề **hợp đồng dữ liệu**.

**Khi đổi topology**, ví dụ thay direct exchange bằng topic exchange, thêm một binding hoặc chuyển queue từ classic sang quorum, cần xem tác động lên publisher, consumer, message tồn đọng, quyền truy cập, chính sách queue, thời điểm rollout và rollback. Đây là vấn đề **kiến trúc và triển khai**.

Một lộ trình an toàn thường là tạo thêm tài nguyên/binding cần thiết trước, triển khai consumer tương thích, chuyển hướng publisher có kiểm soát, quan sát queue tồn đọng rồi mới gỡ cấu hình cũ. Thứ tự cụ thể phụ thuộc yêu cầu không mất/trùng message, tính tương thích của ứng dụng và đặc điểm queue.

### 8.2. Quyền cần thiết cũng khác nhau

RabbitMQ phân quyền trong phạm vi vhost, thường phân biệt:

- **Configure**: khai báo hoặc xóa những tài nguyên phù hợp với mẫu quyền được cấp.
- **Write**: publish vào exchange, và các thao tác liên quan theo mô hình phân quyền của RabbitMQ.
- **Read**: consume từ queue phù hợp.

Vì vậy, tài khoản publisher chỉ có quyền publish thường **không nên** tự đảm nhận mọi thao tác khai báo topology; quy trình quản lý topology có thể dùng tài khoản hoặc cơ chế riêng với quyền hạn phù hợp. Trong một số quy trình bootstrap, ứng dụng được chủ động khai báo tài nguyên và phải được cấp quyền tương ứng. Sử dụng TLS, tài khoản quyền tối thiểu và cấu hình bí mật qua cơ chế quản lý secret phù hợp.

### 8.3. Export definitions không có nghĩa export message

RabbitMQ Management API hoặc công cụ quản trị có thể export/import **definitions** như exchanges, queues, bindings, policies, users/permissions (phụ thuộc phạm vi và công cụ). Đây là bản cấu hình tài nguyên, **không phải bản sao các message đang chờ xử lý trong queue**. Export definitions không thay thế cơ chế sao lưu dữ liệu và chiến lược phục hồi message. Tệp definitions cũng có thể chứa thông tin cấu hình nhạy cảm, cần bảo vệ như một tài sản vận hành.

## 9. Quan sát và chẩn đoán theo đúng lớp dữ liệu

Khi kiểm tra RabbitMQ Management UI, nên đặt câu hỏi theo nhóm:

| Điều cần kiểm tra | Quan sát ở đâu | Câu hỏi phù hợp |
|---|---|---|
| Exchange và loại exchange | Danh sách Exchanges, chi tiết exchange. | `orders.events` có tồn tại và đúng `topic` không? |
| Queue và arguments | Danh sách Queues, thông tin queue. | Queue có thực sự là quorum, durable và có DLX mong muốn không? |
| Binding | Chi tiết exchange/queue và danh sách bindings. | Binding key đã nhận được `orders.created` chưa? |
| Message properties/body | Log ứng dụng, consumer hoặc công cụ kiểm tra có kiểm soát. | `messageId`, `contentType`, `schemaVersion` có đúng hợp đồng không? |
| Số lượng message | `messages_ready`, `messages_unacknowledged`. | Queue đang chờ giao hay consumer nhận rồi nhưng chưa ack? |
| Publish/route/return | Publish rate, returned/unroutable metrics và callback ứng dụng. | Publisher đã gửi nhưng không có đích route hay chưa? |
| Quyền và policy | Vhost/users/permissions/policies. | Tài khoản có thể declare, publish hoặc consume đúng resource không? |

Một quy trình tìm nguyên nhân khi publisher báo gửi thành công nhưng consumer không nhận:

1. **Kiểm tra namespace:** publisher và consumer có đang trỏ cùng vhost và broker/cluster mong đợi?
2. **Kiểm tra topology:** exchange, queue, binding tồn tại và đúng loại/cấu hình?
3. **Kiểm tra lần publish:** exchange name, routing key, mandatory return và confirm?
4. **Kiểm tra queue runtime:** có message `ready`, `unacked`, bị TTL/limit hay dead-letter?
5. **Kiểm tra consumer:** có kết nối, quyền read, prefetch, lỗi deserialize, ack/nack và idempotency?

Không lấy việc thấy queue rỗng làm bằng chứng rằng message chưa được publish: message có thể đã được consume/ack nhanh, bị route sang queue khác, dead-letter hoặc không route được. Cần ghép metadata message, topology và runtime metrics mới có thể kết luận.

## 10. Checklist thiết kế trước khi đưa hệ thống vào vận hành

| Nhóm | Cần chốt rõ |
|---|---|
| Hợp đồng message | Event type, JSON schema/version, ID duy nhất, content type, ý nghĩa field và giới hạn payload. |
| Publish contract | Tên exchange, routing key, mandatory return và publisher confirms; xử lý timeout/gửi trùng. |
| Exchange topology | Loại exchange, durability, binding và routing conventions. |
| Queue topology | Queue type (classic/quorum), durability, TTL/limits, DLX, auto-delete/exclusive khi cần. |
| Consumer contract | Queue được đọc, ack mode, prefetch, retry, idempotency, xử lý poison message. |
| Ownership | Ai khai báo tài nguyên, quản lý policy và thực hiện migration topology? |
| Quan sát/bảo mật | Tracing theo event ID, metric ready/unacked, DLQ, vhost, permissions, TLS và quản lý secret. |

**Ghi nhớ:** body/properties/routing key mô tả và điều khiển **một lần gửi message**; exchange/queue/binding/arguments xác định **tài nguyên và quy tắc nhận**. Message được truyền *qua* topology đang tồn tại. Thiết kế cả hai lớp một cách độc lập nhưng tương thích sẽ giúp hệ thống RabbitMQ dùng Java hoặc Spring AMQP hoạt động đúng khi thay đổi schema, mở rộng consumer, chuyển đổi queue và xử lý sự cố.
