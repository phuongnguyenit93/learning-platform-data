# Auto-delete queue và điều kiện xóa sau vòng đời consumer

Trong RabbitMQ, có những hàng đợi cần tồn tại lâu dài để giữ công việc khi consumer tạm ngừng; cũng có những hàng đợi chỉ phục vụ **một phiên ứng dụng** hoặc **một nhóm consumer đang kết nối**. Với nhóm thứ hai, RabbitMQ hỗ trợ thuộc tính **`autoDelete`**: broker tự xóa queue khi vòng đời tiêu thụ của queue kết thúc theo điều kiện xác định.

Điểm dễ nhầm là **`autoDelete=true` không có nghĩa “xóa queue khi rỗng”, “xóa ngay khi tạo” hoặc “xóa khi không còn publisher”**. Việc xóa gắn với **consumer cuối cùng rời queue**, và queue phải **đã từng có ít nhất một consumer**. Hiểu đúng quy tắc này giúp tránh queue mồ côi, lỗi reconnect và mất message khi xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, Java client hoặc Spring AMQP.

> **Phạm vi:** Bài học thuộc chương **Hàng đợi (Queue)** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Ví dụ chủ yếu dùng **classic queue** với AMQP 0-9-1; các queue cần độ bền cao như **quorum queue** có ràng buộc thuộc tính khác, sẽ được phân biệt rõ. Các đoạn mã là ví dụ học tập và yêu cầu RabbitMQ, vhost, quyền truy cập, cấu hình Java/Spring AMQP phù hợp.

## 1. Một queue có những vòng đời nào?

Trong một luồng RabbitMQ quen thuộc, publisher gửi message đến **exchange**; exchange định tuyến theo **binding** và **routing key** tới queue; consumer đăng ký với queue để nhận delivery.

```mermaid
flowchart LR
    P[Publisher] -->|basic.publish| E[Exchange]
    E -->|Binding / routing| Q["Queue<br/>autoDelete=true"]
    Q -->|basic.deliver| C1[Consumer A]
    Q -->|basic.deliver| C2[Consumer B]
    C1 -.->|basic.ack| Q
    C2 -.->|basic.ack| Q
```

Có ít nhất **ba vòng đời cần phân biệt**:

1. **Vòng đời queue:** queue được khai báo, nhận message, được consumer sử dụng và bị xóa theo khai báo, chính sách hoặc thao tác quản trị.
2. **Vòng đời consumer:** một consumer được đăng ký bằng `basic.consume` và ngừng đăng ký khi `basic.cancel`, channel/connection đóng hoặc broker hủy đăng ký.
3. **Vòng đời message:** message được đưa vào queue, giao tới consumer, ack/nack, hết TTL hoặc được dead-letter theo chính sách. Vòng đời này **không trực tiếp quyết định auto-delete**.

Ví dụ queue `notifications.session-42` phục vụ một phiên xem thông báo. Khi consumer của phiên đó ngừng, ứng dụng có thể không còn cần queue. Trái lại, queue `payments.commands` cần giữ các lệnh thanh toán ngay cả khi toàn bộ worker đang bảo trì. Hai loại bài toán có yêu cầu tồn tại khác nhau.

## 2. Điều kiện chính xác để auto-delete queue

Với classic queue khai báo **`autoDelete=true`**, RabbitMQ tự xóa queue **sau khi consumer cuối cùng đã đăng ký với queue bị hủy** (*cancelled/unsubscribed*), với điều kiện queue **đã từng có ít nhất một consumer** trước đó.

Diễn giải thành các giai đoạn:

| Trạng thái | Số consumer hiện tại | Queue từng có consumer? | Tự xóa vì `autoDelete`? |
| --- | ---: | --- | --- |
| Mới declare, chưa ai gọi `basic.consume` | 0 | Chưa | **Không** |
| Consumer A vừa bắt đầu đọc | 1 | Rồi | Không |
| Consumer A và B cùng đăng ký | 2 | Rồi | Không |
| A ngừng, B vẫn còn | 1 | Rồi | Không |
| **B là consumer cuối và ngừng** | **0** | **Rồi** | **Có** |
| Không consumer, nhưng message vẫn đang chờ, queue **đã từng** có consumer | 0 | Rồi | **Có**, message đang chờ không ngăn xóa |
| Không consumer, queue rỗng nhưng **chưa từng** có consumer | 0 | Chưa | **Không** |

```mermaid
stateDiagram-v2
    [*] --> Created: queueDeclare(autoDelete=true)
    Created --> Active: Consumer đầu tiên đăng ký
    Created --> Created: Vẫn chưa có consumer
    Active --> Active: Còn ít nhất một consumer
    Active --> Deleted: Consumer cuối cùng bị hủy
    Deleted --> [*]
```

Sơ đồ mô tả **điều kiện logic**; việc phát hiện connection bị đứt, hủy consumer và cập nhật metadata trong cluster có thể mất thời gian. Không giả định queue biến mất ngay ở cùng mili giây mà ứng dụng vừa mất mạng.

### Những thao tác nào khiến consumer “rời queue”?

- Client gọi **`basic.cancel`** và broker xử lý yêu cầu hủy consumer.
- Ứng dụng đóng **channel** đang chứa consumer.
- Ứng dụng đóng **connection**; các consumer gắn với connection đó chấm dứt.
- Connection mất do sự cố mạng, tiến trình chết hoặc node lỗi; broker hủy consumer sau khi **phát hiện** connection không còn hợp lệ, có thể liên quan heartbeat/timeout.
- Broker chủ động hủy consumer trong một số tình huống, chẳng hạn queue bị xóa hoặc điều kiện vận hành khác.

Điều kiện không phải “đóng ứng dụng nào đó” một cách trừu tượng mà là **consumer count của queue giảm về không, sau khi queue đã có consumer**. Nếu còn một consumer từ pod khác đang sử dụng queue, queue vẫn tồn tại.

### Một queue có message vẫn có thể bị xóa

Giả sử queue có 200 message `ready`, hai consumer đang xử lý và cả hai bị hủy. Vì không còn consumer, queue có thể bị auto-delete **dù còn 200 message chưa giao**. Các message đang nằm trong queue không được giữ lại chỉ vì chúng persistent hay chưa được xử lý.

**Đây là đặc điểm quan trọng nhất khi quyết định có dùng `autoDelete` hay không:** nếu nghiệp vụ bắt buộc xử lý mọi message sau một đợt consumer mất kết nối, queue tự xóa thường **không phù hợp**.

## 3. So sánh `autoDelete`, `exclusive`, `durable` và TTL

Những tùy chọn sau giải quyết các câu hỏi khác nhau, dù thường xuất hiện cạnh nhau trong lệnh `queueDeclare`.

| Cấu hình | Quyết định điều gì? | Khi nào queue bị xóa? |
| --- | --- | --- |
| `autoDelete=true` | Queue phụ thuộc vào **vòng đời consumer** | Sau khi **consumer cuối cùng** rời queue đã từng có consumer |
| `exclusive=true` | Queue chỉ được dùng bởi connection đã khai báo nó | Queue bị xóa khi **connection khai báo** đóng/mất |
| `durable=true` | Định nghĩa queue được thiết kế tồn tại qua broker restart | **Không phải** điều kiện xóa; không ngăn auto-delete |
| `x-expires` / queue TTL | Queue hết hạn nếu **không được sử dụng** trong thời gian cấu hình | Sau khoảng unused phù hợp điều kiện expiry |
| `x-message-ttl` / message TTL | **Message** quá hạn trong queue | Message hết hạn; **queue không vì thế bị xóa** |
| `queueDelete(...)` | Ứng dụng/đơn vị vận hành chủ động xóa queue | Khi yêu cầu xóa được broker chấp nhận |

### 3.1. `autoDelete` khác `exclusive`

Một queue **exclusive** gắn với **connection khai báo queue**: chỉ connection này được sử dụng queue; broker xóa queue khi connection đó mất, **kể cả queue chưa từng có consumer**. Trong khi đó, queue **auto-delete nhưng không exclusive** có thể được nhiều connection dùng và chỉ tự xóa sau khi consumer cuối cùng rời đi.

Ví dụ:

```java
// (A) Non-exclusive auto-delete classic queue:
channel.queueDeclare("demo.transient", false, false, true, null);

// (B) Exclusive, auto-delete classic queue:
channel.queueDeclare("", false, true, true, null);
```

Với (A), nếu chưa bao giờ gọi `basic.consume`, `autoDelete` **không tự dọn queue**. Với (B), queue bị xóa khi connection khai báo đóng nhờ **exclusive**, kể cả không có consumer nào. Cả hai ví dụ đều khai báo `durable=false` vì đây là queue tạm.

Không dùng exclusive queue để cho consumer ở connection khác cùng đọc; broker có thể trả lỗi **`RESOURCE_LOCKED`**, đóng channel của thao tác truy cập không hợp lệ.

### 3.2. `durable` không phải công tắc “giữ lại mọi dữ liệu”

`durable=true` liên quan đến khả năng tồn tại của **định nghĩa queue** qua broker restart. Nếu một classic queue được cấu hình `durable=true` và `autoDelete=true`, điều kiện consumer cuối cùng vẫn có thể khiến queue bị xóa. Tổ hợp này thường **khó phù hợp về mặt ý nghĩa nghiệp vụ**: durable để sống qua restart nhưng lại tự xóa khi không còn consumer.

**Quorum queue** được thiết kế để tồn tại bền vững, dùng replication và **không hỗ trợ `exclusive` hoặc `auto-delete`** như classic queue tạm thời. Không nên lấy ví dụ cấu hình queue tạm rồi thêm `x-queue-type=quorum` với kỳ vọng có cùng vòng đời. Với tác vụ quan trọng, chọn queue durable/quorum và chính sách consumer ACK, publisher confirm, retry/DLQ phù hợp.

### 3.3. Khi nào cần `x-expires`?

Queue chưa từng có consumer không tự xóa chỉ vì `autoDelete=true`. Nếu ứng dụng tạo queue rồi không bao giờ subscribe do lỗi workflow, queue có thể tồn tại ngoài ý muốn. **Queue TTL (`x-expires`)** hữu ích khi cần dọn queue **không được sử dụng** sau một khoảng thời gian, ngay cả khi queue chưa từng có consumer.

RabbitMQ coi queue là *unused* theo quy tắc expiry riêng, bao gồm việc không có consumer và không có các thao tác sử dụng như redeclare hoặc `basic.get` trong khoảng thời gian. Truy cập/khai báo lại có thể làm thời điểm hết hạn được tính lại. **Không** suy luận từ `x-expires` rằng message sẽ sống đúng từng ấy thời gian.

```java
// Chỉ là ví dụ cấu hình thời gian 60 giây cho queue test.
channel.queueDeclare(
    "demo.expiring",
    false, false, false,
    java.util.Map.of("x-expires", 60_000L));
```

Đối với môi trường production, cân nhắc quản lý TTL qua policy khi thích hợp để giảm nguy cơ xung đột arguments; kiểm tra tính tương thích theo loại queue và phiên bản RabbitMQ.

## 4. Khi nào nên dùng auto-delete queue?

### 4.1. Queue phiên làm việc hoặc kết nối tạm thời

Ứng dụng WebSocket có thể có một queue nhận thông báo **chỉ có giá trị khi một phiên online**, sau đó chuyển tới client. Queue tạm có thể tự dọn khi consumer của phiên rời đi; nhưng hệ thống phải chấp nhận **không giữ thông báo khi người dùng offline**.

Nếu thông báo cần tồn tại để đọc lại khi offline, nên lưu trạng thái vào database hoặc queue durable theo thiết kế, không coi auto-delete là cơ chế hộp thư bền vững.

### 4.2. Queue test hoặc subscriber ngắn hạn

Một công cụ phát triển tạm bind queue riêng vào `fanout exchange` để quan sát event. Khi công cụ dừng và consumer cuối rời đi, queue tự bị xóa, giúp tránh lưu những message không còn người xem.

### 4.3. Các luồng request–reply tạm, có giới hạn

Một requestor có thể tạo queue phản hồi riêng và subscribe trong thời gian chờ kết quả. Queue tạm có thể dùng `exclusive`/`autoDelete` nhưng phải kiểm soát vòng đời connection, timeout và trường hợp reply đến muộn.

Với RabbitMQ, **direct reply-to** (`amq.rabbitmq.reply-to`) có thể là lựa chọn khác để tránh tạo một queue tạm cho từng lời gọi RPC, nếu chấp nhận đặc tính delivery và cơ chế hỗ trợ của nó. Không nên triển khai request–reply qua queue chỉ vì muốn né API đồng bộ nếu nghiệp vụ cần phản hồi tức thời và sự đơn giản quan trọng hơn.

### 4.4. Khi nào không nên dùng?

Không nên chọn auto-delete cho những queue có yêu cầu:

- **Không mất việc khi toàn bộ consumer tạm ngừng** do deploy, bảo trì, sự cố mạng hoặc autoscaling về 0.
- **Duy trì backlog** để xử lý sau khi downstream hồi phục.
- **Đảm bảo tiêu thụ event quan trọng** như thanh toán, cập nhật tồn kho, đối soát hay phát hành hóa đơn.
- **Retry/redrive** sau nhiều giờ hoặc nhiều ngày, kể cả lúc không có consumer hoạt động.
- **Lưu dữ liệu** cần audit, retention dài hạn hoặc replay; loại queue/stream và nơi lưu dữ liệu cần được chọn theo yêu cầu riêng.

Đối với các nhu cầu này, hãy ưu tiên queue bền vững thích hợp và định nghĩa SLA, publisher confirms, consumer acknowledgements, DLQ và idempotency rõ ràng.

## 5. Thực hành với RabbitMQ Java client

Ví dụ sau minh họa **auto-delete thuần túy**, không dựa vào `exclusive`: dùng một **classic queue không durable, không exclusive, có `autoDelete=true`**, cho một consumer đăng ký, nhận message rồi chủ động cancel. Sau khi consumer cuối cùng rời đi, broker có thể tự xóa queue.

### 5.1. Tạo một queue tự đặt tên bởi broker

Trong Java client, chữ ký quen thuộc là:

```java
AMQP.Queue.DeclareOk declareOk = channel.queueDeclare(
        "",       // Tên rỗng => broker sinh tên mới
        false,    // durable
        false,    // exclusive
        true,     // autoDelete
        null);    // arguments
String queueName = declareOk.getQueue();
```

Đoạn khai báo sử dụng **`exclusive=false`** để nếu queue biến mất sau consumer cuối cùng thì có thể xác định nguyên nhân là **auto-delete**. Tên rỗng `""` khiến broker cấp tên duy nhất, thường dạng `amq.gen-...`, phù hợp với queue tạm; các component cần biết tên phải lấy nó từ kết quả khai báo. Không mã hóa cứng một tên queue `amq.gen-...` được tạo ở phiên trước.

### 5.2. Chương trình Java minh họa toàn bộ vòng đời

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class AutoDeleteQueueDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection =
                     factory.newConnection("auto-delete-lab");
             Channel topology = connection.createChannel();
             Channel consumerChannel = connection.createChannel();
             Channel publisherChannel = connection.createChannel()) {

            topology.exchangeDeclare(
                    "demo.events", BuiltinExchangeType.FANOUT, true);

            String queue = topology
                    .queueDeclare("", false, false, true, null)
                    .getQueue();
            topology.queueBind(queue, "demo.events", "");
            System.out.println("Temporary queue: " + queue);

            CountDownLatch received = new CountDownLatch(1);
            String consumerTag = consumerChannel.basicConsume(
                    queue,
                    false, // manual consumer acknowledgement
                    (tag, delivery) -> {
                        String text = new String(
                                delivery.getBody(), StandardCharsets.UTF_8);
                        System.out.println("Received: " + text);
                        consumerChannel.basicAck(
                                delivery.getEnvelope().getDeliveryTag(),
                                false);
                        received.countDown();
                    },
                    tag -> System.out.println(
                            "Consumer cancelled by broker: " + tag));

            publisherChannel.basicPublish(
                    "demo.events",
                    "",
                    null,
                    "demo-message".getBytes(StandardCharsets.UTF_8));

            if (!received.await(5, TimeUnit.SECONDS)) {
                System.out.println("No delivery received within 5 seconds");
            }

            // Sau khi consumer cuối bị hủy, queue đủ điều kiện auto-delete.
            consumerChannel.basicCancel(consumerTag);
            System.out.println("Cancelled last consumer of " + queue);
        }
    }
}
```

**Phân tích:**

1. `exchangeDeclare` đảm bảo exchange `demo.events` tồn tại, còn `queueDeclare` tạo queue tạm.
2. `queueBind` đặt đường route từ fanout exchange đến queue.
3. `basicConsume` tạo **consumer đầu tiên**, đáp ứng điều kiện “queue đã từng có consumer”.
4. `basicPublish` chuyển một message qua exchange. Consumer nhận, xử lý và **`basicAck`** một delivery.
5. `basicCancel(consumerTag)` hủy consumer. Vì queue không có consumer thứ hai nên broker có thể **auto-delete** nó.
6. Đóng connection cuối chương trình để giải phóng tài nguyên, nhưng queue trong ví dụ này **không exclusive**; sự kiện kích hoạt auto-delete là consumer cuối rời queue.

`basicAck` trong ví dụ **không xóa queue**; chỉ xác nhận delivery. Queue vẫn còn khi consumer còn đăng ký, ngay cả khi không còn message nào. `basicCancel` là thao tác ở mức consumer, không phải xác nhận message.

Đoạn minh họa dùng ba channel riêng để tách khai báo, publish và consumer callback; **không chia sẻ một channel tùy tiện giữa các luồng**. Chương trình thử có thời gian chờ ngắn để tránh chờ vô hạn. Nếu muốn quan sát trạng thái queue đang có consumer trên Management UI, có thể đặt breakpoint trước `basicCancel` trong môi trường phát triển.

**Giới hạn:** code chưa cấu hình TLS, publisher confirms, mandatory returns, retry hoặc error handling để dùng trong sản xuất. Đối với một queue được phép mất khi consumer cuối rời đi, những cơ chế tin cậy của publisher vẫn có ý nghĩa nhưng **không biến queue thành nơi lưu công việc lâu dài**.

### 5.3. Nếu có hai consumer trên cùng queue?

Giả sử `consumerChannel1` và `consumerChannel2` đã đăng ký cùng một queue **non-exclusive**:

```text
T0: queueDeclare(autoDelete=true), consumers=0
T1: basicConsume(A), consumers=1
T2: basicConsume(B), consumers=2
T3: basicCancel(A), consumers=1  -> queue vẫn tồn tại
T4: basicCancel(B), consumers=0  -> queue đủ điều kiện tự xóa
```

Hai consumer đọc **cạnh tranh** trên cùng queue: mỗi delivery thường được giao cho một consumer trong nhóm, không phải tự động nhân bản cho cả hai. Để fanout cùng sự kiện đến hai nhóm độc lập, mỗi nhóm cần queue riêng bind cùng exchange.

### 5.4. Kiểm tra queue còn tồn tại sau cancellation

Một cách kiểm tra trên channel **mới**:

```java
try (Channel probe = connection.createChannel()) {
    probe.queueDeclarePassive(queueName);
    System.out.println("Queue vẫn tồn tại");
} catch (java.io.IOException exception) {
    // Nếu broker trả 404 NOT_FOUND thì queue đã biến mất;
    // cần phân biệt 404 với lỗi mạng/quyền trước khi kết luận.
}
```

**Chú ý:** một `queueDeclarePassive` trên queue không còn tồn tại thường gây **`404 NOT_FOUND` và đóng probe channel**, nên không thử trên channel publisher/consumer chính. Việc auto-delete và kiểm tra diễn ra bất đồng bộ; ngay sau cancellation có thể có khác biệt nhỏ về thời điểm quan sát. Trong chương trình kiểm thử, kiểm tra sau khi broker đã xử lý sự kiện; trong production không nên polling liên tục để dựa vào trạng thái vừa xóa.

## 6. Ví dụ Spring AMQP: `AnonymousQueue` cho subscriber tạm

Với Spring AMQP, **`AnonymousQueue`** là một cách khai báo classic queue tạm với các thuộc tính thường được sử dụng:

- `durable=false`;
- `exclusive=true`;
- `autoDelete=true`;
- tên **được Spring tạo** (dựa trên tên ngẫu nhiên), khác với cách Java client gọi `queueDeclare("")` để **broker tự đặt tên**.

Một subscriber chỉ sống trong vòng đời ứng dụng có thể được cấu hình như sau:

```java
import org.springframework.amqp.core.AnonymousQueue;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.FanoutExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TemporarySubscriptionTopology {

    @Bean
    FanoutExchange applicationEvents() {
        return new FanoutExchange("application.events", true, false);
    }

    @Bean
    AnonymousQueue sessionUpdatesQueue() {
        return new AnonymousQueue();
    }

    @Bean
    Binding sessionUpdatesBinding(
            AnonymousQueue sessionUpdatesQueue,
            FanoutExchange applicationEvents) {
        return BindingBuilder.bind(sessionUpdatesQueue)
                .to(applicationEvents);
    }
}
```

Listener:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SessionUpdateConsumer {

    @RabbitListener(queues = "#{sessionUpdatesQueue.name}")
    public void onEvent(String payload) {
        System.out.println("Temporary event: " + payload);
        // Listener container ack theo chế độ đã cấu hình.
    }
}
```

Trong ứng dụng Spring Boot có Spring AMQP được cấu hình đầy đủ, **`RabbitAdmin`** thường đảm nhiệm tự khai báo queue, exchange và binding do ứng dụng quản lý, tùy phiên bản và auto-configuration. Bean có tên `sessionUpdatesQueue` cần được Spring nhìn thấy trong cùng application context và listener container phải dùng đúng ConnectionFactory/vhost.

**Vì sao `AnonymousQueue` phù hợp cho subscriber tạm?** Khi connection sở hữu exclusive queue đóng, RabbitMQ xóa queue; khi consumer cuối rời queue, `autoDelete` cũng có thể kích hoạt xóa. Cả hai cơ chế đều hướng đến vòng đời tạm thời.

**Điểm dễ nhầm với Spring:** với `@RabbitListener`, chế độ `AcknowledgeMode.AUTO` thông thường nghĩa là **Spring container ACK sau khi listener xử lý thành công**, không phải AMQP `autoAck=true` (ack ngay lúc delivery). Acknowledgement quyết định vòng đời message; **việc listener bị stop/cancel mới liên quan auto-delete**.

### Listener container bị dừng có đồng nghĩa queue biến mất mãi mãi?

Không nhất thiết. Nếu queue auto-delete khi consumer cuối bị dừng, nó có thể được **khai báo lại** khi ứng dụng/container hoặc `RabbitAdmin` khởi động lại theo cấu hình. Nếu quá trình recovery không khai báo lại queue và binding, listener có thể gặp lỗi `NOT_FOUND` khi bắt đầu consume.

Do đó phải hiểu **nguồn quản lý topology** của ứng dụng, hành vi reconnect của phiên bản Spring AMQP và việc có nhiều admin/connection factory. Không chỉ nhìn danh sách queue trong Management UI ở một thời điểm rồi suy ra toàn bộ quy trình đã ổn định.

### Nếu muốn tách biệt vòng đời consumer mà không dùng exclusive?

Có thể khai báo `Queue` thường với `durable=false`, `exclusive=false`, `autoDelete=true`:

```java
@Bean
org.springframework.amqp.core.Queue sharedTemporaryQueue() {
    return new org.springframework.amqp.core.Queue(
            "demo.shared-temp", false, false, true);
}
```

Ở đây nhiều connection có thể subscribe cùng queue; queue chỉ bị auto-delete khi **tất cả consumer** đã ngừng. Không dùng tên tĩnh `demo.shared-temp` chung cho các bản deploy độc lập nếu các instance thực sự cần queue phiên riêng, vì nhiều instance có thể vô tình cạnh tranh tiêu thụ hoặc va chạm với vòng đời xóa/tạo lại.

## 7. Sự cố, reconnect và race condition thường gặp

### 7.1. Rolling deployment và autoscaling về 0

Một nhóm consumer đang dùng **một queue `autoDelete=true`**. Trong lúc rolling deployment, tất cả consumer của phiên cũ có thể dừng **trước khi** consumer phiên mới kịp đăng ký. RabbitMQ nhìn thấy consumer count trở về 0, đáp ứng điều kiện auto-delete và xóa queue, kể cả các message chưa kịp xử lý.

```mermaid
sequenceDiagram
    participant P as Publisher
    participant Q as Queue autoDelete
    participant A as Consumer pod A
    participant B as Consumer pod B mới
    A->>Q: basic.consume
    P->>Q: Message 1, 2, 3
    A->>Q: basic.cancel / đóng connection
    Note over Q: Consumer cuối đã rời queue
    Q-->>Q: Tự xóa queue và bindings
    B->>Q: basic.consume(queue cũ)
    Q-->>B: 404 NOT_FOUND nếu chưa được khai báo lại
```

Sơ đồ chỉ minh họa một **thứ tự có thể xảy ra**. Nếu pod B đã đăng ký trước khi pod A rời đi, queue non-exclusive vẫn có consumer và chưa thỏa điều kiện auto-delete. Nhưng không nên dựa vào thứ tự thời gian mong manh giữa các pod để bảo đảm dữ liệu bắt buộc xử lý.

**Lựa chọn theo yêu cầu nghiệp vụ:** nếu cần giữ backlog qua redeploy, **không sử dụng auto-delete queue**. Nếu message thực sự chỉ có giá trị trong một phiên, cho phép queue mới có tên mới ở phiên kế tiếp và xác định rõ hành vi đối với message cũ.

### 7.2. Queue auto-delete và consumer reconnect quá nhanh

Khi connection mất, broker có thể chưa phát hiện ngay; khi phát hiện, consumer cuối bị xóa và queue được auto-delete. Client kết nối lại đúng lúc queue cũ đang bị xóa hoặc vừa được xóa, dẫn tới race:

- Client cố `basic.consume` vào queue cũ nhưng broker trả **`404 NOT_FOUND`**.
- Client cố redeclare queue **cùng tên** trong lúc vòng đời xóa cũ chưa hoàn tất, gây xung đột tài nguyên/thời điểm hoặc lỗi topology.
- Nếu queue là **exclusive**, consumer ở connection mới có thể gặp **`RESOURCE_LOCKED`** khi queue thuộc connection cũ chưa được broker giải phóng.
- Topology đã được tạo lại nhưng thiếu **binding**, nên publisher gửi message mà queue không nhận được.

**Giải pháp thực hành:** với queue tạm riêng theo connection/phiên, nên dùng **tên do broker cấp** hoặc tên mới có phạm vi phiên, rồi khai báo lại **exchange → queue → binding → consumer** theo đúng thứ tự khi reconnect. Với Spring AMQP, dùng `AnonymousQueue`/`RabbitAdmin` và kiểm thử cơ chế khai báo lại ở phiên bản client đang chạy. Không mặc định rằng client tự reconnect sẽ tự khôi phục **mọi topology** trong mọi cấu hình.

### 7.3. Consumer chưa bao giờ đăng ký

Quá trình triển khai tạo `autoDelete=true` queue rồi lỗi trước `basic.consume` (ví dụ quyền `read` bị từ chối). Queue có thể **tồn tại mãi** vì chưa từng có consumer. Đây không phải bug mà là đúng điều kiện auto-delete.

Nếu tình huống này có thể xảy ra thường xuyên, kết hợp:

- Một queue có **`exclusive=true`** nếu chỉ phục vụ một connection, để tự dọn khi connection bị đóng.
- **`x-expires`** nếu cần tự dọn queue không dùng sau khoảng thời gian.
- Theo dõi và dọn queue được khai báo nhưng không có consumer theo một quy trình quản trị an toàn.
- Sửa lỗi bootstrap để không tạo số lượng lớn queue tạm rồi bỏ dở.

### 7.4. Publisher gửi khi queue vừa bị xóa

Khi queue auto-delete, những binding gắn với queue được loại bỏ. Publisher vẫn có thể gửi vào **exchange còn tồn tại** nhưng message không còn được định tuyến đến queue đó.

Nếu publisher bật **`mandatory=true`**, có thể nhận **`basic.return`** đối với message không định tuyến được. Khi không có tuyến phù hợp và `mandatory=false`, message có thể bị loại bỏ mà publisher vẫn nhận **publisher confirm ACK** cho việc broker xử lý publish. Vì vậy cần phân biệt:

1. **Exchange tồn tại:** chưa đủ để biết có queue đích.
2. **Publisher confirm:** broker xác nhận publish theo hợp đồng của nó; không có nghĩa consumer đã nhận/xử lý.
3. **Returned message:** giúp phát hiện một số trường hợp không thể route tới queue.
4. **Consumer ACK:** xác nhận việc xử lý một delivery, không làm queue tạm trở thành bền vững.

Nếu sử dụng alternate exchange, message unroutable có thể được định tuyến sang luồng dự phòng theo topology; không nên dựa vào nó để thay thế việc quản lý vòng đời queue và kiểm tra chính sách nghiệp vụ.

### 7.5. Mất consumer khi còn message chưa ACK

Một consumer có thể đã nhận delivery nhưng chưa gửi `basic.ack`. Nếu consumer cuối ngắt connection, queue auto-delete có thể biến mất **cùng các message chưa hoàn tất**, thay vì giữ lại để worker mới nhận tiếp. Với queue durable thông thường, message chưa ack có thể được requeue/redeliver sau khi consumer mất; **không áp dụng giả định giữ lại đó** cho một queue đang bị xóa do auto-delete.

**Không coi dead-letter exchange là nơi tự động cứu mọi message khi queue bị xóa.** Việc xóa queue không phải một lý do dead-letter tương đương `basic.reject(requeue=false)`, TTL hoặc vượt giới hạn, và không phải một quy trình chuyển backlog an toàn sang DLQ.

## 8. Phân biệt với xóa queue thủ công

RabbitMQ cũng cung cấp thao tác chủ động **`queueDelete`**, có thể được dùng trong job cleanup khi cần kiểm soát chặt chẽ hơn so với auto-delete:

```java
// Xóa không kèm điều kiện:
channel.queueDelete("demo.shared-temp");

// Chỉ xóa khi không có consumer và queue rỗng theo điều kiện broker:
channel.queueDelete("demo.shared-temp", true, true);
```

Với overload thứ hai, các tham số lần lượt là **`ifUnused`** (không còn consumer) và **`ifEmpty`** (queue rỗng theo điều kiện của broker). Nếu điều kiện không thỏa, broker từ chối thao tác; ứng dụng phải xử lý lỗi và trạng thái channel theo giao thức. Các cờ này **không tự bật** khi khai báo `autoDelete=true`.

| Tiêu chí | Auto-delete | Queue delete có điều kiện |
| --- | --- | --- |
| Ai kích hoạt? | Broker theo vòng đời consumer | Ứng dụng hoặc người vận hành |
| Có cần ứng dụng gọi delete? | Không | Có |
| Xét queue còn message không? | **Không** | Có thể bật `ifEmpty` |
| Xét còn consumer không? | Sau **consumer cuối cùng đã từng tồn tại** bị hủy | Có thể bật `ifUnused` |
| Phù hợp | Queue/session tạm được phép tự dọn | Cleanup có chủ đích, cần kiểm tra điều kiện |

`ifUnused` và `ifEmpty` vẫn chỉ là **điều kiện tại broker ở thời điểm thao tác**; chúng không biết batch publisher nào đang định gửi vào queue sau đó hoặc yêu cầu lưu trữ của nghiệp vụ. Không tự động xóa các queue production chỉ vì thấy `consumers=0`.

## 9. Quan sát auto-delete queue trong RabbitMQ Management

Để kiểm chứng chính xác, hãy theo dõi **queue definition**, **số consumer** và **thời điểm queue biến mất**:

1. Mở **RabbitMQ Management UI**, chọn đúng vhost.
2. Vào **Queues and Streams** (tên màn hình tùy phiên bản), tìm queue thử.
3. Mở chi tiết, đọc cờ `Durable`, `Auto-delete`, `Exclusive`, `Arguments` và số consumer.
4. Khi consumer A và B còn hoạt động, xác minh consumer count lớn hơn 0.
5. Hủy A, kiểm tra vẫn còn B và queue vẫn hiện diện.
6. Hủy B, quan sát queue auto-delete sau khi broker xử lý cancellation.
7. Kiểm tra binding từ exchange đến queue đã được loại bỏ; xác minh publisher đến exchange tương ứng có còn route tới queue khác hay không.

### CLI để kiểm tra từ môi trường được cấp quyền

```bash
rabbitmqctl list_queues -p / \
  name type durable auto_delete exclusive consumers \
  messages_ready messages_unacknowledged
```

Đây là lệnh minh họa cho shell hỗ trợ dấu nối dòng `\`. Trong PowerShell, có thể đặt **toàn bộ tham số trên một dòng**:

```text
rabbitmqctl list_queues -p / name type durable auto_delete exclusive consumers messages_ready messages_unacknowledged
```

CLI và cột được hỗ trợ phụ thuộc phiên bản RabbitMQ. Lệnh chỉ đọc metadata và thống kê hiện tại; **không thể** tự chứng minh queue đã từng có consumer trước đó chỉ từ một ảnh chụp `consumers=0`. Để xác minh vòng đời, cần log/timeline của consumer, hoạt động tạo queue và sự kiện đóng connection.

### Management HTTP API

Khi Management Plugin được bật và tài khoản có quyền phù hợp, có thể xem thông tin queue:

```http
GET /api/queues/%2F/demo.shared-temp
```

`%2F` là vhost mặc định `/` đã được URL-encode. Với vhost khác, encode đúng tên vhost và queue trong path. JSON của queue có thể có `auto_delete`, `durable`, `exclusive`, `consumers`, `messages_ready` và các trường khác; sự hiện diện của trường phụ thuộc API/version.

**Lưu ý:** `404` từ API hoặc `queueDeclarePassive` sau khi consumer cuối ngừng chỉ nói queue không còn tại thời điểm kiểm tra. Không tự suy luận rằng lý do duy nhất là auto-delete: queue cũng có thể bị xóa thủ công, hết `x-expires` hoặc bị tác động bởi thao tác vận hành khác. Muốn quy nguyên nhân, phải kết hợp cấu hình, log và timeline.

## 10. Hiệu năng, giới hạn tải và bảo mật

Một queue tạm có thể rất nhỏ, nhưng hàng chục nghìn queue tạm vẫn tạo chi phí metadata, RAM, CPU, channel và quản lý binding. Thiết kế **một queue cho mỗi HTTP request** mà không có giới hạn có thể khiến cluster chịu áp lực, ngay cả khi mỗi queue chỉ chứa một message.

- **Giới hạn số queue/connection/channel đồng thời:** theo dõi số lượng và thời gian tồn tại của queue tạm; cân nhắc direct reply-to hoặc queue dùng chung nếu phù hợp ngữ nghĩa.
- **Giới hạn backlog:** queue auto-delete không đảm bảo giới hạn độ dài. Nếu muốn dọn queue không dùng, kết hợp TTL/expiry và giám sát; không tin rằng backlog tự nhỏ đi khi không có consumer.
- **Phân loại message quan trọng:** không đưa lệnh nghiệp vụ bắt buộc hoàn thành vào queue có thể tự biến mất khi consumer cuối ngắt.
- **Theo dõi routing:** bật publisher confirms/mandatory returns phù hợp để phát hiện thiếu queue đích; triển khai idempotency nếu publisher retry khi mất confirm.
- **Phân quyền tối thiểu:** consumer hoặc publisher cần quyền `configure`/`read`/`write` theo topology; không dùng tài khoản quản trị toàn broker cho mỗi session.
- **Bảo vệ kết nối:** sử dụng TLS khi phù hợp, vhost và credential riêng; không nhúng thông tin nhạy cảm vào queue name hoặc routing key.
- **Kiểm tra cluster:** với classic queue tạm, nơi queue được host và lỗi node có thể làm mất queue; **auto-delete không phải cơ chế high availability**. Dùng quorum queue đúng mục đích nếu công việc cần replication, nhưng quorum queue không hỗ trợ auto-delete như classic queue tạm.

Đối với hệ thống nhiều replica, đừng cho các service không liên quan cùng khai báo một **queue auto-delete có tên cố định**. Khi số consumer của nhóm chung giảm về 0, queue có thể biến mất rồi được một replica khác tạo lại, gây mất dữ liệu/routing trong khoảng giao thời.

## 11. Quy trình lựa chọn cấu hình queue

Trước khi viết `queueDeclare(...)`, xác định yêu cầu của dữ liệu và consumer. Có thể dùng cây quyết định sau:

```mermaid
flowchart TD
    A[Queue cần giữ message khi toàn bộ consumer offline?] -->|Có| B["Queue bền vững, không auto-delete"]
    A -->|Không| C[Queue chỉ phục vụ một connection hoặc một phiên?]
    C -->|Có| D["Classic queue tạm: exclusive + autoDelete<br/>tên duy nhất"]
    C -->|Không| E[Queue tạm có thể có nhiều consumer?]
    E -->|Có| F["Classic queue non-exclusive + autoDelete"]
    E -->|Không rõ| G[Thiết kế lại vòng đời trước khi khai báo]
    F --> H[Queue có thể chưa bao giờ có consumer?]
    H -->|Có| I["Cân nhắc x-expires / cleanup"]
    H -->|Không| J["Theo dõi consumer lifecycle"]
```

**Khung lựa chọn nhanh:**

| Yêu cầu | Cấu hình gợi ý | Lưu ý quyết định |
| --- | --- | --- |
| Worker xử lý lệnh thanh toán, tồn kho | Durable queue phù hợp, cân nhắc **quorum**, `autoDelete=false` | Không xóa backlog khi worker ngừng |
| Một subscriber tạm trên một connection | Classic, `durable=false`, `exclusive=true`, `autoDelete=true`, tên duy nhất | Hành vi xóa khi connection mất là mong muốn |
| Nhiều consumer cạnh tranh, chỉ cần dữ liệu lúc nhóm còn online | Classic, `exclusive=false`, `autoDelete=true` | Khi consumer cuối rời, message còn tồn cũng bị mất |
| Tạo queue rồi có khả năng không bao giờ consume | Thêm **`x-expires`** hoặc quy trình cleanup phù hợp | `autoDelete` một mình không xóa queue chưa từng có consumer |
| Cần giữ dữ liệu vài ngày để xử lý lại | Queue/stream phù hợp retention, **không dựa vào auto-delete** | Xác định backup, DLQ/replay và SLA |
| RPC phản hồi ngắn hạn, không cần giữ offline | Cân nhắc **direct reply-to** hoặc reply queue tạm | Không tạo số queue tạm không giới hạn |

Trong nhóm queue tạm, nên thống nhất **ai khai báo, ai bind, ai consume, ai cleanup** và hành vi khi consumer không thể đăng ký. Nếu dữ liệu chỉ có giá trị khi người dùng còn online, queue bị xóa có thể là kết quả đúng. Nếu dữ liệu là lệnh phải xử lý đúng, tự xóa queue là lựa chọn nguy hiểm.

## 12. Bài thực hành: xác minh chính xác lúc queue bị xóa

Thực hiện trong **RabbitMQ development/test** bằng Java client hoặc Management UI, với vhost và quyền riêng. Không sửa queue chứa dữ liệu production.

### Bài 1 – Queue chưa từng có consumer

1. Khai báo classic queue `lab.auto.never` với `durable=false`, `exclusive=false`, `autoDelete=true`.
2. **Không** gọi `basic.consume`.
3. Kiểm tra trong Management UI, chờ một khoảng ngắn và kiểm tra lại.
4. Xác minh queue **không tự xóa chỉ vì `consumers=0`**. Sau bài tập, chủ động xóa queue thử.

**Kết quả mong đợi:** `autoDelete` chỉ xóa queue đã từng có ít nhất một consumer.

### Bài 2 – Consumer cuối cùng rời đi

1. Khai báo `lab.auto.last` với `exclusive=false`, `autoDelete=true`.
2. Mở hai consumer A và B; xác minh `consumers=2`.
3. Hủy A bằng `basic.cancel`; kiểm tra còn một consumer, queue vẫn tồn tại.
4. Hủy B; quan sát queue biến mất sau khi broker xử lý sự kiện.
5. Tạo lại queue test nếu cần để kiểm tra tình huống còn message ở queue.

**Kết quả mong đợi:** chỉ khi **consumer cuối** rời queue mới thỏa điều kiện auto-delete.

### Bài 3 – Queue còn message nhưng vẫn bị auto-delete

1. Khai báo queue auto-delete không exclusive và đăng ký consumer A với prefetch phù hợp.
2. Publish nhiều message, cố ý cho consumer xử lý chậm trong môi trường test để có backlog.
3. Hủy consumer cuối, kiểm tra queue bị xóa **mặc dù có message chờ hoặc delivery chưa hoàn tất**.
4. Kiểm tra việc xóa queue có làm mất đường binding; xác minh không có lời hứa rằng message tồn đọng sẽ được chuyển vào DLQ.

**Kết quả mong đợi:** không có sự bảo đảm giữ backlog sau khi auto-delete; không dùng cách này cho dữ liệu quan trọng.

### Bài 4 – Phân biệt auto-delete và exclusive

1. Khai báo queue A: `exclusive=false`, `autoDelete=true`; không đăng ký consumer.
2. Khai báo queue B: `exclusive=true`, `autoDelete=true`; không đăng ký consumer.
3. Đóng connection khai báo cả hai queue.
4. Xác minh queue B biến mất nhờ **exclusive**; queue A chưa có consumer nên không bị xóa bởi **auto-delete** (nếu không bị cơ chế khác tác động).
5. Dọn queue A bằng thao tác quản trị sau khi kiểm tra đúng vhost.

**Kết quả mong đợi:** `exclusive` và `autoDelete` có điều kiện khác nhau.

### Bài 5 – Reconnect vào tên queue cũ

1. Khai báo queue auto-delete với tên cố định và đăng ký consumer.
2. Mô phỏng dừng consumer cuối, để broker xóa queue.
3. Mở connection mới rồi gọi `basic.consume` vào tên cũ **mà không redeclare**; ghi nhận `404 NOT_FOUND` và channel đóng.
4. Tạo channel mới, redeclare đúng queue/binding, subscribe lại và xác minh hoạt động.
5. Lặp với queue **server-named** để so sánh cách nhận queue name mới sau reconnect.

**Kết quả mong đợi:** recovery cần quản lý cả queue, binding, consumer và việc tạo tên mới, không chỉ nối lại TCP.

### Bài 6 – Publisher gửi khi không còn queue đích

1. Tạo exchange test và bind một auto-delete queue vào exchange.
2. Hủy consumer cuối khiến queue biến mất; giữ exchange tồn tại.
3. Publisher gửi một message với routing key trước đó.
4. So sánh khi `mandatory=true` (phát hiện unroutable qua return callback) và khi tắt mandatory.
5. Nếu dùng publisher confirms, giải thích vì sao confirm ACK **không có nghĩa một consumer đã nhận message**.

**Kết quả mong đợi:** xóa queue làm mất tuyến binding; xác nhận publisher và routing cần theo dõi riêng.

### Các câu hỏi ôn tập

1. Tại sao queue có `autoDelete=true` nhưng không có consumer nào vẫn có thể tồn tại?
2. Hai consumer đang đọc một queue; một consumer mất kết nối. Queue có tự xóa không?
3. Hành động `basic.ack` message cuối cùng có xóa auto-delete queue không?
4. Khác biệt quan trọng nhất giữa exclusive queue và auto-delete queue là gì?
5. Nếu tất cả consumer bị scale xuống 0 trong 30 phút, loại queue nào nên được dùng để giữ lệnh bắt buộc xử lý?
6. Điều gì xảy ra với message chưa xử lý khi queue tự xóa? DLX có tự động cứu được toàn bộ message đó không?
7. Vì sao client-named auto-delete queue có thể gặp race khi reconnect? Server-named queue giúp ích ra sao?
8. `x-message-ttl` và `x-expires` ảnh hưởng đến đối tượng nào?
9. Vì sao một publisher vẫn có thể nhận confirm ACK sau khi queue đích đã biến mất?
10. RabbitAdmin/Spring AMQP có thể làm gì khi listener container khởi động lại sau khi queue bị xóa?

**Đáp án gợi ý:** (1) chưa từng có consumer; (2) không nếu consumer còn lại vẫn đăng ký; (3) không, ACK là của message; (4) exclusive gắn với connection khai báo, auto-delete gắn với consumer cuối; (5) durable, không auto-delete; (6) có thể mất, xóa queue không phải dead-letter bình thường; (7) queue cũ đang xóa, tạo tên mới và bind lại; (8) message và queue; (9) confirm khác thông báo unroutable/consumer ACK; (10) có thể khai báo lại topology tùy cấu hình.

## 13. Checklist trước khi dùng auto-delete trong hệ thống thật

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| Message có được phép mất khi consumer cuối rời queue? | **Có** và được nghiệp vụ chấp nhận |
| Đã phân biệt `autoDelete`, `exclusive` và `x-expires`? | Có; không dùng nhầm “queue rỗng” với “không còn consumer” |
| Queue có thể chưa từng có consumer? | Đã có cleanup hoặc expiry nếu cần |
| Có nguy cơ rolling deploy làm consumer count về 0? | Đã chấp nhận hoặc thiết kế queue bền vững |
| Queue có cần chia sẻ giữa nhiều connection? | Nếu có, không khai báo exclusive |
| Queue name có thể trùng giữa các phiên/reconnect? | Dùng server-named hoặc tên duy nhất và quy trình redeclare |
| Exchange/binding được khôi phục cùng queue? | Có; đã kiểm thử recovery và thời gian không route |
| Publisher có nhận biết thiếu queue đích? | Sử dụng mandatory returns/confirm và kiểm tra topology phù hợp |
| Có theo dõi số queue tạm, consumer, backlog và orphan? | Có, cả trong cluster |
| Đã thử consumer crash, connection loss và autoscale 0? | Có, trên môi trường thử nghiệm |

## 14. Ghi nhớ

**`autoDelete=true` trên classic queue chỉ thực sự dẫn đến xóa tự động khi consumer cuối cùng bị hủy sau khi queue đã từng có consumer.** Đây là quy tắc theo **vòng đời consumer**, hoàn toàn độc lập với việc queue rỗng, message được ACK hay publisher còn hoạt động. Nếu consumer chưa từng đăng ký, `autoDelete` một mình không tự dọn queue; nếu cần, hãy sử dụng `exclusive`, `x-expires` hoặc cleanup có kiểm soát theo mục đích.

Queue tạm phù hợp với phiên làm việc, subscriber thử nghiệm và một số luồng phản hồi ngắn hạn **được phép mất dữ liệu khi kết nối chấm dứt**. Với công việc phải xử lý đầy đủ khi consumer offline, hãy dùng queue bền vững, cân nhắc quorum queue, publisher confirms, consumer acknowledgements, idempotency, retry/dead-letter và khả năng chịu tải phù hợp. **Đừng coi auto-delete là chính sách lưu trữ hay cơ chế bảo đảm giao nhận message.**

### Tài liệu tham khảo

- [RabbitMQ – Queues](https://www.rabbitmq.com/docs/queues): lifecycle, exclusive/auto-delete queues và queue properties.
- [RabbitMQ – Consumers](https://www.rabbitmq.com/docs/consumers): consumer registration, cancellation và acknowledgement.
- [RabbitMQ – Time-To-Live and Expiration](https://www.rabbitmq.com/docs/ttl): khác biệt giữa message TTL và queue expiration.
- [RabbitMQ – Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): queue bền vững, quorum và các giới hạn thuộc tính.
- [RabbitMQ – Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): các xác nhận ở hai chặng.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `AnonymousQueue`, `RabbitAdmin`, exchange, queue và binding declarations.
