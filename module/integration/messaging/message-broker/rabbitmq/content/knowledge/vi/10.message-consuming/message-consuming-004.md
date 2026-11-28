# Thông tin delivery: exchange, routing key, delivery tag, redelivered

Khi một consumer nhận message từ RabbitMQ, nó không chỉ nhận **payload**. Broker còn cung cấp **delivery envelope** — thông tin mô tả ngữ cảnh của *lần giao thông điệp hiện tại*. Bốn trường rất quan trọng trong AMQP 0-9-1 là **`exchange`**, **`routing key`**, **`delivery tag`** và **`redelivered`**. Nếu hiểu nhầm chúng, ứng dụng dễ xác nhận nhầm message, xử lý lặp nghiệp vụ hoặc chẩn đoán sai một sự kiện được định tuyến qua retry/dead-letter.

Bài thuộc chương **Nhận thông điệp** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Mục tiêu là đọc chính xác metadata delivery, sử dụng thông tin này khi consume qua **RabbitMQ Java Client** hoặc **Spring AMQP**, kết hợp consumer acknowledgement, publisher confirm, retry/DLQ, quorum queue, kiểm soát tải và vận hành broker một cách an toàn. Phạm vi bài là giao thức **AMQP 0-9-1**, không đồng nhất với AMQP 1.0 hay RabbitMQ Streams.

## 1. Từ publisher tới một delivery cụ thể

Hãy xem `Order Service` gửi sự kiện `order.created` đến một topic exchange, rồi `Notification Service` nhận qua queue của mình.

~~~mermaid
flowchart LR
    P["Order Service<br/>Publisher"] -->|"exchange=orders.events<br/>routingKey=order.created"| E{"orders.events<br/>Topic exchange"}
    E -->|"binding: order.*"| Q[("orders.notification.q")]
    Q -->|"basic.deliver + envelope<br/>properties + body"| C["Notification Consumer"]
    C -.->|"basic.ack(deliveryTag)"| B["RabbitMQ broker"]
~~~

Một lần nhận message thường có **ba phần** cần phân biệt:

| Phần | Đến từ đâu? | Chứa gì? |
| --- | --- | --- |
| **Delivery envelope** | Broker gửi trong ngữ cảnh giao message | `exchange`, `routingKey`, `deliveryTag`, `redeliver` |
| **Message properties / application headers** | Publisher đặt các thuộc tính; broker có thể bổ sung hoặc chỉnh một số metadata khi dead-letter | `messageId`, `correlationId`, `contentType`, `deliveryMode`, `headers`, ... |
| **Body** | Publisher gửi, hoặc được ứng dụng chuyển đổi | Dữ liệu nghiệp vụ, ví dụ JSON `{"orderId":"ORD-1001"}` |

**Delivery envelope không phải một phần của JSON body** và không phải toàn bộ `BasicProperties`. Nó mô tả việc broker giao message **lần này**, trong khi payload/properties thường phục vụ hợp đồng của sự kiện.

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ broker
    participant Q as Queue
    participant C as Consumer
    P->>B: basic.publish("orders.events", "order.created", props, body)
    B->>Q: Exchange định tuyến qua binding
    B->>C: basic.deliver(envelope) + props + body
    Note over C: exchange=orders.events<br/>routingKey=order.created<br/>deliveryTag=1<br/>redelivered=false
    C->>B: basic.ack(deliveryTag=1)
~~~

Sơ đồ dùng giá trị giả định của một delivery trên channel mới. **`deliveryTag=1` chỉ là ví dụ**, không phải ID toàn cục của sự kiện. Publisher confirm nếu được bật là một luồng xác nhận **khác** với consumer `basic.ack`.

## 2. Bốn trường của delivery envelope

| Trường | Kiểu dữ liệu API Java | Ý nghĩa thực tế | Sai lầm cần tránh |
| --- | --- | --- | --- |
| `exchange` | `String` | Tên exchange gắn với việc message được đưa vào đường định tuyến tới queue | Không coi nó là tên queue hoặc tên publisher |
| `routingKey` | `String` | Routing key của lần publish/định tuyến dẫn tới delivery | Không coi nó luôn bằng tên queue hoặc `eventType` |
| `deliveryTag` | `long` | Số định danh **delivery trên consuming channel**, dùng cho `ack/nack/reject` | Không dùng làm `messageId` hoặc khóa idempotency |
| `redeliver` / `redelivered` | `boolean` | Broker đánh dấu delivery có thể đã từng được giao và nay được giao lại | Không diễn giải là số lần retry hoặc bằng chứng nghiệp vụ đã chạy |

Trong **RabbitMQ Java Client**, đối tượng `com.rabbitmq.client.Envelope` cung cấp:

~~~java
Envelope envelope = delivery.getEnvelope();
String exchange = envelope.getExchange();
String routingKey = envelope.getRoutingKey();
long deliveryTag = envelope.getDeliveryTag();
boolean redelivered = envelope.isRedeliver();
~~~

Ở **Spring AMQP**, các giá trị tương ứng thường được ánh xạ sang `MessageProperties` của message nhận, như `getReceivedExchange()`, `getReceivedRoutingKey()`, `getDeliveryTag()`, `isRedelivered()`.

### Vì sao tên Java `isRedeliver()` khác cách gọi `redelivered`?

Trong giao thức delivery envelope, trường flag thường được gọi là **`redelivered`**. RabbitMQ Java Client biểu diễn bằng phương thức **`isRedeliver()`**. Spring AMQP dùng `isRedelivered()` trên `MessageProperties`. Khác biệt tên phương thức không làm thay đổi bản chất của flag.

## 3. `exchange`: message đi từ exchange nào?

Publisher gửi message đến **exchange** chứ không gửi trực tiếp tới consumer. Exchange định tuyến đến queue qua các binding. Khi đọc delivery envelope, `exchange` là tên exchange mà broker báo cho delivery đó.

Ví dụ:

~~~text
Publisher:
  exchange   = "orders.events"
  routingKey = "order.created"

Binding:
  orders.events --[order.*]--> orders.notification.q

Consumer nhận:
  exchange   = "orders.events"
  routingKey = "order.created"
~~~

Điều này hữu ích khi một queue được bind từ nhiều exchange:

~~~mermaid
flowchart LR
    E1{"orders.events"} -->|"order.created"| Q[("audit.q")]
    E2{"billing.events"} -->|"invoice.paid"| Q
    Q --> C["Audit Consumer"]
~~~

Consumer audit có thể ghi log `exchange` để biết một delivery thuộc đường định tuyến nào. Tuy nhiên, **exchange name không đủ để xác định đầy đủ nguồn nghiệp vụ**, vì nhiều publisher khác nhau có thể gửi vào cùng exchange.

### Default exchange: tên rỗng là hợp lệ

RabbitMQ có **default exchange** với tên là chuỗi rỗng `""`. Khi publisher gửi:

~~~java
channel.basicPublish(
    "",
    "orders.notification.q",
    properties,
    bodyBytes
);
~~~

Broker dùng liên kết ngầm của default exchange đến queue có tên `orders.notification.q`. Khi consumer nhận delivery qua đường này, `exchange` có thể là **chuỗi rỗng**. Đây **không phải** bằng chứng metadata bị lỗi. Đừng viết code `if (exchange.isBlank()) throw...` khi ứng dụng có thể dùng default exchange.

### Khi qua DLX, retry exchange hoặc republish

Nếu message bị dead-letter rồi được publish tiếp qua **dead-letter exchange (DLX)** đến một queue khác, hoặc ứng dụng tự **republish** một bản mới, các thông tin delivery tại queue sau phản ánh **lần định tuyến tương ứng**. Vì vậy **không nên xem một trường `exchange` duy nhất là lịch sử đầy đủ của mọi exchange message từng đi qua**.

Để truy vết chuỗi xử lý, cân nhắc:

- Đặt `eventId`/ID nghiệp vụ và `traceparent` theo hợp đồng của ứng dụng.
- Giữ metadata nguồn như `sourceService`, `originalExchange`, `originalRoutingKey` khi thật sự cần, nhưng đây là các **header tùy biến**, không tự được broker bảo đảm ở mọi hành trình.
- Khi dùng dead-lettering do broker thực hiện, kiểm tra `x-death` và các metadata dead-letter theo phiên bản/cơ chế; không giả định `x-death` xuất hiện ở mọi kiểu application retry.

## 4. `routingKey`: khóa định tuyến không phải tên queue

Khi publisher phát một message, nó gửi một **routing key**. Exchange diễn giải key này tùy loại:

| Exchange | Routing key tác động ra sao? |
| --- | --- |
| **Direct** | Khớp chính xác với binding key |
| **Topic** | Khớp với binding pattern như `order.*`, `order.#` |
| **Fanout** | Không dùng routing key để chọn queue |
| **Headers** | Chủ yếu dùng application headers và binding arguments; routing key không quyết định queue |
| **Default exchange** | Routing key thường bằng **tên queue đích** |

Ví dụ topic exchange:

~~~text
Exchange orders.events (topic)
  binding order.* --> notification.q

Publisher routingKey = order.created
Consumer routingKey  = order.created
Queue name           = notification.q
~~~

**Đừng suy ra `routingKey == queueName`**, trừ mô hình default exchange tương ứng. Một message có thể được route vào **nhiều queue** nhưng giữ cùng routing key. Ngược lại, một queue có thể nhận nhiều routing key khác nhau.

### Routing key không nhất thiết trùng `eventType`

Ứng dụng có thể quy ước `routingKey="order.created"` và JSON có `eventType="order.created"`. Nhưng đó là **quy ước ứng dụng**, không phải ràng buộc tự động của RabbitMQ.

~~~json
{
  "eventId": "evt-1001",
  "eventType": "order.created",
  "orderId": "ORD-1001"
}
~~~

Consumer cần xác thực schema hoặc `eventType` nếu một queue chứa nhiều loại sự kiện. Chỉ dùng routing key để đoán cấu trúc body có thể sai sau khi topology được đổi, message bị republish hoặc chạy qua đường retry.

## 5. `deliveryTag`: con số chỉ hợp lệ trong consuming channel

**Delivery tag** là một số nguyên không âm được RabbitMQ gán theo **channel nhận**, dùng để xác định delivery mà consumer muốn ack hoặc nack. Trong hoạt động bình thường, tag của các delivery tăng trên cùng channel; nhưng **không phải ID toàn cục**, không bền qua vòng đời channel và có thể xuất hiện lại trên channel khác.

~~~mermaid
flowchart TB
    Q[("orders.notification.q")]
    Q -->|"deliveryTag=1"| C1["Consumer A / Channel A"]
    Q -->|"deliveryTag=1"| C2["Consumer B / Channel B"]
    C1 -->|"basicAck(1,false) trên Channel A"| B["Broker"]
    C2 -->|"basicAck(1,false) trên Channel B"| B
~~~

**Cùng một con số `1` có thể xuất hiện trên hai channel khác nhau nhưng chỉ hai delivery khác nhau.** Bởi vậy:

- `basicAck(tag, false)` phải gọi trên **đúng channel đã nhận delivery**.
- `deliveryTag` không thay thế `messageId`, `eventId` hoặc khóa nghiệp vụ trong database.
- Khi mở channel mới sau reconnect, tag ở channel mới **không có quan hệ ID** với tag đã dùng trước đó.
- Không lưu tag để “ack sau khi ứng dụng restart”. Delivery cũ thuộc channel đã đóng; broker có thể giao lại message với tag mới.

### `basicAck`, `basicNack` và `basicReject` dùng tag thế nào?

~~~java
long tag = envelope.getDeliveryTag();

// Xác nhận một delivery.
channel.basicAck(tag, false);

// Từ chối một delivery, yêu cầu broker đưa về queue nếu phù hợp.
channel.basicNack(tag, false, true);

// Từ chối một delivery và không đưa lại queue hiện tại;
// có thể dead-letter nếu queue cấu hình DLX phù hợp.
channel.basicNack(tag, false, false);

// Từ chối một delivery (không có tham số multiple).
channel.basicReject(tag, false);
~~~

Đây là **các phương án thay thế**, **không được gọi nối tiếp trên cùng delivery**. Nếu đã `basicAck` thì không được `basicNack` hoặc `basicReject` lần thứ hai cho tag đó.

| API | Tham số đáng chú ý | Kết quả cần hiểu |
| --- | --- | --- |
| `basicAck(tag, false)` | `multiple=false` | Ack chính xác delivery có tag đó |
| `basicAck(tag, true)` | `multiple=true` | Ack các delivery chưa được ack có tag **tới và gồm tag đã cho** trên **cùng channel** |
| `basicNack(tag, false, true)` | `requeue=true` | Yêu cầu requeue một delivery |
| `basicNack(tag, false, false)` | `requeue=false` | Không requeue; có thể gửi DLX nếu được cấu hình |
| `basicReject(tag, false)` | Chỉ áp dụng một delivery | Reject không requeue; không hỗ trợ `multiple` |

### Sai channel hoặc ack lặp có thể đóng channel

Nếu consumer ack một tag **không còn hợp lệ**, ack lặp hoặc dùng tag của channel A trên channel B, broker có thể trả lỗi giao thức như `PRECONDITION_FAILED - unknown delivery tag` và **đóng channel** liên quan. Khi mất channel, những delivery chưa ack trên channel đó có thể được broker requeue và giao lại.

Đặc biệt thận trọng với `multiple=true` khi một channel xử lý nhiều tác vụ đồng thời: ack tới tag lớn nhất có thể **xác nhận luôn các delivery chưa thực sự xử lý xong** nếu không quản lý thứ tự. Mẫu đơn giản, an toàn cho lab là `basicAck(tag, false)` sau mỗi xử lý thành công.

## 6. `redelivered`: flag gợi ý đã có lần giao trước

**`redelivered`** (RabbitMQ Java Client: `isRedeliver()`) là một **boolean trong delivery envelope**, do broker đặt. Khi `true`, nó báo message được giao **lại**, chẳng hạn sau khi:

- Consumer nhận message nhưng **connection/channel bị đóng trước ack**.
- Consumer chủ động `basicNack(tag, false, true)` hoặc `basicReject(tag, true)` để requeue.
- Broker phải giao lại delivery chưa được xác nhận sau sự cố hoặc phục hồi phù hợp.

~~~mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant A as Consumer A
    participant C as Consumer B
    B->>A: Delivery E1, tag=7, redelivered=false
    A->>A: Có thể đã xử lý nghiệp vụ
    Note over A,B: Connection A đóng trước khi ack
    B->>C: Delivery E1, tag=2, redelivered=true
    C->>C: Kiểm tra idempotency theo eventId
    C->>B: basicAck(tag=2)
~~~

**Giá trị `redelivered=true` không chứng minh logic nghiệp vụ đã thành công lần trước.** Consumer A có thể chưa bắt đầu xử lý, xử lý nửa chừng hoặc đã commit database nhưng chưa kịp ack.

Ngược lại, **`redelivered=false` không có nghĩa đây là sự kiện nghiệp vụ duy nhất**: publisher có thể đã publish cùng một `eventId` hai lần (ví dụ retry sau confirm timeout), và mỗi bản message mới đều có thể được giao lần đầu với `redelivered=false`.

| Tình huống | `redelivered` thường thấy | Kết luận đúng |
| --- | --- | --- |
| Message vừa tới queue và được giao lần đầu | `false` | Broker không đánh dấu đây là redelivery |
| Message đã giao, chưa ack, channel bị đóng, sau đó giao lại | `true` | Đã có delivery trước đó; kết quả nghiệp vụ chưa biết |
| Consumer nack `requeue=true`, broker giao lại | `true` | Có redelivery, nhưng không nói số lần |
| Publisher publish **hai message mới** cùng `eventId` | Có thể `false` ở **cả hai** | Duplicate nghiệp vụ không được biểu diễn bằng flag |
| Ứng dụng republish vào retry exchange rồi sang queue mới | Có thể `false` ở lần giao đầu của **message mới** | Đây có thể là attempt mới, không nhất thiết redelivery của cùng delivery |
| Message đi qua broker dead-lettering sang queue khác | Phải xét hành trình delivery thực tế | Không dùng một flag để suy ra toàn bộ lịch sử retry/DLX |

### `redelivered` không phải retry counter

Flag chỉ chứa **true/false**, không phải số `attemptCount`. Không viết:

~~~java
if (envelope.isRedeliver()) {
    // Sai: không thể suy ra message đã thử đủ 3 lần!
    sendToPermanentFailureQueue();
}
~~~

Nếu hệ thống cần giới hạn retry, thiết kế **retry state** phù hợp trong ứng dụng hoặc sử dụng metadata dead-letter/đặc tính queue có hỗ trợ, ví dụ `x-death` trong luồng DLX hoặc delivery limit của quorum queue theo cấu hình/phiên bản. Đừng nhầm `x-death` là bộ đếm cho **mọi** kiểu application republish.

## 7. So sánh delivery envelope với `messageId`, `correlationId` và `x-death`

| Trường | Thuộc đâu? | Ai thường cung cấp? | Mục đích |
| --- | --- | --- | --- |
| `exchange` | Delivery envelope | Broker | Thông tin định tuyến của delivery |
| `routingKey` | Delivery envelope | Broker chuyển từ ngữ cảnh publish/routing | Loại đường định tuyến đã dùng |
| `deliveryTag` | Delivery envelope | Broker theo consuming channel | Ack/nack delivery |
| `redelivered` | Delivery envelope | Broker | Dấu hiệu giao lại |
| `messageId` | AMQP BasicProperties | Publisher/ứng dụng | Định danh message theo hợp đồng |
| `correlationId` | AMQP BasicProperties | Publisher/ứng dụng | Ghép request/reply hoặc liên hệ các thông điệp |
| `eventId` | Header hoặc body ứng dụng | Ứng dụng | Nhận biết cùng sự kiện qua nhiều attempt |
| `traceparent` | Header ứng dụng | SDK/instrumentation/ứng dụng | Liên kết distributed trace |
| `x-death` | Application headers được broker cập nhật trong một số lần dead-letter | RabbitMQ theo cơ chế dead-letter | Thông tin về lần dead-letter |
| `consumerTag` | Callback / metadata consumer | Broker/client consumer registration | Nhận biết subscription consumer |

Nếu log `deliveryTag=12` cho hai sự kiện, không thể kết luận hai sự kiện trùng. Nếu log `eventId=E-1001` cho hai delivery, consumer có cơ sở để áp dụng idempotency theo hợp đồng nghiệp vụ — ngay cả khi cả hai delivery đều `redelivered=false`.

**Cần tách hai khái niệm “định danh thông điệp” và “định danh một lần giao”.** `messageId`/`eventId` có thể giữ nguyên qua một số lần gửi lại; `deliveryTag` được tạo theo consuming channel cho mỗi delivery.

## 8. Kịch bản: hai queue, hai consumer, cùng event

Một event có thể được exchange định tuyến sang nhiều queue:

~~~mermaid
flowchart LR
    P["Publisher<br/>eventId=E-1001"] --> E{"orders.events"}
    E -->|"order.created"| Q1[("notification.q")]
    E -->|"order.*"| Q2[("analytics.q")]
    Q1 --> C1["Consumer A<br/>channel A: tag=1"]
    Q2 --> C2["Consumer B<br/>channel B: tag=1"]
~~~

Hai consumer nhìn thấy **cùng `eventId`** nhưng **deliveryTag không được dùng để nối chúng lại**, kể cả khi tình cờ cùng giá trị `1`. Mỗi queue có backlog và trạng thái acknowledgement riêng. Consumer A ack thành công không đồng nghĩa consumer B cũng đã xử lý.

### Nhiều consumer trên một queue

Nếu `notification.q` có ba instance consumer, broker thường phân phối delivery giữa các instance (competing consumers). Một message không mặc nhiên gửi đến cả ba instance. Nếu instance A chưa ack rồi bị ngắt, broker có thể redeliver cho instance B, với **deliveryTag thuộc channel của B**.

Điều này quan trọng khi tăng concurrency và `prefetch`: hãy dùng `eventId` để chống xử lý trùng, `deliveryTag` để ack đúng delivery, và metrics queue để theo dõi tiến độ.

## 9. Java Client: đọc đầy đủ delivery envelope và ack đúng channel

Ví dụ sau sử dụng **RabbitMQ Java Client** (`com.rabbitmq:amqp-client`) và Java 11+. Giả sử RabbitMQ chạy tại `localhost:5672`, vhost `orders-dev` đã tồn tại; tài khoản có quyền khai báo topology và consume. Chương trình tạo direct exchange, queue và binding rồi đăng ký một consumer.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;
import com.rabbitmq.client.Delivery;
import com.rabbitmq.client.Envelope;
import java.nio.charset.StandardCharsets;

public final class DeliveryEnvelopeConsumer {
    private static final String EXCHANGE = "orders.events.demo";
    private static final String QUEUE = "orders.delivery.demo.q";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            channel.exchangeDeclare(EXCHANGE, "direct", true);
            channel.queueDeclare(QUEUE, true, false, false, null);
            channel.queueBind(QUEUE, EXCHANGE, "order.created");
            channel.basicQos(5); // Cho tối đa 5 delivery chưa ack/consumer theo cấu hình RabbitMQ.

            DeliverCallback deliveries = (consumerTag, delivery) -> {
                Envelope env = delivery.getEnvelope();
                AMQP.BasicProperties props = delivery.getProperties();
                String body = new String(
                    delivery.getBody(), StandardCharsets.UTF_8);
                long tag = env.getDeliveryTag();

                System.out.printf(
                    "consumer=%s exchange=%s key=%s tag=%d redelivered=%s "
                    + "messageId=%s body=%s%n",
                    consumerTag,
                    env.getExchange(),
                    env.getRoutingKey(),
                    tag,
                    env.isRedeliver(),
                    props.getMessageId(),
                    body
                );

                try {
                    processBusiness(body); // Có thể ném exception.
                } catch (Exception businessError) {
                    System.err.println(
                        "Business error: " + businessError.getMessage());
                    // Không requeue vô hạn. Với DLX phù hợp, message có thể vào DLQ.
                    channel.basicNack(tag, false, false);
                    return;
                }

                // Chỉ ack sau khi xử lý nghiệp vụ đã hoàn tất.
                channel.basicAck(tag, false);
            };

            CancelCallback cancelled = consumerTag ->
                System.err.println("Consumer cancelled: " + consumerTag);

            channel.basicConsume(QUEUE, false, deliveries, cancelled);
            System.out.println("Đang consume; nhấn Enter để kết thúc...");
            System.in.read(); // Giữ connection/channel mở cho lab.
        }
    }

    private static void processBusiness(String body) throws Exception {
        // Lab: thay bằng xử lý idempotent trong transaction nghiệp vụ.
        if (body.isBlank()) {
            throw new IllegalArgumentException("Empty message body");
        }
        System.out.println("Processed: " + body);
    }
}
~~~

### Những điểm quan trọng

1. `delivery.getEnvelope()` trả về metadata **của delivery hiện tại**, không phải body.
2. `delivery.getProperties()` chứa `messageId`, `correlationId` và application headers; `messageId` có thể `null` nếu publisher không đặt.
3. `channel.basicConsume(QUEUE, false, ...)` chọn **manual acknowledgement** với `autoAck=false`.
4. `channel.basicAck(tag, false)` được gọi trên **channel đã nhận** delivery.
5. Ở nhánh lỗi nghiệp vụ, ví dụ dùng `basicNack(tag,false,false)`. Nếu queue không có DLX thích hợp, message có thể bị loại bỏ; production cần chính sách retry/DLQ và lưu trạng thái lỗi phù hợp.
6. `basicQos(5)` giới hạn số delivery chưa ack nhằm tránh một consumer giữ quá nhiều message. RabbitMQ diễn giải prefetch theo consumer trong cách sử dụng `basicQos` thông thường; các tùy chọn QoS khác có thể thay đổi phạm vi.
7. Đoạn code xử lý nghiệp vụ ngay trong callback. Nếu chuyển xử lý sang thread pool, **không tự chia sẻ channel để nhiều thread ack đồng thời** hoặc dùng `multiple=true` thiếu đồng bộ; cần thiết kế quản lý channel/ack an toàn.

Ví dụ là lab minh họa; không bao gồm transaction DB, retry theo lỗi, metrics, reconnect hoặc xử lý tín hiệu dừng production. Nếu `basicAck` gửi thất bại sau khi nghiệp vụ đã commit, **không nên tự `basicNack` một cách mù quáng**; delivery có thể bị redeliver khi connection phục hồi, nên idempotency phải là biện pháp phòng vệ.

## 10. Java Client: `basicGet` cũng cung cấp Envelope

Không phải mọi consumer đều dùng `basicConsume`. Với bài thử nghiệm đọc một message, `basicGet` trả về **`GetResponse`**, có envelope, properties và body:

~~~java
import com.rabbitmq.client.GetResponse;
import com.rabbitmq.client.Envelope;

// Giả sử Channel channel đang mở và queue đã tồn tại.
GetResponse response = channel.basicGet(
    "orders.delivery.demo.q", false); // manual ack

if (response != null) {
    Envelope env = response.getEnvelope();
    System.out.printf(
        "exchange=%s key=%s tag=%d redelivered=%s%n",
        env.getExchange(),
        env.getRoutingKey(),
        env.getDeliveryTag(),
        env.isRedeliver()
    );
    // Chỉ ack sau khi đã xử lý response.getBody() thành công.
    channel.basicAck(env.getDeliveryTag(), false);
}
~~~

`basicGet` hữu ích cho lab và công cụ kiểm tra; **không nên polling liên tục ở tần suất cao để thay cho consumer bất đồng bộ** nếu hệ thống cần thông lượng. Cả `basicGet` và `basicConsume` đều tạo delivery tag cần được ack đúng channel khi bật manual acknowledgement.

## 11. Spring AMQP: đọc receivedExchange, receivedRoutingKey, deliveryTag, redelivered

Trong Spring Boot với dependency `spring-boot-starter-amqp`, `MessageProperties` của một message **đã nhận** cung cấp các trường tương ứng:

~~~java
var p = message.getMessageProperties();

String exchange = p.getReceivedExchange();
String routingKey = p.getReceivedRoutingKey();
long deliveryTag = p.getDeliveryTag();
boolean redelivered = p.isRedelivered();
~~~

Chữ **`received`** trong `getReceivedExchange()` và `getReceivedRoutingKey()` nhấn mạnh đây là metadata khi **nhận** delivery. Không nhầm chúng với routing arguments ứng dụng tự dùng khi **gửi** qua `RabbitTemplate`.

### Cấu hình Spring Boot minh họa

~~~yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: orders-dev
    username: ${RABBITMQ_USER}
    password: ${RABBITMQ_PASSWORD}
    listener:
      simple:
        prefetch: 5
        acknowledge-mode: manual
~~~

Đặt username/password qua biến môi trường hoặc secret store, không ghi thông tin xác thực thật trong repository.

### Listener dùng manual acknowledgement

~~~java
import com.rabbitmq.client.Channel;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class DeliveryMetadataListener {

    @RabbitListener(queues = "orders.delivery.demo.q")
    public void handle(Message message, Channel channel)
            throws IOException {
        var p = message.getMessageProperties();
        long tag = p.getDeliveryTag();
        String exchange = p.getReceivedExchange();
        String routingKey = p.getReceivedRoutingKey();
        boolean redelivered = p.isRedelivered();
        String body = new String(
            message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
            "exchange=%s key=%s tag=%d redelivered=%s messageId=%s%n",
            exchange, routingKey, tag, redelivered, p.getMessageId());

        try {
            // Minh họa nghiệp vụ. Production: xử lý idempotent.
            if (body.isBlank()) {
                throw new IllegalArgumentException("Empty body");
            }
            System.out.println("Processed: " + body);
        } catch (RuntimeException businessError) {
            channel.basicNack(tag, false, false);
            return;
        }

        channel.basicAck(tag, false);
    }
}
~~~

Ví dụ dùng `acknowledge-mode: manual` để ứng dụng chủ động ack. Hệ thống thực tế nên cấu hình rõ policy xử lý lỗi, DLX/DLQ, retry có giới hạn, logging và idempotency. Nếu `channel.basicAck` gặp lỗi transport, để cơ chế connection recovery và broker redelivery xử lý trạng thái không chắc chắn; không tự kết luận nghiệp vụ chưa thành công.

**Không trộn chế độ ack một cách vô ý:** với Spring AMQP `AUTO`, container thường ack sau khi listener hoàn tất thành công và xử lý exception theo cấu hình. Nếu ứng dụng **tự gọi `basicAck`** trong khi container cũng ack, có thể xảy ra **double-ack/unknown delivery tag**. Chọn manual khi bạn muốn điều khiển delivery tag; chọn auto khi muốn framework quản lý ack.

### Dùng annotation `@Header` khi cần

Spring AMQP có các hằng header mapping như `AmqpHeaders.RECEIVED_EXCHANGE`, `AmqpHeaders.RECEIVED_ROUTING_KEY`, `AmqpHeaders.DELIVERY_TAG` và `AmqpHeaders.REDELIVERED` để lấy metadata trong những chữ ký listener thích hợp. Tuy vậy, khi bài toán cần **manual ack và đọc đủ envelope**, nhận nguyên `Message` cùng `Channel` như ví dụ trên thường dễ theo dõi hơn.

## 12. Lab 1: quan sát delivery lần đầu, channel bị đóng và redelivery

Mục tiêu lab là **tự thấy `deliveryTag` thuộc channel** và `redelivered` thay đổi theo hành vi giao lại. Chỉ thực hiện trên vhost/queue thử nghiệm **không có consumer khác**.

### Bước 1 — Khai báo một queue lab

Trong chương trình Java Client kết nối đúng `orders-dev`:

~~~java
String queue = "delivery.redelivery.lab.q";
channel.queueDeclare(queue, true, false, false, null);
~~~

Queue nên **trống từ đầu** để kết quả không bị lẫn với message cũ. Có thể dùng một tên queue mới cho mỗi lượt lab nếu được phân quyền.

### Bước 2 — Publish một message

~~~java
String eventId = "evt-redelivery-1001";
var props = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
    .messageId(eventId)
    .contentType("text/plain")
    .deliveryMode(2)
    .build();

channel.confirmSelect();
channel.basicPublish(
    "", queue, props,
    "Hello delivery".getBytes(java.nio.charset.StandardCharsets.UTF_8));
channel.waitForConfirmsOrDie(5_000);
~~~

Vì gửi qua default exchange, routing key bằng tên queue. Publisher confirm chứng minh broker đã confirm publish theo cơ chế của nó; nó **không phải consumer acknowledgement**.

### Bước 3 — Nhận message nhưng chưa ack

~~~java
com.rabbitmq.client.Channel first =
    connection.createChannel();
com.rabbitmq.client.GetResponse r1 =
    first.basicGet(queue, false); // autoAck=false

if (r1 == null) {
    throw new IllegalStateException("Queue lab đang trống");
}
System.out.printf(
    "FIRST channel=%d tag=%d redelivered=%s key=%s%n",
    first.getChannelNumber(),
    r1.getEnvelope().getDeliveryTag(),
    r1.getEnvelope().isRedeliver(),
    r1.getEnvelope().getRoutingKey());

// KHÔNG gọi basicAck cho r1. Đóng channel sẽ khiến delivery
// chưa ack đủ điều kiện được broker đưa lại để giao.
first.close();
~~~

### Bước 4 — Dùng channel mới nhận lại

~~~java
try (com.rabbitmq.client.Channel second =
         connection.createChannel()) {
    com.rabbitmq.client.GetResponse r2 =
        second.basicGet(queue, false);

    if (r2 == null) {
        throw new IllegalStateException(
            "Chưa thấy redelivery; hãy kiểm tra consumer khác và đợi broker");
    }

    System.out.printf(
        "SECOND channel=%d tag=%d redelivered=%s key=%s%n",
        second.getChannelNumber(),
        r2.getEnvelope().getDeliveryTag(),
        r2.getEnvelope().isRedeliver(),
        r2.getEnvelope().getRoutingKey());

    // ACK trên đúng channel nhận lần hai.
    second.basicAck(r2.getEnvelope().getDeliveryTag(), false);
}
~~~

Các đoạn lab là **snippets đặt trong chương trình đã mở `Connection connection` và `Channel channel`**, không phải ba chương trình standalone riêng biệt. Sau khi tạo và đóng channel nhận lần đầu, broker có thể cần một khoảng ngắn để đưa message chưa ack về queue; nếu `basicGet` trả null ngay lập tức, kiểm tra trạng thái rồi thử lại có giới hạn, không tự tạo vòng polling vô hạn.

### Kỳ vọng và cách diễn giải

| Quan sát | Giải thích |
| --- | --- |
| FIRST `redelivered=false` | Message mới được giao lần đầu trong điều kiện lab |
| FIRST có `deliveryTag` | Phải dùng tag đó nếu ack trên channel FIRST |
| FIRST đóng trước ack | Broker có thể đưa message về queue để giao lại |
| SECOND `redelivered=true` | Đây là delivery được giao lại, **không nói nghiệp vụ đã chạy** |
| SECOND có tag trùng hoặc khác FIRST | Cả hai vẫn là tag **thuộc hai channel**, không phải event ID |
| SECOND ack đúng channel | Message được xác nhận; queue lab có thể trở về 0 ready |

Không cố dùng tag của FIRST để ack trên SECOND, kể cả hai con số có thể tình cờ giống nhau: thao tác chỉ được phép xác nhận **delivery mà channel SECOND thực sự đã nhận**.

## 13. Lab 2: publisher gửi trùng nhưng `redelivered=false`

Lab trước tạo **redelivery** do một delivery chưa ack. Thử kịch bản khác: publisher tạo **hai message mới có cùng `eventId`**.

~~~java
String eventId = "evt-business-1002";
for (int attempt = 1; attempt <= 2; attempt++) {
    var props = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
        .messageId("pub-attempt-" + attempt)
        .headers(java.util.Map.of("eventId", eventId))
        .deliveryMode(2)
        .build();

    channel.basicPublish(
        "", "delivery.redelivery.lab.q",
        props,
        ("eventId=" + eventId)
            .getBytes(java.nio.charset.StandardCharsets.UTF_8));
}
~~~

Consumer lần đầu đọc từng message trong queue có thể thấy **cả hai delivery đều `redelivered=false`**, vì mỗi bản publish đã được broker giao lần đầu, dù cùng sự kiện nghiệp vụ. Điều này đặc biệt thường xảy ra khi publisher **retry sau khi không nhận được publisher confirm**: broker có thể đã lưu bản đầu và nhận thêm bản thứ hai.

**Kết luận:** flag `redelivered` **không đủ làm cơ chế chống duplicate**. Consumer phải dựa trên ID sự kiện hoặc khóa nghiệp vụ ổn định, và đặt kiểm tra idempotency cùng transaction thay đổi dữ liệu khi thích hợp.

## 14. Ack và nack: bảng quyết định theo lỗi nghiệp vụ

| Trạng thái consumer | Cách xử lý phù hợp | Ghi chú |
| --- | --- | --- |
| Xử lý thành công, transaction đã commit | `basicAck(tag,false)` | Chỉ ack trên channel nhận message |
| Lỗi tạm thời, có chính sách retry rõ | Retry có backoff hoặc `nack`/DLX theo thiết kế | Tránh requeue nóng vô hạn |
| Lỗi dữ liệu vĩnh viễn | `basicNack(tag,false,false)` hoặc `basicReject(tag,false)` | Cần DLX/DLQ để cách ly nếu không muốn mất message |
| Database đã commit nhưng kết nối RabbitMQ mất trước ack | Không thể kết luận delivery đã ack | Broker có thể redeliver; idempotency bắt buộc |
| Trạng thái xử lý chưa chắc chắn | Không ack giả định thành công | Xây dựng log, transaction và cơ chế phục hồi |
| Worker shutdown có delivery chưa ack | Để broker xử lý khi channel/connection kết thúc | Redelivery có thể xảy ra |

### Vì sao không cứ `nack(requeue=true)` mãi?

Một message lỗi vĩnh viễn có thể quay lại queue, chiếm prefetch, ngốn CPU và tạo **requeue/redelivery loop**. Nếu nhiều consumer cùng đọc, vòng lặp có thể chuyển message qua lại và làm giảm throughput của cả hệ thống. Dùng retry có giới hạn, delay/backoff phù hợp, hoặc DLX/DLQ để cách ly poison message.

**Đặc biệt với quorum queue**, RabbitMQ có cơ chế đếm delivery và delivery limit theo chính sách/phiên bản. Cần kiểm tra ngữ nghĩa thực tế của queue và cách DLX hoạt động, chứ không dùng riêng `redelivered` để phỏng đoán số lần đã thử.

## 15. Logging và truy vết delivery đúng cách

Một log message có cấu trúc nên phân biệt metadata delivery, ID nghiệp vụ và kết quả xử lý:

~~~json
{
  "service": "notification-service",
  "consumerQueue": "orders.notification.q",
  "consumerTag": "consumer-1",
  "exchange": "orders.events",
  "routingKey": "order.created",
  "deliveryTag": 18,
  "redelivered": true,
  "eventId": "evt-1001",
  "messageId": "msg-6781",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "processingResult": "DUPLICATE_SKIPPED",
  "ackResult": "ACK_REQUESTED"
}
~~~

Đây là **JSON log minh họa của ứng dụng**, không phải format mà RabbitMQ tự sinh. `ackResult=ACK_REQUESTED` chỉ biểu diễn code đã yêu cầu ack; không tự chứng minh broker đã nhận ack khi connection bị gián đoạn.

### Tối thiểu cần log gì?

| Nhóm | Các trường hữu ích |
| --- | --- |
| **Đường đến** | Vhost, queue consumer, received exchange, received routing key |
| **Delivery** | Channel/consumer ID khi có thể, deliveryTag, redelivered |
| **Nghiệp vụ** | eventId, messageId, loại sự kiện, schemaVersion, aggregateId |
| **Truy vết** | traceId/spanId/traceparent theo quy ước bảo mật |
| **Kết quả** | Thời gian xử lý, số retry do ứng dụng quản lý, ack/nack/reject, lỗi |

**Đừng dùng `deliveryTag`, `eventId` hoặc `messageId` làm nhãn cho từng chuỗi thời gian Prometheus**: độ phân biệt quá cao gây bùng nổ cardinality. Giữ các ID trong log/traces, còn metric tổng hợp theo service, queue, loại lỗi hoặc `redelivered`.

### Khi một queue nhận nhiều exchange

Log `exchange` và `routingKey` giúp điều tra vì sao một consumer nhận message không mong muốn. Tuy nhiên không nên tin metadata định tuyến để bỏ qua kiểm tra schema hoặc quyền của publisher. Broker xác minh quyền thao tác theo vhost/user, còn consumer vẫn cần kiểm tra dữ liệu nghiệp vụ và giới hạn kích thước nội dung.

## 16. Các lỗi thường gặp khi đọc delivery metadata

| Triệu chứng | Nhầm lẫn thường gặp | Cách xử lý |
| --- | --- | --- |
| `exchange=""` | Tưởng thiếu metadata | Kiểm tra publisher có dùng default exchange không |
| `routingKey` khác tên queue | Tưởng message route sai | So sánh binding và loại exchange |
| Hai consumer đều có `deliveryTag=1` | Tưởng là cùng một delivery | Tag chỉ có ý nghĩa trong channel của từng consumer |
| `PRECONDITION_FAILED: unknown delivery tag` | Ack sai channel, ack trùng hoặc dùng tag không còn hợp lệ | Kiểm tra lifecycle channel, auto/manual ack và `multiple` |
| `redelivered=true` | Tưởng đã xử lý nghiệp vụ thành công lần trước | Kiểm tra transaction/idempotency và log eventId |
| Duplicate `eventId` nhưng `redelivered=false` | Tưởng broker không thể có duplicate | Kiểm tra publisher retry/republish và outbox |
| DLQ nhận message nhưng `exchange` khác đường ban đầu | Tưởng bị đổi nội dung ngẫu nhiên | Xem topology DLX/retry và headers lịch sử phù hợp |
| Consumer ack nhưng DB không cập nhật | Ack quá sớm hoặc exception bị nuốt | Ack sau commit, theo dõi lỗi và transaction |
| `messages_ready=0` nhưng không thấy xử lý | Delivery có thể đang `unacknowledged`, hoặc đã được ack | Kiểm tra cả ready/unacked, consumer count và log |
| Requeue liên tục, CPU tăng | Dùng `basicNack(..., true)` không giới hạn | Backoff, retry budget, DLQ và cảnh báo |

Nếu dùng Spring AMQP, kiểm tra cấu hình `acknowledge-mode`, listener container concurrency, error handler và việc framework có tự ack/reject hay không. Nếu dùng Java Client, theo dõi channel, connection recovery và vị trí phát ack.

## 17. Pre-fetch, nhiều thread và an toàn ack

**Prefetch** giới hạn số message **chưa được consumer ack** mà broker có thể giao thêm, hỗ trợ kiểm soát tải. Ví dụ `basicQos(5)` hay Spring `prefetch: 5` cho phép một consumer xử lý một số delivery đồng thời/tích lũy unacked theo cấu hình.

~~~mermaid
flowchart LR
    Q[("Queue: 100 ready")] -->|"prefetch=5"| C["Consumer A<br/>up to 5 unacked"]
    Q -->|"prefetch=5"| D["Consumer B<br/>up to 5 unacked"]
    C -.->|"basic.ack"| B["RabbitMQ broker"]
    D -.->|"basic.ack"| B
~~~

Sơ đồ mô tả giới hạn logic; `ack` là tín hiệu consumer gửi về broker, **không phải** message quay lại queue.

Với xử lý đa luồng:

1. Đừng mang một `deliveryTag` từ channel A sang channel B rồi ack.
2. Không ack trước khi transaction nghiệp vụ của message tương ứng hoàn thành.
3. Không dùng `multiple=true` để ack một dải tag nếu những message có tag thấp hơn chưa xử lý xong.
4. Tránh thao tác đồng thời trên cùng `Channel` Java Client thiếu cơ chế phối hợp; đặc biệt với multi-ack, callback và connection recovery.
5. Nếu phải tăng concurrency, cân nhắc thêm consumer/channel hợp lệ, giới hạn prefetch và quan sát `messages_unacknowledged`, latency, throughput.

**Delivery envelope mô tả delivery, không kiểm soát tải.** Prefetch, giới hạn queue, quorum/cluster và chính sách lưu trữ là các cấu hình khác nhưng cần dùng cùng nhau.

## 18. Bảo mật và độ tin cậy trong vận hành

Khi ghi log delivery:

- **Không log nguyên payload** nếu message có token, mật khẩu, PII hoặc thông tin thanh toán nhạy cảm; mask/redact theo quy định.
- Cần quyền **read** trên queue để consume; user/vhost phải được cấp phép đúng. Trao ít quyền hơn cho ứng dụng chỉ consume, tách quyền `configure` khi quy trình triển khai cho phép.
- Bật **TLS** khi truyền qua mạng cần mã hóa; giữ credentials trong secret manager hoặc biến môi trường được bảo vệ.
- Theo dõi **queue backlog, unacknowledged, redelivery rate, consumer count**, thời gian xử lý và DLQ.
- Với classic/quorum queue, chọn kiểu queue, durable/persistent và replication phù hợp. **Redelivery xảy ra ở cấp giao message**, không được giải quyết chỉ bằng việc đổi từ classic sang quorum.
- Kiểm tra memory/disk alarms, flow control và khả năng reconnect khi sự cố; các cơ chế này ảnh hưởng đến luồng delivery nhưng không biến `deliveryTag` thành ID ổn định.

**Không nên dựa vào riêng flag `redelivered` để tự bỏ qua message**. Nếu consumer đã commit trước khi ack, có thể an toàn để đánh dấu duplicate sau khi kiểm tra ID trong database; nếu consumer chưa từng xử lý, bỏ qua có thể làm mất nghiệp vụ.

## 19. Câu hỏi và bài tập tự đánh giá

1. **Delivery envelope** là gì, và khác `BasicProperties`/body như thế nào?
2. Với publisher gửi qua default exchange, vì sao `exchange=""` có thể là giá trị hợp lệ ở consumer?
3. Trong topic exchange, `routingKey="order.created"` có bắt buộc queue tên `order.created` không?
4. Vì sao `deliveryTag=7` trên channel A không thể dùng để ack delivery trên channel B?
5. `basicAck(tag,true)` nguy hiểm như thế nào nếu nhiều tác vụ trên channel kết thúc không cùng thứ tự?
6. `redelivered=true` cho biết gì? Nó có chứng minh transaction database đã commit không?
7. Có thể xuất hiện hai message cùng `eventId` nhưng đều `redelivered=false` không? Hãy mô tả tình huống publisher confirm timeout.
8. Sau khi consumer mất connection trước ack, broker có thể làm gì với message và tag ở lần giao sau?
9. Khi dùng DLX hoặc republish sang retry exchange, vì sao chỉ xem `exchange` và `routingKey` của delivery mới không đủ biết toàn bộ lịch sử?
10. Hãy xây dựng log structured gồm queue, exchange, routingKey, deliveryTag, redelivered, eventId, traceId và processingResult. Phần nào nên đưa vào metrics, phần nào nên giữ trong logs?
11. Trong Spring `acknowledge-mode=AUTO`, vì sao không nên tự ack thủ công mà chưa đổi chế độ?
12. Nếu consumer gặp lỗi dữ liệu không thể sửa, `nack(requeue=true)` mãi gây vấn đề gì? Đề xuất retry budget và DLQ.

## 20. Tài liệu tham khảo

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, acknowledgements và redelivery.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): consumer tags, delivery, QoS và callback.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): queue lifecycle và nhận message.
- [RabbitMQ — Negative Acknowledgements](https://www.rabbitmq.com/docs/nack): `basic.nack`, requeue và multiple.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering và metadata.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): quorum queues và delivery limit.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): `Delivery`, `Envelope`, `GetResponse`, `Channel`.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): `MessageProperties`, `@RabbitListener`, listener acknowledgement và prefetch.

### Ghi nhớ

**Delivery envelope mô tả một lần broker giao message đến consumer**: `exchange` và `routingKey` giúp đọc ngữ cảnh định tuyến; `deliveryTag` dùng để **ack/nack trên đúng consuming channel**; `redelivered` cho biết có dấu hiệu giao lại, **không phải số lần retry và không chứng minh nghiệp vụ đã thành công trước đó**. Muốn truy vết xuyên publisher, exchange, queue, retry và consumer, cần kết hợp `eventId`/`messageId`, trace metadata và log có cấu trúc. Muốn vận hành tin cậy, cần manual/auto ack đúng cách, publisher confirms, retry/DLQ có giới hạn, idempotency, lựa chọn queue phù hợp, kiểm soát tải, bảo mật và giám sát broker.
