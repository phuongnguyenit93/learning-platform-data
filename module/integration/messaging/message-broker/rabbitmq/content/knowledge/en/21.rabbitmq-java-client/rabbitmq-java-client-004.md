# Tạo consumer với DeliverCallback và CancelCallback

Trong RabbitMQ, **consumer** là thành phần đăng ký nhận thông điệp từ một queue và xử lý chúng bất đồng bộ. Khi dùng thư viện **RabbitMQ Java Client** (AMQP 0-9-1), cách viết ngắn gọn và phổ biến là gọi `Channel.basicConsume(...)` với hai callback:

- `DeliverCallback`: được gọi khi RabbitMQ chuyển một thông điệp đến consumer.
- `CancelCallback`: được gọi khi **broker chủ động thông báo hủy consumer ngoài dự kiến**, chẳng hạn queue mà consumer đang theo dõi bị xóa.

Bài học thuộc chương **RabbitMQ Java Client** trong module xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ. Ta sẽ tạo consumer thật, tiếp nhận thông điệp, ACK/NACK đúng cách, quan sát tín hiệu hủy, rồi mở rộng sang quản lý vòng đời và vận hành. Các khái niệm exchange, queue, binding và routing được sử dụng trong ví dụ, tạo nền tảng cho các bài về publisher confirm, retry, dead-letter, quorum queue và kiểm soát tải.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chữ ký của `DeliverCallback` và `CancelCallback` cùng cơ chế giao nhận bất đồng bộ của `basicConsume`.
2. Tạo consumer Java bằng lambda, đọc payload UTF-8, consumer tag, delivery tag và metadata của thông điệp.
3. Chọn giữa `autoAck=true` và `autoAck=false`; dùng `basicAck`, `basicNack` và prefetch phù hợp.
4. Phân biệt **broker-initiated cancellation**, `channel.basicCancel()` do ứng dụng gọi và sự kiện mất kết nối/đóng channel.
5. Xử lý lỗi, dừng consumer, kiểm tra message redelivery và tổ chức callback an toàn khi có nhiều thread.

## 2. Consumer hoạt động như thế nào?

Trong mô hình AMQP 0-9-1, producer publish thông điệp tới exchange; exchange định tuyến theo binding/routing key đến queue. Consumer đăng ký với queue và RabbitMQ **đẩy thông điệp** qua `basic.deliver` khi có dữ liệu.

```mermaid
flowchart LR
    P["Java producer"] -->|basicPublish| X["Exchange"]
    X -->|binding / routing key| Q["Queue"]
    Q -->|basic.deliver| D["DeliverCallback"]
    D -->|xử lý thành công| A["basicAck"]
    D -->|xử lý thất bại| N["basicNack"]
    B["Broker hủy subscription"] -.->|basic.cancel| C["CancelCallback"]
```

Khác với `basicGet()` (ứng dụng chủ động hỏi từng message), `basicConsume()` thiết lập **subscription** để broker đẩy dữ liệu. Đây là cách phù hợp cho một worker nhận tác vụ liên tục. Lời gọi `basicConsume()` hoàn tất việc đăng ký và trả lại **consumer tag**; sau đó thư viện gọi callback trên các thread dispatch của nó khi thông điệp đến.

Vì vậy, không nên tạo consumer mới cho từng thông điệp và không cần vòng lặp `while(true) { basicGet(...); }` để polling queue.

## 3. Hai callback và chữ ký API

Các interface nằm trong package `com.rabbitmq.client`:

```java
@FunctionalInterface
public interface DeliverCallback {
    void handle(String consumerTag, Delivery message) throws IOException;
}

@FunctionalInterface
public interface CancelCallback {
    void handle(String consumerTag) throws IOException;
}
```

Trong Java, có thể truyền lambda thay vì tự tạo lớp triển khai:

```java
DeliverCallback onDeliver = (consumerTag, delivery) -> {
    // Nhận dữ liệu và xử lý
};

CancelCallback onCancel = consumerTag -> {
    // Nhận tín hiệu hủy consumer từ broker
};

String consumerTag = channel.basicConsume(
        "orders.work", false, onDeliver, onCancel);
```

Đây là overload thường dùng:

```java
String basicConsume(
    String queue,
    boolean autoAck,
    DeliverCallback deliverCallback,
    CancelCallback cancelCallback
) throws IOException;
```

| Tham số | Vai trò |
|---|---|
| `queue` | Tên queue đã tồn tại mà consumer cần đăng ký |
| `autoAck` | `true`: broker coi là ACK khi gửi; `false`: ứng dụng phải ACK/NACK thủ công |
| `deliverCallback` | Xử lý một message được đẩy đến |
| `cancelCallback` | Xử lý thông báo broker hủy subscription ngoài dự kiến |
| Giá trị trả về | `consumerTag` định danh subscription, dùng cho `basicCancel()` và giám sát |

**Chú ý:** `consumerTag` **khác** `deliveryTag`. Consumer tag xác định subscription; delivery tag là số định danh cho **một lần giao thông điệp trên channel**, dùng trong ACK/NACK.

### Đọc dữ liệu từ `Delivery`

```java
DeliverCallback onDeliver = (consumerTag, delivery) -> {
    byte[] body = delivery.getBody();
    String text = new String(body, StandardCharsets.UTF_8);

    long deliveryTag = delivery.getEnvelope().getDeliveryTag();
    String routingKey = delivery.getEnvelope().getRoutingKey();
    boolean redelivered = delivery.getEnvelope().isRedeliver();
    String contentType = delivery.getProperties().getContentType();

    System.out.printf(
        "consumer=%s deliveryTag=%d routingKey=%s redelivered=%s " +
        "contentType=%s body=%s%n",
        consumerTag, deliveryTag, routingKey, redelivered,
        contentType, text);
};
```

`Delivery.getBody()` trả về `byte[]`. Cần thống nhất encoding giữa producer và consumer; trong ví dụ dùng UTF-8. Các application headers, `messageId`, `correlationId` hay `contentType` nằm trong `delivery.getProperties()`. Khi xử lý dữ liệu nghiệp vụ, nên kiểm tra nội dung và schema trước khi cập nhật database.

## 4. Chuẩn bị RabbitMQ và dependency Java

Ví dụ sử dụng Java 17+ và RabbitMQ Java Client 5.x. Có thể chạy RabbitMQ cục bộ bằng Docker:

```bash
docker run -d --name rabbitmq-java-consumer-lab \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4-management
```

AMQP dùng cổng `5672`. RabbitMQ Management ở `http://localhost:15672` (mặc định trên broker local: `guest/guest`). Nếu đã có RabbitMQ đang chạy trên các cổng này, dùng instance sẵn có.

Ví dụ dependency Maven cho `com.rabbitmq:amqp-client`:

```xml
<dependencies>
    <dependency>
        <groupId>com.rabbitmq</groupId>
        <artifactId>amqp-client</artifactId>
        <version>5.37.0</version>
    </dependency>
</dependencies>
```

Phiên bản `5.37.0` là phiên bản tham khảo cho các API được dùng bên dưới; trong dự án thực tế nên đồng bộ với phiên bản Java client và chính sách nâng cấp thư viện của ứng dụng. Đây là **AMQP 0-9-1 Java Client**, khác với `com.rabbitmq:stream-client` dùng RabbitMQ Stream protocol.

## 5. Ví dụ đầy đủ: consumer với hai callback và manual ACK

Ta xây dựng một worker xử lý sự kiện đơn hàng từ queue `demo.orders.work.v1`. Nếu xử lý thất bại, message được NACK với `requeue=false` và chuyển sang dead-letter queue `demo.orders.failed.v1`. Ví dụ khai báo topology ngay trong chương trình để dễ chạy độc lập; trong môi trường sản xuất có thể dùng policy để cấu hình dead-letter.

Tạo file `OrderWorkConsumer.java`:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.CancelCallback;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.DeliverCallback;

import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;

public final class OrderWorkConsumer {
    private static final String WORK_QUEUE = "demo.orders.work.v1";
    private static final String FAILED_QUEUE = "demo.orders.failed.v1";
    private static final String DLX = "demo.orders.dlx.v1";
    private static final String FAILED_KEY = "failed";

    private static void declareTopology(Channel channel) throws Exception {
        channel.exchangeDeclare(DLX, BuiltinExchangeType.DIRECT, true);
        channel.queueDeclare(FAILED_QUEUE, true, false, false, null);
        channel.queueBind(FAILED_QUEUE, DLX, FAILED_KEY);

        Map<String, Object> args = new HashMap<>();
        args.put("x-dead-letter-exchange", DLX);
        args.put("x-dead-letter-routing-key", FAILED_KEY);
        channel.queueDeclare(WORK_QUEUE, true, false, false, args);
    }

    private static void processOrder(String body) {
        if (body.isBlank() || body.startsWith("INVALID:")) {
            throw new IllegalArgumentException("Invalid order event: " + body);
        }

        // Thay bằng xử lý thực tế: validate, ghi database, gọi service...
        System.out.println("  processed: " + body);
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setUsername("guest");
        factory.setPassword("guest");

        try (Connection connection = factory.newConnection("order-worker");
             Channel channel = connection.createChannel()) {

            declareTopology(channel);

            // Tối đa 5 message chưa ACK đang được cấp cho consumer.
            channel.basicQos(5);

            AtomicBoolean brokerCancelled = new AtomicBoolean(false);

            DeliverCallback deliverCallback = (consumerTag, delivery) -> {
                long deliveryTag = delivery.getEnvelope().getDeliveryTag();
                String body = new String(
                        delivery.getBody(), StandardCharsets.UTF_8);

                System.out.printf(
                        "received consumer=%s deliveryTag=%d redelivered=%s body=%s%n",
                        consumerTag,
                        deliveryTag,
                        delivery.getEnvelope().isRedeliver(),
                        body);

                try {
                    processOrder(body);
                    channel.basicAck(deliveryTag, false);
                    System.out.println("  ACK " + deliveryTag);
                } catch (RuntimeException processingError) {
                    System.err.println("  Processing failed: "
                            + processingError.getMessage());

                    // false = không requeue; DLX đưa message sang FAILED_QUEUE.
                    channel.basicNack(deliveryTag, false, false);
                    System.err.println("  NACK " + deliveryTag);
                }
            };

            CancelCallback cancelCallback = consumerTag -> {
                brokerCancelled.set(true);
                System.err.println(
                        "Broker cancelled consumer unexpectedly: " + consumerTag);
                // Trong production: phát alert, cập nhật health/status,
                // quyết định đăng ký lại hoặc dừng service.
            };

            String consumerTag = channel.basicConsume(
                    WORK_QUEUE,
                    false,             // manual ACK
                    deliverCallback,
                    cancelCallback);

            System.out.println("Listening on " + WORK_QUEUE
                    + " as consumer " + consumerTag);
            System.out.println("Press Enter to stop.");
            System.in.read();

            if (channel.isOpen() && !brokerCancelled.get()) {
                channel.basicCancel(consumerTag); // dừng nhận message mới
            }
            // Đóng channel/connection khi ra khỏi try-with-resources.
        }
    }
}
```

### Đọc lần lượt các bước

1. `factory.newConnection(...)` mở **connection lâu dài** đến RabbitMQ; `connection.createChannel()` tạo channel thực hiện các lệnh AMQP.
2. `declareTopology()` tạo exchange, work queue, failed queue và binding. Work queue có dead-letter exchange để thu gom bản tin bị reject.
3. `channel.basicQos(5)` áp dụng prefetch: giới hạn số delivery **chưa ACK** đang được gửi cho consumer, giúp tránh nhận quá nhiều message khi xử lý chậm.
4. `basicConsume(WORK_QUEUE, false, ...)` đăng ký consumer ở chế độ ACK thủ công và nhận lại consumer tag.
5. Khi nhận message, `DeliverCallback` giải mã payload, xử lý nghiệp vụ rồi gọi `basicAck(deliveryTag, false)` nếu thành công.
6. Khi `processOrder` ném `RuntimeException`, chương trình gọi `basicNack(deliveryTag, false, false)`. Vì work queue có DLX, message được chuyển sang failed queue.
7. Khi broker gửi thông báo hủy ngoài dự kiến, `CancelCallback` đánh dấu trạng thái và log consumer tag; ứng dụng cần quyết định xử lý tiếp tùy nguyên nhân.
8. Khi người dùng nhấn Enter, chương trình gọi `basicCancel(consumerTag)` rồi đóng tài nguyên.

**Giới hạn của ví dụ:** `processOrder` chỉ in log và kiểm tra chuỗi. Production phải đảm bảo việc ghi database/side effect hoàn tất trước khi ACK; phải thiết kế xử lý idempotent do message có thể được giao lại sau lỗi hoặc mất kết nối. Việc đóng channel ngay sau `basicCancel` có thể làm message đang xử lý nhưng chưa ACK được giao lại; dừng mềm cần chờ các tác vụ đang chạy hoàn tất.

## 6. Producer nhỏ để kiểm tra consumer

Khởi động consumer trước để tạo queue và DLX. Sau đó chạy file `SendSampleOrders.java` sau:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;

public class SendSampleOrders {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            String[] events = {
                    "order-101-created",
                    "order-102-paid",
                    "INVALID:missing-customer-id",
                    "order-103-shipped"
            };

            for (String event : events) {
                channel.basicPublish(
                        "",                     // default exchange
                        "demo.orders.work.v1",  // queue name = routing key
                        MessageProperties.PERSISTENT_TEXT_PLAIN,
                        event.getBytes(StandardCharsets.UTF_8));
                System.out.println("sent: " + event);
            }
        }
    }
}
```

Kết quả dự kiến:

- Ba message hợp lệ được `processOrder` xử lý và ACK.
- Thông điệp `INVALID:missing-customer-id` bị NACK, `requeue=false`; nó xuất hiện trong `demo.orders.failed.v1`.
- Trong RabbitMQ Management, queue `demo.orders.work.v1` sẽ giảm số `Ready` khi đã ACK/NACK xong; queue lỗi có một message chờ xử lý.

Ví dụ sender tập trung vào minh họa vòng đời consumer. Để xác nhận broker đã nhận **từng lần publish** trong ứng dụng quan trọng, producer nên bật **publisher confirms**, xử lý các trường hợp publish thất bại và message không được route.

## 7. DeliverCallback, ACK/NACK và quyền sở hữu thông điệp

**Manual acknowledgement** xác định lúc nào RabbitMQ được phép hoàn tất việc giao một message. Đối với hàng đợi tác vụ, nên ACK sau khi xử lý thành công.

| Cách xử lý | Java API | Tác động |
|---|---|---|
| Đã xử lý xong | `channel.basicAck(tag, false)` | Broker đánh dấu message đã xử lý |
| Lỗi, muốn đưa về queue ngay | `channel.basicNack(tag, false, true)` | Message có thể được giao lại; dễ tạo vòng lặp retry nóng |
| Lỗi, không requeue | `channel.basicNack(tag, false, false)` | Message đi tới DLX nếu đã cấu hình, nếu không có thể bị bỏ |
| Từ chối một delivery | `channel.basicReject(tag, false)` | Tương tự reject đơn, hỗ trợ DLX |
| Chế độ `autoAck=true` | Không gọi `basicAck` thủ công | Broker coi đã ACK khi giao; lỗi sau khi nhận có thể làm mất việc xử lý |

Tham số `multiple` trong `basicAck(tag, multiple)` cho biết ACK một delivery (`false`) hay tất cả delivery chưa ACK tới một tag trên cùng channel (`true`). Với các worker song song hoặc khi mới học, dùng `false` để giảm nguy cơ ACK nhầm.

Các điểm cần nhớ:

- `deliveryTag` **chỉ có hiệu lực trong channel nhận message**. ACK trên channel khác hoặc ACK cùng tag hai lần có thể gây lỗi `PRECONDITION_FAILED - unknown delivery tag` và đóng channel.
- Không ACK trong `finally` bất kể kết quả: như vậy có thể đánh dấu hoàn thành cả thông điệp xử lý thất bại.
- Nếu không ACK/NACK, message tồn tại ở trạng thái `Unacked`; khi channel/connection bị đóng, broker có thể giao lại cho consumer khác.
- `basicNack(..., true)` chỉ nên dùng cho lỗi tạm thời nếu có chính sách retry và backoff. Requeue tức thì liên tục có thể gây quá tải CPU và broker.
- Cần phân biệt lỗi **tạm thời** (dịch vụ phụ thuộc không sẵn sàng) và lỗi **vĩnh viễn** (payload sai schema). Thiết kế retry với delay, giới hạn lần thử và DLQ phù hợp yêu cầu nghiệp vụ.
- Chế độ manual ACK không tự biến ứng dụng thành **exactly once**: hệ thống thường xử lý theo mô hình *at least once*, vì side effect có thể thành công nhưng ACK thất bại. Cần idempotency key, unique constraint hoặc deduplication.

### Vì sao cần prefetch?

Giả sử consumer xử lý một message mất hai giây:

- `basicQos(1)` chỉ giao tiếp một message chưa ACK, đơn giản nhưng giới hạn số công việc đang chờ trong consumer.
- `basicQos(10)` cho phép tối đa 10 message chưa ACK với cấu hình per-consumer thông thường của RabbitMQ; hiệu quả tùy tốc độ xử lý, dung lượng message và tài nguyên.
- Prefetch quá cao làm tăng lượng message ở trạng thái `Unacked`, chiếm bộ nhớ, kéo dài thời gian chờ và có thể làm phân bổ tải kém đều giữa các worker.

Không có một giá trị prefetch chuẩn cho mọi hệ thống. Bắt đầu với giá trị nhỏ, đo throughput, latency, số `Unacked` và thời gian xử lý rồi điều chỉnh.

## 8. CancelCallback thực sự được gọi khi nào?

`CancelCallback` xử lý **thông báo `basic.cancel` do broker gửi bất đồng bộ**, ví dụ khi queue đang có consumer bị xóa hoặc trở nên không còn sẵn sàng. Java client có hỗ trợ mở rộng `consumer_cancel_notify` để nhận tín hiệu này.

Ba tình huống dễ nhầm:

| Tình huống | Phía chủ động | Callback / tín hiệu phù hợp |
|---|---|---|
| Consumer nhận message | Broker gửi `basic.deliver` | `DeliverCallback` |
| Queue bị xóa và broker hủy subscription | Broker gửi `basic.cancel` bất đồng bộ | `CancelCallback` |
| Ứng dụng gọi `channel.basicCancel(consumerTag)` | Client gửi `basic.cancel`, broker trả `basic.cancel-ok` | **Không** kỳ vọng `CancelCallback` được gọi; API `Consumer` đầy đủ có `handleCancelOk` |
| Channel/connection đóng vì lỗi mạng hoặc shutdown | Thay đổi trạng thái transport/channel | `ShutdownListener` hoặc `ConsumerShutdownSignalCallback`, kết hợp automatic recovery |

Ví dụ log trong callback:

```java
CancelCallback onCancel = consumerTag -> {
    System.err.println(
        "Consumer " + consumerTag + " was cancelled by broker");
    // Ghi metric, cảnh báo hoặc chuyển service sang trạng thái degraded.
};
```

Consumer tag phải được giữ lại để chủ động dừng đúng subscription:

```java
String tag = channel.basicConsume(
        "demo.orders.work.v1", false, deliverCallback, onCancel);

// Khi nhận lệnh dừng của ứng dụng:
channel.basicCancel(tag);
```

**Quan trọng:** `basicCancel` dừng các lần giao mới nhưng không tự ACK hoặc requeue các message **đã giao** đang chờ xử lý. Những message in-flight vẫn cần được hoàn tất và ACK/NACK. Khi channel đóng với các delivery chưa ACK, broker có thể giao lại chúng. Trong graceful shutdown, hãy ngừng nhận mới, đợi xử lý xong message đang chạy, rồi đóng channel và connection.

### Quan sát broker-initiated cancellation

Chỉ thực hiện trên môi trường thử nghiệm:

1. Chạy `OrderWorkConsumer` và quan sát consumer tag được in ra.
2. Mở Management, chọn queue `demo.orders.work.v1` và **Delete** queue đó.
3. Broker gửi thông báo hủy subscription; callback sẽ log consumer tag bị hủy.
4. Tạo lại queue hoặc khởi động ứng dụng theo quy trình khôi phục thích hợp.

Nếu ứng dụng **chủ động** gọi `basicCancel(tag)` khi người dùng nhấn Enter, bạn sẽ không thấy dòng log từ `CancelCallback` do đó không phải cancellation do broker khởi phát.

## 9. Phân biệt cancellation và shutdown; giám sát khôi phục

Mất kết nối mạng, đóng channel, lỗi xác thực hoặc broker restart có thể làm consumer dừng nhận dù **không có** thông báo `basic.cancel`. Vì vậy ứng dụng quan trọng cần giám sát cả channel và connection:

```java
connection.addShutdownListener(signal -> {
    System.err.println("Connection shutdown: " + signal.getMessage());
});

channel.addShutdownListener(signal -> {
    System.err.println("Channel shutdown: " + signal.getMessage());
});
```

Java client còn có overload `basicConsume` nhận `ConsumerShutdownSignalCallback`, cho phép quan sát shutdown gắn với consumer:

```java
ConsumerShutdownSignalCallback onShutdown = (consumerTag, signal) -> {
    System.err.println(
        "Consumer " + consumerTag + " stopped: " + signal.getMessage());
};

String tag = channel.basicConsume(
        "demo.orders.work.v1",
        false,
        deliverCallback,
        cancelCallback,
        onShutdown);
```

Với ứng dụng lâu dài, cân nhắc **automatic connection recovery** và **topology recovery** của RabbitMQ Java Client. Cả hai được bật mặc định trong Java Client 5.x và có thể cấu hình rõ ràng:

```java
ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setAutomaticRecoveryEnabled(true);
factory.setTopologyRecoveryEnabled(true);
```

Automatic recovery có thể tái lập connection, channel, topology và consumer sau gián đoạn mạng nhất định. Tuy nhiên **không nên coi mọi sự kiện broker hủy consumer như lỗi mạng tự khôi phục**. Nếu queue bị xóa có chủ đích, quyền truy cập bị thu hồi, hoặc ứng dụng khai báo topology sai, cần xử lý nguyên nhân gốc và có logic tái đăng ký phù hợp. Giám sát health/readiness, tốc độ delivery, callback exception và consumer count thay vì chỉ dựa vào trạng thái socket.

Trong production, không nên đặt toàn bộ chiến lược restart/recovery trực tiếp trong `CancelCallback` nếu có nguy cơ đăng ký lặp hoặc race condition. Hãy chuyển sự kiện sang một thành phần quản lý vòng đời, có backoff, giới hạn số lần thử và kiểm tra tình trạng queue.

## 10. Threading: callback chạy ở đâu và điều gì cần tránh?

Trong RabbitMQ Java Client, callback được dispatch qua **executor riêng** của connection, không nhất thiết trên thread đã gọi `basicConsume()`. Các delivery trên **cùng channel** được chuyển tới consumer theo thứ tự broker gửi, nhưng các channel khác nhau có thể xử lý song song.

Hệ quả thực tế:

- **Không đóng connection ngay sau `basicConsume()`.** Connection/channel cần sống suốt thời gian consumer chạy.
- **Không chia sẻ tùy tiện một `Channel` cho nhiều thread** đồng thời. Có thể phát sinh lỗi khung giao thức, double ACK và đóng channel. Với các worker song song, ưu tiên mỗi worker/channel một luồng xử lý rõ ràng.
- **Tránh chạy tác vụ rất lâu trên callback dispatch thread**, vì nó có thể giữ các delivery khác trên cùng channel; cân nhắc chuyển việc sang executor có giới hạn, kèm quản lý ACK trên cùng channel.
- Nếu chuyển việc xử lý sang thread khác, mỗi delivery phải được ACK/NACK **đúng một lần**, trên channel gốc. Không dùng `multiple=true` khi nhiều thread có thể hoàn tất message lệch thứ tự.
- Ưu tiên một consumer trên một channel để đơn giản hóa thứ tự xử lý, lỗi và vòng đời.

Với tác vụ ngắn, xử lý trực tiếp trong `DeliverCallback` như ví dụ rất dễ kiểm soát. Với tác vụ nặng, cần thiết kế cơ chế hàng đợi công việc nội bộ có giới hạn, bảo vệ tài nguyên và ACK sau khi side effect hoàn thành; tăng số consumer/channel thường dễ theo dõi hơn việc chia sẻ một channel.

## 11. Thực hành kiểm chứng các trạng thái

| Bước | Hành động | Kỳ vọng |
|---|---|---|
| 1 | Chạy RabbitMQ và `OrderWorkConsumer` | Log `Listening on ... as consumer ...` |
| 2 | Chạy `SendSampleOrders` | `DeliverCallback` in payload, delivery tag, rồi ACK/NACK |
| 3 | Mở queue `demo.orders.failed.v1` trên Management | Có message `INVALID:missing-customer-id` |
| 4 | Dừng consumer bằng Enter | Ứng dụng gọi `basicCancel`; **không** mong đợi `CancelCallback` được gọi |
| 5 | Chạy lại consumer, xóa work queue qua Management | `CancelCallback` báo broker đã hủy consumer |
| 6 | Thử xử lý lâu rồi tắt channel trước khi ACK trong môi trường thử nghiệm | Message chưa ACK có thể được giao lại với `redelivered=true` |

**Bài tập mở rộng:** Viết thêm counter cho số message ACK, NACK và thời gian xử lý; xuất metric theo tên queue và loại lỗi, tránh dùng consumer tag làm nhãn metric có cardinality cao. Với retry, thiết kế delayed retry queue + DLQ có giới hạn số lần thử, không sử dụng requeue ngay lập tức vô hạn.

## 12. Lỗi thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân thường gặp | Cách giải quyết |
|---|---|---|
| `basicConsume` thất bại, channel đóng | Queue không tồn tại hoặc thiếu quyền `read` | Kiểm tra queue/vhost, quyền user; khai báo queue trước khi subscribe |
| Consumer không nhận message | Sai queue/vhost, không có binding, message đã được consumer khác nhận | Xác minh route, queue depth, consumer count, `Ready/Unacked` |
| Queue liên tục có message `Unacked` | Quên ACK/NACK hoặc xử lý bị treo | Theo dõi callback và delivery tag; đặt timeout cho tác vụ, ACK/NACK đủ mọi nhánh |
| Message xử lý lặp | ACK thất bại sau side effect hoặc reconnect/requeue | Tạo logic idempotent dựa trên khóa nghiệp vụ |
| Channel đóng với lỗi `unknown delivery tag` | ACK sai channel hoặc ACK trùng tag | ACK đúng một lần trên channel nhận delivery, `multiple=false` |
| `CancelCallback` không chạy sau `basicCancel()` | Hủy chủ động phía client không phát callback này | Log sự kiện chủ động trong luồng gọi `basicCancel` |
| `CancelCallback` không chạy khi broker bị mất mạng | Đây có thể là shutdown/recovery, không phải broker gửi `basic.cancel` | Bổ sung shutdown listener và quản lý khôi phục |
| NACK xong message biến mất | `requeue=false` nhưng queue không có DLX | Cấu hình dead-letter, kiểm tra routing của DLX |
| Message lỗi được giao liên tục | `basicNack(tag, false, true)` tạo retry nóng | Dùng retry có backoff và giới hạn số lần |
| Throughput thấp, CPU không cao | Prefetch quá thấp, callback chậm, ít consumer | Đo thời gian xử lý và tăng consumer/prefetch có kiểm soát |
| Khai báo lại queue gặp `PRECONDITION_FAILED` | Thuộc tính/arguments queue đã tồn tại khác với bản khai báo mới | Kiểm tra cấu hình thực tế; dùng policy cho các tham số hỗ trợ cập nhật động |

## 13. Câu hỏi tự kiểm tra

1. `DeliverCallback` nhận hai tham số nào? Phân biệt ý nghĩa `consumerTag` và `deliveryTag`.
2. Vì sao `autoAck=true` không phù hợp khi xử lý đơn hàng cần ghi database?
3. Điều gì xảy ra nếu người dùng nhấn Enter và ứng dụng gọi `basicCancel(tag)`? `CancelCallback` có bắt buộc được gọi không?
4. Khi queue bị xóa trong lúc đang consume, sự kiện nào thông báo cho Java client?
5. Khi message bị `basicNack(tag, false, false)`, nó đi đâu nếu queue có DLX? Nếu queue không có DLX thì sao?
6. Tại sao không nên gọi `basicAck(tag, true)` khi nhiều thread có thể xử lý message đồng thời?
7. Khác biệt giữa broker cancel và channel shutdown là gì? Cần giám sát gì để phát hiện cả hai?

**Gợi ý đáp án:** (1) consumer tag và `Delivery`; delivery tag nằm trong `Delivery.getEnvelope()`; (2) lỗi xử lý sau delivery vẫn làm broker coi message đã hoàn tất; (3) dừng subscription, `CancelCallback` không phải tín hiệu dành cho client-initiated cancel; (4) thông báo `basic.cancel` và `CancelCallback`; (5) dead-letter hoặc bỏ thông điệp; (6) dễ ACK nhầm delivery chưa hoàn tất; (7) cancellation là sự kiện của consumer, shutdown là thay đổi trạng thái channel/connection, cần thêm listener/recovery.

## 14. Ghi nhớ

- `basicConsume(queue, autoAck, deliverCallback, cancelCallback)` đăng ký một consumer bất đồng bộ và trả lại `consumerTag`.
- `DeliverCallback` chứa xử lý nghiệp vụ; với `autoAck=false`, ACK chỉ sau khi xử lý thành công và NACK/Reject đúng chính sách khi thất bại.
- `CancelCallback` dành cho **broker-initiated cancel**. Khi ứng dụng tự gọi `basicCancel(consumerTag)`, không kỳ vọng callback này chạy.
- Mất kết nối hoặc đóng channel cần theo dõi bằng **shutdown callback/listener** và cơ chế recovery riêng.
- ACK/NACK phải sử dụng **delivery tag của đúng channel**; cân nhắc prefetch, giới hạn tải, xử lý idempotent và graceful shutdown.

## Tài liệu tham khảo

- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): consumer, callback, ACK, connection và thread safety.
- [RabbitMQ — Tutorial 2: Work Queues (Java)](https://www.rabbitmq.com/tutorials/tutorial-two-java): `DeliverCallback`, manual ACK và `basicQos`.
- [RabbitMQ — Consumer Cancel Notification](https://www.rabbitmq.com/docs/consumer-cancel): ý nghĩa broker-initiated cancellation.
- [RabbitMQ — Consumers](https://www.rabbitmq.com/docs/consumers): `basicCancel`, in-flight deliveries và prefetch.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): semantics ACK/NACK, lỗi và redelivery.
- [RabbitMQ Java Client — Channel API (5.37.0)](https://javadoc.io/static/com.rabbitmq/amqp-client/5.37.0/com/rabbitmq/client/Channel.html): các overload `basicConsume` và `basicCancel`.
