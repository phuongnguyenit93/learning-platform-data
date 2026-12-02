# `deliveryMode` và ý nghĩa lưu bền của thông điệp trong RabbitMQ

## 1. Bối cảnh: đã gửi thông điệp, nhưng khi broker khởi động lại thì sao?

Trong hệ thống nhắn tin bất đồng bộ với RabbitMQ, dịch vụ đặt hàng phát sự kiện `OrderCreated` qua exchange, broker định tuyến vào queue, sau đó consumer xử lý và xác nhận. Giả sử consumer chưa kịp nhận thì RabbitMQ bị khởi động lại: **thông điệp có còn trong queue hay không?**

Câu trả lời phụ thuộc vào nhiều yếu tố, trong đó có **`deliveryMode` của từng message**, thuộc tính **`durable` và loại queue**, cơ chế lưu trữ của broker, **publisher confirms**, chính sách hết hạn/giới hạn queue và loại sự cố xảy ra.

`deliveryMode` là một **basic property của message** trong AMQP 0-9-1, được publisher cung cấp khi gửi. Nó cho broker biết message thuộc chế độ **non-persistent** hay **persistent**. Đây là thuộc tính của **mỗi thông điệp**, không phải cờ để chuyển một exchange hoặc queue thành bền vững.

Mục tiêu của bài:

1. Phân biệt `deliveryMode=1` và `deliveryMode=2`.
2. Hiểu quan hệ giữa persistent message, durable queue, durable exchange và binding.
3. Nhận biết phạm vi bảo đảm của publisher confirms và consumer acknowledgements.
4. Hiểu khác biệt liên quan đến classic queue và quorum queue.
5. Thiết lập delivery mode bằng RabbitMQ Java Client và Spring AMQP.
6. Thực hành kiểm chứng, phân tích các cửa sổ mất/trùng message và lựa chọn cấu hình phù hợp.

## 2. `deliveryMode` nằm ở đâu trong một message?

### 2.1. Một lần publish gồm những gì?

```mermaid
flowchart LR
    P["Publisher"]
    M["AMQP message<br/>Properties: deliveryMode=2,<br/>messageId, contentType<br/>Body: JSON bytes"]
    X{"Exchange<br/>orders.events"}
    Q[("Queue<br/>orders.created.q")]
    C["Consumer"]
    P -->|"basic.publish<br/>routing key=orders.created"| M
    M --> X
    X -->|"binding khớp"| Q
    Q -->|"basic.deliver"| C
```

Thông tin khi publish có thể được chia thành:

| Phần | Ví dụ | Vai trò |
|---|---|---|
| **Exchange name** | `orders.events` | Chỉ ra exchange đã tồn tại mà publisher gửi tới. |
| **Routing key** | `orders.created` | Được exchange đối chiếu với binding để chọn queue. |
| **Message body** | JSON chứa `orderId`, `eventId` | Payload nghiệp vụ; broker không tự diễn giải JSON. |
| **Basic properties** | `deliveryMode`, `contentType`, `messageId`, `expiration` | Metadata của **từng message**, trong đó có yêu cầu lưu bền. |
| **Queue declaration** | `durable=true`, `x-queue-type=classic` hoặc `quorum` | Cấu hình tài nguyên queue, tồn tại độc lập với message. |

Ví dụ body JSON:

```json
{
  "eventId": "evt-9001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-9001",
  "createdAt": "2026-11-28T03:00:00Z"
}
```

Giá trị `deliveryMode` **không nằm trong JSON trên**. Bạn có thể ghi trường tên `deliveryMode` vào JSON, nhưng RabbitMQ sẽ coi đó là dữ liệu ứng dụng, không tự dùng để quyết định lưu bền. Phải truyền nó qua **AMQP BasicProperties** hoặc API tương đương của framework.

### 2.2. Hai giá trị quan trọng trong AMQP 0-9-1

| `deliveryMode` | Tên thường dùng | Ý nghĩa đối với RabbitMQ |
|---|---|---|
| `1` | **Non-persistent / transient** | Message không yêu cầu chế độ lưu bền theo delivery mode. Với classic queue, không được dựa vào message này để phục hồi qua broker restart. |
| `2` | **Persistent** | Publisher yêu cầu broker xử lý message theo chế độ persistent; trong **durable classic queue**, đây là điều kiện thiết yếu để message có thể được phục hồi sau restart. |

Trong Java Client, cách ghi là:

```java
AMQP.BasicProperties persistentProperties =
    new AMQP.BasicProperties.Builder()
        .deliveryMode(2)
        .contentType("application/json")
        .messageId("evt-9001")
        .build();
```

Khi `deliveryMode` không được đặt, đừng mặc định suy luận message đã persistent. Trong mô hình AMQP 0-9-1, message không được đánh dấu persistent thường được xử lý như non-persistent. Một số framework có **giá trị mặc định riêng** (ví dụ Spring AMQP thường dùng persistent delivery mode trong `MessageProperties`); hãy kiểm tra message properties thực tế thay vì suy từ payload hoặc tên queue.

**Persistent không có nghĩa message được ghi vào đĩa ngay tại thời điểm lệnh `basic.publish` ở client trả về.** Quá trình nhận và ghi/nhân bản message diễn ra bất đồng bộ; publisher cần cơ chế xác nhận để biết broker đã nhận trách nhiệm với lần publish.

## 3. Durable queue khác persistent message như thế nào?

### 3.1. `durable` là thuộc tính của topology

Khi khai báo queue:

```java
channel.queueDeclare(
    "orders.created.q",
    true,  // durable queue
    false, // exclusive
    false, // autoDelete
    null
);
```

`durable=true` cho biết **định nghĩa queue** cần được giữ qua lần khởi động lại broker. Nhưng message trong queue có còn được phục hồi hay không còn tùy `deliveryMode`, loại queue và quá trình broker xác nhận đã chấp nhận message.

Exchange cũng có thể khai báo `durable=true`. Durable exchange và các binding bền vững phù hợp giúp **đường định tuyến** tồn tại sau restart; nó **không thay thế** persistence của message. Một message đi qua durable exchange nhưng được gửi tới một non-durable queue vẫn không thể dựa vào queue đó để phục hồi sau restart.

### 3.2. Ma trận nền tảng cho classic queue

Giả sử message chưa bị consumer ack, chưa hết TTL, chưa bị purge/drop và không có lỗi lưu trữ ngoài phạm vi thiết kế:

| Queue | Message | Sau broker restart, nên kỳ vọng gì? |
|---|---|---|
| **Non-durable classic** | `deliveryMode=1` | Queue không được giữ như tài nguyên durable; message không thể được xem là bền vững. |
| **Non-durable classic** | `deliveryMode=2` | Chỉ message persistent **không cứu được** queue non-durable khỏi bị mất khi restart. |
| **Durable classic** | `deliveryMode=1` | Định nghĩa queue được giữ, nhưng message transient **không được bảo đảm phục hồi** qua restart. |
| **Durable classic** | `deliveryMode=2` | Kết hợp cần thiết để RabbitMQ có thể phục hồi message từ lưu trữ bền vững; cần publisher confirms và phải xét cả lỗi đĩa/nút. |

Ma trận này mô tả **classic queue**, không áp dụng máy móc cho quorum queue. Message non-persistent vẫn có thể được broker **ghi ra đĩa tạm thời như chi tiết triển khai** để quản lý bộ nhớ. Việc nhìn thấy dữ liệu trên đĩa **không biến** nó thành message có cam kết phục hồi qua restart.

### 3.3. Cấu hình bền vững thông dụng

```text
Durable exchange:  orders.events      (direct/topic)
Durable queue:     orders.created.q
Binding:           orders.events -- orders.created --> orders.created.q
Message property:  deliveryMode = 2
Publisher:         publisher confirms enabled
Consumer:          manual ack after successful processing
```

Kết hợp này nhằm bảo đảm **đường publisher → broker → queue → consumer** có đủ cơ chế để xử lý sự cố thông thường. Nó vẫn chưa hứa hẹn *exactly-once business execution*: publisher có thể retry và sinh bản trùng; consumer có thể commit xong nhưng ack bị thất lạc, dẫn đến redelivery.

## 4. Vai trò của publisher confirms khi cần lưu bền

### 4.1. `basic.publish` trả về chưa nói lên điều gì?

Trong RabbitMQ Java Client, việc gọi `channel.basicPublish(...)` thành công thường chỉ cho thấy phía client đã gửi khung giao thức vào đường truyền; không đồng nghĩa broker đã lưu message bền vững hoặc định tuyến thành công đến queue mong muốn.

**Publisher confirms** là cơ chế broker phản hồi `basic.ack`/`basic.nack` ở **channel publish** để publisher biết broker đã nhận trách nhiệm theo semantics của queue/exchange. Với durable classic queue và persistent message, confirm thành công được broker phát khi điều kiện lưu bền liên quan được đáp ứng. Với quorum queue, confirm gắn với cơ chế chấp nhận/nhân bản của quorum. Confirm không phụ thuộc vào việc consumer đã xử lý xong hay chưa.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant B as RabbitMQ broker
    participant Q as Durable queue
    participant C as Consumer
    P->>B: basic.publish(deliveryMode=2)
    B->>Q: Định tuyến / ghi nhận persistent message
    B-->>P: publisher basic.ack (confirm)
    Q-->>C: basic.deliver
    C->>C: Xử lý và commit nghiệp vụ
    C-->>B: consumer basic.ack
```

Thứ tự broker gửi publisher confirm và thực hiện delivery **có thể xen kẽ**. Sơ đồ chỉ nhấn mạnh **hai loại acknowledgement độc lập**:

- **Publisher confirm:** broker ↔ publisher, xác nhận trách nhiệm nhận message.
- **Consumer acknowledgement:** consumer ↔ broker, xác nhận một delivery đã xử lý, từ đó broker có thể loại message khỏi queue.

### 4.2. Confirm không thay thế phát hiện message không được route

Nếu publisher publish vào exchange có tồn tại nhưng routing key không khớp binding nào, broker có thể **confirm `ack` dù không có queue đích**. Khi cần phát hiện tình huống này, sử dụng `mandatory=true` và xử lý **`basic.return`** hoặc cơ chế publisher returns của framework, cùng với confirms.

Nếu exchange không tồn tại, broker có thể đóng channel vì lỗi giao thức. Đây là lỗi khác với message không định tuyến được đến queue; không nên chỉ nhìn vào confirm timeout để xác định nguyên nhân.

### 4.3. Timeout/mất kết nối tạo trạng thái không chắc chắn

Giả sử:

1. Publisher gửi `evt-9001` với `deliveryMode=2`.
2. Broker đã ghi nhận message đủ điều kiện confirm.
3. Mạng đứt trước khi publisher đọc được confirm.
4. Publisher thấy timeout, thử gửi lại.

Khi đó có thể có **hai bản của cùng sự kiện**. Persistent và publisher confirms giúp tránh mất message, nhưng **không cung cấp exactly-once delivery**. Publisher nên giữ một `eventId` ổn định khi retry, còn consumer cần kiểm tra idempotency, ví dụ ghi `eventId` với unique constraint trong cơ sở dữ liệu.

## 5. Java Client: gửi persistent message và chờ confirm

Ví dụ sử dụng RabbitMQ Java Client (`com.rabbitmq:amqp-client`, API 5.x) và Java hỗ trợ text block. Broker chạy ở URI cấu hình qua `RABBITMQ_URI`, vhost/user có quyền khai báo exchange, queue, binding và publish. Chỉ dành cho minh họa đường đi; trong hệ thống thật, topology thường được quản lý qua quy trình triển khai rõ ràng.

### 5.1. Publisher hoàn chỉnh

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicBoolean;

public class PersistentOrderPublisher {
    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu RABBITMQ_URI");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            // Khai báo topology dùng trong ví dụ.
            channel.exchangeDeclare(
                "orders.events", BuiltinExchangeType.DIRECT, true
            );
            channel.queueDeclare(
                "orders.created.q", true, false, false, null
            );
            channel.queueBind(
                "orders.created.q", "orders.events", "orders.created"
            );

            channel.confirmSelect();
            AtomicBoolean returned = new AtomicBoolean(false);
            channel.addReturnListener(returnedMessage -> {
                returned.set(true);
                System.err.println(
                    "Unroutable: " + returnedMessage.getReplyText()
                );
            });

            String json = """
                {"eventId":"evt-9001","eventType":"OrderCreated",
                 "schemaVersion":1,"orderId":"ORD-9001"}
                """;
            AMQP.BasicProperties properties =
                new AMQP.BasicProperties.Builder()
                    .deliveryMode(2)              // persistent
                    .contentType("application/json")
                    .messageId("evt-9001")
                    .build();

            channel.basicPublish(
                "orders.events",
                "orders.created",
                true, // mandatory: yêu cầu basic.return nếu không route
                properties,
                json.getBytes(StandardCharsets.UTF_8)
            );
            channel.waitForConfirmsOrDie(5_000);
            if (returned.get()) {
                throw new IllegalStateException("Không có queue phù hợp");
            }
            System.out.println("Broker đã confirm evt-9001");
        }
    }
}
```

Ở ví dụ gửi **một message** này, `waitForConfirmsOrDie(5_000)` đợi confirm ở channel publish; callback return ghi nhận việc message không được định tuyến. Theo hành vi AMQP/RabbitMQ, return cho message mandatory không route được được gửi trước confirm tương ứng. Với hệ thống nhiều publisher bất đồng bộ, phải quản lý confirm sequence number và return/correlation một cách chính xác; **một `AtomicBoolean` chung không đủ để ghép từng kết quả**.

Nếu `orders.created.q` đã tồn tại với định nghĩa khác, `queueDeclare` có thể báo `PRECONDITION_FAILED` thay vì sửa tài nguyên cũ. Ví dụ dùng **durable classic queue** mặc định khi cấu hình broker phù hợp; không sử dụng cùng đoạn code để chuyển một queue đang tồn tại thành quorum queue.

### 5.2. Đổi chế độ để so sánh

Chỉ thay dòng khai báo basic property:

```java
.deliveryMode(1)  // non-persistent
```

Tên exchange, queue và routing key giữ nguyên. Message có thể được publish và consumer nhận bình thường trong khi broker hoạt động. Khác biệt quan trọng xuất hiện khi xét **cam kết phục hồi message sau restart hoặc sự cố**; đừng dùng tiêu chí “message đã xuất hiện trong queue” để kết luận nó persistent.

### 5.3. Một consumer mẫu: ack sau khi xử lý

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

public class OrderConsumer {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(System.getenv("RABBITMQ_URI"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.basicQos(10);
            channel.basicConsume(
                "orders.created.q",
                false, // manual ack: không auto-ack khi vừa deliver
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String body = new String(
                            delivery.getBody(), StandardCharsets.UTF_8
                        );
                        // DEMO: thay bằng validation, idempotency và
                        // transaction nghiệp vụ đã commit thành công.
                        System.out.println("Đã xử lý: " + body);
                        channel.basicAck(tag, false);
                    } catch (Exception error) {
                        // Cần cấu hình DLX nếu muốn giữ message lỗi.
                        channel.basicNack(tag, false, false);
                    }
                },
                consumerTag -> { }
            );
            new CountDownLatch(1).await(); // chạy tới khi chương trình dừng
        }
    }
}
```

Đây chỉ là minh họa thứ tự ack. Trong ứng dụng thật, **in ra console không phải transaction nghiệp vụ**. Với thay đổi dữ liệu, phải commit rồi mới ack. Nếu không có DLX, `basicNack(..., requeue=false)` có thể khiến message bị loại; lỗi tạm thời nên có retry có giới hạn và cơ chế trì hoãn. Không dùng `deliveryTag` để nhận diện sự kiện trùng: tag chỉ có ý nghĩa trên channel đã giao message đó.

## 6. Spring AMQP: `MessageDeliveryMode.PERSISTENT`

Spring AMQP cung cấp enum `MessageDeliveryMode` để biểu diễn delivery mode. Khi tạo message hoặc publish bằng `RabbitTemplate`, ta có thể đặt rõ:

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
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
            "orders.events",
            "orders.created",
            json,
            message -> {
                MessageProperties p = message.getMessageProperties();
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                p.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                p.setMessageId(eventId);
                return message;
            }
        );
    }
}
```

Với Spring AMQP, `MessageProperties` thường có mặc định persistent delivery mode trong các phiên bản phổ biến; việc đặt **tường minh** giúp thể hiện hợp đồng tin cậy và tránh phụ thuộc giả định về converter hoặc các phần code khác. Khi cần publish non-persistent message để nghiên cứu, sử dụng `MessageDeliveryMode.NON_PERSISTENT` một cách chủ động.

Để sử dụng publisher confirms và phát hiện unroutable message trong một ứng dụng Spring Boot được cấu hình phù hợp:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

Sau đó cấu hình `RabbitTemplate` với `mandatory=true` và các callback/correlation data cần thiết. Các thuộc tính trên **không tự** xử lý timeout, nack hay return; ứng dụng phải quyết định retry và đánh dấu trạng thái gửi. Nếu gửi Java object, cần JSON message converter và thỏa thuận schema, không chỉ gán `contentType=application/json` cho một body chưa được serialize thành JSON.

### Delivery mode không đồng nghĩa ack mode

| Thuộc tính | Phía đặt | Trả lời câu hỏi nào? |
|---|---|---|
| `deliveryMode=PERSISTENT` | Publisher / message properties | Message cần được lưu theo chế độ persistent hay không? |
| Publisher confirm | Publisher bật trên channel/connection factory | Broker đã nhận trách nhiệm với publish chưa? |
| `AcknowledgeMode.AUTO` của Spring listener | Listener container | Container ack sau khi listener xử lý thành công theo quy tắc của framework? |
| `AcknowledgeMode.MANUAL` | Listener container | Ứng dụng chủ động gọi `basicAck`/`basicNack`? |
| AMQP `autoAck=true` | Consumer `basic.consume` | Broker coi message đã được xác nhận ngay khi giao mà không đợi xử lý? |

Đặc biệt, **`AcknowledgeMode.AUTO` trong Spring AMQP không tương đương AMQP `autoAck=true`**: trong chế độ AUTO, listener container thường dùng acknowledgement sau khi xử lý thành công.

## 7. Quorum queue và classic queue có gì khác về lưu bền?

### 7.1. Classic queue

Với **durable classic queue**, persistent delivery mode là một thành phần thiết yếu của khả năng phục hồi message. Broker có thể tối ưu việc quản lý dữ liệu giữa RAM và đĩa, nên đừng cố xác định persistence chỉ bằng việc quan sát dung lượng RAM hoặc hoạt động ghi đĩa tại một thời điểm.

Publisher confirms giúp ứng dụng phân biệt publish đã được broker chấp nhận theo cơ chế xác nhận với publish **chưa biết kết quả**. Tuy nhiên, nếu node hoặc phương tiện lưu trữ hỏng không thể phục hồi, chỉ có một bản dữ liệu trên một node vẫn có thể bị mất. **Durability (phục hồi sau restart)** và **high availability (tiếp tục hoạt động khi node hỏng)** là hai yêu cầu khác nhau.

### 7.2. Quorum queue

**Quorum queue** là loại queue dựa trên replication và consensus, được thiết kế cho các workload cần độ tin cậy và sẵn sàng cao trên một tập node. Quorum queue là **durable queue** và lưu message theo cơ chế bền vững của chính loại queue; nó không dùng phân biệt transient/persistent theo cùng cách classic queue dựa vào `deliveryMode`.

Trong RabbitMQ, message publish với `deliveryMode=1` vào quorum queue cũng được xử lý theo cơ chế lưu bền của quorum queue; không nên mong rằng đổi delivery mode sang 1 sẽ biến quorum queue thành hàng đợi chỉ lưu RAM để tăng tốc. Khi message được publisher confirm theo semantics của quorum queue, việc chấp nhận liên quan đến quá trình ghi nhận trên quorum/đa số thành viên có đủ điều kiện.

Những điều cần nhớ:

- Chọn `quorum` bằng cấu hình **queue type**, chẳng hạn `x-queue-type=quorum`, lúc khai báo queue hoặc theo cấu hình mặc định phù hợp.
- **Không thể tùy ý biến đổi** một classic queue đã có thành quorum queue bằng cách đổi `deliveryMode` của message hoặc khai báo lại cùng tên với argument khác.
- Khi mất khả năng hình thành quorum, queue có thể không còn xử lý được các thao tác cần quorum, dù publisher vẫn kết nối tới một node còn sống.
- Độ an toàn còn phụ thuộc replication factor, bố trí node, bộ nhớ/đĩa, publisher confirms và chính sách vận hành; **quorum không có nghĩa bất khả mất dữ liệu trong mọi thảm họa**.

### 7.3. Bảng quyết định ngắn

| Trường hợp | Thiết kế thường hợp lý |
|---|---|
| Job tạm, có thể phát lại dễ dàng, chấp nhận mất sau restart | Có thể cân nhắc non-persistent trên classic queue theo nhu cầu thực tế. |
| Sự kiện nghiệp vụ quan trọng dùng classic queue | Durable exchange/queue, `deliveryMode=2`, publisher confirms, manual ack và idempotency. |
| Sự kiện quan trọng cần chịu lỗi node, cụm hỗ trợ quorum | Quorum queue với topology/phân bố replica phù hợp; xử lý publisher confirms, consumer ack, retry và idempotency. |
| Cần hiệu năng rất cao, độ trễ thấp | Benchmark theo kích thước message, queue type, đĩa, số consumer, confirm pipeline và mục tiêu mất dữ liệu; không chỉ đổi một cờ. |

## 8. Những trường hợp message vẫn mất hoặc bị xử lý lặp

Persistent message không có nghĩa message sẽ tồn tại mãi. RabbitMQ có thể loại message đúng theo hành vi được cấu hình, hoặc ứng dụng có thể gặp những cửa sổ trạng thái không chắc chắn.

| Tình huống | Điều có thể xảy ra | Hướng xử lý |
|---|---|---|
| Publisher đặt `deliveryMode=2` nhưng queue non-durable | Queue không được giữ sau restart. | Khai báo queue durable phù hợp, xem lại lifecycle tài nguyên. |
| Persistent message nhưng publisher không đợi confirm | Client có thể tưởng gửi thành công khi broker chưa ghi nhận message. | Bật publisher confirms và xử lý nack/timeout. |
| Publisher mất connection trước khi đọc confirm | Broker có thể đã nhận, nên retry tạo bản trùng. | Dùng `eventId` ổn định, consumer idempotent. |
| Exchange tồn tại nhưng không có binding khớp | Message có thể không vào queue nghiệp vụ. | `mandatory=true` và xử lý basic.return; giám sát unroutable. |
| Consumer `autoAck` sớm rồi crash | Broker đã xem là xử lý xong trong khi nghiệp vụ chưa commit. | Manual acknowledgement sau xử lý/commit. |
| Consumer commit xong, ack bị mất | Broker có thể giao lại cùng sự kiện. | Inbox/deduplication key với unique constraint. |
| Message hết TTL | Message có thể bị dead-letter hoặc loại theo cấu hình. | Kiểm tra `expiration`, `x-message-ttl`, DLX và giới hạn nghiệp vụ. |
| Queue quá giới hạn độ dài/dung lượng | Broker áp dụng overflow policy; message có thể bị drop/dead-letter hoặc publish bị từ chối. | Quản lý `max-length`, `overflow`, backpressure và cảnh báo. |
| Message bị reject/nack không requeue | Có thể vào dead-letter queue hoặc bị loại. | Cấu hình DLX/binding đúng, có quy trình retry/replay. |
| Queue bị purge/xóa bởi quản trị viên | Message không còn dù được đánh dấu persistent. | Phân quyền, kiểm soát thao tác và quy trình vận hành. |
| Đĩa hỏng hoặc cụm mất tất cả bản dữ liệu cần thiết | Persistence không cứu được dữ liệu không còn nơi phục hồi. | Quorum/replication, backup/DR và kiểm thử khả năng chịu lỗi. |

### Ba ranh giới trách nhiệm cần tách biệt

```mermaid
flowchart LR
    DB[("Application DB")] -->|"Transactional outbox nếu cần"| O["Publisher"]
    O -->|"Persistent message<br/>+ confirm"| B[("RabbitMQ durable queue")]
    B -->|"Manual delivery"| C["Consumer"]
    C -->|"Transaction + idempotency"| D[("Business DB")]
    C -.->|"basic.ack sau commit"| B
```

1. **Ứng dụng → broker:** persistent message kết hợp durable queue và publisher confirm giúp biết broker đã nhận trách nhiệm với publish, nhưng việc commit nghiệp vụ rồi publish là hai hành động khác nhau. Nếu phải bảo đảm event được phát khi DB commit, dùng **transactional outbox**.
2. **Broker → consumer:** broker giao message, nhưng chưa biết nghiệp vụ thành công cho tới khi nhận ack. Consumer cần xử lý có khả năng lặp lại và ack đúng thời điểm.
3. **Consumer → database/API bên ngoài:** RabbitMQ không thể tự thực hiện một transaction nguyên tử với DB hay dịch vụ gửi email. Hãy dùng inbox/idempotency key hoặc cơ chế thiết kế phù hợp cho side effect bên ngoài.

## 9. Thực hành: so sánh non-persistent và persistent

### 9.1. Chuẩn bị

Trên **RabbitMQ lab riêng**, bật Management UI, đăng nhập bằng tài khoản có quyền tạo tài nguyên, publish và đọc queue. Dùng cùng vhost trong mọi bước. Không thử restart hoặc purge trên broker production, cluster dùng chung hay queue chứa dữ liệu thật.

Tạo topology qua giao diện hoặc Java Client:

```text
Exchange: lab.delivery.x       (direct, durable)
Queue:    lab.delivery.q       (classic, durable, auto-delete=false)
Binding:  routing key "delivery.test"
Consumer: chưa chạy trong giai đoạn publish/khởi động lại
```

Đảm bảo không có consumer khác đọc `lab.delivery.q`, không đặt TTL, queue length limit hoặc DLX có thể làm thay đổi kết quả. Nếu queue đã tồn tại, kiểm tra đúng **classic queue** và các arguments trước khi dùng.

### 9.2. Lần thử A — message non-persistent

Trong trang exchange `lab.delivery.x`, mở **Publish message** và điền:

```text
Routing key:    delivery.test
Properties:     delivery_mode = 1 (non-persistent)
Payload:        {"eventId":"evt-mode-1","kind":"transient"}
```

Giao diện giữa các phiên bản có thể ghi `delivery_mode`, `delivery-mode` hoặc dùng các ô properties khác nhau. Chọn đúng basic property của message, không gõ `deliveryMode` vào JSON với hy vọng broker đọc nó.

Publish thành công, mở trang queue và xác nhận message ở trạng thái **Ready** khi không có consumer. Điều này chỉ chứng minh message đang có trong queue **trước restart**, chưa chứng minh persistence.

### 9.3. Lần thử B — message persistent

Gửi message thứ hai với:

```text
Routing key:    delivery.test
Properties:     delivery_mode = 2 (persistent)
Payload:        {"eventId":"evt-mode-2","kind":"persistent"}
```

Trong một client lập trình, cần đợi publisher confirm tương ứng trước khi dùng message này làm dữ liệu kiểm thử phục hồi. Khi dùng tính năng Publish trong UI, đừng tự xem thông báo thao tác hoàn tất như một bài kiểm thử publisher confirm đầy đủ của ứng dụng.

### 9.4. Khởi động lại trong môi trường lab và đối chiếu

1. Ghi lại hai message, loại queue và số **Ready** trước thử nghiệm.
2. Dừng RabbitMQ lab theo cách có kiểm soát, sau đó khởi động lại **cùng instance với vùng lưu trữ được giữ nguyên**. Nếu chạy Docker, phân biệt `docker restart` với xóa rồi tạo container mới không giữ volume/data.
3. Mở Management UI, kiểm tra `lab.delivery.q` còn tồn tại và xem các message đang chờ.
4. Với **durable classic queue**, chỉ message persistent đã được broker ghi nhận an toàn mới có cơ sở để kỳ vọng được phục hồi; message non-persistent không có cam kết phục hồi.
5. Ghi nhận kết quả. Nếu khác dự đoán, kiểm tra queue type, consumer, TTL, hành vi UI, trạng thái broker và cơ chế persistence trước khi kết luận.

| Quan sát cần giải thích | Liên hệ lý thuyết |
|---|---|
| Queue vẫn tồn tại sau restart | `durable=true` của topology. |
| Persistent message được phục hồi | `deliveryMode=2`, durable classic queue và việc broker đã ghi nhận message theo điều kiện lưu bền. |
| Non-persistent message không được phục hồi | `deliveryMode=1` không có cam kết qua restart trên classic queue. |
| Queue bị mất | Có thể queue không durable, auto-delete hoặc instance/vhost/data khác. |
| Cả hai message biến mất | Cần điều tra consumer/ack, TTL/limit, queue type, cách restart và confirm; không suy ra ngay broker không hỗ trợ persistence. |

**Không dùng cùng phép thử làm bằng chứng so sánh classic và quorum queue.** Quorum queue xử lý durability khác với classic queue; cần tạo queue quorum riêng và kiểm tra trạng thái quorum/replication trước khi đánh giá chịu lỗi node.

## 10. Quan sát và chẩn đoán khi vận hành

Management UI và telemetry của publisher/consumer giúp kiểm tra các lớp bảo đảm liên quan.

| Điều cần quan sát | Cách kiểm tra | Ý nghĩa |
|---|---|---|
| Queue durability/type | Trang chi tiết queue | Queue có durable không, classic hay quorum? |
| Message properties | Dùng công cụ Get messages trên queue lab hoặc log có kiểm soát | `delivery_mode=1/2` được truyền đúng? |
| Publisher confirms | Callback/metric ứng dụng | Message đã được broker xác nhận theo queue semantics chưa? |
| Returned/unroutable | `mandatory` + return callback/metric | Message có đúng queue nhận không? |
| `messages_ready` | Queue metric | Message đang nằm chờ được giao. |
| `messages_unacknowledged` | Queue metric | Message đã giao nhưng chưa ack; không đồng nghĩa đã hoàn tất nghiệp vụ. |
| `redelivered` và consumer failures | Consumer log/metric | Delivery có thể đã được gửi lại, cần kiểm tra idempotency. |
| Disk/memory alarms, node health | Node/cluster metrics | Broker có đủ tài nguyên để tiếp tục nhận và lưu message không? |
| Quorum/leader/replica health | Chi tiết quorum queue và cluster | Queue có đủ thành viên đang hoạt động để chấp nhận ghi không? |

Khi dùng **Get messages** trên UI, hãy đọc kỹ lựa chọn ack/requeue. Lấy message với ack có thể **tiêu thụ và loại message khỏi queue**; chế độ requeue có thể ảnh hưởng thứ tự giao và cờ redelivery. Không kiểm chứng persistence trên queue production bằng thao tác đọc thủ công nếu không biết hậu quả.

Một vài nguyên tắc vận hành:

- Không log payload chứa dữ liệu cá nhân hoặc secret chỉ để xác minh `deliveryMode`; ghi metadata cần thiết như `eventId`, routing key, queue và confirm status.
- Cấp quyền `configure`, `write`, `read` theo vhost và nhu cầu; bật TLS cho kết nối cần bảo vệ.
- Theo dõi độ trễ confirm, backlog, tỷ lệ redelivery/DLQ và dung lượng đĩa. Message persistent có thể tăng áp lực I/O; cần sizing dựa trên workload thay vì mặc định tất cả là miễn phí.
- Khi sử dụng cluster, kiểm tra thiết kế quorum/replication và chiến lược ứng dụng khi mất kết nối; cùng một message vẫn có thể bị gửi hoặc xử lý trùng khi recovery.

## 11. Những nhầm lẫn thường gặp

| Nhận định dễ sai | Cách hiểu đúng |
|---|---|
| “`deliveryMode=2` khiến queue tồn tại sau restart.” | Sự tồn tại của queue phụ thuộc **durable queue/topology**, không do message property quyết định. |
| “`durable=true` nghĩa là mọi message trong queue đều persistent.” | Với classic queue, message có thể mang `deliveryMode=1`; durability của queue và message là hai cấu hình khác nhau. |
| “Persistent nghĩa là message chỉ nằm trên disk, không có RAM.” | RabbitMQ có thể quản lý message qua RAM và disk; **cam kết phục hồi** là điểm cần hiểu, không phải vị trí lưu tạm. |
| “Java `basicPublish` không ném lỗi nên broker đã lưu bền.” | Cần **publisher confirms** và kiểm tra đường định tuyến nếu có yêu cầu. |
| “Publisher confirm chứng minh consumer đã xử lý xong.” | Confirm chỉ thuộc publisher↔broker; consumer acknowledgement và commit nghiệp vụ là các bước khác. |
| “Persistent message không thể hết hạn hoặc bị xóa.” | TTL, queue limits, DLX, ack, purge/delete và sự cố lưu trữ vẫn có thể khiến message không còn. |
| “Quorum queue sẽ nhanh hơn nếu publish `deliveryMode=1`.” | Quorum queue lưu message theo cơ chế bền vững của nó; không giả định non-persistent là lối tắt bỏ qua ghi bền. |
| “RabbitMQ bảo đảm đúng một lần nhờ delivery mode.” | Cần idempotency/outbox/inbox khi muốn xử lý đúng dưới retry, lost confirm và redelivery. |
| “Có message trong queue là đã kiểm thử restart thành công.” | Chỉ kiểm tra sau một lần restart giữ nguyên dữ liệu, với cùng vhost/queue, và xác định message không bị consumer lấy. |

### Checklist trước khi vận hành

- [ ] Xác định message nào cần tồn tại qua broker restart; không chọn delivery mode theo thói quen.
- [ ] Với classic queue quan trọng, dùng durable topology, message persistent và publisher confirms.
- [ ] Với quorum queue, hiểu cơ chế lưu bền/quorum và kiểm chứng replication cùng phạm vi chịu lỗi.
- [ ] Phát hiện message không được route bằng mandatory/returns khi nghiệp vụ yêu cầu.
- [ ] Consumer ack sau xử lý an toàn, có idempotency cho redelivery.
- [ ] Thiết kế retry có giới hạn, DLX/DLQ, TTL và queue limits đúng mục đích.
- [ ] Theo dõi confirm, ready/unacked, disk/memory alarms và tình trạng cluster.
- [ ] Không để credentials và dữ liệu nhạy cảm lộ qua URI, payload mẫu hay log.

**Ghi nhớ:** `deliveryMode=2` là **yêu cầu lưu bền của từng message**, không phải cam kết end-to-end rằng message sẽ không bao giờ mất hoặc được xử lý đúng một lần. Với classic queue, nó cần được kết hợp với queue durable và publisher confirms; với quorum queue, phải hiểu cơ chế replication/confirm riêng. Để xây dựng hệ thống RabbitMQ đáng tin cậy, luôn thiết kế đồng thời topology, đường publish, consumer acknowledgement, idempotency và khả năng phục hồi sau sự cố.
