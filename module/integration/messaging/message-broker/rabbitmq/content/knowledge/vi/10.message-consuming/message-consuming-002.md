# `basic.get` và những giới hạn của việc lấy từng thông điệp trong RabbitMQ

## 1. Mục tiêu bài học

Trong chương **Nhận thông điệp**, người học thường gặp hai cách tiêu thụ message bằng **AMQP 0-9-1**:

- **`basic.get`**: ứng dụng **chủ động hỏi broker một lần** xem queue có thông điệp sẵn sàng hay không, rồi nhận tối đa **một** thông điệp.
- **`basic.consume`**: ứng dụng **đăng ký một consumer tồn tại lâu dài**; broker chủ động đẩy delivery tới consumer khi message sẵn sàng và còn khả năng nhận.

Cả hai có thể dùng acknowledgements. Tuy nhiên, `basic.get` **không phải phiên bản đơn giản của `basic.consume` để chạy vòng lặp vô hạn trong production**. Nó tạo thêm một lượt request–response cho từng lần lấy, đặc biệt tốn tài nguyên khi queue thường xuyên rỗng. RabbitMQ khuyến nghị ưu tiên **long-lived consumers** cho phần lớn workload.

Bài nằm trong module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`: xây dựng hệ thống nhắn tin bất đồng bộ với exchange, queue, binding, routing và Java/Spring AMQP, kết hợp publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cụm.

Sau bài học, bạn có thể:

1. Diễn giải `basic.get`, `basic.get-ok` và `basic.get-empty` theo sơ đồ trình tự.
2. Sử dụng `Channel#basicGet(queue, autoAck)`, đọc `GetResponse` và xử lý trường hợp trả về `null`.
3. Chọn automatic hoặc manual acknowledgement, dùng `basicAck`/`basicNack` đúng delivery tag và channel.
4. Phân tích giới hạn về latency, throughput, busy polling, empty polls, thứ tự delivery và khả năng mở rộng.
5. Giải thích vì sao **QoS prefetch không áp dụng cho `basic.get`**, kể cả khi đặt `autoAck=false`.
6. So sánh `basic.get` với `basic.consume` và Spring AMQP `RabbitTemplate.receive` / `@RabbitListener`.
7. Thiết kế thí nghiệm, quan sát các chỉ số broker, và chọn phương án phù hợp khi xây dựng consumer tin cậy.

> **Phạm vi:** Bài tập trung vào RabbitMQ **AMQP 0-9-1**. Một số API của Stream Protocol, MQTT hoặc AMQP 1.0 không có thao tác tương đương theo từng field, nên không sử dụng lẫn ngữ nghĩa.

## 2. Hiểu nhanh: `basic.get` hoạt động thế nào?

Giả sử publisher gửi một event `order.created.v1` qua exchange `orders.events` và binding đưa event tới queue `billing.orders.q`. Một worker Java muốn lấy một message để xử lý ngay tại thời điểm được yêu cầu.

Luồng `basic.get`:

```mermaid
sequenceDiagram
    participant W as Java worker
    participant B as RabbitMQ broker
    participant Q as billing.orders.q
    W->>B: basic.get(queue="billing.orders.q", noAck=false)
    B->>Q: Kiểm tra message Ready
    alt Có một message Ready
        Q-->>B: Lấy một message
        B-->>W: basic.get-ok + envelope/properties/body
        Note over W: Xử lý và commit nghiệp vụ
        W->>B: basic.ack(deliveryTag)
    else Không có message Ready
        B-->>W: basic.get-empty
        Note over W: Java client trả về null
    end
```

**Mỗi lần gọi tương ứng một câu hỏi đồng bộ.** Broker không giữ một `basic.get` đang chờ cho đến khi có message mới. Nếu lúc kiểm tra queue rỗng, broker trả về `basic.get-empty` ngay; ứng dụng muốn kiểm tra tiếp **phải gửi một lời gọi mới**.

Kết quả:

| Phía broker | Phía RabbitMQ Java client | Ý nghĩa |
| --- | --- | --- |
| `basic.get-ok`, kèm message | `GetResponse` khác `null` | Đã lấy được **một** delivery |
| `basic.get-empty` | `null` | Tại thời điểm kiểm tra, không có message sẵn sàng để lấy |
| Queue không tồn tại trong vhost | Exception/protocol error, channel thường bị đóng | **Không giống** queue trống |
| Connection lỗi, channel đóng hoặc broker không phản hồi | Exception/timeout tùy trường hợp | Trạng thái giao nhận có thể chưa chắc chắn |

Nếu message nằm trong trạng thái **Unacked** ở một consumer khác, nó không còn là message Ready cho một lời gọi `basic.get` mới. Vì vậy `null` **không chứng minh mọi message đã được xử lý xong**.

### Một phép gọi, một message

```java
GetResponse response = channel.basicGet("billing.orders.q", false);
```

- Tham số đầu là **tên queue** trong vhost mà connection đang dùng, không phải tên exchange.
- Tham số thứ hai là `autoAck`. Với `false`, cần xác nhận hoặc từ chối delivery sau đó.
- Kết quả là **tối đa một** message, hoặc `null`.
- Không có `consumerTag` cho một subscription dài hạn, vì `basic.get` không đăng ký consumer.
- Message nhận được có **body, BasicProperties và Envelope**, tương tự nhiều thông tin có được từ delivery của `basic.consume`.

Không gọi `basic.get` trực tiếp trên exchange hoặc với routing key. Routing xảy ra **trước đó**, lúc publisher đưa message tới exchange và broker chọn queue qua binding.

## 3. `GetResponse` chứa những gì?

Khi có message, RabbitMQ Java client trả về `com.rabbitmq.client.GetResponse`.

```java
GetResponse response = channel.basicGet("billing.orders.q", false);

if (response == null) {
    System.out.println("Không có message Ready lúc này");
} else {
    byte[] body = response.getBody();
    AMQP.BasicProperties properties = response.getProps();
    Envelope envelope = response.getEnvelope();
    int remaining = response.getMessageCount();

    System.out.println("messageId=" + properties.getMessageId());
    System.out.println("type=" + properties.getType());
    System.out.println("exchange=" + envelope.getExchange());
    System.out.println("routingKey=" + envelope.getRoutingKey());
    System.out.println("redelivered=" + envelope.isRedeliver());
    System.out.println("ready-after-this-get≈" + remaining);
    System.out.println("body-bytes=" + body.length);
}
```

Các import liên quan: `com.rabbitmq.client.GetResponse`, `com.rabbitmq.client.AMQP` và `com.rabbitmq.client.Envelope`.

| Thành phần | API | Mục đích |
| --- | --- | --- |
| Body | `getBody()` | Nội dung dạng bytes; tự giải mã theo contract |
| Message properties | `getProps()` | `contentType`, `messageId`, `correlationId`, `headers`, `type`... |
| Exchange đã route | `getEnvelope().getExchange()` | Quan sát nguồn định tuyến |
| Routing key | `getEnvelope().getRoutingKey()` | Quan sát routing key publisher đã dùng |
| Delivery tag | `getEnvelope().getDeliveryTag()` | Ack/nack trên **đúng channel** đã nhận |
| Cờ giao lại | `getEnvelope().isRedeliver()` | Cho biết có thể là lần giao lại |
| Message count | `getMessageCount()` | Ước lượng snapshot message còn Ready sau lần get |

### `getMessageCount()` không phải phép đếm ổn định

Giả sử `getMessageCount() = 4`. Điều đó **không hứa** lời gọi kế tiếp sẽ lấy đúng bốn message vì:

- Publisher khác có thể vừa thêm message.
- Consumer khác có thể lấy và ack.
- Message có thể expire, bị drop theo max-length hoặc chuyển qua DLX.
- Một message chưa ack có thể được requeue.
- Queue/cụm có thể đang failover hoặc có thay đổi consumer.

`getMessageCount()` là thông tin tại thời điểm broker phản hồi `basic.get-ok`; **không nên dùng làm điều kiện kết thúc batch có tính transaction hoặc thống kê backlog chính xác**. Để quan sát tổng thể, đọc metrics `messages_ready` và `messages_unacknowledged` theo queue, vẫn hiểu rằng chúng thay đổi liên tục.

### `redelivered=true` không chứng minh đã xử lý

Nếu `isRedeliver()` trả về `true`, message từng được giao rồi có thể được đưa lại vào queue. Cờ này **không cho biết business transaction đã commit hay chưa**. Consumer vẫn cần idempotency theo `messageId`/event ID hoặc khóa nghiệp vụ.

## 4. Hai chế độ acknowledgement của `basic.get`

Tham số `autoAck` là một lựa chọn **độ tin cậy**, không phải tối ưu hiệu năng đơn thuần.

### 4.1. `autoAck=true`: broker coi như đã giao xong

```java
GetResponse response = channel.basicGet("jobs.pending.q", true);
```

Nếu có message, broker coi message đã được acknowledge khi giao theo chế độ này. Ứng dụng **không gửi `basicAck` nữa**.

Ưu điểm: ít thao tác giao thức hơn, phù hợp đọc dữ liệu có thể bỏ hoặc kiểm tra rất đơn giản. Nhưng nếu process crash, deserialize lỗi hoặc transaction database thất bại sau khi delivery được gửi, message **không được broker tự động giao lại** vì nó đã được xem là acked.

**Không chọn automatic ack cho đơn hàng/thanh toán chỉ để code ngắn hơn.**

### 4.2. `autoAck=false`: manual acknowledgement

```java
GetResponse response = channel.basicGet("jobs.pending.q", false);

if (response != null) {
    long tag = response.getEnvelope().getDeliveryTag();

    try {
        processAndCommit(response.getBody());
        channel.basicAck(tag, false);
    } catch (Exception ex) {
        channel.basicNack(tag, false, true);
        // Requeue trong ví dụ; production cần phân loại lỗi và retry giới hạn.
    }
}
```

Đây là **mảnh mã**: `processAndCommit` là hàm xử lý nghiệp vụ phải tự xây dựng.

- `basicAck(tag, false)` xác nhận delivery có tag tương ứng, **không ack hàng loạt**.
- `basicNack(tag, false, true)` từ chối và **cho phép requeue**.
- `basicNack(tag, false, false)` từ chối **không requeue**; nếu queue được cấu hình DLX phù hợp, message có thể được dead-letter, nếu không có thể bị discard.
- `basicReject(tag, requeue)` là biến thể từ chối một delivery; `basicNack` còn hỗ trợ chọn multiple.

Khi `autoAck=false`, message sau get trở thành **Unacked** trên channel cho đến khi được xử lý. Nếu channel/connection mất trước khi ack đến broker, message chưa ack thường được **tự động requeue**. Vì network failure có thể xảy ra giữa **commit DB** và **ack**, business effect có thể đã thực hiện nhưng message vẫn được giao lại.

**Hệ quả:** cần consumer **idempotent**, không hứa hẹn xử lý “exactly once” chỉ nhờ manual ack.

### 4.3. Delivery tag chỉ có phạm vi channel

Mỗi delivery nhận bằng `basic.get` hoặc `basic.consume` mang một delivery tag do broker cấp trên **channel đang nhận**. Bạn phải ack/nack **trên cùng channel**.

```java
// Sai: message lấy trên channelA nhưng ack trên channelB.
GetResponse response = channelA.basicGet("jobs.pending.q", false);
if (response != null) {
    channelB.basicAck(
        response.getEnvelope().getDeliveryTag(), false);
}
```

Sai phạm vi hoặc ack một tag hai lần có thể gây `PRECONDITION_FAILED - unknown delivery tag` khiến broker đóng channel. Không lưu delivery tag vào database với mục đích ack sau khi reconnect: connection/channel mới có **phạm vi tag mới**. Khi xử lý sau reconnect, đọc message mới và dùng tag mới.

### 4.4. Không requeue nóng vô hạn

Khi consumer gặp “poison message” (JSON không hợp lệ, validation fail), vòng:

```text
basic.get → xử lý lỗi → basic.nack(requeue=true)
        → basic.get lại ngay → cùng message → lỗi tiếp ...
```

có thể gây **requeue/redelivery loop**, tốn CPU, băng thông và làm message khác bị đói tài nguyên. Hãy phân biệt:

- **Lỗi tạm thời:** downstream timeout/overload → delay, backoff, retry có giới hạn.
- **Lỗi vĩnh viễn:** schema sai/không thể xử lý → nack không requeue và DLX nếu cấu hình.
- **Lỗi không xác định:** giữ event ID, log có cấu trúc, trạng thái an toàn và quyết định lại dựa trên bằng chứng.

Với quorum queue, có thể có **delivery limit** và chính sách dead-letter riêng; đừng dựa vào việc nack/requeue vô hạn như một chiến lược tin cậy.

## 5. Vì sao `basic.get` không phù hợp cho consumer chạy liên tục?

### 5.1. Chi phí một lượt request–response cho từng message

Trong `basic.consume`, client gửi yêu cầu đăng ký **một lần**, rồi broker đẩy delivery bất đồng bộ tới consumer. Ngược lại, mỗi `basic.get` cần broker nhận lệnh hỏi và trả lời `get-ok` hoặc `get-empty`.

```mermaid
flowchart TB
    subgraph GET["Polling: basic.get"]
      G1["basic.get"] --> G2["get-ok hoặc get-empty"]
      G2 --> G3["App quyết định hỏi tiếp"]
      G3 --> G1
    end
    subgraph CONSUME["Long-lived: basic.consume"]
      C1["basic.consume (đăng ký một lần)"] --> C2["Broker chủ động basic.deliver"]
      C2 --> C3["Xử lý + basic.ack"]
      C3 --> C2
    end
```

Chi phí của polling bao gồm:

1. **Round trip** client ↔ broker cho từng lần lấy.
2. Chi phí xử lý lệnh và tạo response ở broker.
3. Kết quả `get-empty` khi queue đang rỗng, dù không có công việc hữu ích.
4. Đồng bộ trong luồng ứng dụng: phải chờ phản hồi mới biết có message hay không.
5. Nhu cầu tự viết lịch polling, backoff, dừng, reconnect, theo dõi lỗi.

Nếu chạy một vòng lặp `basicGet` không có giới hạn, client có thể phát rất nhiều request rỗng. Chuyển từ vòng lặp nóng sang sleep giảm số request nhưng tạo **độ trễ phát hiện message mới**.

### 5.2. Bài toán giữa độ trễ và mức sử dụng tài nguyên

| Chiến lược | Khi queue rỗng | Khi message mới tới | Đánh đổi |
| --- | --- | --- | --- |
| Poll liên tục không nghỉ | Nhiều `get-empty` | Có thể nhìn thấy nhanh | Tốn CPU/network/broker; không nên |
| Poll mỗi 5 giây | Ít request rỗng hơn | Có thể phải đợi gần 5 giây | Latency tăng; phụ thuộc chu kỳ |
| Poll với exponential backoff | Giảm tải khi rỗng lâu | Latency lớn hơn sau nhiều lần rỗng | Phải cân bằng backoff và SLA |
| `basic.consume` lâu dài | Không phát lệnh hỏi liên tục | Broker đẩy delivery khi sẵn sàng | Cần quản lý consumer lifecycle, callback và concurrency |

**Ví dụ định tính:** Nếu một job xuất hiện ngay sau lần kiểm tra queue, worker polling chỉ thấy nó ở **lần kiểm tra kế tiếp**. Long-lived consumer có thể được broker deliver ngay khi có message và còn credit/khả năng nhận.

### 5.3. Dùng nhiều poller để “tăng tốc” dễ làm chi phí tăng

Nhiều instance cùng gọi `basic.get` trên một queue sẽ cạnh tranh lấy message (mỗi message được giao cho một consumer/poller tại một thời điểm), nhưng tổng số **empty polls và round trip** cũng tăng. Mở nhiều connection và channel không giải quyết hạn chế cơ bản; nó có thể tạo thêm chi phí socket, bộ nhớ và quản trị.

Nếu mục tiêu là thông lượng consumer cao, hãy ưu tiên **nhiều long-lived consumers với manual ack, prefetch và concurrency phù hợp**, đo bottleneck database và thời gian xử lý thực tế.

## 6. Quan trọng: `basic.qos` / prefetch **không áp dụng** cho `basic.get`

Đây là một khác biệt có tính kỹ thuật rất đáng nhớ.

Trong RabbitMQ, `basic.qos(prefetchCount)` dùng để kiểm soát lượng **delivery chưa ack của consumer subscription** mà broker đẩy tới ứng dụng. **QoS prefetch không có hiệu lực đối với các message lấy bằng `basic.get`**, **ngay cả khi `autoAck=false`**.

Ví dụ:

```java
channel.basicQos(1);

GetResponse first = channel.basicGet("jobs.pending.q", false);
GetResponse second = channel.basicGet("jobs.pending.q", false);
GetResponse third = channel.basicGet("jobs.pending.q", false);

// Nếu queue còn Ready, cả ba lời gọi có thể trả về message
// dù chưa ack first và prefetchCount = 1.
```

**Không suy ra** `basicQos(1)` khiến các lời gọi `basicGet` tiếp theo tự chặn, trả về null hoặc chờ ack. Với pull API, ứng dụng tự chịu trách nhiệm **giới hạn số message đang giữ Unacked**.

Giải pháp khi vẫn cần `basic.get`:

- Chỉ gọi get tiếp sau khi message hiện tại đã được xử lý và ack/nack; hoặc
- Dùng semaphore/bộ đếm số tác vụ đang chạy, chỉ gọi get khi còn năng lực; hoặc
- Chuyển sang `basic.consume` nếu cần broker điều tiết luồng delivery theo prefetch.

### Ví dụ hệ quả thực tế

Ứng dụng đặt `basicQos(10)` rồi khởi chạy 200 tác vụ, mỗi tác vụ gọi `basicGet(queue,false)` trên các channel khác nhau, không ack ngay. **Không có giới hạn tự động “chỉ 10 message Unacked”** cho cơ chế get này.

Tác động có thể là:

- Nhiều message bị giữ ở trạng thái `Unacked`.
- Tăng bộ nhớ và dữ liệu giữ lại trên broker.
- Giảm khả năng consumer khác nhận các message đó.
- Khi connection chết, nhiều message được requeue hàng loạt.
- Quorum queue có thể chịu thêm tải lưu/replication.

Nếu muốn broker cấp message theo năng lực xử lý và kiểm soát độ rộng inflight, dùng consumer subscription với prefetch là lựa chọn hợp lý hơn.

## 7. Java lab hoàn chỉnh: lấy một message, ack và quan sát khi rỗng

Lab dưới đây dùng **RabbitMQ Java client** (`com.rabbitmq:amqp-client`) và Java 17+. Giả định RabbitMQ chạy cục bộ tại `localhost:5672` và có quyền khai báo queue trong vhost đang kết nối.

Để thí nghiệm **không ăn nhầm message của bài cũ**, ví dụ sử dụng queue **server-named, non-durable, exclusive** chỉ thuộc connection hiện tại, tự bị xóa khi connection đóng. Đây là lựa chọn riêng cho lab — **không dùng exclusive reply queue làm queue nghiệp vụ production**.

### 7.1. Chuẩn bị Maven

Thêm dependency vào `pom.xml` của dự án Java hiện có:

```xml
<dependency>
    <groupId>com.rabbitmq</groupId>
    <artifactId>amqp-client</artifactId>
    <version>5.25.0</version>
</dependency>
```

Phiên bản trên là **ví dụ**; dùng phiên bản phù hợp với ứng dụng và chính sách dependency của dự án.

### 7.2. Chương trình Java hoàn chỉnh

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.GetResponse;

import java.nio.charset.StandardCharsets;
import java.util.UUID;

public class BasicGetOneShotDemo {

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername(
                System.getenv().getOrDefault("RABBITMQ_USER", "guest"));
        factory.setPassword(
                System.getenv().getOrDefault("RABBITMQ_PASSWORD", "guest"));

        try (Connection connection = factory.newConnection("basic-get-demo");
             Channel channel = connection.createChannel()) {

            // Lab: queue tạm do server đặt tên, chỉ connection này sở hữu.
            // autoDelete=false vì chưa đăng ký consumer nào;
            // exclusive=true bảo đảm queue bị xóa khi connection đóng.
            String queueName = channel.queueDeclare(
                    "", false, true, false, null).getQueue();

            System.out.println("Temporary queue = " + queueName);

            // Publish một event qua default exchange (routing key = tên queue).
            String messageId = UUID.randomUUID().toString();
            AMQP.BasicProperties props =
                    new AMQP.BasicProperties.Builder()
                            .contentType("application/json")
                            .contentEncoding("utf-8")
                            .messageId(messageId)
                            .type("order.created.v1")
                            .build();

            String json = "{\"orderId\":\"ORD-1001\"}";
            channel.confirmSelect();
            channel.basicPublish(
                    "", queueName, true, props,
                    json.getBytes(StandardCharsets.UTF_8));
            channel.waitForConfirmsOrDie(5_000);

            // Lấy một lần, manual ack.
            GetResponse response = channel.basicGet(queueName, false);

            if (response == null) {
                throw new IllegalStateException(
                        "Expected one message in lab queue");
            }

            long deliveryTag = response.getEnvelope().getDeliveryTag();
            try {
                String receivedJson = new String(
                        response.getBody(), StandardCharsets.UTF_8);

                System.out.println("Message ID = "
                        + response.getProps().getMessageId());
                System.out.println("Body = " + receivedJson);
                System.out.println("Remaining Ready after get = "
                        + response.getMessageCount());

                // Lab: xem như xử lý thành công.
                // Production: validate + commit database trước khi ACK.
                if (!receivedJson.contains("ORD-1001")) {
                    throw new IllegalArgumentException("Unexpected body");
                }

                channel.basicAck(deliveryTag, false);
                System.out.println("ACK sent");
            } catch (Exception processingFailure) {
                // Lab: trả lại queue. Production phải có retry hữu hạn.
                channel.basicNack(deliveryTag, false, true);
                throw processingFailure;
            }

            // Lời gọi thứ hai: queue đã rỗng nên trả về null ngay.
            GetResponse empty = channel.basicGet(queueName, false);
            System.out.println("Next basicGet empty? " + (empty == null));
        }

        // Đóng connection làm queue exclusive tạm biến mất.
    }
}
```

**Kết quả mong đợi** (tên queue/message ID được tạo ngẫu nhiên):

```text
Temporary queue = amq.gen-...
Message ID = ...
Body = {"orderId":"ORD-1001"}
Remaining Ready after get = 0
ACK sent
Next basicGet empty? true
```

Trong ví dụ, publisher và receiver dùng chung một channel để trình diễn tối thiểu; hai thao tác được thực hiện tuần tự. Ở hệ thống thật, thường tách trách nhiệm publisher/consumer và quản lý channel riêng an toàn.

**Vì sao dùng publisher confirms ở đây?** Để biết broker đã xử lý publish trước khi demo gọi get; nó không thay consumer ACK. Với queue lab non-durable, confirm **không biến queue/message thành bền vững**.

### 7.3. Thử nghiệm manual ack và redelivery

Thử thay đoạn `channel.basicAck(deliveryTag,false)` bằng:

```java
channel.basicNack(deliveryTag, false, true);
```

Sau đó gọi `basicGet` lại:

```java
GetResponse again = channel.basicGet(queueName, false);
if (again != null) {
    System.out.println("redelivered = "
            + again.getEnvelope().isRedeliver());
    channel.basicAck(
            again.getEnvelope().getDeliveryTag(), false);
}
```

Bạn có thể thấy message quay lại và cờ `redelivered`. Tuy nhiên, thứ tự/khả năng được cấp ngay phụ thuộc trạng thái queue và cạnh tranh delivery; không thiết kế code production dựa trên giả định “nack xong, lần get kế tiếp chắc chắn là cùng message”.

### 7.4. Thử nghiệm queue rỗng và không tồn tại

- **Queue rỗng:** `basicGet(queueName,false)` trả về `null`.
- **Queue không tồn tại:** gọi `basicGet("queue.that.does.not.exist",false)` có thể gây `NOT_FOUND (404)`, broker đóng channel.
- **Không có consumer:** `list_queues consumers` có thể hiển thị `0` trong khi `basicGet` vẫn lấy được message vì nó **không đăng ký subscription**.

Luôn dùng **channel mới** sau một channel-level protocol exception; đừng tiếp tục ack/get trên channel đã bị đóng.

## 8. Polling có kiểm soát: nếu bắt buộc phải dùng `basic.get`

Trong một số workload, ứng dụng chỉ muốn hỏi queue theo yêu cầu người dùng hoặc vào một mốc lịch định sẵn, không chạy consumer liên tục. Khi đó `basic.get` có thể phù hợp, nhưng phải có **giới hạn và điều kiện dừng**.

### 8.1. Mẫu polling có giới hạn

```java
// Mảnh code: giả định channel đã mở, queue tồn tại,
// process(byte[]) thực hiện nghiệp vụ và có idempotency.
int emptyChecks = 0;
final int maxEmptyChecks = 8;
long delayMillis = 200;

while (!Thread.currentThread().isInterrupted()
       && emptyChecks < maxEmptyChecks) {

    GetResponse item = channel.basicGet("jobs.pending.q", false);

    if (item == null) {
        emptyChecks++;
        Thread.sleep(delayMillis);
        delayMillis = Math.min(delayMillis * 2, 2_000L);
        continue;
    }

    emptyChecks = 0;
    delayMillis = 200;

    long tag = item.getEnvelope().getDeliveryTag();
    try {
        process(item.getBody());
        channel.basicAck(tag, false);
    } catch (Exception problem) {
        // Tránh lặp tức thời vô hạn với message lỗi:
        // dùng DLX/retry scheduler phù hợp cho production.
        channel.basicNack(tag, false, false);
    }
}
```

Mẫu này chỉ nhằm diễn giải **backoff và giới hạn số lần kiểm tra rỗng**. Nó chưa giải quyết đầy đủ chuyện xử lý timeout downstream, shutdown khi còn message Unacked, quản lý transaction, metrics, và quyết định đưa message vào DLX hay drop.

**Điểm an toàn:** Nếu code dùng `basicNack(..., false, false)` nhưng queue **không có DLX**, message có thể bị loại bỏ. Chỉ dùng khi hệ thống đã chọn chiến lược xử lý lỗi phù hợp; không sao chép nguyên đoạn cho nghiệp vụ thanh toán.

### 8.2. Poll theo lịch khác vòng lặp chạy mãi

Có thể dùng một scheduled job:

```text
Mỗi giờ một lần:
    mở/kế thừa connection an toàn
    lấy tối đa N message bằng basic.get
    commit nghiệp vụ + ack từng message
    kết thúc sau N lần hoặc K lần liên tục queue rỗng
```

Cách này phù hợp tác vụ admin/batch **hữu hạn**. Không nên định kỳ tạo connection mới cho mỗi lần `basic.get`; nên dùng connection/channel được quản lý và tái sử dụng theo vòng đời ứng dụng.

### 8.3. Nếu cần chờ có message, đừng dùng vòng get nóng

`basic.get` **không có tham số “chờ tối đa 10 giây cho tới khi có message mới” ở cấp AMQP request**. Lời gọi get kiểm tra hiện trạng và trả về kết quả.

Muốn chờ message không tốn polling rỗng, chuyển sang **`basic.consume`** hoặc một API framework sử dụng consumer subscription để đợi. Với Spring AMQP, điều này cần lưu ý riêng ở mục tiếp theo.

## 9. Thay bằng `basic.consume` cho xử lý liên tục

### 9.1. Cách hoạt động

```mermaid
sequenceDiagram
    participant C as Java consumer
    participant B as RabbitMQ
    C->>B: basic.qos(prefetch=10)
    C->>B: basic.consume(queue, autoAck=false)
    B-->>C: basic.consume-ok (consumerTag)
    loop Khi queue có message và consumer còn credit
        B-->>C: basic.deliver + body/properties
        C->>C: Validate, process, commit
        C->>B: basic.ack(deliveryTag)
    end
    C->>B: basic.cancel (khi shutdown)
```

Một consumer subscription duy trì trạng thái trên broker để broker gửi delivery khi có message, không yêu cầu một `basic.get` mới cho từng message.

### 9.2. Ví dụ Java callback consumer

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;

public class LongLivedConsumerDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        Connection connection = factory.newConnection("billing-consumer");
        Channel channel = connection.createChannel();

        // Giả định queue đã được provision và binding đúng.
        // Prefetch có tác dụng với subscription này.
        channel.basicQos(10);

        channel.basicConsume(
                "billing.orders.q",
                false, // manual ACK
                (consumerTag, delivery) -> {
                    long tag = delivery.getEnvelope().getDeliveryTag();
                    try {
                        String body = new String(
                            delivery.getBody(), StandardCharsets.UTF_8);

                        // Validate + business transaction + idempotency.
                        System.out.println("Process " + body);
                        channel.basicAck(tag, false);
                    } catch (Exception failure) {
                        // Lỗi không phục hồi: có DLX thì dead-letter.
                        channel.basicNack(tag, false, false);
                    }
                },
                consumerTag ->
                        System.out.println("Consumer cancelled: " + consumerTag)
        );

        System.out.println("Listening for messages");
        // Ứng dụng service giữ process chạy, quản lý shutdown riêng.
    }
}
```

Đây là ví dụ listener; trong production cần quản lý lifecycle của connection/channel, auto recovery, errors và shutdown hook. Consumer callback không phải transaction database; ack chỉ sau khi xử lý an toàn.

### 9.3. Bảng so sánh quan trọng

| Tiêu chí | `basic.get` | `basic.consume` |
| --- | --- | --- |
| Mô hình | **Pull** / polling | **Push** / subscription lâu dài |
| Mỗi lần gọi nhận | Tối đa **1 message** hoặc empty | Broker deliver nhiều message qua callback |
| Khi queue rỗng | `get-empty` / Java `null` ngay | Consumer tiếp tục đăng ký, không phải hỏi liên tục |
| Round trip per message | Có request riêng | Không cần get request cho từng delivery |
| Consumer tag/subscription | **Không có** subscription | Có `consumerTag` và consumer lifecycle |
| Số consumer trong queue metrics | `basic.get` không tạo consumer | Có consumer đang đăng ký |
| Automatic/manual ack | Hỗ trợ cả hai | Hỗ trợ cả hai |
| QoS prefetch | **Không có hiệu lực** | Có hiệu lực theo ngữ nghĩa RabbitMQ |
| Latency khi message mới đến | Phụ thuộc lịch poll | Broker có thể push ngay khi consumer sẵn sàng |
| Khả năng chịu tải lớn | Kém hiệu quả, nhất là queue rỗng | Tốt hơn với prefetch/concurrency phù hợp |
| Khi nên dùng | Test, admin, batch hữu hạn, lấy một message theo yêu cầu | Worker/service xử lý liên tục |
| Khi xử lý lỗi | Tự thiết kế retry/backoff | Callback/container hỗ trợ lifecycle; vẫn cần business retry |

**Không phải `basic.consume` luôn nhanh hơn mọi tình huống**: nếu tác vụ chỉ chạy một lần rất hiếm và cần lấy đúng một message, tạo consumer lâu dài có thể không cần thiết. Nhưng với service hoạt động liên tục, lựa chọn mặc định tốt hơn là subscription.

## 10. Spring AMQP: `RabbitTemplate.receive` có giống `basic.get` không?

Spring AMQP có `AmqpTemplate` / `RabbitTemplate` hỗ trợ nhận từng message:

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class SpringOneShotReader {
    private final RabbitTemplate rabbitTemplate;

    public SpringOneShotReader(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void checkOnce() {
        Message message = rabbitTemplate.receive("billing.orders.q");
        if (message == null) {
            System.out.println("Không có message sẵn sàng");
            return;
        }

        System.out.println("Received bytes: " + message.getBody().length);
    }
}
```

Khi **receive timeout bằng 0** (mặc định), việc nhận một message được thực hiện kiểu **polling không chờ**, tương ứng với ý nghĩa `basic.get`: queue rỗng → trả về `null`. Nhưng có một **chi tiết quan trọng khi đặt timeout dương**.

### 10.1. `receive(timeout)` không chỉ là `basic.get` lặp lại

Trong Spring AMQP hiện đại, `RabbitTemplate.receive(queueName, timeoutMillis)` hoặc `receiveTimeout` dương cho phép **chờ message trong một khoảng thời gian**. Spring sử dụng **consumer tạm thời** để chờ, thay vì gửi liên tục các lệnh `basic.get`.

Ví dụ:

```java
Message message = rabbitTemplate.receive(
        "billing.orders.q",
        2_000L); // Chờ tối đa khoảng 2 giây.

if (message == null) {
    System.out.println("Timeout without message");
}
```

**Vì sao không dùng cách này làm worker thông lượng cao?** Spring documentation lưu ý việc nhận có timeout dương có thể tạo một consumer mới **cho mỗi lần nhận**, nên không phù hợp cho workload có tần suất cao. Với một service cần xử lý liên tục, dùng `@RabbitListener` hoặc listener container lâu dài.

### 10.2. `receiveAndConvert` và ranh giới ack

```java
Object payload = rabbitTemplate.receiveAndConvert(
        "billing.orders.q");

if (payload != null) {
    System.out.println("Decoded payload = " + payload);
}
```

`receiveAndConvert` áp dụng `MessageConverter` đã được cấu hình và trả về object; phải hiểu content type/schema và rủi ro deserialize.

**Đừng nhầm `RabbitTemplate.receive` với `Channel.basicGet(..., false)`.** RabbitTemplate quản lý channel, acknowledgment và transaction theo cấu hình template; API `receive` không trao cho bạn một delivery tag/channel lâu dài để gọi `basicAck` sau một database transaction bất kỳ. Nếu nghiệp vụ cần **manual ack chính xác sau commit**, hãy dùng RabbitMQ Java client với `basicGet(queue,false)` được quản lý đầy đủ, hoặc tốt hơn là Spring listener container với `AcknowledgeMode.MANUAL`/`AUTO` phù hợp.

### 10.3. Spring `@RabbitListener` cho consumer lâu dài

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class BillingOrderListener {
    @RabbitListener(queues = "billing.orders.q")
    public void onMessage(String payload) {
        // Validate, idempotency và commit nghiệp vụ.
        System.out.println("Processed " + payload);
    }
}
```

Listener container duy trì consumer và có thể cấu hình concurrency, prefetch, retry, requeue và ack mode. Spring `AcknowledgeMode.AUTO` thường có nghĩa container **ack sau khi listener hoàn thành thành công**, **không giống AMQP auto-ack** gửi delivery không cần application ack.

Nếu xử lý cần ranh giới transactional hoặc kết hợp database, hãy thiết kế rõ thứ tự commit và ack, không cho rằng một annotation bảo đảm exactly-once.

## 11. Thiết kế một batch worker chạy theo yêu cầu

Giả sử một công cụ vận hành chỉ lấy **tối đa 20 message** để xử lý trong một lần chạy. Đây là nơi `basic.get` có thể sử dụng hợp lý nếu có kiểm soát.

### Các quyết định trước khi viết code

1. Queue đích phải **tồn tại** và quyền `read` đúng vhost.
2. Lấy tối đa `N` message; dừng khi queue rỗng.
3. Dùng `autoAck=false` nếu dữ liệu quan trọng.
4. Mỗi message phải được **validate → ghi nghiệp vụ → ack**; lỗi xử lý theo DLX/retry.
5. Có **timeout chung** cho job; không poll mãi nếu không có dữ liệu.
6. Không dựa vào `GetResponse.messageCount` để quyết định chính xác số message cần lấy.
7. Ghi log có `messageId`, thời gian xử lý, số ACK, reject, empty check.
8. Không dùng một shared Channel đồng thời từ nhiều thread.

### Pseudocode của batch hữu hạn

```text
processed = 0
empty = 0

while processed < MAX_ITEMS and job_not_cancelled:
    response = basic.get(queue, noAck=false)
    if response is empty:
        empty += 1
        stop this batch             # queue đang trống lúc kiểm tra

    try:
        validate_and_commit_business(response.body, response.messageId)
        basic.ack(response.deliveryTag)
        processed += 1
    catch permanent_error:
        basic.reject(response.deliveryTag, requeue=false)
    catch transient_error:
        schedule_retry_with_backoff()
        # Chỉ ack original sau khi bản retry đã được gửi/lưu an toàn.
        # Nếu không thể bảo toàn trạng thái, giữ error để có thể redeliver.
```

Với nghiệp vụ quan trọng, một phương án thay thế là subscribe `basic.consume` với giới hạn concurrency và **đóng subscription sau khi nhận đủ N message**. Cách này vẫn phức tạp hơn một batch polling đơn giản, nhưng tránh round trip riêng cho mỗi message.

**Không tạo/đóng TCP connection cho từng message.** Nếu phải poll, tái sử dụng connection/channel theo một phiên xử lý hữu hạn. Connection là tài nguyên tốn socket và handshake, channel nhẹ hơn nhưng cũng cần quản lý.

## 12. Thứ tự, cạnh tranh và độ tin cậy

### 12.1. “FIFO” không bảo đảm business completion order

RabbitMQ enqueue và cung cấp delivery theo thứ tự queue trong các điều kiện thông thường, nhưng các yếu tố sau làm thay đổi thứ tự thực tế quan sát được:

- Có nhiều consumers hoặc pollers trên cùng queue.
- Một message chưa ack bị requeue sau lỗi.
- Consumer xử lý chậm hơn consumer khác.
- Queue dùng priority, TTL, DLX hoặc cơ chế cụ thể của loại queue.
- Các message được publish từ nhiều channel/producer đồng thời.

Vì vậy **`basic.get` không tự tạo ra thứ tự hoàn tất nghiệp vụ**. Một lời gọi lấy message A trước B không chứng minh A được commit DB trước B nếu việc xử lý chạy song song.

Nếu yêu cầu bảo đảm thứ tự theo `orderId` hoặc aggregate, cần thiết kế partition/serialization, version/sequence và cách xử lý redelivery phù hợp.

### 12.2. Trạng thái message Ready và Unacked

```mermaid
stateDiagram-v2
    [*] --> Ready: Publisher định tuyến vào queue
    Ready --> Unacked: basic.get(autoAck=false)
    Unacked --> Done: basic.ack
    Unacked --> Ready: basic.nack(requeue=true)
    Unacked --> Ready: Channel/connection mất trước ack
    Unacked --> DeadLetter: basic.nack(requeue=false) + DLX
    Unacked --> Discarded: basic.nack(requeue=false) không có tuyến DLX
    Ready --> Discarded: TTL hoặc policy khác (tùy cấu hình)
```

Trong trường hợp `autoAck=true`, broker coi delivery được xác nhận ngay theo chế độ automatic ack, nên không có bước ứng dụng gửi `basicAck`. Với manual ack, các trạng thái có thể được quan sát qua metrics queue.

### 12.3. At-least-once đòi consumer idempotent

Một kịch bản:

```text
T1: Worker basic.get(autoAck=false), nhận messageId=evt-1001.
T2: Worker ghi DB thành công.
T3: Network mất trước khi broker nhận basic.ack.
T4: Broker đóng channel, requeue message chưa ack.
T5: Worker/instance khác basic.get và nhận lại evt-1001.
```

Nếu không idempotent, worker có thể ghi hóa đơn hai lần. Cách xử lý thực tế thường dùng unique constraint hoặc bảng processed-events theo `messageId`/business key trong **cùng transaction dữ liệu**. Khi thấy event đã xử lý, worker có thể ack mà không chạy lại side effect.

### 12.4. Quorum queue, backpressure và lỗi hệ thống

Khi queue là quorum queue, broker còn xử lý replication, leader election và delivery-limit. Lấy message bằng `basic.get` không thay các tính chất này và **không né được** resource alarms/disk limits.

- Publisher confirm cho biết broker đã xử lý publish theo ngữ nghĩa xác nhận; không thay consumer ack.
- Nếu disk/memory alarm, publish có thể bị block và backlog tăng.
- Quorum queue cần đủ node/majority để hoạt động đúng; polling không giúp failover nhanh hơn.
- Consumer xử lý chậm cần giới hạn inflight, metrics và chính sách retry, không tăng số vòng polling vô hạn.
- Các delivery requeued hoặc dead-lettered cần được đo, nhất là message độc hại hoặc quá số lần retry.

## 13. Quan sát `basic.get` trên RabbitMQ

RabbitMQ Management UI và Prometheus/management metrics có thể cho thấy dấu hiệu ứng dụng polling, gồm số lần get thành công/rỗng và mức độ giao nhận. Tên metric cụ thể có thể thay đổi theo phiên bản/plugin; hãy đối chiếu dashboard và tài liệu của cluster đang chạy.

### 13.1. Các lệnh kiểm tra cơ bản

Nếu đang có quyền quản trị RabbitMQ:

```bash
# Message sẵn sàng và đang chờ ACK.
rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers

# Quan sát số channel, consumer, Unacked theo connection/channel.
rabbitmqctl list_channels \
  connection number consumer_count messages_unacknowledged
```

Nếu dùng Docker Compose với service `rabbitmq`:

```bash
docker compose exec rabbitmq rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
```

Trong Management UI, mục **Queues and Streams** thể hiện Ready/Unacked, consumers và rates tùy phiên bản. Một queue có **consumer count = 0** vẫn có thể có message bị lấy bằng `basic.get`, bởi get **không tạo consumer đăng ký dài hạn**.

### 13.2. Các chỉ số đáng theo dõi

| Chỉ số | Ý nghĩa | Dấu hiệu |
| --- | --- | --- |
| `messages_ready` | Message chưa được giao/lấy | Tăng liên tục → worker không theo kịp |
| `messages_unacknowledged` | Message đã giao nhưng chưa ACK | Tăng → worker giữ nhiều inflight, có thể kẹt |
| Consumer count | Số subscription đang đăng ký | Có thể bằng 0 với `basic.get` |
| Get rate, get-empty rate | Tần suất lấy được/rỗng | Empty rate cao → busy polling lãng phí |
| Redelivery rate | Message được giao lại | Cao → crash, nack/requeue loop hoặc lỗi nghiệp vụ |
| CPU, network, channel/connection count | Chi phí hạ tầng | Tăng khi tạo nhiều pollers |
| End-to-end latency | Từ event phát tới khi nghiệp vụ hoàn tất | Có thể cao vì chu kỳ poll |
| DLQ / retries | Message lỗi hoặc hết hạn | Cần owner và quy trình xử lý |

### 13.3. Management UI “Get messages” chỉ dành cho kiểm tra có chủ đích

RabbitMQ Management UI có chức năng lấy message thủ công. Nó có thể dùng cơ chế pull và có lựa chọn ack/requeue. Không coi đây là công cụ xem dữ liệu **chỉ đọc, không tác động**, vì thao tác get có thể làm thay đổi trạng thái delivery, thậm chí loại message nếu chọn chế độ ack không phù hợp.

Đối với dữ liệu production, hãy ưu tiên dashboard/metrics hoặc công cụ inspect có quy trình bảo toàn message, tránh “Get messages” tùy tiện khi queue chứa đơn hàng/thanh toán.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `basicGet` luôn trả về `null` | Queue thực sự rỗng, message đang Unacked, consumer khác đã lấy, hoặc sai queue/vhost | Xem Ready/Unacked, consumers, bindings và vhost |
| `basicGet` trả về `null` dù sắp có publish | Get **không đợi** message tương lai | Dùng `basic.consume` hoặc poll có lịch/backoff |
| CPU/network tăng khi queue rỗng | Vòng `while(true) basicGet` không delay | Ngừng busy polling, dùng consumer lâu dài |
| Đặt `basicQos(1)` nhưng vẫn giữ nhiều get Unacked | Prefetch **không áp dụng** cho get | Tự giới hạn inflight hoặc dùng `basic.consume` |
| Message bị mất sau crash | `autoAck=true` hoặc ack trước commit | Manual ack sau commit và idempotency |
| Message xuất hiện lại sau khi DB đã commit | Ack không tới broker, message được requeue | Dedupe bằng event ID/unique constraint |
| `PRECONDITION_FAILED - unknown delivery tag` | Ack/nack sai channel, lặp tag hoặc ack hai lần | Dùng đúng channel/tag mỗi delivery, không lưu tag xuyên reconnect |
| `NOT_FOUND (404)` | Queue không tồn tại hoặc sai vhost | Provision queue, dùng đúng tên/vhost; tạo channel mới sau lỗi |
| Nack requeue lặp lại liên tục | Poison message hoặc downstream luôn lỗi | Backoff, retry hữu hạn, DLX/DLQ và cảnh báo |
| `getMessageCount()` tăng/giảm bất ngờ | Publisher và consumer chạy đồng thời; snapshot không ổn định | Không dùng count làm khóa điều khiển chính |
| Hàng đợi có Ready lớn nhưng worker lấy quá chậm | Một request–response cho mỗi get, round-trip latency | Chuyển sang `basic.consume` và tune concurrency/prefetch |
| Spring `receive(timeout)` gây tải tài nguyên | Consumer tạm mỗi lần receive có timeout dương | Dùng listener container lâu dài |
| Queue còn message nhưng `consumers=0` | Chương trình chỉ dùng pull API hoặc consumer bị ngắt | Xem get rate, đánh giá có nên tạo subscription |
| Consumer nhận nhầm message ở môi trường khác | Vhost/queue naming hoặc credential cấu hình sai | Kiểm tra topology và quyền read trong đúng vhost |

## 15. Bài tập tình huống có đáp án

**Câu 1.** Worker gọi `basicGet(queue,false)` một lần vào 10:00:00, queue rỗng. Publisher gửi message vào 10:00:01. Lời gọi get lúc 10:00:00 có tự chờ và nhận message không?

**Đáp án:** Không. Nó đã nhận `get-empty`/`null`; worker phải gọi tiếp hoặc dùng consumer subscription.

**Câu 2.** Đã `basicQos(1)` nhưng worker gọi liên tiếp 5 lần `basicGet(queue,false)` mà chưa ack. Điều gì có thể xảy ra?

**Đáp án:** Nếu queue có đủ message Ready, worker có thể nhận 5 delivery Unacked. Prefetch không giới hạn `basic.get`.

**Câu 3.** Một queue có 100 message Ready nhưng `consumers=0`. Có thể Java client vẫn nhận message không?

**Đáp án:** Có. `basic.get` không đăng ký consumer subscription, nên consumer count vẫn có thể bằng 0.

**Câu 4.** Worker lấy message với `autoAck=true`, sau đó crash trước khi ghi database. RabbitMQ có tự giao lại không?

**Đáp án:** Không theo cơ chế ACK thông thường, vì message đã được xem là acked khi giao. Dữ liệu quan trọng nên dùng manual ack.

**Câu 5.** Worker lấy message trên channel 1, sau đó cố ack bằng channel 2. Kết quả?

**Đáp án:** Sai phạm vi delivery tag, có thể gây `PRECONDITION_FAILED` và đóng channel. Ack trên chính channel đã nhận.

**Câu 6.** Một message đã được get, chưa ack, và worker mất connection. Điều gì xảy ra?

**Đáp án:** Khi broker phát hiện connection/channel mất, message Unacked thường được requeue để giao lại. Consumer khác cần chịu được redelivery.

**Câu 7.** `GetResponse.getMessageCount()` trả về `0`. Có phải job có thể kết luận sẽ không bao giờ có message mới?

**Đáp án:** Không. Đây chỉ là số Ready tại thời điểm phản hồi. Producer có thể publish thêm ngay sau đó.

**Câu 8.** Trong một service xử lý hàng nghìn event mỗi phút, developer viết vòng `basicGet` cứ mỗi 10 ms. Có nên giữ thiết kế đó không?

**Đáp án:** Thường không. Vòng polling tốn round trip và request rỗng, không dùng được prefetch. Dùng `basic.consume` hoặc Spring `@RabbitListener` với concurrency/acks phù hợp.

**Câu 9.** Consumer nhận dữ liệu JSON không hợp lệ và gọi `basicNack(tag,false,true)`, sau đó get lại ngay. Rủi ro?

**Đáp án:** Requeue loop, message độc hại được xử lý lặp mãi. Cần reject và DLX hoặc retry hữu hạn sau khi phân loại lỗi.

**Câu 10.** Spring `rabbitTemplate.receive("jobs.q", 2_000)` có bắt buộc gọi `basic.get` liên tục trong hai giây không?

**Đáp án:** Không. Với timeout dương, Spring AMQP có thể tạo consumer tạm để chờ; nó khác pull API `basic.get` và cũng không nên dùng thành worker thông lượng cao.

**Câu 11.** Worker `basic.get` nhận event A trước B, nhưng cho hai thread xử lý song song. Có chắc DB ghi A trước B không?

**Đáp án:** Không. Thứ tự nhận không đồng nghĩa thứ tự hoàn tất xử lý. Cần quản lý thứ tự theo aggregate hoặc tuần tự hóa nghiệp vụ khi cần.

**Câu 12.** Một batch admin chỉ cần lấy tối đa một message nếu hiện có, không cần chạy service liên tục. Có thể dùng `basic.get` không?

**Đáp án:** Có. Đây là trường hợp phù hợp, miễn dùng ack đúng, có xử lý lỗi và không biến thành vòng polling nóng.

## 16. Checklist trước khi chọn cơ chế nhận message

- **Nhu cầu thực:** lấy một lần theo yêu cầu, hay service xử lý liên tục?
- **Độ trễ chấp nhận được:** chờ tới lần poll sau có phá SLA không?
- **Đã hiểu `null`:** queue trống tại thời điểm get khác queue không tồn tại?
- **Acknowledgement:** có dùng manual ack sau commit và idempotency cho message quan trọng?
- **Delivery tags:** ack đúng channel, không ack hai lần?
- **Prefetch:** có nhớ rằng `basic.qos` không áp dụng cho `basic.get`?
- **Chi phí:** có đo get-empty rate, network/CPU và latency khi queue rỗng?
- **Giới hạn inflight:** nếu dùng get, đã tự giới hạn số delivery Unacked chưa?
- **Failure handling:** phân biệt lỗi tạm/vĩnh viễn, tránh requeue vô hạn, có DLX/DLQ?
- **Topology:** queue đúng vhost, exchange/binding/routing đã được khai báo?
- **Backpressure:** có quan sát Ready/Unacked, memory/disk alarms, quorum queue health?
- **Spring AMQP:** đã phân biệt `receive()` không chờ, `receive(timeout>0)` và `@RabbitListener`?
- **Bảo mật:** account có quyền `read` queue; credentials/TLS không được hardcode cho production?
- **Shutdown/reconnect:** đóng connection/channel có kiểm soát, xử lý lại message chưa ack?
- **Production:** nếu cần throughput và latency ổn định, ưu tiên consumer subscription dài hạn?

## 17. Tổng kết

**`basic.get` là API pull đồng bộ, mỗi lời gọi nhận tối đa một message hoặc kết quả rỗng ngay.** Nó hữu ích cho bài lab, công cụ quản trị và batch hữu hạn; thường **không phù hợp cho consumer production chạy liên tục** vì polling gây round trip, request rỗng, độ trễ và chi phí lớn.

Ba điểm quan trọng nhất:

1. **`basic.get` không đăng ký consumer dài hạn:** queue có thể báo `consumers=0` nhưng client vẫn lấy được message.
2. **Manual ack vẫn áp dụng, nhưng prefetch không áp dụng:** `basic.qos` không giới hạn số message lấy bằng `basic.get`; client phải tự quản lý delivery tag và inflight.
3. **Chọn `basic.consume` cho xử lý liên tục:** broker đẩy delivery, hỗ trợ prefetch/concurrency, ít polling rỗng hơn và dễ quản lý tải qua Java callback hoặc Spring `@RabbitListener`.

Với hệ thống RabbitMQ đáng tin cậy, cách nhận message phải kết hợp đúng topology exchange/queue/binding, publisher confirms, consumer acknowledgements, idempotency, retry/DLX, quorum queue, giới hạn tải, bảo mật và giám sát. Không có một lệnh get đơn lẻ nào bảo đảm message đã được xử lý thành công end-to-end.

### Tài liệu tham khảo

- [RabbitMQ — Consumers: Polling for Individual Messages](https://www.rabbitmq.com/docs/consumers)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Spring AMQP — Polling Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/polling-consumer.html)
- [Spring AMQP — Asynchronous Consumer](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html)
- [Spring AMQP — Listener Container Properties](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html)
