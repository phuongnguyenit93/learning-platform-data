# Đăng ký consumer, consumer tag và hủy đăng ký trong RabbitMQ

## 1. Bối cảnh và mục tiêu bài học

Một queue RabbitMQ có thể chứa hàng nghìn message dù chưa có ứng dụng nào đang chạy để đọc. Khi Billing Service khởi động, nó cần **đăng ký một consumer** trên queue `billing.orders`. Sau khi đăng ký thành công, broker bắt đầu đẩy các delivery đến callback của ứng dụng. Khi service cần dừng nhận nhiệm vụ mới để bảo trì hoặc triển khai phiên bản khác, nó phải biết **consumer tag** của subscription hiện tại để yêu cầu **hủy đăng ký consumer**.

Đây là một phần cốt lõi của chương **Nhận thông điệp** trong module RabbitMQ, liên quan trực tiếp đến exchange, queue, binding, routing và mô hình xử lý bất đồng bộ trong Java/Spring AMQP. Đăng ký/hủy đăng ký đúng còn giúp kiểm soát **consumer acknowledgement, retry, dead-letter, quorum queue, prefetch, giới hạn tải, phân quyền và graceful shutdown**.

Sau bài học, bạn sẽ:

1. Phân biệt queue, consumer subscription, consumer tag, delivery tag và channel.
2. Sử dụng `basic.consume` / `Channel.basicConsume(...)` để đăng ký nhận message theo mô hình push.
3. Lấy consumer tag do broker sinh hoặc cấp tag có chủ đích từ client, và sử dụng nó đúng phạm vi.
4. Gọi `basic.cancel` / `Channel.basicCancel(tag)` để ngừng nhận delivery mới.
5. Giải thích vì sao **hủy consumer không đồng nghĩa ACK/NACK message đã nhận**, không tự xóa queue và không bảo đảm handler đã hoàn tất.
6. Phân biệt hủy theo yêu cầu client, hủy bất ngờ từ broker, đóng channel/connection và phục hồi connection.
7. Quản lý listener với `@RabbitListener`, `RabbitListenerEndpointRegistry` và `ConsumerTagStrategy` trong Spring AMQP.
8. Thiết kế, giám sát và thử nghiệm vòng đời consumer an toàn trong môi trường lab.

> **Nguyên tắc nền:** Consumer là một **subscription có vòng đời** trên queue. **Consumer tag định danh subscription**, còn **delivery tag định danh từng lần giao message để ACK/NACK**. Hai tag không được dùng thay nhau.

## 2. Consumer trong RabbitMQ thực sự là gì?

Trong AMQP 0-9-1, **consumer** không nhất thiết là một process độc lập. Một ứng dụng có thể mở một connection, tạo nhiều channel, rồi đăng ký một hoặc nhiều consumer trên các queue. Một consumer là **đăng ký nhận delivery lâu dài**; broker gửi message đến callback khi có dữ liệu.

~~~mermaid
flowchart LR
    P["Publisher"] -->|"publish(exchange, routingKey)"| X["Exchange"]
    X -->|"binding"| Q["Queue: billing.orders"]
    Q -->|"basic.deliver"| CA["Consumer A<br/>tag=amq.ctag-A"]
    Q -->|"basic.deliver"| CB["Consumer B<br/>tag=amq.ctag-B"]
    CA -.->|"basic.ack/basic.nack qua channel"| Q
    CB -.->|"basic.ack/basic.nack qua channel"| Q
~~~

Sơ đồ thể hiện **hai consumer cùng một queue**. RabbitMQ phân phối các delivery giữa các consumer theo khả năng nhận, prefetch và cơ chế scheduling; **mỗi message không mặc nhiên được broadcast cho cả hai**.

Một sự kiện `order.created` có thể được phát cho Billing và Audit độc lập nếu mỗi service sở hữu **queue riêng** và có binding phù hợp. Nhưng hai instance Billing cùng đọc `billing.orders` thường **chia nhau việc**, không tự nhận mỗi instance một bản sao.

### 2.1. Push API khác polling

| Cách nhận | Java Client | Đặc điểm |
| --- | --- | --- |
| **Subscription (push)** | `channel.basicConsume(...)` | Đăng ký một lần; broker đẩy nhiều delivery; trả về consumer tag |
| **Polling (pull)** | `channel.basicGet(...)` | Mỗi lời gọi hỏi broker lấy tối đa một message; không tạo consumer subscription có tag |
| **Spring listener container** | `@RabbitListener` / container | Framework quản lý subscription, channel, thread, ack và recovery |

Với ứng dụng xử lý liên tục, **push consumer** thường hiệu quả hơn polling vì tránh round trip lặp lại khi queue rỗng và hỗ trợ prefetch/backpressure.

`basicGet` không trả consumer tag và không có thao tác “basicCancel cho một lần basicGet”. Nếu code đang polling, việc dừng vòng polling không phải một `basic.cancel` AMQP.

## 3. Consumer lifecycle: từ đăng ký đến hủy

Một subscription có các giai đoạn:

~~~mermaid
sequenceDiagram
    participant A as Java/Spring application
    participant B as RabbitMQ broker
    participant Q as Queue
    A->>B: Mở connection và channel
    A->>B: basic.consume(queue, autoAck, consumerTag?)
    B-->>A: basic.consume-ok(consumerTag)
    Note over A,B: Consumer đã đăng ký
    Q-->>A: basic.deliver(tag, deliveryTag, body)
    A->>B: basic.ack(deliveryTag)
    A->>B: basic.cancel(consumerTag)
    B-->>A: basic.cancel-ok(consumerTag)
    Note over A,B: Không gửi delivery mới cho consumer này<br/>sau khi cancel có hiệu lực
    A->>B: Đóng channel/connection khi đã dọn in-flight
~~~

Thứ tự gợi ý cho một service:

1. Khai báo hoặc xác minh queue/binding phù hợp trước khi đăng ký.
2. Tạo channel với acknowledgement mode và prefetch phù hợp.
3. Gọi `basicConsume`, lưu consumer tag được trả về.
4. Nhận các delivery; xử lý và ACK/NACK theo chính sách.
5. Khi cần shutdown, **ngừng nhận công việc mới** bằng `basicCancel(tag)` hoặc dừng listener container.
6. Cho các handler đang chạy cơ hội hoàn tất, ACK/NACK rồi đóng channel/connection.
7. Nếu shutdown timeout hoặc connection mất, chuẩn bị cho **redelivery** và bảo vệ bằng idempotency.

Consumer có thể được đăng ký lại sau cancel; khi đó đó là **subscription mới**, với tag có thể khác tag trước. Đừng coi tag là định danh bất biến của một business service.

## 4. Năm loại định danh rất dễ bị nhầm

| Định danh | Ví dụ | Phạm vi và mục đích |
| --- | --- | --- |
| **Queue name** | `billing.orders` | Tài nguyên broker mà ứng dụng đọc; có thể sống lâu hơn consumer |
| **Consumer tag** | `amq.ctag-...` | Định danh **một consumer subscription**; dùng trong `basicCancel` và quan sát |
| **Delivery tag** | `17` | Số thứ tự delivery trên **channel nhận**; dùng cho `basicAck`, `basicNack`, `basicReject` |
| **Message ID** | `evt-2026-017` | Property do publisher đặt để trace/dedupe; không do consumer registration cấp |
| **Correlation ID** | `req-42` | Ghép request/reply hay liên kết luồng nghiệp vụ; không dùng để cancel |

Ví dụ:

~~~text
Queue:          billing.orders
Consumer tag:   billing-instance-1-6ea2
Delivery tag:   17
Message ID:     evt-2026-017
Correlation ID: req-42
~~~

Câu lệnh hủy consumer là:

~~~java
channel.basicCancel(consumerTag);
~~~

Câu lệnh ACK delivery là:

~~~java
channel.basicAck(deliveryTag, false);
~~~

**Không truyền consumer tag vào `basicAck`; không truyền delivery tag vào `basicCancel`.** Dù nhiều thư viện đều gọi chung các giá trị đó là “tag”, chúng có **kiểu dữ liệu và ngữ nghĩa khác nhau**.

### 4.1. Consumer tag là định danh subscription, không phải định danh queue

Một queue có thể có **nhiều consumer tags** vì nhiều instance cùng consume. Một ứng dụng có thể có nhiều consumer tags nếu listener concurrency lớn hơn 1. Sau restart, số tag hoặc giá trị tag có thể đổi dù queue name vẫn là `billing.orders`.

Tag thường chỉ có ý nghĩa để quản lý consumer trong lifecycle hiện tại, không nên lưu như một khóa nghiệp vụ dài hạn hoặc dùng làm idempotency key.

## 5. Đăng ký consumer bằng `basic.consume`

AMQP 0-9-1 có phương thức `basic.consume` để đăng ký một consumer trên queue. Trong RabbitMQ Java Client, API thuận tiện là:

~~~java
String consumerTag = channel.basicConsume(
    "billing.orders",  // Tên queue đã tồn tại
    false,             // autoAck = false: dùng manual ACK
    deliverCallback,
    cancelCallback
);
~~~

Khi đăng ký thành công, broker phản hồi `basic.consume-ok` và cung cấp consumer tag. Java Client trả về `String` đó từ `basicConsume`.

### 5.1. Những tham số quan trọng

| Tham số/thuộc tính | Mục đích | Điều cần tránh |
| --- | --- | --- |
| Queue name | Chỉ định nơi nhận message | Nhầm với routing key của publisher |
| `autoAck` | `true`: broker coi message được nhận ngay khi giao; `false`: cần ACK/NACK | Bật auto-ack cho nghiệp vụ có tác động quan trọng |
| Consumer tag tùy chọn | Client yêu cầu tag hoặc để broker sinh | Tự dùng tag trùng khi nhiều consumer/recovery |
| `exclusive` của consumer (tùy overload) | Yêu cầu chỉ một consumer trên queue được hỗ trợ | Nhầm với `exclusive` của queue |
| Delivery callback | Xử lý message broker đẩy đến | Chặn callback quá lâu hoặc ACK sai channel |
| Cancel callback | Nhận thông báo consumer bị broker hủy bất ngờ | Cho rằng callback này luôn chạy khi client tự basicCancel |

Với queue **không tồn tại**, yêu cầu consume thường dẫn đến lỗi channel, ví dụ `404 NOT_FOUND`; không phải broker tự tạo queue chỉ vì `basicConsume`.

### 5.2. Một consumer có thể nhận nhiều message

`basicConsume` **không phải** lời gọi “lấy một message”. Sau khi đăng ký, callback có thể chạy cho **nhiều delivery liên tiếp** cho đến khi subscription bị hủy hoặc channel/connection bị đóng, hay broker hủy subscription vì lý do khác.

Trong ứng dụng thực tế, mở/đóng một consumer cho **mỗi** message làm tăng round trip, trạng thái subscription và rủi ro race. Thường đăng ký ở startup và duy trì đến shutdown.

## 6. Consumer tag do broker sinh và do client chỉ định

### 6.1. Để broker tự sinh

Overload `basicConsume` không có tham số consumer tag sẽ để Java Client/broker sử dụng một tag được sinh tự động theo cơ chế hỗ trợ:

~~~java
String tag = channel.basicConsume(
    "billing.orders",
    false,
    (consumerTag, delivery) -> {
        // Xử lý và ACK ở đây.
    },
    consumerTag -> {
        System.err.println("Unexpected cancel: " + consumerTag);
    }
);
System.out.println("Registered tag = " + tag);
~~~

RabbitMQ thường dùng dạng như `amq.ctag-...`. **Không dự đoán hoặc tự dựng lại chuỗi tag**; luôn dùng **giá trị trả về** của lần đăng ký.

Theo RabbitMQ Java Client, dùng overload không truyền tag hoặc truyền chuỗi rỗng cho consumer tag là cách để broker tự tạo một tag duy nhất ở phạm vi node.

### 6.2. Tự cấp tag có ý nghĩa quan sát

Có thể yêu cầu một tag riêng khi cần log/monitoring dễ đọc:

~~~java
String desiredTag =
    "billing-worker-" + java.util.UUID.randomUUID();

String actualTag = channel.basicConsume(
    "billing.orders",
    false,
    desiredTag,
    deliverCallback,
    cancelCallback
);
~~~

Đây là overload Java Client nhận **consumer tag do ứng dụng chọn**. Nên dùng `actualTag` trả về để thao tác, kể cả khi bạn đã cung cấp tag mong muốn.

**Khuyến nghị:** Tạo tag duy nhất cho các subscription đang hoạt động, kể cả khi app chạy nhiều instance/channel. RabbitMQ Java Client cảnh báo việc tái sử dụng tag trên cùng connection có thể làm monitoring khó hiểu và ảnh hưởng automatic recovery.

### 6.3. Phạm vi tính duy nhất

Trong AMQP 0-9-1, consumer tag nhận diện consumer trên **channel**, và client/broker phải giữ tính duy nhất cần thiết trong phạm vi đang sử dụng. Trong thực tế, **nên tạo tag đủ duy nhất trên toàn ứng dụng/connection** để không vô tình dùng hai consumer cùng tên.

Tag có thể lặp ở hai connection khác nhau mà không phải cùng một subscription; do đó đừng quản lý/hủy consumer của connection B bằng cách lưu string tag lấy từ connection A rồi dùng một channel khác.

### 6.4. Không chứa dữ liệu nhạy cảm

Dù tiện cho quan sát, consumer tag không nên nhúng token, email người dùng, dữ liệu khách hàng hoặc secret. Có thể dùng tiền tố service/queue và một ID ngắn ngẫu nhiên. Hãy kết hợp connection name, vhost, queue và consumer tag trong log nếu cần xác định subscriber chính xác.

## 7. Hủy consumer bằng `basic.cancel`

Khi service muốn **ngừng nhận delivery mới**, nó gửi `basic.cancel` với consumer tag đã đăng ký:

~~~java
channel.basicCancel(consumerTag);
~~~

Broker phản hồi `basic.cancel-ok`. Khi hủy có hiệu lực, broker không tiếp tục gửi những delivery mới cho subscription đó; tuy vậy, delivery đã được gửi trước thời điểm xử lý cancel có thể **đang in flight**.

### 7.1. Hủy consumer không làm những gì?

| Việc người vận hành kỳ vọng | `basicCancel` có làm không? |
| --- | --- |
| Ngừng subscription được chỉ định | **Có** |
| Ngừng mọi consumer khác cùng queue | **Không** |
| Xóa queue bình thường | **Không**, trừ khi điều kiện auto-delete của queue áp dụng |
| ACK các delivery đã nhận | **Không** |
| NACK/requeue tự động tất cả in-flight | **Không** |
| Xóa backlog còn trong queue | **Không** |
| Đóng toàn bộ channel | **Không** |
| Đóng connection | **Không** |
| Đổi exchange/binding/routing key | **Không** |

Đặc biệt, **hủy consumer không tự requeue message đang unacknowledged**. Để buộc broker đưa các unacked deliveries trở lại trạng thái có thể phân phối, việc đóng **channel/connection** liên quan có thể dẫn tới requeue, nhưng cách này phải được cân nhắc vì có thể gây redelivery/trùng nghiệp vụ.

### 7.2. Có thể tồn tại delivery đã được gửi

~~~mermaid
sequenceDiagram
    participant A as Application
    participant B as RabbitMQ
    A->>B: basic.consume(queue, autoAck=false)
    B-->>A: basic.consume-ok(tag=T)
    B-->>A: basic.deliver(deliveryTag=21)
    A->>B: basic.cancel(consumerTag=T)
    B-->>A: basic.cancel-ok(T)
    Note over A: Handler của deliveryTag 21<br/>có thể vẫn đang chạy
    A->>B: basic.ack(deliveryTag=21)
    Note over A,B: Queue còn đó; consumer T đã hủy
~~~

Trong khoảng giữa yêu cầu cancel và `cancel-ok`, client còn có thể nhận các delivery đang trên đường truyền. Điều quan trọng là: **không tự cho rằng đã hết in-flight khi chỉ thấy cancel-ok**. Phải chờ handler hoàn tất và xác nhận ACK/NACK theo đúng trạng thái thật.

### 7.3. Một channel có nhiều consumer

Nếu trên cùng channel đăng ký consumer `A` và `B`, thì:

~~~java
channel.basicCancel(tagA);
~~~

chỉ hủy **consumer A**; consumer B không bị hủy theo yêu cầu đó và vẫn có thể tiếp tục nhận message. Nhưng **đóng channel** làm toàn bộ consumer trên channel bị dừng, đồng thời ảnh hưởng các unacked delivery thuộc channel.

## 8. Hủy do client khác hủy do broker

Có hai tình huống chính, không nên xử lý như một sự kiện:

### 8.1. Client chủ động hủy

Ứng dụng gọi `basicCancel(tag)`, broker phản hồi `basic.cancel-ok`. Đây là luồng shutdown hoặc thay đổi subscription **có chủ đích**. Không nên coi nó là sự cố rồi tự đăng ký lại consumer ngay, nếu mục tiêu của người vận hành là dừng.

### 8.2. Broker chủ động hủy bất ngờ

RabbitMQ có extension **consumer cancellation notifications**. Khi queue bị xóa, trở nên không sẵn sàng hoặc một sự kiện liên quan xảy ra, broker có thể gửi `basic.cancel` **bất đồng bộ từ phía broker**. RabbitMQ Java Client hỗ trợ capability `consumer_cancel_notify` theo cơ chế mặc định của client được hỗ trợ.

Ứng dụng nhận sự kiện này qua `CancelCallback` hoặc `DefaultConsumer.handleCancel(...)`:

~~~java
String tag = channel.basicConsume(
    "billing.orders",
    false,
    (consumerTag, delivery) -> {
        // Business handler.
    },
    consumerTag -> {
        // Thường là broker chủ động hủy subscription.
        System.err.println(
            "Broker cancelled consumer: " + consumerTag);
        // Ghi log/cảnh báo; kiểm tra queue, channel và recovery.
    }
);
~~~

**Không mặc định gọi `basicConsume` lại vô hạn trong cancel callback**. Nếu queue đã bị quản trị viên xóa có chủ đích, thao tác tự tạo lại có thể làm chống lại quy trình quản trị hoặc tạo vòng lỗi. Cần phân loại nguyên nhân, quyền và topology trước khi resubscribe.

### 8.3. Callback `DefaultConsumer` thể hiện rõ hai trường hợp

RabbitMQ Java Client có đối tượng `DefaultConsumer` cho phép override:

| Callback | Khi nào được gọi |
| --- | --- |
| `handleConsumeOk(tag)` | Broker xác nhận đã đăng ký consumer |
| `handleDelivery(tag, envelope, properties, body)` | Có delivery mới |
| `handleCancelOk(tag)` | Xác nhận cancel do client yêu cầu |
| `handleCancel(tag)` | Broker hủy consumer bất ngờ |
| `handleShutdownSignal(tag, signal)` | Channel/connection của consumer đóng hoặc bị lỗi |

Đóng connection/channel do socket lỗi **không giống** broker chủ động gửi `basic.cancel` khi queue bị xóa. Hãy xử lý shutdown/recovery riêng; đừng chỉ đăng ký `CancelCallback` và nghĩ đã bắt tất cả trường hợp mất consumer.

## 9. Consumer tag không phải delivery tag: quy tắc ACK

Trong callback Java Client, một delivery có:

~~~java
String consumerTag = receivedConsumerTag;
long deliveryTag = delivery.getEnvelope().getDeliveryTag();
String exchange = delivery.getEnvelope().getExchange();
String routingKey = delivery.getEnvelope().getRoutingKey();
boolean redelivered = delivery.getEnvelope().isRedeliver();
~~~

`consumerTag` định danh **subscription đã nhận**; `deliveryTag` định danh **lần giao cụ thể trên channel**.

ACK đúng cách:

~~~java
channel.basicAck(deliveryTag, false);
~~~

NACK nếu xử lý thất bại:

~~~java
channel.basicNack(deliveryTag, false, false);
~~~

`basicNack(..., requeue=false)` có thể làm message dead-letter nếu queue có DLX được cấu hình, hoặc bị loại bỏ nếu không có DLX; không mặc định mọi lỗi đều được retry.

### 9.1. Delivery tags có phạm vi channel

Không dùng `deliveryTag=21` lấy từ Channel A để ACK trên Channel B. Broker có thể xem đó là tag không hợp lệ và đóng channel. Khi connection recovery tạo channel mới, delivery tags có thể được đánh lại; không lưu delivery tag dài hạn trong database để ACK sau restart.

RabbitMQ Java Client có hỗ trợ xử lý delivery tags trong automatic recovery, nhưng ứng dụng vẫn nên ACK trên đúng channel nhận delivery và không giả định tag toàn cục.

### 9.2. Hủy subscription khi còn unacked

Nếu `basicCancel` xảy ra khi có 10 message đang unacked:

- Broker ngừng cấp delivery mới cho **consumer đó** sau khi cancel có hiệu lực.
- Mười delivery đã được giao vẫn thuộc trạng thái **unacknowledged** của channel.
- Ứng dụng có thể hoàn tất xử lý và ACK/NACK chúng khi channel vẫn còn hoạt động.
- Nếu channel/connection đóng trước ACK, broker có thể phân phối lại message cho consumer khác hoặc sau recovery.

Đây là lý do shutdown cần **drain in-flight**, không chỉ gọi `basicCancel` rồi đóng channel ngay lập tức.

## 10. Java Client: chương trình lab đăng ký, nhận, ACK và hủy

Ví dụ dưới đây minh họa một vòng đời hoàn chỉnh trên **queue tạm do broker sinh tên**. Queue là `exclusive=true` nhưng `autoDelete=false` để ta thấy rõ: **cancel consumer không tự xóa queue**; queue chỉ bị xóa khi declaring connection kết thúc.

Yêu cầu:

- RabbitMQ chạy ở `localhost:5672`.
- Dependency `com.rabbitmq:amqp-client` có phiên bản tương thích với broker.
- Biến môi trường `RABBITMQ_USER` và `RABBITMQ_PASSWORD` đã khai báo.
- Java 11 trở lên.

### 10.1. Mã thực hành

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ConsumerLifecycleLab {
    public static void main(String[] args) throws Exception {
        String user = System.getenv("RABBITMQ_USER");
        String password = System.getenv("RABBITMQ_PASSWORD");
        if (user == null || password == null) {
            throw new IllegalStateException(
                "Set RABBITMQ_USER and RABBITMQ_PASSWORD");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(user);
        factory.setPassword(password);

        try (Connection connection =
                 factory.newConnection("consumer-lifecycle-lab");
             Channel channel = connection.createChannel()) {

            // Broker chon ten queue, exclusive giup queue tu
            // mat khi connection dong. Khong dung autoDelete
            // de minh hoa basicCancel KHONG xoa queue.
            AMQP.Queue.DeclareOk declared =
                channel.queueDeclare("", false, true, false, null);
            String queueName = declared.getQueue();

            System.out.println("Queue name = " + queueName);

            channel.basicQos(2);  // Toi da 2 delivery unacked.
            CountDownLatch processed = new CountDownLatch(1);

            String consumerTag = channel.basicConsume(
                queueName,
                false,              // Manual ACK.
                (tag, delivery) -> {
                    long deliveryTag =
                        delivery.getEnvelope().getDeliveryTag();
                    String body = new String(
                        delivery.getBody(),
                        StandardCharsets.UTF_8
                    );

                    try {
                        System.out.println(
                            "DELIVERY consumerTag=" + tag
                            + " deliveryTag=" + deliveryTag
                            + " body=" + body);

                        // Xu ly nghiep vu truoc khi ACK.
                        channel.basicAck(deliveryTag, false);
                    } catch (Exception failure) {
                        channel.basicNack(
                            deliveryTag, false, false);
                        System.err.println(
                            "Failed to process: " + failure);
                    } finally {
                        processed.countDown();
                    }
                },
                tag -> System.err.println(
                    "Unexpected broker cancel: " + tag)
            );

            System.out.println("Consumer tag = " + consumerTag);

            channel.confirmSelect();
            channel.basicPublish(
                "", queueName, null,
                "before-cancel".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);

            boolean complete = processed.await(10, TimeUnit.SECONDS);
            if (!complete) {
                channel.basicCancel(consumerTag);
                throw new IllegalStateException(
                    "No delivery observed in lab");
            }

            // Consumer da xu ly/ACK message dau tien,
            // bay gio huy subscription.
            channel.basicCancel(consumerTag);
            System.out.println(
                "Consumer cancelled: " + consumerTag);

            // Queue van ton tai vi autoDelete=false.
            channel.basicPublish(
                "", queueName, null,
                "after-cancel".getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);

            long ready =
                channel.queueDeclarePassive(queueName)
                    .getMessageCount();

            System.out.println("Ready after cancel = " + ready);
            // Du kien ready=1, vi khong con consumer.
        }
        // Closing connection removes the exclusive queue.
    }
}
~~~

### 10.2. Kết quả dự kiến

~~~text
Queue name = amq.gen-...
Consumer tag = amq.ctag-...
DELIVERY consumerTag=amq.ctag-... deliveryTag=1 body=before-cancel
Consumer cancelled: amq.ctag-...
Ready after cancel = 1
~~~

**Quan sát bốn sự khác nhau:**

1. `queueName` đến từ `DeclareOk.getQueue()`, còn `consumerTag` đến từ `basicConsume(...)`: **hai tên khác nhau**.
2. Callback nhận delivery có cả consumer tag và delivery tag số nguyên.
3. Sau `basicCancel(consumerTag)`, subscription đã kết thúc nhưng queue vẫn tồn tại **trong connection này** vì `autoDelete=false`.
4. Message `after-cancel` không có consumer để nhận nên nằm ở trạng thái Ready. Khi connection kết thúc, queue exclusive bị xóa.

Nếu người học chạy trên phiên bản broker hoặc môi trường lab có chính sách khác, cần kiểm tra topology/permissions. Mã dùng queue broker-named để tránh tác động queue production và không tự xoá queue đang dùng chung.

### 10.3. Giới hạn của ví dụ

Đây là một smoke test **chỉ một message đang xử lý**, dùng latch xác định handler đã chạy xong trước khi cancel. Nó **không phải** mẫu graceful shutdown hoàn chỉnh cho hàng nghìn handler chạy song song.

Khi exception nghiệp vụ xảy ra, `basicNack(requeue=false)` ở ví dụ có thể loại bỏ message nếu queue không có DLX. Trong ứng dụng thật, hãy cấu hình DLX, logging và retry phù hợp. Với queue tạm exclusive, dữ liệu không phục vụ yêu cầu lưu bền.

## 11. Java Client: consumer tag do client chỉ định và các lifecycle callbacks

Để hiểu rõ hơn về `basic.consume-ok`/`basic.cancel-ok`, dùng `DefaultConsumer`:

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DefaultConsumer;
import com.rabbitmq.client.Envelope;
import com.rabbitmq.client.ShutdownSignalException;
import java.io.IOException;
import java.util.UUID;

// Gia su da co Channel channel va String queueName hop le.
String desiredTag = "billing-" + UUID.randomUUID();

DefaultConsumer consumer = new DefaultConsumer(channel) {
    @Override
    public void handleConsumeOk(String consumerTag) {
        System.out.println("CONSUME_OK " + consumerTag);
    }

    @Override
    public void handleDelivery(
            String consumerTag, Envelope envelope,
            AMQP.BasicProperties properties, byte[] body)
            throws IOException {
        try {
            // Business handler: validate/perform idempotent work.
            channel.basicAck(envelope.getDeliveryTag(), false);
        } catch (Exception e) {
            channel.basicNack(
                envelope.getDeliveryTag(), false, false);
        }
    }

    @Override
    public void handleCancelOk(String consumerTag) {
        System.out.println("CANCEL_OK " + consumerTag);
    }

    @Override
    public void handleCancel(String consumerTag)
            throws IOException {
        System.err.println("BROKER_CANCEL " + consumerTag);
    }

    @Override
    public void handleShutdownSignal(
            String consumerTag,
            ShutdownSignalException signal) {
        System.err.println(
            "CHANNEL_OR_CONNECTION_CLOSED " + consumerTag);
    }
};

String actualTag = channel.basicConsume(
    queueName, false, desiredTag, consumer);
System.out.println("Registered = " + actualTag);

// Khi can ngung nhan:
channel.basicCancel(actualTag);
~~~

**Điểm khác nhau:**

- `handleConsumeOk` là thông báo đã đăng ký.
- `handleCancelOk` tương ứng với **client yêu cầu hủy**.
- `handleCancel` tương ứng với **broker hủy bất ngờ**.
- `handleShutdownSignal` phản ánh channel/connection bị đóng; đừng coi đây là `basic.cancel-ok`.

Mã trên minh họa API callback, không phải một `main` hoàn chỉnh. Đừng tự đóng channel trong khi callback đang ACK trên cùng channel. Dùng lifecycle manager để điều phối stop và dọn in-flight.

## 12. Đóng consumer an toàn: cancel, drain, ACK, close

Một service xử lý hàng nghìn message không thể chỉ làm:

~~~java
channel.basicCancel(consumerTag);
channel.close();
~~~

Nếu handler còn chạy hoặc còn delivery chưa ACK, đóng channel ngay có thể khiến broker **requeue** những delivery ấy. Sau reconnect, consumer khác xử lý lại; nếu nghiệp vụ trước đó đã commit database nhưng chưa ACK, có thể tạo **side effect trùng**.

### 12.1. Quy trình graceful shutdown

~~~mermaid
flowchart TD
    SIG["SIGTERM / readiness=false"] --> STOP["Ngừng nhận request/yêu cầu mới"]
    STOP --> CANCEL["basic.cancel(consumerTag)"]
    CANCEL --> DRAIN["Đợi in-flight handler hoàn tất<br/>trong timeout đã định"]
    DRAIN --> DONE{"Đã hết in-flight?"}
    DONE -->|"Có"| ACK["Đảm bảo ACK/NACK đúng<br/>theo từng delivery"]
    ACK --> CLOSE["Đóng channel/connection"]
    DONE -->|"Timeout"| REC["Đóng channel có kiểm soát<br/>chấp nhận redelivery + idempotency"]
    REC --> CLOSE
~~~

Với Java Client, ứng dụng cần **đếm các handler đang chạy và theo dõi hoàn tất**. Mỗi delivery callback có thể đăng ký một task bất đồng bộ. Nếu muốn bảo đảm không sót callback đã được gửi trước cancel, cần giải quyết cả **race giữa callback dispatch và thời điểm ghi nhận in-flight**; không chỉ đọc một `AtomicInteger` bằng 0 trong một thời điểm rồi tin chắc không còn công việc.

Một cách đơn giản hơn trong môi trường có framework là dùng **listener container lifecycle** hỗ trợ stop/graceful drain, thay vì tự cài đặt toàn bộ concurrency/shutdown.

### 12.2. Một số nguyên tắc xử lý callback

- ACK/NACK **trên channel đã nhận delivery**, sử dụng đúng delivery tag.
- Không dùng `basicAck(tag, true)` tùy tiện khi nhiều worker thread cùng ACK; cờ multiple có thể dẫn tới double ACK.
- Nếu offload xử lý sang thread pool, đặt **bounded queue** và backpressure, không tạo vô hạn futures.
- Đừng blocking lâu trong consumer callback thread vì có thể làm các callback khác cùng channel bị chậm.
- Khi stop, không nhận thêm nhiệm vụ mới trong app handler sau khi đã bắt đầu shutdown.
- Consumer có thể cần timeout hữu hạn cho database/API; không chờ vô hạn rồi không thể dừng.

## 13. Spring AMQP: `@RabbitListener` tạo consumer như thế nào?

Spring AMQP quản lý consumer thông qua **listener container**. Thay vì bạn trực tiếp gọi `channel.basicConsume`, một `@RabbitListener` được framework liên kết với container, và container đăng ký một hoặc nhiều AMQP consumers trên queue.

### 13.1. Ví dụ listener có tag trong log

~~~java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.stereotype.Component;

@Component
class BillingMessageListener {

    @RabbitListener(
        id = "billingOrdersListener",
        queues = "billing.orders"
    )
    public void handle(
            String payload,
            @Header(AmqpHeaders.CONSUMER_TAG) String consumerTag,
            @Header(AmqpHeaders.RECEIVED_ROUTING_KEY) String routingKey) {

        System.out.println(
            "consumerTag=" + consumerTag
            + ", routingKey=" + routingKey
            + ", body=" + payload
        );

        // Validate + process idempotently here.
        // Với ACK mode AUTO, container ACK khi handler thành công.
    }
}
~~~

`id="billingOrdersListener"` là **ID listener endpoint/container của Spring**, **không phải AMQP consumer tag**. RabbitMQ consumer tag thực tế có thể khác và thay đổi khi container tạo lại consumer sau reconnect hoặc scale concurrency.

Nếu listener xử lý object JSON, cần cấu hình message converter và schema. Ví dụ dùng `String` để tập trung vào lifecycle; không log payload nhạy cảm trong production.

### 13.2. Ai khai báo queue?

`@RabbitListener(queues = "billing.orders")` **không tự bảo đảm queue đã tồn tại**. Bạn cần một queue được khai báo trước qua IaC, RabbitAdmin hoặc bean `Queue`/`Exchange`/`Binding`.

Ví dụ các bean topology:

~~~java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class BillingQueueTopology {
    @Bean
    DirectExchange billingExchange() {
        return new DirectExchange("billing.commands", true, false);
    }

    @Bean
    Queue billingOrdersQueue() {
        return new Queue("billing.orders", true);
    }

    @Bean
    Binding billingOrdersBinding(
            Queue billingOrdersQueue,
            DirectExchange billingExchange) {
        return BindingBuilder.bind(billingOrdersQueue)
            .to(billingExchange)
            .with("billing.order");
    }
}
~~~

Trong Spring Boot có `spring-boot-starter-amqp`, RabbitAdmin thường được auto-configure khi điều kiện phù hợp, nhưng cần quyền configure trên vhost. Khi có nhiều instance, hãy giữ topology nhất quán để tránh `PRECONDITION_FAILED`.

## 14. Spring: start/stop bằng `RabbitListenerEndpointRegistry`

Thay vì nắm một consumer tag để gọi `basicCancel` thủ công, Spring quản lý vòng đời **cả listener container**.

Một listener có thể được đánh dấu **không tự khởi động**:

~~~java
@RabbitListener(
    id = "billingOrdersListener",
    queues = "billing.orders",
    autoStartup = "false"
)
public void receive(String payload) {
    // Process business message.
}
~~~

Sau đó điều khiển bằng `RabbitListenerEndpointRegistry`:

~~~java
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.stereotype.Service;

@Service
class BillingConsumerLifecycle {
    private final RabbitListenerEndpointRegistry registry;

    BillingConsumerLifecycle(
            RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void start() {
        MessageListenerContainer container =
            requireContainer();
        container.start();
    }

    public void stop() {
        MessageListenerContainer container =
            requireContainer();
        container.stop();
    }

    public boolean isRunning() {
        return requireContainer().isRunning();
    }

    private MessageListenerContainer requireContainer() {
        MessageListenerContainer container =
            registry.getListenerContainer("billingOrdersListener");
        if (container == null) {
            throw new IllegalStateException(
                "Listener endpoint not registered");
        }
        return container;
    }
}
~~~

**Phân biệt:**

- `billingOrdersListener` là **Spring listener container ID**, ổn định trong config.
- Một container có thể tạo **nhiều AMQP consumer tags**, tùy concurrency và số queue.
- `container.stop()` điều phối việc ngừng consumer, không yêu cầu bạn tự gọi `basicCancel` cho từng tag.
- Khi container start lại, nó có thể tạo **consumer subscriptions mới**; không nên cache tag cũ để quản lý container.

Spring AMQP mặc định cố gắng xử lý các prefetched messages đang chờ trước khi dừng container theo policy/version phù hợp; cấu hình như `forceStop` có thể thay đổi hành vi và làm phần message chưa xử lý được requeue. Không suy ra rằng mọi stop luôn hoàn tất side effect: vẫn cần timeout, exception policy và idempotency.

### 14.1. Khi nào nên stop một listener mà không tắt ứng dụng?

- Tạm dừng Billing khi database downstream đang bảo trì.
- Dừng một consumer nhóm event đặc biệt trước khi rollout schema mới.
- Phát hiện poison message cần can thiệp vận hành.
- Chuyển traffic từ một nhóm consumer sang nhóm khác có kiểm soát.

Lưu ý: stop consumer **không dừng publisher**. Nếu publisher vẫn phát vào queue, backlog có thể tiếp tục tăng; cần queue length, disk budget và giám sát phù hợp.

## 15. Spring `ConsumerTagStrategy`: đặt tag có ý nghĩa

Spring AMQP hỗ trợ `ConsumerTagStrategy` để sinh consumer tag từ tên queue hoặc thông tin instance.

~~~java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.support.ConsumerTagStrategy;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.util.UUID;

@Configuration
class TaggedListenerFactoryConfiguration {

    @Bean
    SimpleRabbitListenerContainerFactory taggedConsumerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();

        factory.setConnectionFactory(connectionFactory);
        factory.setPrefetchCount(8);
        factory.setConcurrentConsumers(2);
        factory.setAcknowledgeMode(
            org.springframework.amqp.core.AcknowledgeMode.AUTO
        );

        ConsumerTagStrategy tagStrategy = queue ->
            "billing-" + queue + "-" + UUID.randomUUID();
        factory.setConsumerTagStrategy(tagStrategy);
        return factory;
    }
}
~~~

Gắn factory vào listener:

~~~java
@RabbitListener(
    id = "billingOrdersListener",
    queues = "billing.orders",
    containerFactory = "taggedConsumerFactory"
)
public void handle(String payload) {
    // Process...
}
~~~

Mỗi consumer được tạo sẽ có tag theo strategy, ví dụ `billing-billing.orders-<uuid>`. Đừng bỏ UUID nếu nhiều instance hoặc concurrency tạo tag trùng. Tên tag phù hợp cho quan sát, không phải khóa business event.

Các ví dụ Spring ở mục 13–15 là các phương án cấu hình **có thể lựa chọn**, không nên copy đồng thời hai method `@RabbitListener` cùng `id` vào cùng ứng dụng. Chọn một listener với một chiến lược lifecycle phù hợp.

## 16. Manual ACK, auto ACK và consumer tag

### 16.1. AMQP `autoAck=true` khác Spring `AcknowledgeMode.AUTO`

| Chế độ | Hành vi |
| --- | --- |
| AMQP Java Client `basicConsume(queue, true, ...)` | Broker coi delivery đã được nhận, không chờ ACK từ handler |
| AMQP Java Client `basicConsume(queue, false, ...)` | Handler cần gửi `basicAck` hoặc `basicNack`/`basicReject` |
| Spring listener container `AcknowledgeMode.AUTO` | Container gửi ACK khi handler xử lý thành công theo chính sách |
| Spring listener container `AcknowledgeMode.MANUAL` | Listener có trách nhiệm ACK/NACK trên Channel |
| Spring listener container `AcknowledgeMode.NONE` | Không gửi manual ACK; tương tự cơ chế auto-ack AMQP |

Đừng tự tin rằng một callback được gọi đã là “xử lý xong” nếu dùng auto-ack. Với tác vụ có side effect như thanh toán, ghi database hoặc gọi API, nên áp dụng manual/deferred ACK phù hợp và idempotency.

### 16.2. Ví dụ Spring manual ACK

~~~java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.support.AmqpHeaders;
import org.springframework.messaging.handler.annotation.Header;
import java.io.IOException;

class ManualAckListener {
    @RabbitListener(
        id = "manualBillingListener",
        queues = "billing.orders",
        ackMode = "MANUAL"
    )
    public void receive(
            String body,
            Channel channel,
            @Header(AmqpHeaders.DELIVERY_TAG) long deliveryTag,
            @Header(AmqpHeaders.CONSUMER_TAG) String consumerTag)
            throws IOException {

        try {
            // Validate and process body idempotently.
            processBusiness(body);
            channel.basicAck(deliveryTag, false);
        } catch (Exception error) {
            channel.basicNack(deliveryTag, false, false);
        }
    }

    private void processBusiness(String body) {
        // Implement business transaction here.
    }
}
~~~

Đây là ví dụ listener cần đặt trong Spring component thực tế nếu dùng `@RabbitListener`. Phải kiểm tra DLX cho `requeue=false`; nếu không có DLX, message lỗi có thể bị loại bỏ. Đừng swallow exception mà không ghi nhận lỗi/metrics trong production.

Trong trường hợp callback có cả consumer tag và delivery tag, chỉ `deliveryTag` được truyền vào `basicAck`/`basicNack`. Consumer tag dùng để nhận diện nguồn delivery và quản lý subscription.

## 17. Prefetch và concurrency khi đăng ký nhiều consumer

Đăng ký nhiều consumer trên cùng queue có thể tăng throughput nhưng cũng tăng số delivery chưa ACK và tải lên downstream.

### 17.1. Prefetch là giới hạn số message in-flight

Trong RabbitMQ Java Client:

~~~java
channel.basicQos(10);  // Thường áp dụng prefetch count cho consumer.
channel.basicConsume(queueName, false, deliverCallback, cancelCallback);
~~~

RabbitMQ áp dụng `basic.qos` với semantics prefetch theo consumer trong nhiều cấu hình thông dụng, khác với cách diễn giải per-channel thuần túy của AMQP; cần xem tài liệu consumer prefetch nếu dùng `global=true` hoặc nhiều consumer/channel.

**Prefetch không phải số byte.** Với 4 consumer × prefetch 10 × message 2 MiB, chỉ riêng body in-flight có thể xấp xỉ 80 MiB, chưa kể object/buffer giải mã.

### 17.2. Spring listener concurrency

Ví dụ:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 4
        prefetch: 8
~~~

Một listener container có thể chạy **nhiều consumer registrations**. Nếu có ba instance ứng dụng và mỗi instance chạy hai consumer, queue có thể hiển thị **sáu consumer** trên broker.

Khi bạn stop container ở một instance, chỉ nhóm consumer của instance đó bị hủy; các instance khác vẫn tiếp tục consume queue. Không được coi “container stopped” ở một process là toàn hệ thống đã dừng nhận.

### 17.3. Consumer tag giúp nhận diện từng subscriber

Trong RabbitMQ Management UI, có thể thấy consumer tags cùng channel, ACK mode và prefetch. Điều này giúp tìm một instance bị chậm hoặc leak consumer. Tuy nhiên tag không tự truyền thông tin chính xác về resource footprint; cần xem throughput, queue backlog, consumer capacity và heap.

## 18. Exclusive consumer, exclusive queue và single active consumer

Ba khái niệm này khác nhau:

| Cơ chế | Ý nghĩa | Trường hợp dùng |
| --- | --- | --- |
| **Exclusive queue** | Queue gắn với declaring connection, connection khác bị hạn chế sử dụng và queue bị xóa khi connection sở hữu đóng | Reply queue/session tạm |
| **Exclusive consumer** | Một consumer được yêu cầu độc quyền đọc **classic queue** đang hỗ trợ; không có consumer khác cùng tồn tại | Một consumer đặc biệt tại một thời điểm |
| **Single Active Consumer (SAC)** | Có thể có nhiều consumer đã đăng ký nhưng chỉ một consumer active, những consumer khác standby theo cơ chế queue | Chuyển active consumer khi lỗi mà vẫn duy trì subscription dự phòng |

### 18.1. Exclusive consumer không phải queue exclusive

Với `basic.consume` có cờ `exclusive=true` trên classic queue, broker chỉ chấp nhận nếu chưa có consumer khác trên queue theo yêu cầu exclusivity. Nếu exclusive consumer bị hủy, ứng dụng phải tự bảo đảm có consumer mới, nếu muốn tiếp tục xử lý.

Quorum queue không dùng cùng cơ chế **exclusive consumer** của classic queue; nếu cần một active consumer, hãy đánh giá **Single Active Consumer**.

### 18.2. Single Active Consumer khác giới hạn concurrency=1

SAC ở mức broker/queue đảm bảo chỉ một consumer active tại một thời điểm theo khả năng queue type; các consumer standby có thể tiếp quản khi active consumer bị hủy hoặc mất. Đặt mỗi Spring instance `concurrency=1` **không đảm bảo** toàn cluster chỉ có một active consumer, vì nhiều instance vẫn có thể nhận song song.

Đối với queue thường, SAC được khai báo bằng argument:

~~~java
Map<String, Object> arguments = new HashMap<>();
arguments.put("x-single-active-consumer", true);

channel.queueDeclare(
    "orders.serial",
    true,
    false,
    false,
    arguments
);
~~~

Đoạn trên cần import `java.util.Map`/`java.util.HashMap`. Không nên đổi arguments của queue production đã tồn tại bằng cách declare lại không tương thích; cần migration topology nếu cần thay đổi thuộc tính.

## 19. Consumer bị hủy vì mất kết nối hoặc thay đổi topology

Một consumer có thể biến mất không chỉ do `basicCancel`:

- Connection hoặc channel bị đóng.
- Queue bị xóa hoặc không còn khả dụng.
- Broker node gặp sự cố.
- Thay đổi cluster/leader có thể ảnh hưởng consumer theo hỗ trợ và cấu hình.
- Listener container của Spring được stop hoặc restart.
- Queue tạm exclusive/auto-delete biến mất do owner connection hoặc consumer lifecycle.
- Một ứng dụng cố consume từ queue không tồn tại và channel bị đóng với lỗi.

### 19.1. Automatic recovery trong Java Client

RabbitMQ Java Client hỗ trợ automatic connection recovery và topology recovery trong cấu hình/phạm vi của thư viện. Trình tự logic khi phục hồi thường là:

~~~text
Connection -> Channels -> Queues -> Exchanges -> Bindings -> Consumers
~~~

Không nên tự đăng ký **trùng** một consumer ngay khi connection recovery đang khởi tạo lại subscriptions. Cần chọn **một owner rõ ràng**: recovery của client hoặc logic ứng dụng có điều phối.

Sau recovery:

- Consumer tag có thể thay đổi theo cách tạo/khôi phục consumer.
- Delivery tags có thể được cấp lại ở channel mới.
- Queue exclusive/server-named có thể được tạo lại với tên mới theo cơ chế hỗ trợ.
- Message chưa ACK trước sự cố có thể được redeliver.
- Event đã publish trong khoảng queue tạm biến mất **không tự được phát lại** bởi exchange.

### 19.2. Spring listener container và phục hồi

Spring AMQP listener container quản lý kết nối, channel và consumer registrations theo policy của framework. Khi gặp queue không có, bị cancel hoặc connection reset, hành vi restart/recovery tùy container type, `missingQueuesFatal`, RabbitAdmin và backoff/recovery settings.

Không nên tự bắt mọi callback để gọi `registry.start()` ngay lập tức và vô hạn. Thay vào đó, kiểm tra log framework, tình trạng queue/binding, quyền và các retry interval. Đặc biệt phân biệt **stop có chủ đích** với **broker chủ động cancel**.

### 19.3. Auto-delete queue sau khi cancel

Một queue `autoDelete=true` thường bị xóa khi **consumer cuối cùng biến mất**, miễn là queue đã từng có consumer. Vì vậy, `basicCancel(tag)` **có thể gián tiếp gây xóa queue** nếu đó là consumer cuối cùng của queue auto-delete.

Nhưng với queue durable/non-auto-delete thông thường, `basicCancel` **không xóa queue**. Nếu cần giữ backlog xuyên thời gian service offline, dùng queue có vòng đời ổn định và properties phù hợp.

## 20. Giám sát consumer tag và lifecycle trong vận hành

### 20.1. RabbitMQ Management UI

Nếu broker có Management Plugin tại `http://localhost:15672`:

1. Vào **Queues and Streams** và chọn `billing.orders`.
2. Xem **Consumers**: số lượng consumer đang đăng ký và chi tiết các consumer tags, channel/connection, ACK mode, prefetch.
3. Dừng một listener hoặc gọi `basicCancel`; quan sát consumer count giảm.
4. Kiểm tra `messages_ready` tăng nếu publisher vẫn gửi vào queue nhưng không còn consumer.
5. Xem `messages_unacknowledged` nếu có handler đang xử lý hoặc không ACK.
6. Kiểm tra Connections/Channels và log khi thấy consumer tag biến mất bất ngờ.

Dùng consumer tag kết hợp với **connection name, queue name, vhost** để tìm đúng process. Không dựa vào tiền tố tag để kết luận phân quyền, vì đây không phải chứng thực danh tính.

### 20.2. RabbitMQ CLI

Nếu broker chạy trong Docker Compose service `rabbitmq`:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_consumers
docker compose exec rabbitmq rabbitmqctl list_queues name consumers messages_ready messages_unacknowledged
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

Để truy vấn vhost cụ thể:

~~~bash
docker compose exec rabbitmq rabbitmqctl list_consumers -p /
~~~

Cú pháp/định dạng cột có thể thay đổi theo phiên bản RabbitMQ; dùng `rabbitmqctl list_consumers --help` để biết tập cột hợp lệ. Đừng cố hủy consumer bằng cách xóa queue từ Management UI nếu yêu cầu chỉ là dừng một subscriber.

### 20.3. Các chỉ số nên cảnh báo

| Chỉ số hoặc tín hiệu | Câu hỏi vận hành |
| --- | --- |
| Consumer count theo queue | Có subscriber nào biến mất hoặc nhân lên bất thường? |
| Consumer tags + connection name | Instance/phiên nào đang đọc queue? |
| `messages_ready` | Backlog có tăng khi consumer dừng? |
| `messages_unacknowledged` | Có handler chậm hoặc quên ACK không? |
| Delivery/ACK/NACK rates | Consumer có xử lý đúng và theo kịp publisher không? |
| Consumer capacity | Queue có thể cần thêm consumer hoặc điều chỉnh hiệu năng không? |
| Redelivery/DLQ | Shutdown/crash có làm retry tăng không? |
| Channel/connection closures | Consumer bị mất do broker hay lifecycle ứng dụng? |
| Memory/disk alarms, flow | Broker đang giới hạn tải hay không? |
| Time to drain | Graceful shutdown mất bao lâu, có vượt deadline triển khai? |

Đừng dùng số lượng consumer **lớn hơn** làm tiêu chí thành công duy nhất. Nhiều consumer có thể làm tăng cạnh tranh database, tăng prefetch/in-flight và hạ thông lượng thực tế.

## 21. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `basicConsume` báo `404 NOT_FOUND` | Queue chưa tồn tại hoặc sai vhost | Khai báo queue/binding trước, kiểm tra vhost |
| `basicConsume` báo `403 ACCESS_REFUSED` | Thiếu quyền read hoặc quyền tương ứng | Kiểm tra user/vhost permissions |
| Consumer tag thấy trên UI nhưng không có delivery | Queue rỗng; SAC standby; prefetch/in-flight hoặc consumer khác nhận | Kiểm tra Ready, Unacked, active flag, ACK mode |
| Tag biến mất sau restart | Subscription là tài nguyên runtime; recovery tạo lại | Dùng tag hiện tại, không cache tag cũ |
| Hủy tag A nhưng consumer B vẫn nhận | `basicCancel` chỉ hủy A | Dừng đúng tất cả tags/container cần dừng |
| Hủy consumer mà Ready vẫn tăng | Publisher vẫn tiếp tục publish | Đánh giá backlog, pause producer hoặc drain có kế hoạch |
| Cancel nhưng Unacked vẫn > 0 | Cancel không ACK/NACK in-flight | Chờ xử lý, ACK/NACK hoặc shutdown có chủ đích |
| Message bị xử lý hai lần sau shutdown | ACK thất bại/mất connection trước ACK | Idempotency, theo dõi transaction + ACK |
| `CancelCallback` không chạy khi app tự cancel | Callback thường dành cho broker-initiated cancel | Dùng `handleCancelOk` hoặc logic điều phối stop |
| Queue biến mất sau khi cancel | Queue `autoDelete` và consumer cuối rời đi | Dùng queue durable/non-auto-delete khi cần backlog |
| Spring có nhiều consumer tags dù một `@RabbitListener` | Container concurrency > 1 | Kiểm tra concurrentConsumers, số instance |
| Spring stop rồi start lại nhưng tag khác | Container tạo subscription mới | Điều khiển bằng registry container ID |
| Queue exclusive báo `RESOURCE_LOCKED` | Connection khác đang sở hữu queue | Kiểm tra declaring connection; dùng tên server-generated cho queue tạm |
| Consumer mới bị từ chối vì exclusive consumer | Queue đã có consumer không cho độc quyền | Chọn consumer khác, SAC hoặc migration |
| Consumer callback làm CPU quá tải | Handler chậm, concurrency/prefetch cao | Giới hạn tải, đo CPU/heap/downstream |
| Broker chủ động cancel vì queue bị xóa | Thay đổi topology/lifecycle | Cảnh báo, xác minh owner trước khi tái tạo queue |

### 21.1. Ranh giới giữa tag và retry

Khi message lỗi, consumer **ACK/NACK delivery tag**, không “hủy consumer để retry message”. Hủy consumer chỉ dừng subscription; còn retry được thực hiện qua requeue, DLX, retry queues, backoff hoặc logic ứng dụng phù hợp.

Không xử lý một poison message bằng cách vô hạn cancel/register consumer mới: điều đó không sửa payload/schema và có thể tạo churn, flooding log hoặc vòng lặp redelivery.

## 22. Ba tình huống triển khai thực tế

### Tình huống A — Rolling deployment Billing Service

Bạn có ba instance Billing cùng consume `billing.orders`. Khi rollout:

1. Đánh dấu instance cũ không còn sẵn sàng nhận nhiệm vụ mới.
2. Dừng listener container hoặc cancel subscription tại instance đó.
3. Đợi các handler đã nhận xử lý/ACK xong trong giới hạn thời gian.
4. Đóng connection và tắt process cũ.
5. Đưa instance mới vào chạy, kiểm tra consumer count, tag, ACK rate và backlog.

Những instance khác tiếp tục nhận message. Nếu shutdown timeout, unacked delivery có thể redeliver; transaction/idempotency phải chịu được điều đó.

### Tình huống B — Debug subscriber ngắn hạn

Một công cụ console muốn theo dõi event trong vài phút. Nó có thể tạo **server-named exclusive queue** rồi đăng ký consumer và lưu tag. Khi người dùng ngừng xem:

1. `basicCancel(tag)` dừng subscription.
2. Nếu queue auto-delete và đây là consumer cuối, queue có thể tự xóa.
3. Đóng connection để xóa exclusive queue còn tồn tại.

Đừng dùng queue tạm cho command quan trọng cần lưu backlog khi console offline.

### Tình huống C — Hệ thống cần một consumer active

Nếu nghiệp vụ yêu cầu xử lý theo thứ tự với một consumer active, đừng chỉ đặt tag `"leader"` hoặc mặc định consumer có tag alphabetically nhỏ hơn sẽ được ưu tiên. Cân nhắc **single active consumer**, concurrency, prefetch và idempotency/aggregate version.

Khi active consumer bị hủy, standby có thể tiếp quản theo tính năng SAC, nhưng message unacked và thứ tự xử lý vẫn cần được đánh giá theo semantics queue thực tế.

## 23. Bài thực hành: đăng ký, hủy, đăng ký lại

### 23.1. Chuẩn bị

- RabbitMQ lab chạy cục bộ bằng Docker/Compose.
- AMQP port `5672` và Management port `15672` nếu bật plugin.
- User có quyền declare/consume/publish trong vhost lab.
- Java Client hoặc Spring Boot với `spring-boot-starter-amqp`.
- Một queue **riêng cho bài lab**; không thực hành cancel/delete trên queue production.

### 23.2. Lab 1 — Kiểm chứng basicConsume và basicCancel

1. Chạy `ConsumerLifecycleLab` ở mục 10.
2. Ghi **queue name**, **consumer tag** và **delivery tag** vào bảng.
3. Xác minh message `before-cancel` được nhận và ACK.
4. Quan sát trên Management UI consumer tag có mặt trong lúc subscription chạy (nếu muốn quan sát lâu hơn, kéo dài cửa sổ lab có kiểm soát).
5. Sau `basicCancel`, xác minh consumer count giảm.
6. Publish `after-cancel` và xem queue vẫn còn một message Ready trong lúc connection còn mở.
7. Đóng connection; queue exclusive biến mất.

### 23.3. Lab 2 — Consumer do client đặt tag

1. Tạo queue lab khác hoặc dùng một queue đang rỗng trong vhost riêng.
2. Dùng overload `basicConsume(queue, false, desiredTag, ...)`.
3. Đặt tag có prefix `lab-consumer-` và một UUID.
4. Xác minh tag trên CLI/UI và callback.
5. Hủy bằng **actual consumer tag trả về**.
6. Thử đăng ký lại cùng queue sau cancel, quan sát tag subscription mới.

Không cần cố tình tạo duplicate tag gây lỗi trên broker đang dùng chung.

### 23.4. Lab 3 — Spring start/stop

1. Tạo `@RabbitListener(id="billingOrdersListener", autoStartup="false")`.
2. Khởi chạy ứng dụng; xác nhận listener container chưa nhận message.
3. Gọi `RabbitListenerEndpointRegistry.getListenerContainer("billingOrdersListener").start()` qua phương thức quản trị lab.
4. Kiểm tra consumer tag xuất hiện và message được xử lý.
5. Gọi `container.stop()`; quan sát consumer count về 0 cho instance đó.
6. Publish thêm message: nó chờ trong queue nếu không có consumer khác.
7. `start()` lại; kiểm tra message đang chờ được xử lý và tag có thể đổi.

### 23.5. Lab 4 — In-flight message khi hủy

1. Dùng **manual ACK**, prefetch=2 và handler xử lý chậm có giới hạn.
2. Publish hai message, cho consumer nhận nhưng chưa ACK ngay.
3. Gọi `basicCancel(tag)` và xem Unacked có thể vẫn > 0.
4. Cho handler hoàn tất và ACK; Unacked giảm.
5. Lặp lại trên queue lab khác rồi **đóng channel trước ACK**; quan sát redelivery khi một consumer mới đăng ký.
6. Ghi lại `redelivered` và event ID để giải thích sự cần thiết của idempotency.

Đây là bài lab kiểm soát thời điểm ACK để học cơ chế delivery, **không phải hướng dẫn làm mất message trên production**.

### 23.6. Phiếu ghi kết quả

| Thao tác | Consumer tag | Queue consumers | Ready | Unacked | Kết luận |
| --- | --- | ---: | ---: | ---: | --- |
| Trước register | — | … | … | … | … |
| Sau basicConsume | … | … | … | … | … |
| Khi handler đang xử lý | … | … | … | … | … |
| Sau basicCancel | … | … | … | … | … |
| Sau ACK in-flight | … | … | … | … | … |
| Sau register lại | … | … | … | … | … |

Hãy ghi dữ liệu **thực tế** từ UI/CLI/log; các số liệu phụ thuộc timing và queue policy của môi trường.

## 24. Tự kiểm tra kiến thức

1. Đăng ký consumer trong AMQP 0-9-1 bằng phương thức nào? Tên API Java Client là gì?
2. Consumer tag được tạo tại đâu khi gọi `basicConsume` không truyền tag?
3. Consumer tag và delivery tag khác nhau thế nào về kiểu, phạm vi và mục đích?
4. Một queue có ba consumer tag có nghĩa ba message giống hệt nhau được phát cho cả ba không?
5. Gọi `basicCancel(tag)` có làm queue bị xóa không? Khi nào có thể xảy ra việc xóa queue?
6. Vì sao consumer vẫn có thể còn Unacked sau khi nhận `basic.cancel-ok`?
7. Nếu channel đóng trước khi handler ACK, broker có thể làm gì với những message đã giao?
8. `CancelCallback` của Java Client có phải callback phù hợp để bắt mọi lần client chủ động hủy không?
9. `DefaultConsumer.handleCancel` khác `handleCancelOk` như thế nào?
10. Vì sao consumer tag không nên là idempotency key của event?
11. `basicGet` có tạo consumer tag giống `basicConsume` không?
12. `@RabbitListener(id="ordersListener")` có gắn AMQP consumer tag bằng `ordersListener` không?
13. Spring quản lý listener nào bằng `RabbitListenerEndpointRegistry.getListenerContainer(id)`?
14. Nếu Spring container concurrency=4, một listener endpoint thường có thể tạo bao nhiêu consumer?
15. Exclusive consumer, exclusive queue và single active consumer khác nhau ra sao?
16. Vì sao SAC phù hợp hơn việc tự đặt tag là `leader` trong một số bài toán?
17. Khi queue bị xóa, thông báo consumer cancellation khác với publisher confirm như thế nào?
18. Quorum queue có thay đổi quy tắc `basicCancel(tag)` hay yêu cầu ACK delivery tag không?
19. Một producer vẫn publish trong khi tất cả consumer đã cancel: tình trạng queue có thể ra sao?
20. Để rolling shutdown không mất dữ liệu và hạn chế trùng xử lý, bạn phải kiểm soát những bước nào?

## 25. Checklist vận hành trước production

- [ ] Queue/binding được khai báo nhất quán và consumer có quyền `read` đúng vhost.
- [ ] Consumer là subscription **lâu dài**, không mở/đóng cho từng message.
- [ ] Đã lưu/ghi log **consumer tag** thực tế được trả về lúc register.
- [ ] Phân biệt rõ **consumer tag** với **delivery tag**, message ID và correlation ID.
- [ ] Sử dụng manual ACK hoặc container ACK theo kết quả xử lý đúng hợp đồng.
- [ ] Handler có idempotency với tình huống redelivery/retry.
- [ ] Prefetch/concurrency được chọn theo tải, kích thước message và năng lực downstream.
- [ ] Client-initiated cancel không tự kích hoạt logic resubscribe vô hạn.
- [ ] Có xử lý **broker-initiated cancel**, shutdown signal, connection recovery và missing queue.
- [ ] Graceful shutdown dừng đăng ký mới, drain in-flight, ACK/NACK rồi mới đóng channel.
- [ ] Timeout shutdown có kế hoạch xử lý các delivery chưa ACK và redelivery.
- [ ] Spring dùng **container ID** để start/stop; không quản lý bằng tag cũ sau reconnect.
- [ ] ConsumerTagStrategy tạo tag đủ duy nhất và không nhúng thông tin nhạy cảm.
- [ ] Auto-delete/exclusive queue chỉ áp dụng khi mong muốn vòng đời ngắn.
- [ ] Đã đánh giá single active consumer, exclusive consumer và queue type nếu cần một active.
- [ ] Có metrics consumer count, ready/unacked, ACK/NACK, DLQ, consumer capacity và shutdown duration.
- [ ] Bảo vệ tài khoản RabbitMQ bằng vhost permissions, TLS và quản lý secrets phù hợp.
- [ ] Đã thực hành cancel và redelivery trong **lab riêng**, không dùng production queue.

## 26. Kết luận

**`basic.consume` đăng ký một subscription trên queue và trả về consumer tag.** Broker sẽ đẩy nhiều delivery đến handler trong suốt vòng đời subscription. **`basic.cancel` dùng đúng consumer tag để ngừng nhận delivery mới** từ consumer đó.

Hãy luôn tách biệt:

- **Queue name**: định danh nơi lưu message.
- **Consumer tag**: định danh một subscription, phục vụ cancel/monitoring.
- **Delivery tag**: định danh lần giao trên channel, phục vụ ACK/NACK.
- **Client cancel**: yêu cầu ngừng nhận có chủ đích, khác với broker cancel bất ngờ.
- **Cancel subscription**: không tự ACK/NACK in-flight, không tự xóa queue thông thường và không chứng minh nghiệp vụ đã hoàn tất.

Trong RabbitMQ Java Client, bạn trực tiếp quản lý `basicConsume`, `basicCancel`, callback và channel. Trong Spring AMQP, `@RabbitListener` và listener container thực hiện việc đăng ký, còn `RabbitListenerEndpointRegistry` quản lý vòng đời bằng **listener ID**, không phải AMQP consumer tag. Dù dùng framework nào, graceful shutdown, prefetch, consumer acknowledgements, recovery, idempotency, retry/DLX và giám sát vẫn là điều kiện để hệ thống bất đồng bộ vận hành an toàn.

### Tài liệu tham khảo

- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Cancellation Notifications](https://www.rabbitmq.com/docs/consumer-cancel)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Single Active Consumer](https://www.rabbitmq.com/docs/consumers#single-active-consumer)
- [Spring AMQP — Annotation-driven Listener Endpoints](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html)
- [Spring AMQP — Consumer Tags](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumerTags.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
