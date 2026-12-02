# Direct exchange và so khớp chính xác routing key trong RabbitMQ

## 1. Vì sao cần direct exchange?

Giả sử hệ thống đặt hàng phát `OrderCreated`, `OrderCancelled` và `OrderPaid`. Dịch vụ email chỉ cần biết khi đơn hàng được tạo, dịch vụ kiểm toán cần theo dõi cả tạo và hủy đơn, còn dịch vụ báo cáo thanh toán chỉ quan tâm `OrderPaid`. RabbitMQ có thể nhận message từ publisher, định tuyến qua **exchange** rồi chuyển vào **queue** phù hợp cho consumer xử lý bất đồng bộ.

Khi ứng dụng muốn chỉ định **một routing key cụ thể** cho từng loại sự kiện và queue phải nhận đúng khóa đã đăng ký, lựa chọn phù hợp là **direct exchange**. Quy tắc định tuyến của nó rất dễ kiểm tra, nhưng có một số điểm dễ nhầm: khóa có phân biệt chữ hoa/thường, nhiều queue có thể cùng nhận một khóa, và publisher confirm không khẳng định message đã route đến queue mong muốn.

Sau bài học, bạn có thể:

1. Mô tả chính xác cách direct exchange đối chiếu routing key với binding key.
2. Dự đoán message đến queue nào khi có một, nhiều hoặc không có binding khớp.
3. Phân biệt direct với topic, fanout và default exchange.
4. Thực hiện cấu hình exchange/queue/binding bằng RabbitMQ Java Client, Spring AMQP hoặc Management UI.
5. Phát hiện message không được định tuyến, chẩn đoán sai routing key và liên kết routing với publisher confirms, consumer acknowledgements, retry, dead-letter và vận hành cụm.

## 2. Quy tắc so khớp chính xác

### 2.1. Routing key và binding key

**Direct exchange định tuyến message tới tất cả các queue có ít nhất một binding với key bằng chính xác routing key của message.** Điều kiện có thể hình dung là:

```text
message.routingKey == binding.bindingKey
```

Đây là phép so sánh chuỗi, không phải kiểm tra tiền tố hay tìm kiếm biểu thức chính quy. Hai loại key khác nhau về vòng đời:

| Thuộc tính | Routing key | Binding key |
|---|---|---|
| Được cung cấp khi nào? | Trong từng lệnh `basic.publish` / `RabbitTemplate.convertAndSend`. | Khi khai báo binding bằng `queue.bind` hoặc `Binding`. |
| Phạm vi | Một lần gửi message. | Cấu hình topology lưu trong broker. |
| Có thể khác qua mỗi event? | Có. | Không tự thay đổi khi publisher phát event mới. |
| Ví dụ | `orders.created` | `orders.created` |

Ví dụ publisher gửi:

```text
Exchange:     lab.orders.direct
Routing key:  orders.created
Body:         {"eventId":"evt-101","type":"OrderCreated"}
```

Trong broker đã có:

```text
lab.orders.direct --[orders.created]--> lab.orders.email.q
lab.orders.direct --[orders.created]--> lab.orders.audit.q
lab.orders.direct --[orders.cancelled]--> lab.orders.audit.q
```

Thì cả **email queue và audit queue** cùng nhận message `orders.created`; message `orders.cancelled` chỉ đi vào audit queue.

```mermaid
flowchart LR
    P["Publisher<br/>Order Service"] -->|"basic.publish<br/>orders.created"| X{"Direct exchange<br/>lab.orders.direct"}
    X -->|"binding key:<br/>orders.created"| E[("lab.orders.email.q")]
    X -->|"binding key:<br/>orders.created"| A[("lab.orders.audit.q")]
    E --> CE["Email Worker"]
    A --> CA["Audit Worker"]
```

Broker không tìm routing key trong JSON body để quyết định đích; routing key là tham số của **lần publish**, nằm ngoài payload. Message cũng không tự tạo exchange hay binding mới.

### 2.2. Thế nào là khớp chính xác?

| Routing key của message | Binding key | Direct exchange có khớp? | Lý do |
|---|---|---|---|
| `orders.created` | `orders.created` | Có | Chuỗi giống hệt. |
| `orders.created` | `Orders.created` | Không | Phân biệt chữ hoa/thường. |
| `orders.created` | `orders.created.v2` | Không | Khác nội dung dù chung tiền tố. |
| `orders.created` | `orders.*` | Không | Ký tự `*` không là wildcard của direct. |
| `orders.created` | `orders.#` | Không | Ký tự `#` không là wildcard của direct. |
| `orders.created ` | `orders.created` | Không | Có thêm dấu cách ở cuối. |
| `orders.created` | `orders.created` | Có | Dấu chấm `.` là ký tự thường, không gây so khớp theo cấp. |

Với direct, `orders.*` có thể trở thành một binding key **theo nghĩa đen**; chỉ message có routing key đúng chuỗi `orders.*` mới khớp. Cú pháp `*` và `#` chỉ có ý nghĩa đặc biệt đối với **topic exchange**.

Routing key rỗng cũng là một giá trị có thể được gửi; nó chỉ khớp binding có key rỗng nếu topology cho phép và đã cấu hình tương ứng. Không nên dùng khoảng trắng hoặc các ký tự khó quan sát làm routing key nếu không có yêu cầu rõ ràng.

## 3. Kịch bản một exchange, nhiều queue

Giả sử `lab.orders.direct` có những binding:

| Queue | Binding key |
|---|---|
| `lab.orders.email.q` | `orders.created` |
| `lab.orders.audit.q` | `orders.created` |
| `lab.orders.audit.q` | `orders.cancelled` |
| `lab.orders.payment.q` | `orders.paid` |

Khi publisher gửi từng message, kết quả dự kiến:

| Routing key | Email queue | Audit queue | Payment queue |
|---|:---:|:---:|:---:|
| `orders.created` | Có | Có | Không |
| `orders.cancelled` | Không | Có | Không |
| `orders.paid` | Không | Không | Có |
| `orders.shipped` | Không | Không | Không |
| `orders.*` | Không | Không | Không |
| `Orders.created` | Không | Không | Không |

**Một routing key có thể đến nhiều queue.** Mỗi queue nhận một bản message logic để xử lý độc lập, có thể có consumer, trạng thái `ready`/`unacked` và acknowledgement riêng. Nếu email worker hoàn tất trước audit worker, việc audit queue chưa ack không tự động khiến email phải xử lý lại.

**Hai consumer của cùng một queue không có nghĩa cả hai nhận bản sao.** Chúng cạnh tranh nhận delivery từ queue chung; broker phân phối dựa trên consumer đang sẵn sàng, prefetch và acknowledgement. Redelivery có thể xảy ra nếu một consumer mất kết nối trước ack. Khi cần hai dịch vụ đều nhận sự kiện, hãy dùng **hai queue với binding tương ứng**, thay vì chỉ tạo hai consumer trên một queue.

**Nhiều binding tới cùng một queue** không có nghĩa cùng một message được đặt nhiều bản vào queue đó chỉ vì nhiều đường binding cùng khớp. Điều quyết định là tập hợp **queue đích duy nhất**. Một queue cũng có thể nhận message từ nhiều exchange khác nhau, nhưng phải kiểm tra từng đường routing cụ thể.

## 4. So sánh với các loại exchange khác

| Loại exchange | Quy tắc routing | Phù hợp với |
|---|---|---|
| **Direct** | Routing key bằng đúng binding key. | Sự kiện/lệnh có tên xác định: `orders.created`. |
| **Topic** | Binding key là mẫu, `*` khớp đúng một từ và `#` khớp không hoặc nhiều từ, phân tách theo dấu chấm. | Đăng ký nhóm event: `orders.*`, `orders.#`. |
| **Fanout** | Đưa message đến mọi queue được bind, không xét routing key. | Thông báo cần phát đến nhiều dịch vụ. |
| **Headers** | So khớp header message với điều kiện ở binding. | Định tuyến dựa trên thuộc tính như `region`. |

Khi tên event có thể liệt kê rõ ràng và consumer cần chọn đúng từng loại, direct dễ kiểm tra và hạn chế đăng ký quá rộng. Topic hợp lý hơn khi cần nhóm nhiều biến thể sự kiện; fanout dùng khi không cần lọc bằng khóa. Không nên giả định direct luôn nhanh hơn topic trong mọi workload: throughput còn phụ thuộc số queue, persistence, publisher confirms, consumer và I/O của broker.

**Type của exchange là một phần cấu hình topology.** Khai báo lại một exchange đang tồn tại với type không tương đương (ví dụ đổi `direct` thành `topic`) thường làm broker đóng channel với `PRECONDITION_FAILED`; cần migration topology có kế hoạch nếu đổi cơ chế định tuyến.

## 5. Tạo exchange, queue và binding

Topology lab được dùng nhất quán từ đây:

```text
Exchange: lab.orders.direct     (direct, durable)
Queue 1:  lab.orders.email.q    (durable)
Queue 2:  lab.orders.audit.q    (durable)
Bindings:
  orders.created   -> email queue
  orders.created   -> audit queue
  orders.cancelled -> audit queue
```

Các tài nguyên này phải thuộc **cùng vhost**. Vhost `/` khác vhost `orders` và cùng một tên queue ở hai vhost là hai tài nguyên độc lập. Publisher cần có quyền `write` phù hợp; chương trình khai báo topology cần quyền `configure`; consumer cần quyền `read`, theo cơ chế phân quyền RabbitMQ.

| Thuộc tính | Cấp cấu hình | Ý nghĩa |
|---|---|---|
| Exchange `type=direct` | Exchange declaration | Chọn thuật toán routing exact-match. |
| Exchange `durable=true` | Exchange declaration | Giữ định nghĩa exchange qua broker restart. |
| Queue `durable=true` | Queue declaration | Giữ định nghĩa queue qua restart. |
| Binding `orders.created` | Binding declaration | Nối direct exchange với queue theo key. |
| Routing key `orders.created` | Từng message publish | Chọn binding mà message sẽ khớp. |
| `deliveryMode=2` | Từng message | Yêu cầu chế độ persistent cho message. |

`durable=true` không tự biến mọi message thành persistent. Với durable classic queue, message persistent cùng publisher confirms giúp tăng khả năng phục hồi qua restart; với quorum queue, cơ chế lưu bền và nhân bản do loại queue quyết định. **Quy tắc direct exchange không thay đổi theo loại queue.**

## 6. Java RabbitMQ Client: ví dụ có thể thực hiện

Ví dụ dùng `com.rabbitmq:amqp-client` (RabbitMQ Java Client 5.x) và Java 17+, với biến môi trường `RABBITMQ_URI` trỏ tới broker/vhost đã có. Người dùng cần quyền tạo exchange/queue/binding và publish. Không có consumer đang chạy trong thời gian quan sát để có thể xem số message còn ở queue.

### 6.1. Khai báo topology và gửi bốn message

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public class DirectRoutingDemo {
    private static final String X = "lab.orders.direct";
    private static final String EMAIL = "lab.orders.email.q";
    private static final String AUDIT = "lab.orders.audit.q";

    static void send(Channel channel, String key, String id) throws Exception {
        String json = "{\"eventId\":\"" + id + "\"}";
        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(id)
            .contentType("application/json")
            .deliveryMode(2)
            .build();
        channel.basicPublish(
            X, key, true, props, json.getBytes(StandardCharsets.UTF_8)
        );
    }

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel ch = connection.createChannel()) {
            ch.exchangeDeclare(X, BuiltinExchangeType.DIRECT, true);
            ch.queueDeclare(EMAIL, true, false, false, null);
            ch.queueDeclare(AUDIT, true, false, false, null);
            ch.queueBind(EMAIL, X, "orders.created");
            ch.queueBind(AUDIT, X, "orders.created");
            ch.queueBind(AUDIT, X, "orders.cancelled");

            ch.confirmSelect();
            AtomicInteger returns = new AtomicInteger();
            ch.addReturnListener(msg -> {
                returns.incrementAndGet();
                System.out.println("Unroutable key: " + msg.getRoutingKey());
            });

            send(ch, "orders.created", "evt-101");
            send(ch, "orders.cancelled", "evt-102");
            send(ch, "orders.unknown", "evt-103");
            send(ch, "Orders.created", "evt-104");

            ch.waitForConfirmsOrDie(5_000);
            System.out.println("Number of returns: " + returns.get());
        }
    }
}
```

Nếu hai queue ban đầu trống, không có consumer và không có TTL/giới hạn loại message, kết quả kỳ vọng:

| Event | Routing key | Email queue | Audit queue |
|---|---|---|---|
| `evt-101` | `orders.created` | +1 | +1 |
| `evt-102` | `orders.cancelled` | +0 | +1 |
| `evt-103` | `orders.unknown` | +0 | +0 |
| `evt-104` | `Orders.created` | +0 | +0 |

Vì bật `mandatory=true`, hai message không route được sẽ được broker gửi qua `basic.return` và listener in routing key tương ứng. `waitForConfirmsOrDie` là xác nhận broker cho publisher, **không tự xác nhận rằng có queue nhận**. Với đoạn code tuần tự và một channel này, kết quả trả về có thể dễ quan sát; ứng dụng publish nhiều message bất đồng bộ cần ghép confirm sequence number, returned message và correlation ID một cách chặt chẽ, không dùng riêng một biến đếm tổng.

Nếu exchange hoặc queue đã tồn tại với thuộc tính không tương đương, thao tác declare có thể lỗi `PRECONDITION_FAILED`. Nếu exchange đích không tồn tại khi publish, broker có thể đóng channel với lỗi `NOT_FOUND`; đó là tình huống khác với exchange có tồn tại nhưng không có binding khớp.

### 6.2. Consumer và acknowledgement

Một consumer có thể đăng ký nhận từ email queue trên channel đã mở:

```java
channel.basicQos(10);
channel.basicConsume(
    "lab.orders.email.q",
    false, // manual acknowledgement
    (tag, delivery) -> {
        long deliveryTag = delivery.getEnvelope().getDeliveryTag();
        try {
            String json = new String(
                delivery.getBody(), StandardCharsets.UTF_8
            );
            // DEMO: thay bằng validate + commit + xử lý idempotent.
            System.out.println(json);
            channel.basicAck(deliveryTag, false);
        } catch (Exception error) {
            channel.basicNack(deliveryTag, false, false);
        }
    },
    tag -> { }
);
```

Đây chỉ là đoạn xử lý callback; connection/channel cần tiếp tục sống khi consumer hoạt động. `basicAck` báo một delivery đã hoàn tất, **khác publisher confirm**. Nack không requeue chỉ phù hợp khi có chiến lược xử lý lỗi; nếu queue không có DLX, message bị từ chối có thể bị loại. RabbitMQ không tự kiểm tra idempotency cho trường `eventId`: nếu consumer commit xong nhưng mất kết nối trước khi ack, message có thể được giao lại.

## 7. Spring AMQP: DirectExchange, Binding và RabbitTemplate

Spring AMQP cung cấp `DirectExchange`, `Queue` và `Binding` để mô tả topology và `RabbitTemplate` để publish. Ví dụ sau giả định Spring Boot đã kết nối với broker/vhost phù hợp, `RabbitAdmin` được cấu hình khai báo bean topology.

### 7.1. Định nghĩa direct exchange và bindings

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMessagingTopology {
    @Bean
    public Declarables orders() {
        DirectExchange exchange =
            new DirectExchange("lab.orders.direct", true, false);
        Queue email = QueueBuilder.durable("lab.orders.email.q").build();
        Queue audit = QueueBuilder.durable("lab.orders.audit.q").build();
        Binding emailCreated = BindingBuilder
            .bind(email).to(exchange).with("orders.created");
        Binding auditCreated = BindingBuilder
            .bind(audit).to(exchange).with("orders.created");
        Binding auditCancelled = BindingBuilder
            .bind(audit).to(exchange).with("orders.cancelled");
        return new Declarables(
            exchange, email, audit,
            emailCreated, auditCreated, auditCancelled
        );
    }
}
```

Cách khai báo này tạo đúng topology ở phần 5. Nếu tài nguyên đã tồn tại với định nghĩa khác, ứng dụng có thể gặp `PRECONDITION_FAILED`; không tự xóa queue production để sửa lỗi. Có thể để đội hạ tầng quản lý topology tập trung và tắt auto-declaration khi phù hợp.

### 7.2. Publish theo routing key

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishCreated(String json, String eventId) {
        rabbitTemplate.convertAndSend(
            "lab.orders.direct", "orders.created", json,
            message -> {
                var p = message.getMessageProperties();
                p.setContentType("application/json");
                p.setMessageId(eventId);
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            }
        );
    }
}
```

`"lab.orders.direct"` là **tên exchange**; `"orders.created"` là **routing key của lần gửi**. `messageId`, `contentType` và `deliveryMode` thuộc message properties, không thay đổi binding. Khi gửi Java object thay vì chuỗi JSON đã serialize, cần JSON converter; đặt content type không tự chuyển một object bất kỳ thành JSON.

Để biết broker đã confirm publish và phát hiện unroutable, ứng dụng Spring Boot có thể dùng:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

Cần cấu hình `mandatory` cho lần publish yêu cầu trả về nếu không route được, sau đó **thực sự xử lý** confirm/returns callback hoặc `CorrelationData`. Cấu hình cờ mà bỏ qua kết quả chưa đủ để thiết kế retry hay báo lỗi. `convertAndSend` trả về không bảo đảm consumer đã hoàn tất nghiệp vụ.

### 7.3. Consumer nhận từ queue

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class EmailOrderListener {
    @RabbitListener(queues = "lab.orders.email.q")
    public void handle(String json) {
        // Thay bằng validation, idempotency và commit nghiệp vụ.
        System.out.println("Email worker received: " + json);
    }
}
```

Listener lấy message từ queue mà direct exchange đã route. Với `AcknowledgeMode.AUTO` của Spring AMQP, container thường ack sau khi method xử lý thành công; nó không tương đương giao thức AMQP `autoAck=true`. Nếu cần tự ack/nack, phải cấu hình `AcknowledgeMode.MANUAL` và dùng delivery tag thuộc channel nhận.

## 8. Lab RabbitMQ Management UI: thấy tận mắt exact-match

### 8.1. Chuẩn bị

Sử dụng RabbitMQ lab có management plugin và tài khoản có quyền `configure`, `write`, `read` trên cùng một vhost. URL UI thường là `http://localhost:15672` khi chạy local; ứng dụng AMQP thường dùng cổng `5672`, không dùng cổng của UI.

1. Trong **Exchanges**, chọn tạo exchange tên `lab.orders.direct`, **Type = direct**, **Durable = true**, **Auto delete = false**.
2. Trong **Queues and Streams/Queues**, tạo hai queue `lab.orders.email.q` và `lab.orders.audit.q`, durable, không auto-delete. Chọn loại classic nếu môi trường lab hỗ trợ; nếu dùng quorum, ghi nhận loại queue để đánh giá persistence đúng.
3. Mở chi tiết exchange, tìm khu vực **Bindings**, thêm ba binding:

```text
To queue: lab.orders.email.q   Key: orders.created
To queue: lab.orders.audit.q   Key: orders.created
To queue: lab.orders.audit.q   Key: orders.cancelled
```

4. Trong trang exchange, tìm **Publish message**, đặt routing key `orders.created`, nhập:

```json
{
  "eventId": "evt-lab-201",
  "eventType": "OrderCreated",
  "orderId": "ORD-LAB-201"
}
```

5. Khi chưa có consumer, cả email queue và audit queue thường tăng `messages_ready` thêm một. Tạo một message mới với key `orders.cancelled`; chỉ audit queue tăng. Thử key `Orders.created` hoặc `orders.*`: không queue nào của lab nhận vì không khớp chính xác.
6. Thêm binding `orders.shipped` từ exchange đến audit queue và publish một message mới với key này: audit nhận. Gỡ binding thử nghiệm nếu muốn giữ topology như ban đầu.

| Bài thử | Kết quả mong đợi nếu không có consumer, TTL hoặc queue limits |
|---|---|
| `orders.created` | Email +1, audit +1. |
| `orders.cancelled` | Chỉ audit +1. |
| `Orders.created` | Không queue nào nhận. |
| `orders.*` | Không queue nào nhận. |
| `orders.shipped` trước khi thêm binding | Không queue nào nhận. |
| `orders.shipped` sau khi bind tới audit | Chỉ audit +1. |

Khi dùng **Get messages** để đọc payload, chú ý chế độ Ack/Requeue: thao tác ack sẽ tiêu thụ message; requeue có thể đưa message trở lại queue và ảnh hưởng thứ tự/cờ redelivery. Nếu có consumer Java/Spring đang chạy, queue có thể trở về `Ready=0` ngay sau publish dù routing đã thành công.

## 9. Unroutable message, `mandatory`, return và confirm

Khi publisher gửi vào **một exchange tồn tại** nhưng không có queue nào khớp:

- `mandatory=false`: nếu không có đường routing thay thế phù hợp, broker có thể bỏ message.
- `mandatory=true`: broker gửi `basic.return` về publisher khi message cuối cùng không route đến queue nào.
- Nếu có **alternate exchange** được cấu hình, broker có thể thử định tuyến message không khớp qua đó. Có trả message hay không phụ thuộc kết quả routing cuối cùng.
- Broker vẫn có thể gửi **publisher confirm `ack`** cho publish không route được. Confirm chỉ nói broker đã xử lý publish theo semantics tương ứng, không chứng minh có queue nghiệp vụ nhận.

```mermaid
flowchart TD
    P["Publish vào direct exchange"] --> M{"Có binding khớp?"}
    M -->|Có| Q[("Một hoặc nhiều queue")]
    M -->|Không| A{"Alternate exchange<br/>có đường đến queue?"}
    A -->|Có| Q
    A -->|Không, mandatory=true| R["basic.return"]
    A -->|Không, mandatory=false| D["Không có queue nhận"]
```

Sơ đồ rút gọn trường hợp routing; trong thực tế có thể có exchange-to-exchange bindings hoặc alternate exchange nhiều tầng. Không nên nhầm một message **unroutable** với exchange **không tồn tại**: trường hợp thứ hai có thể khiến broker đóng channel do `NOT_FOUND`.

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng khắc phục |
|---|---|---|
| Publish không exception nhưng queue trống | Routing key hoặc binding không khớp, consumer đã ack, TTL hoặc queue limits. | Kiểm tra return callback, exchange/binding, consumer và metrics. |
| Publisher confirm `ack` nhưng message không thấy | Confirm không xác nhận route; hoặc message đã bị tiêu thụ. | Kết hợp confirms/returns và kiểm tra queue. |
| `basic.return` | Không có route đích hợp lệ khi mandatory bật. | Kiểm tra chính xác key, type và đường alternate exchange. |
| Channel đóng với `NOT_FOUND` | Exchange không tồn tại hoặc tài nguyên khác bị tham chiếu sai. | Kiểm tra topology và vhost. |
| `PRECONDITION_FAILED` khi khai báo | Exchange/queue đã tồn tại với thuộc tính khác. | Điều chỉnh rollout/migration có kế hoạch. |

## 10. Default exchange là direct exchange đặc biệt

RabbitMQ có **default exchange** tên chuỗi rỗng `""`, là direct exchange được RabbitMQ cung cấp sẵn. Mỗi queue có **binding ngầm bằng tên queue** với exchange này. Ví dụ, nếu `lab.orders.email.q` đã tồn tại trong cùng vhost:

```java
channel.basicPublish(
    "", "lab.orders.email.q", true, properties, body
);
```

Thông điệp được định tuyến theo **tên queue**, không theo key nghiệp vụ `orders.created`.

| Exchange | Routing key | Đường đi |
|---|---|---|
| `lab.orders.direct` | `orders.created` | Theo binding nghiệp vụ do ứng dụng khai báo. |
| `""` (default exchange) | `lab.orders.email.q` | Theo binding ngầm có key là tên queue. |

Không cần tự khai báo default exchange hoặc tạo binding ngầm thủ công. Named direct exchange thường phù hợp hơn khi publisher không nên biết tên queue của consumer, hoặc một message cần đến nhiều queue.

## 11. Dùng direct exchange cho dead-letter và retry

Một dead-letter exchange (DLX) cũng có thể là **direct**:

```text
Queue chính:   orders.created.q
DLX:           orders.dlx       (direct)
DLQ:           orders.failed.q
DLX binding:   orders.dlx --[orders.failed]--> orders.failed.q
```

Nếu queue chính đã được cấu hình dead-letter exchange `orders.dlx` và dead-letter routing key `orders.failed`, message bị reject/nack với `requeue=false` có thể được đưa đến `orders.failed.q`. Nếu thiếu binding `orders.failed`, DLQ không nhận message theo mong đợi.

Dead-letter routing khác với việc publisher chủ động gửi message vào exchange nghiệp vụ. DLX không tự tạo retry delay, giới hạn số lần thử hoặc quy trình replay. Khi cần retry, hãy thiết kế cơ chế delay và giới hạn phù hợp, theo dõi số lần thất bại, DLQ và tính idempotent của consumer.

## 12. Độ tin cậy, bảo mật và quan sát

Direct exchange chỉ định tuyến; nó **không** quyết định message có được lưu bền hoặc xử lý nghiệp vụ thành công. Thiết kế hoàn chỉnh cần:

1. **Publisher:** routing key đúng, `mandatory`/returns khi cần phát hiện unroutable, publisher confirms và xử lý timeout/trạng thái chưa xác định. Retry có thể tạo bản trùng nên cần `eventId` ổn định.
2. **Queue:** chọn durable classic với message persistent, hoặc quorum queue với replication phù hợp; cân nhắc TTL, queue limits, backpressure và resource alarms.
3. **Consumer:** acknowledgement sau commit, idempotency, retry có giới hạn và dead-letter queue cho lỗi không xử lý được.
4. **Vận hành:** theo dõi returned/unroutable rate, confirm latency, `messages_ready`, `messages_unacknowledged`, `redeliver`, DLQ và trạng thái node/quorum.
5. **Bảo mật:** phân quyền `configure`, `write`, `read` theo vhost, dùng TLS, không đưa token hay thông tin cá nhân vào routing key hoặc log.

Không nên xem việc chuyển classic queue sang quorum hoặc thêm node RabbitMQ là cách sửa routing key sai: so khớp direct vẫn là exact-match. Khi đổi version từ `orders.created` sang `orders.created.v2`, đây là **khóa mới**; cần thêm binding thích hợp hoặc lộ trình chuyển đổi trước khi publisher đổi.

## 13. Câu hỏi kiểm tra

Cho exchange `shipping.events` loại **direct**:

```text
shipping.events --[shipping.created]--> shipping.label.q
shipping.events --[shipping.created]--> shipping.audit.q
shipping.events --[shipping.cancelled]--> shipping.audit.q
shipping.events --[shipping.delivered]--> shipping.metrics.q
```

1. Publish `shipping.created` đến queue nào?
2. Publish `shipping.cancelled` có đến `shipping.label.q` không?
3. Publish `shipping.*` có đến tất cả queue không?
4. Muốn metrics queue nhận `shipping.created` mà không sửa publisher, cần làm gì?
5. Publisher nhận confirm `ack` đã chắc chắn có queue nhận chưa?
6. Hai consumer đọc `shipping.audit.q` có đều nhận mọi message không?

**Đáp án:** (1) label và audit; (2) không; (3) không, `*` là ký tự thường trong direct; (4) thêm binding `shipping.created` đến metrics; (5) chưa, cần xét returns và routing; (6) không, các consumer chia nhau những delivery của một queue và có thể có redelivery khi chưa ack.

**Ghi nhớ:** Direct exchange dùng **phép so khớp chính xác** giữa routing key trên lần publish và binding key trong topology. Một message có thể vào nhiều queue nếu nhiều queue có binding phù hợp; khi không có queue đích, phải xét `mandatory`, returns và alternate exchange. Hiểu đúng quy tắc này là nền tảng để xây dựng hệ thống RabbitMQ định tuyến chính xác, dễ kiểm chứng và phục hồi an toàn.
